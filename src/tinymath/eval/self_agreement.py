"""Pre-registered diagnostic sessions; real execution requires explicit LAUNCH.

Raw predictions and token arrays belong outside the repository. This module
does not submit jobs, fetch models, close blockers or change evaluation gates.
"""

import argparse
import hashlib
import importlib.metadata
import json
import platform
import random
import subprocess
import uuid
from dataclasses import replace
from pathlib import Path

from tinymath.eval.engine_agreement import configure_engine_process, digest_json, validate_request
from tinymath.eval.evaluator import _validate_results
from tinymath.utils.io import sha256_file, write_jsonl

ROOT = Path(__file__).resolve().parents[3]
SHUFFLE_SEED = 20261123
ARMS = {"hf": ("H0", "H1", "H2", "H3"), "vllm": ("V0", "V1", "V2", "V3")}
ORIGINAL_PREDICTION_SHA256 = {
    "hf": "cc5fd9fb528a74f35c1c9cf844383a71351716a0af02620aa2693c3a8d74a0c7",
    "vllm": "0531e930697efb71220fc91b20f8131e5062f73664e078130beb5a12e5c460e6",
}


def token_hash(ids):
    return hashlib.sha256(json.dumps(list(ids), separators=(",", ":")).encode()).hexdigest()


def build_plan(request):
    validate_request(request)
    ids = [item["id"] for item in request["items"]]
    shuffled = list(ids)
    random.Random(SHUFFLE_SEED).shuffle(shuffled)
    return {
        "schema_version": 2, "diagnostic_only": True, "request_sha256": digest_json(request),
        "original_source_commit": request["source_commit"], "config": request["config"],
        "items": [{key: row[key] for key in ("id", "prompt_sha256", "token_ids_sha256")}
                  for row in request["items"]],
        "shuffle_seed": SHUFFLE_SEED, "shuffled_ids": shuffled,
        "arms": {"H0": 4, "H1": 4, "H2": 1, "H3": 4,
                 "V0": 4, "V1": 4, "V2": 1, "V3": 4},
        "shuffled_arms": ["H3", "V3"],
        "normalization_eos_ids": [2], "conditional_fp32_arm": False,
        "original_prediction_sha256": ORIGINAL_PREDICTION_SHA256,
    }


class TokenCapture:
    """Associate ordered immutable observer events with each submitted item."""

    def begin(self, items):
        self.items, self.inputs, self.outputs = items, [], []

    @staticmethod
    def checked(ids):
        if not isinstance(ids, tuple) or any(type(token) is not int for token in ids):
            raise ValueError("Token sinks require immutable tuples of Python ints")
        return ids

    def input_sink(self, ids, left_pad_count):
        if type(left_pad_count) is not int or left_pad_count < 0:
            raise ValueError("Padding metadata must be a nonnegative Python int")
        self.inputs.append((self.checked(ids), left_pad_count))

    def output_sink(self, ids):
        self.outputs.append(self.checked(ids))

    def finish(self, results):
        _validate_results(results, len(self.items), 512)
        if len(self.inputs) != len(self.items) or len(self.outputs) != len(self.items):
            raise ValueError("Require exactly one input and output callback per item")
        records = []
        for item, (ids, pad), generated, result in zip(
            self.items, self.inputs, self.outputs, results
        ):
            if token_hash(ids) != item["token_ids_sha256"]:
                raise ValueError("Actual input token IDs differ from fixed request or item order")
            if len(generated) != result.n_tokens:
                raise ValueError("Observed output IDs must preserve existing n_tokens semantics")
            records.append({
                "id": item["id"], "prompt_hash": item["prompt_sha256"],
                "input_token_ids": ids, "input_token_ids_sha256": token_hash(ids),
                "left_pad_count": pad, "generated_token_ids": generated,
                "generated_token_ids_sha256": token_hash(generated),
                "raw_output": result.text, "finish_reason": result.finish_reason,
                "n_output_tokens": result.n_tokens,
                "raw_trailing_declared_eos": bool(generated and generated[-1] == 2),
            })
        return records


def collect_session(request, engine, generator_factory, *, reset_seed=lambda: None, on_arm=None):
    """One generator/model instance for all four arms; injectable CPU fixtures."""
    if engine not in ARMS:
        raise ValueError("Unknown session engine")
    plan = build_plan(request)
    cfg = replace(validate_request(request), engine=engine)
    capture = TokenCapture()
    generate = generator_factory(
        cfg, output_token_sink=capture.output_sink, input_token_sink=capture.input_sink,
    )
    by_id = {item["id"]: item for item in request["items"]}
    recorded_ids = [item["id"] for item in request["items"]]
    runs = {}
    for arm in ARMS[engine]:
        reset_seed()
        order = plan["shuffled_ids"] if arm in plan["shuffled_arms"] else recorded_ids
        batch_size = plan["arms"][arm]
        records = []
        for start in range(0, len(order), batch_size):
            items = [by_id[key] for key in order[start:start + batch_size]]
            capture.begin(items)
            results = generate([item["prompt"] for item in items],
                               {"seed": 0, "max_new_tokens": 512, "temperature": 0.0})
            records.extend(capture.finish(results))
        runs[arm] = records
        if on_arm is not None:
            on_arm(arm, records)
    return plan, runs


def explicit_kwargs(engine, cfg):
    """Source-level arguments only; never claim these are resolved defaults."""
    if engine == "hf":
        return {
            "from_pretrained": {"revision": cfg.revision, "trust_remote_code": False,
                                "dtype": "float16", "device_map": {"": 0}},
            "tokenizer": {"padding": True, "truncation": False,
                          "add_special_tokens": False, "return_tensors": "pt"},
            "GenerationConfig": {"do_sample": False, "num_beams": 1,
                                 "num_return_sequences": 1, "max_new_tokens": 512,
                                 "eos_token_id": "model generation EOS or tokenizer fallback",
                                 "pad_token_id": "tokenizer.pad_token_id"},
        }
    return {
        "LLM": {"model": cfg.model_path, "revision": cfg.revision,
                "tokenizer": cfg.model_path, "tokenizer_revision": cfg.revision,
                "trust_remote_code": False, "seed": 0, "dtype": "float16",
                "generation_config": "vllm", "tensor_parallel_size": 1},
        "SamplingParams": {"temperature": 0.0, "max_tokens": 512, "seed": 0, "n": 1,
                           "stop": None, "stop_token_ids": None, "ignore_eos": False},
        "tokenization_kwargs": {"add_special_tokens": False}, "use_tqdm": False,
    }


def run_authorized_session(request, engine, output, *, authorization, prereg, prereg_sha256,
                           generation_config_file, source_commit):
    # Must fail before GPU/library access, directory creation or model loading.
    if authorization != "LAUNCH" or sha256_file(prereg) != prereg_sha256:
        raise PermissionError("Exact frozen pre-registration and explicit LAUNCH required")
    output = Path(output).resolve()
    if output.is_relative_to(ROOT.resolve()) or output.exists():
        raise ValueError("Use a fresh private output directory outside the repository")
    cfg = replace(validate_request(request), engine=engine)
    config_file_hash = sha256_file(generation_config_file)
    # No model generation-config introspection hooks; this is just a file hash.
    json.loads(Path(generation_config_file).read_text())
    configure_engine_process(engine)
    import torch

    from tinymath.eval.generation import make_generator
    from tinymath.utils.seeds import set_all_seeds
    from tinymath.utils.tokens import get_student_tokenizer

    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
        raise RuntimeError("Require one visible CUDA GPU; no CPU fallback")
    tokenizer = get_student_tokenizer(cfg.revision)
    gpu_info = subprocess.check_output([
        "nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader",
    ], text=True).strip()
    versions = {}
    for name in ("torch", "transformers", "vllm", "numpy", "tokenizers"):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    set_all_seeds(0)
    output.mkdir(parents=True, exist_ok=False)
    files = {}

    def save_arm(arm, records):
        path = output / f"{arm}.jsonl"
        if path.exists():
            raise FileExistsError("Preserve earlier arm predictions")
        write_jsonl(path, records)
        files[arm] = {"sha256": sha256_file(path), "rows": len(records),
                      "outer_batch_size": build_plan(request)["arms"][arm],
                      "submitted_ids": [row["id"] for row in records]}

    receipt = {
        "diagnostic_only": True, "status": "running", "engine": engine,
        "session_id": str(uuid.uuid4()), "source_commit": source_commit,
        "prereg_sha256": prereg_sha256, "plan_sha256": digest_json(build_plan(request)),
        "request_sha256": digest_json(request), "gpu_and_driver": gpu_info,
        "torch_cuda": torch.version.cuda, "gpu_name": torch.cuda.get_device_name(0),
        "versions": versions, "python": platform.python_version(), "dtype": "float16",
        "generation_config_file_sha256": config_file_hash,
        "generation_config_file_is_not_proof_of_resolved_settings": True,
        "explicit_adapter_kwargs": explicit_kwargs(engine, cfg),
        "resolved_config_and_engine_args": "not observed; hooks not approved",
        "attention_backend": "adapter default/auto; actual backend not observed",
        "runtime_resolved_eos_ids": "not observed; comparison normalization uses declared EOS2",
        "tooling_source_sha256": sha256_file(Path(__file__)),
        "adapter_source_sha256": sha256_file(ROOT / "src/tinymath/eval/generation.py"),
        "arms": files,
    }
    try:
        collect_session(
            request, engine,
            lambda config, **sinks: make_generator(
                config, tokenizer, tokenizer_revision=config.revision, **sinks),
            reset_seed=lambda: set_all_seeds(0), on_arm=save_arm,
        )
        receipt["status"] = "complete"
    except Exception as error:
        receipt.update(status="failed", error_type=type(error).__name__)
        raise
    finally:
        (output / "receipt.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--prepare-plan", type=Path)
    parser.add_argument("--engine", choices=list(ARMS))
    parser.add_argument("--out", type=Path)
    parser.add_argument("--authorization", choices=["LAUNCH"])
    parser.add_argument("--prereg", type=Path)
    parser.add_argument("--prereg-sha256")
    parser.add_argument("--generation-config-file", type=Path)
    parser.add_argument("--source-commit")
    args = parser.parse_args()
    request = json.loads(args.request.read_text())
    if args.prepare_plan:
        with args.prepare_plan.open("x") as stream:
            json.dump(build_plan(request), stream, sort_keys=True, indent=2)
            stream.write("\n")
        return
    if not all((args.engine, args.out, args.authorization, args.prereg,
                args.prereg_sha256, args.generation_config_file, args.source_commit)):
        parser.error("Real execution requires all frozen run arguments and LAUNCH")
    run_authorized_session(request, args.engine, args.out, authorization=args.authorization,
                           prereg=args.prereg, prereg_sha256=args.prereg_sha256,
                           generation_config_file=args.generation_config_file,
                           source_commit=args.source_commit)


if __name__ == "__main__":
    main()
