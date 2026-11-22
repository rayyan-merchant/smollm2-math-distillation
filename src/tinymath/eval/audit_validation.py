"""Verify a transferred two-engine validation bundle without altering its scores."""

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import zipfile
from pathlib import Path

import numpy as np

from tinymath.data.loaders import load_split
from tinymath.eval.make_golden import student_revision
from tinymath.eval.prompts import build_messages, render
from tinymath.eval.scorer import score_item
from tinymath.utils.io import atomic_write_text, sha256_file
from tinymath.utils.tokens import get_student_tokenizer

ROOT = Path(__file__).resolve().parents[3]
ENGINES = ("hf", "vllm")
FILES = {
    f"{engine}/{name}"
    for engine in ENGINES
    for name in ("predictions.jsonl", "summary.json", "MANIFEST.json")
}


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def audit_bundle(
    archive: Path, expected_sha256: str, *, validation_rows=None, prompt_hashes=None
) -> dict:
    """Return aggregate evidence only; retain original raw files and score policy."""
    verify_local_inputs = validation_rows is None
    digest = sha256_file(archive)
    _require(digest == expected_sha256, "archive SHA256 differs")
    with zipfile.ZipFile(archive) as package:
        names = package.namelist()
        _require(
            set(names) == FILES | {"TRANSFER.json"} and len(names) == 7,
            "archive members differ from six-file transfer contract",
        )
        _require(
            sum(i.file_size for i in package.infolist()) <= 2_000_000,
            "validation transfer exceeds size bound",
        )
        data = {name: package.read(name) for name in names}
    transfer = json.loads(data["TRANSFER.json"])
    records = transfer["files"]
    _require(
        len(records) == 6 and {r["path"] for r in records} == FILES, "transfer inventory differs"
    )
    for record in records:
        content = data[record["path"]]
        _require(len(content) == record["size"], "transfer size differs")
        _require(
            hashlib.sha256(content).hexdigest() == record["sha256"], "transfer member hash differs"
        )
    summaries = {engine: json.loads(data[f"{engine}/summary.json"]) for engine in ENGINES}
    if validation_rows is None:
        commit = transfer["evaluated_commit"]
        _require(bool(re.fullmatch(r"[a-f0-9]{40}", commit)), "invalid source commit")
        for summary in summaries.values():
            for filename, expected in summary["provenance"]["source_hashes"].items():
                _require(filename in ("evaluator.py", "generation.py"), "unexpected source file")
                original = subprocess.check_output(
                    ["git", "show", f"{commit}:src/tinymath/eval/{filename}"],
                    cwd=ROOT,
                )
                _require(
                    hashlib.sha256(original).hexdigest() == expected,
                    "immutable evaluated source hash differs",
                )
        root = Path(os.environ.get("TINYMATH_ROOT", ROOT))
        manifest_path = root / "data/splits/MANIFEST.json"
        for summary in summaries.values():
            _require(
                sha256_file(manifest_path) == summary["data_manifest_hash"],
                "local validation manifest differs from evaluated manifest",
            )
        manifest = json.loads(manifest_path.read_text())
        entry = next(r for r in manifest["files"] if r["path"] == "gsm8k_val.jsonl")
        _require(
            sha256_file(root / "data/splits/gsm8k_val.jsonl") == entry["sha256"],
            "local validation bytes differ from manifest",
        )
        validation_rows = load_split("gsm8k_val")[:20]
    _require(len(validation_rows) == 20, "audit requires the same first 20 validation items")
    if prompt_hashes is None:
        tokenizer = get_student_tokenizer(student_revision())
        prompt_hashes = {
            row["id"]: hashlib.sha256(
                render(
                    tokenizer,
                    build_messages("zero_shot", row["question"]),
                ).encode()
            ).hexdigest()
            for row in validation_rows
        }
    report = {
        "immutable_source_and_validation_verified": verify_local_inputs,
        "archive_sha256": digest,
        "original_scores_preserved": True,
        "source_commit": transfer["evaluated_commit"],
        "engines": {},
        "limitations": [
            "Twenty-item validation diagnosis, not T2.6 or a baseline.",
            "Original checkpoint files are not part of this transfer.",
            "No model inference or revised extraction policy was used.",
        ],
    }
    all_rows = {}
    for engine in ENGINES:
        rows = [json.loads(line) for line in data[f"{engine}/predictions.jsonl"].splitlines()]
        _require(len(rows) == 20, "wrong prediction count")
        summary = summaries[engine]
        original_manifest = json.loads(data[f"{engine}/MANIFEST.json"])
        verified = []
        for entry in original_manifest["files"]:
            name = f"{engine}/{entry['path']}"
            if name not in data:
                _require(entry["path"] == "checkpoint.json", "unexpected missing original artifact")
                continue
            _require(
                hashlib.sha256(data[name]).hexdigest() == entry["sha256"],
                "original output manifest hash differs",
            )
            verified.append(entry["path"])
        _require(
            set(verified) == {"predictions.jsonl", "summary.json"},
            "original manifest must bind predictions and summary",
        )
        prediction_digest = hashlib.sha256(data[f"{engine}/predictions.jsonl"]).hexdigest()
        _require(
            prediction_digest == summary["predictions_sha256"], "summary prediction hash differs"
        )
        config = summary["provenance"]["config"]
        _require(
            config["split"] == "gsm8k_val"
            and config["prompt_id"] == "zero_shot"
            and config["system"] == "default"
            and config["n_fewshot"] == 0,
            "unexpected prompt or split in original receipt",
        )
        _require(
            config["temperature"] == 0
            and config["max_new_tokens"] == 512
            and config["n_items"] == 20,
            "unexpected decoding settings",
        )
        _require(
            summary["provenance"]["git_commit"] == transfer["evaluated_commit"],
            "evaluated source commit differs",
        )
        _require(summary["provenance"]["generation_mode"] == engine, "engine provenance differs")
        for local, row in zip(validation_rows, rows):
            _require(
                local["id"] == row["id"] and local["gold_answer"] == row["gold"],
                "prediction IDs/gold differ from locked validation selection",
            )
            _require(prompt_hashes[row["id"]] == row["prompt_hash"], "rendered prompt hash differs")
            score = score_item(row["raw_output"], row["gold"], row["finish_reason"])
            _require(
                (score.correct, score.format_failure, score.truncated, score.extracted.answer)
                == (
                    row["correct"],
                    row["format_failure"],
                    row["truncated"],
                    row["extracted_answer"],
                ),
                "saved score cannot be reproduced",
            )
        n = len(rows)
        metrics = {
            "n": n,
            "accuracy": sum(r["correct"] for r in rows) / n,
            "format_failure_rate": sum(r["format_failure"] for r in rows) / n,
            "truncation_rate": sum(r["truncated"] for r in rows) / n,
            "mean_output_tokens": float(np.mean([r["n_output_tokens"] for r in rows])),
            "median_output_tokens": float(np.median([r["n_output_tokens"] for r in rows])),
            "p95_output_tokens": float(np.quantile([r["n_output_tokens"] for r in rows], 0.95)),
        }
        for key, value in metrics.items():
            _require(
                math.isclose(value, summary[key], rel_tol=1e-12, abs_tol=1e-12),
                f"original summary metric differs: {key}",
            )
        report["engines"][engine] = {
            **metrics,
            "prediction_sha256": prediction_digest,
            "nonempty_outputs": sum(bool(r["raw_output"].strip()) for r in rows),
            "outputs_with_box_command": sum(r"\boxed" in r["raw_output"] for r in rows),
            "outputs_with_final_numerical_label": sum(
                bool(
                    re.search(
                        r"(?im)^\s*final numerical answer\s*:",
                        r["raw_output"],
                    )
                )
                for r in rows
            ),
            "original_manifest_files_verified": sorted(verified),
        }
        all_rows[engine] = rows
    pairs = list(zip(all_rows["hf"], all_rows["vllm"]))
    present = [
        (a, b)
        for a, b in pairs
        if a["extracted_answer"] is not None and b["extracted_answer"] is not None
    ]
    report["cross_engine_diagnostics"] = {
        "identical_raw_text_items": sum(a["raw_output"] == b["raw_output"] for a, b in pairs),
        "items_with_two_present_extractions": len(present),
        "agreement_on_present_extractions": (
            sum(a["extracted_answer"] == b["extracted_answer"] for a, b in present) / len(present)
            if present
            else None
        ),
        "is_T2_6_acceptance": False,
    }
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = audit_bundle(args.archive, args.sha256)
    atomic_write_text(
        args.out, json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n"
    )
    print(args.out)


if __name__ == "__main__":
    main()
