"""Lazy GPU engine adapters; constructing them is a human-run action."""

from tinymath.eval.evaluator import GenResult


def _hf_results(
    sequences, prompt_width, eos_ids, tokenizer, maximum, *, output_token_sink=None,
):
    """Drop the common padded prompt width, then stop at each row's first EOS."""
    results = []
    for sequence in sequences:
        tokens = sequence[prompt_width:].tolist()
        end = next((i for i, token in enumerate(tokens) if token in eos_ids), None)
        if end is None and len(tokens) != maximum:
            raise ValueError("HF generation ended without EOS or the configured cap")
        completion = tokens if end is None else tokens[:end + 1]
        if output_token_sink is not None:
            output_token_sink(tuple(int(token) for token in completion))
        results.append(GenResult(
            tokenizer.decode(completion, skip_special_tokens=True),
            "length" if end is None else "stop", len(completion),
        ))
    return results


def make_generator(
    cfg, tokenizer, *, tokenizer_revision, output_token_sink=None, input_token_sink=None,
    allow_sampling=False,
):
    if allow_sampling and cfg.engine != "hf":
        raise ValueError("D12 sampling preparation supports the native HF engine only")
    if cfg.engine == "vllm":
        from vllm import LLM, SamplingParams

        model = LLM(
            model=cfg.model_path, revision=cfg.revision,
            tokenizer="HuggingFaceTB/SmolLM2-360M-Instruct",
            tokenizer_revision=tokenizer_revision,
            trust_remote_code=False, seed=cfg.seed, dtype="float16", generation_config="vllm",
            tensor_parallel_size=1,
        )

        def generate(texts, params):
            sampling = SamplingParams(
                temperature=0.0, max_tokens=params["max_new_tokens"],
                seed=params["seed"], n=1, stop=None, stop_token_ids=None, ignore_eos=False,
            )
            requests = model.generate(
                texts, sampling, use_tqdm=False,
                tokenization_kwargs={"add_special_tokens": False},
            )
            results = []
            for request in requests:
                if len(request.outputs) != 1:
                    raise ValueError("vLLM returned multiple candidates")
                result = request.outputs[0]
                if input_token_sink is not None:
                    input_token_sink(tuple(int(token) for token in request.prompt_token_ids), 0)
                if output_token_sink is not None:
                    output_token_sink(tuple(int(token) for token in result.token_ids))
                results.append(GenResult(result.text, result.finish_reason, len(result.token_ids)))
            return results

        return generate

    import torch
    from transformers import AutoModelForCausalLM, GenerationConfig

    if not torch.cuda.is_available():
        raise RuntimeError("real HF acceptance requires a human-provided CUDA GPU")
    tokenizer.padding_side = "left"
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        cfg.model_path, revision=cfg.revision, trust_remote_code=False,
        dtype=torch.float16, device_map={"": 0}, attn_implementation="eager",
    )
    model.eval()
    eos = model.generation_config.eos_token_id
    eos = eos if eos is not None else tokenizer.eos_token_id
    eos_ids = [eos] if isinstance(eos, int) else list(eos or [])
    if not eos_ids:
        raise ValueError("model requires explicit EOS tokens")

    def generate(texts, params):
        temperature = params.get("temperature", 0.0) if allow_sampling else 0.0
        if temperature:
            if (temperature not in (.5, .7) or params.get("top_p") != .95
                    or params.get("max_new_tokens") != 512 or params.get("stop") != "eos"
                    or len(params.get("seeds", [])) != len(texts)
                    or any(type(seed) is not int or seed < 0 for seed in params["seeds"])):
                raise ValueError("D12 sampling requires exact settings and per-question seeds")
            results = []
            for text, seed in zip(texts, params["seeds"]):
                # Isolate sampling from ambient RNG and batch/early-stop composition.
                with torch.random.fork_rng(devices=[0]):
                    torch.manual_seed(seed)
                    results.extend(generate_one([text], params, temperature))
            return results
        return generate_one(texts, params, 0.0)

    def generate_one(texts, params, temperature):
        inputs = tokenizer(
            texts, padding=True, truncation=False, add_special_tokens=False, return_tensors="pt",
        ).to(model.device)
        if input_token_sink is not None:
            for ids, mask in zip(inputs["input_ids"], inputs["attention_mask"]):
                ids, mask = ids.tolist(), mask.tolist()
                unpadded = tuple(int(token) for token, keep in zip(ids, mask) if int(keep))
                input_token_sink(unpadded, sum(int(keep) == 0 for keep in mask))
        sampling = {"temperature": temperature, "top_p": .95} if temperature else {}
        generation = GenerationConfig(
            do_sample=bool(temperature), num_beams=1, num_return_sequences=1,
            max_new_tokens=params["max_new_tokens"], eos_token_id=eos_ids,
            pad_token_id=tokenizer.pad_token_id, **sampling,
        )
        with torch.inference_mode():
            sequences = model.generate(**inputs, generation_config=generation)
        return _hf_results(
            sequences, inputs["input_ids"].shape[1], eos_ids, tokenizer, params["max_new_tokens"],
            output_token_sink=output_token_sink,
        )

    return generate


def make_agent_generator(cfg, tokenizer, render_fn, *, tokenizer_revision):
    """Native D12 candidate adapter; call only inside the guarded driver factory.

    The caller supplies the accepted renderer and checkpoint/runtime checks.
    This factory does not grant production readiness or stage authorization.
    """
    from tinymath.agent.loop import Candidate

    native = make_generator(cfg, tokenizer, tokenizer_revision=tokenizer_revision,
                            allow_sampling=True)

    def generate(questions, params):
        outputs = native([render_fn(question) for question in questions], params)
        return [Candidate(row.text, row.finish_reason, row.n_tokens) for row in outputs]

    return generate
