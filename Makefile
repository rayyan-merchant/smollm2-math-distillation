.DEFAULT_GOAL := help
PYTHON ?= python
REVISION ?=
SETUP_FLAGS ?=
POOL_ARGS ?= --dry-run
BASELINE_ARGS ?= --help
TRAIN_ARGS ?= --check-only
EVAL_ARGS ?= --help
SPLIT_ARGS ?= --help
FIGURE_OUT ?= .cache/submission-figures

include coord.mk

.PHONY: help test lint smoke splits pools baselines-val train-v2 train-v3b evaluate tables demo setup-train setup-serve

help:
	@$(PYTHON) -c "print('TinyMath: test lint smoke splits pools baselines-val train-v2 train-v3b evaluate tables demo. See docs/submission_runbook.md.')"

test:
	$(PYTHON) -m pytest -q

lint:
	$(PYTHON) -m ruff check src tests envs app

smoke:
	$(PYTHON) -m tinymath.eval.offline_smoke

splits:
	$(PYTHON) scripts/make_splits.py $(SPLIT_ARGS)

pools:
	$(PYTHON) scripts/build_pools.py $(POOL_ARGS)

baselines-val:
	$(PYTHON) scripts/run_baselines_val.py $(BASELINE_ARGS)

train-v2:
	$(PYTHON) scripts/train_sft.py --config-id V2 $(TRAIN_ARGS)

train-v3b:
	$(PYTHON) scripts/train_sft.py --config-id V3b $(TRAIN_ARGS)

evaluate:
	$(PYTHON) scripts/run_eval.py $(EVAL_ARGS)

tables:
	$(PYTHON) scripts/check_report_numbers.py README.md
	$(PYTHON) scripts/make_current_scope_figures.py --out "$(FIGURE_OUT)"

demo:
	$(PYTHON) -m streamlit run app/app.py

setup-train:
	bash setup_gpu.sh train --revision "$(REVISION)" $(SETUP_FLAGS)

setup-serve:
	bash setup_gpu.sh serve --revision "$(REVISION)" $(SETUP_FLAGS)
