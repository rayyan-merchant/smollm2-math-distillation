"""Synthetic graph-isolation tests for the proposed deadline amendment."""
import importlib.util
import json
from pathlib import Path
import hashlib
import shutil

import yaml

ROOT = Path(__file__).resolve().parents[2]
PREP = {"T3.14": "rayyan", "T4.7": "rayyan", "T6.6": "rija"}

def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

def load(rel):
    return yaml.safe_load((ROOT / rel).read_text(encoding="utf-8"))

def test_preparation_has_only_three_cpu_tasks_and_existing_utility_prerequisite():
    tasks = load("tasks.yaml")["tasks"]
    assert set(PREP) <= set(tasks) and len(PREP) == 3
    for tid, lead in PREP.items():
        t = tasks[tid]
        assert t["lead"] == lead and t["compute"] == "cpu" and t["kind"] == "agent"
        assert t["needs"] == ["T0.3"]
        assert not any(t.get(k) for k in ("handoffs_in", "gates", "decisions", "after_partial"))

def test_every_original_production_definition_and_gate_is_unchanged():
    baseline = json.loads((ROOT / "tests/coord/fixtures/accelerated_original_graph.json").read_text())
    defs = load("tasks.yaml")
    reviewed = baseline["reviewed_submission_scope"]
    assert digest({k: v for k, v in defs["tasks"].items() if k not in PREP}) == reviewed["original_tasks_sha256"]
    assert digest(defs.get("decision_after")) == baseline["decision_after_sha256"]
    assert digest(load("handoffs/registry.yaml")) == reviewed["registry_sha256"]
    assert digest(load("gates/gates.yaml")) == reviewed["gates_sha256"]

def test_done_preparation_cannot_satisfy_original_production_conditions(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("accelerated_common", ROOT / "scripts/coord/common.py")
    c = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(c)
    for rel in ("tasks.yaml", "OWNERS.yaml", "DECISIONS.md", "handoffs/registry.yaml", "gates/gates.yaml"):
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, target)
    monkeypatch.setattr(c, "ROOT", tmp_path)
    tasks = c.tasks_def()
    parents = [k for k in tasks if k not in PREP]
    before = {k: c.unmet_conditions(k, tasks[k]["lead"], "finish") for k in parents}
    for tid, lead in PREP.items():
        c.set_task_state(tid, status="done", lead=lead, by=lead, evidence="synthetic fixture only")
    after = {k: c.unmet_conditions(k, tasks[k]["lead"], "finish") for k in parents}
    assert before == after
    assert any("HO-07" in text for text, _ in after["T3.5"])
    assert after["T4.2"] and after["T6.3"]


def test_reduction_is_consistent_and_other_decisions_are_preserved():
    import re
    text = (ROOT / "TASKS.md").read_text(encoding="utf-8")
    assert "Default grid {1e-5" not in text
    assert "with seeds 0, 1, 2" not in text
    assert "null/unavailable" in text
    baseline = json.loads((ROOT / "tests/coord/fixtures/accelerated_original_graph.json").read_text())
    decisions = (ROOT / "DECISIONS.md").read_text(encoding="utf-8")
    rows = [line for line in decisions.splitlines() if re.match(r"^\| D\d+ \|", line)
            and not re.match(r"^\| D(?:6|11|13|15) \|", line)]
    # PR62 authorized just this D19 transition. Verify the adopted row in full
    # and project it back to its historical value for the original digest.
    scope = [row for row in rows if row.startswith("| D22 |")]
    assert scope == [baseline["reviewed_submission_scope"]["d22_adopted_row"]]
    rows.remove(scope[0])
    adopted = [row for row in rows if row.startswith("| D19 |")]
    assert adopted == [baseline["d19_adopted_row"]]
    rows[rows.index(adopted[0])] = baseline["d19_original_row"]
    assert digest(rows) == baseline["unaffected_decision_rows_sha256"]
