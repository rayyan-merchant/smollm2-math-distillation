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
