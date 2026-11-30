# Baseline results, methodology and evaluation

Draft report sections grounded in completed T2.8 evidence. These sections report validation results only; trained-model, agentic, quantized and final-test comparisons remain pending. No human report-writing task or final gate is declared complete.

## Evaluation methodology

We evaluated HuggingFaceTB/SmolLM2-360M-Instruct, revision `a10cc1512eabd3dde888204e902eca88bddb4951`, on the same 500 locked GSM8K validation questions under four conditions: zero-shot with native system A, five-shot with system A, structured prompting (V1) with system A, and an auxiliary zero-shot ablation with mathematical system B. Five-shot used the five locked D5 training exemplars, converted by the accepted shared producer and rendered through the pinned native chat template. No validation gold or solutions entered generation.

The adopted D21 zero-shot prompt was the single revision-3 natural-language candidate. Its pilot selection followed a disclosed, jointly accepted AI-assisted review amendment; that correlated review is not independent human reasoning validation and did not demonstrate mathematical noninferiority. The unchanged legacy-v1 scorer remained primary. Explicit-numeric-v3 was descriptive only and did not select the reference or determine D19.

All four conditions used the same canonical HF protocol: Transformers 5.20.2, Torch 2.11.0+cu130, CUDA 13.0, FP16 weights, eager attention, greedy decoding, batch size four, seed zero reset before each generation call, left padding, fresh dynamic cache, EOS token 2 and a 512-token generation cap. Inference used CUDA0 on the allocated Tesla T4 hardware. Model/tokenizer file hashes, native input/output token IDs, attention masks, padding, resolved decoding settings and runtime provenance were retained. vLLM was not used for these student comparisons; the historically failed engine-substitution qualification remains separate.

Question order and batching were fixed across conditions. Each condition generated a 100-question reference prefix, its identical replay, then the remaining 400 reference outputs. The prefix was selected from the remaining 252 questions after excluding 248 recorded prior-exposure IDs, with human reconciliation at FREEZE. Within this paired study, the same prefix was used across conditions; it is not four independent question cohorts. All500 questions remained validation/development support, not an unseen final test.

The private bounded job generated 2,400 outputs in 600 batch calls using one model construction: 2,000 reference outputs and 400 replay outputs. Only the 500 reference outputs per condition entered accuracy, coverage and length denominators. Every condition passed 100/100 exact generated-token replay with matched actual inputs and effective settings. The returned worker/controller/source/runtime/prediction evidence was verified before local validation-gold access. Exact replay establishes fixed-condition repeatability, not mathematical competence.

We report accuracy with Wilson 95% intervals, valid numeric-answer coverage, numeric-format failure, legacy marker failure, truncation and output length separately. Numeric-format failure denotes failure to extract a valid numeric answer under the declared primary analysis; the legacy marker diagnostic is a separate measure and can differ. A weak answer remains measurable; there was no minimum accuracy or format threshold for harness acceptance. MATH-500 symbolic scoring remains unchanged, but no MATH-500 result is reported here.

## Validation baseline results

| Condition | Correct /500 | Accuracy, Wilson 95% | Numeric coverage | Numeric-format failure | Legacy marker failure | Truncation | Mean output tokens |
|---|---:|---|---:|---:|---:|---:|---:|
| V0 zero-shot A | 31 | 6.2% [4.40, 8.67] | 405/500 | 19.0% | 4.2% | 6.8% | 176.03 |
| V0 five-shot A | 48 | 9.6% [7.32, 12.50] | 447/500 | 10.6% | 3.0% | 2.8% | 109.31 |
| V1 structured A | 7 | 1.4% [0.68, 2.86] | 185/500 | 63.0% | 29.4% | 25.8% | 288.23 |
| Auxiliary V0 zero-shot B | 45 | 9.0% [6.79, 11.83] | 405/500 | 19.0% | 11.6% | 8.8% | 247.16 |

Under the predeclared D1 rule, five-shot A is the V0 reference: 48/500 correct (9.6%). This selection compares only zero-shot A and five-shot A; V1 does not redefine V0. The selected reference was chosen on validation, so its selection performance is not an independent held-out estimate. The historical model-card 7.43% five-shot result used different prompts/decoding; this is not a direct reproduction of that number.

V1 produced the lowest measured accuracy (1.4%), the highest numeric-format failure (63.0%) and the highest truncation (25.8%). These observations show the behavior of this exact model/prompt/scorer/token-cap combination. They do not isolate a causal change in underlying reasoning quality from formatting and truncation effects.

## System-prompt ablation and D19

System B achieved 45/500 correct (9.0%) versus 31/500 (6.2%) for zero-shot A. The paired B-minus-A difference was 2.8 percentage points; its 95% paired-bootstrap interval was [0.0, 5.6] points using 10,000 resamples and seed 0. Because the lower bound is not strictly positive, B did not meet the predeclared D19 adoption criterion. The jointly adopted decision retains native system A for core student configurations; B remains an auxiliary validation ablation. This is not evidence of equivalence or noninferiority. No baseline rerun or prompt/scorer change followed.

## Interpretation and limits

These baselines establish the validation reference and document substantial format/truncation limitations before training. They do not establish the target improvement from SFT/distillation, the effectiveness of verification/voting, quantization fidelity, final-test accuracy or generalization to MATH-500/parameterized tests. Those claims require the corresponding completed experiments and accepted gates. No absent result is imputed.

The original T2.6 failure is preserved. Canonical HF harness acceptance and student-engine interchangeability are distinct: successful HF replay does not satisfy the separate 97/100 HF-vLLM substitution requirement.

## Evidence

- [Baseline and ablation summary](../results/runs/t28-baselines-20261130/summary.json).
- [Baseline table](../results/baselines_val.md) and [system-prompt ablation](../results/system_prompt_ablation_val.md).
- [Worker receipt](../results/runs/t28-baselines-20261130/worker-receipt.json) and [wrapper receipt](../results/runs/t28-baselines-20261130/wrapper-receipt.json).
- Execution source `109c9222b60b4039794f4c0c04eedb114a51579c`; T2.8 results PR61; D19/HO08 adoption PR62.
- Four condition RunLogs in `results/runs/t28-hf-baselines-20261130-01_*.json`.

Summary-file SHA256: `1ab56092f83792485c75af4dff206331219614789f736f3562a27d1ad5024ad6`.
