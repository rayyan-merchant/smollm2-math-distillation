# Canonical HF-v1 — execution, provenance and runbook proposal

**Draft implementation/specification; not qualified or active production policy.**
Both leads approve exact settings and source before FREEZE, then authorize LAUNCH
separately. This worker is isolated; existing generation/scorer/prompt modules
remain unchanged. Current tasks/blockers still prohibit real execution.

## Frozen execution contract

| Field | Proposed value / required observation |
|---|---|
| Student | HuggingFaceTB/SmolLM2-360M-Instruct, revision `a10cc1512eabd3dde888204e902eca88bddb4951`; every loaded safetensors and config file hash-bound |
| Tokenizer | Same pinned revision, all JSON/vocab/merges/model/template files hashed; native template hash and actual unpadded input IDs verified |
| Prompt/scorer | D21 records exact selected template and candidate/accepted extraction source hashes; default system A. Teacher's native system stays separate |
| Python/stack | Proposed Kaggle-native HF stack (amendment): Python 3.13.16, Torch 2.11.0+cu130, Transformers 5.20.2, Tokenizers 0.23.3, NumPy 2.1.3, CUDA 13.0. Actual installed sources/versions still need review; do not upgrade or edit Rayyan's environments silently |
| Hardware | Tesla T4; actual capability, driver, GPU and CUDA receipt. Driver must match the frozen binding |
| Precision/attention | Explicit fp16 and eager attention; observed actual parameter dtype/config attention. Eager is a single explicit canonical path, not a new backend sweep |
| Generation | Greedy, do_sample=False, beams 1, one return, max512 new tokens, min_new 0, repetition_penalty 1, no repeat-ngram rule, no forced/suppressed tokens/stop strings; EOS 2 only, PAD 2, BOS 1 |
| Batch/order | Batch 4, frozen ordered IDs and batch boundaries; per-batch seed 0 and one initialization. Changing order/batches changes the protocol |
| Padding | Left pad, PAD 2; actual attention masks and left-pad counts recorded, prompt removed using padded width rather than string reconstruction |
| Cache | Fresh dynamic cache for each generation call; use_cache=True; no passed past_key_values or cross-call cache reuse. Actual cache class captured at decoding dispatch |
| Numerical flags | TF32 matmul=False, deterministic algorithms=False, cuDNN benchmark=False, compilation disabled; actual flags and whitelisted CUDA/hash/CUBLAS environment recorded. This does not guarantee determinism |

Installed-source review targets Transformers 5.20.2's class-dispatched `_sample`
call after default/config/logits-processor/stopping-criteria resolution. The adapter
records the resolved configuration and processor/criteria classes/fields without
changing forwarded arguments/tensors/call counts. It restores the class method
on success or exception. Nonserializable required settings stop the session rather
than being guessed. Tensor-to-CPU capture may add timing overhead; do not compare
its runtime as a controlled speed benchmark against old uninstrumented studies.

The installed source must match a human-reviewed hash. Source-level upstream
support is not proof of installed compatibility; actual T4 accessor/cache behavior
remains pending. No vLLM hooks, multiprocessing changes or logit investigations
are on this recovery path.

## Fresh qualification and approved evidence reuse

After pilot and D21, select/freeze 100 independent validation IDs, excluding all
prior generation/probe/pilot/failed-attempt support, using seed20261127 on sorted
eligible IDs. This new support and reuse policy need explicit joint approval.
Preserve the original formal 100 unchanged as historical exposed diagnostics.

One HF instance performs reference 100 then replay 100, identical ordered batch 4
calls with seed resets. Require **100/100 exact actual generated token sequences**,
including EOS. Compare actual input IDs/padding, per-call effective config hashes
and provenance too. Numerical validity/answer replay/accuracy are separate. A
fixed-condition token match is not batch/order invariance or general determinism.

Predeclare these compatible reuses before results:

- The reference 100 can be the independent grammar-confirmation cohort. Grammar,
  precision/recall criteria, sample and prompt are frozen before generation. Two
  blinded humans label accepted and rejected outputs, not its repeated replay.
- If final V0 zero-shot uses exactly that execution/prompt, make the canonical
  500-question order reference 100 followed by all remaining validation IDs in
  declared sorted order. These first 100 may supply V0's prefix only when source,
  weights, tokenizer, runtime, batching, padding, per-batch seed/cache policy and
  actual effective configs are identical. Approve this explicitly; otherwise
  generate the full V0 separately. Never reorder by outcome or drop questions.
- Other prompt variants/five-shot/system-B configs cannot reuse those generated
  answers. Changed inference configuration invalidates incompatible reference
  evidence. Scorer-only re-scoring can reuse fixed raw outputs when predeclared,
  correctly versioned and human-validated; no token-generation claim changes.

This removes extra confirmation generations, not independent questions or labels.
No optional stopping/automatic support expansion if grammar confirmation fails.

## Source/snapshot and request preparation

Use actual interpreter/snapshot paths supplied by Rayyan. There is no environment
installation or provider submission in these commands. Current proposal files
have null approvals and cannot launch. First collect reviewed installed source:

```sh
PYTHONPATH=src "$HF_PYTHON" -m tinymath.eval.runtime_source_audit \
  --stack hf --out "$PRIVATE/source-capture.json"
```

Fill `bindings-TEMPLATE.json` with reviewed values, then freeze `bindings.json`
with exactly these fields:
`source_commit`, `source_files`, `model_files`, `tokenizer_files`,
`generation_source_sha256`, `protocol_spec_sha256`, `sample_manifest_sha256`,
`exclusion_inventory_sha256`, `criteria_sha256`, `prompt_version`, `scorer_version`,
`driver_version`, `validation_sha256`, `scoring_versions`. Source/snapshot maps contain relative paths
and SHA256s. All safetensors/configs/tokenizer artifacts must be covered. The
snapshot's Hub revision identity must be reviewed, not inferred from a directory
name. No gold may enter bindings or request. Final source must be committed/clean.

`scoring_versions` separately freezes CPU Math-Verify, SymPy and NumPy versions;
analysis refuses a mismatch. Source maps must include every `SCORING_SOURCES` path
from `scoring_policy.py` (including comparator, statistics, review, analysis, native
renderer and Gate A runner), the worker, original/candidate scorers, seed utility,
configs and all runtime dependencies involved in the protocol. The source commit
binds the remaining checkout. Record freeze/approval documents separately to avoid
a request hashing itself recursively.

After the approved graph/tasks/decisions and complete inventory exist:

```sh
PYTHONPATH=src "$HF_PYTHON" -m tinymath.eval.hf_prepare --kind pilot \
  --inventory "$APPROVED_EXCLUSIONS" --bindings "$PILOT_BINDINGS" \
  --tokenizer-snapshot "$TOKENIZER_SNAPSHOT" --out "$PRIVATE/pilot-request.json"
# Only after pilot review/D21 and adding all pilot/failed request IDs to exclusions:
PYTHONPATH=src "$HF_PYTHON" -m tinymath.eval.hf_prepare --kind replay \
  --inventory "$UPDATED_APPROVED_EXCLUSIONS" --bindings "$FINAL_BINDINGS" \
  --selected-prompt "$D21_SELECTED_PROMPT" \
  --tokenizer-snapshot "$TOKENIZER_SNAPSHOT" --out "$PRIVATE/replay-request.json"
```

`--selected-prompt` is control or candidate, agreed in D21, never selected from the
confirmation outputs. Only validation is loaded for preparation; GPU request item
keys are allowlisted rendered prompts/hash/token IDs, with no gold or solutions.
The preparer writes the ordered-ID sidecar `pilot-request.sample.json` (or replay
equivalent) and fills its canonical semantic digest in the request bindings. Leave
that template field null until selection, or supply the exact approved value; a
mismatch is refused. The sample sidecar, request and subsequent freeze do not hash
themselves recursively. No real request was prepared in this work.

## Separate freeze and launch records

Request/sample/freeze/authorization hashes use canonical JSON: sorted keys, separators
`,` and `:` (the worker's `digest` function). Raw file hashes are separately recorded
where specified; do not confuse the two conventions. Extraction criteria use
SHA256 of `json.dumps(criteria, sort_keys=True)` as implemented by the review tool;
freeze that explicit convention in bindings and confirmation spec.

Freeze JSON contains the canonical request SHA256 and both actual human approval
references; the separate authorization contains stage=LAUNCH, that request digest,
the freeze digest and the same two approval references. Neither a filled template
nor a command-line string is an actual human approval. Record the separately
reviewed provider quota, worker caps and whole-chain resource plan in `resource_review`
(the template lists required fields). Actual accounting must be confirmed; available
quota must cover the reviewed remaining-chain reservation and at least the stage
cap times its charged multiplier plus buffer.
The worker checks confirmed accounting, available quota and a reviewed whole-chain reservation, then readiness, binding/version/source/snapshot hashes and clean Git
before constructing a model. It cannot bypass today's missing new tasks/decisions.

After actual FREEZE and later LAUNCH, on the approved private free T4 worker:

```sh
# Outer timeout covers imports, preflight, hashing, model load, capture and generation.
# Verify provider environment supplies GNU timeout; its hard job cap is also required.
PYTHONPATH=src timeout --signal=TERM 3500s "$HF_PYTHON" \
  -m tinymath.eval.canonical_hf \
  --request "$PRIVATE/pilot-request.json" --freeze "$PRIVATE/pilot-freeze.json" \
  --authorization "$PRIVATE/pilot-launch.json" --model-snapshot "$MODEL_SNAPSHOT" \
  --tokenizer-snapshot "$TOKENIZER_SNAPSHOT" --out "$PRIVATE/pilot-run"
# A separately approved final request/freeze/LAUNCH uses the same worker command
# with replay paths and a fresh replay-run directory. No vLLM submission.
```

Provider provisioning/submission remains the human's authorized private workflow;
this CLI does not provision or upload. Capture outer/provider logs and actual charged
quota separately. Every output is flushed to `predictions.partial.jsonl`; complete
runs rename it, failures preserve partial evidence and an error-type receipt. The
outer hard timeout can interrupt Python before its failure handler, so preserve its
log/partial file and mark it incomplete. Do not automatically retry or reuse its IDs
as unexposed support.

Local analysis (gold stays local; no final/test flag). Use an environment with the
reviewed scorer dependencies (Math-Verify0.9.0, SymPy1.14.0 and NumPy), not the
system Python. On this Mac the CPU checks used Python3.12 and
`CPU_IMPORT_PATH="src:/private/tmp/t26-forensic-deps"`; that temporary dependency
path is not a portable environment. Rayyan/Rija must supply equivalent reviewed
interpreter/import paths on their machines. Analysis records its own package and
source hashes separately from the generation receipt:


```sh
PYTHONPATH="$CPU_IMPORT_PATH" "$CPU_PYTHON" -m tinymath.eval.hf_recovery \
  --request "$PRIVATE/pilot-request.json" --run "$PRIVATE/pilot-run" \
  --out "$PRIVATE/pilot-analysis.json"
PYTHONPATH="$CPU_IMPORT_PATH" "$CPU_PYTHON" -m tinymath.eval.hf_recovery \
  --request "$PRIVATE/replay-request.json" --run "$PRIVATE/replay-run" \
  --out "$PRIVATE/replay-analysis.json"
```

These commands analyze evidence; they never mark Gate A passed, sign, publish or
adopt a grammar. Receipt, schedule and configuration verification must precede any
operational acceptance. Gate A's production runner/config integration is still
pending approval; this isolated draft worker is not that complete runner.

## Compute and remaining baseline work

The machine-readable arithmetic is `results/runs/t26-recovery/compute-PROPOSED.json`.
Measured historical HF worker times: 1,869.75s/400 Study 01 completions, 211.03s/40
prior-probe completions, both including their setup. Linear projections from those
observations give pilot 96 about 449–506s and qualification 200 about 935–1,055s;
these are rough scaling projections, not measured new runtimes or launch caps.
Prompt lengths, output lengths, capture overhead and repeated setup can invalidate
scaling. There is no credible measured runtime yet for the final protocol.

Proposed caps: pilot 3,500 s + replay 3,500 s. At provisional charged multiplier 2 and
600 s buffer, recovery reservation 14,600 s (4h3m20s). Actual provider accounting and
currently available quota remain unconfirmed. Study 02 reservation is zero; extra
confirmation generation reservation zero through explicitly approved reference reuse.

Baseline work retains all 500 questions for V0 zero-shot, V0 five-shot, V1 and the
system-B auxiliary ablation: 2,000 completions, or 1,900 new ones with approved
reference-prefix reuse. Scaling projects roughly 8,881–10,024 worker seconds for
those 1,900; it is not a provider quote. Four proposed 3,500 s session caps give 14,000
worker seconds, whose feasibility must be reviewed for five-shot and observer work.
The full caps-based recovery-plus-baseline reservation is 43,800 quota seconds
(12h10m) with provisional multiplier 2 and 1,800 s total buffer. It does not fit a
six-hour allowance. Confirm actual accounting/caps and a feasible phased resource
plan; do not assume a quota refresh, reduce support or launch paid resources.
No unnecessary engine investigation is reserved. Baseline implementation, native
five-shot producer availability, Gate A/HO-07 and D19 chronology remain required.


Qualification scope is the selected final zero-shot Gate A configuration, not a
claim that every later prompt/checkpoint/quantized configuration is repeatable.
Named baseline variants retain the frozen protocol and complete per-run logging;
do not transfer a historical replay pass to a changed execution condition. Any
required additional qualification (notably system-B adoption under D19) needs a
predeclared replay/reuse plan and revised resource reservation before launch. If
a new variant's first 100 baseline outputs are preapproved reusable references,
its 100-item repeat adds 100 generations rather than regenerating both arms. Such
conditional work is not included in the base 43,800-second reservation. It must
not be omitted merely to fit quota, and changing a live handoff uses its normal
revoke/reissue lifecycle. Teacher/training/Q budgets remain Rayyan/Rija's separate
whole-project resource responsibilities; this arithmetic covers recovery/baselines.


27 November corrections: `explicit-numeric-v2` replaces the experimental candidate
only; `experimental_extraction_v1.py` preserves its original bytes. Actual masks
are now mandatory and validated against each batch and paired replay. D20 enables
the pilot without D21; D21 fixes final prompt/scorer before T2.11. See the corrected
runbook in `docs/t26_recovery_corrections_20261127.md`. The draft operational CLI is
`scripts/gate_a.py`; its live readiness and APPROVED-policy guards remain closed.
