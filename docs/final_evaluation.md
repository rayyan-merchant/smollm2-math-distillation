# Final-evaluation lock code (T5.2)

This module is a human-only final-run entry point. Coding-agent acceptance tests
use separate temporary Git repositories, dummy checkpoint bytes, synthetic gold,
an injected tokenizer/generator and synthetic freeze tags. They never create a
freeze tag or open held-out answers in the real project. T5.2 can finish from those
fixture tests plus peer review; actual final execution belongs to human T5.5/T5.6
later, after Gate D and the required handoffs.

## Guards and permanent attempts

`run_final(config_id, seed, *, generate_fn=None, tokenizer=None, root=None)` refuses:

- Missing final opt-in, or disagreement between the loader root and freeze root.
- Missing `frozen_configs.json` or `freeze` tag, changed frozen JSON bytes, a tag
  outside HEAD's history, or changes to critical evaluation source after freeze.
- An unlisted config/seed, a scorer version mismatch, changed prompt configuration,
  a changed checkpoint, unsafe/symlinked artifact paths, or changed dataset bytes.
- A real project execution whose human T5.5/T5.6 readiness check does not pass.
  This includes the real gates/handoffs (HO-05/HO-18/Gate D for T5.5). A task already
  marked done is not treated as permission to run it again. Real runs require CUDA.
- Missing explicit tokenizer/generation injection for a non-project fixture root.

The per-config mutex serializes attempts; a permanent journal records each seed.
Each frozen seed may complete once across all three benchmarks. A duplicate,
pre-existing result, failed attempt, or crash-left lock is refused with the
DECISIONS.md incident procedure. Locks are never deleted to enable a rerun. There
is no force/retry/resume flag for final evaluation. This deliberately differs from
the resumable validation evaluator.

The journal is marked started before gold is opened. Exceptions remain failed or
started permanently, including failures after one dataset has been written. A
failed seed also blocks new seeds of that config pending incident handling.
Dataset hashes are checked before/after reading; checkpoints, frozen inputs and
critical source are rechecked before declaring completion.

All gold access is through `load_split(..., final=True)` with the separate final
opt-in. The generation callback receives rendered prompts and frozen settings,
never the evaluated item’s reference solution/gold. Fixed five-shot training
demonstrations use the shared locked-ID/producer-converter path. Scoring dispatches
to GSM8K, symbolic MATH-500 and parameterized semantics respectively.

## Frozen document contract for T4.6

No real frozen document has been created. The future freeze builder should call
`validate_frozen_document` and reuse `checkpoint_digest` before committing and
asking a human to sign Gate D/tag `freeze`.

Version 1 has these required top-level fields:

| Field | Contract |
|---|---|
| `schema_version` | Integer 1 |
| `tokenizer_revision` | Full student SHA matching the shared revision pin |
| `datasets` | Exactly `gsm8k_test`, `math500`, `param_test`; each has its fixed local path, byte SHA256 and positive row count |
| `configs` | Nonempty list with unique safe `config_id` values |
| `fewshot_inputs` | Required when any config uses five shots; exactly `ids`, `training`, `converter`, each with fixed `path` and byte `sha256` |

Five-shot pins cover `data/splits/fewshot_ids.json`,
`data/splits/gsm8k_train.jsonl`, and `src/tinymath/data/gsm8k_convert.py`.
The converter is also critical Git-frozen source. These inputs are checked before
any held-out read or generation, before/after loading exemplars, and before
completion. Changes during execution leave a permanently failed attempt. The
summary records these pins. A five-shot plan without them is refused.

Each config supplies `kind` (`model_only`, `system`, `quantized`), `revision`,
`prompt_id`, `system`, `n_fewshot`, `scorer_commit`, `prompt_config_sha256`, `seeds`,
`checkpoints`, and `decoding`. `checkpoints` maps each seed's decimal string to
`{path, sha256}` under `checkpoints/`. The hash of a checkpoint file is its byte
SHA256; directory hashing concatenates each sorted POSIX relative filename and
its file SHA256 into a SHA256 digest. No symlinks or empty checkpoint directories.

`decoding` explicitly contains engine, batch size, max-new-token cap, temperature
and stopping policy. The cap is 512; stop is `eos`; model-only/Q runs are greedy.
System configs also require a frozen nonempty `verifier` mapping and sampling
temperature; quantized configs require their `quantization` format. Trusted future
V6/Q drivers receive the whole frozen config in callback parameters. The default
CLI builds only the ordinary model driver; V6/Q integration belongs to the later
reviewed human system-run wrapper, not an automatic substitute here.

Results use `results/final/model_only/<config>/seed_<seed>/` or the corresponding
`system/` directory, with separate benchmark predictions, summary and manifest.
The shared RunLog records the frozen export hashes as local dataset revisions;
the aggregate data-manifest hash is the canonical frozen datasets mapping. The
summary explicitly labels that hash convention and records the freeze commit,
scorer commit, checkpoint hash, full frozen config and execution mode. Injected
fixtures are labeled `fixture_injected`. Real runs record device-0 GPU metadata
and elapsed single-GPU wall hours.

## Commands and remaining review

CPU tests (synthetic roots only):

```sh
python -m pytest tests/test_evaluator.py -k final -q
```

The tests live in the existing Rija-owned evaluator test file. No unowned test
path or published HO-03 artifact was modified.

The later human CLI has `--config-id` and `--seed`; it reads only the immutable
project-root plan. The script sets the environment opt-in, while the library still
checks all freeze, input, task and attempt guards. Running `--help` is safe; do not
run a real final config while developing or reviewing this CPU code.

Real final runs need the future frozen config/checkpoint/data artifacts and their
human readiness/approval process; none is created or bypassed by these fixtures.

## Verification, 2026-11-20

All 70 evaluator tests passed, including 24 new final-lock fixture cases. The full
repository/pinning suite passed 533 tests with one producer real-export opt-in
skipped (193.02 seconds). Real prompt/tokenizer/exemplar and scorer validation
checks were enabled. Ruff, coordination validation, generated task-document and
diff checks passed; HO-03 still verifies. Only the CLI help path was invoked.
No real frozen document/tag, held-out answer access or final model run occurred.
Peer review/merge remains before recording T5.2 done.

## Peer-review correction, 2026-11-22

Riya reproduced replacement of five-shot exemplars after freeze. The frozen
contract now requires the ID-file, complete training-export and converter hashes
for every plan containing a five-shot config. Converter source also matches the
freeze tag. Eight new synthetic cases cover successful five-shot execution,
missing pins, changed IDs/training/converter, symlinks, changes while loading
exemplars and changes during generation. All 78 evaluator tests and Ruff pass;
HO-03 and HO-06 hashes still verify. No real final evaluation was run.
