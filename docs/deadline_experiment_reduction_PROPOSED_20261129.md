# Accelerated execution — consolidated joint governance proposal

Status: PROPOSED, not adopted. Consolidated 30 November 2026 before training.
This supersedes the 29 November reduction-only proposal in the same PR #47.
Both leads must approve the exact `accelerated_execution_governance_PROPOSED.patch`
before applying it. No authoritative governance is changed on this branch.
This document supplies neither approval nor spending authority.

HF pilot update: Rayyan reports all 96 generations completed and passed evidence
verification. Rija owns independent human review and D21; no additional student
experiment is requested. This update records the supplied result, not an
independent inspection of the private outputs or T2.10 completion.

## Preparation permission: three existing-tooling task rows

Add only T3.14 (Rayyan, data/teacher fixtures for T3.3-T3.13), T4.7 (Rayyan,
training-runner fixtures for T4.2-T4.4) and T6.6 (Rija, verifier/loop fixtures for
T6.2-T6.3). Each needs only completed T0.3, is CPU-only and uses existing
check_ready/task.py. Do not reopen done T3.4 or duplicate existing PR44 work.
T4.7 also permits CPU-only alignment of the existing T4.1 config, guards and
tests with adopted D6/D13; its real GPU acceptance remains unchanged.

Original production task rows, handoff producers, gates and decision dependencies
stay identical. Prep completion cannot satisfy them. Synthetic-only acceptance
covers mocks, resume/errors and tests proving production entrypoints reject
missing parent/stage approval before real data/model/network/output access.
Actual identity/freshness, scorer/renderer integration, pool acceptance, D19,
teacher pilot/full Gate C/D7/D18 conditions, spending/transfer/GPU approval and
final-test freeze stay enforced. No new coordination subsystem is introduced.

HO-07 becomes an integration/execution dependency for these components, while
the new preparation task grants only isolated CPU coding and tests after adoption.

## Matched core experiment reduction

Keep all five trained targets: V2, V3a, V4a, V3b and V4b. Keep all primary
comparisons, locked evaluation sets, D14 raw/verified completion-token matching,
accepted pools, the final test freeze and the overall D16 paid-spending cap.

| Affected policy | Proposed replacement |
|---|---|
| D6: learning rate | Fix `2e-5` for every trained configuration. No LR search or edge extension. Keep two training epochs and the existing other D6 settings. Save both epoch checkpoints; select the epoch on validation as before, with an exact accuracy tie choosing the earlier epoch. |
| D13: seeds | Seed 0 for all five configurations. An additional common seed 1 may be approved jointly only after measured training throughput and a whole-chain resource forecast support all five. No unequal seed support or substitution of already successful runs. |
| D15: best model | Apply the rule to the same common seed set. Rank by mean validation accuracy at each configuration's selected epoch. With only seed 0, seed SD is unavailable; do not use a fabricated zero SD as a tie-break. Among configurations within 0.5 percentage points of the highest mean, choose the first in the preregistered order V2, V3a, V4a, V3b, V4b. With an approved common second seed, retain the existing lower-SD tie-break, then use that fixed order for an exact remaining tie. |
| T4.3 and selection files | Replace the LR sweep with one fixed-LR seed-0 run per configuration, two epoch evaluations, deterministic selection and resumable checkpoint/result receipts. Record `selection_mode=fixed_lr`, the adopted policy reference, all epoch scores, selected epoch and checkpoint hashes. Mock resume/schema checks remain required. |
| T4.4 / T4.5-* | Collect the common approved seed set, reuse successful matching seed-0 artifacts, and report seed support explicitly. One seed is sufficient only after this amendment is adopted. GPU acceptance, pool handoffs, D19 and complete run/checkpoint evidence remain required. |
| T4.6 / final freeze | Freeze the actual common seed set and fixed-LR selection provenance for every configuration. Reject unequal or unapproved seed sets. |
| Statistics and report | Keep existing item-level Wilson intervals, paired bootstrap, McNemar and template-cluster treatment where applicable. One seed provides no estimate of training-seed variance: serialize seed SD as null/unavailable, never zero. Describe paired item intervals as conditional on the observed trained checkpoint(s), not uncertainty over training seeds. Disclose reduced hyperparameter search and seed support in methods, tables and conclusions. No new scorer or additional prompt search. |

Under the current default, five configurations each require three seed-0 LR runs
plus two additional seeds: 25 full training runs. The proposed minimum is five
two-epoch runs. These are scheduling counts, not measured GPU-hour savings;
T4.2 must supply actual step time, throughput, memory and whole-chain projections.
No throughput estimate here authorizes an additional seed.

Adoption must update D6, D13, D15 and their dated change-log entries together with
TASKS.md, affected task acceptance text, training/selection guards and schemas,
freeze validation, final evaluation seed expectations, statistics and report text.
Preserve unrelated ownership and prerequisites in tasks.yaml/gates; do not mark
tasks done to adopt this proposal. Review tests must cover the one-seed null SD,
fixed-LR/epoch selection, unchanged primary comparisons and common seed enforcement.
Do not modify protected decisions or run under these settings until joint adoption.

Teacher generation is separate: retain adopted D11's 250-problem/four-candidate
pilot. Use actual cost, throughput, quality and deadline to decide D7/D18 at Gate C.
Propose the minimum viable full case of 2,000 problems x two candidates if needed;
expand only on a measured affordable projection. Maintain separate API and Kaggle
resource ledgers while aggregating paid liabilities under D16. This does not approve
D7, D18, any API submission, dataset upload or GPU launch.

## Deadline transport alternative, subject to joint adoption

Two sequential Batch windows can consume up to 48 hours before the intervening
teacher-pilot review, training and final evaluation. That is a risk against the
2 December deadline, not a measured queue-time forecast. Include a bounded
standard synchronous Responses option in the same D11 amendment. Preserve exact
model, messages, sampling, output cap, pilot size, scoring and provenance; fix
one transport for pilot/full with no automatic fallback. Concurrency is at most
four and no greater than verified actual RPM/TPM and observed latency permit.
Honor Retry-After, bound SDK/explicit attempts together and reconcile ambiguous
submissions without regenerating successful candidates.

Proposed conditional standard caps are $2 for 1,000 pilot attempts and $7 only
for a possible 2,000 x two full case, with no retry inside those envelopes.
They are not actual costs or approval. Current account limits, provider token
bounds, exact manifests, price/ledger evidence and remaining-chain reservation
must pass before requesting stage execution. D7/D18 still follow actual pilot.

Approval requested from each lead: “I, [name], approve the exact consolidated
accelerated-execution patch SHA256 [hash] in PR #47: three fixture-only
preparation tasks, matched fixed-LR/two-epoch/common-seed reduction and bounded
D11 transport alternative, with all original production prerequisites preserved.
This is governance adoption approval, not experiment launch or spending approval.”

The patch includes consistent decision/task/human guidance and four focused
regression tests. Actual code guards and selection/statistics implementations
must be updated under the newly authorized prep tasks after adoption; until
then production continues to refuse unavailable prerequisites/settings.
