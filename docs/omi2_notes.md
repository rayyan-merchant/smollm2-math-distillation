# OpenMathInstruct-2 discovery

The pinned revision is recorded in [revisions.yaml](../configs/revisions.yaml). The available splits are train, train_1M, train_2M, and train_5M. The first 10,000 rows from the first train_1M shard contained the expected columns problem, generated_solution, expected_answer, and problem_source.

| problem_source | Sample count |
|---|---:|
| augmented_math | 8,372 |
| augmented_gsm8k | 1,369 |
| gsm8k | 129 |
| math | 130 |

The raw discovery export contains the 129 original GSM8K rows from this sample. These counts describe one prefix of one shard and cannot establish the final subset or source ratio for D9. Original GSM8K rows can include the project's 500 held-out validation questions. Remove those overlaps before building any training pool. Record whether an expected answer is original gold or a voted answer when handling augmented questions.
