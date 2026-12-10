# TinyMath

### Agentic Mathematical Reasoning

TinyMath studies mathematical reasoning in SmolLM2-360M-Instruct using
human-solution fine-tuning, GPT-6 Luna distillation, and a solver-verifier loop.
The Streamlit app lets you solve a question, compare model outputs and inspect
candidate selection and arithmetic checks.

## Architecture

```mermaid
flowchart TD
  Q[User question] --> S[Frozen V2 solver]
  S --> C[Up to five candidates]
  C --> V[C1 arithmetic · C2 answer support · C3 format and termination]
  V --> R[First passing candidate or majority fallback]
  C --> H[Optional GPT-6 Luna semantic judge]
  V --> H
  H --> A[Existing candidate selection or majority fallback]
```

V6 accepts the first candidate passing C1-C3, otherwise uses majority vote with
the greedy candidate breaking ties. V6b requires C3 and supplies C1/C2 evidence
to a semantic judge. The judge selects an existing index or abstains. Abstention,
invalid output and connection failure use majority fallback. References stay
outside both verifiers.

## Install and run

Python 3.11 or newer is recommended for the local CPU demo.

```sh
python -m venv .venv
# Activate .venv using your platform's activation command.
python -m pip install -e ".[demo,dev,plots]"
python -m streamlit run app/app.py --server.address 127.0.0.1
```

Restore the approved model files privately under `checkpoints/base-submission`,
`checkpoints/V2/study/epoch-3` and `checkpoints/V3b/study/epoch-1`.
Model weights and private data are supplied separately. The original model and
tokenizer revision is `a10cc1512eabd3dde888204e902eca88bddb4951`.
The frozen model hashes are in `frozen_configs.json`.

The app detects these paths. The standard solver also accepts
`TINYMATH_MODEL_PATH`, `TINYMATH_V2_CHECKPOINT` and
`TINYMATH_V3B_CHECKPOINT`. Agentic mode verifies the frozen checkpoint paths.
Use a full Git clone with tags for freeze verification.

For optional V6b judging, put `OPENAI_API_KEY` in the server environment or an
ignored local `.env`. Enable the semantic-judge checkbox before running.
This sends your question and eligible candidate responses to OpenAI and incurs
API charges. The key stays in the server process. CPU inference uses float32
and can produce different outputs from the qualified T4 experiment.

## Frozen GSM8K held-out results

Each configuration scored the same 1,319 test items using the qualified runtime.

| Configuration | Correct | Accuracy |
|---|---:|---:|
| Zero-shot | 61/1319 | 4.62% |
| Five-shot reference | 115/1319 | 8.72% |
| Structured prompt | 36/1319 | 2.73% |
| Human SFT V2, epoch 3 | 197/1319 | 14.94% |
| Luna raw distillation V3b, epoch 1 | 152/1319 | 11.52% |

V2 gained 6.22 percentage points over five-shot. The +10 pp target was unmet.
Individual Wilson intervals are in the [results table](reports/tables/t55_gsm8k_test.csv).
Paired test intervals are unavailable in this aggregate release.

![Frozen test accuracy](reports/figures/t55_gsm8k_test.png)

## Exploratory validation

These experiments used 100 predeclared validation questions and one shared
500-candidate frozen V2 stream, seed 0. V6b was a subsequent fixed-judge
feasibility replay.

| Method | Correct | Accuracy |
|---|---:|---:|
| Greedy | 22/100 | 22% |
| Majority@5 | 22/100 | 22% |
| V6 | 19/100 | 19% |
| V6b | 27/100 | 27% |

V6 was 3 pp below both baselines. V6b gained 8 pp over V6, paired 95% CI
[+3, +14] pp, and 5 pp over majority, CI [+1, +10] pp. Versus greedy the
interval was [0, +10] pp. Oracle pass@5 was 31%. V6b recovered 67% of
V6's available oracle headroom and used majority fallback on 52% of questions.
Estimated incremental judge cost was $0.00746.

The two completed V6 validation versions produced byte-identical candidates.
These are single-seed exploratory findings. See the
[V6 diagnostic report](docs/v6_validation_results.md) and
[V6b report](docs/v6b_validation_results.md).

![Exploratory validation](reports/figures/v6_exploratory_validation.png)

## Reproduction and limitations

The research runtime uses Tesla T4, CUDA 13.0, Python 3.13.16, PyTorch
2.11.0+cu130, Transformers 5.20.2, Tokenizers 0.23.3, NumPy 2.1.3 and
Math-Verify 0.9.0. Environment pins are under `envs/`.
The original `freeze` and replacement `freeze-d20-d21` tags are preserved.
Historical provenance dependencies remain where executable verification requires
them. Benchmark execution requires private artifacts and explicit authorization.

The model is small and often incorrect. Arithmetic checks do not establish
semantic correctness. Human error analysis awaits independent review.
The CPU app is a presentation environment and its outputs are not new benchmark
measurements. No further training or benchmark execution is part of this release.

```sh
python -m pytest -q
python -m ruff check src tests app scripts
python -m build --wheel
```

See [setup and reproduction](docs/submission_runbook.md),
[scoring](docs/scorer.md), and [statistics](docs/statistics.md).
The final university report and project-level license require author approval.
Third-party source and license records are under `docs/licenses_raw/`.
