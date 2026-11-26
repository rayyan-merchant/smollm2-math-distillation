"""Local D8 export; the executable obtains held-out text only via the loader."""

import argparse
import csv
import hashlib
import json
import subprocess
import sys
from collections import Counter
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path

from tinymath.decontam.run import Config, ReviewLimitExceeded, decontaminate
from tinymath.utils.config import load_yaml
from tinymath.utils.io import (
    atomic_text_file,
    atomic_write_text,
    read_jsonl,
    sha256_file,
    write_jsonl,
)

QUEUE_FIELDS = ["pool_id", "heldout_id", "method", "score", "pool_text", "heldout_text"]
FROZEN = {
    "schema_version": 1,
    "exact_remove": True,
    "shared_8grams_review": 1,
    "shingle_words": 5,
    "jaccard_review": 0.7,
    "jaccard_remove": 0.8,
    "cosine_review": 0.90,
    "cosine_masked_exact_remove": 0.95,
    "max_review_pairs": 300,
}


def load_config(path):
    raw = load_yaml(path)
    if any(raw.get(k) != v for k, v in FROZEN.items()):
        raise ValueError("config differs from frozen D8 policy; human change-log required")
    cfg = Config(**{k: raw[k] for k in asdict(Config())})
    if cfg.embedding_model != Config().embedding_model:
        raise ValueError("D8 requires all-MiniLM-L6-v2")
    return cfg


def _csv(path, rows, fields):
    with atomic_text_file(path) as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _decisions(path):
    result = {}
    if path is not None and Path(path).exists():
        with Path(path).open(encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream):
                pair = (row["pool_id"], row["heldout_id"])
                if pair in result:
                    raise ValueError("duplicate human review decision")
                if row["decision"] not in {"keep", "remove"}:
                    raise ValueError("review decision must be keep or remove")
                result[pair] = row["decision"]
    return result


def run_export(source, heldout, cfg, out, *, pool_name, decisions_path=None, encode_fn=None):
    """Write to a fresh directory, leaving source and locked artifacts unchanged."""
    out, source = Path(out), Path(source)
    if out.exists():
        raise FileExistsError(out)
    records = list(read_jsonl(source))
    decisions = _decisions(decisions_path)
    audit = []
    try:
        kept, removed, queue = decontaminate(
            records, heldout, cfg, encode_fn=encode_fn, decisions=decisions, audit=audit
        )
    except ReviewLimitExceeded as error:
        out.mkdir(parents=True)
        _csv(out / "review_queue.csv", error.queue, QUEUE_FIELDS)
        atomic_write_text(
            out / "STOP.json",
            json.dumps(
                {
                    "reason": str(error),
                    "input_sha256": sha256_file(source),
                    "usable_pool_written": False,
                },
                sort_keys=True,
            )
            + "\n",
        )
        raise
    out.mkdir(parents=True)
    write_jsonl(out / "kept.jsonl", kept)
    write_jsonl(out / "removed.jsonl", removed)
    _csv(out / "review_queue.csv", queue, QUEUE_FIELDS)
    auto_ids = {r["pool_id"] for r in audit}
    pairs = {(r["pool_id"], r["heldout_id"]) for r in queue}
    methods = sorted({r["method"] for r in audit} | {r["method"] for r in queue})
    stages = [
        {
            "pool": pool_name,
            "stage": method,
            "auto_flagged_rows": len({r["pool_id"] for r in audit if r["method"] == method}),
            "review_pairs": len(
                {(r["pool_id"], r["heldout_id"]) for r in queue if r["method"] == method}
            ),
        }
        for method in methods
    ]
    _csv(out / "pool_waterfall.csv", stages, ["pool", "stage", "auto_flagged_rows", "review_pairs"])
    report = {
        "pool": pool_name,
        "input_rows": len(records),
        "kept_rows": len(kept),
        "removed_rows": len(removed),
        "auto_removed_rows": len(auto_ids),
        "review_excluded_rows": len({r["id"] for r in removed} - auto_ids),
        "review_pairs": len(pairs),
        "unreviewed_pairs": sum(pair not in decisions for pair in pairs),
        "heldout_counts": {key: len(rows) for key, rows in heldout.items()},
        "embedding_mode": "injected_synthetic" if encode_fn else "real_cpu",
        "review_method_counts": dict(Counter(r["method"] for r in queue)),
        "auto_method_counts": dict(Counter(r["method"] for r in audit)),
    }
    atomic_write_text(out / "summary.json", json.dumps(report, sort_keys=True, indent=2) + "\n")
    heldout_hash = hashlib.sha256(
        json.dumps(heldout, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    manifest = {
        "config": asdict(cfg),
        "policy": FROZEN,
        "input_sha256": sha256_file(source),
        "heldout_questions_sha256": heldout_hash,
        "decisions_sha256": sha256_file(decisions_path)
        if decisions_path is not None and Path(decisions_path).exists()
        else None,
        "outputs": {
            p.name: {"sha256": sha256_file(p), "size": p.stat().st_size}
            for p in sorted(out.iterdir())
        },
        "library_versions": {name: version(name) for name in ("numpy", "datasketch")},
    }
    if encode_fn is None:
        manifest["library_versions"]["sentence-transformers"] = version("sentence-transformers")
    atomic_write_text(out / "manifest.json", json.dumps(manifest, sort_keys=True, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pool", type=Path, required=True)
    parser.add_argument("--pool-name", required=True)
    parser.add_argument("--config", type=Path, default=Path("configs/decontam.yaml"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--decisions", type=Path, default=Path("data/decontam/review_decisions.csv")
    )
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    if not args.out.resolve().is_relative_to((root / "data/decontam").resolve()):
        parser.error("--out must be inside data/decontam; locked inputs are read-only")
    # Refuse stale/missing handoffs before reading real data.
    for command in (["check_ready.py", "T3.4"], ["handoff.py", "verify", "HO-09"]):
        subprocess.run(
            [sys.executable, str(root / "scripts/coord" / command[0]), *command[1:]],
            cwd=root,
            check=True,
        )
    from tinymath.data.loaders import load_heldout_questions

    cfg = load_config(args.config)
    heldout = load_heldout_questions()
    expected = {
        "gsm8k_val": 500,
        "gsm8k_test": 1319,
        "math500": 500,
        "param_dev": 50,
        "param_test": 204,
    }
    if {k: len(v) for k, v in heldout.items()} != expected:
        raise ValueError("held-out question counts differ from the published inputs")
    try:
        report = run_export(
            args.pool,
            heldout,
            cfg,
            args.out,
            pool_name=args.pool_name,
            decisions_path=args.decisions,
        )
    except ReviewLimitExceeded as error:
        parser.exit(10, f"{error}; inspect {args.out / 'review_queue.csv'}\n")
    print(json.dumps(report, sort_keys=True, indent=2))
