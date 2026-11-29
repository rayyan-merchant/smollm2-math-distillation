# T3.14 — rayyan CPU preparation

Implemented and verified with synthetic fixtures and mock interfaces only.
This does not complete any original production task or publish a handoff.

- Offline scripted five-problem teacher request/submit/collect/resume/shard/report lifecycle
- Question-only train schema, stable candidate IDs, bounded retry ledger and in-flight liability
- Synthetic hygiene, accepted-score injection, consistency, seeded balancing and token-budget matching
- Existing verified-only dedup reuse; no automatic cross-length-stratum filling
- All production teacher/pool entrypoints retain original checks and fail closed without accepted integration

Focused tests: **58 passed**; changed-file Ruff checks passed.
No real dataset/model/checkpoint, API request, GPU job or human label was used.

Remaining production requirements:

- No live provider adapter; standard/Batch capability and account limits remain unverified
- HO-07, original parent readiness, D7/D18/Gate C and separate transfer/spend stage approval remain required
- No accepted training pool, H16/H17 review or parent completion is implied

The implementation awaits ordinary peer review and main integration. Prep-task
completion records only its CPU acceptance; it grants no real I/O, transfer,
spending, compute, gate or final-test permission. Fixture observations must never
be relabeled as measured scientific results or current provider prices.

Machine receipt: `results/runs/t314_cpu_preparation-20261130.json`.
