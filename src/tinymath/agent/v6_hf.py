"""Native HF sampling for the validation extension and user-entered demo prompts."""

import importlib.metadata
import platform
import subprocess
from pathlib import Path
from unittest.mock import patch

from tinymath.agent.loop import Candidate
from tinymath.eval import canonical_hf, final_eval
from tinymath.eval.generation import _hf_results
from tinymath.eval.prompts import build_messages, render


def build_sampling_backend(root: Path):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, GenerationConfig

    final_eval._require_canonical_runtime()
    if importlib.metadata.version("math-verify") != "0.9.0":
        raise ValueError("legacy-v1 scoring dependency differs")
    plan, _, model_path, _, _ = final_eval._verified_config(root, "V2", 0)
    _, _, tokenizer_path, _, _ = final_eval._verified_config(root, "V0_zero_A", 0)
    if plan["tokenizer_revision"] != canonical_hf.REVISION:
        raise ValueError("tokenizer revision differs from D20")
    tokenizer = AutoTokenizer.from_pretrained(
        tokenizer_path,
        local_files_only=True,
        trust_remote_code=False,
    )
    tokenizer.padding_side = "left"
    tokenizer.pad_token_id = 2
    if tokenizer.eos_token_id != 2:
        raise ValueError("tokenizer EOS differs from D20")
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.benchmark = False
    torch.use_deterministic_algorithms(False)
    with patch.object(torch, "compile", wraps=torch.compile) as setup_compile:
        model = AutoModelForCausalLM.from_pretrained(
            model_path,
            local_files_only=True,
            trust_remote_code=False,
            use_safetensors=True,
            dtype=torch.float16,
            attn_implementation="eager",
            device_map={"": 0},
        ).eval()
    if str(model.dtype) != "torch.float16" or model.config._attn_implementation != "eager":
        raise ValueError("effective dtype or attention differs from D20")

    if setup_compile.call_count:
        raise ValueError(f"torch.compile called {setup_compile.call_count} time(s) during setup")

    def generate(questions, params):
        index = params["candidate_index"]
        sampled = index > 0
        if (
            not 0 <= index < 5
            or params["seed"] != 0
            or params["max_new_tokens"] != 512
            or params["stop"] != "eos"
            or (params["temperature"], params["top_p"]) != ((0.5, 0.95) if sampled else (0.0, 1.0))
            or len(params["seeds"]) != len(questions)
        ):
            raise ValueError("unexpected V6 sampling settings")
        result = []
        stride = 1 if sampled else 4
        for offset in range(0, len(questions), stride):
            texts = [
                render(tokenizer, build_messages("zero_shot", q, system="default"), "default")
                for q in questions[offset : offset + stride]
            ]
            inputs = tokenizer(
                texts,
                padding=True,
                truncation=False,
                add_special_tokens=False,
                return_tensors="pt",
            ).to(model.device)
            config = GenerationConfig(
                do_sample=sampled,
                num_beams=1,
                num_return_sequences=1,
                max_new_tokens=512,
                min_new_tokens=0,
                eos_token_id=2,
                pad_token_id=2,
                bos_token_id=1,
                use_cache=True,
                cache_implementation="dynamic",
                repetition_penalty=1.0,
                no_repeat_ngram_size=0,
                forced_bos_token_id=None,
                forced_eos_token_id=None,
                suppress_tokens=None,
                begin_suppress_tokens=None,
                stop_strings=None,
                return_dict_in_generate=False,
                output_scores=False,
                disable_compile=True,
                **({"temperature": 0.5, "top_p": 0.95} if sampled else {}),
            )
            observed = []
            with torch.random.fork_rng(devices=[0]), torch.inference_mode():
                torch.manual_seed(params["seeds"][offset] if sampled else 0)
                with (
                    canonical_hf.observe_decode(model, observed.append),
                    patch.object(torch, "compile", wraps=torch.compile) as decode_compile,
                ):
                    outputs = model.generate(**inputs, generation_config=config)
            generate.compile_calls["decode"] += decode_compile.call_count
            if decode_compile.call_count:
                raise ValueError(f"torch.compile called {decode_compile.call_count} time(s)")
            if len(observed) != 1:
                raise ValueError("expected one effective decoding capture")
            effective = observed[0]["generation_config"]
            expected = {
                "do_sample": sampled,
                "num_beams": 1,
                "num_return_sequences": 1,
                "max_new_tokens": 512,
                "cache_implementation": "dynamic",
                "disable_compile": True,
                "eos_token_id": 2,
                "pad_token_id": 2,
            }
            if sampled:
                expected.update(temperature=0.5, top_p=0.95)
            if any(effective.get(key) != value for key, value in expected.items()):
                raise ValueError("effective V6 decoding differs")
            canonical_hf.validate_cache_capture(observed[0])
            generate.effective_calls.append(
                {
                    "candidate_index": index,
                    "batch_size": len(texts),
                    "seeds": params["seeds"][offset : offset + stride] if sampled else [0],
                    **observed[0],
                }
            )
            generate.input_tokens += int(inputs["attention_mask"].sum().item())
            generate.padded_input_tokens += inputs["input_ids"].numel()
            for row in _hf_results(outputs, inputs["input_ids"].shape[1], [2], tokenizer, 512):
                result.append(Candidate(row.text, row.finish_reason, row.n_tokens))
        return result

    generate.runtime = {
        "python": platform.python_version(),
        "cuda": torch.version.cuda,
        "gpu_name": torch.cuda.get_device_name(0),
        "gpu_capability": list(torch.cuda.get_device_capability(0)),
        "driver": subprocess.check_output(
            ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader", "--id=0"],
            text=True,
        ).strip(),
        "packages": {
            name: importlib.metadata.version(name)
            for name in ("torch", "transformers", "tokenizers", "numpy", "math-verify")
        },
        "visible_gpus": torch.cuda.device_count(),
        "dtype": str(model.dtype),
        "attention": model.config._attn_implementation,
        "padding_side": tokenizer.padding_side,
        "pad_token_id": tokenizer.pad_token_id,
        "eos_token_id": tokenizer.eos_token_id,
        "tf32": torch.backends.cuda.matmul.allow_tf32,
        "cudnn_benchmark": torch.backends.cudnn.benchmark,
        "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
    }
    generate.compile_calls = {"setup": setup_compile.call_count, "decode": 0}
    generate.effective_calls = []
    generate.input_tokens = 0
    generate.padded_input_tokens = 0
    return generate
