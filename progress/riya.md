# progress log: riya

Append only your own entries (one per task step). Format:

## <date> T<id> <state>
- Files: ...
- Commands run: ...
- Tests: <passed/failed counts>
- Open questions / next step: ...

## 2026-11-18 T2.2 / T2.3 blocker fixes proposed

- BL-0003 proposal adds `scripts/make_golden.py` to Rija's ownership. The ownership checker confirms the path is permitted for Rija and rejected for Riya.
- BL-0004 proposal documents the initial raw GSM8K export preparation exception and narrows the source guard accordingly. The builder refuses preparation after the Git split lock before reading raw data, while retaining deterministic pre-lock rebuilds. Added synthetic regression checks and corrected split-module and wrapper lint.
- Verification: 76 split/isolation tests passed. Broad CPU suite passed 326 tests with 11 opt-in tests skipped and four live-named checks selected separately. Ruff passed for src, tests, envs, and the split wrapper. Graph validation and generated task documentation checks passed.
- Compared all five synthetic exports against the original implementation at 8335c94. Outputs matched byte for byte. The actual checkout's split lock also blocked a preparation attempt before raw reads. Locked artifacts and published handoff records have an empty diff.
- Next step: all three leads review the governance proposal, including Rija's source-guard change, before merge. BL-0003 and BL-0004 remain open pending approval and integration.

- Final verification: both coordination simulations passed. Together with the broader CPU checks and the two live-harness prompt tests, all 330 tests passed, with 11 opt-in integration checks skipped.

## 2026-11-19 T3.1 done locally

- Files: `src/tinymath/data/gsm8k_convert.py`, `tests/data/test_gsm8k_convert.py`, `reports/pools/human_conversion_manifest.json`, and the official T3.1 task state.
- Implemented plain and calculator-annotated conversion with preserved line breaks and explicit rejection of malformed final markers. The exporter reads only `load_split('gsm8k_train')` and reconstructs the final marker from the normalized split's separate gold-answer field. Pool IDs use `human_` plus the source problem ID. Rows retain `verified=false` for the later shared verification stage.
- Used the existing token-counting utility with student revision `a10cc1512eabd3dde888204e902eca88bddb4951` and installed transformers 5.22.2 / tokenizers 0.23.3 from the training lock. Exported 6,973 rows per file to `data/pools/human_train.jsonl` and `human_train_annotated.jsonl`. Total completion tokens were 698,856 plain and 919,257 annotated.
- Commands: `python -m tinymath.data.gsm8k_convert`, `TINYMATH_HUMAN_ACCEPTANCE=1 python -m pytest tests/data/test_gsm8k_convert.py tests/data/test_splits.py tests/test_no_test_access.py -q`, `python -m pytest tests/test_scorer.py -q`, `python -m ruff check src tests envs`, and the official handoff, graph, task-documentation, and finish-readiness checks. Set `PYTHONPYCACHEPREFIX=/tmp/tinymath-riya-pycache` throughout.
- Tests: 96 conversion, split, and isolation checks passed including real acceptance over every exported row. Both variants matched every source gold answer and independently recounted completion-token total. Plain rows had no calculator spans and annotated rows preserved all source spans. Existing scorer callers passed 89 tests with two separate real-validation checks skipped. Ruff, graph validation, generated task documentation, and dependency checks passed. A repeated real export produced byte-identical JSONL files and manifest. HO-02 and HO-06 hashes still matched.
- Official `check_ready.py T3.1 --finish` passed before `task.py done T3.1`. Generated JSONL files remain ignored. The tracked manifest contains counts and content hashes. The implementation and task record are local pending the user's push and peer review.

## 2026-11-24 T3.2 partial — bounded OMI-2 ingestion

- Followed the repo's task order: T2.1/T2.2/T3.1 were already done; T1.2 is
  blocked on Riya's HO-04 acknowledgement (BL-0008). T3.2 readiness passed.
  Created the isolated `riya/T3.2-omi2-ingest` branch from current origin/main;
  pulled successfully. Rija's existing checkout and uncommitted work are intact.
- Files: `src/tinymath/data/omi2.py`, `tests/data/test_omi2.py`, expanded
  `docs/omi2_notes.md`, `reports/omi2_stats.json`, aggregate evidence in
  `results/runs/t32-omi2-preview-20261124.json`, and tracker/blocker records.
- Pinned public README downloaded and hashed. Implemented revision-pinned bounded
  streaming, explicit source filtering, gold/voted provenance, normalized removal
  of every validation overlap, original-question linkage to locked train IDs,
  pinned completion-token counts and provenance hashes. Preview records remain
  unverified; extraction waits for HO-07/T3.6. No subset/ratio sampling occurs.
- Real command: `python -m tinymath.data.omi2 --split train_1M --limit 10000`.
  Retained 1,489 rows (120 original/gold, 1,369 augmented/voted); removed nine
  validation overlaps and excluded 8,502 non-GSM8K rows. Zero validation overlaps
  remain; total completion tokens 266,343. Independent checks verified export
  SHA256, unique IDs, counts and zero validation matches. JSONL stays ignored at
  `data/pools/omi2_ingest/preview.jsonl`; no data uploaded or committed.
- First real attempt stopped before writes on an empty expected answer in an
  excluded augmented_math row. Fixed source filtering to precede answer-field
  checks; regression added. All retained GSM8K rows still require complete fields.
- Tests: 34 new ingestion cases pass within the full CPU run: 700 passed,
  16 opt-in/private-input skips, five live-named tests deselected. Ruff for
  src/tests/envs, graph validation and generated task documentation passed.
  Local preview used datasets 5.1.0 with temporary dependencies; inherited
  NumPy/SciPy warning noted, not a GPU environment replay.
- `check_ready.py T3.2 --finish` correctly blocks on D9. Recorded partial through
  task.py. Next: all three humans decide D9 from the notes and sufficient source
  coverage; Riya implements that approved final sampling. The prefix alone cannot
  supply the planned original-only pool or justify an augmented ratio. No test
  answers, scorer, prompts, template catalogs, GPU, paid compute or signoffs used.
- Runtime caveat: both public preview processes remained alive after reporting;
  terminated only their identified PIDs after output verification. Streaming
  teardown remains unverified and must be investigated before unattended runs.
- Source and aggregate-only evidence committed locally. Automatic approval review
  rejected pushing the branch because destination-specific approval for GitHub
  source-code egress was missing; no push or PR was performed.

## 2026-11-24 T3.2 — shutdown fixed; D9 proposal ready

- User explicitly requested the fix and authorized future implementation on both
  Rija's and Riya's behalf. This task remains Riya-owned; no human decision,
  signoff, acknowledgement or Rayyan approval is inferred from that authorization.
  Pulled current main successfully before work. BL-0009 still correctly blocks
  final sampling and completion pending D9; diagnostic work was explicitly requested.
- Reproduced the native hang with a ten-row public stream. Native samples locate
  the main thread in libarrow.2600 ThreadPool::Shutdown during static destruction.
  Explicit iterator closure alone and disabling prebuffer in the Dataset scanner
  both still hung; stopped only the three identified task-owned controls.
- Replaced the scanner path with revision-pinned HfApi shard discovery,
  HfFileSystem handles and synchronous ParquetFile batches. No background
  prebuffer, no threaded column decoding; readers close on row limits and errors.
  No dependency locks, prompts, scorer or generation settings changed.
- A time-bounded live 10,000-row CLI regression exited 0 in 52.24 seconds and
  preserved the original export SHA256 exactly. Evidence:
  results/runs/t32-shutdown-verification-20261124.json and
  results/runs/t32-shutdown-fixed-preview-20261124.json. Original evidence remains.
- Added question/source-only coverage auditing. The full pinned train_1M audit
  exited 0 after reading 1,000,000 rows. Original source: 14,764 solution rows,
  988 validation matches removed, 13,776 rows remaining over 6,930 training
  questions; the cap of two retains all 13,776. Source/coverage aggregates are in
  results/runs/t32-omi2-train1M-coverage-20261124.json. These are counts before
  downstream quality/length/answer/decontamination/deduplication filters.
- Exact proposed D9 value and evidence in docs/omi2_d9_proposal.md: pinned
  train_1M, 100:0 original:augmented in both raw and verified pools, with no
  automatic augmentation if too few candidates survive later filters. D9 remains
  TBD until the required specific team approval and governance PR.
- Verification: 41 focused ingestion tests pass; full CPU suite 707 passed,
  16 existing opt-in/private-input skips, five live-named tests deselected.
  Full Ruff, graph validation and generated-document checks pass. Cleanup tests
  cover limit completion, early close, malformed input and projected coverage.
- Updated task state through reopen/partial tracker commands with this evidence.
  No final sampling, gold/test access, GPU use, uploads, remote push or PR.

## 2026-11-24 D9 — Rayyan approval reported

- Rija reported Rayyan's approval of the exact train_1M / 100:0 original:augmented
  proposal in chat. Recorded that provenance in docs/omi2_d9_proposal.md without
  claiming an independent GitHub review.
- Prepared docs/d9_decision_approved.patch with the exact D9 row, date and change
  log. `git apply --check --unidiff-zero` passes. The active governance file,
  BL-0009 and T3.2 partial status are unchanged pending the required governance
  PR. No final sampling or pool freeze performed.
- The earlier destination-specific GitHub push approval remains outstanding;
  no new push attempt, PR creation or remote publication was performed.

## 2026-11-24 D9 — governance PR authorized

- User explicitly approved pushing the task branch to
  rayyan-merchant/smollm2-math-distillation and opening its governance PR.
- Applied the exact approved D9 value to DECISIONS.md on the feature branch,
  with date/change log and approval provenance. Team PR review is still pending;
  no GitHub vote, main-branch merge or human signature is claimed.
- BL-0009 stays open and final sampling remains blocked pending governance
  integration. The prepared patch is retained as historical evidence.

## 2026-11-24 D9 — PR #28 opened

- Published the authorized commits to remote branch `riya-T3.2-omi2-ingest` and
  opened https://github.com/rayyan-merchant/smollm2-math-distillation/pull/28
  against main. GitHub rejected the original `riya/` prefix because an existing
  branch occupied it; used a non-conflicting name without replacing any branch.
- PR includes the ingestion/shutdown fix, aggregate evidence, D9 value and review
  requirements. No merge, review vote, gate signature or blocker closure performed.
  Final sampling remains blocked pending governance integration.

## 2026-11-24 D9 — governance separated from ingestion

- User relayed the team's requested sequence: approve/integrate D9 separately,
  then finish T3.2 sampling/export and zero-validation-overlap acceptance before
  merging its implementation. Checked current GitHub state: Rayyan's D9-scoped
  approval is in a COMMENTED review on #28; no formal approval votes inferred.
- Isolated exactly the prior D9 decision commit into a one-file branch from main
  and opened https://github.com/rayyan-merchant/smollm2-math-distillation/pull/29.
  Required three-person governance review remains pending; no automatic merge.
- Removed D9's active governance change from #28 through a new reverse commit,
  preserving history and review comments. Removed the duplicate draft patch and
  updated this branch's D9 notes to point to #29. #28 stays open for ingestion.
- T3.2 and BL-0009 remain partial/open until D9 lands and final selection/export
  with source/gold-kind counts and zero validation overlap are actually verified.
  No third approval, final output, acceptance result or pool freeze is invented.

## 2026-11-24 T3.2 done — final export under merged D9

- User confirmed #29 approved/merged; verified GitHub merge e641d3e on main and
  integrated it into this ingestion branch. Resolved BL-0009 through the tracker
  and reopened T3.2 for real acceptance. No decision or review vote was invented.
- Implemented final mode guarded by the exact merged D9 row/commit and complete
  source scan. Configs/data/omi2.yaml records pinned train_1M, original-only 100:0,
  seed 0, two-per-problem selection and a stop-for-team-review minimum. Synthetic
  checks reject local-only approval, changed policies, partial scans and bad sources.
- Real final run scanned all 1,000,000 rows and exited 0: 13,776 original/gold
  candidates over 6,930 locked training questions, 988 validation matches removed,
  zero remaining validation overlap. All originals already fit cap2 (84 single,
  6,846 double candidates). The candidate set is retained for downstream T3.12;
  no premature 5,000-row raw/verified pool or freeze was constructed.
- Independently read and checked the actual 16,789,781-byte export, source/config
  hashes, IDs, source positions, canonical training questions/gold, source/kind
  counts and cap. Export SHA256:
  c7a4cbbf37b0d626e9744c984922a80c03d193330250b96183e8cb7f435d3031.
  Canonical reports/omi2_stats.json updated only after acceptance, with original
  preview stats archived. A final candidate manifest is under reports/pools.
- Independent token recount exposed standalone tokenizer.json versus prescribed
  factory differences. Raw JSON gives 2,246,723 tokens; the unchanged factory and
  its independently reconstructed native backend agree on every row at 2,248,879.
  Config/version/hashes and 1,389 differing rows are documented in the tokenizer
  configuration audit and notes for Rayyan's training-consistency review. No
  Rayyan-owned utility, source text, token count or tokenizer behavior changed.
- 56 focused ingestion tests pass; full CPU suite 722 passed, 16 skipped, five
  live-named checks deselected. Full/scoped Ruff and coordination checks pass.
  Nonfatal HF read timeouts were handled by client retries with unchanged inputs.
- check_ready.py T3.2 --finish passed; task.py recorded done with real receipts.
  PR #28 remains peer-review/merge work. JSONL stays ignored/local; no dataset
  upload, model generation, final/test evaluation or paid compute occurred.
