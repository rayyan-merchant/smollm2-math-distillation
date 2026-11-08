import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("env_manage", ROOT / "envs/manage.py")
manage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(manage)


def report_for(python, requirements, inputs):
    return {
        "mode": "train", "status": "passed", "gpu_smoke": True,
        "python_executable": str(python.resolve()), "python_version": "3.12.1",
        "python_minor": [3, 12], "system": "Linux",
        "requirements_sha256": manage.digest(requirements),
        "inputs_sha256": manage.digest(inputs),
    }


def test_no_unverified_lock_is_written(tmp_path):
    with pytest.raises(FileNotFoundError):
        manage.freeze("train", tmp_path / "python", tmp_path)
    assert not (tmp_path / "train.txt").exists()


@pytest.mark.parametrize("field,value", [
    ("status", "failed"), ("gpu_smoke", False), ("system", "Windows"),
    ("requirements_sha256", "stale"), ("inputs_sha256", "changed"),
    ("python_executable", "another-environment"), ("mode", "serve"),
])
def test_freeze_rejects_failed_or_stale_evidence(tmp_path, monkeypatch, field, value):
    python = tmp_path / "python"
    requirements = b"numpy==1.0\n"
    inputs = b"numpy\n"
    (tmp_path / "train.in").write_bytes(inputs)
    report = report_for(python, requirements, inputs)
    report[field] = value
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports/train.json").write_text(json.dumps(report))
    monkeypatch.setattr(manage, "frozen_requirements", lambda p: requirements)
    with pytest.raises(ValueError):
        manage.freeze("train", python, tmp_path)
    assert not (tmp_path / "train.txt").exists()


def test_freeze_records_observed_versions_and_replay_checks_hash(tmp_path, monkeypatch):
    python = tmp_path / "python"
    requirements = b"numpy==1.0\npyyaml==2.0\n"  # synthetic, not proposed locks
    inputs = b"numpy\npyyaml\n"
    (tmp_path / "train.in").write_bytes(inputs)
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports/train.json").write_text(json.dumps(
        report_for(python, requirements, inputs)
    ))
    monkeypatch.setattr(manage, "frozen_requirements", lambda p: requirements)
    manage.freeze("train", python, tmp_path)
    assert (tmp_path / "train.txt").read_bytes() == requirements
    monkeypatch.setattr(manage.sys, "version_info", (3, 12, 1))
    assert manage.replay_requirements("train", tmp_path) == tmp_path / "train.txt"
    (tmp_path / "train.txt").write_bytes(b"tampered==1\n")
    with pytest.raises(ValueError, match="hash"):
        manage.replay_requirements("train", tmp_path)


def test_environment_entrypoints_have_help():
    for script in [ROOT / "envs/manage.py", ROOT / "envs/smoke.py"]:
        result = subprocess.run(
            [sys.executable, str(script), "--help"], capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("failure", [False, True])
def test_bootstrap_isolates_stacks_and_freezes_only_after_smoke(tmp_path, monkeypatch, failure):
    monkeypatch.setenv("HF_HOME", str(tmp_path / "hf-cache"))
    root = tmp_path / "repo"
    (root / "envs").mkdir(parents=True)
    for mode in ["train", "serve"]:
        (root / "envs" / f"{mode}.in").write_text("numpy\n")
    monkeypatch.setattr(manage, "ROOT", root)
    monkeypatch.setattr(manage.platform, "system", lambda: "Linux")
    monkeypatch.setattr(manage.sys, "version_info", (3, 12, 1))
    monkeypatch.setattr(manage.shutil, "which", lambda name: "/tools/uv")
    frozen = Mock(return_value=root / "envs/placeholder.txt")
    monkeypatch.setattr(manage, "freeze", frozen)
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        if failure and any(str(arg).endswith("smoke.py") for arg in command):
            raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(manage.subprocess, "run", run)
    for mode in ["train", "serve"]:
        if failure:
            with pytest.raises(subprocess.CalledProcessError):
                manage.setup(mode, tmp_path / "environments", True, "a" * 40)
        else:
            manage.setup(mode, tmp_path / "environments", True, "a" * 40)
    assert frozen.call_count == (0 if failure else 2)
    installs = [command for command in calls if "--torch-backend" in command]
    assert len(installs) == 2
    assert "env-train" in installs[0][installs[0].index("--python") + 1]
    assert "env-serve" in installs[1][installs[1].index("--python") + 1]
    assert all("--system-site-packages" not in command for command in calls)
    creation = [command for command in calls if "venv" in command]
    assert all(command[0] == "/tools/uv" and "--seed" in command for command in creation)
