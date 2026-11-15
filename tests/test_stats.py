"""Numerical references and edge cases for paired evaluation statistics."""

import numpy as np
import pytest

from tinymath.eval.stats import mcnemar_exact, paired_bootstrap, seed_average, wilson_ci


@pytest.mark.parametrize("k,n,expected", [
    (5, 10, (0.2365895936154873, 0.7634104063845127)),
    (0, 10, (0, 0.2775401687666166)),
    (10, 10, (0.7224598312333834, 1)),
])
def test_wilson_matches_known_score_interval(k, n, expected):
    assert wilson_ci(k, n) == pytest.approx(expected, abs=1e-14)


def test_wilson_custom_confidence_and_complement_symmetry():
    low, high = wilson_ci(3, 20)
    reverse_low, reverse_high = wilson_ci(17, 20)
    assert (low, high) == pytest.approx((1 - reverse_high, 1 - reverse_low))
    wider = wilson_ci(3, 20, z=2.576)
    assert wider[0] < low < high < wider[1]


@pytest.mark.parametrize("k,n,z", [
    (0, 0, 1.96), (0, -1, 1.96), (1, 1.5, 1.96), (True, 3, 1.96),
    (-1, 3, 1.96), (4, 3, 1.96), (1.5, 3, 1.96), (1, True, 1.96),
    (1, 3, 0), (1, 3, -1), (1, 3, float("nan")), (1, 3, float("inf")),
])
def test_wilson_rejects_invalid_counts_and_confidence(k, n, z):
    with pytest.raises(ValueError):
        wilson_ci(k, n, z)


@pytest.mark.parametrize("a,b,expected", [
    ([0, 1, 0.5], [0, 1, 0.5], (0, (0, 0))),
    ([1, 1, 1], [0, 0, 0], (1, (1, 1))),
    ([0, 0, 0], [1, 1, 1], (-1, (-1, -1))),
    ([0.5], [0], (0.5, (0.5, 0.5))),
])
def test_bootstrap_degenerate_cases(a, b, expected):
    assert paired_bootstrap(a, b) == expected


def test_bootstrap_is_deterministic_and_accepts_seed_averaged_scores():
    a = seed_average([[1, 0, 1, 0], [1, 1, 0, 0]])
    b = [0, 0, 1, 0]
    first = paired_bootstrap(a, b, seed=9)
    assert first == paired_bootstrap(a, b, seed=9)
    assert first[0] == pytest.approx(0.25)
    assert -1 <= first[1][0] <= first[1][1] <= 1


def test_bootstrap_reversal_preserves_paired_difference():
    a, b = [1, 0, 1, 0], [0, 1, 0, 0]
    difference, (low, high) = paired_bootstrap(a, b, seed=4)
    reverse, (reverse_low, reverse_high) = paired_bootstrap(b, a, seed=4)
    assert reverse == -difference
    assert (reverse_low, reverse_high) == pytest.approx((-high, -low))


def test_bootstrap_does_not_modify_inputs_or_global_rng():
    a, b = np.array([1., 0., 1.]), np.array([0., 1., 1.])
    before_a, before_b = a.copy(), b.copy()
    np.random.seed(123)
    state = np.random.get_state()
    expected = np.random.random(4)
    np.random.set_state(state)
    paired_bootstrap(a, b)
    np.testing.assert_array_equal(np.random.random(4), expected)
    np.testing.assert_array_equal(a, before_a)
    np.testing.assert_array_equal(b, before_b)


def test_cluster_bootstrap_retains_all_members_of_one_cluster():
    # Sampling items independently would give a variable interval. Sampling the
    # sole template retains all three questions on every draw.
    estimate, interval = paired_bootstrap([1, 1, 0], [0, 0, 1], clusters=["A"] * 3)
    assert estimate == pytest.approx(1 / 3)
    assert interval == pytest.approx((1 / 3, 1 / 3))


def test_cluster_bootstrap_unequal_sizes_uses_item_weighted_means():
    # A has differences [1, 1]; B has [-1]. Two cluster draws can give
    # AA -> 1, AB/BA -> 1/3, BB -> -1. The point estimate is 1/3, not 0.
    result = paired_bootstrap([1, 1, 0], [0, 0, 1], clusters=["A", "A", "B"])
    assert result == (1 / 3, (-1, 1))
    assert result == paired_bootstrap([1, 1, 0], [0, 0, 1], clusters=[7, 7, 9])


@pytest.mark.parametrize("a,b", [
    ([], []), ([1], []), ([1], [0, 1]), ([[1]], [[0]]),
    ([float("nan")], [0]), ([0], [float("inf")]),
    ([-0.1], [0]), ([1.1], [0]), (["1"], [0]), ([1j], [0]),
])
def test_paired_methods_reject_invalid_scores(a, b):
    for method in (paired_bootstrap, mcnemar_exact):
        with pytest.raises(ValueError):
            method(a, b)


@pytest.mark.parametrize("kwargs", [
    {"n_boot": 0}, {"n_boot": -1}, {"n_boot": 1.5}, {"n_boot": True},
    {"seed": -1}, {"seed": 2**32}, {"seed": 1.5}, {"seed": True},
    {"clusters": []}, {"clusters": ["A", "B"]},
    {"clusters": [None]}, {"clusters": [float("nan")]}, {"clusters": [["A"]]},
])
def test_bootstrap_rejects_invalid_resampling_configuration(kwargs):
    with pytest.raises(ValueError):
        paired_bootstrap([1], [0], **kwargs)


@pytest.mark.parametrize("wins,losses,expected", [
    (0, 0, 1), (5, 5, 1), (10, 0, 0.001953125), (8, 2, 0.109375), (3, 1, 0.625),
])
def test_exact_mcnemar_reference_values(wins, losses, expected):
    a = [1] * wins + [0] * losses + [1, 0]
    b = [0] * wins + [1] * losses + [1, 0]
    assert mcnemar_exact(a, b) == expected
    assert mcnemar_exact(b, a) == expected


def test_exact_mcnemar_does_not_underflow_for_balanced_large_counts():
    assert mcnemar_exact([1] * 1000 + [0] * 1000, [0] * 1000 + [1] * 1000) == 1


def test_mcnemar_refuses_fractional_seed_averages():
    with pytest.raises(ValueError, match="binary"):
        mcnemar_exact([0.5, 1], [0, 1])


def test_seed_average_preserves_item_axis_for_mapping_and_rows():
    expected = np.array([1., 0.5, 0.])
    np.testing.assert_array_equal(seed_average([[1, 0, 0], [1, 1, 0]]), expected)
    np.testing.assert_array_equal(seed_average({0: [1, 0, 0], 1: [1, 1, 0]}), expected)
    np.testing.assert_array_equal(seed_average({7: [1, 0]}), [1, 0])


@pytest.mark.parametrize("scores", [
    [], {}, [[]], [[1], [1, 0]], [[float("nan")]], [[-1]], [[2]], [1, 0],
])
def test_seed_average_rejects_empty_ragged_or_invalid_input(scores):
    with pytest.raises(ValueError):
        seed_average(scores)
