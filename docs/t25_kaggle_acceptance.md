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

## Raw output transfer for BL-0006 (2026-11-20)

The format failures are unresolved. With Rayyan's explicit approval, the exact two original prediction files and their matching summaries/manifests are now available to the team in the existing **private** Hugging Face dataset. Kaggle notebook sharing is no longer needed for this transfer.

- Repository: `tinymath-research/tinymath-data` (dataset, private).
- Immutable revision: `5f272073d0b147dd0b214ce67f5f952e435f35a9`.
- File: `results/predictions/t25-kaggle-v2.zip` (14,184 bytes).
- Archive SHA256: `7e48c8b9a4333dc5c0cc414b9769000f3ef6566caca5964ed7bd3722b1af2e7a`.
- HF prediction SHA256: `6bd8cd8c5bf0cf32eaf9f76bba2a6b693428fcea2be365dd4d15503aad1d418b`.
- vLLM prediction SHA256: `1c1717491c9ff9bc1bcf0d961efc14a70cc68f3e4570d3d5f93e4c837692680c`.

Download using a Hugging Face account with access to the team dataset:

```powershell
hf download tinymath-research/tinymath-data results/predictions/t25-kaggle-v2.zip --type dataset --revision 5f272073d0b147dd0b214ce67f5f952e435f35a9 --local-dir .cache/t25-raw-evidence
Get-FileHash .cache/t25-raw-evidence/results/predictions/t25-kaggle-v2.zip -Algorithm SHA256
# Compare with the archive SHA256 above before extracting.
Expand-Archive -LiteralPath .cache/t25-raw-evidence/results/predictions/t25-kaggle-v2.zip -DestinationPath .cache/t25-raw-evidence/extracted
```

The archive contains `hf/` and `vllm/`, each with `predictions.jsonl`, `summary.json` and the original `MANIFEST.json`, plus `TRANSFER.json` listing all six file hashes/sizes. Validate both prediction hashes against the values above, their summaries and original manifests. Each original manifest also names `checkpoint.json`; that file is deliberately excluded from this six-file request. Nothing was regenerated or rescored. There are no raw splits, test outputs, weights or credentials in this archive.

Rayyan downloaded the uploaded archive at the immutable revision, checked its byte hash, and reverified every original file. Upload privacy remained enabled; only this archive was added to shared storage. The upload receipt is `envs/reports/t25/raw-output-transfer.json`. Rija must verify access and inspect the generated text before selecting a repair. BL-0006 stays open pending consumer verification; T2.5, Gate A and downstream acceptance are unchanged.
