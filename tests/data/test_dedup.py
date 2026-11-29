"""T3.8 acceptance uses synthetic text and injected embeddings only."""

from copy import deepcopy

import numpy as np
import pytest

from tinymath.data.dedup import deduplicate
from tinymath.decontam.run import Config


def row(key, text):
    return {'id': key, 'problem': text, 'solution': 'synthetic completion', 'verified': True}


def orthogonal(texts):
    return np.eye(len(texts))


def run(rows, tmp_path, **kwargs):
    return deduplicate(
        rows, Config(embedding_cache=str(tmp_path)), branch='verified',
        encode_fn=kwargs.pop('encode_fn', orthogonal), **kwargs,
    )


def test_exact_cluster_collapses_without_mutating_input(tmp_path):
    rows = [row('b', 'A RED car, 12!'), row('a', 'a red car 12'), row('c', 'Blue bird 8')]
    original = deepcopy(rows)
    kept, removed, report = run(rows, tmp_path)
    assert len(kept) == 2 and len(removed) == 1
    assert {r['id'] for r in kept + removed} == {'a', 'b', 'c'}
    assert rows == original
    assert report['removed_by_method'] == {
        'exact': 1, 'minhash_jaccard': 0, 'embedding_masked_exact': 0,
    }


def test_real_shingle_jaccard_collapses_near_duplicates(tmp_path):
    text = ' '.join(f'word{i}' for i in range(40))
    kept, removed, report = run([row('a', text), row('b', text + ' extra')], tmp_path)
    assert len(kept) == len(removed) == 1
    assert report['removed_by_method']['minhash_jaccard'] == 1


@pytest.mark.parametrize('cosine,number_variant,removed_count', [
    (0.949, True, 0), (0.95, True, 1), (0.99, False, 0),
])
def test_embeddings_keep_d8_masked_exact_guard(tmp_path, cosine, number_variant, removed_count):
    second = 'How many in 13 boxes?' if number_variant else 'Blue birds fly slowly'
    rows = [row('a', 'How many in 12 boxes?'), row('b', second)]

    def encode(texts):
        assert len(texts) == 2
        return np.array([[1, 0], [cosine, np.sqrt(1 - cosine ** 2)]])

    kept, removed, report = run(rows, tmp_path, encode_fn=encode)
    assert len(removed) == removed_count
    assert len(kept) == 2 - removed_count
    if removed_count:
        assert report['removed_by_method']['embedding_masked_exact'] == 1
    else:
        assert report['review_only_pairs'] == 1


def test_transitive_cluster_has_one_seeded_member_and_traceable_removals(tmp_path):
    # A--B and B--C meet .95; A--C does not. All are number variants.
    rows = [row(k, f'How many in {n} boxes?') for k, n in [('a', 12), ('b', 13), ('c', 14)]]

    def encode(texts):
        return np.array([[np.cos(x), np.sin(x)] for x in [0, .25, .5]])

    kept, removed, report = run(rows, tmp_path, encode_fn=encode, seed=7)
    assert len(kept) == 1 and len(removed) == 2
    assert sum(report['removed_by_method'].values()) == 2
    assert len(report['clusters']) == 1
    reachable = {kept[0]['id']}
    for decision in report['removals']:
        assert decision['via_id'] in reachable
        reachable.add(decision['id'])
    assert reachable == {'a', 'b', 'c'}


def test_seed_is_reproducible_independent_of_input_order_and_not_first_only(tmp_path):
    rows = [row(str(i), 'Same question 12') for i in range(6)]
    selected = set()
    for seed in range(10):
        kept, _, report = run(rows, tmp_path, seed=seed)
        reversed_kept, _, _ = run(list(reversed(rows)), tmp_path, seed=seed)
        again, _, repeated = run(rows, tmp_path, seed=seed)
        assert kept == again and report == repeated
        assert kept[0]['id'] == reversed_kept[0]['id']
        selected.add(kept[0]['id'])
    assert len(selected) > 1


def test_raw_branch_is_unchanged_and_does_not_encode(tmp_path):
    rows = [dict(row('a', 'Same'), verified=False), dict(row('b', 'Same'), verified=False)]

    def forbidden(*args):
        pytest.fail('raw branch must never encode or filter')

    kept, removed, report = deduplicate(
        rows, Config(), branch='raw', encode_fn=forbidden,
    )
    assert kept == rows and removed == []
    assert report['applied'] is False and report['removed_rows'] == 0
    assert not tmp_path.exists() or not list(tmp_path.iterdir())


@pytest.mark.parametrize('rows', [
    [row('a', 'one'), row('a', 'two')],
    [dict(row('a', 'one'), verified=False)],
    [dict(row('a', 'one'), verified='true')],
    [row('', 'one')], [row('a', '?!')], [row('a', None)],
])
def test_invalid_verified_rows_fail_before_embedding(rows, tmp_path):
    def forbidden(*args):
        pytest.fail('invalid input must fail before model access')

    with pytest.raises(ValueError):
        run(rows, tmp_path, encode_fn=forbidden)


@pytest.mark.parametrize('branch', ['RAW', '', 'test', None])
def test_unknown_branch_is_rejected(branch):
    with pytest.raises(ValueError):
        deduplicate([], Config(), branch=branch)


def test_empty_and_singleton_do_not_load_embeddings(tmp_path):
    def forbidden(*args):
        pytest.fail('no comparisons require no model')

    for rows in [[], [row('a', 'One question')]]:
        kept, removed, report = run(rows, tmp_path, encode_fn=forbidden)
        assert kept == rows and not removed and report['removed_rows'] == 0


def test_report_contains_no_problem_solution_or_gold_text(tmp_path):
    rows = [row(k, 'Same private synthetic question') for k in ('a', 'b')]
    _, _, report = run(rows, tmp_path)
    assert 'private synthetic question' not in str(report)
    assert 'synthetic completion' not in str(report)


@pytest.mark.parametrize('extra,removed_count', [(9, 1), (10, 0)])
def test_exact_jaccard_auto_boundary_not_review_boundary(tmp_path, extra, removed_count):
    text = ' '.join(f'word{i}' for i in range(40))  # 36 five-word shingles.
    extension = ' '.join(f'extra{i}' for i in range(extra))
    kept, removed, report = run([row('a', text), row('b', text + ' ' + extension)], tmp_path)
    assert len(removed) == removed_count
    assert len(kept) == 2 - removed_count
    if removed_count:
        assert report['automatic_pairs'][0]['methods']['minhash_jaccard'] == .8
    else:
        assert report['review_only_pairs'] == 1


def test_production_path_passes_the_frozen_embedding_identity(monkeypatch, tmp_path):
    calls = []

    def cached(texts, model, revision, cache):
        calls.append((texts, model, revision, cache))
        return np.eye(len(texts))

    monkeypatch.setattr('tinymath.data.dedup.cached_embeddings', cached)
    cfg = Config(embedding_cache=str(tmp_path))
    rows = [row('a', 'Synthetic dog'), row('b', 'Synthetic airplane')]
    kept, removed, report = deduplicate(rows, cfg, branch='verified')
    assert kept == rows and not removed
    assert calls == [([r['problem'] for r in rows], cfg.embedding_model,
                      cfg.embedding_revision, str(tmp_path))]
    assert report['embedding_mode'] == 'sentence-transformers'


@pytest.mark.parametrize('seed', [True, '0', None, 1.5])
def test_non_integer_seed_rejected(seed):
    with pytest.raises(ValueError, match='seed'):
        deduplicate([], Config(), branch='verified', seed=seed)


@pytest.mark.parametrize('values', [
    [[0, 0], [0, 1]], [[float('nan'), 0], [0, 1]], [[1, 0]],
])
def test_invalid_embeddings_fail_without_producing_a_pool(tmp_path, values):
    rows = [row('a', 'A synthetic car'), row('b', 'A synthetic bird')]
    with pytest.raises(ValueError):
        run(rows, tmp_path, encode_fn=lambda texts: values)
