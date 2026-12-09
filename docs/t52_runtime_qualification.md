# Synthetic final-runtime qualification

CPU preflight checks the frozen adapter source bytes and the comparison logic.
It requires no model or dataset data.

```sh
PYTHONPATH=src python scripts/qualify_final_runtime.py
```

For the first human-authorized GPU qualification, use one private Kaggle T4 x2
session with only cuda:0 visible, a pinned native D20 stack, the exact frozen
V0 base snapshot, and the four prompts embedded in the harness. Compare one
four-item batch per adapter. Preserve the JSON report even if the comparison
exits nonzero. A difference is evidence for review. Successful results cover
only that checkpoint and those synthetic prompts.

```sh
CUDA_VISIBLE_DEVICES=0 PYTHONPATH=src python scripts/qualify_final_runtime.py \
  --gpu --snapshot checkpoints/base-submission --config-id V0_zero_A
```

The initial GPU estimate is 2–5 minutes including startup and snapshot retrieval.
Set a 600-second provider timeout, zero automatic retries, and no paid fallback.
That caps physical GPU use at 0.333 GPU-hours with two allocated T4s. Expected
incremental charge is USD 0 under the confirmed free Kaggle quota. No data
sources should be mounted. The snapshot uses only the pinned public model.

If the result shows divergent decoding, adopt the qualified canonical adapter
for final generation through controlled freeze change. Preserve the current
prompt, scorer, checkpoints, and one-shot protections. Verify the amended source
on synthetic inputs before issuing a new authorized freeze.
