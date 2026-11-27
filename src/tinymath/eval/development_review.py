"""Gold-blind fixed-consensus development comparison; never acceptance evidence."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

from tinymath.eval.experimental_extraction import experimental_extract as v2
from tinymath.eval.experimental_extraction_v3 import experimental_extract as v3
from tinymath.eval.extraction_review import checked_labels
from tinymath.eval.stats import wilson_ci


def compare(packet, reviewer_a, reviewer_b, adjudication):
    key = {r["review_id"]: r for r in json.loads((packet / "coordinator-key.json").read_text())}
    a, b, adj = (checked_labels(p, key) for p in (reviewer_a, reviewer_b, adjudication))
    raw = {
        r["review_id"]: r["raw_output"]
        for r in csv.DictReader(reviewer_a.open(encoding="utf-8-sig", newline=""))
    }
    if set(a) != set(key) or set(b) != set(key):
        raise ValueError("incomplete development labels")
    fields = ("explicit", "unambiguous", "conflicting", "qualified", "expected_action", "_number")
    consensus = {}
    for rid in key:
        agree = all(a[rid][f] == b[rid][f] for f in fields)
        needs_adjudication = not agree or a[rid]["_uncertain"] or b[rid]["_uncertain"]
        if needs_adjudication != (rid in adj):
            raise ValueError("adjudication coverage mismatch")
        consensus[rid] = adj.get(rid, a[rid])["_number"]
        if hashlib.sha256(raw[rid].encode()).hexdigest() != key[rid]["output_sha256"]:
            raise ValueError("development text changed")
    results, private, arrays = {}, [], {}
    for name, extract in (("explicit-numeric-v2", v2), ("explicit-numeric-v3", v3)):
        counts = dict(tp=0, fp=0, fn=0, tn=0)
        vectors = []
        for rid, expected in consensus.items():
            r = extract(raw[rid])
            tp = r.value is not None and r.value == expected
            fp = r.value is not None and not tp
            fn = expected is not None and not tp
            tn = expected is None and r.value is None
            for k, value in zip(counts, (tp, fp, fn, tn)):
                counts[k] += int(value)
            vectors.append([tp, fp, fn])
            private.append(
                dict(
                    policy=name,
                    review_id=rid,
                    expected=None if expected is None else str(expected),
                    extracted=r.answer,
                    status=r.status,
                    errors=[d.error for d in r.declarations],
                    tp=tp,
                    fp=fp,
                    fn=fn,
                    tn=tn,
                )
            )
        tp, fp, fn, tn = counts.values()
        rng = np.random.default_rng(0)
        samples = np.asarray(vectors, dtype=int)[
            rng.integers(0, len(vectors), (10000, len(vectors)))
        ].sum(axis=1)
        denom = 2 * samples[:, 0] + samples[:, 1] + samples[:, 2]
        f1 = np.divide(2 * samples[:, 0], denom, out=np.zeros(10000), where=denom != 0)
        results[name] = dict(
            **counts,
            precision=tp / (tp + fp),
            recall=tp / (tp + fn),
            f1=2 * tp / (2 * tp + fp + fn),
            precision_wilson95=wilson_ci(tp, tp + fp),
            recall_wilson95=wilson_ci(tp, tp + fn),
            f1_bootstrap95=np.quantile(f1, [0.025, 0.975]).tolist(),
            unsafe_acceptances=fp,
            remaining_false_negatives=fn,
        )
        arrays[name] = {r["review_id"]: r for r in private if r["policy"] == name}
    changes = []
    for rid in key:
        before, after = (arrays[p][rid] for p in arrays)
        if (before["extracted"], before["status"]) != (after["extracted"], after["status"]):
            changes.append(dict(review_id=rid, before=before, after=after))
    summary = dict(
        scope="EXPOSED_DEVELOPMENT_ONLY",
        n=len(key),
        human_eligible=sum(x is not None for x in consensus.values()),
        human_ineligible=sum(x is None for x in consensus.values()),
        results=results,
        changed_accept_reject=sum(
            (c["before"]["extracted"] is None) != (c["after"]["extracted"] is None) for c in changes
        ),
        changed_results_including_rejection_status=len(changes),
        independent_confirmation=False,
        production_adoption=False,
        ci_caveat=(
            "Descriptive text-level intervals on exposed, correlated development outputs; "
            "not independent confirmation or population guarantees."
        ),
    )
    return summary, dict(rows=private, changes=changes)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("packet", "reviewer-a", "reviewer-b", "adjudication", "out", "private-out"):
        p.add_argument("--" + name, type=Path, required=True)
    args = p.parse_args()
    summary, private = compare(args.packet, args.reviewer_a, args.reviewer_b, args.adjudication)
    args.out.write_text(json.dumps(summary, indent=2) + "\n")
    args.private_out.write_text(json.dumps(private, indent=2) + "\n")


if __name__ == "__main__":
    main()
