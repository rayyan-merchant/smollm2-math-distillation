"""Ingest pinned OpenMathInstruct-2 candidates and inspect a bounded prefix.

Run ``python -m tinymath.data.omi2`` for the pre-D9 discovery report.
"""

import argparse
import hashlib
import io
import json
import os
import re
from collections import Counter
from collections.abc import Iterable
from http.client import IncompleteRead
from itertools import islice
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

from tinymath.data.loaders import load_split
from tinymath.data.splits import normalize
from tinymath.utils.config import load_yaml
from tinymath.utils.io import atomic_write_text, sha256_file, write_jsonl
from tinymath.utils.tokens import STUDENT_ID, count_tokens, get_student_tokenizer

DATASET_ID = "nvidia/OpenMathInstruct-2"
SUBSETS = ("train", "train_1M", "train_2M", "train_5M")
COLUMNS = {"problem", "generated_solution", "expected_answer", "problem_source"}
GOLD_KINDS = {"gsm8k": "gold", "augmented_gsm8k": "voted"}


class RemoteParquet(io.RawIOBase):
    """Read the byte ranges requested by Arrow, shared with the raw downloader."""

    _CHUNK_BYTES = 4 * 1024 * 1024

    def __init__(self, url):
        self.url = url
        self.position = 0
        with self.request("bytes=-1") as response:
            self.size = int(response.headers["Content-Range"].rsplit("/", 1)[1])

    def request(self, byte_range):
        response = urlopen(Request(self.url, headers={"Range": byte_range}), timeout=45)
        if response.status != 206:
            response.close()
            raise OSError("The dataset host did not honor the requested byte range")
        return response

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=io.SEEK_SET):
        base = {io.SEEK_SET: 0, io.SEEK_CUR: self.position, io.SEEK_END: self.size}[whence]
        if base + offset < 0:
            raise ValueError("Negative byte offset")
        self.position = base + offset
        return self.position

    def read(self, size=-1):
        end = self.size if size < 0 else min(self.position + size, self.size)
        if end <= self.position:
            return b""
        parts = []
        for start in range(self.position, end, self._CHUNK_BYTES):
            stop = min(start + self._CHUNK_BYTES, end)
            for attempt in range(3):
                try:
                    with self.request(f"bytes={start}-{stop - 1}") as response:
                        data = response.read()
                    break
                except (TimeoutError, ConnectionError, IncompleteRead, URLError):
                    if attempt == 2:
                        raise
            if len(data) != stop - start:
                raise OSError("Incomplete dataset byte range")
            parts.append(data)
        self.position = end
        return b"".join(parts)


def ingest_records(
    rows: Iterable[dict[str, Any]],
    train: list[dict[str, Any]],
    validation: list[dict[str, Any]],
    *,
    dataset_revision: str,
    student_revision: str,
    subset: str,
    shard: str,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Map both GSM8K sources, removing validation matches before gold lookup."""
    heldout = {normalize(row["question"]) for row in validation}
    original_gold = {}
    for row in train:
        key = normalize(row["question"])
        previous = original_gold.get(key)
        if previous and previous["gold_answer"] != row["gold_answer"]:
            raise ValueError("Ambiguous original GSM8K gold for a normalized question")
        original_gold.setdefault(key, row)
    observed = Counter()
    candidates = Counter()
    kept_sources = Counter()
    removed_validation = Counter()
    kinds = Counter()
    unmatched = 0
    removed_questions = set()
    pool = []
    for index, row in enumerate(rows):
        source = row.get("problem_source")
        if not isinstance(source, str) or not source.strip():
            raise ValueError(f"OMI-2 row {index} requires a nonempty problem_source")
        observed[source] += 1
        if source not in GOLD_KINDS:
            continue
        candidates[source] += 1
        for field in ("problem", "generated_solution", "expected_answer"):
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise ValueError(f"OMI-2 row {index} requires a nonempty {field}")
        key = normalize(row["problem"])
        if key in heldout:
            removed_validation[source] += 1
            removed_questions.add(key)
            continue
        original = original_gold.get(key)
        if source == "gsm8k" and original is None:
            unmatched += 1
            continue
        problem_id = (
            original["id"] if original is not None
            else "omi2_augmented_" + hashlib.sha256(key.encode()).hexdigest()
        )
        kind = GOLD_KINDS[source]
        pool.append({
            "id": f"omi2_{dataset_revision}_{subset}_{index}",
            "source": "omi2", "problem_id": problem_id, "problem": row["problem"],
            "solution": row["generated_solution"],
            # Extraction and correctness checks use the shared harness in T3.6.
            "final_answer": "",
            "gold_answer": (
                original["gold_answer"] if source == "gsm8k" else row["expected_answer"]
            ),
            "verified": False,
            "n_completion_tokens": count_tokens(
                row["generated_solution"], revision=student_revision,
            ),
            "meta": {
                "problem_source": source, "expected_answer": row["expected_answer"],
                "gold_kind": kind, "dataset_revision": dataset_revision,
                "student_revision": student_revision, "subset": subset,
                "source_shard": shard, "source_row": index,
            },
        })
        kept_sources[source] += 1
        kinds[kind] += 1
    stats = {
        "rows_examined": observed.total(),
        "observed_problem_source_counts": dict(sorted(observed.items())),
        "gsm8k_candidate_counts": dict(sorted(candidates.items())),
        "excluded_non_gsm8k": observed.total() - candidates.total(),
        "removed_validation_counts": dict(sorted(removed_validation.items())),
        "removed_validation_rows": removed_validation.total(),
        "removed_unique_validation_questions": len(removed_questions),
        "removed_unmatched_original_rows": unmatched,
        "kept_problem_source_counts": dict(sorted(kept_sources.items())),
        "kept_gold_kind_counts": {kind: kinds[kind] for kind in ("gold", "voted")},
        "kept_rows": len(pool),
        "unique_kept_problems": len({row["problem_id"] for row in pool}),
        "unique_kept_problems_by_gold_kind": {
            kind: len({row["problem_id"] for row in pool if row["meta"]["gold_kind"] == kind})
            for kind in ("gold", "voted")
        },
        "total_completion_tokens": sum(row["n_completion_tokens"] for row in pool),
    }
    return pool, stats


def discover(
    *, subset: str = "train_1M", max_rows: int = 10000,
    output_path: str | Path | None = None, report_path: str | Path | None = None,
) -> dict[str, Any]:
    """Inspect a prefix of one shard, with its scope explicitly recorded for D9."""
    if subset not in SUBSETS or max_rows <= 0:
        raise ValueError("choose a published subset and a positive discovery row limit")
    import pyarrow.parquet as parquet
    from huggingface_hub import HfApi

    root = Path(os.environ.get("TINYMATH_ROOT", Path(__file__).resolve().parents[3]))
    pins = load_yaml(root / "configs/revisions.yaml")
    pin = pins["datasets"]["omi2"]
    if pin["id"] != DATASET_ID or not re.fullmatch(r"[a-f0-9]{40}", pin["sha"]):
        raise ValueError("OMI-2 requires its declared repository and full pinned revision")
    student = pins["models"]["student"]
    if student["id"] != STUDENT_ID:
        raise ValueError("student token counts require the declared SmolLM2 model")
    train = load_split("gsm8k_train")
    validation = load_split("gsm8k_val")
    if (len(train), len(validation)) != (6973, 500):
        raise ValueError("discovery requires the complete locked train and validation splits")
    get_student_tokenizer(student["sha"])
    info = HfApi().dataset_info(DATASET_ID, revision=pin["sha"])
    if info.sha != pin["sha"]:
        raise ValueError("resolved OMI-2 revision differs from the configured pin")
    shards = sorted(
        item.rfilename for item in info.siblings
        if Path(item.rfilename).name.startswith(subset + "-")
        and item.rfilename.endswith(".parquet")
    )
    if not shards:
        raise ValueError(f"No Parquet shards found for {subset}")
    shard = shards[0]
    url = f"https://huggingface.co/datasets/{DATASET_ID}/resolve/{pin['sha']}/{shard}"
    with RemoteParquet(url + "?download=true") as remote:
        table = parquet.ParquetFile(remote)
        schema = {field.name: str(field.type) for field in table.schema_arrow}
        if set(schema) != COLUMNS:
            raise ValueError(f"Unexpected OMI-2 columns: {sorted(schema)}")
        batches = table.iter_batches(batch_size=min(max_rows, 10000))
        rows = (row for batch in batches for row in batch.to_pylist())
        pool, stats = ingest_records(
            islice(rows, max_rows), train, validation, dataset_revision=pin["sha"],
            student_revision=student["sha"], subset=subset, shard=shard,
        )
        shard_rows = table.metadata.num_rows
    output = Path(output_path) if output_path is not None else (
        root / "data/pools/omi2_ingest_discovery.jsonl"
    )
    destination = Path(report_path) if report_path is not None else root / "reports/omi2_stats.json"
    write_jsonl(output, pool)
    stats.update({
        "schema_version": 1, "dataset_id": DATASET_ID, "dataset_revision": pin["sha"],
        "student_revision": student["sha"], "observed_schema": schema,
        "scope": {
            "kind": "discovery_prefix", "subset": subset, "shard": shard,
            "subset_shards": len(shards), "shard_rows": shard_rows,
            "requested_max_rows": max_rows, "complete_subset": False,
            "final_D9_sample": False,
        },
        "export": {
            "path": Path(os.path.relpath(output, root)).as_posix(),
            "sha256": sha256_file(output), "size": output.stat().st_size, "rows": len(pool),
        },
    })
    atomic_write_text(destination, json.dumps(stats, sort_keys=True, indent=2) + "\n")
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subset", choices=SUBSETS, default="train_1M")
    parser.add_argument("--max-rows", type=int, default=10000)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    print(json.dumps(discover(
        subset=args.subset, max_rows=args.max_rows, output_path=args.out, report_path=args.report,
    ), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
