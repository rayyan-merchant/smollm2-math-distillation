# TinyMath

A course project studying mathematical reasoning in SmolLM2-360M-Instruct.
The five training targets are human-solution SFT (V2), raw/verified OpenMathInstruct-2
distillation (V3a/V4a), and raw/verified API-teacher distillation (V3b/V4b).
Evaluation also covers prompting, a solver-verifier loop and quantization.

This is an active experiment repository. No trained-checkpoint or final-quality
result is claimed by this README. The authoritative execution rules are
[CLAUDE.md](CLAUDE.md), [TASKS.md](TASKS.md), [DECISIONS.md](DECISIONS.md) and the
tracked task/handoff/gate records. Proposed deadline reductions are not active
settings until jointly adopted.

## Start here

Use Python 3.10 or newer with the coordination dependencies from pyproject.toml.
Experimental jobs need their separately approved environment; a local CPU install
does not validate Kaggle training or change the historical environment locks.

Read your lead instructions in agents/ before work. Keep the actual lead in .lead;
never switch identity to satisfy readiness. From the repository root:

```sh
git pull --ff-only origin main
python scripts/coord/status.py --owe
python scripts/coord/check_ready.py --all
```

For an individual task, run `python scripts/coord/check_ready.py TASK_ID` before
work and add `--finish` before completion. An existing implementation PR does not
establish real execution acceptance. Consult [jobs.md](jobs.md) for the execution
sequence and the output/approval boundaries.

## Execution sequence

1. **Locked inputs:** download accepted artifacts from the private team storage
   registered in configs/storage.yaml; verify the relevant handoffs. Existing
   locked splits are not rebuilt. Parameterized catalogs/gold remain private.
2. **Student evaluation:** Rayyan reports the HF pilot completed with all 96
   generations evidence-verified; Rija completes independent human review, D21, canonical
   qualification/applicable H19 review, Gate A and HO-07, then validation baselines
   and D19. Historical failed T2.6 is preserved; no new HF/vLLM substitution study
   is part of the deadline execution plan.
3. **Teacher pilot:** after T3.5 readiness and explicit field-preflight, transfer
   and spending approval, execute the adopted Luna pilot (250 train problems x four
   candidate requests). Use actual pilot evidence for D7 and D18; full generation
   requires its own approval. Never send gold or held-out questions to the teacher.
4. **Pools:** apply format hygiene, verification, consistency checks, deduplication,
   balancing and completion-token matching; complete the required human reviews
   and publish accepted pool handoffs. Train only on accepted frozen pools.
5. **Training:** complete T4.1's real dry run/overfit acceptance and T4.2's measured
   pilot, then selection and seeds for each configuration as its prerequisites pass.
   Current D6/D13 apply until a joint amendment is adopted.
6. **Final delivery:** freeze configurations and the selected verifier settings;
   Rija runs the locked final evaluations after Gate D, then verifier analysis,
   quantization, tables, report and clean-clone acceptance. Final tests are not
   development or prompt-search data.

## Current executable interfaces

The coordination commands below provide their own usage without loading model
weights or reading benchmark rows:

```sh
python scripts/coord/check_ready.py --help
python scripts/coord/task.py --help
python scripts/coord/handoff.py --help
python scripts/coord/gate.py --help
python scripts/coord/status.py --help
```

The dated execution packet records which experiment interfaces are implemented
on main, which exist only in review PRs, and which are still absent. Do not treat
Makefile scaffold targets as implemented experiment commands. The future end-to-end
command sequence remains T7.1 acceptance work; this README is a partial runbook.

## Environments and artifact boundaries

Historical lock setup is documented by `setup_gpu.sh`; the adopted Kaggle native
runtime and training overlay live under envs/kaggle/native-t4-20261128/. Use the
job-specific approved profile rather than silently reinstalling historical locks
into Kaggle. No new environment migration is needed for the deadline plan.

Keep secrets in ignored local configuration, never in commits or job logs.
Private questions, predictions, human review packets, teacher responses and
checkpoints stay in ignored local storage or explicitly authorized private team
storage. Commit sanitized manifests, hashes and genuine run evidence. Every GPU
job needs a named bounded authorization, terminal-state verification and resource
release. API and GPU spending have separate ledgers and one shared paid cap.
