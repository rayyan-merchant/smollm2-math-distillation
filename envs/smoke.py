"""Human-run import/API discovery and GPU smoke checks; no benchmark data."""

import argparse
import importlib
import inspect
import json
import platform
import re
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "envs"))
from manage import digest, frozen_requirements  # noqa: E402

from tinymath.utils.io import atomic_write_text  # noqa: E402

COMMON = {"math-verify": "math_verify", "sympy": "sympy", "numpy": "numpy",
          "pandas": "pandas", "pyyaml": "yaml", "pytest": "pytest", "ruff": "ruff"}
STACKS = {
    "train": {**COMMON, "torch": "torch", "transformers": "transformers", "trl": "trl",
              "datasets": "datasets", "accelerate": "accelerate", "bitsandbytes": "bitsandbytes",
              "mlflow": "mlflow", "scikit-learn": "sklearn"},
    "serve": {**COMMON, "vllm": "vllm", "torch": "torch", "transformers": "transformers",
              "datasketch": "datasketch", "sentence-transformers": "sentence_transformers"},
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=STACKS)
    parser.add_argument("--revision", required=True, help="Pinned student commit SHA")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-fA-F0-9]{40}", args.revision):
        raise ValueError("--revision must be a pinned student commit SHA")
    destination = ROOT / "envs/reports" / f"{args.mode}.json"
    # Invalidate an older success before attempting new checks.
    atomic_write_text(destination, json.dumps({"mode": args.mode, "status": "running"}) + "\n")
    modules = {name: importlib.import_module(module) for name, module in STACKS[args.mode].items()}
    torch = modules["torch"]
    if platform.system() != "Linux" or not torch.cuda.is_available():
        raise RuntimeError("This smoke test requires the Linux GPU experiment host")
    capability = torch.cuda.get_device_capability(0)
    if capability < (7, 5):
        raise RuntimeError(f"Unsupported GPU capability: {capability}")
    tensor = torch.ones(2, device="cuda", dtype=torch.float16)
    if (tensor * 2).cpu().tolist() != [2.0, 2.0]:
        raise RuntimeError("CUDA FP16 arithmetic smoke failed")
    torch.cuda.synchronize()
    signatures = {}
    transformer = modules["transformers"]
    signatures["AutoTokenizer.from_pretrained"] = str(inspect.signature(
        transformer.AutoTokenizer.from_pretrained
    ))
    math_verify = modules["math-verify"]
    for name in ["parse", "verify"]:
        signatures[f"math_verify.{name}"] = str(inspect.signature(getattr(math_verify, name)))
    math_probe = {text: repr(math_verify.parse(text)) for text in ["5", "$5$", r"\boxed{5}"]}
    if args.mode == "train":
        for name in ["SFTTrainer", "SFTConfig"]:
            signatures[f"trl.{name}"] = str(inspect.signature(getattr(modules["trl"], name)))
    else:
        vllm = modules["vllm"]
        signatures["vllm.LLM"] = str(inspect.signature(vllm.LLM))
        signatures["vllm.SamplingParams"] = str(inspect.signature(vllm.SamplingParams))
        llm = vllm.LLM(
            model="HuggingFaceTB/SmolLM2-360M-Instruct", revision=args.revision,
            tokenizer_revision=args.revision, dtype="float16", tensor_parallel_size=1,
            max_model_len=128, max_num_seqs=1, gpu_memory_utilization=0.25,
            enforce_eager=True, trust_remote_code=False,
        )
        outputs = llm.generate(["Hello"], vllm.SamplingParams(temperature=0, max_tokens=4))
        if len(outputs) != 1 or not outputs[0].outputs or not outputs[0].outputs[0].token_ids:
            raise RuntimeError("vLLM generation smoke produced no tokens")
    subprocess.run([sys.executable, "-m", "pip", "check"], check=True)
    report = {
        "mode": args.mode, "status": "passed", "gpu_smoke": True,
        "python_executable": str(Path(sys.executable).absolute()),
        "python_version": platform.python_version(), "python_minor": list(sys.version_info[:2]),
        "system": platform.system(), "platform": platform.platform(),
        "gpu": torch.cuda.get_device_name(0), "capability": list(capability),
        "torch_cuda": torch.version.cuda, "smoke_model_revision": args.revision,
        "versions": {package: version(package) for package in STACKS[args.mode]},
        "api_signatures": signatures, "math_verify_parse_probe": math_probe,
        "requirements_sha256": digest(frozen_requirements(Path(sys.executable))),
        "inputs_sha256": digest((ROOT / "envs" / f"{args.mode}.in").read_bytes()),
    }
    atomic_write_text(destination, json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(destination)


if __name__ == "__main__":
    main()
