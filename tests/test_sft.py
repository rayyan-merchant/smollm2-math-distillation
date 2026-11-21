"""Synthetic SFT data tests, independent of model weights and training pools."""

import importlib.util
import json
import os
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from tinymath.train.sft import (
    EncodedExample,
    bind_output,
    collate_examples,
    encode_example,
    exclusive_output,
    execution_source_hashes,
    read_pool,
    require_training_ready,
    run_training,
    training_arguments,
    validate_config,
    validate_student_pin,
    validate_system_policy,
)
from tinymath.utils.config import load_yaml
from tinymath.utils.io import sha256_file, write_jsonl
from tinymath.utils.manifest import write_manifest


class Tokenizer:
    eos_token_id = 0

    def encode(self, text, *, add_special_tokens):
        assert add_special_tokens is False
        return [0 if char == "~" else ord(char) for char in text]

    def decode(self, ids, *, skip_special_tokens):
        return "".join("~" if token == 0 else chr(token) for token in ids)


def messages(prompt_id, question, *, system):
    assert prompt_id == "zero_shot"
    return [{"role": "system", "content": system}, {"role": "user", "content": question}]


def render(tokenizer, turns, *, system, completion=None):
    prefix = str(turns) + "<assistant>"
    return prefix if completion is None else prefix + completion + "~\n"


def encode(solution="The final answer is 5.", **kwargs):
    return encode_example(
        {"problem": "Synthetic arithmetic?", "solution": solution, "gold_answer": "SECRET"},
        Tokenizer(), build_messages=messages, render=render, **kwargs,
    )


def test_loss_masks_every_prompt_token_and_supervises_completion_and_eos():
    example = encode()
    assert example.labels[:example.prompt_tokens] == [-100] * example.prompt_tokens
    assert example.labels[example.prompt_tokens:] == example.input_ids[example.prompt_tokens:]
    assert example.labels[-1] == Tokenizer.eos_token_id
    assert example.completion_tokens == len("The final answer is 5.") + 1
    assert "SECRET" not in Tokenizer().decode(example.input_ids, skip_special_tokens=False)


def test_padding_does_not_mask_real_eos_even_when_pad_is_eos():
    short, long = encode("5"), encode("A longer completion")
    batch = collate_examples([short, long], Tokenizer.eos_token_id)
    n = len(short.input_ids)
    assert batch["labels"][0][n - 1] == Tokenizer.eos_token_id
    assert batch["labels"][0][n:] == [-100] * (len(long.input_ids) - n)
    assert batch["attention_mask"][0] == [1] * n + [0] * (len(long.input_ids) - n)
    assert short.input_ids != batch["input_ids"][0]


def test_exact_length_is_allowed_but_one_token_over_is_refused():
    example = encode()
    assert encode(max_length=len(example.input_ids)) == example
    with pytest.raises(ValueError, match="truncation refused"):
        encode(max_length=len(example.input_ids) - 1)


@pytest.mark.parametrize("value", [None, "", "   "])
def test_empty_completions_refused(value):
    with pytest.raises(ValueError):
        encode(value)


def test_literal_end_of_turn_in_completion_is_refused():
    with pytest.raises(ValueError, match="after the completion"):
        encode("5~injected text")


def test_shared_renderer_receives_the_identical_messages_and_system():
    seen = []

    def recording(*args, **kwargs):
        seen.append((deepcopy(args[1]), kwargs.copy()))
        return render(*args, **kwargs)

    encode_example(
        {"problem": "Fixture?", "solution": "5"}, Tokenizer(),
        build_messages=messages, render=recording, system="math",
    )
    assert seen[0][0] == seen[1][0]
    assert seen[0][1] == {"system": "math"}
    assert seen[1][1] == {"system": "math", "completion": "5"}


def test_changed_token_boundary_refused():
    class BoundaryTokenizer(Tokenizer):
        def encode(self, text, **kwargs):
            ids = super().encode(text, **kwargs)
            return [999, *ids[1:]] if text.endswith("\n") else ids

    with pytest.raises(ValueError, match="boundary"):
        encode_example(
            {"problem": "Q", "solution": "5"}, BoundaryTokenizer(),
            build_messages=messages, render=render,
        )


@pytest.mark.parametrize("key,value", [
    ("epochs", 3), ("max_length", 512), ("learning_rate", 0.0001),
    ("micro_batch_size", 3), ("micro_batch_size", True), ("system", "unknown"),
    ("config_id", "V0"), ("effective_batch_size", 16), ("warmup_ratio", 0),
])
def test_config_refuses_unapproved_hyperparameters(key, value):
    config = load_yaml("configs/train/base.yaml")
    config[key] = value
    with pytest.raises(ValueError):
        validate_config(config)


def test_base_config_and_pinned_student_validate():
    assert validate_config(load_yaml("configs/train/base.yaml"))["epochs"] == 2
    assert validate_student_pin(load_yaml("configs/revisions.yaml"))["sha"]
    with pytest.raises(ValueError):
        validate_student_pin({"models": {"student": {"id": "wrong", "sha": "main"}}})


def test_empty_or_malformed_batches_refused():
    with pytest.raises(ValueError):
        collate_examples([], 0)
    with pytest.raises(ValueError):
        collate_examples([EncodedExample([1, 0], [1], 0)], 0)


@pytest.mark.parametrize("bf16", [False, True])
def test_training_arguments_keep_batch_budget_and_epoch_checkpoints(tmp_path, bf16):
    config = load_yaml("configs/train/base.yaml")
    args = training_arguments(config, tmp_path, 1, bf16=bf16, mode="train")
    assert args["per_device_train_batch_size"] * args["gradient_accumulation_steps"] == 32
    assert (args["bf16"], args["fp16"]) == (bf16, not bf16)
    assert args["save_strategy"] == "epoch" and args["save_only_model"] is False
    assert args["lr_scheduler_type"] == "cosine" and args["warmup_steps"] == 0.03
    assert args["num_train_epochs"] == 2 and args["max_steps"] == -1
    assert args["seed"] == args["data_seed"] == 1


@pytest.mark.parametrize("mode,steps", [("dry-run", 20), ("overfit", 200)])
def test_acceptance_modes_keep_only_the_final_checkpoint(tmp_path, mode, steps):
    args = training_arguments(load_yaml("configs/train/base.yaml"), tmp_path, 0,
                              bf16=False, mode=mode)
    assert args["max_steps"] == args["save_steps"] == steps
    assert args["save_strategy"] == "steps" and args["save_total_limit"] == 1


def test_training_guard_checks_harness_decision_and_the_selected_pool(tmp_path, monkeypatch):
    config = load_yaml("configs/train/base.yaml")
    (tmp_path / "DECISIONS.md").write_text(
        "| D3 | System | A default | DECIDED |\n", encoding="utf-8",
    )
    coordination = SimpleNamespace(
        unmet_conditions=Mock(return_value=[("HO-07 missing", "rija"), ("D19 TBD", "all")]),
        handoff_unmet=Mock(return_value=[("HO-12 missing", "riya")]),
    )
    monkeypatch.setattr(importlib.util, "spec_from_file_location", lambda *a: SimpleNamespace(
        loader=SimpleNamespace(exec_module=lambda module: None),
    ))
    monkeypatch.setattr(importlib.util, "module_from_spec", lambda spec: coordination)
    with pytest.raises(RuntimeError, match="HO-07 missing") as error:
        require_training_ready(tmp_path, config, "train")
    assert "D19 TBD" in str(error.value) and "HO-12 missing" in str(error.value)
    coordination.handoff_unmet.assert_called_once_with("HO-12", "rayyan")
    coordination.unmet_conditions.return_value = []
    require_training_ready(tmp_path, config, "dry-run")
    coordination.unmet_conditions.assert_called_with("T4.1", "rayyan", "finish")
    coordination.handoff_unmet.return_value = []
    require_training_ready(tmp_path, config, "train")


def test_missing_prerequisite_blocks_before_data_model_or_output(tmp_path, monkeypatch):
    from tinymath.train import sft

    monkeypatch.setattr(sft, "require_training_ready", Mock(side_effect=RuntimeError("D19 TBD")))
    pool = Mock()
    monkeypatch.setattr(sft, "read_pool", pool)
    with pytest.raises(RuntimeError, match="D19 TBD"):
        run_training(Path("configs/train/base.yaml"), root=tmp_path, out=tmp_path / "output")
    pool.assert_not_called()
    assert list(tmp_path.iterdir()) == []


def test_pool_input_must_match_its_manifest_and_config_directory(tmp_path):
    config = load_yaml("configs/train/base.yaml")
    pool = tmp_path / "data/pools/human"
    path = pool / "human_train.jsonl"
    rows = [{"id": "a", "problem_id": "p1", "problem": "Fixture?", "solution": "5"}]
    write_jsonl(path, rows)
    write_manifest(pool)
    card = tmp_path / "reports/pools/human_card.md"
    card.parent.mkdir(parents=True)
    card.write_text("Fixture pool card", encoding="utf-8")
    config["pool_binding"] = {
        "config_id": "V2", "role": "human", "data_path": config["data_path"],
        "data_sha256": sha256_file(path), "card_sha256": sha256_file(card),
    }
    assert read_pool(tmp_path, config)[0] == rows
    write_jsonl(path, [{**rows[0], "solution": "6"}])
    with pytest.raises(ValueError, match="differs"):
        read_pool(tmp_path, config)
    config["data_path"] = "data/raw/any.jsonl"
    config["pool_binding"]["data_path"] = config["data_path"]
    with pytest.raises(ValueError, match="approved pool"):
        read_pool(tmp_path, config)


@pytest.mark.parametrize("config_id,role", [("V3a", "verified"), ("V4a", "raw"),
                                         ("V3b", "verified"), ("V4b", "raw")])
def test_raw_verified_config_cannot_reuse_other_variants_binding(tmp_path, config_id, role):
    config = load_yaml("configs/train/base.yaml")
    config.update(config_id=config_id, pool_binding={
        "config_id": config_id, "role": role, "data_path": config["data_path"],
    })
    with pytest.raises(ValueError, match="exact human/raw/verified"):
        read_pool(tmp_path, config)


@pytest.mark.parametrize("choice,system", [("A", "default"), ("B", "math")])
def test_actual_system_must_match_adopted_policy(tmp_path, choice, system):
    (tmp_path / "DECISIONS.md").write_text(
        f"| D3 | Prompt | {choice} selected | DECIDED |\n", encoding="utf-8",
    )
    validate_system_policy(tmp_path, {"system": system})
    with pytest.raises(ValueError, match="adopted D3"):
        validate_system_policy(tmp_path, {"system": "math" if system == "default" else "default"})


def test_execution_provenance_changes_when_source_is_edited(tmp_path):
    source = tmp_path / "src/tinymath/train/sft.py"
    source.parent.mkdir(parents=True)
    script = tmp_path / "scripts/train_sft.py"
    script.parent.mkdir(parents=True)
    source.write_text("# Initial source", encoding="utf-8")
    script.write_text("# CLI", encoding="utf-8")
    before = execution_source_hashes(tmp_path)
    source.write_text("# Changed source", encoding="utf-8")
    assert before != execution_source_hashes(tmp_path)


def test_output_retry_and_resume_preserve_run_identity(tmp_path):
    out = tmp_path / "run"
    binding = {"config_hash": "hash", "seed": 0}
    bind_output(out, binding, None)
    bind_output(out, binding, None)
    with pytest.raises(ValueError, match="different run"):
        bind_output(out, {**binding, "seed": 1}, None)
    checkpoint = out / "checkpoint-20"
    checkpoint.mkdir()
    (checkpoint / "trainer_state.json").write_text("{}", encoding="utf-8")
    (checkpoint / "run_inputs.json").write_text(json.dumps(binding), encoding="utf-8")
    write_manifest(checkpoint)
    with pytest.raises(ValueError, match="explicit --resume"):
        bind_output(out, binding, None)
    bind_output(out, binding, checkpoint)
    (checkpoint / "trainer_state.json").write_text('{"changed":true}', encoding="utf-8")
    with pytest.raises(ValueError, match="checkpoint file"):
        bind_output(out, binding, checkpoint)


def test_concurrent_training_output_is_refused_without_removing_first_lock(tmp_path):
    out = tmp_path / "run"
    lock = tmp_path / ".run.training.lock"
    with exclusive_output(out):
        with pytest.raises(FileExistsError):
            with exclusive_output(out):
                pytest.fail("second writer entered")
        assert lock.is_file()
    assert not lock.exists()


@pytest.mark.skipif(os.environ.get("TINYMATH_SFT_TOKENIZER_CHECK") != "1",
                    reason="Explicit pinned tokenizer integration check")
@pytest.mark.parametrize("system", ["default", "math"])
def test_real_pinned_tokenizer_preserves_evaluation_prompt_and_eos(system):
    from transformers import AutoTokenizer

    from tinymath.eval.prompts import build_messages, render

    student = validate_student_pin(load_yaml("configs/revisions.yaml"))
    tokenizer = AutoTokenizer.from_pretrained(
        student["id"], revision=student["sha"], trust_remote_code=False,
    )
    row = {"problem": "What is 2 plus 3?", "solution": r"The final answer is \boxed{5}."}
    example = encode_example(
        row, tokenizer, build_messages=build_messages, render=render, system=system,
    )
    prefix = render(tokenizer, build_messages("zero_shot", row["problem"], system=system),
                    system=system)
    assert example.input_ids[:example.prompt_tokens] == tokenizer.encode(
        prefix, add_special_tokens=False,
    )
    assert example.labels[-1] == tokenizer.eos_token_id
