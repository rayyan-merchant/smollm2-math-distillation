# T3.5 Luna Batch migration proposal

Status: DRAFT for Rayyan and Rija review, 27 November 2026. Not an approved
teacher change, implementation, launch authorization or completed task.

Rayyan requested Luna Batch preparation while an API key is pending in .env,
conditional on T3.5 being ready. The current task is BLOCKED; no implementation
or paid API requests have started. The key was not read. .env is already ignored.

## Current readiness

- HO-01 hashes do not match current main for pyproject.toml and docs/api_notes.md.
  The merged T3.4 changes added a dependency extra and discovery notes. Rayyan
  must review and refresh HO-01 through the actual handoff lifecycle; do not
  manually replace hashes or copy the retired person's acknowledgement.
- HO-07 does not exist. BL-0007 blocks its publication because the formal T2.6
  agreement acceptance is unresolved. Rija must supply the accepted harness.
  T3.5 uses that scorer in its pilot; do not substitute an unaccepted scorer.
- T3.5 and D11 still specify Qwen3, vLLM and Qwen sampling. The migration needs
  both active leads' approval and consistent updates before implementation.
- T3.4 is not a direct prerequisite of T3.5. Its separate review blocker must
  not be presented as the reason teacher preparation is blocked.

## Proposed experiment

- Teacher: OpenAI gpt-6-luna through the Responses Batch API.
- Pilot remains 250 seeded training questions, four independent candidate
  requests each. Report pass@1, pass@2, pass@3 and pass@4 in predeclared candidate
  order, not reordered after correctness is observed.
- Provisional full-run preference: two candidates per question. Decide the
  actual N and k in D18 at Gate C using pilot evidence; no full run beforehand.
  D10's maximum two training candidates per question remains unchanged.
- Preserve the zero-shot worked-solution request and boxed final answer. Send
  only training question text, never human solutions, gold, validation/test or
  parameterized material. Disable tools, browsing and retrieval.
- Proposed reasoning effort: none, matching the original non-thinking intent.
  Confirm supported sampling and token-limit controls before freezing revised
  D11; do not silently forward Qwen-specific top_k/enable_thinking/seed fields.
  Choose a billed-output limit and explicit pilot spend bound before submission.
- Keep raw and verified comparisons, completion-token budget matching, scorer,
  reasoning audits, Gate C and downstream pool gates intact. Record the new
  teacher identity honestly in metadata and reports; never label it Qwen3.

## Proposed implementation contract after readiness passes

1. Prepare: use load_split('gsm8k_train') and the reviewed renderer; generate
   stable custom IDs containing run, problem and candidate index. Freeze the
   selection/config/request hashes and manifest. This phase needs no API key.
2. Submit: load OPENAI_API_KEY locally from ignored .env only when needed.
   Never log it. Upload JSONL with purpose=batch and create a /v1/responses
   batch using the 24h window. Persist file/batch IDs immediately. An existing
   submitted manifest must prevent duplicate submission after restart. Stop
   for an ambiguous submission result rather than guessing it failed.
3. Monitor/download: keep batch ID, status, request counts and raw output/error
   files under ignored data/teacher/gpt6_luna. Save hashes and provider request
   IDs. A completed batch can still contain failed individual requests.
4. Ingest: map responses by custom_id, never row order. Reject unknown/duplicate
   IDs, missing candidates and schema mismatches. Distinguish failed, expired,
   refused, incomplete and successful requests; preserve their actual statuses.
   Extract final assistant text separately from reasoning/other output items.
   No fabricated finish reasons or token counts.
5. Retry: build a separate manifest for unresolved requests only; retain lineage
   and cost accounting. Never resend successful candidates or retry indefinitely.
6. Export: atomically write resumable shards of 250 problems containing question,
   candidate text/status, measured teacher/student lengths and provenance.
   Count student tokens with the pinned student tokenizer. Record API usage,
   billed reasoning usage, model identifier and backend metadata where exposed.
   Fixed selection seeds do not imply deterministic hosted generation.
7. Report: after HO-07 is available, score against training gold locally and
   report candidate accuracy, ordered pass@k, reasoning audit needs, output
   lengths, truncation, formatting, duplicate candidates, actual billable usage
   and projected full-run cost. Only measured results enter reports.

Tests must use synthetic inputs/fake transports and demonstrate train-only
access, no gold leakage, shuffled responses, failed/expired requests, duplicate
submission prevention, interrupted ingestion, deterministic request preparation,
secret redaction and preserved raw evidence. Real API acceptance remains distinct.

## Decisions and handoff updates required

Review a consistent change to T3.5, D11, teacher revision/provenance policy,
teacher paths and downstream Qwen-specific labels. Adapt the pilot report and
HO-11 definition if needed. Extend the existing spend rules to API billing with
an explicit cap; an API key alone is not permission to spend. Do not decide D7
or full-run D18 before the pilot. Do not relax HO-07 or the T2.6 agreement gate.

Current vendor references (not proof of this project's integration):
- https://developers.openai.com/api/docs/guides/batch
- https://developers.openai.com/api/docs/models/gpt-6-luna
- https://developers.openai.com/api/docs/guides/reasoning
- https://developers.openai.com/api/docs/pricing

Luna Batch quality, actual usage, supported request fields and account limits
remain unverified for this project. No prompt bundle, dataset upload, batch or
paid inference has been created by this proposal.
