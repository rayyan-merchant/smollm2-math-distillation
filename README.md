# TinyMath: Improving Mathematical Reasoning in a 360M-Parameter Language Model

TinyMath studies whether prompting, supervised fine-tuning, teacher-response distillation, and direct weight edits change mathematical-answer performance in the pinned `HuggingFaceTB/SmolLM2-360M-Instruct` model. The benchmark is GSM8K.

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

![Verified T2.8 baselines, teacher pilot, and WSP calibration](reports/figures/current_scope_20261201/current_scope_results.png)

The separate teacher **pilot** produced 1,000 responses on 250 training questions (four candidates each): 935/1,000 were marked correct, 999/1,000 had an extractable answer, and ordered pass@1/2/3/4 was 94.4%/95.2%/96.0%/96.0%. Settled expenditure was $0.062589 over 76.7 minutes. This is pilot evidence; it does not establish completion or acceptance of the full teacher pool.

V-WSP used 50 GSM8K training calibration questions. C0 scored 4/50, C1 3/50, and C2 1/50. C2 reduced repeated outputs and truncation but lost three correct answers relative to C0. The frozen accuracy-first rule therefore selected C0. No validation or final-test claim is made; two edits and 50 calibration examples do not establish that WSP generally succeeds or fails. There was no random-edit control.

There is no verified full V2/V3b checkpoint result or GSM8K final-test score in the currently verified artifact set.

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

## Install and run

Use Python 3.12 for local verification. From the repository root:

~~~bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Lightweight local demo
python -m pip install -e ".[demo,plots]"
# Full regression and CPU integration environment (includes train/eval dependencies)
python -m pip install -e ".[dev,eval,train,demo,plots]"
python -m pytest -q
python -m streamlit run app/app.py
~~~

The demo reads committed aggregates and opens models only from a local snapshot or cache. Use the [submission runbook](docs/submission_runbook.md) for offline checks, Windows commands, artifact recovery and guarded experiment entry points.

## Reproducibility and limitations

RunLogs bind code commit, model and dataset revisions, data-manifest hash, settings, library versions, predictions and metrics. Canonical HF replay achieved 100/100 token-identical outputs under its fixed protocol; the legacy-v1 harness scored 500/500 converted validation gold cases and rejected 500/500 digit mutations. Those results validate the harness and fixed-condition repeatability, not model accuracy. Cross-engine substitution remains separately unqualified.

The baseline is one validation study per condition, and the training models have not yet completed verified full runs. Teacher pilot correctness is a diagnostic measure, not pool acceptance. WSP is a small training-only calibration study with no validation arm or random-edit control. These limitations bound all conclusions.

## References and attribution

- GSM8K: Cobbe et al., [Training Verifiers to Solve Math Word Problems](https://arxiv.org/abs/2110.14168).
- Student model and its usage terms: [SmolLM2-360M-Instruct model card](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct).
- Weight-Space Programming motivation: [Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/).
- Upstream terms and model-card snapshots are under [docs/licenses_raw](docs/licenses_raw).

## Future work

The adopted reduced submission scope prioritizes V0/V1, V2, raw V3b, the completed system-prompt ablation and V-WSP. OMI-2 student training, verified-pool comparisons, V3a/V4a/V4b, agentic solver-verifier comparisons, majority voting, NF4, MATH-500, parameterized benchmarks, GRPO, curriculum learning, RAG, MCP/A2A and additional model families are preserved as future scope rather than being prerequisites for this submission. The D22 scope and ownership amendment was adopted through PR #72. Production training and final evaluation still require D7, D18, Gate C, accepted inputs and separate run authorizations.

## Team

TinyMath is a Fall 2026 AI Engineering & Agentic AI course project at FAST-NUCES Karachi. The course team is Riya Bhart (23K-0063), Rayyan Merchant (23K-0073), and Syeda Rija Ali (23K-0057). See the coordination records for the active lead assignments.
