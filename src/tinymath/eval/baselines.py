"""T2.8 baseline collection and analysis; reuse the qualified HF decoder unchanged.

The proposed run has four existing conditions, 500 reference answers each and
100 repeated answers per condition. Repeats are excluded from accuracy counts.
This module has no model/network entry point. Its injected collector is CPU
testable; production submission/receipt integration still requires review.
"""

import copy
import hashlib
import json
import os
import time
from pathlib import Path

import numpy as np

from tinymath.eval import canonical_hf as core
from tinymath.eval.hf_prepare import choose_ids
from tinymath.eval.prompts import build_messages, render
from tinymath.eval.scoring_policy import EXPERIMENTAL_V3, LEGACY, score_with_policy
from tinymath.eval.stats import paired_bootstrap, wilson_ci
from tinymath.utils.io import atomic_write_text

PROTOCOL = "tinymath-hf-baselines-v1"
ARMS = {
    "V0_zero_A": {"prompt_id": "zero_shot", "system": "default", "n_fewshot": 0},
    "V0_five_A": {"prompt_id": "zero_shot", "system": "default", "n_fewshot": 5},
    "V1_A": {"prompt_id": "v1", "system": "default", "n_fewshot": 0},
    "V0_zero_B": {"prompt_id": "zero_shot", "system": "math", "n_fewshot": 0},
}
LIMITS = {"worker_seconds": 24000, "provider_seconds": 24600, "generated_tokens": 1228800}
PACKET_KEYS = {"prompt", "prompt_sha256", "input_token_ids"}
RESULT_KEYS = {"raw_output", "input_token_ids", "generated_token_ids", "n_output_tokens",
               "finish_reason", "left_pad_count", "attention_mask", "effective_generation"}


def validate_request(request):
    if (not isinstance(request, dict)
            or set(request) != {"protocol", "kind", "revision", "settings", "limits", "arms",
                         "bindings", "items"}
            or request["protocol"] != PROTOCOL or request["kind"] != "baseline"
            or request["revision"] != core.REVISION
            or core.digest(request["settings"]) != core.digest(core.SETTINGS)
            or core.digest(request["limits"]) != core.digest(LIMITS)
            or core.digest(request["arms"]) != core.digest(ARMS)
            or not isinstance(request["bindings"], dict)):
        raise ValueError("exact reviewed baseline protocol/settings/four conditions required")
    items = request["items"]
    if (not isinstance(items, list) or len(items) != 500
            or any(not isinstance(i, dict) or set(i) != {"id", *ARMS} for i in items)
            or any(not isinstance(i["id"], str) or not i["id"] for i in items)
            or len({i["id"] for i in items}) != 500):
        raise ValueError("exactly500 unique question-only items required")
    for item in items:
        for arm in ARMS:
            p = item[arm]
            if (not isinstance(p, dict) or set(p) != PACKET_KEYS
                    or not isinstance(p["prompt"], str)
                    or hashlib.sha256(p["prompt"].encode()).hexdigest() != p["prompt_sha256"]
                    or not isinstance(p["input_token_ids"], list) or not p["input_token_ids"]
                    or any(type(t) is not int or t < 0 for t in p["input_token_ids"])):
                raise ValueError("native rendered prompt/token IDs must be bound; no gold fields")


def prepare_request(validation, examples, inventory, tokenizer, bindings):
    """Pure preparation; real callers must check official readiness before loading rows."""
    ids = [r["id"] for r in validation]
    if len(ids) != 500 or len(set(ids)) != 500:
        raise ValueError("entire locked500 validation support required")
    if (len(examples) != 5 or len({e["id"] for e in examples}) != 5
            or set(e["id"] for e in examples) & set(ids)):
        raise ValueError("five distinct locked training exemplars required")
    prefix = choose_ids(ids, inventory, 100)
    ordered = prefix + sorted(set(ids) - set(prefix))
    questions = {r["id"]: r["question"] for r in validation}
    items = []
    for identifier in ordered:
        item = {"id": identifier}
        for arm, spec in ARMS.items():
            messages = build_messages(spec["prompt_id"], questions[identifier],
                                      examples if spec["n_fewshot"] else None, spec["system"])
            text = render(tokenizer, messages, spec["system"])
            item[arm] = {"prompt": text,
                         "prompt_sha256": hashlib.sha256(text.encode()).hexdigest(),
                         "input_token_ids": list(tokenizer.encode(text, add_special_tokens=False))}
        items.append(item)
    request = {"protocol": PROTOCOL, "kind": "baseline", "revision": core.REVISION,
               "settings": dict(core.SETTINGS), "limits": dict(LIMITS), "arms": copy.deepcopy(ARMS),
               "bindings": copy.deepcopy(bindings), "items": items}
    validate_request(request)
    return request


def schedule(request):
    validate_request(request)
    ids = [i["id"] for i in request["items"]]
    calls = []
    for arm in ARMS:
        for phase, support in [("reference", ids[:100]), ("replay", ids[:100]),
                               ("reference", ids[100:])]:
            for start in range(0, len(support), 4):
                calls.append({"arm": arm, "variant": phase, "ids": support[start:start + 4]})
    return calls


def _result(packet, result, width):
    if not isinstance(result, dict) or set(result) != RESULT_KEYS:
        raise ValueError("complete actual decoder evidence required; no hidden fields")
    tokens = result["generated_token_ids"]
    if (result["input_token_ids"] != packet["input_token_ids"]
            or not isinstance(result["raw_output"], str)
            or not isinstance(tokens, list) or not 1 <= len(tokens) <= 512
            or any(type(t) is not int or t < 0 for t in tokens)
            or type(result["n_output_tokens"]) is not int
            or result["n_output_tokens"] != len(tokens)):
        raise ValueError("actual input/output tokens or count differ")
    if result["finish_reason"] == "stop":
        if tokens[-1] != 2 or 2 in tokens[:-1]:
            raise ValueError("actual terminal EOS required")
    elif result["finish_reason"] != "length" or len(tokens) != 512 or 2 in tokens:
        raise ValueError("actual length-cap evidence required")
    core.validate_mask(result, width)
    core.validate_cache_capture(result["effective_generation"])
    resolved = result["effective_generation"].get("generation_config", {})
    required = {"do_sample": False, "num_beams": 1, "num_return_sequences": 1,
                "max_new_tokens": 512, "min_new_tokens": 0, "eos_token_id": 2,
                "pad_token_id": 2, "use_cache": True, "cache_implementation": "dynamic",
                "disable_compile": True, "repetition_penalty": 1.0, "no_repeat_ngram_size": 0,
                "forced_eos_token_id": None, "forced_bos_token_id": None,
                "suppress_tokens": None, "begin_suppress_tokens": None, "stop_strings": None}
    if (not required.keys() <= resolved.keys()
            or any(type(resolved[k]) is not type(v) or resolved[k] != v
                   for k, v in required.items())
            or not all(k in result["effective_generation"]
                       for k in ["logits_processor", "stopping_criteria", "model_kwargs"])
            or any(not isinstance(result["effective_generation"][k], list)
                   for k in ("logits_processor", "stopping_criteria"))):
        raise ValueError("actual resolved decoding differs from the qualified HF contract")


def replay_view(request, rows, arm):
    """Actual100-prefix projection for pure transcript validation, never execution/guards."""
    view = {"protocol": core.PROTOCOL, "kind": "replay", "revision": request["revision"],
            "settings": request["settings"], "bindings": request["bindings"],
            "items": [{"id": i["id"], "selected": i[arm]} for i in request["items"][:100]]}
    prefix = [dict(r) for r in rows if r["arm"] == arm][:200]
    offset = list(ARMS).index(arm) * 150
    for row in prefix:
        row["call_index"] -= offset
    core.verify_transcript(view, prefix)
    return prefix


def collect(request, factory, reset_seed=core.set_all_seeds, on_record=None, clock=time.monotonic):
    """One model, fixed ordered conditions; no gold, retries or real-I/O fixture switch."""
    calls = schedule(request)
    indexed = {i["id"]: i for i in request["items"]}
    started = clock()
    reset_seed(0)
    generate = factory(request)
    rows = []
    qualifications = {}
    for n, call in enumerate(calls):
        if clock() - started >= LIMITS["worker_seconds"]:
            raise TimeoutError("baseline worker bound reached; preserve partial outputs")
        reset_seed(0)
        packets = [indexed[i][call["arm"]] for i in call["ids"]]
        results = generate(packets)
        if len(results) != len(packets):
            raise ValueError("exactly one result per actual input required")
        width = max(len(p["input_token_ids"]) for p in packets)
        hashes = set()
        for identifier, packet, result in zip(call["ids"], packets, results):
            _result(packet, result, width)
            row = {"id": identifier, "arm": call["arm"], "variant": call["variant"],
                   "call_index": n, "prompt_sha256": packet["prompt_sha256"], **result,
                   "generated_token_ids_sha256": core.digest(result["generated_token_ids"]),
                   "effective_generation_sha256": core.digest(result["effective_generation"])}
            hashes.add(row["effective_generation_sha256"])
            rows.append(row)
            if on_record:
                on_record(row)
        if len(hashes) != 1:
            raise ValueError("one batch has inconsistent effective decoding")
        if n % 150 == 49:
            prefix = replay_view(request, rows, call["arm"])
            result = core.replay_analysis(prefix)
            qualifications[call["arm"]] = {"n": 100, "exact_tokens": result["exact_tokens"]}
            if not result["fixed_condition_replay_passed"]:
                raise ValueError("100/100 replay failed; no further generations in this job")
        if clock() - started >= LIMITS["worker_seconds"]:
            raise TimeoutError("baseline worker bound exceeded; preserve partial outputs")
    return rows, {"n": len(rows), "calls": len(calls), "model_constructions": 1,
                  "seed_resets": len(calls) + 1, "qualifications": qualifications,
                  "worker_seconds": clock() - started}


def collect_fixture_evidence(request, factory, directory, reset_seed, clock=time.monotonic):
    """Durable CPU-fixture harness, with no model loader or production permissions.

    Preserve partial evidence and refuse automatic restart in the same directory.
    A real restart changes the call history and needs a reviewed recovery plan.
    The injected factory is supplied by tests, never selected by a live CLI flag.
    """
    validate_request(request)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    atomic_write_text(directory / "request.json", json.dumps(request) + "\n")
    count = 0
    try:
        with (directory / "predictions.jsonl").open("x") as stream:
            def save(row):
                nonlocal count
                stream.write(json.dumps(row) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
                count += 1

            _, receipt = collect(request, factory, reset_seed, save, clock)
    except Exception:
        atomic_write_text(directory / "receipt.json", json.dumps({
            "status": "SYNTHETIC_PARTIAL_REQUIRES_EXPLICIT_RECOVERY", "n_saved": count,
            "request_sha256": core.digest(request), "production_acceptance": False,
        }) + "\n")
        raise
    receipt.update(status="SYNTHETIC_COMPLETE_NOT_PRODUCTION_ACCEPTANCE",
                   request_sha256=core.digest(request), production_acceptance=False)
    atomic_write_text(directory / "receipt.json", json.dumps(receipt) + "\n")
    return receipt


def verify_rows(request, rows):
    calls = schedule(request)
    expected = [(n, c["arm"], c["variant"], i)
                for n, c in enumerate(calls) for i in c["ids"]]
    if [(r["call_index"], r["arm"], r["variant"], r["id"]) for r in rows] != expected:
        raise ValueError("complete2400-row frozen schedule required; no duplicate/missing answers")
    indexed = {i["id"]: i for i in request["items"]}
    for n, call in enumerate(calls):
        group = rows[n * 4:n * 4 + 4]
        width = max(len(indexed[i][call["arm"]]["input_token_ids"]) for i in call["ids"])
        for row in group:
            packet = indexed[row["id"]][row["arm"]]
            _result(packet, {k: row[k] for k in RESULT_KEYS}, width)
            if (row["prompt_sha256"] != packet["prompt_sha256"]
                    or row["generated_token_ids_sha256"] != core.digest(row["generated_token_ids"])
                    or row["effective_generation_sha256"]
                    != core.digest(row["effective_generation"])):
                raise ValueError("saved row hashes differ")
        if len({r["effective_generation_sha256"] for r in group}) != 1:
            raise ValueError("saved batch settings differ")
    replay = {}
    for arm in ARMS:
        r = core.replay_analysis(replay_view(request, rows, arm))
        if not r["fixed_condition_replay_passed"]:
            raise ValueError("saved baseline replay fails100/100")
        replay[arm] = {"n": 100, "exact_tokens": r["exact_tokens"]}
    return replay


def summarize(request, rows, gold):
    """Score only after caller verifies saved worker/controller evidence. Never decide D19."""
    replay = verify_rows(request, rows)
    ids = [i["id"] for i in request["items"]]
    if set(gold) != set(ids):
        raise ValueError("exact locked500 references required")
    metrics, correctness, descriptive = {}, {}, {}
    for arm in ARMS:
        selected = [r for r in rows if r["arm"] == arm and r["variant"] == "reference"]
        assert [r["id"] for r in selected] == ids
        scores = [score_with_policy(r["raw_output"], gold[r["id"]], r["finish_reason"],
                                    policy=LEGACY) for r in selected]
        correctness[arm] = [int(s.correct) for s in scores]
        numeric = [core.strict_numeric_extraction(r["raw_output"]) for r in selected]
        lengths = [r["n_output_tokens"] for r in selected]
        count = sum(correctness[arm])
        secondary = [score_with_policy(r["raw_output"], gold[r["id"]], r["finish_reason"],
                                       policy=EXPERIMENTAL_V3) for r in selected]
        descriptive[arm] = {"policy": EXPERIMENTAL_V3, "n": 500,
                            "correct": sum(s.correct for s in secondary),
                            "valid": sum(not s.format_failure for s in secondary),
                            "used_for_selection": False}
        metrics[arm] = {"n": 500, "correct": count, "accuracy": count / 500,
                        "accuracy_wilson95": wilson_ci(count, 500),
                        "valid_numeric": sum(a is not None for a in numeric),
                        "numeric_format_failure_rate": sum(a is None for a in numeric) / 500,
                        "legacy_marker_failure_rate": sum(s.format_failure for s in scores) / 500,
                        "truncation_rate": sum(s.truncated for s in scores) / 500,
                        "mean_output_tokens": float(np.mean(lengths)),
                        "median_output_tokens": float(np.median(lengths)),
                        "p95_output_tokens": float(np.percentile(lengths, 95))}
    # Stable tie convention is proposed for review; it changes no reference accuracy.
    reference = max(["V0_zero_A", "V0_five_A"], key=lambda a: metrics[a]["accuracy"])
    best_three = max(list(ARMS)[:3], key=lambda a: metrics[a]["accuracy"])
    delta, ci = paired_bootstrap(correctness["V0_zero_B"], correctness["V0_zero_A"],
                                 n_boot=10000, seed=0)
    return {"protocol": PROTOCOL, "request_sha256": core.digest(request), "primary": LEGACY,
            "reference_outputs": 2000, "replay_outputs_excluded_from_accuracy": 400,
            "metrics": metrics, "descriptive_secondary": descriptive,
            "replay": replay, "V0_reference": reference,
            "V0_reference_accuracy": metrics[reference]["accuracy"],
            "V0_tie": metrics["V0_zero_A"]["accuracy"] == metrics["V0_five_A"]["accuracy"],
            "secondary_best_of_three": best_three,
            "system_B_minus_A": {"difference": delta, "ci95": ci,
                                   "B_adoption_eligible_by_D19": ci[0] > 0,
                                   "human_D19_decision_required": True},
            "model_card_gap_review": abs(metrics["V0_five_A"]["accuracy"] * 100 - 7.43) > 10,
            "D19_decided": False}


def write_tables(report, directory):
    """Write the two required reports in a fresh output directory; no implicit publication."""
    directory = Path(directory)
    if directory.exists():
        raise ValueError("fresh output directory required; never overwrite scientific results")
    directory.mkdir(parents=True)
    columns = ("| Configuration | Correct /500 | Accuracy (Wilson95%) | "
               "Numeric format failure | Truncation | Mean tokens |")
    lines = ["# Validation baselines", "", columns, "|---|---:|---|---:|---:|---:|"]
    for arm in list(ARMS)[:3]:
        m = report["metrics"][arm]
        lo, hi = m["accuracy_wilson95"]
        lines.append(f"| {arm} | {m['correct']} | {m['accuracy']:.4f} ({lo:.4f}, {hi:.4f}) "
                     f"| {m['numeric_format_failure_rate']:.4f} | {m['truncation_rate']:.4f} "
                     f"| {m['mean_output_tokens']:.2f} |")
    lines += ["", f"D1 V0 reference under A: {report['V0_reference']}.",
              f"Secondary best of all three: {report['secondary_best_of_three']}.",
              "TASKS.md records a historical 7.43% model-card five-shot result with different "
              "prompts/decoding; a different number is not itself an error.",
              f"Large-gap template/extraction review flagged: {report['model_card_gap_review']}.",
              "Replay answers are excluded from all accuracy denominators."]
    atomic_write_text(directory / "baselines_val.md", "\n".join(lines) + "\n")
    ablation = ["# System-prompt ablation (validation only)", "", columns,
                "|---|---:|---|---:|---:|---:|"]
    for arm in ["V0_zero_A", "V0_zero_B"]:
        m = report["metrics"][arm]
        lo, hi = m["accuracy_wilson95"]
        ablation.append(f"| {arm} | {m['correct']} | {m['accuracy']:.4f} ({lo:.4f}, {hi:.4f}) "
                        f"| {m['numeric_format_failure_rate']:.4f} | {m['truncation_rate']:.4f} "
                        f"| {m['mean_output_tokens']:.2f} |")
    a = report["system_B_minus_A"]
    ablation += ["", f"Paired B minus A: {a['difference']:.6f};95% interval {a['ci95']}.",
                 "10,000 paired resamples;seed0. No noninferiority claim.",
                 f"D19 positive-lower-bound rule eligible: {a['B_adoption_eligible_by_D19']}.",
                 "Both humans must decide D19. Production system A remains unchanged."]
    atomic_write_text(directory / "system_prompt_ablation_val.md", "\n".join(ablation) + "\n")
    atomic_write_text(directory / "summary.json", json.dumps(report, indent=2) + "\n")
