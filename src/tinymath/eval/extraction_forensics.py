"""EXPLORATORY saved-validation audit. Never generates outputs or opens test sets."""

import argparse
import csv
import hashlib
import importlib.metadata
import json
import os
from collections import Counter
from pathlib import Path

from tinymath.data.loaders import load_split
from tinymath.eval.engine_agreement import strict_numeric_extraction
from tinymath.eval.experimental_extraction import classify_output
from tinymath.eval.scorer import _numeric_match, is_correct, score_item
from tinymath.eval.stats import wilson_ci


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def token_hash(ids):
    return hashlib.sha256(json.dumps(ids, separators=(",", ":")).encode()).hexdigest()


def measure_pair(left, right):
    if set(left) != set(right) or not left:
        raise ValueError("paired IDs differ or empty")
    n = len(left)
    both_old = old_match = both_new = new_match = equivalent = raw_match = 0
    token_match = 0 if all("tokens" in r for r in [*left.values(), *right.values()]) else None
    for identifier in sorted(left):
        a, b = left[identifier], right[identifier]
        both_old += a["approved"] is not None and b["approved"] is not None
        old_match += (
            a["approved"] is not None
            and b["approved"] is not None
            and a["approved"] == b["approved"]
        )
        both_new += a["experimental"].answer is not None and b["experimental"].answer is not None
        if a["experimental"].answer is not None and b["experimental"].answer is not None:
            new_match += a["experimental"].answer == b["experimental"].answer
            equivalent += _numeric_match(a["experimental"].value, b["experimental"].value)
        raw_match += a["raw_output"] == b["raw_output"]
        if token_match is not None:
            aa, bb = a["tokens"], b["tokens"]
            aa = aa[:-1] if aa and aa[-1] == 2 else aa
            bb = bb[:-1] if bb and bb[-1] == 2 else bb
            token_match += aa == bb

    def metric(matches, both):
        return {
            "matching_valid_pairs": int(matches),
            "both_valid": int(both),
            "n": n,
            "rate_over_all": matches / n,
            "wilson95_over_all": wilson_ci(int(matches), n),
            "conditional_on_both_valid": matches / both if both else None,
            "wilson95_conditional": wilson_ci(int(matches), int(both)) if both else None,
        }

    return {
        "approved_gate_style": metric(old_match, both_old),
        "experimental_normalized_string": metric(new_match, both_new),
        "experimental_numeric_equivalence": metric(equivalent, both_new),
        "raw_text_identical": raw_match,
        "exact_token_identical_after_one_eos2": token_match,
    }


def audit(manifest, root):
    root = Path(root).resolve()
    if manifest.get("authorization") != "EXPLORATORY_SAVED_VALIDATION":
        raise PermissionError("Exploratory saved-validation authorization required")
    plan_path = Path(manifest["sealed_plan"]["path"])
    if sha(plan_path) != manifest["sealed_plan"]["sha256"]:
        raise ValueError("sealed plan hash differs")
    plan = json.loads(plan_path.read_text())
    ids = {row["id"]: row for row in plan["items"]}
    if len(ids) != 100:
        raise ValueError("expected fixed original 100 IDs")
    # Validate only the validation file. Never open the train/test files named elsewhere.
    split_manifest = root / "data/splits/MANIFEST.json"
    if sha(split_manifest) != manifest["validation_manifest_sha256"]:
        raise ValueError("locked validation manifest differs")
    split_info = json.loads(split_manifest.read_text())
    entry = next(x for x in split_info["files"] if x["path"] == "gsm8k_val.jsonl")
    if sha(root / "data/splits/gsm8k_val.jsonl") != entry["sha256"]:
        raise ValueError("validation bytes differ from locked manifest")
    previous = os.environ.get("TINYMATH_ROOT")
    os.environ["TINYMATH_ROOT"] = str(root)
    try:
        validation = load_split("gsm8k_val")
    finally:
        if previous is None:
            os.environ.pop("TINYMATH_ROOT", None)
        else:
            os.environ["TINYMATH_ROOT"] = previous
    gold = {row["id"]: row["gold_answer"] for row in validation}
    if not set(ids) <= set(gold):
        raise ValueError("saved predictions are not solely from locked validation")
    runs, summaries, private = {}, {}, []
    source_hashes = {
        str(plan_path): sha(plan_path),
        str(split_manifest): sha(split_manifest),
        "data/splits/gsm8k_val.jsonl": entry["sha256"],
    }
    for spec in manifest["runs"]:
        path = Path(spec["path"])
        if sha(path) != spec["sha256"]:
            raise ValueError("saved prediction hash differs: " + spec["name"])
        source_hashes[str(path)] = sha(path)
        rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        if (
            len(rows) != 100
            or len({r["id"] for r in rows}) != 100
            or {r["id"] for r in rows} != set(ids)
        ):
            raise ValueError("saved IDs differ")
        records, primary, flags, errors = {}, Counter(), Counter(), Counter()
        approved_valid = approved_correct = experimental_valid = experimental_correct = 0
        legacy_format_failure = numeric_format_failure = truncation = new_accept = old_only = 0
        unsupported_label = 0
        for row in rows:
            identifier, text = row["id"], row["raw_output"]
            if row["prompt_hash"] != ids[identifier]["prompt_sha256"]:
                raise ValueError("prompt identity differs")
            if (
                row["finish_reason"] not in ("stop", "length")
                or type(row["n_output_tokens"]) is not int
            ):
                raise ValueError("invalid output metadata")
            if not 0 <= row["n_output_tokens"] <= 512:
                raise ValueError("invalid token count")
            record = {"raw_output": text, "approved": strict_numeric_extraction(text)}
            if spec.get("require_tokens"):
                if (
                    token_hash(row["input_token_ids"]) != ids[identifier]["token_ids_sha256"]
                    or token_hash(row["input_token_ids"]) != row["input_token_ids_sha256"]
                    or token_hash(row["generated_token_ids"]) != row["generated_token_ids_sha256"]
                    or len(row["generated_token_ids"]) != row["n_output_tokens"]
                ):
                    raise ValueError("actual token hash/count differs")
                record["tokens"] = row["generated_token_ids"]
            experimental, category, categories = classify_output(text, row["finish_reason"])
            record["experimental"] = experimental
            approved_score = score_item(text, gold[identifier], row["finish_reason"])
            experimental_score = is_correct(experimental.answer, gold[identifier])
            approved_valid += record["approved"] is not None
            approved_correct += approved_score.correct
            experimental_valid += experimental.answer is not None
            experimental_correct += experimental_score
            legacy_format_failure += approved_score.format_failure
            numeric_format_failure += record["approved"] is None
            truncation += row["finish_reason"] == "length"
            unsupported_label += "final numerical answer:" in text.lower()
            new_accept += record["approved"] is None and experimental.answer is not None
            old_only += record["approved"] is not None and experimental.answer is None
            primary[category] += 1
            flags.update(k for k, v in categories.items() if v)
            errors.update(d.error for d in experimental.declarations if d.error)
            records[identifier] = record
            private.append(
                {
                    "run": spec["name"],
                    "id": identifier,
                    "primary_category": category,
                    "flags": categories,
                    "status": experimental.status,
                    "errors": [d.error for d in experimental.declarations if d.error],
                    "approved_answer": record["approved"],
                    "experimental_answer": experimental.answer,
                    "approved_correct": approved_score.correct,
                    "experimental_correct": experimental_score,
                    "raw_output": text,
                    "gold_answer": gold[identifier],
                    "raw_output_sha256": hashlib.sha256(text.encode()).hexdigest(),
                    "human_explicit_unambiguous": "",
                    "human_extraction_correct": "",
                    "human_notes": "",
                    "human_review_status": "pending",
                }
            )
        summaries[spec["name"]] = {
            "n": 100,
            "source_sha256": spec["sha256"],
            "approved_valid": approved_valid,
            "experimental_valid": experimental_valid,
            "approved_correct": approved_correct,
            "experimental_correct": experimental_correct,
            "approved_accuracy_wilson95": wilson_ci(approved_correct, 100),
            "experimental_accuracy_wilson95": wilson_ci(experimental_correct, 100),
            "approved_coverage_wilson95": wilson_ci(approved_valid, 100),
            "experimental_coverage_wilson95": wilson_ci(experimental_valid, 100),
            "legacy_marker_based_format_failures": legacy_format_failure,
            "approved_numeric_format_failures": numeric_format_failure,
            "truncations": truncation,
            "final_numerical_answer_colon_outputs": unsupported_label,
            "new_acceptances_requiring_review": new_accept,
            "approved_only_requiring_review": old_only,
            "primary_categories_exclusive": dict(primary),
            "category_flags_overlapping": dict(flags),
            "declaration_errors": dict(errors),
        }
        runs[spec["name"]] = records
    pairs = {name: measure_pair(runs[a], runs[b]) for name, (a, b) in manifest["pairs"].items()}
    expected = json.loads(Path(manifest["study01_results"]["path"]).read_text())
    if sha(manifest["study01_results"]["path"]) != manifest["study01_results"]["sha256"]:
        raise ValueError("Study01 results hash differs")
    for name, measurement in expected["primary"].items():
        assert pairs[name]["exact_token_identical_after_one_eos2"] == measurement["identical"]
    assert pairs["original"]["approved_gate_style"]["matching_valid_pairs"] == 0
    for spec in manifest["runs"]:
        assert sha(spec["path"]) == spec["sha256"]  # unchanged source after the whole audit
    report = {
        "scope": "EXPLORATORY exposed validation diagnostics, never acceptance evidence",
        "runs": summaries,
        "pairs": pairs,
        "source_hashes": source_hashes,
        "study01_registered_counts_independently_verified": True,
        "production_scorer_changed": False,
        "inference_executed": False,
        "heldout_files_opened": False,
        "human_labels_status": "pending",
        "false_positive_negative_rates": None,
        "false_positive_negative_note": (
            "Real extraction precision/recall needs independent human labels; "
            "new coverage is not proof of correct extraction. "
            "Mathematical wrongness is not extraction false positivity."
        ),
        "versions": {n: importlib.metadata.version(n) for n in ["math-verify", "sympy", "numpy"]},
        "code_sha256": {
            str(Path(__file__).relative_to(root)): sha(__file__),
            "src/tinymath/eval/experimental_extraction.py": sha(
                root / "src/tinymath/eval/experimental_extraction.py"
            ),
            "src/tinymath/eval/scorer.py": sha(root / "src/tinymath/eval/scorer.py"),
        },
    }
    return report, private


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--private-out", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    if (
        args.private_out.resolve().is_relative_to(root)
        or args.private_out.exists()
        or args.report.exists()
    ):
        parser.error("private output must be fresh/outside repo; never overwrite reports")
    manifest = json.loads(args.manifest.read_text())
    report, private = audit(manifest, root)
    report["manifest_sha256"] = sha(args.manifest)
    args.private_out.mkdir(parents=True, exist_ok=False)
    with (args.private_out / "per_output.jsonl").open("x") as stream:
        for row in private:
            stream.write(json.dumps(row, sort_keys=True) + "\n")
    with (args.private_out / "human_review.csv").open("x", newline="") as stream:
        fields = list(private[0])
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(private)
    report["private_packet"] = {
        "rows": len(private),
        "human_review_csv_sha256": sha(args.private_out / "human_review.csv"),
        "per_output_jsonl_sha256": sha(args.private_out / "per_output.jsonl"),
    }
    with args.report.open("x") as stream:
        json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(
        json.dumps(
            {
                "report": str(args.report),
                "private_output_count": len(private),
                "original_hf": report["runs"]["original_hf"],
                "original_vllm": report["runs"]["original_vllm"],
                "original_pair": report["pairs"]["original"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
