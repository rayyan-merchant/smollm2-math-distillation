# API discovery and environment evidence

## Verified locally on 2026-11-07 (T0.3)

- Host: Windows 10, Python 3.10.11; this is a development environment, not a Kaggle lock.
- Installed for tokenizer discovery: transformers 5.20.2, huggingface-hub 2.4.0,
  tokenizers 0.23.3, NumPy 2.2.6. No torch/GPU training or serving stack was installed.
- `HfApi().model_info("HuggingFaceTB/SmolLM2-360M-Instruct").sha` returned
  `a10cc1512eabd3dde888204e902eca88bddb4951`.
- `inspect.signature(AutoTokenizer.from_pretrained)` returned
  `(pretrained_model_name_or_path, *inputs, **kwargs) -> transformers.tokenization_utils_tokenizers.TokenizersBackend | None`.
- Loading the real student tokenizer with that explicit `revision` and
  `trust_remote_code=False` succeeded. `encode(text, add_special_tokens=False)`
  returned zero tokens for an empty string and one for `Hello`. The utility's
  counts matched direct tokenizer calls, including a boxed-answer text probe.
  Only tokenizer files were used; no model weights or benchmark data were read.

## Environment discovery plan (T0.2; execution evidence below)

The [vLLM installation guide](https://docs.vllm.ai/en/stable/getting_started/installation/gpu/index.html)
was checked on 2026-11-07. It lists Linux, Python 3.11-3.14 and NVIDIA capability
7.5+ (including T4). It recommends a fresh environment and vLLM's own torch
dependencies; its documented uv command supports automatic torch backend choice.
These are upstream requirements, not evidence about the current Kaggle image.

The [LLM reference](https://docs.vllm.ai/en/stable/api/vllm/entrypoints/llm/) and
[offline quickstart](https://docs.vllm.ai/en/stable/getting_started/quickstart/)
were consulted for the smoke command. Actual installed vLLM/TRL/Math-Verify
signatures were inspected by `envs/smoke.py` on the target host, which
records Math-Verify's plain/LaTeX/boxed parsing, and checks imports and FP16 GPU
execution. Downstream code must use the signatures recorded for its pinned environment.

## Verified on Kaggle T4, 2026-11-07

Private notebook `rayyannmerchant/tinymath-t02-environments`, version 3, completed
successfully. Its source was commit `f74feb4961b44268dbe0fef9446601d30df3b7b5`,
embedded archive SHA256 `1b99471eca7b9ab1e00290cd6fe56de92f3b5942b95138a31786105155c8f320`.
The first two attempts failed before environment installation: GitHub clone
required authentication, then system `venv` failed in `ensurepip`. The working
runner uses a verified private source bundle and `uv venv --seed`.

Both environments passed all required imports, CUDA FP16 arithmetic and
`pip check` on Tesla T4 (capability 7.5), Linux and Python 3.13.16. The serving
environment also loaded the pinned SmolLM2 checkpoint and generated tokens for
the fixed `Hello` smoke prompt using vLLM, FP16 and eager execution. No benchmark
data, training or final evaluation was used.

| Package | Training | Serving |
|---|---|---|
| torch | 2.15.0+cu132 | 2.14.0+cu132 |
| transformers | 5.22.2 | 5.20.2 |
| trl | 1.17.1 | not installed |
| vllm | not installed | 0.33.0 |
| math-verify | 0.9.0 | 0.9.0 |
| bitsandbytes | 0.50.2 | not installed |

`envs/train.txt` locks 147 packages; `envs/serve.txt` locks 218. Exact full
versions, inspected API signatures, GPU identity and input/lock hashes are in
`envs/reports/train.json` and `envs/reports/serve.json`, with matching lock
metadata. Math-Verify parsed plain `5`, `$5$` and `\boxed{5}` as `[5, '5']` in
both environments; this is API discovery, not scorer acceptance testing.

The GPU driver was 580.178.04 (`nvidia-smi` reported driver CUDA capability 13.0);
both installed torch builds reported CUDA 13.2 and successfully executed the
smoke checks. `envs/reports/kaggle-t02-v3-run.json` records 592.635 seconds from
entrypoint start to completion; this is setup elapsed time, not a performance
benchmark. Kaggle subsequently reported COMPLETE and 29.83 GPU quota hours
remaining. Engine shutdown and environment cleanup completed.

Known caveat: Kaggle's inherited `sitecustomize` emitted a nonfatal missing
`wrapt` warning. Required imports, GPU operations, generation and `pip check`
still passed. Other images/drivers and a fresh lock-replay run are not verified
by this evidence. Teacher generation remains separate. See
`docs/environments.md` for the validated setup/replay procedure.

## T3.4 decontamination API discovery (2026-11-26)

D8 names sentence-transformers/all-MiniLM-L6-v2. Hugging Face model metadata
resolved revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`; the config pins it.
Local installed datasketch 2.0.0 and SciPy 1.15.3 were inspected and exercised:
MinHash supports num_perm/seed; MinHashLSH supports threshold/num_perm and query.
The implementation uses 128 permutations, seed 42 and exact set Jaccard for
policy decisions. Shared-shingle candidate retrieval prevents LSH false negatives.
See https://ekzhu.com/datasketch/documentation.html and
https://ekzhu.com/datasketch/lsh.html.

The SentenceTransformer constructor revision/device and encode convert_to_numpy/
normalize_embeddings arguments were checked against official documentation:
https://www.sbert.net/docs/package_reference/sentence_transformer/model.html.
The real constructor/runtime remains UNVERIFIED until the separately authorized
Kaggle run. Prepared worker requests sentence-transformers 6.2.0, matching the
existing serve lock; its actual package versions and CPU embeddings must be
recorded and checked before acceptance. Local tests inject synthetic vectors;
they establish policy behavior, not real embedding quality or leakage counts.

Rayyan authorized HO-03 acknowledgement after reviewed loader guards/hashes
passed, then HO-09 acknowledgement and exact pinned MATH-500 restoration.
The restored MATH-500 export matches original size and SHA256; both rebuilt
human exports match the committed conversion manifest. HO-09 has exactly 254
question-only records (50 dev, 204 test), unique IDs, and its published SHA256.
No held-out answers were printed or evaluated. Rayyan subsequently selected
PREPARE ONLY: no Kaggle upload or job launch is authorized in this turn.

### T3.4 real runtime follow-up (audited 27 November 2026)

Kaggle version 4 completed after Rayyan verified k230063riyabhart. Actual
SentenceTransformer construction and CPU encoding at model revision
1110a243fdf4706b3f48f1d95db1a4f5529b4d41
are now verified by the committed worker, real-CPU summary and saved receipts.
Installed: datasketch 2.0.0, numpy 2.1.3, sentence-transformers 6.2.0, torch
2.11.0+cu130 and transformers 5.20.2. Python 3.13.16, Linux, driver 580.178.04;
preflight reports two Tesla T4s. GPU allocation was used as authorized, while
D8 embeddings stayed on CPU. Real run: 6,973 inputs, 6,850 provisional kept,
123 review-excluded, no automatic removals, 144 unreviewed pairs. Runtime tests:
28 passed. Local policy/access/worker regressions: 106 passed; scoped Ruff passed.

Aggregate verification records exact provenance and output hashes. Zero exact
question overlaps and zero train/validation ID overlap were independently
verified. Forty non-exact validation pairs need acceptance review under BL-0012;
this completed execution is not a completed T3.4 task. No model-quality or
final-evaluation claim is made. Raw review text and projected pool exports stay
Git-ignored. See results/runs/t34-kaggle-v4-verification.json.
