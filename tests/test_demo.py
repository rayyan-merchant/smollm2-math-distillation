import json
from pathlib import Path

import pytest

from tinymath.demo import (
    load_recorded_examples,
    load_teacher_pilot,
    load_validation_results,
    load_wsp_results,
    model_source,
)


def test_committed_validation_results_are_read_from_runlogs():
    root = Path(__file__).resolve().parents[1]
    rows = load_validation_results(root)
    assert {row["condition"] for row in rows} == {"V0_five_A", "V0_zero_A", "V0_zero_B", "V1_A"}
    assert next(row for row in rows if row["condition"] == "V0_five_A")["correct"] == 48


def test_teacher_pilot_uses_reported_aggregate_only():
    root = Path(__file__).resolve().parents[1]
    pilot = load_teacher_pilot(root)
    assert pilot and pilot["correct"] == "935/1,000"
    assert pilot["settled_cost"] == "$0.062589"
    assert pilot["pass_at_k"] == "94.4%, 95.2%, 96.0%, 96.0%"


def test_wsp_results_display_calibration_only_and_not_validation():
    root = Path(__file__).resolve().parents[1]
    rows = load_wsp_results(root)
    assert rows is not None
    assert [(r["condition"], r["correct"]) for r in rows] == [
        ("WSP-C0", 4), ("WSP-C1", 3), ("WSP-C2", 1),
    ]
    assert rows[2]["repeated"] == 19
    assert rows[2]["truncated"] == 3
    assert load_wsp_results(root / "missing") is None


def test_demo_never_invents_missing_training_checkpoints(tmp_path, monkeypatch):
    monkeypatch.delenv("TINYMATH_V2_CHECKPOINT", raising=False)
    monkeypatch.delenv("TINYMATH_V3B_CHECKPOINT", raising=False)
    assert model_source(tmp_path, "Human SFT (V2)") is None
    assert model_source(tmp_path, "Raw Luna distillation (V3b)") is None


def test_recorded_example_loader_only_returns_saved_question_and_output(tmp_path):
    path = tmp_path / "predictions.jsonl"
    path.write_text(
        '{"question":"What is 2+2?","text":"The final answer is 4."}\n'
        '{"text":"missing question"}\n', encoding="utf-8",
    )
    assert load_recorded_examples(path) == [{
        "question": "What is 2+2?", "output": "The final answer is 4.", "recorded": True,
    }]
    assert load_recorded_examples(tmp_path / "missing.jsonl") == []


def test_current_scope_figure_uses_only_source_bound_aggregates(tmp_path):
    pytest.importorskip("matplotlib")
    from scripts.make_current_scope_figures import generate

    root = Path(__file__).resolve().parents[1]
    output = generate(root, tmp_path / "figures")
    manifest = json.loads((output / "figure_manifest.json").read_text())
    assert manifest["evidence"]["baseline"][0]["n"] == 500
    assert manifest["evidence"]["teacher"]["n"] == 1000
    assert manifest["evidence"]["wsp"]["n"] == 50
    assert manifest["evidence"]["wsp"]["validation_performed"] is False
    assert (output / "current_scope_results.png").is_file()
    assert (output / "current_scope_results.svg").is_file()


def test_submission_readme_numbers_match_committed_evidence():
    from scripts.check_report_numbers import validate_report

    root = Path(__file__).resolve().parents[1]
    assert validate_report(root, root / "README.md") == []


def test_report_rejects_unsupported_accuracy(tmp_path):
    from scripts.check_report_numbers import validate_report

    root = Path(__file__).resolve().parents[1]
    report = tmp_path / "report.md"
    text = (root / "README.md").read_text(encoding="utf-8")
    report.write_text(text + "\n| V2 | 12% |\n| V3b | 15% |\n| Final test | 20% |\n",
                      encoding="utf-8")
    errors = validate_report(root, report)
    assert any("V2" in error for error in errors)
    assert any("V3b" in error for error in errors)
    assert any("final GSM8K test score" in error for error in errors)


def test_offline_pipeline_smoke_is_synthetic_and_trains(tmp_path):
    from tinymath.eval.offline_smoke import run_smoke

    report = run_smoke(tmp_path)
    saved = json.loads((tmp_path / "offline-smoke.json").read_text())
    assert report == saved
    assert report["mock_teacher"]["completed"] == 1
    assert report["mock_teacher"]["live_api_calls"] == 0
    assert report["fixture_scoring"]["correct"] is True
    assert report["mock_pool_builder"]["verified_rows"] == 1
    assert report["mock_pool_builder"]["accepted_training_pool"] is False
    assert report["synthetic_training"]["weights_changed"] is True
    assert report["synthetic_training"]["checkpoint_saved_and_reloaded"] is True
    assert report["prohibitions"]["heldout_data_accessed"] is False


def test_demo_notebook_builder_is_source_bound_and_evidence_only(tmp_path):
    import subprocess
    import sys

    root = Path(__file__).resolve().parents[1]
    output = tmp_path / "demo.ipynb"
    subprocess.run(
        [sys.executable, str(root / "notebooks/build_demo.py"), "--output", str(output)],
        cwd=root, check=True, capture_output=True, text=True,
    )
    notebook = json.loads(output.read_text(encoding="utf-8"))
    assert notebook["nbformat"] == 4
    assert all(not cell.get("outputs") for cell in notebook["cells"] if cell["cell_type"] == "code")
    source = "\n".join(
        "".join(cell["source"])
        for cell in notebook["cells"] if cell["cell_type"] == "code"
    )
    assert "TINYMATH_SOURCE_COMMIT" in source
    assert "--porcelain" in source
    assert "load_validation_results" in source
    assert "load_teacher_pilot" in source
    assert "load_wsp_results" in source
    assert "checkpoint unavailable; skipping model load and inference" in source
    assert "scripts/gen_teacher.py" not in source
    assert "scripts/final_eval.py" not in source
