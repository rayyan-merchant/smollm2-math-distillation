"""Prompt fixtures plus opt-in checks against the actual pinned tokenizer."""

import copy
import importlib
import os
import sys

import pytest
import yaml

from tinymath.eval import make_golden, prompts


class FixtureTokenizer:
    """Synthetic tokenizer for API logic only; never used to generate goldens."""

    def apply_chat_template(self, messages, *, add_generation_prompt, tokenize):
        assert tokenize is False
        turns = [dict(message) for message in messages]
        if turns[0]["role"] != "system":
            turns.insert(0, {"role": "system", "content": "fixture native default"})
        text = "".join(f"<{row['role']}>{row['content']}</turn>" for row in turns)
        return text + ("<assistant>" if add_generation_prompt else "")


@pytest.fixture
def tokenizer():
    if os.environ.get("TINYMATH_PROMPT_TOKENIZER_CHECK") != "1":
        pytest.skip("Set TINYMATH_PROMPT_TOKENIZER_CHECK=1 for real pinned tokenizer checks")
    from tinymath.utils.tokens import get_student_tokenizer

    return get_student_tokenizer(make_golden.student_revision())


@pytest.mark.parametrize("prompt_id", ["zero_shot", "v1"])
@pytest.mark.parametrize("system", ["default", "math"])
def test_prompt_builder_has_exact_declared_user_template(prompt_id, system):
    question = "A fixture containing {braces} and \\frac{1}{2}?"
    messages = prompts.build_messages(prompt_id, question, system=system)
    template = prompts.ZERO_SHOT if prompt_id == "zero_shot" else prompts.V1
    assert messages == [
        {"role": "system", "content": prompts.prompt_config()["system_prompts"][system]},
        {"role": "user", "content": template.replace("{question}", question)},
    ]


def test_system_ablation_changes_only_the_system_message():
    default = prompts.build_messages("zero_shot", "Synthetic question?", make_golden.EXEMPLARS)
    math = prompts.build_messages("zero_shot", "Synthetic question?", make_golden.EXEMPLARS, "math")
    assert default[1:] == math[1:]
    assert default[0] != math[0]
    assert math[0]["content"] == prompts.MATH_SYSTEM


def test_five_shot_keeps_provided_order_and_assistant_solutions():
    examples = copy.deepcopy(make_golden.EXEMPLARS)
    before = copy.deepcopy(examples)
    messages = prompts.build_messages("zero_shot", "New question?", examples)
    assert len(messages) == 12
    for index, example in enumerate(examples):
        assert messages[1 + 2 * index] == {
            "role": "user", "content": prompts.ZERO_SHOT.replace("{question}", example["question"]),
        }
        assert messages[2 + 2 * index] == {"role": "assistant", "content": example["solution"]}
    assert examples == before


@pytest.mark.parametrize("prompt_id,question,fewshot,system", [
    ("unknown", "Question?", None, "default"),
    ("zero_shot", "", None, "default"),
    ("zero_shot", "Question?", None, "unknown"),
    ("zero_shot", "Question?", [], "default"),
    ("zero_shot", "Question?", make_golden.EXEMPLARS[:4], "default"),
    ("v1", "Question?", make_golden.EXEMPLARS, "default"),
    ("zero_shot", "Question?", [make_golden.EXEMPLARS[0]] * 5, "default"),
    ("zero_shot", "Question?", [{"question": "Q", "solution": ""}] * 5, "default"),
])
def test_invalid_prompt_inputs_are_refused(prompt_id, question, fewshot, system):
    with pytest.raises(ValueError):
        prompts.build_messages(prompt_id, question, fewshot, system)


def test_training_and_inference_use_the_same_renderer_without_mutating_messages():
    messages = prompts.build_messages("zero_shot", "Synthetic question?")
    before = copy.deepcopy(messages)
    tokenizer = FixtureTokenizer()
    inference = prompts.render(tokenizer, messages)
    training = prompts.render(tokenizer, messages, completion=r"The final answer is \boxed{5}.")
    assert training.startswith(inference)
    assert training.endswith(r"The final answer is \boxed{5}.</turn>")
    assert messages == before


@pytest.mark.parametrize("messages,system", [
    ([], "default"),
    ([{"role": "assistant", "content": "answer"}], "default"),
    ([{"role": "user", "content": "question"}], "unknown"),
    ([{"role": "system", "content": "wrong system"},
      {"role": "user", "content": "question"}], "default"),
    ([{"role": "user", "content": "one"}, {"role": "user", "content": "two"}], "default"),
])
def test_invalid_render_conversations_are_refused(messages, system):
    with pytest.raises(ValueError):
        prompts.render(FixtureTokenizer(), messages, system)


def test_different_real_chat_template_is_refused():
    tokenizer = FixtureTokenizer()
    tokenizer.chat_template = "a different template"
    with pytest.raises(ValueError, match="differs"):
        prompts.render(tokenizer, prompts.build_messages("zero_shot", "Synthetic question?"))


def test_training_prefix_drift_is_refused():
    class DriftingTokenizer(FixtureTokenizer):
        def apply_chat_template(self, messages, *, add_generation_prompt, tokenize):
            if not add_generation_prompt:
                return "different training template"
            return super().apply_chat_template(
                messages, add_generation_prompt=add_generation_prompt, tokenize=tokenize,
            )

    with pytest.raises(ValueError, match="evaluation prompt prefix"):
        prompts.render(
            DriftingTokenizer(), prompts.build_messages("zero_shot", "Q?"), completion="A",
        )


def test_default_discovery_uses_rendered_behavior():
    assert make_golden.discover_default(FixtureTokenizer()) == "fixture native default"


def test_discovery_refuses_missing_implicit_default():
    class NoDefault(FixtureTokenizer):
        def apply_chat_template(self, messages, *, add_generation_prompt, tokenize):
            if messages[0]["role"] != "system":
                return "no system message"
            return super().apply_chat_template(
                messages, add_generation_prompt=add_generation_prompt, tokenize=tokenize,
            )

    with pytest.raises(ValueError, match="could not be inferred"):
        make_golden.discover_default(NoDefault())


@pytest.mark.parametrize("status", ["DRAFT", "READY"])
def test_generator_refuses_rewriting_live_harness_artifacts(tmp_path, status):
    path = tmp_path / "handoffs/HO-07.md"
    path.parent.mkdir()
    path.write_text(f"---\nstatus: {status}\n---\nSynthetic record")
    with pytest.raises(ValueError, match="revoke"):
        make_golden._require_unpublished(tmp_path)


@pytest.mark.parametrize("field", ["schema_version", "system_prompts", "templates"])
def test_invalid_configuration_is_refused(tmp_path, monkeypatch, field):
    config = prompts.prompt_config()
    config[field] = None
    path = tmp_path / "configs/prompts.yaml"
    path.parent.mkdir()
    path.write_text(yaml.safe_dump(config))
    monkeypatch.setenv("TINYMATH_ROOT", str(tmp_path))
    with pytest.raises((ValueError, TypeError)):
        prompts.prompt_config()


def test_real_pinned_default_is_native_equivalent(tokenizer):
    discovered = make_golden.discover_default(tokenizer)
    assert discovered == prompts.prompt_config()["system_prompts"]["default"]
    user = {"role": "user", "content": "Synthetic equivalence probe"}
    assert tokenizer.apply_chat_template([user], add_generation_prompt=True, tokenize=False) == (
        tokenizer.apply_chat_template(
            [{"role": "system", "content": discovered}, user],
            add_generation_prompt=True, tokenize=False,
        )
    )


def test_real_tokenizer_matches_all_twelve_golden_prompts(tokenizer):
    actual = make_golden.golden_text(tokenizer)
    expected = (prompts.ROOT / "tests/golden_prompts.txt").read_text(encoding="utf-8")
    assert actual == expected
    assert actual.count("=== ") == 12


@pytest.mark.parametrize("system", ["default", "math"])
@pytest.mark.parametrize("question", make_golden.QUESTIONS)
def test_real_training_render_has_same_prompt_and_native_end_of_turn(tokenizer, system, question):
    messages = prompts.build_messages("zero_shot", question, system=system)
    inference = prompts.render(tokenizer, messages, system)
    completion = r"The final answer is \boxed{5}."
    training = prompts.render(tokenizer, messages, system, completion=completion)
    assert training.startswith(inference)
    native_completion = tokenizer.apply_chat_template(
        [*messages, {"role": "assistant", "content": completion}],
        add_generation_prompt=False, tokenize=False,
    )
    assert training == native_completion
    assert training[len(inference):].startswith(completion)
    assert len(training) > len(inference) + len(completion)


@pytest.mark.skipif(os.environ.get("TINYMATH_PROMPT_EXEMPLARS_CHECK") != "1",
                    reason="Real locked exemplar check requires a usable HO-06")
def test_real_locked_exemplar_ids_and_selection_rule():
    sys.path.insert(0, str(prompts.ROOT / "scripts/coord"))
    coordination = importlib.import_module("common")
    unmet = coordination.handoff_unmet("HO-06", "rija")
    if unmet:
        pytest.fail("Locked exemplar acceptance requires HO-06: " + "; ".join(x[0] for x in unmet))
    import json
    import random

    from tinymath.data.loaders import load_split

    rows = load_split("gsm8k_train")
    ids = json.loads((prompts.ROOT / "data/splits/fewshot_ids.json").read_text())
    eligible = [row["id"] for row in rows if 2 <= len(row["solution"].splitlines()) <= 4]
    assert len(ids) == len(set(ids)) == 5
    assert ids == random.Random(43).sample(eligible, 5)
    assert set(ids) <= {row["id"] for row in rows}


def test_d21_selected_renderer_and_frozen_pilot_hashes():
    import hashlib

    from tinymath.eval.format_pilot import CANDIDATE, PILOT_CONTROL

    assert prompts.ZERO_SHOT == CANDIDATE
    assert hashlib.sha256(prompts.ZERO_SHOT.encode()).hexdigest() == (
        "479478b49fa73b888c035cf8cbba08acf331efff3c35e2da17ca7945ed7890a8"
    )
    assert hashlib.sha256(PILOT_CONTROL.encode()).hexdigest() == (
        "d29aeca8a4314eec10614accb51fc52f215a46e38c71063f54ac707ef3814366"
    )
    assert hashlib.sha256(prompts.V1.encode()).hexdigest() == (
        "017946384b295950dd18a2974d497aab8c2796efd670771095f3c16a52795046"
    )
    assert prompts.prompt_config()["chat_template_sha256"] == (
        "872be49dbb638044ad01b60388f48d469ff2980e5f0dccdc22ec907db54d0788"
    )
    assert prompts.prompt_config()["system_prompts"]["default"] == (
        "You are a helpful AI assistant named SmolLM, trained by Hugging Face"
    )


def test_real_d21_renderer_does_not_collapse_historical_pilot_arms(tokenizer):
    from tinymath.eval.format_pilot import CANDIDATE, PILOT_CONTROL, render_pair

    question = "Synthetic D21 regression: what is 2 + 3?"
    pair = render_pair(tokenizer, question)
    assert pair["control"]["prompt_sha256"] != pair["candidate"]["prompt_sha256"]
    assert PILOT_CONTROL.replace("{question}", question) in pair["control"]["prompt"]
    assert CANDIDATE.replace("{question}", question) in pair["candidate"]["prompt"]
    assert prompts.render(tokenizer, prompts.build_messages("zero_shot", question)) == (
        pair["candidate"]["prompt"]
    )
