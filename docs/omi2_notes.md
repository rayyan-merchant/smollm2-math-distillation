# OpenMathInstruct-2 discovery

The pinned revision is recorded in [revisions.yaml](../configs/revisions.yaml). The available splits are train, train_1M, train_2M, and train_5M. The first 10,000 rows from the first train_1M shard contained the expected columns problem, generated_solution, expected_answer, and problem_source.

| problem_source | Sample count |
|---|---:|
| augmented_math | 8,372 |
| augmented_gsm8k | 1,369 |
| gsm8k | 129 |
| math | 130 |

The raw discovery export contains the 129 original GSM8K rows from this sample. These counts describe one prefix of one shard and cannot establish the final subset or source ratio for D9. Original GSM8K rows can include the project's 500 held-out validation questions. Remove those overlaps before building any training pool. Record whether an expected answer is original gold or a voted answer when handling augmented questions.

## Pinned release card review (T3.2)

Read the [release card at the pinned revision](https://huggingface.co/datasets/nvidia/OpenMathInstruct-2/blob/469216e3f46f4dacf476b382e192485ea51a143e/README.md).
Its downloaded README SHA256 is
`8d0513c2f85e6ee1258f109017c2565f638cc10a72f1ffbee34ab8601c0dc199`.

The card describes synthetic solutions and new problem/solution pairs generated
with Llama-3.1-405B-Instruct. Original problems have dataset gold answers;
augmented problems have majority-voted reference answers. It describes the
smaller splits as fair downsampled subsets and supplies a contamination explorer.
It does not establish that this project's validation or test sets were removed.
It explicitly says extremely long questions were not filtered from the release
and recommends filtering them during preparation. No further filtering guarantee
or licence interpretation is inferred here; H2 remains a human review.

## Ingestion preview and D9 boundary

After `check_ready.py T3.2` passes, run from an installed checkout (or set
`PYTHONPATH=src`):

```sh
python -m tinymath.data.omi2 --split train_1M --limit 10000
```

This reads at most 10,000 source rows with the pinned dataset revision. It is an
exploratory prefix, not a representative random sample or a final D9 subset.
Outputs are ignored `data/pools/omi2_ingest/preview.jsonl` and tracked aggregate
`reports/omi2_stats.json`. Existing outputs are refused; use fresh `--out` and
`--report` paths for a new preview. Streaming bounds rows yielded to ingestion,
not the provider's Parquet row-group bytes or network metadata requests.

The mapper retains only `gsm8k` and `augmented_gsm8k`, rejects unknown source
labels, removes normalized validation matches from both sources, and requires
every remaining original question to map to the locked training split. Counts
include input sources, retained sources/gold kinds, removals, and remaining
validation overlaps. IDs bind the dataset revision, split and source position;
repeated solutions to one problem share a problem ID. The preview is not deduped,
balanced, budget matched or completion-length filtered.

Original records use the locked training gold; the dataset's expected answer is
retained verbatim in metadata. Augmented records carry their voted reference in
the pool schema's `gold_answer` slot with `meta.gold_kind='voted'`; it must not be
treated as ground-truth evidence. `final_answer` stays empty and `verified=false`:
extraction/verification waits for HO-07/T3.6. Completion lengths use the pinned
student tokenizer. The report binds the output, split inputs and revision config
by SHA256. No held-out answer files, parameterized templates, scorer or prompts
are used by this task.

T3.2 must remain partial until humans decide D9 from these notes and sufficient
source coverage. The final subset, original/augmented ratio and sampling step
have not been selected or implemented. An original-only discovery export cannot
establish an augmented-source ratio. Full decontamination remains T3.4.

## Measured preview, 24 November 2026

Aggregate evidence: `results/runs/t32-omi2-preview-20261124.json` and
`reports/omi2_stats.json`. The first 10,000 `train_1M` rows contained 129 original
and 1,369 augmented GSM8K records. Nine original validation overlaps were removed;
1,489 records remain (120 original/gold and 1,369 augmented/voted), with zero
remaining normalized validation overlaps and 266,343 completion tokens. Other
sources account for 8,502 excluded rows. All retained original questions mapped
to locked training IDs. Independent export checks confirmed unique record IDs,
the content hash, counts and zero validation overlaps.

The first attempted preview stopped before output creation on an empty answer in
an excluded `augmented_math` row. Source filtering now precedes answer validation;
a regression test covers that case. GSM8K rows retain strict required-field checks.
Local validation used datasets 5.1.0 and the pinned student tokenizer; this is not
a replay of the complete GPU environment. The temporary dependency installation
reported a NumPy/SciPy compatibility warning; no GPU or training stack was used.

This preview has only 120 original solutions after validation removal, so it
cannot supply the planned roughly 5,000-row original-only pool. Its prefix bias
does not justify selecting an augmented ratio. D9 needs an explicit team choice
and, if necessary, broader source coverage before final sampling.

The initial implementation left its Python processes alive after reporting.
Those original runs did not establish clean teardown. The investigation and
replacement reader are described below; original output evidence is preserved.

## Shutdown investigation and synchronous reader

A native sample of the hanging process places its main thread in
`libarrow.2600`'s `ThreadPool::Shutdown` during C++ static destruction. Explicitly
closing the dataset iterator did not fix the live hang. A second control disabled
Parquet prebuffering in the Dataset scanner and also hung. These controls rule
out claiming either change alone solved this environment's issue.

The replacement lists shard paths at the pinned revision with `HfApi`, then
opens each through `HfFileSystem`. It uses
`ParquetFile(pre_buffer=False).iter_batches(use_threads=False)` and explicitly
closes batch iterators, Parquet readers and file handles on row-limit completion
or error. The outer CLI closes its stream when record validation fails as well.
Shard ordering, source row IDs, mapping, exclusions and token counting are
unchanged. No library locks or model-generation code are changed.

The interfaces were checked against the installed Hugging Face Hub signatures,
the installed Arrow API and the [Arrow ParquetFile documentation](https://arrow.apache.org/docs/python/generated/pyarrow.parquet.ParquetFile.html).
[Arrow issue 48137](https://github.com/apache/arrow/issues/48137) describes a
similar native shutdown stack; that similarity is not proof of its exact cause
on this machine. This fix avoids the observed scanner path rather than claiming
an upstream library repair.

Live verification is recorded in
`results/runs/t32-shutdown-verification-20261124.json`: the replacement CLI
processed the same 10,000 source rows, exited normally with code 0 within the
180-second check, and produced exactly the original JSONL SHA256. The new
aggregate is `results/runs/t32-shutdown-fixed-preview-20261124.json`. The original
export, aggregate and manifest were not replaced. This verifies
the tested reader path on the local environment, not every platform/library
combination. The CPU suite passed 707 tests with 16 existing opt-in/private-input
checks skipped and five live-named tests deselected; scoped and full Ruff passed.

## D9 coverage audit

```sh
python -m tinymath.data.omi2 --split train_1M --limit 1000000 \
  --coverage-only --report results/runs/t32-omi2-train1M-coverage-20261124.json
```

Coverage mode reads only `problem` and `problem_source`. It writes aggregates
without candidate solutions, token counting or any final sampling. It reports
source counts, validation removals, distinct retained problems, and available
solution rows after the existing two-per-problem cap. These are availability
counts before downstream answer, length, hygiene, deduplication and complete
decontamination checks; they do not guarantee the size of the final verified
pool. A fixed ratio still requires the D9 team decision.

The full pinned `train_1M` audit completed successfully with 1,000,000 input rows:
14,764 original GSM8K solution rows, 988 validation-overlapping originals removed,
13,776 original rows remaining across 6,930 distinct training questions, and
13,776 original rows after the two-per-problem cap. The audit's aggregate report
also records augmented-source availability. No remaining original question was
outside the locked training set. No final examples or ratio were selected.
The concrete proposed D9 value, rationale and required approvals are in
[omi2_d9_proposal.md](omi2_d9_proposal.md).

## Governed final ingestion export

D9 was approved and merged through PR #29. `configs/data/omi2.yaml` records the
exact merged decision row hash, merge commit, dataset revision and source policy.
Final mode requires that decision on origin/main and an identical local row,
refuses a different pin/split/source ratio, and requires the complete approved
source scan. A local DECIDED edit does not authorize final mode.

```sh
python -m tinymath.data.omi2 --split train_1M --limit 1000000 --final \
  --selection-config configs/data/omi2.yaml \
  --out data/pools/omi2_ingest/final_candidates.jsonl \
  --report results/runs/t32-final-ingestion-20261124.json
```

The final candidate selection retains original GSM8K-source rows only, removes
validation overlaps, and uses seed 0 to choose at most two candidates per problem
without preferring short solutions. The output retains the available capped
candidate set for T3.12, rather than prematurely dropping candidates to the
roughly 5,000-row training-pool target. Raw/verified pool assembly, answer
verification, hygiene, length filtering, complete decontamination and token
budget matching remain their existing downstream tasks. The output is unverified
ingestion candidates, not frozen raw/verified training pools.

If fewer than 5,000 candidates remain before those later stages, final mode stops
for a team decision and never inserts augmented rows. The report records source
counts, gold-kind counts, seed/cap, source completeness, config/approval hashes,
completion tokens, output hash and remaining validation overlap. Original preview
and shutdown evidence files are preserved. Existing output/report paths are
refused, so another execution requires an explicit fresh path.

### Final export acceptance

The real complete-source run exited 0. The saved candidate file contains 13,776
original/gold rows over 6,930 locked training questions, with 84 single-candidate
and 6,846 two-candidate problems. All available original candidates already fit
the cap, so the seeded cap step removed none. The source-policy filter excludes
138,547 augmented-GSM8K rows and 846,689 non-GSM8K rows; 988 original validation
matches are removed. The final saved export has **zero validation overlap**.

Independent validation re-read the actual JSONL, verified unique IDs and source
positions, source/gold-kind policy, training question/gold linkage, cap, file hash,
source/config binding and every completion-token count. Counts match the prior
full-source coverage audit. Total completion tokens are 2,248,879 under the
existing HO-02 tokenizer factory. The export is 16,789,781 bytes with SHA256
`c7a4cbbf37b0d626e9744c984922a80c03d193330250b96183e8cb7f435d3031`.

Final statistics are in `reports/omi2_stats.json`; the original preview statistics
were archived under `results/runs/t32-preview-stats-before-final-20261124.json`.
`reports/pools/omi2_ingestion_manifest.json` identifies only the final candidate
artifact. Acceptance evidence is `results/runs/t32-final-ingestion-20261124.json`
and `t32-final-export-verification-20261124.json`. The final CPU suite passed 722
tests (16 opt-in/private-input checks skipped, five live-named checks deselected),
including 56 focused ingestion cases. Nonfatal public-source read timeouts were
handled by the existing client retry path; no dataset pin or selection was changed.

### Tokenizer configuration review for Rayyan

The independent recount first used the raw pinned tokenizer.json directly and
found differing lengths in 1,389 rows (2,246,723 total tokens versus the stored
2,248,879). Discovery showed that the existing HO-02 AutoTokenizer factory
constructs GPT2Tokenizer with a different effective pre-tokenizer/merge graph
than that standalone JSON. A separate native Tokenizer reconstructed from the
factory's resolved backend matches **every exported count**. No utility behavior,
model pin, source completion or stored count was changed to obtain agreement.

Both configurations, versions and hashes are preserved in
`results/runs/t32-tokenizer-configuration-audit-20261124.json`. Validation is
explicitly against the prescribed existing factory, not an assertion that the
raw JSON and factory are equivalent. This is not proof of a model/engine failure.

Message for Rayyan: "T3.2 export uses the unchanged HO-02 factory and its counts
match the resolved native backend for all rows. Standalone tokenizer.json gives
different lengths in 1,389/13,776 rows. Please confirm training and pool budgeting
use the same intended configured backend before training/token-budget freeze;
review the recorded configs/versions before proposing any utility change."
