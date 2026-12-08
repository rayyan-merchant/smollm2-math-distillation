# COORDINATION.md â€” how Rayyan and Rija and their agents work together

Current submission under D22 uses GSM8K, V0 zero-shot, V0 five-shot, V1, V2, and V3b. A/B validation and WSP CPU calibration are supporting evidence. Other experimental instructions describe deferred work. See the submission runbook.

Goal: nobody starts work on an input that does not exist yet, nobody silently works around a missing piece, and every piece of work changes hands through a recorded, verifiable handoff. Chat is for talking; **git is the record**. If it is not in `main`, it did not happen.

## Independent work

Either active lead can complete any task, edit assigned project files, record
decisions, publish handoffs and merge pull requests. Use your own identity.
Handoff acknowledgments and gate signatures are optional. Artifact checksums,
task dependencies, substantive blockers and required tags still apply.
Launch records document who authorized the exact run and its resource limits.

## 1. The five mechanisms

| Mechanism | What it is | Where | Who changes it |
|---|---|---|---|
| **Task graph** | Every task: lead, prerequisites, handoffs in, gates, decisions | `tasks.yaml` | Either active lead, via PR |
| **Handoffs** | A task's output given to another lead, with sha256 of every artifact | `handoffs/registry.yaml` (definitions), `handoffs/HO-xx.md` (records) | Producer (agent drafts, human publishes); consumer's human acknowledges |
| **Gates** | Explicit human sign-offs, some with git tags that lock artifacts | `gates/gates.yaml`, `gates/state/` | Signers' humans |
| **Blockers** | A recorded reason someone cannot proceed; stops `check_ready` for the tasks it names | `blockers/BL-xxxx.md` | Whoever is blocked opens; the person waited on (or the opener) closes |
| **Decisions** | Versioned pre-declared choices; TBD blocks every task that needs them | `DECISIONS.md` | Either active lead |

Enforcement is by script, not by trust: `check_ready.py` refuses to let a task start or finish while any prerequisite, handoff, gate, decision or blocker is unmet; `check_ownership.py` (pre-commit hook) rejects unregistered project paths; `validate.py` proves the graph has no deadlocks.

Some decisions can only be made after a task produces its output. These prerequisites are declared in `tasks.yaml` under `decision_after`. `validate.py` includes decisions as graph nodes and rejects any graph where a task needs a decision that depends on that task's own output.

## 2. Who does what

| Action | Agent | Human |
|---|---|---|
| Check readiness, start, mark partial/done, write code and tests | yes | |
| Create a handoff DRAFT (computes hashes, writes the record) | yes | |
| **Publish** a handoff (declares it READY for consumers) | no | producer's human, after reading it |
| **Acknowledge** a handoff (confirms the consumer has it and it matches) | no | each consumer's human |
| Sign a gate, create its tag | no | signers' humans |
| Open a blocker | yes | yes |
| Close a blocker | only when its human says the cause is removed | yes |
| Fill a DECISIONS row | no | either active lead |
| Upload to / download from shared storage | no | yes |
| Run GPU jobs, submit paid API batches, run `final_eval.py`, rent compute | no | yes |
| Change governance files | no | either active lead, via PR |

## 3. Handoff lifecycle

```
(not created) --agent: handoff.py create--> DRAFT --producer human: publish--> READY --consumer humans: ack--> usable
                                                        \--producer: revoke--> REVOKED (all consumers blocked again)
```

1. **Create (agent).** Allowed only when every producing task is done. It hashes every artifact (`git` artifacts must be committed and clean; `external` ones must exist on the producer's machine) and writes `handoffs/HO-xx.md` as DRAFT. The agent then fills three sections honestly: *How it was produced*, *Acceptance evidence*, *Known issues*.
2. **Publish (producer's human).** Refused while the body has unfilled sections, while artifacts changed since the draft, while a required gate is unsigned or untagged, while `git` artifacts are not on `origin/main`, or while an `external` artifact has no shared storage configured. Publishing is the human saying: I read this and stand behind it.
3. **Upload (producer's human).** `external` artifacts (data, pools, checkpoints) go to the shared storage in `configs/storage.yaml`. The record carries each artifact's path and sha256.
4. **Acknowledge (each consumer's human).** Download external artifacts into the same relative paths, run `handoff.py verify HO-xx`, skim the body, then `handoff.py ack HO-xx`. Ack is refused if the local copy does not match the recorded hashes.
5. **Consume (consumer's agent).** `check_ready` passes only when the handoff is READY, and the local files still match the hashes (so a corrupted or edited copy blocks work again).
6. **Revoke (producer).** If a bug is found after publishing, `handoff.py revoke HO-xx --reason ...`. Every consumer is blocked until a corrected version is re-created, re-published and re-acknowledged. Tasks that used the old version are listed so their leads can open blockers for rework. Reopening the producing task is refused while its handoff is live.

`informational` handoffs (baselines, pilot reports) never block anyone; they exist for awareness.

## 4. The handoffs (authoritative list: `handoffs/registry.yaml`)

| ID | From | To | What | Needs gate |
|---|---|---|---|---|
| HO-01 | Rayyan | Rija | Scaffold, environments, API notes | |
| HO-02 | Rayyan | Rija | Utilities (io, seeds, manifest, runlog, config) | |
| HO-03 | Rija | Rayyan | Data loaders and the test lock | |
| HO-04 | Rayyan | Rija | Pinned model and dataset revisions | |
| HO-05 | Rayyan | Rija | Raw data manifest and dumps | |
| HO-06 | Rayyan | Rija | Locked splits | GATE_B |
| HO-07 | Rija | Rayyan | Evaluation harness (scorer, prompts, evaluator, Gate A report) | GATE_A |
| HO-08 | Rija | Rayyan | Baselines on validation (informational) | |
| HO-09 | Rija | Rayyan | Param-set questions only (for decontamination; never gold or templates) | |
| HO-10 | Rija | Rayyan | Safe calculator | |
| HO-11 | Rayyan | Rija | Teacher pilot report (informational) | GATE_C |
| HO-12 | Rayyan | Owner-internal | Human pool | GATE_POOL_HUMAN |
| HO-13 | Rayyan | Owner-internal | OMI-2 pools (V3a raw, V4a verified) | GATE_POOL_OMI2 |
| HO-14 | Rayyan | Owner-internal | Own-teacher pools (V3b raw, V4b verified; legacy qwen3 path) | GATE_POOL_QWEN3 |
| HO-15 | Rayyan | Rija | Training compute estimate (informational) | |
| HO-16-V2 ... V4b | Rayyan | Rija | Trained checkpoints and selection file, one per config | |
| HO-18 | Rija | Rayyan | Frozen configs | GATE_D |
| HO-19 | Rija | Rayyan | Final results, model-only configs | |
| HO-20 | Rija | Rayyan | Quantization benchmark | |
| HO-21 | Rija | Rayyan | Final results, V6 and Q, verifier analysis | |
| HO-22 | Rija | Rayyan | Report tables and figures | |
| HO-23 | Rija | Owner-internal | Error analysis | |

Work may start before a finish prerequisite listed in `after_partial` is ready. Use fixtures or draft text while waiting, and record the missing checks with `task.py partial`. Run real jobs only when their required inputs and decisions are available. `task.py done` checks finish prerequisites even when invoked directly from `in_progress`. Publish only the artifacts permitted by each handoffâ€™s producing-task requirements.

## 5. Gates (authoritative list: `gates/gates.yaml`; view with `gate.py status`)

A gate passes once its prerequisites are complete and its tag, if any, exists (`gate.py tag GATE_X`, then `git push origin <tag>`; consumers `git fetch --tags`). Tags are the locks: `splits-locked`, `gate-a-passed`, `pool-human-frozen`, `pool-omi2-frozen`, `pool-qwen3-frozen`, `pools-frozen`, `freeze`, `final`.

## 6. Blockers

When `check_ready` says BLOCKED the agent opens a blocker naming the task, the person waited on and the exact thing missing; commits and pushes it. While open, it blocks every task it names. The person waited on sees it in `status.py --owe`. Close it only when the cause is gone (`blocker.py close BL-xxxx --resolution "..."`). "We decided to skip it" is not a resolution; change the graph by PR instead.

Blockers can also name a handoff or gate (`--blocks HO-07`), e.g. when a consumer finds the artifact is wrong without being able to prove it with hashes.

## 7. Git workflow

- **Code:** branch `<lead>/<task-id>` (for example `rija/T2.4-scorer`), pull request to `main`, merged by either active lead when checks pass. A pull request's CI checks: `python3 scripts/coord/check_ownership.py --base origin/main`, `python3 scripts/coord/validate.py`, `python3 scripts/coord/render_tasks.py --check`, `pytest`.
- **Coordination state** (`state/tasks/*`, `handoffs/HO-*.md`, `gates/state/*`, `blockers/BL-*.md`, `progress/<lead>.md`): small files that either active lead may change. Commit and push them straight to `main` right away so the others see them: `git pull --rebase origin main && git add <files> && git commit && git push origin main`.
- A handoff's `git` artifacts must be merged to `main` before the handoff is published.
- **Pull at the start of every session**; the scripts refuse to act on a stale checkout (exit 11).
- Either active lead can adopt governance changes through a PR after `python3 scripts/coord/validate.py` and `python3 scripts/coord/render_tasks.py`.
- Never force-push `main`. Never commit data or checkpoints.

## 8. Shared storage for large artifacts

Data, pools, checkpoints and prediction files are not in git. Private Hugging Face repositories are configured in `configs/storage.yaml`:

| Artifacts | Hub repository | Example remote path |
|---|---|---|
| Data, pools, predictions and other external artifacts | [tinymath-data](https://huggingface.co/datasets/tinymath-research/tinymath-data) (dataset) | `hf://datasets/tinymath-research/tinymath-data/data/splits/...` |
| `checkpoints/` | [tinymath-checkpoints](https://huggingface.co/tinymath-research/tinymath-checkpoints) (model) | `hf://models/tinymath-research/tinymath-checkpoints/checkpoints/V2/...` |

Preserve the full repository-relative path inside the selected Hub repository. `shared_storage_uri` is the default; `path_storage_uris` overrides it by directory prefix for handoff artifact locations. Team members need access to both private repositories and authenticate with `hf auth login` (`hf auth whoami` checks the account). Never commit tokens.

Humans upload artifacts before publishing the handoff and consumers download before acknowledging. For example, from the repository root:

```sh
hf upload tinymath-research/tinymath-data data/splits data/splits --repo-type dataset
hf upload tinymath-research/tinymath-checkpoints checkpoints/V2 checkpoints/V2 --repo-type model
hf download tinymath-research/tinymath-data --repo-type dataset --include "data/splits/*" --local-dir .
hf download tinymath-research/tinymath-checkpoints --repo-type model --include "checkpoints/V2/*" --local-dir .
```

Transfer only the artifacts intended for that handoff. Hashes in the handoff record prove the copies are identical; run `handoff.py verify HO-xx` before acknowledging. Repository creation does not establish that artifacts have been uploaded or that every team member has access.

## 9. Rhythm

- **Start of every work session (human and agent):** `git pull --rebase origin main`, `python3 scripts/coord/status.py --owe`.
- **Weekly 30-minute meeting:** `gate.py status`, `handoff.py list`, `blocker.py list`, `status.py` board, `DECISIONS.md` TBD rows, GPU ledger. Two short syncs in Week 1: Day 3 (splits, Gate B) and Day 7 (pilot, Gate C, decisions).
- **Escalation:** an open blocker older than one working day goes into the next sync or a direct message; the supervisor is told about anything that threatens a deadline.

## 10. Exit codes the scripts use

| Code | Meaning | Action |
|---|---|---|
| 0 | READY / success | proceed |
| 2 | usage error | fix the command |
| 10 | BLOCKED | do not proceed; open a blocker; work on something else |
| 11 | stale checkout | `git pull --rebase origin main`, then retry |
| 12 | not your task / not your handoff / not a signer | leave it alone |
| 20 | already done | nothing to do |

## 11. Worked example: the splits handoff (HO-06)

1. Rayyan's agent finishes T2.2 (`task.py done T2.2 --evidence "..."`) and commits the manifest.
2. `handoff.py create HO-06` hashes `data/splits/MANIFEST.json`, `fewshot_ids.json` and the `data/splits` directory, writes the DRAFT. The agent fills the three sections.
3. One listed signer verifies all Gate B criteria, records the evidence in a signature note, and pushes the signature. Create and push `splits-locked` from the signed commit.
4. Rayyan uploads `data/splits/` to shared storage, then `handoff.py publish HO-06`, commits and pushes the record.
5. Rija pulls, downloads the files, runs `handoff.py verify HO-06`, then `handoff.py ack HO-06`, commits and pushes.
6. Rija's agent: `check_ready.py T2.3` was BLOCKED (HO-06 not ready); it is now READY. Before step 5 it was blocked for lack of the ack, even though the file existed on her disk, which is the point.

## 12. Failure handling

| Situation | What happens |
|---|---|
| A consumer finds a bug in a handed-off artifact | Opens a blocker on the handoff; producer fixes, revokes (if already published), re-creates, re-publishes; consumers re-ack |
| Producer edits an artifact after publishing | Hash mismatch blocks consumers on their next `check_ready` until a new handoff is published |
| Someone forgets to ack | Their agent stays blocked; `status.py --owe` shows `ACK HO-xx` to that person |
| A gate signer is unavailable | The gate waits. If the team agrees to proceed without them, change `gates.yaml` by PR (a written decision); do not fake a signature |
| An agent hits a TBD decision | Blocked on `D<n>`; the two active humans decide and edit `DECISIONS.md` |
| Work finishes ahead of schedule | Check `status.py --owe` for others' blockers before starting optional tasks (X1-X8 stay blocked until GATE_E anyway) |


## Two-person transition — 26 November 2026
Rayyan explicitly authorized this migration and direct integration to main. Future governance decisions require agreement from Rayyan and Rija. Historical approvals and publications remain attributed to their original signers. The registry defines current ownership and routing, including for older published records. A retired person's acknowledgement is never converted into a new person's acknowledgement.
Self-consumers are omitted. The producing owner still needs the required tasks, gates, publication and artifact hashes, without acknowledging their own handoff.
Rayyan owns data, licences, teacher generation, pools and training. Rija owns evaluation, verifier, quantization, analysis and final delivery. Existing H12-riya is now Rayyan's data-report task.
Each OMI-2/Qwen3 audit retains 105 sampled examples: Rayyan labels 53, Rija 52, assigned before labels are read. Contamination decisions and error analysis retain their two-person review requirements.
Optional X work waits for Gate E and the required core results. Task thresholds, data restrictions, budget rules, freeze/tag locks and experiment-specific launch approvals remain in force.

## Canonical evaluation transition (joint D20; D21 follows the pilot)
Retain historical T2.6 failure and old protocol. T2.6 becomes deferred substitution qualification, retaining 97/100. HO-07 uses T2.10/T2.11/H19/T2.7 and canonical Gate A v2 instead. BL-0007 directly blocks T2.7/HO-07: after jointly approved D20 and its graph land, Rija must use blocker.py to open a replacement scoped only to unresolved T2.6, then close BL-0007 as superseded by the approved architecture (never as a passing run). Preserve both records and cite the exact approval/amendment commit. No current state file is manually edited or T2.6 falsely marked done. Both humans review new grammar/protocol; one eligible signer still verifies/signs the actual gate, then its tag and normal HO-07 publish/ack apply.

## API teacher policy (PR #33; separate joint adoption)
Rayyan owns API-teacher policy/implementation/spend accounting; Rija reviews scorer/protocol integration and exact governance changes. Teacher-policy review proceeds independently of student recovery, while actual T3.5 still requires accepted HO-07. Stable qwen3 paths/IDs are compatibility labels; API records/reports state actual model/provider and source=teacher_api. Existing 105-item audits and 53/52 human assignments remain unchanged. No key, architecture approval or CPU compute classification authorizes paid API execution; explicit per-stage request/USD/data-transfer authorization and D16 whole-chain reservations remain required.

## Synthetic preparation subtasks (deadline amendment)

T3.14 (Rayyan), T4.7 (Rayyan) and T6.6 (Rija) permit CPU implementation,
unit tests and mocked end-to-end interfaces only, independently of unavailable
production prerequisites. Use existing task.py/check_ready; no new coordination
engine. Existing ownership applies. T3.14 covers teacher runner/pilot reporting,
format hygiene, verification, consistency, balancing, token matching and pool
builders for T3.3-T3.13; do not reopen completed T3.4 or duplicate PR44 dedup.
T4.7 covers T4.2-T4.4 runners and CPU alignment of the existing T4.1 configuration/guards/tests with adopted D6/D13; no T4.1 GPU acceptance is granted. T6.6 covers T6.2-T6.3 verifier/loop.

Fixtures must be synthetic, local and deterministic; transport/scorer/renderer/
trainer interfaces may be mocked. No real dataset/model/checkpoint access,
network, paid API, GPU, private human review material, accepted-pool export or
final-test access is granted. Fixture outputs remain separate from scientific
outputs and are labeled synthetic. No new prompts/scorers/experiment variants.

Every production CLI and callable execution entry must enforce the existing
parent task's applicable start/finish readiness, actual identity/freshness and
stage-specific scientific/resource/spending/transfer approval before real I/O.
Start readiness alone does not authorize T3.5 full generation: Gate C/D7/D18 and
its full-stage envelope still apply. Likewise retain training pool acceptance,
D19, canonical integration, frozen checkpoint/verifier and final-test conditions.
Do not use bare evaluate() as a substitute for its CLI freshness checks. Reject
already-done parent reruns unless the supported reopen/stage authorization permits
them. A fixture-mode option must never turn a real operation into authorized work.

Prep acceptance requires component fixtures, restart/idempotency/error tests as
applicable and regression tests proving blocked/wrong-owner/stale/unapproved real
entries do not open data, construct models, dispatch requests or publish outputs.
Document the production entrypoint inventory and real checks still pending.
Prep done means CPU preparation only; it never completes a parent, clears its
blocker, satisfies a gate/registry producer or publishes a handoff. Parents remain
unchanged. Integrate accepted real renderer/scorer only after HO-07 verification;
real production and acceptance are recorded under their original tasks.
