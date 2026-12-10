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


@pytest.fixture
def table_inputs(tmp_path):
    """Question-free report fixtures: no benchmark dumps, gold, or model output."""
    import hashlib
    import json

    root = tmp_path / 'results'
    root.mkdir()
    manifest = {
        'schema_version': 1, 'fixture': True,
        'configs': [{'id': 'V0', 'seeds': [0], 'fixed_reference': True},
                    {'id': 'V2', 'seeds': [0, 1, 2]},
                    {'id': 'V3a', 'seeds': [0, 1, 2]}],
        'runs': [],
    }

    def reference(name, value):
        path = root / name
        path.write_text(value)
        return {'path': name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}

    manifest['selection'] = reference('selection.json', json.dumps(
        {'basis': 'validation', 'frozen': True, 'reference': 'V0', 'best_model': 'V2'}))
    for benchmark in ('gsm8k_test', 'math500', 'param_test'):
        for cfg, seeds in [('V0', [0]), ('V2', [0, 1, 2])]:
            for seed in seeds:
                count = 1 if cfg == 'V0' else 3 + seed
                rows = [{'id': f'fixture_{i}', 'config_id': cfg, 'seed': seed,
                         'benchmark': benchmark, 'correct': i < count,
                         'n_output_tokens': 8 + i, 'latency_s': .1}
                        for i in range(10)]
                source = reference(f'{cfg}-{benchmark}-{seed}.jsonl',
                                   '\n'.join(json.dumps(r) for r in rows) + '\n')
                manifest['runs'].append(dict(source, config=cfg, seed=seed,
                                             split='test', benchmark=benchmark,
                                             data_sha256='a' * 64,
                                             evaluation_policy_sha256='b' * 64))
    for cfg, seeds in [('V0', [0]), ('V2', [0, 1, 2])]:
        for seed in seeds:
            rows = [{'id': f'fixture_{i}', 'config_id': cfg, 'seed': seed,
                     'correct': i < (3 if cfg == 'V0' else 4 + seed),
                     'n_output_tokens': 9} for i in range(10)]
            source = reference(f'{cfg}-validation-{seed}.jsonl',
                               '\n'.join(json.dumps(r) for r in rows))
            manifest['runs'].append(dict(source, config=cfg, seed=seed,
                                         split='validation', benchmark='gsm8k_test',
                                         data_sha256='c' * 64, evaluation_policy_sha256='b' * 64))
    manifest['pool_statistics'] = reference('pools.csv',
                                          'pool,stage,rows,completion_tokens,removed_rows\n'
                                          'synthetic_human,converted,10,1000,0\n'
                                          'synthetic_human,filtered,8,800,2\n')
    manifest['template_map'] = reference('templates.csv', 'id,template_id\n' +
                                         '\n'.join(f'fixture_{i},t{i // 2}' for i in range(10)))
    manifest['gpu_ledger'] = reference('gpu.csv',
                                      'run_id,worker_wall_hours,cost_usd\nsynthetic_job,1,0\n')
    manifest['budget'] = reference('budget.json', json.dumps(
        {'planned_paid_cap_usd': 40, 'reserve_usd': 10, 'hard_total_cap_usd': 50}))
    manifest['error_categories'] = reference('errors.csv',
                                           'category,count\narithmetic slip,3\nformat failure,2\n')
    (root / 'report_inputs.json').write_text(json.dumps(manifest))
    return root, manifest, reference


def test_tables_seed_averaging_reference_reuse_missing_values_and_traceability(
        table_inputs, tmp_path):
    import json

    from tinymath.analysis.tables import build_report, write_tables

    root, _, _ = table_inputs
    report = build_report(root)
    main = report['tables']['table1_main']
    best = next(r for r in main if r['config'] == 'V2' and r['benchmark'] == 'gsm8k_test')
    assert best['accuracy_pp'] == pytest.approx(40)
    assert best['seed_sd_pp'] == pytest.approx(10)
    assert (best['seed_min_pp'], best['seed_max_pp']) == pytest.approx((30, 50))
    target = report['target']
    assert target['difference_pp'] == pytest.approx(30)
    assert (target['per_seed_min_pp'], target['per_seed_max_pp']) == pytest.approx((20, 40))
    assert set(target['mcnemar_p_by_seed']) == {'0', '1', '2'}
    assert target['reference_reuse'] == 'single fixed reference reused'
    assert all(r['status'] == 'not available' for r in main if r['config'] == 'V3a')
    ledger = report['tables']['table4_compute_cost']
    assert ledger[0]['gpu_hours'] is None  # never mislabel one worker-hour as GPU-hours
    assert ledger[-1]['known_recorded_cost_usd'] == 0
    assert ledger[-1]['unspent_recorded_cap_usd'] is None  # API ledger/completeness not supplied
    assert ledger[-1]['hard_total_cap_usd'] == 50
    assert report['tables']['table3_pool_statistics'][1]['rows'] == 8
    assert report['val_test'][0]['validation_pp'] == pytest.approx(30)
    assert report['sources']['V2-gsm8k_test-0.jsonl']['sha256']
    assert report['run_inputs'][0]['seed'] == 0
    out = tmp_path / 'tables'
    write_tables(report, out)
    assert len(list(out.glob('table*.csv'))) == 6
    assert len(list(out.glob('table*.md'))) == 6
    assert 'SYNTHETIC FIXTURE' in (out / 'table1_main.md').read_text()
    assert 'not available' in (out / 'table1_main.csv').read_text()
    assert 'synthetic_fixture' in (out / 'table1_main.csv').read_text()
    assert json.loads((out / 'report.json').read_text())['fixture'] is True
    with pytest.raises(FileExistsError):
        write_tables(report, out)


@pytest.mark.parametrize('difference,low,expected', [
    (12, 10, 'reached'), (12, 9.99, 'reached in point estimate only'),
    (10, 8, 'reached in point estimate only'), (9.99, 4, 'not reached'),
])
def test_report_target_boundary_rules(difference, low, expected):
    from tinymath.analysis.tables import target_outcome
    assert target_outcome({'status': 'available', 'difference_pp': difference,
                           'ci_low_pp': low}) == expected
    assert target_outcome({'status': 'not available'}) == 'not available'


@pytest.mark.parametrize('damage', ['duplicate_id', 'mismatched_ids', 'seed', 'config',
                                  'fractional_correct', 'nan', 'policy', 'duplicate_run',
                                  'hash', 'seed_support', 'test_selection', 'escape'])
def test_report_rejects_unsafe_or_unpaired_inputs(table_inputs, damage):
    import json

    from tinymath.analysis.tables import build_report

    root, manifest, reference = table_inputs
    entry = manifest['runs'][1]
    rows = [json.loads(s) for s in (root / entry['path']).read_text().splitlines()]
    if damage == 'duplicate_id':
        rows.append(rows[0])
    elif damage == 'mismatched_ids':
        rows[0]['id'] = 'different'
    elif damage == 'seed':
        rows[0]['seed'] = 999
    elif damage == 'config':
        rows[0]['config_id'] = 'wrong'
    elif damage == 'fractional_correct':
        rows[0]['correct'] = .5
    elif damage == 'nan':
        rows[0]['n_output_tokens'] = float('nan')
    elif damage == 'policy':
        entry['evaluation_policy_sha256'] = 'c' * 64
    elif damage == 'duplicate_run':
        manifest['runs'].append(dict(entry))
    elif damage == 'hash':
        entry['sha256'] = '0' * 64
    elif damage == 'seed_support':
        manifest['configs'][0]['fixed_reference'] = False
    elif damage == 'test_selection':
        manifest['selection'] = reference('selection.json', json.dumps(
            {'basis': 'test', 'frozen': True, 'reference': 'V0', 'best_model': 'V2'}))
    elif damage == 'escape':
        entry['path'] = '../outside.jsonl'
    if damage in {'duplicate_id', 'mismatched_ids', 'seed', 'config', 'fractional_correct', 'nan'}:
        entry.update(reference(entry['path'], '\n'.join(json.dumps(r) for r in rows)))
    (root / 'report_inputs.json').write_text(json.dumps(manifest))
    with pytest.raises(ValueError):
        build_report(root)


def test_report_does_not_invent_template_intervals_or_completions(table_inputs):
    import json

    from tinymath.analysis.tables import build_report
    root, manifest, _ = table_inputs
    del manifest['template_map']
    (root / 'report_inputs.json').write_text(json.dumps(manifest))
    report = build_report(root)
    param = next(r for r in report['tables']['table1_main'] if r['config'] == 'V2'
                 and r['benchmark'] == 'param_test')
    assert param['ci_low_pp'] is None and param['accuracy_pp'] == pytest.approx(40)
    param_comparison = next(r for r in report['tables']['table2_primary_differences']
                            if r['left'] == 'V2' and r['benchmark'] == 'param_test')
    assert param_comparison['mcnemar_p_by_seed'] is None
    assert param['mean_generated_tokens'] is None
    assert param['mean_candidates'] is None
    assert any(r['status'] == 'not available' for r in report['tables']['table5_solver_vs_voting']
               if r['config'] == 'majority_vote5')


def test_report_cli_fixture_label_and_production_guard(table_inputs, tmp_path, monkeypatch):
    import sys

    from tinymath.analysis import tables
    root, _, _ = table_inputs
    out = tmp_path / 'cli-report'
    monkeypatch.setattr(sys, 'argv', ['make_tables', '--fixtures', '--results', str(root),
                                     '--out', str(out)])
    tables.cli()
    assert (out / 'report.json').is_file()
    monkeypatch.setattr(sys, 'argv', ['make_tables', '--results', str(root),
                                     '--out', str(tmp_path / 'real')])
    with pytest.raises(SystemExit):
        tables.cli()  # no real source access via arbitrary external root
    monkeypatch.setattr(sys, 'argv', ['make_tables', '--fixtures', '--results',
                                     str(tables.ROOT / 'results'),
                                     '--out', str(tmp_path / 'bad')])
    with pytest.raises(SystemExit):
        tables.cli()


def test_four_figures_use_shared_fixture_report_and_export_plot_data(table_inputs, tmp_path):
    pytest.importorskip('matplotlib')
    from tinymath.analysis.figures import write_figures
    from tinymath.analysis.tables import build_report
    root, _, _ = table_inputs
    report = build_report(root)
    out = tmp_path / 'figures'
    write_figures(report, out)
    assert len(list(out.glob('*.png'))) == len(list(out.glob('*.svg'))) == 4
    assert len(list(out.glob('*.csv'))) == 4
    assert 'SYNTHETIC FIXTURE' in (out / 'accuracy_intervals.svg').read_text()
    assert (out / 'figures.json').is_file()
    assert 'synthetic_fixture' in (out / 'accuracy_intervals.csv').read_text()


def test_report_unknown_spend_is_not_a_zero_cost(table_inputs):
    import json

    from tinymath.analysis.tables import build_report

    root, manifest, reference = table_inputs
    manifest['gpu_ledger'] = reference('gpu.csv', 'run_id,cost_usd\nsynthetic_unknown,\n')
    (root / 'report_inputs.json').write_text(json.dumps(manifest))
    report = build_report(root)
    assert report['tables']['table4_compute_cost'][-1]['known_recorded_cost_usd'] is None


def test_report_all_missing_predictions_are_explicitly_unavailable(table_inputs):
    import json

    from tinymath.analysis.tables import build_report

    root, manifest, _ = table_inputs
    manifest['runs'] = []
    (root / 'report_inputs.json').write_text(json.dumps(manifest))
    report = build_report(root)
    assert all(r['status'] == 'not available' for r in report['tables']['table1_main'])
    assert report['target']['outcome'] == 'not available'


def test_report_symlink_cannot_escape_results(table_inputs, tmp_path):
    import json

    from tinymath.analysis.tables import build_report

    root, manifest, _ = table_inputs
    outside = tmp_path / 'forbidden.jsonl'
    outside.write_text('not a prediction')
    (root / 'linked.jsonl').symlink_to(outside)
    manifest['runs'][0]['path'] = 'linked.jsonl'
    (root / 'report_inputs.json').write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match='within results'):
        build_report(root)


def test_report_merges_measured_run_logs_without_double_counting(table_inputs):
    import json

    from tinymath.analysis.tables import build_report

    root, manifest, reference = table_inputs
    manifest['run_logs'] = [reference('run.json', json.dumps(
        {'run_id': 'synthetic_job', 'wall_time_s': 3600, 'gpu_hours': 2, 'cost_usd': 0}))]
    (root / 'report_inputs.json').write_text(json.dumps(manifest))
    ledger = build_report(root)['tables']['table4_compute_cost']
    assert len(ledger) == 2  # measured run and budget, not two copies of the run
    assert ledger[0]['gpu_hours'] == 2
    assert ledger[0]['worker_wall_hours'] == 1
    assert ledger[-1]['known_recorded_cost_usd'] == 0
    manifest['run_logs'] = [reference('run.json', json.dumps(
        {'run_id': 'synthetic_job', 'wall_time_s': 7200}))]
    (root / 'report_inputs.json').write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match='conflicting'):
        build_report(root)


def test_report_measures_zero_accuracy_without_calling_it_missing(table_inputs):
    import json

    from tinymath.analysis.tables import build_report

    root, manifest, reference = table_inputs
    for entry in manifest['runs']:
        rows = [json.loads(s) for s in (root / entry['path']).read_text().splitlines()]
        for row in rows:
            row['correct'] = False
        entry.update(reference(entry['path'], '\n'.join(json.dumps(r) for r in rows)))
    (root / 'report_inputs.json').write_text(json.dumps(manifest))
    report = build_report(root)
    row = next(r for r in report['tables']['table1_main'] if r['config'] == 'V2'
               and r['benchmark'] == 'gsm8k_test')
    assert row['status'] == 'available'
    assert row['accuracy_pp'] == row['ci_low_pp'] == row['ci_high_pp'] == 0
    assert row['seed_sd_pp'] == 0
    assert report['target']['outcome'] == 'not reached'


def test_real_reporting_checks_handoffs_before_reading_predictions(tmp_path, monkeypatch):
    import subprocess
    import sys

    from tinymath.analysis import tables

    def refuse(command, **kwargs):
        assert command[-2:] == ['T5.3', '--finish']
        raise subprocess.CalledProcessError(10, command)

    def must_not_read(*args, **kwargs):
        raise AssertionError('real results accessed before handoff acceptance')

    monkeypatch.setattr(tables.subprocess, 'run', refuse)
    monkeypatch.setattr(tables, 'build_report', must_not_read)
    monkeypatch.setattr(sys, 'argv', ['make_tables', '--out',
                                     str(tables.ROOT / 'reports/tables/guard-sentinel')])
    with pytest.raises(subprocess.CalledProcessError):
        tables.cli()


def test_fixture_mode_rejects_real_marker_before_prediction_access(table_inputs, monkeypatch):
    import json

    from tinymath.analysis import tables

    root, manifest, _ = table_inputs
    manifest['fixture'] = False
    (root / 'report_inputs.json').write_text(json.dumps(manifest))

    def must_not_read(*args, **kwargs):
        raise AssertionError('predictions read despite fixture marker mismatch')

    monkeypatch.setattr(tables, 'load_runs', must_not_read)
    with pytest.raises(PermissionError, match='no predictions read'):
        tables.build_report(root, expected_fixture=True)


def test_report_cost_totals_require_complete_unique_accounting(table_inputs):
    import json

    from tinymath.analysis.tables import build_report

    root, manifest, reference = table_inputs
    manifest['api_ledger'] = reference('api.csv', 'run_id,cost_usd\nsynthetic_api,4\n')
    manifest['budget'] = reference('budget.json', json.dumps(
        {'hard_total_cap_usd': 50, 'accounting_complete': True}))
    (root / 'report_inputs.json').write_text(json.dumps(manifest))
    budget = build_report(root)['tables']['table4_compute_cost'][-1]
    assert budget['known_recorded_cost_usd'] == 4
    assert budget['unspent_recorded_cap_usd'] == 46
    manifest['api_ledger'] = reference('api.csv', 'run_id,cost_usd\nsynthetic_job,4\n')
    (root / 'report_inputs.json').write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match='unique'):
        build_report(root)


@pytest.mark.parametrize('mismatch', [None, 'hardware', 'prompt_set_sha256', 'unit'])
def test_quantization_table_preserves_measurements_and_rejects_confounds(table_inputs, mismatch):
    import csv
    import io
    import json

    from tinymath.analysis.tables import build_report

    root, manifest, reference = table_inputs
    rows = [{'config': cfg, 'engine': engine, 'metric': 'peak_memory', 'value': value,
             'unit': 'MiB', 'batch_size': 1, 'hardware': 'synthetic_device',
             'prompt_set_sha256': 'd' * 64}
            for cfg, engine, value in [('V2', 'hf', 800), ('Q', 'hf', 400),
                                       ('vllm_reference', 'vllm', 900)]]
    if mismatch:
        rows[1][mismatch] = 'e' * 64 if mismatch == 'prompt_set_sha256' else 'different'
    stream = io.StringIO()
    writer = csv.DictWriter(stream, list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    manifest['quant_metrics'] = reference('quant.csv', stream.getvalue())
    (root / 'report_inputs.json').write_text(json.dumps(manifest))
    if mismatch:
        with pytest.raises(ValueError, match='conditions differ'):
            build_report(root)
    else:
        report = build_report(root)
        measurements = [r for r in report['tables']['table6_quantization']
                        if r['section'] == 'performance']
        assert measurements[1]['value'] == 400
        assert 'separate vLLM' in measurements[2]['comparison_role']
        assert 'quant.csv' in report['sources']


def test_quantization_model_size_does_not_invent_request_conditions(table_inputs):
    import json

    from tinymath.analysis.tables import build_report

    root, manifest, reference = table_inputs
    manifest['quant_metrics'] = reference('size.csv',
        'config,engine,metric,value,unit,scope,hardware,batch_size,prompt_set_sha256\n'
        'V2,hf,size_on_disk,100,MiB,model,synthetic_device,,\n'
        'Q,hf,size_on_disk,30,MiB,model,synthetic_device,,\n')
    (root / 'report_inputs.json').write_text(json.dumps(manifest))
    rows = build_report(root)['tables']['table6_quantization']
    assert rows[-1]['value'] == 30
    assert rows[-1]['batch_size'] == rows[-1]['prompt_set_sha256'] == 'not applicable'


def test_reporting_cannot_write_into_locked_results(monkeypatch):
    import sys

    from tinymath.analysis import tables

    def must_not_read(*args, **kwargs):
        raise AssertionError('protected output accepted')

    monkeypatch.setattr(tables, 'build_report', must_not_read)
    monkeypatch.setattr(sys, 'argv', ['make_tables', '--out',
                                     str(tables.ROOT / 'results/final/new-report')])
    with pytest.raises(SystemExit):
        tables.cli()


@pytest.mark.parametrize('with_provenance', [False, True])
def test_validation_seed_identity_requires_the_actual_run_log(table_inputs, with_provenance):
    import json

    from tinymath.analysis.tables import build_report

    root, manifest, reference = table_inputs
    entry = next(r for r in manifest['runs'] if r['split'] == 'validation')
    rows = [json.loads(s) for s in (root / entry['path']).read_text().splitlines()]
    for row in rows:
        del row['seed']
        row['run_id'] = 'synthetic_validation_s0'
    entry.update(reference(entry['path'], '\n'.join(json.dumps(r) for r in rows)))
    if with_provenance:
        entry['run_metadata'] = reference('validation-log.json', json.dumps(
            {'run_id': 'synthetic_validation_s0', 'config_id': 'V0', 'seed': 0}))
    (root / 'report_inputs.json').write_text(json.dumps(manifest))
    if with_provenance:
        assert build_report(root)['val_test'][0]['config'] == 'V0'
        entry['run_metadata'] = reference('validation-log.json', json.dumps(
            {'run_id': 'synthetic_validation_s0', 'config_id': 'V0', 'seed': 1}))
        (root / 'report_inputs.json').write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match='provenance'):
        build_report(root)


def test_gsm8k_only_sampler_uses_exact_seeded_hundred():
    prototype = predictions()[0]
    best = [dict(prototype, id=f"synthetic-{i}", correct=False) for i in range(115)]
    baseline = [dict(row, config_id="V0") for row in best]
    sampled = module.sample_errors(best, baseline, support=module.GSM8K_SUPPORT)
    assert len({row["id"] for row in sampled}) == 100
    assert {row["benchmark"] for row in sampled} == {"gsm8k_test"}
    assert sampled == module.sample_errors(
        best[::-1], baseline[::-1], support=module.GSM8K_SUPPORT,
    )


def test_independent_review_sheets_merge_only_complete_labels(tmp_path):
    import json

    original = sample()
    path = tmp_path / "errors.csv"
    path.write_text(module._review_csv(original), encoding="utf-8", newline="")
    previous = path.read_bytes()
    manifest = {"sample": [
        {k: row[k] for k in ("benchmark", "id", "content_sha256")} for row in original
    ]}
    (tmp_path / "errors.manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    a, b = module.prepare_review_sheets(tmp_path)
    assert a.read_bytes() == b.read_bytes()
    assert set(module._read_review(a)[0]).isdisjoint(module.LABEL_COLUMNS)
    with pytest.raises(ValueError, match="actual human"):
        module.merge_review_sheets(tmp_path)
    assert path.read_bytes() == previous
    for sheet, category in zip((a, b), module.CATEGORIES, strict=False):
        rows = module._read_review(sheet)
        for row in rows:
            row["label"] = category
        sheet.write_text(module._review_csv(rows[::-1]), encoding="utf-8", newline="")
    module.merge_review_sheets(tmp_path)
    merged = module._read_review(path)
    assert [row["id"] for row in merged] == [row["id"] for row in original]
    assert all(row["label_a"] == module.CATEGORIES[0] for row in merged)
    assert all(row["label_b"] == module.CATEGORIES[1] for row in merged)


def test_gsm8k_private_result_root_keeps_published_aggregate_untouched(tmp_path):
    private = tmp_path / ".cache" / "private"
    config = "V2"
    folder = saved_fixture(private, config)
    (tmp_path / "frozen_configs.json").write_bytes((private / "frozen_configs.json").read_bytes())
    accepted = sha256_file(folder / "summary.json")
    rows, _, hashes = module._read_final_directory(
        tmp_path, folder, config, 0, support=module.GSM8K_SUPPORT,
        accepted_summary_sha256=accepted, private_root=private,
    )
    assert rows and {row["benchmark"] for row in rows} == {"gsm8k_test"}
    assert len(hashes) == 1
    assert not (tmp_path / "results").exists()
    with pytest.raises(ValueError, match="published aggregate"):
        module._read_final_directory(
            tmp_path, folder, config, 0, support=module.GSM8K_SUPPORT,
            accepted_summary_sha256="0" * 64, private_root=private,
        )
