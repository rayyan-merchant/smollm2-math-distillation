# T5.4 and H18 GSM8K error analysis

The submission sample is 100 distinct GSM8K test questions for which frozen
V2 epoch 3, seed 0, was incorrect. Sample uniformly without replacement from
the sorted eligible IDs with seed 0. Pair V0 five-shot, seed 0, on the same
questions. This is a conditional error sample. The participant workflow uses
only saved private final-evaluation artifacts.

## Private sampling and labeling

1. A human with access to the private T5.5 output restores the V2 and
   V0_five_A summaries and predictions into the example directories below.
   Preserve the original result directory structure under an ignored
   `.cache/h18-private/` workspace. This keeps the published HO-19 aggregate
   directory hash intact. Keep predictions, questions, references and review
   sheets private. Leave locked benchmark data unmounted.
2. From current main, run the command below. The sampler checks readiness,
   the published summary hashes, prediction hashes, matching freeze and item
   support. It writes an immutable sample manifest and an unlabeled CSV.

```sh
python -m tinymath.analysis.error_sample sample --gsm8k-only --private-root .cache/h18-private \
  --best-dir .cache/h18-private/results/final/model_only/V2/seed_0 \
  --v0-dir .cache/h18-private/results/final/model_only/V0_five_A/seed_0 \
  --best-config V2 --v0-config V0_five_A --sampling-seed 0
```

3. Run `python -m tinymath.analysis.error_sample split-review`. Give each human
   only their private `reports/audit/errors_reviewer_a.csv` or
   `reports/audit/errors_reviewer_b.csv`. Edit only the `label` and `notes` columns.
   Each person labels all 100 rows independently using one primary category:
   arithmetic slip, misread quantity, wrong operation or setup, missing step,
   invented number, scorer or extraction error, truncation or looping, or
   format failure. Use the first material error when more than one applies.
   Add optional notes and return each sheet before seeing the other labels.
4. Preserve the two first-pass sheets and run
   `python -m tinymath.analysis.error_sample merge-review`. The command matches
   rows by benchmark, ID and content hash and refuses incomplete labels. Keep
   adjudication separate so first-pass agreement remains reproducible.
5. Run `python -m tinymath.analysis.error_sample summarize`. Review the
   aggregate label counts, agreement, Cohen's kappa, discrepancies and any
   scorer incident flags. Escalate scorer incidents under freeze change
   control. Publish only `reports/audit/errors_summary.json` in HO-23
   after H18 and T5.4 are accepted.

The historical three-benchmark fixture path remains available for regression
coverage. It is outside the active GSM8K-only submission.
