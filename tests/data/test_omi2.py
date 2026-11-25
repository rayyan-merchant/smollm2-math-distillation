"""Synthetic ingestion checks: no held-out files, network, scorer or model."""

import hashlib
import json
import subprocess
import sys
from types import SimpleNamespace

import pytest

from tinymath.data import omi2
from tinymath.data.omi2 import DATASET_ID, audit_coverage, ingest_rows, main, stream_rows
from tinymath.utils.io import read_jsonl

PIN = "a" * 40
TRAIN = [{"id": "gsm8k_train_1", "question": "How many apples?", "gold_answer": "3"}]
VAL = [{"id": "gsm8k_train_2", "question": "How many pears?", "gold_answer": "4"}]


def row(source="gsm8k", problem="How many apples?"):
    return {"problem_source": source, "problem": problem,
            "generated_solution": "Three apples.", "expected_answer": "3"}


def ingest(rows, **kwargs):
    return ingest_rows(rows, training=TRAIN, validation=VAL, revision=PIN,
                       split="train_1M", token_count=lambda _: 7, **kwargs)


def test_map_schema_and_gold_vs_voted_provenance():
    records, report = ingest([row(), row("augmented_gsm8k", "A new problem?")])
    assert records[0]["problem_id"] == TRAIN[0]["id"]
    assert records[0]["gold_answer"] == "3"
    assert records[0]["meta"]["gold_kind"] == "gold"
    assert records[1]["meta"]["gold_kind"] == "voted"
    assert records[1]["meta"]["expected_answer"] == "3"
    assert records[1]["problem_id"].startswith("omi2_augmented_")
    for record in records:
        assert record["source"] == "omi2"
        assert record["verified"] is False
        assert record["final_answer"] == ""
        assert record["n_completion_tokens"] == 7
    assert report["kept_by_gold_kind"] == {"gold": 1, "voted": 1}
    assert report["preview_only"] is True
    assert report["total_completion_tokens"] == 14


@pytest.mark.parametrize("source", ["gsm8k", "augmented_gsm8k"])
def test_remove_every_validation_variant_before_tokenization(source):
    records, report = ingest([row(source, "HOW_many pears!!!"), row()])
    assert len(records) == 1
    assert report["removed"]["validation_overlap"] == 1
    assert report["validation_overlaps_remaining"] == 0
    assert report["input_rows"] == 2


def test_source_counts_include_rejected_math_rows():
    records, report = ingest([row("math"), row("augmented_math"), row()])
    assert len(records) == 1
    assert report["removed"] == {"non_gsm8k": 2}
    assert report["input_by_problem_source"] == {"math": 1, "augmented_math": 1, "gsm8k": 1}


def test_excluded_math_does_not_require_a_nonempty_reference():
    item = row("augmented_math")
    item["expected_answer"] = ""
    records, report = ingest([item, row()])
    assert len(records) == 1
    assert report["removed"] == {"non_gsm8k": 1}


@pytest.mark.parametrize("field", ["problem", "generated_solution", "expected_answer",
                                  "problem_source"])
@pytest.mark.parametrize("value", [None, "", "   ", 42])
def test_malformed_rows_fail_closed(field, value):
    item = row()
    item[field] = value
    with pytest.raises(ValueError, match="missing/empty"):
        ingest([item])


def test_unknown_source_and_unmapped_original_fail_closed():
    with pytest.raises(ValueError, match="undiscovered"):
        ingest([row("other_gsm8k")])
    with pytest.raises(ValueError, match="absent from train"):
        ingest([row(problem="Unrecognized original")])


def test_same_question_has_shared_problem_id_but_distinct_solution_ids():
    first, report = ingest([row(), row()])
    second, repeat = ingest([row(), row()])
    assert first == second and report == repeat
    assert first[0]["id"] != first[1]["id"]
    assert first[0]["problem_id"] == first[1]["problem_id"]


@pytest.mark.parametrize("pin,split,limit", [("main", "train_1M", 2),
                                           (PIN, "unknown", 2), (PIN, "train", 0)])
def test_invalid_stream_inputs_refuse_before_dataset_import(pin, split, limit):
    with pytest.raises(ValueError):
        stream_rows(pin, split, limit)


def test_stream_is_revision_pinned_and_bounded(monkeypatch):
    calls = []

    def load(*args, **kwargs):
        calls.append((args, kwargs))
        return iter([row()] * 3)

    monkeypatch.setattr(omi2, "_parquet_rows", load)
    assert len(list(stream_rows(PIN, "train_1M", 2))) == 2
    assert calls == [((PIN, "train_1M", 2, None), {})]


def test_bounded_stream_closes_underlying_reader_without_overread(monkeypatch):
    events = []

    def reader():
        try:
            for index in range(3):
                events.append(index)
                yield row()
        finally:
            events.append("closed")

    retained_reader = reader()
    monkeypatch.setattr(omi2, "_parquet_rows", lambda *args: retained_reader)
    assert len(list(stream_rows(PIN, "train_1M", 2))) == 2
    assert events == [0, 1, "closed"]


def test_early_close_releases_underlying_reader(monkeypatch):
    closed = []

    def reader(*args):
        try:
            yield row()
            yield row()
        finally:
            closed.append(True)

    monkeypatch.setattr(omi2, "_parquet_rows", reader)
    stream = stream_rows(PIN, "train_1M", 2)
    next(stream)
    stream.close()
    assert closed == [True]


def test_coverage_counts_solutions_and_unique_questions_separately():
    data = [row()] * 5 + [row("gsm8k", "HOW_many pears!")]
    data += [row("augmented_gsm8k", "New question?")] * 3 + [row("math")]
    report = audit_coverage(data, training=TRAIN, validation=VAL)
    assert report["input_rows"] == 10
    assert report["validation_removed_by_source"] == {"gsm8k": 1}
    assert report["available_before_quality_filters"] == {
        "gsm8k": {"rows": 5, "unique_problems": 1, "rows_after_two_per_problem_cap": 2},
        "augmented_gsm8k": {
            "rows": 3, "unique_problems": 1, "rows_after_two_per_problem_cap": 2,
        },
    }


def test_parquet_backend_is_pinned_synchronous_and_closes_resources(monkeypatch):
    events = []

    class Resource:
        schema_arrow = SimpleNamespace(names=list(omi2.FIELDS))

        def __enter__(self):
            return self

        def __exit__(self, *args):
            events.append("resource_closed")

        def iter_batches(self, **kwargs):
            assert kwargs == {"batch_size": 2, "columns": None, "use_threads": False}
            try:
                yield SimpleNamespace(to_pylist=lambda: [row(), row()])
                pytest.fail("reader must not fetch the next batch")
            finally:
                events.append("batches_closed")

    def files(repo, **kwargs):
        assert repo == DATASET_ID
        assert kwargs == {"repo_type": "dataset", "revision": PIN}
        return ["data/train-00000.parquet", "data/train_1M-00000.parquet"]

    def open_file(path, mode):
        assert path == f"datasets/{DATASET_ID}@{PIN}/data/train_1M-00000.parquet"
        assert mode == "rb"
        return Resource()

    def parquet(source, **kwargs):
        assert kwargs == {"pre_buffer": False}
        return Resource()

    monkeypatch.setitem(sys.modules, "huggingface_hub", SimpleNamespace(
        HfApi=lambda: SimpleNamespace(list_repo_files=files),
        HfFileSystem=lambda: SimpleNamespace(open=open_file),
    ))
    monkeypatch.setitem(sys.modules, "pyarrow.parquet", SimpleNamespace(ParquetFile=parquet))
    assert len(list(stream_rows(PIN, "train_1M", 2))) == 2
    assert events == ["batches_closed", "resource_closed", "resource_closed"]


def test_cli_refuses_overwrite_before_loading_private_inputs(tmp_path, monkeypatch):
    output = tmp_path / "preview.jsonl"
    output.write_text("original")
    monkeypatch.setattr(sys, "argv", ["omi2", "--split", "train_1M", "--limit", "10",
                                      "--out", str(output)])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
    assert output.read_text() == "original"


@pytest.mark.parametrize("count", [0, -1, True, 1.5])
def test_invalid_token_count_rejected(count):
    with pytest.raises(ValueError, match="counter"):
        ingest_rows([row()], training=TRAIN, validation=VAL, revision=PIN,
                    split="train_1M", token_count=lambda _: count)


def test_train_validation_overlap_fails():
    with pytest.raises(ValueError, match="overlap"):
        ingest_rows([], training=TRAIN, validation=TRAIN, revision=PIN,
                    split="train_1M", token_count=lambda _: 7)


def test_cli_exports_preview_with_provenance_and_no_final_sampling(tmp_path, monkeypatch):
    from tinymath.data import omi2

    pins = {"datasets": {"omi2": {"id": DATASET_ID, "sha": PIN}},
            "models": {"student": {"id": omi2.STUDENT_ID, "sha": PIN}}}
    monkeypatch.setattr(omi2, "load_yaml", lambda _: pins)
    loaded = []

    def load(name):
        loaded.append(name)
        return TRAIN if name == "gsm8k_train" else VAL

    monkeypatch.setattr(omi2, "load_split", load)
    monkeypatch.setattr(omi2, "stream_rows", lambda *args: iter([row(), row()]))
    monkeypatch.setattr(omi2, "count_tokens", lambda text, revision: 7)
    monkeypatch.setattr(omi2, "sha256_file", lambda _: "b" * 64)
    output, report = tmp_path / "preview.jsonl", tmp_path / "stats.json"
    monkeypatch.setattr(sys, "argv", ["omi2", "--split", "train_1M", "--limit", "10",
                                      "--out", str(output), "--report", str(report)])
    main()
    assert loaded == ["gsm8k_train", "gsm8k_val"]
    records = list(read_jsonl(output))
    stats = json.loads(report.read_text())
    assert stats["preview_only"] is True
    assert stats["kept_rows"] == len(records) == 2
    assert stats["student_revision"] == PIN
    assert records[0]["meta"]["student_revision"] == PIN
    assert len(stats["provenance_sha256"]) == 4
    with pytest.raises(SystemExit):
        main()


@pytest.mark.parametrize("coverage", [False, True])
def test_cli_closes_stream_on_bad_source_without_writing(tmp_path, monkeypatch, coverage):
    pins = {"datasets": {"omi2": {"id": DATASET_ID, "sha": PIN}},
            "models": {"student": {"id": omi2.STUDENT_ID, "sha": PIN}}}
    monkeypatch.setattr(omi2, "load_yaml", lambda _: pins)
    monkeypatch.setattr(omi2, "load_split", lambda name: TRAIN if name.endswith("train") else VAL)
    closed = []

    def stream(*args, **kwargs):
        try:
            yield row("unknown")
            pytest.fail("must stop on invalid source")
        finally:
            closed.append(True)

    monkeypatch.setattr(omi2, "stream_rows", stream)
    output, report = tmp_path / "out.jsonl", tmp_path / "report.json"
    argv = ["omi2", "--split", "train_1M", "--limit", "10",
            "--out", str(output), "--report", str(report)]
    if coverage:
        argv.append("--coverage-only")
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(ValueError):
        main()
    assert closed == [True]
    assert not output.exists() and not report.exists()


def test_coverage_cli_projects_columns_and_writes_no_candidate_file(tmp_path, monkeypatch):
    pins = {"datasets": {"omi2": {"id": DATASET_ID, "sha": PIN}},
            "models": {"student": {"id": omi2.STUDENT_ID, "sha": PIN}}}
    monkeypatch.setattr(omi2, "load_yaml", lambda _: pins)
    monkeypatch.setattr(omi2, "load_split", lambda name: TRAIN if name.endswith("train") else VAL)
    monkeypatch.setattr(omi2, "sha256_file", lambda _: "b" * 64)

    def stream(*args, **kwargs):
        assert kwargs == {"columns": ["problem", "problem_source"]}
        yield {"problem": TRAIN[0]["question"], "problem_source": "gsm8k"}

    monkeypatch.setattr(omi2, "stream_rows", stream)
    output, report = tmp_path / "out.jsonl", tmp_path / "report.json"
    monkeypatch.setattr(sys, "argv", ["omi2", "--split", "train_1M", "--limit", "10",
                                      "--coverage-only", "--out", str(output),
                                      "--report", str(report)])
    main()
    result = json.loads(report.read_text())
    assert result["coverage_only"] is True
    assert result["available_before_quality_filters"]["gsm8k"]["unique_problems"] == 1
    assert not output.exists()


def policy(**changes):
    value = {"schema_version": 1, "decision": "D9", "decision_merge_commit": "b" * 40,
             "decision_row_sha256": "c" * 64, "dataset_id": DATASET_ID,
             "dataset_revision": PIN, "split": "train_1M", "expected_source_rows": 1000000,
             "allowed_sources": ["gsm8k"], "max_candidates_per_problem": 2,
             "seed": 0, "minimum_available_rows": 1}
    value.update(changes)
    return value


def test_original_only_policy_excludes_augmented_before_answer_validation():
    augmented = row("augmented_gsm8k", "A new question")
    augmented["expected_answer"] = None
    records, report = ingest([row(), augmented], allowed_sources={"gsm8k"})
    assert len(records) == 1 and records[0]["meta"]["gold_kind"] == "gold"
    assert report["removed"] == {"excluded_by_source_policy": 1}


def test_seeded_two_candidate_cap_is_order_invariant_and_not_shortest():
    records, _ = ingest([row()] * 5)
    for index, record in enumerate(records):
        record["n_completion_tokens"] = index + 1
    selected, report = omi2.select_candidates(records, policy())
    reversed_result, repeated = omi2.select_candidates(list(reversed(records)), policy())
    assert selected == reversed_result and report == repeated
    assert [record["meta"]["source_row_index"] for record in selected] == [3, 4]
    assert report["unique_problems"] == 1 and report["selected_rows"] == 2
    assert report["rows_removed_by_candidate_cap"] == 3
    assert report["candidate_count_distribution"] == {2: 1}


def test_all_eligible_candidates_preserved_when_already_under_cap():
    records, _ = ingest([row(), row()])
    selected, report = omi2.select_candidates(records, policy())
    assert selected == records and report["rows_removed_by_candidate_cap"] == 0
    assert "T3.12" in report["export_stage"]


def test_insufficient_original_candidates_stop_without_augmentation():
    records, _ = ingest([row()])
    with pytest.raises(ValueError, match="recorded team revision"):
        omi2.select_candidates(records, policy(minimum_available_rows=2))


@pytest.mark.parametrize("change", [
    {"allowed_sources": ["gsm8k", "augmented_gsm8k"]}, {"split": "train_2M"},
    {"max_candidates_per_problem": 3}, {"seed": True}, {"dataset_revision": "main"},
])
def test_final_policy_refuses_unapproved_values(change):
    with pytest.raises(ValueError):
        omi2.validate_selection_policy(policy(**change))


def test_final_candidates_reject_unapproved_provenance():
    records, _ = ingest([row("augmented_gsm8k", "A new question")])
    with pytest.raises(ValueError, match="approved D9"):
        omi2.select_candidates(records, policy())


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


@pytest.fixture
def approval_repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-b", "main")
    git(root, "config", "user.name", "Synthetic test")
    git(root, "config", "user.email", "synthetic@example.invalid")
    directory = root / "scripts/coord"
    directory.mkdir(parents=True)
    (directory / "check_ready.py").write_text("raise SystemExit(0)\n")
    row_text = (f"| D9 | Choice | Proposal | DECIDED | revision {PIN}, "
                "split train_1M, 100:0 | date | test |")
    (root / "DECISIONS.md").write_text(row_text + "\n")
    git(root, "add", ".")
    git(root, "commit", "-m", "synthetic approved decision")
    commit = git(root, "rev-parse", "HEAD")
    git(root, "update-ref", "refs/remotes/origin/main", commit)
    return root, policy(decision_merge_commit=commit,
                        decision_row_sha256=hashlib.sha256(row_text.encode()).hexdigest())


def test_final_gate_requires_decision_on_main_and_matching_local_value(approval_repo):
    root, selection = approval_repo
    omi2._approved_selection(root, selection)
    with pytest.raises(PermissionError):
        omi2._approved_selection(root, {**selection, "dataset_revision": "f" * 40})
    p = root / "DECISIONS.md"
    p.write_text(p.read_text().replace("DECIDED", "TBD"))
    with pytest.raises(PermissionError):
        omi2._approved_selection(root, selection)


def test_local_decided_edit_cannot_replace_unapproved_main(approval_repo):
    root, selection = approval_repo
    p = root / "DECISIONS.md"
    approved = p.read_text()
    p.write_text(approved.replace("DECIDED", "TBD"))
    git(root, "add", ".")
    git(root, "commit", "-m", "synthetic unapproved main")
    git(root, "update-ref", "refs/remotes/origin/main", git(root, "rev-parse", "HEAD"))
    p.write_text(approved)
    with pytest.raises(PermissionError):
        omi2._approved_selection(root, selection)
    with pytest.raises(PermissionError):
        omi2._approved_selection(root, {**selection, "dataset_revision": "f" * 40})


def test_final_gate_refuses_partial_source_limit(approval_repo):
    root, selection = approval_repo
    with pytest.raises(ValueError, match="1,000,000"):
        omi2._approved_selection(root, {**selection, "expected_source_rows": 10})


@pytest.mark.parametrize("complete", [True, False])
def test_final_cli_exports_only_complete_original_selection(tmp_path, monkeypatch, complete):
    selection = policy(expected_source_rows=3, minimum_available_rows=2)
    pins = {"datasets": {"omi2": {"id": DATASET_ID, "sha": PIN}},
            "models": {"student": {"id": omi2.STUDENT_ID, "sha": PIN}}}
    monkeypatch.setattr(omi2, "load_yaml",
                        lambda path: selection if path.name == "selection.yaml" else pins)
    monkeypatch.setattr(omi2, "_approved_selection", lambda *args: None)
    monkeypatch.setattr(omi2, "load_split", lambda name: TRAIN if name.endswith("train") else VAL)
    monkeypatch.setattr(omi2, "stream_rows", lambda *args: iter([row()] * (3 if complete else 2)))
    monkeypatch.setattr(omi2, "count_tokens", lambda *args, **kwargs: 7)
    monkeypatch.setattr(omi2, "sha256_file", lambda _: "a" * 64)
    out, report = tmp_path / "selected.jsonl", tmp_path / "final.json"
    selection_path = tmp_path / "selection.yaml"
    monkeypatch.setattr(sys, "argv", ["omi2", "--split", "train_1M", "--limit", "3",
                                      "--final", "--selection-config", str(selection_path),
                                      "--out", str(out), "--report", str(report)])
    if not complete:
        with pytest.raises(ValueError, match="fully scanned"):
            main()
        assert not out.exists() and not report.exists()
    else:
        main()
        rows = list(read_jsonl(out))
        final = json.loads(report.read_text())
        assert len(rows) == final["selected_rows"] == 2
        assert final["preview_only"] is False
        assert final["kept_by_problem_source"] == {"gsm8k": 2}
        assert final["kept_by_gold_kind"] == {"gold": 2}
        assert final["validation_overlaps_remaining"] == 0
