# T2.10 pilot preparation — review packet, 29 November 2026

Current update: both leads' boundary/resource-PLANNING scope approvals are recorded
in results/runs/t26-controller-boundary-joint-scope-20261129.json. Implementation
is published in a6b1485, with1128 full CPU tests passed/9skipped and55 new boundary
cases. See docs/t26_controller_boundary_execution_20261129.md and its evidence
receipt. Independent implementation review/adoption, scripted BL-0020 closure,
final same-sample source rebind, FREEZE and separate LAUNCH remain pending. The
preparation/request hashes and proposed-scope text below are historical; they do
not freeze the later implementation or request a repeat scope approval.

Status: request prepared; **not FREEZE-ready and not LAUNCH-authorized**.
No new model, inference, training, scorer development or final evaluation ran.

**Rayyan review update:** the narrow boundary and conservative resource planning
scope below are approved on Rayyan's behalf under his explicit "resolve and
approve" instruction. The exact proposal/resource hashes, independent checks and
limits are in results/runs/t26-controller-boundary-rayyan-review-20261129.json.
Rija's separate human approval is still required; no implementation, FREEZE or
LAUNCH is approved by that record. BL-0020 remains open until its cause is removed.

## Completed

- Synchronized the preparation branch with main a8dd55e. D20 is DECIDED; D21
  remains TBD. BL-0015 is closed on main after Rayyan's genuine capture. Preserve
  his 41.510-second account/run total separately from Rija's 58.147 seconds.
- Reconciled the collector fix by retaining the already jointly approved trusted-
  freeze-only repair. Collector bdb56c75dbae9fdc4a1ee4ba27176edfce92cfe6d05e23136a93b75280b03d7a.
  Three additional credential reproductions are redacted; valid tiktoken pins
  survive only in trusted freeze output. PR43 at ddfba81 now contains this exact
  corrected collector, independently verified byte-for-byte. The retained
  docs/t26_pr43_reconciliation_PROPOSED.patch targets historical PR43 head8d9125a;
  it is historical evidence, not an instruction to patch the corrected current
  head. PR42/43 still require ordinary review/merge; no further repair is asserted.
- Main's open BL-0019 belongs to Rayyan's T4.1 work and is preserved byte-for-byte.
  The older branch-only collector blocker with the same ID is archived under
  results/runs/t26-collector-blocker-branch-history-20261129.md, not substituted
  into current coordination state. Original capture failures remain unchanged.
- Verified all eight pinned native snapshot files (727,051,918 bytes total).
  CPU request rendering used Transformers5.20.2/Tokenizers0.23.3, offline, without
  constructing a model. CPU scoring pins: Math-Verify0.9.0/SymPy1.14.0/NumPy2.2.1.
- Used the genuine separate-personal-confirmations inventory, file SHA256
  8332dd0c2c7009ab4c2fbd80acc7556f3ad5aa823cdc4c7d93adca2dc87763d4.
  Selected exactly48 of400 eligible validation questions; zero overlap with100
  excluded IDs. No generation occurred, and no gold is in the request.
- Original scorer legacy-v1 is primary; explicit-numeric-v3 is descriptive only.
  Same saved outputs support all four A/B/C/D cells.24 counterbalanced calls,
  batch4,96 planned generations, maximum49,152 generated tokens; systemA fixed.
- CPU verification:305passed/1skipped, zero failures/errors. This includes the
  native tokenizer prompt checks, evaluator fixtures and26 collector tests.
  The skipped test is locked few-shot exemplar selection, outside this zero-shot
  pilot. This is no live-cache, inference, replay or GateA qualification claim.

## Concrete private request and public manifest

Execution source prepared against current main:
`a8dd55ea13d0f6cd8370e4b48c48d2c5649cca20`. All bound source-file bytes match that commit.

- Request canonical SHA256: `11cf94d640631e4ffe1142e7c5d5168b61ed4508f7bb41c1d874f68773e80773`.
- Ordered sample canonical SHA256: `3d4a7f854f6cd8eedf16bd841ff7a30f861926c1db4c77c8302000d6e2de7208`.
- Resource-plan file SHA256: `c247b0fba5729bd3da654ec4a11829229b77d2c40871e8fd71f29756a37b347f`.
- Public preparation-manifest file SHA256: `69f086c84c7ea46edec70f59ea4f559ae5b1a523ebd3743fef5f2ebfff812998`.

Private files (not committed/uploaded):

- /private/tmp/t26-pilot-freeze-20261129/pilot-request.json
- /private/tmp/t26-pilot-freeze-20261129/pilot-request.sample.json
- /private/tmp/t26-pilot-freeze-20261129/exposure-inventory.json
- /private/tmp/t26-pilot-freeze-20261129/pilot-freeze-PENDING.json

Canonical digests use canonical_hf.digest; they differ from pretty-file SHA256.
The manifest records both where applicable. Approval fields remain null/false.
The draft freeze does not authorize anything.

## Resource review

Backend quota at2026-11-29T11:41:04.864897+00:00:107,941.853seconds remaining,
zero reserved, paid scaling disabled, existing capture COMPLETE. This is one
account, not an asserted aggregate60hours. Refresh immediately before launch.

Retain3,500-second worker caps. Propose a4,100-second provider hard timeout for
six serial sessions (pilot, replay and four baseline arms), including600seconds
setup/overhead per session. Nominal total24,600seconds at the published1x rule;
reserve49,200seconds for conservative2x sensitivity. Headroom58,741.853seconds.
These caps/reservations are not measured inference time or provider charges.
The provider's1x statement is dated2022; observed account deltas do not themselves
establish a current multiplier. Both leads must accept the cited evidence and
conservative headroom before the accounting field can be confirmed.

Historical pilot projection449–506seconds is not native-stack measured runtime.
Baseline few-shot/V1/system-B cap feasibility remains unmeasured; update the
remaining forecast from actual pilot timing and review before baseline launch.
Do not reduce sample support to fit a cap. No reference reuse or new extraction-
confirmation generation is assumed. Changed conditions/D19 require re-budgeting.
Teacher API, SFT, verifier and quantization are outside this student recovery plan.

## Actual execution blocker — BL-0020

The unmodified canonical_hf.run calls scripts/coord/check_ready.py T2.10 on the
GPU host. T2.10 requires HO-06, whose artifact is the entire external data/splits
folder. CPU reproduction of a clean main source export returns exit10: directory
hash does not match the accepted handoff because external split files are absent.
The same official preflight passed on the controller with genuine local artifacts
at sample preparation, before the new BL-0020 was opened.

A source-plus-question-only GPU bundle therefore cannot run unchanged. This is
not a new scientific gate or a missing infrastructure capture. The worker guards
correctly refuse missing inputs. No locked answer files were uploaded and no
handoff or readiness result was fabricated. Evidence:
results/runs/t26-pilot-backend-preflight-20261129.json.

## Narrow proposed boundary for joint human review

Approve the following implementation scope before treating a remote readiness
receipt as an acceptable alternative to direct GPU-host artifact verification:

1. Controller runs the unchanged official T2.10 readiness and HO-06 verification
   against actual current committed coordination state and local accepted files.
   Failure produces no transferable READY receipt.
2. A text-free receipt binds exact source/coordination/script hashes, actual exit
   status, existing HO-06 artifact hashes/publication/ack references, task and
   request/sample hashes. It represents an actual completed check; it does not
   create, publish, replace or acknowledge a handoff.
3. GPU worker may consume that receipt only when its exact digest and this boundary
   are explicitly included in both leads' FREEZE and separate LAUNCH. It verifies
   source/config/request/receipt bindings and refuses missing, altered or stale
   evidence. No silent fallback or general skip-readiness switch.
4. Controller revalidates current readiness immediately before backend submission;
   human approval applies only to that named run. GPU receives only the question-
   only request, public pinned snapshot and reviewed source/authorization metadata.
   Full split files and gold stay off the GPU payload. Analysis/scoring stays local.
5. Preserve all model/runtime/snapshot/scorer/cache/provenance guards. Add CPU
   failure cases for blocked source, altered receipt/request/script/coordination
   hashes, missing approvals and accidental gold transport before any GPU run.

Proposed owned implementation scope: src/tinymath/eval/canonical_hf.py,
src/tinymath/eval/hf_prepare.py, tests/test_evaluator.py and accompanying reviewed
protocol/runbook text. No changes to scripts/coord/*, governance dependencies,
thresholds, handoff state or another lead's owned code. Both leads must review the
resulting exact source diff before FREEZE; this proposal is not implementation or
approval. If the humans reject this boundary, do not route around the block.

After approval and CPU implementation, preserve these same48 IDs and rebind the
request to the actual new reviewed source commit; do not resample or change prompts.
The current prepared request digest is not a freeze of future modified code.

## Human actions and critical path

1. Rayyan's narrow controller/worker boundary and planning-resource approval is
   recorded in the review receipt above. Obtain Rija's separate genuine approval
   of those exact hashes. Review/merge the already reconciled collector through
   the ordinary non-author workflow; do not apply the historical PR43 patch to
   ddfba81. No extra capture or automatic GateA qualification follows.
2. Implement/test the approved boundary, merge reviewed source, close BL-0020 only
   via blocker.py when its actual cause is removed, and refresh exact request/source
   hashes while retaining the same ordered48-question support.
3. Obtain joint FREEZE of that final package; obtain separate LAUNCH of its freeze
   hash, exact backend transfer scope and bounded free-T4 resource plan. Confirm
   no competing interactive account session; no paid scaling or automatic retry.
4. Run only the96-generation HF pilot, capture effective dynamic cache/settings
   and token IDs, analyze both scorers locally, and complete both human quality
   reviews. Then D21 -> T2.11 -> applicable H19 -> T2.7/GateA -> sign/tag -> HO-07.

No GPU command is executable from this packet alone. The existing guarded CLI in
canonical_hf remains the engine entry point after the reviewed boundary and real
FREEZE/LAUNCH records exist; do not bypass its current failure to force execution.
