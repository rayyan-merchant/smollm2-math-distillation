# TinyMath runbook

## Kaggle T4 environment setup

Prepare the checkout, Python 3.13, `uv` and the external cache directories using [docs/environments.md](docs/environments.md). From the checkout on Kaggle, run:

```bash
bash setup_gpu.sh all --revision a10cc1512eabd3dde888204e902eca88bddb4951
```

The command replays the committed locks and runs the import and GPU smoke checks. The observed reference is 592.6 seconds for the version 3 discovery and smoke run. Fresh lock replay duration is unmeasured. The reference receipt is in [envs/reports/kaggle-t02-v3-run.json](envs/reports/kaggle-t02-v3-run.json).

The setup writes reports to `envs/reports/train.json` and `envs/reports/serve.json`. Retain the small reports, then stop the Kaggle session and verify the GPU is released.

## Experiment jobs

Commands and duration estimates will be recorded as the owning tasks implement their entry points and collect pilot measurements. See [TASKS.md](TASKS.md) for acceptance criteria and [DECISIONS.md](DECISIONS.md) for the run conditions.

| Job | Prerequisite or measurement | Planned output |
| --- | --- | --- |
| Data splits and parameterized set | Splits, review and test-lock tasks | `data/splits/`, `data/param/` and manifests |
| Validation baselines | Gate A passes | `results/baselines_val.md` |
| Teacher pilot | Accepted prompts and teacher configuration | `reports/teacher_pilot.md` |
| Full teacher generation and pools | Gate C and pool-specific checks | `data/teacher/`, `data/pools/` and manifests |
| Training pilot and sweeps | Accepted pools and D19 prompt decision. Measure the pilot before estimating the sweep | `reports/train_pilot.json`, `results/selection/`, `checkpoints/` |
| Solver-verifier loop | Accepted evaluator and validation inputs | Validation results and selected settings for freeze |
| Final evaluation | Frozen configuration and final-evaluation gates | `results/final/`, `results/predictions/` |
| Quantization | Frozen checkpoint and Gate D | `results/quant/` |
| Tables and figures | Required results handoffs | `reports/tables/`, `reports/figures/` |

Use Kaggle T4 for GPU experiments and a separate host for teacher generation. Save the required reports and manifests before stopping each GPU session. For any approved rental, follow D16 and record the usage in `results/gpu_ledger.csv`.
