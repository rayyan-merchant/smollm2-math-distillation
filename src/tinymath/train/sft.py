"""CPU-testable SFT preparation; production execution is coordination-gated."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from tinymath.utils.config import config_hash, load_yaml
from tinymath.utils.io import atomic_write_text, read_jsonl, sha256_file

ROOT = Path(__file__).resolve().parents[3]
VARIANTS = ("V2", "V3a", "V4a", "V3b", "V4b")
DEFAULTS = {
    "schema_version": 1,
    "epochs": 2,
    "max_length": 1024,
    "effective_batch_size": 32,
    "learning_rates": [2e-5],
    "optimizer": "adamw_torch",
    "lr_scheduler_type": "cosine",
    "warmup_ratio": 0.03,
    "max_grad_norm": 1.0,
    "weight_decay": 0.01,
    "packing": False,
    "fine_tuning": "full",
}


def validate_config(config, *, epoch_study=False):
    """Verify the fixed production configuration or the explicit five-epoch study."""
    expected = {**DEFAULTS, "epochs": 5} if epoch_study else DEFAULTS
    if config_hash(config) != config_hash(expected):
        raise ValueError("training config differs from approved D6 defaults")
    return config


def prepare_example(row, tokenizer, *, build_messages_fn, render_fn, max_length=1024):
    """Use supplied renderer; fail rather than truncate or guess a token boundary.

    Fixture injection is permitted before HO-07. The real backend supplies only
    the shared HO-07 functions, after readiness. Native trailing whitespace after
    end-of-turn is omitted so the actual EOS is the final supervised token.
    """
    if any(
        not isinstance(row.get(k), str) or not row[k].strip() for k in ("id", "problem", "solution")
    ):
        raise ValueError("training row requires nonempty id, problem and solution")
    if type(max_length) is not int or max_length < 1:
        raise ValueError("max length must be positive")
    messages = build_messages_fn(row["problem"], system="default")
    prefix = render_fn(tokenizer, messages, system="default")
    full = render_fn(tokenizer, messages, system="default", completion=row["solution"])
    if not full.startswith(prefix):
        raise ValueError("training text differs from evaluation prefix")
    prompt_ids = tokenizer.encode(prefix, add_special_tokens=False)
    full_ids = tokenizer.encode(full.rstrip(), add_special_tokens=False)
    eos = tokenizer.eos_token_id
    if type(eos) is not int or not full_ids or full_ids[-1] != eos:
        raise ValueError("native end-of-turn token must end the completion")
    n = len(prompt_ids)
    if not n or len(full_ids) <= n or full_ids[:n] != prompt_ids:
        raise ValueError("training/evaluation token prefix boundary differs")
    if eos in full_ids[n:-1]:
        raise ValueError("embedded end-of-turn token in completion")
    if len(full_ids) > max_length:
        raise ValueError("sequence exceeds max length; no truncation is permitted")
    completion_count = len(tokenizer.encode(row["solution"], add_special_tokens=False))
    if "n_completion_tokens" in row and (
        type(row["n_completion_tokens"]) is not int
        or row["n_completion_tokens"] != completion_count
    ):
        raise ValueError("pool completion token count differs from pinned tokenizer")
    return {
        "input_ids": full_ids,
        "labels": [-100] * n + full_ids[n:],
        "attention_mask": [1] * len(full_ids),
        "prompt_tokens": n,
        "completion_text_tokens": completion_count,
        "supervised_tokens": len(full_ids) - n,
    }


def collate_examples(examples, *, pad_token_id):
    """Right-pad by sequence length, never by token equality (EOS may equal PAD)."""
    if not examples or type(pad_token_id) is not int or pad_token_id < 0:
        raise ValueError("nonempty batch and valid padding token required")
    if any(
        not e["input_ids"]
        or len(e["input_ids"]) != len(e["labels"])
        or len(e["attention_mask"]) != len(e["labels"])
        for e in examples
    ):
        raise ValueError("inconsistent training example lengths")
    if any(not any(label != -100 for label in e["labels"]) for e in examples):
        raise ValueError("every example must contain supervised completion tokens")
    width = max(len(e["input_ids"]) for e in examples)
    batch = {"input_ids": [], "labels": [], "attention_mask": []}
    for e in examples:
        padding = width - len(e["input_ids"])
        batch["input_ids"].append(e["input_ids"] + [pad_token_id] * padding)
        batch["labels"].append(e["labels"] + [-100] * padding)
        batch["attention_mask"].append(e["attention_mask"] + [0] * padding)
    return batch


def training_kwargs(config, *, lr, micro_batch, seed, bf16_supported, output_dir,
                    epoch_study=False):
    validate_config(config, epoch_study=epoch_study)
    if (
        type(lr) not in (int, float)
        or lr not in config["learning_rates"]
        or type(micro_batch) is not int
        or micro_batch < 1
        or 32 % micro_batch
        or type(seed) is not int
        or seed != 0
    ):
        raise ValueError("unapproved learning rate, micro batch or seed")
    return {
        "output_dir": str(output_dir),
        "num_train_epochs": config["epochs"],
        "learning_rate": lr,
        "per_device_train_batch_size": micro_batch,
        "gradient_accumulation_steps": 32 // micro_batch,
        "optim": config["optimizer"],
        "lr_scheduler_type": config["lr_scheduler_type"],
        # Native Transformers5.20.2 uses a fractional warmup_steps for a ratio.
        "warmup_steps": config["warmup_ratio"],
        "max_grad_norm": config["max_grad_norm"],
        "weight_decay": config["weight_decay"],
        "save_strategy": "epoch",
        "eval_strategy": "no",
        "logging_strategy": "steps",
        "logging_steps": 1,
        "report_to": "none",
        "disable_tqdm": True,
        "seed": seed,
        "data_seed": seed,
        "bf16": bool(bf16_supported),
        "fp16": not bf16_supported,
        "tf32": False,
        "torch_compile": False,
        "gradient_checkpointing": False,
        "packing": False,
        "padding_free": False,
        "max_length": None,
        "completion_only_loss": True,
        "assistant_only_loss": False,
        "dataset_kwargs": {"skip_prepare_dataset": True},
        "remove_unused_columns": False,
        "dataloader_drop_last": False,
        "dataloader_num_workers": 0,
    }


def require_readiness(root, variant, *, runner=None, acceptance=False):
    if variant not in VARIANTS:
        raise ValueError("unknown training configuration")
    runner = runner or subprocess.run
    checks = [["T4.1"], ["T4.1", "--finish"]] if acceptance else [["T4.1", "--finish"]]
    if not acceptance:
        checks.append([f"T4.5-{variant}"])
    for check in checks:
        result = runner(
            [sys.executable, str(Path(root) / "scripts/coord/check_ready.py"), *check],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        if result.returncode:
            raise RuntimeError((result.stdout + result.stderr).strip())


def load_pool(pool, manifest, manifest_sha, *, allowed_root, verified):
    pool, manifest, allowed_root = (
        Path(pool).resolve(),
        Path(manifest).resolve(),
        Path(allowed_root).resolve(),
    )
    if (
        not pool.is_relative_to(allowed_root)
        or not manifest.is_relative_to(allowed_root)
        or pool.suffix != ".jsonl"
        or not re.fullmatch("[a-f0-9]{64}", manifest_sha)
        or sha256_file(manifest) != manifest_sha
    ):
        raise ValueError("pool/manifest outside frozen root or manifest hash mismatch")
    content = json.loads(manifest.read_text(encoding="utf-8"))
    entries = [
        e for e in content["files"] if e["path"] == pool.relative_to(manifest.parent).as_posix()
    ]
    if len(entries) != 1:
        raise ValueError("pool must appear exactly once in manifest")
    entry = entries[0]
    if sha256_file(pool) != entry["sha256"] or pool.stat().st_size != entry["size"]:
        raise ValueError("pool differs from frozen manifest")
    rows = list(read_jsonl(pool))
    if not rows or len(rows) != entry["rows"] or sha256_file(pool) != entry["sha256"]:
        raise ValueError("pool row count/content differs from manifest")
    ids = [r.get("id") for r in rows]
    if any(not isinstance(i, str) or not i for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("pool requires unique nonempty IDs")
    if any(not isinstance(r.get("problem_id"), str) or not r["problem_id"].strip() for r in rows):
        raise ValueError("pool requires nonempty problem_id")
    if verified and any(r.get("verified") is not True for r in rows):
        raise ValueError("verified variant requires verified=True")
    return rows


def verify_local_snapshot(snapshot, manifest, revision):
    snapshot = Path(snapshot)
    if (
        not re.fullmatch("[a-f0-9]{40}", revision)
        or manifest["revision"] != revision
        or manifest.get("complete_native_snapshot") is not True
    ):
        raise ValueError("complete pinned snapshot required")
    files = manifest["files"]
    if not {"config.json", "tokenizer.json", "tokenizer_config.json"} <= files.keys():
        raise ValueError("missing model/tokenizer snapshot metadata")
    for name, record in files.items():
        if (
            not name
            or any(c in name for c in "/\\:")
            or name in (".", "..")
            or sha256_file(snapshot / name) != record["sha256"]
            or (snapshot / name).stat().st_size != record["bytes"]
        ):
            raise ValueError("snapshot file hash/size mismatch")
    weights = {p.name for p in snapshot.glob("*.safetensors")}
    if (
        not weights
        or weights != {n for n in files if n.endswith(".safetensors")}
        or list(snapshot.glob("*.bin"))
    ):
        raise ValueError("unlisted or missing safetensors snapshot weights")


def write_checkpoint_receipt(checkpoint, tokenizer, metadata):
    checkpoint = Path(checkpoint)
    if not list(checkpoint.glob("*.safetensors")):
        raise ValueError("checkpoint did not contain safetensors weights")
    tokenizer.save_pretrained(checkpoint)
    atomic_write_text(
        checkpoint / "training-provenance.json",
        json.dumps(metadata, sort_keys=True, indent=2, allow_nan=False) + "\n",
    )


def main(argv=None, *, pilot=False):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config-id", choices=VARIANTS, default="V2")
    parser.add_argument("--config", type=Path, default=ROOT / "configs/train/sft.yaml")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--check-only", action="store_true")
    actions.add_argument("--request-only", action="store_true",
                         help="Print the exact LAUNCH request without loading the pool or model")
    if pilot:
        parser.set_defaults(mode="pilot")
        parser.add_argument("--validation-probe", type=Path,
                            help="Pinned question-only validation probe for a remote pilot")
    else:
        parser.add_argument("--five-epoch-study", action="store_true")
        parser.add_argument("--mode", choices=["train", "dry-run", "overfit"], default="train")
    parser.add_argument("--pool", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--manifest-sha256")
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--run-id")
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--micro-batch", type=int, default=2)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--max-wall-seconds", type=int)
    parser.add_argument("--overfit-steps", type=int, default=200)
    parser.add_argument("--near-zero-loss", type=float)
    parser.add_argument("--authorization", type=Path)
    parser.add_argument("--authorization-sha256")
    parser.add_argument("--resource-plan-sha256")
    args = parser.parse_args(argv)
    try:
        if pilot:
            if args.config_id != "V2":
                raise ValueError("the training pilot uses the accepted V2 human pool")
            from tinymath.train.orchestration import require_parent_readiness

            require_parent_readiness(ROOT, "T4.2")
        else:
            require_readiness(ROOT, args.config_id, acceptance=args.mode != "train")
        if args.check_only:
            print("READY: production/acceptance prerequisites passed; no model loaded")
            return 0
        study = getattr(args, "five_epoch_study", False)
        if study and (args.mode != "train" or args.config_id not in ("V2", "V3b")):
            raise ValueError("five-epoch study requires V2 or V3b training")
        config = load_yaml(args.config)
        if study:
            validate_config(config)
            config = {**config, "epochs": 5}
        validate_config(config, epoch_study=study)
        from tinymath.train.runtime import run_training

        run_training(args, config, ROOT)
        return 0
    except (RuntimeError, ValueError, OSError) as error:
        print(f"TRAINING STOPPED: {error}", file=sys.stderr)
        return 10


if __name__ == "__main__":
    raise SystemExit(main())
