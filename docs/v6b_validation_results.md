# V6b semantic verifier feasibility

Fixed GPT-6 Luna judge, reasoning effort none, on the same 100 GSM8K validation
questions and frozen V2 seed-0 candidate stream. The judge saw the question and
C3-eligible candidate outputs in original order, with C1/C2 flags, and returned
an eligible index or abstained. Invalid outputs and abstentions used majority@5.
Gold remained local and scoring began after the 100 decisions were sealed.

## Results

| Method | Correct | Accuracy |
|---|---:|---:|
| Greedy | 22/100 | 22% |
| Majority@5 | 22/100 | 22% |
| V6 | 19/100 | 19% |
| V6b | 27/100 | 27% |

| V6b versus | Paired difference | 95% paired bootstrap CI |
|---|---:|---:|
| Greedy | +5 pp | [+0, +10] pp |
| Majority@5 | +5 pp | [+1, +10] pp |
| V6 | +8 pp | [+3, +14] pp |

The C3-constrained oracle was 31/100. V6b recovered
66.7% of the 12-question gap from V6's 19/100
to that ceiling. Majority fallback occurred on 52/100
questions (52 abstentions, 0 invalid).
This is a post-hoc feasibility replay on the same validation questions.

## Runtime, cost and provenance

The 100 requests took 109.5 seconds wall time, with p50
1.00 s and p95 1.82 s per request. The provider reported
71,599 input tokens (0 cached)
and 604 output tokens. Standard-price external-model cost
estimated from API usage was **$0.007462**.
The conservative usage-based upper bound was
$0.020022. No retries or GPU reruns occurred.

- Launch subject SHA-256: `376d1dc2b5391368b495d78a2be8d611ee6915d93ff9b587118fae47ce0d4bfe`
- Frozen request bundle SHA-256: `fdad53fb760547df4aca1d67763756d8e1343103ceb28e7227f5ae17de093df5`
- Saved V6 candidate stream SHA-256: `2bbbdd75fc7142aceae85f2f3309c37604b831d253808a1161e7047e476e2d08`
- Sealed decision SHA-256: `5e81f04a88071cd650c5d740df344741e6b3d815e2ecd84cab95c02777209ed3`

[Aggregate data](../reports/tables/v6b_validation_results.json) ·
[V6 baseline report](v6_validation_results.md)
