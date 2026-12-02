"""Small read-only project result loader and demo model availability checks."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path


def load_validation_results(root: Path) -> list[dict]:
    """Read verified baseline RunLogs; never infer missing model results."""
    rows = []
    for path in sorted((root / "results/runs").glob("t28-hf-baselines-20261130-01_*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        metrics = record.get("validation_metrics") or []
        if len(metrics) != 1 or metrics[0].get("n") != 500:
            continue
        rows.append({
            "condition": record["config_id"],
            "accuracy": metrics[0]["accuracy"],
            "correct": metrics[0]["correct"],
            "n": metrics[0]["n"],
            "valid_numeric": metrics[0]["valid_numeric"],
        })
    return rows


def model_source(root: Path, selection: str) -> str | None:
    """Resolve a selected local checkpoint; return None when it is not present."""
    env_names = {
        "Original SmolLM2": "TINYMATH_MODEL_PATH",
        "Human SFT (V2)": "TINYMATH_V2_CHECKPOINT",
        "Raw Luna distillation (V3b)": "TINYMATH_V3B_CHECKPOINT",
    }
    if selection not in env_names:
        raise ValueError("unknown demo model selection")
    configured = os.environ.get(env_names[selection])
    if configured:
        path = Path(configured).expanduser().resolve()
        return str(path) if path.is_dir() else None
    if selection == "Original SmolLM2":
        return "HuggingFaceTB/SmolLM2-360M-Instruct"
    return None


def load_teacher_pilot(root: Path) -> dict | None:
    """Parse only named aggregate values from the committed teacher pilot report."""
    path = root / "reports/teacher_pilot.md"
    if not path.is_file():
        return None
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 2:
            continue
        if cells[0] == "Candidates marked correct":
            values["correct"] = cells[1]
        elif cells[0] == "Answer format coverage":
            values["extractable"] = cells[1]
        elif cells[0] == "Ordered pass@1, @2, @3, @4":
            values["pass_at_k"] = cells[1]
        elif cells[0] == "First submission to ledger settlement":
            values["elapsed"] = cells[1]
    first = path.read_text(encoding="utf-8").splitlines()[0:8]
    for line in first:
        if "price-accounted usage" in line:
            match = re.search(r"\$[0-9]+(?:\.[0-9]+)?", line)
            if match:
                values["settled_cost"] = match.group(0)
            break
    return values or None


def load_wsp_results(root: Path) -> list[dict] | None:
    """Load only the completed, hash-bound WSP CPU calibration aggregates."""
    path = root / "results/runs/wsp-calibration-results-20261201.json"
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if (data.get("schema") != "tinymath-vwsp-calibration-results-v1"
            or data.get("experiment") != "V-WSP"
            or data.get("sample", {}).get("n") != 50
            or "NO_VALIDATION_OR_FINAL_TEST" not in data.get("status", "")):
        return None
    rows = []
    for config in ("WSP-C0", "WSP-C1", "WSP-C2"):
        run = data.get("runs", {}).get(config)
        if not isinstance(run, dict) or run.get("valid_generation_count") != 50:
            return None
        metrics = run.get("metrics", {})
        rows.append({
            "condition": config,
            "correct": metrics.get("correct"),
            "accuracy": metrics.get("correct", 0) / 50,
            "repeated": metrics.get("repeated"),
            "truncated": metrics.get("truncated"),
            "mean_output_tokens": metrics.get("mean_output_tokens"),
        })
    return rows


def load_recorded_examples(path: Path | None) -> list[dict]:
    """Load explicitly selected JSONL predictions; never synthesize examples."""
    if path is None or not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        question = row.get("question", row.get("problem"))
        output = row.get("text", row.get("prediction", row.get("output")))
        if isinstance(question, str) and isinstance(output, str):
            rows.append({"question": question, "output": output, "recorded": True})
    return rows
