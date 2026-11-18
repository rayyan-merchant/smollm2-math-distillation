# Evaluation statistics (T5.1)

`tinymath.eval.stats` uses NumPy and Python's standard library only. Scores are
finite per-item values in [0, 1]; callers must align question ids before passing
paired arrays. Outputs use probability units: multiply a difference or interval
by 100 when reporting percentage points.

- `wilson_ci(k, n, z=1.96)` returns a Wilson score interval for an integer number
  of successes. Fractional seed-averaged success counts are not valid inputs.
- `paired_bootstrap(a, b, n_boot=10000, seed=0, clusters=None)` returns the observed
  mean of **a minus b** and a percentile 95% interval. Both scores for an item
  always move together. An independent generator leaves global RNG state intact.
- With `clusters=template_ids`, the bootstrap samples the observed number of
  templates with replacement and retains every instance of each drawn template.
  Repeated draws repeat the whole template. Unequal template sizes retain item
  weights; both the point estimate and each resampled statistic are means over
  items, not unweighted means of template means.
- `mcnemar_exact(a, b)` returns the two-sided exact binomial McNemar p-value,
  considering only discordant pairs. It uses neither a continuity correction nor
  a mid-p adjustment. Equal or absent discordance gives p=1. Inputs must be binary;
  fractional seed averages are rejected rather than silently thresholded.
- `seed_average(scores_by_seed)` accepts a mapping of seed ids to score vectors
  or a sequence of score vectors, with seeds on rows and aligned items on columns.
  It returns one mean per item. Callers must enforce the same seed set across
  compared configs; bare arrays cannot prove seed/item identity.

Bootstrap intervals over seed-averaged scores condition on that observed seed
set. They do not independently resample training seeds. Report per-seed spread
alongside them, as D2/D13 require. McNemar's binary requirement is separate from
bootstrap support for fractional scores; do not threshold averages to make a
McNemar input. Report-layer selection of binary per-seed comparisons must remain
explicit.

Tests use numerical Wilson/binomial references, exact limiting cases,
deterministic paired resampling, a hand-built unequal-template example, global
RNG isolation and invalid-input checks. No dataset or model output is required.
