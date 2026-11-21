"""Shared framework tests use synthetic fixtures, never private benchmark text."""

import hashlib
import importlib.util
import json
import os
import random
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

import pytest
import yaml

from tinymath.data.param.framework import (
    TOPICS,
    Template,
    answer_text,
    assert_private_isolation,
    check_partition,
    generate,
    load_templates,
    question_only,
    template_seed,
    validate_templates,
)

ROOT = Path(__file__).resolve().parents[1]


def fixture_template(identifier="fixture_a", **changes):
    fields = dict(
        template_id=identifier,
        topic="rates",
        steps=2,
        text="Synthetic fixture: double {n}.",
        sampler=lambda rng: {"n": rng.randint(1, 1_000_000)},
        solve=lambda s: Fraction(s["n"] * 2),
        check=lambda s: Fraction(s["n"]) + Fraction(s["n"]),
    )
    fields.update(changes)
    return Template(**fields)


@pytest.mark.parametrize(
    "value,expected",
    [
        (Fraction(1), "1"),
        (Fraction(1, 2), "0.5"),
        (Fraction(1, 4), "0.25"),
        (Fraction(125, 100), "1.25"),
        (Fraction(10001, 100), "100.01"),
    ],
)
def test_answers_are_exact_canonical_decimal_strings(value, expected):
    assert answer_text(value) == expected


@pytest.mark.parametrize("value", [Fraction(0), Fraction(-1), Fraction(1, 3), 1, True, 0.25])
def test_invalid_answers_are_rejected(value):
    with pytest.raises(ValueError):
        answer_text(value)


@pytest.mark.parametrize(
    "changes",
    [
        {"template_id": "../x"},
        {"template_id": None},
        {"topic": "unknown"},
        {"steps": True},
        {"steps": 0},
        {"text": ""},
        {"sampler": None},
        {"text": "{n.__class__}"},
        {"text": "{n[0]}"},
        {"text": "{n!r}"},
        {"text": "{n:100000000}"},
    ],
)
def test_template_contract_rejects_ambiguous_fields(changes):
    with pytest.raises(ValueError):
        fixture_template(**changes)


def test_generation_is_deterministic_order_independent_and_rng_local():
    templates = [
        fixture_template("fixture_b", text="Second fixture value {n}."),
        fixture_template("fixture_a"),
    ]
    before = random.getstate()
    first = generate(templates, 6, 42, "dev")
    assert first == generate(list(reversed(templates)), 6, 42, "dev")
    assert first != generate(templates, 6, 43, "dev")
    assert random.getstate() == before
    assert len({row["id"] for row in first}) == len(first) == 12
    assert all(row["id"].startswith("param_dev_") for row in first)
    assert all(
        set(row) == {"id", "question", "gold_answer", "template_id", "topic", "steps"}
        for row in first
    )


def test_seed_namespaces_are_disjoint_across_bases_and_templates():
    dev = {template_seed(f"fixture_{i}", base, "dev") for i in range(20) for base in range(5)}
    test = {template_seed(f"fixture_{i}", base, "test") for i in range(20) for base in range(5)}
    assert dev.isdisjoint(test)
    assert all(seed % 2 == 0 for seed in dev)
    assert all(seed % 2 == 1 for seed in test)


@pytest.mark.parametrize("seed,split", [(-1, "dev"), (True, "test"), (2**32, "dev"), (0, "other")])
def test_seed_validation(seed, split):
    with pytest.raises(ValueError):
        template_seed("fixture", seed, split)


def test_independent_check_failure_is_fatal_and_never_resampled_away():
    bad = fixture_template(check=lambda _: Fraction(0))
    with pytest.raises(ValueError, match="disagrees"):
        generate([bad], 1, 0, "dev")


def test_sampling_exhaustion_is_bounded_and_cannot_emit_duplicates():
    fixed = fixture_template(sampler=lambda _: {"n": 1})
    with pytest.raises(ValueError, match="exhausted"):
        generate([fixed], 2, 0, "dev")
    with pytest.raises(ValueError, match="unique IDs"):
        generate([fixed, fixed], 1, 0, "dev")


def test_exact_check_acceptance_requires_one_thousand_trials():
    assert validate_templates([fixture_template()]) == 1000
    with pytest.raises(ValueError):
        validate_templates([fixture_template()], trials=999)


def test_question_only_export_has_no_template_or_gold_fields():
    rows = generate([fixture_template()], 4, 0, "dev")
    exported = question_only(rows)
    assert all(set(row) == {"id", "question"} for row in exported)
    assert all("fixture_a" not in row["id"] for row in exported)
    with pytest.raises(ValueError, match="duplicate"):
        question_only([*rows, *rows])
    with pytest.raises(ValueError, match="schema"):
        question_only([{**rows[0], "private": "value"}])


def test_partition_identity_and_topic_checks():
    dev = [
        fixture_template(f"dev_{i}", topic=topic, text=f"Dev fixture {i}: {{n}}.")
        for i, topic in enumerate(sorted(TOPICS))
    ]
    test = [
        fixture_template(f"test_{i}", topic=topic, text=f"Test fixture {i}: {{n}}.")
        for i, topic in enumerate(sorted(TOPICS))
    ]
    check_partition(dev, test)
    with pytest.raises(ValueError, match="IDs overlap"):
        check_partition(dev, [*test, dev[0]])
    with pytest.raises(ValueError, match="text overlaps"):
        check_partition(dev, [replace(t, text=dev[i].text) for i, t in enumerate(test)])
    with pytest.raises(ValueError, match="both partitions"):
        check_partition([], test)


def test_actual_teacher_and_pool_sources_cannot_reference_private_templates():
    assert_private_isolation(ROOT / "src/tinymath")


@pytest.mark.parametrize(
    "reference",
    [
        "from tinymath.data.param.templates_test import catalog",
        'importlib.import_module("tinymath.data.param.templates_dev.catalog")',
        "from tinymath.data.param.private_support import solve",
    ],
)
def test_isolation_guard_detects_direct_and_dynamic_references(tmp_path, reference):
    directory = tmp_path / "teacher"
    directory.mkdir()
    (directory / "probe.py").write_text(reference)
    with pytest.raises(ValueError, match="private template"):
        assert_private_isolation(tmp_path)


def test_private_loader_requires_review_marker(tmp_path):
    (tmp_path / "probe.py").write_text("TEMPLATES=[]\n")
    with pytest.raises(ValueError, match="review marker"):
        load_templates(tmp_path)


def cli_module():
    spec = importlib.util.spec_from_file_location(
        "param_cli_test",
        ROOT / "scripts/make_param_set.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_exports_require_exact_human_review_digest_and_unchanged_sources(tmp_path):
    cli = cli_module()
    state = tmp_path / "state/tasks/H15.yaml"
    state.parent.mkdir(parents=True)
    sources = [{"path": "fixture.py", "sha256": "fixture"}]
    review = tmp_path / "review.json"
    review.write_text(json.dumps({"sources": sources, "seed": 0}))
    state.write_text(yaml.safe_dump({"status": "partial"}))
    with pytest.raises(PermissionError, match="H15"):
        cli.require_review(tmp_path, review, sources, 0)
    state.write_text(yaml.safe_dump({"status": "done", "evidence": "not bound to review"}))
    with pytest.raises(PermissionError, match="SHA256"):
        cli.require_review(tmp_path, review, sources, 0)
    digest = hashlib.sha256(review.read_bytes()).hexdigest()
    state.write_text(yaml.safe_dump({"status": "done", "evidence": f"Human reviewed {digest}"}))
    cli.require_review(tmp_path, review, sources, 0)
    with pytest.raises(PermissionError, match="seed"):
        cli.require_review(tmp_path, review, sources, 1)
    with pytest.raises(PermissionError, match="changed"):
        cli.require_review(tmp_path, review, [{"path": "fixture.py", "sha256": "changed"}], 0)


@pytest.mark.skipif(
    os.environ.get("TINYMATH_PARAM_PRIVATE_CHECK") != "1",
    reason="Actual benchmark templates remain private on Rija machine",
)
def test_actual_private_catalog_acceptance():
    private = ROOT / "src/tinymath/data/param"
    dev = load_templates(private / "templates_dev")
    test = load_templates(private / "templates_test")
    assert len(dev) == 10 and 30 <= len(test) <= 40
    check_partition(dev, test)
    assert validate_templates([*dev, *test]) == (len(dev) + len(test)) * 1000
    dev_rows = generate(dev, 5, 0, "dev")
    test_rows = generate(test, 6, 0, "test")
    assert dev_rows == generate(dev, 5, 0, "dev")
    assert test_rows == generate(test, 6, 0, "test")
    assert len(question_only([*dev_rows, *test_rows])) == len(dev_rows) + len(test_rows)
    assert len(dev_rows) == 50 and 180 <= len(test_rows) <= 240


def test_final_export_is_idempotent_and_does_not_overwrite_changed_data(tmp_path):
    cli = cli_module()
    rows = generate([fixture_template()], 3, 0, 'dev')
    outputs = {'fixture_rows.jsonl': rows}
    cli.export_records(tmp_path, outputs)
    original = (tmp_path / 'fixture_rows.jsonl').read_bytes()
    cli.export_records(tmp_path, outputs)
    assert (tmp_path / 'fixture_rows.jsonl').read_bytes() == original
    manifest = json.loads((tmp_path / 'MANIFEST.json').read_text())
    assert len(manifest['files']) == 1
    assert manifest['files'][0]['rows'] == 3
    assert not list(tmp_path.glob('.param-export-*'))
    changed = [{**rows[0], 'question': 'Changed fixture?'}]
    with pytest.raises(FileExistsError, match='differs'):
        cli.export_records(tmp_path, {'fixture_rows.jsonl': changed})
    assert (tmp_path / 'fixture_rows.jsonl').read_bytes() == original


def test_missing_human_review_state_fails_closed(tmp_path):
    with pytest.raises(PermissionError, match='H15'):
        cli_module().require_review(tmp_path, tmp_path / 'absent.json', [], 0)


def test_external_private_root_binds_actual_imported_framework(tmp_path, monkeypatch):
    cli = cli_module()
    private = tmp_path / "external"
    private.mkdir()
    # A decoy under --private-root must not stand in for the imported runtime.
    (private / "framework.py").write_text("# unused external framework\n")
    runtime = tmp_path / "imported_framework.py"
    runtime.write_text("# actual framework version 1\n")
    monkeypatch.setattr(cli.framework_module, "__file__", str(runtime))
    sources = cli.source_records(private)
    assert sources == [{
        "path": "runtime/tinymath/data/param/framework.py",
        "sha256": hashlib.sha256(runtime.read_bytes()).hexdigest(),
    }]
    review = tmp_path / "review.json"
    review.write_text(json.dumps({"sources": sources, "seed": 0}))
    state = tmp_path / "state/tasks/H15.yaml"
    state.parent.mkdir(parents=True)
    state.write_text(yaml.safe_dump({
        "status": "done", "evidence": hashlib.sha256(review.read_bytes()).hexdigest(),
    }))
    cli.require_review(tmp_path, review, cli.source_records(private), 0)
    runtime.write_text("# actual framework version 2\n")
    with pytest.raises(PermissionError, match="changed"):
        cli.require_review(tmp_path, review, cli.source_records(private), 0)


def test_default_private_root_hashes_imported_framework():
    cli = cli_module()
    runtime = Path(cli.framework_module.__file__)
    sources = cli.source_records(runtime.parent)
    assert {"path": "runtime/tinymath/data/param/framework.py",
            "sha256": hashlib.sha256(runtime.read_bytes()).hexdigest()} in sources
