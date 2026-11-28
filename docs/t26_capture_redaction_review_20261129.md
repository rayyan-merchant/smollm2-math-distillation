# Capture redaction correction — owner review required

**Adoption update (29 November):** Both leads explicitly authorized the scoped
two-file exception and backend retry. The exact correction is applied and published
at `6a68171e4ef62e7274da78f49b71cc9dacbff338`; all 26 tests and normal ownership
checks passed. Permanent roles/ownership and true Rija authorship are unchanged.
BL-0019 is closed through the official script. Backend-only version 2 was submitted
under request `1de01346dd3aa8f3aab19829d187ac49d63bac5b0a1dc9e7d192924d2c8a49ba`.
BL-0015 remains open pending actual complete capture evidence. The original owner
action/proposal and failed receipts below remain historical evidence.

The authorized model-free capture reached terminal ERROR. All approved core pins,
CUDA, the two Tesla T4s, clean source commit and installed HF generation source
matched. All command exits were zero. Its worker took 16.741 seconds; the account
meter increased by 23.364 seconds and now reserves zero. This is not a separate
per-session billing-duration measurement. Actual receipts and their verification:
`results/runs/t26-native-runtime-capture-20261129/`.

The sole failed collector predicate was `lock_redacted`. Its generic `token=`
regex also matches the suffix inside an ordinary `tiktoken==VERSION` distribution
pin. The only changed lock line is that package pin, without a URL. Its original
version was lost from the saved lock; it is **not reconstructed or guessed**.
The original ERROR/incomplete receipt remains unchanged and is not relabeled passed.

## Bounded correction

Proposed patch: `docs/t26_capture_redaction_fix_PROPOSED.patch`.
SHA256: `688700618941d90abb85f1ef84ea736069ef65b0250c807663c287b987d437fd`.

Add `redact_freeze`, used only for trusted `pip freeze` output. Full distribution
version-pin lines are preserved; all other lines use the original sanitizer.
General command-log redaction is unchanged, including equals-prefixed secrets.
Actual URL credentials/query tokens still redact, and such a lock still fails the
unchanged full-freeze acceptance guard. No package, core pin, source accessor,
scientific criterion, model or dataset changes.

26 CPU tests passed, including original collector tests, ordinary pins, credential
contexts, generic log behavior and complete/incomplete capture outcomes. Scoped
Ruff passed. Applying the exact patch in a temporary original-source copy produces
the verified after-file bytes. Active Rayyan-owned files were not modified.
Audit: `results/runs/t26-capture-redaction-cpu-review-20261129.json`.

## Rayyan's concrete action

`OWNERS.yaml` assigns `envs/*` to Rayyan. CLAUDE.md section 5 says a change needed
in another lead's file must be addressed to its owner, not made by the requesting
agent. This ordinary collector correction needs owner review/application, not a
new architecture discussion. The collector lives on the infrastructure branch;
it is not currently present on main.

On Rayyan's collector branch, fetch this review branch and extract the proposed
patch to a temporary file. Verify the exact patch SHA above and both before-file
hashes from the audit before applying:

```sh
git apply --unidiff-zero --check /tmp/t26_capture_redaction_fix_PROPOSED.patch
git apply --unidiff-zero /tmp/t26_capture_redaction_fix_PROPOSED.patch
python3 -m pytest envs/kaggle/t26-infrastructure-preflight/test_collect.py -q
```

The collector's expected before SHA is
`c18c49558208b0ed44e3bacd440ba404861122de1bae9e5120ddae01413d88a9`;
corrected SHA is
`bdb56c75dbae9fdc4a1ee4ba27176edfce92cfe6d05e23136a93b75280b03d7a`.
Review, commit and publish the corrected owned source and tests through the normal
workflow. Rija then verifies that real commit and binds the exact follow-up
capture request. The old authorization binds the old collector hash; this document
is **not authorization for a changed worker or another GPU job**.

BL-0015 remains open. There was no model construction, data access, generation,
training, pilot FREEZE/LAUNCH or HO-07 publication. Do not repeat the failed run
unchanged or waive the complete-freeze requirement.

## Message prepared for Rija to relay

Rayyan: the capture matched the adopted native pins, both T4s and HF source, but
failed because the sanitizer redacted a normal tiktoken version pin. Please review
and apply the exact proposed collector patch above on your infrastructure branch;
26 CPU tests pass and security/full-freeze guards remain intact. Publish the
corrected collector commit so Rija can bind the follow-up capture request. The
failed receipt is preserved, BL-0015 stays open and no retry is launched.
