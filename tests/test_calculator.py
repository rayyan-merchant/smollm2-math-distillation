"""Exact arithmetic, malicious inputs and bounded subprocess fuzz checks."""

import ast
import multiprocessing
import random
import string
from fractions import Fraction
from pathlib import Path

import pytest

from tinymath.agent.calculator import (
    Equation,
    check_equation,
    extract_equations,
    final_answer,
    normalize_expr,
    safe_eval,
)


@pytest.mark.parametrize(('expression', 'expected'), [
    ('2*(3+4)', 14), ('1/3 + 1/6', Fraction(1, 2)),
    (r'\frac{3}{4}*8', 6), (r'\frac{1}{\frac{2}{3}}', Fraction(3, 2)),
    ('$1,234,567 + 1$', 1234568), ('0.1+0.2', Fraction(3, 10)),
    ('2^3', 8), ('2**-3', Fraction(1, 8)), ('−2 × 3', -6),
    (r'6 \div 3 + 2 \cdot 4', 10), ('6 ÷ 3', 2),
    ('50%', Fraction(1, 2)), (r'25\% * 80', 20),
    ('(10+15)%', Fraction(1, 4)), ('1/(10+10)%', 5),
    ('200 * (10+15)%', 50), ('-50%', Fraction(-1, 2)),
    ('1e-3', Fraction(1, 1000)), ('2**10', 1024), ('0**0', 1),
])
def test_exact_supported_arithmetic(expression, expected):
    result = safe_eval(expression)
    assert isinstance(result, Fraction)
    assert result == expected


@pytest.mark.parametrize('expression', [
    "__import__('os').system('x')", "open('f')", 'a+1', '(1).__class__',
    '9**9**9', 'x'*10000, 'lambda: 1', '[1,2][0]',
    'True', 'False', 'None', '1j', '1//2', '2%3', '1<2',
    '[x for x in range(3)]', '{1: 2}', '(1,2)', '1/0', '0**-1',
    '2**11', '2**-11', '2**0.5', '1e999999999', '1e101',
    '1,23', '1,234,56', '1_000', r'\sqrt{4}', r'\frac{1}{0}',
    r'\frac{1}', '50%%', '%50', '', ' ', None, 5,
    '1+' * 99 + '1',
])
def test_rejects_invalid_unsafe_or_over_limit_expressions(expression):
    assert safe_eval(expression) is None


def test_malicious_call_cannot_touch_files(tmp_path):
    target = tmp_path / 'must_not_exist'
    assert safe_eval(f"open('{target}', 'w')") is None
    assert not target.exists()


def test_normalization_is_explicit_and_does_not_guess_unknown_commands():
    assert normalize_expr('$2,000 × 3$') == '2000 * 3'
    with pytest.raises(ValueError):
        normalize_expr(r'\unknown{2}')


@pytest.mark.parametrize(('lhs', 'rhs', 'expected'), [
    ('1/3', '0.33', 'ok'), ('2+2', '5', 'bad'),
    ('1/8', '0.12', 'ok'), ('3/8', '0.38', 'ok'),
    ('2+2', '4', 'ok'), ('a+1', '2', 'unparsable'),
    ('1/0', '3', 'unparsable'),
])
def test_equation_status_and_exact_rounding(lhs, rhs, expected):
    assert check_equation(Equation(lhs, rhs, (0, 0))) == expected


@pytest.mark.parametrize('decimals', [-1, 11, True, 1.5])
def test_rounding_precision_is_bounded(decimals):
    with pytest.raises(ValueError):
        check_equation(Equation('1', '1', (0, 0)), decimals)


def test_extracts_prose_and_chained_equations_with_original_spans():
    text = 'We calculate: 2*(3+4) = 14; then 1/3 + 1/6 = 0.5.\n6/2 = 3 = 1+2'
    equations = extract_equations(text)
    assert [(eq.lhs, eq.rhs) for eq in equations] == [
        ('2*(3+4)', '14'), ('1/3 + 1/6', '0.5'), ('6/2', '3'), ('3', '1+2'),
    ]
    for eq in equations:
        assert '=' in text[slice(*eq.span)]
        assert check_equation(eq) == 'ok'


def test_extracts_latex_arithmetic():
    equations = extract_equations(r'Compute: \frac{3}{4} × 8 = 6 dollars.')
    assert len(equations) == 1
    assert check_equation(equations[0]) == 'ok'


@pytest.mark.parametrize('text', ['x+1=2', 'x + 1 = 1', 'a1=2', '1=2x', '1 == 1', '1 <= 2', None])
def test_does_not_treat_symbolic_or_comparison_text_as_arithmetic(text):
    assert extract_equations(text) == []


def test_equation_text_length_is_bounded():
    assert extract_equations('1=1 '*10000) == []


def test_final_answer_uses_shared_box_extraction():
    assert final_answer(r'2+3=5. \boxed{5}') == '5'
    assert final_answer(r'\boxed{1} then \boxed{\frac{1}{2}}') == r'\frac{1}{2}'
    assert final_answer('The final answer is 5') is None
    assert final_answer(r'\boxed{}') is None
    assert final_answer(None) is None


def _fuzz(queue):
    rng = random.Random(43)
    alphabet = string.printable + '×÷−'
    for _ in range(3000):
        expression = ''.join(rng.choices(alphabet, k=rng.randrange(250)))
        safe_eval(expression)
        for eq in extract_equations(expression):
            check_equation(eq)
        final_answer(expression)
    extract_equations('=' * 32768)
    extract_equations('1=1;' * 8192)
    queue.put(True)


def test_random_inputs_finish_without_unhandled_errors_or_hangs():
    context = multiprocessing.get_context('spawn')
    queue = context.Queue()
    process = context.Process(target=_fuzz, args=(queue,))
    process.start()
    try:
        process.join(timeout=15)
        assert not process.is_alive(), 'fuzz worker exceeded 15 seconds'
        assert process.exitcode == 0
        assert queue.get(timeout=1) is True
    finally:
        if process.is_alive():
            process.terminate()
            process.join(timeout=2)
        queue.close()


def test_calculator_has_no_execution_or_data_imports():
    import tinymath.agent.calculator as calculator

    tree = ast.parse(Path(calculator.__file__).read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            assert not (isinstance(node.func, ast.Name) and node.func.id in {'eval', 'exec'})
        if isinstance(node, ast.ImportFrom):
            assert not (node.module or '').startswith('tinymath.data')


def test_random_valid_fraction_arithmetic_matches_independent_operations():
    rng = random.Random(42)
    for _ in range(300):
        a, b, c, d = [rng.randint(1, 100) for _ in range(4)]
        assert safe_eval(f"{a}/{b}+{c}/{d}") == Fraction(a, b) + Fraction(c, d)
        assert safe_eval(f"({a}/{b})/({c}/{d})") == Fraction(a, b) / Fraction(c, d)


def test_exact_decimal_literal_is_not_rounded_through_float():
    assert safe_eval('0.12345678901234567890123456789') == Fraction(
        12345678901234567890123456789, 10**29,
    )
