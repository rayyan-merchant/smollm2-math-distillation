"""Conversion and export checks using synthetic training examples."""

import json
import os
import re
from pathlib import Path
from unittest.mock import Mock

import pytest

from tinymath.data import gsm8k_convert as convert
from tinymath.utils.io import read_jsonl, sha256_file


@pytest.mark.parametrize("answer", ["5", "-18", "0", "0.50", "1,000", "12345678901234567890"])
def test_plain_conversion_preserves_reasoning_and_final_value(answer):
    original = f"First <<2+3=5>>5\nSecond line\n#### {answer}\n"
    assert convert.convert_solution(original) == (
        f"First 5\nSecond line\nThe final answer is \\boxed{{{answer}}}.\n"
    )


def test_annotated_conversion_keeps_all_calculator_spans():
    original = "First <<2+3=5>>5\nSecond <<5*2=10>>10\n#### 10"
    assert convert.convert_solution_annotated(original) == (
        "First <<2+3=5>>5\nSecond <<5*2=10>>10\nThe final answer is \\boxed{10}."
    )


@pytest.mark.parametrize("converter", [
    convert.convert_solution, convert.convert_solution_annotated,
])
def test_conversion_preserves_crlf_and_blank_lines(converter):
    assert converter("Reason\r\n\r\n  #### 5  \r\n\r\n") == (
        "Reason\r\n\r\nThe final answer is \\boxed{5}.\r\n\r\n"
    )


@pytest.mark.parametrize("solution", [
    "", "Reason without a final marker", "#### ", "#### 1\n#### 2",
    "#### 1\nMore reasoning", "#### {1}",
])
def test_invalid_final_markers_are_rejected(solution):
    with pytest.raises(ValueError):
        convert.convert_solution(solution)


def test_nonstring_solution_is_rejected():
    with pytest.raises(TypeError):
        convert.convert_solution(None)


@pytest.fixture
def training(monkeypatch):
    rows = [
        {"id": "gsm8k_train_1", "question": "Synthetic sum?",
         "solution": "2+3=<<2+3=5>>5", "gold_answer": "5"},
        {"id": "gsm8k_train_2", "question": "Synthetic negative?",
         "solution": "Subtract\n18-36=<<18-36=-18>>-18", "gold_answer": "-18"},
    ]
    reader = Mock(return_value=rows)
    monkeypatch.setattr(convert, "load_split", reader)
    monkeypatch.setattr(convert, "TRAIN_ROWS", 2)
    monkeypatch.setattr(convert, "load_yaml", lambda _: {
        "models": {"student": {"id": convert.STUDENT_ID, "sha": "a" * 40}},
        "datasets": {"gsm8k": {"sha": "b" * 40}},
    })
    tokenizer = Mock()
    counter = Mock(side_effect=lambda text, **_: len(text))
    monkeypatch.setattr(convert, "get_student_tokenizer", tokenizer)
    monkeypatch.setattr(convert, "count_tokens", counter)
    return rows, reader, tokenizer, counter


def test_exports_use_only_train_and_match_schema_gold_and_manifest(tmp_path, training):
    rows, reader, tokenizer, counter = training
    output = tmp_path / "pools"
    manifest = tmp_path / "report.json"
    report = convert.build_human_exports(output, manifest)
    reader.assert_called_once_with("gsm8k_train")
    tokenizer.assert_called_once_with("a" * 40)
    assert all(call.kwargs == {"revision": "a" * 40} for call in counter.call_args_list)
    for name in ("human_train.jsonl", "human_train_annotated.jsonl"):
        exported = list(read_jsonl(output / name))
        for row, source in zip(exported, rows, strict=True):
            assert set(row) == {
                "id", "source", "problem_id", "problem", "solution", "final_answer",
                "gold_answer", "verified", "n_completion_tokens", "meta",
            }
            assert row["source"] == "human"
            assert row["problem_id"] == source["id"]
            assert row["problem"] == source["question"]
            assert row["final_answer"] == row["gold_answer"] == source["gold_answer"]
            assert row["verified"] is False
            assert row["n_completion_tokens"] == len(row["solution"])
            assert ("<<" in row["solution"]) == row["meta"]["annotated"]
    assert json.loads(manifest.read_text()) == report
    assert len(report["files"]) == 2
    for record in report["files"]:
        assert record["rows"] == 2
        assert record["sha256"] == sha256_file(output / record["path"])
    first = {path.name: path.read_bytes() for path in output.iterdir()}
    convert.build_human_exports(output, manifest)
    assert first == {path.name: path.read_bytes() for path in output.iterdir()}


def test_bad_row_count_fails_before_tokenizer_or_writes(tmp_path, training, monkeypatch):
    _, _, tokenizer, _ = training
    monkeypatch.setattr(convert, "TRAIN_ROWS", 6973)
    with pytest.raises(ValueError, match="expected 6973"):
        convert.build_human_exports(tmp_path / "pools", tmp_path / "report.json")
    tokenizer.assert_not_called()
    assert not (tmp_path / "pools").exists()


def test_invalid_conversion_preserves_previous_exports(tmp_path, training):
    rows, _, _, _ = training
    output = tmp_path / "pools"
    manifest = tmp_path / "report.json"
    convert.build_human_exports(output, manifest)
    previous = {path.name: path.read_bytes() for path in output.iterdir()}
    previous_manifest = manifest.read_bytes()
    rows[0]["solution"] = "Unclosed <<calculator span"
    with pytest.raises(ValueError, match="unclosed calculator"):
        convert.build_human_exports(output, manifest)
    assert previous == {path.name: path.read_bytes() for path in output.iterdir()}
    assert manifest.read_bytes() == previous_manifest


@pytest.mark.skipif(
    os.environ.get("TINYMATH_HUMAN_ACCEPTANCE") != "1",
    reason="requires local human exports and the pinned student tokenizer",
)
def test_real_training_exports_match_every_gold_and_token_count():
    root = Path(__file__).resolve().parents[2]
    source = convert.load_split("gsm8k_train")
    assert len(source) == 6973
    report = json.loads(
        (root / "reports/pools/human_conversion_manifest.json").read_text()
    )
    tokenizer = convert.get_student_tokenizer(report["student_revision"])
    for name in ("human_train.jsonl", "human_train_annotated.jsonl"):
        path = root / "data/pools" / name
        rows = list(read_jsonl(path))
        assert len(rows) == len({row["id"] for row in rows}) == 6973
        total_tokens = 0
        for record, original in zip(rows, source, strict=True):
            assert record["problem_id"] == original["id"]
            assert record["problem"] == original["question"]
            answer = record["solution"].rsplit(r"\boxed{", 1)[1].split("}", 1)[0]
            assert answer == record["final_answer"] == original["gold_answer"]
            assert record["gold_answer"] == original["gold_answer"]
            if record["meta"]["annotated"]:
                assert re.findall(r"<<[^>]*>>", record["solution"]) == re.findall(
                    r"<<[^>]*>>", original["solution"],
                )
            else:
                assert "<<" not in record["solution"]
            actual_tokens = len(tokenizer.encode(record["solution"], add_special_tokens=False))
            assert record["n_completion_tokens"] == actual_tokens
            total_tokens += actual_tokens
        assert total_tokens == report["counts"][name]["total_completion_tokens"]
        manifest_entry = next(item for item in report["files"] if item["path"] == name)
        assert manifest_entry["sha256"] == sha256_file(path)
        assert manifest_entry["size"] == path.stat().st_size
