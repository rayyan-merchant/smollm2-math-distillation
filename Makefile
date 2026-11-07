.DEFAULT_GOAL := help
PYTHON ?= python3
REVISION ?=
SETUP_FLAGS ?=

include coord.mk

.PHONY: help test lint setup-train setup-serve splits param gate-a baselines-val pools sweep freeze tables clean-clone-test gpu-check

help:
	@$(PYTHON) -c "print('TinyMath: test, lint, status, owe, ready, validate-coord; experiment targets are scaffold placeholders until their tasks and handoffs are complete.')"

test:
	$(PYTHON) -m pytest -q

lint:
	$(PYTHON) -m ruff check src tests envs

gpu-check:
	@$(PYTHON) -c "import shutil, subprocess, sys; tool = shutil.which('nvidia-smi'); sys.exit('GPU required: run this target on a configured NVIDIA GPU host.') if tool is None else None; result = subprocess.run([tool, '-L'], capture_output=True, text=True); sys.exit('GPU required: no visible NVIDIA GPU.') if result.returncode or 'GPU ' not in result.stdout else None"

setup-train:
	bash setup_gpu.sh train --revision "$(REVISION)" $(SETUP_FLAGS)

setup-serve:
	bash setup_gpu.sh serve --revision "$(REVISION)" $(SETUP_FLAGS)

splits param pools freeze tables:
	@$(PYTHON) -c "raise SystemExit('Not implemented: $@ requires its owning task and approved upstream handoffs; check scripts/coord/check_ready.py first.')"

gate-a baselines-val sweep clean-clone-test: gpu-check
	@$(PYTHON) -c "raise SystemExit('Not implemented: $@ requires its owning task, GPU environment and approved upstream handoffs.')"
