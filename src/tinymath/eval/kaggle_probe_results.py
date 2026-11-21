"""Verify completed remote generation and score locally; gold never crosses to GPU."""

import hashlib
import json
import math
import zipfile
from pathlib import Path

from tinymath.eval.evaluator import GenResult, _validate_results
from tinymath.eval.scorer import score_item
from tinymath.eval.stats import wilson_ci
from tinymath.utils.config import config_hash
from tinymath.utils.io import sha256_file


def verify_and_score(
    output: Path, staging: Path, validation_rows: list[dict], *, terminal_status: str
) -> tuple[dict, dict]:
    if terminal_status.rsplit(".", 1)[-1].upper() != "COMPLETE":
        raise ValueError("only completed Kaggle jobs can be accepted")
    submissions = json.loads((staging / "submission.json").read_text())
    requests = json.loads((staging / "request.json").read_text())
    if sha256_file(staging / "payload.zip") != submissions["payload_sha256"]:
        raise ValueError("local approved payload changed")
    with zipfile.ZipFile(staging / "payload.zip") as package:
        lock = package.read("repo/envs/train.txt").decode()
    pins = {
        line.split("==", 1)[0].lower().replace("_", "-"): line.split("==", 1)[1]
        for line in lock.splitlines()
        if "==" in line
    }
    receipt_files = list(output.rglob("receipt.json"))
    generation_files = list(output.rglob("generation.json"))
    if len(receipt_files) != 1 or len(generation_files) != 1:
        raise ValueError("missing or ambiguous remote receipts")
    receipt = json.loads(receipt_files[0].read_text())
    generation = json.loads(generation_files[0].read_text())
    if receipt["status"] != "passed" or generation["status"] != "passed":
        raise ValueError("remote task did not pass")
    for field in ("worker_sha256", "payload_sha256"):
        if receipt[field] != submissions[field]:
            raise ValueError("remote worker/payload identity differs from submission")
    if generation["input_sha256"] != sha256_file(staging / "request.json"):
        raise ValueError("remote generation input differs from approved prompts")
    if (
        generation["source_commit"] != submissions["source_commit"]
        or generation["config_source_commit"] != submissions["config_source_commit"]
    ):
        raise ValueError("remote source revision differs")
    for name, observed in generation["library_versions"].items():
        if pins.get(name.lower().replace("_", "-")) != observed:
            raise ValueError("generation versions differ from original lock")
    if "T4" not in generation["gpu_type"]:
        raise ValueError("unexpected GPU hardware")
    if len(validation_rows) != 20:
        raise ValueError("exact locked 20-item selection required")
    all_predictions, summaries = {}, {}
    for request in requests["requests"]:
        variant, cfg = request["variant"], request["config"]
        file = generation_files[0].parent / variant / "predictions.jsonl"
        original = generation["probes"][variant]
        if original["run_id"] != cfg["run_id"] or original["config"] != cfg:
            raise ValueError("remote config differs from approved request")
        if sha256_file(file) != original["predictions_sha256"]:
            raise ValueError("remote prediction bytes differ from receipt")
        rows = [json.loads(line) for line in file.read_text().splitlines()]
        expected_ids = [item["id"] for item in request["items"]]
        if (
            [r["id"] for r in rows] != expected_ids
            or expected_ids != [r["id"] for r in validation_rows]
            or original["n"] != 20
        ):
            raise ValueError("remote validation IDs/count differ")
        predictions = []
        for local, prompt, row in zip(validation_rows, request["items"], rows):
            if row["prompt_hash"] != prompt["prompt_sha256"]:
                raise ValueError("remote prompt hash differs")
            result = GenResult(row["raw_output"], row["finish_reason"], row["n_output_tokens"])
            _validate_results([result], 1, 512)
            score = score_item(result.text, local["gold_answer"], result.finish_reason)
            predictions.append(
                {
                    **row,
                    "config_id": cfg["config_id"],
                    "run_id": cfg["run_id"],
                    "gold": local["gold_answer"],
                    "extracted_answer": score.extracted.answer,
                    "correct": score.correct,
                    "format_failure": score.format_failure,
                    "truncated": score.truncated,
                }
            )
        correct = sum(p["correct"] for p in predictions)
        failure = sum(p["format_failure"] for p in predictions)
        truncated = sum(p["truncated"] for p in predictions)
        if truncated != original["truncated"]:
            raise ValueError("remote truncation count differs")
        if not all(math.isfinite(p["latency_s"]) and p["latency_s"] >= 0 for p in predictions):
            raise ValueError("invalid remote generation timings")
        summaries[variant] = {
            "n": 20,
            "correct": correct,
            "accuracy": correct / 20,
            "ci95": wilson_ci(correct, 20),
            "format_failures": failure,
            "format_failure_rate": failure / 20,
            "truncated": truncated,
            "truncation_rate": truncated / 20,
            "nonempty": sum(bool(p["raw_output"].strip()) for p in predictions),
            "generation_seconds": original["generation_seconds"],
            "raw_predictions_sha256": original["predictions_sha256"],
            "config": cfg,
            "config_hash": config_hash(cfg),
            "generation_mode": "kaggle_remote_hf",
            "local_gold_scoring": True,
        }
        all_predictions[variant] = predictions
    report = {
        "phase": "T2.5_format_diagnostic",
        "formal_T2_6_acceptance": False,
        "notebook": submissions["kernel"],
        "version": submissions["submitted_version"],
        "terminal_status": terminal_status,
        "private": True,
        "submission": submissions,
        "receipt_sha256": sha256_file(receipt_files[0]),
        "generation_receipt_sha256": sha256_file(generation_files[0]),
        "gpu_type": generation["gpu_type"],
        "generation_library_versions": generation["library_versions"],
        "worker_elapsed_seconds": receipt["elapsed_seconds"],
        "probes": summaries,
        "validation_gold_uploaded": False,
        "verification": [
            "submission/worker/payload/source identity",
            "rendered prompt byte hashes",
            "GPU tokenizer token-ID hashes (enforced by sealed worker)",
            "remote prediction hashes, 20 IDs and finish/token contracts",
            "local scoring against unchanged locked validation gold",
        ],
        "limitations": [
            "20 items per variant, not full-validation baselines or engine agreement",
            "worker wall time excludes provider startup/cleanup; not billed GPU time",
            "original zero-shot evidence and scorer are unchanged",
        ],
    }
    # Hashes are explicit for any later artifact transfer; no raw text/gold in report.
    report["local_scoring_source_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    return report, all_predictions
