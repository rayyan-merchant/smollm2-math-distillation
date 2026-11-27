# Canonical HF recovery — decision and execution package

**PROPOSED · Rija · 26 November 2026. Neither lead's approval is recorded here.**
Builds on `ae1e2f1`; this is an implementation/review package, not another investigation.
Latest fetched main: `aaca1d2` (HO-09 acknowledged). Current working branch also contains
historical T2.6 implementation/evidence not yet all integrated into main.

## Joint decision requested

Adopt Option E: Transformers HF canonical for all primary student comparisons;
retain vLLM for Qwen3 teacher generation; retain **97/100 matching valid numeric
answers** as independent student-engine substitution qualification. Do not mix
student engines before qualification. No student/model/objective/statistics/test-lock
change. Preserve original failed T2.6 and corrected 0/100 as failures.

The explicitly versioned proposed protocol is `tinymath-hf-canonical-v1`.
Its ID is not an adoption: the production registry stays unchanged until joint
approval and implementation. Freeze final code/config hashes before qualification;
changed execution needs a reviewed new version and fresh compatible evidence.
Historical scorer/prompt/studies remain identifiable.

Approve the exact architecture separately from the prompt/scorer selection. New
D20 proposes architecture and the bounded development exception; D21 subsequently
freezes selected prompt, candidate grammar, runtime and evidence-reuse policy.
Both rows in the prepared patch remain **TBD**. Humans must fill actual agreed
values/date/approval references; this package does not decide for them.

## Review artifacts

| Deliverable | Artifact |
|---|---|
| Exact governance diff | `docs/t26_recovery_governance_v2_PROPOSED.patch` |
| Base/post-image hashes and isolated graph validation | `results/runs/t26-corrections-20261127/governance-v2.json` |
| Revised acceptance suite | `docs/t26_gate_a_v2_proposed.md` |
| Gold-blind guide and human procedure | `docs/t26_extraction_review_guide.md` |
| Precision/recall criteria awaiting approval | `results/runs/t26-recovery/extraction-criteria-PROPOSED.json` |
| HF-only single-candidate pilot | `docs/t26_hf_pilot_proposed.md` and `hf-recovery-plan-PROPOSED.json` |
| Execution/provenance, commands and reuse | `docs/t26_canonical_hf_v1_proposed.md` |
| Exposure inventory and compute | `results/runs/t26-recovery/exposure-inventory-proposed.json`, `compute-PROPOSED.json` |
| Worker / CPU analysis / preparation / review aggregation | `src/tinymath/eval/{canonical_hf,hf_recovery,hf_prepare,extraction_review}.py` |

The 27 November correction package and approval sequence are in
`docs/t26_recovery_corrections_20261127.md`. D20 enables the approved pilot; D21
is selected after T2.10 and before final qualification. The original governance
patch and historical receipts remain preserved.

Only Rija/shared implementation and draft files change. The governance patch is
**not applied**. An isolated copy passes `validate.py` and `render_tasks.py --check`;
`git apply --check` succeeds against the reviewed base. No live task/blocker/gate/
handoff/decision record was edited. Approval requires both active humans, not an
agent approval or this proposal's text.

## Shortest critical path to HO-07

1. **Both humans review/approve architecture and pilot/grammar criteria.** Rayyan
   reviews environment, source hashes, snapshot pins and resource accounting. Merge
   historical diagnostic code/evidence as partial work where needed; do not claim
   that the old criterion passed. Integrate the jointly approved governance diff,
   record D20, and keep D21 pending until pilot selection.
2. **Rija performs the authorized coordination transition via scripts.** BL-0007
   directly blocks T2.7 and HO-07, so changing only `tasks.yaml` is insufficient.
   After the amendment lands, open a replacement blocker scoped solely to still-
   failing T2.6, then close BL-0007 as superseded in scope by that exact governance
   decision. Retain both records and the old failure. Never mark old T2.6 done.
3. **Both attest complete exposure inventory.** The missing probe request was
   recovered from its hash-bound archive; its 20 IDs are within the original 100.
   Known union = 100; 400 remain before new work. Raw old probe files remain missing;
   the question inventory is recovered. Confirm no additional runs/tuning exposures
   outside this inventory, add them if necessary, then freeze it. **No sample was
   selected here.** The preparer refuses an incomplete/unattested inventory.
4. **Development review + pilot.** Independently label the development extraction
   packet; freeze conservative grammar/criteria before confirmation. Review source,
   real tokenizer compatibility and CPU evidence; freeze the HF-only pilot; issue
   a separate LAUNCH. Generate 96 completions once and analyze all four cells.
   Complete human reasoning review; apply the predeclared selection rule. No more
   candidates, retries or borrowed cross-engine screen.
5. **Both record D21 and final configuration.** If new grammar remains a candidate,
   its production adoption is conditional on independent H19 acceptance. Approve
   the fresh 100-question confirmation/replay support, disjoint from all prior
   runs including pilot. Approve any exact reference reuse before generation.
6. **Fresh HF qualification.** New source/request/runtime freeze and separate
   LAUNCH. Collect 100 reference + 100 identical replay outputs; require 100 exact
   token matches with bound actual settings. Reuse the reference (not the duplicate
   replay) for independent extraction labels under frozen criteria; no additional
   confirmation generations are planned. Do not use exposed diagnostics as sole
   acceptance. H19 labels/consensus and actual acceptance remain human work.
7. **Operational integration + Gate A.** Integrate the selected reviewed version
   into evaluator/result schema/consumers, finish all Gate A checks and report.
   Changes that affect execution invalidate incompatible GPU evidence; metadata/
   scorer-only reuse is permitted only under the predeclared binding rules. Finish
   new tasks/H19/T2.7 via scripts with real evidence; one eligible human verifies,
   signs and tags Gate A. Commit/merge all HO-07 artifacts, then human publishes
   HO-07, Rayyan verifies and acknowledges. Deferred T2.6 does not block this path.

Post-approval transition command shape (not executed):

```sh
python3 scripts/coord/blocker.py open --task T2.6 --waiting-on rija \
  --reason 'Deferred student substitution remains unqualified at 97/100; historical failure preserved under approved D20 amendment COMMIT. This replacement does not block canonical Gate A or HO-07.'
# Record the returned blocker ID and commit its actual output.
python3 scripts/coord/blocker.py close BL-0007 \
  --resolution 'Scope superseded by jointly approved D20 amendment COMMIT; unresolved substitution failure retained in REPLACEMENT_ID. Original T2.6 did not pass; canonical recovery has separate tasks and acceptance.'
```

Replace the uppercase references with actual approval commit/new blocker ID.
These commands require explicit human authorization after adoption. No manual
state edits, fake completion, threshold reduction or premature handoff.

## Immediate human actions

- Rija and Rayyan: review the proposed diff/specs, approve D20/pilot/criteria, and
  attest complete exclusions. Independent confirmation criteria must be approved
  before its generation/review, not chosen after seeing precision/recall.
- Rija and independent teammate: label development sheets separately; resolve
  disagreement only after both original sheets are sealed. No gold is provided.
- Rayyan: supply reviewed installed HF source hashes, local pinned weight/tokenizer
  manifests, driver/runtime pins, actual quota/accounting and a feasible whole-chain
  resource plan. Review your owned downstream changes listed below.
- Both: review exact worker/capture diff, then FREEZE; a later explicit LAUNCH is
  separate. No current proposal authorizes a GPU job or governance application.

## Downstream owner checklist

| Component | Required alignment after adoption | Owner |
|---|---|---|
| V0 zero/five-shot; V1 | HF, one scorer policy, frozen template/system; retain D5 examples and V1 structure; regenerate native goldens and recompute D1 reference once | Rija |
| V2 human SFT | Same evaluation policy as V0; training user-template/conversion/masking aligned to final prompt; no change to train split | Rija eval / Rayyan train |
| V3a/V4a OMI-2 | Same scorer/prompt/evaluator within pair; recheck verification/hygiene/membership if grammar changes, then token-budget match; no edit to frozen pools | Rayyan data/train / Rija eval |
| V3b/V4b Qwen3 | vLLM teacher stays; D11 template adoption is explicit, non-thinking/sampling remain; recheck raw/verified pairing and budgets | Rayyan |
| V6 and tool-free voting | Same base HF renderer/scorer/settings; preserve D12 candidate/fallback and compute-matched comparisons; never gold in agent code | Rija |
| Q | Compatible declared 4-bit backend against its own 16-bit checkpoint, matched HF evaluation; retain HO-18/Gate D and actual backend compatibility checks | Rija, Rayyan env review |
| Human solution conversion, format hygiene, data verification, pools | Exact published accepted grammar; assess changed filtering/acceptance; do not reinterpret old pools in place | Rayyan |
| Teacher/training prompts and token budgets | Approved shared renderer, exact user template, teacher-native system retained; recount student tokens and D14 budgets if text changes | Rayyan |
| Configuration selection and result schemas | Protocol/scorer/prompt IDs + hashes, strict validity separate from legacy marker failure, truncation and accuracy; all D1/D15 comparisons consistent | Rija; Rayyan selection consumers |
| Handoffs/gates | HO-03/06 unchanged; HO-07 includes operational config/report, actual tasks/H19/gate/tag; later pool/freeze/final restrictions remain | Both, existing owners |

`src/tinymath/data/gsm8k_convert.py` is present and tracked (T3.1). Use its actual
shared conversion API for acceptance and few-shot preparation, with the normal
handoff/dependency checks. The earlier absence claim was incorrect.
Decontamination and other independently ready work may continue under today's graph.
Study 02 and all nonessential vLLM investigations reserve **zero** recovery compute.


## Verification and attribution

Completed by Rija: isolated worker/preparer/four-cell analysis, gold-blind review
and aggregation, private packet preparation, recovered probe ID inventory, proposed
patch/specs/runbook and CPU checks. The full-suite checkpoint passed 938 tests with 16
skips. After final portability/preparation checks, the final non-coordination suite
passed 904 with 16 skips, and all 29 focused recovery checks passed. The 37 unchanged
coordination tests passed in the full run. Scoped Ruff and patch/graph checks pass.
Both approved and experimental scorers accept all 500 converted validation gold
solutions and reject all 500 existing digit mutations; this is CPU scorer evidence,
not independent human extraction validation or a GPU gate pass. Machine-readable
receipt: `results/runs/t26-recovery/validation.json`.

Pending implementation after approval: operational evaluator/scorer-version
integration, production config and Gate A report runner, plus Rayyan-owned consumer
alignment. Pending evidence: independent human labels/reasoning review, installed
T4 compatibility, real pilot, fresh replay and provider accounting. No real sample
selection, launch, production policy change, blocker closure or HO-07 publication.

Message prepared for Rija to send Rayyan (not sent):

> Please jointly review the D20 governance patch, HF-only pilot and proposed
> extraction precision/recall criteria. The missing probe IDs are recovered;
> please attest whether any other validation generation/tuning runs are absent.
> Please review HF installed-source/snapshot/runtime pins and actual quota, take
> reviewer B's gold-blind development sheet, and plan your owned renderer/data/
> teacher/training alignment. No governance or GPU action has been taken.


Production integration must retain `scorer.py` as the immutable legacy API and
introduce an explicit versioned policy registry (`src/tinymath/eval/scoring_policy.py`)
rather than silently replacing the function used as the four-cell “original” arm.
Route evaluator/final/V6 and Rayyan-owned consumers through the accepted policy
from the operational config. Current analysis refuses mismatched frozen scorer
hashes; rerun historical analyses from their frozen source, or explicitly name a
new re-score. The proposed registry is a pending integration target, not active code.
