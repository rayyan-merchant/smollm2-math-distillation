# TinyMath: Improving Mathematical Reasoning in a 360M-Parameter Language Model

TinyMath studies whether prompting, supervised fine-tuning, teacher-response distillation, and direct weight edits change mathematical-answer performance in the pinned `HuggingFaceTB/SmolLM2-360M-Instruct` model. The benchmark is GSM8K. This page is a review draft for the repository README; the current root README still contains unsupported trained-model and final-test claims and must not be used for submission until its owner replaces it.

## Current scope and status

| Configuration | Method | Evidence status |
|---|---|---|
| V0-zero | Original model, zero-shot, system A | 500-question GSM8K validation run verified |
| V0-five | Original model, five-shot, system A | 500-question GSM8K validation run verified; selected reference |
| V1 | Structured prompt, system A | 500-question GSM8K validation run verified |
| System A/B | Zero-shot prompt ablation | Completed on validation; D19 retains A |
| V2 | Full-parameter SFT on human GSM8K solutions | Shared trainer implemented; full training and evaluation pending |
| V3b | Raw GPT-6 Luna response distillation | Shared trainer implemented; full generation/pool/training/evaluation pending D7/D18 and acceptance |
| V-WSP | Two targeted direct weight edits, no gradients | CPU calibration completed; neither edit improved accuracy; no validation run |

Current verified baseline results are **validation results**, not final-test results:

| Condition | Correct | Accuracy | 95% Wilson interval |
|---|---:|---:|---:|
| V0 zero-shot A | 31/500 | 6.2% | 4.4–8.7% |
| V0 five-shot A | 48/500 | 9.6% | 7.3–12.5% |
| V1 structured A | 7/500 | 1.4% | 0.7–2.9% |
| V0 zero-shot B | 45/500 | 9.0% | 6.8–11.8% |

D19 retains system A because the paired-bootstrap lower confidence bound for B’s change was not strictly positive. The official V0 reference is V0-five.

![Verified T2.8 baselines, teacher pilot, and WSP calibration](../reports/figures/current_scope_20261201/current_scope_results.png)

The separate teacher **pilot** produced 1,000 responses on 250 training questions (four candidates each): 935/1,000 were marked correct, 999/1,000 had an extractable answer, and ordered pass@1/2/3/4 was 94.4%/95.2%/96.0%/96.0%. Price-accounted usage was $0.062589. This is pilot evidence; it does not establish completion or acceptance of the full teacher pool.

V-WSP used 50 GSM8K training calibration questions. C0 scored 4/50, C1 3/50, and C2 1/50. C2 reduced repeated outputs and truncation but lost three correct answers relative to C0. The frozen accuracy-first rule therefore selected C0. No validation or final-test claim is made; two edits and 50 calibration examples do not establish that WSP generally succeeds or fails. There was no random-edit control.

There is no verified full V2/V3b checkpoint result or GSM8K final-test score in the currently verified artifact set. Do not quote the obsolete V2/V3b/final-test numbers from the existing root README.

## Research design

The student is pinned to revision `a10cc1512eabd3dde888204e902eca88bddb4951`. Hugging Face Transformers is the canonical student evaluator. The adopted renderer and `legacy-v1` answer policy are shared across applicable student comparisons. Inference qualification fixes the model/tokenizer snapshot, prompt, greedy decoding, batch size, question order, EOS behavior, precision, attention implementation and source provenance. Historical T2.6 HF–vLLM substitution failed; the separate 97/100 substitution criterion is not a prerequisite for canonical HF evaluation.

V2 and V3b use the shared full-parameter recipe in `configs/train/sft.yaml`; their intended comparison changes the solution source. V3b is raw response distillation: correctness diagnostics must not silently become a filtering rule. Human and teacher pools still require their accepted source-bound evidence before production training. The locked GSM8K test split remains available only through the final evaluation workflow after its freeze and gate requirements.

```mermaid
flowchart LR
  D[GSM8K training data] --> H[Human solution pool]
  D --> Q[Training-only Luna prompts]
  Q --> L[Raw Luna response pool]
  H --> V2[V2 shared SFT trainer]
  L --> V3[V3b shared SFT trainer]
  O[Original pinned SmolLM2] --> P[Prompting: V0 / V1]
  O --> W[V-WSP CPU calibration]
  P --> E[Canonical HF evaluation]
  V2 --> E
  V3 --> E
  E --> R[Validation selection, then gated GSM8K test]
```

## Repository map

- `src/tinymath/data/`: split loading, normalization, decontamination, and pool preparation.
- `src/tinymath/teacher/`: bounded teacher request, ledger, transport, and reporting logic.
- `src/tinymath/train/`: shared SFT preparation, runtime and orchestration.
- `src/tinymath/eval/`: prompt rendering, canonical evaluation, scoring, statistics, final-test lock, and WSP utilities.
- `configs/`: pinned revisions and experiment settings.
- `scripts/`: guarded experiment entry points and coordination checks.
- `notebooks/`: thin Kaggle wrappers; they have no saved outputs and production cells default off.
- `app/app.py`: optional local Streamlit solver, comparison and evidence browser.
- `results/runs/`: run manifests and aggregate receipts; private questions, answers and checkpoints are excluded.
- `reports/`: measured reports and derived plots. `docs/experiment_status_20261201.md` separates implemented, tested and executed work.

## Install

Use Python 3.12 in a clean virtual environment. The dependency file currently has a minimal core; its owner should add the optional groups from the proposed package patch before publishing these commands.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev,eval,train,demo,plots,decontam,teacher]'
```

Never commit `.env` files, API keys, model weights, private pools or held-out answer artifacts. `.env.example` is a template only. The demo does not call the teacher API or train a model; model downloads require network access and the proper model license.

## Reproduce existing evidence

Inspect the saved baseline RunLogs without regenerating them:

```bash
python -m pytest tests/test_demo.py
python scripts/make_current_scope_figures.py --out /tmp/tinymath-current-scope-figures
```

Run the relevant CPU test suites with the repository’s development dependencies installed:

```bash
python -m pytest tests/test_scorer.py tests/test_prompts.py tests/test_evaluator.py tests/test_stats.py
python -m pytest tests/test_sft.py tests/test_teacher_preparation.py tests/test_teacher_production.py tests/test_teacher_standard_transport.py
PYTHONPATH=src python -m tinymath.eval.offline_smoke --out /tmp/tinymath-smoke
```

These commands exercise unit and fixture paths. The offline smoke performs a tiny synthetic PyTorch optimizer step, but does not exercise the production TRL trainer. They do not constitute a live teacher call, a GPU qualification, full training, or final-test evaluation. `make test` runs the full repository suite; the current full run was 1,558 passed, 18 skipped, 24 subtests passed and 2 coordination failures, listed in the experiment status report.

## Run the local demo

After installing the demo extras, from the repository root:

```bash
streamlit run app/app.py
```

The results tab reads committed baseline, teacher-pilot and WSP aggregates. V2/V3b options remain unavailable until a real checkpoint path is supplied through `TINYMATH_V2_CHECKPOINT` or `TINYMATH_V3B_CHECKPOINT`. Do not treat the answer to an arbitrary demo question as a scored benchmark result.

## Execute experiments later

All production paths retain their existing readiness and artifact gates. These are entry-point references, not authorization to execute:

```bash
# Verify environment/source pins, then inspect the task-specific readiness output.
python scripts/train_sft.py --config-id V2 --check-only
python scripts/train_sft.py --config-id V3b --check-only

# Teacher production is bounded, ledger-backed and requires the adopted D7/D18,
# accepted question/pool manifests and a separate exact LAUNCH authorization.
python scripts/gen_teacher.py --help

# Validation evaluation takes a frozen YAML config. Real model evaluation requires
# the qualified HF environment and the applicable FREEZE/LAUNCH approval.
python scripts/run_eval.py --config configs/eval/canonical_hf_v1.yaml

# Final evaluation is HUMAN ONLY and remains lock/gate controlled.
python scripts/final_eval.py --help
```

Do not run final-test evaluation during development or use the test split to select prompts, checkpoints or policies. Pool construction, full teacher generation and training remain dependent on accepted upstream artifacts and task readiness; the Makefile targets that say “Not implemented” are not working substitutes.

## Reproducibility and limitations

RunLogs bind code commit, model and dataset revisions, data-manifest hash, settings, library versions, predictions and metrics. Canonical HF replay achieved 100/100 token-identical outputs under its fixed protocol; the legacy-v1 harness scored 500/500 converted validation gold cases and rejected 500/500 digit mutations. Those results validate the harness and fixed-condition repeatability, not model accuracy. Cross-engine substitution remains separately unqualified.

The baseline is one validation study per condition, and the training models have not yet completed verified full runs. Teacher pilot correctness is a diagnostic measure, not pool acceptance. WSP is a small training-only calibration study with no validation arm or random-edit control. These limitations bound all conclusions.

## References and attribution

- GSM8K: Cobbe et al., [Training Verifiers to Solve Math Word Problems](https://arxiv.org/abs/2110.14168).
- Student model and its usage terms: [SmolLM2-360M-Instruct model card](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct).
- Weight-Space Programming motivation: [Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/).
- Library and data licenses are recorded in [`LICENSES.md`](../LICENSES.md) and the pinned license evidence under `docs/licenses_raw/`.

## Future work

The current reduced submission scope prioritizes V0/V1, V2, raw V3b, the completed system-prompt ablation and V-WSP. OMI-2 student training, verified-pool comparisons, V3a/V4a/V4b, agentic solver-verifier comparisons, majority voting, NF4, MATH-500, parameterized benchmarks, GRPO, curriculum learning, RAG, MCP/A2A and additional model families are preserved as future scope rather than being prerequisites for this submission. The scope amendment remains a proposal until the normal two-lead governance workflow adopts it.

## Team

TinyMath is a Fall 2026 course project at FAST-NUCES Karachi. Team roles and acknowledgements remain in the repository’s governance records. Use those files as the source of truth for current ownership.
