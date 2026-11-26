"""Regression checks for the authorized two-person team transition."""

import importlib.util
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


def read(path):
    return yaml.safe_load((ROOT / path).read_text(encoding="utf-8"))


def test_all_future_assignments_use_active_team():
    active = {"rayyan", "rija"}
    assert set(read("OWNERS.yaml")["owners"]) == active
    for task in read("tasks.yaml")["tasks"].values():
        assert task["lead"] in active
        assert set(task.get("support", [])) <= active - {task["lead"]}
    for handoff in read("handoffs/registry.yaml")["handoffs"].values():
        assert handoff["producer"] in active
        assert set(handoff["consumers"]) <= active - {handoff["producer"]}
    for gate in read("gates/gates.yaml")["gates"].values():
        assert set(gate["signers"]) == active


def test_workstream_assignments_and_stable_report_id():
    tasks = read("tasks.yaml")["tasks"]
    for tid in ("T1.2", "T3.5", "T3.12", "T4.1", "T7.1", "H12-riya"):
        assert tasks[tid]["lead"] == "rayyan"
    for tid in ("T2.6", "T4.6", "T5.5", "T6.5", "T7.3"):
        assert tasks[tid]["lead"] == "rija"
    assert "H12-riya" in read("gates/gates.yaml")["gates"]["GATE_FINAL"]["requires_tasks"]


def test_retired_identity_cannot_start_new_work(monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "two_person_common", ROOT / "scripts/coord/common.py",
    )
    common = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(common)
    monkeypatch.setattr(common, "ROOT", ROOT)
    assert common.get_lead("rayyan") == "rayyan"
    assert common.get_lead("rija") == "rija"
    with pytest.raises(SystemExit):
        common.get_lead("riya")
