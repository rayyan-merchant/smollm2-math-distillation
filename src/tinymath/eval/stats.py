"""Deterministic, paired statistics for per-item math evaluation results."""

import math
from collections.abc import Hashable, Mapping, Sequence
from numbers import Integral, Real

import numpy as np


def _positive_integer(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, Integral) or value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return int(value)


def _scores(values: Sequence[float], name: str) -> np.ndarray:
    array = np.asarray(values)
    if array.ndim != 1 or array.size == 0 or array.dtype.kind not in "bifu":
        raise ValueError(f"{name} must be a nonempty one-dimensional numeric score array")
    array = array.astype(np.float64)
    if not np.all(np.isfinite(array)) or np.any((array < 0) | (array > 1)):
        raise ValueError(f"{name} scores must be finite and in [0, 1]")
    return array


def _paired(a: Sequence[float], b: Sequence[float]) -> tuple[np.ndarray, np.ndarray]:
    left, right = _scores(a, "a"), _scores(b, "b")
    if left.shape != right.shape:
        raise ValueError("paired score arrays must have identical lengths and item order")
    return left, right


def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for an integer success count, in probability units."""
    n = _positive_integer(n, "n")
    if isinstance(k, bool) or not isinstance(k, Integral) or not 0 <= k <= n:
        raise ValueError("k must be an integer in [0, n]")
    if isinstance(z, bool) or not isinstance(z, Real) or not math.isfinite(z) or z <= 0:
        raise ValueError("z must be finite and positive")
    proportion = k / n
    z_squared = z * z
    denominator = 1 + z_squared / n
    center = (proportion + z_squared / (2 * n)) / denominator
    radius = z * math.sqrt(proportion * (1 - proportion) / n + z_squared / (4 * n * n))
    radius /= denominator
    return max(0.0, center - radius), min(1.0, center + radius)


def _cluster_totals(
    differences: np.ndarray, clusters: Sequence[Hashable],
) -> tuple[np.ndarray, np.ndarray]:
    labels = list(clusters)
    if len(labels) != differences.size:
        raise ValueError("clusters must have one id per paired item")
    indices = {}
    totals: list[float] = []
    counts: list[int] = []
    for label, difference in zip(labels, differences):
        if label is None or (isinstance(label, Real) and not math.isfinite(label)):
            raise ValueError("cluster ids must not be missing or nonfinite")
        try:
            hash(label)
        except TypeError as error:
            raise ValueError("cluster ids must be hashable") from error
        if label not in indices:
            indices[label] = len(totals)
            totals.append(0.0)
            counts.append(0)
        index = indices[label]
        totals[index] += difference
        counts[index] += 1
    return np.asarray(totals), np.asarray(counts)


def paired_bootstrap(
    a: Sequence[float], b: Sequence[float], n_boot: int = 10000, seed: int = 0,
    clusters: Sequence[Hashable] | None = None,
) -> tuple[float, tuple[float, float]]:
    """Return mean(a - b) and its percentile 95% paired bootstrap interval.

    Callers must align item ids before supplying arrays. With cluster ids, sample
    as many clusters as originally observed, with replacement, retaining every
    member of each selected cluster. Each draw is the mean over its sampled
    items, so unequal cluster sizes retain their item weights. The point estimate
    is always the original per-item mean difference, not a mean of cluster means.
    """
    left, right = _paired(a, b)
    n_boot = _positive_integer(n_boot, "n_boot")
    if isinstance(seed, bool) or not isinstance(seed, Integral) or not 0 <= seed < 2**32:
        raise ValueError("seed must be an integer in [0, 2**32)")
    differences = left - right
    if clusters is None:
        totals, counts = differences, np.ones(differences.size, dtype=np.int64)
    else:
        totals, counts = _cluster_totals(differences, clusters)
    rng = np.random.default_rng(int(seed))
    samples = np.empty(n_boot, dtype=np.float64)
    # Bound the temporary index matrix, rather than allocating n_boot * n_items.
    batch_size = max(1, min(256, 1_000_000 // totals.size))
    for start in range(0, n_boot, batch_size):
        stop = min(start + batch_size, n_boot)
        draws = rng.integers(0, totals.size, size=(stop - start, totals.size))
        samples[start:stop] = totals[draws].sum(axis=1) / counts[draws].sum(axis=1)
    low, high = np.quantile(samples, [0.025, 0.975])
    return float(differences.mean()), (float(low), float(high))


def mcnemar_exact(a: Sequence[float], b: Sequence[float]) -> float:
    """Two-sided exact binomial McNemar p-value over paired binary outcomes.

    No continuity correction or mid-p adjustment is applied. Seed-averaged
    fractional scores are not binary observations and are rejected.
    """
    left, right = _paired(a, b)
    if np.any((left != 0) & (left != 1)) or np.any((right != 0) & (right != 1)):
        raise ValueError("McNemar requires binary per-item correctness, not fractional scores")
    wins = int(np.count_nonzero((left == 1) & (right == 0)))
    losses = int(np.count_nonzero((left == 0) & (right == 1)))
    discordant = wins + losses
    if discordant == 0:
        return 1.0
    # Sum the exact binomial coefficients as integers, avoiding floating-point
    # underflow of the initial 2**(-n) term on large discordant sets.
    term = total = 1
    for index in range(1, min(wins, losses) + 1):
        term = term * (discordant - index + 1) // index
        total += term
    return min(1.0, (2 * total) / (1 << discordant))


def seed_average(
    scores_by_seed: Mapping[Hashable, Sequence[float]] | Sequence[Sequence[float]],
) -> np.ndarray:
    """Average aligned per-item correctness over seeds, without flattening items.

    Rows represent seeds, columns represent the same ordered item ids. Comparing
    configurations requires the caller to supply the identical seed set and item
    order; bare score arrays cannot establish that provenance themselves.
    """
    rows = list(scores_by_seed.values()) if isinstance(scores_by_seed, Mapping) else list(
        scores_by_seed,
    )
    if not rows:
        raise ValueError("at least one seed is required")
    arrays = [_scores(row, "seed") for row in rows]
    if any(array.shape != arrays[0].shape for array in arrays[1:]):
        raise ValueError("every seed must contain the same ordered items")
    return np.stack(arrays, axis=0).mean(axis=0)
