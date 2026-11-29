# Controller-verified HO-06 boundary — implementation for review

29 November 2026. Both leads approved the scope and conservative resource planning,
not this source implementation, merge, FREEZE, LAUNCH, uploads or GPU use. Evidence:
results/runs/t26-controller-boundary-joint-scope-20261129.json. BL-0020 stays open
until the implementation is independently reviewed/adopted and its cause removed
through the official script. Original T2.6, D21, Gate A and HO-07 are unchanged.

## What changed

Only Rija-owned canonical_hf.py, hf_prepare.py and evaluator tests implement the
new boundary. No coordination script, dependency, threshold, handoff or other
lead's implementation is changed. The legacy local check_ready path remains the
default; incomplete remote evidence cannot silently fall back to it. The new
boundary is explicitly limited to this T2.10 pilot, not replay or final evaluation.

The controller requires clean current adopted main, actual Rija identity and a
successful fresh fetch. It runs the unchanged official T2.10 readiness check
(including bootstrap HO-01) and explicit HO-06 hash verification against actual
local artifacts. Failure, dirty/unadopted source, skip-fetch or a changed state
produces no READY receipt. The snapshot covers every authoritative file and
folder membership under scripts/coord, state/tasks, gates, handoffs and blockers,
plus tasks.yaml, DECISIONS.md, OWNERS.yaml and Git tags. Thus added/deleted inputs,
not just modified previously listed files, invalidate the evidence. Directory
membership includes absence; bytecode caches are not authoritative source.

A text-free receipt binds this snapshot, source commit, actual successful checks,
HO-06 record hash (which binds its publication, acknowledgement and artifact
references), original request/sample hashes and one safe named run. No split text,
solutions or gold appear in it. Both FREEZE and the separate LAUNCH must include:

- controller_boundary = controller-verified-ho06-v1
- controller_preflight_sha256 = canonical_hf.digest(the exact receipt)
- run_id = the single named run

Both stages retain their genuine human approval references and exact request/
freeze links. Resource approval and actual accounting confirmation remain required;
approval of resource PLANNING is not those execution confirmations. CPU fixture
approval strings are synthetic test values, never human evidence.

Before submission, the controller reruns official verification and compares the
entire resulting evidence with the frozen receipt. This also rechecks actual
external artifact bytes, which are intentionally absent on the GPU. Changed/new
blocks, upstream state, revocations, tags or artifact bytes require renewed review.
The GPU checks the reviewed snapshot and receipt hashes instead of reading external
split files. Every original runtime/model/tokenizer/source/cache/provenance guard
still runs before model construction. hf_prepare.py itself must be source-bound.
The output directory must retain the approved run name.

## Freshness, queue and repeat semantics

prepare-submission creates a one-shot submission.json with exclusive creation.
check-submission repeats actual official controller verification immediately before
the backend POST, checks the flat payload, and enforces submission within300seconds
of marker creation. It performs no provider call. The caller must not submit after
the deadline, copy a used payload to retry, or delete a marker after an ambiguous
submission. Preserve failures; inspect provider version/status before any human-
authorized replacement. A second prepare on the same payload is refused.

A queued worker may start within86,400seconds of that fresh marker. This window
allows ordinary Kaggle queuing without claiming continuously live coordination.
After it, the worker refuses before model loading; there is no automatic relaunch.
Eligibility is established at controller submission and pinned to the approved
source. Known revocation/new blockers during queuing require the account holder
to stop the run. This code does not claim continuous upstream monitoring or a
distributed provider-side exactly-once service. The backend caller must retain
one named notebook/version/submission record; this module does not allocate it.
The GPU cannot establish a newer upstream state without the controller's check.

## Question-only transfer boundary

The private payload must contain exactly five flat, nonsymlink files:
request.json, preflight.json, freeze.json, launch.json, submission.json.
Unexpected files/directories/CSV/JSONL/symlinks, altered contents, unexpected
request fields or unallowlisted authorization metadata are refused. Source and
the eight pinned public snapshot files are acquired separately and hash checked.
Do not copy the controller workspace, data/splits, credentials or review packets.
The marker is fresh evidence produced under the reviewed controller contract;
its digest is retained in the worker receipt along with the frozen preflight hash.
Math accuracy/scoring analysis remains local; legacy-v1 primary and V3 descriptive.

## Commands AFTER review, adoption and actual cause removal

No command below supplies human approvals. No upload or GPU execution is currently
authorized. Merge reviewed source first, then use blocker.py close BL-0020 with
actual implementation/review evidence, commit/push its state, and synchronize main.
Do not close BL-0020 merely because the scope approvals exist.

Rebind the prepared private request to that final clean main commit by refreshing
its reviewed source hashes (including both changed modules and this runbook).
Keep the same items, rendered prompts, token IDs, inventory and ordered sample.
Verify the original sample canonical digest remains
3d4a7f854f6cd8eedf16bd841ff7a30f861926c1db4c77c8302000d6e2de7208.
Do not call a selector again. The old request11cf94d6 is historical preparation,
not a freeze of the new implementation. Validate_request and native snapshot/
scorer version checks must pass again before presenting the final package.

```sh
# On the real controller with accepted external artifacts; CPU preparation only.
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src "$CPU_PYTHON" -m tinymath.eval.hf_prepare \
  controller-preflight --request "$PRIVATE/request.json" \
  --run-id "$APPROVED_RUN_ID" --out "$PRIVATE/preflight.json"
```

Obtain both exact FREEZE approvals binding that receipt and resource plan, then
separate named LAUNCH approvals binding the resulting freeze hash. Place genuine
records in the payload; do not fill approval references to get past the guard.
Refresh quota/no-overlap/charging evidence and verify the approved backend account,
image, public snapshot acquisition and one named notebook/version before submission.

```sh
# Still controller-only. These commands do not allocate a GPU or submit a job.
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src "$CPU_PYTHON" -m tinymath.eval.hf_prepare \
  prepare-submission --payload "$PAYLOAD"
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src "$CPU_PYTHON" -m tinymath.eval.hf_prepare \
  check-submission --payload "$PAYLOAD"
# Only an approved backend caller may now POST this named run before submit_before.
```

Approved backend entry point, inside the bound source checkout and existing outer
4,100-second provider timeout; retain the3,500-second whole worker limit including
any setup/acquisition. Recheck core native versions/source/device/driver and all
snapshot hashes; no package replacement, extra model, extra generations or retries.

```sh
CUDA_VISIBLE_DEVICES=0 PYTHONPATH=src timeout --signal=TERM 3500s "$HF_PYTHON" \
  -m tinymath.eval.canonical_hf \
  --request "$PAYLOAD/request.json" --freeze "$PAYLOAD/freeze.json" \
  --authorization "$PAYLOAD/launch.json" \
  --controller-preflight "$PAYLOAD/preflight.json" \
  --submission "$PAYLOAD/submission.json" --controller-payload "$PAYLOAD" \
  --model-snapshot "$MODEL_SNAPSHOT" --tokenizer-snapshot "$TOKENIZER_SNAPSHOT" \
  --out "$PRIVATE/$APPROVED_RUN_ID"
```

No live decoder/cache qualification is inferred from CPU fixtures. After the
96-generation pilot, both humans review quality, then D21 and the established
qualification/H19/GateA/HO-07 sequence follow. No new scorer or prompt is introduced.

## CPU verification

55 new boundary cases; targeted676passed/4skipped; full repository CPU suite
1128passed/9skipped. ScopedRuff, whitespace, graph and task-document checks passed.
The full run completed after a long coordination simulation; no simulation or
governance file was changed. These results do not establish live HF cache or
GPU execution compatibility. Exact evidence is in
results/runs/t26-controller-boundary-implementation-20261129.json.

## Independent-review corrections: returned evidence and human stages

These corrections add provenance checks, not a new architecture, scorer, prompt,
resource limit or experiment. The original ordered48 IDs and both prompt variants
stay fixed. No actual FREEZE or LAUNCH record has been created by this correction.

Final controller requests must include
`bindings.controller_boundary = controller-verified-ho06-v1` before their request
hash is frozen. The marker binds this already-approved execution mode to the
request, so removing returned proof fields cannot downgrade it to a local run.
Rebinding changes metadata/source hashes only; preserve the original items and
ordered sample. Old unfrozen preparation requests are not execution approvals.

For controller mode, FREEZE and LAUNCH now carry their own `approvals` reference
maps and `human_authorizations` manifests. For each rija/rayyan entry, require:

- human: the matching active lead identity;
- stage: FREEZE or LAUNCH, matching that record's actual stage;
- reference: locator of a genuine human statement/record, also present in that
  stage's approvals map;
- record_sha256: content hash of that exact retained human record;
- subject_sha256: FREEZE uses `freeze_authorization_subject(freeze)`; LAUNCH uses
  `digest(freeze)` after its genuine FREEZE records are populated.

The FREEZE subject covers every scope/resource field, excluding only approvals
and human_authorizations to avoid circular references. Thus resource or controller
scope changes invalidate the recorded FREEZE subject. Each person's LAUNCH must
have a different reference and content hash from their FREEZE record. A genuine
joint statement can cover both leads within one stage; four separate messages
are not newly required. A FREEZE statement alone is never LAUNCH authorization.

These are traceable manifests for genuine records retained by the controller,
not software-created approvals or cryptographic proof of human identity. Reviewers
must be able to resolve the references and inspect the actual records. Do not
invent references/hashes or use the synthetic unit-test values. Earlier local-only
instructions that retained a shared reference map do not substitute for these
stage-specific controller records. Resource-PLANNING approval is still not an
execution accounting confirmation or either stage approval.

The worker records its actual start time, FREEZE/LAUNCH/preflight/submission
hashes, boundary and run ID in the returned receipt. Local pilot analysis now
requires the exact original five-file controller evidence directory:

```sh
PYTHONPATH="$CPU_IMPORT_PATH" "$CPU_PYTHON" -m tinymath.eval.hf_recovery \
  --request "$PAYLOAD/request.json" --run "$RETURNED_RUN" \
  --controller-evidence "$PAYLOAD" --out "$PRIVATE/pilot-analysis.json"
```

Before loading local validation gold, analysis checks the returned receipt against
that approved request, preflight, submission, FREEZE and LAUNCH, including source,
protocol and named run, and verifies the stage-specific manifests. It verifies the
frozen controller-verifier source as an analysis dependency. It validates queue
eligibility at the recorded worker start, not the later analysis clock, and binds
the approved coordination snapshot rather than requiring live state to stay frozen
after the run. Existing prediction/transcript and scorer/version checks still run.
The analysis output retains the checked evidence hashes and human-record manifests.

Historical local receipts/requests with no controller boundary keep their original
acceptance path and require no newly fabricated controller evidence. Existing
frozen-source/scoring requirements still apply; this compatibility does not waive
those requirements or reinterpret historical results. No controller-mode evidence
may silently take that historical path.
