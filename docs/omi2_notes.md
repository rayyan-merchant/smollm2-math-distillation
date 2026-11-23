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

Runtime limitation: both real attempts left their Python process alive after
printing the exception or completed report. The exact task-owned processes were
terminated after export verification. The cause has not been established;
streaming shutdown needs investigation before larger unattended runs. The saved
counts and independently verified export remain valid, but this preview does not
establish clean process teardown.
