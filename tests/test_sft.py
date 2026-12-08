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
        {"lr": 1e-5},
        {"lr": 5e-5},
        {"micro_batch": 3},
        {"seed": 9},
        {"seed": 1},
        {"seed": 2},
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
    assert len(calls) == 2 and calls[0][-1:] == ["T4.1"]
    assert calls[1][-2:] == ["T4.1", "--finish"]


def fixture_training_plan(variant="V2", **changes):
    from tinymath.train.orchestration import fixture_plan
    from tinymath.utils.config import config_hash

    bindings = {"source_commit": "a" * 40, "pool_sha256": "b" * 64,
                "config_sha256": config_hash(DEFAULTS), "policy_sha256": "c" * 64,
                "snapshot_sha256": "d" * 64, **changes}
    return fixture_plan(variant, bindings)


def fixture_checkpoint(plan, epoch, run_id, previous=None):
    from tinymath.utils.config import config_hash

    if epoch == 1:
        assert previous is None
    else:
        assert previous["epoch"] == epoch - 1
    return {"epoch": epoch, "run_id": run_id, "plan_sha256": config_hash(plan),
            "checkpoint_sha256": config_hash({"run_id": run_id})}


def test_fixed_lr_two_epochs_tie_selection_and_successful_reuse(tmp_path):
    from tinymath.train.orchestration import select_epochs

    calls = []

    def train(*args):
        calls.append(args[1])
        return fixture_checkpoint(*args)

    path = tmp_path / "fixture-journal.json"
    result = select_epochs(fixture_training_plan(), path, train, lambda c: .5)
    assert calls == [1, 2] and result["selected_epoch"] == 1
    assert set(result["epoch_results"]) == {"1", "2"}
    assert result["plan"]["learning_rate"] == 2e-5
    assert not result["production_acceptance"]
    assert select_epochs(fixture_training_plan(), path, train, lambda c: pytest.fail()) == result
    assert calls == [1, 2]


def test_failed_evaluation_resumes_without_duplicate_training(tmp_path):
    from tinymath.train.orchestration import select_epochs

    calls = []

    def train(*args):
        calls.append(args[1])
        return fixture_checkpoint(*args)

    def interrupted(checkpoint):
        raise RuntimeError("synthetic evaluation interruption")

    path = tmp_path / "fixture.json"
    with pytest.raises(RuntimeError, match="interruption"):
        select_epochs(fixture_training_plan(), path, train, interrupted)
    assert calls == [1]
    result = select_epochs(fixture_training_plan(), path, train, lambda c: c["epoch"] / 3)
    assert calls == [1, 2] and result["selected_epoch"] == 2


def test_ambiguous_trainer_call_requires_checkpoint_recovery(tmp_path):
    from tinymath.train.orchestration import select_epochs

    calls, saved = [], {}

    def train(*args):
        calls.append(args[2])
        checkpoint = fixture_checkpoint(*args)
        saved[args[2]] = checkpoint
        if args[1] == 1:
            raise RuntimeError("synthetic lost acknowledgement")
        return checkpoint

    path = tmp_path / "fixture.json"
    with pytest.raises(RuntimeError, match="acknowledgement"):
        select_epochs(fixture_training_plan(), path, train, lambda c: .4)
    with pytest.raises(RuntimeError, match="ambiguous prior"):
        select_epochs(fixture_training_plan(), path, train, lambda c: .4)
    assert len(calls) == 1
    result = select_epochs(fixture_training_plan(), path, train, lambda c: .4, recover=saved.get)
    assert len(calls) == 2 and result["selected_epoch"] == 1


def test_concurrent_fixture_call_cannot_dispatch_duplicate_epoch(tmp_path):
    from tinymath.train.orchestration import select_epochs

    path = tmp_path / "fixture.json"
    plan = fixture_training_plan()

    def train(*args):
        with pytest.raises(FileExistsError):
            select_epochs(plan, path, lambda *a: pytest.fail(), lambda c: .4)
        return fixture_checkpoint(*args)

    assert select_epochs(plan, path, train, lambda c: .4)["selected_epoch"] == 1


@pytest.mark.parametrize("changed", ["source_commit", "pool_sha256", "policy_sha256",
                                     "snapshot_sha256"])
def test_resume_rejects_changed_source_pool_policy_or_snapshot(tmp_path, changed):
    from tinymath.train.orchestration import select_epochs

    path = tmp_path / "fixture.json"
    select_epochs(fixture_training_plan(), path, fixture_checkpoint, lambda c: .4)
    value = "e" * (40 if changed == "source_commit" else 64)
    with pytest.raises(ValueError, match="identity differs"):
        select_epochs(fixture_training_plan(**{changed: value}), path,
                      lambda *a: pytest.fail(), lambda c: .4)


def five_fixture_selections(tmp_path):
    from tinymath.train.orchestration import select_epochs
    from tinymath.train.sft import VARIANTS

    return {v: {0: select_epochs(fixture_training_plan(v), tmp_path / f"{v}.json",
                                fixture_checkpoint, lambda c: .5)} for v in VARIANTS}


def test_common_seed_summary_has_null_sd_and_fixed_order_ties(tmp_path):
    from tinymath.train.orchestration import common_seed_summary

    report = common_seed_summary(five_fixture_selections(tmp_path))
    assert report["best_model_only"] == "V2"
    assert report["approved_seeds"] == [0] and not report["seed_uncertainty_available"]
    assert all(c["seed_sd"] is None for c in report["configs"].values())


def test_d15_half_point_band_and_maximum_are_applied(tmp_path):
    from tinymath.train.orchestration import common_seed_summary

    results = five_fixture_selections(tmp_path)
    result = results["V3a"][0]
    for score, expected in ((.504, "V2"), (.51, "V3a")):
        result["validation_accuracy"] = score
        for row in result["epoch_results"].values():
            row["validation_accuracy"] = score
        assert common_seed_summary(results)["best_model_only"] == expected


@pytest.mark.parametrize("mode", ["missing", "extra_seed", "unequal_policy", "partial_epoch"])
def test_common_seed_or_selection_schema_mismatch_is_rejected(tmp_path, mode):
    from tinymath.train.orchestration import common_seed_summary

    results = five_fixture_selections(tmp_path)
    if mode == "missing":
        results.pop("V4b")
    elif mode == "extra_seed":
        results["V2"][1] = results["V2"][0]
    elif mode == "unequal_policy":
        results["V2"][0]["plan"]["bindings"]["policy_sha256"] = "f" * 64
    else:
        results["V2"][0]["epoch_results"].pop("2")
    with pytest.raises(ValueError):
        common_seed_summary(results)


def test_pilot_fixture_finishes_200_steps_and_20_probes_without_gpu_claim():
    from tinymath.train.orchestration import pilot_fixture

    seen = []

    def step(number):
        seen.append(number)
        return {"step": number, "loss": 2 / number, "seconds": .1,
                "completion_tokens": 10, "peak_memory_bytes": 4096}

    def probe(questions):
        assert len(questions) == 20 and all(q.startswith("Synthetic") for q in questions)
        return ["synthetic output"] * 20

    report = pilot_fixture(fixture_training_plan(), step, probe)
    assert seen == list(range(1, 201)) and report["loss_decreased"]
    assert not report["GPU_measurement"] and not report["validation_accuracy_reported"]


@pytest.mark.parametrize("code", [10, 11, 12, 20])
def test_all_production_stage_entries_refuse_before_operation_when_ineligible(code, tmp_path):
    from tinymath.train.orchestration import execute_stage

    def denied(*args, **kwargs):
        return SimpleNamespace(returncode=code, stdout="synthetic blocked parent", stderr="")

    for task in ("T4.2", "T4.3", "T4.4", "T4.5-V2"):
        with pytest.raises(PermissionError, match="blocked parent"):
            execute_stage(tmp_path, task, {}, {}, lambda: pytest.fail(), runner=denied)
    assert not list(tmp_path.iterdir())


def test_synthetic_receipt_cannot_authorize_real_stage(tmp_path):
    from tinymath.train.orchestration import execute_stage

    def ready(*args, **kwargs):
        return SimpleNamespace(returncode=0, stdout="", stderr="")
    with pytest.raises(PermissionError, match="real stage"):
        execute_stage(tmp_path, "T4.3", fixture_training_plan(), {},
                      lambda: pytest.fail(), runner=ready)


def test_launch_authority_is_separate_and_bound_to_exact_request():
    from tinymath.train.orchestration import validate_launch
    from tinymath.utils.config import config_hash

    request = {"task": "T4.3", "scope": "production-training", "run_id": "synthetic-test"}
    subject = config_hash(request)
    approval = {"stage": "LAUNCH", "request_sha256": subject, "human_authorizations": {
        h: {"human": h, "stage": "LAUNCH", "subject_sha256": subject,
            "reference": "SYNTHETIC TEST RECORD, NOT HUMAN APPROVAL", "record_sha256": "e" * 64}
        for h in ("rayyan", "rija")}}
    assert validate_launch(approval, request) == subject
    with pytest.raises(PermissionError):
        validate_launch(approval, {**request, "run_id": "different"})
    approval["human_authorizations"].pop("rija")
    with pytest.raises(PermissionError, match="valid lead LAUNCH"):
        validate_launch(approval, request)


def test_gpu_backend_missing_launch_file_stops_before_git_or_model(monkeypatch, tmp_path):
    from tinymath.train import runtime

    monkeypatch.setattr(runtime, "require_readiness", lambda *a, **kw: None)
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "0")
    monkeypatch.setenv("WORLD_SIZE", "1")
    args = SimpleNamespace(mode="train", config_id="V2", output=tmp_path / "checkpoints/x",
                           snapshot="no-model", run_id="synthetic", max_wall_seconds=30)
    with pytest.raises(PermissionError, match="LAUNCH authorization"):
        runtime.run_training(args, DEFAULTS, tmp_path)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("failure", ["missing_launch", "wrong_source", "dirty_source"])
def test_ready_production_still_requires_bound_launch_and_clean_source(
    monkeypatch, tmp_path, failure,
):
    from tinymath.train import orchestration as orch
    from tinymath.utils.config import config_hash

    def ready(*args, **kwargs):
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    def git_output(command, **kwargs):
        if command[-1] == "--porcelain":
            return " M changed.py" if failure == "dirty_source" else ""
        return "a" * 40

    monkeypatch.setattr(orch.subprocess, "check_output", git_output)
    request = {**fixture_training_plan()["bindings"], "scope": "production-training",
               "task": "T4.3", "config_id": "V2", "seed": 0, "learning_rate": 2e-5,
               "epochs": 2, "run_id": "synthetic-test", "max_wall_seconds": 60,
               "resource_plan_sha256": "e" * 64}
    if failure == "wrong_source":
        request["source_commit"] = "f" * 40
    subject = config_hash(request)
    authorization = {"stage": "LAUNCH", "request_sha256": subject,
                     "human_authorizations": {
                         h: {"human": h, "stage": "LAUNCH", "subject_sha256": subject,
                             "reference": "SYNTHETIC RECORD ONLY", "record_sha256": "e" * 64}
                         for h in ("rayyan", "rija")}}
    if failure == "missing_launch":
        authorization = {}
    with pytest.raises(PermissionError):
        orch.execute_stage(tmp_path, "T4.3", request, authorization,
                           lambda: pytest.fail("unapproved operation"), runner=ready)


@pytest.mark.parametrize("lr,seed", [(1e-5, 0), (2e-5, 1), (2e-5, False)])
def test_adopted_policy_rejected_before_runtime_metadata_io(monkeypatch, tmp_path, lr, seed):
    from tinymath.train import runtime
    from tinymath.train.sft import DEFAULTS

    monkeypatch.setattr(runtime, "require_readiness", lambda *a, **kw: None)
    monkeypatch.setattr(runtime, "load_yaml", lambda *a: pytest.fail("unapproved real I/O"))
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "0")
    monkeypatch.setenv("WORLD_SIZE", "1")
    args = SimpleNamespace(mode="train", config_id="V2", lr=lr, seed=seed,
                           micro_batch=2, output=tmp_path / "checkpoints/new",
                           snapshot="unused", run_id="synthetic", max_wall_seconds=30,
                           authorization=tmp_path / "not-read.json",
                           authorization_sha256="a" * 64, resource_plan_sha256="b" * 64)
    with pytest.raises(ValueError, match="learning rate|seed"):
        runtime.run_training(args, DEFAULTS, tmp_path)


@pytest.mark.parametrize("task,variant,handoff", [
    ("T4.2", "V2", "HO-12"), ("T4.3", "V4a", "HO-13"),
    ("T4.4", "V3b", "HO-14"), ("T4.5-V4b", "V4b", "HO-14"),
])
def test_real_stage_requires_accepted_matching_pool_before_io(
    monkeypatch, tmp_path, task, variant, handoff,
):
    from tinymath.train import orchestration as orch
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        if command[-1] == handoff:
            return SimpleNamespace(
                returncode=10, stdout="pool not published or hash differs", stderr="",
            )
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(orch.subprocess, "check_output", lambda *a, **kw: pytest.fail("source I/O"))
    request = {**fixture_training_plan(variant)["bindings"], "scope": "production-training",
               "task": task, "config_id": variant, "seed": 0, "learning_rate": 2e-5,
               "epochs": 2, "run_id": "synthetic-test", "max_wall_seconds": 60,
               "resource_plan_sha256": "e" * 64}
    with pytest.raises(PermissionError, match="pool not published"):
        orch.execute_stage(
            tmp_path, task, request, {}, lambda: pytest.fail("real operation"), runner=runner,
        )
    assert calls[-1][-1] == handoff


@pytest.mark.parametrize("task,variant", [("T4.2", "V3a"), ("T4.5-V2", "V4a")])
def test_real_stage_rejects_parent_config_mismatch(tmp_path, task, variant):
    from tinymath.train import orchestration as orch
    request = {**fixture_training_plan(variant)["bindings"], "scope": "production-training",
               "task": task, "config_id": variant, "seed": 0, "learning_rate": 2e-5,
               "epochs": 2, "run_id": "synthetic-test", "max_wall_seconds": 60,
               "resource_plan_sha256": "e" * 64}
    with pytest.raises(PermissionError, match="parent"):
        orch.execute_stage(tmp_path, task, request, {}, lambda: pytest.fail(),
                           runner=lambda *a, **kw: SimpleNamespace(
                               returncode=0, stdout="", stderr="",
                           ))


def test_shared_trl_trainer_on_cpu(tmp_path, monkeypatch):
    import math

    torch = pytest.importorskip("torch")
    pytest.importorskip("trl")
    from tokenizers import Tokenizer
    from tokenizers.models import WordLevel
    from tokenizers.pre_tokenizers import WhitespaceSplit
    from transformers import (
        AutoModelForCausalLM,
        GPT2Config,
        GPT2LMHeadModel,
        PreTrainedTokenizerFast,
    )

    from tinymath.eval.prompts import build_messages, render
    from tinymath.eval.scorer import score_item
    from tinymath.train.runtime import build_trainer
    from tinymath.train.sft import (
        DEFAULTS,
        prepare_example,
        training_kwargs,
        write_checkpoint_receipt,
    )
    from tinymath.utils.io import atomic_write_text

    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("TRANSFORMERS_OFFLINE", "1")
    torch.manual_seed(0)
    torch.set_num_threads(1)
    words = ["[UNK]", "[PAD]", "[EOS]", "The", "final", "answer", "is", "4.", "6."]
    backend = Tokenizer(WordLevel({word: i for i, word in enumerate(words)}, unk_token="[UNK]"))
    backend.pre_tokenizer = WhitespaceSplit()
    tokenizer = PreTrainedTokenizerFast(tokenizer_object=backend, unk_token="[UNK]",
                                         pad_token="[PAD]", eos_token="[EOS]")

    def template(messages, *, add_generation_prompt, tokenize):
        text = " ".join(f"{item['role']} {item['content']}" for item in messages)
        return text + (" assistant " if add_generation_prompt else " [EOS]")

    monkeypatch.setattr(tokenizer, "apply_chat_template", template)
    prepared = [prepare_example(
        {"id": str(i), "problem": question, "solution": answer},
        tokenizer, render_fn=render,
        build_messages_fn=lambda q, system: build_messages("zero_shot", q, system=system),
    ) for i, (question, answer) in enumerate(
        [("What is 2 + 2?", "The final answer is 4."), ("3 + 3?", "The final answer is 6.")]
    )]
    for example in prepared:
        boundary = example["prompt_tokens"]
        assert example["labels"][:boundary] == [-100] * boundary
        assert example["labels"][boundary:] == example["input_ids"][boundary:]
        assert example["labels"][-1] == tokenizer.eos_token_id

    model = GPT2LMHeadModel(GPT2Config(
        vocab_size=len(tokenizer), n_positions=128, n_embd=16, n_layer=1, n_head=1,
        bos_token_id=None, eos_token_id=tokenizer.eos_token_id,
        pad_token_id=tokenizer.pad_token_id,
    ))
    before = [p.detach().clone() for p in model.parameters()]
    kwargs = training_kwargs(DEFAULTS, lr=2e-5, micro_batch=2, seed=0,
                             bf16_supported=False, output_dir=tmp_path / "training")
    # A one-step fixture has no warmup. The production schedule remains unchanged.
    kwargs.update(use_cpu=True, warmup_steps=0, fp16=False, bf16=False, max_steps=1,
                  gradient_accumulation_steps=1, save_strategy="no")
    trainer = build_trainer(model, tokenizer, prepared, kwargs)
    batch = trainer.data_collator(prepared)
    assert (batch["labels"][batch["attention_mask"] == 0] == -100).all()
    output = trainer.train()
    assert output.global_step == 1 and math.isfinite(output.training_loss)
    assert any(not torch.equal(old, new) for old, new in zip(before, model.parameters()))
    checkpoint = tmp_path / "checkpoint"
    trainer.save_model(str(checkpoint))
    write_checkpoint_receipt(checkpoint, tokenizer, {"scope": "synthetic_cpu"})
    reloaded = AutoModelForCausalLM.from_pretrained(checkpoint, local_files_only=True).eval()
    assert all(torch.equal(a, b) for a, b in zip(model.parameters(), reloaded.parameters()))
    assert next(reloaded.parameters()).device.type == "cpu"
    input_ids = torch.tensor([prepared[0]["input_ids"][:prepared[0]["prompt_tokens"]]])
    with torch.inference_mode():
        generated = reloaded.generate(input_ids, attention_mask=torch.ones_like(input_ids),
                                      max_new_tokens=1, do_sample=False)
    completion = generated[0, input_ids.shape[1]:]
    assert completion.numel() == 1
    score = score_item(tokenizer.decode(completion, skip_special_tokens=True), "4", "length")
    report = {"loss": output.training_loss, "generated_tokens": 1, "correct": score.correct}
    path = tmp_path / "smoke.json"
    atomic_write_text(path, json.dumps(report, allow_nan=False))
    assert json.loads(path.read_text()) == report


def test_measures_optimizer_steps_with_gradient_accumulation():
    from tinymath.train.pilot import PILOT_STEPS, PilotMeasurements
    import numpy as np

    times = iter(range(PILOT_STEPS * 2))
    cuda = SimpleNamespace(synchronize=lambda: None, max_memory_allocated=lambda: 1024,
                           max_memory_reserved=lambda: 2048)
    measurements = PilotMeasurements(cuda, clock=lambda: next(times))
    for step in range(1, PILOT_STEPS + 1):
        measurements.on_step_begin(None, None, None)
        for _ in range(2):
            measurements.record_microbatch(np.array([[-100, -100, 7, 2, -100]]))
        state = SimpleNamespace(global_step=step)
        measurements.on_step_end(None, state, None)
        measurements.on_log(None, state, None, logs={"loss": 201.0 - step})
    result = measurements.summary(examples=65, batch_size=32, epochs=2, physical_gpus=2)
    assert result["optimizer_steps"] == 200
    assert result["loss_decreased"]
    assert result["supervised_tokens_per_second"] == 4
    assert result["projected_full_optimizer_steps"] == 6
    assert result["projected_full_training_gpu_hours"] == 12 / 3600
    assert result["peak_allocated_bytes"] == 1024


def test_rejects_out_of_order_step_and_incomplete_measurements():
    from tinymath.train.pilot import PILOT_STEPS, PilotMeasurements
    import numpy as np

    times = iter([0, 1])
    measurements = PilotMeasurements(SimpleNamespace(synchronize=lambda: None),
                                     clock=lambda: next(times))
    measurements.on_step_begin(None, None, None)
    measurements.record_microbatch(np.array([[-100, 2]]))
    with pytest.raises(ValueError, match="step or measurement"):
        measurements.on_step_end(None, SimpleNamespace(global_step=2), None)
    with pytest.raises(ValueError, match="200 optimizer steps"):
        measurements.summary(examples=32, batch_size=32, epochs=2, physical_gpus=2)


def test_independent_pilot_authorization_is_bound_to_single_lead_and_request(tmp_path):
    from tinymath.train.orchestration import validate_launch
    from tinymath.utils.config import config_hash

    (tmp_path / "OWNERS.yaml").write_text("independent_leads: true\n", encoding="utf-8")
    request = {"task": "T4.2", "pilot_optimizer_steps": 200}
    subject = config_hash(request)
    for lead in ("rayyan", "rija"):
        authorization = {"stage": "LAUNCH", "request_sha256": subject,
                         "human_authorizations": {
                             lead: {"human": lead, "stage": "LAUNCH",
                                    "subject_sha256": subject, "reference": "synthetic fixture",
                                    "record_sha256": "a" * 64}}}
        assert validate_launch(authorization, request, root=tmp_path) == subject
        with pytest.raises(PermissionError):
            validate_launch(authorization, {**request, "pilot_optimizer_steps": 201}, root=tmp_path)

def test_question_only_validation_probe_matches_locked_sample_without_full_split(tmp_path):
    from tinymath.train.pilot import load_validation_sample
    from tinymath.utils.config import config_hash

    splits = tmp_path / "data/splits"
    splits.mkdir(parents=True)
    configs = tmp_path / "configs/train"
    configs.mkdir(parents=True)
    full = splits / "gsm8k_val.jsonl"
    rows = [{"id": f"val-{i:03d}", "question": f"Problem {i}", "answer": "gold"}
            for i in reversed(range(500))]
    full.write_bytes("".join(json.dumps(row) + "\n" for row in rows).encode())
    source_sha = hashlib.sha256(full.read_bytes()).hexdigest()
    manifest = splits / "MANIFEST.json"
    manifest.write_text(json.dumps({"files": [{"path": full.name, "sha256": source_sha}]}),
                        encoding="utf-8")
    expected, _ = load_validation_sample(tmp_path)
    questions = [{"id": pid, "question": question} for pid, question in expected]
    probe = tmp_path / "validation_probe.json"
    probe.write_text(json.dumps(questions), encoding="utf-8")
    pin = {
        "split_manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
        "validation_split_sha256": source_sha,
        "sample_ids_sha256": config_hash({"ids": [pid for pid, _ in expected]}),
        "questions_sha256": hashlib.sha256(probe.read_bytes()).hexdigest(),
    }
    pin_path = configs / "t42_validation_probe.json"
    pin_path.write_text(json.dumps(pin), encoding="utf-8")
    full.unlink()
    assert load_validation_sample(tmp_path, probe) == (expected, source_sha)

    questions[0]["answer"] = "leaked"
    probe.write_text(json.dumps(questions), encoding="utf-8")
    with pytest.raises(ValueError, match="probe hash differs"):
        load_validation_sample(tmp_path, probe)
    pin["questions_sha256"] = hashlib.sha256(probe.read_bytes()).hexdigest()
    pin_path.write_text(json.dumps(pin), encoding="utf-8")
    with pytest.raises(ValueError, match="question-only validation records"):
        load_validation_sample(tmp_path, probe)
