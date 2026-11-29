"""T4.1 CPU fixtures: no model weights, benchmark rows, or training execution."""

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from tinymath.train.sft import (
    DEFAULTS,
    collate_examples,
    load_pool,
    prepare_example,
    require_readiness,
    training_kwargs,
    validate_config,
    verify_local_snapshot,
    write_checkpoint_receipt,
)


class Tokenizer:
    eos_token_id = 2
    pad_token_id = 2  # EOS=PAD must not mask a genuine end-of-turn label.

    def encode(self, text, add_special_tokens=False):
        assert add_special_tokens is False
        return [2 if c == "~" else ord(c) + 10 for c in text]

    def save_pretrained(self, out):
        (Path(out) / "tokenizer.json").write_text("{}")


def messages(question, system="default"):
    return [{"role": "user", "content": question}]


def render(tokenizer, turns, system="default", *, completion=None):
    prefix = "user:" + turns[-1]["content"] + "\nassistant:"
    return prefix if completion is None else prefix + completion + "~\n"


def example(text="AB", question="Q", **kwargs):
    return prepare_example(
        {"id": "synthetic", "problem": question, "solution": text},
        Tokenizer(),
        build_messages_fn=messages,
        render_fn=render,
        **kwargs,
    )


def test_completion_only_mask_and_native_end_of_turn():
    item = example()
    n = item["prompt_tokens"]
    assert item["input_ids"][:n] == Tokenizer().encode("user:Q\nassistant:")
    assert item["labels"][:n] == [-100] * n
    assert item["labels"][n:] == Tokenizer().encode("AB~")
    assert item["labels"][-1] == 2
    assert item["completion_text_tokens"] == 2 and item["supervised_tokens"] == 3


def test_padding_mask_does_not_mask_real_eos():
    a, b = example(), example("ABCDE")
    batch = collate_examples([a, b], pad_token_id=2)
    n = len(a["input_ids"])
    assert batch["labels"][0][n - 1] == 2
    assert batch["attention_mask"][0][n - 1] == 1
    assert batch["input_ids"][0][n:] == [2] * 3
    assert batch["labels"][0][n:] == [-100] * 3
    assert batch["attention_mask"][0][n:] == [0] * 3


def test_no_silent_prompt_or_completion_truncation():
    n = len(example()["input_ids"])
    assert len(example(max_length=n)["input_ids"]) == n
    with pytest.raises(ValueError, match="length"):
        example(max_length=n - 1)


def test_token_boundary_drift_is_rejected():
    class Merging(Tokenizer):
        def encode(self, text, **kwargs):
            values = super().encode(text, **kwargs)
            if text.endswith("~"):
                values[0] += 1
            return values

    with pytest.raises(ValueError, match="prefix"):
        prepare_example(
            {"id": "x", "problem": "Q", "solution": "AB"},
            Merging(),
            build_messages_fn=messages,
            render_fn=render,
        )


@pytest.mark.parametrize("suffix", ["", "X"])
def test_missing_native_end_of_turn_rejected(suffix):
    def broken(tokenizer, turns, system="default", *, completion=None):
        prefix = render(tokenizer, turns)
        return prefix if completion is None else prefix + completion + suffix

    with pytest.raises(ValueError, match="end.of.turn"):
        prepare_example(
            {"id": "x", "problem": "Q", "solution": "AB"},
            Tokenizer(),
            build_messages_fn=messages,
            render_fn=broken,
        )


def test_embedded_end_of_turn_and_wrong_token_count_rejected():
    with pytest.raises(ValueError, match="end.of.turn"):
        example("A~B")
    with pytest.raises(ValueError, match="token count"):
        prepare_example(
            {"id": "x", "problem": "Q", "solution": "AB", "n_completion_tokens": 99},
            Tokenizer(),
            build_messages_fn=messages,
            render_fn=render,
        )


@pytest.mark.parametrize("field,value", [("solution", ""), ("problem", ""), ("id", None)])
def test_invalid_examples_rejected(field, value):
    row = {"id": "x", "problem": "Q", "solution": "AB", field: value}
    with pytest.raises(ValueError):
        prepare_example(row, Tokenizer(), build_messages_fn=messages, render_fn=render)


def test_shared_d6_arguments_and_hardware_precision_policy():
    for bf16 in [False, True]:
        kwargs = training_kwargs(
            DEFAULTS,
            lr=2e-5,
            micro_batch=2,
            seed=0,
            bf16_supported=bf16,
            output_dir="synthetic",
        )
        assert kwargs["gradient_accumulation_steps"] * kwargs["per_device_train_batch_size"] == 32
        assert kwargs["num_train_epochs"] == 2 and kwargs["lr_scheduler_type"] == "cosine"
        assert not kwargs["packing"] and not kwargs["padding_free"]
        assert kwargs["dataset_kwargs"] == {"skip_prepare_dataset": True}
        assert kwargs["bf16"] is bf16 and kwargs["fp16"] is not bf16
        assert kwargs["save_strategy"] == "epoch"
        assert kwargs["warmup_steps"] == 0.03 and "warmup_ratio" not in kwargs
        assert kwargs["completion_only_loss"] is True
        assert "save_safetensors" not in kwargs  # Absent in the observed native TRL API.


@pytest.mark.parametrize(
    "change",
    [
        {"epochs": 3},
        {"max_length": 512},
        {"packing": True},
        {"effective_batch_size": 16},
        {"learning_rates": [1e-4]},
        {"unknown": 1},
    ],
)
def test_unapproved_config_extensions_rejected(change):
    with pytest.raises(ValueError):
        validate_config({**DEFAULTS, **change})


@pytest.mark.parametrize(
    "kwargs",
    [
        {"lr": 1e-4},
        {"micro_batch": 3},
        {"seed": 9},
        {"micro_batch": True},
    ],
)
def test_unapproved_run_settings_rejected(kwargs):
    settings = {
        "lr": 2e-5,
        "micro_batch": 2,
        "seed": 0,
        "bf16_supported": False,
        "output_dir": "synthetic",
        **kwargs,
    }
    with pytest.raises(ValueError):
        training_kwargs(DEFAULTS, **settings)


def test_readiness_failure_stops_before_any_training_task_or_model_access(tmp_path):
    calls = []

    def runner(args, **kwargs):
        calls.append(args)
        return SimpleNamespace(returncode=10, stdout="HO-07 / D19 missing", stderr="")

    with pytest.raises(RuntimeError, match="HO-07 / D19"):
        require_readiness(tmp_path, "V2", runner=runner)
    assert len(calls) == 1 and calls[0][-2:] == ["T4.1", "--finish"]


def test_readiness_checks_the_matching_real_training_task(tmp_path):
    calls = []

    def runner(args, **kwargs):
        calls.append(args)
        return SimpleNamespace(returncode=0, stdout="READY", stderr="")

    require_readiness(tmp_path, "V4b", runner=runner)
    assert calls[-1][-1] == "T4.5-V4b"


def make_pool(tmp_path):
    pool = tmp_path / "pool.jsonl"
    rows = [{"id": "synthetic", "problem_id": "p", "problem": "Q", "solution": "AB"}]
    pool.write_text(json.dumps(rows[0]) + "\n")
    manifest = tmp_path / "MANIFEST.json"
    manifest.write_text(
        json.dumps(
            {
                "files": [
                    {
                        "path": pool.name,
                        "sha256": hashlib.sha256(pool.read_bytes()).hexdigest(),
                        "size": pool.stat().st_size,
                        "rows": 1,
                    }
                ]
            }
        )
    )
    return pool, manifest, hashlib.sha256(manifest.read_bytes()).hexdigest()


def test_pool_hash_row_count_and_approved_root_verified(tmp_path):
    pool, manifest, sha = make_pool(tmp_path)
    assert len(load_pool(pool, manifest, sha, allowed_root=tmp_path, verified=False)) == 1
    with pytest.raises(ValueError, match="verified"):
        load_pool(pool, manifest, sha, allowed_root=tmp_path, verified=True)
    pool.write_text(pool.read_text() + "{}\n")
    with pytest.raises(ValueError, match="manifest"):
        load_pool(pool, manifest, sha, allowed_root=tmp_path, verified=False)


def test_pool_outside_frozen_root_and_forged_manifest_rejected(tmp_path):
    pool, manifest, sha = make_pool(tmp_path)
    with pytest.raises(ValueError):
        load_pool(pool, manifest, sha, allowed_root=tmp_path / "other", verified=False)
    with pytest.raises(ValueError):
        load_pool(pool, manifest, "0" * 64, allowed_root=tmp_path, verified=False)


def test_local_snapshot_hashes_bind_weights_and_tokenizer(tmp_path):
    files = {}
    for name in ["config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json"]:
        (tmp_path / name).write_bytes(b"synthetic")
        files[name] = {"sha256": hashlib.sha256(b"synthetic").hexdigest(), "bytes": 9}
    manifest = {"revision": "a" * 40, "complete_native_snapshot": True, "files": files}
    verify_local_snapshot(tmp_path, manifest, "a" * 40)
    (tmp_path / "model.safetensors").write_bytes(b"modified")
    with pytest.raises(ValueError):
        verify_local_snapshot(tmp_path, manifest, "a" * 40)


def test_checkpoint_requires_safetensors_and_keeps_manifest_hash(tmp_path):
    metadata = {"data_manifest_hash": "a" * 64, "config": DEFAULTS}
    with pytest.raises(ValueError, match="safetensors"):
        write_checkpoint_receipt(tmp_path, Tokenizer(), metadata)
    (tmp_path / "model.safetensors").write_bytes(b"synthetic")
    write_checkpoint_receipt(tmp_path, Tokenizer(), metadata)
    assert (tmp_path / "tokenizer.json").exists()
    saved = json.loads((tmp_path / "training-provenance.json").read_text())
    assert saved["data_manifest_hash"] == "a" * 64 and saved["config"] == DEFAULTS


def test_cli_help_needs_no_torch_or_model():
    result = subprocess.run(
        [sys.executable, "-m", "tinymath.train.sft", "--help"],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(Path("src").resolve())},
    )
    assert result.returncode == 0 and "--check-only" in result.stdout


def test_pool_without_problem_identity_fails_before_training(tmp_path):
    pool, manifest, sha = make_pool(tmp_path)
    row = json.loads(pool.read_text())
    del row["problem_id"]
    pool.write_text(json.dumps(row) + "\n")
    record = json.loads(manifest.read_text())
    record["files"][0].update(
        sha256=hashlib.sha256(pool.read_bytes()).hexdigest(), size=pool.stat().st_size
    )
    manifest.write_text(json.dumps(record))
    sha = hashlib.sha256(manifest.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="problem_id"):
        load_pool(pool, manifest, sha, allowed_root=tmp_path, verified=False)


def test_collator_rejects_a_batch_without_any_supervision():
    item = example()
    item["labels"] = [-100] * len(item["input_ids"])
    with pytest.raises(ValueError, match="supervis"):
        collate_examples([item], pad_token_id=2)


def test_backend_checks_readiness_before_missing_fields_or_heavy_imports(monkeypatch, tmp_path):
    from tinymath.train import runtime

    def blocked(*args, **kwargs):
        raise RuntimeError("fixture HO-07/D19 blocked")

    monkeypatch.setattr(runtime, "require_readiness", blocked)
    with pytest.raises(RuntimeError, match="HO-07/D19"):
        runtime.run_training(SimpleNamespace(mode="train", config_id="V2"), DEFAULTS, tmp_path)


def test_training_arguments_fit_the_genuine_captured_native_trl_signature():
    receipt = json.loads(
        Path("envs/reports/kaggle-native-t4-20261128/training-smoke.json").read_text()
    )
    # inspect.Signature can include non-Python object reprs in default values.
    parameters = set(re.findall(r"(?:\(|, )([A-Za-z_]\w*):", receipt["SFTConfig_signature"]))
    kwargs = training_kwargs(
        DEFAULTS, lr=2e-5, micro_batch=2, seed=0, bf16_supported=False, output_dir="fixture"
    )
    assert set(kwargs) <= parameters


def test_checked_in_yaml_is_the_same_d6_default():
    from tinymath.utils.config import load_yaml

    assert validate_config(load_yaml("configs/train/sft.yaml")) == DEFAULTS


@pytest.mark.parametrize("visible,world", [(None, "1"), ("0,1", "1"), ("0", "2")])
def test_backend_rejects_implicit_multi_gpu_before_reading_inputs(
    monkeypatch, tmp_path, visible, world
):
    from tinymath.train import runtime

    monkeypatch.setattr(runtime, "require_readiness", lambda *args, **kwargs: None)
    if visible is None:
        monkeypatch.delenv("CUDA_VISIBLE_DEVICES", raising=False)
    else:
        monkeypatch.setenv("CUDA_VISIBLE_DEVICES", visible)
    monkeypatch.setenv("WORLD_SIZE", world)
    with pytest.raises(ValueError, match="one visible"):
        runtime.run_training(SimpleNamespace(mode="train", config_id="V2"), DEFAULTS, tmp_path)


def test_acceptance_readiness_does_not_require_production_pool_tasks(tmp_path):
    calls = []

    def runner(args, **kwargs):
        calls.append(args)
        return SimpleNamespace(returncode=0, stdout="READY", stderr="")

    require_readiness(tmp_path, "V2", runner=runner, acceptance=True)
    assert len(calls) == 1 and calls[0][-2:] == ["T4.1", "--finish"]
