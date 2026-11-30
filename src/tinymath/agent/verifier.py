"""Conservative tool-free checks of written arithmetic, not mathematical correctness."""

import re
from dataclasses import dataclass
from fractions import Fraction

from tinymath.agent.calculator import MAX_TEXT_LENGTH, check_equation, extract_equations
from tinymath.eval.scorer import (
    _BOX,
    _MARKER,
    _group,
    _numeric_value,
    extract_answer,
    normalize_answer,
)

CHECKS = frozenset({"C1", "C2", "C3", "C4", "C5"})
DEFAULT_CHECKS = frozenset({"C1", "C2", "C3"})
_NUMBERS = re.compile(
    r"\\frac\s*\{[+-]?\d+\}\s*\{[+-]?\d+\}"
    r"|(?<![\w.])[+-]?(?:\d{1,3}(?:,\d{3})+|\d+|\.\d+)(?:\.\d+)?(?:/\d+)?"
)


@dataclass(frozen=True)
class CheckResult:
    passed: bool
    detail: str


@dataclass(frozen=True)
class VerifierResult:
    passed: bool
    checks: dict[str, CheckResult]
    final_answer: str | None


def number_values(text: str) -> list[Fraction]:
    """Read bounded numeric literals/fractions only; never execute a text expression."""
    values = []
    for match in _NUMBERS.finditer(text[:MAX_TEXT_LENGTH]):
        value = _numeric_value(normalize_answer(match.group()))
        if value is not None:
            values.append(value)
    return values


def verify(question: str, solution: str, *, enabled: frozenset[str] = DEFAULT_CHECKS,
           finish_reason: str = "stop", answer_format: str = "legacy-v1") -> VerifierResult:
    """Check the supplied text. No dataset, model or correctness reference is read.

    C1 is vacuously satisfied when no arithmetic equalities were extractable; C2
    still requires explicit answer support. C4/C5 are optional heuristics, disabled
    by default pending D12 tuning. C3 uses the unchanged legacy-v1 scorer extraction policy.
    """
    if (not isinstance(enabled, frozenset) or not enabled or not enabled <= CHECKS
            or answer_format != "legacy-v1"):
        raise ValueError("known enabled checks and legacy-v1 extraction policy required")
    if not isinstance(question, str) or not isinstance(solution, str):
        raise TypeError("question and solution must be text")
    if len(question) > MAX_TEXT_LENGTH or len(solution) > MAX_TEXT_LENGTH:
        return VerifierResult(False, {c: CheckResult(False, "text limit exceeded")
                                      for c in sorted(enabled)}, None)
    if finish_reason not in {"stop", "length"}:
        raise ValueError("explicit stop/length finish reason required")
    boxes = list(_BOX.finditer(solution))
    extraction = extract_answer(solution)
    answer = extraction.answer
    value = _numeric_value(normalize_answer(answer)) if answer is not None else None
    # Exclude the answer declaration itself so C2 is not satisfied tautologically.
    declarations = ([m for m in boxes if _group(solution, m.end() - 1) is not None]
                    if extraction.method == "boxed" else list(_MARKER.finditer(solution)))
    working = solution[:declarations[-1].start()] if declarations else ""
    # C1 checks every written equation, including any after the answer box.
    equations = extract_equations(solution)
    arithmetic = [check_equation(eq) for eq in equations]
    support = number_values(working)
    checked = {
        "C1": CheckResult("bad" not in arithmetic,
                          f"{arithmetic.count('bad')} bad / {len(equations)} extracted equations; "
                          f"{arithmetic.count('unparsable')} unparsable ignored"),
        "C2": CheckResult(value is not None and value in support,
                          "answer must occur as a numeric value in preceding working"),
        "C3": CheckResult(value is not None and finish_reason == "stop",
                          "legacy-v1 numeric declaration and a natural stop required"),
    }
    if "C4" in enabled:
        supplied = number_values(question)
        first = next((line for line in working.splitlines() if line.strip()), "")
        used = number_values(first)
        allowed = set(supplied) | {Fraction(0), Fraction(1), Fraction(100)}
        if len(supplied) <= 32:
            for left in supplied:
                for right in supplied:
                    allowed.update((left + right, left - right, left * right))
                    if right:
                        allowed.add(left / right)
        checked["C4"] = CheckResult(
            len(supplied) <= 32 and all(v in allowed for v in used),
            "first-step literals must be question numbers, identities/percent scale, "
            "or one pairwise +,-,*,/ derivation; heuristic only",
        )
    if "C5" in enabled:
        applicable = bool(re.search(r"\bhow many\b", question, re.I))
        checked["C5"] = CheckResult(
            not applicable or (value is not None and value >= 0 and value.denominator == 1),
            "how-many answers must be nonnegative whole numbers; heuristic only",
        )
    selected = {key: checked[key] for key in sorted(enabled)}
    return VerifierResult(all(item.passed for item in selected.values()), selected,
                          answer if value is not None else None)
