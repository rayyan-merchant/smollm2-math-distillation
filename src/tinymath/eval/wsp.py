"""Independent V-WSP CPU tools; no core policy changes or implicit GPU launch.

Edits require training-only evidence. This module never chooses neurons or
strengths from validation predictions and never edits the original checkpoint.
"""

import argparse
import hashlib
import json
import math
import random
import statistics
import struct
from pathlib import Path

import numpy as np

REVISION = "a10cc1512eabd3dde888204e902eca88bddb4951"
WEIGHTS_SHA = "e6bffe7435d7ddc10fd3b9a9efd429dafbacb1cb17015fb5562664e7532bf86e"
CALIBRATION_CONDITIONS = ("WSP-C0", "WSP-C1", "WSP-C2")


def resolve_calibration_condition(edit_spec: dict | None, requested: str | None = None) -> str:
    """Bind a calibration arm label to its actual edit attempt, not edit presence."""
    if edit_spec is None:
        if requested not in (None, "WSP-C0"):
            raise ValueError("an edit condition requires a bound edit specification")
        return "WSP-C0"
    attempt = edit_spec.get("attempt")
    if type(attempt) is not int:
        raise ValueError("edit specification must identify attempt 1 or 2")
    inferred = {1: "WSP-C1", 2: "WSP-C2"}.get(attempt)
    if inferred is None:
        raise ValueError("edit specification must identify attempt 1 or 2")
    if requested is not None and requested != inferred:
        raise ValueError("requested calibration condition conflicts with edit attempt")
    return inferred


def token_length_summary(lengths: list[int]) -> dict:
    """Summarize integer output lengths using conventional median and nearest-rank P95."""
    if (not lengths or any(type(value) is not int or value < 0 for value in lengths)):
        raise ValueError("nonempty nonnegative integer output lengths required")
    ordered = sorted(lengths)
    return {
        "mean": statistics.mean(ordered),
        "median": statistics.median(ordered),
        "p95_nearest_rank": ordered[math.ceil(0.95 * len(ordered)) - 1],
        "max": ordered[-1],
    }


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def inspect_snapshot(snapshot: Path) -> dict:
    """Inspect real safetensors metadata without inference or mutation."""
    snapshot = Path(snapshot)
    weights = snapshot / "model.safetensors"
    if sha(weights) != WEIGHTS_SHA:
        raise ValueError("pinned original checkpoint hash differs")
    with weights.open("rb") as stream:
        size = struct.unpack("<Q", stream.read(8))[0]
        tensors = json.loads(stream.read(size))
    tensors.pop("__metadata__", None)
    config = json.loads((snapshot / "config.json").read_text())
    count = sum(math.prod(v["shape"]) for v in tensors.values())
    return {"revision": REVISION, "weights_sha256": WEIGHTS_SHA, "config": config,
            "stored_unique_parameters": count, "maximum_changed_elements": count // 1000,
            "tensors": {k: {"shape": v["shape"], "dtype": v["dtype"]}
                        for k, v in tensors.items()},
            "tie_evidence": {"configured": config["tie_word_embeddings"],
                             "separate_lm_head_stored": "lm_head.weight" in tensors},
            "model_runtime_tying_verified": False, "weights_modified": False}


def calibration_ids(train_ids: list[str], exemplars: list[str], exclusions: dict) -> list[str]:
    """Seed0 training-only sample; never infer an incomplete exclusion ledger."""
    if (exclusions.get("complete") is not True
            or not exclusions.get("source_reference")
            or not isinstance(exclusions.get("excluded_ids"), list)):
        raise PermissionError("complete source-bound training exclusion IDs required")
    if len(set(train_ids)) != len(train_ids) or len(set(exemplars)) != 5:
        raise ValueError("unique train support and five locked exemplars required")
    excluded = set(exclusions["excluded_ids"]) | set(exemplars)
    if not excluded <= set(train_ids):
        raise ValueError("exclusions/exemplars outside training support")
    return random.Random(0).sample(sorted(set(train_ids) - excluded), 50)


def repeated(tokens: list[int]) -> bool:
    """Frozen metric: any exact8-token ngram occurs >=3 times non-overlapping."""
    starts = {}
    for i in range(len(tokens) - 7):
        key = tuple(tokens[i:i + 8])
        positions = starts.setdefault(key, [])
        if not positions or i >= positions[-1] + 8:
            positions.append(i)
        if len(positions) >= 3:
            return True
    return False


def column_edit(weight: np.ndarray, columns: list[int], strength: float,
                *, total_parameters: int, direction: np.ndarray | None = None) -> tuple:
    """Edit down_proj[hidden, intermediate] selected columns, in target precision.

    Attenuation: W'[:,J]=(1-alpha)W[:,J]. Directional version subtracts
    alpha*v*(v.T@W[:,J]); no dense projector or gradient is constructed.
    Only use after the agent records a training-evidence-based hypothesis.
    """
    if (weight.ndim != 2 or weight.dtype not in (np.dtype("float16"), np.dtype("float32"))
            or not np.isfinite(weight).all() or type(total_parameters) is not int
            or total_parameters <= 0 or not columns or len(set(columns)) != len(columns)
            or any(type(i) is not int or not 0 <= i < weight.shape[1] for i in columns)
            or not math.isfinite(strength) or not 0 < strength <= .25):
        raise ValueError("finite target matrix, unique column indices and bounded edit required")
    original = weight.copy()
    edited = weight.copy()
    selected = original[:, columns].astype(np.float64)
    if direction is None:
        selected *= 1 - strength
    else:
        v = np.asarray(direction, dtype=np.float64)
        if v.shape != (weight.shape[0],) or not np.isfinite(v).all():
            raise ValueError("direction must match output hidden dimension")
        norm = np.linalg.norm(v)
        if norm == 0:
            raise ValueError("nonzero direction required")
        v = v / norm
        selected -= strength * np.outer(v, v @ selected)
    edited[:, columns] = selected.astype(weight.dtype)
    if not np.isfinite(edited).all():
        raise ValueError("edit introduced non-finite values")
    indices = np.flatnonzero(original.reshape(-1) != edited.reshape(-1))
    if not len(indices) or len(indices) > total_parameters // 1000:
        raise ValueError("actual changed elements must be nonzero and <=0.1%")
    delta = edited.astype(np.float64) - original.astype(np.float64)
    original_norm = float(np.linalg.norm(original.astype(np.float64)))
    metrics = {"changed_elements": len(indices),
               "changed_fraction": len(indices) / total_parameters,
               "absolute_frobenius": float(np.linalg.norm(delta)),
               "relative_frobenius": float(np.linalg.norm(delta)) / original_norm,
               "base_tensor_sha256": hashlib.sha256(original.tobytes()).hexdigest(),
               "edited_tensor_sha256": hashlib.sha256(edited.tobytes()).hexdigest()}
    return edited, {"indices": indices, "before": original.reshape(-1)[indices],
                    "after": edited.reshape(-1)[indices]}, metrics


def reconstruct(weight: np.ndarray, patch: dict, *, reverse: bool = False) -> np.ndarray:
    out = weight.copy()
    indices = patch["indices"]
    before, after = ((patch["after"], patch["before"]) if reverse
                     else (patch["before"], patch["after"]))
    if (len(set(indices.tolist())) != len(indices)
            or any(i < 0 or i >= out.size for i in indices)
            or before.dtype != out.dtype or after.dtype != out.dtype
            or not np.array_equal(out.reshape(-1)[indices], before)):
        raise ValueError("patch source values/dtype/indices differ")
    out.reshape(-1)[indices] = after
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inspect-snapshot", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise ValueError("never replace scientific evidence")
    report = inspect_snapshot(args.inspect_snapshot)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n")
    print(args.out)


if __name__ == "__main__":
    main()
