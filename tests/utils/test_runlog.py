import csv
import json
from dataclasses import replace

import pytest

from tinymath.utils import runlog
from tinymath.utils.runlog import RunLog


def sample(run_id="V2_lr1e-5_s0"):
    return RunLog(
        config_id="V2", run_id=run_id, seed=0, git_commit="abc123",
        library_versions={"example": "1.0"}, model_revisions={"student": "a" * 40},
        dataset_revisions={"gsm8k": "b" * 40}, data_manifest_hash="c" * 64,
        source_sample_count=2, unique_problem_count=2, trained_tokens=100,
        lr=1e-5, batch_size=2, epochs=1, max_length=128, gpu_type=None,
        gpu_hours=None, wall_time_s=1.2, validation_metrics=[{"epoch": 1}],
        output_dir="checkpoints/V2",
    )


def csv_rows(root):
    with (root / "results/results.csv").open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def test_runlog_writes_complete_record_and_is_idempotent(tmp_path):
    log = sample()
    path = log.write(tmp_path)
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["model_revisions"]["student"] == "a" * 40
    assert record["trained_tokens"] == 100
    assert record["gpu_hours"] is None
    log.write(tmp_path)
    second = sample("V2_lr1e-5_s1")
    replace(second, seed=1).write(tmp_path)
    assert len(csv_rows(tmp_path)) == 2
    assert json.loads(csv_rows(tmp_path)[0]["library_versions"]) == {"example": "1.0"}


def test_run_id_cannot_silently_overwrite_evidence(tmp_path):
    original = sample()
    original.write(tmp_path)
    with pytest.raises(ValueError, match="different"):
        replace(original, seed=9).write(tmp_path)
    assert json.loads((tmp_path / "results/runs/V2_lr1e-5_s0.json").read_text())["seed"] == 0
    assert len(csv_rows(tmp_path)) == 1


def test_failed_csv_write_can_be_recovered(tmp_path, monkeypatch):
    original = runlog.atomic_write_text

    def interrupted(path, text):
        if path.name == "results.csv":
            raise OSError("interrupted CSV write")
        return original(path, text)

    monkeypatch.setattr(runlog, "atomic_write_text", interrupted)
    with pytest.raises(OSError, match="interrupted"):
        sample().write(tmp_path)
    monkeypatch.setattr(runlog, "atomic_write_text", original)
    sample().write(tmp_path)
    assert len(csv_rows(tmp_path)) == 1


@pytest.mark.parametrize("run_id", ["../outside", ".", "a/b", "a\\b", ""])
def test_invalid_run_id(tmp_path, run_id):
    with pytest.raises(ValueError, match="run_id"):
        sample(run_id).write(tmp_path)


def test_existing_lock_does_not_corrupt_results(tmp_path):
    results = tmp_path / "results"
    results.mkdir()
    lock = results / ".runlog.lock"
    lock.write_text("another writer", encoding="utf-8")
    with pytest.raises(RuntimeError, match="writer"):
        sample().write(tmp_path)
    assert lock.read_text() == "another writer"
    assert not (results / "results.csv").exists()
