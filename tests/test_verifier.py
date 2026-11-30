"""Handcrafted verifier and live-entry guard fixtures; no real dataset or model."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from tinymath.agent import runtime
from tinymath.agent.loop import Candidate, Config, fingerprint, solve_batch
from tinymath.agent.verifier import DEFAULT_CHECKS, verify


def check(text, name, question="There are 2 and 3 items.", **kwargs):
    return verify(question, text, enabled=frozenset({name}), **kwargs).checks[name]


def test_default_pass_checks_written_arithmetic_answer_support_and_box():
    result = verify("How many are 2 plus 3?", r"2+3=5. The final answer is \boxed{5}.")
    assert result.passed and result.final_answer == "5"
    assert set(result.checks) == DEFAULT_CHECKS


def test_wrong_arithmetic_fails_and_unparsable_is_reported_ignored():
    assert not check(r"2+3=6. \boxed{6}", "C1").passed
    result = check(r"2/0=3. \boxed{3}", "C1")
    assert result.passed and "1 unparsable" in result.detail
    assert check(r"Counted 5 items. \boxed{5}", "C1").passed
    assert not check(r"Counted 5 items. \boxed{5}. Then 2+3=6.", "C1").passed


def test_answer_support_excludes_the_box_itself():
    assert not check(r"The final answer is \boxed{5}.", "C2").passed
    assert check(r"Counted 5 items. \boxed{5}", "C2").passed
    assert check(r"1/2+1/2=1. \boxed{1}", "C2").passed
    assert not check(r"2+3=5. \boxed{8}", "C2").passed


@pytest.mark.parametrize("text,finish", [
    (r"2+3=5. \boxed{5}", "length"),
    (r"2+3=5. \boxed{answer}", "stop"),
    (r"2+3=5. \boxed{5", "stop"),
])
def test_legacy_numeric_format_and_natural_stop_required(text, finish):
    assert not check(text, "C3", finish_reason=finish).passed


@pytest.mark.parametrize("text", [
    r"Counted -2 items. \boxed{-2}", r"1/2=0.5. \boxed{0.5}",
])
def test_optional_how_many_plausibility(text):
    assert not check(text, "C5", question="How many items?").passed
    assert check(text, "C5", question="What is the signed value?").passed


def test_optional_first_step_grounding_has_explicit_simple_derivations():
    assert check(r"2+3=5. \boxed{5}", "C4").passed
    assert not check(r"7+2=9. \boxed{9}", "C4").passed


@pytest.mark.parametrize("kwargs", [
    {"enabled": frozenset()}, {"enabled": frozenset({"C6"})},
    {"enabled": {"C1"}}, {"answer_format": "marked"}, {"finish_reason": "unknown"},
])
def test_unknown_or_unapproved_policy_rejected(kwargs):
    with pytest.raises(ValueError):
        verify("Synthetic?", r"1=1. \boxed{1}", **kwargs)


def test_long_and_code_like_responses_do_not_execute():
    assert not verify("Synthetic?", "x" * 40000).passed
    assert not verify("Synthetic?", "__import__('os').system('must-not-run')").passed


def envelope(cfg, questions):
    record = {
        "task": "T6.3", "stage": "LAUNCH", "purpose": "validation_tuning", "mode": "v6",
        "policy_sha256": fingerprint(cfg.manifest()), "source_commit": "a" * 40,
        "questions_sha256": fingerprint(questions), "checkpoint_sha256": "b" * 64,
        "runtime_receipt_sha256": "c" * 64, "driver_source_sha256": "d" * 64,
        "max_questions": len(questions), "max_generated_tokens": len(questions) * 5 * 512,
        "max_wall_seconds": 60,
    }
    subject = fingerprint(record)
    record["human_authorizations"] = {
        human: {"human": human, "stage": "LAUNCH", "subject_sha256": subject,
                "reference": "SYNTHETIC FIXTURE ONLY", "record_sha256": "e" * 64}
        for human in ("rija", "rayyan")
    }
    return record


def ready(*args, **kwargs):
    assert args[0][-2:] == ["T6.3", "--finish"]
    return SimpleNamespace(returncode=0, stdout="", stderr="")


def git(*args):
    return "" if args[0] == "status" else "a" * 40


@pytest.mark.parametrize("returncode", [10, 11, 12, 20])
def test_blocked_stale_wrong_owner_or_done_parent_never_calls_real_io(
    tmp_path, monkeypatch, returncode,
):
    monkeypatch.setenv("TINYMATH_LEAD", "rija")
    reader, factory = Mock(), Mock()
    runner = Mock(return_value=SimpleNamespace(returncode=returncode, stdout="denied", stderr=""))
    with pytest.raises(PermissionError):
        runtime.prepare_production_backend(reader, factory, Config(), {}, root=tmp_path,
                                           runner=runner)
    reader.assert_not_called()
    factory.assert_not_called()


@pytest.mark.parametrize("identity,skip", [("rayyan", False), ("rija", True)])
def test_identity_and_skip_cannot_bypass_official_parent_check(
    tmp_path, monkeypatch, identity, skip,
):
    monkeypatch.setenv("TINYMATH_LEAD", identity)
    if skip:
        monkeypatch.setenv("TINYMATH_SKIP_FETCH", "1")
    reader, factory, runner = Mock(), Mock(), Mock()
    with pytest.raises(PermissionError):
        runtime.prepare_production_backend(reader, factory, Config(), {}, root=tmp_path,
                                           runner=runner)
    runner.assert_not_called()
    reader.assert_not_called()
    factory.assert_not_called()


@pytest.mark.parametrize("change", ["missing", "policy", "stage", "subject", "source", "budget"])
def test_unapproved_stage_rejected_before_real_reader_or_factory(tmp_path, monkeypatch, change):
    monkeypatch.setenv("TINYMATH_LEAD", "rija")
    cfg, questions = Config(), ["Synthetic question?"]
    authorization = envelope(cfg, questions)
    if change == "missing":
        del authorization["human_authorizations"]["rayyan"]
    elif change == "subject":
        authorization["human_authorizations"]["rija"]["subject_sha256"] = "f" * 64
    else:
        field = {"policy": "policy_sha256", "stage": "stage", "source": "source_commit",
                 "budget": "max_questions"}[change]
        authorization[field] = 0 if change == "budget" else "invalid"
    reader, factory = Mock(), Mock()
    with pytest.raises(PermissionError):
        runtime.prepare_production_backend(reader, factory, cfg, authorization, root=tmp_path,
                                           runner=ready, git_fn=git)
    reader.assert_not_called()
    factory.assert_not_called()


def test_input_binding_checked_before_factory_and_prepared_backend_can_run(tmp_path, monkeypatch):
    monkeypatch.setenv("TINYMATH_LEAD", "rija")
    cfg, questions = Config(), ["How many items?"]
    factory = Mock(return_value=lambda q, p: [Candidate(r"1+1=2. \boxed{2}", "stop", 9)])
    with pytest.raises(PermissionError):
        runtime.prepare_production_backend(lambda _: ["Different"], factory, cfg,
                                           envelope(cfg, questions), root=tmp_path,
                                           runner=ready, git_fn=git)
    factory.assert_not_called()
    actual, backend = runtime.prepare_production_backend(lambda _: questions, factory, cfg,
                                                         envelope(cfg, questions), root=tmp_path,
                                                         runner=ready, git_fn=git)
    assert solve_batch(actual, backend, cfg)[0].answer == "2"
    with pytest.raises(PermissionError):
        solve_batch(actual, backend, cfg)
    with pytest.raises(PermissionError):
        solve_batch(["Changed"], backend, cfg)
    with pytest.raises(PermissionError):
        solve_batch(actual, backend, Config(temperature=.7))


def test_dirty_or_unadopted_source_fails_before_actual_io(tmp_path, monkeypatch):
    monkeypatch.setenv("TINYMATH_LEAD", "rija")
    cfg, questions = Config(), ["Synthetic?"]
    reader, factory = Mock(), Mock()
    with pytest.raises(PermissionError):
        runtime.prepare_production_backend(reader, factory, cfg, envelope(cfg, questions),
                                           root=tmp_path, runner=ready,
                                           git_fn=lambda *a: "dirty")
    reader.assert_not_called()
    factory.assert_not_called()


def test_real_entry_does_not_accept_a_boolean_fixture_or_approval_flag(tmp_path, monkeypatch):
    monkeypatch.setenv("TINYMATH_LEAD", "rija")
    reader, factory = Mock(), Mock()
    authorization = {"approved": True, "fixture": True}
    with pytest.raises(PermissionError):
        runtime.prepare_production_backend(reader, factory, Config(), authorization,
                                           root=tmp_path, runner=ready, git_fn=git)
    reader.assert_not_called()
    factory.assert_not_called()


@pytest.mark.parametrize("text", [
    "2+3=5. The final answer is 5", r"2+3=5. \boxed{5}",
    r"\boxed{4} then \boxed{5}",
])
def test_c3_reuses_legacy_extraction(text):
    from tinymath.eval.scorer import extract_answer
    result = verify("Synthetic?", text, enabled=frozenset({"C3"}))
    assert result.passed and result.final_answer == extract_answer(text).answer


@pytest.mark.parametrize("text", ["The final answer is 5", r"The final answer is \boxed{5}"])
def test_c2_excludes_selected_legacy_declaration(text):
    assert not check(text, "C2").passed
    assert check("Counted 5 items. " + text, "C2").passed
