<div align="center">

# 🧮 TinyMath

### Improving mathematical reasoning in a 360M-parameter language model — without making it bigger

[![Student](https://img.shields.io/badge/student-SmolLM2--360M--Instruct-007F78?style=flat-square)](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct)
[![Benchmark](https://img.shields.io/badge/benchmark-GSM8K-14283B?style=flat-square)](#-headline-results)
[![Best test](https://img.shields.io/badge/best%20test%20accuracy-15.3%25-007F78?style=flat-square)](#-headline-results)

[🤗 **Checkpoints**]([HF_CHECKPOINT_REPO_URL](https://huggingface.co/tinymath-research/tinymath-checkpoints)) · [🤗 **Data**]([HF_DATA_REPO_URL](https://huggingface.co/datasets/tinymath-research/tinymath-data)) · [📊 **Results**](#-headline-results) · [🧪 **Experiments**](#-experiments) · [🔭 **Future work**](#-future-work)

<sub>Course project · FAST-NUCES Karachi · AI Engineering & Agentic AI · Fall 2026<br>
Riya Bhart · Rayyan Merchant · Syeda Rija Ali</sub>

</div>

---

## 📌 Overview

TinyMath is a controlled study of how far **data and training choices** can push a very small language model on grade-school math. The student is [`SmolLM2-360M-Instruct`](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct). We compare four ways of improving it under one frozen evaluation protocol:

| | Approach | Idea |
|---|---|---|
| 💬 | **Prompting** | Zero-shot, five-shot and structured prompts, no weight changes |
| 👤 | **Human SFT** | Fine-tune on human-written GSM8K solutions |
| 🎓 | **Raw teacher distillation** | Fine-tune on solutions written by our own teacher, GPT-6 Luna |
| ✂️ | **Weight-Space Programming** | Edit weights directly, no gradients |

> 🎯 **Target:** at least **+10 percentage points** on GSM8K test over the five-shot reference, using the best model-only configuration.
> 📍 **Where we are:** best result is **V2 human SFT at 15.3%** vs **9.3%** five-shot, about **+6.0 pp**. The target is not reached.

---

## 📦 Artifacts

| | Resource | Link |
|---|---|---|
| 🤗 | **Model checkpoints** (V2 human SFT, V3b Luna raw) | [Hugging Face checkpoint repo]([HF_CHECKPOINT_REPO_URL](https://huggingface.co/tinymath-research/tinymath-checkpoints)) |
| 🤗 | **Datasets** (training pools, teacher generations, splits) | [Hugging Face data repo](https://huggingface.co/datasets/tinymath-research/tinymath-data) |
| 🧠 | Base model | [`HuggingFaceTB/SmolLM2-360M-Instruct`](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct) (pinned revision `a10cc1512eabd3dde888204e902eca88bddb4951`) |
| 💻 | Source code | [`rayyan-merchant/smollm2-math-distillation`](https://github.com/rayyan-merchant/smollm2-math-distillation) |

---

## 📊 Headline results

Same 500 validation and 1,319 test GSM8K questions, same scorer, greedy decoding for every row.

| Configuration | GSM8K val | GSM8K test |
|---|:---:|:---:|
| V0 · zero-shot | 6.2% | 6.1% |
| V0 · five-shot *(reference)* | 9.6% | 9.3% |
| V1 · structured prompt | 1.4% | 1.5% |
| 🏆 **V2 · human SFT** | **17.7%** | **15.3%** |
| V3b · Luna raw distillation | 14.9% | 14.2% |

**GSM8K test accuracy** (1 block ≈ 1 percentage point)

```text
V0 zero-shot   ██████░░░░░░░░░░░░░░   6.1%
V0 five-shot   █████████░░░░░░░░░░░   9.3%
V1 structured  ██░░░░░░░░░░░░░░░░░░   1.5%
V2 human SFT   ███████████████░░░░░  15.3%  ◀ best
V3b Luna raw   ██████████████░░░░░░  14.2%
               0%        10%       20%
```

**Test-set differences** (point estimates, percentage points)

| Comparison | What it measures | Δ test |
|---|---|:---:|
| V2 − V0 | Human SFT vs five-shot prompting | **+6.0** |
| V3b − V0 | Raw teacher distillation vs five-shot prompting | **+4.9** |
| V3b − V2 | Teacher-written vs human-written solutions | **−1.1** |

**Takeaways**
- ✅ Fine-tuning lifts test accuracy from 9.3% to 15.3% (about 1.6× five-shot) with the same 360M parameters.
- ✅ Raw Luna data helps (+4.9 pp over five-shot) but does not beat human solutions in this run.
- ⚠️ Paired bootstrap intervals and McNemar tests are not computed yet, so the V3b vs V2 gap should not be read as significant.

---

## 🗺️ Project at a glance

```mermaid
flowchart LR
    S["SmolLM2-360M-Instruct<br/>(pinned checkpoint)"]
    H["Human GSM8K<br/>solutions"]
    L["GPT-6 Luna<br/>teacher"]

    S --> P["V0 / V1<br/>prompting"]
    S --> W["WSP<br/>weight edits"]
    H --> V2["V2<br/>human SFT"]
    L --> R["Raw pool<br/>hygiene + leakage checks"] --> V3["V3b<br/>raw distillation"]
    S --> V2
    S --> V3

    P --> E["GSM8K<br/>val + locked test"]
    V2 --> E
    V3 --> E
```

| Status | Component |
|:---:|---|
| ✅ | Dataset splits and evaluation harness |
| ✅ | Prompting baselines and system-prompt ablation |
| ✅ | Teacher generation (GPT-6 Luna) |
| ✅ | V2 human SFT: trained and evaluated |
| ✅ | V3b Luna raw distillation: trained and evaluated |
| ✅ | Weight-Space Programming: CPU calibration (negative result) |
| ⏳ | Paired confidence intervals for the +10 pp target |
| 🔭 | Future work (see below) |

<sub>Evidence snapshot: 1 December 2026.</sub>

---

## 🧪 Experiments

All trained models start from the same pinned checkpoint and share one training recipe. **Only the training data changes.**

| ID | Configuration | Changes weights? |
|---|---|:---:|
| V0 | Original model, zero-shot and five-shot | No |
| V1 | Structured prompting | No |
| V2 | Full SFT on human GSM8K solutions | Yes |
| V3b | Distillation on raw GPT-6 Luna solutions | Yes |
| WSP | Direct weight edits, no gradients | Yes |

*Raw* means the teacher solutions are used as generated: no answer-correctness filtering, deduplication or balancing beyond the common format and leakage checks. The ID **V3b** is kept from the original plan.

Comparisons reported: **V2 vs V0**, **V3b vs V0**, **V3b vs V2**.

### 💬 Prompting baselines (validation, 500 questions)

| Condition | Accuracy | Correct | 95% Wilson CI | Valid numeric coverage | Truncated |
|---|:---:|:---:|:---:|:---:|:---:|
| Zero-shot (system prompt A) | 6.2% | 31/500 | 4.40–8.67% | 81.0% | 6.8% |
| **Five-shot (system prompt A)** | **9.6%** | 48/500 | 7.32–12.50% | 89.4% | 2.8% |
| Structured prompt (V1) | 1.4% | 7/500 | 0.68–2.86% | 37.0% | 25.8% |
| Zero-shot (system prompt B) | 9.0% | 45/500 | 6.79–11.83% | 81.0% | 8.8% |

- Few-shot examples help most, so **five-shot is the V0 reference**.
- The structured prompt hurt: longer outputs, more truncation, more format failures.
- System prompt B scored +2.8 pp over A, but the paired bootstrap 95% CI is [0.0, 5.6] pp. Our predeclared rule required a strictly positive lower bound, so **system prompt A is retained**.

### 👤 🎓 Fine-tuning: V2 and V3b

| Metric | V0 five-shot | V2 human SFT | V3b Luna raw |
|---|:---:|:---:|:---:|
| GSM8K validation | 9.6% | 17.7% | 14.9% |
| GSM8K test | 9.3% | 15.3% | 14.2% |
| Training rows | – | 6,973 | 5,000 |
| Training data | – | Human-written solutions | GPT-6 Luna solutions |

### 🎓 Teacher generation (GPT-6 Luna)

The teacher sees only training questions: no gold answers, no held-out questions.

| Metric | Pilot (250 questions × 4) | Generation run |
|---|:---:|:---:|
| Responses | 1,000 | 5,000 |
| Correct final answers | 935 (93.5%) | 4,675 (93.5%) |
| Extractable answers | 999 (99.9%) | 4,995 (99.9%) |
| Cost | $0.0626 | $2.168 |
| Elapsed time | 76.7 min | 5 h 30 min |

Pilot pass@1 / pass@2 / pass@4 were 94.4% / 95.2% / 96.0%; student completion tokens had a median of 111 and p99 of 240. Correctness is a diagnostic only: the raw branch does not filter on it.

### ✂️ Weight-Space Programming (exploratory)

An AI coding agent (Codex) inspected the model and tried two targeted weight edits. No gradients, no GPU, no paid API calls.

| Configuration | Calibration accuracy (50 training questions) |
|---|:---:|
| C0 · original model | 8% (4/50) |
| C1 · targeted edit 1 | 6% (3/50) |
| C2 · targeted edit 2 | 2% (1/50) |

Edit 2 reduced repetition and truncation but lost correct answers, so the original model was kept. Small sample, no random-edit control, no validation or test claim, so this does not show that WSP fails in general.

---

## ⚙️ Training recipe

Shared by V2 and V3b.

| Setting | Value |
|---|---|
| Method | Full-parameter supervised fine-tuning |
| Learning rate | 2 × 10⁻⁵, AdamW, cosine schedule, 3% warmup |
| Epochs | 2 |
| Effective batch size | 32 |
| Max sequence length | 1,024 tokens |
| Weight decay / gradient clipping | 0.01 / 1.0 |
| Loss | Completion-only (question tokens masked) |
| Seed | 0 (single common seed) |
| Checkpoint selection | Best validation epoch; earlier epoch wins ties |
| Hardware | Free Kaggle T4 GPUs, FP16 mixed precision |

> Token counts are **not** matched between the two data sources, and the sources differ in size (6,973 vs 5,000 rows). With one seed, seed-to-seed variation is reported as unavailable, not zero.

---

## 📏 Evaluation protocol

| Split | Questions | Use |
|---|:---:|---|
| Train | 6,973 | SFT data, teacher prompts, WSP calibration |
| Validation | 500 | Baseline and checkpoint selection |
| Test | 1,319 | Final evaluation only (locked) |

Split from the 7,473 original GSM8K training questions plus the official 1,319-question test set.

| Parameter | Canonical setting |
|---|---|
| Engine | Hugging Face Transformers |
| Precision / attention | FP16 / eager |
| Decoding | Greedy |
| Batch size / max new tokens | 4 / 512 |
| Padding | Left |

- **Scoring:** one shared, frozen extractor and scorer. Unextractable or invalid answers count as incorrect and stay in the denominator.
- **Statistics:** Wilson 95% intervals; paired bootstrap (10,000 resamples, seed 0) and McNemar's test for comparisons on the same questions.

**Success criterion** (best model-only vs five-shot, GSM8K test)

| Outcome | Interpretation |
|---|---|
| 95% CI lower bound ≥ +10 pp | 🟢 Target reached |
| Point estimate ≥ +10 pp, lower bound below | 🟡 Reached in point estimate only |
| Point estimate < +10 pp | 🔴 Not reached |

**Current outcome:** best point estimate (V2, about +6.0 pp) is below +10 pp → 🔴 **not reached**.

<details>
<summary><b>Harness qualification details</b></summary>

<br>

- 100-question replay: outputs matched token for token (**100/100**).
- 500/500 gold conversions correct; 0/500 mutated wrong golds accepted.
- Acceptance suite: **697 tests passed**, none skipped.
- vLLM was tested as an alternative engine but reached only 97/100 agreement, so Hugging Face is the canonical engine.

</details>

---

## 🧹 Data and decontamination

| Source | Role |
|---|---|
| Human GSM8K solutions | V2 training data (6,973 producer rows) |
| GPT-6 Luna solutions | V3b training data (5,000 rows) |

Training questions are screened against validation and test using five methods: normalized exact match, MinHash Jaccard similarity, shared eight-word sequences, number-masked matching, and embedding similarity (`all-MiniLM-L6-v2`).

| Decontamination result | Count |
|---|:---:|
| Original human training questions | 6,973 |
| Flagged pairs | 144 (104 test-related, 40 validation-related) |
| Excluded | 105 (89 unresolved test flags, 16 approved validation removals) |
| Provisionally retained | 6,868 |

All unresolved test flags are excluded conservatively.

---

## 🗂️ Repository layout

```text
TinyMath/
├── configs/       Experiment configurations
├── src/tinymath/  Main Python implementation
├── scripts/       Execution entry points
├── tests/         Unit and regression tests
├── data/          Private datasets and splits
├── checkpoints/   Private model artifacts
├── results/       Experiment metrics
├── reports/       Data and research reports
├── handoffs/      Artifact transfer records
├── gates/         Experiment approval checkpoints
└── state/         Task execution state
```

Evidence files: `results/baselines_val.md` · `reports/teacher_pilot.md` · `reports/wsp_report.md`

---

## 🔁 Reproducibility

- 📌 Pinned model and dataset revisions
- 🔐 SHA-256 hashes on stored artifacts
- 🎲 Deterministic, seeded data sampling
- 🧾 Experiment manifests recording exact settings
- 🔒 Locked test set; checkpoints and data kept private
- 🚦 Separate gates for "implemented and tested" vs "actually run"

---

## 🔭 Future work

Planned extensions, **none run yet** and excluded from every table above.

| # | Extension | What we will do |
|:---:|---|---|
| 1 | **OpenMathInstruct-2 distillation** | Train the same student on NVIDIA's pre-generated solutions (written by Llama-3.1-405B-Instruct), selecting GSM8K-source examples, and compare with the Luna-trained model. Evaluate accuracy, retained examples, training tokens and generation cost. |
| 2 | **Verified distillation** | Filter incorrect answers and inconsistent reasoning, deduplicate and balance, then compare raw vs verified pools at matched completion-token budgets. |
| 3 | **Verifier agent** | Inference-time solver-verifier with a safe arithmetic calculator and a bounded loop (at most 5 candidates), no gold answers. Checks arithmetic, answer support and clean termination. Compared with greedy and tool-free majority vote@5 to separate verification from extra sampling. |
| 4 | **NF4 quantization** | Quantize the best checkpoint with bitsandbytes NF4 and compare with 16-bit on accuracy, model size, peak GPU memory, tokens/s and median/p95 latency (200 fixed validation prompts, batch sizes 1 and 16, 3 repetitions). |

---

## ⚠️ Limitations

- A 360M student has far less capacity than its teacher, so even good solutions may transfer poorly.
- Two epochs and a single seed limit uncertainty claims; paired intervals for the headline comparisons are not yet computed.
- V2 and V3b differ in data source, size, solution style and token counts, so the V3b vs V2 gap cannot be attributed to teacher quality alone.
- A correct final answer does not guarantee valid reasoning, and raw teacher data is unfiltered.
- WSP was tested on only 50 training questions, with no random-edit control.
- Results cover GSM8K only.

---

## 📚 References

- Student model: [HuggingFaceTB/SmolLM2-360M-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct)
- Benchmark: GSM8K
- Teacher: OpenAI GPT-6 Luna
- WSP inspiration: *Sparks of Weight-Space Programming* — <https://rikiyat.github.io/blog/weight-space-programming/>
- Future data source: NVIDIA OpenMathInstruct-2

<div align="center"><sub>Better mathematical supervision. The same small model.</sub></div>
