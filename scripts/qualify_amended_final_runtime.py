"""Human-only GPU entry point for the amended bridge on invented questions."""

import argparse
import hashlib
import importlib.metadata
import json
import subprocess
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

from tinymath.eval import canonical_hf, final_eval
from tinymath.eval.prompts import build_messages, render
from tinymath.utils.seeds import set_all_seeds

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = (
    "What is 2 + 3?",
    "A cart has seven blue balls and two red balls. Count the balls.",
    "Compute twelve minus three and state the number.",
    "A shop sells three bags with four toy blocks each. How many blocks are there?",
)


def compile_differences(calls):
    return [
        f"{arm}: torch.compile called {count} time(s)" for arm, count in calls.items() if count != 0
    ]


def compare(root, plan, variant):
    import torch

    cfg = next(row for row in plan["configs"] if row["config_id"] == variant)
    binding = cfg["checkpoints"]["0"]
    model = final_eval._safe_path(root, binding["path"], "checkpoints")
    if final_eval.checkpoint_digest(model) != binding["sha256"]:
        raise ValueError(f"{variant}: checkpoint differs from freeze")
    make = canonical_hf.make_hf
    observed = []

    def recording_factory(*args, **kwargs):
        backend = make(*args, **kwargs)

        def capture(items):
            rows = backend(items)
            observed.extend(rows)
            return rows

        return capture

    set_all_seeds(0)
    with patch.object(torch, "compile", wraps=torch.compile) as bridge_compile:
        with patch.object(canonical_hf, "make_hf", side_effect=recording_factory):
            tokenizer, adapter, bridge_runtime = final_eval._canonical_final_backend(
                root,
                plan,
                model,
            )
        prompts = [
            render(
                tokenizer, build_messages(cfg["prompt_id"], question, system="default"), "default"
            )
            for question in QUESTIONS
        ]
        converted = adapter(prompts, {**cfg["decoding"], "seed": 0})
    del adapter
    base = next(row for row in plan["configs"] if row["config_id"] == "V0_zero_A")
    tokenizer_root = final_eval._safe_path(root, base["checkpoints"]["0"]["path"], "checkpoints")
    runtime = []
    set_all_seeds(0)
    with patch.object(torch, "compile", wraps=torch.compile) as direct_compile:
        direct = make({"settings": canonical_hf.SETTINGS}, model, tokenizer_root, runtime.append)
        reference = direct(
            [
                {
                    "prompt": prompt,
                    "input_token_ids": tokenizer.encode(prompt, add_special_tokens=False),
                }
                for prompt in prompts
            ]
        )
    compile_calls = {"bridge": bridge_compile.call_count, "direct": direct_compile.call_count}
    differences = compile_differences(compile_calls)
    if bridge_runtime != runtime[0]:
        differences.append("runtime")
    if len(observed) != len(reference) or len(reference) != len(QUESTIONS):
        differences.append("output_count")
    for index, (actual, expected, result) in enumerate(zip(observed, reference, converted)):
        for field in sorted(actual.keys() | expected.keys()):
            if actual.get(field) != expected.get(field):
                differences.append(f"row {index}: {field}")
        if asdict(result) != {
            "text": expected["raw_output"],
            "finish_reason": expected["finish_reason"],
            "n_tokens": expected["n_output_tokens"],
        }:
            differences.append(f"row {index}: evaluator interface")
    return {
        "checkpoint_sha256": binding["sha256"],
        "prompts": len(QUESTIONS),
        "differences": differences,
        "torch_compile_calls": compile_calls,
        "bridge_runtime": bridge_runtime,
        "direct_runtime": runtime[0],
        "bridge_rows": observed,
        "direct_rows": reference,
        "bridge_results": [asdict(row) for row in converted],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gpu", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not args.gpu:
        assert not compile_differences({"bridge": 0, "direct": 0})
        assert compile_differences({"bridge": 1, "direct": 0})
        assert compile_differences({"bridge": 0, "direct": 1})
        print("CPU preflight: four synthetic prompts, three checkpoints, no GPU executed")
        return 0
    if args.output is None:
        parser.error("--gpu requires an output receipt path")
    manifest = (ROOT / "frozen_configs.json").read_bytes()
    if manifest != final_eval._blob(ROOT, "freeze", "frozen_configs.json"):
        raise ValueError("manifest differs from original freeze")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    for path in (*final_eval.CRITICAL_SOURCES, final_eval.QUALIFICATION_SCRIPT):
        if (ROOT / path).read_bytes() != final_eval._blob(ROOT, commit, path):
            raise ValueError(f"working source differs from amendment commit: {path}")
    plan = json.loads(manifest)
    final_eval.validate_frozen_document(plan)
    final_eval._require_canonical_runtime()
    receipt = {
        "status": "running",
        "amendment_commit": commit,
        "manifest_sha256": hashlib.sha256(manifest).hexdigest(),
        "library_versions": {
            name: importlib.metadata.version(name)
            for name in ("torch", "transformers", "tokenizers", "numpy")
        },
        "checks": {},
    }

    def save():
        final_eval._write_json(args.output, receipt)

    with args.output.open("x", encoding="utf-8"):
        pass
    try:
        for variant in final_eval.QUALIFICATION_CONFIGS:
            receipt["checks"][variant] = compare(ROOT, plan, variant)
            save()
        receipt["status"] = (
            "different"
            if any(check["differences"] for check in receipt["checks"].values())
            else "pass"
        )
    except Exception as error:
        receipt.update(status="error", error=str(error))
        raise
    finally:
        save()
    return 0 if receipt["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
