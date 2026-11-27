"""Synthetic capture tests; no GPU, subprocess or benchmark records."""

import importlib.util
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

SPEC = importlib.util.spec_from_file_location(
    "infra_capture", Path(__file__).with_name("collect.py")
)
capture = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(capture)
PINS = {
    "python": "3.13.16",
    "torch": "2.15.0+cu132",
    "transformers": "5.22.2",
    "tokenizers": "0.23.3",
    "numpy": "2.5.4",
    "cuda": "13.2",
}


def fixture(tmp_path, *, devices=1, dirty=False, lock="torch==2.15.0+cu132\n", audit_code=0):
    repo = tmp_path / "repo"
    source = repo / "src/tinymath/eval"
    source.mkdir(parents=True)
    (source / "canonical_hf.py").write_text("SETTINGS = " + repr(PINS))
    calls = []

    def run(args):
        calls.append(args)
        stdout, code = "", 0
        if args[:2] == ["git", "rev-parse"]:
            stdout = "fixture-commit\n"
        elif args[:2] == ["git", "status"]:
            stdout = " M source.py\n" if dirty else ""
        elif "--format=csv,noheader" in args:
            stdout = "Tesla T4, 580.178.04\n" * devices
        elif args[-2:] == ["pip", "freeze"]:
            stdout = lock
        elif "tinymath.eval.runtime_source_audit" in args:
            code = audit_code
            Path(args[-1]).write_text(
                json.dumps(
                    {"status": "SOURCE_CAPTURED_REVIEW_REQUIRED" if not code else "INCOMPLETE"}
                )
            )
        elif "-c" in args:
            stdout = json.dumps({"cuda": "13.2", "device_count": devices})
        return SimpleNamespace(stdout=stdout, stderr="", returncode=code)

    return repo, run, calls


def execute(tmp_path, *, expected_physical_gpus=1, **kwargs):
    repo, run, calls = fixture(tmp_path, **kwargs)
    result = capture.collect(
        repo,
        tmp_path / "output",
        "fixture-commit",
        run=run,
        expected_physical_gpus=expected_physical_gpus,
        versions=lambda: {k: PINS[k] for k in ("torch", "transformers", "tokenizers", "numpy")},
        python_version=lambda: PINS["python"],
    )
    return result, calls


def test_single_t4_capture_remains_review_only(tmp_path):
    result, calls = execute(tmp_path)
    assert result["status"] == "CAPTURED_REVIEW_REQUIRED"
    assert result["runtime_accessor_verified"] is False
    assert not result["model_constructed"] and not result["question_selection_performed"]
    assert "hf-source.json" in result["artifact_hashes"]
    assert not any("install" in call or "generate" in call for call in calls)


def test_two_gpus_stop_before_source_audit_or_torch_probe(tmp_path):
    result, calls = execute(tmp_path, devices=2)
    assert result["status"] == "EXPECTED_T4_ALLOCATION_NOT_PRESENT_STOP"
    assert not any("-c" in call or "tinymath.eval.runtime_source_audit" in call for call in calls)


def test_dirty_source_stops_before_gpu_commands(tmp_path):
    result, calls = execute(tmp_path, dirty=True)
    assert result["status"] == "SOURCE_NOT_APPROVED_OR_DIRTY"
    assert all(call[0] == "git" for call in calls)


def test_mismatch_records_actual_versions_without_install(tmp_path):
    repo, run, calls = fixture(tmp_path)
    result = capture.collect(
        repo,
        tmp_path / "output",
        "fixture-commit",
        run=run,
        versions=lambda: {"torch": "different-actual-version"},
        python_version=lambda: "different-python",
    )
    assert result["status"] == "MISMATCH_OR_INCOMPLETE_REVIEW_REQUIRED"
    assert result["mismatches"]["torch"]["observed"] == "different-actual-version"
    assert not result["packages_installed_or_upgraded"]


def test_credentials_in_lock_are_redacted_and_not_qualified(tmp_path):
    result, _ = execute(tmp_path, lock="pkg @ https://SECRET@example.invalid/pkg?token=HIDDEN\n")
    text = (tmp_path / "output/hf-lock.txt").read_text()
    assert "SECRET" not in text and "HIDDEN" not in text
    assert result["lock_redacted"] and result["status"] != "CAPTURED_REVIEW_REQUIRED"


def test_incomplete_source_audit_cannot_qualify(tmp_path):
    result, _ = execute(tmp_path, audit_code=2)
    assert result["status"] == "MISMATCH_OR_INCOMPLETE_REVIEW_REQUIRED"


def test_existing_output_is_never_overwritten(tmp_path):
    repo, run, calls = fixture(tmp_path)
    out = tmp_path / "output"
    out.mkdir()
    (out / "keep").write_text("original")
    with pytest.raises(ValueError, match="fresh"):
        capture.collect(repo, out, "fixture-commit", run=run)
    assert not calls and (out / "keep").read_text() == "original"


def test_timeout_preserves_incomplete_receipt(tmp_path):
    repo, _, _ = fixture(tmp_path)

    def timed_out(args):
        raise subprocess.TimeoutExpired(args, 1)

    result = capture.collect(repo, tmp_path / "output", "fixture-commit", run=timed_out)
    assert result["status"] == "INCOMPLETE"
    assert (tmp_path / "output/receipt.json").exists()
    assert not result["model_constructed"] and not result["generation_performed"]


def test_two_t4s_require_explicit_expected_allocation(tmp_path):
    result, _ = execute(tmp_path, devices=2, expected_physical_gpus=2)
    assert result["status"] == "CAPTURED_REVIEW_REQUIRED"
    assert result["expected_physical_GPU_count"] == 2
    assert len(result["GPU_devices"]) == 2
    assert not result["model_constructed"] and not result["generation_performed"]


def test_two_t4_request_rejects_single_device(tmp_path):
    result, calls = execute(tmp_path, expected_physical_gpus=2)
    assert result["status"] == "EXPECTED_T4_ALLOCATION_NOT_PRESENT_STOP"
    assert not any("-c" in call for call in calls)


def test_mixed_gpu_allocation_rejected(tmp_path):
    repo, run, calls = fixture(tmp_path, devices=2)

    def mixed(args):
        result = run(args)
        if "--format=csv,noheader" in args:
            result.stdout = "Tesla T4, 580.178.04\nNVIDIA A100, 580.178.04\n"
        return result

    result = capture.collect(
        repo,
        tmp_path / "output",
        "fixture-commit",
        run=mixed,
        expected_physical_gpus=2,
    )
    assert result["status"] == "EXPECTED_T4_ALLOCATION_NOT_PRESENT_STOP"
    assert not any("-c" in call for call in calls)


def test_invalid_gpu_count_rejected_before_output(tmp_path):
    repo, run, calls = fixture(tmp_path)
    with pytest.raises(ValueError, match="count"):
        capture.collect(
            repo, tmp_path / "output", "fixture-commit", run=run, expected_physical_gpus=3
        )
    assert not calls and not (tmp_path / "output").exists()
