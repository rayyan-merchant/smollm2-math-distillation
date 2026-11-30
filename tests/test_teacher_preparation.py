"""Offline T3.14 synthetic fixtures only; never contacts an API or loads a dataset."""

from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from tinymath.data.balance import balance_to
from tinymath.data.hygiene import hygiene
from tinymath.data.match_budget import match
from tinymath.data.pools import build_fixture_pools, cap_candidates
from tinymath.data.verify import verify_pool
from tinymath.teacher.preparation import (
    SCOPE,
    SETTINGS,
    AmbiguousSubmission,
    FixtureLimits,
    ScriptedTransport,
    build_fixture_requests,
    fixture_report,
    fixture_shards,
    index_fixture_responses,
    load_fixture,
    require_production_ready,
    run_fixture,
    save_fixture,
)


def plan(candidates=4):
    return build_fixture_requests(
        [
            {
                "scope": SCOPE,
                "split": "gsm8k_train",
                "id": f"synthetic_{i}",
                "question": f"Synthetic training question {i}?",
            }
            for i in range(5)
        ],
        lambda question: [{"role": "user", "content": question}],
        candidates=candidates,
    )


def outcome(request, suffix="", **changes):
    return {
        "custom_id": request["custom_id"],
        "response_id": request["custom_id"] + suffix,
        "status": "completed",
        "model": SETTINGS["model"],
        "text": "Synthetic answer 2",
        "finish_reason": "stop",
        "latency_s": 0.1,
        "usage": {"input_tokens": 2, "output_tokens": 3},
        **changes,
    }


def transport(p, **changes):
    return ScriptedTransport({r["custom_id"]: [outcome(r, **changes)] for r in p["requests"]})


def test_five_problem_request_collect_report_and_shards():
    p = plan()
    assert len(p["requests"]) == 20
    assert p == plan() and len({r["custom_id"] for r in p["requests"]}) == 20
    t = transport(p)
    state = run_fixture(p, t, FixtureLimits())
    assert len(t.submitted) == 20 and state["reserved_microusd"] == 0
    assert state["spent_microusd"] == 20 * (2 * 2 + 3 * 5)
    run_fixture(p, t, FixtureLimits(), state=state)
    assert len(t.submitted) == 20
    shards = fixture_shards(p, state, problems_per_shard=2)
    assert [len(s["rows"]) for s in shards] == [8, 8, 4]
    report = fixture_report(p, state, lambda problem, text: True, lambda text: 3)
    assert report["requests"] == report["correct"] == 20
    assert report["ordered_pass_at_k"]["4"] == 1
    assert report["actual_mock_cost_microusd"] == 380
    assert report["not_live_teacher_quality"] is True
    assert report["provider_gpu_hours"] is None


@pytest.mark.parametrize(
    "field,value",
    [("gold_answer", "2"), ("solution", "Hint"), ("split", "gsm8k_val"), ("scope", "production")],
)
def test_forbidden_generation_material_rejected(field, value):
    problem = {
        "scope": SCOPE,
        "split": "gsm8k_train",
        "id": "synthetic_q",
        "question": "Synthetic?",
    }
    problem[field] = value
    with pytest.raises(ValueError):
        build_fixture_requests([problem], lambda q: [{"role": "user", "content": q}])


def test_interrupted_collect_resumes_without_second_submit(tmp_path):
    p = plan(candidates=1)
    t = transport(p)
    first = p["requests"][0]["custom_id"]
    t.outcomes[first][0]["interrupt_once"] = True
    checkpoints = []
    with pytest.raises(InterruptedError):
        run_fixture(p, t, FixtureLimits(), checkpoint=checkpoints.append)
    assert len(t.submitted) == 1 and checkpoints[-1]["reserved_microusd"] == 10000
    path = tmp_path / "synthetic-checkpoint.json"
    save_fixture(path, checkpoints[-1])
    state = run_fixture(p, t, FixtureLimits(), state=load_fixture(path))
    assert len(t.submitted) == 5 and state["reserved_microusd"] == 0


def test_ambiguous_submission_retains_liability_and_never_retries():
    p = plan(candidates=1)
    t = transport(p, submit_ambiguous=True)
    checkpoints = []
    with pytest.raises(AmbiguousSubmission):
        run_fixture(p, t, FixtureLimits(), checkpoint=checkpoints.append)
    with pytest.raises(AmbiguousSubmission):
        run_fixture(p, t, FixtureLimits(), state=checkpoints[-1])
    assert len(t.submitted) == 1
    assert checkpoints[-1]["reserved_microusd"] == 10000


def test_retry_uses_actual_cost_and_bounded_attempts():
    p = plan(candidates=1)
    t = transport(p)
    request = p["requests"][0]
    t.outcomes[request["custom_id"]] = [
        outcome(request, "-retry", status="retryable"),
        outcome(request, "-success"),
    ]
    state = run_fixture(p, t, FixtureLimits())
    assert state["attempts"] == 6 and state["spent_microusd"] == 114
    t = transport(p, status="retryable")
    state = run_fixture(p, t, replace(FixtureLimits(), max_attempts_per_candidate=1))
    assert set(r["status"] for r in state["records"].values()) == {"attempt_cap"}
    assert state["attempts"] == 5


@pytest.mark.parametrize(
    "changes",
    [
        {"model": "unapproved"},
        {"usage": None},
        {"status": "unknown"},
        {"usage": {"input_tokens": 1, "output_tokens": 769}},
    ],
)
def test_invalid_response_cannot_qualify_or_trigger_blind_resubmit(changes):
    p = plan(candidates=1)
    t = transport(p, **changes)
    with pytest.raises(ValueError):
        run_fixture(p, t, FixtureLimits())
    assert len(t.submitted) == 1


def test_stage_and_chain_liability_stop_before_submit():
    p = plan(candidates=1)
    t = transport(p)
    with pytest.raises(ValueError, match="liability"):
        run_fixture(p, t, replace(FixtureLimits(), stage_cap_microusd=9999))
    assert not t.submitted


def test_response_inventory_and_resume_tampering_rejected():
    p = plan(candidates=1)
    responses = [outcome(r) for r in p["requests"]]
    assert index_fixture_responses(p, list(reversed(responses))) == responses
    with pytest.raises(ValueError):
        index_fixture_responses(p, responses[:-1])
    with pytest.raises(ValueError):
        index_fixture_responses(p, responses + responses[:1])
    state = run_fixture(p, transport(p), FixtureLimits())
    state["records"][p["requests"][0]["custom_id"]]["result"] = None
    with pytest.raises(ValueError, match="matching result"):
        run_fixture(p, transport(p), FixtureLimits(), state=state)


@pytest.mark.parametrize("status", [0, 10, 11, 12, 20])
def test_all_live_entries_fail_closed_even_when_parent_ready(tmp_path, status):
    with pytest.raises(PermissionError):
        require_production_ready(
            tmp_path,
            runner=lambda *a, **kw: SimpleNamespace(
                returncode=status, stdout="readiness", stderr=""
            ),
        )
    assert not list(tmp_path.iterdir())


def extraction(text):
    import re

    found = re.findall(r"\\boxed\{([^{}]+)\}", text)
    return found[-1] if found else None


def row(i, candidate=0, tokens=30):
    return {
        "id": f"synthetic_{i}_{candidate}",
        "problem_id": f"synthetic_{i}",
        "problem": f"Synthetic exercise {i} about apples",
        "solution": "1+1=2.\nThe final answer is \\boxed{2}.",
        "gold_answer": "2",
        "n_completion_tokens": tokens,
        "verified": False,
        "meta": {"scope": SCOPE, "gold_kind": "gold"},
    }


@pytest.mark.parametrize(
    "text,reason",
    [
        ("", "empty"),
        ("No declaration", "no_answer"),
        ("\\boxed{1} and \\boxed{2}", "multiple_boxed"),
        ("<think> \\boxed{2}", "leaked_tags"),
        ("same\nsame\nsame\n\\boxed{2}", "loop"),
        ("中文中文中文 \\boxed{2}", "language_switch"),
    ],
)
def test_hygiene_reasons(text, reason):
    record = {**row(0), "solution": text}
    assert hygiene(record, 50, extract_fn=extraction)[1] == reason


def test_hygiene_cap_nested_conflicting_boxes_and_positive():
    assert hygiene(row(0), 50, extract_fn=extraction) == (True, "kept")
    assert hygiene(row(0), 20, extract_fn=extraction)[1] == "too_long"
    record = {**row(0), "solution": r"\boxed{\frac{1}{2}} and \boxed{\frac{1}{3}}"}
    assert hygiene(record, 50, extract_fn=lambda t: "1/3")[1] == "multiple_boxed"


def test_verified_reference_kinds_and_no_mutation():
    source = row(0)
    result = verify_pool([source], score_fn=lambda *a, **kw: True)
    assert result[0]["verified"] and source["verified"] is False
    voted = deepcopy(source)
    voted["meta"].update(gold_kind="voted", expected_answer="2")
    assert verify_pool([voted], score_fn=lambda *a, **kw: False)[0]["verified"] is False


def test_seeded_balancing_budget_and_end_to_end_fixture_pool():
    records = [row(i, j) for i in range(5) for j in range(2)]
    output = build_fixture_pools(
        records,
        cap_tokens=50,
        extract_fn=extraction,
        score_fn=lambda *a, **kw: True,
        decontam_fn=lambda rows: rows,
        extract_equations_fn=lambda text: [],
        check_equation_fn=lambda eq: "ok",
        encode_fn=lambda texts: np.eye(len(texts)),
        n=5,
    )
    assert output["scope"] == SCOPE and output["accepted_training_pool"] is False
    assert len(output["raw"]) == len(output["verified"]) == 5
    assert output["budget"]["achieved_relative_difference"] == 0
    assert all(r["verified"] for r in output["verified"])
    assert cap_candidates(records, seed=0) == cap_candidates(list(reversed(records)), seed=0)
    verified = [{**row(i), "verified": True} for i in range(5)]
    assert balance_to(records, verified, 5)[1]["n"] == 5
    with pytest.raises(ValueError, match="hard maximum"):
        match([{**row(9, tokens=9), "verified": True}], [row(8, tokens=10)], 1)
