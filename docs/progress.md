# TinyMath implementation progress

Task status is recorded by `scripts/coord/task.py` in `state/tasks/`.
Each lead records commands, evidence and next steps in `progress/<lead>.md`.

## T0.1 scaffold

The package uses the `src/tinymath/` layout. Run `make test` and `make lint`
after installing development dependencies with `python -m pip install -e ".[dev]"`.
On Windows, GNU Make can be installed in that environment with
`python -m pip install gnumake`;
`make PYTHON=python test` and `make PYTHON=python lint` select the active Python.
The coordination targets in `coord.mk` also require a `python3` command.

Experiment targets are explicit, failing placeholders until their owning tasks
are implemented and their prerequisites pass. GPU targets check for a visible
NVIDIA GPU before proceeding. No model, dataset, training or evaluation job is
part of this scaffold.

## Execution platform

Rayyan specified Kaggle T4 for experiment execution, except teacher generation.
Student training, evaluation, solver-verifier runs and quantization benchmarks
will target that platform. Local CPU checks support development. Follow the
plan's T4 precision policy (FP16 rather than BF16), and verify actual package
compatibility and available hardware during T0.2. Teacher generation retains
its separate GPU runbook and pilot requirements. No paid resources are launched
by the agent.
