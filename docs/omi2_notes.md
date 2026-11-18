# OpenMathInstruct-2 discovery

The pinned revision is recorded in [revisions.yaml](../configs/revisions.yaml). The available splits are train, train_1M, train_2M, and train_5M. The first 10,000 rows from the first train_1M shard contained the expected columns problem, generated_solution, expected_answer, and problem_source.

| problem_source | Sample count |
|---|---:|
| augmented_math | 8,372 |
| augmented_gsm8k | 1,369 |
| gsm8k | 129 |
| math | 130 |

The raw discovery export contains the 129 original GSM8K rows from this sample. These counts describe one prefix of one shard and cannot establish the final subset or source ratio for D9. Original GSM8K rows can include the project's 500 held-out validation questions. Remove those overlaps before building any training pool. Record whether an expected answer is original gold or a voted answer when handling augmented questions.

## T3.2 pinned-release inspection, 2026-11-19

The pinned release describes original GSM8K/MATH problems with generated solutions, plus generated problem-solution pairs. Original `expected_answer` values are dataset ground truth, while augmented values come from majority voting. Its smaller 1M, 2M, and 5M splits are described as fair downsamplings. The card says the release retained extremely long questions and recommends filtering them during preparation. It also provides a benchmark-similarity explorer. Our project applies its own validation exclusion and later hygiene/decontamination stages. [Pinned dataset card](https://huggingface.co/datasets/nvidia/OpenMathInstruct-2/blob/469216e3f46f4dacf476b382e192485ea51a143e/README.md)

The live Parquet inspection confirmed the four string fields `problem`, `generated_solution`, `expected_answer`, and `problem_source`. The first `train_1M` shard has 333,334 rows across 334 row groups. T3.2 examined its first 10,000 rows. The source counts matched the earlier discovery table above. These are prefix counts for one of three shards in `train_1M`. [Machine-readable inspection report](../reports/omi2_stats.json)

| GSM8K source | Examined candidates | Validation matches removed | Retained candidates | Unique retained problems | Answer reference |
|---|---:|---:|---:|---:|---|
| `gsm8k` | 129 | 9 | 120 | 120 | Gold from the matching locked train problem |
| `augmented_gsm8k` | 1,369 | 0 | 1,369 | 1,362 | Voted `expected_answer` |

The ingest excluded 8,502 MATH-type rows and removed nine distinct validation questions. Every retained original-source question matched a locked training question. The discovery export contains 1,489 candidates across 1,482 problem IDs, with 266,343 completion tokens counted using the pinned student tokenizer. Repeated candidates remain available for the later deduplication stage.

Each candidate preserves the original `problem_source` and `expected_answer`, the `gold_kind`, source revision, shard, and row ordinal. Original-source gold answers come from the matched locked train records. Augmented references remain marked `voted`. Candidates have `verified=false` and an empty `final_answer` until extraction and verification through the shared harness in T3.6.

Reproduce the bounded inspection from the repository root with `python -m tinymath.data.omi2 --subset train_1M --max-rows 10000`. The local candidate JSONL is ignored by Git, and its hash is in the tracked report. The range reader is shared with the existing raw downloader and retries bounded reads after transient network failures.

### D9 still needs a team decision

Record the subset name and the fixed original-to-augmented ratio in D9. The table provides discovery-prefix evidence for that discussion. Final subset ingestion and ratio sampling follow the recorded decision, with the same ratio used for raw and verified conditions. T3.2 remains partial until those steps are completed. The current export is explicitly labeled `discovery_prefix`, with `complete_subset=false` and `final_D9_sample=false`.
