# Recovery package: independent technical review for joint approval

27 November 2026. Audited recovery commit **1b60ed7**, unchanged recovery source
at checkout **c64d26a**, with main **f3f3c08** integrated. This is a fresh technical
review from Rayyan's downstream perspective, performed in Rija's existing checkout;
it is **not Rayyan's human approval**, an identity change, or joint adoption.

**Recommendation: approve the architectural direction; require the corrections
below before freezing the worker/grammar. GPU execution remains blocked.**
No new backend investigation is necessary to decide the architecture.

## Verdicts and evidence

| Component | Verdict | Reason / remaining condition |
|---|---|---|
| Canonical HF architecture | APPROVE | Retains SmolLM2, research comparisons, original failed evidence, teacher vLLM and separate 97/100 substitution. One frozen student protocol makes fair comparisons possible; weak accuracy is measurable. This is a technical recommendation, not a recorded D20 approval. |
| Governance patch | APPROVE WITH REQUIRED CHANGES | Exact patch applies; isolated post-images match recorded hashes; graph validates 76 tasks, 26 handoffs, 10 gates, 21 decisions, no deadlocks. Clarify D20-first/D21-later effectiveness before adoption; keep the explicit scripted BL-0007 transition. |
| Gate A v2 specification | APPROVE | Correctly separates scorer/harness validity, model performance and interchangeability; requires fresh 100/100 token replay and provenance. Production runner/policy integration is still absent and must precede a passing report. |
| Experimental extraction | APPROVE WITH REQUIRED CHANGES | Numeric primitives and gold isolation are sound, but qualified-answer counterexamples are accepted. Controlled gold/mutation tests do not establish precision/recall. No production adoption. |
| Human-review tools | APPROVE WITH REQUIRED CHANGES | Gold-blind development packet is intact; confirmation must enforce the prefrozen scorer source, not only sample/criteria hashes. |
| HF-only paired pilot | APPROVE WITH REQUIRED CHANGES | 48 pairs, 24 batch calls, 96 generations and four local scoring cells are correct. Secondary correctness harm must route to review as the protocol promises. |
| Canonical replay | APPROVE WITH REQUIRED CHANGES | Fresh 100 reference + 100 repeat, batch/order/seed/EOS binding is appropriate. Validate actual masks and include them in the fixed-condition comparison. |
| GPU readiness / provider quota | BLOCKED | No joint freeze/launch, complete-exposure attestation, approved installed-source/snapshot bindings, actual quota accounting or final operational integration. |

The audit reproduced original strict **0/100** agreement, experimental **55/100 HF**
and **58/100 vLLM** coverage, **50/100** matching pairs (**50/54** conditional),
and **5/100**, **6/100** mathematical correctness from the saved, hash-bound outputs.
Historical Study 01 counts are reproduced by the same saved-token audit. None is
reclassified as a passed T2.6 or fresh canonical qualification.

## Required corrections, ordered by acceptance risk

1. **Bind confirmation to the grammar frozen before generation.**
   `extraction_review.py:114` checks sample/criteria/request/output hashes but not
   `request.bindings.source_files` against the current extractor/normalizer. A
   synthetic request with both scorer hashes set to an intentionally wrong value
   still produces `independence_approved=true`. A post-result grammar change could
   therefore receive apparently independent confirmation. Require those two source
   hashes, matching receipt bindings, and verified transcript before preparing a
   confirmation packet; preserve the request/receipt hashes in its provenance.
   Reject missing or mismatched bindings. Do not regenerate model outputs to repair
   a tooling-only problem when frozen source and original outputs remain available.
2. **Reject qualified/bounded declarations consistently.**
   `experimental_extraction.py:98` accepts `Answer: at most 42` and `Answer: less
   than 42` as exact 42. Its standalone-box context also accepts `Maybe the answer
   is \\boxed{42}.` and `If the assumption holds, \\boxed{42}.` These violate the
   proposed unqualified single-answer contract. Add conservative bounds/hedging/
   conditional checks for prose and box context, with adversarial regressions.
   Freeze a new grammar version before confirmation. Preserve the old version and
   its 55/58 development evidence. Regenerate a separately versioned development
   packet if the parser changes; do not silently overwrite its bound manifest.
3. **Validate and compare actual attention masks.**
   `canonical_hf.py:182` and `:224` ignore the saved mask. A synthetic replay with
   one mask changed to all zeros still passes transcript verification and reports
   `fixed_condition_replay_passed=true`. Require binary, left-padded masks consistent
   with batch width, unpadded input length and recorded pad count, and identical
   masks in corresponding replay calls. Missing/malformed/different masks must fail
   before qualification. This is an evidence-validation issue, not proof that the
   real HF adapter generated incorrect masks.
4. **Route secondary correctness losses explicitly.**
   `hf_recovery.py:156` only routes primary-scorer correctness harm. In a synthetic
   paired example, C-A correctness stays 0, original-scorer coverage improves, but
   D-B correctness falls by 1.0 with CI [-1,-1]; the tool still returns
   `CANDIDATE_FOR_JOINT_ADOPTION_REVIEW` when given a synthetic quality-pass flag.
   Implement the promised secondary-loss review flag without changing the primary
   prompt-selection measure or interpreting nonsignificance as noninferiority.
5. **Correct the review/runbook facts and decision staging.**
   `gsm8k_convert.py` exists, is tracked, and predates the recovery commit; claims
   that it is absent are wrong. The existing real-validation test imports it when
   available. This review independently reproduced **500/500 gold correct and
   0/500 mutations correct using that actual converter**, not a replacement.
   Distinguish D20 architecture/pilot authorization from D21 post-pilot selection:
   wording requiring both D20/D21 before the transition must not prohibit the
   T2.10 pilot needed to decide D21. The YAML graph itself has no such cycle.

Reproducers and aggregate evidence: `results/runs/t26-independent-review-20261127/`.
They are checks against the reviewed implementation, not fixes or real human labels.
The existing tests pass independently; the new adversarial cases expose gaps they
do not cover. Corrections belong in a separately reviewable implementation commit.

Independent CPU validation: **430 tests passed, zero failures/skips** across scorer,
evaluator and coordination tests, with the real-validation opt-in enabled. Scoped
Ruff and whitespace checks passed. Original recovery artifact hashes still match;
only the subsequent progress-log entries differ from its historical snapshot.

## Human review and exposure assessment

Verified all development packet file hashes: **139 distinct texts**, **1,000 mapped
occurrences**, **76 algorithm-accepted / 63 rejected**. Both 139-row reviewer sheets
contain only the allowlisted fields and blank labels. Do not send the old forensic
CSV containing gold, the coordinator key, engine labels or algorithm suggestions.

Assign reviewer A and B before labeling. Give each only their sheet and the guide.
Judge explicitness, uniqueness, qualification/conflict and faithful numeric value;
do not solve or repair the mathematics. Seal the original sheets before discussion.
Adjudicate disagreements separately with reasons; preserve uncertainty if unresolved.
Only after grammar/criteria approval may the fresh reference cohort support
independent confirmation. Precision 100% with Wilson lower >=90%, recall >=90%
with lower >=80%, supports 40/50 and zero unsafe acceptances are reasonable
*proposed* conservative rules, not proof of >=99% precision or approved thresholds.
Insufficient support is inconclusive; the unchanged scorer remains the fallback.

Verified the recovered probe archive and request hashes, its **20 IDs**, original
100-ID request, known-run union **100**, and locked validation hash; **400** remain
before new runs. Rayyan's T2.5 worker verifies the first 20 locked validation IDs,
consistent with the inventory. This does not attest unrecorded human tuning or
other account runs: both humans must confirm/add those before selection. No real
pilot/confirmation questions were selected in this review.

Reference-arm reuse is defensible: sample, grammar, prompt and criteria are frozen
before generation; label every reference output, including rejects; never count its
duplicate replay as independent support. Reuse for the V0 prefix additionally
requires identical batching/order/runtime/configuration and predeclared approval.

## Rayyan-owned downstream impact

| Artifact/component | What remains valid / required action |
|---|---|
| Locked splits, HO-03/06/09, D8 decontamination | Remain valid; no resplitting or new embedding run caused by canonical HF. BL-0012's validation-flag acceptance review remains separate. No frozen artifact edited. |
| Human GSM8K conversion | Existing train-only conversion/exports remain historical valid artifacts. If final target answer style changes, Rayyan versions conversion/hygiene, recounts completions and regenerates affected unfrozen exports. Five-shot rendering can use the real converter now. |
| OMI-2 candidate ingestion | D9 original-only selection and validation-overlap rejection do not depend on the student engine; retain them. Recorded token totals use the resolved HO-02 tokenizer; preserve its documented raw-tokenizer discrepancy. Raw/verified training pools are not finished. |
| Answer verification / hygiene / raw-verified matching | After verified HO-07, use the accepted versioned policy; re-run affected filtering and membership before pool freeze. Retain paired problem/candidate IDs, cap2 and D14 target2%/hard5% completion-token budgets. A new scorer can change membership without changing source data. |
| Teacher Qwen3 | vLLM remains. No teacher implementation/config beyond the package stub exists on main here; do not describe it as operational. After HO-07, implement D11 native/non-thinking teacher setup with the selected shared user template; train only. Gate C/D7/D18 still control scaling. |
| SFT and rendering | Main contains the train package stub, not the separate unmerged SFT implementation. T4.1 fixtures may proceed now. Native shared renderer, completion-only labels, assistant/EOT boundaries, padding and token accounting need CPU checks; actual training waits for its handoffs/pools/D19. |
| Checkpoint scoring / hyperparameter selection | Align HF/prompt/scorer/config IDs across V0/V1/V2/V3a,b/V4a,b; recompute D1 reference under the adopted policy; retain D19 sequencing. Rayyan's sweep/selection consumers must use accepted HO-07, not today's isolated draft worker. |
| V6, quantization, tracking and environments | Rija owns V6/Q. Matched primary evaluation policy and Q's own 16-bit reference remain required. Rayyan reviews real quant backend compatibility and environment pins; no automatic compatibility claim. Preserve separate serving/training locks and immutable run/config/checkpoint/source hashes. |

Production policy dispatch must also preserve benchmark semantics: the experimental
grammar is numerical GSM8K extraction, while `final_eval.py` routes MATH-500 through
the symbolic/percentage-aware Math-Verify policy. Do not apply numeric-only grammar
universally. Verify dispatch with synthetic regression fixtures; no locked final
questions or gold are needed for that implementation check.

No completed primary training/checkpoint result was found to invalidate. Future
prompt/scorer changes require explicit versioning rather than rewriting old results.
Missing teacher, hygiene, verification, pool and training modules are planned work,
not a reason to implement substitutes before HO-07.

## Compute verdict

The arithmetic is correct but **the reservations are safety caps, not measured
requirements or confirmed charged quota**. Historical HF workers took 1,869.75 s
for 400 completions and 211.03 s for 40, including setup. Rough linear projections:

| Work | Generations | Projected worker wall time | Proposed worker cap |
|---|---:|---:|---:|
| Paired HF pilot | 96 | 449–506 s | 3,500 s |
| Fresh reference/replay | 200 | 935–1,055 s | 3,500 s |
| Remaining baselines with approved reference reuse | 1,900 | 8,881–10,024 s | 14,000 s across four sessions |

Recovery reservation `(3500+3500)*2+600 = 14,600 s = 4h03m20s`;
with baselines `(3500+3500+14000)*2+1800 = 43,800 s = 12h10m`.
The multiplier2 is provisional. Records show T4x2 allocated with one device used;
they do not prove provider quota accounting. Worker wall time, GPU busy time,
allocated GPU-hours, startup time and charged quota are different quantities.
No current-account remaining quota was independently available.

These caps are conservative relative to the historical projections, particularly
for the pilot, but the new eager/capture path is unmeasured and five-shot cost is
not established. Do not call 4h03/12h10 necessary runtime, or promise a six-hour fit.
Use an available single-T4 allocation only if the exact canonical device/runtime
can be retained and accounting confirmed. Measure the already-needed pilot, then
update the reviewed remainder forecast; no extra GPU timing experiment is needed.
Keep local re-scoring and approved reference reuse; reserve zero for Study 02.
If shorter caps/phased resource plans are chosen, approve and bind them explicitly;
the worker currently hardcodes a 3,500-second quota floor, so its check must match
the approved cap rather than silently assuming a smaller reservation is executable.

## Approvals, commands and minimal path

**Immediate sharing blocker:** `1b60ed7` exists locally but no advertised remote
branch contains this recovery branch. This review uses its actual bytes; remote
human review still needs publication of the code/review branch. That is not HO-07
publication. No branch was pushed by this review.

Required human actions, in order:

1. Both review the exact D20 patch/Gate A architecture and bounded pilot design;
   record real approval references through a governance PR. Architecture agreement
   in principle does not approve the patch or scorer.
2. Review the required implementation corrections and new source hashes. Both
   attest complete exposure history and approve prompt/grammar review rules.
   Rayyan supplies reviewed snapshots/installed-source hashes, feasible pinned
   environment and actual provider accounting/whole-chain resources.
3. Freeze pilot source/request/support; authorize LAUNCH separately. Label
   development/reasoning sheets. Review the 96 outputs; decide D21 without a new
   prompt search. Approve final grammar criteria before confirmation results.
4. Freeze final 100-question request and reuse, then separately authorize replay.
   Require 100/100 exact tokens and complete receipts. Complete H19 for new grammar,
   or explicitly document no-new-grammar applicability if retaining the old scorer.
5. Finish operational registry/config/consumers and Gate A runner with bound
   evidence. Any execution-affecting changes require compatible fresh replay;
   complete operational work before freezing where possible. Finish tasks via
   scripts, obtain actual gate signature/tag, merge artifacts, then publish HO-07.

Exact scripts were inspected; the following is a **post-approval runbook**, not
executed state changes. Set `CPU_PYTHON`, `HF_PYTHON` and private paths to reviewed
real values. Use the full request/freeze/LAUNCH commands in
`docs/t26_canonical_hf_v1_proposed.md`; they name existing CLIs.

```sh
# Publish a review branch when Rija is ready; never push this proposal to main.
git push origin HEAD:refs/heads/codex/t26-hf-recovery-review
# After the jointly approved amended graph/D20 lands, Rija's scripted transition:
"$CPU_PYTHON" scripts/coord/blocker.py open --task T2.6 --waiting-on rija \
  --reason 'Historical substitution failure remains; deferred under approved D20 COMMIT. No canonical Gate A/HO-07 scope.'
# Capture the returned ID, commit and push it; then with actual references:
"$CPU_PYTHON" scripts/coord/blocker.py close BL-0007 \
  --resolution 'Scope superseded by jointly approved D20 COMMIT; unresolved substitution retained in REPLACEMENT_ID. T2.6 did not pass.'
"$CPU_PYTHON" scripts/coord/check_ready.py T2.10
"$CPU_PYTHON" scripts/coord/task.py start T2.10
# Prepare/freeze/launch/analyze via the canonical runbook. No launch from this review.
# Finish each task only when its actual acceptance and --finish check pass.
"$CPU_PYTHON" scripts/coord/check_ready.py T2.7 --finish
"$CPU_PYTHON" scripts/coord/task.py done T2.7 --evidence 'ACTUAL_BOUND_GATE_REPORT_AND_TEST_EVIDENCE'
# One eligible human, only after personally verifying all criteria:
"$CPU_PYTHON" scripts/coord/gate.py sign GATE_A --note 'ACTUAL_EVIDENCE_REFERENCES'
"$CPU_PYTHON" scripts/coord/gate.py tag GATE_A
git push origin gate-a-passed
"$CPU_PYTHON" scripts/coord/handoff.py create HO-07
# Fill the draft honestly; commit/merge all git artifacts before human publication.
"$CPU_PYTHON" scripts/coord/handoff.py publish HO-07
# Rayyan verifies actual bytes, then acknowledges as Rayyan:
"$CPU_PYTHON" scripts/coord/handoff.py verify HO-07 --lead rayyan
"$CPU_PYTHON" scripts/coord/handoff.py ack HO-07 --lead rayyan
```

Minimal current-proposal path: **share/correct → joint D20 → pilot → D21 → fresh
HF replay + independent grammar review → operational Gate A → HO-07**. Deferred
cross-engine qualification is not on the proposed path. Optional simplification
for both humans to consider: retaining the old prompt/scorer could remove the
development pilot/new-grammar work from core Gate A. That requires an explicit
graph amendment; the current patch still makes T2.10 mandatory. It is not a new
requirement of this review and was not applied.

Independently READY for Rayyan now, as verified by `check_ready.py --all` under
Rayyan's read-only view: **T4.1** SFT implementation/fixtures; **T7.1** draft runbook;
**H2** licence review; **H11** literature notes; **H12-rayyan/H12-riya** draft report
sections. Their finish prerequisites still apply. T3.4 is blocked by BL-0012;
teacher generation, verification and production training are not independently
ready. Rayyan can participate in this authorized review without claiming those
blocked tasks have started. No governance/state/locked-data change, real human
label, GPU launch, gate pass or handoff publication was performed.
