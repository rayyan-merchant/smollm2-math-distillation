# API teacher amendment (PR #33, 28 November 2026)

Jointly approved in the current conversation on 28 November 2026; adoption on
main follows the normal PR merge. Exact reviewed proposal: 3f0055448cbe435408498ad46ccd748df4dd9b48. This is policy preparation, not implementation or paid-run
permission. Student recovery and teacher-policy review proceed independently.
Actual T3.5 still needs usable HO-01/HO-03/HO-07 and decided D11. HO-01 is now
READY/acknowledged; BL-0007 is superseded by Rija's T2.6-only BL-0013. Do not
restore the old substitution dependency or wait for teacher work to run T2.10.

## Fixed proposed API contract

- Teacher: OpenAI `gpt-6-luna`, Responses Batch, one independent request per
  problem/candidate. No previous-response or conversation state.
- Keep the unchanged zero-shot user template through the reviewed shared message
  builder; bind exact role/message bytes. No Qwen/SmolLM serialized chat tokens,
  gold, solutions, hints, few-shot examples or held-out/parameterized material.
- `reasoning.effort=none`, `temperature=0.7`, `top_p=1.0`,
  `max_output_tokens=768`, text output, no tools/retrieval, `store=false`.
  Temperature alone varies from default, following the Responses recommendation.
  Do not forward Qwen's `top_k`, `enable_thinking`, `seed`, `n` or
  `max_new_tokens`. Unsupported parameters cause a stop, not silent translation.
- Official docs establish model/Batch and reasoning-none support and generic
  Responses fields. Actual account/model acceptance remains unverified; verify
  it in an explicitly authorized bounded preflight before bulk generation.
- Pilot unchanged: 250 seeded train problems x 4 candidate requests = 1,000.
  Record ordered pass@1/2/3/4 and per-candidate accuracy with HO-07's scorer.
  Pilot and full run use identical settings. No quality claim before real output.
- Full-run preference k=2; k=3 only if justified by the pilot and chosen in D18
  at Gate C. D10 still permits at most two training candidates per problem in
  both raw and verified conditions; raw/verified selection stays seeded.

## Cost and throughput

D16's US$40 planned spend plus US$10 failed-core reserve, total US$50, is shared
by API and paid GPU work. API is not a new allowance. Before any paid preflight,
pilot/full/retry submit or data upload, obtain an explicit stage authorization
bound to request/config hashes, USD cap, attempt cap, current price snapshot,
account limits and a whole-chain reservation. An API key is not authorization.

Reserve all in-flight liability before dispatch. Use a reviewed provider input
token bound and every output at its 768-token cap; student token counts are not
billing counts. Include retry/partial/expired work, cache-write charges, regional
premiums and other applicable costs. Assume no cache savings in a conservative
bound. Reject missing/non-finite accounting. Cancellation is not a dollar cap:
already completed requests can be charged. Never exceed the stage/whole-chain
cap, including reservations for submitted work.

Reconcile actual cost from disjoint billed usage categories and the frozen rates;
reasoning is already included in output usage, not billed twice. Maintain a
private API ledger and sanitized aggregate receipts. Record actual usage, billed
USD, reserved amounts, request/batch IDs and terminal failures, not estimates as
measurements. No arbitrary pilot allocation is approved by this amendment.

D18 replaces the eight-GPU-hour rule with measured cost, queue/service latency,
success/retry rates and deadline. Prefer all 6,973 train problems at k=2 if the
conservative full-chain projection fits the approved remaining budget and time.
Otherwise reduce N deterministically, never below 2,000. If 2,000 x 2 cannot fit,
stop for a new joint decision. Never cut audits, scorer tests or scientific gates.

Report queue latency when exposed, submit-to-terminal time, requests/s,
billable tokens/s, cost/problem, failure/retry rates and projected completion.
Respect actual account Batch request/file/queued-token limits; public tiers are
not evidence of this account's access. Separate observed throughput from future
estimates. Teacher API GPU type/memory/hours are not observable: use not-applicable.

## Provenance, retries and output

The model page currently lists only the alias `gpt-6-luna`, not a dated immutable
snapshot. Do not invent an API weight SHA, seed support or exact reproducibility.
Keep the historical Qwen HF pin in configs/revisions.yaml unchanged; it is not
the API model revision. Future teacher configuration/manifests record requested
and returned model IDs separately; freeze an immutable snapshot if one becomes
available and is jointly reviewed. Local selection/shard/candidate seeds remain
fixed; hosted sampling is not promised to repeat.

Preserve source/config/prompt/input/request hashes, timestamps, SDK version,
selected IDs and candidate order, batch/file/response/request IDs, actual API
status/error/incomplete details, raw output/error bytes, provider usage and any
exposed backend fingerprint. Missing fields stay explicitly unavailable. Saved
responses, not regenerated guesses, are authoritative replay inputs.

Persist/reconcile submission IDs before retries; ambiguous submission stops for
inspection. Match by unique custom_id, never response order. Refusals, incomplete,
expired, canceled and failed requests stay distinct; no invented finish reasons
or usage. Retry only unresolved requests within separately approved bounds,
preserve lineage and never regenerate successful candidates. Atomically export
250-problem shards under ignored data/teacher/gpt6_luna. Compute student lengths
with the existing pinned tokenizer. Future schema adapters/runlog sidecars must
preserve all provider fields and billable-versus-student token distinctions.

## Acceptance and compatibility

Future CPU fixtures/fake transport cover train-only/no-gold requests, rejected
unsupported fields, shuffled/duplicate/missing responses, incomplete/refused work,
bounded retries, ambiguous restart, atomic exports, usage/cost separation and
reservation-aware caps. Mock passes are not live integration or quality evidence.
The real pilot adds cost/throughput to all original accuracy, format, truncation,
duplicate, length and human-quality checks. Per-candidate accuracy below about
60% still triggers prompt/scorer investigation first; length above the working
cap goes to the humans for D7 without silently changing the zero-shot prompt. A material post-pilot teacher/settings
change needs joint change-log review and a new pilot before extrapolation.

HO-11 keeps its report artifact, producing task and Gate C. Existing stable IDs
T3.13/H16q/H17q/HO-14/GATE_POOL_QWEN3 and legacy qwen3 pool paths are retained for
compatibility, not teacher identity. Future records use source=teacher_api and
actual provider/model metadata; reports call these own-teacher API pools. Never
mix Qwen and API outputs within a purported single-teacher condition. Preserve
105-item audits, 53/52 assignments, D8/D10/D14 and all H17/freeze/publication rules.

Do not change historical env locks, configs/revisions.yaml, HO-01 or HO-04 for
this proposal. Real future changes affecting an acknowledged artifact require
its supported lifecycle. D20's student half, D21, Gate A and runtime requirements
are unchanged. D3 changes only its obsolete teacher-template sentence.

Pilot denominators include all 1,000 planned candidate slots. Final failed,
refused or missing outputs are unsuccessful for accuracy/pass@k, never silently
dropped; successful-only accuracy is a separate descriptive number. Keep ordered
candidate indices. Full exports never turn errors into training text or silently
change N/k/coverage; stop for review if required coverage cannot be achieved
within authorized attempts/budget. Incorrect answers are not retryable errors.

## Rija / agent next steps

Review the exact PR #33 diff in D3/D11/D16/D18/D20, T3.5 and teacher routing/rules.
Both human approvals are recorded in results/runs/t35-joint-policy-approval-20261128.json. D11 is
finalized DECIDED on this review branch; actual adoption still requires merge.
D7/D18 selections and student D21 remain TBD until their prescribed evidence. D7/D18 still wait for
the measured pilot and Gate C. Existing student D20 approval does not approve
this teacher change. Continue T2.10/T2.11/H19/T2.7 independently.

Rayyan owns teacher implementation after applicable readiness checks. Usable
HO-07, explicit spend/data-transfer authorization and exact stage resource review
remain mandatory before execution. No source implementation, API key read,
upload, paid request, gate signature, handoff publication or task completion ran.

## Official sources checked 28 November 2026

- [Model, reasoning modes, alias](https://developers.openai.com/api/docs/models/gpt-6-luna)
- [Responses parameters and output-token semantics](https://developers.openai.com/api/reference/resources/responses/methods/create)
- [Batch transport/result mapping](https://developers.openai.com/api/docs/guides/batch)
- [Pricing](https://developers.openai.com/api/docs/pricing)

Machine-readable review: results/runs/t35-api-teacher-doc-review-20261128.json.
Inert proposed configuration: docs/t35_teacher_api.PROPOSED.yaml. Neither file is
account-access evidence or spending authorization.

## Deadline transport alternative (joint amendment, 30 November)

Only after genuine joint adoption, standard synchronous /v1/responses may replace
Batch for a stage-frozen pilot/full chain. Preserve every adopted D11 scientific,
train-only, pilot, scoring, provenance and cost-control requirement. Start with
at most four concurrent requests and no more than actual verified account RPM/TPM
and observed latency permit; honor Retry-After and reduce on throttling. No
automatic transport fallback or SDK retry outside the approved attempt cap.
Ambiguous submissions stop for reconciliation; successful candidates are reused.
The chosen transport, exact messages/settings, concurrency, deadlines, token and
attempt/USD caps, current account/pricing evidence and whole-chain reservation
must be fixed in each separately authorized execution envelope. This is not a
spending authorization, claim of access or measured throughput. D7/D18 remain
pilot/Gate-C decisions. No other D11 requirement is relaxed.
