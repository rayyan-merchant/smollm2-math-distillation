"""HF-only paired-pilot CPU analysis, isolated from production metrics/policy."""

import argparse
import importlib.metadata
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np

from tinymath.eval.canonical_hf import (
    digest,
    file_hash,
    replay_analysis,
    validate_request,
    verify_transcript,
)
from tinymath.eval.engine_agreement import strict_numeric_extraction
from tinymath.eval.experimental_extraction import experimental_extract
from tinymath.eval.experimental_extraction_v3 import experimental_extract as extract_v3
from tinymath.eval.scorer import _numeric_value, extract_answer, is_correct, normalize_answer
from tinymath.eval.stats import paired_bootstrap, wilson_ci


def scaled_difference(a, b, scale=1):
    delta, (low, high) = paired_bootstrap(
        [v / scale for v in a], [v / scale for v in b], n_boot=10000, seed=0
    )
    return {"difference": delta * scale, "ci95": [low * scale, high * scale]}


def repeated_line(text: str) -> bool:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return any(count >= 3 for count in Counter(lines).values())


def secondary_extractor(policy):
    if policy == "explicit-numeric-v2":
        return experimental_extract
    if policy == "explicit-numeric-v3":
        return extract_v3
    raise ValueError("explicit frozen secondary scoring policy required")


def analysis_secondary_policy(request):
    policy = request["bindings"]["scorer_version"]
    # Replay bindings name the selected production policy, unlike pilot bindings
    # which name the secondary comparison. Preserve the original-scorer fallback
    # and its historically declared V2 descriptive comparison.
    if request["kind"] == "replay" and policy == "legacy-v1":
        return "explicit-numeric-v2"
    secondary_extractor(policy)
    return policy


def pilot_analysis(
    rows: list[dict],
    gold: dict[str, str],
    *,
    human_quality_passed=False,
    secondary_policy="explicit-numeric-v2",
) -> dict:
    extract_secondary = secondary_extractor(secondary_policy)
    if len(gold) != 48:
        raise ValueError("48 aligned validation references required")
    grouped = {v: {} for v in ("control", "candidate")}
    for row in rows:
        if (
            row["variant"] not in grouped
            or row["id"] not in gold
            or row["id"] in grouped[row["variant"]]
        ):
            raise ValueError("unexpected or duplicate pilot row")
        if (
            row["finish_reason"] not in {"stop", "length"}
            or type(row["n_output_tokens"]) is not int
            or not 1 <= row["n_output_tokens"] <= 512
        ):
            raise ValueError("invalid completion metadata")
        grouped[row["variant"]][row["id"]] = row
    if any(set(group) != set(gold) for group in grouped.values()):
        raise ValueError("incomplete paired outputs")
    ids, arrays, summaries = sorted(gold), {}, {}
    for variant, group in grouped.items():
        for scorer in ("original", "experimental"):
            answers = [
                (
                    strict_numeric_extraction(group[i]["raw_output"])
                    if scorer == "original"
                    else extract_secondary(group[i]["raw_output"]).answer
                )
                for i in ids
            ]
            valid = [int(a is not None) for a in answers]
            correct = [int(is_correct(a, gold[i])) for i, a in zip(ids, answers)]
            arrays[variant, scorer] = {"valid": valid, "correct": correct}
            summaries[variant + "_" + scorer] = {
                "n": 48,
                "valid": sum(valid),
                "accuracy": sum(correct) / 48,
                "correct": sum(correct),
                "valid_rate": sum(valid) / 48,
                "numeric_format_failure_rate": 1 - sum(valid) / 48,
                "valid_wilson95": wilson_ci(sum(valid), 48),
                "accuracy_wilson95": wilson_ci(sum(correct), 48),
                "distinct_numeric_values": len(
                    {_numeric_value(a) for a in answers if a is not None}
                ),
            }
    contrasts = {}
    for metric in ("valid", "correct"):
        contrasts[metric] = {
            "prompt_effect_original_scorer": scaled_difference(
                arrays["candidate", "original"][metric], arrays["control", "original"][metric]
            ),
            "prompt_effect_experimental_scorer": scaled_difference(
                arrays["candidate", "experimental"][metric],
                arrays["control", "experimental"][metric],
            ),
            "scorer_effect_original_prompt": scaled_difference(
                arrays["control", "experimental"][metric], arrays["control", "original"][metric]
            ),
            "scorer_effect_candidate_prompt": scaled_difference(
                arrays["candidate", "experimental"][metric], arrays["candidate", "original"][metric]
            ),
        }
        # Each scorer gain lies in [-1,1]; normalize to shared [0,1] bootstrap API.
        c = [
            (a - b + 1) / 2
            for a, b in zip(
                arrays["candidate", "experimental"][metric], arrays["candidate", "original"][metric]
            )
        ]
        o = [
            (a - b + 1) / 2
            for a, b in zip(
                arrays["control", "experimental"][metric], arrays["control", "original"][metric]
            )
        ]
        interaction = scaled_difference(c, o)
        contrasts[metric]["interaction"] = {
            "difference": 2 * interaction["difference"],
            "ci95": [2 * v for v in interaction["ci95"]],
        }
    diagnostics = {}
    for variant, group in grouped.items():
        texts = [group[i]["raw_output"] for i in ids]
        tokens = [group[i]["n_output_tokens"] for i in ids]
        diagnostics[variant] = {
            "truncated": sum(group[i]["finish_reason"] == "length" for i in ids),
            "token_distribution": {
                "mean": float(np.mean(tokens)),
                "median": float(np.median(tokens)),
                "p95": float(np.percentile(tokens, 95)),
                "min": min(tokens),
                "max": max(tokens),
            },
            "placeholder_outputs": sum(
                bool(
                    re.search(
                        r"(?:\\boxed\s*\{\s*|answer\s*(?:is|:)\s*)(?:answer|number|placeholder)\b",
                        t,
                        re.I,
                    )
                )
                for t in texts
            ),
            "repeated_line_outputs": sum(repeated_line(t) for t in texts),
            "identical_full_output_max_count": max(Counter(texts).values()),
            "legacy_marker_format_failures": sum(
                not normalize_answer(extract_answer(t).answer or "") for t in texts
            ),
        }
    contrasts["truncation"] = scaled_difference(
        [int(grouped["candidate"][i]["finish_reason"] == "length") for i in ids],
        [int(grouped["control"][i]["finish_reason"] == "length") for i in ids],
    )
    contrasts["output_tokens"] = scaled_difference(
        [grouped["candidate"][i]["n_output_tokens"] for i in ids],
        [grouped["control"][i]["n_output_tokens"] for i in ids],
        512,
    )
    primary_correctness = contrasts["correct"]["prompt_effect_original_scorer"]
    secondary_correctness = contrasts["correct"]["prompt_effect_experimental_scorer"]
    harmful = primary_correctness["ci95"][1] < 0
    secondary_harmful = secondary_correctness["ci95"][1] < 0
    quality_flag = (
        summaries["candidate_original"]["valid"] >= 2
        and summaries["candidate_original"]["distinct_numeric_values"] == 1
    ) or diagnostics["candidate"]["repeated_line_outputs"] > 0
    improved = contrasts["valid"]["prompt_effect_original_scorer"]["ci95"][0] > 0
    if harmful:
        outcome = "CORRECTNESS_HARM_STOP_FOR_REVIEW"
    elif secondary_harmful:
        outcome = "SECONDARY_CORRECTNESS_HARM_STOP_FOR_REVIEW"
    elif (
        primary_correctness["difference"] < 0
        or secondary_correctness["difference"] < 0
        or quality_flag
    ):
        outcome = "QUALITY_OR_CORRECTNESS_REVIEW_REQUIRED"
    elif not human_quality_passed:
        outcome = "AWAITING_HUMAN_REASONING_REVIEW"
    elif improved:
        outcome = "CANDIDATE_FOR_JOINT_ADOPTION_REVIEW"
    else:
        outcome = "INCONCLUSIVE_RETAIN_ORIGINAL_PROMPT"
    return {
        "scope": "HF_ONLY_DEVELOPMENT_NOT_GATE_ACCEPTANCE",
        "cells": summaries,
        "paired_contrasts": contrasts,
        "diagnostics": diagnostics,
        "outcome": outcome,
        "noninferiority_demonstrated": False,
        "secondary_correctness_harm": secondary_harmful,
        "cross_engine_readiness_screen": None,
        "production_adoption_allowed": False,
        "gate_a_passed": False,
    }


def reference_metrics(
    rows: list[dict], gold: dict[str, str], *, secondary_policy="explicit-numeric-v2"
) -> dict:
    extract_secondary = secondary_extractor(secondary_policy)
    result = {}
    if len(gold) != 100:
        raise ValueError("100 validation references required")
    for arm in ("reference", "replay"):
        selected = {r["id"]: r for r in rows if r["variant"] == arm}
        if set(selected) != set(gold):
            raise ValueError("reference metrics IDs differ")
        for scorer in ("original", "experimental"):
            answers = {
                i: (
                    strict_numeric_extraction(r["raw_output"])
                    if scorer == "original"
                    else extract_secondary(r["raw_output"]).answer
                )
                for i, r in selected.items()
            }
            valid = sum(a is not None for a in answers.values())
            correct = sum(is_correct(a, gold[i]) for i, a in answers.items())
            tokens = [r["n_output_tokens"] for r in selected.values()]
            result[arm + "_" + scorer] = {
                "n": 100,
                "valid_numeric": valid,
                "valid_rate": valid / 100,
                "correct": correct,
                "accuracy": correct / 100,
                "coverage_wilson95": wilson_ci(valid, 100),
                "accuracy_wilson95": wilson_ci(correct, 100),
                "numeric_format_failures": 100 - valid,
                "legacy_marker_format_failures": sum(
                    not normalize_answer(extract_answer(r["raw_output"]).answer or "")
                    for r in selected.values()
                ),
                "truncations": sum(r["finish_reason"] == "length" for r in selected.values()),
                "output_tokens": {
                    "mean": float(np.mean(tokens)),
                    "median": float(np.median(tokens)),
                    "p95": float(np.percentile(tokens, 95)),
                    "min": min(tokens),
                    "max": max(tokens),
                },
            }
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    request = json.loads(args.request.read_text())
    validate_request(request)
    from tinymath.eval.scoring_policy import verify_scoring_bindings

    receipt = json.loads((args.run / "receipt.json").read_text())
    predictions = args.run / "predictions.jsonl"
    if (
        receipt["request_sha256"] != digest(request)
        or receipt["predictions_sha256"] != file_hash(predictions)
        or receipt["status"] != "COMPLETE_NOT_GATE_ACCEPTANCE"
        or not receipt["runtime"]
        or receipt["bindings"] != request["bindings"]
    ):
        raise ValueError("unbound or incomplete worker receipt")
    for name in ("scorer.py", "experimental_extraction.py", "experimental_extraction_v3.py"):
        relative = "src/tinymath/eval/" + name
        if receipt["bindings"]["source_files"].get(relative) != file_hash(
            Path(__file__).with_name(name)
        ):
            raise ValueError(
                "analyze with the frozen scorer versions; do not relabel a new policy as original"
            )
    verify_scoring_bindings(request["bindings"])
    rows = [json.loads(line) for line in predictions.read_text().splitlines() if line.strip()]
    verify_transcript(request, rows)
    from tinymath.data.loaders import load_split
    from tinymath.eval.canonical_hf import ROOT

    if file_hash(ROOT / "data/splits/gsm8k_val.jsonl") != request["bindings"]["validation_sha256"]:
        raise ValueError("validation differs from frozen source")
    val = {r["id"]: r["gold_answer"] for r in load_split("gsm8k_val")}
    ids = {i["id"] for i in request["items"]}
    if not ids <= set(val):
        raise ValueError("request IDs outside locked validation")
    references = {i: val[i] for i in ids}
    secondary_policy = analysis_secondary_policy(request)
    if request["kind"] == "pilot":
        result = pilot_analysis(rows, references, secondary_policy=secondary_policy)
    else:
        result = replay_analysis(rows)
        result["per_arm_scoring"] = reference_metrics(
            rows, references, secondary_policy=secondary_policy
        )
    result["primary_scoring_policy"] = "legacy-v1"
    result["secondary_scoring_policy"] = secondary_policy
    result["request_sha256"] = digest(request)
    result["receipt_sha256"] = file_hash(args.run / "receipt.json")
    result["analysis_versions"] = {
        name: importlib.metadata.version(name) for name in ("math-verify", "sympy", "numpy")
    }
    result["analysis_source_sha256"] = file_hash(Path(__file__))
    result["scorer_source_sha256"] = {
        name: file_hash(Path(__file__).with_name(name))
        for name in ("scorer.py", "experimental_extraction.py", "experimental_extraction_v3.py")
    }
    with args.out.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")


if __name__ == "__main__":
    main()
