"""Kaggle may expand gzip inputs; both layouts must remain hash-bound."""

import gzip
import hashlib
import importlib.util
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "t34_worker",
    Path(__file__).parent / "kaggle/t34-validation/run.py",
)
worker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(worker)


@pytest.mark.parametrize("expanded", [True, False])
def test_input_layouts_verify_decoded_content(tmp_path, expanded):
    raw = b'{"pool": [], "heldout": {}}'
    packed = gzip.compress(raw, mtime=0)
    (tmp_path / ("inputs.json" if expanded else "inputs.json.gz")).write_bytes(
        raw if expanded else packed,
    )
    assert worker.load_inputs(
        tmp_path, hashlib.sha256(packed).hexdigest(), hashlib.sha256(raw).hexdigest()
    ) == {"pool": [], "heldout": {}}


def test_modified_expanded_input_is_refused(tmp_path):
    (tmp_path / "inputs.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="hash"):
        worker.load_inputs(tmp_path, "a" * 64, "b" * 64)


def test_ambiguous_input_mount_is_refused(tmp_path):
    (tmp_path / "inputs.json").touch()
    (tmp_path / "inputs.json.gz").touch()
    with pytest.raises(ValueError, match="exactly one"):
        worker.load_inputs(tmp_path, "a" * 64, "b" * 64)


def test_vendor_nvidia_tool_is_found_outside_path(tmp_path, monkeypatch):
    tool = tmp_path / "nvidia-smi"
    tool.touch()
    monkeypatch.setattr(worker.shutil, "which", lambda name: None)
    assert worker.find_nvidia_smi([tool]) == str(tool)


def test_missing_nvidia_tool_returns_none(monkeypatch):
    monkeypatch.setattr(worker.shutil, "which", lambda name: None)
    assert worker.find_nvidia_smi([]) is None
