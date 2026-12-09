"""Compare frozen final and canonical adapters on synthetic prompts only."""

import argparse
import importlib.metadata
import json
import os
import platform
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tinymath.eval import canonical_hf as canonical
from tinymath.eval import final_eval, generation
from tinymath.train.sft import verify_local_snapshot
from tinymath.utils.seeds import set_all_seeds

ROOT = Path(__file__).resolve().parents[1]
PROMPTS = (
    "What is 2 + 3?",
    "A cart has seven blue balls and two red balls. Count the balls.",
    "Compute twelve minus three and state the number.",
    "A shop sells three bags with four toy blocks each. How many blocks are there?",
)
RUNTIME_FIELDS = (
    "gpu_name",
    "gpu_capability",
    "cuda",
    "python",
    "driver_version",
    "dtype",
    "attention",
    "padding_side",
    "pad_token_id",
    "tokenizer_eos_token_id",
    "model_class",
    "tf32_matmul",
    "cudnn_benchmark",
    "deterministic_algorithms",
)


def differences(actual, expected, path=""):
    if isinstance(actual, dict) and isinstance(expected, dict):
        result = []
        for key in sorted(actual.keys() | expected.keys()):
            name = f"{path}.{key}" if path else key
            if key not in actual or key not in expected:
                result.append(
                    {
                        "field": name,
                        "final": actual.get(key, "<missing>"),
                        "canonical": expected.get(key, "<missing>"),
                    }
                )
            else:
                result.extend(differences(actual[key], expected[key], name))
        return result
    if actual == expected:
        return []
    return [{"field": path, "final": actual, "canonical": expected}]


def normalized_capture(capture):
    capture = dict(capture)
    config = dict(capture["generation_config"])
    eos = config.get("eos_token_id")
    if isinstance(eos, int):
        config["eos_token_id"] = [eos]
    capture["generation_config"] = config
    return capture


def source_check():
    for name in (*final_eval.CRITICAL_SOURCES, "src/tinymath/eval/canonical_hf.py"):
        if (ROOT / name).read_bytes() != final_eval._blob(ROOT, "freeze", name):
            raise ValueError(f"Source differs from freeze: {name}")


def gpu_compare(snapshot, variant):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    settings = canonical.SETTINGS
    installed = {"python": platform.python_version(), "cuda": torch.version.cuda}
    for name in ("torch", "transformers", "tokenizers", "numpy"):
        installed[name] = importlib.metadata.version(name)
    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
        raise ValueError("Qualification requires exactly one visible CUDA device")
    installed["gpu_name"] = torch.cuda.get_device_name(0)
    mismatches = differences(installed, {key: settings[key] for key in installed}, "environment")
    if mismatches:
        return {"status": "environment_mismatch", "differences": mismatches}

    pin = json.loads((ROOT / "results/runs/t26-pinned-snapshot-20261128.json").read_bytes())
    verify_local_snapshot(snapshot, pin, canonical.REVISION)
    frozen_path = ROOT / "frozen_configs.json"
    frozen_bytes = frozen_path.read_bytes()
    if frozen_bytes != final_eval._blob(ROOT, "freeze", "frozen_configs.json"):
        raise ValueError("Frozen manifest differs from freeze tag")
    plan = json.loads(frozen_bytes)
    final_eval.validate_frozen_document(plan)
    cfg = next(row for row in plan["configs"] if row["config_id"] == variant)
    binding = cfg["checkpoints"]["0"]
    checkpoint = ROOT / binding["path"]
    if final_eval.checkpoint_digest(checkpoint) != binding["sha256"]:
        raise ValueError("Checkpoint digest differs from freeze")

    tokenizer = AutoTokenizer.from_pretrained(
        snapshot, local_files_only=True, trust_remote_code=False
    )
    from tinymath.eval.prompts import build_messages, render

    texts = [
        render(tokenizer, build_messages(cfg["prompt_id"], question, system="default"), "default")
        for question in PROMPTS
    ]
    expected_tokens = [tokenizer.encode(text, add_special_tokens=False) for text in texts]
    inputs, outputs, masks, final_capture, final_runtime = [], [], [], [], {}
    load = AutoModelForCausalLM.from_pretrained

    def instrumented_load(*args, **kwargs):
        model = load(*args, **kwargs)
        original_generate = model.generate
        final_runtime.update(
            gpu_name=installed["gpu_name"],
            gpu_capability=list(torch.cuda.get_device_capability(0)),
            cuda=installed["cuda"],
            python=installed["python"],
            dtype=str(model.dtype),
            attention=model.config._attn_implementation,
            padding_side=tokenizer.padding_side,
            pad_token_id=tokenizer.pad_token_id,
            tokenizer_eos_token_id=tokenizer.eos_token_id,
            model_class=type(model).__module__ + "." + type(model).__qualname__,
            driver_version=subprocess.check_output(
                ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader", "--id=0"],
                text=True,
            ).strip(),
            tf32_matmul=torch.backends.cuda.matmul.allow_tf32,
            cudnn_benchmark=torch.backends.cudnn.benchmark,
            deterministic_algorithms=torch.are_deterministic_algorithms_enabled(),
        )

        def observed_generate(*call_args, **call_kwargs):
            masks.extend(call_kwargs["attention_mask"].tolist())
            with canonical.observe_decode(model, final_capture.append):
                return original_generate(*call_args, **call_kwargs)

        model.generate = observed_generate
        return model

    set_all_seeds(0)
    with patch.object(AutoModelForCausalLM, "from_pretrained", side_effect=instrumented_load):
        final = generation.make_generator(
            SimpleNamespace(
                engine="hf", model_path=str(checkpoint), revision=canonical.REVISION, seed=0
            ),
            tokenizer,
            tokenizer_revision=canonical.REVISION,
            input_token_sink=lambda ids, pads: inputs.append((list(ids), pads)),
            output_token_sink=lambda ids: outputs.append(list(ids)),
        )
    with patch.object(torch, "compile", wraps=torch.compile) as final_compile:
        final_rows = final(texts, {"max_new_tokens": 512, "temperature": 0.0})
    del final
    canonical_runtime = []
    set_all_seeds(0)
    approved = canonical.make_hf(
        {"settings": settings}, checkpoint, snapshot, canonical_runtime.append
    )
    with patch.object(torch, "compile", wraps=torch.compile) as canonical_compile:
        canonical_rows = approved(
            [
                {"prompt": text, "input_token_ids": ids}
                for text, ids in zip(texts, expected_tokens, strict=True)
            ]
        )
    if len(final_capture) != 1 or len(canonical_runtime) != 1:
        raise ValueError("Expected exactly one observed batch and one runtime record")
    approved_capture = canonical_rows[0]["effective_generation"]
    canonical.validate_cache_capture(approved_capture)

    def project(rows):
        return {key: rows[key] for key in RUNTIME_FIELDS}

    a = {
        "runtime": project(final_runtime),
        "decode": normalized_capture(final_capture[0]),
        "rows": {},
    }
    b = {
        "runtime": project(canonical_runtime[0]),
        "decode": normalized_capture(approved_capture),
        "rows": {},
    }
    fields = (
        "input_token_ids",
        "attention_mask",
        "left_pad_count",
        "generated_token_ids",
        "finish_reason",
        "n_output_tokens",
        "raw_output",
    )
    for index, (row, reference) in enumerate(zip(final_rows, canonical_rows, strict=True)):
        ids, pads = inputs[index]
        a["rows"][str(index)] = dict(
            zip(
                fields,
                (
                    ids,
                    masks[index],
                    pads,
                    outputs[index],
                    row.finish_reason,
                    row.n_tokens,
                    row.text,
                ),
                strict=True,
            )
        )
        b["rows"][str(index)] = {name: reference[name] for name in fields}
        canonical.validate_mask(reference, max(map(len, expected_tokens)))
        if reference["input_token_ids"] != expected_tokens[index]:
            raise ValueError("Canonical input token IDs differ from pinned tokenization")
    a["torch_compile_calls"] = final_compile.call_count
    b["torch_compile_calls"] = canonical_compile.call_count
    delta = differences(a, b)
    if canonical_compile.call_count:
        raise ValueError("Canonical arm unexpectedly invoked torch.compile")
    return {
        "status": "different" if delta else "equal_on_synthetic_batch",
        "configuration": variant,
        "installed": installed,
        "checkpoint_sha256": binding["sha256"],
        "differences": delta,
        "raw_decoding": {"final": final_capture[0], "canonical": approved_capture},
        "observed": {"final": a, "canonical": b},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gpu", action="store_true", help="Human-authorized local T4 execution")
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--config-id", choices=("V0_zero_A", "V2", "V3b"), default="V0_zero_A")
    args = parser.parse_args()
    source_check()
    if not args.gpu:
        assert differences({"cache": None}, {"cache": "dynamic"})[0]["field"] == "cache"
        assert differences({"ids": [2, 3]}, {"ids": [2, 4]})
        assert not differences(
            normalized_capture({"generation_config": {"eos_token_id": 2}}),
            normalized_capture({"generation_config": {"eos_token_id": [2]}}),
        )
        print(json.dumps({"status": "cpu_preflight_passed", "gpu_executed": False}))
        return 0
    if not args.snapshot:
        parser.error("--gpu requires --snapshot")
    os.environ["HF_HUB_OFFLINE"] = "1"
    report = gpu_compare(args.snapshot, args.config_id)
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if report["status"] == "equal_on_synthetic_batch" else 1


if __name__ == "__main__":
    raise SystemExit(main())
