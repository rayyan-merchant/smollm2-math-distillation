# Experiment implementation and evidence status

Evidence reviewed on 2 December 2026. Implementation status and experimental execution are tracked separately.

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
| V-WSP | Yes, inherited through PR71 | Yes | No | CPU calibration only | Negative calibration result; no validation |
| Canonical HF qualification / Gate A | Yes | 788 evaluator/scorer/prompt/stat tests include harness coverage | Qualified HF runtime | Qualification completed | Replay and scorer harness evidence recorded; HO-07 published |
| Final GSM8K test comparison | Yes, gated runner | Yes, access protections | Runtime qualification exists | No final-test execution | Pending checkpoints and separate final-run authorization |

The committed validation evidence is in `results/runs/t28-hf-baselines-20261130-01_*.json`. The teacher pilot is detailed in `reports/teacher_pilot.md`. No V2/V3b full-checkpoint result or final-test score is represented as verified here.

## Submission verification (2 December 2026)

The local CPU-only submission verification is recorded in `results/runs/submission-verification-20261202.json`. The complete regression suite passed 1,564 tests, skipped 18 protected or opt-in checks, and passed 24 subtests in the full training/evaluation extras environment. The package built and installed, the synthetic CPU TRL integration passed, both synthetic pool builders and the offline smoke passed, and the Streamlit interface rendered all three tabs. No production API, GPU, full training, WSP validation or final-test run was performed. The D22 scope and ownership amendment was adopted through PR #72, merged as `1342e5bc095f09c85893fd67654879f64f336256`.
