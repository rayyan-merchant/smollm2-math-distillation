"""Create evidence-bound plots from verified baseline, teacher-pilot and WSP aggregates."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE_PREFIX = "t28-hf-baselines-20261130-01_"
EXPECTED = {"V0_zero_A", "V0_five_A", "V0_zero_B", "V1_A"}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_evidence(root: Path) -> dict:
    files = sorted((root / "results/runs").glob(BASELINE_PREFIX + "*.json"))
    baselines = []
    for path in files:
        record = json.loads(path.read_text(encoding="utf-8"))
        rows = record.get("validation_metrics") or []
        if len(rows) != 1 or rows[0].get("n") != 500:
            raise ValueError(f"unexpected validation RunLog shape: {path.name}")
        metric = rows[0]
        if metric["correct"] / metric["n"] != metric["accuracy"]:
            raise ValueError(f"accuracy does not match count: {path.name}")
        baselines.append({
            "condition": record["config_id"],
            "n": metric["n"],
            "correct": metric["correct"],
            "accuracy": metric["accuracy"],
            "ci_low": metric["accuracy_wilson95"][0],
            "ci_high": metric["accuracy_wilson95"][1],
            "source": path.relative_to(root).as_posix(),
            "sha256": _sha256(path),
        })
    if {row["condition"] for row in baselines} != EXPECTED:
        raise ValueError("all four verified T2.8 RunLogs are required")

    teacher_path = root / "reports/teacher_pilot.md"
    teacher = teacher_path.read_text(encoding="utf-8")
    match = re.search(r"\| Ordered pass@1, @2, @3, @4 \| ([^|]+)\|", teacher)
    correct = re.search(r"\| Candidates marked correct \| (\d+)/(\d[\d,]*) \|", teacher)
    if not match or not correct or correct.groups() != ("935", "1,000"):
        raise ValueError("teacher pilot aggregates do not match the settled report")
    pass_rates = [float(x.strip().rstrip("%")) / 100 for x in match.group(1).split(",")]
    if len(pass_rates) != 4:
        raise ValueError("expected ordered pass@1 through pass@4")

    wsp_path = root / "results/runs/wsp-calibration-results-20261201.json"
    wsp = json.loads(wsp_path.read_text(encoding="utf-8"))
    if (wsp.get("schema") != "tinymath-vwsp-calibration-results-v1"
            or wsp.get("experiment") != "V-WSP"
            or wsp.get("sample", {}).get("n") != 50
            or "NO_VALIDATION_OR_FINAL_TEST" not in wsp.get("status", "")):
        raise ValueError("WSP calibration evidence is absent or has the wrong scope")
    wsp_rows = []
    for config in ("WSP-C0", "WSP-C1", "WSP-C2"):
        run = wsp["runs"][config]
        if run.get("valid_generation_count") != 50:
            raise ValueError(f"incomplete WSP run: {config}")
        wsp_rows.append({"condition": config, **run["metrics"]})
    return {
        "baseline": baselines,
        "teacher": {
            "n": int(correct.group(2).replace(",", "")),
            "correct": int(correct.group(1)),
            "pass_at_k": pass_rates,
            "source": "reports/teacher_pilot.md",
            "sha256": _sha256(teacher_path),
        },
        "wsp": {
            "n": 50,
            "runs": wsp_rows,
            "source": "results/runs/wsp-calibration-results-20261201.json",
            "sha256": _sha256(wsp_path),
            "validation_performed": False,
        },
    }


def generate(root: Path, output: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    evidence = load_evidence(root.resolve())
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)

    fig, axes = plt.subplots(1, 3, figsize=(16, 5))
    baseline = evidence["baseline"]
    ax = axes[0]
    names = [r["condition"] for r in baseline]
    values = [r["accuracy"] * 100 for r in baseline]
    low = [(r["accuracy"] - r["ci_low"]) * 100 for r in baseline]
    high = [(r["ci_high"] - r["accuracy"]) * 100 for r in baseline]
    ax.barh(names, values, color="#3b82f6")
    ax.errorbar(values, names, xerr=np.array([low, high]), fmt="none", ecolor="#172554", capsize=3)
    ax.set_xlim(0, 13)
    ax.set_xlabel("GSM8K validation accuracy (%)")
    ax.set_title("T2.8 baselines (n=500)")
    ax.invert_yaxis()

    ax = axes[1]
    k = list(range(1, 5))
    ax.plot(k, [v * 100 for v in evidence["teacher"]["pass_at_k"]], marker="o", color="#059669")
    ax.set_xticks(k)
    ax.set_ylim(90, 100)
    ax.set_xlabel("Candidate count k")
    ax.set_ylabel("Ordered pass@k (%)")
    ax.set_title("Teacher pilot (250 train questions)")
    ax.grid(axis="y", alpha=0.25)

    ax = axes[2]
    rows = evidence["wsp"]["runs"]
    labels = [r["condition"] for r in rows]
    width = 0.25
    positions = np.arange(len(rows))
    for idx, (field, label, color) in enumerate((
        ("correct", "Correct / 50", "#7c3aed"),
        ("repeated", "Repeated outputs / 50", "#f59e0b"),
        ("truncated", "Truncated / 50", "#ef4444"),
    )):
        vals = [r[field] / 50 * 100 for r in rows]
        ax.bar(positions + (idx - 1) * width, vals, width, label=label, color=color)
    ax.set_xticks(positions, labels)
    ax.set_ylim(0, 60)
    ax.set_ylabel("Share of calibration outputs (%)")
    ax.set_title("V-WSP training calibration (n=50)")
    ax.legend(fontsize=8)
    fig.suptitle("Observed TinyMath evidence — no final-test results")
    fig.tight_layout()
    for extension in ("png", "svg"):
        fig.savefig(output / f"current_scope_results.{extension}", dpi=160)
    plt.close(fig)

    working_tree = __import__("subprocess").run(
        ["git", "--no-optional-locks", "-C", str(root), "status", "--porcelain"],
        check=True, capture_output=True, text=True,
    ).stdout
    report = {
        "schema": "tinymath-current-scope-figures-v1",
        "figure": "current_scope_results",
        "matplotlib": matplotlib.__version__,
        "source_commit": __import__("subprocess").run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True,
        ).stdout.strip(),
        "source_tree_clean": not bool(working_tree.strip()),
        "plot_script_sha256": _sha256(Path(__file__)),
        "evidence": evidence,
        "caveats": [
            "T2.8 values are GSM8K validation results.",
            "Teacher correctness and ordered pass rates are pilot diagnostics.",
            "WSP values are CPU training calibration only; validation was not performed.",
            "No final-test results are plotted.",
        ],
    }
    (output / "figure_manifest.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8",
    )
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(generate(args.root, args.out))


if __name__ == "__main__":
    main()
