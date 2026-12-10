# Final submission cleanup review

Date: 2026-12-10

Branch: `codex/final-submission-cleanup`
Base cleanup commit: `adca88a2a411193c4529f3bee0ba58ec8d532bfc`

## Scope and preservation

The README is restored from `d741c64b6ea421d991f2465a925f10a82d9ddd54` as its baseline. Its structure, diagrams, results narrative, references and Hugging Face links remain. The Data Code Availability section is absent; project and Hugging Face resource links are in the references. A placeholder Report badge is present. Experimental values were updated only where committed aggregate evidence supports them. V6/V6b remain clearly exploratory.

Internal coordination files not needed in the public tree were untracked and preserved in the private ignored archive. Required policy, schemas, receipts, frozen manifests, reproducibility guards and aggregate results remain tracked. The archive contains 411 files plus its manifest; SHA-256 entries record the source Git commit for each archived file. Frozen configurations, evaluator, scorer, prompts, verifier, checkpoints, results, qualification receipts and freeze tags were not changed. No project license was added.

## Validation

| Check | Result |
|---|---|
| Full pytest in fresh Windows clone | **Failed:** 1,555 passed, 27 failed, 20 skipped, 24 subtests passed (795.89 s) |
| README aggregate-number audit | Passed in prior cleanup validation |
| Wheel build and fresh install | Passed in prior cleanup validation |
| Dependency consistency check | Passed in prior cleanup validation |
| Streamlit AppTest (four tabs and example input) | Passed in prior cleanup validation |
| Scoped Ruff for changed Python files | Passed in prior cleanup validation |
| Repository-wide Ruff | 40 existing findings; frozen source was not changed |
| Linux/WSL regression | Not run: WSL is not installed |
| Full optional ML extras in fresh clone | Not run: PyTorch/Transformers unavailable in this offline test environment |
| Git history scan | Limited pattern scan: no common credential-pattern matches in 1,588 locally reachable blobs; not a security certification |

The 27 failures were:

- `tests/test_demo.py::test_offline_pipeline_smoke_is_synthetic_and_trains` — PyTorch was absent.
- `tests/test_evaluator.py::test_kaggle_bootstrap_preserves_locked_environment` — Windows PATH separators differ from the POSIX expectation.
- Evaluator fixture failures: `test_final_first_fixture_run_succeeds_second_is_permanently_refused`, `test_final_predictions_preserve_error_review_context`, `test_final_each_frozen_seed_can_run_once`, `test_final_failed_attempt_remains_consumed_and_blocks_other_seeds`, `test_final_existing_or_concurrent_evidence_cannot_be_overwritten`, `test_final_input_change_during_generation_fails_and_retains_attempt`, `test_final_symlinked_checkpoint_is_refused`, `test_final_math500_uses_symbolic_scoring`, `test_final_custom_driver_receives_frozen_system_settings`, `test_final_five_shot_changes_refused_before_gold_or_generation[symlink]`, `test_final_frozen_five_shot_success_records_inputs`, `test_final_five_shot_change_during_run_retains_failed_attempt`, and `test_final_exemplar_change_during_loading_refuses_before_test_read` — frozen config byte checks failed.
- `tests/test_evaluator.py::test_controller_payload_refuses_locked_data_and_unbound_metadata[symlink]` and `test_baseline_payload_rejects_hidden_data_before_model_construction[symlink]` — symlink creation requires unavailable Windows privileges.
- `tests/test_evaluator.py::test_baseline_real_prepare_refuses_before_opening_data_or_tokenizer[wrong_owner]` — fixture setup did not create the expected path.
- Schema 2 fixtures `test_schema2_synthetic_final[V0_zero_A]`, `[V0_five_A]`, `[V1_A]`, `[V2]`, `[V3b]` — frozen config byte checks failed.
- Scorer checks `tests/test_scorer.py::test_previous_experimental_grammar_preserved_and_dispatch_is_benchmark_specific` and `test_v3_dispatch_preserves_v2_and_math500` — expected source digests differed from measured digests.
- `tests/test_stats.py::test_symlinked_prediction_is_rejected_before_reading_target` and `test_report_symlink_cannot_escape_results` — Windows denied symlink creation (WinError 1314).

The run used Python 3.11 and the test dependencies, but omitted optional `train` and `eval` extras; the PyTorch-dependent smoke test therefore lacked its dependency. No source or tests were weakened to conceal failures. A pinned Linux run with optional dependencies is still required to resolve fixture/hash findings.

## Privacy, release and remaining decisions

The working-tree index excludes `.env`, private datasets, checkpoints, predictions and reviewer sheets. The historical scan was limited to common credential patterns and selected private-artifact path patterns; prior Git history remains intact. No secret was surfaced by that scan. A complete secret scanner and manual historical review were not run.

The existing `v1.0-submission` release and tags were preserved. No release was published, no history was rewritten, and nothing was merged into `main`. The project license, final university report link, and independent human error-analysis labels remain author decisions or deliverables. The repository is **not ready for final submission approval** until the full suite passes in pinned Linux with required extras and the authors decide the project license.


The README number audit was rerun on this branch with `PYTHONPATH=src python scripts/check_report_numbers.py README.md` and passed. A new wheel-build attempt was blocked because DNS access to PyPI is unavailable; the earlier fresh wheel build/install result remains historical evidence.
