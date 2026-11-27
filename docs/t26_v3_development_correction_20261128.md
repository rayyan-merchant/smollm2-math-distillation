# Bounded experimental scorer correction — 28 November 2026

Rija implementation; fixed gold-blind human development consensus from Rija and
Rayyan plus all 13 adjudications. No mathematical gold was used to develop the
grammar. All 139 raw-output hashes and label/adjudication coverage were verified.
Original labels, packets, V1 and V2 source bytes are unchanged. This is exposed
development evidence, not independent confirmation or scorer adoption.

## Unsafe acceptance

Review `523b2f95e3b7852102ff`: V2 recognized an earlier exact `answer = …`
line but did not recognize a subsequent concluding sentence qualifying that answer
as approximate. Declaration consistency therefore considered an incomplete set of
claims. V3 checks subsequent answer-referential/deictic conclusions for uncertainty,
contradiction and retraction. It does not reject an unrelated intermediate
approximation simply because it shares a number with the answer.

## All 44 false negatives

Each text is assigned exactly once. Examples below are synthetic structural
analogues, not dataset excerpts. The private ID-level classification is retained
with the unchanged human labels. Human interpretation throughout concerns the
number actually declared, not whether the mathematics is correct.

| Actual rejection category | N | Representative structure | Human consensus interpretation | Generalizable correction / decision this cycle | Unsafe-acceptance risk |
|---|---:|---|---|---|---|
| Missing recognized declaration | 15 | `Step 4: Determine the final numerical answer.` then `Jo paid $17.`; or `So, Jo paid $17.` | Explicit contextual conclusion supplies one answer | Recognize one complete single-line conclusion after an explicit final-answer section, or one terminal conclusion paragraph introduced by So/Therefore/Thus/Hence/In conclusion/Actually. Recovered 12; retain 3 conservative misses | Repeated reasoning or a truncated statement can resemble a conclusion; require complete punctuation, bounded scope and one numeric expression |
| Extra contextual quantities | 8 | `Answer: Jo earned $17 during 3 days.` | One answer plus background/context quantity | Retain rejection; choosing which of multiple quantities is the target requires an additional independently reviewed grammar | Confusing context with the requested answer |
| Arithmetic declaration / earlier arithmetic declaration followed by repeated numeric answer | 8 | `Answer: 7 + 10 = 17`; then possibly `Answer: 17` | RHS or later repeated declaration supplies the answer | Retain rejection; no equation evaluation or result repair. Earlier invalid declarations remain visible | Extracting a last RHS from malformed equations or contradictory declarations |
| Quantity noun misclassified as placeholder | 8 | `Answer: The number of objects is 17.` | “number of” names a quantity, not a placeholder | Lexically distinguish the noun phrase `number of` before the existing one-number prose parser. Recovered all 8 | Bare placeholders and boxes must still fail; malformed/qualified prose must not pass |
| Background multiplication notation | 1 | `Answer: Jo took 17 seconds in a 4 x 25 relay.` | One declared time plus event description | Retain rejection of `x` and multiple numbers | Mistaking unresolved algebra for prose context |
| Placeholder box alongside numeric prose | 1 | `Answer: Jo had $17 in the form boxed{answer}.` | Humans regarded the prose number as explicit | Retain rejection of the invalid box rather than silently discard it | Ignoring an unresolved or conflicting declaration |
| Overbroad lexical qualification | 2 | `Answer: The chance of either event is 17%.`; `17 objects could be used.` | Event disjunction / capability does not qualify the numerical answer | Retain conservative rejection in this cycle; no global removal of “or”/“could” guards | Accidentally admitting alternative answers or epistemic uncertainty |
| Attached metric unit | 1 | `Answer: The height is 17m.` | One explicit number with a unit | Retain rejection; any future attached-unit grammar needs bounded unit/token boundaries | Accepting numeric prefixes of variables or malformed tokens |

Total 44; recovered 20, remaining 24. No previously correct development extraction
became incorrect in the final implementation. The full per-text V2/V3 decisions,
including rejection-status changes, are stored privately beside the fixed labels.

## Exact policy changes

`explicit-numeric-v3` is a separate module/policy. V2's file hash remains
`9351a1f85a6d728f750cfc133d1520b220b1abe3b5b4865a4a979c5f784e9f16`.
V3 reuses V2's numeric validation, normalization, qualification guards and box
validation; it changes declaration scope as described above and distinguishes
`number of` from placeholders. Fenced code is masked for new conclusion scanning.
All recognized declarations must be valid and agree. A later unresolved answer
conclusion fails closed. No last-number fallback, arithmetic repair, ID/numeric
exceptions or gold input is introduced.

The HF analysis path now accepts an explicit secondary policy version from frozen
`bindings.scorer_version`; it records primary `legacy-v1` and the secondary version.
The original scorer remains primary. Legacy-policy canonical replay retains its
explicit historical V2 descriptive comparison; pilot secondary selection must be
explicit V2 or V3. Defaults of direct historical CPU APIs remain
V2; no existing packet is relabeled. Freeze source bindings include V3, V2, scorer,
policy dispatch and analysis dependencies. V3 remains excluded from Gate A's
production selection allowlist pending genuine adoption.

## Development results

| Metric | V2 | V3 |
|---|---:|---:|
| TP / FP / FN / TN | 74 / 1 / 44 / 20 | 94 / 0 / 24 / 21 |
| Precision | 98.67% | 100% |
| Recall | 62.71% | 79.66% |
| F1 | 76.68% | 88.68% |
| Precision 95% Wilson interval | 92.83–99.76% | 96.07–100% |
| Recall 95% Wilson interval | 53.72–70.91% | 71.52–85.93% |
| F1 95% percentile-bootstrap interval | 69.52–82.86% | 83.81–92.79% |

21 accept/reject changes: 20 recovered eligible outputs and the unsafe V2 acceptance
now rejected. F1 bootstrap uses 10,000 text-level resamples, seed 0. These intervals
are descriptive on exposed, correlated texts, not independent population guarantees.
Aggregate evidence and source/label hashes:
`results/runs/t26-v3-development-20261128.json`. Reproduction:

```sh
PYTHONPATH=src "$CPU_PYTHON" -m tinymath.eval.development_review \
  --packet "$PRIVATE/development-review-v4-explicit-numeric-v2" \
  --reviewer-a "$SUBMISSIONS/reviewer_a.original.csv" \
  --reviewer-b "$SUBMISSIONS/reviewer_b.original.csv" \
  --adjudication "$SUBMISSIONS/adjudication.original.completed.csv" \
  --out "$PRIVATE/v3-summary.json" --private-out "$PRIVATE/v3-decisions.json"
```

V3 misses the proposed recall floor of 90%; **do not adopt it**. End this correction
cycle here. For joint review, proceed with the original-scorer pilot primary and
original-scorer production fallback. V3 may be a separately frozen, descriptive
secondary comparison after source review; it cannot justify production adoption.
D21 still follows the real pilot. No repeated scorer search is proposed.

## D20 review workflow and pilot readiness

Both exact-patch approvals remain recorded in
`results/runs/t26-D20-joint-approval-20261127.json`. Fetched `origin/main` remains
`52a4a0b5c336137dd141590b311cca0a7e689f4d`: no D20 adoption. The approved patch is
unchanged, SHA256
`552154e971ae7f805ba1cdc2a7b86a64ad0d4fbebb106cff7acf8b9da4c37d47`.

The recovery branch is being advanced for PR review. CLAUDE.md §5 and DECISIONS.md's
opening rule require human governance commits through a PR both leads approve;
the coding agent must not edit decision values. A human must apply the exact patch,
record D20 DECIDED using the two named approvals, leave D21 TBD, validate/render the
graph and complete that governance PR. This correction does not impersonate a human
review, merge a different amendment, alter coordination states or close BL-0007.
After adoption, use only the predeclared scripted blocker-scope transition; never
mark historical T2.6 passed. HO-07 remains unpublished.

Readiness was rechecked locally on 28 November: installed HF source capture remains
INCOMPLETE (Transformers/tokenizers absent, Torch 2.7.0); the pinned local snapshot
has five config/tokenizer files and no safetensors. No runtime model was constructed.
Known exposure exclusions cover 100 questions, leaving 400 before new runs; the
inventory remains incomplete with both human completeness attestations unset.
Actual free-provider availability, charge multiplier and remaining quota are not
verified. No selection, FREEZE, LAUNCH or GPU execution occurred.

Remaining pilot prerequisites: merged human D20 amendment; both exposure
attestations and reconciled exclusions; approved V3-secondary/original fallback
scope; actual pinned HF/T4 runtime/accessor review; complete hashed model/tokenizer
snapshot; feasible free-quota whole-chain plan; committed source and bound
48-question/96-generation request; both FREEZE approvals and a separate LAUNCH.
The original control, single revision-3 candidate and counterbalancing are retained.

## Verification

Final focused suite: **570 passed, 9 skipped**, with
`TINYMATH_SCORER_ACCEPTANCE=1`, covering scorer, evaluator, test-access protection and
prompts. The new acceptance check requires the actual shared `convert_solution`
import (no fallback): both legacy and V3 score **500/500** converted validation gold
solutions correctly and **0/500** converted digit-mutated answers correctly. The
MATH-500 dispatch checks use synthetic symbolic/percentage cases only. Optional
native-tokenizer tests remain skipped in this local environment. Ruff and
`git diff --check` pass; current graph validates with 73 tasks, 26 handoffs,
10 gates, 19 decisions and no deadlocks. The broader repository suite was
interrupted; it is not included in the pass claim. Safe verification/readiness
receipts are `results/runs/t26-v3-verification-20261128.json` and
`results/runs/t26-v3-readiness-20261128.json`.
