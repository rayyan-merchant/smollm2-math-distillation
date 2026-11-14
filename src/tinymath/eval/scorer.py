"""Shared final-answer extraction and benchmark-specific correctness checks."""

import logging
import re
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

Benchmark = Literal["gsm8k", "param", "math500"]
LOGGER = logging.getLogger(__name__)
_BOX = re.compile(r"\\boxed\s*\{")
_MARKER = re.compile(r"\b(?:the[ \t]+)?final[ \t]+answer[ \t]+is\b[ \t]*:?[ \t]*", re.I)
_NUMBER = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d{1,3})?")
_UNITS = re.compile(r"(?<=[\d}])(?:\s+[A-Za-z][A-Za-z -]*|\s*\\(?:text|mathrm)\{[A-Za-z ]+\})$")
_TOLERANCE = Fraction(1, 1_000_000)


@dataclass(frozen=True)
class Extraction:
    answer: str | None
    method: Literal["boxed", "marked", "none"]


@dataclass(frozen=True)
class ItemScore:
    correct: bool
    format_failure: bool
    truncated: bool
    extracted: Extraction


def _group(text: str, start: int) -> tuple[str, int] | None:
    """Return a balanced brace group's content and exclusive end offset."""
    if start >= len(text) or text[start] != "{":
        return None
    depth = 0
    for index in range(start, len(text)):
        char = text[index]
        if char == "{" and (index == 0 or text[index - 1] != "\\"):
            depth += 1
        elif char == "}" and (index == 0 or text[index - 1] != "\\"):
            depth -= 1
            if depth == 0:
                return text[start + 1:index], index + 1
    return None


def extract_answer(text: str | None) -> Extraction:
    """Prefer the last complete box, then the last explicit final-answer line.

    An empty last box/marker is a format failure, never an invitation to choose
    an earlier number. Ordinary arithmetic and unmarked numbers are not answers.
    """
    if text is None or not text:
        return Extraction(None, "none")
    if not isinstance(text, str):
        raise TypeError("output must be a string or None")
    last_box = None
    for match in _BOX.finditer(text):
        group = _group(text, match.end() - 1)
        if group is not None:
            last_box = group[0].strip()
    if last_box is not None:
        return Extraction(last_box or None, "boxed")
    markers = list(_MARKER.finditer(text))
    if markers:
        tail = text[markers[-1].end():].split("\n", 1)[0].strip()
        answer = re.split(r"\.(?=\s|$)", tail, maxsplit=1)[0].strip()
        return Extraction(answer or None, "marked")
    return Extraction(None, "none")


def normalize_answer(s: str, *, benchmark: Benchmark = "gsm8k") -> str:
    """Normalize formatting; D4's percentage stripping is benchmark-specific."""
    if benchmark not in ("gsm8k", "param", "math500"):
        raise ValueError(f"Unknown benchmark {benchmark!r}")
    if not isinstance(s, str):
        raise TypeError("answer must be a string")
    value = s.strip().replace("**", "").replace("$", "").replace("−", "-")
    value = value.replace(r"\dfrac", r"\frac").replace(r"\tfrac", r"\frac")
    value = value.rstrip(".").strip()
    if benchmark != "math500":
        # MATH-500 may use these characters as tuple separators or variables.
        value = re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", value)
        value = _UNITS.sub("", value).strip()
        value = re.sub(r"(?:\\%|%)\s*$", "", value).strip()
    return value


def gsm8k_gold(solution: str) -> str:
    """Extract a GSM8K gold marker, refusing unmarked or empty solutions."""
    if not isinstance(solution, str) or "####" not in solution:
        raise ValueError("GSM8K solution requires a #### answer marker")
    answer = solution.rsplit("####", 1)[1].strip().replace(",", "")
    if not answer:
        raise ValueError("GSM8K gold answer is empty")
    return answer


def _numeric_value(value: str, depth: int = 0) -> Fraction | None:
    """Parse numbers and fractions only, without evaluating model expressions."""
    value = value.strip()
    if not value or len(value) > 4096 or depth > 32:
        return None
    sign = -1 if value.startswith("-") else 1
    unsigned = value[1:].lstrip() if value.startswith(("+", "-")) else value
    if unsigned.startswith(r"\frac"):
        rest = unsigned[len(r"\frac"):].lstrip()
        numerator = _group(rest, 0)
        if numerator is None:
            return None
        rest = rest[numerator[1]:].lstrip()
        denominator = _group(rest, 0)
        if denominator is None or rest[denominator[1]:].strip():
            return None
        a = _numeric_value(numerator[0], depth + 1)
        b = _numeric_value(denominator[0], depth + 1)
        return sign * a / b if a is not None and b not in (None, 0) else None
    if _NUMBER.fullmatch(value):
        return Fraction(value)
    if value.count("/") == 1:
        left, right = (piece.strip() for piece in value.split("/"))
        if _NUMBER.fullmatch(left) and _NUMBER.fullmatch(right):
            denominator = Fraction(right)
            return Fraction(left) / denominator if denominator else None
    return None


def _numeric_match(pred: Fraction, gold: Fraction) -> bool:
    # Preserve sign even below Math-Verify's six-place rounding precision.
    if (pred < 0 < gold) or (gold < 0 < pred):
        return False
    return abs(pred - gold) <= _TOLERANCE * max(abs(pred), abs(gold))


def _latex_number(value: Fraction) -> str:
    if value.denominator == 1:
        return str(value.numerator)
    return rf"\frac{{{value.numerator}}}{{{value.denominator}}}"


def is_correct(pred: str | None, gold: str, *, benchmark: Benchmark = "gsm8k") -> bool:
    """Compare an already-extracted answer, never search a whole solution.

    GSM8K/parameterized answers must be complete numerical values. Numeric
    guards prevent permissive symbolic parsing/rounding from accepting a wrong
    sign or a number found inside an invalid answer. MATH-500 uses Math-Verify's
    own symbolic and percentage semantics instead.
    """
    if pred is None:
        return False
    prediction = normalize_answer(pred, benchmark=benchmark)
    reference = normalize_answer(gold, benchmark=benchmark)
    if not prediction or not reference:
        return False
    p_number, g_number = _numeric_value(prediction), _numeric_value(reference)
    numeric = p_number is not None and g_number is not None
    if benchmark != "math500":
        if not numeric or not _numeric_match(p_number, g_number):
            return False
        # Canonical fractions avoid the installed parser's scientific-notation trap.
        prediction, reference = _latex_number(p_number), _latex_number(g_number)
    from math_verify import LatexExtractionConfig, parse, verify

    try:
        options = {
            "extraction_config": [LatexExtractionConfig(boxed_match_priority=0)],
            "fallback_mode": "no_fallback", "extraction_mode": "first_match",
            "parsing_timeout": 5,
        }
        parsed_gold = parse(r"\boxed{" + reference + "}", **options)
        parsed_pred = parse(r"\boxed{" + prediction + "}", **options)
        if parsed_gold and parsed_pred and verify(parsed_gold, parsed_pred, timeout_seconds=5):
            return True
    except Exception as error:
        LOGGER.warning("Math-Verify failed (%s); trying numeric comparison", type(error).__name__)
    return bool(numeric and _numeric_match(p_number, g_number))


def score_item(
    output: str | None, gold: str, finish_reason: str, *, benchmark: Benchmark = "gsm8k",
) -> ItemScore:
    extracted = extract_answer(output)
    missing = extracted.answer is None or not normalize_answer(
        extracted.answer, benchmark=benchmark,
    )
    return ItemScore(
        correct=False if missing else is_correct(extracted.answer, gold, benchmark=benchmark),
        format_failure=bool(missing), truncated=finish_reason == "length", extracted=extracted,
    )
