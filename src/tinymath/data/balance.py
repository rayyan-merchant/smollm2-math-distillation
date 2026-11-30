"""T3.9 seeded source/step/length balancing on a pre-verification reference."""

import math
import random
import re
from collections import Counter, defaultdict


def length_bounds(reference):
    values = sorted(row["n_completion_tokens"] for row in reference)
    if not values or any(type(n) is not int or n < 0 for n in values):
        raise ValueError("nonempty measured token reference required")
    return values[math.ceil(len(values) / 3) - 1], values[math.ceil(2 * len(values) / 3) - 1]


def bucket(row, bounds, *, step_counter=None):
    kind = row.get("meta", {}).get("gold_kind")
    if kind not in {"gold", "voted"}:
        raise ValueError("source gold/voted provenance required")
    steps = (
        step_counter(row["solution"])
        if step_counter
        else sum(
            bool(re.search(r"\d", line) and "=" in line) for line in row["solution"].splitlines()
        )
    )
    if type(steps) is not int or steps < 0:
        raise ValueError("nonnegative step count required")
    n = row["n_completion_tokens"]
    if type(n) is not int or n < 0:
        raise ValueError("measured completion count required")
    return (
        "original" if kind == "gold" else "augmented",
        "1-2" if steps <= 2 else "3-4" if steps <= 4 else "5+",
        0 if n <= bounds[0] else 1 if n <= bounds[1] else 2,
    )


def allocation(counts, n):
    total = sum(counts.values())
    if type(n) is not int or n < 1 or total < n:
        raise ValueError("requested size exceeds available reference")
    result = {key: n * value // total for key, value in counts.items()}
    remaining = n - sum(result.values())
    order = sorted(counts, key=lambda key: (-(n * counts[key] % total), key))
    for key in order[:remaining]:
        result[key] += 1
    return result


def balance_to(reference_pool, candidate_pool, n, seed=0, *, step_counter=None):
    if type(seed) is not int:
        raise ValueError("integer seed required")
    reference, candidates = list(reference_pool), list(candidate_pool)
    bounds = length_bounds(reference)
    counts = Counter(bucket(row, bounds, step_counter=step_counter) for row in reference)
    target = allocation(counts, n)
    available = defaultdict(list)
    for row in candidates:
        if row.get("verified") is not True:
            raise ValueError("balancing candidates must be verified")
        available[bucket(row, bounds, step_counter=step_counter)].append(row)
    rng, selected = random.Random(seed), []
    for key in sorted(target):
        if len(available[key]) < target[key]:
            raise ValueError(f"insufficient verified supply in declared bucket {key}")
        selected.extend(rng.sample(sorted(available[key], key=lambda row: row["id"]), target[key]))
    report = {
        "length_bounds_from_preverification": list(bounds),
        "reference_buckets": {str(k): v for k, v in sorted(counts.items())},
        "selected_buckets": {str(k): v for k, v in sorted(target.items())},
        "n": len(selected),
    }
    return selected, report
