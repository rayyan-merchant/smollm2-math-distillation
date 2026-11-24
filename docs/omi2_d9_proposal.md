# D9 proposal — 24 November 2026

Status: Rayyan's approval of this exact proposal was reported by Rija in chat on
24 November 2026. The user subsequently authorized publication and relayed the
team's request to separate governance from ingestion. D9 is now isolated in
[PR #29](https://github.com/rayyan-merchant/smollm2-math-distillation/pull/29).
Ingestion PR #28 leaves DECISIONS.md unchanged. Required governance review and
integration remain pending; no final training examples have been selected/exported.

## Recommended decision

Use `nvidia/OpenMathInstruct-2`, revision
`469216e3f46f4dacf476b382e192485ea51a143e`, split `train_1M`.
Retain original GSM8K-source rows only (`problem_source='gsm8k'`):
original:augmented ratio **100:0 in both V3a/raw and V4a/verified**.

Remove every normalized validation-question match. Continue applying the
existing maximum of two candidates per problem and the common downstream
filtering, decontamination, review and token-budget matching rules. Aim for the
planned roughly 5,000-row pools; the D14 token-budget requirements still govern
the comparison. No change to D7, D10 or D14 is proposed.

If fewer than the planned pool size survive required downstream processing, stop
and return to the team with the measured rejection waterfall. Do not silently
add augmented rows, change split, relax filters or choose a new ratio. Any such
change requires an explicit dated D9 revision and the same fixed ratio in both
conditions.

## Evidence

The coverage-only audit read all 1,000,000 question/source records in the pinned
`train_1M` split and exited with code 0. It did not decode generated-solution or
answer columns for this audit or select a final pool. Counts come from
`results/runs/t32-omi2-train1M-coverage-20261124.json`.

| Original GSM8K availability | Measured count |
|---|---:|
| Original solution rows before validation removal | 14,764 |
| Validation-overlapping original solution rows removed | 988 |
| Original solution rows remaining | 13,776 |
| Distinct retained training questions | 6,930 |
| Rows remaining after the two-per-problem cap | 13,776 |

All retained originals mapped to the locked training questions. This is much
broader evidence than the first 10,000-row preview. The available originals
support the repo's original-only default without introducing voted references
from augmented questions or requiring a larger split at this point.

These are availability counts, not verified usable-pool counts. The audit reads
only question/source columns; solution quality, answer correctness, completion
length, duplicate completions and complete held-out decontamination have not
been assessed. Required filters can reduce these counts. D7 and HO-07 remain
separate prerequisites for later stages.

## Proposed D9 decided-value text

> Use pinned OpenMathInstruct-2 revision
> 469216e3f46f4dacf476b382e192485ea51a143e, split train_1M, original GSM8K-source
> rows only. Original:augmented ratio is 100:0 for both raw and verified OMI-2
> pools. Remove validation-question matches, retain at most two candidates per
> problem, and apply all existing downstream filters and token-budget rules.
> If insufficient candidates survive for the planned pool size, stop for a
> recorded team revision; do not add augmented rows automatically. Decision
> evidence: full train_1M coverage audit dated 2026-11-24.

Rija reported "approved by rayyan" after the team-review request for this exact
choice. Rayyan subsequently recorded the same scoped approval in a COMMENTED
review on PR #28, explicitly asking for governance separation. This is not
represented as an APPROVED review on PR #29. The decision row/date/change log
are in that separate one-file PR; the earlier preparation patch has been removed
from the ingestion branch to avoid a second activation path.

DECISIONS.md requires "a PR all three approve" for governance changes. The
main-branch decision and BL-0009 therefore remain pending that process. Final
sampling remains blocked until PR #29 is approved and integrated. Then Riya must
finish sampling/export, report source/gold-kind counts and verify zero validation
overlap before T3.2 is done or PR #28 is merged. Neither PR is merged automatically.
