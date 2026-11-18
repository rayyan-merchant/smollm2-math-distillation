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
python scripts/make_golden.py --write-config
python scripts/make_golden.py --check
TINYMATH_PROMPT_TOKENIZER_CHECK=1 python -m pytest tests/test_prompts.py -q
```

The generator refuses to overwrite shared artifacts while HO-07 is DRAFT or
READY. Published HO-01's hashed `docs/api_notes.md` remains unchanged; these notes
are separate to preserve that artifact's hash, following the pinning/scorer notes.

## Locked-exemplar acceptance, 2026-11-18

HO-06 is READY, locally verified and acknowledged. With BL-0003 and BL-0004
closed after merged governance PR #15, the prescribed `scripts/make_golden.py`
wrapper now delegates to the existing generator. Both invocation forms remain
available; the wrapper does not duplicate rendering or tokenizer discovery.

```sh
TINYMATH_PROMPT_TOKENIZER_CHECK=1 TINYMATH_PROMPT_EXEMPLARS_CHECK=1 \
  python -m pytest tests/test_prompts.py -q
python scripts/make_golden.py --check
```

All 38 prompt tests passed with the real pinned tokenizer and actual locked
exemplar IDs; no checks were skipped. The checker confirmed byte-identical
configuration and all 12 golden renders without rewriting locked inputs. The
locked-ID check verifies five unique train members against D5's fixed
seed/eligibility rule. Actual five-shot runs must use those IDs and converted
human solutions; synthetic golden examples do not replace the locked inputs.
The training renderer integration remains a T4.1 acceptance check.

The completion wrapper requires peer review/merge before T2.3 is marked done.
