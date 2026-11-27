"""Bounded development grammar; never a production default or a math repair.

V1/V2 remain immutable. Only explicit declaration payloads and explicitly marked
conclusions are considered. No question, gold, expression evaluation or last-number
fallback is used. Development review does not qualify independent acceptance.
"""

import re

from tinymath.eval.experimental_extraction import (
    _DECL,
    _QUALIFIED,
    Declaration,
    ExperimentalExtraction,
    _payload,
    _unique_declared_number,
)
from tinymath.eval.experimental_extraction import (
    experimental_extract as extract_v2,
)

GRAMMAR_VERSION = "explicit-numeric-v3"
_CONCLUSION = re.compile(r"^\s*(?:so|therefore|thus|hence|in conclusion|actually)\b[, :]?", re.I)
_FINAL_SECTION = re.compile(
    r"^Step\s+\d+:\s*(?:calculate|determine|find)\s+the\s+final\s+"
    r"(?:numerical\s+answer|answer|number\b[^\n]*).*$",
    re.I | re.M,
)
_RETRACT = re.compile(
    r"\b(?:ignore|disregard|retract|withdraw|incorrect|wrong|correction|instead|not\s+(?:correct|exact|valid)|no\s+longer)\b",
    re.I,
)
_ANSWER_REF = re.compile(r"\b(?:answer|result|that (?:value|number)|this (?:value|number))\b", re.I)


def _declared_payload(raw):
    # 'number of objects' is a noun phrase, not a numeric placeholder. Preserve
    # placeholder rejection elsewhere, notably boxes and bare 'number'.
    raw = re.sub(r"\bnumber(?=\s+of\b)", "quantity", raw, flags=re.I)
    answer, value, error = _payload(raw)
    if error == "unsupported_unit_or_text":
        answer, value, error = _unique_declared_number(raw)
    return answer, value, error


def experimental_extract(text: str | None) -> ExperimentalExtraction:
    base = extract_v2(text)
    if text is None or not isinstance(text, str) or len(text) > 100_000:
        return base
    # Mask fenced examples before searching for concluding prose; offsets stay
    # unchanged and code can never become an answer declaration.
    masked, in_fence = [], False
    for line in text.splitlines(keepends=True):
        delimiter = line.lstrip().startswith(("```", "~~~"))
        if delimiter or in_fence:
            masked.append("".join("\n" if c == "\n" else " " for c in line))
        else:
            masked.append(line)
        if delimiter:
            in_fence = not in_fence
    visible = "".join(masked)
    declarations = []
    # Reparse recognized prose only; boxes retain V2's conservative validation.
    fenced = False
    offset = 0
    for line in text.splitlines(keepends=True):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        elif not fenced:
            matches = list(_DECL.finditer(line))
            for i, match in enumerate(matches):
                end = matches[i + 1].start() if i + 1 < len(matches) else len(line)
                answer, value, error = _declared_payload(line[match.end() : end])
                emphasis = match.group("emphasis")
                if emphasis and match.group(0).count(emphasis) != 2:
                    error = "malformed_label_markup"
                declarations.append(
                    Declaration("explicit", offset + match.start(), answer, value, error)
                )
        offset += len(line)
    declarations.extend(d for d in base.declarations if d.source == "boxed")
    # An explicitly announced final-answer section or terminal conclusion is an
    # answer declaration, not an instruction to search arbitrary reasoning.
    sections = list(_FINAL_SECTION.finditer(visible))
    section_end = sections[-1].end() if sections else None
    if section_end is not None:
        remainder = visible[section_end:].strip()
        # Only one final paragraph may follow the announced section. A section
        # is an explicit scope, not a license to scan earlier calculations.
        if (
            remainder
            and "\n" not in remainder
            and remainder.endswith((".", "!"))
            and not _DECL.search(remainder)
        ):
            answer, value, error = _declared_payload(remainder)
            declarations.append(Declaration("final_section", section_end, answer, value, error))
    paragraphs = list(re.finditer(r"[^\n]+(?:\n(?!\n)[^\n]+)*", visible))
    for paragraph in paragraphs:
        raw = paragraph.group().strip()
        terminal = paragraph == paragraphs[-1]
        marked_conclusion = terminal and raw.endswith((".", "!")) and bool(_CONCLUSION.match(raw))
        if not marked_conclusion:
            continue
        if _DECL.search(raw) or raw.startswith("Step ") or "```" in raw or "~~~" in raw:
            continue
        # Sections containing equations or continued reasoning are intentionally
        # not promoted; all their uncertainty remains visible as rejection.
        if "=" in raw or "\\boxed" in raw:
            continue
        answer, value, error = _declared_payload(raw)
        declarations.append(Declaration("conclusion", paragraph.start(), answer, value, error))
    declarations.sort(key=lambda d: d.position)
    valid_values = {d.value for d in declarations if d.error is None and d.value is not None}
    # Later answer qualifications/retractions cannot be hidden by an earlier
    # recognized line. Unrelated approximations in reasoning are not declarations.
    for d in declarations:
        if d.error is not None:
            continue
        for match in re.finditer(r"[^\n]+", visible[d.position :]):
            if match.start() == 0:
                continue  # its own payload has already been checked
            line = match.group()

            answer_context = bool(_CONCLUSION.match(line) or _ANSWER_REF.search(line))
            deictic = bool(re.search(r"^\s*(?:it|this|that)\s+(?:is|was)\b", line, re.I))
            if (answer_context or deictic) and re.search(r"\d", line):
                later_label = _DECL.search(line)
                payload = line[later_label.end() :] if later_label else line
                _, later_value, later_error = _declared_payload(payload)
                if later_value is not None and later_value != d.value:
                    return ExperimentalExtraction(
                        None, None, "conflicting_later_conclusion", tuple(declarations)
                    )
                if later_error is not None:
                    return ExperimentalExtraction(
                        None, None, "unresolved_later_conclusion", tuple(declarations)
                    )
            if re.search(
                r"\bI\s+(?:retract|withdraw|am\s+(?:unsure|uncertain|not\s+sure))\b", line, re.I
            ):
                return ExperimentalExtraction(
                    None, None, "later_answer_qualification_or_retraction", tuple(declarations)
                )
            if (
                _RETRACT.search(line)
                and (answer_context or re.search(r"\b(?:it|that|this|previous)\b", line, re.I))
            ) or (_QUALIFIED.search(line) and (answer_context or deictic)):
                return ExperimentalExtraction(
                    None, None, "later_answer_qualification_or_retraction", tuple(declarations)
                )
    if len(valid_values) > 1:
        status = "conflicting_declarations"
    elif any(d.error is not None for d in declarations):
        status = "invalid_or_ambiguous_declaration"
    elif not declarations:
        status = "missing_explicit_declaration"
    else:
        first = declarations[0]
        return ExperimentalExtraction(first.normalized, first.value, "valid", tuple(declarations))
    return ExperimentalExtraction(None, None, status, tuple(declarations))
