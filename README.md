<div align="center">

# 🧮 TinyMath

### Improving mathematical reasoning in a 360M-parameter language model — without making it bigger

[![Student](https://img.shields.io/badge/student-SmolLM2--360M--Instruct-007F78?style=flat-square)](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct)
[![Benchmark](https://img.shields.io/badge/benchmark-GSM8K-14283B?style=flat-square)](#-headline-results)
[![Best test](https://img.shields.io/badge/best%20test%20accuracy-14.94%25-007F78?style=flat-square)](#-headline-results)
[![V6b validation](https://img.shields.io/badge/V6b%20validation-27%25-007F78?style=flat-square)](#agentic-solver-verifier--exploratory-validation)

[![Read the final project report](https://img.shields.io/badge/READ%20THE%20PROJECT%20REPORT-007F78?style=for-the-badge&logo=googledrive&logoColor=white)](https://drive.google.com/file/d/19WIJqNXzGNEG6rMtLagOmYrMEPukfsIe/view?usp=sharing)

[🤗 **Checkpoints**](https://huggingface.co/tinymath-research/tinymath-checkpoints) · [🤗 **Data**](https://huggingface.co/datasets/tinymath-research/tinymath-data) · [📊 **Results**](#-headline-results) · [🧪 **Experiments**](#-experiments) · [🔭 **Future work**](#-future-work)

<sub>Course project · FAST-NUCES Karachi · AI Engineering & Agentic AI · Fall 2026<br>
Riya Bhart · Rayyan Merchant · Syeda Rija Ali</sub>

</div>

---

## 📌 Overview

TinyMath is a controlled study of how far **data, training choices and agentic verification** can push a very small language model on grade-school math. The student is [`SmolLM2-360M-Instruct`](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct). We compare four model-focused approaches and an inference-time agentic solver–verifier extension. Each study uses its declared evaluation protocol:

| | Approach | Idea |
|---|---|---|
| 💬 | **Prompting** | Zero-shot, five-shot and structured prompts, no weight changes |
| 👤 | **Human SFT** | Fine-tune on human-written GSM8K solutions |
| 🎓 | **Raw teacher distillation** | Fine-tune on solutions written by our own teacher, GPT-6 Luna |
| ✂️ | **Weight-Space Programming** | Edit weights directly, no gradients |
| 🤖 | **Agentic verification (V6/V6b)** | Generate candidates with frozen V2; verify arithmetic, answer support and format; optionally use a semantic judge to select an existing candidate |

> 🎯 **Target:** at least **+10 percentage points** on GSM8K test over the five-shot reference, using the best model-only configuration.
> 📍 **Where we are:** V2 human SFT reached **14.94%** versus **8.72%** five-shot, a **+6.22 pp** gain. The +10 pp target remains unmet. On the separate 100-question validation study, V6 scored **19%** and V6b reached **27%**, compared with **22%** for greedy and majority@5.

---

## 📦 Artifacts

| | Resource | Link |
|---|---|---|
| 🤗 | **Model checkpoints** (V2 human SFT, V3b Luna raw) | [Hugging Face checkpoint repo](https://huggingface.co/tinymath-research/tinymath-checkpoints) |
| 🤗 | **Datasets** (training pools, teacher generations, splits) | [Hugging Face data repo](https://huggingface.co/datasets/tinymath-research/tinymath-data) |
| 🧠 | Base model | [`HuggingFaceTB/SmolLM2-360M-Instruct`](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct) (pinned revision `a10cc1512eabd3dde888204e902eca88bddb4951`) |
| 💻 | Source code | [`rayyan-merchant/smollm2-math-distillation`](https://github.com/rayyan-merchant/smollm2-math-distillation) |

---

## 📊 Headline results

The headline table brings together the frozen model-only test, agentic validation and Weight-Space Programming calibration. Comparisons are meaningful within the same evaluation scope.

| Configuration | Evaluation scope | Validation (500 questions) | Correct / total | Accuracy | 95% Wilson CI |
|---|---|---:|---:|---:|---:|
| V0 zero-shot | Frozen GSM8K test | 6.2% | 61/1319 | 4.62% | 3.62–5.90% |
| V0 five-shot (reference) | Frozen GSM8K test | 9.6% | 115/1319 | 8.72% | 7.31–10.36% |
| V1 structured prompt | Frozen GSM8K test | 1.4% | 36/1319 | 2.73% | 1.98–3.76% |
| V2 human SFT (epoch 3) | Frozen GSM8K test | 19.0% | 197/1319 | 14.94% | 13.11–16.96% |
| V3b Luna raw distillation (epoch 1) | Frozen GSM8K test | 14.0% | 152/1319 | 11.52% | 9.91–13.36% |
| V2 greedy | Agentic validation subset | — | 22/100 | 22% | 15.00–31.07% |
| V2 majority@5 | Agentic validation subset | — | 22/100 | 22% | 15.00–31.07% |
| V6 rule verifier | Agentic validation subset | — | 19/100 | 19% | 12.51–27.78% |
| V6b hybrid semantic verifier | Agentic validation subset | — | 27/100 | 27% | 19.27–36.43% |
| WSP-C0 (unedited model) | Training calibration | — | 4/50 | 8% | — |
| WSP-C1 (targeted edit 1) | Training calibration | — | 3/50 | 6% | — |
| WSP-C2 (targeted edit 2) | Training calibration | — | 1/50 | 2% | — |

### Frozen model-only GSM8K test

The five frozen seed-0 model configurations each scored 1,319 items using the canonical D20/D21 runtime and `freeze-d20-d21`. The 500-question validation column reports earlier baseline and checkpoint-selection results. Wilson intervals for WSP calibration were not reported in the original aggregate evidence.

![GSM8K test accuracy by frozen configuration with 95% Wilson intervals](reports/figures/t55_gsm8k_test.png)

V2 led at **14.94%**, **+6.22 percentage points** over five-shot. V3b reached **11.52%**, **+2.81 pp** over five-shot and **3.41 pp** below V2. These differences are point estimates. The public aggregates support individual Wilson intervals. Paired uncertainty requires item-level outcomes.

[Download the results table](reports/tables/t55_gsm8k_test.csv) · [View verified aggregate evidence](results/final/model_only/aggregate.json)

### Agentic solver-verifier — exploratory validation

V6 and V6b used the same frozen V2 epoch-3 model, seed 0, and shared stream of five candidates per question on 100 predeclared GSM8K validation questions (500 candidates). This subset comes from the 500-question validation split used for model selection. The frozen 1,319-question test remains a separate evaluation.

| Method | Validation accuracy |
|---|---:|
| Greedy | 22/100 (22%) |
| Majority@5 | 22/100 (22%) |
| V6 rule verifier | 19/100 (19%) |
| V6b GPT-6 Luna judge | 27/100 (27%) |

V6b gained **8 pp over V6** (paired 95% CI +3 to +14 pp), **5 pp over greedy**
(0 to +10 pp), and **5 pp over majority@5** (+1 to +10 pp). The semantic
judge's incremental external-model cost was estimated at $0.007462.

V6 was 3 percentage points below both baselines. Its paired 95% intervals
were [−8, +1] pp versus greedy and [−7, 0] pp versus majority@5.
The verifier recorded 57 true positives, 203 false positives, 14 false negatives
and 226 true negatives, with 21.9% precision and 80.3% recall. V6 used
majority fallback on 17% of questions.

Oracle pass@5 was 31%. V6b recovered 8 of V6's 12 available oracle points
(67%) and abstained on 52 questions, handled by majority fallback. Its 100
judge calls took 109.5 seconds (71,599 input tokens and 604 output tokens).
The two completed V6 validation versions produced byte-identical candidate files.
The V6b replay is a single-seed, post-hoc feasibility study.


![Exploratory validation accuracy with 95% Wilson intervals](reports/figures/v6_exploratory_validation.png)

[Validation table](reports/tables/v6_exploratory_validation.csv) ·
[V6 diagnostics](docs/v6_validation_results.md) ·
[V6b feasibility report](docs/v6b_validation_results.md)

### Weight-Space Programming — exploratory training calibration

| Configuration | Correct / 50 | Accuracy |
|---|---:|---:|
| WSP-C0 (unedited model) | 4/50 | 8% |
| WSP-C1 (targeted edit 1) | 3/50 | 6% |
| WSP-C2 (targeted edit 2) | 1/50 | 2% |

Neither edit improved accuracy, and the unmodified model was retained. This was CPU-only calibration on 50 training questions. No WSP validation or held-out test score was measured.

[WSP methodology and results](reports/wsp_report.md) · [Aggregate evidence](results/runs/wsp-calibration-results-20261201.json)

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

    P --> E["GSM8K<br/>validation + locked test"]
    V2 --> E
    V3 --> E
    W --> WC["Training-only<br/>calibration"]

    V2 --> Q["Agentic solver<br/>greedy + sampled candidates"]
    Q --> R6["V6 rule verifier<br/>C1 arithmetic · C2 support · C3 format"]
    R6 --> D6{"Candidate passes?"}
    D6 -->|Yes| A6["Accept candidate"]
    D6 -->|No, limit not reached| Q
    D6 -->|Limit reached| F["Majority-vote fallback"]
    Q --> J["V6b hybrid verifier<br/>C3 required; C1/C2 evidence"]
    J --> D7{"GPT-6 Luna selects<br/>an eligible candidate?"}
    D7 -->|Yes| A6
    D7 -->|Abstain / invalid| F
    A6 --> AV["Agentic validation<br/>final answer + verification trace"]
    F --> AV
```

| Status | Component |
|:---:|---|
| ✅ | Dataset splits and evaluation harness |
| ✅ | Prompting baselines and system-prompt ablation |
| ✅ | Teacher generation (GPT-6 Luna) |
| ✅ | V2 human SFT: trained and evaluated |
| ✅ | V3b Luna raw distillation: trained and evaluated |
| ✅ | Weight-Space Programming: CPU calibration (negative result) |
| ✅ | V6 rule-based agentic solver–verifier: exploratory validation (negative accuracy result) |
| ✅ | V6b hybrid semantic verifier: exploratory feasibility (positive validation result) |
| ⏳ | Paired confidence intervals for the +10 pp target |
| 🔭 | Future work (see below) |

<sub>Evidence snapshot updated 19 December 2026.</sub>

---

## 🧪 Experiments

The two supervised fine-tuning variants start from the same pinned checkpoint and share one training recipe. Their training sources and sizes differ. The agentic extension runs on the selected frozen V2 checkpoint.

| ID | Configuration | Changes weights? |
|---|---|:---:|
| V0 | Original model, zero-shot and five-shot | No |
| V1 | Structured prompting | No |
| V2 | Full SFT on human GSM8K solutions | Yes |
| V3b | Distillation on raw GPT-6 Luna solutions | Yes |
| WSP | Direct weight edits, no gradients | Yes |
| V6 | Frozen V2 with rule-based candidate verification and bounded regeneration | No |
| V6b | Frozen V2 with C3-gated GPT-6 Luna candidate selection | No |

*Raw* means teacher responses are retained without answer-correctness selection, subject to format hygiene, the completion length cap and contamination exclusions. The ID **V3b** is kept from the original plan.

Comparisons reported: **V2 vs V0**, **V3b vs V0**, **V3b vs V2**. On the shared exploratory validation stream, **V6 and V6b vs greedy and majority@5** are also reported.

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
| GSM8K validation | 9.6% | 19.0% | 14.0% |
| GSM8K test | 8.72% | 14.94% | 11.52% |
| Training data | – | Human-written solutions | GPT-6 Luna solutions |
| Retained training completions | – | 6,815 | 2,962 |
| Student completion tokens | – | 674,081 | 305,884 |

### 🎓 Teacher generation (GPT-6 Luna)

The teacher sees only training questions: no gold answers, no held-out questions.

| Metric | Pilot (250 questions × 4) |
|---|---:|
| Responses | 1,000 |
| Correct final answers | 935/1,000 (93.5%) |
| Extractable answers | 999/1,000 (99.9%) |
| Settled cost | $0.062589 |
| Elapsed time | 76.7 minutes |

Pilot pass@1 / pass@2 / pass@4 were 94.4% / 95.2% / 96.0%; student completion tokens had a median of 111 and p99 of 240. Correctness is a diagnostic only: the raw branch does not filter on it.

### ✂️ Weight-Space Programming (exploratory)

An AI coding agent (Codex) inspected the model and tried two targeted weight edits. No gradients, no GPU, no paid API calls.

| Configuration | Calibration accuracy (50 training questions) |
|---|:---:|
| C0 · original model | 8% (4/50) |
| C1 · targeted edit 1 | 6% (3/50) |
| C2 · targeted edit 2 | 2% (1/50) |

Edit 2 reduced repetition and truncation but lost correct answers, so the original model was kept. Small sample, no random-edit control, no validation or test claim, so this does not show that WSP fails in general.

### 🤖 Agentic solver–verifier (V6 and V6b)

The solver uses the frozen V2 checkpoint. Candidate 1 is greedy; up to four additional candidates are sampled at temperature 0.5 and top-p 0.95. V6 applies three checks, backed by a safe arithmetic evaluator:

| Check | Purpose |
|---|---|
| C1 — Arithmetic correctness | Reject arithmetic equalities the safe calculator identifies as incorrect; unsupported or absent equations do not establish correctness. |
| C2 — Answer support | Require the extracted numerical answer to occur in the preceding working. |
| C3 — Format and termination | Require a valid numerical answer declaration and natural completion. |

V6 accepts the first candidate that passes all three checks. If all five fail, it uses majority vote. V6b considers the complete shared candidate set, keeps C3 mandatory (484 of 500 candidates eligible), and passes C1/C2 outcomes as supporting evidence to one fixed GPT-6 Luna judge. The judge selects an eligible index or abstains; abstentions or invalid decisions trigger majority fallback. The verifier and judge receive no gold answers, and the judge cannot generate replacement solutions.

| Method | Mean candidates consumed | Mean student tokens consumed | Accuracy (95% Wilson CI) |
|---|---:|---:|---:|
| Greedy | 1.00 | 121.24 | 22% (15.00–31.07%) |
| Majority@5 | 5.00 | 538.65 | 22% (15.00–31.07%) |
| V6 | 2.30 | 284.65 | 19% (12.51–27.78%) |
| V6b | 5.00 | 538.65 | 27% (19.27–36.43%) |

All methods share 500 physically generated candidates and 53,865 student output tokens per completed V6 run. The reduced V6 consumption models conditional early stopping during replay. V6b processes the complete candidate stream and incurs additional external judge usage, reported above.

The rule verifier incorrectly accepted 203 candidates and rejected 14 correct candidates. Among the 12 questions V6 missed despite an available correct candidate, seven involved premature acceptance. V6b recovered eight of those 12 oracle-headroom points in aggregate, with 52% majority fallback. These outcomes show why candidate selection quality matters, while the exploratory sample and reused validation stream limit generalization.

---

## ⚙️ Training recipe

Shared by V2 and V3b.

| Setting | Value |
|---|---|
| Method | Full-parameter supervised fine-tuning |
| Learning rate | 2 × 10⁻⁵, AdamW, cosine schedule, 3% warmup |
| Epochs | Initial two-epoch reference; separate five-epoch selection study |
| Effective batch size | 32 |
| Max sequence length | 1,024 tokens |
| Weight decay / gradient clipping | 0.01 / 1.0 |
| Loss | Completion-only (question tokens masked) |
| Seed | 0 (single common seed) |
| Checkpoint selection | Best validation epoch; earlier epoch wins ties. V2 epoch 3; V3b epoch 1 |
| Hardware | Free Kaggle T4 GPUs, FP16 mixed precision |

> Token counts are **not** matched between the two data sources, and the sources differ in size. With one seed, seed-to-seed variation is reported as unavailable, not zero.

---

## 📏 Evaluation protocol

| Split | Questions | Use |
|---|:---:|---|
| Train | 6,973 | SFT data, teacher prompts, WSP calibration |
| Validation | 500 | Baseline and checkpoint selection; predeclared 100-question subset for agentic evaluation |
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

**Current outcome:** best point estimate (V2, +6.22 pp) is below +10 pp → 🔴 **not reached**.

<details>
<summary><b>Harness qualification details</b></summary>

<br>

- 100-question replay: outputs matched token for token (**100/100**).
- 500/500 gold conversions correct; 0/500 mutated wrong golds accepted.
- Historical harness acceptance suite: **697 tests passed**, none skipped.
- vLLM did not pass the separate engine substitution qualification (required agreement: 97/100). Hugging Face is the canonical engine.

</details>

---

## 🧹 Data and decontamination

| Source | Role |
|---|---|
| Human GSM8K solutions | V2 training data (6,973 producer rows) |
| GPT-6 Luna solutions | V3b training data (2,962 retained completions across 1,613 training problems) |

Training questions are screened against validation and test using five methods: normalized exact match, MinHash Jaccard similarity, shared eight-word sequences, number-masked matching, and embedding similarity (`all-MiniLM-L6-v2`).

| Decontamination result | Count |
|---|:---:|
| Original human training questions | 6,973 |
| Flagged pairs | 144 (104 test-related, 40 validation-related) |
| Excluded | 105 (89 unresolved test flags, 16 approved validation removals) |
| Remaining after contamination exclusions | 6,868 |
| Human completion-length exclusions | 53 |
| Final human SFT pool | 6,815 |

All unresolved test flags are excluded conservatively. See the [human pool card](reports/pools/human_card.md) and [raw teacher pool card](reports/pools/qwen3_card.md) for the final inventories.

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
├── app/           Streamlit presentation interface
├── docs/          Methodology and reproducibility
└── envs/          Pinned research environments
```

Evidence files: `results/baselines_val.md` · `reports/teacher_pilot.md` · `reports/wsp_report.md`

---

## 🖥️ Streamlit demo

Install and run from the repository root:

```sh
python -m venv .venv
# Activate the virtual environment for your operating system.
python -m pip install -e ".[demo,dev,plots]"
python -m streamlit run app/app.py --server.address 127.0.0.1
```

Restore approved weights under `checkpoints/base-submission`,
`checkpoints/V2/study/epoch-3` and `checkpoints/V3b/study/epoch-1`.
Use a full clone with the preserved freeze tags. The app verifies the frozen
V2 checkpoint and tokenizer hashes. The four tabs provide standard solving,
model comparison, agentic verification and aggregate research results.

V6 runs locally on CPU using the frozen V2 weights in float32. It preserves
the original prompts and C1–C3 rules, with up to five candidates. CPU outputs
can differ from the qualified FP16 Tesla T4 experiment. V6b requires C3 and
uses GPT-6 Luna to select an existing candidate or abstain, with majority
fallback on abstention, invalid output or connection failure.

Place `OPENAI_API_KEY` in the server environment or an ignored local `.env`
for optional V6b judging. The key stays server-side. Selecting the semantic
judge sends the entered question and eligible candidates to OpenAI and incurs
API charges. Gold answers are never supplied to the judge.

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

The verifier extension has completed exploratory validation. Other extensions below remain future work.

| # | Extension | What we will do |
|:---:|---|---|
| 1 | **OpenMathInstruct-2 distillation** | Train the same student on NVIDIA's pre-generated solutions (written by Llama-3.1-405B-Instruct), selecting GSM8K-source examples, and compare with the Luna-trained model. Evaluate accuracy, retained examples, training tokens and generation cost. |
| 2 | **Verified distillation** | Filter incorrect answers and inconsistent reasoning, deduplicate and balance, then compare raw vs verified pools at matched completion-token budgets. |
| 3 | **Verifier agent** | Completed as exploratory V6/V6b validation, reported above. Future work could test generalization to new validation data after separate approval. |
| 4 | **NF4 quantization** | Quantize the best checkpoint with bitsandbytes NF4 and compare with 16-bit on accuracy, model size, peak GPU memory, tokens/s and median/p95 latency (200 fixed validation prompts, batch sizes 1 and 16, 3 repetitions). |

---

## ⚠️ Limitations

- A 360M student has far less capacity than its teacher, so even good solutions may transfer poorly.
- A single seed limits uncertainty claims. Checkpoints were selected from a five-epoch validation study; paired held-out intervals are not yet computed.
- V2 and V3b differ in data source, size, solution style and token counts, so the V3b vs V2 gap cannot be attributed to teacher quality alone.
- A correct final answer does not guarantee valid reasoning, and raw teacher data is unfiltered.
- WSP was tested on only 50 training questions, with no random-edit control.
- V6 and V6b used one shared 100-question validation subset and one seed. The rule-based verifier lowered accuracy; the hybrid judge improved the point estimate, but its post-hoc feasibility result requires independent validation. The V6b comparison against greedy has a paired interval including zero.
- Results cover GSM8K only.

---

## 📚 References

- Student model: [HuggingFaceTB/SmolLM2-360M-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct)
- Project source: [TinyMath GitHub repository](https://github.com/rayyan-merchant/smollm2-math-distillation)
- Checkpoints: [Hugging Face model artifacts](https://huggingface.co/tinymath-research/tinymath-checkpoints)
- Data artifacts: [Hugging Face data repository](https://huggingface.co/datasets/tinymath-research/tinymath-data)
- Benchmark: GSM8K
- Teacher: OpenAI GPT-6 Luna
- WSP inspiration: *Sparks of Weight-Space Programming* — <https://rikiyat.github.io/blog/weight-space-programming/>
- Future data source: NVIDIA OpenMathInstruct-2

<div align="center"><sub>Better mathematical supervision and agentic verification. The same small student model.</sub></div>

<a id="report"></a>

