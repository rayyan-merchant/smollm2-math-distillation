"""Run one predeclared validation comparison on a shared candidate stream."""

import hashlib
import json
import time
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from tinymath.agent.loop import (
    Candidate,
    Config,
    GenerationFailure,
    compare_saved_candidates,
    majority_vote_batch,
)
from tinymath.agent.runtime import prepare_production_backend
from tinymath.eval import final_eval
from tinymath.eval.scorer import is_correct
from tinymath.eval.stats import paired_bootstrap, wilson_ci
from tinymath.utils.io import atomic_write_text, read_jsonl, sha256_file

PROTOCOL = "configs/agent/v6_validation.json"
DRIVER = "src/tinymath/agent/v6_hf.py"
SYNTHETIC = (
    "What is 2 + 3?",
    "A bag has four red balls and six blue balls. How many balls?",
    "What is nine minus two?",
    "Three cartons contain four eggs each. Count the eggs.",
)


def validation_rows(root):
    protocol = json.loads((root / PROTOCOL).read_bytes())
    source = root / "data/splits/gsm8k_val.jsonl"
    if sha256_file(source) != protocol["split_sha256"]:
        raise ValueError("locked validation split differs")
    rows = {row["id"]: row for row in read_jsonl(source)}
    if len(rows) != 500:
        raise ValueError("expected 500 distinct locked validation IDs")
    ids = sorted(rows, key=lambda i: (hashlib.sha256(f"0:{i}".encode()).hexdigest(), i))[:100]
    if ids != protocol["ids"]:
        raise ValueError("predeclared validation IDs differ")
    return [rows[i] for i in ids]


def summarize(comparison, gold, *, score=is_correct):
    if not comparison or len(comparison) != len(gold):
        raise ValueError("one reference per shared stream required")
    outcomes = {key: [] for key in ("greedy", "majority", "v6")}
    confusion = Counter()
    failures = Counter()
    budget = {key: Counter() for key in outcomes}
    physical = Counter()
    for row, reference in zip(comparison, gold, strict=True):
        v6, majority = row["v6"], row["majority"]
        pairs = (
            ("greedy", row["greedy_answer"], 1, majority.trace[0]["n_tokens"]),
            ("majority", majority.answer, majority.n_candidates, majority.total_tokens),
            ("v6", v6.answer, v6.n_candidates, v6.total_tokens),
        )
        for name, answer, n, tokens in pairs:
            correct = score(answer, reference)
            outcomes[name].append(correct)
            budget[name].update(candidates=n, generated_tokens=tokens)
            if not correct:
                category = "missing_answer" if answer is None else "incorrect_answer"
                failures[f"{name}:{category}"] += 1
        for trace in majority.trace:
            correct = score(trace["answer"], reference)
            confusion[
                ("true_" if trace["passed"] == correct else "false_")
                + ("positive" if trace["passed"] else "negative")
            ] += 1
            if trace["finish_reason"] == "length":
                failures["candidate:truncated"] += 1
            for check, verdict in trace["checks"].items():
                if not verdict["passed"]:
                    failures[f"verifier:{check}"] += 1
        failures[f"v6_method:{v6.method}"] += 1
        physical.update(
            candidates=row["physical_n_candidates"],
            generated_tokens=row["physical_generated_tokens"],
        )
    n = len(gold)
    paired = {}
    for baseline in ("greedy", "majority"):
        delta, interval = paired_bootstrap(outcomes["v6"], outcomes[baseline], seed=0)
        paired[baseline] = {"v6_minus_baseline": delta, "ci95": interval}
    tp = confusion["true_positive"]
    fp = confusion["false_positive"]
    fn = confusion["false_negative"]
    return {
        "n": n,
        "methods": {
            method: {
                "accuracy": sum(correct) / n,
                "correct": sum(correct),
                "wilson95": wilson_ci(sum(correct), n),
                "mean_candidates": budget[method]["candidates"] / n,
                "mean_generated_tokens": budget[method]["generated_tokens"] / n,
            }
            for method, correct in outcomes.items()
        },
        "paired": paired,
        "verifier": {
            **{
                key: confusion[key]
                for key in (
                    "true_positive",
                    "false_positive",
                    "false_negative",
                    "true_negative",
                )
            },
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
        },
        "failure_categories": dict(failures),
        "physical": dict(physical),
        "v6_consumption_is_algorithmic_prefix_only": True,
    }


def run_shared(root, cfg, envelope, output, runtime_receipt):
    from tinymath.agent.v6_hf import build_sampling_backend

    protocol = json.loads((root / PROTOCOL).read_bytes())
    qualification = envelope["purpose"] == "synthetic_qualification"
    n = len(SYNTHETIC) if qualification else len(protocol["ids"])
    cap = 600 if qualification else 5400
    driver_hash = sha256_file(root / DRIVER)
    if (
        not isinstance(cfg, Config)
        or cfg.manifest() != protocol["policy"]
        or envelope["driver_source_sha256"] != driver_hash
        or envelope["max_questions"] != n
        or envelope["max_generated_tokens"] != n * 5 * 512
        or not 0 < envelope["max_wall_seconds"] <= cap
        or sha256_file(runtime_receipt) != envelope["runtime_receipt_sha256"]
    ):
        raise PermissionError("shared stage differs from predeclared policy, receipt or limits")
    checked = json.loads(runtime_receipt.read_bytes())
    if qualification:
        if checked.get("status") != "pass" or "V2" not in checked.get("checks", {}):
            raise PermissionError("successful D20/D21 model runtime receipt required")
    elif (
        checked.get("status") != "synthetic_sampling_pass"
        or checked.get("driver_source_sha256") != driver_hash
        or checked.get("checkpoint_sha256") != envelope["checkpoint_sha256"]
        or checked.get("source_commit") != envelope["source_commit"]
        or checked.get("physical_candidates") != len(SYNTHETIC) * 5
    ):
        raise PermissionError("exact synthetic sampling qualification required first")

    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()

    def write(name, data):
        atomic_write_text(output / name, json.dumps(data, indent=2, allow_nan=False) + "\n")

    write("attempt.json", {"status": "started", "purpose": envelope["purpose"]})
    backend_object = None

    def questions(_):
        if qualification:
            return SYNTHETIC
        return [row["question"] for row in validation_rows(root)]

    def backend(_, __):
        nonlocal backend_object
        _, config, _, _, _ = final_eval._verified_config(root, "V2", 0)
        if config["checkpoints"]["0"]["sha256"] != envelope["checkpoint_sha256"]:
            raise PermissionError("V2 checkpoint differs from reviewed request")
        if (
            qualification
            and checked["checks"]["V2"]["checkpoint_sha256"] != envelope["checkpoint_sha256"]
        ):
            raise PermissionError("canonical receipt binds a different V2 checkpoint")
        backend_object = build_sampling_backend(root)
        return backend_object

    try:
        prompts, prepared = prepare_production_backend(questions, backend, cfg, envelope, root=root)
        generated = majority_vote_batch(prompts, prepared, cfg)
        streams = [
            [Candidate(row["text"], row["finish_reason"], row["n_tokens"]) for row in item.trace]
            for item in generated
        ]
        write(
            "candidates.json",
            {
                "ids": list(range(n)) if qualification else protocol["ids"],
                "candidates": [[asdict(item) for item in stream] for stream in streams],
            },
        )
        report = {
            "status": "synthetic_sampling_pass" if qualification else "complete",
            "source_commit": envelope["source_commit"],
            "driver_source_sha256": driver_hash,
            "checkpoint_sha256": envelope["checkpoint_sha256"],
            "physical_candidates": n * 5,
            "physical_input_tokens": backend_object.input_tokens,
            "physical_padded_input_tokens": backend_object.padded_input_tokens,
            "physical_generated_tokens": sum(c.n_tokens for stream in streams for c in stream),
            "wall_seconds": time.monotonic() - started,
        }
        if not qualification:
            comparison = compare_saved_candidates(prompts, streams, cfg, reuse_declared=True)
            # Correctness is scored only after the verifier decisions are fixed.
            gold = [row["gold_answer"] for row in validation_rows(root)]
            report["metrics"] = summarize(comparison, gold)
        write("summary.json", report)
        write("attempt.json", {"status": "complete"})
    except Exception as error:
        if isinstance(error, GenerationFailure):
            write(
                "partial.json",
                {"traces": error.partial_traces, "attempted_indices": error.attempted_indices},
            )
        write("attempt.json", {"status": "failed", "error": type(error).__name__})
        raise
