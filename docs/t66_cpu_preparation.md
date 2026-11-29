# T6.6 — rija CPU preparation

Implemented and verified with synthetic fixtures and mock interfaces only.
This does not complete any original production task or publish a handoff.

- Existing safe calculator and C1-C5 verifier with default C1/C2/C3 and explicit boxed-only policy
- Greedy-first batched conditional resampling, at most5 candidates, D12 fallback/tie rules
- Tool-free majority-vote@5 and predeclared saved-stream comparison with actual versus algorithmic accounting
- Bound source/input/policy/stage guards before real reader/model factory; one-use prepared backend
- Structured traces, failed-generation preservation and no gold/data dependency under agent/

Focused tests: **217 passed**; changed-file Ruff checks passed.
No real dataset/model/checkpoint, API request, GPU job or human label was used.

Remaining production requirements:

- Natural-language D21 selection must explicitly align boxed-only C3 before real V6 use
- Existing greedy-only native generator needs a reviewed sampling-capable driver; none is silently substituted
- HO-03/HO-07, checkpoint selection/D15, actual runtime and separate stage launch remain required
- No T6.2/T6.3 production acceptance, validation tuning, final evaluation or GPU run is claimed

The implementation awaits ordinary peer review and main integration. Prep-task
completion records only its CPU acceptance; it grants no real I/O, transfer,
spending, compute, gate or final-test permission. Fixture observations must never
be relabeled as measured scientific results or current provider prices.

Machine receipt: `results/runs/t66_cpu_preparation-20261130.json`.
