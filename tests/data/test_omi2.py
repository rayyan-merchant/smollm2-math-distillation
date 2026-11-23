"""Synthetic ingestion checks: no held-out files, network, scorer or model."""

import json
import sys
from types import SimpleNamespace

import pytest

from tinymath.data.omi2 import DATASET_ID, ingest_rows, main, stream_rows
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

    monkeypatch.setitem(sys.modules, "datasets", SimpleNamespace(load_dataset=load))
    assert len(list(stream_rows(PIN, "train_1M", 2))) == 2
    assert calls == [((DATASET_ID,), {"revision": PIN, "split": "train_1M",
                                     "streaming": True})]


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
