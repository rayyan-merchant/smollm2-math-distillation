"""Local saved-output triage. DIAG fields never define T2.6 acceptance.

Adapted from the supplied t26_triage.py. Strict marker selection, normalization
and numeric grammar come from the real scorer, including last-bad-box refusal.
No question, gold or raw completion is written to per-item/summary reports.
"""

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

from tinymath.eval.engine_agreement import (
    compare_outputs,
    compare_rows,
    strict_numeric_extraction,
)
from tinymath.eval.scorer import _numeric_value, extract_answer, normalize_answer

_PLACEHOLDER = re.compile(r"\b(?:answer|number|x)\b", re.I)
_FLEX_MARK = re.compile(
    r"\b(?:the\s+)?(?:final\s+numerical\s+answer|final\s+answer|answer)\s*(?:is\b|:)",
    re.I,
)
_FLEX_NUMBER = re.compile(
    r"[+-]?\\frac\{[+-]?\d+\}\{[+-]?\d+\}|"
    r"(?<![\w.])[+-]?\$?(?:\d[\d,]*(?:\.\d*)?|\.\d+)"
    r"(?:[eE][+-]?\d{1,3})?(?:/[+-]?\d+(?:\.\d+)?)?(?![\w.])"
)
CATEGORIES = ("strict_ok", "placeholder_echo", "truncated", "alt_marker", "no_marker")


def diagnostic_flexible(text):
    """Heuristic only: last numbered marker line, last numeric candidate there.

    Multiple candidates are explicitly ambiguous. This may select the wrong
    number; it is neither the gate nor a correctness measurement.
    """
    best, count = None, 0
    for line in text.splitlines():
        marker = _FLEX_MARK.search(line)
        if not marker:
            continue
        values = [_numeric_value(normalize_answer(m.group()))
                  for m in _FLEX_NUMBER.finditer(line[marker.end():])]
        values = [v for v in values if v is not None]
        if values:
            best, count = values[-1], len(values)
    return best, count


def classify(record):
    text = record["raw_output"]
    strict = strict_numeric_extraction(text)
    selected = extract_answer(text)
    placeholder = bool(selected.answer and strict is None
                       and _PLACEHOLDER.search(selected.answer))
    flexible, candidates = diagnostic_flexible(text)
    truncated = record["finish_reason"] == "length"
    if strict is not None:
        category = "strict_ok"
    elif placeholder:
        category = "placeholder_echo"
    elif truncated:
        category = "truncated"
    elif flexible is not None:
        category = "alt_marker"
    else:
        category = "no_marker"
    return {"category": category, "strict": strict, "flexible": flexible,
            "flex_ambiguous": candidates > 1, "flex_candidates": candidates,
            "truncated": truncated, "placeholder_echo": placeholder,
            "strict_marker_method": selected.method,
            "invalid_numeric_extraction": selected.answer is not None and strict is None}


def first_divergence(left, right):
    for i, (a, b) in enumerate(zip(left, right)):
        if a != b:
            return i
    return None if len(left) == len(right) else min(len(left), len(right))


def triage_rows(items, hf_rows, vllm_rows):
    required = compare_rows(items, hf_rows, vllm_rows)
    counts = {engine: Counter({k: 0 for k in CATEGORIES}) for engine in ("hf", "vllm")}
    rows = []
    for expected, left, right in zip(items, hf_rows, vllm_rows):
        a, b = classify(left), classify(right)
        row = {"id": expected["id"],
               "prompt_hash_match": left["prompt_hash"] == right["prompt_hash"],
               "prompt_hash_matches_request": left["prompt_hash"] == expected["prompt_sha256"],
               "REQUIRED_strict_agree": a["strict"] is not None
               and b["strict"] is not None and a["strict"] == b["strict"],
               "REQUIRED_both_valid_numeric": a["strict"] is not None and b["strict"] is not None,
               "DIAG_text_identical": left["raw_output"] == right["raw_output"],
               "DIAG_first_divergence_char": first_divergence(
                   left["raw_output"], right["raw_output"]),
               "DIAG_flex_both": a["flexible"] is not None and b["flexible"] is not None,
               "DIAG_flex_agree": a["flexible"] is not None
               and b["flexible"] is not None and a["flexible"] == b["flexible"]}
        for engine, classified, record in (("hf", a, left), ("vllm", b, right)):
            counts[engine][classified["category"]] += 1
            for key in ("category", "truncated", "placeholder_echo", "strict_marker_method",
                        "invalid_numeric_extraction", "flex_ambiguous", "flex_candidates"):
                row[engine + "_" + key] = classified[key]
            row[engine + "_n_output_tokens"] = record["n_output_tokens"]
            value = classified["flexible"]
            row["DIAG_" + engine + "_flexible_prediction"] = str(value) if value is not None else ""
        rows.append(row)
    def total(key):
        return sum(bool(row[key]) for row in rows)

    coextracted = total("DIAG_flex_both")
    summary = {
        "n": len(rows), "threshold": required["threshold"], "passed": required["passed"],
        "REQUIRED_strict_agree_over_all": f"{required['agreeing']}/{len(rows)}",
        "REQUIRED_agreement": required["agreement"],
        "REQUIRED_both_valid_numeric": total("REQUIRED_both_valid_numeric"),
        "engine_category_counts": counts,
        "prompt_hash_mismatches": len(rows) - total("prompt_hash_match"),
        "request_prompt_hash_mismatches": len(rows) - total("prompt_hash_matches_request"),
        "DIAG_text_identical": total("DIAG_text_identical"),
        "DIAG_flex_both": coextracted, "DIAG_flex_agree_over_all": total("DIAG_flex_agree"),
        "DIAG_flex_agreement_on_coextracted": (
            total("DIAG_flex_agree") / coextracted if coextracted else None),
        "DIAG_truncations": {e: total(e + "_truncated") for e in counts},
        "DIAG_truncated_both": sum(r["hf_truncated"] and r["vllm_truncated"] for r in rows),
        "DIAG_ambiguous_flexible_items": sum(
            r["hf_flex_ambiguous"] or r["vllm_flex_ambiguous"] for r in rows),
        "first_divergence_unit": "zero-based Unicode character index; null for identical text",
        "category_priority": list(CATEGORIES),
        "notes": ["DIAG fields are heuristic diagnostics, never gate or accuracy metrics",
                  "strict_ok means numerically parseable, not mathematically correct",
                  "Missing numeric extraction includes nonnumeric selected markers",
                  "no_marker also covers other invalid marker payloads; see per-item flags"],
    }
    assert total("REQUIRED_strict_agree") == required["agreeing"]
    return rows, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--hf", type=Path, required=True)
    parser.add_argument("--vllm", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    request = json.loads(args.request.read_text())
    # Verify original receipts before producing diagnostics; never alter them.
    compare_outputs(request, args.hf.parent, args.vllm.parent)
    def read(path):
        return [json.loads(line) for line in path.read_text().splitlines()]

    rows, summary = triage_rows(request["items"], read(args.hf), read(args.vllm))
    args.out.mkdir(parents=True, exist_ok=False)
    with (args.out / "per_item.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (args.out / "summary.json").write_text(json.dumps(summary, sort_keys=True, indent=2) + "\n")
    print(json.dumps(summary, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
