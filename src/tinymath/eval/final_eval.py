"""Human-run final evaluation with immutable freeze checks and permanent attempts.

Coding-agent tests use explicit, separate synthetic Git repositories and injected
backends. Never run this module against the real held-out data as an agent.
"""

import copy
import hashlib
import importlib.metadata
import json
import math
import os
import platform
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from tinymath.data.loaders import load_split
from tinymath.eval.evaluator import GenResult, _fewshot, _validate_results, _versions
from tinymath.eval.prompts import build_messages, render
from tinymath.eval.scorer import score_item
from tinymath.eval.stats import wilson_ci
from tinymath.utils.config import config_hash, load_yaml, stage_leads_valid
from tinymath.utils.io import atomic_write_text, sha256_file, write_jsonl
from tinymath.utils.manifest import write_manifest
from tinymath.utils.runlog import RunLog
from tinymath.utils.seeds import set_all_seeds
from tinymath.utils.tokens import get_student_tokenizer

ROOT = Path(__file__).resolve().parents[3]
DATASETS = {
    "gsm8k_test": ("data/splits/gsm8k_test.jsonl", "gsm8k"),
    "math500": ("data/raw/math500.jsonl", "math500"),
    "param_test": ("data/param/param_test.jsonl", "param"),
}
SUBMISSION_CONFIGS = {
    "V0_zero_A": ("zero_shot", 0),
    "V0_five_A": ("zero_shot", 5),
    "V1_A": ("v1", 0),
    "V2": ("zero_shot", 0),
    "V3b": ("zero_shot", 0),
}
FEWSHOT_INPUTS = {
    "ids": "data/splits/fewshot_ids.json",
    "training": "data/splits/gsm8k_train.jsonl",
    "converter": "src/tinymath/data/gsm8k_convert.py",
}
CRITICAL_SOURCES = (
    "src/tinymath/eval/final_eval.py",
    "src/tinymath/eval/canonical_hf.py",
    "src/tinymath/eval/engine_agreement.py",
    "src/tinymath/eval/experimental_extraction.py",
    "src/tinymath/eval/format_pilot.py",
    "src/tinymath/utils/manifest.py",
    "src/tinymath/eval/scorer.py",
    "src/tinymath/eval/prompts.py",
    "src/tinymath/eval/generation.py",
    "src/tinymath/eval/evaluator.py",
    "src/tinymath/data/loaders.py",
    "src/tinymath/data/gsm8k_convert.py",
    "src/tinymath/eval/stats.py",
    "src/tinymath/utils/io.py",
    "src/tinymath/utils/runlog.py",
    "src/tinymath/utils/tokens.py",
    "src/tinymath/utils/config.py",
    "src/tinymath/utils/seeds.py",
)
INCIDENT = (
    " Record an incident in DECISIONS.md through human review, fix the cause, "
    "and rerun every affected configuration under the reviewed incident plan. "
    "Do not delete attempt locks or overwrite results to enable a rerun."
)


class FinalEvalRefused(PermissionError):
    """A frozen-input or authorization check failed before generation."""


class FinalEvalIncident(RuntimeError):
    """A previous/concurrent/failed attempt makes this run unsafe to repeat."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise FinalEvalRefused(message)


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    if result.returncode:
        raise FinalEvalRefused("Git freeze/source verification failed")
    return result.stdout.strip()


def _blob(root: Path, commit: str, relative: str) -> bytes:
    result = subprocess.run(
        ["git", "-C", str(root), "show", f"{commit}:{relative}"], capture_output=True
    )
    _require(result.returncode == 0, f"missing frozen Git artifact: {relative}")
    return result.stdout


def _safe_path(root: Path, relative: str, prefix: str) -> Path:
    _require(isinstance(relative, str), "artifact path must be a string")
    path = Path(relative)
    _require(
        not path.is_absolute()
        and ".." not in path.parts
        and path.parts
        and path.parts[0] == prefix,
        "artifact path escapes its declared directory",
    )
    current = root
    for part in path.parts:
        current = current / part
        _require(not current.is_symlink(), "symlinked frozen input refused")
    _require(current.resolve().is_relative_to(root.resolve()), "artifact path escapes repository")
    return current


def checkpoint_digest(path: Path) -> str:
    """Same portable directory digest convention as coordination handoffs."""
    _require(path.exists() and not path.is_symlink(), "checkpoint missing or symlinked")
    if path.is_file():
        return sha256_file(path)
    entries = sorted(path.rglob("*"))
    _require(not any(p.is_symlink() for p in entries), "checkpoint contains symlinks")
    files = [p for p in entries if p.is_file()]
    _require(bool(files), "checkpoint directory is empty")
    digest = hashlib.sha256()
    for item in files:
        digest.update(item.relative_to(path).as_posix().encode())
        digest.update(sha256_file(item).encode())
    return digest.hexdigest()


def validate_frozen_document(plan: dict) -> None:
    """Schema shared with the future T4.6 freeze builder; no gold data is opened."""
    _require(
        type(plan.get("schema_version")) is int and plan["schema_version"] in (1, 2),
        "unsupported frozen schema version",
    )
    _require(
        bool(re.fullmatch(r"[a-f0-9]{40}", plan.get("tokenizer_revision", ""))),
        "tokenizer must have a pinned revision",
    )
    datasets = plan.get("datasets", {})
    current_scope = plan["schema_version"] == 2
    expected_datasets = {"gsm8k_test"} if current_scope else set(DATASETS)
    _require(set(datasets) == expected_datasets, "freeze benchmark inventory differs")
    for name in expected_datasets:
        relative, _ = DATASETS[name]
        entry = datasets[name]
        _require(entry.get("path") == relative, "unexpected frozen dataset path")
        _require(
            bool(re.fullmatch(r"[a-f0-9]{64}", entry.get("sha256", ""))), "dataset SHA256 required"
        )
        _require(type(entry.get("rows")) is int and entry["rows"] > 0, "dataset row count required")
    configs = plan.get("configs")
    _require(isinstance(configs, list) and bool(configs), "frozen configs must be a nonempty list")
    ids = []
    for cfg in configs:
        _require(isinstance(cfg, dict), "config must be an object")
        identifier = cfg.get("config_id", "")
        _require(
            bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,149}", identifier)),
            "unsafe config identifier",
        )
        ids.append(identifier)
        _require(cfg.get("kind") in ("model_only", "system", "quantized"), "unknown config kind")
        _require(
            cfg.get("prompt_id") in ("zero_shot", "v1")
            and cfg.get("system") in ("default", "math"),
            "unknown frozen prompt",
        )
        _require(
            type(cfg.get("n_fewshot")) is int and cfg["n_fewshot"] in (0, 5),
            "frozen few-shot count must be 0 or 5",
        )
        _require(
            not cfg["n_fewshot"] or cfg["prompt_id"] == "zero_shot", "invalid five-shot prompt"
        )
        _require(
            bool(re.fullmatch(r"[a-f0-9]{40}", cfg.get("revision", ""))), "model revision required"
        )
        _require(
            bool(re.fullmatch(r"[a-f0-9]{40}", cfg.get("scorer_commit", ""))),
            "scorer commit required",
        )
        _require(
            bool(re.fullmatch(r"[a-f0-9]{64}", cfg.get("prompt_config_sha256", ""))),
            "prompt config hash required",
        )
        seeds = cfg.get("seeds")
        _require(
            isinstance(seeds, list)
            and bool(seeds)
            and all(type(s) is int and 0 <= s < 2**32 for s in seeds)
            and len(set(seeds)) == len(seeds),
            "invalid frozen seeds",
        )
        checkpoints = cfg.get("checkpoints", {})
        _require(set(checkpoints) == {str(seed) for seed in seeds}, "checkpoint seeds differ")
        for item in checkpoints.values():
            _require(
                isinstance(item.get("path"), str)
                and bool(re.fullmatch(r"[a-f0-9]{64}", item.get("sha256", ""))),
                "checkpoint path/hash required",
            )
        decoding = cfg.get("decoding", {})
        _require(
            set(decoding) == {"engine", "batch_size", "max_new_tokens", "temperature", "stop"},
            "decoding settings must be explicit",
        )
        _require(
            decoding["engine"] in ("hf", "vllm") and decoding["stop"] == "eos",
            "unsupported engine or stopping policy",
        )
        _require(
            type(decoding["max_new_tokens"]) is int and decoding["max_new_tokens"] == 512,
            "frozen output cap must be 512",
        )
        _require(
            type(decoding["batch_size"]) is int and decoding["batch_size"] > 0,
            "batch size must be positive",
        )
        temperature = decoding["temperature"]
        _require(
            type(temperature) in (int, float) and math.isfinite(temperature),
            "temperature must be finite",
        )
        _require(
            cfg["kind"] == "system" or temperature == 0, "model-only evaluation must be greedy"
        )
        if cfg["kind"] == "system":
            _require(
                isinstance(cfg.get("verifier"), dict)
                and bool(cfg["verifier"])
                and temperature >= 0,
                "system verifier/settings must be frozen",
            )
        if cfg["kind"] == "quantized":
            _require(
                isinstance(cfg.get("quantization"), str) and bool(cfg["quantization"]),
                "quantization format must be frozen",
            )
    _require(len(set(ids)) == len(ids), "duplicate frozen config identifiers")
    if current_scope:
        _require(datasets["gsm8k_test"]["rows"] == 1319, "locked GSM8K test row count differs")
        _require(set(ids) == set(SUBMISSION_CONFIGS), "freeze requires five exact models")
        for cfg in configs:
            identifier = cfg["config_id"]
            binding = cfg["checkpoints"]["0"] if cfg["seeds"] == [0] else {}
            _require(
                cfg["kind"] == "model_only" and cfg["seeds"] == [0]
                and cfg["system"] == "default"
                and cfg["revision"] == plan["tokenizer_revision"]
                and (cfg["prompt_id"], cfg["n_fewshot"]) == SUBMISSION_CONFIGS[identifier]
                and cfg["decoding"] == {
                    "engine": "hf", "batch_size": 4, "max_new_tokens": 512,
                    "temperature": 0, "stop": "eos",
                } and bool(binding),
                f"{identifier}: configuration differs from adopted submission protocol",
            )
        by_id = {cfg["config_id"]: cfg["checkpoints"]["0"] for cfg in configs}
        base = by_id["V0_zero_A"]
        _require(all(by_id[variant] == base for variant in ("V0_five_A", "V1_A")),
                 "prompting configurations require the same pinned original snapshot")
        for trained in ("V2", "V3b"):
            value = by_id[trained]
            parts = Path(value["path"]).parts
            _require(len(parts) >= 3 and parts[:2] == ("checkpoints", trained)
                     and value["sha256"] != base["sha256"],
                     "trained configuration requires its selected checkpoint")
        _require(by_id["V2"]["sha256"] != by_id["V3b"]["sha256"],
                 "trained checkpoint digests must be distinct")
    if any(cfg["n_fewshot"] for cfg in configs):
        inputs = plan.get("fewshot_inputs", {})
        _require(set(inputs) == set(FEWSHOT_INPUTS), "five-shot input pins required")
        for name, relative in FEWSHOT_INPUTS.items():
            entry = inputs[name]
            _require(isinstance(entry, dict), "invalid five-shot input pin")
            _require(entry.get("path") == relative, "unexpected five-shot input path")
            _require(
                bool(re.fullmatch(r"[a-f0-9]{64}", entry.get("sha256", ""))),
                "five-shot input SHA256 required",
            )


def _verify_fewshot_inputs(root: Path, plan: dict) -> None:
    for name, relative in FEWSHOT_INPUTS.items():
        path = _safe_path(root, relative, Path(relative).parts[0])
        _require(
            path.is_file() and sha256_file(path) == plan["fewshot_inputs"][name]["sha256"],
            f"five-shot input differs from freeze: {name}",
        )


AMENDMENT_AUTHORIZATION = "gates/state/GATE_D_D20_D21.json"
AMENDMENT_RECEIPT = "results/runs/t52-amended-t4-qualification.json"
QUALIFICATION_SCRIPT = "scripts/qualify_amended_final_runtime.py"
QUALIFICATION_CONFIGS = ("V0_zero_A", "V2", "V3b")


def _verify_amendment_authorization(root, freeze_commit, original, manifest):
    authorization = json.loads(_blob(root, freeze_commit, AMENDMENT_AUTHORIZATION))
    receipt_bytes = _blob(root, freeze_commit, AMENDMENT_RECEIPT)
    subject = authorization.get("subject", {})
    commit = subject.get("amendment_commit", "")
    _require(
        authorization.get("stage") == "FREEZE-D20-D21"
        and re.fullmatch("[0-9a-f]{40}", commit) is not None
        and subject == {
            "amendment_commit": commit,
            "original_freeze_commit": original,
            "manifest_sha256": hashlib.sha256(manifest).hexdigest(),
            "qualification_sha256": hashlib.sha256(receipt_bytes).hexdigest(),
        },
        "amendment authorization does not bind source, original freeze, manifest and receipt",
    )
    _require((root / "OWNERS.yaml").read_bytes() == _blob(root, freeze_commit, "OWNERS.yaml"),
             "amendment approval policy differs from replacement freeze")
    records = authorization.get("human_authorizations", {})
    _require(stage_leads_valid(root, records), "explicit amendment approval is missing")
    for lead, record in records.items():
        payload = {key: value for key, value in record.items() if key != "record_sha256"}
        _require(
            payload.get("human") == lead and payload.get("stage") == "FREEZE-D20-D21"
            and bool(str(payload.get("reference") or "").strip())
            and payload.get("subject_sha256") == config_hash(subject)
            and record.get("record_sha256") == config_hash(payload),
            "amendment human approval does not match the exact subject",
        )
    _git(root, "merge-base", "--is-ancestor", original, commit)
    _git(root, "merge-base", "--is-ancestor", commit, freeze_commit)
    for name in (*CRITICAL_SOURCES, QUALIFICATION_SCRIPT, "OWNERS.yaml"):
        _require(_blob(root, freeze_commit, name) == _blob(root, commit, name),
                 f"replacement freeze source differs from qualified amendment: {name}")

    receipt = json.loads(receipt_bytes)
    plan = json.loads(manifest)
    expected = {
        row["config_id"]: row["checkpoints"]["0"]["sha256"] for row in plan["configs"]
        if row["config_id"] in QUALIFICATION_CONFIGS
    }
    checks = receipt.get("checks", {})
    _require(
        receipt.get("status") == "pass"
        and receipt.get("amendment_commit") == commit
        and receipt.get("manifest_sha256") == subject["manifest_sha256"]
        and set(checks) == set(expected) == set(QUALIFICATION_CONFIGS)
        and all(
            checks[name].get("checkpoint_sha256") == digest
            and checks[name].get("prompts") == 4
            and checks[name].get("differences") == []
            and isinstance(checks[name].get("torch_compile_calls"), dict)
            and set(checks[name]["torch_compile_calls"]) == {"bridge", "direct"}
            and all(
                type(count) is int and count == 0
                for count in checks[name]["torch_compile_calls"].values()
            )
            for name, digest in expected.items()
        ),
        "amended qualification did not pass on all three frozen checkpoints",
    )


def _verified_config(root: Path, config_id: str, seed: int) -> tuple:
    frozen = root / "frozen_configs.json"
    _require(
        frozen.is_file() and not frozen.is_symlink(), "frozen_configs.json missing or symlinked"
    )
    tag = "freeze-d20-d21" if root.resolve() == ROOT.resolve() else "freeze"
    freeze_commit = _git(root, "rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}")
    if root.resolve() == ROOT.resolve():
        original = _git(root, "rev-parse", "--verify", "refs/tags/freeze^{commit}")
        _git(root, "merge-base", "--is-ancestor", original, freeze_commit)
        _require(
            frozen.read_bytes() == _blob(root, original, "frozen_configs.json"),
            "replacement freeze changed the original configuration bytes",
        )
        _verify_amendment_authorization(root, freeze_commit, original, frozen.read_bytes())
    _git(root, "merge-base", "--is-ancestor", freeze_commit, "HEAD")
    _require(
        frozen.read_bytes() == _blob(root, freeze_commit, "frozen_configs.json"),
        "frozen config bytes differ from the freeze tag",
    )
    for source in CRITICAL_SOURCES:
        _require(
            (root / source).read_bytes() == _blob(root, freeze_commit, source),
            f"critical evaluation source changed after freeze: {source}",
        )
    plan = json.loads(frozen.read_text())
    validate_frozen_document(plan)
    if root.resolve() == ROOT.resolve():
        decisions = _blob(root, freeze_commit, "DECISIONS.md").decode("utf-8")
        adopted = any(
            line.split("|")[4].strip() == "DECIDED"
            for line in decisions.splitlines()
            if line.startswith("| D22 |")
        )
        _require(
            (plan["schema_version"] == 2) == adopted,
            "freeze schema must match the scope adopted at the freeze commit",
        )
    _require(
        plan["tokenizer_revision"]
        == load_yaml(root / "configs/revisions.yaml")["models"]["student"]["sha"],
        "tokenizer revision differs from shared pin",
    )
    matches = [cfg for cfg in plan["configs"] if cfg["config_id"] == config_id]
    _require(len(matches) == 1, "config is not listed in the frozen plan")
    cfg = matches[0]
    _require(type(seed) is int and seed in cfg["seeds"], "seed is not frozen for this config")
    _git(root, "merge-base", "--is-ancestor", cfg["scorer_commit"], freeze_commit)
    _require(
        (root / "src/tinymath/eval/scorer.py").read_bytes()
        == _blob(root, cfg["scorer_commit"], "src/tinymath/eval/scorer.py"),
        "scorer differs from its frozen version",
    )
    _require(
        sha256_file(root / "configs/prompts.yaml") == cfg["prompt_config_sha256"],
        "prompt configuration differs from freeze",
    )
    if cfg["n_fewshot"]:
        _verify_fewshot_inputs(root, plan)
    checkpoint = _safe_path(root, cfg["checkpoints"][str(seed)]["path"], "checkpoints")
    _require(
        checkpoint_digest(checkpoint) == cfg["checkpoints"][str(seed)]["sha256"],
        "checkpoint hash differs from freeze",
    )
    return plan, cfg, checkpoint, sha256_file(frozen), freeze_commit


def _write_json(path: Path, value: dict) -> None:
    atomic_write_text(path, json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def _human_ready(cfg: dict) -> str:
    task = "T5.5" if cfg["kind"] == "model_only" else "T5.6"
    status = subprocess.run([sys.executable, str(ROOT / "scripts/coord/check_ready.py"), task])
    _require(status.returncode == 0, "human final task/gate/handoff readiness is not satisfied")
    import torch

    _require(torch.cuda.is_available(), "real final execution requires a human-provided CUDA GPU")
    return torch.cuda.get_device_name(0)


def _require_canonical_runtime() -> None:
    import torch

    from tinymath.eval.canonical_hf import SETTINGS

    actual = {"python": platform.python_version(), "cuda": torch.version.cuda}
    for package in ("torch", "transformers", "tokenizers", "numpy"):
        actual[package] = importlib.metadata.version(package)
    _require(
        torch.cuda.is_available() and torch.cuda.device_count() == 1,
        "canonical execution requires one visible CUDA device",
    )
    actual["gpu_name"] = torch.cuda.get_device_name(0)
    for field, value in actual.items():
        _require(value == SETTINGS[field], f"canonical runtime differs: {field}")


def _canonical_final_backend(root, plan, checkpoint):
    from transformers import AutoTokenizer

    from tinymath.eval import canonical_hf

    _require(
        plan["tokenizer_revision"] == canonical_hf.REVISION,
        "tokenizer revision differs from canonical pin",
    )
    base = next(cfg for cfg in plan["configs"] if cfg["config_id"] == "V0_zero_A")
    binding = base["checkpoints"]["0"]
    tokenizer_root = _safe_path(root, binding["path"], "checkpoints")
    _require(
        checkpoint_digest(tokenizer_root) == binding["sha256"],
        "canonical tokenizer snapshot differs from freeze",
    )
    tokenizer = AutoTokenizer.from_pretrained(
        tokenizer_root,
        local_files_only=True,
        trust_remote_code=False,
    )
    _require(
        tokenizer.eos_token_id == canonical_hf.SETTINGS["eos_token_id"],
        "rendering tokenizer EOS differs from canonical pin",
    )
    observed_runtime = []
    generate = canonical_hf.make_hf(
        {"settings": canonical_hf.SETTINGS},
        checkpoint,
        tokenizer_root,
        observed_runtime.append,
    )
    _require(len(observed_runtime) == 1, "canonical runtime receipt missing")
    runtime = observed_runtime[0]
    for field in (
        "gpu_name",
        "cuda",
        "python",
        "attention",
        "padding_side",
        "pad_token_id",
        "tf32_matmul",
        "cudnn_benchmark",
        "deterministic_algorithms",
    ):
        _require(
            runtime[field] == canonical_hf.SETTINGS[field],
            f"observed canonical runtime differs: {field}",
        )
    _require(
        runtime["tokenizer_eos_token_id"] == canonical_hf.SETTINGS["eos_token_id"],
        "observed canonical tokenizer EOS differs",
    )
    _require(runtime["dtype"] == "torch.float16", "observed canonical dtype differs")

    def adapter(prompts, params):
        _require(
            1 <= len(prompts) <= canonical_hf.SETTINGS["batch_size"]
            and params["max_new_tokens"] == canonical_hf.SETTINGS["max_new_tokens"]
            and params["temperature"] == 0
            and params["seed"] == 0
            and params["stop"] == "eos",
            "final batch differs from canonical decoding bounds",
        )
        items = [
            {
                "prompt": prompt,
                "input_token_ids": tokenizer.encode(
                    prompt,
                    add_special_tokens=False,
                ),
            }
            for prompt in prompts
        ]
        set_all_seeds(0)
        rows = generate(items)
        width = max(len(item["input_token_ids"]) for item in items)
        results = []
        for item, row in zip(items, rows, strict=True):
            _require(
                row["input_token_ids"] == item["input_token_ids"],
                "canonical observed input IDs differ",
            )
            canonical_hf.validate_mask(row, width)
            canonical_hf.validate_cache_capture(row["effective_generation"])
            results.append(
                GenResult(
                    row["raw_output"],
                    row["finish_reason"],
                    row["n_output_tokens"],
                )
            )
        return results

    return tokenizer, adapter, runtime


def run_final(
    config_id: str, seed: int, *, generate_fn=None, tokenizer=None, root: Path | None = None
) -> tuple[Path, Path]:
    """One permanent config/seed attempt over all benchmarks; never auto-resume.

    Non-project roots require both explicit generation and tokenizer injection.
    The real project root always enforces the human final-run readiness gate,
    including HO-05/HO-18 and Gate D, even when a trusted custom driver is passed.
    """
    root = ROOT if root is None else Path(root).resolve()
    _require(os.environ.get("TINYMATH_FINAL") == "1", "final-run environment opt-in missing")
    _require(
        Path(os.environ.get("TINYMATH_ROOT", ROOT)).resolve() == root.resolve(),
        "loader root and freeze root differ",
    )
    real = root.resolve() == ROOT.resolve()
    if not real:
        _require(
            generate_fn is not None and tokenizer is not None,
            "fixture roots require injected generation and tokenizer",
        )
    plan, cfg, checkpoint, frozen_hash, freeze_commit = _verified_config(root, config_id, seed)
    gpu_type = _human_ready(cfg) if real else None
    if real and plan["schema_version"] == 2:
        _require(
            generate_fn is None and tokenizer is None,
            "real schema 2 final requires the qualified canonical adapter",
        )
        _require_canonical_runtime()
    if generate_fn is None:
        _require(
            cfg["kind"] == "model_only",
            "V6/Q require their reviewed custom execution driver and frozen settings",
        )
    for entry in plan["datasets"].values():
        path = _safe_path(root, entry["path"], "data")
        _require(
            path.is_file() and sha256_file(path) == entry["sha256"], "frozen dataset hash differs"
        )
    group = "model_only" if cfg["kind"] == "model_only" else "system"
    locks = _safe_path(root, f"results/final/{group}/.locks", "results")
    locks.mkdir(parents=True, exist_ok=True)
    guard, journal_path = locks / f"{config_id}.guard", locks / f"{config_id}.lock.json"
    output = _safe_path(root, f"results/final/{group}/{config_id}/seed_{seed}", "results")
    _require(not journal_path.is_symlink(), "symlinked attempt journal refused")
    try:
        descriptor = os.open(guard, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as error:
        raise FinalEvalIncident("Concurrent or crash-left final lock exists." + INCIDENT) from error
    os.close(descriptor)
    try:
        journal = {"frozen_configs_sha256": frozen_hash, "attempts": {}}
        if journal_path.exists():
            journal = json.loads(journal_path.read_text())
            if journal.get("frozen_configs_sha256") != frozen_hash:
                raise FinalEvalIncident(
                    "Existing final lock belongs to a different freeze." + INCIDENT
                )
        if (
            str(seed) in journal["attempts"]
            or any(a.get("status") != "complete" for a in journal["attempts"].values())
            or (output.exists() and any(output.rglob("*")))
        ):
            raise FinalEvalIncident(
                "Final attempt/results already exist; rerun refused." + INCIDENT
            )
        attempt = {
            "status": "started",
            "seed": seed,
            "freeze_commit": freeze_commit,
            "started_at": datetime.now(timezone.utc).isoformat(),
        }
        journal["attempts"][str(seed)] = attempt
        _write_json(journal_path, journal)
        try:
            paths = _evaluate(
                root,
                plan,
                cfg,
                seed,
                checkpoint,
                output,
                frozen_hash,
                freeze_commit,
                generate_fn,
                tokenizer,
                gpu_type,
            )
            attempt.update(status="complete", finished_at=datetime.now(timezone.utc).isoformat())
            _write_json(journal_path, journal)
            return paths
        except BaseException as error:
            attempt.update(status="failed", error_type=type(error).__name__)
            _write_json(journal_path, journal)
            raise
    finally:
        guard.unlink()


def _evaluate(
    root,
    plan,
    cfg,
    seed,
    checkpoint,
    output,
    frozen_hash,
    freeze_commit,
    generate_fn,
    tokenizer,
    gpu_type,
):
    custom_generation = generate_fn is not None
    started = time.perf_counter()
    set_all_seeds(seed)
    canonical_runtime = None
    if generate_fn is None and plan["schema_version"] == 2:
        tokenizer, generate_fn, canonical_runtime = _canonical_final_backend(
            root,
            plan,
            checkpoint,
        )
    if tokenizer is None:
        tokenizer = get_student_tokenizer(plan["tokenizer_revision"])
    exemplars = None
    if cfg["n_fewshot"]:
        _verify_fewshot_inputs(root, plan)
        exemplars = _fewshot(root)
        _verify_fewshot_inputs(root, plan)
    if generate_fn is None:
        from tinymath.eval.generation import make_generator

        generate_fn = make_generator(
            SimpleNamespace(
                engine=cfg["decoding"]["engine"],
                model_path=str(checkpoint),
                revision=cfg["revision"],
                seed=seed,
            ),
            tokenizer,
            tokenizer_revision=plan["tokenizer_revision"],
        )
    predictions, summaries = [], {}
    for split, (_, benchmark) in DATASETS.items():
        if split not in plan["datasets"]:
            continue
        path = _safe_path(root, plan["datasets"][split]["path"], "data")
        _require(
            sha256_file(path) == plan["datasets"][split]["sha256"], "dataset changed before read"
        )
        rows = load_split(split, final=True)
        _require(
            sha256_file(path) == plan["datasets"][split]["sha256"], "dataset changed during read"
        )
        _require(len(rows) == plan["datasets"][split]["rows"], "final dataset row count differs")
        items = []
        for start in range(0, len(rows), cfg["decoding"]["batch_size"]):
            batch = rows[start : start + cfg["decoding"]["batch_size"]]
            prompts = [
                render(
                    tokenizer,
                    build_messages(
                        cfg["prompt_id"],
                        row["question"],
                        exemplars,
                        cfg["system"],
                    ),
                    cfg["system"],
                )
                for row in batch
            ]
            params = {
                **copy.deepcopy(cfg["decoding"]),
                "seed": seed,
                "frozen_config": copy.deepcopy(cfg),
                "checkpoint_path": str(checkpoint),
            }
            before = time.perf_counter()
            results = generate_fn(prompts, params)
            latency = (time.perf_counter() - before) / len(batch)
            _validate_results(results, len(batch), cfg["decoding"]["max_new_tokens"])
            for row, prompt, result in zip(batch, prompts, results):
                score = score_item(
                    result.text, row["gold_answer"], result.finish_reason, benchmark=benchmark
                )
                items.append(
                    {
                        "id": row["id"],
                        # Preserve review context while the human-authorized final
                        # loader is open; downstream analysis never rereads tests.
                        "question": row["question"],
                        "template_id": row.get("template_id"),
                        "benchmark": split,
                        "config_id": cfg["config_id"],
                        "seed": seed,
                        "raw_output": result.text,
                        "gold": row["gold_answer"],
                        "extracted_answer": score.extracted.answer,
                        "correct": score.correct,
                        "format_failure": score.format_failure,
                        "truncated": score.truncated,
                        "n_output_tokens": result.n_tokens,
                        "finish_reason": result.finish_reason,
                        "prompt_hash": hashlib.sha256(prompt.encode()).hexdigest(),
                        "latency_s": latency,
                    }
                )
        write_jsonl(output / f"{split}.jsonl", items)
        n, correct = len(items), sum(item["correct"] for item in items)
        summaries[split] = {
            "n": n,
            "accuracy": correct / n,
            "ci95": wilson_ci(correct, n),
            "format_failure_rate": sum(item["format_failure"] for item in items) / n,
            "truncation_rate": sum(item["truncated"] for item in items) / n,
            "mean_output_tokens": float(np.mean([item["n_output_tokens"] for item in items])),
            "median_output_tokens": float(np.median([item["n_output_tokens"] for item in items])),
            "p95_output_tokens": float(
                np.quantile([item["n_output_tokens"] for item in items], 0.95)
            ),
            "data_sha256": plan["datasets"][split]["sha256"],
            "predictions_sha256": sha256_file(output / f"{split}.jsonl"),
        }
        predictions.extend(items)
    # Detect input changes during generation before declaring the attempt complete.
    _verified_config(root, cfg["config_id"], seed)
    for entry in plan["datasets"].values():
        _require(
            sha256_file(root / entry["path"]) == entry["sha256"], "dataset changed during final run"
        )
    wall = time.perf_counter() - started
    run_id = f"final_{cfg['config_id']}_s{seed}"
    run_log = RunLog(
        config_id=cfg["config_id"],
        run_id=run_id,
        seed=seed,
        git_commit=_git(root, "rev-parse", "HEAD"),
        library_versions=_versions(),
        model_revisions={"model": cfg["revision"], "tokenizer": plan["tokenizer_revision"]},
        dataset_revisions={name: item["sha256"] for name, item in plan["datasets"].items()},
        data_manifest_hash=config_hash(plan["datasets"]),
        source_sample_count=len(predictions),
        unique_problem_count=len({(p["benchmark"], p["id"]) for p in predictions}),
        batch_size=cfg["decoding"]["batch_size"],
        max_length=cfg["decoding"]["max_new_tokens"],
        wall_time_s=wall,
        gpu_type=gpu_type,
        gpu_hours=wall / 3600 if gpu_type is not None else None,
        output_dir=str(output.relative_to(root)),
    )
    summary = {
        "phase": "final",
        "config_id": cfg["config_id"],
        "seed": seed,
        "frozen_configs_sha256": frozen_hash,
        "freeze_commit": freeze_commit,
        "scorer_commit": cfg["scorer_commit"],
        "frozen_config": cfg,
        "fewshot_inputs": plan["fewshot_inputs"] if cfg["n_fewshot"] else None,
        "checkpoint_sha256": cfg["checkpoints"][str(seed)]["sha256"],
        "data_manifest_hash": config_hash(plan["datasets"]),
        "data_manifest_hash_kind": "canonical_frozen_datasets_map",
        "datasets": summaries,
        "wall_time_s": wall,
        "generation_mode": (
            "fixture_injected"
            if gpu_type is None
            else "custom"
            if custom_generation
            else cfg["decoding"]["engine"]
        ),
    }
    if canonical_runtime is not None:
        summary["canonical_runtime"] = canonical_runtime
    _write_json(output / "summary.json", summary)
    run_log.write(root)
    write_manifest(output)
    return output, output / "summary.json"
