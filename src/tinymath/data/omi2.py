"""Bounded OMI-2 ingestion preview; final subset/ratio selection waits for D9."""

import argparse
import hashlib
import json
import os
import re
from collections import Counter
from collections.abc import Callable, Iterable
from itertools import islice
from pathlib import Path
from typing import Any

from tinymath.data.loaders import load_split
from tinymath.data.splits import normalize
from tinymath.utils.config import load_yaml
from tinymath.utils.io import atomic_write_text, sha256_file, write_jsonl
from tinymath.utils.tokens import STUDENT_ID, count_tokens

DATASET_ID = "nvidia/OpenMathInstruct-2"
SPLITS = ("train", "train_1M", "train_2M", "train_5M")
SOURCES = {"gsm8k": "gold", "augmented_gsm8k": "voted"}
FIELDS = ("problem", "generated_solution", "expected_answer", "problem_source")


def ingest_rows(
    rows: Iterable[dict[str, Any]], *, training: list[dict[str, Any]],
    validation: list[dict[str, Any]], revision: str, split: str,
    token_count: Callable[[str], int],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Map a bounded source to unverified records, rejecting all validation matches.

    No scorer/prompt dependency: generated final answers remain unset until T3.6.
    Augmented expected answers are references from voting, never asserted true gold.
    """
    if split not in SPLITS or not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("require a discovered split and full pinned dataset revision")
    train = {normalize(row["question"]): row for row in training}
    heldout = {normalize(row["question"]) for row in validation}
    if "" in train or "" in heldout or set(train) & heldout:
        raise ValueError("training/validation must be nonempty questions with zero overlap")
    seen, kept, removed = Counter(), Counter(), Counter()
    records = []
    for index, row in enumerate(rows):
        source = row.get("problem_source")
        if not isinstance(source, str) or not source.strip():
            raise ValueError(f"OMI-2 row {index}: missing/empty string problem_source")
        if source not in (*SOURCES, "math", "augmented_math"):
            raise ValueError(f"OMI-2 row {index}: undiscovered source {source!r}")
        seen[source] += 1
        if source not in SOURCES:
            removed["non_gsm8k"] += 1
            continue
        for field in FIELDS:
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise ValueError(f"OMI-2 row {index}: missing/empty string {field}")
        key = normalize(row["problem"])
        if not key:
            raise ValueError(f"OMI-2 row {index}: empty normalized problem")
        if key in heldout:
            removed["validation_overlap"] += 1
            continue
        if source == "gsm8k" and key not in train:
            raise ValueError(f"OMI-2 row {index}: original GSM8K problem absent from train")
        n_tokens = token_count(row["generated_solution"])
        if type(n_tokens) is not int or n_tokens <= 0:
            raise ValueError("token counter must return a positive Python integer")
        kind = SOURCES[source]
        reference = row["expected_answer"].strip()
        if kind == "gold":
            reference = train[key]["gold_answer"]
        records.append({
            "id": f"omi2_{revision}_{split}_{index}", "source": "omi2",
            "problem_id": train[key]["id"] if source == "gsm8k" else (
                "omi2_augmented_" + hashlib.sha256(key.encode()).hexdigest()
            ),
            "problem": row["problem"], "solution": row["generated_solution"],
            "final_answer": "", "gold_answer": reference, "verified": False,
            "n_completion_tokens": n_tokens,
            "meta": {"problem_source": source, "expected_answer": row["expected_answer"],
                     "gold_kind": kind, "dataset_revision": revision, "split": split,
                     "source_row_index": index},
        })
        kept[source] += 1
    report = {
        "preview_only": True, "selection_decision": "D9 pending; no final sampling",
        "dataset_id": DATASET_ID, "dataset_revision": revision, "split": split,
        "input_rows": sum(seen.values()), "input_by_problem_source": dict(sorted(seen.items())),
        "kept_rows": len(records), "kept_by_problem_source": dict(sorted(kept.items())),
        "kept_by_gold_kind": dict(sorted(Counter(
            record["meta"]["gold_kind"] for record in records
        ).items())), "removed": dict(sorted(removed.items())),
        "validation_overlaps_remaining": sum(normalize(r["problem"]) in heldout for r in records),
        "total_completion_tokens": sum(r["n_completion_tokens"] for r in records),
    }
    return records, report


def stream_rows(revision: str, split: str, limit: int) -> Iterable[dict[str, Any]]:
    """Use the dataset card's streaming API with an explicit revision and row bound."""
    if not re.fullmatch(r"[a-f0-9]{40}", revision) or split not in SPLITS:
        raise ValueError("invalid dataset pin/split")
    if type(limit) is not int or limit <= 0:
        raise ValueError("limit must be a positive integer")
    from datasets import load_dataset

    return islice(load_dataset(DATASET_ID, revision=revision, split=split, streaming=True), limit)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=SPLITS, required=True,
                        help="exploratory input, not a D9 decision")
    parser.add_argument("--limit", type=int, required=True, help="maximum SOURCE rows scanned")
    parser.add_argument("--out", type=Path, default=Path("data/pools/omi2_ingest/preview.jsonl"))
    parser.add_argument("--report", type=Path, default=Path("reports/omi2_stats.json"))
    args = parser.parse_args()
    if args.limit <= 0 or args.out.resolve() == args.report.resolve():
        parser.error("require a positive limit and distinct output/report paths")
    if args.out.exists() or args.report.exists():
        parser.error("preview outputs already exist; choose fresh paths")
    root = Path(os.environ.get("TINYMATH_ROOT", Path(__file__).resolve().parents[3]))
    pins = load_yaml(root / "configs/revisions.yaml")
    dataset, student = pins["datasets"]["omi2"], pins["models"]["student"]
    if dataset["id"] != DATASET_ID or student["id"] != STUDENT_ID:
        raise ValueError("unexpected dataset/student repository")
    if not re.fullmatch(r"[a-f0-9]{40}", student["sha"]):
        raise ValueError("student requires a full pinned revision")
    training, validation = load_split("gsm8k_train"), load_split("gsm8k_val")
    records, report = ingest_rows(
        stream_rows(dataset["sha"], args.split, args.limit), training=training,
        validation=validation, revision=dataset["sha"], split=args.split,
        token_count=lambda text: count_tokens(text, revision=student["sha"]),
    )
    report["student_revision"] = student["sha"]
    report["source_row_limit"] = args.limit
    report["provenance_sha256"] = {
        name: sha256_file(root / name) for name in (
            "configs/revisions.yaml", "data/splits/MANIFEST.json",
            "data/splits/gsm8k_train.jsonl", "data/splits/gsm8k_val.jsonl",
        )
    }
    for record in records:
        record["meta"]["student_revision"] = student["sha"]
    write_jsonl(args.out, records)
    report["output_sha256"] = hashlib.sha256(args.out.read_bytes()).hexdigest()
    atomic_write_text(args.report, json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
