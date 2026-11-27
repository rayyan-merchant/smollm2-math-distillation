"""Explicit opt-in policies; legacy production API and benchmark semantics are unchanged."""

import importlib.metadata
from pathlib import Path

from tinymath.eval.experimental_extraction import GRAMMAR_VERSION, experimental_extract
from tinymath.eval.experimental_extraction_v3 import experimental_extract as extract_v3
from tinymath.eval.scorer import Extraction, ItemScore, is_correct, score_item
from tinymath.utils.io import sha256_file

LEGACY = "legacy-v1"
EXPERIMENTAL = GRAMMAR_VERSION
EXPERIMENTAL_V3 = "explicit-numeric-v3"
ROOT = Path(__file__).resolve().parents[3]
SCORING_SOURCES = tuple(
    "src/tinymath/" + name
    for name in (
        "eval/scoring_policy.py",
        "eval/scorer.py",
        "eval/experimental_extraction.py",
        "eval/experimental_extraction_v3.py",
        "eval/engine_agreement.py",
        "eval/stats.py",
        "eval/hf_recovery.py",
        "eval/extraction_review.py",
        "eval/canonical_hf.py",
        "utils/io.py",
        "eval/gate_a_v2.py",
        "eval/format_pilot.py",
        "eval/prompts.py",
    )
)


def verify_scoring_bindings(bindings: dict) -> None:
    """Fail closed on the actual local extraction/comparison/analysis dependencies."""
    sources = bindings.get("source_files", {})
    for relative in SCORING_SOURCES:
        if sources.get(relative) != sha256_file(ROOT / relative):
            raise ValueError("prefrozen scoring source missing or modified: " + relative)
    versions = bindings.get("scoring_versions", {})
    if set(versions) != {"math-verify", "sympy", "numpy"} or any(
        importlib.metadata.version(name) != value for name, value in versions.items()
    ):
        raise ValueError("prefrozen CPU scoring dependency versions differ")


def score_with_policy(output, gold, finish_reason, *, policy=LEGACY, benchmark="gsm8k"):
    """New numerical extraction is limited to GSM8K/parameterized answers.

    MATH-500 always retains original symbolic/percentage-aware extraction/comparison.
    No gold is passed to the extractor, and no live caller is switched implicitly.
    """
    if policy not in {LEGACY, EXPERIMENTAL, EXPERIMENTAL_V3}:
        raise ValueError("unknown versioned scoring policy")
    if benchmark not in {"gsm8k", "param", "math500"}:
        raise ValueError("unknown benchmark")
    if policy == LEGACY or benchmark == "math500":
        return score_item(output, gold, finish_reason, benchmark=benchmark)
    answer = (extract_v3 if policy == EXPERIMENTAL_V3 else experimental_extract)(output).answer
    return ItemScore(
        correct=is_correct(answer, gold, benchmark=benchmark),
        format_failure=answer is None,
        truncated=finish_reason == "length",
        extracted=Extraction(answer, "marked" if answer is not None else "none"),
    )
