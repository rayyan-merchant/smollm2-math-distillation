# progress log: rija

Append only your own entries (one per task step). Format:

## <date> T<id> <state>
- Files: ...
- Commands run: ...
- Tests: <passed/failed counts>
- Open questions / next step: ...

## 2026-11-12 T0.4 partial (implementation verified; peer review next)
- Rija explicitly approved acknowledging HO-01 and HO-02. Both verified against
  their published hashes, and acknowledgements plus task start were pushed to
  main in eb3d7f6. Lead identity and the ownership hook are configured for Rija.
- Files: `src/tinymath/data/loaders.py`, `tests/test_no_test_access.py`,
  `docs/loaders.md`; implementation branch `rija/T0.4-loaders`.
- Implemented six local split readers, the two-part test-answer lock before I/O,
  immutable source-revision validation, strict question-only decontamination
  exports, and source guards against direct test access and agent data imports.
- Revision integration exercises the real local loader and confirms missing or
  mutable pins fail before export access; the configured SHA reaches its reader
  explicitly. This is not a Hub download test. Upstream downloaders still need
  their own explicit `revision=` handling and artifact provenance review.
- Tests: `python3.12 -m pytest tests/test_no_test_access.py -q -p no:cacheprovider`
  passed 68; `python3.12 -m pytest tests envs/test_revisions.py -q -p no:cacheprovider`
  passed all 156, including live coordination simulations (210.85 seconds).
  Ruff 0.17.4 passed `src tests envs` and `scripts/pin_revisions.py`. Graph
  validation, generated task documentation and ownership checks passed.
- Bytecode was routed outside handoff directories. No real datasets, benchmark
  answers, model weights, GPU jobs or paid resources were accessed. Published
  utility/environment artifacts were preserved.
- Next: another lead reviews and merges the implementation. Rija then pulls main,
  checks finish-readiness, marks T0.4 done with merge/check evidence, and creates
  the HO-03 draft through the coordination scripts. Publication remains a human
  action. BL-0001 remains open pending review/confirmation; Rayyan must also
  review revision pins and complete T1.1 before HO-04.
- Integration contract: normalized MATH-500 export at `data/raw/math500.jsonl`;
  HO-09 question-only ids prefixed `param_dev_` / `param_test_`. These conventions
  are documented for the upcoming producer implementations, not claimed as
  verified against nonexistent upstream exports.

## 2026-11-12 T0.4 done; HO-03 draft
- User reported PR approval; GitHub confirmed PR #5 merged at e35382a. Pulled
  main and confirmed the loader, tests and documentation match the tested branch.
- Fresh merged-code verification: 84 tests passed (68 loader/access tests plus
  16 revision tests); Ruff passed. The unchanged full implementation previously
  passed all 156 tests, including live coordination simulations.
- Finish-readiness passed. Marked T0.4 done through task.py with merge and test
  evidence, then created HO-03 through handoff.py and completed its body using
  the coordination read/write helpers. Both recorded artifact hashes verify.
- Next: Rija reviews and authorizes publishing HO-03; Riya then verifies and
  acknowledges it before use. BL-0001's loader dependency is now implemented and
  reviewed; closure awaits human confirmation. Rayyan's pin review and T1.1
  completion remain separate. No real dataset, held-out answers or GPU job used.

## 2026-11-12 HO-03 published; BL-0001 closed
- Rija explicitly approved handoff publication and blocker closure. Pulled current
  main and reverified both HO-03 artifact hashes before acting.
- Published HO-03 through handoff.py: READY. It contains git artifacts only;
  no external data transfer was needed. Riya must verify and acknowledge her copy.
- Closed BL-0001 through blocker.py with the reviewed loader/revision integration
  evidence. Rayyan still owns pin review, T1.1 completion and HO-04 publication.
- No code or test inputs changed; prior merged-code verification remains 84
  focused tests passed, with the unchanged full suite previously at 156 passed.

## 2026-11-14 T2.4 partial (CPU scorer ready; real validation pending)
- User directed starting T2.4. Pulled current main, confirmed Rija identity,
  acknowledged bootstrap inputs and decided D4, checked readiness, and started
  through task.py. Task start was pushed to main in 143675c. HO-04 acknowledgement
  is still a separate human action; it does not block this task.
- Files: `src/tinymath/eval/scorer.py`, `src/tinymath/eval/discover_scorer.py`,
  `tests/test_scorer.py`, `docs/scorer.md`; branch `rija/T2.4-scorer`.
- Implemented balanced last-box/marked-answer extraction, D4 normalization,
  immutable extraction/item-score records, separate truncation/format flags,
  Math-Verify comparison and a numeric fallback with relative tolerance 1e-6.
  An optional benchmark argument preserves MATH-500 symbolic/percent behavior.
- Ran actual installed API discovery with pinned math-verify 0.9.0,
  latex2sympy2_extended 1.11.0 and SymPy 1.14.0 in temporary dependencies. Recorded
  plain/boxed/fraction parses, percent semantics, scientific-notation parsing,
  and tiny opposite-sign rounding behavior. Numeric guards/canonical fractions
  protect GSM8K/param comparisons; MATH-500 preserves symbolic units and commas.
  Discovery notes are separate so HO-01's hashed API notes remain unchanged.
- Verification: initial complete suite including live coordination simulations
  passed 242 tests with 2 real-validation cases explicitly skipped (211.19 s).
  After three additional scorer regressions and MATH-500 normalization fixes,
  final scorer plus test-isolation tests passed 157 (89 scorer, 68 isolation),
  with 2 real-validation cases skipped. Final broad non-live suite passed 243,
  with 2 real-validation skips and 2 unchanged live tests deselected (44.37 s).
  Ruff passed for all src/tests/envs; graph validation and generated docs passed.
- Synthetic conversion/mutation checks are not represented as real-data
  acceptance. Two opt-in tests enforce a usable HO-06 before reading validation,
  then check all 500 converted gold solutions and first-significant-digit
  mutations. T3.1's converter is used when available; otherwise T2.4's explicitly
  permitted local conversion fixture is used. No replacement split is created.
- Marked partial and opened BL-0002 waiting on Riya's HO-06. After Rija verifies
  and acknowledges locked splits, run `TINYMATH_SCORER_ACCEPTANCE=1 python -m pytest
  tests/test_scorer.py -q` in the evaluation environment. Peer review/merge is also
  pending; do not finish T2.4 or create HO-07 before all acceptance requirements.
- No real benchmark questions/answers, model weights, GPU jobs or paid resources
  were used. Published HO-01/HO-02 artifact hashes still verify.

## 2026-11-15 repository review; T5.1 partial (verified, awaiting peer review)
- Fetched current main and tags, then pulled b322871. Riya's raw discovery
  implementation/manifest merged in PR #9; neither HO-05 nor HO-06 exists yet.
  PR #7 (scorer) is still OPEN/DRAFT. BL-0001 is closed; BL-0002 remains open.
- HO-04 is READY and its hash matches, but Rija acknowledgement is still a human
  action pending authorization. D7, D9, D18 and D19 remain TBD. T2.3 and T2.4
  cannot proceed without the real locked splits; no acceptance was bypassed.
- User authorized continuing Rija's tasks. Selected independent READY T5.1,
  started through task.py, and pushed its start record to main in 822d667.
- Files: `src/tinymath/eval/stats.py`, `tests/test_stats.py`, `docs/statistics.md`;
  branch `rija/T5.1-statistics`, implementation commit b3e3bd8 (before rebase).
- Implemented Wilson intervals; paired a-minus-b percentile bootstrap with local
  RNG and batched draws; complete-template resampling retaining unequal cluster
  sizes; exact two-sided binary McNemar; and aligned per-item seed averaging.
  Inputs are validated, and McNemar refuses fractional seed averages.
- Verification: 64 focused statistics tests passed. Full repository plus pinning
  tests: 220 passed with no skips (208.84 s), including live coordination tests.
  Ruff for src/tests/envs, graph validation, generated docs, ownership and
  whitespace checks passed. All acceptance cases in T5.1 were exercised.
- Finish-readiness passed, but marked partial pending the required peer review
  and merge. Another lead reviews/merges; Rija then pulls main, checks finish
  readiness, and marks T5.1 done with reviewed merge/test evidence.
- No real dataset contents, model weights, paid compute or GPU jobs were used.
  Source review confirms the new raw MATH-500 export matches the loader contract;
  this is not a claim that unprovided external artifacts were verified locally.

## 2026-11-15 HO-04 acknowledged
- Rija explicitly approved acknowledgement. Pulled current main and verified
  `configs/revisions.yaml` against the published HO-04 hash, then recorded the
  acknowledgement through handoff.py. No revision pins or source files changed.
- This clears Rija's acknowledgement obligation for HO-04. Missing HO-06 and
  scorer review/acceptance requirements remain separate and unchanged.

## 2026-11-16 GATE_B signed by Rija (explicit authorization)
- User explicitly requested pulling new code and recording Rija's Gate B sign-off.
  Pulled main; it was current at 8e2f908. Reviewed the merged split-generation and
  cross-split overlap-check source, T2.2 completion evidence and HO-06 draft.
- Verified the two committed HO-06 artifact hashes; recorded counts are 6,973
  train / 500 validation / 1,319 test, seeds 42/43, with five unique exemplar IDs.
- Recorded Rija's signature through gate.py with an explicit evidence note. The
  actual JSONL split exports are not present locally; no local dataset-content
  check or complete external-directory hash verification is claimed.
- Remaining: Rayyan's Gate B signature, the splits-locked tag, external artifact
  transfer and Riya's HO-06 publication. Rija verifies the full handoff after
  transfer before acknowledging or consuming it. No other signature was recorded.

## 2026-11-16 T2.3 partial; prompt fixtures and pinned tokenizer verified
- Pulled updated governance through 0a04f96. T2.3 now permits template/fixture
  work before finish handoffs; started the READY task through task.py and pushed
  its start record in 3099573. HO-06 is still DRAFT, its external files are absent
  locally, and BL-0002 remains open. Scorer PR #7 is still a draft. Statistics
  PR #10 was marked ready for peer review; its reviewed merge remains pending.
- Files: `configs/prompts.yaml`, `src/tinymath/eval/prompts.py`,
  `src/tinymath/eval/make_golden.py`, `tests/golden_prompts.txt`,
  `tests/test_prompts.py`, `docs/prompts.md`; branch `rija/T2.3-prompts`.
- Loaded only the HO-04 pinned student tokenizer with Transformers 5.20.2 and
  tokenizers 0.23.3 into an external temporary cache. Extracted default A by
  comparing implicit and explicit rendered probes, then confirmed byte-identical
  native behavior. No default-system literal was typed into the generator.
- Implemented zero-shot, V1 and exactly-five-example message construction;
  default/math selection; native template hashing; shared training/inference
  rendering with prefix checks; and refusal to rewrite live HO-07 artifacts.
  Generated 12 golden renders using three original synthetic fixture questions
  and five explicitly synthetic exemplars. Real locked exemplars were not used.
- Verification: real-tokenizer prompt suite passed 37 tests, with one explicitly
  skipped locked-exemplar check. Generator --check passed against actual cached
  tokenizer assets. Changed-file Ruff passed; graph/docs checks passed. Full
  suite: 192 passed, 1 skipped, 1 existing failure in the source-access guard due
  to Riya's merged data/splits.py. Full Ruff also reports I001 and E501 in that
  existing file. No guard or producer source was changed to hide these failures.
- Marked T2.3 partial. BL-0003 requests a human governance ownership entry for
  the specified scripts/make_golden.py wrapper; the generator itself is runnable
  as an owned library/CLI module. BL-0004 requests Riya resolve the source-access
  contract conflict and existing lint findings. Finishing still requires peer
  review, usable HO-06, and the opt-in locked-exemplar acceptance test.
- User requested checking GitHub before pushing new Rija work. Fetched all tags
  and confirmed Rayyan Merchant already pushed annotated `splits-locked`, tag
  object 134dd460 at commit 96ca6953. The remote Gate B record contains all three
  signatures. Corrected the earlier local-only missing-tag report. No duplicate
  tag was created; the gate tag is no longer a missing prerequisite.
- No model weights, real dataset contents, GPU jobs or paid resources were used.
  Published HO-01 API notes and utility artifacts remain unchanged.


## 2026-11-18 — HO-06 verified and acknowledged

Fetched origin/main and tags (cb2cca4). With Rija’s explicit authorization, downloaded only HO-06 data/splits artifacts from private shared storage into staging. All five file hashes/sizes and the external directory digest dc0b3de377411ea6d6f31e8e087daf054e85f63bc25d30781b3240258385aa2f matched; existing tracked locked files were byte-identical and unchanged. Installed missing local split files, ran `python3.12 scripts/coord/handoff.py verify HO-06` (all three artifact hashes match), and `python3.12 scripts/coord/handoff.py ack HO-06`. No held-out contents were inspected or evaluated. T2.3 remains blocked by BL-0003 (human ownership governance) and BL-0004 (producer source-access/lint issue); peer review of PRs #7, #10, #13 remains pending. BL-0002 is not closed by this acknowledgement: scorer real-data acceptance and review remain outstanding.


## 2026-11-18 — T5.1 finalized; T6.1 started

Fetched latest origin/main and tags. PR #10 merged at 8adaf97; reran `python3.12 -m pytest tests/test_stats.py -q -p no:cacheprovider`: 64 passed. `check_ready.py T5.1 --finish` passed and marked T5.1 done. T2.3 remains blocked by BL-0003/BL-0004; T2.4 by BL-0002. `check_ready.py T6.1` passed; started the independent CPU safe-calculator task, which provides HO-10 to Riya.


## 2026-11-18 — T6.1 calculator ready for peer review

Implemented `src/tinymath/agent/calculator.py`, `tests/test_calculator.py`, and `docs/calculator.md` on rija/T6.1-calculator (code commit e10d415). Exact Fraction arithmetic, AST whitelist, bounded integer powers/intermediate sizes, LaTeX/percent normalization, bounded equation extraction with source spans, rounded equation checking, shared boxed-answer extraction. All 86 focused tests passed, including mandated rejection cases, exact decimal regression, independent randomized rational comparisons, 3000 deterministic random inputs and dense 32768-character text in a subprocess with a 15-second timeout. Ruff and diff checks passed. Broad CPU suite excluding unchanged coordination simulations: 395 passed, 11 opt-in checks skipped, 1 pre-existing BL-0004 source-access failure in Riya-owned splits.py. Missing temporary Math-Verify dependencies were restored at their pinned versions under /private/tmp before that broad result; no host/project dependency changes. Graph validation and generated task-doc check passed. Marked partial pending another lead review/merge; after merge rerun calculator checks, finish readiness, mark done and draft HO-10. No real dataset contents, model weights, GPU jobs or storage uploads used.


## 2026-11-18 — T2.3 acceptance complete; BL-0002 authorized closure

Fetched main/tags, reviewed merged governance PR #15 and closed BL-0003/BL-0004. Verified HO-02, HO-04, HO-06 hashes. Added the now-owned scripts/make_golden.py thin CLI and updated docs/prompts.md (code commit 9427594). Real pinned-tokenizer and locked-exemplar prompt checks: 38 passed, no skips. CLI --check passed without rewriting fixtures/config/splits. Full tests plus envs/test_revisions.py with real prompt checks enabled: 355 passed, 2 scorer opt-in acceptance cases skipped, 180.73 seconds. Ruff over src/tests and relevant wrappers, graph validation, generated docs and diff checks passed. T2.3 partial only pending review/merge of completion wrapper; existing renderer PR #13 is merged. With Rija’s explicit asynchronous approval, closed BL-0002 because HO-06 is usable and PR #7 merged; scorer acceptance integration/checks remain to do before T2.4 can finish.


## 2026-11-18 — T2.4 real validation acceptance complete

Refreshed main/tags after authorized BL-0002 closure and confirmed T2.4 readiness. Fixed only tests/test_scorer.py acceptance integration to reconstruct the conversion input from each verified locked validation row’s reasoning and separate gold_answer; regression preserves working/calculator spans until conversion. Updated docs/scorer.md. With TINYMATH_SCORER_ACCEPTANCE=1, all 92 scorer tests passed: 500/500 converted golds correct and 500/500 mutated answers incorrect. T3.1 is absent, so the spec-permitted local conversion fixture was used. Broad integration with both real prompt flags and scorer acceptance: 330 passed, no skips, excluding unchanged coordination tests already exercised in the preceding full 355-pass run. Ruff over src/tests and existing relevant wrapper passed; an initial lint invocation included scripts/make_golden.py from the separate unmerged prompt-completion branch and was corrected to this branch’s actual files. Diff checks pass. T2.4 partial only pending review/merge of the acceptance follow-up. No scorer semantics, locked data, raw exports or final evaluations changed/read.


## 2026-11-19 — merged tasks finalized; authorized HO-03 replacement; evaluator started

Fetched main/tags and reverified merged PRs #14/#16/#17. Combined acceptance (real prompt tokenizer/exemplars and real 500-val scorer enabled): 308 passed, no skips; Ruff passed. Marked T2.3, T2.4 and T6.1 done with evidence. With Rija’s explicit approval, revoked/recreated/published HO-03 using coordination scripts, recording approved initial-preparation guard changes from PR #15, unchanged loader and unchanged HO-06 hashes. Closed BL-0005 after replacement verified. Riya must verify/acknowledge replacement; no acknowledgement was recorded for her. Prepared HO-10 DRAFT with 86-test calculator evidence; publication remains human-only and is not covered by this HO-03 authorization. T2.5 readiness now passes; started CPU evaluator logic, with two-engine GPU acceptance reserved for a human.


## 2026-11-19 — T2.5 CPU evaluator complete; authorized HO-10 publication

Implemented evaluator/configs/CLI, lazy HF and vLLM adapters, API discovery and docs/evaluator.md. CPU acceptance uses 20 synthetic validation rows end to end; tests cover held-out refusal before I/O, manifest/pin checks, prompt-only generation input, schema metrics/RunLog/manifests, ordered locked exemplars via producer converter, strict backend output contracts, checkpoint resume, idempotency/tamper refusal and adapter greedy/EOS/pin/padding behavior. 44 initial focused tests passed; full suite including unchanged coordination simulations passed 488 with no skips (184.71 seconds). Added two single-GPU metadata/no-GPU regressions; final broad integration excluding unchanged coordination tests passed 462 with no skips. This includes real prompt and scorer validation checks. Ruff/diff, graph validation and generated-doc checks passed. HF signature discovery succeeded locally with Transformers 5.20.2; vLLM actual discovery and both real 20-item engine runs remain human GPU work. Adapters use one GPU, float16, exact pins, 512 tokens and EOS-only stopping. No model weights or GPU jobs loaded; no fabricated benchmark results. T2.5 marked partial pending peer review/merge plus the documented human commands. Five-shot requires Riya’s T3.1 implementation. With Rija’s explicit asynchronous approval, verified and published HO-10; it is READY and awaits Riya’s own verification/ack. HO-03/HO-06/HO-10 hashes all match.


## 2026-11-19 — newest merged evaluator/converter reviewed; T2.9 started

Fetched newest origin/main and tags; evaluator PR #19 is approved/merged, Riya acknowledged HO-03/HO-10, T3.1 producer converter is merged. T2.5 still awaits its two human GPU runs; no agent GPU work was launched. T2.9 readiness and HO-02 verification pass; started independent CPU framework/template drafting. Actual parameterized templates and gold stay local under the explicit agents/RIJA.md rule; only generic framework, CLI and synthetic fixture tests will be proposed for shared review. H15 human review is a finish prerequisite, not a start prerequisite.


## 2026-11-19 — T2.9 framework/private drafts ready; H15 outstanding

Reviewed newest main: evaluator #19 approved/merged, converter #18 merged, Riya acknowledged HO-03/HO-10; no new governance changes. Rechecked converter/scorer/evaluator integration (157 passed, one producer opt-in skipped); real scorer acceptance uses the actual converter. T2.5 note now reflects only outstanding human two-engine GPU acceptance. T2.9 generic framework/CLI/docs/synthetic tests implemented, with exact rational checking, disjoint RNG namespaces, private isolation, strict question-only export, bounded uniqueness, hash-bound H15 approval and idempotent export. Actual catalog/helper/review files remain exclusively local under .git/info/exclude, never staged: 10 dev and 34 test drafts, all review-marked, 44000 independent checks; deterministic in-memory draft counts 50/204. Local H15 packet data/param/review/2026-11-19 contains 44 draft texts/source hashes and 20 blank-answer questions; no final gold exports or HO-09 artifact was created. Packet digest 4d0ea25cea21ae4efdeccb9e761c65f378ef05da0ad69015deebddb1c6050f80. All 42 focused tests passed; full suite including coordination and all Rija opt-ins: 551 passed, one producer opt-in skipped (183.57 seconds). Public/private Ruff, graph/generated docs, isolation/privacy and diff checks passed. Marked T2.9 partial pending shared framework peer review/merge and real human H15 review/hand solving, followed by guarded final export and HO-09 draft. H15 approval was not recorded by the agent.


## 2026-11-19 — PR #22 format-failure investigation awaits raw evidence

Fetched all latest branches/tags and reviewed PR #22 at 9768900, its worker, original summaries, receipt/discovery/evaluation logs and verification report through git show without merging it. Repository-wide tracked/ignored search confirms no raw predictions or checkpoints in this checkout; the PR tracks only native summaries/manifests and logs. Shared HF storage has no prediction artifacts. Rechecked all 176 prompt/scorer/evaluator tests with actual prompt/exemplar and scorer acceptance enabled: passed. All first-20 locked validation prompt token-ID sequences match native pinned tokenizer chat rendering/encoding; the initial comparison was normalized for the current BatchEncoding return type. No root cause or model-quality fix has been established. Temporary official Kaggle client was installed only under /private/tmp. Automatic approval initially rejected private evidence download as beyond repository-search authorization; after explicit user approval, the exact validation-only download reached Kaggle but the account was denied kernels.get access to the private notebook. No GPU job was launched, no predictions downloaded, no model/prompt/scorer/threshold changed, no old results overwritten. Opened a precise Rayyan blocker with expected two prediction hashes and required accessible evidence. PRs #21/#22 remain unmerged.


## 2026-11-20 — verified PR #22 receipt and diagnosed missing formats

Fetched latest code/tags and PR #22 delivery update (7714366). With existing explicit diagnostic-download authorization and Rija request to retry, downloaded only the pinned private HF archive revision 5f272073d0b147dd0b214ce67f5f952e435f35a9 to /private/tmp. Archive SHA256 7e48c8b9a4333dc5c0cc414b9769000f3ef6566caca5964ed7bd3722b1af2e7a, all six file sizes/hashes, available original output-manifest entries and immutable evaluated source files verify. Checkpoints were intentionally not transferred and are not claimed verified. All 20 IDs/golds/prompt hashes match locked validation, native prompt tokenization matches, and all 40 saved scores reproduce with unchanged scorer. All outputs omit boxes/required marker; 14 HF and 15 vLLM outputs use an explicit alternate final-numerical label. Both retain 0/20 and 20/20 format failures, one truncation. Nineteen raw texts match but no pair has two present extractions, so answer agreement is unavailable rather than 100 percent; this is not T2.6. Proximate failure is model output compliance; why it ignores instructions is not established and no code defect is demonstrated. Closed BL-0006 receipt-only condition following Rayyan instruction after verification. Added reproducible bounded archive audit, aggregate results only, unchanged-policy regression tests, and two unexecuted configs for existing V1/five-shot human format probes. No baseline prompt, scorer, threshold, old receipt or model weight changed; no GPU job executed, no raw/gold output committed. 58 evaluator tests and broad CPU integration passed (493 passed, 1 producer opt-in skipped; unchanged coordination simulations excluded). Ruff and diff checks passed. T2.5 remains partial pending shared review/human acceptance and measured remediation; no format-quality fix is claimed.


## 2026-11-20 — T5.2 fixture-only final-lock implementation started

Fetched latest origin/main and tags; no new remote source changes. T5.1 is done, HO-03 verifies and T5.2 readiness passes. Started code-only final evaluation guards and synthetic fixture tests. No real final evaluator or held-out data will be used. The earlier T2.5 execution criterion is both real 20-item engine runs; no extra zero-format-failure criterion is added. T2.6 agreement, T2.7/Gate A, and T2.8 baselines remain separate tasks. H15 actual human review remains required for T2.9.


## 2026-11-20 — T5.2 final lock code complete on synthetic fixtures

Implemented eval/final_eval.py, scripts/final_eval.py, docs/final_evaluation.md and tests in the existing owned tests/test_evaluator.py. Versioned freeze schema, exact tag-bound JSON/source/prompt/scorer/checkpoint/data checks, human T5.5/T5.6 readiness, fixture-root injection guard, permanent per-config seed journal and serialized mutex. All three benchmarks run once per seed via the guarded loader; failed/partial attempts remain consumed and cannot resume/overwrite; reruns point to the DECISIONS.md incident procedure. Inputs are rechecked during/end of execution. Symbolic Math500 and frozen custom-driver settings tested; V6/Q real driver integration remains for reviewed future system wrappers. All 70 evaluator tests passed, including 24 new final-lock cases. Full repository plus pinning suite with real validation/prompt acceptance enabled: 533 passed, one producer opt-in skipped (193.02 seconds). Ruff, graph/generated docs, diff and HO-03 checks passed. Only separate temporary synthetic Git roots/checkpoints/gold were used; no real frozen file/tag, held-out answers or model/GPU/final run. CLI --help only. Code task partial pending another lead review/merge, then fixture recheck and task.py done; real H05/freeze inputs are not prerequisites to finishing this code task. Also clarified next chain: T2.5 execution evidence review/merge then done; T2.6 100-item real engine agreement; T2.7/Gate A report and human signature/tag/HO-07; T2.8 baselines/ablation then human D19. T2.9 needs actual H15 template review plus independent 20-question hand solutions, not an automated/blanket sign-off.


## 2026-11-22 — T2.9 reviewed final export complete; HO-09 drafted

Updated main to merged PR #26 at 9556b66. H15 done and schema-v2 gate/source bindings verified with manifest 65c036ef700fdc06bdebef86ce526ed2ebe7b4f1223440a20671246cfda957c8. Exported 50 dev and 204 test rows locally, plus 254 question-only rows. 44,000 independent checks; 141 parameter tests pass with private acceptance; scoped Ruff passes. Determinism, disjoint templates/seeds, baseline identity/golds, precision, uniqueness, grammar, isolation and all export manifest bindings pass. T2.9 marked done via tracker. Created verified HO-09 DRAFT containing only the question-only artifact hash and aggregate evidence. Gold/catalogs/packet remain local and ignored; no data uploaded or model evaluation run. Human question-only upload/publication and Riya acknowledgement remain.


## 2026-11-23 — T2.5 complete; T2.6 real 100-item agreement fails

Updated latest main and verified HO-03/04/06. T2.5 execution acceptance recorded on main at 095756d with explicit user instruction; original poor accuracy/format evidence and later predeclared probes retained. Added tested 100-item agreement runner on PR #27. First private free T4 attempt completed HF100 then vLLM failed forked-CUDA initialization; preserved safe failure receipt, added explicit spawn (same method as prior successful evaluator), and reran both engines with identical IDs/prompts/token hashes/config/canonical sources. Version 2 COMPLETE: both engines100, sealed source/worker/payload/receipts and exact frozen environment locks verify. Formal agreement 1/100 (1%) vs required97%; HF99 and vLLM98 missing extractions, 99 disagreeing IDs saved; missing pairs never agree. CLI correctly exits1. T2.6 remains partial pending team review/remediation of strict output compliance, fresh pinned paired acceptance, and PR review. 108 evaluator tests and scoped Ruff pass; additional scorer/prompt/test-lock checks191 passed/11 optional skips. Task graph/docs pass. No raw output, gold, private catalog or prompt committed; no test/final evaluation or paid compute. Gate A/HO-07 remain blocked.

## 2026-11-25 — T2.6 registered diagnostic completed (Rija)

Following the user's explicit LAUNCH and subsequent review-and-work instruction,
both original private version-1 sessions completed on Tesla T4. Downloaded HF,
reverified both payloads/locks/source hashes and all eight 100-item arms, and ran
the single frozen analysis invocation after RESULTS READY. Exact actual inlet
hashes, arm orders/batch sizes and output hashes/counts verify. The 70-file
preservation snapshot retains 69 unchanged files and only the approved
record-only generation.py exception. No retry, replacement session or new arm.

Registered result: R3 / replay-nondeterministic, naming vLLM. Token replay:
HF 100/100, vLLM 92/100. Batch sensitivity matches: HF 84/100, vLLM 93/100;
order matches: HF 87/100, vLLM 85/100; cross-engine reference matches: 83/100.
Strict corrected numeric agreement is 0/100 in every registered comparison.
This is diagnostic evidence, not formal gate acceptance or a kernel-cause claim.

Evidence: results/runs/t26-self-agreement-results-01.json (exact aggregate),
t26-self-agreement-execution-01.json (sanitized execution/verification receipt),
and t26-self-agreement-review-01.md (interpretation, limits and unexecuted next
protocol proposal, including a draft Rayyan review request). Raw outputs/token
arrays remain private outside Git. Frozen parser/capture/decision fixture
validation: 29 passed, 144 unrelated tests deselected. No inference rerun.

BL-0007, PR #27, scorer, prompts, configs, locks and gates remain unchanged.
The frozen R3 rule requires escalation. Rayyan's environment/determinism review
and separate approval for previously excluded runtime-capture hooks and any
follow-up GPU protocol are needed before another run. Numeric output-format
compliance remains a separate blocker. No remote Git publication or team message
was sent; this result commit is local only.

## 2026-11-25 — T2.6 follow-up 02 proposal drafted (Rija)

At the user's request, prepared a detailed non-executable proposal and JSON plan
for runtime configuration capture plus a controlled V1 multiprocessing comparison.
Version-specific official vLLM 0.33.0 documentation/source identifies
VLLM_ENABLE_V1_MULTIPROCESSING as a candidate distinct from the retained spawn
start method. Current official batch-invariance requirements exclude the recorded
T4 capability 7.5 path from this proposal. These findings motivate review, not a
claim that the candidate fixes replay or numeric answer agreement.

Proposed six arms: vLLM MP=1 reference/replay, vLLM MP=0 reference/replay, and HF
reference/replay, in three fixed-order serial sessions. Same sealed 100-item
request, fp16, batch4, seed0, max512, model pins and frozen environment locks.
Draft specifies observer provenance/required fields, exact validity/outcome
precedence, resource/quota ceilings, queue/failure boundaries and no retries.
Rayyan owns the environment/T4 support/accessor review; Rija owns diagnostic
implementation and review. New instrumentation approval, CPU fixtures, FREEZE
and a separate LAUNCH are explicitly pending. No code or GPU execution changed.

Files: results/runs/t26-followup-proposal-02-DRAFT.md and
results/runs/t26-followup-plan-02-DRAFT.json. Verified JSON consistency, six unique
arms, completion/token/runtime/quota arithmetic, source-evidence hashes, exact
request/model binding and original 70-file preservation (69 unchanged plus the
already-approved generation.py exception). Documentation-only change; no new
inference, result reanalysis, tests or human approvals claimed. Source links are
in the proposal. BL-0007, gates, governance and frozen study 01 remain unchanged.

## 2026-11-26 — supplied review integrated; format pilot drafted (Rija)

Integrated the user's source-level review of Study 02. Retrieved the cited
vLLM 0.33.0 and Transformers 5.22.2 upstream release files without executing them
and recorded upstream-only hashes/capture points in
t26-observer-source-review-02-DRAFT.json. Effective core-client type, returned
post-update EngineCoreRequest sampling settings and HF decoding-dispatch capture
are proposed. Installed package hashes and runtime support remain unverified.
When explicitly asked about observer implementation, the user selected “Review
updated proposal first.” No implementation approval or human signoff inferred.

Prepared a separate one-candidate format-pilot proposal/JSON plan: 48 development
validation questions disjoint from the original formal 100 and reviewed prior
exposure inventory; no IDs selected yet. Current prompt control versus a final-line
instruction without a numeric example/boxed placeholder, paired across engines,
12 counterbalanced blocks of four; 192 planned completions. Specifies strict
numeric validity, matching valid pairs, truncation, correctness, constant-answer
red flags and independent human review. Existing scorer, formal 100-item checker,
production prompts/system A and token cap remain unchanged. Team governance
review, implementation approval, fixtures, FREEZE and separate pilot LAUNCH are
required; this is neither T2.8 nor D19 adoption.

Confirmed PR #27 still OPEN at cdbffcc61dc29cb78953542cee94b4986e6badcc. Counting
correction 2c3854b remains local and ready for separately authorized peer-reviewed
integration; no PR/blocker edit, push or merge. User-reported label counts 73/75
and original truncations 9/8 are attributed, not falsely reported as fresh analysis.
Original private prediction hashes still match the frozen plan.

Resource conflict documented: format-pilot conservative reservation 14,600 seconds
plus Study 02 14,800 totals 29,400 seconds (8 h 10 m), beyond the last recorded full
six-hour quota. Prioritize format-pilot GPU review and recheck actual accounting
and fresh quota before any later Study 02 submission; CPU/source reviews can
progress independently. No combined launch approval, paid compute or silent cap cut.

Validated JSON/prompt hashes, sample/design arithmetic, balanced block schedule,
resource totals, upstream-versus-installed provenance and unchanged original-file
hashes. Documentation-only work; no new GPU run, scoring, observer code, test data
access, team message or publication. Drafts remain for the user's review.

## 2026-11-26 — adopted approved two-lead work distribution (Rija)

At the user's instruction, fetched and reviewed main at
18351e6a54b4ac2f8dfe6e315e8eb588959c3294, including active role files, historical
Riya notice, ownership/task graph, handoff/gate rules and coordination instructions.
The prior shared Rija/Riya execution arrangement is superseded by this approved
two-lead distribution: Rayyan owns data/licensing/teacher/pools/training and shared
environments/utilities; Rija owns evaluation/inference/quantization/analysis and
clean-clone validation. This checkout's ignored local identity is now rija. New
work is attributed only to the active owner; Riya's historical evidence is retained.

Preserved all existing task branches, including the frozen diagnostic branch,
and integrated origin/main on rija/two-lead-integration (merge 73446bf). No frozen
study source, preregistration or plan differs from its c7eb064 bytes. Existing
T5.3 and former Riya T3.4 work remain on their preserved task branches; their
acceptance/integration is not inferred from readiness on this checkout. Rayyan
now owns review and completion of the former data deliverables. No new approval,
acknowledgement, handoff publication or task completion was fabricated.

Session owe/readiness checked under rija. T2.6 remains the immediate critical
workstream; format-pilot/observer drafts retain their pending review status.
Future governance requires both active humans; ordinary implementation review
comes from the other active lead. Existing acceptance thresholds, test locks and
FREEZE/separate LAUNCH requirements remain in force.

Validation after integration: graph definitions pass (73 tasks, 26 handoffs,
10 gates, 19 decisions; no deadlocks); TASKS documentation is in sync;
31 coordination tests passed in 176.90 seconds, including all three migration
regressions. No remote push, GPU execution or governance edit was performed here.

## 2026-11-26 — format-pilot review clarification revision 2 (Rija)

Applied the supplied three-point review to both Markdown and JSON pilot drafts.
Added a per-engine stop when the unrounded paired candidate-minus-control
correctness CI95 upper bound is below zero (10,000 paired draws, seed0); a bound
at zero does not trigger and a non-trigger does not prove noninferiority. Actual
GPU model fields are required. Different models label cross-engine counts as
hardware-confounded and exclude them from readiness; missing fields are invalid,
and matching but non-T4 models are a protocol deviation. All measured flags/counts
remain visible even if an earlier routing rule fails.

Added a whole-chain quota guard before spending pilot quota. Pilot reservation
14,600 seconds leaves only 7,000 from an unused 21,600-second allowance. Retaining
the historical formal worker's recorded 3,500-second cap, the same provisional
multiplier2 and buffer600 gives a provisional formal reserve of 7,600. Together
22,200 exceeds the unused full allowance by600. This is not feasibility proof for
a future formal configuration: its actual reviewed plan/accounting may need more.
GPU launch therefore remains NO_GO pending verified current quota/accounting and
a complete pilot-plus-formal reservation. No silent cap cuts, assumed refresh,
paid scaling or counting Study02 quota twice. CPU-only implementation can be
approved separately; Study02 remains source/CPU review only.

Fetched main and verified 18351e6 is already an ancestor of this integration
checkout; local identity is rija. No governance or frozen study edits. Verified
revision-2 JSON/Markdown routing/resource agreement, unchanged prompt hashes,
historical worker cap binding, unselected sample and no-launch flags. User review
recommended implementation after clarifications; explicit Rija CPU implementation
approval is still pending under the previous review-first decision. No sample
selection, implementation, new tests, scoring, FREEZE or GPU submission occurred.
A SHA256 review bundle will supply the machine-readable artifacts with this commit.

## 2026-11-26 — reviewed PR30 and repaired/merged PR31 (Rija)

User requested review and merge of both PRs if sound. PR30 was already merged at
29e404956341c3ea72d09a1726ad12e60d4ef59d. Independently audited all five pinned
metadata records and six raw source files against pins, sizes and SHA256 receipts;
two collector tests and scoped Ruff pass. T1.2's raw-material deliverable is valid;
H2 publishability review remains separate and unfinished.

PR31's full POSIX-string sorting changed the original Linux digest for nested
prefix names (a.txt alongside a/child.txt). Added an independent fixed historical
hash regression and Windows-path simulation: two compatibility cases failed on
the original PR. Prepared a one-line repair sorting case-sensitive relative path
components while serializing POSIX separators. The user explicitly confirmed
Rayyan approved the prepared patch, satisfying both-active-lead review for the
coordination-code amendment. No historical published hash or artifact byte changed.

All 37 coordination tests passed in the reviewed snapshot (175.34 seconds).
Rebased review code matched that snapshot exactly; final 11 focused licence/hash/
team checks passed, plus scoped Ruff, graph validation and task-document checks.
HO-06 verifies all three published artifact hashes. Windows-authored blocker CRLF
bytes remain unchanged; CRLF-aware whitespace checks pass.

Rayyan concurrently updated the PR to resolve its progress-log conflict and
preserve line endings. Fetched those commits, retained them, and fast-forward
pushed only the approved repair as 8d0308256191ff3e639741f84ba13ab1461b786a.
Recorded an APPROVED GitHub review as Srijaali and merged PR31 with an exact-head
check. Verified MERGED at 6f1c5a14942f1ba745390b61ddb12122dc4f678a; fetched and
integrated that main into this local Rija integration branch. Other local task
branches/pilot drafts/frozen evidence are preserved. No GPU run or data edit.

Post-merge readiness still lists Rayyan's HO-03 acknowledgement and open BL-0010.
The repair/review/merge condition is now met; Rayyan must verify on his host and
close his blocker, acknowledge HO-03 after review/verification, then rerun T3.4
readiness. No acknowledgement, blocker closure, licence signoff or T3.4 completion
was fabricated by this review. The separate pilot CPU approval remains pending.

## 2026-11-26 — T2.6 exploratory root-cause investigation (Rija)

User's attached request explicitly authorized saved-validation CPU diagnostics,
an isolated experimental extractor, tests and reviewable proposals. Current main
was integrated through 441f42d. Readiness still reports BL-0007; no formal task
start/finish, blocker closure, governance change, Gate A signature or HO-07 publish.

Implemented experimental_extraction.py and extraction_forensics.py separately
from the approved scorer. Preserved local checkpoints/audits v1–v4. Final v4
reprocesses 1,000 saved outputs with sealed hashes, validation-only gold, actual
Study 01 token hashes and unchanged correctness comparison. Original strict
numeric coverage is 0/100 each; final experimental HF 55 / vLLM 58; matching 50/100,
both-valid 54, conditional 50/54. Mathematical correctness 5/100 and 6/100. Independent
human extraction labels are pending; FP/FN rates remain null. Reproduced all seven
Study 01 token comparisons, including replay HF 100 / vLLM 92 and cross-engine 83.
Verified the saved request's question text matches all 100 locked validation IDs.

Added CPU-only format_pilot.py planning/rendering/analysis safeguards and
runtime_source_audit.py installed-source hashing without engine imports. Revision 3
separately proposes the user's natural-language candidate, preserving revision 2.
Synthetic checks do not select real 48 IDs or implement/authorize a GPU worker.
The provisional pilot + formal 22,200 s exceeds six hours by 600 s; accounting remains
unconfirmed. No new inference packages were installed into the owned GPU stacks.

Evidence: full CPU suite910 passed / 16 skipped (before final source helper/quality
additions); final focused 99 passed / 265 deselected; earlier scorer/evaluator/stats/
prompts/lock scope 525 passed / 11 skipped; explicit real-validation scorer checks
2 passed (500 gold conversions correct, 500 digit mutations rejected); scoped Ruff
passes. Original scorer, prompts, generation adapter and formal 97 threshold unchanged.

Detailed 17-section report: docs/t26_root_cause_investigation_20261126.md.
Recommend both-human review of canonical HF student evaluation plus separate
vLLM substitution qualification; no policy adoption performed. Real pilot,
Study 02 observer/source verification, independent labels and formal acceptance
remain pending. Private raw inputs and review packet now also have a durable
hash-manifested copy outside Git at Desktop/tiny math/private-evidence/t26-20261126.
Eight files from an older separate probe temp directory are unavailable; recover
that exposure inventory before development-sample freeze. No remote push, upload,
paid compute, training, teacher generation or final/test access occurred.

## 2026-11-26 — proposed canonical HF recovery package (Rija)

Built on ae1e2f1 and integrated latest main aaca1d2 (HO-09 acknowledgement) by
merge ed36e71; re-fetched main before delivery. Current BL-0007/T2.6/task/gate/
handoff states and production scorer, prompts, generation and 97/100 comparator
remain unchanged. No governance patch applied or actual approvals recorded.

Prepared exact ten-file governance diff in docs/t26_recovery_governance_PROPOSED.patch,
with D20/D21 left TBD, separate deferred T2.6 qualification and new T2.10/T2.11/H19
canonical path to T2.7/Gate A/HO-07. Isolated shadow validation: 76 tasks, 26 handoffs,
10 gates, 21 decisions, no deadlocks; generated task docs and git apply --check pass.
Documented the necessary future scripted BL-0007 scope transition; did not execute it.

Implemented isolated canonical_hf.py worker/capture/receipt guards, hf_prepare.py
refusing sample selection without complete jointly attested exclusions, hf_recovery.py
four-cell analysis and fixed replay metrics, extraction_review.py gold-blind human
label preparation/adjudication/precision-recall aggregation. Uses shared hash/seed/IO
helpers. Original grammar stays unchanged; frozen-hash guard prevents relabeling a
new policy as the original scorer. Real T4 compatibility and active policy/Gate A
integration remain pending approval and runtime evidence.

Recovered the missing probe's 20 question IDs from its sealed archive/hash-bound
request, all inside original 100. Verified failed T2.6 v1 IDs match the same 100.
Known exclusions union 100; available 400 before new runs, but complete=false until
both humans attest no other exposures. No real sample selected. Prepared private
UTF-8 gold-blind development sheets: 139 unique texts map to all 1,000 saved outputs,
76 algorithm-accepted and 63 rejected; both strata included, duplicate mappings kept.
No human labels filled. Independent confirmation criteria are proposed, not approved.

Single HF-only pilot proposal uses exact revision 3 text, 48 pairs/96 generations,
original scorer primary plus frozen experimental secondary, no 47/48 cross-engine
screen. Fresh canonical qualification proposes 100 reference + 100 repeat, exact
100/100 tokens; approved reference reuse can avoid extra confirmation generations.
Provisional recovery cap reservation 14,600 s; recovery+baseline base caps 43,800 s,
actual accounting/schedule and conditional changed-configuration requalification
still need review. Study 02 is deferred with zero recovery reservation.

Validation: full-suite checkpoint 938 passed / 16 skipped including 37 coordination tests;
final non-coordination suite 904 passed / 16 skipped; final focused 29 passed; scoped Ruff
and whitespace checks pass. Approved scorer real-validation acceptance 2 passed;
experimental grammar independently re-scored 500 converted gold solutions with 500
correct and 500 digit mutations with 0 correct. This uses the established scorer test
conversion, not a substitute for Rayyan's absent shared training converter. No test
gold, GPU job, paid resource, teacher/training generation, handoff publication or
remote push. Review entry point: docs/t26_recovery_decision_proposal.md. Human
approvals, development/independent labels, source/snapshot/runtime verification,
FREEZE/LAUNCH and real acceptance remain pending.

## 2026-11-27 — Rija review and merge of PR #32

Reviewed exact head 26adad05775942196fe7771e924825bac9f64dd8 and approved
implementation/evidence integration, under the user's review-and-merge instruction.
PR #32 merged as f3f3c084a992f734183ce1152c2d8f9d5e69f24c, preserving the
runtime source commits and failed attempts. No blocking implementation findings.
Independent review checks: 112 focused tests; 729 Git-backed non-coordination
tests passed, 16 skipped; 37 coordination tests passed. Scoped Ruff, task rendering
and graph checks passed. Initial archive-only evaluator failures were caused by
missing Git metadata and passed when rerun in the real checkout.

Verified committed summary/waterfall hashes and sizes against the manifest and
receipt count partitions: 6,973 processed = 6,850 provisionally kept + 123 excluded;
144 review pairs = 104 test + 40 validation. Recorded runtime log reports 28 tests
passed. This review did not independently rerun embeddings or label private pairs.

T3.4 stays partial. BL-0012 and H17 remain unresolved: both leads must review the
non-exact validation flags against the existing acceptance rule; human pair review
is separate. No exclusions, thresholds, task states or governance were changed.
Integrated main into the HF recovery proposal branch without applying its proposed
governance amendment. No GPU jobs launched.
Post-merge integration check at a8cabaec90dfbfb396617c258ec36fd580b8de61:
932 non-coordination tests passed, 16 skipped; whitespace check passed.

## 2026-11-27 — Independent recovery review from Rayyan's downstream perspective

At the user's request, reviewed actual local recovery commit 1b60ed7 and current
main f3f3c08. Existing identity remains Rija; this agent review records no Rayyan
human approval. Recovery branch is not pushed, so external human inspection still
needs review-branch publication. Report: docs/t26_independent_recovery_review_20261127.md.

Architecture recommended for approval; implementation requires four concrete fixes
before freeze: confirmation prefrozen scorer binding, rejection of bounded/qualified
declarations, actual attention-mask validation/comparison, and secondary correctness
harm routing. Correct outdated absent-converter claim and clarify D20/D21 staging.
Reproducers/aggregate receipts under results/runs/t26-independent-review-20261127/.
No audited implementation or historical result changed.

Independent scorer/evaluator/coordination suite: 430 passed, zero failures/skips,
including real-validation opt-in. Shared-converter experimental check: all 500 gold
solutions correct, zero of 500 digit mutations correct. Replayed saved-output audit:
strict 0/100; experimental coverage 55/58; matching 50/100, conditional 50/54;
accuracy 5/100 and 6/100; Study 01 counts reproduced. Packet hashes match: 139 texts,
1000 occurrences, 76 accepted/63 rejected; both label sheets blank. Recovered probe
hashes and 20-ID subset verified; known exclusion union100, not human completeness.
Isolated proposed governance patch: exact post-image hashes match, 76 tasks,
26 handoffs, 10 gates, 21 decisions, no deadlocks; generated task docs pass.
Compute cap arithmetic verified; accounting/available quota and new runtime remain
unverified. GPU remains blocked. No governance/state/locked-data edits, real labels,
launch, blocker transition, gate signature, handoff publication or remote push.

## 2026-11-27 — Final recovery corrections (CPU preparation only)

Implemented the four review fixes: complete prefrozen scoring-source/dependency and
receipt/transcript checks with retained confirmation provenance; explicit-numeric-v2
qualified/bounded answer rejection; actual batch/mask/left-pad/replay validation;
secondary D-B correctness harm review while C-A remains primary. Original grammar
copied byte-for-byte to experimental_extraction_v1.py; original results untouched.

Prepared inactive versioned scoring registry/config and guarded operational Gate A
runner; MATH-500 symbolic/percentage semantics retained. Live readiness refuses
T2.7 before reading inputs or writing a report. Primary evaluator/final/V6 activation,
selected native goldens and real acceptance remain pending D20/D21/task authorization;
this is not a completed operational handoff. Corrected D20-before-pilot/D21-after-pilot
wording in a separate exact v2 governance proposal, not applied. Used actual shared
gsm8k_convert.py for acceptance. No Rayyan-owned code or live governance/state changed.

Full CPU: 1016 passed,14 skipped with real-converter acceptance enabled; final
scorer/evaluator:436 passed,2 opt-in skips. Scoped Ruff/format/whitespace pass.
Both policies:500/500 converted gold correct,0/500 digit mutations correct.
Original reproducer now stops on the all-zero mask; all four cases have regressions.
Valid synthetic runtime/transcript passes; wrong runtime/decoding is rejected.
No installed T4 qualification claimed. V2 patch shadow:76 tasks,26 handoffs,10 gates,
21 decisions,no deadlocks; generated docs and patch-application checks pass.

New development re-score on the original100: HF54 valid/vLLM57,49 matching pairs,
49/53 conditional,5/6 correct unchanged. Across1000 outputs,10 acceptances become
rejections;no new acceptances or numeric changes. Final private packet v4 maps139
texts to1000 occurrences,75 accepted/64 rejected;labels blank. Previous packets,
historical55/58 audit, original strict0/100 and protected source/state hashes preserved.
Anonymous manifests/results:results/runs/t26-corrections-20261127/. Runbook:
docs/t26_recovery_corrections_20261127.md. No real sampling,GPU launch,human labels,
approvals,blocker transition,gate pass,HO-07 publication or remote push. Exact review
branch publication command is prepared for the human; no private outputs/keys staged.

## 2026-11-27 — Recovery joint-approval and execution preparation

Prepared docs/t26_joint_approval_actions_20261127.md: exact D20 patch/hash and named
approval statements, publication authorization, owner/artifact/action/evidence
checklist, inventory attestations, runtime/snapshot/quota checks and exact separate
pilot preparation/FREEZE/LAUNCH commands. No approval statement completed for a human.

Checked clean correction HEAD cdd53ab against fetched main f3f3c08; all intended
recovery/review commits are local. Publication scan of91 changed paths found no
restricted file candidates, credential-pattern matches or files over1MB. No staged
private data. Exact v2 patch remains unapplied and apply-check passes.

Created separate private Rija-A and Rayyan-B zip deliveries, each containing only
its assigned139-row blank CSV and a reviewer-only labeling guide. Verified archive
membership/hashes; no gold/engine/algorithm columns or coordinator key. Nothing
sent or uploaded. Original review packet preserved.

Actual local check: Python3.12.4/Darwin,Torch2.7.0,no CUDA,Transformers/Tokenizers
absent. Source audit INCOMPLETE. Cached pinned snapshot has five tokenizer/config
files but no safetensors. This is not the approved T4 stack; no model constructed.
Current provider quota/availability cannot be verified through this local runtime.
Receipt:results/runs/t26-approval-preparation-20261127/readiness.json. Existing CPU
test receipts preserved; no implementation changed or new GPU job. Stopped at real
publication authorization,joint D20 approval,inventory/runtime/resource prerequisites;
no push,decision/state mutation,blocker closure,freeze,launch,gate orHO-07 action.

## 2026-11-27 — PR #34 and private validation assessment review

Reviewed exact PR34 head c05c66c and supplied private CSV SHA25678cfff75190a642445ae237706e93ca59aa19d71152b453be32fb525b578f33e.
Read all40 train/validation text pairs without using gold or predictions; agree on
all24 KEEP/16 REMOVE actions. Verified exact source hash,unique pair/text membership
against locked train/val and all39 lexical pairs/scores. Reproduced supported decision
CSV hash5707cb85df80aebc7acd5afbe5b7a24553a556d86db4408661cc3b76b25f12e3.
Seven recorded embedding scores were not recomputed and original144-pair queue was
not available here. No test-pair semantic review. Conservative exclusions do not
prove shared original source. Private per-pair agent reasoning is outside Git;
human columns/live decisions remain unchanged.

Exact-head targeted155 tests pass; graph73tasks/26handoffs/10gates/19decisions,
render and scoped Ruff pass. Independently checked zero train/val ID and normalized
exact overlaps. D8/source/threshold/split rules unchanged. Technical recommendation:
approve clarification and private actions, pending Rija's explicit human approval.
PR itself and main still show T3.4 partial/BL-0012 open; projected6868/105 counts are
not applied. All104 test pairs remain H17-unresolved. No GitHub approval/merge made.

Fetched/integrated main595e0f3 by merge703929a, preserving recovery work. Official
replacement HO-01 is DRAFT with all5 hashes verified; no publication observed or
acknowledgement recorded. Optional decontam extra and append-only API notes are
the only audited artifact drift; locks/inputs/setup and original GPU evidence match.
Receipt:results/runs/pr34-rija-review-20261127.json. Recovery remains next priority;
D20 and review-branch publication authorizations are still pending, no GPU launch.


## 2026-11-27 — Refreshed HO-01 verified and acknowledged

Verified published replacement from main d7eecad: READY, published by Rayyan, all
five artifact hashes match. Reviewed optional decontam extra, appended API notes,
unchanged locks and historical GPU caveats. Under the user instruction to verify
and acknowledge after publication, ran official handoff.py verify and ack as Rija.
Only acked_by changed logically; published body and registered artifacts preserved.
No GPU job, T3.4 completion, H17 approval or HO-07 publication is implied.

## 2026-11-27 — Rija approval confirmed; PR #34 merged

User explicitly confirmed Rija approval. All three supplied private CSVs match the
reviewed proposal, independent-assessment and exact decision hashes; all40 pairs and
24keep/16remove actions match. Recorded APPROVED GitHub reviews as Srijaali.
Rayyan concurrently resolved progress/rayyan.md merge conflict; inspected updated
01301b6 preserving both histories and unchanged detection policy/implementation.
Merged PR34 as2e6beca with exact-head protection, then integrated main locally.

HO-01 acknowledgement236c7d7 is on main, using official verify/ack scripts; all5
registered hashes match and published body is logically preserved. No recovery
implementation was pushed to main. Rayyan still applies the authorized validation
decisions and records derived outputs before scripted BL-0012/T3.4 completion.
No test decisions/H17 completion, D20 approval, GPU launch or HO-07 publication.
Sanitized record:results/runs/pr34-approval-and-merge-20261127.json.

## 2026-11-27 — Joint D20 approval and initial extraction labels received

Recorded explicit named Rayyan Merchant and Rija Ali approvals of exact D20 patch
SHA256 552154e971ae7f805ba1cdc2a7b86a64ad0d4fbebb106cff7acf8b9da4c37d47.
Both approvals retain historical failed T2.6, separate unresolved97/100 substitution,
post-pilot D21 and separate FREEZE/LAUNCH. No experimental-scorer adoption or GPU
permission inferred. Exact patch unchanged; isolated latest-base graph/render pass
with76tasks/26handoffs/10gates/21decisions. Active governance remains unapplied under
the prior publication-only restriction. Receipt:t26-D20-joint-approval-20261127.json.

Preserved user Numbers original and both completed CSV originals privately with
hashes. Native export was unavailable (Apple Events denied; computer-use permission
not granted); user supplied reviewer_a.csv, so no native conversion was used.
Both CSVs validate against final139-text development packet: complete unique IDs,
raw-output hashes/texts and label schema. No gold read or original labels modified.
126 cases agree without uncertainty;13 need adjudication:10 differing signatures
and3 matching uncertain cases. Existing aggregator returns AWAITING_ADJUDICATION.

Prepared private adjudication-13-cases.csv with raw text and both sealed initial
label sets, no gold/engine/algorithm columns, blank consensus columns. Kept all
originals; no consensus labels invented. Independent-review attestations and actual
human completion timestamps remain unsupplied, not inferred from file metadata.
Anonymous receipt:t26-development-review-submissions-20261127.json. Development
review does not constitute independent extraction acceptance or production adoption.
Integrated approved main52a4a0b; Rayyan's T3.4 completion is preserved separately.
No main merge/push, blocker closure, source-policy activation or GPU job this turn.

## 2026-11-27 — Extraction development adjudication validated

Received13-case adjudication SHA256cb7948dbe2ad0d4fa38319679ce8dadfce25433458d0658aa11802879b76864b.
All expected case IDs, hashes, raw outputs and both initial-label columns match;
all13 rationales present; submitted consensus2accept/11reject, no uncertainty.
Preserved originals privately and ran the existing aggregation without changing
labels or consulting gold. Status COMPLETE_LABELS on139 unique historical texts.

Development results:74 faithful accepted,1 false positive/unsafe qualified-answer
acceptance,44 missed eligible declarations,20 correct refusals. Precision74/75
(98.67%),recall74/118(62.71%). Proposed criteria not satisfied; this is development,
not independent confirmation, no production adoption. Source/label hashes retained
in results/runs/t26-adjudicated-development-review-20261127.json; private diagnostics
contain the case text, no private rows committed.

Documented synthetic reproduction: Answer:42 followed on a later line by a closing
approximately42 statement is still accepted by explicit-numeric-v2. The final
qualifier is outside the recognized declaration span. This is extraction judgment,
not a false-positive definition based on mathematical correctness. No parser change,
threshold relaxation or further prompt search performed. Current experimental
grammar is not production-ready; original scorer remains the pilot's primary arm.
Human independence attestations/actual completion times remain unsupplied. D20
joint approval stays recorded; active adoption,FREEZE/LAUNCH and GPU evidence remain
separate. No governance application,blocker closure,GPU job or HO-07 publication.

## 2026-11-28 — bounded experimental scorer V3 correction

Preserved V1/V2, all original human labels and adjudications. Inspected all 44 fixed
human-consensus misses and the unsafe later-qualified declaration. Implemented
separate explicit-numeric-v3; gold-blind development replay gives TP94/FP0/FN24/TN21,
100% observed precision and 79.66% recall. Twenty eligible answers recovered and
one unsafe acceptance rejected; recall remains below the proposed90% floor.
Do not adopt V3; use original-scorer primary/fallback for pilot joint review, V3 only
as an explicitly frozen descriptive secondary after review. No final test access,
GPU execution, D21 selection, blocker closure or HO-07 publication. D20 human
approvals exist but origin/main still lacks adoption; governance human PR workflow
remains required. Details: docs/t26_v3_development_correction_20261128.md.

## 2026-11-28 — D20 human adoption procedure and pilot prerequisites

Prepared docs/t26_d20_human_adoption.sh (HUMAN RUN ONLY) and the exact commit,
checks, PR approval, merge and conditional post-main blocker-scope procedure in
docs/t26_d20_adoption_and_pilot_20261128.md. Verified the approved patch plus genuine
D20 decision recording/D21 TBD in an isolated copy: 76 tasks,26 handoffs,10 gates,
21 decisions,no deadlocks; render/check in sync. No active governance/state edits.
PR35 OPEN/MERGEABLE but no GitHub reviews/checks recorded; origin/main52a4a0b
still lacks D20. No architecture reapproval or new scorer development requested.
Downloaded/verified seven native model/tokenizer config files against pinned
revision and Git blob hashes. Xet weights stalled; supported HTTP fallback is
progressing (CPU download only), with completion/hash verification still pending.
Private snapshot path is private-evidence/t26-recovery/snapshots/SmolLM2-360M-Instruct-a10cc1512eabd3dde888204e902eca88bddb4951
under Desktop/tiny math. Next check the existing HTTP download tool session41695
or its completed file; never equate partial download with a verified snapshot.
Both exposure completeness attestations, actual pinned GPU runtime, free quota,
source/request FREEZE and separate LAUNCH remain outstanding. No sample selection,
request generation, BL0007 transition, GPU execution, D21 selection or HO07 release.

## 2026-11-28 — snapshot completed; adoption guard hardened

All eight native snapshot files now verified against pinned revision and Git/LFS
hashes, including model.safetensors723674912 bytes, SHA256e6bffe7435d7ddc10fd3b9a9efd429dafbacb1cb17015fb5562664e7532bf86e.
No model loading/GPU execution. Saved partial private pilot bindings without
selecting questions; missing final main source/runtime/inventory/quota remain null.
Flagged helper assert-based guards, replaced with explicit failures, and verified
tampered approved patch rejects in normal and optimized Python before git mutation.
Human execution-delegation question pending; architecture approvals not re-requested.
PR35 still lacks GitHub reviews and checks. No governance activation or state changes.

## 2026-11-28 — PR35 observed-cache acceptance correction

Reproduced Rayyan's P1 with synthetic, rehashed 200-row receipts: missing cache,
cache disabled and static cache all previously accepted. Added a shared strict
observed-cache validator to collect, transcript verification and replay analysis
(and therefore Gate A bound_run). Require observed use_cache is exactly True and
the actual supported transformers.cache_utils.DynamicCache class; never infer
from generation defaults. Observer serializes absent cache as null, not NoneType.
Regressions preserve cache-object forwarding and accept a valid dynamic positive.
Focused scorer/evaluator run489passed; directory digest6passed on Mac, with its
source/test identical to main. Cannot reproduce native Windows behavior here;
no unrelated coordination change made. Full final-head acceptance will be recorded
on PR35 before requesting re-review. Actual installed T4 source/accessor verification
remains a separate prerequisite. No GPU, new scorer, governance amendment, merge,
blocker transition or HO07 publication. Evidence:
results/runs/t26-observed-cache-correction-20261128.json.

## 2026-11-28 — adopted D20 execution and pilot start

Verified PR35 merged into origin/main9f151d4242ccb65211f596875925134cf2e66d5d;
synchronized checkout. D20DECIDED/D21TBD. Under explicit post-merge human
authorization, blocker.py opened BL0013 scoped only to unresolved T2.6 and closed
BL0007 as governance-superseded scope, never as a passing run. Historical failure,
corrected0/100 and97/100 substitution criterion remain preserved. check_ready T2.10
passed and task.py started the pilot preparation. No T2.6 experiment attempted.
Both genuine exposure completeness attestations remain requested; no sample chosen.
Resource update is provisional: approximately60KaggleGPUhours, singleT4available,
RTX4000unavailable; exact quota/accounting still required. Rayyan handles external
API teacher generation separately; no teacher implementation/governance changed.
Original scorer remains primary, V3 descriptive secondary only. No GPU,FREEZE,
LAUNCH,D21 selection or HO07 publication.

CPU preflight completed: isolated Transformers5.22.2/tokenizers0.23.3, offline
verified snapshot cache, all38 native prompt/golden/training-exemplar checks pass.
Rehashed all8snapshot files including weights. CPU installed generation source
captured and _sample required named-argument AST checked; neither proves the actual
T4 accessor, driver or canonical Py3.13.16/Torch2.15+cu132 stack. Evidence:
results/runs/t26-pilot-native-preflight-20261128.json. Source/model hashes can be
prepared without selecting questions. Resource draft records approximately60hours
only as an unverified human report, confirmed quota/multiplier/approvals null.
T2.10 marked partial through task.py; BL0014 records actual missing human/runtime/
resource inputs. No exact request is claimed until complete exposure attestations.

Both exposure statements received: user supplied the reviewed-inventory statement
with additional exposures NONE, explicitly clarified "both same response", and
named Rayyan. Recorded separate signer entries with that exact conversation
provenance; no fabricated signature files or claim of machine-verified human
history. Reconciled inventory has unchanged100 exclusions, complete=true, new
SHA256a77535ae6b414192d7aa8a4b0a41d4d38ca6197eb43db0a6d4a32a82ebc51a9c.
Receipt: results/runs/t26-pilot-exposure-attestations-20261128.json. Private approved
inventory and draft source/snapshot/scoring bindings are under
/private/tmp/t26-hf-pilot-20261128. No question selected: actual runtime-bound
bindings remain incomplete. BL0014 superseded through scripts by BL0015, which
blocks the same T2.10 task only for remaining actual runtime/quota evidence;
attestations are no longer outstanding. T2.10 remains partial, no manual state
edit. Around60hours is still a provisional report, not exact account evidence.
No FREEZE/LAUNCH, GPU session, inference generation or final-data access.

## 2026-11-28 — separate personal exposure confirmation resolves attribution blocker

Synced main64e2cd8 and honored Rayyan's correction of the earlier joint attribution.
Preserved both disputed historical receipt and correction. Quarantined the prior
private inventory rather than reuse it. Rija then directly provided the full named
personal statement against inventoryf6d533a42e16450ef3bfee14925ed1558360d045042ab5221af3fac10802dec7,
with additional exposures NONE. Reconciled that with Rayyan's existing own-coverage
confirmation from main64e2cd8; recorded actual separate sources in
results/runs/t26-pilot-personal-exposure-confirmations-20261128.json. No inferred
joint signature or fabricated confirmation. Closed BL0017 through blocker.py.
Private approved-personal inventory and source/snapshot bindings remain under
/private/tmp/t26-hf-pilot-20261128; no question selection. BL0015 remains open for
actual T4/runtime/driver/cache evidence and verified charging/resource planning.
Read-only main evidence currently verifies only one account's107779.768GPU-seconds
at its stated timestamp, not aggregate60hours or single-T4 availability/multiplier.

Separately recorded genuine joint PR33 teacher-policy approval and finalized D11
on its review branch at a4990b8 (D7/D18 actual choices and D21 stillTBD). Nine tests,
graph/render and parameter-preservation checks pass. Posted authorized Rija policy
approval on PR33, with no spend/API authority. Main advanced into a Rayyan-owned
progress/rayyan.md append conflict; prepared exact additive preservation patch
without modifying that owned log or impersonating Rayyan. PR33 not merged here;
Rayyan must commit the log resolution preserving both sections. No teacher
implementation, API request, credentials, GPU job or HO07 release.

## 2026-11-29 — PR38 independent runtime review (T2.10)

Reviewed a7bee3db87dfb5d3c414164ca167123c1dc90da1 and exact patch SHA256
0e7c4306fab310663b8eb7d22de5fd76a847166faaa18535b3e50a93c017c3b6.
No blocking technical defect found. Verified patch before/after bytes, seven
saved smoke artifacts, five executed-source bindings, overlay lock and unchanged
eight inherited pip conflicts. Independently retrieved official HF5.20.2/5.22.2
sources: installed new source hash matches; _sample and cache preparation ASTs
identical; generate difference is flash-attention/static-cache handling, outside
eager/dynamic policy. Exact patched snapshot passed246 evaluator/validator CPU
tests after correcting archive Git context. Graph/render/scoped Ruff passed.
CRLF warnings are nonblocking; original hash-bound evidence bytes preserved.
Moved seven ignored local utility bytecode files to reversible /private/tmp
quarantine after proving only those extras caused mismatch. HO01 five and HO02
two artifact hashes verify; read-only Rayyan T4.1 readiness nowREADY here.
No active evaluator patch applied, no human approval asserted, no blocker closed,
no GPU job/install/model run or pilot launch. Joint exact-runtime adoption and
fresh runtime bindings, then request FREEZE/separate LAUNCH remain required.
Evidence: results/runs/t26-pr38-rija-technical-review-20261129.json.

## 2026-11-29 — jointly approved native-runtime application (T2.10)

User explicitly reports Rija and Rayyan approve exact runtime amendment/patch
SHA2560e7c4306fab310663b8eb7d22de5fd76a847166faaa18535b3e50a93c017c3b6.
Rechecked all before-file hashes, applied only the exact four-file patch and
verified every approved after-file hash. Recorded genuine reported joint approval
in results/runs/t26-native-runtime-joint-approval-20261129.json and D20 change log;
D21 remains TBD. Adoption becomes shared policy only on PR38 merge. Historical
locks/evidence and original failed T2.6 remain unchanged. No new GPU execution,
pilot FREEZE/LAUNCH, scorer adoption, blocker closure or handoff publication.

Full post-application CPU suite:1065passed/17skipped, no failures,254.95s.
Initial collection failed from incomplete temporary datasketch installation;
restored the pinned2.0.0 into a separate temporary CPU dependency directory and
reran the entire suite successfully. Graph/render/scoped Ruff/whitespace passed;
historical locks and HO01/HO02 unchanged. Acceptance receipt:
results/runs/t26-native-runtime-adoption-acceptance-20261129.json. Prepared only
a new model-free infrastructure request, exact adopted source b84aacb, original
collector from36cfcaa,240s worker/600s provider cap/1200s conservative quota
reservation, physicalT4x2. Request is NOT authorized or launched; exact SHA256
9dc36e23f7798c49982cf6c46b1181accc86ffd7930a481a01df85b78dbec642.

PR38 merged on main at00a869eec92f2e7f5f46b4afe0f9c1b357d902cb; verified D20DECIDED/D21TBD and approved patch hash.
Official blocker.py closed onlyBL0018 because owned patch/source review and joint
adoption are complete. BL0015 staysopen for fresh actual runtime/accounting and
resource prerequisites. No pilot or live-cache qualification claimed. The next
model-free request remains inert pending separate exact resource authorization.

## 2026-11-29 — exact model-free recapture authorized; staged, not launched

Rija personally authorizes and explicitly reports Rayyan also authorizes exact
request9dc36e23f7798c49982cf6c46b1181accc86ffd7930a481a01df85b78dbec642.
Recorded genuine statements separately from historical inert request. Own-account
quota check shows108000s remaining,0used/0reserved,pay-to-scale disabled. All
successfully observed saved sessions terminal; four other status lookups returned
404 and do not establish interactive absence. Asked human to confirm no competing
interactive GPU draft, as required by approved request. Exact original source
commit/tree objects and four allowlisted source blobs plus collector staged;
CPU transport roundtrip/clean sparse-source proof pass. No models/data/credentials
attached. Worker240s/provider600s/reservation1200s; no inference/training scope.
Capture remains unsubmitted pending no-overlap confirmation and fresh quota
recheck. Receipts: t26-native-runtime-capture-authorization-20261129.json and
t26-native-runtime-capture-preflight-20261129.json under results/runs.

User confirmed no other interactive GPU session on syedarijaali. Rechecked fresh
quota:108000s available,0used/reserved,pay-to-scale disabled. Submitted exactly
one private model-free capture, version1 at syedarijaali/tinymath-native-runtime-
capture-20261129,240s worker/600s provider cap requested,1200s quota reservation.
Provider saved metadata confirms exact image/GPU requested, private, internetoff,
no dataset/model/kernel/competition attachments. Current observations QUEUED,
quota0used/0reserved; no runtime pass asserted. Evidence:
results/runs/t26-native-runtime-capture-20261129.json. No duplicate job or pilot.
Prepared resource arithmetic at published1x: recovery7600s, recovery+baselines
22800s; safety caps only, not measured inference time or resource approval.

Provider queue persisted for over20minutes after submission. Latest saved receipt
at20:18:51UTC/01:18:51PKT29November: QUEUED,0quota-used/0reserved,108000s available,
pay-to-scalefalse. Official execution log empty. Runtime evidence remains absent,
not failed or passed; BL0015 staysopen and T2.10 stayspartial. Existing single
submission remains scheduled with original600s execution limit requested; no
duplicate, cancellation, policy change, scope expansion or pilot launch. Once
provider produces terminal output, verify allowlisted artifact hashes/source/
versions/physical devices and before-after quota, then prepare exact FREEZE packet.

## 2026-11-29 T5.3 partial — tables and figures CPU preparation

- Files: analysis/tables.py and figures.py, make_tables/make_figures CLIs, reporting
  guide, stats/reporting regression tests and t53-cpu-preparation receipt.
- Built six Markdown/CSV tables, four PNG/SVG/data-CSV figures, D2 target summary
  and input/source provenance. Fixture outputs are explicitly synthetic, including
  every CSV. Missing values are not zeros; zero-performance models remain measurable.
- Enforced IDs/seeds/policy hashes, frozen validation selections, seed-log identity,
  template-cluster intervals and binary per-seed McNemar. Distinct cost/time units,
  cost-log de-duplication and separately labeled quantization references preserve
  source meaning. Request/model performance scopes avoid fabricated batch metadata.
- Commands: pytest -q; scoped Ruff; coord validate and render_tasks --check; fixture
  make_tables/make_figures CLI runs; actual production guard refusal before data.
- Tests: full suite1101passed/17skipped,0failures; graph/render/Ruff/whitespace pass.
  Four plot types visually checked and corrected; final source/artifact hashes match.
- No real final-test/gold input read, real human labels fabricated, new GPU job
  launched or handoff published. Runtime capture remains a separate queued job.
- Next: Rayyan reviews code; after HO19/20/21 acceptance bind the actual results
  and metadata contract, generate real tables/figures under reports/, run finish
  checks, complete T5.3 and follow normal HO22 publication. Task marked partial
  with official script; source artifacts and acceptance thresholds unchanged.

## 2026-11-29 T5.3 partial — tables and figures CPU preparation

- Files: analysis/tables.py and figures.py, make_tables/make_figures CLIs, reporting
  guide, stats/reporting regression tests and t53-cpu-preparation receipt.
- Built six Markdown/CSV tables, four PNG/SVG/data-CSV figures, D2 target summary
  and input/source provenance. Fixture outputs are explicitly synthetic, including
  every CSV. Missing values are not zeros; zero-performance models remain measurable.
- Enforced IDs/seeds/policy hashes, frozen validation selections, seed-log identity,
  template-cluster intervals and binary per-seed McNemar. Distinct cost/time units,
  cost-log de-duplication and separately labeled quantization references preserve
  source meaning. Request/model performance scopes avoid fabricated batch metadata.
- Commands: pytest -q; scoped Ruff; coord validate and render_tasks --check; fixture
  make_tables/make_figures CLI runs; actual production guard refusal before data.
- Tests: full suite1101passed/17skipped,0failures; graph/render/Ruff/whitespace pass.
  Four plot types visually checked and corrected; final source/artifact hashes match.
- No real final-test/gold input read, real human labels fabricated, new GPU job
  launched or handoff published. Runtime capture remains a separate queued job.
- Next: Rayyan reviews code; after HO19/20/21 acceptance bind the actual results
  and metadata contract, generate real tables/figures under reports/, run finish
  checks, complete T5.3 and follow normal HO22 publication. Task marked partial
  with official script; source artifacts and acceptance thresholds unchanged.

## 2026-11-29 T2.10 partial — capture terminal evidence and owner correction

- T5.3 CPU implementation/test receipt are published in PR41 (d79f2f9), awaiting
  Rayyan review; that code is not adopted on main by this record.
- Authorized model-free capture now terminalERROR. All adopted core versions, CUDA,
  both T4s/driver and installed HF generation source match; all11 received artifact
  hashes verified. Worker16.741s; account quota delta23.364s;0currentlyreserved.
- Overall capture remains INCOMPLETE because generic token= redaction masks the
  normal tiktoken==VERSION pin. Original version was lost; it is not guessed or
  repaired in the old receipt. No live decoder/cache qualification is claimed.
- Preserved original failed metadata under results/runs/t26-native-runtime-capture-
  20261129/ and updated timeline JSON without dropping earlier observations.
- Prepared docs/t26_capture_redaction_fix_PROPOSED.patch and review/runbook.
  Patch688700618941d90abb85f1ef84ea736069ef65b0250c807663c287b987d437fd
  preserves distribution pins only in trusted freeze output; generic log/query/URL
  credential handling and full-freeze acceptance remain unchanged.
- Tests:26CPU collector tests pass; scopedRuff and exact patch apply/after-file
  SHA guards pass. Active Rayyan-owned files unchanged. No GPU retry or policy,
  prompt, scorer, package, data, budget or gate change.
- Official blocker.py opened BL0019 waiting on Rayyan to review/apply owned source
  and publish corrected collector commit. BL0015 staysopen. Rija will then bind
  the actual corrected source into a new reviewed capture request; old hash-bound
  approval is not reused for the changed worker. Concise relay message and owner
  commands are in docs/t26_capture_redaction_review_20261129.md.

## 2026-11-29 T2.10 partial — scoped repair approved and backend retry bound

Both Rija and Rayyan explicitly approved Rija's two-file ownership exception and
retry, requiring backend/API only. Recorded genuine reply in retry authorization.
Applied exact patch68870061, verified collector bdb56c75 and tests08191038 bytes;
26 active-path CPU tests and scopedRuff passed. Normal ownership hook passed in
explicitly delegated Rayyan owner context for just those two files; true Git
author Rija and permanent .lead/ownership/roles unchanged. Published6a68171.
Official blocker.py closed onlyBL0019, whose owner-review/application cause is
removed. BL0015 staysopen. New exact request1de01346 is bound to corrected source
and retains240s worker/600s provider caps and original1200s cumulative quota
envelope (previous observed23.364s). No model/data/inference/training/pilot scope,
no browser, and no retrospective change to the original failed receipt.

Authorized backend retry submitted as version2 of the same private Kaggle capture.
Before-submit API verified version1 terminalERROR, version1 current, exact reviewed
source/request/wrapper hashes, account-used23.364s, reserved0, pay-to-scalefalse and
sufficient remaining original cumulative envelope. Same pinned image, two T4s,
internetoff, no model/data/kernel/competition attachments; provider600s/worker240s
limits unchanged. Verified version2 metadata/status via API, initiallyQUEUED with
no additional quota use. Receipt: results/runs/t26-native-runtime-retry-20261129.json.
No browser used; no duplicate parallel retry, model, data, training or pilot.

## 2026-11-29 T2.10 partial — backend retry completed and verified

Version2 COMPLETE via Kaggle API only. Corrected collector returned0; all11
artifact hashes, pinned core versions, installed HF source, clean source commit,
both T4s/driver and exact transport/request bindings independently verified.
Full unredacted freeze is retained privately with hash/size manifest. Original
failed version1 remains unchanged. Retry account delta34.783s; cumulative58.147s
within1200s envelope; reserved0 and pay-to-scale false. No model/data/generation
or training, and no live cache/accessor/replay qualification claimed. Evidence:
results/runs/t26-native-runtime-retry-20261129/verification.json. BL0015 remains
open pending complete source-bound pilot prerequisites and review. Separate
FREEZE and LAUNCH remain required. PR42 main merge awaits explicit authorization;
its published head f3ec957 is unchanged while terminal evidence is saved locally.

## 2026-11-29 T2.10 partial — exact pilot request prepared, backend boundary blocked

Synchronized main; D20 DECIDED/D21 TBD, BL0015 closed. Preserved main BL0019
T4.1 and archived colliding branch-only collector record. Retained approved robust
collector fix; provided PR43 reconciliation diff. Native5.20.2 tokenizer rendered
48 unexposed validation pairs/96 planned generations from genuine complete inventory;
all8 snapshot hashes verified, no gold in request, legacy primary/V3 descriptive.
305CPU tests passed/1 skipped (few-shot exemplar selection); no model/GPU inference.
Backend quota refreshed107941.853s remaining/0reserved/paidfalse. Proposed resource
plan24600s nominal/49200s conservative2x caps; approvals remain pending. Exact
source-bound private request and public manifest saved. CPU clean-export preflight
proved unchanged remote worker fails HO06 full-directory artifact verification.
Official script opened BL0020 for joint controller-side verified-readiness/remote
question-only boundary review; no missing handoff substituted, answer data uploaded,
guard bypassed or source-policy change implemented. Proposal and exact hashes:
docs/t26_pilot_freeze_review_20261129.md. Not FREEZE-ready, not launched.

## 2026-11-29 T2.10 partial — approved controller boundary implemented and CPU tested

Recorded genuine Rija approval against Rayyan68ec72d scope/resource PLANNING.
Implemented controller-verified-ho06-v1 in owned hf_prepare/canonical_hf only:
actual official controller checks over complete coordination membership/tags,
exact request/sample/source/run receipt, both FREEZE and separate LAUNCH binding,
fresh pre-submission revalidation and one-shot marker,5min submission/24h queue
limits,strict five-JSON payload rejecting data/gold/duplicate keys. No generic
skip; all native runtime/model/tokenizer/cache/provenance guards retained.
55 new boundary cases. Targeted676passed/4skipped; full repository CPU suite
1128passed/9skipped(312.17s). Graph/docs/Ruff/whitespace passed. Full run had a
long coordination simulation, then passed unchanged; no governance/harness fix.
Evidence results/runs/t26-controller-boundary-implementation-20261129.json.
Original48 IDs/prompts/tokens retained; old request intentionally not rebound to
unreviewed/unmerged source. BL0020 remainsopen for actual implementation review/
adoption,then scripted closure and final clean-main source rebind. No GPU job,
upload,real READY receipt,FREEZE,LAUNCH,D21 or HO07 publication. Next Rayyan
reviews exact PR46 implementation; both review final source before FREEZE.

## 2026-11-29 T2.10 partial — PR46 independent integrity findings corrected

Added approved-controller evidence validation to local pilot analysis before gold
access, with request-bound controller marker preventing downgrade, returned
preflight/submission/FREEZE/LAUNCH hashes and source/run/protocol checks, and actual
worker-start queue validation. Historical local schema still uses original path;
frozen-source/scorer guards remain. Controller stages now have independently
traceable human record manifests: correct stage/identity/reference/record hash,
FREEZE scope/resource subject and completed-FREEZE LAUNCH subject. Reusing FREEZE
records as LAUNCH is refused; genuine joint records per stage remain allowed.
26 focused correction cases and all323 evaluator cases passed; expanded evaluator/
prompt/scorer/data-lock/collector regressions702passed/4skipped. Ruff/whitespace/
graph/task-doc checks passed. No full-repository rerun claim for this narrow fix.
Same48 ordered sample and original prepared request verified unchanged; both
prompts and legacy primary/V3 descriptive scorer sources unchanged. Evidence:
results/runs/t26-pr46-integrity-corrections-20261129.json. Independent correction
review remains; BL0020 open. No upload, FREEZE/LAUNCH initiation or GPU job.

## 2026-11-29 T2.10 partial — adopted PR46 verified; official closure prepared

User authorized final same-sample preparation after independent PR46 approval/
merge de860cf1f0bac43db01e78ab8b9025f8148766fa. GitHub merge/approval and adopted
source/test/runbook hashes verified. Official blocker.py closed onlyBL0020 for
the adopted transport implementation cause. Closure publication is pending
explicit main-push approval required by automatic approval review. The final
private request will bind this closure commit once adopted on current main;
actual controller preflight refuses unadopted source. Same48 IDs/prompts/tokens
and scorer roles retained; no GPU upload, FREEZE or LAUNCH. D21/HO07 unchanged.


## 2026-11-29 T2.10 partial — actual HF pilot complete; human review required

Both genuine FREEZE approvals bind c37e7efa540e447a466fd61501004fb7a4ae64dc629404e158bda6ca813a5ccf;
separate genuine LAUNCH records bind that FREEZE. Official controller submission
checks passed before each explicitly user-authorized replacement. Saved versions
1 and 2 are CANCEL_ACKNOWLEDGED; their receipts/observations remain private and
preserved. The later screenshot identified a separate running interactive T4x2
session: earlier account-meter increases cannot establish saved-version inference.
User stopped it; quota stabilized before the third attempt. No duplicate jobs or
scientific prompt/scorer/runtime changes were introduced.

Saved version 3 completed on the approved private syedarijaali notebook, exact
source 9f2fc6920721d5f54e74ef52289252645a3099a7. Returned controller, source,
request, separate FREEZE/LAUNCH, submission, token/mask/cache/effective settings,
runtime and prediction hashes verified before local gold access: 48 paired
questions, 96 generations, 24 calls, one model construction, 25 seed resets.
Worker 330.926 seconds; bounded bootstrap/worker 345.727 seconds; actual account
meter delta 351.470 seconds, no quota reserved after termination. These timings
are measured separately; provider charging is not inferred from physical GPUs.

Frozen primary legacy-v1: control 0/48 valid and 0/48 correct; candidate 38/48
valid and 6/48 correct. Descriptive V3: control 32/48 valid and 3/48 correct;
candidate 16/48 valid and 0/48 correct. Candidate has four repetition flags and
four truncations (control five and six). Frozen recommendation is
QUALITY_OR_CORRECTNESS_REVIEW_REQUIRED; no automatic selection or noninferiority.
Evidence/manifests and all paired intervals: results/runs/t26-hf-pilot-20261129-01.json.
Private human packet has all 96 shuffled outputs, no gold/prompt identity/machine
scores, two independent blank label files and a guide; no human labels fabricated.
Next Rija and Rayyan complete reasoning/answer-consistency review, reconcile
concerns and jointly decide D21. T2.10 remains partial; no production V3 adoption,
T2.11 qualification, H19 acceptance, Gate A signature or HO-07 publication.
No scientific code changed or full-suite rerun claimed for this actual execution.


## 2026-11-30 T2.10 partial — requested review-method replacement prepared

Both supplied reviewer JSONs passed 96-ID/run/prediction/HTML-hash/schema checks;
labels, notes and findings are identical and their original AI-assisted DRAFT
statements are preserved. User relayed both-lead acceptance, then explicitly
requested replacing independent human review with the jointly accepted
AI-assisted review, before any D21 choice. This is a run-specific post-results
method amendment, not a claim that independent reviews occurred. Exact request,
file hashes and counts: results/runs/t26-pilot-review-method-request-20261130.json.
The new dated addendum defines the replacement, preserves all adverse findings,
and discloses correlated evidence. Original frozen protocol/predictions/analysis
and H19's independent extraction requirement remain unchanged. No further
independent pilot labeling is requested under the proposed replacement.

Prepared exact human governance diff for TASKS.md and DECISIONS.md change log:
docs/t26_pilot_review_method_governance_PROPOSED.patch, SHA256
e7d98e45d2b609428e4cee803722bed111b1989be0852dbf6508688168f0f7c1.
Patch applied only to temporary copies: graph validation passed (76 tasks,
26 handoffs,10 gates,21 decisions,no deadlocks), task documentation in sync,
D21's TBD row and all graph definitions unchanged. No production-code change or
new unit-test pass claimed. Human commit commands are in the dated addendum.
Formal adoption requires CLAUDE.md section 5 human commit / genuine both-lead PR
approval and merge. Task state stays partial via official scripts pending that
adoption and finish check; D21 choice remains a separate subsequent action.
No new GPU/API job, production scorer change, Gate A or HO-07 publication.

Publication preparation: removed two whitespace-only blank context markers from
the proposed governance patch. git apply succeeds; resulting TASKS.md/DECISIONS.md
bytes exactly match the graph/doc-validated temporary copies. No semantic change.
Final publishable patch SHA256: 1d92f71f792993922895e1e443e532539df585a68c2889f485dd5d2a7bde5807.


## 2026-11-30 T5.4 partial — synthetic error-analysis pipeline implemented

READY task started officially. Added deterministic50/25/25 error sampler, aligned
V0 comparison, blank two-labeler categories, original-content/source hashes,
agreement/kappa/template summary and scorer-incident flag. Production module CLI
checks official finish-readiness before results I/O, genuine final-summary/frozen
hash pairing, exact one config/seed support and no overwrites/silent resampling.
No raw test loader/model imports. T5.2's private final prediction schema now
preserves question/template context during the already-human-authorized read,
so analysis never needs an unauthorized raw test join; generation/scoring unchanged.
Synthetic fixtures cover sampling/order, insufficiency, malformed/duplicate/mixed
identities, label/content tampering, empty outputs, before-I/O blocked/stale/
wrong-owner/already-done stops, source hashes, symlinks and round-trip summaries.
90 statistics/error-analysis tests passed; initial421 evaluator/error/test-lock
regressions passed plus1 new final-context regression passed separately. Ruff and
module help checks pass. No full-suite claim, real final data, error sheet, labels,
GPU/API run or handoff. Evidence results/runs/t54-error-analysis-preparation-20261130.json.
Remaining peer review, accepted HO19/final predictions, actual D15/D1 identities,
and genuine independent H18 labels/incident review. State stays partial.


## 2026-11-30 accelerated execution — reviewed, adopted and CPU work delivered

Verified and synchronized main. Rija genuinely approved exactPR47/041adcc9 and
PR44/45 heads; recorded her named GitHub reviews under authenticatedSrijaali.
54 dedup/decontamination and37 SFT tests passed; merged44f9a107c and45 3e6e4ff.
Rayyan then explicitly approved the exact041adcc9 patch and authorized governance
adoption; applied unchanged policy through clean adoptionPR49/df4eb8a, preserving
all production dependencies. 79-task graph/no deadlocks, render sync and4 scoped
isolation tests passed. Original proposal47's runbook work remains separate.

Executed the three newly authorized CPU preparation tasks in separate correctly
attributed worktrees. Subagents hit an account usage limit; resumed their saved
files directly rather than claiming completion. Actual final checks: RayyanT3.14
58passed/PR50, RayyanT4.7 69passed/PR51, RijaT6.6 217passed/PR52. Official finish/done
records concern only prep acceptance on those branches; peer/main integration and
all production parent requirements remain. No API/GPU/data/model/parent acceptance.
T4.7 aligns fixedLR/commonseed guards; T6.6 preserves current boxedC3 and explicitly
records pending native sampling-driver/accepted-checkpoint integration.

T5.4 error-analysis/T5.2 metadata preparation now passes a combined490 focused
statistics/evaluator/test-lock/governance-isolation checks; no full-suite claim.
Prepared concrete D21 choice/quality/uncertainty and compute package, without
choosing for humans. Actual existing-converter legacy acceptance500/500 gold,
0/500 mutations. Prior96-generation account delta351.470s supports a planning
estimate8054.5s for200 qualification plus2000 baseline generations; not a guarantee
or new quota/launch approval. Original scorer primary; V3 remains descriptive.
AI-assisted review route reconfirmed by user, but actualmethod patch1d92f71f is
still unapplied despite proposal48 merge. D21 remainsTBD. Found concrete replay
controller gap (pilot/T2.10-only guards) before any attempted qualification.
No new repeated labels, scorer, prompt search, Study02 or T2.6 qualification.
Evidence results/runs/accelerated-rija-execution-20261130.json.


## 2026-11-30 T5.3 owner integration

Applied the exact supplied conflict-resolution aid after rebase onto adopted main;
preserved both progress sections and all reporting/error-analysis tests. 126 synthetic
statistics/report/error-analysis tests passed, changed-file Ruff and ownership passed.
No duplicate top-level tests. Production T5.3 stays partial pending HO-19/20/21;
no actual final-result read, report generation, GPU or API execution.
## 2026-11-30 T6.6 CPU preparation — rija

Explicitly authorized after joint PR47-policy adoption through mergedPR49
(df4eb8a). Existing safe calculator and C1-C5 verifier with default C1/C2/C3 and explicit boxed-only policy; Greedy-first batched conditional resampling, at most5 candidates, D12 fallback/tie rules; Tool-free majority-vote@5 and predeclared saved-stream comparison with actual versus algorithmic accounting; Bound source/input/policy/stage guards before real reader/model factory; one-use prepared backend; Structured traces, failed-generation preservation and no gold/data dependency under agent/.
217 focused synthetic tests passed; changed-file lint passed. Source/files
and scope in results/runs/t66_cpu_preparation-20261130.json. No real data/model,
API/GPU/spending, production parent completion, human signoff or handoff.
Remaining: Natural-language D21 selection must explicitly align boxed-only C3 before real V6 use; Existing greedy-only native generator needs a reviewed sampling-capable driver; none is silently substituted; HO-03/HO-07, checkpoint selection/D15, actual runtime and separate stage launch remain required; No T6.2/T6.3 production acceptance, validation tuning, final evaluation or GPU run is claimed. Peer review/main integration pending.


## 2026-11-30 T2.10 completion and owner integration

PR54 jointly approved and merged1893c54: method replacement/D21 revision3 with
legacy-v1 primary, V3 descriptive only. Official finish check and HO06 verification
pass; task.py marked T2.10 done on this branch. Negative pilot findings and failed
T2.6 remain historical; no independent-human-review or noninferiority claim.
Applied exact combined owner patch81de5274 after all12 baseline/result hashes;
user separately approved correction9db3e205 for frozen control references/test lint.
512 focused tests passed with1 private-exemplar skip; real native goldens passed.
Shared converter500/500 gold,0/500 mutations; all8 snapshot files and installed HF
generation-source hash verify. Final rebase preserved tested source bytes and both
progress sections. Rayyan final PR52 source review/merge remains required before
source-bound T2.11 preflight/FREEZE; separate LAUNCH is still required.
Known exposure union148 verified,352 validation questions remain eligible; no fresh
qualification sample selected. No new GPU/API job, final-test read or HO07 publication.


## 2026-11-30 T2.11 / H19 / T2.7 — canonical qualification and acceptance

Merged jointly approved PR54/1893c54 and owner integration PR52/dd6bd72;
state-only PR56/19250fa recorded authorized qualification start. Fresh100 IDs
exclude all148 previous generation exposures including48 pilot questions.
Genuine renewed compact FREEZE and separate LAUNCH preserved with exact hashes.
Two HTTP400 requests created no job; confirmed Kaggle1MB limit, compacted only
transport using standard sparse Git retaining every bound runtime/coordination
file and genuine tag.861128-byte code accepted as one private saved version1.
Worker200/200 records,100/100 exact token pairs,50 calls/1 model/51 seed resets;
all controller/runtime/cache/input/mask/order/EOS evidence verified before gold.
Legacy primary80/100 numeric,7/100 correct,8 truncations; V3 descriptive41/100
numeric,2/100 correct. Raw internal V2 diagnostic is separately labeled, never
misrepresented as V3. Actual worker589.438s, bootstrap609.254s, settled account
quota614.535s,zero reserved/resources released; no new paid resource/final test.
Both humans genuinely accepted H19 NO_NEW_GRAMMAR in call5c395517; old scorer
3a456496 and MATH500 semantics unchanged. Activated only approved D21 policy
metadata and updated the old inactive-policy fixture for the now-adopted policy.
Official Gate A six checks passed;697 tests/zero skips,122.99s. New source logic,
prompt/scorer development, V3 adoption and historical T2.6 pass are not claimed.
Gate signature/tag, review/integration and HO07 publication/acknowledgment remain.


## 2026-11-30 Gate A signature/tag and HO07 publication

Rayyan formally approved exact PR57/6b1f5bc in the conversation; merged02afcf3.
Rija explicitly authorized her own signature, gate-a-passed tag and publication.
Official gate.py sign/tag recorded Rija only; annotated tag points0c091028.
Official handoff.py publish set HO07 READY after all prerequisites, main artifacts
and gate checks passed. All15 hashes verify; Rayyan consumer acknowledgment is
separate and remains pending. Authority and generated publication metadata are
recorded under results/runs/t27-gate-ho07-*.json. No new GPU/API run, final-test
access, Rayyan signature or consumer acknowledgment is fabricated.

## 2026-11-30 HO07 acknowledgment adopted; T2.8 CPU baseline preparation

Rayyan genuinely verified/acknowledged HO07 in the conversation. Official verify
and ack were recorded in PR59, merged a9a0046; the historical publication entry
above correctly predates this acknowledgment. HO07 is now usable by its consumer.

Started READY T2.8 through task.py. Added owned baseline preparation, collection,
controller/worker adapter and local analysis modules, YAML, thin preparation CLI
and protocol/runbook. Reuse canonical_hf.make_hf unchanged; all15 live HO07 files
still hash-match. Four existing conditions use the same500 validation questions.
The proposed new schedule adds100 replay generations per condition; these400
repeats are excluded from accuracy and require new review/FREEZE, never silently
covered by qualification authorization. Legacy-v1 primary, V3 descriptive only;
D19 remains human/TBD. No new prompt/scorer/test-data access or GPU/API call.

Actual native preparation: all500 questions/four conditions, exactly5 locked
training demonstrations,31 source hashes and8 snapshot hashes;248 known excluded
IDs and zero known overlap in the fresh100 prefix. Longest input1271 tokens plus
512 cap fits8192 context. Private request gzip9=262265 bytes; whole provider code
size is not yet verified. Both humans must reconcile intervening exposure at
FREEZE. These are development-tree preparation receipts, not a clean-main freeze.

50 new baseline tests passed. Evaluator/prompts/scorer/statistics checks with real
native tokenizer/exemplars/scorer acceptance:801 passed/zero skips in130.80s;
final acknowledgment/budget guard followup13 passed in2.15s. Ruff, graph and task
documentation pass. No full repository suite is claimed. Exact evidence is in
results/runs/t28-baselines-cpu-preparation-20261130.json. Fresh read-only account
quota at16:08 UTC:106249.91 seconds available,0 reserved, paid disabled; no session
was started. Proposed24000/24600s worker/provider caps and49200s conservative
reservation need whole-chain resource review; projected runtime is not measured.

Remaining: Rayyan review/merge; bind final clean main, compact transport under1MB,
official preflight and exposure/resource reconciliation; genuine joint FREEZE and
separate LAUNCH; one bounded run, verified results/tables/RunLogs and joint D19.
T2.8 stays partial. BL0019's D19/GPU acceptance requirements remain intact.

## 2026-12-01 T2.8 completed; D19 human decision pending

Authorized private Kaggle version1 finished exit0/no timeout. Downloaded only
worker receipts and predictions through official backend RPC. Bound controller,
stage, source, runtime, cache, transcript and hashes verified before gold. All
four conditions100/100 exact replay;2400 outputs,600 calls,one model. Legacy
primary correct/500: zeroA31,fiveA48,V1A7,zeroB45; fiveA is D1 reference9.6%.
B-A +2.8pp bootstrap95%[0,5.6]pp is not eligible under D19 lower-bound>0 rule.
Recommend retaining A; joint human D19 remains required. Tables/four RunLogs and
question-free receipts recorded under results. Wrapper7213.863s; account quota
after8970.517s used,0 reserved,paid disabled. No repeat GPU job, test data,
production V3 or unilateral D19 decision. Official finish check and task.py done
passed. Review/integration and HO08 publication remain separate.

## 2026-12-01 D19 adopted; actual CPU verifier acceptance

Approved PR61 merged5baf36b. Jointly directed D19/HO08 adoption PR62 merged
6b99370:retain A; V0 reference five-shot A9.6%; HO08 READY publication metadata
is on main. No baseline rerun, prompt/scorer change or new GPU/API job.
Executed existing verifier/no-data-access acceptance:107 passed/0.42s. Inspected
legacy-v1 natural-language C3/C2 alignment and gold-free checks; official T6.2
finish READY and task.py done recorded. Executed loop/calculator acceptance:
115 passed/0.71s; no new implementation/infrastructure. T6.3 finish check correctly
refuses absent five HO16 trained-checkpoint handoffs. Recorded actual upstream
blocker and partial state; preserve D15 and execution approvals. Evidence:
results/runs/verifier-acceptance-20261201.json. Rayyan can proceed with training
acceptance under its own genuine stage approvals; D19 is no longer pending.

## 2026-12-01 Private data outputs delivered; original OMI2 recovered

Explicit user-authorized private HF human transfer completed revision747880b;
row-level records6973/6973 correct plus manifests/reports downloaded back and
hash-verified. Recovered original OMI2 export from ingestion worktree, exact
c7a4cbbf hash,13776 candidates/6930 train questions; no reconstruction. Unchanged
producer CPU verification:13760 correct,16 incorrect; input/manifest/scorer hashes
unchanged. Explicit private OMI2 upload approval obtained after automatic review
required exact payload/destination consent; transfer revision98bb303 and all six
files downloaded back/hash-verified. Intermediate artifacts only, no pool freeze.
Rayyan sent pinned row-level references/hashes in PR64 comment7293169107 and
asked to stop duplicate reconstruction. Sparse Git/xz/base85 recipe and actual
955605-byte notebook proof sent PR65 comment7293186166; no new GPU diagnostic.
H17h recovered older107-test-pair queue rejected as substitute for approved104
queue; broader retrieval rejected by auto-review scope. Requested minimal
question-only104-pair projection, preserving default exclusions and all human
decisions. H17h remains unfinished; no gold access/labels invented.
Prepared actual T2.8 report sections separately, commit3409f04; data acceptance
and D7/D18 review handoffs on this branch. No main merge or active teacher-source
change, no repeated verifier tests, no GPU/API generation.
