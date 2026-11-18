"""Synthetic OMI-2 provenance and validation-exclusion regression checks."""

import io
import json
import os
from collections import Counter
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from tinymath.data import omi2
from tinymath.data.splits import normalize
from tinymath.utils.io import read_jsonl, sha256_file


def candidate(source, problem, expected="11", solution=r"Working \boxed{99}"):
    return {
        "problem_source": source, "problem": problem,
        "expected_answer": expected, "generated_solution": solution,
    }


@pytest.fixture
def inputs(monkeypatch):
    counter = Mock(side_effect=lambda text, **_: len(text))
    monkeypatch.setattr(omi2, "count_tokens", counter)
    train = [{"id": "gsm8k_train_1", "question": "Original 2 plus 3?", "gold_answer": "5"}]
    validation = [{"id": "gsm8k_train_2", "question": "Held out 7?", "gold_answer": "7"}]
    return train, validation, counter


def ingest(rows, inputs):
    train, validation, _ = inputs
    return omi2.ingest_records(
        rows, train, validation, dataset_revision="a" * 40,
        student_revision="b" * 40, subset="train_1M", shard="data/synthetic.parquet",
    )


def test_both_sources_exclude_validation_and_keep_correct_provenance(inputs):
    rows = [
        candidate("gsm8k", "Original 2 plus 3?", expected="release value"),
        candidate("gsm8k", " HELD OUT 7! "),
        candidate("augmented_gsm8k", "held\nout\t7"),
        candidate("augmented_gsm8k", "New synthetic question?"),
        candidate("math", "Other task"),
        candidate("gsm8k", "Unmatched original?"),
        candidate("gsm8k", "Original 2 plus 3?", solution=r"Other working \boxed{5}"),
    ]
    pool, stats = ingest(rows, inputs)
    assert len(pool) == 3
    heldout = {normalize(row["question"]) for row in inputs[1]}
    assert all(normalize(row["problem"]) not in heldout for row in pool)
    assert pool[0]["gold_answer"] == "5"
    assert pool[0]["meta"]["expected_answer"] == "release value"
    assert pool[0]["meta"]["gold_kind"] == "gold"
    assert pool[1]["gold_answer"] == "11"
    assert pool[1]["meta"]["gold_kind"] == "voted"
    assert pool[0]["problem_id"] == pool[2]["problem_id"] == "gsm8k_train_1"
    assert len({row["id"] for row in pool}) == 3
    assert all(row["final_answer"] == "" and row["verified"] is False for row in pool)
    assert stats["rows_examined"] == 7
    assert stats["excluded_non_gsm8k"] == 1
    assert stats["removed_validation_rows"] == 2
    assert stats["removed_unique_validation_questions"] == 1
    assert stats["removed_validation_counts"] == {"augmented_gsm8k": 1, "gsm8k": 1}
    assert stats["removed_unmatched_original_rows"] == 1
    assert stats["kept_gold_kind_counts"] == {"gold": 2, "voted": 1}
    assert stats["kept_problem_source_counts"] == {"augmented_gsm8k": 1, "gsm8k": 2}
    assert stats["unique_kept_problems"] == 2
    for row in pool:
        assert set(row) == {
            "id", "source", "problem_id", "problem", "solution", "final_answer", "gold_answer",
            "verified", "n_completion_tokens", "meta",
        }
        assert row["source"] == "omi2"
        assert row["n_completion_tokens"] == len(row["solution"])
    assert all(call.kwargs == {"revision": "b" * 40} for call in inputs[2].call_args_list)


def test_augmented_answer_stays_voted_even_when_question_matches_train(inputs):
    pool, _ = ingest([candidate("augmented_gsm8k", "Original 2 plus 3?")], inputs)
    assert pool[0]["meta"]["gold_kind"] == "voted"
    assert pool[0]["gold_answer"] == "11"
    assert pool[0]["problem_id"] == "gsm8k_train_1"


def test_unmatched_original_is_removed_instead_of_relabeling_expected_answer(inputs):
    pool, stats = ingest([candidate("gsm8k", "Missing original?")], inputs)
    assert pool == []
    assert stats["removed_unmatched_original_rows"] == 1
    assert stats["kept_gold_kind_counts"] == {"gold": 0, "voted": 0}


def test_identity_and_statistics_are_deterministic(inputs):
    rows = [candidate("augmented_gsm8k", "A new 12-question?")]
    assert ingest(rows, inputs) == ingest(iter(rows), inputs)


@pytest.mark.parametrize("field,value", [
    ("problem", ""), ("generated_solution", None), ("expected_answer", 11),
    ("expected_answer", " "), ("problem_source", None),
])
def test_malformed_selected_rows_fail_explicitly(inputs, field, value):
    row = candidate("augmented_gsm8k", "Synthetic?")
    row[field] = value
    with pytest.raises(ValueError, match=field):
        ingest([row], inputs)


def test_ambiguous_training_gold_is_rejected(inputs):
    train, _, _ = inputs
    train.append({"id": "other", "question": "ORIGINAL 2 PLUS 3!", "gold_answer": "6"})
    with pytest.raises(ValueError, match="Ambiguous"):
        ingest([], inputs)


@pytest.mark.parametrize("subset,limit", [("unknown", 10), ("train_1M", 0)])
def test_invalid_discovery_configuration_is_rejected_before_io(subset, limit):
    with pytest.raises(ValueError):
        omi2.discover(subset=subset, max_rows=limit)


def test_discovery_report_labels_prefix_and_exports_only_examined_rows(tmp_path, monkeypatch):
    huggingface_hub = pytest.importorskip("huggingface_hub")
    parquet = pytest.importorskip("pyarrow.parquet")

    monkeypatch.setenv("TINYMATH_ROOT", str(tmp_path))
    train = [{"id": f"train_{i}", "question": f"Original {i}?", "gold_answer": "5"}
             for i in range(6973)]
    val = [{"id": f"val_{i}", "question": f"Validation {i}?"} for i in range(500)]
    reader = Mock(side_effect=lambda name: {"gsm8k_train": train, "gsm8k_val": val}[name])
    monkeypatch.setattr(omi2, "load_split", reader)
    monkeypatch.setattr(omi2, "load_yaml", lambda _: {
        "datasets": {"omi2": {"id": omi2.DATASET_ID, "sha": "a" * 40}},
        "models": {"student": {"id": omi2.STUDENT_ID, "sha": "b" * 40}},
    })
    monkeypatch.setattr(omi2, "get_student_tokenizer", Mock())
    monkeypatch.setattr(omi2, "count_tokens", lambda text, **_: len(text))
    info = SimpleNamespace(sha="a" * 40, siblings=[
        SimpleNamespace(rfilename=f"data/train_1M-{i:05d}-of-00003.parquet") for i in range(3)
    ])
    monkeypatch.setattr(
        huggingface_hub, "HfApi", lambda: Mock(dataset_info=Mock(return_value=info)),
    )
    rows = [candidate("gsm8k", "Original 0?"), candidate("augmented_gsm8k", "New?"),
            candidate("math", "Ignored beyond prefix")]
    table = SimpleNamespace(
        schema_arrow=[SimpleNamespace(name=name, type="string") for name in omi2.COLUMNS],
        metadata=SimpleNamespace(num_rows=333334),
        iter_batches=lambda **_: iter([SimpleNamespace(to_pylist=lambda: rows)]),
    )
    monkeypatch.setattr(parquet, "ParquetFile", lambda _: table)
    monkeypatch.setattr(omi2, "RemoteParquet", lambda _: nullcontext())
    report = omi2.discover(max_rows=2)
    assert [call.args[0] for call in reader.call_args_list] == ["gsm8k_train", "gsm8k_val"]
    assert report["rows_examined"] == report["export"]["rows"] == 2
    assert report["scope"]["kind"] == "discovery_prefix"
    assert report["scope"]["complete_subset"] is False
    assert report["scope"]["final_D9_sample"] is False
    assert report["scope"]["subset_shards"] == 3
    assert report["scope"]["shard"] == "data/train_1M-00000-of-00003.parquet"
    assert json.loads((tmp_path / "reports/omi2_stats.json").read_text()) == report


def test_remote_reads_are_bounded_and_retry_timeouts(monkeypatch):
    reader = omi2.RemoteParquet.__new__(omi2.RemoteParquet)
    reader.position = 2
    reader.size = 10
    monkeypatch.setattr(reader, "_CHUNK_BYTES", 3)
    request = Mock(side_effect=[TimeoutError(), io.BytesIO(b"234"), io.BytesIO(b"567"),
                                io.BytesIO(b"8")])
    monkeypatch.setattr(reader, "request", request)
    assert reader.read(7) == b"2345678"
    assert reader.tell() == 9
    assert [call.args[0] for call in request.call_args_list] == [
        "bytes=2-4", "bytes=2-4", "bytes=5-7", "bytes=8-8",
    ]


def test_failed_remote_read_preserves_position(monkeypatch):
    reader = omi2.RemoteParquet.__new__(omi2.RemoteParquet)
    reader.position = 2
    reader.size = 10
    request = Mock(side_effect=TimeoutError())
    monkeypatch.setattr(reader, "request", request)
    with pytest.raises(TimeoutError):
        reader.read(7)
    assert reader.tell() == 2
    assert request.call_count == 3


@pytest.mark.skipif(
    os.environ.get("TINYMATH_OMI2_ACCEPTANCE") != "1",
    reason="requires the local pinned OMI-2 discovery export",
)
def test_real_discovery_has_no_validation_and_preserves_gold_provenance():
    root = Path(__file__).resolve().parents[2]
    report = json.loads((root / "reports/omi2_stats.json").read_text())
    path = root / report["export"]["path"]
    rows = list(read_jsonl(path))
    heldout = {normalize(row["question"]) for row in omi2.load_split("gsm8k_val")}
    train = {row["id"]: row for row in omi2.load_split("gsm8k_train")}
    tokenizer = omi2.get_student_tokenizer(report["student_revision"])
    assert len(rows) == report["kept_rows"] == report["export"]["rows"]
    assert len({row["id"] for row in rows}) == len(rows)
    assert all(normalize(row["problem"]) not in heldout for row in rows)
    total_tokens = 0
    for row in rows:
        assert row["verified"] is False and row["final_answer"] == ""
        assert row["meta"]["dataset_revision"] == report["dataset_revision"]
        assert row["meta"]["source_shard"] == report["scope"]["shard"]
        assert row["meta"]["source_row"] < report["rows_examined"]
        if row["meta"]["gold_kind"] == "gold":
            original = train[row["problem_id"]]
            assert row["meta"]["problem_source"] == "gsm8k"
            assert row["gold_answer"] == original["gold_answer"]
            assert normalize(row["problem"]) == normalize(original["question"])
        else:
            assert row["meta"]["gold_kind"] == "voted"
            assert row["meta"]["problem_source"] == "augmented_gsm8k"
            assert row["gold_answer"] == row["meta"]["expected_answer"]
        tokens = len(tokenizer.encode(row["solution"], add_special_tokens=False))
        assert tokens == row["n_completion_tokens"]
        total_tokens += tokens
    assert Counter(row["meta"]["problem_source"] for row in rows) == (
        report["kept_problem_source_counts"]
    )
    assert Counter(row["meta"]["gold_kind"] for row in rows) == report["kept_gold_kind_counts"]
    assert report["rows_examined"] == sum(report["observed_problem_source_counts"].values())
    assert sum(report["gsm8k_candidate_counts"].values()) == (
        len(rows) + report["removed_validation_rows"] + report["removed_unmatched_original_rows"]
    )
    assert total_tokens == report["total_completion_tokens"]
    assert sha256_file(path) == report["export"]["sha256"]
    assert report["scope"]["kind"] == "discovery_prefix"
    assert report["scope"]["complete_subset"] is False
    assert report["scope"]["final_D9_sample"] is False
