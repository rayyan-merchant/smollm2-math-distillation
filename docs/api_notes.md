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

## Environment discovery prepared, not yet verified on Kaggle (T0.2)

The [vLLM installation guide](https://docs.vllm.ai/en/stable/getting_started/installation/gpu/index.html)
was checked on 2026-11-07. It lists Linux, Python 3.11-3.14 and NVIDIA capability
7.5+ (including T4). It recommends a fresh environment and vLLM's own torch
dependencies; its documented uv command supports automatic torch backend choice.
These are upstream requirements, not evidence about the current Kaggle image.

The [LLM reference](https://docs.vllm.ai/en/stable/api/vllm/entrypoints/llm/) and
[offline quickstart](https://docs.vllm.ai/en/stable/getting_started/quickstart/)
were consulted for the smoke command. Actual installed vLLM/TRL/Math-Verify
signatures are still pending. `envs/smoke.py` inspects them on the target host,
records Math-Verify's plain/LaTeX/boxed parsing, and checks imports and FP16 GPU
execution. No training or scoring code should assume those pending APIs.

No `envs/train.txt` or `envs/serve.txt` is supplied as a tested GPU lock yet.
Run the exact bootstrap in `docs/environments.md`; successful target-host checks
produce the locks and reports. Library and GPU compatibility may still require
repair on Kaggle. Teacher generation remains separate.
