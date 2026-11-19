# T2.5 Kaggle GPU acceptance

The real HF and vLLM evaluator smoke checks both succeeded on the same first 20 locked GSM8K validation rows. This is execution acceptance only. Both runs scored **0/20**, with **20/20 format failures** and one truncated output each. The model produced nonempty text for every item but did not follow the required final-answer format. These results must remain visible when Rija reviews T2.5; they do not establish baseline quality, engine agreement, or Gate A acceptance.

| Engine | Items | Correct | Format failures | Truncated | Evaluation wall time |
|---|---:|---:|---:|---:|---:|
| HF | 20 | 0 | 20 | 1 | 71.964 s |
| vLLM | 20 | 0 | 20 | 1 | 100.775 s |

The native summaries are in `results/runs/t25-kaggle-v2/{hf,vllm}/summary.json`; native RunLogs are `results/runs/smoke_{hf,vllm}_lr0_s0.json`. Their original output manifests bind the predictions/checkpoint/summary files from the private notebook, rather than describing this smaller committed report directory. Full validation predictions are retained locally under ignored `results/predictions/smoke_{hf,vllm}_lr0_s0/` and in the private Kaggle output. No test predictions, training data, environments or model weights are committed.

Private notebook: https://www.kaggle.com/code/rayyannmerchant/tinymath-t25-evaluator, version 2. Exact evaluated source: `b6000291c351584a1137245d0055e5bec320e149`; worker: `23f6db88f116652725a6bf2e87be641db08afec9`. The receipt records the source/payload/worker hashes. Python 3.13.16, Linux, Tesla T4; the locked HF and serving environments were replayed unchanged. Both readiness checks passed. Rayyan executed the run; the worker used Rija's role only for the read-only readiness check and wrote no task, handoff or gate state.

Rayyan explicitly approved transferring all five unchanged HO-06 files through four private CPU-only preparation notebooks. Their outputs supplied the opaque whole-handoff checks; evaluation selected only the first 20 validation items. The split source is Hugging Face commit `cef2faaef1f94538538acfb0d49c8909c1a4d021`, whole-directory SHA256 `dc0b3de377411ea6d6f31e8e087daf054e85f63bc25d30781b3240258385aa2f`.

Independent checks verified matching item IDs, exact source hashes, frozen requirements and input hashes, observed package versions against each lock, prediction and summary hashes, original output manifests, RunLog equality, and recomputed summary rates. `envs/reports/t25/kaggle-v2/verification.json` records the checks; the same directory retains original setup/discovery/evaluation logs and the receipt.

Version 1 failed before evaluation: bootstrap uv 0.13.9 leaked through PYTHONPATH and shadowed pinned uv 0.13.7. The worker now exposes the native uv binary through PATH only. A regression test reproduces package shadowing; 13 focused worker/environment tests and Ruff passed. Version 2 replayed both locks successfully and finished in 453.554 seconds. The inherited missing-wrapt sitecustomize warning was nonfatal and remains in the original logs.

Kaggle reported COMPLETE for version 2 and ERROR for the terminated version 1; all four CPU preparation jobs also reported COMPLETE. Version 2 teardown logs record engine shutdown. No active GPU job remains from this acceptance. Free GPU quota after the run was 1.40 hours. `results/gpu_ledger.csv` records the two workers' measured wall time and zero free-tier cost; these durations exclude provider startup/cleanup and are not billed GPU-time measurements or a full account history.

Next: Rija can review this evidence and finish T2.5 under the tracker rules, then perform T2.6's separate 100-item agreement check and T2.7/Gate A. Do not infer agreement from matching missing extractions or treat this smoke test as a baseline. No scorer, prompt or threshold was changed to improve these observed results.
