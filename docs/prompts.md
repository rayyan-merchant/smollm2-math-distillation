# Shared student prompts (T2.3)

`tinymath.eval.prompts` constructs zero-shot, five-shot and V1 conversations with
either the student's default system message (A) or D3's exact math message (B).
Five-shot means `prompt_id="zero_shot"` plus five fixed, already-converted
exemplars; their supplied order is preserved. The builder never opens datasets,
chooses exemplar ids or implements Riya's solution converter.

`render(tokenizer, messages, system="default")` uses the tokenizer's native
chat template with `add_generation_prompt=True, tokenize=False`. The system
setting must agree with the messages, and real tokenizer templates must match
the recorded template hash. For a training conversation, use the same function
with `completion=...`; it renders a native assistant turn/end-of-turn marker and
asserts that the inference prompt is an exact prefix. T4.1 will verify that the
actual SFT renderer calls this shared function.

## Verified tokenizer discovery, 2026-11-16

The real student tokenizer was loaded at the HO-04 revision recorded in
`configs/revisions.yaml`, using Transformers 5.20.2 and tokenizers 0.23.3.
Only tokenizer assets were downloaded, with an external temporary cache; no model
weights or benchmark data were accessed.

The generator renders a synthetic user probe without a system message and again
with a unique explicit system marker. It extracts A from the corresponding
rendered region, then verifies that explicitly supplying A gives byte-identical
output to the implicit default. No default-system literal is typed into the
generator. The template SHA-256 and model revision are recorded in
`configs/prompts.yaml`.

`tests/golden_prompts.txt` holds 12 real-tokenizer renders: zero-shot, five-shot,
and V1 under A, plus zero-shot under B, for three synthetic fixture questions.
The five fixture exemplars have `fixture_*` ids and are explicitly not the
locked GSM8K exemplars. This is the early fixture work now permitted by tasks.yaml.

Run the generator/checker from the project root with the tokenizer extra installed:

```sh
python -m tinymath.eval.make_golden --write-config
python -m tinymath.eval.make_golden --check
TINYMATH_PROMPT_TOKENIZER_CHECK=1 python -m pytest tests/test_prompts.py -q
```

The generator refuses to overwrite shared artifacts while HO-07 is DRAFT or
READY. Published HO-01's hashed `docs/api_notes.md` remains unchanged; these notes
are separate to preserve that artifact's hash, following the pinning/scorer notes.

## Remaining acceptance and ownership work

HO-06 is still a draft and its external split files are absent locally. Rija must
verify and acknowledge the published handoff before selecting real exemplars.
After that, run the opt-in locked-id acceptance together with real-tokenizer checks:

```sh
TINYMATH_PROMPT_TOKENIZER_CHECK=1 TINYMATH_PROMPT_EXEMPLARS_CHECK=1 \
  python -m pytest tests/test_prompts.py -q
```

The test requires a usable HO-06 and checks the actual five ids against the train
split and D5's fixed seed/eligibility rule. Actual five-shot runs must use those
ids and converted human solutions; the synthetic golden examples do not replace
the locked inputs. T2.3 remains partial pending that acceptance and peer review.

The specified thin `scripts/make_golden.py` wrapper has no entry in OWNERS.yaml.
No file was added at that unowned path. The tested generator is implemented as a
library/CLI module under Rija's owned `src/tinymath/eval/`; adding the prescribed
wrapper still requires a human governance PR assigning its ownership.

The full repository run also exposes an existing source-access guard failure in
Riya's `src/tinymath/data/splits.py`, which references the held-out filename
outside the guard's permitted modules. That file has two existing Ruff findings
as well. This change preserves the guard and leaves producer-owned code intact;
the producer must resolve the implementation/contract conflict. Prompt-specific
tests and lint pass, but this is not a claim that the full repository is clean.
