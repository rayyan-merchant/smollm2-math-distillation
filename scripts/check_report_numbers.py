"""Cross-check public submission claims against accepted aggregate evidence."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def validate_report(root: Path, report: Path) -> list[str]:
    """Return unsupported or mismatching result claims in a Markdown report.

    The validator is deliberately scoped to the active result aggregates. It
    does not infer results from presentation slides, historical proposals, or
    checkpoint names.
    """
    errors: list[str] = []
    text = report.read_text(encoding="utf-8")
    final_path = root / "results/final/model_only/aggregate.json"
    if final_path.is_file():
        final = json.loads(final_path.read_bytes())["evaluations"]
        labels = {
            "V0_zero_A": "V0 zero-shot",
            "V0_five_A": "V0 five-shot (reference)",
            "V1_A": "V1 structured prompt",
            "V2": "V2 human SFT (epoch 3)",
            "V3b": "V3b Luna raw distillation (epoch 1)",
        }
        for name, row in final.items():
            count = f'{row["correct"]}/{row["n"]}'
            accuracy = f'{100 * row["accuracy"]:.2f}%'
            low, high = (f"{100 * x:.2f}" for x in row["ci95"])
            expected = f"| {count} | {accuracy} | {low}–{high}% |"
            if not any(
                line.startswith(f"| {labels[name]}") and expected in line
                for line in text.splitlines()
            ):
                errors.append(f"{name}: expected final-result cells {expected}")
        for line in text.splitlines():
            unsupported = re.fullmatch(
                r"\| (V2|V3b|Final test) \| (\d+(?:\.\d+)?%) \|", line.strip(),
                flags=re.IGNORECASE,
            )
            if unsupported:
                label = unsupported.group(1)
                if label.lower() == "final test":
                    label = "final GSM8K test score"
                errors.append(f"{label}: unbound performance claim")
    else:
        result_rows = [line for line in text.splitlines() if "|" in line and "%" in line]
        if any(re.search(r"\bV2\b", line) for line in result_rows):
            errors.append("V2: a numeric performance claim lacks a verified full-run receipt")
        if any(re.search(r"\bV3b\b", line) for line in result_rows):
            errors.append("V3b: a numeric performance claim lacks a verified full-run receipt")
        if any(re.search(r"(?i)\btest\b", line) and "%" in line for line in result_rows):
            errors.append("final GSM8K test score: no verified final-test result is present")

    exploratory = root / "reports/tables/v6b_validation_results.json"
    if report.name == "README.md" and exploratory.is_file():
        experiment = json.loads(exploratory.read_bytes())
        for label, key in (("Greedy", "greedy"), ("Majority@5", "majority"),
                           ("V6 rule verifier", "v6"), ("V6b GPT-6 Luna judge", "v6b")):
            row = experiment["results"][key]
            line = (f'| {label} | {row["correct"]}/{experiment["questions"]} '
                    f'({row["accuracy"]:.0%}) |')
            if line not in text.splitlines():
                errors.append(f"exploratory validation: expected {line}")

    if report.name == "README.md":
        study = root / "results/runs/five-epoch-validation-study-20261209.json"
        if not study.is_file() or "five-epoch" not in text:
            errors.append("selected checkpoints require the five-epoch study description")
        for config in ("V2", "V3b"):
            record = json.loads((root / f"results/selection/{config}.json").read_bytes())
            phrase = f'{config} epoch {record["selected_epoch"]}'
            if phrase not in text:
                errors.append(f"checkpoint selection: expected {phrase}")
        from tinymath.demo import load_validation_results

        for row in load_validation_results(root):
            count = f'{row["correct"]}/{row["n"]}'
            percentage = f'{100 * row["accuracy"]:.1f}%'
            if count not in text or percentage not in text:
                errors.append(f'{row["condition"]}: expected {count} and {percentage}')
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path, help="Markdown report to audit")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args(argv)
    errors = validate_report(args.root.resolve(), args.report.resolve())
    if errors:
        print("REPORT AUDIT FAILED")
        for error in errors:
            print(f"- {error}")
        return 1
    print(f"REPORT AUDIT PASSED: {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
