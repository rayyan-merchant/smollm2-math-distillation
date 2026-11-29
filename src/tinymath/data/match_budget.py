"""T3.10 deterministic within-length-stratum swaps; never silently relax D14."""

import random
from collections import Counter, defaultdict

from tinymath.data.balance import allocation, length_bounds


def match(verified, raw_pool, n, tol=0.02, hard_max=0.05, seed=0):
    if (
        type(n) is not int
        or n < 1
        or type(seed) is not int
        or not 0 <= tol <= 0.02
        or not tol <= hard_max <= 0.05
    ):
        raise ValueError("D14 target/hard bounds and positive size required")
    verified, raw = sorted(verified, key=lambda r: r["id"]), sorted(raw_pool, key=lambda r: r["id"])
    if not verified or not raw or len({r["id"] for r in raw}) != len(raw):
        raise ValueError("nonempty, unique pool rows required")
    if len({r["id"] for r in verified}) != len(verified) or any(
        r.get("verified") is not True for r in verified
    ):
        raise ValueError("unique verified rows required")
    if any(
        type(r.get("n_completion_tokens")) is not int or r["n_completion_tokens"] <= 0
        for r in verified + raw
    ):
        raise ValueError("positive measured completion counts required")
    size = min(n, len(verified), len(raw))
    rng = random.Random(seed)
    selected_verified = rng.sample(verified, size)
    target = sum(r["n_completion_tokens"] for r in selected_verified)
    if target <= 0:
        raise ValueError("positive measured verified token budget required")
    bounds = length_bounds(raw)

    def stratum(row):
        count = row["n_completion_tokens"]
        return 0 if count <= bounds[0] else 1 if count <= bounds[1] else 2

    groups = defaultdict(list)
    for row in raw:
        groups[stratum(row)].append(row)
    weights = Counter(stratum(row) for row in selected_verified)
    desired = allocation(weights, size)
    chosen = []
    for key in sorted(groups):
        chosen.extend(rng.sample(groups[key], min(desired.get(key, 0), len(groups[key]))))
    if len(chosen) != size:
        raise ValueError("raw supply cannot preserve required length strata; human review required")
    for _ in range(len(raw) * max(1, size)):
        total = sum(r["n_completion_tokens"] for r in chosen)
        if abs(total - target) / target <= tol:
            break
        selected_ids = {r["id"] for r in chosen}
        candidates = [r for r in raw if r["id"] not in selected_ids]
        best = None
        for index, old in enumerate(chosen):
            for new in candidates:
                if stratum(old) != stratum(new):
                    continue
                difference = abs(
                    total - old["n_completion_tokens"] + new["n_completion_tokens"] - target
                )
                if difference < abs(total - target):
                    choice = (difference, index, new["id"], new)
                    if best is None or choice[:3] < best[:3]:
                        best = choice
        if best is None:
            break
        chosen[best[1]] = best[3]
    total = sum(r["n_completion_tokens"] for r in chosen)
    achieved = abs(total - target) / target
    if achieved > hard_max:
        raise ValueError("D14 hard maximum cannot be met; recorded human revision required")
    report = {
        "n": size,
        "verified_tokens": target,
        "raw_tokens": total,
        "achieved_relative_difference": achieved,
        "target": tol,
        "hard_max": hard_max,
        "fallback_above_target": achieved > tol,
        "verified_unique_problems": len({r["problem_id"] for r in selected_verified}),
        "raw_unique_problems": len({r["problem_id"] for r in chosen}),
        "overlap_problem_ids": sorted(
            {r["problem_id"] for r in selected_verified} & {r["problem_id"] for r in chosen}
        ),
        "raw_length_strata": dict(Counter(stratum(r) for r in chosen)),
    }
    return selected_verified, chosen, report
