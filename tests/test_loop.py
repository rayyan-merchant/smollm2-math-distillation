"""D12 scripted-generator orchestration; every response is synthetic fixture text."""

import json
import subprocess
from dataclasses import replace
from unittest.mock import Mock

import pytest

from tinymath.agent import loop, v6_submit
from tinymath.agent.loop import (
    Candidate,
    Config,
    GenerationFailure,
    ScriptedGenerator,
    compare_saved_candidates,
    majority_answer,
    majority_vote_batch,
    solve_batch,
)


def valid(answer="2", n_tokens=10):
    return Candidate(f"Counted {answer} items. \\boxed{{{answer}}}", "stop", n_tokens)


def rejected(answer="2", n_tokens=11):
    return Candidate(f"\\boxed{{{answer}}}", "stop", n_tokens)


def test_greedy_pass_stops_immediately_and_counts_actual_tokens():
    backend = ScriptedGenerator({"q": (valid(),)})
    result = solve_batch(["q"], backend, Config())[0]
    assert result.answer == "2" and result.n_candidates == 1 and result.total_tokens == 10
    assert result.method == "verified" and len(backend.calls) == 1
    assert backend.calls[0]["params"]["temperature"] == 0
    assert result.trace[0]["batch_position"] == 0


def test_second_candidate_pass_and_batched_unresolved_only():
    backend = ScriptedGenerator({"first": (valid(),), "second": (rejected(), valid("3", 12))})
    results = solve_batch(["first", "second"], backend, Config(temperature=.7))
    assert [r.n_candidates for r in results] == [1, 2]
    assert backend.calls[0]["questions"] == ["first", "second"]
    assert backend.calls[1]["questions"] == ["second"]
    assert backend.calls[1]["params"]["temperature"] == .7
    assert backend.calls[1]["params"]["top_p"] == .95
    assert results[1].total_tokens == 23


@pytest.mark.parametrize("fallback,expected", [("majority", "3"), ("greedy", "2")])
def test_all_fail_use_d12_fallback_and_never_exceed_five(fallback, expected):
    backend = ScriptedGenerator({"q": tuple(rejected(x) for x in ("2", "3", "3", "3", "2"))})
    result = solve_batch(["q"], backend, Config(fallback=fallback))[0]
    assert result.answer == expected and result.n_candidates == 5
    assert result.total_tokens == 55 and len(backend.calls) == 5


@pytest.mark.parametrize("answers,expected", [
    (["2", "3", "3", "2", "4"], "2"),
    ([None, "3", "3", "2", "2"], None),
    ([None, None, None, None, None], None),
    (["1/2", ".5", "0.50", "2", None], "1/2"),
])
def test_majority_ties_to_greedy_and_normalizes_numeric_equivalence(answers, expected):
    assert majority_answer(answers) == expected


def test_majority_has_no_verifier_or_calculator_decision_dependency(monkeypatch):
    monkeypatch.setattr(loop, "verify", Mock(side_effect=AssertionError("must stay tool free")))
    backend = ScriptedGenerator({"q": tuple(rejected("2") for _ in range(5))})
    result = majority_vote_batch(["q"], backend, Config())[0]
    assert result.answer == "2" and result.n_candidates == 5 and result.total_tokens == 55
    assert result.checks == {} and len(backend.calls) == 5


def test_no_arbitrary_live_callable_can_bypass_original_parent_and_stage_guards():
    backend = Mock()
    with pytest.raises(PermissionError):
        solve_batch(["q"], backend, Config())
    backend.assert_not_called()


def test_generation_failure_retains_known_traces_and_does_not_retry():
    backend = ScriptedGenerator({"q": (rejected(),)})
    with pytest.raises(GenerationFailure) as error:
        solve_batch(["q"], backend, Config())
    assert len(backend.calls) == 2
    assert len(error.value.partial_traces[0]) == 1
    assert error.value.attempted_indices == (0,)


def test_invalid_batch_result_does_not_silently_misalign_questions(monkeypatch):
    original = ScriptedGenerator.__call__
    monkeypatch.setattr(ScriptedGenerator, "__call__", lambda *a: [])
    backend = ScriptedGenerator({"q": (valid(),)})
    with pytest.raises(GenerationFailure, match="ValueError"):
        solve_batch(["q"], backend, Config())
    monkeypatch.setattr(ScriptedGenerator, "__call__", original)


def test_predeclared_stream_reuse_reports_physical_and_algorithmic_budgets_separately():
    streams = [[valid("2", 3)] + [rejected("3", 7)] * 4]
    with pytest.raises(PermissionError):
        compare_saved_candidates(["q"], streams, Config())
    row = compare_saved_candidates(["q"], streams, Config(), reuse_declared=True)[0]
    assert row["v6"].n_candidates == 1 and row["v6"].total_tokens == 3
    assert row["v6"].answer == "2" and row["majority"].answer == "3"
    assert row["physical_n_candidates"] == 5 and row["physical_generated_tokens"] == 31
    assert row["v6_counts_are_algorithmic_prefix_only"] is True


@pytest.mark.parametrize("kwargs", [
    {"max_candidates": 6}, {"max_candidates": 4}, {"temperature": .9},
    {"fallback": "repair"}, {"seed": True}, {"max_new_tokens": 1024},
    {"answer_format": "marked"}, {"enabled": frozenset({"C3"})},
])
def test_unapproved_policies_rejected(kwargs):
    with pytest.raises(ValueError):
        Config(**kwargs)


@pytest.mark.parametrize("kwargs", [
    {"n_tokens": 0}, {"n_tokens": True}, {"n_tokens": 513},
    {"finish_reason": "error"}, {"text": "x" * 40000},
])
def test_invalid_generation_metadata_rejected(kwargs):
    with pytest.raises(ValueError):
        replace(valid(), **kwargs)


def test_static_no_reference_data_dependency():
    import ast
    import inspect

    from tinymath.agent import runtime, verifier

    for module in (loop, runtime, verifier):
        tree = ast.parse(inspect.getsource(module))
        imported = [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        assert not any(n == "tinymath.data" or n.startswith("tinymath.data.") for n in imported)
        assert not any(isinstance(n, ast.arg) and n.arg in {"gold", "gold_answer"}
                       for n in ast.walk(tree))


def test_natural_answer_loop_and_majority_use_legacy_extraction():
    candidate = Candidate("2+3=5. The final answer is 5", "stop", 12)
    assert solve_batch(["q"], ScriptedGenerator({"q": (candidate,)}), Config())[0].answer == "5"
    backend = ScriptedGenerator({"q": (candidate,) * 5})
    assert majority_vote_batch(["q"], backend, Config())[0].answer == "5"


def test_sampling_seeds_are_distinct_and_independent_of_active_batch():
    first = ScriptedGenerator({"a": (valid(),), "b": (rejected(),) * 5})
    second = ScriptedGenerator({"b": (rejected(),) * 5})
    solve_batch(["a", "b"], first, Config())
    solve_batch(["b"], second, Config())
    seeds = [call["params"]["seeds"][-1] for call in first.calls]
    assert seeds == [call["params"]["seeds"][0] for call in second.calls]
    assert len(set(seeds)) == 5
    assert first.calls[0]["params"]["seeds"][0] != seeds[0]


QUESTION = "What is 2 + 3?"
GOOD = Candidate("2+3=5. \\boxed{5}", "stop", 7)
BAD = Candidate("2+3=4. \\boxed{4}", "stop", 8)


def test_shared_stream_report_separates_physical_and_prefix_counts():
    from tinymath.agent.v6_validation import summarize

    rows = compare_saved_candidates(
        [QUESTION],
        [[GOOD, BAD, BAD, BAD, BAD]],
        Config(),
        reuse_declared=True,
    )
    report = summarize(rows, ["5"], score=lambda answer, gold: answer == gold)
    assert report["physical"] == {"candidates": 5, "generated_tokens": 39}
    assert report["methods"]["v6"]["mean_candidates"] == 1
    assert report["methods"]["v6"]["mean_generated_tokens"] == 7
    assert report["methods"]["v6"]["accuracy"] == 1
    assert report["methods"]["majority"]["accuracy"] == 0
    assert report["paired"]["majority"]["v6_minus_baseline"] == 1
    assert report["verifier"]["precision"] == report["verifier"]["recall"] == 1
    assert report["failure_categories"]["verifier:C1"] == 4


@pytest.mark.parametrize(
    "stream,method,count",
    [
        ((BAD, GOOD), "verified", 2),
        ((BAD, BAD, BAD, BAD, BAD), "majority_fallback", 5),
    ],
)
def test_demo_regeneration_and_fallback(stream, method, count):
    from tinymath.agent.demo import solve_user_question

    scripted = ScriptedGenerator({QUESTION: stream})
    answer = solve_user_question(None, QUESTION, backend_factory=lambda _: scripted)
    assert answer.method == method and answer.n_candidates == count
    assert [call["params"]["candidate_index"] for call in scripted.calls] == list(range(count))


@pytest.mark.parametrize("scoring_fails", [False, True])
def test_shared_synthetic_pipeline_and_cross_output_replay(tmp_path, monkeypatch, scoring_fails):
    import json

    from tinymath.agent import v6_hf
    from tinymath.agent import v6_validation as stage
    from tinymath.utils.io import sha256_file

    config = Config()
    protocol = tmp_path / stage.PROTOCOL
    protocol.parent.mkdir(parents=True)
    protocol.write_text(json.dumps({"policy": config.manifest(), "ids": []}))
    driver = tmp_path / stage.DRIVER
    driver.parent.mkdir(parents=True)
    driver.write_text("synthetic driver")
    prior = tmp_path / "canonical.json"
    prior.write_text(json.dumps({
        "status": "pass", "checks": {"V2": {"checkpoint_sha256": "a" * 64}},
    }))
    envelope = {
        "purpose": "synthetic_qualification", "source_commit": "b" * 40,
        "checkpoint_sha256": "a" * 64, "driver_source_sha256": sha256_file(driver),
        "runtime_receipt_sha256": sha256_file(prior), "max_questions": 4,
        "max_generated_tokens": 10240, "max_wall_seconds": 600,
    }
    scripted = ScriptedGenerator({
        question: (rejected(), valid(gold), valid(gold), valid(gold), valid(gold))
        for question, gold in zip(stage.SYNTHETIC, stage.SYNTHETIC_GOLD, strict=True)
    })
    scripted.input_tokens = scripted.padded_input_tokens = 40
    scripted.runtime = {"fixture": True}
    scripted.effective_calls = [
        {"candidate_index": 0, "batch_size": 4, "generation_config": {"do_sample": False}},
        *[
            {"candidate_index": i, "batch_size": 1, "generation_config": {
                "do_sample": True, "temperature": .5, "top_p": .95,
            }}
            for i in range(1, 5) for _ in stage.SYNTHETIC
        ],
    ]
    scripted.effective_calls[1]["logits_processor"] = [{
        "class": "transformers.generation.logits_process.TopPLogitsWarper",
        "fields": {"filter_value": float("-inf"), "top_p": .95},
    }]
    scripted.compile_calls = {"setup": 0, "decode": 0}
    monkeypatch.setattr(stage, "validate_authorization", Mock())
    monkeypatch.setattr(stage, "validation_rows", Mock(side_effect=AssertionError("data read")))
    monkeypatch.setattr(
        stage.final_eval, "_verified_config", Mock(return_value=(
            {}, {"checkpoints": {"0": {"sha256": "a" * 64}}}, None, None, None,
        )),
    )
    monkeypatch.setattr(v6_hf, "build_sampling_backend", Mock(return_value=scripted))

    def prepare(questions, backend, cfg, authorization, *, root):
        return questions(authorization), backend(authorization, cfg)

    monkeypatch.setattr(stage, "prepare_production_backend", prepare)
    original = stage.summarize
    output = tmp_path / "output-a"

    def summarize(rows, gold):
        assert (output / "runtime-evidence.json").is_file()
        assert not (output / "summary.json").exists()
        if scoring_fails:
            raise ValueError("scoring failed")
        return original(rows, gold, score=lambda answer, target: answer == target)

    monkeypatch.setattr(stage, "summarize", summarize)
    if scoring_fails:
        with pytest.raises(ValueError, match="scoring failed"):
            stage.run_shared(tmp_path, config, envelope, output, prior)
        assert not (output / "summary.json").exists()
    else:
        stage.run_shared(tmp_path, config, envelope, output, prior)
    evidence = json.loads((output / "runtime-evidence.json").read_bytes())
    assert evidence["torch_compile_calls"] == {"setup": 0, "decode": 0}
    fields = evidence["effective_calls"][1]["logits_processor"][0]["fields"]
    assert fields == {"filter_value": {"nonfinite_float": "-Infinity"}, "top_p": .95}
    if scoring_fails:
        assert json.loads((output / "attempt.json").read_bytes())["status"] == "failed"
        return
    report = json.loads((output / "summary.json").read_bytes())
    assert all(report[key] == value for key, value in evidence.items())
    assert report["status"] == "synthetic_sampling_pass"
    assert json.loads((output / "attempt.json").read_bytes())["status"] == "complete"
    assert report["physical_candidates"] == 20
    assert report["metrics"]["methods"]["v6"]["accuracy"] == 1
    assert report["metrics"]["methods"]["v6"]["mean_candidates"] == 2
    assert report["metrics"]["methods"]["greedy"]["accuracy"] == 0
    assert report["metrics"]["methods"]["majority"]["accuracy"] == 1
    assert report["metrics"]["paired"]["greedy"]["v6_minus_baseline"] == 1
    assert report["torch_compile_calls"] == {"setup": 0, "decode": 0}
    with pytest.raises(PermissionError, match="already consumed"):
        stage.run_shared(tmp_path, config, {**envelope, "human_authorizations": {}},
                         tmp_path / "output-b", prior)
    assert not (tmp_path / "output-b").exists()
    stage.validation_rows.assert_not_called()


@pytest.fixture
def kaggle_launch(monkeypatch, tmp_path):
    from tinymath.utils.io import sha256_file

    template = tmp_path / "runner.py"
    template.write_text("AUTH = __V6_AUTHORIZATION_JSON__", encoding="utf-8")
    envelope = {
        "purpose": "synthetic_qualification",
        "mode": "shared",
        "submission_protocol": "local-kaggle-v1",
        "max_wall_seconds": 600,
        "provider_max_seconds": 900,
        "automatic_retries": 0,
        "paid_budget_usd": 0,
        "kaggle_runner_sha256": sha256_file(template),
    }
    monkeypatch.setattr(v6_submit, "JOURNAL", tmp_path / "persistent")
    monkeypatch.setattr(v6_submit, "validate_authorization", lambda *_: None)
    return template, envelope


@pytest.mark.parametrize("validation", [False, True])
def test_ambiguous_submission_consumes_subject(monkeypatch, kaggle_launch, tmp_path, validation):
    template, envelope = kaggle_launch
    if validation:
        envelope.update(purpose="validation_tuning", max_wall_seconds=5400,
                        provider_max_seconds=6000)
    calls = []

    def push(args, **kwargs):
        stage = v6_submit.Path(args[4])
        metadata = json.loads((stage / "kernel-metadata.json").read_bytes())
        assert metadata["is_private"]
        datasets = [v6_submit.VALIDATION_DATASET] if validation else []
        sources = [v6_submit.CHECKPOINT_SOURCE]
        if validation:
            sources.append(v6_submit.QUALIFICATION_KERNEL)
        assert metadata["dataset_sources"] == datasets
        assert metadata["kernel_sources"] == sources
        assert args[-4:] == [
            "--accelerator", "NvidiaTeslaT4", "--timeout", "6000" if validation else "900",
        ]
        assert kwargs == {"check": True, "timeout": 120}
        assert len(list(v6_submit.JOURNAL.glob("*.json"))) == 1
        calls.append(args)
        raise subprocess.TimeoutExpired(args, 120)

    monkeypatch.setattr(v6_submit.subprocess, "run", push)
    with pytest.raises(subprocess.TimeoutExpired):
        v6_submit.submit(tmp_path, template, envelope)
    with pytest.raises(PermissionError, match="already consumed"):
        v6_submit.submit(
            tmp_path / "other-checkout", template, {**envelope, "human_authorizations": {}},
        )
    assert len(calls) == 1


def test_changed_runner_never_claims(monkeypatch, kaggle_launch, tmp_path):
    template, envelope = kaggle_launch
    template.write_text("changed", encoding="utf-8")
    monkeypatch.setattr(v6_submit.subprocess, "run", lambda *a, **k: pytest.fail("submitted"))
    with pytest.raises(PermissionError, match="exact local Kaggle runner"):
        v6_submit.submit(tmp_path, template, envelope)
    assert not v6_submit.JOURNAL.exists()


def test_runtime_metadata_encodes_nested_nonfinite_values():
    from tinymath.agent.v6_validation import encode_runtime_metadata

    observed = {"nested": (float("nan"), [float("inf"), {"mask": float("-inf")}]), "n": 1.25}
    encoded = json.loads(json.dumps(encode_runtime_metadata(observed), allow_nan=False))
    assert encoded == {
        "nested": [
            {"nonfinite_float": "NaN"},
            [{"nonfinite_float": "Infinity"}, {"mask": {"nonfinite_float": "-Infinity"}}],
        ],
        "n": 1.25,
    }
    assert observed["nested"][1][1]["mask"] == float("-inf")


@pytest.mark.parametrize(("reply", "selected", "answer"), [
    ("2", 2, "3"), ("1", None, "2"), ("ABSTAIN", None, "2"), ("2 because", None, "2"),
])
def test_hybrid_demo_keeps_c3_mandatory_and_falls_back(reply, selected, answer):
    from tinymath.agent.demo import solve_hybrid_user_question

    scripted = ScriptedGenerator({
        QUESTION: (Candidate(valid().text, "length", 10), valid("3"), valid(), valid(), valid()),
    })

    def judge(question, candidates):
        assert question == QUESTION
        assert [c["index"] for c in candidates] == [2, 3, 4, 5]
        assert set(candidates[0]) == {"index", "candidate_text", "C1_passed", "C2_passed"}
        return reply

    result = solve_hybrid_user_question(None, QUESTION, backend_factory=lambda _: scripted,
                                        judge=judge)
    assert result.selected_index == selected
    assert result.answer == answer
    assert ("Majority fallback" in result.method) == (selected is None)


def test_demo_key_loader_respects_environment_and_reads_only_key(tmp_path, monkeypatch):
    from tinymath.agent.demo import load_demo_key

    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    (tmp_path / ".env").write_text(
        'UNRELATED_SECRET=private\nOPENAI_API_KEY="synthetic-test-key"\n', encoding="utf-8",
    )
    assert load_demo_key(tmp_path)
    import os

    assert os.environ["OPENAI_API_KEY"] == "synthetic-test-key"
    assert "UNRELATED_SECRET" not in os.environ
    monkeypatch.setenv("OPENAI_API_KEY", "existing-server-value")
    assert load_demo_key(tmp_path)
    assert os.environ["OPENAI_API_KEY"] == "existing-server-value"
    monkeypatch.delenv("OPENAI_API_KEY")
