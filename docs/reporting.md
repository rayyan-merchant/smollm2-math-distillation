# T5.3 results reporting

## Submission closeout

Use the [frozen GSM8K held-out aggregate](../results/final/model_only/aggregate.json)
and [held-out table](../reports/tables/t55_gsm8k_test.csv) for T5.5. Use the
[exploratory validation table](../reports/tables/v6_exploratory_validation.csv),
[V6 report](v6_validation_results.md) and [V6b report](v6b_validation_results.md)
for post-D22 results. Keep held-out and validation plots, intervals and claims
separate. For the active scope, HO-22 binds those aggregate tables and figures.
HO-23 follows independent H18 labeling. The historical multi-benchmark
pipeline below is retained for reference.


The reporting pipeline is implemented for **synthetic fixtures only** until
HO-19, HO-20 and HO-21 pass the normal finish checks. No final benchmark loader,
gold extraction or model execution is involved. Missing expected runs produce
`not available`; corrupt, mismatched or unpaired inputs fail instead of silently
shrinking statistical support.

## Inputs

Place `report_inputs.json` inside the results directory. Version 1 requires:

- `schema_version: 1`, `fixture: true` only for synthetic data.
- `configs`: explicit logical config IDs and expected integer `seeds`. Use stable
  IDs V2, V3a, V4a, V3b, V4b, V6, Q and majority_vote5 for the named comparisons.
  Include both V0 variants and V1 when available. A single deterministic reference
  may declare `fixed_reference: true`; its one actual run is reused explicitly
  against each trained seed, never counted as additional measured runs.
- `selection`: a `{path, sha256}` reference to the frozen validation selection
  export with `basis: "validation"`, `frozen: true`, `reference` (D1) and
  `best_model` (D15). Reporting never chooses either using test accuracy.
- `runs`: descriptors for **existing** accepted prediction JSONL files. Each has
  `path`, `sha256`, `config` (logical ID), `seed`, `split` (`test` or `validation`),
  `benchmark` (`gsm8k_test`, `math500`, `param_test`), `data_sha256` and
  `evaluation_policy_sha256`. `run_config_id` maps a physical run ID to its logical
  config; otherwise the prediction config must match the logical ID. Optional
  `record_benchmark` maps a producer's benchmark label. If prediction rows omit
  `seed` (as existing validation outputs do), provide `run_metadata: {path, sha256}`
  referencing their existing RunLog JSON: seed/config and each row's `run_id` must
  match it. Omit descriptors for
  unreceived runs; retain their expected config/seeds. A claimed but absent or
  hash-mismatched file is an error.

Prediction rows use existing final-evaluator fields: unique `id`, `config_id`,
boolean `correct`, and optional `seed`, `benchmark`, `n_output_tokens`,
`latency_s`. Optional `total_generated_tokens` and `n_candidates` supply D12's
system-compute columns; final-answer length is not substituted for total
candidate-generation tokens. Extra raw-output/gold fields are not used or copied.

All referenced artifacts require expected SHA256 values. Paths and symlinks must
remain inside results. Dataset/policy hashes must match within each reported
comparison support. The shared policy digest describes engine/scorer/protocol
rules; declared experimental interventions such as model weights, V1 prompting
or quantization remain identified separately by their configs and accepted runs.
Formal exports must bind these references to their accepted producer evidence.

Optional `{path, sha256}` references:

- `template_map`: CSV `id,template_id`, exported result-side metadata, never raw
  private templates. Without it, parameterized accuracy remains measurable but
  its interval is unavailable.
- `pool_statistics`: CSV `pool,stage,rows,completion_tokens,removed_rows` (optional
  `auto_flagged_rows,review_pairs`). Preserve ordered stages for the waterfall;
  absent counts stay unavailable. Counts must be nonnegative integers.
- `gpu_ledger`: the existing GPU ledger CSV; optional `api_ledger`: a sanitized
  run-level CSV with unique `run_id,cost_usd`. Private API payloads are not read.
- `run_logs`: a list of `{path, sha256, stage?}` references to existing RunLog JSON.
  Matching IDs fill missing ledger measurements once; conflicts fail, and a run
  is never charged twice merely because both its ledger and log are supplied.
- `budget`: JSON `planned_paid_cap_usd,reserve_usd,hard_total_cap_usd` from the
  actual policy export. Historical unspent cap is unavailable unless the source explicitly
  declares `accounting_complete: true`, all costs exist and an API ledger is supplied.
- `quant_metrics`: producer-aggregated performance CSV with `config,engine,metric,value,unit,
  batch_size,hardware,prompt_set_sha256`. Canonical HF 16-bit/4-bit measurements
  must share hardware, prompt support and units at the same batch size.
  Model-level disk-size/load-time measurements use `scope: model` with blank
  batch/prompt fields, rather than inventing a request batch for those metrics. vLLM
  performance is explicitly a separate reference and never student-accuracy
  substitution evidence. Missing performance evidence remains unavailable.
- `error_categories`: adjudicated aggregate CSV `category,count` from H18/T5.4.
  Reporting creates no human labels.

Worker-hours, producer-reported GPU-hours and provider-charged quota-hours retain
separate columns. GPU-hours are never inferred from device names or wall time.
A missing cost is not zero; a recorded free-tier zero remains a measured zero.
The unspent cap is descriptive historical accounting, not spending clearance or
certification of in-flight liabilities/remaining-chain reserves.
Existing run-log GPU-hour semantics remain the producer's responsibility and
are not reinterpreted as physical allocation hours by this consumer.

## Statistics and outputs

All three benchmarks are reported for every declared config. Table 1 uses
seed-averaged per-item accuracy, 95% percentile bootstrap intervals (10,000
resamples, seed 0), sample seed SD (ddof=1) and the per-seed range. Parameterized
intervals resample templates. These intervals condition on the observed seed set.

Table 2 reports the five named paired contrasts with matched IDs and seeds.
McNemar p-values are per binary seed, not pooled or computed from fractional seed
averages. Parameterized McNemar is unavailable because template-correlated items
do not satisfy the independent-pair model; its cluster-bootstrap contrast remains.
Table 3 preserves pool/waterfall rows; Table 4 combines cost/compute evidence and
budget; Tables 5/6 show solver/voting and 16-bit/4-bit evidence respectively.
The D2 target uses the paired GSM8K test contrast against the frozen D1 reference,
with the exact 10-point boundary rules and per-seed gain range.

Tables emit CSV, Markdown and `report.json` (source hashes, run descriptors and
methods). Figures emit PNG, SVG, plot-data CSV and provenance JSON: accuracy with
intervals, validation vs test, reviewed error categories, accuracy vs output
length. Synthetic outputs are prominently labeled (CSV rows include `evidence_kind`), and empty plots say
`not available`. Existing output directories are never overwritten.

## Commands

CPU fixture development (both input and output directories must be outside repo):

```sh
PYTHONPATH=src python3 scripts/make_tables.py --fixtures \
  --results /tmp/t53-fixture/results --out /tmp/t53-tables
PYTHONPATH=src python3 scripts/make_figures.py --fixtures \
  --results /tmp/t53-fixture/results --out /tmp/t53-figures
```

After actual handoffs are verified, place only accepted result references in
`results/report_inputs.json`, then run without `--fixtures`. The CLI checks
`check_ready.py T5.3 --finish` **before reading predictions**, and requires real
inputs under repository `results/`. Real output paths are restricted to
`reports/tables/` or `reports/figures/` respectively, preventing writes into
locked input artifacts. Use fresh output directories.
Matplotlib is required only by the figures command; no GPU dependency is imported.

The artifact adapters/manifest must be bound to the actual future handoff schemas
before final acceptance. Fixture success does not complete T5.3 or publish HO-22.
