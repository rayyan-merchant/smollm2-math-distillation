# T4.1 SFT preparation and remaining acceptance

Status: CPU fixture implementation, not qualified training. HO-07 and D19 are
still required before model-based dry-run, overfit or real rendering acceptance.
No training job, benchmark read, weight download or new GPU allocation was made.

## Implemented

- `train/sft.py` prepares examples and collates labels without importing Torch.
  It accepts injected fixture functions; the deferred backend supplies the shared
  `eval/prompts.py` builder/renderer only after coordination readiness passes.
- Training and evaluation prompt prefixes must match both as text and token IDs.
  Ambiguous token boundaries, missing/embedded native end-of-turn tokens, stale
  completion-token counts and sequences above 1024 tokens fail before training.
  No prompt or completion is silently truncated. Only whitespace after native
  end-of-turn is omitted. Padding labels are masked by sequence length, preserving
  the supervised EOS even when EOS and PAD have the same token ID.
- All five configurations share `configs/train/sft.yaml`: full fine-tuning,
  LR grid 1e-5/2e-5/5e-5, two epochs, AdamW, cosine, warmup ratio .03, weight decay
  .01, clip 1.0, nominal effective batch 32, no packing. The final incomplete
  accumulation window can contain fewer sequences; the dataloader drops none.
  Micro-batch size must divide 32. Seeds are 0/1/2. No automatic grid extension or
  LoRA fallback is provided: a memory failure requires review.
- Deferred execution verifies the local pinned student snapshot, measured native
  package versions, one visible compute device and both physical T4s. T4 uses FP32
  weights with FP16 autocast. Native BF16 capability is checked without emulation;
  requested and observed parameter dtype/attention are recorded separately.
- Pretokenized labels go to the captured native TRL API with dataset preparation
  skipped and `max_length=None`; this does not waive the earlier 1024-token guard.
  Custom collation performs padding without relying on TRL boundary detection.
- Production saves every epoch, checks safetensors presence, saves the tokenizer
  and writes configuration/data-manifest provenance. Final checkpoint is not
  designated the best epoch. Validation-based selection belongs to orchestration.
  RunLog records completion-text tokens times epochs, with supervised EOS-inclusive
  counts separately recorded. Wall time includes preparation/model loading/final
  save; aggregate physical GPU-hours count both allocated cards, not just cuda:0.
  Quota-hour accounting remains a separate provider measurement.

## Native API discovery

The genuine TRL signatures are in the existing Kaggle training-smoke receipt.
They lack `warmup_ratio` and `save_safetensors`. Official Transformers 5.20.2
[training arguments source](https://github.com/huggingface/transformers/blob/v5.20.2/src/transformers/training_args.py)
documents fractional `warmup_steps` as a ratio. Its `get_warmup_steps` computes
ceil(total_steps * fraction) for values below one. Thus `warmup_steps=.03`
preserves D6; it is not a three-step warmup or a policy amendment. Source hashes
and isolated formula checks are recorded in the CPU evidence. These source checks
do not establish installed-package execution of this new training backend.

## CLI boundaries

Read-only check, available now (expected to refuse while prerequisites are absent):

```sh
PYTHONPATH=src python scripts/train_sft.py --mode dry-run --check-only
```

After HO-07/D19 and separate bounded GPU authorization, `--mode dry-run` prepares
ten synthetic examples and requests exactly twenty optimizer steps. `--mode
overfit` uses the same ten fixtures; its step bound and `--near-zero-loss` criterion
must be reviewed explicitly before launch. Neither mode selects validation items
or writes a production RunLog. No default near-zero criterion is invented.

Both require an explicitly supplied, hash-verified local `--snapshot`, fresh
`--output` under checkpoints/, safe `--run-id`, and `--max-wall-seconds` at most
3600. Set CUDA_VISIBLE_DEVICES=0. The worker checks elapsed time at step boundaries;
the approved Kaggle job must also impose its provider hard timeout. This CLI does
not allocate a GPU or authorize spending.

`--mode train` additionally requires readiness of the matching T4.5 configuration,
including its accepted frozen-pool handoff and gates. Supply the exact `--pool`,
`--manifest`, `--manifest-sha256`, LR, micro-batch and seed from the approved run
request. Inputs must lie within the registered human/omi2/qwen3 pool directory;
verify manifest hashes, sizes, row counts and unique IDs before training. Verified
variants require verified=True. Actual raw/verified filename binding must come
from the completed pool card and reviewed launch request, not guessed filenames.

## Still required before T4.1 completion

1. Rija publishes HO-07 after canonical acceptance; Rayyan verifies/acknowledges it.
2. The team decides D19 through its actual baseline evidence.
3. Review/adapt this prepared integration to the final shared renderer contract.
4. Separately approve bounded GPU acceptance, runtime/source/snapshot bindings and
   the explicit near-zero criterion, then execute the twenty-step dry run and
   ten-example overfit. Confirm the actual masks, rendering parity, precision,
   loss, checkpoint serialization and measured resource usage.
5. Record real evidence and pass finish-readiness before task.py done.

Current CPU fixtures and historical two-step environment smoke are not substitutes
for those checks. Peer review is pending. No task completion or handoff is claimed.

BL-0019 records the upstream HO-07/D19 wait. Close that blocker once those exact
upstream conditions are genuinely satisfied, before attempting acceptance. The
GPU tests remain separate task acceptance requirements; they are not prerequisites
for removing an upstream-only blocker, which would otherwise create a circular wait.
