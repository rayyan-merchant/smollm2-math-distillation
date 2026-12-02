# Kaggle notebook runbook

The four notebooks in `notebooks/` are thin wrappers around the shared TinyMath repository. They contain no copied model/data implementations and have no saved outputs.

| Notebook | Purpose | Execution status |
|---|---|---|
| `01_prompting_baselines.ipynb` | Verify and display the completed four-condition T2.8 validation RunLogs | Read-only; does not regenerate baselines |
| `02_v2_training.ipynb` | Run the shared T4.1 trainer on the accepted human pool | Disabled by default; needs accepted pool/manifest, snapshot, source pin, authorization and resource plan |
| `03_v3b_training.ipynb` | Run the same trainer on the accepted raw Luna pool | Disabled by default; needs completed teacher pool and the same source-bound execution evidence |
| `04_gsm8k_evaluation.ipynb` | Read baseline results and optionally invoke shared validation/final evaluation commands | Both execution switches default off; final evaluation remains human-gated |

Before using a notebook, provide a repository checkout with no source mismatch, set `TINYMATH_SOURCE_COMMIT` to its exact commit and mount accepted private artifacts through Kaggle inputs. The training notebooks use `scripts/train_sft.py`; it checks readiness and requires the authorized task inputs. Do not paste credentials or private pool contents into cells or outputs. Production cells must remain off until their exact FREEZE/LAUNCH authorization is available.

The baseline notebook intentionally reuses the verified RunLogs rather than repeating the completed 500-question runs. The evaluation notebook never opens GSM8K test data in its default path. Its final-test cell stays disabled and calls the existing human-only runner if later authorized.

Clone the course repository at https://github.com/rayyan-merchant/smollm2-math-distillation and check out the reviewed source commit. For local read-only notebook cells, use the README environment. For Kaggle production, use the exact approved Python 3.13.16 native T4 environment and the [training overlay](../envs/kaggle/native-t4-20261128/training-overlay.lock.txt). The package extras do not qualify the production GPU environment.
