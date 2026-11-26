# Safe calculator (T6.1)

Import from `tinymath.agent.calculator`. This module uses no dataset, gold-answer
fields, model execution, external process or raw-text evaluation. It imports the
shared scorer's answer extraction so boxed-answer parsing stays consistent.

- `normalize_expr(text)`: normalize arithmetic notation, or raise `ValueError`.
- `safe_eval(expr)`: return an exact `fractions.Fraction`, or `None` on rejection.
- `extract_equations(text)`: return immutable `Equation(lhs, rhs, span)` records.
  Spans are half-open character offsets into the original string. Chained
  equalities produce adjacent pairs; equations do not span newlines. Symbolic
  equations are unsupported. This is a conservative arithmetic extractor, not
  a parser for arbitrary mathematical prose.
- `check_equation(eq, decimals=2)`: return `ok`, `bad` or `unparsable`. Compare
  exactly first, then round both rational values using ties-to-even rounding.
  Precision must be an integer from 0 through 10.
- `final_answer(text)`: return the last complete boxed answer via the shared
  scorer, or `None`. Marked but unboxed answers are not returned by this API.

Supported arithmetic: addition, subtraction, multiplication, division, integer
powers, unary signs, parentheses, decimal literals and scientific notation
with literal exponent magnitude at most 100. `\times`, `\cdot`, `×`, `\div`,
`÷`, `\frac{a}{b}`, `^`, dollar delimiters and valid thousands grouping are
normalized. Nested fractions are supported. Decimal literals are converted from
source text directly to rational values, without binary floating-point rounding.

Percent means division by 100: `50% = 1/2`, `25% * 80 = 20`, and
`1/(10+10)% = 5`. It is distinct from the scorer's benchmark answer convention
(D4). Modulo and repeated percent signs are unsupported. Parenthesized percent
operands remain grouped after normalization. Unknown syntax is rejected.

Bounds: 200 source characters, 800 normalized characters, 100 AST nodes, integer
power exponent magnitude at most 10, and 4,096 bits per rational numerator or
denominator after each operation. Text helpers accept at most 32,768 characters.
Calls, names, attributes, indexing, containers, comprehensions, comparisons,
booleans, complex numbers, floor division and all other AST nodes are rejected.
No `eval`, `exec` or raw-text `sympify` is used.

Run CPU acceptance checks with:

```sh
python -m pytest tests/test_calculator.py -q
```

The tests include all TASKS.md rejection examples, exact rational and percent
cases, equation statuses/spans, independent randomized rational comparisons,
and 3,000 seeded random strings in a subprocess with a 15-second timeout.

HO-10 is drafted after peer review, merge and task completion; it is published
by Rija and acknowledged by Rayyan before producer code consumes the calculator.
