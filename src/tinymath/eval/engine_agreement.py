"""T2.6: fixed validation prompts, generation-only receipts, strict agreement."""

import hashlib
import importlib.metadata
import json
import os
import platform
import time
from dataclasses import asdict, replace
from pathlib import Path

from tinymath.eval.evaluator import EvalConfig, _validate_results
from tinymath.eval.scorer import _numeric_value, extract_answer, normalize_answer
from tinymath.utils.io import atomic_write_text, sha256_file, write_jsonl

N_ITEMS = 100
THRESHOLD = 0.97


def digest_json(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def validate_request(request):
    if set(request) != {"source_commit", "config", "items", "source_hashes"}:
        raise ValueError("Unexpected agreement request schema")
    cfg = EvalConfig(**request["config"])
    if (cfg.split, cfg.prompt_id, cfg.n_fewshot, cfg.system, cfg.n_items, cfg.seed) != (
        "gsm8k_val", "zero_shot", 0, "default", N_ITEMS, 0
    ):
        raise ValueError("Agreement must use the fixed 100-item zero-shot validation contract")
    if len(request["items"]) != N_ITEMS or len({r["id"] for r in request["items"]}) != N_ITEMS:
        raise ValueError("Agreement needs 100 unique ordered IDs")
    for row in request["items"]:
        if set(row) != {"id", "prompt", "prompt_sha256", "token_ids_sha256"}:
            raise ValueError("Only IDs, rendered prompts and hashes may enter the GPU packet")
        if hashlib.sha256(row["prompt"].encode()).hexdigest() != row["prompt_sha256"]:
            raise ValueError("Prompt hash mismatch")
    return cfg


def configure_engine_process(engine):
    """CUDA workers must spawn; fork can inherit an initialized CUDA driver."""
    if engine not in ("hf", "vllm"):
        raise ValueError("Unknown generation engine")
    if engine == "vllm":
        os.environ["VLLM_WORKER_MULTIPROC_METHOD"] = "spawn"


def generate_engine(request, engine, output):
    """Run one real engine without receiving validation answers or test data."""
    configure_engine_process(engine)
    import torch

    from tinymath.eval.generation import make_generator
    from tinymath.utils.seeds import set_all_seeds
    from tinymath.utils.tokens import STUDENT_ID, get_student_tokenizer

    base = validate_request(request)
    if engine not in ("hf", "vllm") or not torch.cuda.is_available():
        raise ValueError("A real CUDA engine is required")
    if base.model_path != STUDENT_ID:
        raise ValueError("Agreement must use the pinned student")
    cfg = replace(base, engine=engine)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    tokenizer = get_student_tokenizer(cfg.revision)
    for row in request["items"]:
        tokens = tokenizer.encode(row["prompt"], add_special_tokens=False)
        # Same token digest convention as the earlier GPU probes.
        digest = hashlib.sha256(json.dumps(tokens, separators=(",", ":")).encode()).hexdigest()
        if digest != row["token_ids_sha256"]:
            raise ValueError("GPU tokenizer differs from approved input")
    set_all_seeds(cfg.seed)
    started = time.perf_counter()
    generate = make_generator(cfg, tokenizer, tokenizer_revision=cfg.revision)
    records = []
    for start in range(0, N_ITEMS, cfg.batch_size):
        items = request["items"][start:start + cfg.batch_size]
        results = generate([r["prompt"] for r in items], {
            "seed": cfg.seed, "max_new_tokens": cfg.max_new_tokens, "temperature": 0.0,
        })
        _validate_results(results, len(items), cfg.max_new_tokens)
        for item, result in zip(items, results):
            records.append({
                "id": item["id"], "prompt_hash": item["prompt_sha256"],
                "raw_output": result.text, "finish_reason": result.finish_reason,
                "n_output_tokens": result.n_tokens,
            })
    write_jsonl(output / "predictions.jsonl", records)
    versions = {}
    for name in ("torch", "transformers", "tokenizers", "numpy", "math-verify", "vllm"):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            pass
    receipt = {
        "status": "passed", "engine": engine, "n": len(records), "config": asdict(cfg),
        "request_sha256": digest_json(request), "source_commit": request["source_commit"],
        "predictions_sha256": sha256_file(output / "predictions.jsonl"),
        "gpu_type": torch.cuda.get_device_name(0), "versions": versions,
        "python": platform.python_version(), "elapsed_seconds": time.perf_counter() - started,
        "contains_gold": False,
    }
    atomic_write_text(output / "receipt.json", json.dumps(receipt, sort_keys=True, indent=2) + "\n")


def strict_numeric_extraction(text):
    """Guard the real extractor without new markers or fallback to earlier boxes.

    Return normalized text for the existing identical-extraction comparison,
    not a Fraction equality/tolerance comparison. Reuse the GSM8K scorer's
    numeric grammar; never evaluate model expressions or search unmarked text.
    """
    answer = extract_answer(text).answer
    if answer is None:
        return None
    normalized = normalize_answer(answer)
    return normalized if _numeric_value(normalized) is not None else None


def compare_rows(expected_items, hf_rows, vllm_rows):
    """Missing or nonnumeric extractions always disagree, even on both sides."""
    ids = [r["id"] for r in expected_items]
    if len(ids) != N_ITEMS or len(set(ids)) != N_ITEMS:
        raise ValueError("Expected exactly 100 unique IDs")
    if [r["id"] for r in hf_rows] != [r["id"] for r in vllm_rows]:
        raise ValueError("HF/vLLM row IDs must align before pairing")
    missing = {"hf": [], "vllm": []}
    invalid = {"hf": [], "vllm": []}
    for engine, rows in (("hf", hf_rows), ("vllm", vllm_rows)):
        if [r["id"] for r in rows] != ids:
            raise ValueError("Prediction IDs must match the fixed order")
        if any(r["prompt_hash"] != e["prompt_sha256"] for r, e in zip(rows, expected_items)):
            raise ValueError("Engine prompt hashes differ")
        if any(not isinstance(r["raw_output"], str) for r in rows):
            raise ValueError("Prediction output must be text")
    disagreements = []
    for left, right in zip(hf_rows, vllm_rows):
        a = strict_numeric_extraction(left["raw_output"])
        b = strict_numeric_extraction(right["raw_output"])
        for engine, row, answer in (("hf", left, a), ("vllm", right, b)):
            if answer is None and extract_answer(row["raw_output"]).answer is not None:
                invalid[engine].append(row["id"])
        if not a:
            missing["hf"].append(left["id"])
        if not b:
            missing["vllm"].append(right["id"])
        if not a or not b or a != b:
            disagreements.append(left["id"])
    agreeing = N_ITEMS - len(disagreements)
    return {
        "n": N_ITEMS, "agreeing": agreeing, "agreement": agreeing / N_ITEMS,
        "threshold": THRESHOLD, "passed": agreeing >= 97,
        "disagreeing_ids": disagreements, "missing_extraction_ids": missing,
        "invalid_numeric_extraction_ids": invalid,
        "comparison": "identical normalized numeric extractions; missing/invalid never agrees",
    }


def compare_outputs(request, hf_directory, vllm_directory):
    base = validate_request(request)
    inputs, hashes = {}, {}
    for engine, directory in (("hf", hf_directory), ("vllm", vllm_directory)):
        directory = Path(directory)
        receipt = json.loads((directory / "receipt.json").read_text())
        path = directory / "predictions.jsonl"
        if (receipt["status"], receipt["engine"], receipt["n"], receipt["request_sha256"]) != (
            "passed", engine, N_ITEMS, digest_json(request)
        ):
            raise ValueError("Generation receipt differs from request")
        if receipt["config"] != asdict(replace(base, engine=engine)):
            raise ValueError("Engine configurations differ")
        if receipt["predictions_sha256"] != sha256_file(path):
            raise ValueError("Prediction file hash differs")
        inputs[engine] = [json.loads(line) for line in path.read_text().splitlines()]
        hashes[engine] = {"predictions_sha256": sha256_file(path),
                          "receipt_sha256": sha256_file(directory / "receipt.json")}
    report = compare_rows(request["items"], inputs["hf"], inputs["vllm"])
    return {**report, "source_commit": request["source_commit"],
            "request_sha256": digest_json(request), "inputs": hashes}
