"""Inspect installed engine APIs without loading a model or starting generation."""

import argparse
import importlib.metadata
import inspect
import json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=["hf", "vllm"], required=True)
    args = parser.parse_args()
    package = "transformers" if args.engine == "hf" else "vllm"
    if args.engine == "hf":
        from transformers import AutoModelForCausalLM, GenerationConfig
        from transformers.generation.utils import GenerationMixin

        objects = {"from_pretrained": AutoModelForCausalLM.from_pretrained,
                   "generate": GenerationMixin.generate, "GenerationConfig": GenerationConfig}
    else:
        from vllm import LLM, SamplingParams

        objects = {"LLM": LLM, "generate": LLM.generate, "SamplingParams": SamplingParams}
    print(json.dumps({
        "package": package, "version": importlib.metadata.version(package),
        "signatures": {name: str(inspect.signature(obj)) for name, obj in objects.items()},
    }, indent=2))


if __name__ == "__main__":
    main()
