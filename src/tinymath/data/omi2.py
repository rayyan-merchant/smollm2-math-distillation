"""Pinned OMI-2 previews and governed final ingestion-candidate export."""

import argparse
import hashlib
import json
import logging
import os
import random
import re
import subprocess
import sys
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from itertools import islice
from pathlib import Path
from typing import Any

from tinymath.data.loaders import load_split
from tinymath.data.splits import normalize
from tinymath.utils.config import config_hash, load_yaml
from tinymath.utils.io import atomic_write_text, sha256_file, write_jsonl
from tinymath.utils.tokens import STUDENT_ID, count_tokens

DATASET_ID = "nvidia/OpenMathInstruct-2"
SPLITS = ("train", "train_1M", "train_2M", "train_5M")
SOURCES = {"gsm8k": "gold", "augmented_gsm8k": "voted"}
FIELDS = ("problem", "generated_solution", "expected_answer", "problem_source")
LOGGER = logging.getLogger(__name__)


def ingest_rows(
    rows: Iterable[dict[str, Any]], *, training: list[dict[str, Any]],
    validation: list[dict[str, Any]], revision: str, split: str,
    token_count: Callable[[str], int],
    allowed_sources: set[str] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Map a bounded source to unverified records, rejecting all validation matches.

    No scorer/prompt dependency: generated final answers remain unset until T3.6.
    Augmented expected answers are references from voting, never asserted true gold.
    """
    if split not in SPLITS or not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("require a discovered split and full pinned dataset revision")
    allowed_sources = set(SOURCES) if allowed_sources is None else allowed_sources
    if not allowed_sources or not allowed_sources <= set(SOURCES):
        raise ValueError("invalid allowed GSM8K sources")
    train = {normalize(row["question"]): row for row in training}
    heldout = {normalize(row["question"]) for row in validation}
    if "" in train or "" in heldout or set(train) & heldout:
        raise ValueError("training/validation must be nonempty questions with zero overlap")
    seen, kept, removed = Counter(), Counter(), Counter()
    records = []
    for index, row in enumerate(rows):
        if index and index % 100000 == 0:
            LOGGER.info("Scanned %d source rows; retained %d candidates", index, len(records))
        source = row.get("problem_source")
        if not isinstance(source, str) or not source.strip():
            raise ValueError(f"OMI-2 row {index}: missing/empty string problem_source")
        if source not in (*SOURCES, "math", "augmented_math"):
            raise ValueError(f"OMI-2 row {index}: undiscovered source {source!r}")
        seen[source] += 1
        if source not in SOURCES:
            removed["non_gsm8k"] += 1
            continue
        if source not in allowed_sources:
            removed["excluded_by_source_policy"] += 1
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


def validate_selection_policy(policy: dict) -> None:
    if (policy.get("schema_version") != 1 or policy.get("decision") != "D9"
            or policy.get("dataset_id") != DATASET_ID or policy.get("split") != "train_1M"
            or policy.get("allowed_sources") != ["gsm8k"]
            or type(policy.get("max_candidates_per_problem")) is not int
            or policy["max_candidates_per_problem"] != 2):
        raise ValueError("selection policy must implement approved D9 and D10")
    for key in ("decision_merge_commit", "dataset_revision"):
        if not re.fullmatch(r"[a-f0-9]{40}", str(policy.get(key, ""))):
            raise ValueError(f"selection requires a full pinned {key}")
    if not re.fullmatch(r"[a-f0-9]{64}", str(policy.get("decision_row_sha256", ""))):
        raise ValueError("selection requires the exact approved D9 row hash")
    for key in ("expected_source_rows", "minimum_available_rows"):
        if type(policy.get(key)) is not int or policy[key] <= 0:
            raise ValueError(f"{key} must be a positive integer")
    if type(policy.get("seed")) is not int or policy["seed"] < 0:
        raise ValueError("selection requires a nonnegative integer seed")


def _approved_selection(root: Path, policy: dict) -> None:
    """Require approval on main, not a locally edited DECIDED row."""
    validate_selection_policy(policy)
    if policy["expected_source_rows"] != 1000000:
        raise ValueError("the approved train_1M split contains 1,000,000 source rows")
    subprocess.run([sys.executable, str(root / "scripts/coord/check_ready.py"),
                    "T3.2", "--finish", "--lead", "riya"], check=True)
    subprocess.run(["git", "-C", str(root), "merge-base", "--is-ancestor",
                    policy["decision_merge_commit"], "origin/main"], check=True)
    approved = subprocess.check_output(
        ["git", "-C", str(root), "show", "origin/main:DECISIONS.md"], text=True,
    )
    local = (root / "DECISIONS.md").read_text(encoding="utf-8")
    for text in (approved, local):
        row = next((line for line in text.splitlines() if line.startswith("| D9 |")), "")
        cells = [cell.strip() for cell in row.strip("|").split("|")]
        if (len(cells) < 4 or cells[3] != "DECIDED"
                or hashlib.sha256(row.encode()).hexdigest() != policy["decision_row_sha256"]
                or policy["dataset_revision"] not in row
                or f"split {policy['split']}" not in row or "100:0" not in row):
            raise PermissionError("D9 is missing, unmerged or differs from the approved policy")


def select_candidates(records: list[dict], policy: dict) -> tuple[list[dict], dict]:
    """Seeded per-problem candidate selection; model-training pools are built later."""
    validate_selection_policy(policy)
    groups = defaultdict(list)
    seen = set()
    for row in sorted(records, key=lambda record: record["id"]):
        meta = row["meta"]
        if (row["id"] in seen or row["source"] != "omi2"
                or meta["problem_source"] != "gsm8k" or meta["gold_kind"] != "gold"
                or meta["dataset_revision"] != policy["dataset_revision"]
                or meta["split"] != policy["split"]):
            raise ValueError("candidate identity/source/provenance differs from approved D9")
        seen.add(row["id"])
        groups[row["problem_id"]].append(row)
    rng = random.Random(policy["seed"])
    selected = []
    for problem_id in sorted(groups):
        group = groups[problem_id]
        selected.extend(rng.sample(group, min(len(group), policy["max_candidates_per_problem"])))
    selected.sort(key=lambda row: row["meta"]["source_row_index"])
    if len(selected) < policy["minimum_available_rows"]:
        raise ValueError("insufficient original candidates; stop for recorded team revision")
    counts = Counter(row["problem_id"] for row in selected)
    return selected, {
        "selection_seed": policy["seed"], "candidate_cap_per_problem": 2,
        "eligible_rows_before_cap": len(records), "selected_rows": len(selected),
        "unique_problems": len(counts),
        "candidate_count_distribution": dict(Counter(counts.values())),
        "rows_removed_by_candidate_cap": len(records) - len(selected),
        "selection_policy_hash": config_hash(policy),
        "decision_merge_commit": policy["decision_merge_commit"],
        "decision_row_sha256": policy["decision_row_sha256"],
        "export_stage": "final_ingestion_candidates; raw/verified training pools remain T3.12",
    }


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
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    LOGGER.setLevel(logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=SPLITS, required=True,
                        help="exploratory input, not a D9 decision")
    parser.add_argument("--limit", type=int, required=True, help="maximum SOURCE rows scanned")
    parser.add_argument("--out", type=Path, default=Path("data/pools/omi2_ingest/preview.jsonl"))
    parser.add_argument("--report", type=Path, default=Path("reports/omi2_stats.json"))
    parser.add_argument("--coverage-only", action="store_true",
                        help="audit question/source columns only; write no candidate JSONL")
    parser.add_argument("--final", action="store_true", help="export under merged D9 selection")
    parser.add_argument("--selection-config", type=Path, default=Path("configs/data/omi2.yaml"))
    args = parser.parse_args()
    if args.limit <= 0 or args.out.resolve() == args.report.resolve():
        parser.error("require a positive limit and distinct output/report paths")
    if args.final and args.coverage_only:
        parser.error("final export and coverage-only audit are different modes")
    if (not args.coverage_only and args.out.exists()) or args.report.exists():
        parser.error("preview outputs already exist; choose fresh paths")
    root = Path(os.environ.get("TINYMATH_ROOT", Path(__file__).resolve().parents[3]))
    policy = None
    if args.final:
        policy = load_yaml(args.selection_config)
        _approved_selection(root, policy)
        if args.split != policy["split"] or args.limit != policy["expected_source_rows"]:
            parser.error("final export must scan the entire approved split")
    pins = load_yaml(root / "configs/revisions.yaml")
    dataset, student = pins["datasets"]["omi2"], pins["models"]["student"]
    if dataset["id"] != DATASET_ID or student["id"] != STUDENT_ID:
        raise ValueError("unexpected dataset/student repository")
    if policy and dataset["sha"] != policy["dataset_revision"]:
        raise ValueError("dataset pin differs from the approved selection policy")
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
                **({"allowed_sources": set(policy["allowed_sources"])} if policy else {}),
            )
    finally:
        close = getattr(rows, "close", None)
        if close is not None:
            close()
    if policy:
        if report["input_rows"] != policy["expected_source_rows"]:
            raise ValueError("approved split was not fully scanned; no final output written")
        records, selection = select_candidates(records, policy)
        validation_keys = {normalize(row["question"]) for row in validation}
        report.update(selection)
        report.update({
            "preview_only": False, "selection_decision": "merged D9; original-only 100:0",
            "kept_rows": len(records),
            "kept_by_problem_source": dict(Counter(
                row["meta"]["problem_source"] for row in records
            )),
            "kept_by_gold_kind": dict(Counter(row["meta"]["gold_kind"] for row in records)),
            "total_completion_tokens": sum(row["n_completion_tokens"] for row in records),
            "validation_overlaps_remaining": sum(
                normalize(row["problem"]) in validation_keys for row in records
            ),
            "source_sha256": sha256_file(Path(__file__)),
        })
        if report["validation_overlaps_remaining"]:
            raise ValueError("validation questions remain; final export refused")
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
