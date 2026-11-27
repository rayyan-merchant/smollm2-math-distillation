# T3.4 acceptance clarification and validation review

Status: T3.4 DONE; BL-0012 CLOSED; validation decisions approved and applied.
H17 and final training-pool approval remain unfinished. Prepared after results
and adopted through both active human approvals and merged PR #34.

## Current resolution after actual approvals

Both active humans approved the exact packet and clarification. Rija's GitHub
APPROVED reviews bind c05c66c and updated head 01301b6; PR #34 merged as
2e6beca. The approval manifest records each real approver separately. The
post-result clarification is adopted; no D8 threshold, automatic-removal rule,
locked split or default unresolved exclusion changed.

The supported live CSV now has exactly the approved 40 decisions and SHA256
5707cb85df80aebc7acd5afbe5b7a24553a556d86db4408661cc3b76b25f12e3.
There was no prior live decision file; no existing human decision was overwritten.
The reviewed original packets retain their exact bytes and blank historical
human columns; separate approval/application records supply actual authorization.

Actual derived files contain 6,868 retained and 105 excluded records. Cached
replay used the exact canonical exclusion expression, verified against its AST,
and an independent membership calculation. Eighteen records were reinstated;
six approved validation-KEEP records remain excluded by unresolved test flags.
All 104 test pairs (89 training records) remain unresolved and excluded. No
held-out test pair was semantically adjudicated. Outputs remain private under
data/decontam/t34-approved-validation-20261127. Aggregate hashes and evidence:
results/runs/t34-approved-validation-derived-20261127.json.

Original Kaggle v4 inputs, source, policy and all five output hashes were checked
again and preserved. The original 6,850/123 result is historical, not overwritten.
No embeddings or GPU work were rerun. Targeted CPU tests: 155 passed; scoped
Ruff, graph validation and render check passed. blocker.py closed BL-0012;
check_ready.py T3.4 --finish returned READY; task.py done recorded T3.4 done.
H17 and final training-pool approval remain unfinished.

## Historical preparation record

The following sections describe the pre-approval audit and proposed artifacts.
Their pending/projection wording is historical; the current resolution above
records actual approval, application and completion.

## Independently checked evidence

Kaggle v4's source, input projection, model revision, frozen D8 policy, installed
versions and all five output hashes were checked against the saved artifacts.
Pool outputs were reconstructed locally and matched the remote hashes. The
106 historical local and 28 remote test passes are genuine historical evidence;
new targeted CPU checks are recorded separately. No GPU run was repeated.

The original result is unchanged: 6,973 input, 6,850 provisional retained,
123 review-excluded, zero automatic removals, and 144 distinct unresolved pairs.
There are 40 validation and 104 test pairs, zero train/validation ID overlaps,
and zero normalized exact question overlaps across all five held-out sets.

The supplied CSV covers the 40 validation pairs exactly. Both texts, every
detection method and score match the original private queue. It proposes 24 KEEP
and 16 REMOVE, including 14 strong inverse/template-family recommendations and
two borderline conservative exclusions. Both human decision columns are blank.

The agent independently read all 40 validation text pairs and agrees with the
recommended actions. The borderline cases remain provisional conservative
judgments, not proven common-source duplicates. There are no action disagreements.
No gold answers or model predictions were used. The 104 test pairs were not
semantically inspected or adjudicated; only aggregate membership/exclusion and
artifact-integrity checks were performed.

## Why the original wording is inconsistent

The split builder partitions original source IDs and rejects normalized exact
question overlaps. Its immutable split files and manifest still match the
published hashes. Source inspection and synthetic lock/split tests support that
behavior; no locked split was regenerated. The observed validation pairs have
different IDs/texts and are inverse variants, related source templates or
incidental shared wording/concepts. Such pairs can exist in the original corpus
without an ID-partition or exact-overlap bug. Their discovery does not itself
prove the split code is wrong, nor does a non-exact flag prove contamination.

D8 intentionally queues such similarities for review, while the old acceptance
sentence called any validation flag a split-handling bug. The proposed TASKS.md
clarification keeps zero ID/exact-overlap requirements and requires examination
of any actual split error, without suppressing D8's intended review signals.

The change was proposed AFTER the results. It changes the interpretation of a
diagnostic acceptance sentence and therefore needs explicit two-lead approval.
It does not change detection code, D8 thresholds, automatic removal rules,
default exclusion, locked data, model evaluation thresholds or human review
requirements. No model-result-based threshold tuning is involved.

## Exact private approval artifacts

All files below are Git-ignored; their hashes are bound in
results/runs/t34-validation-review-audit-20261127.json.

- data/decontam/T3.4_validation_review_proposed.csv: unchanged supplied proposal.
- data/decontam/T3.4_validation_review_independent.csv: paired texts and independent
  agent reasoning, with human columns still blank.
- data/decontam/T3.4_validation_decisions.PROPOSED.csv: exact supported three-column
  schema, pool_id/heldout_id/decision; 24 lowercase keep and 16 lowercase remove.
  It is NOT the live decision file and must not be applied without both approvals.
- data/decontam/T3.4_validation_decisions.BLANK.csv: same schema with blank decisions
  for the humans to fill instead if they disagree.
- data/decontam/T3.4_validation_approval_PENDING.json: source/queue/packet hashes and
  Rayyan's explicit approval and a null Rija approval. It is not joint approval.

The existing implementation consumes the three-column decision schema; it does
not enforce two-human identity itself. The coordination review process supplies
that authorization. Do not use the agent's recommendation as a human signature.
Do not put private text or these decision packets in GitHub.

## Conditional counts, not applied results

If both humans approve these exact 40 actions, six proposed KEEP training records
still have unresolved test flags. The canonical rule excludes a record if ANY
of its flags is unresolved or REMOVE; therefore those six cannot be reinstated.
A new synthetic regression verifies this behavior through decontaminate itself.

With the unchanged 104 test pairs (89 affected training records), the proposed
validation actions would reinstate 18 records, yielding 6,868 retained and 105
excluded. These are a projection, not the original GPU result or an applied
human decision set. No live review_decisions.csv existed at inspection time;
future application must preserve any decisions added in the meantime.

## Completion after actual approvals

1. Obtain Rayyan/Rija approval of the clarification PR and exact private validation
   packet. Record the approvals honestly and integrate governance by normal PR
   review; this draft alone changes no effective rule on main.
2. Merge approved validation decisions into the existing supported decision CSV,
   preserving all existing human decisions and refusing conflicts. Add no test
   decisions. Recheck queue and packet hashes before application.
3. Apply decisions to the cached, verified detection result. Preserve the original
   GPU receipts and produce a separately labelled derived manifest/summary.
   Unresolved test flags remain excluded; do not rerun inference for this step.
4. Record the agreed resolution using blocker.py close BL-0012, run
   check_ready.py T3.4 --finish, and only then task.py done with complete evidence.
   If readiness or acceptance fails, retain partial status.
5. Keep H17 unfinished. No final training-pool approval, gate, handoff publication
   or other task completion follows automatically from this clarification.

## Rayyan approval recorded 27 November 2026

Rayyan explicitly approved the exact private decision packet (SHA256
5707cb85df80aebc7acd5afbe5b7a24553a556d86db4408661cc3b76b25f12e3)
and PR #34 clarification at reviewed head
1d4c1bac16d5e69cd670e20d5f07c85f1d8a75c1. The original private packet
bytes remain unchanged; the separate approval manifest records his instruction.
Rija must independently review and approve both. No live decisions have been
applied, no effective governance adoption is asserted, and H17 is unfinished.
