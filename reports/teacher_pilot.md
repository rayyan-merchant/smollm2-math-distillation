# T3.5 teacher pilot evidence

The authorized Standard Responses run completed 1,000 Luna generations for 250 locked GSM8K training questions, with four candidates each. Model, settings, input-count receipts and request IDs are bound to manifest `f02c144c9927b12825ced41fa99c3383d8b5d3cf2c228f0e58d6a60fec7c8dec` and LAUNCH `28f136043f232dce19bfa8c14274e6e9762cb68f0012493a1f8798c29afbd903`. The first candidate also served as capability check. The ledger contains 1,000 completed responses, zero unresolved liability, and $0.062589 in price-accounted usage.

| Measure | Observed |
|---|---:|
| Candidates marked correct | 935/1,000 |
| Answer format coverage | 999/1,000 |
| Ordered pass@1, @2, @3, @4 | 94.4%, 95.2%, 96.0%, 96.0% |
| Output-limit truncations | 0 |
| Provider input / output tokens | 123,456 / 93,441 |
| Student tokens, min / median / p90 / p95 / p99 / max | 50 / 111 / 173 / 196 / 240 / 304 |
| Mean student completion tokens | 118.823 |
| First submission to ledger settlement | 76.67 minutes |

The ledger did not capture response completion timestamps for individual requests. The elapsed window supports a measured effective throughput of about 13 requests/minute, without an estimate of individual request latency. The Windows export emitted Math-Verify subprocess errors. For GSM8K the adopted scorer rejects nonmatching numeric answers before calling Math-Verify and uses the same numeric comparison on fallback. A local check of that exact predicate matched all 1,000 saved correctness labels. The exported shard SHA256 is `79a2613194cb8e42a6d4e886aaaf5ade5f622d6ae226aba54e79255019160ac7`.

| Proposed length cap | Eligible pilot candidates | Verified eligible | Questions with ≥1 verified eligible | Human producer rows within cap | OMI-2 producer rows within cap |
|---|---:|---:|---:|---:|---:|
| 196 (p95) | 723 | 672 | 201/250 | 6,739/6,973 | 10,514/13,776 |
| 240 (p99) | 731 | 678 | 201/250 | 6,920/6,973 | 12,383/13,776 |
| 400 (prior working cap) | 736 | 683 | 202/250 | 6,973/6,973 | 13,702/13,776 |

At 240 tokens the adopted hygiene helper flags 263 loops, one missing answer and five length failures. The length coverage of human and OMI-2 producers is measured before later pool stages. These figures do not establish pool acceptance or quality review.

**Proposed D7:** use 240 student completion tokens across sources, the measured pilot p99. This retains 89.9% of the OMI-2 producer by length, versus 76.3% at p95, and 99.2% of the human producer by length.

**Proposed D18:** 2,000 training questions, two candidates each, selected by the existing seed-0 prefix. Require exact reuse of the 500 successful overlapping pilot candidates. The resulting 3,500 new requests project 4.47 hours at measured throughput. The conservative generation reserve is $1.971200 including 10% contingency at 1,024 input and 768 output tokens per request. Verify the new request bounds and reuse before any full-run authorization. At the same bounds and availability, 3,745 × 2 is the budget maximum with 500 reuses ($3.936768 incremental, projected 8.93 hours), and all 6,973 × 2 would require $7.572787 incremental and about 17.18 hours. The $4.00 teacher ceiling leaves $3.937411 after actual pilot spend, preserving the $0.60 reserve from the last verified balance. The deadline favors the 2,000 case.

D7 and D18 await joint decision and Gate C. Full generation requires a separate exact authorization. This report records aggregate evidence only.
