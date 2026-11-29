"""T3.14 mock pipeline composition; no accepted-pool exporter or raw data loader."""

import copy
import random
from collections import Counter, defaultdict

from tinymath.data.balance import balance_to
from tinymath.data.consistency import consistency_flags
from tinymath.data.dedup import deduplicate
from tinymath.data.hygiene import hygiene
from tinymath.data.match_budget import match
from tinymath.data.verify import verify_pool
from tinymath.decontam.run import Config
from tinymath.teacher.preparation import SCOPE, require_production_ready


def cap_candidates(rows, cap=2, seed=0):
    if type(cap) is not int or not 1 <= cap <= 2 or type(seed) is not int:
        raise ValueError("D10 candidate cap 1-2 and integer seed required")
    groups = defaultdict(list)
    ids = set()
    for row in rows:
        if not row.get("id") or row["id"] in ids or not row.get("problem_id"):
            raise ValueError("unique row IDs and problem IDs required")
        ids.add(row["id"])
        groups[row["problem_id"]].append(row)
    rng, selected = random.Random(seed), []
    for problem in sorted(groups):
        group = sorted(groups[problem], key=lambda r: r["id"])
        selected.extend(rng.sample(group, min(len(group), cap)))
    return selected


def build_fixture_pools(
    records,
    *,
    cap_tokens,
    extract_fn,
    score_fn,
    decontam_fn,
    extract_equations_fn,
    check_equation_fn,
    encode_fn,
    n,
    seed=0,
):
    """Exercise the real composition order with synthetic/mock dependencies only.

    HO-07 extraction/scoring and HO-10 calculator are injected interfaces, not
    substitutes for accepted production handoffs. Existing dedup is reused.
    """
    rows = copy.deepcopy(list(records))
    if any(
        r.get("meta", {}).get("scope") != SCOPE or not str(r.get("id", "")).startswith("synthetic_")
        for r in rows
    ):
        raise ValueError("explicit synthetic fixture pool required")
    counts = Counter(ingest=len(rows))
    reasons, clean = Counter(), []
    for row in rows:
        keep, reason = hygiene(row, cap_tokens, extract_fn=extract_fn)
        reasons[reason] += 1
        if keep:
            clean.append(row)
    counts["hygiene"] = len(clean)
    clean_ids = {r["id"] for r in clean}
    decontaminated = decontam_fn(copy.deepcopy(clean))
    if (
        len({r["id"] for r in decontaminated}) != len(decontaminated)
        or not {r["id"] for r in decontaminated} <= clean_ids
    ):
        raise ValueError("decontamination mock may only return a unique input subset")
    counts["decontamination"] = len(decontaminated)
    raw = cap_candidates(decontaminated, seed=seed)
    verified = [r for r in verify_pool(decontaminated, score_fn=score_fn) if r["verified"]]
    counts["verification"] = len(verified)
    screened = []
    diagnostic_counts = Counter()
    for row in verified:
        flags = consistency_flags(
            row,
            extract_equations_fn=extract_equations_fn,
            check_equation_fn=check_equation_fn,
            extract_fn=extract_fn,
        )
        diagnostic_counts.update(flags)
        # Bad equations and loops fail the fixture screen. Missing literal answer
        # remains diagnostic: equivalent numeric spellings are not repaired.
        if not set(flags) & {"wrong_equation", "loop"}:
            screened.append(row)
    counts["consistency"] = len(screened)
    deduped, removed, dedup_report = deduplicate(
        screened, Config(), branch="verified", seed=seed, encode_fn=encode_fn
    )
    counts["deduplication"] = len(deduped)
    verified = cap_candidates(deduped, seed=seed)
    size = min(n, len(raw), len(verified))
    balanced, balance_report = balance_to(raw, verified, size, seed=seed)
    verified, raw, budget = match(balanced, raw, size, seed=seed)
    return {
        "scope": SCOPE,
        "raw": raw,
        "verified": verified,
        "waterfall": dict(counts),
        "hygiene_reasons": dict(reasons),
        "consistency_diagnostics": dict(diagnostic_counts),
        "dedup": dedup_report,
        "balance": balance_report,
        "budget": budget,
        "accepted_training_pool": False,
        "human_review_complete": False,
        "dedup_removed": len(removed),
    }


def production_pool_entry(root, source, *, export=False, runner=None):
    parents = {"human": "T3.11", "omi2": "T3.12", "teacher_api": "T3.13"}
    if source not in parents:
        raise ValueError("known production pool source required")
    require_production_ready(root, parent=parents[source], full=export, runner=runner)
