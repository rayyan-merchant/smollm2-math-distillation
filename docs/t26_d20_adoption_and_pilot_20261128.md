# D20 human adoption and HF pilot execution

28 November 2026. Execution checklist, not another extraction study. Scope accepted
in the current human instruction: original pilot scorer primary; V3 descriptive
secondary only, never production; no more extractor development or student-vLLM
work. D21 remains undecided until the actual pilot and applicable review.

## Current verified status

PR #35 is OPEN/MERGEABLE at recovery commit
`6bd404754df219918c07148203ab7b0555ed671f`; GitHub reported no reviews and no
status checks. There is no tracked `.github/workflows` configuration. This is not
proof of passing CI. Fetched main is
`52a4a0b5c336137dd141590b311cca0a7e689f4d`, with no D20 row.

Both genuine named approvals of patch SHA256
`552154e971ae7f805ba1cdc2a7b86a64ad0d4fbebb106cff7acf8b9da4c37d47`
are in `results/runs/t26-D20-joint-approval-20261127.json`. No repeat architecture
approval is requested. CLAUDE.md §5, DECISIONS.md and COORDINATION.md §7 require the
human governance commit and both leads' PR approval. The coding agent has prepared
but has not executed that human action or impersonated GitHub reviews.

The exact patch plus D20=DECIDED/D21=TBD was tested in an isolated copy:
**76 tasks, 26 handoffs, 10 gates, 21 decisions, no deadlocks**; task documentation
regenerated and checked in sync. The active checkout's graph remains unchanged.

## Human adoption commands

Run in a clean clone with the reviewed CPU environment, from the repository root.
On this laptop the verified Python is
`/Library/Frameworks/Python.framework/Versions/3.12/bin/python3`.
The helper below verifies the original patch digest and genuine approval receipt,
applies the original patch, records its approved value and approval references in
D20, keeps D21 TBD, and validates/renders the graph. Its default does not commit.

```sh
CPU_PYTHON=/Library/Frameworks/Python.framework/Versions/3.12/bin/python3
export CPU_PYTHON
git fetch origin
# A fresh human adoption branch; do not overwrite an existing branch.
git switch -c codex/t26-d20-human-adoption origin/codex/t26-hf-recovery-review
bash docs/t26_d20_human_adoption.sh
git diff -- DECISIONS.md TASKS.md tasks.yaml CLAUDE.md COORDINATION.md \
  gates/gates.yaml handoffs/registry.yaml agents/RIJA.md agents/RAYYAN.md HUMAN_TASKS.md
# The human reviews the actual applied diff, then commits with the required flag.
git add DECISIONS.md TASKS.md tasks.yaml CLAUDE.md COORDINATION.md gates/gates.yaml \
  handoffs/registry.yaml agents/RIJA.md agents/RAYYAN.md HUMAN_TASKS.md
TINYMATH_ALLOW_GOVERNANCE=1 git commit \
  -m 'T2.10: adopt jointly approved D20 HF canonical governance'
git push origin HEAD:refs/heads/codex/t26-hf-recovery-review
```

Required PR checks, in the reviewed CPU development environment:

```sh
TINYMATH_ALLOW_GOVERNANCE=1 "$CPU_PYTHON" scripts/coord/check_ownership.py --base origin/main
"$CPU_PYTHON" scripts/coord/validate.py
"$CPU_PYTHON" scripts/coord/render_tasks.py --check
PYTHONPATH=src "$CPU_PYTHON" -m pytest -q
```

The last command needs the project's CPU test dependencies. Do not claim success
from the earlier 570-test focused run for a newly changed governance head. Attach
actual command output/results for that head to the PR; if CI is available, require
its actual successful checks too. No automated CI configuration was found locally;
adding shared CI infrastructure is not a prerequisite silently introduced here.

Both humans record approval of the final governance head. The non-author uses
`gh pr review 35 --approve` from their own account. GitHub does not allow an author
to approve their own PR; the author records their named approval in a PR comment,
with the exact adoption commit and patch hash. Do not submit a review as the other
person or invent a second account. Then the reviewer merges the exact reviewed
head, using the repository's normal merge method, after actual checks pass.
If configured, `gh pr checks 35 --watch` observes checks; an empty check list is
not a passing test result. Obtain the real merge commit with
`gh pr view 35 --json state,mergeCommit`.

## After actual adoption on main — Rija's authorized transition

The current user authorizes this transition only AFTER adoption. First fetch main
and verify the adopted definitions, D20 DECIDED, D21 TBD and both human approvals.
Use a clean checkout synchronized with main. Substitute the actual adoption commit
and the actual returned replacement ID; never copy placeholder values literally.

```sh
python3 scripts/coord/blocker.py open --task T2.6 --waiting-on rija \
  --reason 'Deferred student substitution remains unqualified at 97/100; historical failure preserved under approved D20 amendment ACTUAL_ADOPTION_COMMIT. This replacement does not block canonical Gate A or HO-07.'
# Record the returned replacement ID before closing the former broader blocker.
python3 scripts/coord/blocker.py close BL-0007 \
  --resolution 'Scope superseded by jointly approved D20 amendment ACTUAL_ADOPTION_COMMIT; unresolved substitution failure retained in ACTUAL_REPLACEMENT_ID. Original T2.6 did not pass; canonical recovery has separate tasks and acceptance.'
python3 scripts/coord/check_ready.py T2.10
```

Commit/push the script-produced blocker records normally. Do not edit states by
hand or mark T2.6 done. Nothing in this checklist publishes HO-07.

## Outstanding human inputs

- Each lead confirms all validation exposures they performed or commissioned:
  additional run names/IDs, or explicit NONE, against the known inventory. Current
  `results/runs/t26-recovery/exposure-inventory-proposed.json` excludes 100 IDs,
  leaves 400 before new runs, and has two unset completeness attestations. No
  48-question selection is permitted until reconciliation and both attestations.
- Rayyan supplies/prepares the actual free T4 runtime; Rija verifies its installed
  source/accessors, software lock, driver/GPU/CUDA, native tokenization and effective
  generation settings against `canonical_hf.SETTINGS`. Local source capture is
  still incomplete: Transformers/tokenizers absent and Torch 2.7.0 is not the pin.
- The account holder supplies timestamped free quota, GPU availability and actual
  charging multiplier. Both leads approve a feasible resource plan covering pilot,
  canonical qualification and remaining baselines. Historical projected pilot
  runtime 449–506 worker seconds is NOT a quota receipt; the cap is 3,500 worker
  seconds. The 4h03m20s/12h10m reservations use an unverified multiplier2 and cannot
  be asserted as current available capacity.

No development relabeling, new scorer, new prompt candidate, Study02 or student-vLLM
run is required. Native tokenizer/golden tests remain required; preserve MATH-500
symbolic dispatch and the separate D19 system-prompt procedure.

## Snapshot and source bindings

The pinned public revision is `a10cc1512eabd3dde888204e902eca88bddb4951`.
Only the eight actual native model/tokenizer files were requested, excluding ONNX
and training artifacts. No model construction/inference occurs during acquisition.
Snapshot completion and hashes must be confirmed in the companion receipt; a
started download is not completion or runtime compatibility evidence.

After actual adoption and verified inputs, use a clean checkout of the adopted
main. Prepare private bindings with:

- `source_commit` = that exact clean checkout; every required source/config hash,
  including V2/V3, scoring registry and HF analysis dependencies;
- `scorer_version` = `explicit-numeric-v3` for this pilot's DESCRIPTIVE secondary;
  analysis records `legacy-v1` as primary; this does not select production V3;
- every model/tokenizer file hash, actual installed generation-source hash and
  driver, exact CPU scoring versions, reviewed prompt/protocol/criteria hashes;
- approved complete inventory digest and locked validation digest; the deterministic
  sample digest is produced/checked by request preparation.

There is no valid exact request yet; do not fabricate missing bindings or choose
48 questions before exposure attestations. Once all inputs are real:

```sh
"$CPU_PYTHON" scripts/coord/check_ready.py T2.10
PYTHONPATH=src "$HF_PYTHON" -m tinymath.eval.runtime_source_audit \
  --stack hf --out "$PRIVATE/installed-hf-source.json"
"$HF_PYTHON" -m pip freeze > "$PRIVATE/installed-lock.txt"
nvidia-smi --query-gpu=name,driver_version --format=csv
PYTHONPATH=src "$HF_PYTHON" -m tinymath.eval.hf_prepare --kind pilot \
  --inventory "$APPROVED_EXCLUSIONS" --bindings "$PILOT_BINDINGS" \
  --tokenizer-snapshot "$TOKENIZER_SNAPSHOT" --out "$PRIVATE/pilot-request.json"
```

Expected support: exactly 48 paired questions, 96 generations; counterbalanced
batch4 schedule; original control and the single revision3 candidate, system A.
Both scorers reuse the same saved outputs. No gold enters generation.

## FREEZE and separate LAUNCH

Present actual request/sample/source/runtime/snapshot/inventory hashes plus the
resource plan, primary/secondary roles and accepted criteria to both leads. Each
must genuinely approve FREEZE against these exact hashes. Then obtain separate
named LAUNCH approval binding that request and freeze. The earlier D20 approvals
and the present technical direction are neither FREEZE nor LAUNCH.

Use the existing freeze/authorization templates, populated with actual evidence.
The worker requires numeric confirmed quota/multiplier/whole-chain reservation,
actual accounting confirmation, a bound plan hash and both human approval
references. Keep the distinct LAUNCH statements as evidence; do not fill approval
fields simply to pass validation. After genuine approval, the existing run command
in `docs/t26_joint_approval_actions_20261127.md` executes only the 96-generation
pilot, followed by `hf_recovery` analysis. The next experimental result is this
pilot. D21 and consumer alignment follow it, before a fresh canonical replay.

Update: all eight native files are now downloaded and revision/content-hash verified,
including the 723,674,912-byte weight file. See
`results/runs/t26-pinned-snapshot-20261128.json`. Runtime compatibility remains
unqualified. Adoption-helper safety checks now use explicit failures rather than
`assert`; a tampered patch is rejected even under optimized Python.
