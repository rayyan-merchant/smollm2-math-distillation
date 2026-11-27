# T2.6 follow-up 02 — draft for review

**Owner: Rija. Status: DRAFT, not frozen, not implemented, not authorized to launch.**
Prepared on 25 November 2026 (Asia/Karachi). Machine-readable counterpart:
`t26-followup-plan-02-DRAFT.json` in this directory. The earlier LAUNCH authorized
study 01 only. This document changes no task, gate, decision or environment.

## Question and recommendation

Study 01 found HF replay 100/100, vLLM replay 92/100, cross-engine token agreement
83/100 and strict numeric agreement 0/100. Its registered result was R3, requiring
escalation. Exact evidence and intervals are in `t26-self-agreement-results-01.json`;
versions, hardware and source hashes are in `t26-self-agreement-execution-01.json`.

Propose testing **one execution-control variable** while capturing the previously
unobserved effective configuration: explicit V1 multiprocessing on versus off.
This is a candidate for stabilizing replay, not an established fix for strict
answer agreement. Do not spend another run merely reconfirming the old result
without closing the runtime-configuration observation gap.

The [version-specific vLLM 0.33.0 reproducibility documentation](https://docs.vllm.ai/en/v0.33.0/usage/reproducibility/)
describes `VLLM_ENABLE_V1_MULTIPROCESSING=0` for deterministic offline scheduling,
notes that this affects the caller's random state, and limits reproducibility to
the same hardware/version. The [0.33.0 environment-variable source](https://raw.githubusercontent.com/vllm-project/vllm/v0.33.0/vllm/envs.py)
contains that control and distinguishes it from `VLLM_WORKER_MULTIPROC_METHOD`.
Our already-fixed `spawn` start method remains unchanged. The effective process
mode in study 01 was not captured; do not retroactively assume its value.

The current [batch-invariance documentation](https://docs.vllm.ai/en/stable/features/batch_invariance/)
requires NVIDIA compute capability at least 8.0. Our original vLLM environment
receipt records T4 capability 7.5. Therefore batch invariance is excluded from
this T4 proposal. These documentation checks motivate review; they do not prove
that disabling multiprocessing stabilizes this model, stack or request.

## Responsibilities and approval sequence

1. **Rayyan:** inspect the exact pinned installed package source and review the
   candidate flag, worker startup interactions, supported T4 execution path and
   read-only configuration accessors. Supply source hashes and exact trace/access
   points for the required fields below. Review resource accounting. Do not edit
   his environment locks or shared utilities on his behalf.
2. **Rija:** explicitly approve the new observer scope, which study 01 excluded.
   Then implement isolated diagnostic tooling and CPU fixture checks. No changes
   to the frozen study-01 adapter, scorer, prompts, test lock or library stack.
3. Review the complete adapter/observer diff, capture schema, CPU evidence, arm
   manifest, archive hashes and analysis code. Record a new **FREEZE** digest.
4. Only a subsequent, separate **LAUNCH** for this frozen study permits private
   submissions. Any change to arms or control values before launch requires a
   revised reviewed freeze. Previous approvals are not new experiment approval.

The proposal has no unresolved choice of intervention: it proposes precisely the
flag comparison below. If Rayyan rejects it or any required capture cannot be
implemented faithfully, revise the proposal before freezing; do not substitute
a different flag, precision, backend, library or accelerator at run time.

## Fixed inputs and sessions

Retain the original sealed 100 questions, original order, native default system,
zero-shot prompt, no exemplars, seed 0, fp16, greedy, max 512 new tokens, EOS-only
stopping and pinned student/tokenizer revision. Request digest:
`04363b2cbbdbe12c243b665a89d9b9b53015634366bc2245de9e796b44a88bb0`.
Model revision: `a10cc1512eabd3dde888204e902eca88bddb4951`.
Plan-01 file digest and both exact lock hashes are in the JSON draft.

Each session requests Tesla T4, exposes only device 0, and has one **study** model
instance reused for its reference/replay. Run sessions serially in this fixed
order, with fresh independent environments/processes and the original setup path:

| Session | Engine / explicit condition | Arms in order | Items per arm | Outer batch | Worker hard cap |
| --- | --- | --- | ---: | ---: | ---: |
| VMP1 | vLLM, V1 multiprocessing = 1 | VMP1-0 reference, VMP1-1 replay | 100 | 4 | 1,800 s |
| VMP0 | vLLM, V1 multiprocessing = 0 | VMP0-0 reference, VMP0-1 replay | 100 | 4 | 1,800 s |
| HCFG | HF, frozen original configuration | HCFG-0 reference, HCFG-1 replay | 100 | 4 | 3,500 s |

Set the condition's flag **before any vLLM import**, including original setup
subprocesses. Explicitly retain `VLLM_WORKER_MULTIPROC_METHOD=spawn` in both vLLM
conditions and `generation_config="vllm"`. Do not modify other defaults to make
engines agree. Preserve the frozen setup's existing mandatory smoke step in its
own process; add no smoke/model-discovery generations. Setup time is inside the
worker cap. Smoke outputs are not study observations.

Reset the existing seed utility to 0 before study model construction and before
each arm, with the same call order in both conditions. Record host seed-reset
order and the documented caller-RNG caveat. Do not add cache clears, warmups,
forced synchronization, CUDA deterministic flags or process resets between arms.
Do not flip the intervention inside a running model. The same observer code is
used in VMP1 and VMP0; only the declared mode differs.

## Required capture and provenance

Every record distinguishes `source_explicit`, `observed_runtime` and `unobserved`.
A source expression, config-file hash or requested argument is not a runtime
observation. Before FREEZE, Rayyan/Rija must complete a field-to-source/accessor
map, including when each value is observed and how it survives serialization.
No accessor names or private API compatibility are assumed from current docs.

| Object / observation point | Required contents |
| --- | --- |
| HF at effective generation consumption, after defaults merge | Actual generation settings consumed: sampling/beam controls; temperature/top-k/top-p/min-p when present; repetition/presence/frequency or equivalent penalties; length/min/max controls; EOS/PAD/BOS; stop strings/tokens; forced/suppressed-token controls; processors/warpers and stopping criteria identities/settings. Preserve full whitelisted resolved configuration and a per-call fingerprint. Capturing only `model.generation_config` or the newly constructed partial config is insufficient. |
| vLLM before engine consumption | Expanded/normalized actual SamplingParams: sampling/greedy controls; seed; n; token limits; penalties; EOS/stop and minimum-token controls; logits processing/constraints. Record requested versus normalized values separately. |
| vLLM after engine/worker initialization | Effective V1 multiprocessing mode from runtime state, not just the environment; engine and model settings; dtype/quantization; execution/compilation/CUDA graph policy; max model length; scheduling limits and chunked prefill; prefix caching/cache policy; tensor parallel size; effective tokenizer/EOS/stop resolution. |
| Every submitted batch / returned item | IDs/order and prompt hashes, actual unpadded input IDs, HF attention mask and left-pad counts, actual generated IDs and hashes, raw returned text, original token counts/finish reasons, per-call config fingerprint. Never reconstruct token IDs from decoded text. |
| Session receipts | Exact source/observer/dependency-file hashes; prereg/plan/request hashes; lock replay proof; pinned config-file hash; installed versions/Python/CUDA; GPU name/capability/driver; timestamps; condition/arm identity; complete artifact hashes/counts. |

Also record selected attention backend **only** if a reviewed read-only runtime
accessor exists; otherwise explicitly mark unobserved. Kernel-level identity and
scheduler traces are not inferred from a backend name or logs. Such traces are
optional and cannot determine which arms run. Required capture failure stops the
session and makes the evidence incomplete; do not invent values or fall back to
requested/default settings. Required fields still need exact source verification
before implementation approval; this document is not an executable capture API.

Environment capture uses a whitelist: condition flag, worker start method,
batch-invariance setting, CUDA visibility, PYTHONHASHSEED and relevant existing
CUDA/determinism controls. Record unset as unset. Never dump the entire environment,
credentials, source-packet contents or raw private predictions into Git/log summaries.

Observer acceptance on CPU fixtures must prove unchanged forwarded arguments,
input tensors/masks, seed-reset sequence, model-construction count and generation
call count; no extra generation or RNG draws; deterministic serialization; refusal
of missing required fields; and correct post-merge/normalized versus requested
provenance using fixtures that deliberately differ. No observer mutates runtime
objects, selects tokens, clears caches or changes package defaults. Any library
patch would require Rayyan's explicit ownership review; it is not authorized here.
Observer overhead can alter timing, so comparisons to study 01 remain historical
context, not controlled evidence that instrumentation is neutral on a real GPU.

## Comparisons and interpretation, fixed before results

Primary: VMP1-0 versus VMP1-1, and VMP0-0 versus VMP0-1. Supporting reference:
HCFG-0 versus HCFG-1. Secondary: HCFG-0 versus each vLLM reference, and VMP1-0
versus VMP0-0. No new batch/order sweep, fp32 arm or fresh-process replay arm.

Align by ID, require all six 100-item arms, and use exact generated-token identity
after removing exactly one terminal EOS 2, symmetrically. Report raw-text identity
beside it, Wilson 95% for each share using the existing stats implementation,
first-divergence token/character positions, truncation counts and unchanged strict
numeric-answer agreement. No gold-based accuracy, prompt rankings, new extraction
heuristics, optional stopping or post-hoc metric selection. Keep all denominators
at 100; invalid/missing answers never agree. No extra historical reanalysis.

Inspect configuration parity with a pre-frozen semantic field projection. Preserve
raw representations. For reporting only, represent scalar EOS as a singleton list;
compare stop-token IDs as sets, while keeping originals. Unimplemented/inapplicable
engine features are labelled, not filled with guessed equivalent defaults. Capture
cross-engine differences instead of silently reconciling them.

Apply these outcomes in order; report every valid measured count even when a
classification is inconclusive:

1. Missing/invalid required captures, source/receipt/input/output hashes, order or
   arm coverage: **INVALID_OR_INCOMPLETE**; preserve evidence, stop, no retry.
2. A/B critical configuration differs beyond the intended mode/process topology,
   or vLLM versions/lock/GPU model/capability/driver differ: **INCONCLUSIVE_CONFIGURATION_OR_HARDWARE**.
   Allow only source-declared mode/topology differences, plus irrelevant identifiers,
   paths and timestamps. Review the critical-field projection before FREEZE.
3. HF replay below 100/100: **INCONCLUSIVE_REFERENCE**.
4. VMP0 replay below 100/100: **CANDIDATE_DID_NOT_STABILIZE**, including 99/100.
5. VMP0 replay 100/100 and VMP1 below 100/100: **STABILIZATION_ASSOCIATION_ONLY**.
6. Both vLLM replay counts 100/100: **BASELINE_FAILURE_NOT_REPRODUCED**.

One session per condition cannot separate mode effects from all session/timing
confounders, even with matching GPU labels. A favorable result is a candidate for
review, not causal proof, general determinism, cross-engine equality or a gate pass.
No outcome automatically authorizes a remedy, additional arm or formal gate run.

## Resource and failure boundaries

Only the existing private Kaggle free-tier path. No paid scaling, alternative GPU,
shared-storage upload or Git publication. Serial submissions avoid adding concurrent
sessions; this does not assert that concurrency caused study 01's queue delay.

The three hard worker caps total **7,100 seconds** including setup and capture.
These are proposed ceilings, not runtime predictions. At a conservative provisional
multiplier of two allocated GPUs, reserve **14,200 GPU-seconds**, plus a **600-second**
buffer: require at least **14,800 confirmed free quota-seconds** before the first
submission. Rayyan must verify the provider's actual accounting/multiplier and the
whole-chain reservation, including the remaining sessions, before launch. If the
provider needs a larger reservation, stop and revise; do not reduce arms or support.
Check the remaining reservation again before each serial submission.

Maximum study work: **600 completions**, each capped at 512 generated tokens
(**307,200 generated tokens** total). No presumption that any runtime cap suffices;
a timeout is an incomplete study, not permission to retry. Freeze the exact wrapper
timeouts and termination/cleanup path, bounded by each worker's overall cap.

A queued session has a proposed 90-minute queue limit before observed RUNNING;
then record/cancel that original session and stop the study, without replacement.
This rule must be agreed before launch and is unrelated to observed outputs.
Started sessions stop at their worker cap. On any setup/OOM/capture failure,
preserve completed-arm artifacts, terminate that worker, stop further submissions,
and escalate. Never silently repeat or select only successful sessions. Download
terminal evidence even on failure; incomplete evidence cannot reach the analysis
success path. Only after all sessions verify, run the newly frozen analysis once.

## Separate numeric-format workstream

Study 01's 0/100 strict agreement remains unresolved even if replay improves.
This proposal keeps the scorer, prompt, system policy and numeric extraction fixed.
It does not move T2.8 ahead of Gate A or pre-decide D19. If a prompt/system/decoding
remedy is later proposed, use the normal human governance review and coordinate
D3/D19 and dependencies explicitly. After an approved remedy, a **fresh formal
T2.6 check with at least 97 valid numeric-answer agreements out of 100** is still
necessary before Gate A and HO-07. Do not count missing/missing pairs as matches.

## Review decisions needed now

- Rayyan: does pinned 0.33.0 on this T4 path support the exact mode comparison while
  retaining spawn, and which reviewed accessors expose the required runtime state?
- Rayyan/Rija: can observers remain read-only without an unreviewed dependency
  patch, and is the critical-field projection sufficient to identify other changes?
- Rija: approve or revise this exact six-arm scope, capture contract, outcome rules,
  hard caps and queue/failure behavior before implementation; no launch is implied.
- After fixture implementation: Rija reviews code/receipts and records FREEZE, then
  separately authorizes LAUNCH. No approval is recorded by this draft.

The concise Rayyan review request in `t26-self-agreement-review-01.md` remains a
**draft only**. This proposal supplies its concrete candidate and review questions.
Nothing has been sent to the team.

## Source review update — 26 November 2026

The user supplied a technical review supporting this comparison at source level.
The observer scope remains unapproved: when asked, Rija chose **review updated
proposal first**. No implementation, FREEZE, new LAUNCH or runtime evidence follows
from receiving that review.

Three proposed capture points are now mapped in
`t26-observer-source-review-02-DRAFT.json`, including downloaded **upstream-tag**
file hashes. Those are not installed wheel hashes:

- Read the initialized `llm.llm_engine.engine_core` client type: `InprocClient`
  versus `SyncMPClient` for this synchronous offline path. An environment flag
  alone does not establish the initialized mode.
- Observe returned `EngineCoreRequest.sampling_params` after input processing's
  generation-config and tokenizer updates. Forward the exact same returned request;
  observing the caller's earlier sampling object is insufficient.
- Observe effective HF config, prepared logits processors and stopping criteria
  at decoding dispatch, after per-call resolution. A model-level config snapshot
  alone misses that resolution.

Sources: [vLLM core client](https://github.com/vllm-project/vllm/blob/v0.33.0/vllm/v1/engine/core_client.py),
[vLLM engine](https://github.com/vllm-project/vllm/blob/v0.33.0/vllm/v1/engine/llm_engine.py),
[vLLM input processor](https://github.com/vllm-project/vllm/blob/v0.33.0/vllm/v1/engine/input_processor.py),
and [HF generation](https://github.com/huggingface/transformers/blob/v5.22.2/src/transformers/generation/utils.py).
Before FREEZE, verify exact installed paths/hashes/accessor bindings, CPU
noninterference fixtures and worker-level fields remaining unobserved. Preserve
source-explicit versus observed-runtime provenance. Broader required captures
still need their own installed-source mapping; these three points are not proof
that all engine/worker settings are observable.

The separate `t26-format-pilot-proposal-01-DRAFT.md` addresses the strict 0/100
format failure without waiting for this study. Source/CPU reviews can progress
in parallel. GPU reservations cannot be assumed to fit together: the two
conservative draft reservations total 29,400 seconds (8 h 10 m), above the last
recorded full six-hour free allowance. Prioritize the format pilot for GPU review,
then recheck actual accounting, current quota and separate authorization before
Study 02. Neither proposal authorizes a launch or changes the formal gate.
