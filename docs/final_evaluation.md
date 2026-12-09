# Final GSM8K evaluation

The current submission uses schema 2 under D22. The `freeze` tag pins
`frozen_configs.json`, including the five configurations, their checkpoint hashes,
and the locked 1,319-row GSM8K test export. V2 uses epoch 3 and V3b uses epoch 1
from the five-epoch validation study. The other three configurations share the
pinned base checkpoint. All five use seed 0.

| Configuration | Prompt | Demonstrations |
|---|---|---:|
| `V0_zero_A` | Zero-shot | 0 |
| `V0_five_A` | Five-shot | 5 |
| `V1_A` | V1 | 0 |
| `V2` | Zero-shot | 0 |
| `V3b` | Zero-shot | 0 |

Schema 2 requires the default system prompt, HF decoding with batch size 4, a
512-new-token cap, temperature 0, and EOS stopping. Each seed has a checkpoint
path and digest. Directory digests hash each sorted POSIX filename followed by
its file's SHA-256. The five-shot plan binds `data/splits/fewshot_ids.json` and
`data/splits/gsm8k_train.jsonl`. The converter is pinned as critical source in
the tagged tree.

## Readiness and execution

T5.2 accepts the final-evaluation code using synthetic fixtures and peer review.
The real run belongs to the human T5.5 task. Run its coordination readiness check
before execution. It requires T5.2 complete, HO-06 and HO-18 verified, and Gate D
passed. HO-16-V2 and HO-16-V3b provide the pinned private trained checkpoints.

The human entry point is `scripts/final_eval.py` with `--config-id` and
`--seed`. It needs CUDA and explicitly opts into final data access. The library
checks task readiness, freeze ancestry, exact tagged manifest and source bytes,
the checkpoint digest, the prompt configuration, and the test export hash. The
few-shot inputs are checked before and after loading demonstrations. Generation
receives prompts and frozen settings. Scoring reads gold through the locked
loader.

Each frozen configuration and seed gets one permanent attempt. The evaluator
records the attempt before reading gold. Existing results, concurrent locks,
failed attempts and crash-left locks block another run. Handle incidents through
the procedure in `DECISIONS.md`.

Outputs live under `results/final/model_only/<config>/seed_0/`. The predictions,
summary and manifest preserve the test scores and their provenance. The RunLog
records the frozen data hashes and GPU usage.

## Synthetic acceptance

Run these tests in a byte-preserving Git environment. The symlink fixtures need
symlink support.

```sh
PYTHONPATH=src python -m pytest tests/test_evaluator.py tests/test_no_test_access.py -k 'final or no_test_access' -q
```

The fixtures use isolated Git roots, dummy checkpoints, synthetic gold, and
injected generation. The schema 1 multi-benchmark fixtures cover legacy lock
behavior. The live schema 2 contract is GSM8K-only; MATH-500, parameterized
tests, V6 and Q are outside the current submission scope.

## Verification, 2026-11-20

All 70 evaluator tests passed, including 24 new final-lock fixture cases. The full
repository/pinning suite passed 533 tests with one producer real-export opt-in
skipped (193.02 seconds). Real prompt/tokenizer/exemplar and scorer validation
checks were enabled. Ruff, coordination validation, generated task-document and
diff checks passed; HO-03 still verifies. Only the CLI help path was invoked.
No real frozen document/tag, held-out answer access or final model run occurred.
At that point, peer review and merge were pending. PR #24 later merged as `d711339`.

## Peer-review correction, 2026-11-22

Riya reproduced replacement of five-shot exemplars after freeze. The frozen
contract now requires the ID-file, complete training-export and converter hashes
for every plan containing a five-shot config. Converter source also matches the
freeze tag. Eight new synthetic cases cover successful five-shot execution,
missing pins, changed IDs/training/converter, symlinks, changes while loading
exemplars and changes during generation. All 78 evaluator tests and Ruff pass;
HO-03 and HO-06 hashes still verify. No real final evaluation was run.
