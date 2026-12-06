# T3.5 one-run project-lead authorization

Date: 2026-12-06

Authorizing lead: Rayyan Merchant (project lead)

Authorization source: direct project-lead instruction in the Codex conversation.

This is a one-run exception for the full T3.5 teacher-generation run using the existing December 2 manifest. It authorizes the training-question transfer to the configured OpenAI Responses endpoints and generation workload after all executable checks pass. The final launch record must bind this authorization to the canonical manifest digest, final envelope digest, current clean `main` commit, and source expiry.

For this run, a manually supplied RPM, TPM, whole-chain balance, and Rija's additional HO-01 acknowledgement are not project-level launch prerequisites. This does not state or imply that Rija acknowledged HO-01. BL-0022 and the handoff's acknowledgement field remain unchanged for other consumers. The official T3.5 `--finish` readiness command accepts only a hash-checked Rayyan authorization that names this run and skips only BL-0022; all other checks continue to run.

## Controls that remain

- The canonical manifest stays unchanged at SHA-256 `c5d8b8bdfd1f1e55312795d3a6493cd43e5443cdc3513ad47949333900474507`.
- Keep the 2,000 training problems, two candidates each, exact 500 completed pilot-response reuse, at most 3,500 new generations, and at most 1,750 new input-count calls.
- Keep D7's 240-token cap, train-only data, and exclusion of gold answers and all validation/test data.
- Keep the adopted stage spend cap, request/count caps, conservative published price references, request expiry, source-commit binding, concurrency ceiling, per-request durable intents, raw response receipts, and actual provider response/header/error capture.
- A provider limit, quota/billing response, data-integrity mismatch, timeout, or unknown submission outcome stops the run. Unknown outcomes remain reserved and are never automatically resubmitted. Do not retry sooner than a provider `Retry-After` response allows; unresolved/ambiguous records require reconciliation.
- Preserve every raw teacher output, including incorrect, refused, incomplete, and unextractable outputs. No correctness, verifier, or reasoning-quality filter is applied to V3b.

The user confirmed sufficient account capacity and removed screenshot and manually supplied rate-limit requirements. The envelope must not contain invented RPM, TPM, or whole-chain values. This record makes no claim about a numeric provider limit or balance. Provider-enforced limits remain authoritative; HTTP errors and rate-limit headers are captured, and a blocking provider response stops execution safely.

No separate approval is to be solicited after the exact envelope and source-bound Rayyan launch record pass readiness. A valid API credential and provider connectivity are still technical execution requirements; the credential must be supplied through the local environment or ignored `.env`, never stored in the repository or exposed in a handoff.
