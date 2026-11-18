# Shared scorer (T2.4)

`tinymath.eval.scorer` exposes `extract_answer`, `normalize_answer`, `gsm8k_gold`,
`is_correct`, and `score_item`. Extraction returns an immutable `Extraction` with
`answer` and `method`. Item scores retain that extraction plus separate correctness,
format-failure and truncation flags. A length-limited output with a complete final
answer can be correct and truncated simultaneously, as specified.

The extractor chooses the last complete balanced boxed answer (nested fractions
included). Otherwise it chooses the last explicit final-answer line, ending at a
newline or sentence boundary. It never falls back to the last unmarked number.
An empty final box/marker does not fall back to an earlier answer.

GSM8K/parameterized answers must be complete numeric literals or fractions. Units,
formatting and percentages are normalized according to D4: `50%` equals `50`, not
`0.5`. Numeric parsing uses Fraction and a bounded grammar, never expression
execution. Math-Verify is used on canonical numeric LaTeX; numeric guards prevent
its permissive rounding from accepting opposite-sign tiny numbers. A numeric
fallback uses relative tolerance 1e-6, with no absolute tolerance around zero.
This declared relative tolerance also applies to large answers, so a tiny change
relative to a huge number can compare equal; digit-mutation checks deliberately
change the first nonzero digit to test clearly incorrect answers.

For MATH-500, callers must pass `benchmark="math500"` to `is_correct` or
`score_item`. This preserves percentage syntax and Math-Verify's own symbolic
comparison behavior. The default `benchmark="gsm8k"` preserves the specified
three-argument call interface; `benchmark="param"` follows the same D4 policy.

## Installed API discovery, 2026-11-14

Discovery is reproducible with:

```sh
python -m tinymath.eval.discover_scorer
```

Observed with the repository's pinned math-verify 0.9.0, latex2sympy2_extended
1.11.0 and SymPy 1.14.0, using synthetic values only:

- `parse` supports `extraction_config`, `fallback_mode`, `extraction_mode`, and
  `parsing_timeout`; `verify` takes gold first, then prediction, and supports
  `timeout_seconds`.
- With `fallback_mode="no_fallback"`, plain `5`, `$5$` and boxed `5` all parse as
  `[5]`; a boxed one-half parses as `[1/2]`. String fallback is disabled so two
  unparseable strings cannot count as a correct math answer.
- Boxed `50%` parses as `[50*(1/100)]`; the installed verifier accepts it against
  both `0.5` and `50`. MATH-500 follows that upstream behavior; the GSM8K/param
  numeric path enforces D4 separately.
- Boxed `1e20` parses as `[1*E*20]`, motivating canonical numeric LaTeX for the
  GSM8K/param path. The unconfigured verifier also accepts `-0.0000001` against
  `0.0000001`, motivating the explicit numeric/sign guard.
- Parsing/comparison timeouts are five seconds. Missing Math-Verify is an
  installation error, not a silent switch to a different scorer.

These notes are separate from `docs/api_notes.md` because that file is a hashed
artifact of published HO-01; changing it would invalidate the bootstrap handoff.
No published handoff artifact is modified by this task.

## Real-validation acceptance, 2026-11-18

HO-06 is READY, acknowledged by Rija, and all artifact hashes match. The
opt-in acceptance tests require that usable handoff and never create substitute
validation rows. Run them in the installed evaluation environment with:

```sh
TINYMATH_SCORER_ACCEPTANCE=1 python -m pytest tests/test_scorer.py -q
```

All **92 scorer tests passed**, with both real-validation checks enabled:
all 500 converted validation gold solutions scored correct; all 500
first-significant-digit mutations scored incorrect. T3.1 is not implemented yet,
so this run uses the T3.1-compatible local conversion fixture explicitly permitted
by T2.4. When Riya's `convert_solution` exists, the test imports it instead.

The locked split stores reasoning in `solution` and the numerical answer in
`gold_answer`. The acceptance test reconstructs the converter's original
`reasoning + "\n#### " + answer` input from those two fields of the same verified
row. It never reads raw exports or changes the locked split. A synthetic regression
covers this schema adapter and removal of calculator spans.

The core scorer was merged in PR #7. T2.4 remains partial pending peer review/merge
of this acceptance-test adapter. HO-07 also needs the remaining harness tasks.
