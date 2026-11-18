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

## 2026-11-19 T3.2 partial, pinned discovery ingest

- Files: `src/tinymath/data/omi2.py`, `tests/data/test_omi2.py`, `scripts/download_data.py`, `docs/omi2_notes.md`, `reports/omi2_stats.json`, and the official task record. Shared the existing raw downloader's range-reader implementation with the ingest module while retaining its existing import. Added bounded reads and transient-network retries after the first real fetch timed out.
- Read the pinned OMI-2 card and shard listing at `469216e3f46f4dacf476b382e192485ea51a143e`. Confirmed the four string fields in the live Parquet schema. Discovery inspected the first 10,000 rows of `data/train_1M-00000-of-00003.parquet`, one of three train_1M shards. The report labels this as a prefix, with complete_subset=false and final_D9_sample=false.
- Observed sources: 129 gsm8k, 1,369 augmented_gsm8k, 130 math, and 8,372 augmented_math. Removed nine original-source candidates matching nine normalized validation questions and excluded 8,502 non-GSM8K rows. Retained 1,489 candidates comprising 120 gold-reference and 1,369 voted-reference rows. These represent 1,482 problem IDs, with 266,343 completion tokens from the pinned student tokenizer. All retained original-source questions matched locked training records.
- Original-source gold comes from the canonical train problem, with release expected_answer preserved in metadata. Augmented references retain gold_kind=voted. Known train questions share canonical problem IDs across sources, and new augmented questions use normalized-question hashes. Candidates keep verified=false and an empty final_answer until the shared extraction/verification stage. Final ratio sampling is pending D9.
- Commands: `python -m tinymath.data.omi2 --subset train_1M --max-rows 10000`, `TINYMATH_HUMAN_ACCEPTANCE=1 TINYMATH_OMI2_ACCEPTANCE=1 python -m pytest tests/data tests/test_no_test_access.py tests/utils -q`, and `python -m ruff check src tests envs scripts/download_data.py`. Used `PYTHONPYCACHEPREFIX=/tmp/tinymath-riya-pycache` and the pinned PyArrow 26.0.1 dependency.
- Verification: 156 tests passed without skips. Real acceptance checked zero retained validation questions, original/voted provenance, unique candidate IDs, content hashes, all completion-token counts, and report totals. Synthetic regressions covered both validation sources, unknown originals, ambiguous gold, malformed inputs, sample scope, bounded range reads, timeout retries, and position consistency after failed reads. Existing downloader reader import compatibility, dependency checks, graph validation, task-documentation checks, Ruff, and diff checks passed. HO-02, HO-03, and HO-06 all matched their published hashes. The candidate JSONL remains ignored by Git.
- `check_ready.py T3.2 --finish` correctly reports D9 TBD. Used `task.py partial` to record the missing decision and exact replay/acceptance commands. Riya, Rija, and Rayyan must record D9's subset and fixed source ratio. Riya then completes chosen-subset ingestion and seeded ratio sampling, reruns acceptance, and checks finish readiness before recording done. This commit is local pending the user's push.
