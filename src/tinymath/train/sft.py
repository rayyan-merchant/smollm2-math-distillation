"""Completion-only SFT preparation and the guarded training entry point."""

import importlib.util
import json
import os
import re
import subprocess
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from importlib.metadata import version
from pathlib import Path
from typing import Any

from tinymath.utils.config import config_hash, load_yaml
from tinymath.utils.io import atomic_write_text, read_jsonl, sha256_file
from tinymath.utils.manifest import write_manifest
from tinymath.utils.runlog import RunLog
from tinymath.utils.seeds import set_all_seeds

POOL_HANDOFFS = {"V2": "HO-12", "V3a": "HO-13", "V4a": "HO-13",
                 "V3b": "HO-14", "V4b": "HO-14"}
POOL_DIRS = {"V2": "human", "V3a": "omi2", "V4a": "omi2", "V3b": "qwen3", "V4b": "qwen3"}
POOL_ROLES = {"V2": "human", "V3a": "raw", "V4a": "verified",
              "V3b": "raw", "V4b": "verified"}


@dataclass(frozen=True)
class EncodedExample:
    input_ids: list[int]
    labels: list[int]
    prompt_tokens: int

    @property
    def completion_tokens(self) -> int:
        return len(self.input_ids) - self.prompt_tokens


def encode_example(
    row: dict[str, Any], tokenizer: Any, *, build_messages: Callable,
    render: Callable, system: str = "default", max_length: int = 1024,
) -> EncodedExample:
    """Use the shared render API, mask its exact token prefix, and retain EOS.

    Injected prompt functions support fixture tests before the harness handoff.
    The training entry point supplies tinymath.eval.prompts directly.
    """
    question, completion = row.get("problem"), row.get("solution")
    if any(not isinstance(text, str) or not text.strip() for text in (question, completion)):
        raise ValueError("training rows require nonempty problem and solution strings")
    if type(max_length) is not int or max_length < 2:
        raise ValueError("max_length must be an integer of at least two")
    eos = tokenizer.eos_token_id
    if type(eos) is not int:
        raise ValueError("tokenizer requires an integer EOS token id")
    messages = build_messages("zero_shot", question, system=system)
    prefix = render(tokenizer, messages, system=system)
    full = render(tokenizer, messages, system=system, completion=completion)
    if not full.startswith(prefix):
        raise ValueError("training render differs from the evaluation prefix")
    prompt_ids = list(tokenizer.encode(prefix, add_special_tokens=False))
    ids = list(tokenizer.encode(full, add_special_tokens=False))
    if not prompt_ids or ids[:len(prompt_ids)] != prompt_ids:
        raise ValueError("tokenization changes the prompt/completion boundary")
    # ChatML appends a newline after EOS. Keep the native EOS and remove only
    # template whitespace following it, so the final supervised token is EOS.
    tail = ids[len(prompt_ids):]
    if eos not in tail:
        raise ValueError("rendered completion is missing the native end-of-turn token")
    end = len(prompt_ids) + tail.index(eos) + 1
    suffix = tokenizer.decode(ids[end:], skip_special_tokens=False)
    if suffix.strip():
        raise ValueError("unexpected text after the completion end-of-turn token")
    ids = ids[:end]
    if len(ids) > max_length:
        raise ValueError(
            f"example exceeds max_length ({len(ids)} > {max_length}); truncation refused",
        )
    if len(ids) <= len(prompt_ids) + 1:
        raise ValueError("completion must contain tokens before EOS")
    return EncodedExample(ids, [-100] * len(prompt_ids) + ids[len(prompt_ids):], len(prompt_ids))


def collate_examples(examples: Sequence[EncodedExample], pad_token_id: int) -> dict:
    """Right-pad by position, including when the pad token equals EOS."""
    if not examples:
        raise ValueError("cannot collate an empty batch")
    if type(pad_token_id) is not int or pad_token_id < 0:
        raise ValueError("pad_token_id must be a nonnegative integer")
    width = max(len(example.input_ids) for example in examples)
    batch: dict[str, list[list[int]]] = {"input_ids": [], "attention_mask": [], "labels": []}
    for example in examples:
        if len(example.input_ids) != len(example.labels):
            raise ValueError("input and label lengths differ")
        padding = width - len(example.input_ids)
        batch["input_ids"].append(example.input_ids + [pad_token_id] * padding)
        batch["attention_mask"].append([1] * len(example.input_ids) + [0] * padding)
        batch["labels"].append(example.labels + [-100] * padding)
    return batch


class CompletionCollator:
    def __init__(self, pad_token_id: int):
        self.pad_token_id = pad_token_id

    def __call__(self, examples: list[EncodedExample]) -> dict:
        import torch

        return {
            key: torch.tensor(value, dtype=torch.long)
            for key, value in collate_examples(examples, self.pad_token_id).items()
        }


def validate_config(config: dict) -> dict:
    """Validate the conservative D6 configuration before any model or data I/O."""
    expected = {
        "schema_version": 1, "epochs": 2, "max_length": 1024,
        "effective_batch_size": 32, "warmup_ratio": 0.03, "weight_decay": 0.01,
        "max_grad_norm": 1.0,
    }
    for key, value in expected.items():
        if type(config.get(key)) is not type(value) or config[key] != value:
            raise ValueError(f"{key} must match D6 ({value})")
    if config.get("config_id") not in ("V2", "V3a", "V4a", "V3b", "V4b"):
        raise ValueError("unknown training config_id")
    if config.get("system") not in ("default", "math"):
        raise ValueError("system must be default or math")
    lr = config.get("learning_rate")
    if type(lr) is not float or lr not in (1e-5, 2e-5, 5e-5):
        raise ValueError("learning_rate must be in the current D6 grid")
    micro = config.get("micro_batch_size")
    if type(micro) is not int or micro < 1 or 32 % micro:
        raise ValueError("micro_batch_size must divide the effective batch of 32")
    if not isinstance(config.get("data_path"), str) or not config["data_path"]:
        raise ValueError("data_path is required")
    return config


def validate_student_pin(revisions: dict) -> dict:
    student = revisions.get("models", {}).get("student", {})
    if student.get("id") != "HuggingFaceTB/SmolLM2-360M-Instruct" or not re.fullmatch(
        r"[a-f0-9]{40}", str(student.get("sha", "")),
    ):
        raise ValueError("student requires its configured ID and full commit SHA")
    return student


def training_arguments(config: dict, out: Path, seed: int, *, bf16: bool, mode: str) -> dict:
    arguments = {
        "output_dir": str(out), "learning_rate": config["learning_rate"],
        "num_train_epochs": config["epochs"], "max_steps": {"dry-run": 20, "overfit": 200}.get(
            mode, -1,
        ),
        "per_device_train_batch_size": config["micro_batch_size"],
        "gradient_accumulation_steps": 32 // config["micro_batch_size"],
        "lr_scheduler_type": "cosine", "warmup_steps": config["warmup_ratio"],
        "optim": "adamw_torch", "weight_decay": config["weight_decay"],
        "max_grad_norm": config["max_grad_norm"], "bf16": bf16, "fp16": not bf16,
        "gradient_checkpointing": True, "use_cache": False,
        "save_strategy": "epoch", "save_only_model": False,
        "seed": seed, "data_seed": seed, "dataloader_num_workers": 0,
        "remove_unused_columns": False, "report_to": "none", "push_to_hub": False,
        "logging_steps": 1,
    }
    if mode != "train":
        arguments.update(
            save_strategy="steps", save_steps=arguments["max_steps"], save_total_limit=1,
        )
    return arguments


def validate_system_policy(root: Path, config: dict) -> None:
    for line in (root / "DECISIONS.md").read_text(encoding="utf-8").splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) >= 4 and cells[0] == "D3" and cells[3] == "DECIDED":
            selected = re.match(r"([AB])\b", cells[2])
            if selected:
                expected = {"A": "default", "B": "math"}[selected[1]]
                if config["system"] != expected:
                    raise ValueError(f"system must match the adopted D3 policy ({expected})")
                return
    raise ValueError("D3 must explicitly identify the adopted system A or B")


def require_training_ready(root: Path, config: dict, mode: str) -> None:
    """Check real-run prerequisites before reading pools or loading model weights."""
    spec = importlib.util.spec_from_file_location(
        "sft_coordination", root / "scripts/coord/common.py",
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("coordination module unavailable")
    coordination = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(coordination)
    coordination.ROOT = root
    problems = coordination.unmet_conditions("T4.1", "rayyan", "finish")
    if mode == "train":
        problems.extend(coordination.handoff_unmet(POOL_HANDOFFS[config["config_id"]], "rayyan"))
    if problems:
        raise RuntimeError("Training prerequisites unmet:\n" + "\n".join(p[0] for p in problems))
    validate_system_policy(root, config)


def read_pool(root: Path, config: dict) -> tuple[list[dict], dict, str]:
    selected = config.get("pool_binding")
    if not isinstance(selected, dict) or (
        selected.get("config_id") != config["config_id"]
        or selected.get("role") != POOL_ROLES[config["config_id"]]
        or selected.get("data_path") != config["data_path"]
    ):
        raise ValueError(
            "bind this config to its exact human/raw/verified artifact from the pool card",
        )
    card = root / "reports/pools" / f"{POOL_DIRS[config['config_id']]}_card.md"
    if selected.get("card_sha256") != sha256_file(card):
        raise ValueError("pool binding differs from the reviewed pool card")
    pool = (root / "data/pools" / POOL_DIRS[config["config_id"]]).resolve()
    path = (root / config["data_path"]).resolve()
    if not path.is_relative_to(pool) or path.suffix != ".jsonl":
        raise ValueError("data_path must be a JSONL file inside the config's approved pool")
    manifest_path = pool / "MANIFEST.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    relative = path.relative_to(pool).as_posix()
    entries = [item for item in manifest["files"] if item["path"] == relative]
    if len(entries) != 1:
        raise ValueError("training input must occur exactly once in its pool manifest")
    record = entries[0]
    if selected.get("data_sha256") != record["sha256"]:
        raise ValueError("pool binding differs from the manifested training file")
    if record["sha256"] != sha256_file(path) or record["size"] != path.stat().st_size:
        raise ValueError("training input differs from its pool manifest")
    rows = list(read_jsonl(path))
    if not rows or len(rows) != record["rows"]:
        raise ValueError("training input is empty or has a different row count")
    ids = [row.get("id") for row in rows]
    if any(not isinstance(i, str) or not i for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("training example IDs must be unique nonempty strings")
    if any(not isinstance(row.get("problem_id"), str) or not row["problem_id"] for row in rows):
        raise ValueError("each training row needs a problem_id")
    if POOL_ROLES[config["config_id"]] == "verified" and any(
        row.get("verified") is not True for row in rows
    ):
        raise ValueError("verified training config contains a row without verified=True")
    return rows, manifest, sha256_file(manifest_path)


def execution_source_hashes(root: Path) -> dict[str, str]:
    paths = [*sorted((root / "src/tinymath").rglob("*.py")),
             *sorted((root / "scripts/coord").glob("*.py")), root / "scripts/train_sft.py"]
    return {path.relative_to(root).as_posix(): sha256_file(path) for path in paths}


@contextmanager
def exclusive_output(out: Path) -> Iterator[None]:
    out.parent.mkdir(parents=True, exist_ok=True)
    lock = out.parent / f".{out.name}.training.lock"
    fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        os.close(fd)
        yield
    finally:
        lock.unlink()


def bind_output(out: Path, binding: dict, resume: Path | None) -> None:
    binding_path = out / "run_inputs.json"
    if binding_path.exists():
        if json.loads(binding_path.read_text(encoding="utf-8")) != binding:
            raise ValueError("output directory belongs to different run inputs")
        if (
            resume is None and not (out / "result.json").exists()
            and any(path.name != "run_inputs.json" for path in out.iterdir())
        ):
            raise ValueError("unfinished run requires an explicit --resume checkpoint")
    elif resume is not None or (out.exists() and any(out.iterdir())):
        raise ValueError("existing output has no matching run input record")
    else:
        atomic_write_text(binding_path, json.dumps(binding, sort_keys=True, indent=2) + "\n")
    if resume is not None:
        if (
            resume.resolve().parent != out.resolve()
            or not (resume / "trainer_state.json").is_file()
        ):
            raise ValueError("resume must identify a Trainer checkpoint in this run directory")
        saved = json.loads((resume / "run_inputs.json").read_text(encoding="utf-8"))
        if saved != binding:
            raise ValueError("checkpoint provenance differs from the current run")
        manifest = json.loads((resume / "MANIFEST.json").read_text(encoding="utf-8"))
        for item in manifest["files"]:
            path = (resume / item["path"]).resolve()
            if not path.is_relative_to(resume.resolve()) or not path.is_file():
                raise ValueError("invalid checkpoint manifest path")
            if sha256_file(path) != item["sha256"] or path.stat().st_size != item["size"]:
                raise ValueError("checkpoint file differs from its manifest")


def run_training(
    config_path: Path, *, root: Path, seed: int = 0, out: Path | None = None,
    mode: str = "train", resume: Path | None = None,
) -> Path:
    config = validate_config(load_yaml(config_path))
    if (
        mode not in ("train", "dry-run", "overfit")
        or type(seed) is not int or seed not in (0, 1, 2)
    ):
        raise ValueError("mode must be train/dry-run/overfit and seed must be 0, 1 or 2")
    require_training_ready(root, config, mode)
    revisions = load_yaml(root / "configs/revisions.yaml")
    validate_student_pin(revisions)
    if mode == "train":
        rows, manifest, manifest_hash = read_pool(root, config)
    else:
        rows = [
            {"id": f"fixture_{i}", "problem_id": f"fixture_{i}",
             "problem": f"What is {i} plus one?",
             "solution": f"The final answer is \\boxed{{{i+1}}}."}
            for i in range(10)
        ]
        manifest = {"synthetic_acceptance_rows": rows}
        manifest_hash = config_hash(manifest)
    library_versions = {name: version(name) for name in ("torch", "transformers", "accelerate")}
    run_id = f"{config['config_id']}_lr{config['learning_rate']:g}_s{seed}"
    if mode != "train":
        run_id += f"_{mode}"
    out = out or root / "checkpoints" / run_id
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    binding = {
        "config": config, "config_hash": config_hash(config), "seed": seed, "mode": mode,
        "git_commit": commit, "revisions": revisions, "data_manifest_hash": manifest_hash,
        "prompt_config_hash": sha256_file(root / "configs/prompts.yaml"),
        "library_versions": library_versions,
        "source_hashes": execution_source_hashes(root),
    }
    with exclusive_output(out):
        bind_output(out, binding, resume)
        result_path = out / "result.json"
        if result_path.exists():
            previous = json.loads(result_path.read_text(encoding="utf-8"))
            RunLog(**previous["runlog"]).write(root)
            return result_path
        return _train(config, root, out, seed, mode, resume, rows, manifest, binding, run_id)


def _train(
    config: dict, root: Path, out: Path, seed: int, mode: str, resume: Path | None,
    rows: list[dict], manifest: dict, binding: dict, run_id: str,
) -> Path:
    started = time.monotonic()
    import torch
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        Trainer,
        TrainerCallback,
        TrainingArguments,
    )

    from tinymath.eval.prompts import build_messages, render

    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
        raise RuntimeError("Select one visible CUDA GPU using CUDA_VISIBLE_DEVICES")
    if int(os.environ.get("WORLD_SIZE", "1")) != 1:
        raise RuntimeError("This entry point requires one training process")
    set_all_seeds(seed)
    student = binding["revisions"]["models"]["student"]
    tokenizer = AutoTokenizer.from_pretrained(
        student["id"], revision=student["sha"], trust_remote_code=False,
    )
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    dataset = [encode_example(
        row, tokenizer, build_messages=build_messages, render=render,
        system=config["system"], max_length=config["max_length"],
    ) for row in rows]
    bf16 = torch.cuda.is_bf16_supported()
    model = AutoModelForCausalLM.from_pretrained(
        student["id"], revision=student["sha"], trust_remote_code=False,
        dtype=torch.bfloat16 if bf16 else torch.float32,
    )
    model.config.use_cache = False
    args = TrainingArguments(**training_arguments(config, out, seed, bf16=bf16, mode=mode))
    prior = {} if resume is None else json.loads(
        (resume / "training_evidence.json").read_text(encoding="utf-8"),
    )

    class CountingTrainer(Trainer):
        trained_completion_tokens = int(prior.get("trained_completion_tokens", 0))

        def training_step(self, model, inputs, *args, **kwargs):
            tokens = int((inputs["labels"] != -100).sum().item())
            loss = super().training_step(model, inputs, *args, **kwargs)
            self.trained_completion_tokens += tokens
            return loss

    def evidence() -> dict:
        return {
            "trained_completion_tokens": trainer.trained_completion_tokens,
            "wall_time_s": prior.get("wall_time_s", 0) + time.monotonic() - started,
        }

    class CheckpointEvidence(TrainerCallback):
        def on_save(self, args, state, control, **kwargs):
            path = Path(args.output_dir) / f"checkpoint-{state.global_step}"
            atomic_write_text(path / "run_inputs.json", json.dumps(binding, sort_keys=True) + "\n")
            atomic_write_text(
                path / "data_manifest.json", json.dumps(manifest, sort_keys=True) + "\n",
            )
            atomic_write_text(path / "training_evidence.json", json.dumps(evidence()) + "\n")
            write_manifest(path)

    trainer = CountingTrainer(
        model=model, args=args, train_dataset=dataset,
        data_collator=CompletionCollator(tokenizer.pad_token_id), processing_class=tokenizer,
        callbacks=[CheckpointEvidence()],
    )
    trained = trainer.train(resume_from_checkpoint=str(resume) if resume else None)
    measured = evidence()
    log = RunLog(
        config_id=config["config_id"], run_id=run_id, seed=seed, git_commit=binding["git_commit"],
        library_versions=binding["library_versions"],
        model_revisions={student["id"]: student["sha"]},
        dataset_revisions={item["id"]: item["sha"]
                           for item in binding["revisions"]["datasets"].values()},
        data_manifest_hash=binding["data_manifest_hash"], source_sample_count=len(rows),
        unique_problem_count=len({row["problem_id"] for row in rows}),
        trained_tokens=measured["trained_completion_tokens"], lr=config["learning_rate"],
        batch_size=32, epochs=config["epochs"] if mode == "train" else None,
        max_length=config["max_length"], gpu_type=torch.cuda.get_device_name(0),
        gpu_hours=measured["wall_time_s"] / 3600, wall_time_s=measured["wall_time_s"],
        output_dir=str(out),
    )
    result = {
        "mode": mode, "training_metrics": trained.metrics, "runlog": asdict(log),
        "loss_history": [entry for entry in trainer.state.log_history if "loss" in entry],
    }
    path = out / "result.json"
    atomic_write_text(path, json.dumps(result, sort_keys=True, indent=2) + "\n")
    log.write(root)
    return path
