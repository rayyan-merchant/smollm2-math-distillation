# Experiment implementation and evidence status

Evidence reviewed on 1 December 2026. Implementation status and experimental execution are tracked separately.

| Configuration | Implemented in repository | CPU tested | GPU qualified | Experimental run completed | Results verified |
|---|---|---|---|---|---|
| V0 zero-shot A | Yes | Yes | Yes | Yes, GSM8K validation n=500 | Yes, 6.2% |
| V0 five-shot A | Yes | Yes | Yes | Yes, GSM8K validation n=500 | Yes, 9.6%; selected reference |
| V1 structured A | Yes | Yes | Yes | Yes, GSM8K validation n=500 | Yes, 1.4% |
| System A/B ablation | Yes | Yes | Yes | Yes, GSM8K validation n=500 | Yes; system A retained under D19 |
| Teacher pilot | Yes | Mock/resume and production guards tested | Not applicable | Yes, 1,000 responses | Yes, report and settled ledger |
| Full teacher run | Yes, resumable production path | Yes, mocked | Not qualified here | No | Pending D7/D18, pool acceptability and separate exact launch |
| V2 human SFT | Yes, shared trainer | Synthetic fixtures and Kaggle smoke evidence | Environment smoke only | No full training run | Pending accepted human pool and authorized training |
| V3b raw Luna distillation | Yes, shared trainer | Synthetic fixture paths | Environment smoke only | No full training run | Pending full teacher generation, accepted raw pool and authorized training |
| V-WSP | Yes on PR #68 branch, merged into this consolidation branch (not main) | Yes | No | CPU calibration only | Negative calibration result; no validation |
| Canonical HF qualification / Gate A | Yes | 788 evaluator/scorer/prompt/stat tests include harness coverage | Qualified HF runtime | Qualification completed | Replay and scorer harness evidence recorded; HO-07 published |
| Final GSM8K test comparison | Yes, gated runner | Yes, access protections | Runtime qualification exists | No final-test execution | Pending checkpoints and separate final-run authorization |

The committed validation evidence is in `results/runs/t28-hf-baselines-20261130-01_*.json`. The teacher pilot is detailed in `reports/teacher_pilot.md`. No V2/V3b full-checkpoint result or final-test score is represented as verified here.

## Consolidation checks

On 2 December, Python 3.12 full suite: **1,558 passed, 18 skipped, 24 subtests passed, 2 failed**. The exact failures are `tests/coord/test_accelerated_preparation.py::test_reduction_is_consistent_and_other_decisions_are_preserved` (stale D19 fixture digest) and `tests/coord/test_coord.py::test_docs_and_definitions_in_sync` (T3.14 missing from Rayyan's role document). Both are governance-owned and remain untouched.

Focused offline results: evaluator/scorer/prompts/statistics 792 passed and 13 skipped; SFT 75 passed; data/decontamination 140 passed and 1 skipped; teacher preparation/production/standard transport 98 passed plus 24 subtests; demo/report-number/offline-smoke tests 9 passed. The source-bound figure generator produced PNG/SVG plus evidence hashes and manifest. `scripts/check_report_numbers.py` passes `docs/README_SUBMISSION_PROPOSED.md` and rejects the stale root README's V2/V3b/final-test numerical claims.

The synthetic offline smoke converts a toy GSM8K-style solution, uses the shared prompt and training preparation, runs the offline teacher transport and mock pool builder, performs a CPU PyTorch optimizer step with finite loss and changed weights, saves/reloads a toy checkpoint, generates one token, and writes a report. It used no private or held-out data, GPU, or paid API. This does **not** exercise the production Transformers/TRL trainer. Streamlit is not installed, so the UI launch remains unverified. No GPU or paid API run was launched.

This working branch has a demo implementation, report checker, notebook wrappers, WSP integration, figures, and a corrected README/package proposal. They are not on `main`; Rayyan's README/pyproject/.env files and the joint owner/governance amendment still need review and adoption. The existing Makefile's pool/sweep/freeze/table targets remain explicit placeholders.
