# T5.4 error analysis — CPU preparation

Implemented and tested on synthetic saved predictions only. No final data,
real error sheet, human labels or model execution were accessed or produced.

The sampler chooses exactly 50 GSM8K-test,25 parameterized-test and25 MATH-500
errors using a local seeded RNG on sorted IDs. It stops if any stratum lacks
support, rather than silently shrinking/rebalancing it. Baseline and best must
have identical benchmark/ID support and question/gold context. Each stream has
one explicit config/seed; seed repetitions are not pooled as new questions.
The human supplies the accepted D15 best configuration and D1 reference IDs.

Two independent H18 labelers choose one of the eight specified primary error
categories and may add notes. Labels start empty and incomplete labels cannot
produce a summary. Sampled content hashes bind the review to its source; only
label/note columns are editable. Summary reports each labeler's counts, observed
agreement, Cohen kappa (null when undefined), remaining disagreements and a
parameterized-template breakdown. A scorer/extraction-error label raises an
explicit incident-review flag; it does not trigger an automatic scorer change.
The V0 comparison uses the same sampled questions and is labeled conditional on
best-model errors, not a population accuracy comparison.

## Production prerequisites and commands

Both commands run official T5.4 finish-readiness before opening results. HO-19,
actual identity/freshness and parent requirements remain enforced. Saved model-only
summaries must bind genuine final predictions, current frozen-config hash, matching
freeze/scorer/data policies and explicit config/seed IDs. Symlinked/escaping input
files and preexisting review outputs are rejected. No test dataset loader or model
is imported by the sampler. There is no raw-test lookup to enrich older outputs.

The small T5.2 integration adds question and template_id to private saved final
predictions while the existing human-authorized final loader is already open.
It changes neither generation nor scoring and does not run final evaluation.
Its source remains part of final freeze verification. Do not regenerate historical
predictions or reread locked tests as an agent to fill missing context.

After genuine final runs and HO-19 acceptance, using the actual accepted IDs:

```sh
python3 -m tinymath.analysis.error_sample sample \
  --best-dir results/final/model_only/ACCEPTED_BEST/seed_0 \
  --v0-dir results/final/model_only/ACCEPTED_V0/seed_0 \
  --best-config ACCEPTED_BEST --v0-config ACCEPTED_V0 \
  --best-seed 0 --v0-seed 0 --sampling-seed 0
```

This creates private reports/audit/errors.csv and errors.manifest.json. Keep
raw questions/outputs/gold and human review sheets out of Git. Both H18 labelers
fill their own columns independently; reconcile disagreement transparently.
Then, with the same accepted-result prerequisites:

```sh
python3 -m tinymath.analysis.error_sample summarize
```

This writes errors_summary.json without overwriting an existing summary. The
manifest and row hashes protect source identity across CSV editing. Neither
command completes a task, signs a gate or publishes a handoff. T5.4 stays partial
until actual results, human labeling and summary acceptance are complete.
The pilot's AI-assisted review-method exception does not waive H18.

Focused evidence is in results/runs/t54-error-analysis-preparation-20261130.json.
