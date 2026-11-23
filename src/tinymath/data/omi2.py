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


def _bounded_rows(rows: Iterable[dict[str, Any]], limit: int):
    iterator = iter(rows)
    try:
        yield from islice(iterator, limit)
    finally:
        close = getattr(iterator, "close", None)
        if close is not None:
            close()


def _parquet_rows(revision: str, split: str, batch_size: int, columns: list[str] | None):
    """Read pinned shards synchronously; no Dataset scanner/background Arrow I/O."""
    from huggingface_hub import HfApi, HfFileSystem
    from pyarrow.parquet import ParquetFile

    files = HfApi().list_repo_files(DATASET_ID, repo_type="dataset", revision=revision)
    shards = sorted(name for name in files
                    if name.startswith(f"data/{split}-") and name.endswith(".parquet"))
    if not shards:
        raise ValueError("no Parquet shards found for the pinned split")
    filesystem = HfFileSystem()
    for name in shards:
        path = f"datasets/{DATASET_ID}@{revision}/{name}"
        with filesystem.open(path, "rb") as source:
            with ParquetFile(source, pre_buffer=False) as parquet:
                if set(parquet.schema_arrow.names) != set(FIELDS):
                    raise ValueError("OMI-2 schema differs from the discovered four fields")
                batches = parquet.iter_batches(
                    batch_size=batch_size, columns=columns, use_threads=False,
                )
                try:
                    for batch in batches:
                        yield from batch.to_pylist()
                finally:
                    batches.close()


def stream_rows(
    revision: str, split: str, limit: int, *, columns: list[str] | None = None,
) -> Iterable[dict[str, Any]]:
    """Bound source rows and explicitly close the pinned synchronous reader."""
    if not re.fullmatch(r"[a-f0-9]{40}", revision) or split not in SPLITS:
        raise ValueError("invalid dataset pin/split")
    if type(limit) is not int or limit <= 0:
        raise ValueError("limit must be a positive integer")
    return _bounded_rows(
        _parquet_rows(revision, split, min(limit, 1000), columns), limit,
    )


def audit_coverage(rows, *, training, validation):
    """Count available problems/solutions without choosing a subset or source ratio."""
    train = {normalize(row["question"]): row["id"] for row in training}
    heldout = {normalize(row["question"]) for row in validation}
    if "" in train or "" in heldout or set(train) & heldout:
        raise ValueError("training/validation must have valid disjoint questions")
    sources, excluded = Counter(), Counter()
    problems = {source: Counter() for source in SOURCES}
    for index, row in enumerate(rows):
        source = row.get("problem_source")
        if source not in (*SOURCES, "math", "augmented_math"):
            raise ValueError(f"row {index}: unknown problem_source")
        sources[source] += 1
        if source not in SOURCES:
            continue
        question = row.get("problem")
        if not isinstance(question, str) or not normalize(question):
            raise ValueError(f"row {index}: invalid problem")
        key = normalize(question)
        if key in heldout:
            excluded[source] += 1
            continue
        if source == "gsm8k" and key not in train:
            raise ValueError(f"row {index}: original question absent from locked training")
        problems[source][key] += 1
    return {
        "preview_only": True, "coverage_only": True, "input_rows": sum(sources.values()),
        "input_by_problem_source": dict(sorted(sources.items())),
        "validation_removed_by_source": dict(sorted(excluded.items())),
        "available_before_quality_filters": {
            source: {"rows": sum(counts.values()), "unique_problems": len(counts),
                     "rows_after_two_per_problem_cap": sum(min(2, n) for n in counts.values())}
            for source, counts in problems.items()
        },
        "selection_decision": "D9 pending; coverage audit only, no final sampling",
        "limits": ["Prefix coverage is not a random sample",
                   "Only validation removal applied; no answer, length or decontamination filters",
                   "Counts do not guarantee final verified-pool size"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=SPLITS, required=True,
                        help="exploratory input, not a D9 decision")
    parser.add_argument("--limit", type=int, required=True, help="maximum SOURCE rows scanned")
    parser.add_argument("--out", type=Path, default=Path("data/pools/omi2_ingest/preview.jsonl"))
    parser.add_argument("--report", type=Path, default=Path("reports/omi2_stats.json"))
    parser.add_argument("--coverage-only", action="store_true",
                        help="audit question/source columns only; write no candidate JSONL")
    args = parser.parse_args()
    if args.limit <= 0 or args.out.resolve() == args.report.resolve():
        parser.error("require a positive limit and distinct output/report paths")
    if (not args.coverage_only and args.out.exists()) or args.report.exists():
        parser.error("preview outputs already exist; choose fresh paths")
    root = Path(os.environ.get("TINYMATH_ROOT", Path(__file__).resolve().parents[3]))
    pins = load_yaml(root / "configs/revisions.yaml")
    dataset, student = pins["datasets"]["omi2"], pins["models"]["student"]
    if dataset["id"] != DATASET_ID or student["id"] != STUDENT_ID:
        raise ValueError("unexpected dataset/student repository")
    if not re.fullmatch(r"[a-f0-9]{40}", student["sha"]):
        raise ValueError("student requires a full pinned revision")
    training, validation = load_split("gsm8k_train"), load_split("gsm8k_val")
    rows = stream_rows(dataset["sha"], args.split, args.limit,
                       **({"columns": ["problem", "problem_source"]} if args.coverage_only else {}))
    try:
        if args.coverage_only:
            report = audit_coverage(rows, training=training, validation=validation)
            report.update(dataset_id=DATASET_ID, dataset_revision=dataset["sha"], split=args.split)
            records = []
        else:
            records, report = ingest_rows(
                rows, training=training, validation=validation, revision=dataset["sha"],
                split=args.split,
                token_count=lambda text: count_tokens(text, revision=student["sha"]),
            )
    finally:
        close = getattr(rows, "close", None)
        if close is not None:
            close()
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
    if not args.coverage_only:
        write_jsonl(args.out, records)
        report["output_sha256"] = hashlib.sha256(args.out.read_bytes()).hexdigest()
    atomic_write_text(args.report, json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
