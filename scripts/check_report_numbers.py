"""Cross-check reported baseline, pilot, and WSP values against committed evidence."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

try:
    from scripts.make_current_scope_figures import EXPECTED, load_evidence
except ModuleNotFoundError:  # direct ``python scripts/check_report_numbers.py`` use
    from make_current_scope_figures import EXPECTED, load_evidence


def validate_report(root: Path, report: Path) -> list[str]:
    """Return unsupported or mismatching result claims in a Markdown report.

    The validator is deliberately scoped to the active result aggregates. It
    does not infer results from presentation slides, historical proposals, or
    checkpoint names.
    """
    errors: list[str] = []
    text = report.read_text(encoding="utf-8")
    evidence = load_evidence(root)
    for row in evidence["baseline"]:
        percent = f'{row["accuracy"] * 100:.1f}%'
        correct = f'{row["correct"]}/{row["n"]}'
        if percent not in text or correct not in text:
            errors.append(f'{row["condition"]}: expected {correct} and {percent}')

    final_path = root / "results/final/model_only/aggregate.json"
    if final_path.is_file():
        final = json.loads(final_path.read_bytes())["evaluations"]
        selection = {
            name: json.loads((root / f"results/selection/{name}.json").read_bytes())
            for name in ("V2", "V3b")
        }
        labels = {
            "V0_zero_A": "V0 zero-shot",
            "V0_five_A": "V0 five-shot",
            "V1_A": "V1 structured prompt",
            "V2": "V2 human SFT",
            "V3b": "V3b Luna raw distillation",
        }
        for name, row in final.items():
            count = f'{row["correct"]}/{row["n"]}'
            accuracy = f'{100 * row["accuracy"]:.2f}%'
            lo, hi = (f"{100 * bound:.2f}" for bound in row["ci95"])
            expected = f"| {count} | {accuracy} | {lo}–{hi}% |"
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
        for name, row in selection.items():
            accuracy = f'{100 * row["validation_accuracy"]:.1f}%'
            if not re.search(rf"^\| {name} [^|]*\| {re.escape(accuracy)} \|", text, re.M):
                errors.append(f"{name}: expected selected validation accuracy {accuracy}")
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

    full_teacher_claims = re.findall(
        r"(?i)(?:full|generation run).{0,40}5,000\s+(?:responses|generations)", text,
    )
    if full_teacher_claims:
        errors.append("full teacher generation: report contains an unverified 5,000-response claim")
    if "WSP" in text and not any(
        phrase in text.lower() for phrase in ("no validation", "validation was not performed")
    ):
        errors.append("WSP: state explicitly that validation was not performed")
    from tinymath.demo import load_teacher_pilot

    pilot = load_teacher_pilot(root)
    assert pilot is not None
    tokens = (pilot["correct"], pilot["extractable"], pilot["settled_cost"],
              f"{float(pilot['elapsed'].split()[0]):.1f} minutes")
    for value in tokens:
        if value not in text:
            errors.append(f"Teacher pilot: expected {value}")
    for run in evidence["wsp"]["runs"]:
        label = run["condition"].removeprefix("WSP-")
        correct = f'{run["correct"]}/{evidence["wsp"]["n"]}'
        if not re.search(rf"\b{label}\b[^.,;]*?\b{correct}\b", text):
            errors.append(f"WSP {label}: expected {correct}")
    if not EXPECTED <= {row["condition"] for row in evidence["baseline"]}:
        errors.append("baseline source inventory is incomplete")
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
