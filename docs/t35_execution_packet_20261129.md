# T3.5 execution preparation packet — 29 November 2026

30 November update: PR47 now contains the single consolidated governance patch.
After its genuine joint adoption, T3.14 will permit fixture implementation before
HO-07; all original T3.5 real integration/execution and paid/transfer guards remain.
The previous statements about coding being blocked describe the still-active
graph until that adoption. The 96-generation HF pilot has completed per Rayyan;
Rija's human review/D21 and HO-07 publication remain separate.

Scope: CPU documentation only, as Rayyan. This packet authorizes no implementation while blocked, API request, data upload, paid compute, GPU job or governance change. It contains a proposed execution design, not measured teacher results. Repository preparation and tracker evidence are handled separately through the official workflow.

## Current evidence and readiness

Local `main` and cached `origin/main` both resolve to `9f2fc6920721d5f54e74ef52289252645a3099a7` at inspection. No fetch/pull or live PR query was performed; remote status may have advanced. Local history proves PR #33 merged at `16b8d8ce98bf52b0c4b23b028cf8a4bce249b126`. D11 is DECIDED. BL-0016 is closed for policy adoption only. Historical proposal filenames and their pending-adoption prose are not current readiness evidence.

The local/cached proposal branch `codex/T3.5-readiness-luna-proposal` is policy preparation, with local head `92c3fcbf9e637590248df6a367470023d5ee1690`; cached `origin/pr33-review` is `a4990b8fe4d499f9c3534105e086c45efd845081`. Its diff against main has no additional implementation. Main and that proposal tree contain only `src/tinymath/teacher/__init__.py` in the teacher package. `configs/teacher.yaml`, `scripts/gen_teacher.py`, `scripts/teacher_pilot_report.py` and teacher implementation/tests are absent. Path history across available refs shows only the original scaffold for the requested implementation paths. No separate teacher implementation PR is evidenced by these local refs; this is not a claim about unpublished or newly remote work.

`.lead` is `rayyan`. The repository `.venv/Scripts/python.exe scripts/coord/check_ready.py T3.5` prints **BLOCKED: HO-07 (evaluation-harness) has not been created by rija**. There is no `handoffs/HO-07.md` or `state/tasks/T3.5.yaml`. The default `python` lacks PyYAML; the existing repository environment can run the readiness check, without installing anything. The readiness result is evidence of a dependency block, not permission to implement fixture code.

In `tasks.yaml`, HO-01/HO-03/HO-07 and D11 are base prerequisites. Only Gate C and D7/D18 are in T3.5 `after_partial`. Consequently `after_partial` permits the pilot before those finish conditions once base readiness passes; it does **not** defer HO-07 or allow fixture implementation while HO-07 is missing. `COORDINATION.md` permits early fixtures only for prerequisites actually placed in `after_partial`. Do not borrow T4.1's different exception. A docs-only plan can be reviewed now without consuming or replacing the missing harness.

The dependency route is Rija's canonical T2.10 → D21 → T2.11/H19/T2.7 → actual Gate A signature/tag → HO-07 publication, then Rayyan verification/acknowledgement as required by the registry and fresh T3.5 readiness. The deferred T2.6 substitution issue and BL-0013 are not reinstated as HO-07 prerequisites. D7/D18 remain TBD until the real teacher pilot/Gate C. CPU classification and adopted D11 do not authorize spending.

## Smallest permitted next actions

1. Review this packet and the adopted D11 contract while Rija completes the existing canonical route. Preserve the dependency block; no new infrastructure or replacement scorer.
2. Once HO-07 exists, verify/acknowledge it through its supported lifecycle. After its actual cause is removed, the eligible lead must close BL-0021 using `scripts/coord/blocker.py close BL-0021 --resolution "<actual HO-07 verification/acknowledgement evidence>"`, commit/push that coordination update and synchronize main. Then rerun T3.5 readiness using the existing environment before implementation. Publication alone does not clear an open blocker.
3. If readiness passes, implement the existing planned teacher module, thin CLIs, config and CPU tests on the appropriate Rayyan implementation branch; use synthetic five-problem fake transport, the shared renderer and accepted scorer. Review all fixtures below before requesting any paid stage.
4. Only a separately authorized bounded field/account preflight can establish actual API acceptance. Pilot and full generation each require their own concrete request/USD/data-transfer authorization. No command in this packet submits anything.

## Fixed scientific request contract

Use OpenAI `gpt-6-luna`, Responses Batch, independent requests with no previous-response/conversation state. Preserve unchanged shared zero-shot/default-system message content; bind exact role/message bytes. Do not serialize HF chat tokens. Adopted fields are `reasoning.effort=none`, `temperature=0.7`, `top_p=1.0`, `max_output_tokens=768`, text output, disabled tools/retrieval and `store=false`. The inert proposed config additionally records `tools: []`, `tool_choice: none`; their exact serialized acceptance must be checked, not assumed. Never forward `top_k`, `enable_thinking`, hosted `seed`, `n` or `max_new_tokens`. Unsupported fields or model/settings drift stop the stage for review, without silent omission or conversion.

The pilot is **250 seeded GSM8K train problems × four independent candidate requests = 1,000 planned candidate slots**, with unchanged pilot/full settings. This is the required design, not evidence that requests exist or ran. Keep seed 0 for local selection/order as in the inert review schema. Preserve ordered candidate indices for pass@1/2/3/4. The training-use cap remains two per problem; full-generation N/k is selected through D18 at Gate C, preferring all 6,973 train problems at k=2 if the measured conservative cost/time fits. Reduce N deterministically only within adopted rules, never below 2,000; inability to fit 2,000 × 2 requires a new joint decision. Do not reduce required pilot size, audits or gates to meet the deadline.

## Train-only transfer and supported-field preflight design

Before any transfer, freeze an allowlist schema sourced only through `load_split('gsm8k_train')`: problem identity for local matching and the question transformed by the shared message builder. Provider payload contains only the approved messages, model and controls. Keep solutions, gold, hints, few-shot examples, validation/test/parameterized rows, private templates, local filesystem paths and secrets outside provider files. Local scoring joins train gold after collection through accepted HO-07. A local manifest records allowed source/split hashes and selected IDs; do not publish raw training requests or provider private IDs in shared docs.

Preflight first validates exact request schema offline with fixtures. It must fail closed on forbidden fields/data, nonfinite accounting, duplicate IDs, unsupported settings, or absent authorization. Current official documentation and actual account/model/Batch constraints must then be reviewed for the exact transport and serialization; public tier limits or the 28 November doc review are not proof of this account's capabilities. Freeze source/config/message/request hashes and the reviewed price/limits snapshot before paid submission.

An explicitly authorized bounded live preflight should use the smallest approved question-only train subset and exactly the intended pilot controls. Its exact number of requests, attempt ceiling, token bound, USD cap, transfer scope and expiry must be specified in the authorization; none is selected or approved here. Retain field rejection/error details, returned model and real statuses. Rejection or drift stops before bulk upload; a successful standard Responses probe alone does not prove Batch-route/account acceptance. Every live probe consumes its own reserved liability and is counted separately from the 1,000-slot scientific pilot unless a later explicit reviewed rule establishes compatible reuse.

## Manifest, idempotency and resume design

Prepare a canonical local manifest with stage/run ID; source commit; code/config/prompt/input hashes; train split manifest hash; ordered selected problem IDs and candidate indices; requested model; approved endpoint/controls; SDK version; price/authorization snapshot hashes; attempt ceiling; reservation bound; and shard boundaries. Selection seeds fix local sampling only, not hosted generation.

Derive a stable logical candidate ID from the frozen stage/input/config identity plus problem ID and candidate index. Give each physical attempt a unique `custom_id` bound to that logical ID and attempt index, with deterministic length-safe encoding checked against current provider constraints. Never infer response correspondence from result order. Preserve a private mapping and full attempt lineage; changed messages/config require a new run identity and review, not reuse of an old candidate ID.

Atomically persist dispatch intent and liability before upload/submit; persist provider file and batch/submission IDs before polling/retry. On restart reconcile recorded IDs with provider state under the approved transport; an ambiguous submission stops for inspection rather than blindly resending. Import raw response/error bytes with IDs, requested/returned model, timestamps, status/incomplete/refusal/error detail, usage and any actually exposed backend fingerprint. Missing fields remain unavailable. Enforce unique expected IDs; quarantine duplicate/unknown IDs and flag missing slots.

Only unresolved transport/provider failures may receive separately bounded authorized retries; wrong mathematical answers are not retryable errors. Never regenerate a successful candidate. Reconcile partial, expired and canceled work, retain failures distinctly and charge completed work even after cancellation. Atomically export completed 250-problem shards under ignored `data/teacher/gpt6_luna/`, with manifests and integrity hashes. Resume from persisted raw output as authoritative input, not hosted regeneration. API billing tokens and pinned student completion-token counts stay separate.

## Spend envelope without invented prices or approvals

Current account access, spent USD, outstanding liabilities, remaining-chain reservation and provider input-token bound are **not verified in this packet**. Public documentation was refreshed by the primary agent on 29 November; the concrete proposed envelopes below remain unapproved. No actual pilot cost or completion time is asserted.

For a reviewed per-attempt provider input-token upper bound `B_in`, output cap `768`, current applicable USD-per-million rates `p_in`/`p_out`, and worst-case additional applicable charge `F`, reserve

`L_attempt = (B_in * p_in + 768 * p_out) / 1,000,000 + F`.

Use no cache savings; include any applicable cache-write, regional or other fees explicitly without double counting disjoint usage categories. If rates vary by request, sum individual bounds. For an authorized attempt ceiling `A_j` for candidate j, reserve `sum_j A_j * L_attempt_j`, counting initial attempts and retries. Preflight adds its separately approved bound. Pilot planning begins with 1,000 logical candidates, but no attempt ceiling is invented here. Reasoning usage already included in output is not billed twice.

Before dispatch require finite nonnegative verified prices/bounds and

`paid_spend_to_date + all_existing_inflight_reservations + new_stage_worst_case_liability + remaining_chain_reservation <= applicable_project_cap`.

Also require the new stage liability fits its explicit USD cap and request/attempt caps. Reconcile consumed reservations to actual billed usage without counting the same attempt twice. D16 preserves US$40 planned paid compute plus US$10 failed-core reserve, total US$50 shared by API and GPU; the reserve is not an automatic new teacher allowance. The stage authorization must name available cap/reserve use and signed ledger snapshot. Unknown ledger balances, prices or limits mean no submission. Cancellation does not enforce a spend cap.

The reviewable authorization envelope must contain stage name, exact manifest/config/request hashes, question-only transfer scope, endpoint/model, price/account-limit snapshot, token ceiling, logical request count, total attempt ceiling, retry scope, USD cap, whole-chain reservation, validity window, stop conditions and human authorizer. All currently unknown values remain unapproved until supplied and verified.

## Acceptance and deadline decisions

CPU acceptance after readiness: synthetic five-problem fake transport; forbidden split/gold checks; unsupported-field rejection; interrupted/ambiguous submission recovery; shuffled/duplicate/missing responses; refusal/incomplete/error separation; bounded retries; atomic shards; credential redaction; disjoint usage accounting and reservation-aware caps. Passing these establishes CPU behavior only.

Real pilot report: all 1,000 planned slots remain denominators; terminal failed/refused/missing slots are unsuccessful for accuracy and ordered pass@k. Report per-candidate accuracy; ordered pass@1/2/3/4; format, truncation and duplicate rates; student mean/p90 lengths; human quality review; actual usage/USD, success/failure/retry rates; submit-to-terminal and exposed queue times; requests/s and billable tokens/s; account constraints and model provenance. Successful-only accuracy is supplementary. API GPU hours/memory are not observable and remain not-applicable. Per-candidate accuracy below about 60% triggers prompt/scorer investigation, not automatic rerun or settings changes; length above the working cap goes to humans for D7. Material settings changes require joint review and a fresh pilot.

Use actual pilot throughput, queue/service latency and bounded retries for deadline projection, clearly labeled as projection. No completion promise follows from Batch's documented 24-hour window. Gate C and D7/D18 depend on real evidence; full generation also needs a new spend/transfer envelope. At the deadline, report documentation, CPU implementation if later permitted, actual preflight, pilot and full-run evidence separately. Do not claim completion from merged policy or mock passes.

## Verification boundary

The initial implementation audit used local files and cached refs; the primary agent subsequently fetched origin and refreshed public API documentation. No account inspected, secret read, train row loaded, request materialized, data uploaded, paid service called or GPU used. Readiness was rerun with the existing environment. Coordination and documentation commits do not imply experiment acceptance.

## Concrete proposed envelopes for human review

Public documentation refreshed 29 November: [Luna model](https://developers.openai.com/api/docs/models/gpt-6-luna), [pricing](https://developers.openai.com/api/docs/pricing), [Batch](https://developers.openai.com/api/docs/guides/batch). These support Responses/Batch and reasoning effort none; standard input/output rates are $0.10/$0.50 per million tokens, with Batch at half. The Batch table lists input/cache-write rates up to $0.125/M; regional processing can add 10%. This does not establish account access or exact field acceptance.

Propose a provider input bound of 4,096 tokens per request (including system/framing) and existing output cap 768. Verify the input bound before dispatch with a supported provider counting method; student token counts are insufficient. This is a refusal bound, not permission to truncate or change the prompts. If the bound, price or fee applicability is uncertain, do not submit.

For a conservative Batch planning ceiling with no cache savings:
`(4096 * 0.125 + 768 * 0.25) / 1000000 * 1.10 = $0.0007744/request`.
Input/cache categories must be disjoint; any additional applicable fee requires a corrected reservation.

| Stage | Proposed total attempts, with no retries | Conditional arithmetic ceiling | Proposed USD cap |
|---|---|---|---|
| Field preflight: one standard Responses and one Batch probe | 2 | $0.0030976, conservatively applying input $0.25/M and output $0.50/M plus 10% to both attempts | $0.01 |
| D11 pilot, 250 x 4 | 1,000 | $0.7744 | $1.00 |
| Possible minimum full case, only after Gate C/D18 | 4,000 (2,000 x 2) | $3.0976 | $4.00 |

The standard preflight input reservation is a deliberately conservative planning rate twice the highest Batch input/cache-write rate, not a claimed account charge. These caps total $5.01 if all three stages are separately adopted; full N/k remains undecided. They exclude no applicable fees and authorize no submission. Extra attempts require separately approved bounded retry liability. Exact request/manifest/source/price hashes, expiry, transfer scope and a verified whole-chain ledger reservation must accompany each actual approval. Keep the original D16 $40 planned/$50 total paid limits and separate API/GPU ledgers. No measured throughput or completion forecast is available before the pilot.

Deadline transport proposal (same PR47 amendment): permit bounded concurrent
standard Responses with identical D11 scientific settings and one frozen route
for pilot/full. Batch's two sequential 24h windows can consume the remaining
time before 2 December without allowing teacher review/training/evaluation.
This is a schedule risk; actual standard throughput/account access is unverified.
Initial concurrency is at most four, further limited by measured account RPM/TPM
and latency. Honor Retry-After, count SDK retries inside the attempt cap, reconcile
ambiguous submissions and never regenerate successful candidates.

Using the conservative standard planning rate already stated above gives
$0.0015488/attempt: 1,000 pilot attempts reserve $1.5488 (proposed cap $2), and
4,000 possible full-case attempts reserve $6.1952 (proposed cap $7). The $7 cap
does not cover all 6,973 x two. These conditional, no-retry envelopes require
joint transport adoption plus later exact account/manifest/price/token/ledger/
transfer approval. They do not select D18 or authorize any call.
