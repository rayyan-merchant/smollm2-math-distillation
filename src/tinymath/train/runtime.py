"""Deferred Kaggle SFT execution: import heavy libraries only after readiness.

Actual qualification uses the accepted renderer in a bounded dry run and overfit run.
"""

import hashlib
import importlib.metadata
import inspect
import json
import math
import os
import platform
import re
import subprocess
import sys
import time
from pathlib import Path

from tinymath.train.orchestration import require_parent_readiness, validate_launch_file
from tinymath.train.pilot import (
    PILOT_STEPS,
    PROBE_MAX_NEW_TOKENS,
    PROBE_QUESTIONS,
    PilotMeasurements,
    load_validation_sample,
    validation_probe,
)
from tinymath.train.sft import (
    collate_examples,
    load_pool,
    prepare_example,
    require_readiness,
    training_kwargs,
    validate_config,
    verify_local_snapshot,
    write_checkpoint_receipt,
)
from tinymath.utils.config import config_hash, load_yaml
from tinymath.utils.io import atomic_write_text, sha256_file
from tinymath.utils.runlog import RunLog
from tinymath.utils.seeds import set_all_seeds


def build_trainer(model, tokenizer, prepared, kwargs, *, callbacks=(), trainer_class=None):
    """Construct the shared TRL trainer from pretokenized, completion-masked rows."""
    import torch
    from datasets import Dataset
    from trl import SFTConfig, SFTTrainer

    def collator(features):
        batch = collate_examples(features, pad_token_id=tokenizer.pad_token_id)
        return {key: torch.tensor(value, dtype=torch.long) for key, value in batch.items()}

    dataset = Dataset.from_list(
        [{k: p[k] for k in ("input_ids", "attention_mask", "labels")} for p in prepared]
    )
    return (trainer_class or SFTTrainer)(
        model=model, args=SFTConfig(**kwargs), train_dataset=dataset, data_collator=collator,
        processing_class=tokenizer, callbacks=list(callbacks),
    )


def run_training(args, config, root):
    """No model, pool, or output is opened before official coordination checks."""
    started = time.monotonic()
    root = Path(root)
    pilot = args.mode == "pilot"
    acceptance = args.mode in {"dry-run", "overfit"}
    if pilot:
        if args.config_id != "V2":
            raise ValueError("the training pilot uses the accepted V2 human pool")
        require_parent_readiness(root, "T4.2")
        if args.validation_probe is None:
            subprocess.run([sys.executable, str(root / "scripts/coord/handoff.py"),
                            "verify", "HO-06"], cwd=root, check=True, timeout=120)
    else:
        require_readiness(root, args.config_id, acceptance=acceptance)
    study = getattr(args, "five_epoch_study", False)
    validate_config(config, epoch_study=study)
    request_only = getattr(args, "request_only", False)
    if not request_only and (
        os.environ.get("CUDA_VISIBLE_DEVICES") != "0" or os.environ.get("WORLD_SIZE", "1") != "1"
    ):
        raise ValueError("use one visible compute device: CUDA_VISIBLE_DEVICES=0; no DDP")
    if (
        not args.output
        or not args.snapshot
        or not args.run_id
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,199}", args.run_id)
        or type(args.max_wall_seconds) is not int
        or not 0 < args.max_wall_seconds <= (5700 if study else 3600)
    ):
        raise ValueError("explicit snapshot, output, safe run ID and bounded time required")
    out = Path(args.output).resolve()
    if not out.is_relative_to((root / "checkpoints").resolve()) or out.exists():
        raise ValueError("fresh output under checkpoints/ required; no overwrite")
    if args.mode == "overfit" and (
        type(args.overfit_steps) is not int
        or not 1 <= args.overfit_steps <= 2000
        or args.near_zero_loss is None
        or not math.isfinite(args.near_zero_loss)
        or not 0 < args.near_zero_loss < 1
    ):
        raise ValueError("overfit requires bounded steps and a reviewed near-zero criterion")
    if not request_only and (
        not getattr(args, "authorization", None) or not getattr(args, "authorization_sha256", None)
    ):
        raise PermissionError("separate hashed LAUNCH authorization required before real inputs")
    if not re.fullmatch(r"[a-f0-9]{64}", getattr(args, "resource_plan_sha256", "") or ""):
        raise PermissionError("reviewed resource-plan hash required before real inputs")
    # Reject unadopted LR/seed/batch settings before snapshot or model I/O.
    training_kwargs(config, lr=args.lr, micro_batch=args.micro_batch, seed=args.seed,
                    bf16_supported=False, output_dir=args.output, epoch_study=study)

    def git(*values):
        return subprocess.check_output(["git", *values], cwd=root, text=True).strip()

    if git("status", "--porcelain"):
        raise ValueError("clean committed source required before training")
    commit = git("rev-parse", "HEAD")
    pilot_report = root / "reports/train_pilot.json"
    if pilot and pilot_report.exists():
        raise FileExistsError("a training pilot report already exists")
    launch_request = {
        "scope": "five-epoch-study" if study else "production-training",
        "task": "T4.2" if pilot else "T4.1" if acceptance else f"T4.5-{args.config_id}",
        "mode": args.mode, "run_id": args.run_id, "config_id": args.config_id,
        "source_commit": commit, "config_sha256": config_hash(config),
        "policy_sha256": sha256_file(root / "DECISIONS.md"),
        "snapshot_sha256": sha256_file(root / "results/runs/t26-pinned-snapshot-20261128.json"),
        "pool_sha256": args.manifest_sha256 if not acceptance else config_hash({
            "scope": "synthetic-acceptance", "examples": 10,
        }),
        "seed": args.seed, "learning_rate": args.lr, "epochs": config["epochs"],
        "max_wall_seconds": args.max_wall_seconds,
        "output": out.relative_to(root.resolve()).as_posix(),
        "overfit_steps": args.overfit_steps if args.mode == "overfit" else None,
        "near_zero_loss": args.near_zero_loss if args.mode == "overfit" else None,
        "resource_plan_sha256": args.resource_plan_sha256,
    }
    if pilot:
        launch_request.update(
            pilot_optimizer_steps=PILOT_STEPS,
            validation_probe_questions=PROBE_QUESTIONS,
            validation_probe_max_new_tokens=PROBE_MAX_NEW_TOKENS,
            split_manifest_sha256=sha256_file(root / "data/splits/MANIFEST.json"),
        )
        if args.validation_probe is not None:
            launch_request["validation_probe_pin_sha256"] = sha256_file(
                root / "configs/train/t42_validation_probe.json"
            )
    if not acceptance and not re.fullmatch(r"[a-f0-9]{64}", args.manifest_sha256 or ""):
        raise ValueError("explicit frozen pool manifest hash required")
    if request_only:
        print(json.dumps(launch_request, sort_keys=True, indent=2, allow_nan=False))
        return launch_request
    validate_launch_file(args.authorization, args.authorization_sha256, launch_request, root=root)
    if pilot:
        sample, validation_sha = load_validation_sample(root, args.validation_probe)
    pins = load_yaml(root / "configs/revisions.yaml")
    student = pins["models"]["student"]
    if student["id"] != "HuggingFaceTB/SmolLM2-360M-Instruct":
        raise ValueError("unexpected student model")
    snapshot_manifest = json.loads(
        (root / "results/runs/t26-pinned-snapshot-20261128.json").read_bytes()
    )
    verify_local_snapshot(args.snapshot, snapshot_manifest, student["sha"])
    native = json.loads(
        (root / "results/runs/kaggle-native-training-smoke-20261128.json").read_bytes()
    )
    versions = {
        p: importlib.metadata.version(p)
        for p in [
            "torch",
            "transformers",
            "tokenizers",
            "numpy",
            "trl",
            "datasets",
            "accelerate",
        ]
    }
    if platform.python_version() != "3.13.16" or any(
        versions[p] != native["installed_training_versions"][p] for p in versions
    ):
        raise ValueError("training runtime differs from measured native stack; review required")
    # Discovery on the installed package precedes model construction.
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, TrainerCallback
    from trl import SFTConfig, SFTTrainer

    if (
        not torch.cuda.is_available()
        or torch.cuda.device_count() != 1
        or torch.cuda.get_device_name(0) != "Tesla T4"
        or torch.version.cuda != "13.0"
    ):
        raise ValueError("native T4/CUDA runtime required")
    physical = (
        subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"],
            text=True,
        )
        .strip()
        .splitlines()
    )
    if len(physical) != 2 or any(not line.startswith("Tesla T4,") for line in physical):
        raise ValueError("expected physical T4x2 allocation; record both GPUs")
    if "including_emulation" not in inspect.signature(torch.cuda.is_bf16_supported).parameters:
        raise ValueError("native BF16 capability API differs; review required")
    bf16 = bool(torch.cuda.is_bf16_supported(including_emulation=False))
    kwargs = training_kwargs(
        config,
        lr=args.lr,
        micro_batch=args.micro_batch,
        seed=args.seed,
        bf16_supported=bf16,
        output_dir=out,
        epoch_study=study,
    )
    if study:
        kwargs["save_only_model"] = True
    if acceptance:
        kwargs.update(
            max_steps=20 if args.mode == "dry-run" else args.overfit_steps,
            save_strategy="no",
            gradient_accumulation_steps=1,
        )
    elif pilot:
        kwargs.update(max_steps=PILOT_STEPS, save_strategy="no")
    if not set(kwargs) <= set(inspect.signature(SFTConfig).parameters):
        raise ValueError("installed SFTConfig API differs; stop for discovery/review")
    if "processing_class" not in inspect.signature(SFTTrainer).parameters:
        raise ValueError("installed SFTTrainer processing API differs")
    tokenizer = AutoTokenizer.from_pretrained(
        args.snapshot,
        local_files_only=True,
        trust_remote_code=False,
    )
    if tokenizer.eos_token_id != 2:
        raise ValueError("pinned student end-of-turn token differs")
    tokenizer.pad_token_id = tokenizer.eos_token_id
    tokenizer.padding_side = "right"
    from tinymath.eval.prompts import build_messages, render

    if acceptance:
        rows = [
            {
                "id": f"synthetic-{i}",
                "problem_id": f"synthetic-{i}",
                "problem": f"Synthetic fixture {i}: repeat marker word{i}.",
                "solution": f"The synthetic marker is word{i}.",
            }
            for i in range(10)
        ]
        manifest_hash = config_hash({"scope": "synthetic-fixtures-only", "rows": rows})
        input_binding = {"synthetic_fixture_hash": manifest_hash}
    else:
        if not args.pool or not args.manifest or not args.manifest_sha256:
            raise ValueError("explicit frozen pool, manifest and hash required")
        family = {"V2": "human", "V3a": "omi2", "V4a": "omi2", "V3b": "qwen3", "V4b": "qwen3"}[
            args.config_id
        ]
        rows = load_pool(
            args.pool,
            args.manifest,
            args.manifest_sha256,
            allowed_root=root / "data/pools" / family,
            verified=args.config_id in ("V4a", "V4b"),
        )
        manifest_hash = args.manifest_sha256
        input_binding = {
            "pool_path": Path(args.pool).resolve().relative_to(root.resolve()).as_posix(),
            "pool_sha256": sha256_file(args.pool),
            "manifest_path": Path(args.manifest).resolve().relative_to(root.resolve()).as_posix(),
            "manifest_sha256": manifest_hash,
        }
    # No permissive formatter or TRL truncation: prepare every example first.
    prepared = [
        prepare_example(
            row,
            tokenizer,
            build_messages_fn=lambda q, system: build_messages("zero_shot", q, system=system),
            render_fn=render,
            max_length=config["max_length"],
        )
        for row in rows
    ]
    metadata = {
        "scope": "synthetic-acceptance" if acceptance else launch_request["scope"],
        "mode": args.mode,
        "config_id": args.config_id,
        "run_id": args.run_id,
        "git_commit": commit,
        "config": config,
        "config_hash": config_hash(config),
        "data_manifest_hash": manifest_hash,
        "selected_input_binding": input_binding,
        "student_id": student["id"],
        "student_revision": student["sha"],
        "library_versions": versions,
        "physical_GPUs": physical,
        "visible_compute_devices": 1,
        "requested_parameter_dtype": "bfloat16" if bf16 else "float32",
        "requested_autocast": "bfloat16" if bf16 else "float16",
        "fine_tuning": "full",
        "prompt_config_sha256": sha256_file(root / "configs/prompts.yaml"),
        "SFTConfig_signature": str(inspect.signature(SFTConfig)),
        "SFTTrainer_signature": str(inspect.signature(SFTTrainer)),
        "trainer_source_sha256": hashlib.sha256(inspect.getsource(SFTTrainer).encode()).hexdigest(),
        "source_sample_count": len(rows),
        "completion_text_tokens_per_epoch": sum(p["completion_text_tokens"] for p in prepared),
        "supervised_tokens_including_EOS_per_epoch": sum(p["supervised_tokens"] for p in prepared),
        "epoch_selection": "not performed; validation selection belongs to sweep orchestration",
    }
    set_all_seeds(args.seed)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.benchmark = False
    if time.monotonic() - started >= args.max_wall_seconds:
        raise TimeoutError("worker bound exhausted before loading model")
    model = AutoModelForCausalLM.from_pretrained(
        args.snapshot,
        local_files_only=True,
        trust_remote_code=False,
        use_safetensors=True,
        dtype=torch.bfloat16 if bf16 else torch.float32,
        attn_implementation="eager",
    )
    model.config.use_cache = False
    expected_dtype = torch.bfloat16 if bf16 else torch.float32
    actual_dtypes = {p.dtype for p in model.parameters() if p.is_floating_point()}
    if actual_dtypes != {expected_dtype} or model.config._attn_implementation != "eager":
        raise ValueError("actual parameter dtype/attention differs from training request")
    metadata["observed_parameter_dtypes"] = sorted(str(v) for v in actual_dtypes)
    metadata["observed_attention"] = model.config._attn_implementation
    if not all(p.requires_grad for p in model.parameters()):
        raise ValueError("full fine-tuning requires all model parameters trainable")
    out.mkdir(parents=True, exist_ok=False)
    atomic_write_text(out / "training-request.json", json.dumps(metadata, indent=2) + "\n")

    class CheckpointsAndLimit(TrainerCallback):
        def on_step_end(self, training_args, state, control, **kw):
            if time.monotonic() - started > args.max_wall_seconds:
                raise TimeoutError("authorized training worker bound exceeded")

        def on_save(self, training_args, state, control, **kw):
            write_checkpoint_receipt(
                out / f"checkpoint-{state.global_step}",
                tokenizer,
                {**metadata, "epoch": state.epoch, "global_step": state.global_step},
            )

    callbacks = [CheckpointsAndLimit()]
    trainer_class = None
    if pilot:
        class PilotCallback(PilotMeasurements, TrainerCallback):
            pass

        metrics = PilotCallback(torch.cuda)
        callbacks.append(metrics)

        class PilotTrainer(SFTTrainer):
            def training_step(self, model, inputs, *args, **kwargs):
                metrics.record_microbatch(inputs["labels"])
                return super().training_step(model, inputs, *args, **kwargs)

        trainer_class = PilotTrainer
    trainer = build_trainer(model, tokenizer, prepared, kwargs, callbacks=callbacks,
                            trainer_class=trainer_class)
    observed_precision = getattr(trainer.accelerator, "mixed_precision", None)
    if (
        observed_precision != ("bf16" if bf16 else "fp16")
        or next(trainer.model.parameters()).device.type != "cuda"
        or next(trainer.model.parameters()).dtype != expected_dtype
    ):
        raise ValueError("actual trainer autocast/device/parameter dtype differs")
    metadata["observed_accelerator_mixed_precision"] = observed_precision
    atomic_write_text(out / "training-request.json", json.dumps(metadata, indent=2) + "\n")
    result = trainer.train()
    torch.cuda.synchronize()
    if not math.isfinite(result.training_loss):
        raise ValueError("non-finite training loss")
    if pilot:
        if trainer.state.global_step != PILOT_STEPS:
            raise ValueError("training pilot did not finish exactly 200 optimizer steps")
        summary = metrics.summary(examples=len(rows), batch_size=config["effective_batch_size"],
                                  epochs=config["epochs"], physical_gpus=len(physical))

        def check_time():
            if time.monotonic() - started > args.max_wall_seconds:
                raise TimeoutError("authorized pilot worker bound exceeded")

        probe = validation_probe(sample, validation_sha, trainer.model, tokenizer, torch,
                                 check_time=check_time)
        wall = time.monotonic() - started
        report = {
            **metadata, **summary,
            "scope": "production-training-pilot",
            "epoch_selection": "not applicable to the training pilot",
            "validation_probe": probe,
            "wall_time_s": wall,
            "gpu_hours_physical": wall * len(physical) / 3600,
            "launch_request_sha256": config_hash(launch_request),
            "authorization_sha256": args.authorization_sha256,
        }
        atomic_write_text(out / "training-pilot.json",
                          json.dumps(report, indent=2, allow_nan=False) + "\n")
        if not report["loss_decreased"]:
            raise ValueError("pilot loss did not decrease across the measured windows")
        if pilot_report.exists():
            raise FileExistsError("a training pilot report already exists")
        atomic_write_text(pilot_report, json.dumps(report, indent=2, allow_nan=False) + "\n")
        return report
    if acceptance:
        trainer.model.eval()
        loss_sum = 0.0
        supervised = 0
        device = next(trainer.model.parameters()).device
        with torch.no_grad(), trainer.compute_loss_context_manager():
            for example in prepared:
                batch = trainer.data_collator([example])
                batch = {key: value.to(device) for key, value in batch.items()}
                count = int((batch["labels"][:, 1:] != -100).sum().item())
                if not count:
                    raise ValueError("qualification example has no supervised target tokens")
                loss = trainer.model(**batch).loss
                loss_sum += float(loss.item()) * count
                supervised += count
        final_loss = loss_sum / supervised
        if not math.isfinite(final_loss) or trainer.state.global_step != kwargs["max_steps"]:
            raise ValueError("synthetic acceptance did not finish all requested steps")
        checkpoint = out / "qualification-checkpoint"
        trainer.save_model(str(checkpoint))
        write_checkpoint_receipt(checkpoint, tokenizer, metadata)
        from safetensors import safe_open

        weights = sorted(checkpoint.glob("*.safetensors"))
        for weight in weights:
            with safe_open(weight, framework="pt", device="cpu") as saved:
                if not saved.keys():
                    raise ValueError("qualification checkpoint has no weights")
        torch.cuda.synchronize()
        wall = time.monotonic() - started
        if wall > args.max_wall_seconds:
            raise TimeoutError("acceptance worker bound exceeded")
        report = {
            **metadata,
            "global_steps": trainer.state.global_step,
            "final_synthetic_loss": final_loss,
            "supervised_tokens": supervised,
            "checkpoint_weight_sha256": {p.name: sha256_file(p) for p in weights},
            "wall_time_s": wall,
            "gpu_hours_physical": wall * len(physical) / 3600,
            "near_zero_threshold": args.near_zero_loss,
            "overfit_passed": final_loss <= args.near_zero_loss if args.mode == "overfit" else None,
            "no_production_training_or_validation_selection": True,
        }
        atomic_write_text(out / "synthetic-acceptance.json", json.dumps(report, indent=2) + "\n")
        if args.mode == "overfit" and not report["overfit_passed"]:
            raise ValueError("overfit did not meet the explicitly reviewed loss criterion")
        return report
    if not math.isclose(trainer.state.epoch, config["epochs"], abs_tol=1e-6):
        raise ValueError("training did not complete all configured epochs")
    final = out / "final"
    trainer.save_model(str(final))
    write_checkpoint_receipt(final, tokenizer, metadata)
    wall = time.monotonic() - started
    if wall > args.max_wall_seconds:
        raise TimeoutError("training worker bound exceeded before final receipt")
    log = RunLog(
        config_id=args.config_id,
        run_id=args.run_id,
        seed=args.seed,
        git_commit=commit,
        library_versions=versions,
        model_revisions={"student": student["sha"]},
        dataset_revisions={
            k: pins["datasets"][k]["sha"]
            for k in (("gsm8k", "omi2") if args.config_id in ("V3a", "V4a") else ("gsm8k",))
        },
        data_manifest_hash=manifest_hash,
        source_sample_count=len(rows),
        unique_problem_count=len({r["problem_id"] for r in rows}),
        trained_tokens=metadata["completion_text_tokens_per_epoch"] * config["epochs"],
        lr=args.lr,
        batch_size=32,
        epochs=config["epochs"],
        max_length=config["max_length"],
        gpu_type="Tesla T4 x2 allocated; one visible compute device",
        gpu_hours=wall * len(physical) / 3600,
        wall_time_s=wall,
        output_dir=str(out),
    )
    log.write(root)
    return metadata
