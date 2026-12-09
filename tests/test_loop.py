"""D12 scripted-generator orchestration; every response is synthetic fixture text."""

from dataclasses import replace
from unittest.mock import Mock

import pytest

from tinymath.agent import loop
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
