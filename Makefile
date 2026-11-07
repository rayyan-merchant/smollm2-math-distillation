.DEFAULT_GOAL := help
PYTHON ?= python3

include coord.mk

.PHONY: help test lint setup-train setup-serve splits param gate-a baselines-val pools sweep freeze tables clean-clone-test gpu-check

help:
	@$(PYTHON) -c "print('TinyMath: test, lint, status, owe, ready, validate-coord; experiment targets are scaffold placeholders until their tasks and handoffs are complete.')"

test:
	$(PYTHON) -m pytest -q

lint:
	$(PYTHON) -m ruff check src tests

gpu-check:
	@$(PYTHON) -c "import shutil, subprocess, sys; tool = shutil.which('nvidia-smi'); sys.exit('GPU required: run this target on a configured NVIDIA GPU host.') if tool is None else None; result = subprocess.run([tool, '-L'], capture_output=True, text=True); sys.exit('GPU required: no visible NVIDIA GPU.') if result.returncode or 'GPU ' not in result.stdout else None"

setup-train setup-serve:
	@$(PYTHON) -c "raise SystemExit('Not implemented: T0.2 must install, smoke-test and freeze separate training and serving environments.')"

splits param pools freeze tables:
	@$(PYTHON) -c "raise SystemExit('Not implemented: $@ requires its owning task and approved upstream handoffs; check scripts/coord/check_ready.py first.')"

gate-a baselines-val sweep clean-clone-test: gpu-check
	@$(PYTHON) -c "raise SystemExit('Not implemented: $@ requires its owning task, GPU environment and approved upstream handoffs.')"
