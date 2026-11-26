"""Synthetic CLI integration: manifests, queue limits and D8 config guards."""

import csv
import json
from dataclasses import asdict

import numpy as np
import pytest
import yaml

from tinymath.decontam.cli import load_config, run_export
from tinymath.decontam.run import Config, ReviewLimitExceeded
from tinymath.utils.io import write_jsonl


def test_config_rejects_changed_frozen_threshold(tmp_path):
    source = yaml.safe_load(open("configs/decontam.yaml", encoding="utf-8"))
    source["jaccard_remove"] = 0.9
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(source))
    with pytest.raises(ValueError, match="D8"):
        load_config(path)


def test_cli_exports_evidence_and_preserves_input(tmp_path):
    source = tmp_path / "pool.jsonl"
    records = [
        {"id": "a", "problem": "Same question", "solution": ""},
        {"id": "b", "problem": "Blue birds fly", "solution": ""},
    ]
    write_jsonl(source, records)
    original = source.read_bytes()
    out = tmp_path / "out"
    heldout = {"synthetic": [{"id": "h", "question": "Same question"}]}
    report = run_export(
        source, heldout, Config(), out, pool_name="synthetic", encode_fn=lambda t: np.eye(len(t))
    )
    assert report["input_rows"] == 2 and report["kept_rows"] == 1
    assert report["auto_removed_rows"] == 1
    assert report["embedding_mode"] == "injected_synthetic"
    assert source.read_bytes() == original
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["config"] == asdict(Config())
    assert len(manifest["outputs"]) == 5
    with pytest.raises(FileExistsError):
        run_export(source, heldout, Config(), out, pool_name="synthetic")


def test_queue_csv_decisions_are_applied_without_erasing_flags(tmp_path):
    source = tmp_path / "pool.jsonl"
    write_jsonl(source, [{"id": "a", "problem": "12 red boxes", "solution": ""}])
    decisions = tmp_path / "decisions.csv"
    decisions.write_text("pool_id,heldout_id,decision\na,synthetic:h,keep\n")
    heldout = {"synthetic": [{"id": "h", "question": "13 red boxes"}]}
    out = tmp_path / "out"
    report = run_export(
        source,
        heldout,
        Config(),
        out,
        pool_name="synthetic",
        decisions_path=decisions,
        encode_fn=lambda t: np.eye(len(t)),
    )
    assert report["kept_rows"] == 1 and report["review_pairs"] == 1
    assert list(csv.DictReader((out / "review_queue.csv").open()))


def test_oversize_queue_writes_only_diagnostic_queue(tmp_path):
    from dataclasses import replace

    source = tmp_path / "pool.jsonl"
    write_jsonl(source, [{"id": str(i), "problem": f"{i} red boxes"} for i in range(3)])
    out = tmp_path / "out"
    with pytest.raises(ReviewLimitExceeded):
        run_export(
            source,
            {"synthetic": [{"id": "h", "question": "99 red boxes"}]},
            replace(Config(), max_review_pairs=2),
            out,
            pool_name="synthetic",
            encode_fn=lambda t: np.eye(len(t)),
        )
    assert {p.name for p in out.iterdir()} == {"review_queue.csv", "STOP.json"}


def test_cli_refuses_output_outside_decontamination_before_data_access(tmp_path, monkeypatch):
    from tinymath.decontam.cli import main

    monkeypatch.setattr(
        "sys.argv",
        [
            "decontam.py",
            "--pool",
            "missing.jsonl",
            "--pool-name",
            "human",
            "--out",
            str(tmp_path / "out"),
        ],
    )
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
    assert not (tmp_path / "out").exists()
