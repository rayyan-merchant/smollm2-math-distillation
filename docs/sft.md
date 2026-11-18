# SFT implementation and acceptance (T4.1)

The training entry point is `scripts/train_sft.py`, with the conservative D6
settings in `configs/train/base.yaml`. The implementation uses a custom
completion-only collator with the Transformers Trainer. Full fine-tuning is the
default. The configuration keeps the effective batch at 32, the maximum length
at 1024, and the three learning rates and two epochs declared in D6.

## Verified preparation

```bash
python scripts/train_sft.py --help
python scripts/train_sft.py --check-config
TINYMATH_SFT_TOKENIZER_CHECK=1 python -m pytest tests/test_sft.py -q
```

The SFT tests passed locally with synthetic examples, including integration with
the actual pinned student tokenizer under both system settings. Every prompt
token receives label -100. Completion tokens and the native end-of-turn token
are supervised. Right-padding is masked by position, including when pad equals
EOS. An example exceeding 1024 tokens is refused. The shared renderer supplies
both the evaluation prefix and the completion-bearing conversation. A token
prefix check rejects boundary drift. Whitespace emitted by the chat template
after EOS is removed, leaving EOS as the last supervised token.

The full Trainer/GPU path and model-loss acceptance remain unverified. T4.1
stays partial until HO-07 is usable, D19 is decided, and the real acceptance
runs pass. The CLI checks those conditions before pool access or weight loading.
Normal training also requires the correct verified and acknowledged pool handoff
(HO-12, HO-13 or HO-14). Pool records must already contain the producer's converted
`problem` and `solution`, unique `id` values, and `problem_id`. The selected file
must match its pool manifest. Before full training, fill the base configuration's
`pool_binding` from the reviewed pool card, with `config_id`, `role` (human, raw
or verified), `data_path`, `data_sha256` and `card_sha256`. The hashes bind the
configuration to the exact file and card already approved through the handoff.
Changing the filename alone cannot switch the data variant. Verified variants
also require `verified: true` in every row. The base template leaves the binding
empty until the actual pool is delivered.

## Kaggle acceptance after prerequisites pass

Use the reviewed training environment, the committed checkout and its dependency
locks. Set `HF_HOME` and `PYTHONPYCACHEPREFIX` outside the source tree as described
in `docs/environments.md`. Select one T4 with `CUDA_VISIBLE_DEVICES=0`.

```bash
python scripts/coord/check_ready.py T4.1 --finish
python scripts/train_sft.py --mode dry-run --out checkpoints/t41-dry-run
python scripts/train_sft.py --mode overfit --out checkpoints/t41-overfit
```

The dry run uses ten fixed synthetic arithmetic examples for 20 optimizer steps.
The overfit recipe uses the same ten examples for a bounded 200-step run. Inspect
the loss history and confirm the required near-zero-loss behavior before marking
the task done. If the bounded recipe does not meet acceptance, investigate and
record the outcome. This document records no measured model-loss result.

Both modes use the real shared renderer and pinned student, and both require
HO-07 and D19. The selected system must match the adopted A/B choice in D3.
They save only their final checkpoint, retaining one checkpoint, and use separate
run IDs from full training. T4.3 will evaluate
each epoch checkpoint on validation and choose the learning rate and epoch.

For an approved pool, the normal entry point is:

```bash
python scripts/train_sft.py --config configs/train/base.yaml --seed 0
```

The runtime selects bf16 when supported, otherwise fp32 model weights with fp16
mixed precision. An OOM needs review before choosing the documented LoRA fallback.
Each epoch checkpoint includes native Trainer resume state, tokenizer, run inputs,
source manifest and a file manifest. The run inputs bind config, source commit,
actual execution-source hashes, model/dataset revisions, prompt configuration,
dependency versions and data hash.
`result.json` contains the metrics and loss history. RunLog writes the JSON run
record and CSV index under `results/` and records observed supervised tokens,
elapsed time and GPU-hours. The token count includes the supervised EOS.

Resume an interrupted run with its explicit checkpoint:

```bash
python scripts/train_sft.py --config configs/train/base.yaml --seed 0 \
  --out checkpoints/V2_lr2e-05_s0 \
  --resume checkpoints/V2_lr2e-05_s0/checkpoint-218
```

Replace the checkpoint path with one actually produced by the run. Input or
checkpoint hash changes are refused. Concurrent writers are refused by an
exclusive lock beside the output directory. Inspect a lock left by a killed
process before removing it. Repeating a completed run repairs the RunLog index
from its saved result and returns the existing result.

## API evidence

Local discovery used Transformers 5.20.2 and the pinned student revision
`a10cc1512eabd3dde888204e902eca88bddb4951`. Its EOS and pad token IDs are both 2.
The installed `TrainingArguments` signature and source expose `warmup_steps` as
an integer or fraction, so 0.03 supplies the requested warmup ratio. The local
Trainer constructor source exposes `data_collator`, `train_dataset`,
`processing_class` and `callbacks`. The interface was also checked against the
[official Trainer reference](https://huggingface.co/docs/transformers/en/main_classes/trainer).

The recorded Kaggle training lock uses Transformers 5.22.2 and Torch
2.15.0+cu132. Its actual Trainer integration must be verified in the acceptance
runs. The local Windows environment has no PyTorch. Tokenizer tests used Jinja2
3.1.6 and MarkupSafe 3.0.4 installed in the workspace environment.
