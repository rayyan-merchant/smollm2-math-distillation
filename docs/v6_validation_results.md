# V6 GSM8K validation results

Frozen V2 epoch 3, seed 0, 100 predeclared validation questions and one shared
stream of five candidates per question. This exploratory validation experiment
is separate from T5.5.

| Method | Correct | Accuracy | Mean candidates used | Mean generated tokens used |
|---|---:|---:|---:|---:|
| Greedy | 22/100 | 22% | 1.00 | 121.24 |
| Majority vote@5 | 22/100 | 22% | 5.00 | 538.65 |
| V6 | 19/100 | 19% | 2.30 | 284.65 |

V6 was 3 percentage points below each baseline. The paired bootstrap 95%
intervals were [−8, +1] pp versus greedy and [−7, 0] pp versus majority.
V6 used majority fallback on 17 questions. Its candidate and token
consumption reflects algorithmic early stopping over saved outputs. Each run
physically generated 500 candidates and 53,865 tokens.

## Reproducibility

Private Kaggle validation versions 2 and 3 completed on a single Tesla T4
each in 1,736.18 and 1,750.62 worker seconds. Both passed the pinned runtime
checks, recorded zero compile calls, and produced byte-identical candidate
files and identical metrics. The candidate file SHA-256 is
`2bbbdd75fc7142aceae85f2f3309c37604b831d253808a1161e7047e476e2d08`.
Version 1 was cancelled, with cause and elapsed time unknown and no recoverable
metrics. See the [aggregate records and receipt hashes](../reports/tables/v6_validation_diagnostics.json).
Raw validation rows, outputs and per-question diagnostics remain private.

## CPU diagnostics

The frozen comparator replayed existing candidates in their original order.
For GSM8K, the local replay used the scorer's necessary numeric match test and
its equivalent numeric fallback. It reproduced the entire official metrics
object before computing additional diagnostics.

| Candidate depth | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|
| Oracle pass by depth | 22% | 25% | 28% | 29% | 31% |
| Correct at that exact position | 22% | 11% | 14% | 11% | 13% |

V6 missed 12 questions with an available correct candidate. On 7 of these,
an incorrect early acceptance hid 12 later correct candidates. Across the full
stream, the verifier rejected 14 correct candidates across 10 questions, with
8 rejections in the consumed prefixes. On 6 V6 misses, a correct candidate
was rejected in the consumed prefix. All correct candidates were rejected on
6 missed questions. The premature-stop and rejection counts overlap.

| Rule | Correct pass | Correct fail | Incorrect pass | Incorrect fail |
|---|---:|---:|---:|---:|
| C1 arithmetic | 57 | 14 | 219 | 210 |
| C2 answer support | 71 | 0 | 401 | 28 |
| C3 format and termination | 71 | 0 | 413 | 16 |

Rule counts overlap. Combined verifier counts were 57 true positives, 203
false positives, 14 false negatives and 226 true negatives, for 21.9%
precision and 80.3% recall.

| Transition | Both wrong | First wrong, second right | First right, second wrong | Both right |
|---|---:|---:|---:|---:|
| Greedy → majority | 75 | 3 | 3 | 19 |
| Greedy → V6 | 77 | 1 | 4 | 18 |
| Majority → V6 | 78 | 0 | 3 | 19 |

## Proposed V6b semantic-verifier feasibility test

Pass@5 gives a **31% observed selection ceiling**, 12 pp above V6 and 9 pp
above either baseline. Keeping C3 as a hard gate preserves that ceiling.
Requiring every current rule before semantic selection lowers the optimistic
ceiling to 26% even with majority fallback. These are oracle bounds. Actual
semantic-judge accuracy is unknown.

If separately authorized, run one fixed, exploratory replay on these 100
questions. Predeclare one model revision and rubric. Give the judge only the
question, existing C3-eligible candidates with neutral indices, and C1/C2 check
summaries. Use C1/C2 as evidence. Require a candidate index or abstention with
no solution text. Use the existing majority vote on abstention, invalid output
or zero eligible candidates. Keep gold in a separate scorer and score only after
all decisions are fixed. Report paired differences versus V6 and both
baselines, fallback frequency, and judge cost. This post-hoc replay remains
exploratory.

Proposed cap: 100 calls, 32 output tokens per call, no retries, and at most
USD 1.00 incremental external-model spend. Before submission, verify that all
full requests fit the model context and that their worst-case input and output
charges fit the cap. Stop without submission if the cap cannot cover the
predeclared replay. External model calls and cost for these CPU diagnostics
were zero. No semantic judge was run.
