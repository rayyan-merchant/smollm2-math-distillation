# TinyMath

TinyMath studies how training data and inference methods affect grade-school math reasoning in SmolLM2-360M-Instruct. The planned comparisons cover human-solution fine-tuning, raw versus verified teacher solutions, a solver-verifier loop, and 4-bit quantization.

The shared utilities and protected local data loaders are implemented. Training and serving passed environment smoke checks on Kaggle T4. The project is still preparing the experiment pipeline.

## Local development

From the repository root, use Python 3.10 or later in a virtual environment:

```bash
python -m pip install -e '.[dev]'
python -m pytest -q
python -m ruff check src tests envs
python scripts/pin_revisions.py --check
```

Keep Python bytecode outside source and test directories when verifying handoffs. The coordination workflow is documented in [COORDINATION.md](COORDINATION.md).

## GPU setup

Use separate training and serving environments on Kaggle T4. Follow the Python 3.13 setup and cache instructions in [docs/environments.md](docs/environments.md). The setup entry point is [setup_gpu.sh](setup_gpu.sh). Teacher generation uses a separate host.

## Experiment order

The [runbook](jobs.md) records the current setup command and the prerequisites for later jobs. The task identifiers below link the sequence to [TASKS.md](TASKS.md).

1. Prepare and lock the data splits and parameterized set (T2.2, T2.9).
2. Run the evaluator checks and validation baselines (T2.5–T2.8).
3. Run the teacher pilot and review Gate C. Prepare and audit the pools, then run full teacher generation when its prerequisites pass (T3.1–T3.13).
4. Run the training pilot, sweeps and seeds. Select checkpoints on validation (T4.1–T4.5).
5. Validate the solver-verifier loop and freeze the selected settings (T6.3, T4.6).
6. Run final evaluations and the quantization benchmark after the freeze (T5.5, T5.6, T6.5).
7. Generate the tables, figures and error analysis (T5.3, T5.4).

[DECISIONS.md](DECISIONS.md) defines the comparisons and the rules for accessing held-out data. [docs/revisions.md](docs/revisions.md) explains how to use immutable model and dataset revisions.
