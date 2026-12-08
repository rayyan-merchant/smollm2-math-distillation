# V3b raw GPT-6 Luna training pool

The pool contains 2,962 completions across 1,613 GSM8K training problems and
305,884 pinned student completion tokens. It uses the 240-token D7 limit and
at most two candidates per problem. The compatibility directory is
`data/pools/qwen3/`.

## Decontamination

The frozen D8 scan covered 2,573 held-out questions. It found zero exact
matches and zero automatic removals. Ten candidates across five training
problems shared an eight-word phrase with GSM8K validation. A review of
the five question pairs found overlap ranging from routine monetary wording
to closely related speed, fuel cost and hourly pay patterns. All ten
candidates remain excluded under the conservative D8 default.

Rayyan delegated review and approval on December 8, 2026. Codex reviewed
and approved this export on Rayyan's behalf. The exclusions are recorded
as policy exclusions.

| Outcome | Candidates |
|---|---:|
| Manifest slots | 4,000 |
| Project lead exclusion of unresolved request | 1 |
| Source contamination exclusions | 64 |
| Format hygiene and completion length exclusions | 963 |
| D8 completion scan exclusions | 10 |
| Retained | 2,962 |

The generation ledger retains the unresolved request and its reservation.
The pool uses no answer correctness selection.

- Pool manifest SHA-256: `b0aa647f3bf5a7a0beaed30f446c77ca6bc8232408b62418b9e87b539ed768c7`
- Records SHA-256: `50e7a9a0a8c05d5b635a572b5eab86687a70a98bf70ac49a2ab5484a2b8a858c`
- D8 scan manifest SHA-256: `01195fa12ea804e04c93baa53eafb1a9a4da603fb086c363645a091357f62d18`
