"""T3.8: seeded within-pool clustering on the verified branch only.

Reuse D8's automatic-match rules on problem text: normalized exact equality,
five-word-shingle Jaccard >= .8, or cosine >= .95 AND number-masked exact
equality. Lower-confidence D8 similarities are diagnostics, never cluster edges.
No held-out data, scorer, gold field or model-generated code is accessed here.
"""

import random
from collections import Counter, defaultdict, deque

import numpy as np

from tinymath.decontam.embed import _validate, cached_embeddings
from tinymath.decontam.minhash import ShingleIndex
from tinymath.decontam.ngram import NgramIndex
from tinymath.decontam.normalize import normalize
from tinymath.decontam.run import Config, _unique

METHODS = ('exact', 'minhash_jaccard', 'embedding_masked_exact')


def deduplicate(pool, cfg: Config, *, branch: str, seed: int = 0, encode_fn=None):
    """Return (kept rows, removed rows, text-free audit report), without mutation.

    Explicit ``branch='raw'`` is an unchanged pass-through with no model access.
    Verified rows must have unique nonempty IDs, valid problems and verified=True.
    Each connected component keeps a uniformly random member using a local RNG.
    Stable ID ordering makes selection independent of input order. Output rows
    preserve their input order. Removal attribution is a deterministic spanning
    tree rooted at the selected survivor: via_id identifies the actual edge,
    which need not be a direct match with the survivor in a transitive cluster.
    Method counts are disjoint; all matching methods remain in automatic_pairs.
    """
    if branch not in ('raw', 'verified'):
        raise ValueError('branch must be raw or verified')
    if type(seed) is not int:
        raise ValueError('seed must be an integer')
    rows = list(pool)
    report = {
        'branch': branch, 'applied': branch == 'verified', 'seed': seed,
        'input_rows': len(rows), 'kept_rows': len(rows), 'removed_rows': 0,
        'removed_by_method': dict.fromkeys(METHODS, 0),
        'clusters': [], 'removals': [], 'automatic_pairs': [], 'review_only_pairs': 0,
        'matching_text': 'problem',
        'policy': 'D8 automatic matches; review-only flags do not merge',
        'embedding_model': cfg.embedding_model, 'embedding_revision': cfg.embedding_revision,
        'embedding_mode': 'injected' if encode_fn is not None else 'sentence-transformers',
    }
    if branch == 'raw':
        return rows, [], report
    if any(not isinstance(r, dict) or r.get('verified') is not True for r in rows):
        raise ValueError('verified branch requires verified=True for every record')
    _unique(rows, 'problem')
    if len(rows) < 2:
        return rows, [], report
    ordered = sorted(rows, key=lambda r: r['id'])
    texts = [r['problem'] for r in ordered]
    unique = list(dict.fromkeys(texts))
    if encode_fn is None:
        vectors = cached_embeddings(
            unique, cfg.embedding_model, cfg.embedding_revision, cfg.embedding_cache,
        )
    else:
        vectors = _validate(encode_fn(unique), len(unique))
    positions = {text: i for i, text in enumerate(unique)}
    expanded = vectors[[positions[t] for t in texts]]
    plain = [normalize(t) for t in texts]
    masked = [normalize(t, mask_numbers=True) for t in texts]
    plain_index, masked_index = defaultdict(set), defaultdict(set)
    for i in range(len(ordered)):
        plain_index[plain[i]].add(i)
        masked_index[masked[i]].add(i)
    index = ShingleIndex(texts)
    masked_index_shingles = ShingleIndex(texts, mask_numbers=True)
    ngrams = NgramIndex(texts)
    edges, reviews = {}, set()
    # One cosine row at a time avoids allocating an N x N score matrix.
    for i, text in enumerate(texts):
        exact = plain_index[plain[i]]
        masked_exact = masked_index[masked[i]]
        jaccards = index.query(text)
        masked_jaccards = masked_index_shingles.query(text)
        shared = ngrams.query(text)
        cosines = np.clip(expanded @ expanded[i], -1, 1)
        cosine_hits = set(np.flatnonzero(cosines >= .90 - 1e-12).tolist())
        candidates = exact | masked_exact | set(jaccards) | set(masked_jaccards)
        candidates |= set(shared) | cosine_hits
        for j in sorted(candidates):
            if j <= i:
                continue
            methods = {}
            if j in exact:
                methods['exact'] = 1.0
            if jaccards.get(j, 0) >= .8:
                methods['minhash_jaccard'] = jaccards[j]
            if j in masked_exact and cosines[j] >= .95 - 1e-12:
                methods['embedding_masked_exact'] = float(cosines[j])
            if methods:
                edges[i, j] = methods
            else:
                reviews.add((i, j))
    adjacency = defaultdict(dict)
    for (i, j), methods in sorted(edges.items()):
        primary = next(m for m in METHODS if m in methods)
        adjacency[i][j] = adjacency[j][i] = primary
        report['automatic_pairs'].append({
            'left_id': ordered[i]['id'], 'right_id': ordered[j]['id'], 'methods': methods,
        })
    report['review_only_pairs'] = len(reviews)
    rng, visited, removed_ids = random.Random(seed), set(), set()
    for start in range(len(ordered)):
        if start in visited:
            continue
        component, pending = set(), [start]
        while pending:
            node = pending.pop()
            if node in component:
                continue
            component.add(node)
            pending.extend(j for j in adjacency[node] if j not in component)
        visited.update(component)
        if len(component) == 1:
            continue
        members = sorted(component)
        survivor = rng.choice(members)
        report['clusters'].append({
            'kept_id': ordered[survivor]['id'],
            'member_ids': [ordered[j]['id'] for j in members],
        })
        reached, pending = {survivor}, deque([survivor])
        while pending:
            parent = pending.popleft()
            for child, method in sorted(adjacency[parent].items()):
                if child in reached:
                    continue
                reached.add(child)
                pending.append(child)
                removed_ids.add(ordered[child]['id'])
                report['removals'].append({
                    'id': ordered[child]['id'], 'kept_id': ordered[survivor]['id'],
                    'via_id': ordered[parent]['id'], 'method': method,
                })
    kept = [r for r in rows if r['id'] not in removed_ids]
    removed = [r for r in rows if r['id'] in removed_ids]
    counts = Counter(r['method'] for r in report['removals'])
    report.update(kept_rows=len(kept), removed_rows=len(removed),
                  removed_by_method={m: counts[m] for m in METHODS})
    return kept, removed, report
