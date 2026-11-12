"""Local split access with an explicit lock around held-out answers.

Upstream downloads belong to the data-preparation tasks. These readers never
download data or fall back to a Hub split when a reviewed local export is absent.
"""

import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from tinymath.utils.config import load_yaml
from tinymath.utils.io import read_jsonl

_DEFAULT_ROOT = Path(__file__).resolve().parents[3]
_SPLITS = {
    "gsm8k_train": ("data/splits/gsm8k_train.jsonl", "gsm8k"),
    "gsm8k_val": ("data/splits/gsm8k_val.jsonl", "gsm8k"),
    "gsm8k_test": ("data/splits/gsm8k_test.jsonl", "gsm8k"),
    "math500": ("data/raw/math500.jsonl", "math500"),
    "param_dev": ("data/param/param_dev.jsonl", None),
    "param_test": ("data/param/param_test.jsonl", None),
}
_TEST_SPLITS = frozenset({"gsm8k_test", "math500", "param_test"})
_DATASET_IDS = {"gsm8k": "openai/gsm8k", "math500": "HuggingFaceH4/MATH-500"}


def _root() -> Path:
    return Path(os.environ.get("TINYMATH_ROOT", _DEFAULT_ROOT))


def _dataset_revision(root: Path, dataset: str) -> str:
    """Validate the source pin before opening any dataset export."""
    config = load_yaml(root / "configs/revisions.yaml")
    if config.get("schema_version") != 1:
        raise ValueError("revisions require schema_version: 1")
    datasets = config.get("datasets")
    entry = datasets.get(dataset) if isinstance(datasets, dict) else None
    if not isinstance(entry, dict) or entry.get("id") != _DATASET_IDS[dataset]:
        raise ValueError(f"datasets.{dataset} requires repository {_DATASET_IDS[dataset]}")
    revision = entry.get("sha")
    if not isinstance(revision, str) or not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError(f"datasets.{dataset} requires a full commit SHA revision")
    try:
        discovered = datetime.fromisoformat(entry["date"].replace("Z", "+00:00"))
    except (KeyError, TypeError, AttributeError, ValueError) as error:
        raise ValueError(f"datasets.{dataset} requires an ISO discovery date") from error
    if discovered.tzinfo is None:
        raise ValueError(f"datasets.{dataset} discovery date requires a timezone")
    return revision


def _read_records(path: Path, *, revision: str | None) -> list[dict[str, Any]]:
    """Read an explicit local export after its source revision has been checked.

    ``None`` is reserved for our original parameterized data, which has no Hub
    revision. The revision argument makes the validated pin explicit at the I/O
    boundary; it does not assert that an export's provenance has been verified.
    Handoff manifests supply that separate provenance check.
    """
    if revision is not None and not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("revision must be a full commit SHA")
    rows = list(read_jsonl(path))
    seen = set()
    for index, row in enumerate(rows, 1):
        for field in ("id", "question"):
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise ValueError(f"{path}: record {index} requires a nonempty {field}")
        if row["id"] in seen:
            raise ValueError(f"{path}: duplicate id {row['id']!r}")
        seen.add(row["id"])
    return rows


def load_split(name: str, *, final: bool = False) -> list[dict[str, Any]]:
    """Load a normalized local split; held-out answers require both opt-ins.

    All access checks happen before opening data or revision files. Final-run
    freeze, checkpoint and rerun checks belong to ``eval/final_eval.py``.
    """
    if not isinstance(name, str) or name not in _SPLITS:
        raise ValueError(f"Unknown split {name!r}; choose from {', '.join(_SPLITS)}")
    if not isinstance(final, bool):
        raise TypeError("final must be a bool")
    if name in _TEST_SPLITS and not (final and os.environ.get("TINYMATH_FINAL") == "1"):
        raise PermissionError(
            f"{name} answers are locked: use the human-run final evaluator after freeze; "
            "both final=True and TINYMATH_FINAL=1 are required"
        )
    root = _root()
    relative, dataset = _SPLITS[name]
    revision = _dataset_revision(root, dataset) if dataset else None
    path = root / relative
    rows = _read_records(path, revision=revision)
    required = ("gold_answer", "solution") if dataset == "gsm8k" else ("gold_answer",)
    for index, row in enumerate(rows, 1):
        for field in required:
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise ValueError(f"{path}: record {index} requires a nonempty {field}")
    return rows


def load_heldout_questions() -> dict[str, list[dict[str, str]]]:
    """Return only ids/questions for decontamination, never parameterized gold.

    The combined HO-09 export carries only id/question fields. Its ids must start
    with ``param_dev_`` or ``param_test_`` so the two sets can be separated without
    opening private templates or answer files. Unexpected ids fail closed.
    """
    root = _root()
    # Validate both upstream pins before reading any held-out export.
    revisions = {key: _dataset_revision(root, key) for key in _DATASET_IDS}
    result: dict[str, list[dict[str, str]]] = {}
    for name in ("gsm8k_val", "gsm8k_test", "math500"):
        relative, dataset = _SPLITS[name]
        rows = _read_records(root / relative, revision=revisions[dataset])
        result[name] = [{"id": row["id"], "question": row["question"]} for row in rows]
    result.update(param_dev=[], param_test=[])
    rows = _read_records(root / "data/param/param_heldout_questions.jsonl", revision=None)
    for row in rows:
        if set(row) != {"id", "question"}:
            raise ValueError("HO-09 parameterized export must contain only id and question")
        split = next((key for key in ("param_dev", "param_test")
                      if row["id"].startswith(key + "_")), None)
        if split is None:
            raise ValueError(f"Unrecognized parameterized question id {row['id']!r}")
        result[split].append({"id": row["id"], "question": row["question"]})
    return result
