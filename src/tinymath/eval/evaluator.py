"""Validation-only evaluation with injectable generation and resumable evidence."""

import hashlib
import importlib.metadata
import json
import math
import os
import re
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np

from tinymath.data.loaders import load_split
from tinymath.eval.prompts import build_messages, prompt_config, render
from tinymath.eval.scorer import score_item
from tinymath.eval.stats import wilson_ci
from tinymath.utils.config import config_hash, load_yaml
from tinymath.utils.io import atomic_write_text, sha256_file, write_jsonl
from tinymath.utils.manifest import write_manifest
from tinymath.utils.runlog import RunLog
from tinymath.utils.seeds import set_all_seeds
from tinymath.utils.tokens import STUDENT_ID, get_student_tokenizer

ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class EvalConfig:
    run_id: str
    config_id: str
    model_path: str
    revision: str
    prompt_id: str
    split: str
    n_fewshot: int
    max_new_tokens: int = 512
    temperature: float = 0.0
    engine: str = "vllm"
    batch_size: int = 8
    n_items: int | None = None
    seed: int = 0
    system: str = "default"

    def __post_init__(self) -> None:
        for name in ("run_id", "config_id"):
            if not isinstance(getattr(self, name), str) or not re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9_.-]{0,199}", getattr(self, name),
            ):
                raise ValueError(f"{name} must be a safe identifier")
        if self.split not in ("gsm8k_train", "gsm8k_val", "param_dev"):
            raise PermissionError("evaluator permits training/validation/dev splits only")
        if not isinstance(self.model_path, str) or not self.model_path.strip():
            raise ValueError("model_path must be nonempty")
        if not isinstance(self.revision, str) or not re.fullmatch(r"[a-f0-9]{40}", self.revision):
            raise ValueError("revision must be a pinned model SHA")
        if self.prompt_id not in ("zero_shot", "v1") or self.system not in ("default", "math"):
            raise ValueError("unknown prompt or system")
        if type(self.n_fewshot) is not int or self.n_fewshot not in (0, 5):
            raise ValueError("n_fewshot must be 0 or 5")
        if self.n_fewshot and self.prompt_id != "zero_shot":
            raise ValueError("five-shot requires zero_shot")
        if type(self.max_new_tokens) is not int or self.max_new_tokens != 512:
            raise ValueError("project decoding requires max_new_tokens=512")
        if isinstance(self.temperature, bool) or self.temperature != 0.0:
            raise ValueError("project evaluation requires greedy temperature=0")
        if self.engine not in ("vllm", "hf"):
            raise ValueError("engine must be vllm or hf")
        for name in ("batch_size", "n_items"):
            value = getattr(self, name)
            if name == "n_items" and value is None:
                continue
            if type(value) is not int or value <= 0:
                raise ValueError(f"{name} must be a positive integer")
        if type(self.seed) is not int or not 0 <= self.seed < 2**32:
            raise ValueError("seed must be an integer in [0, 2**32)")


@dataclass(frozen=True)
class GenResult:
    text: str
    finish_reason: str
    n_tokens: int


def _root() -> Path:
    return Path(os.environ.get("TINYMATH_ROOT", ROOT))


def _fewshot(root: Path) -> list[dict[str, str]]:
    # Conversion is Riya's producer API, not a second implementation here.
    try:
        from tinymath.data.gsm8k_convert import convert_solution
    except ModuleNotFoundError as error:
        if error.name != "tinymath.data.gsm8k_convert":
            raise
        raise RuntimeError("five-shot requires Riya's T3.1 convert_solution") from error
    ids = json.loads((root / "data/splits/fewshot_ids.json").read_text())
    if not isinstance(ids, list) or len(ids) != 5 or len(set(ids)) != 5:
        raise ValueError("five unique locked exemplar IDs required")
    training = {row["id"]: row for row in load_split("gsm8k_train")}
    examples = []
    for item_id in ids:
        row = training[item_id]
        source = row["solution"].rstrip() + "\n#### " + row["gold_answer"]
        examples.append({
            "id": item_id, "question": row["question"], "solution": convert_solution(source),
        })
    return examples


def _versions() -> dict[str, str]:
    versions = {}
    for name in ("numpy", "transformers", "torch", "vllm", "math-verify"):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            pass
    return versions


def _json(path: Path, value: Any) -> None:
    atomic_write_text(path, json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def _validate_results(results: Any, count: int, maximum: int) -> None:
    if not isinstance(results, list) or len(results) != count:
        raise ValueError("generation must return exactly one ordered result per prompt")
    for result in results:
        if not isinstance(result, GenResult) or not isinstance(result.text, str):
            raise ValueError("generation must return GenResult records with text")
        if result.finish_reason not in ("stop", "length"):
            raise ValueError("generation finish reason must be stop or length")
        if type(result.n_tokens) is not int or not 0 <= result.n_tokens <= maximum:
            raise ValueError("invalid output-token count")
        if result.finish_reason == "length" and result.n_tokens != maximum:
            raise ValueError("length finish must reach the configured token cap")


def run_eval(cfg: EvalConfig, generate_fn=None, *, tokenizer=None) -> tuple[Path, Path]:
    """Evaluate locally; injection never loads weights or calls a real engine.

    Each complete batch is checkpointed atomically. Retries with identical
    provenance resume it; completed runs verify prediction hashes and repair the
    RunLog index idempotently. A changed config/data/code context is refused.
    """
    root = _root()
    rows = load_split(cfg.split)
    if cfg.n_items is not None:
        if cfg.n_items > len(rows):
            raise ValueError("n_items exceeds available split rows")
        rows = rows[:cfg.n_items]
    if not rows:
        raise ValueError("cannot evaluate an empty split")
    revisions = load_yaml(root / "configs/revisions.yaml")
    student = revisions["models"]["student"]
    if cfg.model_path == STUDENT_ID and cfg.revision != student["sha"]:
        raise ValueError("base model revision differs from the shared student pin")
    manifest = root / ("data/param/MANIFEST.json" if cfg.split == "param_dev"
                       else "data/splits/MANIFEST.json")
    data_hash = sha256_file(manifest)
    # Check the selected local file against its published manifest before use.
    filename = f"{cfg.split}.jsonl"
    entries = json.loads(manifest.read_text())["files"]
    expected = next((entry for entry in entries if entry["path"] == filename), None)
    if expected is None or sha256_file(manifest.parent / filename) != expected["sha256"]:
        raise ValueError("selected split does not match its manifest")
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout.strip()
    prompt_settings = prompt_config()
    if (prompt_settings["model_id"] != STUDENT_ID
            or prompt_settings["model_revision"] != student["sha"]):
        raise ValueError("prompt tokenizer pin differs from shared student revision")
    context = {
        "config": asdict(cfg), "data_manifest_hash": data_hash,
        "prompt_config_hash": config_hash(prompt_settings), "git_commit": commit,
        "source_hashes": {p.name: sha256_file(p) for p in
                          (Path(__file__), Path(__file__).with_name("generation.py"))},
        "model_revisions": {"model": cfg.revision, "tokenizer": student["sha"]},
        "dataset_revisions": {k: v["sha"] for k, v in revisions["datasets"].items()},
        "generation_mode": "injected" if generate_fn is not None else cfg.engine,
        "library_versions": _versions(),
    }
    if generate_fn is None:
        import torch

        if not torch.cuda.is_available():
            raise RuntimeError("real engine evaluation requires a human-provided CUDA GPU")
        context["gpu_type"] = torch.cuda.get_device_name(0)
    fingerprint = config_hash(context)
    output = root / "results/predictions" / cfg.run_id
    output.mkdir(parents=True, exist_ok=True)
    lock = output.parent / f".{cfg.run_id}.lock"
    try:
        descriptor = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as error:
        raise RuntimeError("evaluation lock exists; inspect interrupted/concurrent run") from error
    try:
        os.close(descriptor)
        return _run_locked(cfg, rows, root, output, context, fingerprint, generate_fn, tokenizer)
    finally:
        lock.unlink()


def _run_locked(cfg, rows, root, output, context, fingerprint, generate_fn, tokenizer):
    predictions_path, summary_path = output / "predictions.jsonl", output / "summary.json"
    checkpoint_path = output / "checkpoint.json"
    if summary_path.exists():
        summary = json.loads(summary_path.read_text())
        if summary.get("context_hash") != fingerprint:
            raise ValueError("run_id already has different provenance")
        if sha256_file(predictions_path) != summary["predictions_sha256"]:
            raise ValueError("completed predictions were modified")
        RunLog(**summary["run_log"]).write(root)
        write_manifest(output)
        return predictions_path, summary_path
    if predictions_path.exists() and not checkpoint_path.exists():
        raise ValueError("orphaned predictions without checkpoint; inspect before reusing run_id")
    checkpoint = {"context_hash": fingerprint, "predictions": [], "wall_time_s": 0.0}
    if checkpoint_path.exists():
        checkpoint = json.loads(checkpoint_path.read_text())
        if checkpoint.get("context_hash") != fingerprint:
            raise ValueError("checkpoint has different provenance")
    if (not isinstance(checkpoint.get("wall_time_s"), (int, float))
            or not math.isfinite(checkpoint["wall_time_s"]) or checkpoint["wall_time_s"] < 0):
        raise ValueError("invalid checkpoint wall time")
    predictions = checkpoint["predictions"]
    if len(predictions) > len(rows) or [p["id"] for p in predictions] != [
        row["id"] for row in rows[:len(predictions)]
    ]:
        raise ValueError("checkpoint item order differs from the selected split")
    started = time.perf_counter()
    set_all_seeds(cfg.seed)
    if tokenizer is None:
        tokenizer = get_student_tokenizer(context["model_revisions"]["tokenizer"])
    exemplars = _fewshot(root) if cfg.n_fewshot else None
    params = {"temperature": 0.0, "max_new_tokens": 512, "seed": cfg.seed}
    if generate_fn is None and len(predictions) < len(rows):
        from tinymath.eval.generation import make_generator

        generate_fn = make_generator(
            cfg, tokenizer, tokenizer_revision=context["model_revisions"]["tokenizer"],
        )
    previous_wall = checkpoint["wall_time_s"]
    for start in range(len(predictions), len(rows), cfg.batch_size):
        batch = rows[start:start + cfg.batch_size]
        texts = [render(tokenizer, build_messages(
            cfg.prompt_id, row["question"], exemplars, cfg.system,
        ), cfg.system) for row in batch]
        batch_started = time.perf_counter()
        results = generate_fn(texts, dict(params))
        latency = (time.perf_counter() - batch_started) / len(batch)
        _validate_results(results, len(batch), cfg.max_new_tokens)
        batch_predictions = []
        for row, text, result in zip(batch, texts, results):
            score = score_item(result.text, row["gold_answer"], result.finish_reason,
                               benchmark="param" if cfg.split == "param_dev" else "gsm8k")
            batch_predictions.append({
                "id": row["id"], "config_id": cfg.config_id, "run_id": cfg.run_id,
                "prompt_hash": hashlib.sha256(text.encode()).hexdigest(),
                "raw_output": result.text, "extracted_answer": score.extracted.answer,
                "gold": row["gold_answer"], "correct": score.correct,
                "format_failure": score.format_failure, "truncated": score.truncated,
                "n_output_tokens": result.n_tokens, "latency_s": latency,
                "finish_reason": result.finish_reason,
            })
        predictions.extend(batch_predictions)
        checkpoint.update(predictions=predictions,
                          wall_time_s=previous_wall + time.perf_counter() - started)
        _json(checkpoint_path, checkpoint)
    n = len(predictions)
    accuracy = sum(p["correct"] for p in predictions) / n
    tokens = [p["n_output_tokens"] for p in predictions]
    wall = checkpoint["wall_time_s"]
    run_log = asdict(RunLog(
        config_id=cfg.config_id, run_id=cfg.run_id, seed=cfg.seed,
        git_commit=context["git_commit"], library_versions=context["library_versions"],
        model_revisions=context["model_revisions"],
        dataset_revisions=context["dataset_revisions"],
        data_manifest_hash=context["data_manifest_hash"], source_sample_count=n,
        unique_problem_count=len({row["id"] for row in rows}), batch_size=cfg.batch_size,
        max_length=cfg.max_new_tokens, wall_time_s=wall,
        gpu_type=context.get("gpu_type"),
        gpu_hours=wall / 3600 if "gpu_type" in context else None,
        validation_metrics=[{"accuracy": accuracy}], output_dir=str(output.relative_to(root)),
    ))
    write_jsonl(predictions_path, predictions)
    summary = {
        "n": n, "accuracy": accuracy, "ci95": wilson_ci(sum(p["correct"] for p in predictions), n),
        "format_failure_rate": sum(p["format_failure"] for p in predictions) / n,
        "truncation_rate": sum(p["truncated"] for p in predictions) / n,
        "mean_output_tokens": float(np.mean(tokens)),
        "median_output_tokens": float(np.median(tokens)),
        "p95_output_tokens": float(np.quantile(tokens, .95)), "wall_time_s": wall,
        "config_hash": config_hash(asdict(cfg)),
        "data_manifest_hash": context["data_manifest_hash"],
        "context_hash": fingerprint, "provenance": context,
        "predictions_sha256": sha256_file(predictions_path), "run_log": run_log,
        "latency_definition": "batch generation wall time divided by batch item count",
    }
    _json(summary_path, summary)
    RunLog(**run_log).write(root)
    write_manifest(output)
    return predictions_path, summary_path
