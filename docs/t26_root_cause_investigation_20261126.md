# T2.6 investigation and proposed resolution

Rija · 26 November 2026 · branch `rija/T2.6-root-cause-audit`

**Exploratory CPU investigation, not a formal acceptance run.** Machine-readable
final audit: `results/runs/t26-forensic-audit-20261126-v4.json`; source inventory:
`t26-forensic-inputs-20261126.json`. Historical reports and production behavior
are preserved. The original 100 validation questions are exposed diagnostics.

## 1. Executive summary

T2.6 has several distinct problems. The original prompt requests a boxed result,
but most outputs use an unsupported declaration; the corrected strict scorer
therefore gives **0/100 matching valid pairs**. A separate conservative experimental
extractor recovers **55/100 HF** and **58/100 vLLM** numerical declarations. It finds
**50 matching pairs out of 100**, or **50/54 = 92.59% conditional on both being
valid**. Conditional agreement is not the formal metric. Recovered mathematical
accuracy is **5/100 HF** and **6/100 vLLM**, under the unchanged correctness comparator.
This does not estimate every hidden mathematical answer or establish extraction precision.

Study 01 independently confirms fixed-condition HF replay **100/100**, vLLM replay
**92/100**, and cross-engine token identity **83/100**. Both engines change some
outputs when batching or order changes. The underlying numerical/runtime mechanism
is unproven. Fixing replay alone cannot fix absent readable answers.

Recommend a reviewed architecture amendment: **HF as canonical student evaluator,
a validated extraction policy, and a separate vLLM substitution/engineering
qualification**. Retain the original 97/100 rule until both humans approve a
replacement; do not lower it quietly. In parallel, approve one simple natural-language
format pilot and isolate its effect with the existing scorer. Avoid an open-ended
kernel investigation as a prerequisite to measuring a weak model.

Completed: saved-output audit, isolated extractor and adversarial tests, validation
correctness replay, independent Study 01 count verification, synthetic pilot
planning/analysis safeguards, installed-source capture tool, and this runbook.
Not completed: human extraction labels, real pilot, installed T4 source/accessor
verification, Study 02, fresh formal acceptance or governance adoption.

## 2. Verified current state

The checkout incorporates main through `441f42d` (including ownership migration
`18351e6` and the merged license/checker PRs). Active leads are Rayyan and Rija.
Rija owns evaluation/inference/analysis; Rayyan owns data/teacher/training/environment
files and shared utilities. No retired-role sign-offs are inferred.

`check_ready.py T2.6` reports BLOCKED by BL-0007. Its task state is partial and still
quotes the historical 1/100 result. The separate correction records 0/100: a shared
literal `answer` must not count as a valid numeric match. Preserve that history;
no state/blocker edits, gate signature or HO-07 publication were made here. T2.7
and official baselines remain gated. PR merge status alone cannot satisfy them.

Evidence verified from bytes, rather than assumed from prior messages:

| Artifact | Binding / result |
|---|---|
| Original HF predictions | SHA256 `cc5fd9fb528a74f35c1c9cf844383a71351716a0af02620aa2693c3a8d74a0c7`, 100 rows |
| Original vLLM predictions | SHA256 `0531e930697efb71220fc91b20f8131e5062f73664e078130beb5a12e5c460e6`, 100 rows |
| Study 01 | Eight 100-row arms; actual input/output token hashes verified against sealed plan |
| Locked validation | `gsm8k_val.jsonl`, 500 rows, SHA256 `5f81808f2b2e8e4a2761791630137555dd6961354e2adea36e535ea16005ca4b` |
| Student/tokenizer | SmolLM2-360M-Instruct, revision `a10cc1512eabd3dde888204e902eca88bddb4951` |
| Original semantic request | `04363b2cbbdbe12c243b665a89d9b9b53015634366bc2245de9e796b44a88bb0` |
| Study 01 sealed plan bytes | `e2c7a190a890d3ff892c0c68335413be6c9aa7cf862666291d625df892fae917` |

The auditor checks prediction hashes, unique/aligned validation IDs, prompt hashes,
token counts and token hashes where actually recorded. It verifies sources again
after analysis. Original predictions contain text/counts, not generated token IDs;
exact original token identity cannot be reconstructed by re-tokenizing text.
A separate prompt-binding check confirms that all 100 saved request questions match their locked validation IDs and exact original template; its receipt is `results/runs/t26-prompt-validation-binding-20261126.json`. Only validation gold was read for this investigation. No final/test evaluation ran.

## 3. Causes confirmed by evidence

**Prompt/output/extractor contract mismatch:** original zero-shot requests
`\boxed{answer}`. Production extraction prefers the last complete box, otherwise
an explicit `(The) final answer is` marker. It does not recognize `Final numerical
answer:` or `Answer:`. The literal unsupported label appears in 73 HF and 75 vLLM
outputs. That is label occurrence, not a claim that every such line is an unambiguous
number. Seven outputs per original engine contain a placeholder declaration.

**Historical counting defect:** nonempty extraction was insufficient; `answer`
is not numeric. Corrected engine agreement applies the production numeric grammar
before normalized-string equality. Missing/missing never matches. Legacy
`format_failure` measures absent/empty extraction and can label a nonnumeric
placeholder as present. Report strict numerical validity separately.

**Observed replay failure and batch/order sensitivity:** the token-bearing Study
01 outputs reproduce the registered comparisons below. These establish behavior
under those sessions, not its kernel-level cause.

**Low measurable mathematical accuracy persists after broader extraction:** 5 and
6 correct answers remain small counts. Broader extraction alone does not demonstrate
a useful math model, although the harness must be able to measure that baseline.
A numerically wrong extracted answer is not automatically an extraction false positive.

**Truncation is not the sole explanation:** original HF has 9 length finishes and
vLLM 8; format rejection affects all 100 numerical extractions in each. Raising the
length cap alone cannot explain the many non-truncated declaration failures.

## 4. Hypotheses not established

LaTeX instruction difficulty and copying the literal placeholder plausibly affect
this 360M model, but no approved paired prompt experiment has demonstrated their
causal effects. Natural language may improve compliance; it might also change
reasoning/correctness and needs the harm guard.

Scheduling/process mode, fp16 arithmetic, batch-dependent kernels, library-version
differences, attention choice, graph execution, caching and near-tied greedy logits
are candidates, not established causes. Matching requested temperature/seed is
insufficient evidence of matched effective behavior. No logits were recorded.
No conclusion here assigns fault to a particular backend or library release.

## 5. CPU-only extraction audit

All 1,000 saved completions were classified: the original two files plus eight
Study 01 arms. The per-output packet preserves raw output, its hash, extraction,
errors, overlapping flags and validation correctness locally. Raw text, references
and per-ID answers are outside Git:
`/private/tmp/t26-forensics-20261126-v4/per_output.jsonl` and `human_review.csv`.
The committed aggregate records their hashes and counts. A durable private copy was also saved outside Git (section 15); no upload was performed.

Original-output numerical results:

| Measure | HF | vLLM |
|---|---:|---:|
| Approved valid numeric extraction | 0/100 | 0/100 |
| Experimental valid numeric extraction | 55/100 | 58/100 |
| Experimental coverage Wilson 95% | 45.24–64.39% | 48.21–67.20% |
| Approved correctness | 0/100 | 0/100 |
| Experimental correctness | 5/100 | 6/100 |
| Experimental correctness Wilson 95% | 2.15–11.18% | 2.78–12.48% |
| Original length finishes | 9 | 8 |
| Legacy marker-based format failures | 99 | 98 |
| Strict numeric format failures | 100 | 100 |

Pair denominators must remain explicit:

| Metric on original 100 | Result |
|---|---:|
| Original strict matching valid normalized strings | 0/100 |
| Experimental matching valid normalized strings | 50/100 |
| Both experimental extractions valid | 54/100 |
| Matching conditional on both valid | 50/54 = 92.59%, Wilson 82.45–97.08% |
| Experimental numeric-equivalence matches | 50/100 |
| Identical raw text | 83/100 |
| Exact original generated-token matches | Unknown; IDs were not recorded |

The conditional interval crossing 97% is not a pass: the gate uses all 100 and
counts only matching valid answers. Even perfect agreement among these currently
co-extractable answers would yield at most 54/100 with this extractor.

The exclusive classification totals are:

| Primary category | HF | vLLM |
|---|---:|---:|
| Valid boxed numerical answer | 0 | 0 |
| Valid recognized final statement | 0 | 0 |
| Explicit unsupported declaration recovered experimentally | 55 | 58 |
| Nonnumeric placeholder | 7 | 7 |
| Malformed/incomplete LaTeX | 0 | 0 |
| Confirmed conflicting numerical declarations | 0 | 0 |
| Missing explicit final declaration | 13 | 12 |
| Truncation as primary failure | 7 | 6 |
| Other extraction failure / ambiguity | 18 | 17 |

Overlapping flags supplement that priority ordering: missing declaration 20/18;
truncation 9/8; multiple quantities in one declaration 12/9. Multiple quantities
are **not proven conflicting final answers**: e.g. a synthetic declaration mentioning
15 books and 675 minutes is refused, because the rule cannot choose a quantity
without interpretation. These require review. Zero malformed-primary cases in this
sample does not mean malformed handling is unnecessary; tests exercise it.

False-positive/false-negative **rates are unmeasured**. The 55/58 newly recovered
answers require independent extraction labels; they are not automatically proven
false negatives of the old policy. The CSV intentionally leaves human labels blank.
Humans should label explicitness/ambiguity and extraction correctness before seeing
gold, then separately assess reasoning and math. Review both accepted and rejected
outputs to avoid verification bias; report uncertain cases and inter-rater agreement.
Do not let gold decide which number to extract.

## 6. Experimental scorer results and safeguards

`experimental_extraction.py` is separate and imports only established normalization
and numeric-parsing helpers. Its public extractor accepts **text only**, never a
question or gold. It supports explicit boxes and answer declarations, numeric
integers/decimals/signs/fractions, commas/currency, and existing GSM8K percent
semantics (50% normalizes to 50, not 0.5). It never evaluates an arithmetic expression.

A complete single-number declaration can be embedded in prose after a recognized
label. It must contain exactly one complete numeric expression; several numbers,
leftover operators, code, conditional/qualified wording, malformed math/markup,
placeholders or inconsistent declarations cause refusal. Equivalent numeric
fractions in repeated declarations are accepted; different values are refused.
Fenced code is excluded. There is no last-number-from-reasoning fallback.

The parser is deliberately conservative and still needs independent review; natural
language can be ambiguous beyond regex rules. Unit tests cannot establish real-world
precision. A wrong mathematical result with a faithful extracted declaration is an
extraction success and a mathematical failure.

Preserved development checkpoints show why the final rule matters: v1 accepted only
literal payloads (16/16 original coverage); v2 permitted one-number explicit prose
(56/59). Adversarial hardening rejected additional qualified prose, giving final
55/58. v3 and v4 have the same numerical results; v4 corrects classification so a
multi-quantity declaration is not mislabeled as a proven contradiction. None is a
formal gate attempt or a search for the best threshold. Freeze any adopted grammar
before independent evaluation, retain every checkpoint and review new acceptances.
Production scorer, formal comparator and prompt registry remain unchanged.

## 7. Prompt-format pilot: prepared, not executed

No real pilot results or actual 48-question selection exist. Revision 2 was a draft,
not an approved/frozen protocol. Revision 3 separately proposes the user's exact
simple natural-language candidate, with no LaTeX or literal answer value. See
`results/runs/t26-format-pilot-proposal-01-r3-DRAFT.md` and its JSON plan. The old
proposal remains intact. The default system remains A; this does not adopt system B
or resolve D19.

CPU-tested helpers provide: deterministic complete-exclusion sampling on synthetic
IDs; paired counterbalanced blocks; native shared rendering with a synthetic
tokenizer; no-gold question-only render packets; aligned unchanged-scorer analysis;
Wilson validity/accuracy intervals; paired candidate-minus-control bootstrap
intervals for validity/correctness/truncation/token counts; hardware, correctness,
quality and human-review routing; quota arithmetic. These are not a GPU worker or
receipt/provenance certificate. Real tokenizer compatibility is still required.

Design retained: 48 eligible validation questions, seed 20261126, 12 blocks of 4,
alternating prompt order, HF then vLLM serial sessions, 192 completions at most,
98,304 generated tokens at most. First freeze a complete prior-exposure inventory;
exclude the original formal 100 and every prior model-probed validation item. If
fewer than 48 remain, stop for a human decision. No replacement from train/test.

Keep the original scorer primary so prompt effects are isolated. Separately score
both prompt arms experimentally for a descriptive 2×2 prompt/extractor comparison;
re-scoring costs CPU, not more generations. Measure valid answers, accuracy, matching
valid pairs, truncation, token counts, placeholders, numeric answer concentration,
repetition and human reasoning quality. Automated placeholders/concentration are
screens, not a substitute for reviewing all 96 candidate completions.

Harm stop: if the paired correctness CI upper bound is below zero in either engine,
stop for review. Upper bound equal to zero does not trigger, and non-trigger does
not establish noninferiority. Hardware mismatch/deviation excludes the cross-engine
count from readiness; report it as confounded. Preserve the draft's 47/48 candidate
review screen; it does not replace formal 97/100. Even a fully favorable pilot
requires human review, adoption approval and a separately authorized formal check.

## 8. Inference reproducibility findings

Independent CPU replay of saved token arrays:

| Study 01 comparison | Exact tokens /100 | Experimental numeric matches /100 | Both valid |
|---|---:|---:|---:|
| HF identical-request replay D_H | 100 | 55 | 55 |
| vLLM identical-request replay D_V | 92 | 55 | 55 |
| HF batch 4 versus 1 B_H | 84 | 48 | 52 |
| vLLM batch 4 versus 1 B_V | 93 | 55 | 56 |
| HF original versus shuffled order O_H | 87 | 48 | 52 |
| vLLM original versus shuffled order O_V | 85 | 53 | 53 |
| HF versus vLLM reference X | 83 | 49 | 54 |

Strict approved numeric matches are zero throughout. Token comparison removes
exactly one declared terminal EOS 2 symmetrically. Numeric replay counts do not
replace token replay and have different valid-answer support. Study 01 reference
cross-engine experimental count 49 differs from original-prediction count 50;
these are different saved outputs, not contradictory analyses.

Run-level experimental coverage/correctness/truncation:

| Arm | Valid /100 | Correct /100 | Length finishes |
|---|---:|---:|---:|
| H0 / H1 / H2 | 55 each | 5 each | 9 each |
| H3 | 54 | 5 | 9 |
| V0 | 58 | 6 | 7 |
| V1 / V2 | 56 each | 5 each | 8 each |
| V3 | 55 | 5 | 8 |

Study 01 worker wall times including setup were 1,869.7525 s HF and 716.1160 s
vLLM. These are not matched inference-throughput or quota measurements. Do not
turn them into a speedup claim. No compute was spent on new inference here.

Both recorded Tesla T4, capability 7.5, Python 3.13.16, CUDA 13.2. HF used Torch
2.15.0+cu132 / Transformers 5.22.2 / NumPy 2.5.4; vLLM 0.33.0 used Torch
2.14.0+cu132 / Transformers 5.20.2 / NumPy 2.4.6. Tokenizers 0.23.3 matched.
The model generation-config file hashes match, but that file is not a resolved
per-call settings receipt. Pinned model revision and native actual input IDs are
strong evidence of input identity; full loaded-weight byte hashes were not newly
captured and should be added to future provenance.

| Field | Source/request evidence | Actual-runtime evidence / remaining gap |
|---|---|---|
| Model/tokenizer revisions and template | Pinned revision, rendered hashes | Study 01 actual input IDs verified; loaded weight-shard hashes still needed |
| Precision | HF/vLLM request float16 | Actual parameter/cache/compute dtype/backend not fully observed |
| Greedy/beam/sampling | HF do_sample=False, beams=1; vLLM temperature=0, n=1, seed=0 | Full resolved config, penalties, processors and stops absent |
| Length/stops | max512, EOS-only intent; HF EOS from model/tokenizer; vLLM ignore_eos=False | Actual output counts/finish reasons captured; resolved EOS/stop list not captured |
| Batch/order | Registered batch4, batch1, shuffled arms | IDs/order, actual unpadded inputs, HF padding metadata and generated IDs captured |
| CUDA/GPU/libraries | Receipts and environment locks | Recorded T4/capability/driver/versions; not a kernel execution trace |
| Multiprocessing | spawn retained for CUDA subprocesses | Effective engine-core mode unobserved; spawn and V1 mode are different controls |
| Attention, graphs, prefix caching, scheduling | Mostly auto/default; no reviewed explicit intervention | Effective selected values require runtime capture |
| Tensor parallelism | vLLM requests1 | Actual initialized topology not independently captured |
| Quantization/speculation | No explicit quantized/speculative variant requested | Resolved initialized settings need affirmative evidence or explicit unobserved label |

The [vLLM 0.33.0 reproducibility guide](https://docs.vllm.ai/en/v0.33.0/usage/reproducibility/)
identifies disabling V1 multiprocessing for offline deterministic scheduling; it
also limits reproducibility claims and notes caller RNG effects. This motivates
Study 02, not a promise of stability. Keep spawn where subprocesses are used.
[Batch-invariance hardware requirements](https://docs.vllm.ai/en/stable/features/batch_invariance/)
exclude our T4's capability 7.5 from the documented NVIDIA >=8.0 path.

Source review supports three candidate read-only observation points:
[engine-core client type](https://github.com/vllm-project/vllm/blob/v0.33.0/vllm/v1/engine/core_client.py),
[returned post-update sampling request](https://github.com/vllm-project/vllm/blob/v0.33.0/vllm/v1/engine/input_processor.py),
and [HF resolved decoding dispatch](https://github.com/huggingface/transformers/blob/v5.22.2/src/transformers/generation/utils.py).
Capture InprocClient/SyncMPClient from initialized offline state, not just a flag;
returned EngineCoreRequest.sampling_params after updates, not caller SamplingParams;
and decoding-time HF config/processors/stopping criteria, not model.generation_config.
Installed hashes and actual accessors are still unverified. The new no-import source
capture tool records that neither inference package is installed in this local CPU
interpreter; it does not substitute upstream hashes or install a serving stack.

Keep Study 02's mode1/mode0/HF six-arm protocol separate. Batch1/fixed order and
max_num_seqs=1 would be a subsequent approved one-factor control, not an undeclared
extra arm. Then explicit parity if observed settings warrant it. Only if needed
consider eager/graphs, caching, compatible attention or supported version alignment.
Do not force conflicting package versions into the two existing environments.
Only after these controls justify further work compare logits at a shared preceding
token context; different generated contexts cannot identify an initial numerical cause.

## 9. Gate A assessment

The present requirement is the intersection:

`P(valid HF AND valid vLLM AND same normalized answer)`.

It combines instruction-following, extraction policy and engine substitution. Its
count cannot exceed either engine's valid-answer count. At zero strict coverage,
even identical engine outputs cannot pass. Conversely, two engines can agree on a
wrong or constant number. Neither token agreement nor numeric agreement measures
mathematical competence without correctness and quality checks.

Keep this criterion when qualifying vLLM to substitute in an HF-based protocol;
it is not scientifically necessary as the only route to establishing that a scorer
and canonical evaluation pipeline correctly measure a weak baseline. A versioned
HF protocol can report zero accuracy and high format failure honestly, then measure
improvement from data and methods. This is an architectural recommendation, not
permission to ignore the current dependency graph. Gate A remains blocked today.

Proposed replacement suite, for both humans to ratify before implementation:
scorer unit/adversarial/regression checks; 100% scoring of converted validation gold;
0% scoring of digit-mutated answers; invalid-answer rejection; native prompt golden
and input-token checks; test-lock protections; fixed-condition canonical replay;
end-to-end metric/provenance verification; and required observed/explicitly
unobserved runtime fields with no silent default assumptions. Model-format and
cross-engine metrics remain visible. Do not demand high model accuracy to prove
that the harness can measure low model accuracy.

## 10. Resolution alternatives

| Option | Scientific/baseline effect | Complexity and compute | Failure addressed / limitations | Approval needed |
|---|---|---|---|---|
| A Original scorer + simpler prompt | Clean paired prompt effect; creates a revised baseline configuration, retain original | Low-medium; paired pilot plus formal confirmation GPU | Targets compliance; may hurt accuracy, does not ensure replay/parity | Exact prompt/protocol, downstream alignment, FREEZE/LAUNCH |
| B Experimental scorer + original prompt | No new generation; exposes declarations already present; changes measurement policy | Medium validation/human review, CPU validation now; independent acceptance later | Recovers 55/58, only 50 matches; cannot alone pass current 97 | Both leads approve grammar/normalization/versioning before production |
| C Both, measured separately | 2×2 analysis separates extraction gain from prompt gain; original outputs retained | Medium; same paired generations as A, extra CPU rescoring | Best coverage candidate, still needs correctness/replay checks | Both prompt and scorer amendments; predeclared primary scorer |
| D Stabilize vLLM, retain old gate | Retains current spec and supports interchangeable engine use | Medium-high, bounded diagnostic GPU then formal; can grow indefinitely | Addresses replay, cannot by itself repair missing answers; weak format still blocks | Study 02 review, source/accessors, FREEZE/LAUNCH and any later arms |
| E Canonical HF + separate vLLM qualification | Consistent core comparisons; honest weak baseline; engine choice must be frozen and reported | Medium governance/integration, avoids mandatory open-ended parity work; canonical GPU checks still required | Separates harness validity from substitution; HF 100/100 replay is conditional, not universal determinism | Both active leads change gate/tasks/methodology; no adoption yet |
| F Constrained decoding as separate config | Can impose grammar, changes decoding distribution and baseline; not zero-shot-original evidence | Medium-high backend/grammar compatibility and accuracy study | Helps syntax, not reasoning; may force nonsense/constant answers | Explicit separate method/config and supported hardware tests |

Preferred combination: E as the architecture, B only after independent validation,
and A as one bounded diagnostic. If both remedies are adopted, use C's separate
measurement rather than silently attributing every gain to prompting. Do not spend
remaining core-research time on Priority C internals unless a necessary decision
cannot be made with the cheaper controls. F stays optional and separately named.

## 11. Recommended architecture

One frozen HF student evaluation path for V0 zero/five-shot, V1, V2, V3a/b, V4a/b
and V6 comparisons. Fix default system, renderer, checkpoint/tokenizer revisions,
scorer version, decoding, dtype, batching, order and environment per protocol. HF
batch/order sensitivity means these are part of the measurement, not scheduling
freedoms. Keep identical paired support and the registered model/seed-selection rules.

Q compares one explicitly declared 4-bit backend with its own 16-bit checkpoint
under matched prompts/scoring/hardware/settings. A compatible Transformers backend
is feasible in principle: [official bitsandbytes documentation](https://huggingface.co/docs/transformers/main/en/quantization/bitsandbytes)
describes NF4/FP4 support and Transformers loading. This is not installed-stack
qualification: its documented CUDA range stops at 13.0 while these receipts report
13.2, so do not assume the current stack works. Rayyan reviews dependencies; Rija
qualifies actual model/backend/hardware. No Q implementation or format choice is
made here, and HO-18/Gate D restrictions remain.

Retain vLLM for Qwen3 teacher generation under its separate template, sampling,
correctness and data constraints. A student replay failure does not invalidate a
different teacher run automatically, and teacher stochastic generation does not
require cross-engine token equality. It still needs complete provenance and an
approved repeatability/sampling protocol.

Maintain a separate HF-vLLM benchmark for tokens, numeric answers, accuracy,
format, replay, batching/order, throughput, latency and memory. Freeze warmup/timing
boundaries and matched work/hardware before measuring performance. Preserve 97/100
as a proposed substitution qualification, not a redefined numerical score. Until
qualified, no engine switch inside primary model comparisons.

## 12. Exact files/components requiring changes

Completed only in Rija/shared paths:

- `src/tinymath/eval/experimental_extraction.py`: isolated proposed grammar/classifier.
- `src/tinymath/eval/extraction_forensics.py`: hash-bound saved-validation auditor.
- `src/tinymath/eval/format_pilot.py`: pure planning/rendering/analysis and synthetic CLI.
- `src/tinymath/eval/runtime_source_audit.py`: installed-file discovery without engine imports.
- `tests/test_scorer.py`, `tests/test_evaluator.py`: additive CPU checks.
- `results/runs/t26-forensic-*20261126*`, revision 3 pilot drafts, source/fixture/test receipts,
  this document and `progress/rija.md`: review evidence, no raw private output.

Conditional future implementation, **not changed here**:

| Component / exact path | Owner / action if humans approve |
|---|---|
| `src/tinymath/eval/scorer.py`, `engine_agreement.py`, `evaluator.py`, `final_eval.py` | Rija: adopt/version reviewed extraction and distinguish validity/accuracy/legacy format fields |
| `src/tinymath/eval/generation.py` | Rija: isolated reviewed effective-config capture and canonical settings; preserve Study 01 source snapshot |
| `src/tinymath/eval/prompts.py`, `configs/prompts.yaml`, `tests/golden_prompts.txt`, `scripts/make_golden.py` | Rija: approved user-template change and regenerated pinned goldens; system policy remains separately governed |
| `configs/eval/*`, `scripts/check_engine_agreement.py`, `scripts/run_baselines_val.py`, `scripts/run_eval.py` | Rija: versioned baseline/protocol binding and separate engine qualification |
| `scripts/gate_a.py`, `reports/gate_a.json` | Rija-owned targets: currently not implemented in this checkout; implement only against approved gate spec, not assumed existing runner |
| `src/tinymath/agent/verifier.py`, `src/tinymath/agent/loop.py` and future V6 code | Rija-owned targets: audit only actual existing consumers; do not add gold inputs or automatic answer repair to baseline |
| `src/tinymath/quant/*`, `configs/quant/*`, `scripts/run_quant.py` | Rija: future Q qualification, not currently a completed benchmark |
| `tasks.yaml`, `TASKS.md`, `CLAUDE.md`, `DECISIONS.md`, `COORDINATION.md`, `agents/RIJA.md`, `handoffs/registry.yaml`, `gates/gates.yaml` | Human governance PR approved by both leads; update actual criteria/dependencies consistently if E is adopted |
| `state/tasks/T2.6.yaml`, T2.7 state, `blockers/BL-0007.md`, future HO-07 and gate state | Coordination scripts only after approved criteria/evidence and authorized human actions; never manual completion |
| `envs/*`, `configs/revisions.yaml`, `src/tinymath/utils/tokens.py` | Rayyan: reviewed stack/tokenizer/capture dependencies and alignment; do not edit on his behalf |
| `src/tinymath/teacher/*`, `configs/teacher.yaml`, `src/tinymath/data/hygiene.py`, `verify.py`, `gsm8k_convert.py`, `src/tinymath/train/*`, `configs/train/*` | Rayyan: shared prompt/extraction policy audit and impact approval; locked data require their own authorized lifecycle |

Some paths are planned targets rather than existing files. Do not mistake a table
entry for implementation evidence. Scoring changes can reach more than eval via
imports; consumer checks and owner review precede adoption.

## 13. Downstream dependencies and impact

HO-07 remains unpublished and blocks relevant teacher/pool/training consumers.
No proposed canonical-engine change removes HO-01/03/04/06, license review,
decontamination, Gate C, pool freezes, budget matching, D19, freeze or final-lock
requirements. Rayyan can continue independently ready or fixture-authorized work.
HO-03 test protection and HO-06 locked data bytes are unchanged.

A user-template change affects teacher prompts (D11), human solution conversion,
training rendering, token lengths/budgets and evaluation goldens. Decide how core
training examples and teacher requests align with the adopted user prompt before
generation/training; do not silently mix protocols. The teacher's own chat template
and thinking setting remain separate. An extractor change can alter data hygiene,
answer verification and pool membership. Rayyan must assess affected acceptance
before freezing; do not reinterpret frozen pools in place.

V0 reference selection D1, system ablation D3/D19, primary paired comparisons,
V6 controls and Q's 16-bit comparison need a consistent final evaluation policy.
Recompute validation baseline selection under the adopted policy before training
selection; preserve old results under old configuration IDs. Never tune acceptance
on test gold or treat the exposed 100 as independent confirmation. A live handoff
whose bytes change requires its normal revoke/reissue process; HO-07 is not live.

Suggested message for Rija to send Rayyan (not sent):

> CPU audit confirms strict agreement 0/100, experimental coverage 55/58,
> 50/100 matching pairs, and 5%/6% extracted-answer accuracy. Please review the
> isolated extractor and revision 3 natural-language pilot, supply installed
> stack source hashes and quota accounting, and decide with me whether HF becomes
> canonical with vLLM qualification separate. No governance or GPU changes have
> been made; HO-07 stays blocked.

## 14. Required decisions and approvals

1. Both active humans choose the resolution, especially any canonical-engine or
   gate/dependency amendment. Preserve current 97/100 until their governance PR lands.
2. Independently label extractor accept/reject cases and approve exact grammar,
   normalization, conflicts and comparison rules before production adoption.
3. Approve revision 3 candidate and diagnostic protocol exception; complete the
   exclusion inventory and approve independent development support. No real IDs
   were selected here.
4. Review installed source hashes, observer accessors and complete capture map.
   Source-only review is insufficient; Study 02's observer scope remains under review.
5. Confirm free quota/accounting for the whole pilot-plus-formal chain; resolve
   the provisional 600-second shortfall without unapproved cuts or hardware changes.
6. Review CPU/source artifacts, finish the real worker and freeze exact source,
   request and protocol. A separate LAUNCH is required afterward.
7. Define acceptance support before results. Preserve the original formal 100;
   explicitly approve an independent confirmation sample if required, because
   the original 100 have already been repeatedly exposed.

No further permission is needed for the completed CPU diagnostics: the attached
request authorized them. These pending decisions concern methodology and GPU work.

## 15. Experiments, validation and exact commands

Completed validation:

| Check | Result |
|---|---|
| Full CPU suite | 910 passed, 16 skipped; run before the final installed-source helper and quality screen were added |
| Final focused extractor/pilot/source checks | 99 passed, 265 deselected, including the final source helper and quality screen |
| Scorer/evaluator/stats/prompts/test-lock scope | 525 passed, 11 skipped, before the final source helper |
| Explicit real-validation scorer acceptance | 2 passed: all 500 converted gold solutions accepted; all 500 digit mutations rejected |
| Scoped Ruff | Passed on changed modules/tests |
| Saved-output audit | 1,000 rows, ten input hashes, all seven Study 01 counts reproduced |

The full-suite skips are intentional opt-ins/private-artifact checks: eight real
pinned-tokenizer checks, two real-validation acceptance checks (subsequently run
explicitly), one real split-builder acceptance, one locked-exemplar check, and four
private parameter/template/review-packet checks. They are not evidence of GPU
acceptance. Scorer validation is distinct from model accuracy.

Run CPU commands from repository root. The local interpreter is Python 3.12;
Math-Verify 0.9.0 and SymPy 1.14.0 match the recorded versions, but the GPU runtime
was Python 3.13. Use fresh paths: the CLIs refuse overwrites.

```sh
export PYTHONPATH="src:/private/tmp/t26-forensic-deps"
export PYTHONDONTWRITEBYTECODE=1
/Library/Frameworks/Python.framework/Versions/3.12/bin/python3 -m tinymath.eval.extraction_forensics \
  --manifest results/runs/t26-forensic-inputs-20261126.json \
  --private-out /private/tmp/t26-forensics-review-copy \
  --report /private/tmp/t26-forensic-review-copy.json
/Library/Frameworks/Python.framework/Versions/3.12/bin/python3 -m tinymath.eval.format_pilot \
  --fixture-out /private/tmp/t26-pilot-fixture-review.json
/Library/Frameworks/Python.framework/Versions/3.12/bin/python3 -m pytest \
  tests/test_scorer.py tests/test_evaluator.py tests/test_stats.py \
  tests/test_prompts.py tests/test_no_test_access.py -q
TINYMATH_SCORER_ACCEPTANCE=1 /Library/Frameworks/Python.framework/Versions/3.12/bin/python3 \
  -m pytest tests/test_scorer.py -q -k real_validation_acceptance
```

Only validation is accessed by the opt-in scorer checks, after usable HO-06
verification. Do not set `TINYMATH_FINAL`.

A durable private copy of all ten input prediction files, sealed plan, Study 01
aggregate, review packet and an alternate input manifest is now at:
`/Users/syedarijaali/Desktop/tiny math/private-evidence/t26-20261126/`.
It has its own hash manifest; it is outside Git and was not uploaded. For replay
independent of the old temporary paths, pass its `durable-inputs.json` to the
forensic CLI. Locked validation must still be available in the repository.

In the existing locked inference environments, collect installed source before
model load. `HF_PYTHON` and `SERVE_PYTHON` must be set by Rayyan to actual interpreter
paths; these variables are not invented environment locations:

```sh
PYTHONPATH=src "$HF_PYTHON" -m tinymath.eval.runtime_source_audit \
  --stack hf --out /tmp/t26-installed-hf-source.json
PYTHONPATH=src "$SERVE_PYTHON" -m tinymath.eval.runtime_source_audit \
  --stack vllm --out /tmp/t26-installed-vllm-source.json
```

Exit 2 means missing/mismatched source. Capture full lock/versions and GPU receipt
separately. Compare installed bytes with reviewed upstream source and verify exact
observation points. Required observer fixtures must prove unchanged forwarded
arguments/tensors/masks, seed order, construction count and generation call count;
no extra RNG draws/generation; deterministic serialization; failure on missing
required fields; and a deliberate requested-versus-resolved mismatch. Those actual
hook fixtures remain pending source/accessor review; generic source-hashing tests
do not substitute for them.

GPU runbook, pending approvals and real-worker completion:

1. **Pilot first:** approve revision 3; complete exclusions; select 48 once; render
   and tokenize both variants with the pinned native template. Freeze source,
   request, model and lock hashes. GPU packets contain question text/tokens only,
   no gold. Confirm whole-chain quota, then request separate LAUNCH. Run serial HF
   then vLLM, one model each, 48 scheduled batch calls total, no automatic retries.
   Verify actual GPU names, counts/order, input/output hashes, token cap, finishes
   and provenance before local `format_pilot.analyze`. Review all 96 candidate
   outputs with the independent human reviewer.
2. **Study 02 only if useful:** separately approve/freeze its VMP1 reference/replay,
   VMP0 reference/replay and HF reference/replay, batch 4, fixed original 100.
   Set mode before any vLLM import; retain spawn. Worker caps are 1,800 + 1,800 +
   3,500 seconds; provisional quota reservation is 14,800 seconds. Its worker and
   observer hooks are not implemented. Do not repurpose Study 01's four-arm launcher.
3. **Next controls only if needed:** batch 1/fixed order and one active sequence
   need a new one-factor plan. They are not undeclared additions to Study 02.
   Later test graphs, cache or compatible backends only if earlier evidence warrants
   them. No unsupported T4 batch invariance or forced dependency alignment.
4. **Formal check:** retain the fixed original 100 if the approved policy requires
   it. A changed prompt/scorer needs newly approved source bindings; the old request
   cannot certify changed source. No new `prepare` sample and no acceptance from
   the development pilot. Any independent confirmation support needs approval first.

Existing formal CLI syntax, **not executed here**:

```sh
python3 scripts/coord/check_ready.py T2.6
# STOP on nonzero. Remaining commands require a separately authorized run under
# the approved contract and owner-provided locked interpreters/private paths.
PYTHONPATH=src "$HF_PYTHON" scripts/check_engine_agreement.py generate \
  --request "$FROZEN_REQUEST" --engine hf --out "$PRIVATE_RUN/hf"
PYTHONPATH=src "$SERVE_PYTHON" scripts/check_engine_agreement.py generate \
  --request "$FROZEN_REQUEST" --engine vllm --out "$PRIVATE_RUN/vllm"
PYTHONPATH=src "$HF_PYTHON" scripts/check_engine_agreement.py compare \
  --request "$FROZEN_REQUEST" --hf "$PRIVATE_RUN/hf" --vllm "$PRIVATE_RUN/vllm" \
  --out "$PRIVATE_RUN/agreement.json"
```

This existing CLI performs the original formal numeric check. It does not capture
the full new runtime schema. Finish the reviewed isolated worker before claiming
effective-configuration evidence. No pilot/Study 02 launch command is represented
as executable while those workers and freezes remain incomplete.

Resource arithmetic: pilot 14,600 + formal 7,600 = 22,200 seconds. Six hours gives
21,600; after the pilot, 7,000 remain, 600 short of the provisional formal reservation.
Adding Study 02 gives 37,000 seconds (10 h 16 m 40 s). These are proposed caps,
not measured runtime forecasts. Current actual quota and multiplier are unknown.
Record queue time separately from provider-charged GPU time.

## 16. Acceptance procedure proposed for resolution

Both humans first approve the exact methodology and any gate amendment. Keep
historical predictions/reports intact and assign revised configuration IDs.
Independently label accepted and rejected extraction cases; freeze grammar,
normalization, comparison and ambiguity rules before independent evaluation.
Gold cannot choose a declaration. Humans must predeclare the extraction precision/
recall acceptance rule; no new numerical target is silently invented here.

For canonical HF: scorer/prompt/token/test-lock/end-to-end checks pass; converted
validation gold scores 100%, digit mutations 0%; source/model/input/output bindings
verify; effective generation settings are captured. Freeze hardware/stack/batch/
order/seed. Proposed fixed-condition replay acceptance is 100/100 exact tokens,
with valid numeric replay and accuracy reported separately. Both humans must
approve that criterion. Old replay evidence cannot accept a changed configuration.
Weak format/accuracy remains a measured baseline outcome, not proof of harness failure.

For current T2.6 or proposed vLLM substitution qualification: at least 97/100
matching valid normalized answers, invalid pairs always failing, approved support,
correct receipt binding and a fresh formal run. A 50/54 conditional result, a token
match or a pilot 47/48 cannot pass. Decide independent confirmation before claiming
generalization from the exposed 100.

Pilot acceptance means valid paired source/sample/receipt evidence, all predeclared
metrics, the harm/hardware/quality guards and independent human review. Even its
best outcome is review only. No sequential prompt search or automatic retry.
Study 02 outcomes remain registered associations/inconclusive results, not gate passes.

Only after approved acceptance genuinely passes should coordination scripts record
completion and blocker resolution, followed by the authorized gate signature/tag
and human-published HO-07. This report supplies none of those human actions.

## 17. Limitations and unresolved blockers

Independent extraction labels and reasoning review remain absent, so FP/FN rates
are null. Conservative prose rules reject some valid answers and may still accept
misleading language. Synthetic tests do not prove natural-language precision.
Current accuracy is conditional on the experimental extraction and established
correctness comparator, not a semantic assessment of every reasoning trace.

Original token IDs/logits are absent. Study 01 has tokens but lacks complete effective
settings and loaded weight-shard hashes. Neither inference package is installed
in the local CPU interpreter. Upstream source compatibility and T4 runtime behavior
remain unverified. Hardware labels do not remove every session confounder; one
repeatable HF session does not establish batch/order invariance.

A preservation check against the older 70-file snapshot now finds 61 identical
files, the already-approved generation instrumentation difference, and eight
unavailable files from a separate earlier five-shot/V1 probe temporary directory.
They were not changed or removed by this investigation, but their absence prevents
claiming that all historical temporary artifacts are currently verified. The ten
prediction inputs used here match their sealed hashes and now have durable private
copies. Recover the earlier probe inventory before freezing development exclusions.

No real pilot, Study 02 or new formal inference ran. No actual development IDs
were selected or provider accounting confirmed. Production scorer, prompt,
threshold, gates, decisions and other-owner files remain unchanged. BL-0007 stays
open; T2.6 remains partial, Gate A blocked and HO-07 unpublished. The attached
request authorizes exploratory CPU work, not formal completion by assertion.

This is a local review branch. No remote publication, paid GPU, teacher/training
job or final/test evaluation was launched.
