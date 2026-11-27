"""EXPLORATORY explicit-number extraction, isolated from the approved scorer.

No gold/question argument, expression evaluation, last-number fallback or inference.
All declarations must be valid and mutually consistent. Rejections need review.
"""

import re
from dataclasses import dataclass
from fractions import Fraction

from tinymath.eval.scorer import _group, _numeric_value, extract_answer, normalize_answer

GRAMMAR_VERSION = "explicit-numeric-v2"
# Exact declarations only. Apply the same context rule to prose and standalone boxes.
_QUALIFIED = re.compile(
    r"\b(?:at\s+(?:most|least)|(?:less|more|greater|fewer)\s+than|"
    r"no\s+(?:more|less|fewer)|up\s+to|(?:upper|lower)\s+bound|"
    r"approximately|approx|roughly|around|about|nearly|almost|maybe|perhaps|"
    r"possibly|probably|likely|unlikely|if|unless|assuming|provided|conditional|"
    r"might|may|could|should|estimate|estimated|uncertain|unsure|between)\b|[<>≤≥≈≠±~]",
    re.I,
)

_DECL = re.compile(
    r"(?:^|(?<=[.!?}])\s+)[ \t]*(?:[-*] )?(?P<emphasis>\*\*|__)?"
    r"(?P<label>(?:the\s+)?(?:final(?:\s+numerical)?\s+answer|answer))"
    r"(?:(?P=emphasis))?\s*(?:is\b\s*:?|:|=)\s*(?:(?P=emphasis))?\s*",
    re.I,
)
_BOX = re.compile(r"\\boxed\b")
_PLACEHOLDER = re.compile(r"\b(?:answer|number|placeholder|unknown|nan|inf|infinity|x)\b", re.I)
_UNITS = re.compile(
    r"\s+(?:dollars?|cents?|hours?|minutes?|seconds?|days?|weeks?|years?|"
    r"miles?|meters?|metres?|kilometers?|kilometres?|feet|foot|inches?|"
    r"liters?|litres?|gallons?|pounds?|kilograms?|apples?|books?|items?|"
    r"people|students?|pages?|tickets?|cookies?|marbles?|widgets?)\s*$",
    re.I,
)


@dataclass(frozen=True)
class Declaration:
    source: str
    position: int
    normalized: str | None
    value: Fraction | None
    error: str | None


@dataclass(frozen=True)
class ExperimentalExtraction:
    answer: str | None
    value: Fraction | None
    status: str
    declarations: tuple[Declaration, ...]


def _payload(raw):
    value = raw.strip()
    if _QUALIFIED.search(value):
        return None, None, "ambiguous_or_qualified_payload"
    # Remove complete, unambiguous formatting wrappers, never internal operators.
    for left, right in [("**", "**"), ("__", "__"), (r"\(", r"\)"), (r"\[", r"\]")]:
        if value.startswith(left):
            if not value.endswith(right) or len(value) < len(left) + len(right):
                return None, None, "malformed_math_or_markup"
            value = value[len(left) : -len(right)].strip()
    value = value.rstrip(".!").strip()
    if "\\" in value and value.count("{") != value.count("}"):
        return None, None, "malformed_math_or_markup"
    if value.startswith(r"\boxed"):
        rest = value[len(r"\boxed") :].lstrip()
        box = _group(rest, 0)
        if box is None or rest[box[1] :].strip():
            return None, None, "malformed_or_extra_box_payload"
        return _payload(box[0])
    if _PLACEHOLDER.search(value):
        return None, None, "nonnumeric_placeholder"
    if re.search(r"\b(?:or|instead|maybe|approximately|about|not|wrong)\b", value, re.I):
        return None, None, "ambiguous_or_qualified_payload"
    # Unit stripping is deliberately bounded; arbitrary prose is never a unit.
    value = _UNITS.sub("", value)
    if re.search(r"\\(?:text|mathrm)\{", value):
        value = re.sub(r"\s*\\(?:text|mathrm)\{([A-Za-z ]+)\}$", r" \1", value)
        value = _UNITS.sub("", value)
    if "*" in value or "_" in value:
        return None, None, "invalid_numeric_payload"
    normalized = normalize_answer(value, benchmark="gsm8k")
    # Production normalizer strips arbitrary English units. Refuse leftovers first.
    residue = re.sub(r"\\(?:d?frac|tfrac)", "", value)
    residue = re.sub(r"[eE](?=[+-]?\d)", "", residue)
    if re.search(r"[A-Za-z]", residue):
        return None, None, "unsupported_unit_or_text"
    number = _numeric_value(normalized)
    if number is None:
        return None, None, "invalid_numeric_payload"
    return normalized, number, None


# Used only inside an already recognized explicit declaration. Never the reasoning.
_ONE_NUMBER = re.compile(
    r"(?<![\w.])(?:[+-]?\\(?:d?frac|tfrac)\s*\{[+-]?\d+\}\s*\{[+-]?\d+\}|"
    r"(?:[+-]?\$?|\$[+-]?)(?:\d[\d,]*(?:\.\d*)?|\.\d+)"
    r"(?:[eE][+-]?\d{1,3})?(?:\s*/\s*[+-]?(?:\d+(?:\.\d*)?|\.\d+))?(?:\\?%)?)"
    r"(?!\w|\.\d)"
)


def _unique_declared_number(raw):
    """One complete numeric expression in explicit answer prose, or refuse."""
    if _QUALIFIED.search(raw) or re.search(
        r"\b(?:or|instead|maybe|approximately|about|not|wrong|guess(?:ed|ing)?|think|perhaps|possibly|if|unable|unsure|uncertain|"
        r"example|question|problem|given|suppose|cannot|code|print|return|lambda|import|eval|exec|unknown)\b",
        raw,
        re.I,
    ):
        return None, None, "ambiguous_or_qualified_payload"
    matches = list(_ONE_NUMBER.finditer(raw))
    if len(matches) != 1:
        return (
            None,
            None,
            ("multiple_numeric_values_in_declaration" if matches else "no_complete_numeric_value"),
        )
    match = matches[0]
    residue = raw[: match.start()] + raw[match.end() :]
    if re.search(r"[\d=+*/<>\\^{}\[\]()?`]", residue) or "**" in residue:
        return None, None, "unresolved_expression_in_declaration"
    return _payload(match.group())


def experimental_extract(text: str | None) -> ExperimentalExtraction:
    """Return a number only if every explicit declaration is valid and agrees."""
    if text is None:
        text = ""
    if not isinstance(text, str):
        raise TypeError("text must be a string or None")
    if len(text) > 100_000:
        return ExperimentalExtraction(None, None, "output_too_long", ())
    declarations = []
    fenced = False
    offset = 0
    spans = []
    for line in text.splitlines(keepends=True):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            spans.append((offset, offset + len(line)))
        elif fenced:
            spans.append((offset, offset + len(line)))
        else:
            matches = list(_DECL.finditer(line))
            for index, match in enumerate(matches):
                end = matches[index + 1].start() if index + 1 < len(matches) else len(line)
                raw = line[match.end() : end]
                normalized, number, error = _payload(raw)
                if error == "unsupported_unit_or_text":
                    normalized, number, error = _unique_declared_number(raw)
                emphasis = match.group("emphasis")
                if emphasis and match.group(0).count(emphasis) != 2:
                    error = "malformed_label_markup"
                declarations.append(
                    Declaration(
                        match.group("label").lower(),
                        offset + match.start(),
                        normalized,
                        number,
                        error,
                    )
                )
        offset += len(line)
    for match in _BOX.finditer(text):
        if any(start <= match.start() < end for start, end in spans):
            continue
        start = match.end()
        while start < len(text) and text[start].isspace():
            start += 1
        group = _group(text, start)
        if group is None:
            declarations.append(Declaration("boxed", match.start(), None, None, "malformed_box"))
            continue
        normalized, number, error = _payload(group[0])
        line_start = text.rfind("\n", 0, match.start()) + 1
        prefix = text[line_start : match.start()]
        tail = text[group[1] :].split("\n", 1)[0].lstrip(" .")
        if _QUALIFIED.search(prefix) or _QUALIFIED.search(tail):
            error = "ambiguous_or_qualified_payload"
        if re.search(r"\b(?:example|wrong|incorrect|not|ignore)\b", prefix, re.I):
            error = "contextual_or_negated_box"
        if re.match(r"(?:or|instead|is wrong|is incorrect)\b", tail, re.I):
            error = "ambiguous_or_qualified_payload"
        declarations.append(Declaration("boxed", match.start(), normalized, number, error))
    declarations.sort(key=lambda item: item.position)
    values = {item.value for item in declarations if item.value is not None and item.error is None}
    if len(values) > 1:
        status = "conflicting_declarations"
    elif any(item.error is not None for item in declarations):
        status = "invalid_or_ambiguous_declaration"
    elif not declarations:
        status = "missing_explicit_declaration"
    else:
        first = declarations[0]
        return ExperimentalExtraction(first.normalized, first.value, "valid", tuple(declarations))
    return ExperimentalExtraction(None, None, status, tuple(declarations))


def classify_output(text, finish_reason):
    """Exclusive primary category plus overlapping flags; no gold is consulted."""
    result = experimental_extract(text)
    approved = extract_answer(text)
    strict = None if approved.answer is None else _numeric_value(normalize_answer(approved.answer))
    errors = {item.error for item in result.declarations if item.error}
    flags = {
        "valid_boxed_numerical_answer": strict is not None and approved.method == "boxed",
        "valid_recognized_final_statement": strict is not None and approved.method == "marked",
        "explicit_unsupported_final_statement": result.answer is not None and strict is None,
        "nonnumeric_placeholder": "nonnumeric_placeholder" in errors,
        "malformed_or_incomplete_latex": any("malformed" in error for error in errors),
        "multiple_conflicting_final_answers": result.status == "conflicting_declarations",
        "multiple_quantities_in_declaration_needs_review": "multiple_numeric_values_in_declaration"
        in errors,
        "missing_explicit_final_answer": not result.declarations,
        "truncation": finish_reason == "length",
        "other_extraction_failure": result.answer is None
        and bool(result.declarations)
        and not errors.intersection({"nonnumeric_placeholder", "malformed_box"})
        and result.status != "conflicting_declarations",
    }
    priority = [
        "multiple_conflicting_final_answers",
        "nonnumeric_placeholder",
        "malformed_or_incomplete_latex",
        "valid_boxed_numerical_answer",
        "valid_recognized_final_statement",
        "explicit_unsupported_final_statement",
        "other_extraction_failure",
        "truncation",
        "missing_explicit_final_answer",
    ]
    primary = next((key for key in priority if flags[key]), "other_extraction_failure")
    return result, primary, flags
