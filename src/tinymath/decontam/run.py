"""D8 policy with explicit auto-removal, human review, and unresolved exclusion."""

from dataclasses import dataclass

import numpy as np

from tinymath.decontam.embed import _validate, cached_embeddings
from tinymath.decontam.minhash import ShingleIndex
from tinymath.decontam.ngram import NgramIndex
from tinymath.decontam.normalize import normalize


@dataclass(frozen=True)
class Config:
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_revision: str = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
    embedding_cache: str = ".cache/decontam-embeddings"
    max_review_pairs: int = 300


class ReviewLimitExceeded(RuntimeError):
    def __init__(self, queue):
        super().__init__("D8 review queue exceeds 300 pairs; human authorization required")
        self.queue = queue


def _unique(rows, text_field):
    seen = set()
    for record in rows:
        if not isinstance(record.get("id"), str) or not record["id"].strip():
            raise ValueError("each record requires a nonempty id")
        if record["id"] in seen:
            raise ValueError("duplicate record id")
        seen.add(record["id"])
        if not isinstance(record.get(text_field), str) or not normalize(record[text_field]):
            raise ValueError(f"each record requires nonempty {text_field}")


def decontaminate(pool, heldout, cfg, *, encode_fn=None, decisions=None, audit=None):
    """Return (kept, removed, review rows); inputs are never modified.

    Human decisions map (pool id, namespaced held-out id) to keep/remove.
    Automatic matches cannot be overridden. An unresolved reviewed pair excludes
    its training record but remains in the queue for H17, not an automatic match.
    """
    pool = list(pool)
    _unique(pool, "problem")
    targets = []
    for split, rows in heldout.items():
        _unique(rows, "question")
        for record in rows:
            if set(record) != {"id", "question"}:
                raise ValueError("held-out records must contain only id and question")
            targets.append({"id": f"{split}:{record['id']}", "question": record["question"]})
    if not targets:
        raise ValueError("held-out questions cannot be empty")
    if not pool:
        if decisions:
            raise ValueError("unknown review decision pair")
        return [], [], []
    texts = [r["problem"] for r in pool] + [r["question"] for r in targets]
    # Deduplication saves embedding work and makes repeated texts identical.
    unique = list(dict.fromkeys(texts))
    if encode_fn is None:
        vectors = cached_embeddings(
            unique, cfg.embedding_model, cfg.embedding_revision, cfg.embedding_cache
        )
    else:
        vectors = _validate(encode_fn(unique), len(unique))
    positions = {text: i for i, text in enumerate(unique)}
    target_vectors = vectors[[positions[r["question"]] for r in targets]]
    target_texts = [r["question"] for r in targets]
    normalized = [normalize(t) for t in target_texts]
    masked = [normalize(t, mask_numbers=True) for t in target_texts]
    exact_index, masked_index = {}, {}
    for j, (plain, mask) in enumerate(zip(normalized, masked)):
        exact_index.setdefault(plain, set()).add(j)
        masked_index.setdefault(mask, set()).add(j)
    ngrams = NgramIndex(target_texts)
    index = ShingleIndex(target_texts)
    masked_shingles = ShingleIndex(target_texts, mask_numbers=True)
    auto_ids, queue = set(), []
    for record in pool:
        text = record["problem"]
        exact_hits = exact_index.get(normalize(text), set())
        mask_hits = masked_index.get(normalize(text, mask_numbers=True), set())
        jaccards = index.query(text)
        masked_jaccards = masked_shingles.query(text)
        overlap = ngrams.query(text)
        solution = record.get("solution", "")
        if not isinstance(solution, str):
            raise ValueError("solution must be text")
        solution_norm = normalize(solution)
        solution_hits = {
            j for j, value in enumerate(normalized) if value and value in solution_norm
        }
        cosines = np.clip(target_vectors @ vectors[positions[text]], -1, 1)
        cosine_hits = set(np.flatnonzero(cosines >= 0.90 - 1e-12).tolist())
        candidates = (
            exact_hits
            | mask_hits
            | set(jaccards)
            | set(masked_jaccards)
            | set(overlap)
            | solution_hits
            | cosine_hits
        )
        for j in sorted(candidates):
            auto = (
                j in exact_hits
                or jaccards.get(j, 0) >= 0.8
                or (j in mask_hits and cosines[j] >= 0.95 - 1e-12)
            )
            if auto:
                auto_ids.add(record["id"])
                if audit is not None:
                    methods = []
                    if j in exact_hits:
                        methods.append("exact")
                    if jaccards.get(j, 0) >= 0.8:
                        methods.append("minhash_jaccard")
                    if j in mask_hits and cosines[j] >= 0.95 - 1e-12:
                        methods.append("embedding_masked_exact")
                    for method in methods:
                        audit.append(
                            {
                                "pool_id": record["id"],
                                "heldout_id": targets[j]["id"],
                                "method": method,
                            }
                        )
                continue
            flags = {}
            if j in mask_hits:
                flags["masked_exact"] = 1.0
            if j in jaccards:
                flags["minhash_jaccard"] = jaccards[j]
            if j in masked_jaccards:
                flags["masked_minhash_jaccard"] = masked_jaccards[j]
            if j in overlap:
                flags["word_8gram"] = overlap[j]
            if j in solution_hits:
                flags["solution_copy"] = 1.0
            if j in cosine_hits:
                flags["embedding_cosine"] = float(cosines[j])
            for method, score in flags.items():
                queue.append(
                    {
                        "pool_id": record["id"],
                        "heldout_id": targets[j]["id"],
                        "method": method,
                        "score": score,
                        "pool_text": solution if method == "solution_copy" else text,
                        "heldout_text": target_texts[j],
                    }
                )
    pairs = {(q["pool_id"], q["heldout_id"]) for q in queue}
    if len(pairs) > cfg.max_review_pairs:
        raise ReviewLimitExceeded(queue)
    decisions = decisions or {}
    valid_ids = {r["id"] for r in pool}
    valid_targets = {r["id"] for r in targets}
    for pair, decision in decisions.items():
        if pair[0] not in valid_ids or pair[1] not in valid_targets:
            raise ValueError("unknown review decision pair")
        if pair not in pairs and pair[0] not in auto_ids:
            raise ValueError("unknown review decision pair")
        if decision not in {"keep", "remove"}:
            raise ValueError("review decision must be keep or remove")
    excluded = auto_ids | {p for p, h in pairs if decisions.get((p, h)) != "keep"}
    kept = [r for r in pool if r["id"] not in excluded]
    removed = [r for r in pool if r["id"] in excluded]
    return kept, removed, queue
