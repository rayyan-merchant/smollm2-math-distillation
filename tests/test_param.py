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
from tinymath.data.param.grammar import COUNT_NOUNS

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


# Permanent grammar checks: synthetic cases run without private benchmark files.
@pytest.mark.parametrize(
    "noun", sorted(COUNT_NOUNS), ids=[f"noun-{i:02d}" for i in range(len(COUNT_NOUNS))]
)
def test_grammar_scan_rejects_singular_and_plural_count_mismatches(noun):
    from tinymath.data.param.grammar import grammar_findings

    if (
        not grammar_findings(f"1 {noun}s")
        or not grammar_findings(f"2 {noun}")
        or grammar_findings(f"1 {noun}")
        or grammar_findings(f"2 {noun}s")
    ):
        pytest.fail("Grammar count-agreement regression", pytrace=False)


@pytest.mark.parametrize(
    "text",
    [
        "1 damaged seeds",
        "1 more meters",
        "1 blue pieces",
        "1 large lanterns",
        "1 purple knots",
        "Of these, 1 are rejected.",
        "2 damaged seed",
        "12 large lantern",
    ],
    ids=[f"case-{i:02d}" for i in range(8)],
)
def test_grammar_scan_catches_modifiers_and_singular_verb_disagreement(text):
    from tinymath.data.param.grammar import grammar_findings

    if not grammar_findings(text):
        pytest.fail("Grammar defect was not detected", pytrace=False)


@pytest.mark.parametrize(
    "text",
    [
        "1 is enough.",
        "1 plus 2",
        "1 minus 2",
        "1 bus",
        "1 glass",
        "12-minute breaks",
        "The number rejected is 1.",
        "2 damaged seeds",
    ],
    ids=[f"case-{i:02d}" for i in range(8)],
)
def test_grammar_scan_keeps_allowlist_and_compounds_valid(text):
    from tinymath.data.param.grammar import grammar_findings

    if grammar_findings(text):
        pytest.fail("Valid grammar was rejected", pytrace=False)


def test_real_private_catalog_grammar_full_count_grid():
    """Runs locally whenever private catalogs exist; never logs their wording."""
    import ast
    import importlib.util

    if importlib.util.find_spec("tinymath.data.param.private_support") is None:
        pytest.skip("Private catalogs stay local; synthetic grammar checks still run")
    from tinymath.data.param import framework, private_support
    from tinymath.data.param.grammar import UpperEndpointRng, scan_catalog_grammar

    private = Path(private_support.__file__).parent
    directories = [private / "templates_dev", private / "templates_test"]
    if not all(directory.is_dir() for directory in directories):
        pytest.skip("Private catalogs stay local; synthetic grammar checks still run")
    templates = [t for directory in directories for t in load_templates(directory)]
    kinds = {}
    for directory in directories:
        for path in directory.glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text())):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id == "draft"
                ):
                    kinds[node.args[0].value] = node.args[2].value
    assert set(kinds) == {t.template_id for t in templates}, "Update grammar case discovery"
    limits = {
        t.template_id: t.sampler(UpperEndpointRng())["c"]
        for t in templates
        if kinds[t.template_id] == "remaining"
    }
    failures, rendered = scan_catalog_grammar(
        templates,
        decorate_slots=getattr(private_support, "add_grammar_slots", None),
        large_c_limits=limits,
    )
    assert rendered >= len(templates) * 12**3
    framework.assert_private_isolation(Path(framework.__file__).resolve().parents[2])
    if failures:
        pytest.fail("Private catalog grammar regression; inspect the local audit", pytrace=False)


def test_private_grammar_noun_vocabulary_is_complete():
    """Keep private noun decoration covered without exposing words in failures."""
    import ast
    import importlib.util

    if importlib.util.find_spec("tinymath.data.param.private_support") is None:
        pytest.skip("Private source is unavailable locally")
    from tinymath.data.param import private_support

    module = ast.parse(Path(private_support.__file__).read_text())
    helper = next(
        node
        for node in module.body
        if isinstance(node, ast.FunctionDef) and node.name == "add_grammar_slots"
    )
    loops = [node for node in helper.body if isinstance(node, ast.For)]
    if len(loops) != 1:
        pytest.fail("Update noun-decoration coverage discovery", pytrace=False)
    nouns = {noun for _, noun in ast.literal_eval(loops[0].iter)}
    if not nouns <= COUNT_NOUNS:
        pytest.fail("Grammar noun vocabulary is incomplete", pytrace=False)


def test_review_manifest_serialization_is_canonical():
    from tinymath.data.param.review_manifest import canonical_bytes

    assert canonical_bytes({"b": 2, "a": 1}) == b'{"a":1,"b":2}'
    assert canonical_bytes({"a": 1, "b": 2}) == canonical_bytes({"b": 2, "a": 1})


def test_review_manifest_rejects_nonfinite_values():
    from tinymath.data.param.review_manifest import canonical_bytes

    with pytest.raises(ValueError):
        canonical_bytes({"value": float("nan")})


def test_review_manifest_reads_actual_cli_literals(tmp_path):
    from tinymath.data.param.review_manifest import read_cli_settings

    path = tmp_path / "scripts/make_param_set.py"
    path.parent.mkdir()
    source = """def main(seed):
    dev_rows = generate(dev, 5, seed, 'dev')
    test_rows = generate(test, 6, seed, 'test')
    selected = random.Random(seed).sample(rows, 20)
"""
    path.write_text(source)
    settings = read_cli_settings(tmp_path, 0)
    assert (settings.dev_count, settings.test_count, settings.sample_size) == (5, 6, 20)
    assert (settings.seed_base, settings.sampling_seed) == (0, 0)
    path.write_text(source.replace("dev, 5,", "dev, 6,"))
    assert read_cli_settings(tmp_path, 0).dev_count == 6


@pytest.fixture
def v2_review_fixture(tmp_path):
    import shutil

    from tinymath.data.param import review_manifest as binding

    root = tmp_path
    # A full live pipeline with synthetic catalogs; no private benchmark text.
    for name in (
        "scripts/make_param_set.py",
        "src/tinymath/utils/config.py",
        "src/tinymath/utils/io.py",
        "src/tinymath/utils/manifest.py",
    ):
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    private = root / "src/tinymath/data/param"
    private.mkdir(parents=True)
    (private / "private_support.py").write_text("# Synthetic source fixture\n")
    topics = sorted(TOPICS)
    for split, subset in (("dev", [topics[i % 6] for i in range(10)]),
                          ("test", [topics[i % 6] for i in range(34)])):
        directory = private / f"templates_{split}"
        directory.mkdir()
        source = "# HUMAN-REVIEW REQUIRED\nfrom fractions import Fraction\n"
        source += (
            "from tinymath.data.param.framework import Template\n"
            "def draft(identifier, topic, kind, text):\n"
            "    return Template(identifier, topic, 1, text, "
            "lambda rng: {\"n\": rng.randint(2, 100000)}, "
            "lambda s: Fraction(s[\"n\"]), lambda s: Fraction(s[\"n\"]))\n"
            "TEMPLATES = [\n"
        )
        for index, topic in enumerate(subset):
            source += (
                f'draft("{split}_fixture_{index}", "{topic}", "prod", '
                f'"Synthetic {split} group {index}: {{n}}?"),\n'
            )
        (directory / "catalog.py").write_text(source + "]\n")
    settings = binding.read_cli_settings(root, 0)
    _, _, rows = binding.population(private, settings)
    import random

    selected = random.Random(0).sample(rows, 20)
    selected_ids = {r["id"] for r in selected}
    extra = next(r for r in rows if r["id"] not in selected_ids)
    packet = root / "data/param/review/fixture"
    packet.mkdir(parents=True)
    (packet / "twenty_questions.csv").write_bytes(binding.sheet_bytes(selected))
    (packet / "supplementary_NON_RANDOM.csv").write_bytes(binding.sheet_bytes([extra]))
    doc = binding.complete_manifest(root, packet, private_root=private)
    return root, packet, doc, binding


def test_v2_live_verifier_accepts_complete_synthetic_packet(v2_review_fixture):
    root, packet, _, binding = v2_review_fixture
    binding.verify_review_manifest(root, packet / "review_manifest.json")


@pytest.mark.parametrize(
    "tamper",
    [
        "schema",
        "noncanonical",
        "status",
        "pending",
        "null_hash",
        "null_path",
        "count",
        "seed",
        "sample_size",
        "source_hash",
        "selected_id",
        "commands",
        "python_version",
        "implementation",
        "population",
        "escape",
        "symlink",
        "sheet_byte",
        "sheet_row",
        "columns",
        "labeler",
        "random_order",
        "question",
    ],
    ids=[f"tamper-{i:02d}" for i in range(23)],
)
def test_v2_verifier_refuses_every_binding_tamper(v2_review_fixture, tamper):
    import csv
    import io

    root, packet, doc, binding = v2_review_fixture
    manifest = packet / "review_manifest.json"
    file = packet / "twenty_questions.csv"
    if tamper == "schema":
        doc["schema_version"] = 3
    elif tamper == "status":
        doc["status"] = "pending"
    elif tamper == "pending":
        doc["exports"]["status"] = "pending"
    elif tamper == "null_hash":
        doc["exports"]["sheets"]["random"]["sha256"] = None
    elif tamper == "null_path":
        doc["exports"]["sheets"]["random"]["relative_path"] = None
    elif tamper == "count":
        doc["settings"]["dev_count"] += 1
    elif tamper == "seed":
        doc["settings"]["seed_base"] = 1
    elif tamper == "sample_size":
        doc["settings"]["sample_size"] = 19
    elif tamper == "source_hash":
        doc["sources_sha256"]["scripts/make_param_set.py"] = "0" * 64
    elif tamper == "selected_id":
        doc["selected_h15_ids"][0] = "synthetic_unlisted"
    elif tamper == "commands":
        doc["commands"]["packet_generation"][0] = "other-python"
    elif tamper == "python_version":
        doc["runtime"]["python_version"] = "0.0.0"
    elif tamper == "implementation":
        doc["runtime"]["implementation"] = "other"
    elif tamper == "population":
        doc["population"]["dev_instances"] += 1
    elif tamper == "escape":
        doc["exports"]["sheets"]["random"]["relative_path"] = "../elsewhere.csv"
    elif tamper == "symlink":
        other = packet / "original.csv"
        file.rename(other)
        try:
            file.symlink_to(other)
        except OSError as error:
            if os.name == "nt" and (
                getattr(error, "winerror", None) == 1314 or error.errno in (1, 13)
            ):
                pytest.skip("Windows symlink creation privilege is unavailable")
            raise
    elif tamper == "sheet_byte":
        file.write_bytes(file.read_bytes() + b" ")
    elif tamper == "sheet_row":
        doc["exports"]["sheets"]["random"]["rows"] += 1
    elif tamper in ("columns", "labeler", "random_order", "question"):
        rows = list(csv.DictReader(io.StringIO(file.read_text(), newline="")))
        if tamper == "labeler":
            rows[0]["labeler_1_answer"] = "synthetic answer"
        elif tamper == "random_order":
            rows.reverse()
        elif tamper == "question":
            rows[0]["question"] = "Changed synthetic content."
        buffer = io.StringIO(newline="")
        fields = binding.COLUMNS + (["unexpected"] if tamper == "columns" else [])
        writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator="\r\n")
        writer.writeheader()
        writer.writerows(rows)
        file.write_bytes(buffer.getvalue().encode())
        doc["exports"]["sheets"]["random"]["sha256"] = binding.sha256(file)
    encoded = binding.canonical_bytes(doc)
    if tamper == "noncanonical":
        encoded = json.dumps(doc, sort_keys=False, indent=2).encode()
    manifest.write_bytes(encoded)
    with pytest.raises(binding.ReviewRefused):
        binding.verify_review_manifest(root, manifest)


def test_v2_platform_information_is_not_strict(v2_review_fixture):
    root, packet, doc, binding = v2_review_fixture
    doc["platform_info"] = {"platform": "informational-only", "machine": "different"}
    (packet / "review_manifest.json").write_bytes(binding.canonical_bytes(doc))
    binding.verify_review_manifest(root, packet / "review_manifest.json")


def test_v2_require_review_retains_human_digest_gate(v2_review_fixture):
    root, packet, doc, binding = v2_review_fixture
    manifest = packet / "review_manifest.json"
    state = root / "state/tasks/H15.yaml"
    state.parent.mkdir(parents=True)
    state.write_text(yaml.safe_dump({"status": "done", "evidence": "not the digest"}))
    with pytest.raises(PermissionError):
        cli_module().require_review(root, manifest, [], 0)
    state.write_text(yaml.safe_dump({"status": "done", "evidence": binding.sha256(manifest)}))
    cli_module().require_review(root, manifest, [], 0)
    doc["settings"]["test_count"] = 7
    manifest.write_bytes(binding.canonical_bytes(doc))
    state.write_text(yaml.safe_dump({"status": "done", "evidence": binding.sha256(manifest)}))
    with pytest.raises(binding.ReviewRefused):
        cli_module().require_review(root, manifest, [], 0)


def test_local_completed_private_review_packet_if_available():
    from tinymath.data.param.review_manifest import verify_review_manifest

    packet = ROOT / "data/param/review/h15/review_manifest.json"
    if not packet.exists():
        pytest.skip("Local review packet is not generated yet")
    verify_review_manifest(ROOT, packet)


def test_documented_relative_review_packet_cli(v2_review_fixture):
    import subprocess
    import sys

    root, _, _, binding = v2_review_fixture
    relative = Path("data/param/review/relative_cli")
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
    result = subprocess.run(
        [
            sys.executable,
            "scripts/make_param_set.py",
            "--seed",
            "0",
            "--review-packet",
            relative.as_posix(),
        ],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
    )
    if result.returncode:
        pytest.fail("Documented relative packet command failed", pytrace=False)
    binding.verify_review_manifest(root, root / relative / "review_manifest.json")
    assert {p.name for p in (root / relative).iterdir()} == {
        "review_manifest.json",
        "twenty_questions.csv",
        "supplementary_NON_RANDOM.csv",
    }


def test_packet_path_rejected_before_any_write(tmp_path):
    from tinymath.data.param.review_manifest import ReviewRefused

    cli = cli_module()
    cli.ROOT = tmp_path
    with pytest.raises(ReviewRefused):
        cli.review_packet(Path("../outside"), [], [], [], [], 0)
    assert not (tmp_path.parent / "outside").exists()


def test_relative_and_absolute_packet_paths_normalize_identically(tmp_path):
    from tinymath.data.param.review_manifest import normalize_packet_directory

    relative = Path("data/param/review/check")
    assert normalize_packet_directory(tmp_path, relative) == tmp_path / relative
    assert normalize_packet_directory(tmp_path, tmp_path / relative) == tmp_path / relative
