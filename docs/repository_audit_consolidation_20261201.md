# Repository consolidation audit — 1 December 2026

## Scope and evidence reviewed

This audit is against `origin/main` at `67b8ecd69c9b643d581e262e6eed42b0662e45f4`, plus the locally available Rija report branch (`3409f04e4f05419e70066996d4d59b71d4573fe5`) and WSP branch (`94dba57ee6c6a2e6b1940e4ec57750b66a020e92`). GitHub API access failed from this environment, so current PR state was not independently queried. PR #69’s report draft and PR #68’s WSP result remain separate branch work pending integration. This audit does not alter task, gate, decision, handoff or blocker state.

## Classification

| Class | Components | Current assessment |
|---|---|---|
| Current scope | `src/tinymath/eval`, `configs/eval`, `src/tinymath/train`, `src/tinymath/teacher`, `src/tinymath/data`, `scripts/`, `configs/train` | Shared evaluation and training code, gated teacher workflow, data preparation, and deterministic test support exist. Production paths retain explicit readiness checks. |
| Historical evidence | `results/runs/t28-hf-baselines-20261130-01_*.json`, T2.11 qualification, D19 records, teacher pilot report and ledger, T2.6 records | Preserve as-is. T2.6 remains historically failed; HF fixed-condition qualification is distinct from HF–vLLM substitution. |
| Exploratory current-scope extension | WSP branch/PR #68 | CPU-only calibration is complete with a negative accuracy-first selection. It is not validation or test evidence and is not yet present in this main snapshot. |
| Future scope | OMI-2 training, V3a/V4a/V4b, verified-pool comparisons, agentic solver/verifier, voting, NF4, MATH-500, parameterized benchmark, GRPO, curriculum, RAG, MCP/A2A | Preserve code and evidence; the proposed scope amendment defers these from required submission execution. No task state is changed here. |
| Private/generated artifacts | Local datasets, checkpoints, Kaggle receipts, frozen snapshots, model caches, prediction payloads | Keep in approved private storage or local ignored paths; do not include them in a submission patch. |
| Submission gap | Demo code and ownership, package extras, root README, tiny CPU training smoke | A demo implementation and focused helper tests were prepared but cannot be committed until ownership is assigned. README and `pyproject.toml` belong to Rayyan; `.gitignore` and `OWNERS.yaml` are governance-controlled. Exact owner patch is preserved separately. |

## Verified results

The T2.8 validation RunLogs contain four 500-question conditions: V0 zero-shot A 31/500 (6.2%), V0 five-shot A 48/500 (9.6%), V1 structured A 7/500 (1.4%), and zero-shot B 45/500 (9.0%). D19 retains system A because the paired-bootstrap lower bound was not strictly positive. The teacher pilot report records 1,000 candidates, 935 marked correct, 999 extractable, settled price-accounted usage of $0.062589 and a 76.67-minute first-submission-to-settlement interval. These figures are pilot/baseline evidence only.

No committed full V2 or V3b training result or GSM8K final-test result was found in the inspected repository snapshot. The presentation figures for such runs must remain excluded unless matching provenance-bound receipts are supplied.

## Coordination snapshot

The current coordination scripts report D7 and D18 as TBD, Gate C eligible for signature after the teacher-pilot decision, and BL-0013 open for the deferred 97/100 student-engine substitution qualification. H18 and H12-Rija are listed as ready. This report does not decide D7/D18, sign Gate C, close BL-0013, or change the adopted core path.

## Test and runtime observations

Focused tests executed on 1 December:

- Training fixtures: tests/test_sft.py — 75 passed.
- Evaluation/scoring/prompt/statistics: 788 passed, 13 skipped.
- Decontamination and data dedup/splits: 63 passed.
- Teacher preparation/production/standard transport: 98 passed, plus 24 subtests.
- Draft demo helper tests (before packaging into the owner-review patch): 4 passed.
- Coordination definitions and graph validation: 79 tasks, 26 handoffs, 10 gates and 21 decisions validated with no deadlocks; generated TASKS.md is in sync.
- Patch whitespace check and ownership check passed for the shared documentation changes.

The full suite was previously attempted but not completed: it was interrupted after 29 passed and 2 failed. The failures were tests/coord/test_accelerated_preparation.py::test_reduction_is_consistent_and_other_decisions_are_preserved (stale fixture hash after D19 was adopted) and tests/coord/test_coord.py::test_docs_and_definitions_in_sync (Rayyan-owned T3.14 is in tasks.yaml but absent from agents/RAYYAN.md). Both touch governance-owned coordination material and were left unchanged. Do not report a full-suite pass.

A real tiny-model CPU training smoke could not run: Transformers is absent from this local runtime. Existing tests/test_sft.py are CPU fixtures rather than optimizer/trainer execution. The committed Kaggle T4 training smoke verifies environment compatibility and synthetic steps, but does not count as full student training.

Streamlit and Transformers are not installed locally. The helper tests passed, but the UI launch and live-inference smoke remain unverified. Ruff is absent; no lint pass is claimed. No API, GPU or final-test execution was started.

## Next concrete steps

1. Rayyan reviews/applies the README and packaging changes in the separately supplied owner patch (SHA256 51b2b10951ae1644f53b0269a7fa5b9f1029f25b6c8c5d3de5ac3c142bf4c896).
2. Both active leads review the exact `OWNERS.yaml` allocation and `.gitignore` change through the normal governance PR workflow.
3. Once ownership is adopted, commit the demo and run its installed Streamlit smoke test.
4. Rija completes PR #69 review/merge through GitHub when available; avoid duplicating its report draft.
5. Both leads decide D7 and D18 from the settled teacher pilot, then complete the official Gate C workflow.
6. Rayyan resolves the T3.14 role-file consistency issue; coordination regression fixture for D19 also needs a governance-owned correction.
7. Continue only after accepted pools and relevant exact execution approvals exist. No GPU, paid API or final-test run was launched by this consolidation work.

## CLI and hygiene findings

The implemented entry points include download/split, baseline evaluation, teacher generation, SFT, evaluation, final evaluation, and results-only table generation. The proposed names in the brief are not all literal repository commands. In particular, `scripts/build_pools.py` is absent; pool construction currently lives in library modules and has no consolidated CLI. Several Makefile experiment targets explicitly exit with “Not implemented.” These are real end-to-end usability gaps, and Makefile/training/data entrypoints are Rayyan-owned. Do not paper over them with README-only command examples.

The tracked-file scan found no OpenAI-style, Hugging Face or AWS credential-shaped values and no tracked files larger than 20 MiB. Historical T2.6/T2.8 records contain local machine-path references; those are preserved historical evidence. New runtime and demo code uses repository-relative paths or explicit environment variables.

The report methodology draft at Rija branch commit `3409f04e4f05419e70066996d4d59b71d4573fe5` is not in the current main tree. GitHub API access was unavailable, so PR #69’s current state could not be checked.
