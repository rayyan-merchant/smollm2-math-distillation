# T2.6 format pilot 01 — draft for team review

**Owner: Rija. Status: not approved, implemented, frozen or authorized to launch.**
Revision 2, prepared 26 November 2026 (Asia/Karachi). Detailed parameters and exact template
hashes are in `t26-format-pilot-plan-01-DRAFT.json`. This proposal progresses in
parallel with Study 02 source/observer review; it does not wait for another
replay study to begin addressing output format. No production prompt changes.

## Verified starting point and correction integration

The local corrected original-run report records 0/100 valid numeric matches;
Study 01 separately found HF replay 100/100, vLLM replay 92/100 and cross-engine
token identity 83/100. Perfect replay alone cannot remedy invalid answer format.
See `t26-engine-agreement-kaggle-v2-correction-01.json` and
`t26-self-agreement-results-01.json`. Preserve original evidence alongside the
correction; do not overwrite the old 1/100 report.

The user also supplied an independent original-file replay reporting the
unsupported `Final numerical answer:` label in 73 HF and 75 vLLM outputs and
length caps in 9 HF and 8 vLLM outputs. These are attributed team observations,
not a new analysis performed for this draft. They motivate a format-only pilot;
there is no proposal to raise the token cap or teach the extractor a new marker.

At the 26 November review, PR #27 remained OPEN at
`cdbffcc61dc29cb78953542cee94b4986e6badcc`. The correction is local commit
`2c3854bc14ff155978f1211efe1513a2995b1f75`. Before formal acceptance, arrange
peer-reviewed, explicitly authorized integration of that correction so everyone
uses the same checker. Study 01's instruction not to edit PR #27/BL-0007 remains
respected here: this proposal does not push, merge, rewrite the PR, or change its
historical evidence. The draft erratum already explains the placeholder error.

## One proposed prompt change

Control is the byte-exact current `zero_shot` template from
`configs/prompts.yaml`; its captured bytes/hash are in the JSON draft. Candidate:

```text
Solve the following math problem. Reason step by step.
Finish with one line that begins "The final answer is" and encloses only the numerical result you calculated using the LaTeX command \boxed. Do not put words inside the box.

Problem: {question}
```

The instruction provides no example numeral, empty box, ellipsis or literal
`answer` payload to copy. Actual question numbers remain intact. Only the final
format instruction changes; the model, default system A, native chat template,
question, no-exemplar setting, greedy decoding, fp16, seed 0 and max 512 remain
fixed. This is one candidate, not a prompt search or selection among variants.

Use the existing pinned native `render` path with a separately labelled diagnostic
user message. Its system message/template must match the control, and no gold
enters either message. Do not add or select a new production prompt ID, edit
`configs/prompts.yaml`/goldens, or relax the formal `validate_request`/100-item
agreement functions. Implementation, if approved, uses an isolated pilot runner
and result schema with explicit diagnostic variant tags.

## Separate development sample, selected before outputs

Use 48 questions from the locked GSM8K validation set, excluding **all original
formal T2.6 100 IDs** and all previously exposed validation IDs from the reviewed
smoke/probe inventory. Complete and hash that inventory before selection. Never
infer exposure from file names or silently declare unknown prior runs absent.

Sort eligible string IDs lexicographically, then use
`random.Random(20261126).sample(eligible_ids, 48)`. Preserve that sampled order.
Selection uses no gold, correctness, completions or question difficulty. If fewer
than 48 eligible IDs remain, stop for review; no training or held-out replacement.
Do not select actual IDs until the sample scope is approved. This draft contains
no selected development questions and makes no claim that the inventory is complete.

Freeze ordered IDs, source split/handoff hashes, exclusion inventory, selection
code/seed and independently rendered/tokenized control/candidate packets before
any generation. GPU packets contain only IDs, prompts, variant/order metadata and
hashes. Keep development gold locally for CPU scoring; no test/MATH-500/parameterized
gold access or uploads. Before a later formal run, verify that all 48 pilot IDs
are disjoint from the original formal 100.

## Paired and counterbalanced execution

Two serial private T4 study sessions, HF then vLLM; one study model instance per
session, exact frozen stacks, one visible GPU and unchanged study-01 adapter
behavior. Retain spawn where subprocesses are used. Do not combine Study 02's
process-mode intervention with this prompt intervention. Record the inherited
process-mode request as observed/unset, without pretending it establishes effective
runtime mode. Runtime observer approval is separate; unobserved effective settings
must remain explicitly labelled. Formal remedy acceptance will require reviewed
effective settings, not merely source-level argument receipts.

Partition the 48 sampled IDs into 12 consecutive blocks of four. For even
zero-based blocks generate control then candidate; for odd blocks generate
candidate then control. Both engines use the identical schedule and block IDs.
Thus 24 questions see each order, and both variants always use outer batch four.
Reset the existing seed utility to 0 before study model construction and before
each variant batch, identically for both engines. Do not clear caches, reconstruct
models, change decode settings, or repeat unfavorable batches.

Each engine produces 96 completions (48 per variant); total 192, capped at
98,304 study-generated tokens. These are design ceilings, not observed results.
The original required environment smoke remains a separate unchanged readiness
step; add no discovery generation. Balanced order reduces a simple ordering
confound but does not prove causality or eliminate every cache/scheduling effect.

## Measurements, predicates and quality checks

For every engine/variant, report counts/rates with fixed denominator 48:

- Valid numeric answer using unchanged `strict_numeric_extraction`.
- Valid boxed answer rate, legacy scorer `format_failure` rate, and strict numeric
  format-failure rate, distinctly labelled. A marker containing a nonnumeric
  placeholder may look present to the legacy field and is still numerically invalid.
- Truncation rate using existing finish-reason rules.
- Correctness using unchanged `score_item` on local development gold, with Wilson
  95% intervals. Do not score by agreement with the other model.
- Number of distinct valid numeric values; identify constant-output red flags.

For each variant, report both-engines-valid pairs / 48 and matching valid pairs /
48. Match with the same strict normalized-answer comparison as corrected T2.6;
missing/missing never agrees. Do not expand extraction to `Final numerical answer:`
or change numerical normalization to improve apparent agreement.

Report paired candidate-minus-control differences in validity, correctness and
truncation, with the existing paired bootstrap (10,000 draws, seed 0). These are
pilot descriptions, not new primary hypothesis tests.

**Correctness-regression stop:** for each engine, compute the paired candidate-minus-
control correctness interval with those fixed 10,000 draws/seed 0. If its unrounded
95% upper bound is **strictly below zero in either engine**, stop for review as
CORRECTNESS_REGRESSION_STOP_FOR_REVIEW. An upper bound equal to zero does not trigger.
A non-trigger does not establish equivalence/noninferiority; the pilot is small and
human review can still reject a candidate. Report the interval and flag even when
another routing rule also fails.

**Hardware validity:** each receipt must contain the actual runtime GPU model name.
Missing/empty names make evidence incomplete. Compare both exact names and require
both to equal the planned `Tesla T4`. Always report observed cross-engine counts;
if models differ, mark them **hardware-confounded** and exclude them from readiness.
Matching but non-T4 models are a protocol hardware deviation and likewise cannot
support readiness. Per-engine descriptive results can still be reported. Do not
silently treat excluded cross-engine evidence as a pass or rerun on another device.

Run one frozen analysis
after complete output/hash/order verification. No extra metrics or historical
reanalysis are needed for this pilot.

Humans (Rija plus an independent teammate) inspect all 96 candidate completions,
blinded to engine where practical, for answer-to-reasoning consistency, template
copying and substantively meaningless/constant answers. The agent can prepare
sheets but cannot fill these labels or infer a human signoff from a positive
correctness count. Counterbalanced variant/order metadata remains in the receipt.

## Predeclared pilot routing — no automatic adoption

Apply in order:

1. Invalid/missing source, sample disjointness, paired order, output/hash, complete
   result coverage or actual GPU names: **INVALID_OR_INCOMPLETE**.
2. Either engine's paired candidate-minus-control correctness interval entirely
   below zero (upper bound < 0): **CORRECTNESS_REGRESSION_STOP_FOR_REVIEW**.
3. Candidate valid-answer count below 48/48 in either engine: **FORMAT_NOT_READY**.
4. Zero correct candidate answers in either engine, or only one numeric value across
   that engine's valid candidates: **QUALITY_RED_FLAG_STOP_FOR_REVIEW**.
5. Actual GPU names differ: **HARDWARE_CONFOUNDED_STOP_FOR_REVIEW**. Exclude the
   cross-engine count from readiness; keep it in the report with the confounding label.
6. Matching actual names are not `Tesla T4`: **HARDWARE_DEVIATION_STOP_FOR_REVIEW**.
7. Hardware-eligible matching valid pairs below 47/48:
   **FORMAT_READY_AGREEMENT_UNRESOLVED**; do not tune the prompt to hide disagreement.
8. Human review pending or rejecting consistency: **AWAITING_OR_FAILED_HUMAN_REVIEW**.
9. Otherwise: **CANDIDATE_FOR_TEAM_REVIEW_ONLY**.

All flags and descriptive counts remain visible regardless of the first routing
outcome. In particular, a regression flag and hardware-confounded label are not
suppressed merely because another condition fails first.

Positive correctness alone cannot pass the quality review. These proposed
48-item readiness rules are conservative pilot routing, not a replacement for
T2.6's 97/100 requirement or an accuracy target. Team review may revise them
**before FREEZE**, never after seeing outputs. A failed pilot does not authorize
another prompt, another sample or additional compute; any follow-up needs its
own reviewed scope.

## Governance and resource checks

The team must approve the exact diagnostic prompt exception and its relation to
D3/D19 and the dependency graph before implementation/launch. Keep system A;
this is not adoption of B, execution of T2.8 ahead of Gate A, or a production
prompt-policy change. Do not edit governance files to manufacture readiness.

Then approve implementation, complete CPU fixtures (rendering/prompt hashes,
no-gold packets, sample disjointness, exact counterbalance/call counts and
unchanged predicates), review artifacts and record a new FREEZE. A separate
explicit format-pilot LAUNCH is mandatory. Observer approval, Study 01 LAUNCH,
or an unmerged correction is not format-pilot launch approval.

Only existing private free-tier Kaggle, two serial sessions, each capped at
3,500 worker seconds including setup. Whole-chain worker ceiling is 7,000 seconds.
At the provisional multiplier of two physical GPUs and a 600-second buffer,
require at least **14,600 confirmed free quota-seconds**. Check actual accounting
and remaining reservation before either submission. No paid scaling or assumed
future refresh. Queue ceiling proposed at 90 minutes per job; cancel that original
queued session and stop if exceeded. Any setup/OOM/capture/worker timeout stops
further submissions, preserves partial evidence, and permits zero retries.

### Reserve the later formal run before spending pilot quota

The 14,600-second pilot reservation is **not** a whole-chain launch budget. Under
an unused six-hour allowance (21,600 seconds), its theoretical remainder is only
7,000 seconds (1 h 56 m 40 s), and any prior usage reduces that remainder.

For a concrete provisional formal allowance, retain the original formal worker's
3,500-second overall shape recorded in `t26-kaggle-v2/submission.json` (both engines
in one worker), apply the same provisional two-GPU multiplier and add a 600-second
buffer: **7,600 seconds (2 h 6 m 40 s)**. This historical cap is a budgeting assumption,
not proof that a future remedy/configuration/capture setup fits that worker. Review
the actual formal-run plan before committing quota; if it requires additional
workers or time, recalculate upward. No future run is authorized by this allowance.

Pilot plus that provisional formal reserve totals **22,200 seconds (6 h 10 m)**,
already 600 seconds above an unused six-hour allowance. Therefore feasibility is
**not confirmed** under the current conservative assumptions, and the GPU launch
guard must remain **NO_GO**. Before any pilot submission, Rayyan/Rija must verify
current available quota, actual provider accounting and a reviewed formal reservation
such that the complete chain fits with its buffers. Repeat the remaining-chain
check before the second pilot session. A future refresh cannot be assumed.

CPU implementation and fixture checks consume none of this GPU reservation. They
can be approved separately while the launch budget remains blocked. Resolve the
accounting or explicitly review caps/scheduling before launch; never silently shrink
support, precision, token caps or buffers, or spend paid resources to force a fit.

**Shared constraint:** Study 02's conservative reservation is 14,800 seconds;
this pilot's is 14,600. Together they require 29,400 seconds (8 h 10 m), exceeding
the last recorded full six-hour allowance even before prior usage. These are
separate draft ceilings, not a combined authorization or actual consumption.
Adding the separate provisional 7,600-second formal reserve brings all three
activities to 37,000 seconds (10 h 16 m 40 s). Preserve the formal reservation
before considering any Study 02 GPU allocation.
Prioritize the format pilot for GPU review, while observer source/CPU work can
progress independently. Reconfirm accounting/quota and separately review Study 02
before any subsequent launch; do not silently lower caps, reduce support or switch
hardware merely to fit both. No GPU session is launched by this draft.

After a successful reviewed pilot and approved remedy, run the original fixed
100-item formal check once under the approved configuration, matching hardware
and recorded effective settings. At least 97 matching valid numeric-answer pairs
are still required to accept T2.6 and proceed to Gate A/HO-07.

## Review artifact agreement

The Markdown and JSON drafts are supplied together with a SHA256 manifest in the
revision-2 review bundle. Both encode the same correctness stop, hardware routing,
whole-chain budget guard and pending CPU-only implementation approval. Study 02
remains source/CPU review only. Its installed hashes/accessors and full capture map
remain pending. Main's two-active-lead rules at `18351e6` are already integrated in
this checkout; neither the prior review nor this draft records a FREEZE or LAUNCH.
