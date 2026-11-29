"""T3.6 pure preparation; no alternative mathematical comparator is introduced."""

import copy


def verify_pool(pool, *, score_fn):
    result = []
    for original in pool:
        row = copy.deepcopy(original)
        kind = row.get("meta", {}).get("gold_kind")
        if kind not in {"gold", "voted"}:
            raise ValueError("explicit gold/voted provenance required")
        reference = row.get("gold_answer") if kind == "gold" else row["meta"].get("expected_answer")
        if not isinstance(reference, str) or not reference.strip():
            raise ValueError("declared reference is missing")
        score = score_fn(
            row["solution"], reference, row.get("finish_reason", "stop"), benchmark="gsm8k"
        )
        correct = getattr(score, "correct", score)
        if type(correct) is not bool:
            raise ValueError("accepted scorer must return Boolean correctness")
        row["verified"] = correct
        result.append(row)
    return result
