"""Numerical references and edge cases for paired evaluation statistics."""

import csv
import json
from collections import Counter
from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest

from tinymath.analysis import error_sample as module
from tinymath.eval.stats import mcnemar_exact, paired_bootstrap, seed_average, wilson_ci
from tinymath.utils.io import sha256_file, write_jsonl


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


# Synthetic T5.4 error-analysis fixtures; no real benchmark data is read.

def predictions(config="BEST"):
    return [
        {"id": f"synthetic-{i}", "benchmark": benchmark, "config_id": config, "seed": 0,
         "question": f"Synthetic {benchmark} question {i}", "gold": "1",
         "raw_output": "Synthetic working, final answer 0", "correct": i >= count + 3,
         "template_id": f"synthetic_template_{i % 5}" if benchmark == "param_test" else None,
         "format_failure": False, "truncated": False}
        for benchmark, count in module.SUPPORT.items() for i in range(count + 5)
    ]


def sample():
    return module.sample_errors(predictions(), predictions("V0"))


def manifest(rows):
    return {"sample": [{k: r[k] for k in ("benchmark", "id", "content_sha256")}
                       for r in rows]}


def label(rows):
    rows = deepcopy(rows)
    for row in rows:
        row.update(label_a=module.CATEGORIES[0], label_b=module.CATEGORIES[0])
    return rows


def ready(*args, **kwargs):
    assert args[0][-2:] == ["T5.4", "--finish"]
    return SimpleNamespace(returncode=0, stdout="", stderr="")


def test_exact_stratification_reproducibility_and_blank_labels():
    a = sample()
    b = module.sample_errors(list(reversed(predictions())), list(reversed(predictions("V0"))))
    assert a == b and len(a) == 100
    assert Counter(r["benchmark"] for r in a) == module.SUPPORT
    assert all(not r[k] for r in a for k in module.LABEL_COLUMNS)
    assert len({(r["benchmark"], r["id"]) for r in a}) == 100
    assert a != module.sample_errors(predictions(), predictions("V0"), seed=7)


@pytest.mark.parametrize("benchmark", module.SUPPORT)
def test_insufficient_errors_stop_without_smaller_sample(benchmark):
    best = predictions()
    for row in best:
        if row["benchmark"] == benchmark:
            row["correct"] = True
    with pytest.raises(ValueError, match="need .* errors"):
        module.sample_errors(best, predictions("V0"))


@pytest.mark.parametrize("field,value", [
    ("id", ""), ("benchmark", "train"), ("correct", "false"),
    ("seed", True), ("seed", -1), ("config_id", ""),
])
def test_invalid_prediction_identity_or_correctness_rejected(field, value):
    rows = predictions()
    rows[0][field] = value
    with pytest.raises(ValueError):
        module.sample_errors(rows, predictions("V0"))


def test_duplicate_ids_and_unmatched_baseline_are_rejected():
    with pytest.raises(ValueError, match="duplicate"):
        module.sample_errors(predictions() + predictions()[:1], predictions("V0"))
    with pytest.raises(ValueError, match="identical question support"):
        module.sample_errors(predictions(), predictions("V0")[1:])


@pytest.mark.parametrize("field,value", [("question", "Different"), ("gold", "2")])
def test_paired_context_cannot_silently_change(field, value):
    baseline = predictions("V0")
    for row in baseline:
        row[field] = value
    with pytest.raises(ValueError, match="metadata differs"):
        module.sample_errors(predictions(), baseline)


def test_empty_response_remains_a_measurable_error():
    best = predictions()
    for row in best:
        row["raw_output"] = ""
    assert len(module.sample_errors(best, predictions("V0"))) == 100


def test_parameterized_template_must_be_saved_and_aligned():
    best = predictions()
    for row in best:
        row["template_id"] = None
    with pytest.raises(ValueError, match="template_id"):
        module.sample_errors(best, predictions("V0"))


def test_summary_agreement_undefined_kappa_and_sample_conditioning():
    rows = sample()
    result = module.summarize_labels(label(rows), manifest(rows))
    assert result["n"] == 100 and result["agreement"] == 1
    assert result["cohen_kappa"] is None
    assert sum(r["n"] for r in result["parameterized_templates"].values()) == 25
    assert result["same_sample_comparison"]["best_correct"] == 0
    assert "not a population accuracy estimate" in result["scope"]


def test_disagreement_and_scorer_incident_are_not_hidden():
    rows = sample()
    labels = label(rows)
    labels[0]["label_b"] = "scorer or extraction error"
    result = module.summarize_labels(labels, manifest(rows))
    assert result["disagreements"] == 1 and result["agreement"] == .99
    assert result["scorer_review_required"] is True
    assert result["scorer_error_flagged_rows"] == 1


def test_incomplete_labels_or_modified_content_never_get_summary():
    rows = sample()
    with pytest.raises(ValueError, match="actual human"):
        module.summarize_labels(rows, manifest(rows))
    labels = label(rows)
    labels[0]["raw_output"] = "Changed response"
    with pytest.raises(ValueError, match="content differs"):
        module.summarize_labels(labels, manifest(rows))
    with pytest.raises(ValueError, match="complete original sample"):
        module.summarize_labels(label(rows)[:-1], manifest(rows))


@pytest.mark.parametrize("code", [10, 11, 12, 20])
def test_real_entries_stop_before_any_io_when_not_ready(tmp_path, code):
    def denied(*args, **kwargs):
        return SimpleNamespace(returncode=code, stdout="blocked", stderr="")
    with pytest.raises(PermissionError, match="blocked"):
        module.export_sample(tmp_path, "missing", "missing", best_config="BEST",
                             v0_config="V0", runner=denied)
    with pytest.raises(PermissionError, match="blocked"):
        module.export_summary(tmp_path, runner=denied)
    assert not list(tmp_path.iterdir())


def saved_fixture(root, config):
    directory = root / f"results/final/model_only/{config}/seed_0"
    directory.mkdir(parents=True)
    frozen = root / "frozen_configs.json"
    frozen.write_text("{}")
    rows = predictions(config)
    summary = {"phase": "final", "config_id": config, "seed": 0, "generation_mode": "hf",
               "frozen_configs_sha256": sha256_file(frozen), "freeze_commit": "f" * 40,
               "scorer_commit": "e" * 40, "data_manifest_hash": "d" * 64, "datasets": {}}
    for benchmark in module.SUPPORT:
        path = directory / f"{benchmark}.jsonl"
        part = [r for r in rows if r["benchmark"] == benchmark]
        write_jsonl(path, part)
        summary["datasets"][benchmark] = {"n": len(part), "predictions_sha256": sha256_file(path)}
    (directory / "summary.json").write_text(json.dumps(summary))
    return directory


def test_export_and_completed_label_summary_round_trip_on_synthetic_results(tmp_path):
    best, baseline = saved_fixture(tmp_path, "BEST"), saved_fixture(tmp_path, "V0")
    out = module.export_sample(tmp_path, best, baseline, best_config="BEST",
                               v0_config="V0", runner=ready)
    with out.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 100 and all(not r["label_a"] for r in rows)
    with pytest.raises(FileExistsError):
        module.export_sample(tmp_path, best, baseline, best_config="BEST",
                             v0_config="V0", runner=ready)
    with pytest.raises(ValueError, match="actual human"):
        module.export_summary(tmp_path, runner=ready)
    with out.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(label(rows))
    summary = json.loads(module.export_summary(tmp_path, runner=ready).read_text())
    assert summary["n"] == 100 and summary["agreement"] == 1
    with pytest.raises(FileExistsError):
        module.export_summary(tmp_path, runner=ready)


def test_changed_prediction_hash_and_changed_policy_refuse_export(tmp_path):
    best, baseline = saved_fixture(tmp_path, "BEST"), saved_fixture(tmp_path, "V0")
    path = best / "gsm8k_test.jsonl"
    original = path.read_bytes()
    path.write_bytes(original + b"\n")
    with pytest.raises(ValueError, match="accepted summary"):
        module.export_sample(tmp_path, best, baseline, best_config="BEST",
                             v0_config="V0", runner=ready)
    path.write_bytes(original)
    summary_path = baseline / "summary.json"
    summary = json.loads(summary_path.read_text())
    summary["scorer_commit"] = "a" * 40
    summary_path.write_text(json.dumps(summary))
    with pytest.raises(ValueError, match="different frozen"):
        module.export_sample(tmp_path, best, baseline, best_config="BEST",
                             v0_config="V0", runner=ready)
    assert not (tmp_path / "reports").exists()


def test_symlinked_prediction_is_rejected_before_reading_target(tmp_path):
    best, baseline = saved_fixture(tmp_path, "BEST"), saved_fixture(tmp_path, "V0")
    path = best / "gsm8k_test.jsonl"
    path.unlink()
    path.symlink_to(tmp_path / "forbidden-synthetic-target")
    with pytest.raises(ValueError, match="symlinked"):
        module.export_sample(tmp_path, best, baseline, best_config="BEST",
                             v0_config="V0", runner=ready)


def test_review_module_has_no_raw_dataset_loader_or_model_dependency():
    import ast

    tree = ast.parse(__import__("inspect").getsource(module))
    imports = [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
    assert not any(n.startswith(("tinymath.data", "transformers", "torch")) for n in imports)
