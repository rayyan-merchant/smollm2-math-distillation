"""Generation-only GPU task: approved prompts in, raw completions out; no gold."""

import argparse
import hashlib
import importlib.metadata
import json
import platform
import time
from pathlib import Path
from types import SimpleNamespace

from tinymath.eval.evaluator import _validate_results
from tinymath.eval.generation import make_generator
from tinymath.utils.io import atomic_write_text, sha256_file, write_jsonl
from tinymath.utils.seeds import set_all_seeds
from tinymath.utils.tokens import STUDENT_ID, get_student_tokenizer


def token_digest(ids):
    return hashlib.sha256(json.dumps(ids, separators=(",", ":")).encode()).hexdigest()


def validate_payload(payload):
    requests = payload["requests"]
    if len(requests) != 2 or {r["variant"] for r in requests} != {"v1", "five_shot"}:
        raise ValueError("only the two approved format probes are permitted")
    for request in requests:
        cfg = request["config"]
        if (
            cfg["model_path"] != STUDENT_ID
            or cfg["engine"] != "hf"
            or cfg["temperature"] != 0
            or cfg["max_new_tokens"] != 512
            or cfg["n_items"] != 20
            or cfg["split"] != "gsm8k_val"
            or cfg["system"] != "default"
            or cfg["seed"] != 0
        ):
            raise ValueError("unexpected approved probe settings")
        expected = ("v1", 0) if request["variant"] == "v1" else ("zero_shot", 5)
        if (cfg["prompt_id"], cfg["n_fewshot"]) != expected:
            raise ValueError("predeclared prompt variant differs")
        if not cfg["run_id"].startswith("format_probe_"):
            raise ValueError("probe must use a fresh diagnostic run ID")
        if len(request["items"]) != 20 or len({item["id"] for item in request["items"]}) != 20:
            raise ValueError("probe must contain the first 20 fixed validation IDs")
        for item in request["items"]:
            if set(item) != {"id", "prompt", "prompt_sha256", "token_ids_sha256"}:
                raise ValueError("only rendered prompts, IDs and hashes may cross to GPU")
            if hashlib.sha256(item["prompt"].encode()).hexdigest() != item["prompt_sha256"]:
                raise ValueError("prompt bytes differ")
    if [r["id"] for r in requests[0]["items"]] != [r["id"] for r in requests[1]["items"]]:
        raise ValueError("the probes must use identical validation IDs")


def main():
    import torch

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    payload = json.loads(args.input.read_text())
    validate_payload(payload)
    if not torch.cuda.is_available():
        raise RuntimeError("GPU not available; refusing CPU fallback")
    args.out.mkdir(parents=True, exist_ok=True)
    revision = payload["requests"][0]["config"]["revision"]
    tokenizer = get_student_tokenizer(revision)
    for request in payload["requests"]:
        if request["config"]["revision"] != revision:
            raise ValueError("probe model revisions differ")
        for item in request["items"]:
            ids = tokenizer.encode(item["prompt"], add_special_tokens=False)
            if token_digest(ids) != item["token_ids_sha256"]:
                raise ValueError("GPU tokenizer differs from locally verified token sequence")
    versions = {
        name: importlib.metadata.version(name)
        for name in ("torch", "transformers", "tokenizers", "numpy", "math-verify")
    }
    base = payload["requests"][0]["config"]
    set_all_seeds(base["seed"])
    load_started = time.perf_counter()
    generate = make_generator(SimpleNamespace(**base), tokenizer, tokenizer_revision=revision)
    model_load_seconds = time.perf_counter() - load_started
    receipt = {
        "status": "running",
        "input_sha256": sha256_file(args.input),
        "source_commit": payload["source_commit"],
        "config_source_commit": payload["config_source_commit"],
        "gpu_type": torch.cuda.get_device_name(0),
        "visible_gpu_count": torch.cuda.device_count(),
        "library_versions": versions,
        "python": platform.python_version(),
        "model_revision": revision,
        "model_load_seconds": model_load_seconds,
        "contains_validation_gold": False,
        "probes": {},
    }
    for request in payload["requests"]:
        cfg, records = request["config"], []
        set_all_seeds(cfg["seed"])
        started = time.perf_counter()
        for start in range(0, 20, cfg["batch_size"]):
            items = request["items"][start : start + cfg["batch_size"]]
            before = time.perf_counter()
            results = generate(
                [r["prompt"] for r in items],
                {"seed": cfg["seed"], "max_new_tokens": 512, "temperature": 0.0},
            )
            latency = (time.perf_counter() - before) / len(items)
            _validate_results(results, len(items), 512)
            for item, result in zip(items, results):
                records.append(
                    {
                        "id": item["id"],
                        "prompt_hash": item["prompt_sha256"],
                        "raw_output": result.text,
                        "finish_reason": result.finish_reason,
                        "n_output_tokens": result.n_tokens,
                        "latency_s": latency,
                    }
                )
        output = args.out / request["variant"] / "predictions.jsonl"
        write_jsonl(output, records)
        receipt["probes"][request["variant"]] = {
            "run_id": cfg["run_id"],
            "n": len(records),
            "generation_seconds": time.perf_counter() - started,
            "predictions_sha256": sha256_file(output),
            "nonempty": sum(bool(r["raw_output"].strip()) for r in records),
            "truncated": sum(r["finish_reason"] == "length" for r in records),
            "config": cfg,
        }
        atomic_write_text(args.out / "generation.json", json.dumps(receipt, indent=2) + "\n")
    receipt["status"] = "passed"
    atomic_write_text(args.out / "generation.json", json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2), flush=True)


if __name__ == "__main__":
    main()
