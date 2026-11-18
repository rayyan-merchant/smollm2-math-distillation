"""Synthetic split preparation checks that never read benchmark files."""

import subprocess
from unittest.mock import Mock

import pytest

from tinymath.data import splits


def test_locked_preparation_fails_before_raw_io_or_output_changes(tmp_path, monkeypatch):
    monkeypatch.setattr(
        splits.subprocess, "run", Mock(return_value=Mock(stdout="splits-locked\n")),
    )
    reader = Mock(side_effect=AssertionError("must not read locked data"))
    monkeypatch.setattr(splits, "read_jsonl", reader)
    output = tmp_path / "splits"
    output.mkdir()
    sentinel = output / "MANIFEST.json"
    sentinel.write_bytes(b"unchanged")
    with pytest.raises(PermissionError, match="locked"):
        splits.run(tmp_path / "raw", output, 42)
    reader.assert_not_called()
    assert sentinel.read_bytes() == b"unchanged"


def test_unknown_git_lock_state_fails_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(
        splits.subprocess, "run",
        Mock(side_effect=subprocess.CalledProcessError(128, "git")),
    )
    reader = Mock()
    monkeypatch.setattr(splits, "read_jsonl", reader)
    with pytest.raises(subprocess.CalledProcessError):
        splits.run(tmp_path / "raw", tmp_path / "out", 42)
    reader.assert_not_called()


def test_existing_output_is_preserved_before_raw_io(tmp_path, monkeypatch):
    monkeypatch.setattr(splits.subprocess, "run", Mock(return_value=Mock(stdout="")))
    reader = Mock()
    monkeypatch.setattr(splits, "read_jsonl", reader)
    output = tmp_path / "out"
    output.mkdir()
    sentinel = output / "MANIFEST.json"
    sentinel.write_bytes(b"unchanged")
    with pytest.raises(FileExistsError, match="empty output"):
        splits.run(tmp_path / "raw", output, 42)
    reader.assert_not_called()
    assert sentinel.read_bytes() == b"unchanged"


def test_prelock_synthetic_exports_are_deterministic(tmp_path, monkeypatch):
    monkeypatch.setattr(splits.subprocess, "run", Mock(return_value=Mock(stdout="")))

    def synthetic_rows(path):
        train = path.name == "gsm8k_train.jsonl"
        return [
            {"question": f"Synthetic {'train' if train else 'test'} {index}?",
             "answer": "Step one\nStep two\n#### 2"}
            for index in range(7473 if train else 1319)
        ]

    monkeypatch.setattr(splits, "read_jsonl", synthetic_rows)
    first = tmp_path / "first"
    second = tmp_path / "second"
    splits.run(tmp_path / "raw", first, 42)
    splits.run(tmp_path / "raw", second, 42)
    assert {path.name: path.read_bytes() for path in first.iterdir()} == {
        path.name: path.read_bytes() for path in second.iterdir()
    }
    assert len((first / "gsm8k_train.jsonl").read_text().splitlines()) == 6973
    assert len((first / "gsm8k_val.jsonl").read_text().splitlines()) == 500
