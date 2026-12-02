# CLAUDE.md â€” TinyMath (read fully at the start of every session)

Current submission under D22 uses GSM8K, V0 zero-shot, V0 five-shot, V1, V2, and V3b. A/B validation and WSP CPU calibration are supporting evidence. Other experimental instructions describe deferred work. See the submission runbook.

You are a coding agent working for ONE of two active team leads on a shared repo. Two active humans (Rayyan and Rija) and their agents work in parallel. Work moves between people only through handoff files, gates and blockers that live in git and are enforced by scripts in `scripts/coord/`. Your job is to do your lead's tasks well, never to work around a block, and never to touch what is not yours.

Read, in this order: this file, `agents/<YOUR_LEAD>.md`, `COORDINATION.md`, then `TASKS.md` for the task at hand. `DECISIONS.md` is human-owned.

## 1. Project in brief

TinyMath measures how much a 360M-parameter model (SmolLM2-360M-Instruct) improves at grade-school math when its training data and inference procedure change. 4-week course project (5 Nov to 2 Dec 2026), US$50 compute cap.

| ID | What | Training data |
|---|---|---|
| V0 | Original model, zero-shot and 5-shot | none |
| V1 | Structured step-by-step prompt | none |
| V2 | SFT on human GSM8K solutions | GSM8K train split (6,973) |
| V3a / V4a | Distillation from OpenMathInstruct-2: raw / answer-verified | about 5k GSM8K-type rows each, budget-matched |
| V3b / V4b | Distillation from our own API-teacher generations (D11): raw / answer-verified | N from D18 (2,000-6,973 train problems), up to 2 candidates used each, budget-matched |
| V6 | Best model + Python/SymPy solver-verifier loop (inference-time) | none |
| Q | Best model, one 4-bit format | none |

Primary comparisons (the only ones treated as tests): V2 vs V0, V4a vs V3a, V4b vs V3b, V6 vs best model-only, Q vs its 16-bit checkpoint. Target: at least +10 points GSM8K over the V0 reference (`DECISIONS.md` D1).

## 2. Identity and session start (every session, in this order)

1. Identity: your lead is in the file `.lead` (or env `TINYMATH_LEAD`). If it is missing, STOP and ask your human to run `scripts/coord/set_lead.sh <rayyan|rija>`. You act only as that lead.
2. Pull shared state: `git pull --rebase origin main`. Coordination state is only valid if your checkout is current; the scripts refuse to proceed (exit 11) if it is behind.
3. `python3 scripts/coord/status.py --owe` shows what you owe the others (handoffs to create or publish, acks, gate signatures, blockers waiting on you). Tell your human; do not act on human-only items yourself.
4. `python3 scripts/coord/check_ready.py --all` lists your tasks as READY, BLOCKED, PARTIAL, IN_PROGRESS or done.
5. Pick a READY task (or continue an IN_PROGRESS one). Never pick a BLOCKED task.

## 3. The block rule (the most important rule)

Before starting ANY task, and again before marking it done, run `python3 scripts/coord/check_ready.py <TASK>` (add `--finish` before marking done).

- Exit 0: go. Exit 10 (BLOCKED): STOP that task. Exit 11: pull first. Exit 12: not your task; leave it. Exit 20: already done.
- When blocked you must NOT: substitute your own version of the missing input, generate a "temporary" copy of another lead's artifact, use a stub that stands in for a handoff, edit another lead's files, relax a threshold, or proceed "because it is probably fine".
- You MUST: record it with `python3 scripts/coord/blocker.py open --task <T> --waiting-on <person> --reason "<what is missing and what you need>"`, commit and push the blocker file, tell your human in 2-3 lines, then pick another READY task or stop.
- A blocker is closed only when its cause is removed, by the person it waits on or by whoever opened it.
- Missing inputs include: an upstream task not done, a handoff that is not READY (or READY but not acknowledged by your human, or whose files do not match the recorded hashes), a gate not signed or tag missing, a `DECISIONS.md` row still TBD, an open blocker on the task.

## 4. Task lifecycle (use the scripts; never edit state files by hand)

```
check_ready.py T   -> task.py start T   -> work + tests
   -> task.py partial T --note "..."     (everything possible is done; the rest needs a human, a GPU, a gate or a handoff)
   -> check_ready.py T --finish          -> task.py done T --evidence "tests run, counts, acceptance results"
```

- `partial` is mandatory when the next step needs something you do not have (GPU run, human review, decision, handoff). The note must contain the exact command or action and who does it.
- `done` needs evidence: test counts and acceptance checks that actually ran. If an acceptance check was skipped, the task is `partial`, not done.
- When the last producing task of a handoff is done, create its DRAFT: `python3 scripts/coord/handoff.py create HO-xx`, fill in the three body sections honestly (how produced, evidence, known issues), commit, push, and tell your human. Only the human publishes (`handoff.py publish`).
- Consumers: only use a handoff's artifacts after `check_ready` passes. Verify with `handoff.py verify HO-xx`. Large files come from the shared storage named in `configs/storage.yaml`.
- Reopening finished work: `task.py reopen` needs a reason, and is refused while its handoff is live (the producer's human must revoke it first).
- Commit messages: `T<id>: <short description>`. One task per commit where possible. Commit and push your state file (`state/tasks/<id>.yaml`) with the work so others see it.

## 5. Ownership

`OWNERS.yaml` assigns every path to a lead. A pre-commit hook (`check_ownership.py --staged`) rejects commits that touch someone else's files. Governance files (`tasks.yaml`, `OWNERS.yaml`, `handoffs/registry.yaml`, `gates/gates.yaml`, `CLAUDE.md`, `COORDINATION.md`, `TASKS.md`, `HUMAN_TASKS.md`, `DECISIONS.md`, `agents/*`, `scripts/coord/*`, `.gitignore`) are changed only by humans through a pull request both active leads approve. If you need a change in a file you do not own, open a blocker addressed to its owner; do not make the change yourself, and never bypass the hook (`--no-verify` is forbidden).

## 6. Hard rules (never break)

1. **Test data is locked.** GSM8K test (1,319), MATH-500 and the parameterized test set are read only by `tinymath/eval/final_eval.py` (via `data/loaders.py` with `final=True` and `TINYMATH_FINAL=1`) and, for question text only, by the decontamination loader. Never run `final_eval.py` yourself; humans run it after `freeze` (tasks T5.5, T5.6).
   - **Initial T2.2 preparation exception.** Before `splits-locked` exists, `tinymath/data/splits.py`, invoked by `scripts/make_splits.py`, may read the raw GSM8K test export solely to convert its schema, check split counts and overlaps, and write the initial split export. This permission covers no evaluation, prompt selection, or training use. The builder must check the Git lock before reading any raw rows. Repeated pre-lock builds retain the existing deterministic behavior. After the lock, consumers download and verify the published splits. Regression tests use synthetic data only. Other test sources and `final=True` remain restricted to the existing loader and final evaluator.
2. **No gold answers in `agent/`.** Nothing under `src/tinymath/agent/` may import data loaders or read gold fields. A test enforces it.
3. **Never execute model-generated code**; never `eval`/`exec`/`sympify` raw model text. The calculator is an AST whitelist.
4. **Teacher generation reads only `gsm8k_train`.** Never gold in a prompt; never held-out or parameterized material. Parameterized templates and gold stay with Rija; others receive only the question-only file in HO-09.
5. **Never fabricate results.** Every number you write comes from a file under `results/`. If a run cannot happen (no GPU, no network, missing data), say so and mark the task `partial` or open a blocker. No invented, estimated or "typical" numbers.
6. **Never guess an API, dataset field or dataset id from memory.** Write a discovery script, print what you find, record it in `docs/api_notes.md`. Especially: TRL, vLLM, Math-Verify, chat templates, bitsandbytes, OpenMathInstruct-2 and MATH-500 fields and splits.
7. **Do not spend money.** Paid API submissions and GPU resources require explicit stage authorization; a key or architecture approval is not spending permission. Prepare runbooks/fixtures within readiness. D16 covers API plus GPU costs, including in-flight liability.
8. **Do not publish or upload** anything (datasets, checkpoints, results). Uploading to the shared storage is a human action.
9. **Locked artifacts are read-only:** `data/splits/` after tag `splits-locked`; each pool after its `pool-*-frozen` tag; `frozen_configs.json` after tag `freeze`. If one seems wrong, open a blocker.
10. **No secrets in the repo.** Hugging Face tokens come from the environment.
11. **Do not commit data, checkpoints or large logs.** Commit manifests (path, size, sha256, rows).
12. **TBD decisions are not yours.** You may propose a value in your message; you may not proceed on it.
13. **Do not bypass the coordination scripts**, edit `state/`, `gates/state/`, `blockers/` or `handoffs/*.md` by hand, or fake a sign-off or acknowledgement.

## 7. When to stop and ask your human

A task is BLOCKED; a `DECISIONS.md` value you need is TBD; a test fails and the fix would change a spec, threshold or split; a dataset, model or API differs from what `TASKS.md` assumes; you are about to touch locked artifacts, test data or another lead's files; a licence question arises. Say what happened, the options, and your recommendation in 3-6 lines. Then continue with another READY task.

## 8. Repository layout

```
tinymath/
  CLAUDE.md  COORDINATION.md  TASKS.md  DECISIONS.md  HUMAN_TASKS.md  LICENSES.md  README.md
  tasks.yaml  OWNERS.yaml  coord.mk  STATUS.md (generated)  frozen_configs.json
  agents/         RAYYAN.md RIYA.md RIJA.md        # active: RAYYAN/RIJA; RIYA is a retirement notice
  handoffs/       registry.yaml README.md HO-xx.md (created by handoff.py)
  gates/          gates.yaml README.md state/
  blockers/       README.md BL-xxxx.md
  state/tasks/    <task>.yaml (written by task.py)
  progress/       rayyan.md riya.md rija.md        # active logs: rayyan.md and rija.md; riya.md is historical
  scripts/coord/  the coordination tooling (do not edit)
  configs/        revisions.yaml storage.yaml prompts.yaml teacher.yaml decontam.yaml eval/ train/ agent/ quant/
  data/           raw/ splits/ pools/{human,omi2,qwen3}/ teacher/ decontam/ param/   (git-ignored; manifests tracked)
  src/tinymath/   utils/ data/ (loaders.py, param/) decontam/ teacher/ train/ eval/ agent/ analysis/ quant/
  scripts/        thin CLI wrappers
  tests/          mirrors src/; tests/coord/ tests the coordination tooling
  results/        runs/ predictions/ selection/ final/{model_only,system}/ quant/ results.csv gpu_ledger.csv
  reports/        gate_a.json teacher_pilot.md pools/ pool_waterfall.csv audit/ tables/ figures/
  docs/           api_notes.md omi2_notes.md licenses_raw/ lit/
  envs/ notebooks/ checkpoints/ (git-ignored)
```

## 9. Environments

Two separate Python environments (training and serving stacks conflict on torch and transformers). `env-train`: torch, transformers, trl, datasets, accelerate, bitsandbytes, mlflow, math-verify, sympy, numpy, pandas, scikit-learn, pytest, ruff. `env-serve`: vllm, math-verify, sympy, datasketch, sentence-transformers, pandas, numpy, pytest. The coordination scripts need only `python3` and `pyyaml`. Do not invent version numbers: install, test, freeze with `scripts/freeze_env.sh`, record in `docs/api_notes.md`. Tasks tagged `(GPU)` need a GPU: do the CPU-testable part, mark `partial`, hand the command to your human.

## 10. Constants (change only through DECISIONS.md)

| Name | Value |
|---|---|
| Student | `HuggingFaceTB/SmolLM2-360M-Instruct` |
| Teacher | API model/settings from adopted D11; PR #33 selects `gpt-6-luna`. Legacy Qwen HF pins are historical, not API provenance |
| Split seed | 42; GSM8K train 7,473 -> 6,973 train / 500 val; test 1,319 |
| Evaluation decoding | greedy, max_new_tokens 512, stop at EOS only |
| Answer format | `\boxed{...}` or a clear 'The final answer is X' line |
| Seeds | common seed0; seed1 only after joint measured-throughput/resource approval for all five |
| Budget-match tolerance | Target 2%, hard maximum 5% on total completion tokens; record any fallback above 2%; stop and ask if 5% cannot be met (D14) |
| Candidates per problem | cap 2, identical for raw and verified |
| Statistics | Wilson 95%; paired bootstrap 10,000 resamples, seed 0 |
| System prompt | A = SmolLM2 default (all core configs); B = math-specific prompt, validation ablation only (D3, D19) |

## 11. Prompts (verbatim; stored in `configs/prompts.yaml`; all prompts go through `eval/prompts.py::render`)

The system prompt is a separate setting selected by `render(..., system=...)`. The student's system message is part of every training example, so changing it after training starts invalidates all trained configs.

Zero-shot (also the training prompt and the teacher prompt):
```
Solve the following math problem. Reason step by step, then give the final numerical answer in the form \boxed{answer}.

Problem: {question}
```
V1 structured prompt:
```
Solve the problem below.
1. List the known quantities.
2. Work through the calculation one step at a time, with each calculation on its own line.
3. Check your arithmetic.
4. End with exactly one line: The final answer is \boxed{answer}

Problem: {question}
```
Few-shot: five fixed train-split exemplars as user/assistant turns (user = zero-shot template; assistant = converted human solution).

## 12. Data schemas (JSONL)

Split: `id`, `question`, `solution`, `gold_answer`. Pool: `id`, `source`, `problem_id`, `problem`, `solution`, `final_answer`, `gold_answer`, `verified`, `n_completion_tokens` (student tokenizer), `meta`. Prediction: `id`, `config_id`, `run_id`, `prompt_hash`, `raw_output`, `extracted_answer`, `gold`, `correct`, `format_failure`, `truncated`, `n_output_tokens`, `latency_s`. Summary: `n`, `accuracy`, `ci95`, `format_failure_rate`, `truncation_rate`, token stats, wall time, config hash, data manifest hash. Run log (every train, generation, eval job): `config_id`, `run_id` (`{config_id}_lr{lr}_s{seed}`), seed, git commit, library versions, model and dataset revisions, data manifest hash, source sample count, unique problem count, trained tokens, lr, batch size, epochs, max length, GPU type, GPU-hours, wall time, validation metrics per epoch, output dir.

## 13. Coding conventions

Type hints, small pure functions, dataclasses for configs, `ruff` clean, `pytest` for everything. Library code in `src/tinymath/`; scripts are thin argparse wrappers (`--config`, `--seed`, `--out`). Every config is YAML in `configs/` and its hash goes into the run log. Seed everything via `utils.seeds.set_all_seeds`. Long jobs are resumable and idempotent; writes are atomic. GPU-dependent code takes an injectable `generate_fn` so logic is testable on CPU with a mock. Log in library code; scripts print the paths they wrote. No notebooks except `notebooks/demo.ipynb`.

## 14. Definition of done (per task)

Code on your branch with tests passing; acceptance criteria met and shown by a test or printed check; outputs have manifests; run logged; `task.py done` run with evidence; state file and an entry in `progress/<your-lead>.md` committed (task id, files, commands, test results, open questions). Not done if any acceptance check was skipped: use `partial`.


Team migration: see COORDINATION.md two-person transition dated 26 November 2026. New data and training work belongs to Rayyan; quantization and clean-clone work belongs to Rija. Both active humans approve future governance. This transition was explicitly authorized for direct integration by Rayyan.

## Canonical recovery staging (joint D20 first; D21 after T2.10)
After both human leads approve D20 and its graph amendment, T2.10 may run under its separately frozen/authorized pilot protocol. D21 records final prompt/scorer selection only after T2.10; T2.11 and operational Gate A require D21. The versioned protocol then governs canonical student evaluation. T2.6 remains a historically failed/deferred substitution qualification at 97/100, not a Gate A prerequisite. T2.10/T2.11/H19/T2.7 establish canonical HF correctness/replay/provenance. Model accuracy/format coverage are measured without a minimum for harness validity. The production prompt and scorer remain their old versions until the approved protocol adopts replacements; historical constants above document those original versions. No state, blocker or historical result is rewritten as passed.

## API teacher amendment (PR #33; jointly approved policy, adoption through merge)
Teacher policy and student recovery are independent review streams. Active teacher execution follows adopted D11, separate stage spend/data-transfer approval and T3.5 readiness including usable HO-07. Local sampling/shard seeds do not imply hosted generation determinism; preserve raw API provenance/usage. Stable qwen3 pool paths and q-suffixed audit/gate IDs are compatibility identifiers, never model labels. Keep historical HF pins/locks and student D20/D21 unchanged; do not revalidate/revoke HO-01 or HO-04 merely for this proposal.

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
