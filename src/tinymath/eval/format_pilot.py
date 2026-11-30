"""CPU-only draft pilot planning/analysis. No data loaders or GPU launch path.

Synthetic self-check is runnable now. Real sampling, rendering and GPU execution
require a reviewed protocol, frozen exposure inventory and separate authorization.
"""

import argparse
import hashlib
import json
import random
import re
from collections import Counter
from pathlib import Path

from tinymath.eval.engine_agreement import strict_numeric_extraction
from tinymath.eval.prompts import build_messages, render
from tinymath.eval.scorer import _numeric_value, extract_answer, is_correct, normalize_answer
from tinymath.eval.stats import paired_bootstrap, wilson_ci

# Historical pilot control stays frozen after D21 changes the shared renderer.
PILOT_CONTROL = (
    "Solve the following math problem. Reason step by step, then give the final numerical "
    "answer in the form \\boxed{answer}.\n\nProblem: {question}"
)

CANDIDATE = (
    "Solve the following math problem step by step.\n\n"
    "Show your calculations clearly.\n\n"
    'Write your final numerical answer on a separate line starting with "The final answer is", '
    "followed by the number you calculated.\n\nProblem: {question}"
)


def select_ids(validation_ids, excluded_ids, *, inventory_complete=False):
    """Pure selection; caller must establish validation provenance and exclusions."""
    ids = list(validation_ids)
    if not inventory_complete:
        raise ValueError("complete reviewed prior-exposure inventory required")
    if any(not isinstance(i, str) or not i for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("validation IDs must be unique nonempty strings")
    eligible = sorted(set(ids) - set(excluded_ids))
    if len(eligible) < 48:
        raise ValueError("insufficient eligible validation questions; no replacement")
    return random.Random(20261126).sample(eligible, 48)


def schedule(ids):
    """Serial engines; twelve counterbalanced paired blocks, no replay arms."""
    if len(ids) != 48 or len(set(ids)) != 48:
        raise ValueError("48 unique ordered IDs required")
    calls = []
    for engine in ("hf", "vllm"):
        for block in range(12):
            variants = ("control", "candidate") if block % 2 == 0 else ("candidate", "control")
            for variant in variants:
                calls.append(
                    {
                        "engine": engine,
                        "block": block,
                        "variant": variant,
                        "ids": list(ids[block * 4 : (block + 1) * 4]),
                        "seed": 0,
                    }
                )
    return calls


def render_pair(tokenizer, question):
    """Diagnostic-only user text; shared native renderer/default system unchanged."""
    control = build_messages("zero_shot", question)
    control[-1]["content"] = PILOT_CONTROL.replace("{question}", question)
    candidate = [dict(m) for m in control]
    candidate[-1]["content"] = CANDIDATE.replace("{question}", question)
    result = {}
    for variant, messages in (("control", control), ("candidate", candidate)):
        prompt = render(tokenizer, messages)
        ids = tokenizer.encode(prompt, add_special_tokens=False)
        native = tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=True)
        native = native["input_ids"] if hasattr(native, "keys") else native
        if ids != native:
            raise ValueError("native tokenization mismatch")
        result[variant] = {
            "prompt": prompt,
            "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
            "input_token_ids": ids,
        }
    return result


def quota_guard(available_seconds, *, accounting_confirmed=False, formal_plan_reviewed=False):
    """Ceilings from revision 2; not runtime estimates or a launch authorization."""
    required = 14600 + 7600
    return {
        "required_seconds": required,
        "available_seconds": available_seconds,
        "status": "RESERVATION_SUFFICIENT_ONLY"
        if (accounting_confirmed and formal_plan_reviewed and available_seconds >= required)
        else "NO_GO",
        "launch_authorized": False,
    }


def analyze(rows, gold_by_id, gpu_names, *, human_review_passed=False):
    """Aligned local CPU scoring with unchanged approved extraction and correctness.

    Caller must separately verify receipts, hashes, sample provenance, runtime
    captures and schedule. This function never certifies an experiment or gate.
    """
    if len(gold_by_id) != 48:
        raise ValueError("exactly 48 validation references required locally")
    groups = {(e, v): {} for e in ("hf", "vllm") for v in ("control", "candidate")}
    for row in rows:
        key = (row["engine"], row["variant"])
        if key not in groups or row["id"] not in gold_by_id or row["id"] in groups[key]:
            raise ValueError("unexpected or duplicate pilot row")
        if row["finish_reason"] not in ("stop", "length") or (
            type(row["n_output_tokens"]) is not int or not 0 <= row["n_output_tokens"] <= 512
        ):
            raise ValueError("invalid completion metadata")
        groups[key][row["id"]] = row
    if any(set(group) != set(gold_by_id) for group in groups.values()):
        raise ValueError("incomplete paired outputs")
    ids, summaries, scores, differences = sorted(gold_by_id), {}, {}, {}
    for (engine, variant), group in groups.items():
        answers = [strict_numeric_extraction(group[i]["raw_output"]) for i in ids]
        correct = [int(is_correct(a, gold_by_id[i])) for a, i in zip(answers, ids)]
        valid = [int(a is not None) for a in answers]
        truncated = [int(group[i]["finish_reason"] == "length") for i in ids]
        tokens = [group[i]["n_output_tokens"] for i in ids]
        scores[engine, variant] = {
            "valid": valid,
            "correct": correct,
            "truncated": truncated,
            "tokens": tokens,
            "answers": answers,
        }
        summaries[f"{engine}_{variant}"] = {
            "valid": sum(valid),
            "valid_rate": sum(valid) / 48,
            "correct": sum(correct),
            "accuracy": sum(correct) / 48,
            "n": 48,
            "valid_wilson95": wilson_ci(sum(valid), 48),
            "correct_wilson95": wilson_ci(sum(correct), 48),
            "truncated": sum(truncated),
            "output_tokens": tokens,
            "mean_output_tokens": sum(tokens) / 48,
            "total_output_tokens": sum(tokens),
            "valid_boxed": sum(
                a is not None and extract_answer(group[i]["raw_output"]).method == "boxed"
                for a, i in zip(answers, ids)
            ),
            "legacy_marker_format_failures": sum(
                not normalize_answer(extract_answer(group[i]["raw_output"]).answer or "")
                for i in ids
            ),
            "distinct_normalized_answers": len({a for a in answers if a is not None}),
            "distinct_numeric_values": len({_numeric_value(a) for a in answers if a is not None}),
            "answer_frequencies": dict(Counter(a for a in answers if a is not None)),
            "placeholder_outputs": sum(
                bool(
                    re.search(
                        r"(?:\\boxed\s*\{\s*|(?:final\s+(?:numerical\s+)?answer|answer)"
                        r"\s*(?:is|:)\s*)(?:answer|number|placeholder)\b",
                        group[i]["raw_output"],
                        re.I,
                    )
                )
                for i in ids
            ),
        }
    for engine in ("hf", "vllm"):
        differences[engine] = {
            metric: paired_bootstrap(
                scores[engine, "candidate"][metric],
                scores[engine, "control"][metric],
                n_boot=10000,
                seed=0,
            )
            for metric in ("valid", "correct", "truncated")
        }
        # Shared bootstrap accepts probabilities only; linear scaling preserves
        # exactly the paired token-difference resampling and returns token units.
        delta, (low, high) = paired_bootstrap(
            [n / 512 for n in scores[engine, "candidate"]["tokens"]],
            [n / 512 for n in scores[engine, "control"]["tokens"]],
            n_boot=10000,
            seed=0,
        )
        differences[engine]["tokens"] = (delta * 512, (low * 512, high * 512))
    cross = {}
    for variant in ("control", "candidate"):
        a, b = scores["hf", variant]["answers"], scores["vllm", variant]["answers"]
        cross[variant] = {
            "matching_valid_pairs": sum(x is not None and x == y for x, y in zip(a, b)),
            "both_valid": sum(x is not None and y is not None for x, y in zip(a, b)),
            "n": 48,
        }
        matched, both = cross[variant]["matching_valid_pairs"], cross[variant]["both_valid"]
        cross[variant].update(
            {
                "rate_over_all": matched / 48,
                "wilson95_over_all": wilson_ci(matched, 48),
                "conditional_on_both_valid": matched / both if both else None,
                "wilson95_conditional": wilson_ci(matched, both) if both else None,
            }
        )
    hardware_complete = all(
        isinstance(gpu_names.get(e), str) and gpu_names[e].strip() for e in ("hf", "vllm")
    )
    eligible = hardware_complete and gpu_names["hf"] == gpu_names["vllm"] == "Tesla T4"
    if not hardware_complete:
        outcome = "INVALID_OR_INCOMPLETE"
    elif any(differences[e]["correct"][1][1] < 0 for e in ("hf", "vllm")):
        outcome = "CORRECTNESS_REGRESSION_STOP_FOR_REVIEW"
    elif any(summaries[f"{e}_candidate"]["valid"] < 48 for e in ("hf", "vllm")):
        outcome = "FORMAT_NOT_READY"
    elif any(
        summaries[f"{e}_candidate"]["correct"] == 0
        or summaries[f"{e}_candidate"]["distinct_numeric_values"] == 1
        for e in ("hf", "vllm")
    ):
        outcome = "QUALITY_RED_FLAG_STOP_FOR_REVIEW"
    elif gpu_names["hf"] != gpu_names["vllm"]:
        outcome = "HARDWARE_CONFOUNDED_STOP_FOR_REVIEW"
    elif not eligible:
        outcome = "HARDWARE_DEVIATION_STOP_FOR_REVIEW"
    elif cross["candidate"]["matching_valid_pairs"] < 47:
        outcome = "FORMAT_READY_AGREEMENT_UNRESOLVED"
    elif not human_review_passed:
        outcome = "AWAITING_OR_FAILED_HUMAN_REVIEW"
    else:
        outcome = "CANDIDATE_FOR_TEAM_REVIEW_ONLY"
    return {
        "per_group": summaries,
        "paired_candidate_minus_control": differences,
        "cross_engine": cross,
        "cross_engine_readiness_eligible": eligible,
        "hardware_confounded": hardware_complete and not eligible,
        "outcome": outcome,
        "acceptance_evidence": False,
        "provenance_validation_external_required": True,
    }


def fixture_evidence():
    """Synthetic computations only: no real sample, tokenizer, model or inference."""
    ids = [f"synthetic_{i:03}" for i in range(100)]
    selected = select_ids(ids, ids[:20], inventory_complete=True)
    calls = schedule(selected)
    gold = {i: str(n) for n, i in enumerate(selected)}
    rows = [
        {
            "engine": e,
            "variant": v,
            "id": i,
            "raw_output": f"The final answer is {gold[i]}.",
            "finish_reason": "stop",
            "n_output_tokens": 8,
        }
        for e in ("hf", "vllm")
        for v in ("control", "candidate")
        for i in selected
    ]
    result = analyze(rows, gold, {"hf": "Tesla T4", "vllm": "Tesla T4"})
    return {
        "scope": "SYNTHETIC_CPU_ONLY_NOT_PILOT_RESULTS",
        "schedule_calls": len(calls),
        "maximum_completions": 192,
        "maximum_generated_tokens": 192 * 512,
        "quota_six_hour_example": quota_guard(
            21600, accounting_confirmed=True, formal_plan_reviewed=True
        ),
        "fixture_analysis": result,
        "real_sample_selected": False,
        "gpu_launched": False,
        "candidate_sha256": hashlib.sha256(CANDIDATE.encode()).hexdigest(),
        "control_sha256": hashlib.sha256(PILOT_CONTROL.encode()).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture-out", type=Path, required=True)
    args = parser.parse_args()
    with args.fixture_out.open("x") as stream:
        json.dump(fixture_evidence(), stream, indent=2, sort_keys=True)
        stream.write("\n")


if __name__ == "__main__":
    main()
