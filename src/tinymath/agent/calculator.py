"""Bounded exact arithmetic for checking generated working, without executing code."""

import ast
import re
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from tinymath.eval.scorer import extract_answer

MAX_LENGTH = 200
MAX_NODES = 100
MAX_EXPONENT = 10
MAX_BITS = 4096
MAX_TEXT_LENGTH = 32768
_NUMBER = r"(?:\d+(?:\.\d*)?|\.\d+)"
_THOUSANDS = re.compile(r"(?<![\d.,])\d{1,3}(?:,\d{3})+(?![\d,])")
_FRAC = re.compile(r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}")
_TOKEN = rf"(?:{_NUMBER}(?:,\d{{3}})*|\\(?:frac|times|cdot|div)|[ \t$+*/^(){{}}%×÷−-])"
_ARITHMETIC = re.compile(rf"{_TOKEN}+")


@dataclass(frozen=True)
class Equation:
    """An arithmetic equality and its half-open span in the original text."""

    lhs: str
    rhs: str
    span: tuple[int, int]


def normalize_expr(text: str) -> str:
    """Normalize supported notation; percent is division by 100, never modulo.

    Only well-grouped thousands commas are removed. Malformed syntax, unknown
    LaTeX commands and ambiguous percentages raise ValueError.
    """
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_LENGTH:
        raise ValueError("expression must contain 1 to 200 characters")
    value = text.strip().replace("$", "").replace("−", "-")
    for old, new in ((r"\times", "*"), (r"\cdot", "*"), ("×", "*"),
                     (r"\div", "/"), ("÷", "/")):
        value = value.replace(old, new)
    value = _THOUSANDS.sub(lambda m: m[0].replace(",", ""), value)
    while r"\frac" in value:
        updated = _FRAC.sub(r"((\1)/(\2))", value)
        if updated == value:
            raise ValueError("malformed fraction")
        value = updated
        if len(value) > MAX_LENGTH * 4:
            raise ValueError("normalized expression too long")
    value = value.replace(r"\%", "%").replace("^", "**")
    # Percent applies to a number or a parenthesized expression. Repeated postfix
    # percentages are deliberately unsupported rather than guessed.
    if re.search(r"%\s*%", value):
        raise ValueError("repeated percent")
    value = re.sub(rf"({_NUMBER})\s*%", r"(\1/100)", value)
    while "%" in value:
        percent = value.index("%")
        end = percent - 1
        while end >= 0 and value[end].isspace():
            end -= 1
        if end < 0 or value[end] != ")":
            raise ValueError("percent needs a numeric operand")
        depth = 1
        start = end - 1
        while start >= 0:
            depth += (value[start] == ")") - (value[start] == "(")
            if depth == 0:
                break
            start -= 1
        if start < 0:
            raise ValueError("unbalanced percentage")
        value = value[:start] + "(" + value[start:end + 1] + "/100)" + value[percent + 1:]
    if re.search(r"[^0-9eE\s.+*/()-]", value) or len(value) > MAX_LENGTH * 4:
        raise ValueError("unsupported notation")
    return value.strip()


def _bounded(value: Fraction) -> Fraction:
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise ValueError("arithmetic size limit")
    return value


def _calculate(node: ast.AST, source: str) -> Fraction:
    if isinstance(node, ast.Expression):
        return _calculate(node.body, source)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        literal = ast.get_source_segment(source, node) or ""
        # Bound scientific exponents before Fraction allocates large integers.
        if re.search(r"[eE]", literal):
            exponent = literal.lower().split("e", 1)[1]
            if len(exponent.lstrip("+-")) > 3 or abs(int(exponent)) > 100:
                raise ValueError("literal exponent limit")
        return _bounded(Fraction(literal))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        value = _calculate(node.operand, source)
        return -value if isinstance(node.op, ast.USub) else value
    if isinstance(node, ast.BinOp):
        left = _calculate(node.left, source)
        right = _calculate(node.right, source)
        if isinstance(node.op, ast.Add):
            return _bounded(left + right)
        if isinstance(node.op, ast.Sub):
            return _bounded(left - right)
        if isinstance(node.op, ast.Mult):
            return _bounded(left * right)
        if isinstance(node.op, ast.Div):
            return _bounded(left / right)
        if isinstance(node.op, ast.Pow):
            if right.denominator != 1 or abs(right) > MAX_EXPONENT:
                raise ValueError("exponent must be an integer between -10 and 10")
            return _bounded(left ** int(right))
    raise ValueError("unsupported arithmetic node")


def safe_eval(expr: str) -> Fraction | None:
    """Return exact arithmetic or None for invalid/unsafe/over-limit input.

    Every AST node is whitelisted before evaluation. No names, calls, attributes,
    containers, booleans, comparisons, floor division or modulo are permitted.
    """
    try:
        source = normalize_expr(expr)
        tree = ast.parse(source, mode="eval")
        nodes = list(ast.walk(tree))
        allowed = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant,
                   ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.UAdd, ast.USub)
        if len(nodes) > MAX_NODES or any(not isinstance(n, allowed) for n in nodes):
            return None
        return _calculate(tree, source)
    except (ValueError, TypeError, SyntaxError, ArithmeticError, RecursionError):
        return None


def extract_equations(text: str) -> list[Equation]:
    """Find arithmetic equalities in prose; preserve exact original-text spans.

    Chained equalities produce adjacent pairs. Symbolic equations are omitted.
    Long or malformed sides remain unparsable rather than being evaluated.
    """
    if not isinstance(text, str) or len(text) > MAX_TEXT_LENGTH:
        return []
    equations = []
    for equal in re.finditer(r"(?<![<>=!])=(?!=)", text):
        window_start = max(0, equal.start() - MAX_LENGTH - 1)
        left_matches = list(_ARITHMETIC.finditer(text[window_start:equal.start()]))
        if not left_matches or window_start + left_matches[-1].end() != equal.start():
            continue
        left = left_matches[-1]
        right_limit = min(len(text), equal.end() + MAX_LENGTH + 1)
        right = _ARITHMETIC.match(text, equal.end(), right_limit)
        if right is None or (right.end() == right_limit and right_limit < len(text)):
            continue
        match_start = window_start + left.start()
        start = match_start + len(left[0]) - len(left[0].lstrip())
        end = right.end() - len(right[0]) + len(right[0].rstrip())
        lhs, rhs = text[start:equal.start()].strip(), text[equal.end():end].strip()
        # A final prose period is punctuation rather than a second decimal point.
        if rhs.endswith("."):
            rhs = rhs[:-1].rstrip()
            end = equal.end() + len(text[equal.end():end].rstrip()) - 1
        if not lhs or not rhs or not re.search(r"\d", lhs) or not re.search(r"\d", rhs):
            continue
        if (lhs[0] in "+*/^-" and text[max(0, match_start - MAX_LENGTH):match_start].rstrip()
                and text[max(0, match_start - MAX_LENGTH):match_start].rstrip()[-1].isalnum()):
            continue
        if start and (text[start - 1].isalnum() or text[start - 1] == "_"):
            continue
        if end < len(text) and (text[end].isalpha() or text[end] == "_"):
            continue
        equations.append(Equation(lhs, rhs, (start, end)))
    return equations


def check_equation(eq: Equation, decimals: int = 2) -> Literal["ok", "bad", "unparsable"]:
    """Compare exactly, then round both Fractions using ties-to-even rounding."""
    if type(decimals) is not int or not 0 <= decimals <= 10:
        raise ValueError("decimals must be an integer from 0 to 10")
    left, right = safe_eval(eq.lhs), safe_eval(eq.rhs)
    if left is None or right is None:
        return "unparsable"
    return "ok" if left == right or round(left, decimals) == round(right, decimals) else "bad"


def final_answer(text: str) -> str | None:
    """Reuse shared extraction, requiring a boxed final answer for this API."""
    if not isinstance(text, str) or len(text) > MAX_TEXT_LENGTH:
        return None
    result = extract_answer(text)
    return result.answer if result.method == "boxed" else None
