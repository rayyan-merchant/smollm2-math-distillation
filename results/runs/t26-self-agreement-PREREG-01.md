# T2.6 self-agreement baseline — pre-registration 01

This document is inactive until Rija says **FREEZE**, the separate local commits
are recorded, and Rija subsequently says **LAUNCH**. It registers diagnostics,
not a rerun of formal T2.6. BL-0007 stays open, the 97/100 gate is unchanged, and
Gate A / HO-07 remain blocked regardless of these diagnostic outcomes.

## Purpose and limits

Measure both engines’ batch-size and input-order **perturbation sensitivity**, alongside
**same-process replay determinism**, and compare their generated-token-ID shares
with a fresh cross-engine comparison. Report raw-text identity beside token
identity with the same Wilson interval method. The old
T2.6 run had 17/100 divergent raw texts, but zero valid numeric-answer agreement
after the placeholder correction. This study cannot establish a kernel-level
cause, explain format noncompliance, rank prompts, establish correctness, or
authorize any gate/protocol change. Wilson intervals describe item-level shares
in this fixed validation selection; they are not causal identification or a
random sample of all hardware/sessions. No prompt search or extra arms.

## Local source, privacy and consent sequence

- Work only on `rija/T2.6-self-agreement-baseline`, created from
  `rija/T2.6-engine-agreement` at `cdbffcc`. Never check out/write/merge/rebase main.
- Phase 0 local commit: `2c3854bc14ff155978f1211efe1513a2995b1f75`, exactly the
  seven authorized correction/triage files. Phase 0 Ruff passes; full suite:
  718 passed, 13 opted-in checks skipped. No remote operations or push.
- At STOP #1, the adapter diff, this document, plan, new tooling and new tests
  remain uncommitted. No GPU or inference has been run for this study.
- After FREEZE: first an **adapter-only local commit**, containing only
  `src/tinymath/eval/generation.py`; then a separate local pre-registration,
  plan, tooling and tests commit. This extra adapter-only commit implements the
  narrowed approval and shifts the original commit numbering. Print both hashes
  and this document's SHA256, then STOP #2 until LAUNCH.
- After LAUNCH: prepare/execute only the eight arms below using the original private
  Kaggle backend, sealed prompt/source bundle and frozen environment setup path.
  Choose the **same accelerator type for both sessions** (one Tesla T4 each).
  One independent GPU session for HF and one for vLLM, one visible GPU per
  session; each model is constructed once. No browser, paid resources or extra
  diagnostic/model-discovery runs. If launch is unavailable, provide the bundle
  and exact commands and stop. A failed session is not silently repeated.
- Only after `RESULTS READY <path>`: one deterministic analysis invocation using
  `tinymath.eval.self_agreement_analysis`, then a local aggregate-results commit.
  Anything outside the metrics below must be explicitly EXPLORATORY and cannot
  alter the decision rules or trigger another run.
- Never edit PR #27 or BL-0007. No remote operations before LAUNCH; LAUNCH permits
  only the original explicitly authorized private compute/transfer path, not a
  Git push, PR, merge or publication. Preserve all original predictions/receipts.
- Raw prompts/completions and all actual input/generated token arrays stay outside
  Git in `/private/tmp` locally or the private Kaggle outputs before download.
  Commit only source/tests, this registration, IDs, hashes and aggregate numbers.

The 70-file preservation snapshot includes `generation.py`. All 70 matched before
Phase 0; the original adapter bytes remain in commit `2c3854b`. The only approved
live-file hash exception is its record-only instrumentation. All other 69 original
files must remain byte-identical; no receipt, prompt, scorer, config, golden,
decision or existing result is replaced.

## Fixed inputs and execution

- Exact original sealed 100-item request (semantic SHA256):
  `04363b2cbbdbe12c243b665a89d9b9b53015634366bc2245de9e796b44a88bb0`.
- `t26-self-agreement-plan-01.json` stores the ordered 100 IDs, prompt hashes,
  preflight token hashes, original prediction hashes and the shared H3/V3 permutation.
  Plan file SHA256:
  `e2c7a190a890d3ff892c0c68335413be6c9aa7cf862666291d625df892fae917`.
  CPU preparation verified both original prediction file hashes, all ordered IDs
  and prompt hashes against the sealed request/receipts. No new real metrics.
- Model and tokenizer: `HuggingFaceTB/SmolLM2-360M-Instruct`, revision
  `a10cc1512eabd3dde888204e902eca88bddb4951` for both.
- Original zero-shot user prompt, native default system, same native chat
  template, no exemplars, seed 0, greedy, fp16, max_new_tokens 512. Same existing
  adapters, with only approved optional sinks; no decoding/defaults remedy.
- Frozen `envs/train.txt` for HF and `envs/serve.txt` for vLLM, replayed via the
  original setup path with no lock resolution/upgrades. Their existing differing
  versions are retained and reported, not silently harmonized.
- HF greedy settings remain do_sample=False, num_beams=1, num_return_sequences=1;
  existing EOS/padding handling remains unchanged. vLLM retains
  generation_config="vllm", temperature=0, n=1, stop=None, stop_token_ids=None,
  ignore_eos=False, tokenization add_special_tokens=False. Both use dtype=float16.
- Initialize/reset seed 0 before model creation, then reset seed 0 before each
  arm. Reuse the same generator/model and GPU within each engine's session.
  Arm order is fixed; ordinary warmup/cache changes are not undone.

| Session | Arm | Submitted order | Outer generate-call size |
|---|---|---|---:|
| HF | H0 reference | Original recorded order | 4 |
| HF | H1 replay | Exactly H0 | 4 |
| HF | H2 batch sensitivity | Original recorded order | 1 |
| HF | H3 order sensitivity | Shared fixed permutation | 4 |
| vLLM | V0 reference | Original recorded order | 4 |
| vLLM | V1 replay | Exactly V0 | 4 |
| vLLM | V2 batch sensitivity | Original recorded order | 1 |
| vLLM | V3 order sensitivity | Shared fixed permutation | 4 |

H3 and V3 use the same permutation, produced once with
`random.Random(20261123).shuffle(copy_of_recorded_ids)` before any new result.
Generation seed stays 0. Both engines now use outer batch4 for their reference,
replay and order arms, matching the original T2.6 outer grouping. Batch-size
arms use outer batch1. Within each session execute arms 0, 1, 2, 3 in that order.
The plan records every submitted ID. Map all results back by item ID before
comparisons; never compare shuffled positions directly. Each arm receipt binds
its outer batch size and submitted IDs. No conditional arm C, fp32 path or
fresh-process replay arms are registered.

## Record-only instrumentation and metadata

Both optional sinks default to None. Output sink receives exactly one immutable
tuple of Python ints per item. Input sink receives an immutable Python-int ID
tuple plus a nonnegative Python-int left-pad count (metadata, not a token).
HF IDs are selected using the actual attention mask; vLLM IDs are taken from
`request.prompt_token_ids`, with pad count 0. Tensor/NumPy scalars are copied to
Python ints. The tooling binds callbacks to each submitted batch by position;
callback counts and actual input hashes must match the frozen request, including
H3/V3 order, or the session fails closed. No token arrays reconstructed from text.

HF raw generated IDs include the first EOS when generation stops at EOS, exclude
padding after it, and preserve length-limited outputs exactly. vLLM raw IDs are
exactly `result.token_ids`; do not append a missing EOS or remove an API token.
The registration does not assume undocumented API inclusion: each item records
whether its returned raw IDs actually end in declared EOS 2. That inclusion
check and the raw arrays are retained even when different between engines.

For the primary token comparison, apply the **same normalization to both
engines**: remove exactly one final token iff it equals declared EOS 2. Never
remove internal EOS, BOS, other stop IDs or padding by token identity. Cached
pinned model/tokenizer IDs are BOS 1 / EOS 2 / PAD 2; this declared normalization
is not proof of the engine's resolved runtime EOS. Raw arrays are unchanged.
`GenResult.n_tokens` semantics stay exactly unchanged: HF counts through the
first EOS; vLLM uses len(result.token_ids). Do not substitute normalized length.

Log per engine/session: GPU model/driver (nvidia-smi), torch CUDA version, Python,
torch/transformers/vllm/numpy/tokenizers versions, fixed fp16, session ID,
instrumented source/adapter hashes, frozen pre-registration/plan hashes, explicit
adapter kwargs, pinned generation_config.json file SHA256, ordered arm IDs and
prediction-file SHA256s. The public pinned config file must be available on the
execution host; hash it without applying it as a new decoding override. Missing
required file or incomplete capture fails the session; do not invent metadata.
Save a private prediction file after each completed arm, preserving it if a
later arm fails. Log finish reasons, original n_tokens, actual input IDs/pad
count, actual generated IDs, their SHA256s, and raw text per item outside Git.

**Approved limits:** no hooks for resolved HF config, vLLM engine args or runtime
SamplingParams. Log source-level explicit kwargs instead. Actual resolved
configuration, EOS lists and attention backend remain unobserved; attention is
reported as adapter default/auto, not a claimed runtime backend. Config-file hash
does not establish which fields were inherited. Explicit HF EOS/pad expressions
are logged as expressions rather than fabricated resolved values. Recording HF
tensor IDs synchronizes copies and adds overhead; this is not a timing benchmark.

## Metrics and analysis, fixed before results

Primary match: **exact generated-token-ID identity after removing one terminal
EOS 2 only**, using the identical registered normalization for both engines.
Denominator is all 100 items, with two-sided Wilson 95% intervals from the
existing `wilson_ci` implementation. Report exact raw-text identity beside each
token metric, also out of100 with the same Wilson method; do not use text counts
in R1/R2/R3 or the determinism flag.

- D_H = H0 vs H1; D_V = V0 vs V1: same-process replay determinism.
- B_H = H0 vs H2; B_V = V0 vs V2: batch4 vs batch1 perturbation sensitivity.
- O_H = H0 vs H3; O_V = V0 vs V3: recorded vs shuffled-order perturbation sensitivity.
- X = H0 vs V0. Raw text gets no whitespace/number/format normalization.

Read `gpu_name` from each session receipt and record both exact strings. Missing
or empty names invalidate the hardware check; never guess them. Always compute
and log X. Different names block R2 only: in that rule path classify R3 with
reason **"hardware-confounded"**. A GPU mismatch does not block R1 or override
replay nondeterminism. Matching names mean matching accelerator labels, not proof
of identical drivers, kernels or all conditions.

Secondary, explicitly diagnostic:

- Original-vs-fresh reference text-identical shares and Wilson intervals:
  H0 vs original HF and V0 vs original vLLM, using the two original SHA256s in the
  plan. Original token IDs were not captured, so no invented original token test.
- Both fresh references retain the original outer grouping4. Cross-session
  hardware and environment differences are logged; this is a secondary
  reproducibility comparison, not an isolated causal effect.
- For each of the seven registered comparisons: zero-based first-divergence
  Unicode-character positions; truncation counts per side; flexible candidate
  coextraction/agreement counts using the existing DIAGNOSTIC heuristic;
  corrected strict-runner agreement (valid numeric extractions only, expected
  near0 but computed as observed); zero-based first-differing-token indices after
  the same EOS rule above. Token identity itself is now the primary metric.
- Flexible candidates are not gold/accuracy or approved extraction. Strict
  agreement here is secondary and cannot close BL-0007 or count as a gate rerun.
- Validate exact eight-arm set, 100 unique matching IDs, submitted order, actual
  input hashes, output token hashes/counts, file hashes, and frozen source/
  pre-registration/plan identity before calculating results. Invalid or incomplete
  evidence is an invalid study, not an excuse to select replacement arms.

## Mechanical rules (proposed until FREEZE)

Apply these rules in order, using normalized token-identity **counts out of
100**. Wilson 95% intervals accompany the metrics but do not determine the rules.

1. If D_H or D_V <100, assign **R3**, reason **"replay-nondeterministic"**.
   Log which engine(s) failed same-process replay determinism. This takes
   precedence over every perturbation and hardware result.
2. Otherwise, if B_H, B_V, O_H and O_V are all >=97 AND X <=93, assign **R2**
   when the two receipt `gpu_name` strings match; otherwise assign **R3**,
   reason **"hardware-confounded"**. Always retain X.
3. Otherwise, if at least one shared perturbation has BOTH engines <=93
   (B_H and B_V <=93, OR O_H and O_V <=93), assign **R1**. A GPU mismatch does
   not block R1. Low batch agreement in only one engine plus low order agreement
   in only the other is insufficient.
4. Otherwise assign **R3**, reason **"inconclusive"**; escalate to the team.
   No additional arm is authorized; any fp32 study requires a separate
   pre-registration and authorization.

R1 and R2 are diagnostic criteria, not kernel-level or causal proof.

No rule changes scorer, prompts, goldens, configs, D3/D19 or the formal97/100
gate. No optional stopping, alternate permutation, retry-to-improve score or
post-result arm selection. Any deviation is reported explicitly.

## Tooling and remaining uncertainty

Preparation: `python -m tinymath.eval.self_agreement --request <private-request>
--prepare-plan <plan-path>`. Real execution requires all frozen CLI arguments
including `--authorization LAUNCH`, `--prereg`, `--prereg-sha256`, engine,
source commit, generation-config file and fresh private output directory.
These flags do not replace Rija's separate chat authorization.

Run-bundle preparation after LAUNCH must select the same accelerator type for
both private sessions (`NvidiaTeslaT4` for each original-path submission), retain
each receipt's actual `gpu_name`, and preserve results even if the provider
supplies different hardware. Do not silently rerun/select a replacement session
to obtain R2. A GPU mismatch yields R3 / hardware-confounded only when the
R2 numerical criterion is otherwise met; the precedence above still applies.

After RESULTS READY, invoke `python -m tinymath.eval.self_agreement_analysis`
with `--authorization RESULTS_READY`, both session directories, the frozen
plan/document/digest/source commit, both original private prediction files and
a fresh aggregate output path. The deterministic module computes only the
metrics/rules above. Any further analysis must be separately EXPLORATORY.

Kernel cause, hidden resolved defaults, actual attention selection, the model's
formatting failure, prompt merit, different GPUs/processes and generalization
outside these fixed items remain unresolved. The missing local model generation
config and different library stacks are not silently repaired. No claim that
83/100 original raw-text matches or this self-agreement study passes T2.6.
