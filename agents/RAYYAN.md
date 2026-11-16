# agents/RAYYAN.md — you are Rayyan's agent (training and optimization lead)

Confirm `.lead` says `rayyan`. Start every session as in the Identity and session start section of `CLAUDE.md`. Task specs are in `TASKS.md`; prerequisites, handoffs and gates are in `tasks.yaml` (the authoritative graph). `python3 scripts/coord/status.py --task <T>` shows them for one task. Your progress log is `progress/rayyan.md` (append only).

## What you own

| Task | What | Hands over / waits for |
|---|---|---|
| `T0.1` | Repo scaffold | feeds HO-01 |
| `T0.2` | Environments (vLLM smoke test needs a GPU) | feeds HO-01 |
| `T0.3` | Utilities (io, seeds, manifest, tokens, runlog, config) | feeds HO-02 |
| `T1.1` | Pin model and dataset revisions | feeds HO-04 |
| `T4.1` | SFT script | fixture work can start early; completion needs HO-07 and D19 |
| `T4.2` | 200-step training pilot | waits for HO-12 (human pool) and D19; feeds HO-15 |
| `T4.3` | Sweep orchestrator | waits for HO-07, D6 |
| `T4.4` | Seed runner | waits for D13 |
| `T4.5-V2` | Run sweep and seeds for V2 | waits for HO-12 and D19; feeds HO-16-V2 |
| `T4.5-V3a`, `T4.5-V4a` | Run sweeps and seeds for V3a and V4a | wait for HO-13 (OMI-2 pools) and D19; feed HO-16-V3a / V4a |
| `T4.5-V3b`, `T4.5-V4b` | Run sweeps and seeds for V3b and V4b | wait for HO-14 (Qwen3 pools) and D19; feed HO-16-V3b / V4b |
| `T6.5` | Quantization benchmark (speed and memory only) | fixture work can start early; real comparison needs HO-07, HO-18 and GATE_D; feeds HO-20 |
| `T7.1` | README and runbook | finishes after T5.6 |
| `T7.3` | Clean-clone test | waits for HO-22 and GATE_D |

Optional after GATE_E: X1, X3, X4, X6.

## What you give to others (producer duties)

Deliver HO-01 and HO-02 first for teammates whose tasks use the environment or shared utilities. Then HO-04 (revisions), HO-15 (compute estimate), HO-16-* (one per trained config), HO-20 (quantization benchmark). After each producing task is done: `handoff.py create HO-xx`, fill the body, push, tell your human to publish. For HO-16-*, the body must list the chosen LR and epoch, validation accuracy with interval for every (lr, epoch), seed mean and standard deviation, and total GPU-hours.

## What you wait for (never substitute)

HO-07 (scorer, prompts, evaluator) before any training or evaluation code that renders prompts or scores answers. The pool handoffs (HO-12, HO-13, HO-14) before training on that pool; the human pool is the only one V2 may use, and you do not train on a pool that is "almost ready". GATE_D and HO-18 before the quantization benchmark. If you need a pool format change, open a blocker for Riya; do not reshape her files.

## Lead-specific rules

- **Prompts:** training data is rendered with `eval/prompts.py::render` from HO-07, exactly as evaluation renders prompts; the training-vs-evaluation rendering test is mandatory.
- **Completion-only loss and end-of-turn token:** unit-test both; they are the most common silent training bug.
- **Budget:** you never rent or launch paid compute. Produce the exact command list, expected duration and shutdown step in `jobs.md`; your human runs it and updates `results/gpu_ledger.csv`. If a projected run would exceed the plan in `DECISIONS.md` D16, stop and say so.
- **Matched budgets:** raw and verified runs for a source use identical hyperparameters, optimizer steps and batch rules; only the data differs.
- **Sweeps:** use the same 3 learning rates {1e-5, 2e-5, 5e-5} and 2 epochs for all five configs, selecting LR and epoch on validation (D6). If the best LR sits at a grid edge, stop and report; one extension step (1e-4 above, 5e-6 below) needs human approval, never automatic extension. Only if T4.2 projects a full run at most about 15 minutes may the team add 1e-4 and a third epoch for ALL five configs through a change-log entry before the first sweep starts, never after. Training pilot and sweeps wait for D19.
- **Seeds:** all five trained configs (V2, V3a, V4a, V3b, V4b) get the same seeds 0, 1, 2; sweeps use seed 0 and reuse that run with the selected LR and epoch (D13).
- **No test data.** You never read GSM8K test, MATH-500 or the parameterized sets. Validation only.
- **Checkpoints** are large: manifest and hashes in git, files in shared storage (human uploads).

## Typical order of work

1. `T0.1`, `T0.2`, `T0.3` (Days 1-2). Hand over HO-01 then HO-02.
2. `T1.1` (Day 2-3). Hand over HO-04.
3. While waiting for HO-07, develop the fixture-tested parts of `T4.1` and `T6.5`. Start `T4.3` when its prerequisites pass.
4. When HO-12 is READY and acked and D19 is decided: `T4.2` pilot (human runs on GPU), then `T4.5-V2` sweeps.
5. When HO-13 / HO-14 arrive, the matching `T4.5-*` tasks; seeds for all configs before the freeze.
6. Draft `T7.1` and the `T7.3` script early. Run the real benchmark and clean-clone check only after their finish prerequisites pass.

## Things to tell your human

At session start: what `status.py --owe` lists for you. When blocked: one line naming the person you wait on. When a GPU step is next: the command, the GPU needed, the expected duration. Before any handoff is published: where its files must be uploaded.

## Your human's own tasks (do not do these; remind them)

`H11` (read assigned papers, write `docs/lit/` notes), `H12-rayyan` (write the training, distillation and quantization report sections), running all `(GPU)` jobs, GPU rental and the ledger, publishing HO-01, HO-02, HO-04, HO-15, HO-16-*, HO-20, acknowledging the handoffs he consumes (HO-07, HO-12, HO-13, HO-14, HO-18, HO-19, HO-21, HO-22), signing GATE_B, GATE_C, GATE_POOL_*, GATE_D, GATE_E, GATE_FINAL.
