"""Synthetic scorer checks plus explicit, gated real-validation acceptance."""

import importlib
import os
import re
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

from tinymath.eval.scorer import (
    Extraction,
    extract_answer,
    gsm8k_gold,
    is_correct,
    normalize_answer,
    score_item,
)


@pytest.mark.parametrize("output,gold,correct", [
    (r"\boxed{1,000}", "1000", True),
    (r"\boxed{$5.00}", "5", True),
    (r"\boxed{5.0}", "5", True),
    (r"\boxed{50%}", "50", True),
    (r"\boxed{50%}", "0.5", False),
    (r"\boxed{25\%}", "25", True),
    (r"\boxed{\frac{1}{2}}", "0.5", True),
    (r"\boxed{-18}", "-18", True),
    (r"\boxed{-18}", "18", False),
    (r"\boxed{18 dollars}", "18", True),
    (r"\boxed{17} then \boxed{18}", "18", True),
    (r"\boxed{18} then \boxed{17}", "18", False),
    (r"\boxed{\frac{3}{4}}", "0.75", True),
    (r"\boxed{**18**}", "18", True),
    ("The final answer is 18.", "18", True),
    ("THE FINAL ANSWER IS -18.", "-18", True),
    ("The final answer is $5.00$.", "5", True),
    ("2 + 3 = 5", "5", False),
    (r"\boxed{123456789012345678901234567890}", "123456789012345678901234567890", True),
    (r"\boxed{ 18 }", "18", True),
    (r"\boxed{18}.", "18", True),
    (r"\boxed{18.0}", "18", True),
    (r"\boxed{0.50}", "0.5", True),
    (r"\boxed{0.5}", r"\frac{1}{2}", True),
    (r"Reasoning before \boxed{18} text after", "18", True),
    ("", "18", False),
    (None, "18", False),
    (r"\boxed{\dfrac{1}{2}}", "0.5", True),
    (r"\boxed{\tfrac{1}{2}}", "0.5", True),
    (r"\boxed{1/2}", "0.5", True),
    (r"\boxed{1,000,000}", "1000000", True),
    (r"\boxed{18 \text{dollars}}", "18", True),
    (r"\boxed{\frac{\frac{1}{2}}{3}}", "1/6", True),
    (r"\boxed{1e20}", "100000000000000000000", True),
    (r"\boxed{-0.0000001}", "0.0000001", False),
    (r"\boxed{1/0}", "1", False),
    (r"\boxed{not 18}", "18", False),
    (r"\boxed{18 or 19}", "18", False),
    (r"\boxed{NaN}", "0", False),
    (r"\boxed{inf}", "0", False),
    (r"\boxed{18} then \boxed{}", "18", False),
    ("The final answer is 17.\nThe final answer is 18.", "18", True),
    ("The final answer is 18.\nThe final answer is ", "18", False),
    (r"\boxed{0}", "0", True),
    (r"\boxed{1}", "0", False),
    (r"\boxed{2+3}", "5", False),
    (r"\boxed{5%0}", "50", False),
])
def test_scoring_cases(output, gold, correct):
    assert score_item(output, gold, "stop").correct is correct


@pytest.mark.parametrize("output,expected", [
    (r"\boxed{\frac{3}{4}}", Extraction(r"\frac{3}{4}", "boxed")),
    (r"\boxed{4} \boxed{5}", Extraction("5", "boxed")),
    (r"\boxed{4} The final answer is 5.", Extraction("4", "boxed")),
    ("The final answer is **18**.", Extraction("**18**", "marked")),
    ("The final answer is 5.00. Done.", Extraction("5.00", "marked")),
    ("The final answer is\n2+3=5", Extraction(None, "marked")),
    ("We computed 18.", Extraction(None, "none")),
    (r"\boxed{\frac{1}{2}", Extraction(None, "none")),
    (None, Extraction(None, "none")),
])
def test_extraction_preserves_method_and_balanced_content(output, expected):
    assert extract_answer(output) == expected


@pytest.mark.parametrize("value,expected", [
    (" **$1,000.00$** dollars. ", "1000.00"),
    (r"\dfrac{1}{2}", r"\frac{1}{2}"),
    (r"\tfrac{1}{2}", r"\frac{1}{2}"),
    ("50%", "50"), (r"25\%", "25"), ("−18", "-18"),
])
def test_normalization(value, expected):
    assert normalize_answer(value) == expected


@pytest.mark.parametrize("benchmark", ["gsm8k", "param"])
def test_d4_percent_policy(benchmark):
    assert is_correct("50%", "50", benchmark=benchmark)
    assert not is_correct("50%", "0.5", benchmark=benchmark)


@pytest.mark.parametrize("pred,gold", [
    ("50%", "0.5"), ("50%", "50"), ("x+1", "1+x"),
    ("2 x", "2*x"), ("(1,000)", "(1,0)"),
])
def test_math500_follows_installed_math_verify(pred, gold):
    from math_verify import LatexExtractionConfig, parse, verify

    options = {"extraction_config": [LatexExtractionConfig(boxed_match_priority=0)],
               "fallback_mode": "no_fallback", "extraction_mode": "first_match"}
    expected = verify(parse(r"\boxed{" + gold + "}", **options),
                      parse(r"\boxed{" + pred + "}", **options))
    assert is_correct(pred, gold, benchmark="math500") is expected
    assert normalize_answer("50%", benchmark="math500") == "50%"


@pytest.mark.parametrize("finish,output,correct,format_failure,truncated", [
    ("length", "2+3=", False, True, True),
    ("length", r"\boxed{5}", True, False, True),
    ("stop", r"\boxed{4}", False, False, False),
    ("stop", r"\boxed{}", False, True, False),
    ("stop", r"\boxed{$}", False, True, False),
    ("stop", None, False, True, False),
])
def test_format_failure_and_truncation_are_separate(
    finish, output, correct, format_failure, truncated,
):
    item = score_item(output, "5", finish)
    assert (item.correct, item.format_failure, item.truncated) == (
        correct, format_failure, truncated,
    )


def test_numeric_fallback_on_parse_failure(monkeypatch):
    import math_verify

    monkeypatch.setattr(
        math_verify, "parse", Mock(side_effect=ValueError("synthetic parser failure")),
    )
    assert is_correct("1/2", "0.5")
    assert not is_correct("-0.5", "0.5")


def test_numeric_fallback_on_unparsed_values(monkeypatch):
    import math_verify

    monkeypatch.setattr(math_verify, "parse", lambda *args, **kwargs: [])
    assert is_correct("1.0000005", "1")
    assert not is_correct("1.00001", "1")


@pytest.mark.parametrize("solution,expected", [
    ("Some working\n#### 1,000", "1000"),
    ("Some working\n#### -18", "-18"),
    ("#### 0.5", "0.5"),
])
def test_gsm8k_gold(solution, expected):
    assert gsm8k_gold(solution) == expected


@pytest.mark.parametrize("solution", ["working only 18", "####   ", None])
def test_invalid_gold_requires_explicit_marker(solution):
    with pytest.raises(ValueError):
        gsm8k_gold(solution)


def _convert_gold(solution):
    """T2.4's permitted local conversion fixture, until Riya's T3.1 exists."""
    cleaned = re.sub(r"<<[^>]*>>", "", solution)
    return (
        cleaned.rsplit("####", 1)[0]
        + "The final answer is \\boxed{" + gsm8k_gold(solution) + "}."
    )


def _mutate(answer):
    # Change the first nonzero digit, avoiding differences hidden by relative tolerance.
    index = next((i for i, char in enumerate(answer) if char in "123456789"), None)
    if index is None:
        index = next(i for i, char in enumerate(answer) if char.isdigit())
    digit = "1" if answer[index] != "1" else "2"
    return answer[:index] + digit + answer[index + 1:]


@pytest.mark.parametrize("solution", [
    "2+3=<<2+3=5>>5\n#### 5", "#### -18", "#### 0.5", "#### 1,000",
    "#### 0", "#### 123456789012345678901234567890",
])
def test_synthetic_conversion_and_digit_mutation(solution):
    gold = gsm8k_gold(solution)
    assert score_item(_convert_gold(solution), gold, "stop").correct
    assert not score_item(r"\boxed{" + _mutate(gold) + "}", gold, "stop").correct


def _source_solution(row):
    """Restore the source conversion API's marker from the locked split schema.

    HO-06 stores reasoning in solution and the answer separately in gold_answer.
    This adapter uses both fields from the same verified row, never raw data.
    """
    gold = gsm8k_gold("#### " + row["gold_answer"])
    return row["solution"].rstrip() + "\n#### " + gold


def test_locked_schema_adapter_preserves_working_and_separate_answer():
    row = {"solution": "2+3=<<2+3=5>>5\n", "gold_answer": "5"}
    source = _source_solution(row)
    assert source == "2+3=<<2+3=5>>5\n#### 5"
    assert gsm8k_gold(source) == row["gold_answer"]
    converted = _convert_gold(source)
    assert "<<" not in converted
    assert score_item(converted, row["gold_answer"], "stop").correct


def _validation_rows():
    """Require the real split's usable handoff; never create substitute data."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/coord"))
    coordination = importlib.import_module("common")
    unmet = coordination.handoff_unmet("HO-06", "rija")
    if unmet:
        pytest.fail("Real validation acceptance requires HO-06: " + "; ".join(x[0] for x in unmet))
    from tinymath.data.loaders import load_split

    rows = load_split("gsm8k_val")
    assert len(rows) == 500
    return rows


@pytest.mark.skipif(os.environ.get("TINYMATH_SCORER_ACCEPTANCE") != "1",
                    reason="Explicit real-validation run required after HO-06 is usable")
@pytest.mark.parametrize("mutate", [False, True])
def test_real_validation_acceptance(mutate):
    rows = _validation_rows()
    try:
        from tinymath.data.gsm8k_convert import convert_solution
    except ModuleNotFoundError as error:
        if error.name != "tinymath.data.gsm8k_convert":
            raise
        convert_solution = _convert_gold
    for row in rows:
        source = _source_solution(row)
        gold = gsm8k_gold(source)
        output = r"\boxed{" + _mutate(gold) + "}" if mutate else convert_solution(source)
        assert score_item(output, gold, "stop").correct is (not mutate), row["id"]


# Exploratory extractor: never modifies the approved scorer's policy.
@pytest.mark.parametrize('text,expected', [
    ('The final answer is 42.', '42'), ('Final numerical answer: 42', '42'),
    ('Final answer: 42', '42'), ('The final numerical answer is 42', '42'),
    ('Answer: 42', '42'), (r'\boxed{42}', '42'), ('Answer: -0.125', '-0.125'),
    ('Answer: 1/2', '1/2'), (r'Answer: \frac{1}{2}', r'\frac{1}{2}'),
    ('Answer: 1,000', '1000'), ('Answer: $5.00$', '5.00'), ('Answer: 50%', '50'),
    ('Answer: 18 dollars', '18'), ('**Final answer:** 42', '42'),
    ('Answer: **42**', '42'), (r'Answer: \(42\)', '42'),
    (r'The final answer is \boxed{42}.', '42'), ('Answer: 1e-3', '1e-3'),
    ('Answer: 0', '0'), ('Answer: 1/2\nFinal answer: 0.5', '1/2'),
])
def test_experimental_explicit_numeric_positive(text, expected):
    from tinymath.eval.experimental_extraction import experimental_extract

    result = experimental_extract(text)
    assert result.status == 'valid'
    assert result.answer == expected


@pytest.mark.parametrize('text', [
    '', None, 'We computed 42.', '2 + 3 = 5', 'The final answer depends on 42.',
    'Answer: answer', 'Answer: x', 'Answer: NaN', 'Answer: inf', 'Answer: unknown',
    'Answer: 2+3', 'Answer: 1/0', 'Answer: 42 or 43', 'Answer: 42 maybe',
    'Answer: 42 because I guessed', 'Answer: 42 is wrong', 'Answer: 2**3',
    'Answer: 1,2', 'Answer: [42]', 'Answer: 42 apples and 43 oranges',
    r'\boxed{42', r'\boxed42', r'\boxed{}', r'\boxed{\frac{1}{0}}',
    r'\boxed{42} or 43', r'Example: \boxed{42}', r'Do not use \boxed{42}',
    r'\boxed{42} is wrong.', 'Answer: 42\nAnswer: 43',
    r'\boxed{42} The final answer is 43.',
    r'\boxed{42} then \boxed{answer}', 'Answer: 42. Final answer: 43.',
    'Answer: 42\nFinal answer:', '```python\nAnswer: 42\n```',
    'Answer: __import__("os").system("touch /tmp/unsafe")',
    'Answer: 42e9999', 'Answer: ' + '9' * 5000,
])
def test_experimental_rejects_ambiguous_invalid_and_adversarial(text):
    from tinymath.eval.experimental_extraction import experimental_extract

    assert experimental_extract(text).answer is None


def test_experimental_extraction_has_no_gold_input_or_production_side_effect():
    import inspect

    from tinymath.eval.experimental_extraction import experimental_extract

    assert list(inspect.signature(experimental_extract).parameters) == ['text']
    before = extract_answer('Final numerical answer: 42')
    assert experimental_extract('Final numerical answer: 42').answer == '42'
    assert extract_answer('Final numerical answer: 42') == before == Extraction(None, 'none')


@pytest.mark.parametrize('text,expected', [
    ('Final numerical answer: The total cost is $288.', '288'),
    ('Final numerical answer: The tank holds 16 gallons of water when full.', '16'),
    ('Answer: The final total is -5.25 dollars.', '-5.25'),
    ('Final answer: 105 students passed their finals.', '105'),
    ('Answer: The total is 0.67 hours.', '0.67'),
    (r'Answer: The share is \frac{1}{2} of the total.', r'\frac{1}{2}'),
])
def test_experimental_single_number_in_explicit_prose(text, expected):
    from tinymath.eval.experimental_extraction import experimental_extract

    assert experimental_extract(text).answer == expected


@pytest.mark.parametrize('text', [
    'Final answer: All 15 books take 675 minutes.',
    'Final answer: The value is 4600 / 5000 = 0.92 words.',
    'Answer: The problem gives 42 apples.',
    'Answer: Could it be 42?',
    'Answer: I guess the result is 42.',
    'Answer: The result is 42.0.5 dollars.',
    'Answer: The result is 42e9999 dollars.',
    'Answer: The result is __import__("os") + 42.',
])
def test_experimental_does_not_choose_last_of_several_numbers_or_evaluate(text):
    from tinymath.eval.experimental_extraction import experimental_extract

    assert experimental_extract(text).answer is None


@pytest.mark.parametrize('text', [
    'Answer: print(42)', 'Answer: sin(42)', 'Answer: The code prints 42.',
    'Answer: If the result is 42 then fine.', 'Answer: Perhaps the total is 42.',
    'Answer: The result is `42` dollars.', '**Final answer:42',
    'Answer: **42', 'Answer: 42**', r'Final answer: \frac{1}{2',
    'Answer: 1e9999\nFinal answer: 42',
])
def test_experimental_hardening_code_conditional_and_unclosed_math(text):
    from tinymath.eval.experimental_extraction import experimental_extract

    assert experimental_extract(text).answer is None


def test_experimental_pair_metrics_keep_denominators_and_numeric_equivalence_separate():
    from tinymath.eval.experimental_extraction import experimental_extract
    from tinymath.eval.extraction_forensics import measure_pair

    def record(text):
        return {'approved': None, 'experimental': experimental_extract(text), 'raw_output': text}
    metrics = measure_pair({'a': record('Answer: 1/2')}, {'a': record('Answer: 0.5')})
    assert metrics['approved_gate_style']['conditional_on_both_valid'] is None
    assert metrics['experimental_normalized_string']['matching_valid_pairs'] == 0
    assert metrics['experimental_numeric_equivalence']['matching_valid_pairs'] == 1
    assert metrics['exact_token_identical_after_one_eos2'] is None


def test_experimental_conflict_and_truncation_classification_overlap():
    from tinymath.eval.experimental_extraction import classify_output

    result, primary, flags = classify_output('Answer: 42\nFinal answer: 43', 'length')
    assert result.answer is None
    assert primary == 'multiple_conflicting_final_answers'
    assert flags['truncation']


def test_experimental_numeric_roundtrips_and_conflicts():
    from tinymath.eval.experimental_extraction import experimental_extract

    for value in range(-100, 101):
        result = experimental_extract(f'Final numerical answer: {value}')
        assert result.value == value
        assert experimental_extract(f'Answer: {value}\nAnswer: {value + 1}').answer is None


# Independent gold-blind extraction review; all rows below are synthetic.
def _review_packet(tmp_path, scope="development"):
    import hashlib
    import json

    from tinymath.eval.extraction_review import prepare

    src = tmp_path / "source.jsonl"
    src.write_text(
        "\n".join(
            json.dumps(
                {
                    "id": str(i),
                    "raw_output": text,
                    "gold_answer": "GOLD_CANARY_DO_NOT_EXPORT",
                    "correct": True,
                    "engine": "hidden",
                }
            )
            for i, text in enumerate(["Answer: 42", "Reasoning has 43. A − B."])
        )
    )
    spec = {
        "scope": scope,
        "sources": [
            {"path": str(src), "sha256": hashlib.sha256(src.read_bytes()).hexdigest(), "rows": 2}
        ],
    }
    out = tmp_path / "packet"
    prepare(spec, out)
    return out


def _label_review(path):
    import csv

    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        accept = row["raw_output"].startswith("Answer:")
        row.update(
            {
                "explicit": "yes" if accept else "no",
                "unambiguous": "yes" if accept else "no",
                "conflicting": "no",
                "qualified": "no",
                "expected_action": "accept" if accept else "reject",
                "declared_answer": "42" if accept else "",
                "notes": "synthetic human fixture",
            }
        )
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def _review_criteria():
    return {
        "minimum_accepted": 1,
        "minimum_eligible": 1,
        "precision_point_min": 1.0,
        "precision_wilson95_lower_min": 0.0,
        "recall_point_min": 1.0,
        "recall_wilson95_lower_min": 0.0,
        "approved_by_both_leads": False,
    }


def test_review_packet_is_gold_blind_and_development_never_qualifies(tmp_path):
    from tinymath.eval.extraction_review import aggregate

    out = _review_packet(tmp_path)
    for path in out.glob("reviewer_*.csv"):
        text = path.read_text()
        assert "GOLD_CANARY" not in text and "gold_answer" not in text and "extracted" not in text
        _label_review(path)
    result = aggregate(out, out / "reviewer_a.csv", out / "reviewer_b.csv", _review_criteria())
    assert result["tp"] == 1 and result["tn"] == 1 and result["fp"] == result["fn"] == 0
    assert result["precision"] == result["recall"] == 1.0
    assert not result["review_evidence_qualifies"] and not result["production_adoption_allowed"]


def test_review_requires_both_complete_labels_and_adjudication(tmp_path):
    import csv

    from tinymath.eval.extraction_review import aggregate

    out = _review_packet(tmp_path)
    with pytest.raises(ValueError, match="incomplete"):
        aggregate(out, out / "reviewer_a.csv", out / "reviewer_b.csv", _review_criteria())
    for p in out.glob("reviewer_*.csv"):
        _label_review(p)
    p = out / "reviewer_b.csv"
    rows = list(csv.DictReader(p.open(encoding="utf-8-sig")))
    for row in rows:
        if row["expected_action"] == "accept":
            row["declared_answer"] = "43"
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    result = aggregate(out, out / "reviewer_a.csv", p, _review_criteria())
    assert result["status"] == "AWAITING_ADJUDICATION" and result["disagreements"] == 1


def test_review_packet_tampered_key_refused(tmp_path):
    from tinymath.eval.extraction_review import aggregate

    out = _review_packet(tmp_path)
    (out / "coordinator-key.json").write_text("[]")
    with pytest.raises(ValueError, match="key modified"):
        aggregate(out, out / "reviewer_a.csv", out / "reviewer_b.csv", _review_criteria())


def test_development_review_deduplicates_exact_text_preserving_all_occurrences(tmp_path):
    import hashlib
    import json

    from tinymath.eval.extraction_review import prepare

    source = tmp_path / "duplicates.jsonl"
    source.write_text(
        "\n".join(json.dumps({"id": str(i), "raw_output": "Answer: 42"}) for i in range(3))
    )
    spec = {
        "scope": "development",
        "deduplicate_exact_text": True,
        "sources": [
            {
                "path": str(source),
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "rows": 3,
            }
        ],
    }
    packet = tmp_path / "packet"
    manifest = prepare(spec, packet)
    assert manifest["n"] == 1 and manifest["original_outputs"] == 3
    key = json.loads((packet / "coordinator-key.json").read_text())
    assert len(key[0]["occurrences"]) == 3


@pytest.mark.parametrize(
    "damage", [None, "extractor", "normalizer", "dependency", "receipt", "mask"]
)
def test_independent_review_can_qualify_only_with_frozen_criteria_and_distinct_reviewers(
    tmp_path, damage
):
    import hashlib
    import json

    from tinymath.eval.canonical_hf import PROTOCOL, REVISION, SETTINGS, digest
    from tinymath.eval.extraction_review import aggregate, prepare

    criteria = {
        **_review_criteria(),
        "approved_by_both_leads": True,
        "minimum_accepted": 40,
        "minimum_eligible": 50,
    }
    criteria_sha = hashlib.sha256(json.dumps(criteria, sort_keys=True).encode()).hexdigest()
    source = tmp_path / "reference.jsonl"
    request = {
        "protocol": PROTOCOL,
        "revision": REVISION,
        "settings": dict(SETTINGS),
        "kind": "replay",
        "bindings": {"criteria_sha256": criteria_sha, "sample_manifest_sha256": "fixture-sample"},
        "items": [
            {
                "id": str(i),
                "selected": {
                    "prompt": "fixture",
                    "prompt_sha256": hashlib.sha256(b"fixture").hexdigest(),
                    "input_token_ids": [10],
                },
            }
            for i in range(100)
        ],
    }
    import importlib.metadata

    from tests.test_evaluator import _canonical_factory
    from tinymath.eval.canonical_hf import collect, file_hash
    from tinymath.eval.scoring_policy import ROOT, SCORING_SOURCES

    request["bindings"]["source_files"] = {p: file_hash(ROOT / p) for p in SCORING_SOURCES}
    request["bindings"]["scoring_versions"] = {
        p: importlib.metadata.version(p) for p in ("math-verify", "sympy", "numpy")
    }
    transcript, _ = collect(request, _canonical_factory, lambda _: None)
    for row in transcript:
        row["raw_output"] = "Answer: 42" if int(row["id"]) < 80 else "Reasoning has 43."
    source.write_text("\n".join(json.dumps(row) for row in transcript))
    request_path, receipt_path = tmp_path / "request.json", tmp_path / "receipt.json"
    request_path.write_text(json.dumps(request))
    source_sha = hashlib.sha256(source.read_bytes()).hexdigest()
    receipt_path.write_text(
        json.dumps(
            {
                "status": "COMPLETE_NOT_GATE_ACCEPTANCE",
                "request_sha256": digest(request),
                "predictions_sha256": source_sha,
                "bindings": request["bindings"],
            }
        )
    )
    spec = {
        "scope": "independent_confirmation",
        "criteria_sha256": criteria_sha,
        "generation_request_path": str(request_path),
        "generation_receipt_path": str(receipt_path),
        "independent_confirmation_approval": {
            "rija": "synthetic",
            "rayyan": "synthetic",
            "request_sha256": digest(request),
            "sample_manifest_sha256": "fixture-sample",
        },
        "sources": [
            {"path": str(source), "sha256": source_sha, "rows": 100, "variant": "reference"}
        ],
    }
    packet = tmp_path / "confirmation"
    if damage:
        if damage in {"extractor", "normalizer", "dependency"}:
            name = {
                "extractor": "experimental_extraction.py",
                "normalizer": "scorer.py",
                "dependency": "stats.py",
            }[damage]
            request["bindings"]["source_files"]["src/tinymath/eval/" + name] = "0" * 64
            request_path.write_text(json.dumps(request))
        elif damage == "receipt":
            bad_receipt = json.loads(receipt_path.read_text())
            bad_receipt["bindings"] = {}
            receipt_path.write_text(json.dumps(bad_receipt))
        else:
            transcript[0]["attention_mask"] = [0]
            source.write_text("\n".join(json.dumps(row) for row in transcript))
            spec["sources"][0]["sha256"] = file_hash(source)
        with pytest.raises(ValueError):
            prepare(spec, packet)
        assert not packet.exists()
        return
    prepare(spec, packet)
    manifest = json.loads((packet / "MANIFEST.json").read_text())
    assert manifest["confirmation_provenance"]["request_file_sha256"] == file_hash(request_path)
    assert manifest["confirmation_provenance"]["receipt_file_sha256"] == file_hash(receipt_path)
    for p in packet.glob("reviewer_*.csv"):
        _label_review(p)
    result = aggregate(
        packet,
        packet / "reviewer_a.csv",
        packet / "reviewer_b.csv",
        criteria,
        reviewer_names=("fixture-human-a", "fixture-human-b"),
    )
    assert result["tp"] == 80 and result["tn"] == 20 and result["review_evidence_qualifies"]
    assert not result["production_adoption_allowed"]
    changed = {**criteria, "precision_point_min": 0.99}
    assert not aggregate(
        packet,
        packet / "reviewer_a.csv",
        packet / "reviewer_b.csv",
        changed,
        reviewer_names=("fixture-human-a", "fixture-human-b"),
    )["review_evidence_qualifies"]
    assert not aggregate(
        packet,
        packet / "reviewer_a.csv",
        packet / "reviewer_b.csv",
        criteria,
        reviewer_names=("same-person", "same-person"),
    )["review_evidence_qualifies"]


def test_review_accepts_utf8_bom_without_changing_hashed_unicode_output(tmp_path):
    from tinymath.eval.extraction_review import aggregate

    packet = _review_packet(tmp_path)
    for p in packet.glob("reviewer_*.csv"):
        _label_review(p)
        p.write_bytes(b"\xef\xbb\xbf" + p.read_bytes())
    result = aggregate(
        packet, packet / "reviewer_a.csv", packet / "reviewer_b.csv", _review_criteria()
    )
    assert result["tp"] == 1 and result["tn"] == 1


@pytest.mark.parametrize(
    "text",
    [
        "Answer: at most 42",
        "Answer: less than 42",
        "Answer: at least 42",
        "Answer: more than 42",
        "Answer: approximately 42",
        "Answer: no fewer than 42",
        "Answer: up to 42",
        "Answer: roughly 42",
        "Answer: 42 or 43",
        "Answer: x <= 42",
        "Answer: ≥42",
        "Answer: 42 ± 1",
        "Answer: 42 +",
        r"Maybe the answer is \boxed{42}.",
        r"If the assumption holds, \boxed{42}.",
        r"\boxed{42} approximately",
        r"The answer could be \boxed{42}.",
        r"Assuming that holds, \boxed{42}",
        "Answer: 42\nFinal answer: 43",
    ],
)
def test_corrected_grammar_rejects_qualified_bounds_and_malformed_values(text):
    from tinymath.eval.experimental_extraction import experimental_extract

    assert experimental_extract(text).answer is None


@pytest.mark.parametrize(
    "text",
    [
        "Answer: 42",
        r"\boxed{42}",
        "The final answer is 42.",
        "Answer: -42 dollars",
        "Answer: 0.125",
        "Answer: 1/2",
        "Answer: 50%",
        "Answer: There are 42 apples.",
        r"The final answer is \boxed{42}.",
    ],
)
def test_corrected_grammar_keeps_valid_exact_declarations(text):
    from tinymath.eval.experimental_extraction import experimental_extract

    assert experimental_extract(text).answer is not None


def test_previous_experimental_grammar_preserved_and_dispatch_is_benchmark_specific():
    import hashlib

    from tinymath.eval.experimental_extraction_v1 import experimental_extract as old
    from tinymath.eval.scoring_policy import EXPERIMENTAL, ROOT, score_with_policy

    assert old("Answer: at most 42").answer == "42"
    assert (
        hashlib.sha256(
            (ROOT / "src/tinymath/eval/experimental_extraction_v1.py").read_bytes()
        ).hexdigest()
        == "9aa66f022f2e135a257e9d8577c895dad06c4e4ba33bd1f1e691db0f641faaea"
    )
    assert not score_with_policy("Answer: at most 42", "42", "stop", policy=EXPERIMENTAL).correct
    assert score_with_policy(
        r"\boxed{50\%}", "50%", "stop", policy=EXPERIMENTAL, benchmark="math500"
    ).correct
    assert score_with_policy(
        r"\boxed{x+1}", "x+1", "stop", policy=EXPERIMENTAL, benchmark="math500"
    ).correct


@pytest.mark.parametrize(
    "tail",
    [
        "So the result is approximately 42.",
        "Actually, the result is 43.",
        "It is 43.",
        "I withdraw it.",
        "I retract my conclusion.",
        "I am not sure.",
        "That answer is not correct.",
        "The previous answer is wrong.",
        "It is approximately 42.",
        "Ignore the previous answer.",
    ],
)
def test_v3_rejects_later_answer_qualification_contradiction_and_retraction(tail):
    from tinymath.eval.experimental_extraction_v3 import experimental_extract

    assert experimental_extract("Answer: 42\n" + tail).answer is None


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Intermediate mass is approximately 42.\nAnswer: 7", "7"),
        ("Answer: 7\nIntermediate mass is approximately 42.", "7"),
        ("Answer: 42\nIntermediate mass is approximately 42.", "42"),
        ("Answer: The number of objects is 17.", "17"),
        ("Answer: 17\n\nThe final numerical answer is 17.", "17"),
        ("Step 4: Determine the final numerical answer.\nThe tank contains 3/4 liters.", "3/4"),
        ("Reasoning omitted.\n\nTherefore, Jo paid $17.", "17"),
    ],
)
def test_v3_explicit_conclusions_and_unrelated_approximations(text, expected):
    from tinymath.eval.experimental_extraction_v3 import experimental_extract

    assert experimental_extract(text).answer == expected


@pytest.mark.parametrize(
    "text",
    [
        "Step 9: Calculate the final number of bags.\nJo had 17 bags initially.\nJo",
        "Step 9: Calculate the final number of bags.\n"
        "Jo had 17 bags initially.\nJo gave away 3 bags.",
        "Reasoning says 17 apples.",
        "```\n\nSo, Jo paid 17.",
        "Answer: 7 + 10 = 17",
        r"Answer: 17 in the form \boxed{answer}.",
        "Answer: The number of objects is approximately 17.",
        "Answer: There are 17 items and 18 tickets.",
        "Answer: number",
        "Therefore, Jo paid 17 or 18 dollars.",
    ],
)
def test_v3_does_not_guess_repair_or_accept_truncated_conclusions(text):
    from tinymath.eval.experimental_extraction_v3 import experimental_extract

    assert experimental_extract(text).answer is None


def test_v3_dispatch_preserves_v2_and_math500():
    import hashlib

    from tinymath.eval.scoring_policy import EXPERIMENTAL_V3, ROOT, score_with_policy

    assert (
        hashlib.sha256(
            (ROOT / "src/tinymath/eval/experimental_extraction.py").read_bytes()
        ).hexdigest()
        == "9351a1f85a6d728f750cfc133d1520b220b1abe3b5b4865a4a979c5f784e9f16"
    )
    assert score_with_policy(
        "Answer: 42\nSo the result is approximately 42.", "42", "stop", policy="explicit-numeric-v2"
    ).correct
    assert not score_with_policy(
        "Answer: 42\nSo the result is approximately 42.", "42", "stop", policy=EXPERIMENTAL_V3
    ).correct
    assert score_with_policy(
        r"\boxed{x+1}", "x+1", "stop", policy=EXPERIMENTAL_V3, benchmark="math500"
    ).correct
    assert score_with_policy(
        r"\boxed{50\%}", "50%", "stop", policy=EXPERIMENTAL_V3, benchmark="math500"
    ).correct


@pytest.mark.skipif(
    os.environ.get("TINYMATH_SCORER_ACCEPTANCE") != "1",
    reason="Explicit validation-only acceptance run",
)
def test_v3_actual_shared_converter_gold_and_digit_mutations():
    from tinymath.data.gsm8k_convert import convert_solution
    from tinymath.eval.scoring_policy import EXPERIMENTAL_V3, LEGACY, score_with_policy

    for row in _validation_rows():
        source = _source_solution(row)
        gold = gsm8k_gold(source)
        mutated_source = source.rsplit("####", 1)[0] + "#### " + _mutate(gold)
        for policy in (LEGACY, EXPERIMENTAL_V3):
            assert score_with_policy(convert_solution(source), gold, "stop", policy=policy).correct
            assert not score_with_policy(
                convert_solution(mutated_source), gold, "stop", policy=policy
            ).correct
