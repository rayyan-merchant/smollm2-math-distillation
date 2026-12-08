"""Proposed HF-only protocol worker; no production adapter/scorer mutation.

Pure collection is CPU injectable. Real execution fails before engine import
unless the new task is ready, both-lead authorization binds a frozen request,
installed source matches review, and local snapshot hashes verify.
"""

import argparse
import contextlib
import functools
import hashlib
import importlib.metadata
import inspect
import json
import os
import platform
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

from tinymath.utils.config import stage_leads_valid
from tinymath.eval.engine_agreement import digest_json as digest
from tinymath.eval.engine_agreement import strict_numeric_extraction
from tinymath.eval.experimental_extraction import experimental_extract
from tinymath.eval.format_pilot import schedule
from tinymath.utils.io import atomic_write_text
from tinymath.utils.io import sha256_file as file_hash
from tinymath.utils.seeds import set_all_seeds

ROOT = Path(__file__).resolve().parents[3]
PROTOCOL = "tinymath-hf-canonical-v1"
REVISION = "a10cc1512eabd3dde888204e902eca88bddb4951"
SETTINGS = {
    "dtype": "float16",
    "attention": "eager",
    "batch_size": 4,
    "seed": 0,
    "max_new_tokens": 512,
    "eos_token_id": 2,
    "pad_token_id": 2,
    "padding_side": "left",
    "use_cache": True,
    "cache_implementation": "dynamic",
    "gpu_name": "Tesla T4",
    "transformers": "5.20.2",
    "torch": "2.11.0+cu130",
    "tokenizers": "0.23.3",
    "numpy": "2.1.3",
    "cuda": "13.0",
    "python": "3.13.16",
    "tf32_matmul": False,
    "cudnn_benchmark": False,
    "deterministic_algorithms": False,
    "disable_compile": True,
}


def validate_request(request: dict) -> list[dict]:
    if set(request) != {"protocol", "kind", "revision", "settings", "bindings", "items"}:
        raise ValueError("strict question-only request schema required")
    if (
        request["protocol"] != PROTOCOL
        or request["revision"] != REVISION
        or request["settings"] != SETTINGS
    ):
        raise ValueError("unreviewed protocol/revision/settings")
    if request["kind"] not in {"pilot", "replay"}:
        raise ValueError("unknown job kind")
    items = request["items"]
    expected_n = 48 if request["kind"] == "pilot" else 100
    if len(items) != expected_n or len({i["id"] for i in items}) != expected_n:
        raise ValueError("wrong sample size or duplicate IDs")
    variants = {"control", "candidate"} if request["kind"] == "pilot" else {"selected"}
    for item in items:
        if set(item) != {"id", *variants} or not isinstance(item["id"], str):
            raise ValueError("unexpected item fields; gold/question metadata forbidden")
        for variant in variants:
            p = item[variant]
            if set(p) != {"prompt", "prompt_sha256", "input_token_ids"}:
                raise ValueError("only rendered prompts and actual token IDs permitted")
            if (
                not isinstance(p["prompt"], str)
                or hashlib.sha256(p["prompt"].encode()).hexdigest() != p["prompt_sha256"]
            ):
                raise ValueError("prompt hash mismatch")
            if not p["input_token_ids"] or any(
                type(t) is not int or t < 0 for t in p["input_token_ids"]
            ):
                raise ValueError("invalid prompt tokens")
    ids = [i["id"] for i in items]
    if request["kind"] == "pilot":
        return [
            {k: v for k, v in call.items() if k != "engine"}
            for call in schedule(ids)
            if call["engine"] == "hf"
        ]
    return [
        {"variant": arm, "block": n // 4, "ids": ids[n : n + 4], "seed": 0}
        for arm in ("reference", "replay")
        for n in range(0, 100, 4)
    ]


def validate_cache_capture(effective: dict) -> None:
    """Check actual decoding kwargs, never infer a cache from requested settings.

    This protocol supports the concrete Transformers DynamicCache only. Missing
    or different installed accessors/classes require review, not a default guess.
    """
    observed = effective.get("model_kwargs") if isinstance(effective, dict) else None
    if (
        not isinstance(observed, dict)
        or observed.get("use_cache") is not True
        or observed.get("cache_class") != "transformers.cache_utils.DynamicCache"
    ):
        raise ValueError("observed dynamic cache capture missing or differs from canonical policy")


def collect(
    request: dict, factory, reset_seed=set_all_seeds, on_record=None
) -> tuple[list[dict], dict]:
    calls = validate_request(request)
    indexed = {i["id"]: i for i in request["items"]}
    reset_seed(0)
    generate = factory(request)
    rows = []
    for call_index, call in enumerate(calls):
        reset_seed(0)
        variant = call["variant"] if request["kind"] == "pilot" else "selected"
        items = [indexed[i][variant] for i in call["ids"]]
        results = generate(items)
        if len(results) != len(items):
            raise ValueError("exactly one result per submitted item required")
        width = max(len(i["input_token_ids"]) for i in items)
        for identifier, expected, result in zip(call["ids"], items, results):
            allowed = {
                "raw_output",
                "input_token_ids",
                "generated_token_ids",
                "n_output_tokens",
                "finish_reason",
                "left_pad_count",
                "effective_generation",
                "attention_mask",
            }
            if set(result) - allowed:
                raise ValueError("unexpected result fields; no gold or hidden metadata allowed")
            if result["input_token_ids"] != expected["input_token_ids"]:
                raise ValueError("observed input tokens differ")
            validate_mask(result, width)
            tokens = result["generated_token_ids"]
            if (
                not isinstance(tokens, list)
                or any(type(t) is not int or t < 0 for t in tokens)
                or result["n_output_tokens"] != len(tokens)
                or not 1 <= len(tokens) <= 512
            ):
                raise ValueError("invalid actual output tokens/count")
            if result["finish_reason"] == "stop":
                if tokens[-1] != 2 or 2 in tokens[:-1]:
                    raise ValueError("invalid EOS stop")
            elif result["finish_reason"] != "length" or len(tokens) != 512 or 2 in tokens:
                raise ValueError("invalid cap finish")
            if not result["effective_generation"] or not isinstance(result["raw_output"], str):
                raise ValueError("actual resolved config and raw output required")
            validate_cache_capture(result["effective_generation"])
            if type(result["left_pad_count"]) is not int or result["left_pad_count"] < 0:
                raise ValueError("actual padding count required")
            rows.append(
                {
                    "id": identifier,
                    "variant": call["variant"],
                    "call_index": call_index,
                    "prompt_sha256": expected["prompt_sha256"],
                    **result,
                    "generated_token_ids_sha256": digest(tokens),
                    "effective_generation_sha256": digest(result["effective_generation"]),
                }
            )
            if on_record is not None:
                on_record(rows[-1])
    return rows, {
        "kind": request["kind"],
        "calls": len(calls),
        "model_constructions": 1,
        "seed_resets": 1 + len(calls),
        "n": len(rows),
        "request_sha256": digest(request),
    }


def validate_mask(row: dict, width: int) -> None:
    """Validate actual, minimally left-padded native inputs without reconstructing text."""
    mask = row.get("attention_mask")
    inputs = row["input_token_ids"]
    pad = row.get("left_pad_count")
    if (
        not isinstance(mask, list)
        or len(mask) != width
        or any(type(v) is not int or v not in (0, 1) for v in mask)
        or type(pad) is not int
        or pad != width - len(inputs)
        or pad < 0
        or mask != [0] * pad + [1] * len(inputs)
        or not inputs
    ):
        raise ValueError("actual attention mask/left-padding/input dimensions differ")


def validate_batch_masks(rows: list[dict]) -> None:
    groups = {}
    for row in rows:
        groups.setdefault(row["call_index"], []).append(row)
    for group in groups.values():
        width = max(len(r["input_token_ids"]) for r in group)
        for row in group:
            validate_mask(row, width)


def verify_transcript(request: dict, rows: list[dict]) -> None:
    calls = validate_request(request)
    expected = [
        (n, call["variant"], identifier)
        for n, call in enumerate(calls)
        for identifier in call["ids"]
    ]
    if [(r["call_index"], r["variant"], r["id"]) for r in rows] != expected:
        raise ValueError("saved transcript schedule/IDs/order differ")
    validate_batch_masks(rows)
    items = {i["id"]: i for i in request["items"]}
    per_call = {}
    for row in rows:
        validate_cache_capture(row["effective_generation"])
        variant = row["variant"] if request["kind"] == "pilot" else "selected"
        packet = items[row["id"]][variant]
        tokens = row["generated_token_ids"]
        if (
            row["input_token_ids"] != packet["input_token_ids"]
            or row["prompt_sha256"] != packet["prompt_sha256"]
            or row["effective_generation_sha256"] != digest(row["effective_generation"])
            or row["generated_token_ids_sha256"] != digest(tokens)
            or len(tokens) != row["n_output_tokens"]
            or not 1 <= len(tokens) <= 512
        ):
            raise ValueError("saved actual input/output/settings binding differs")
        if row["finish_reason"] == "stop":
            if tokens[-1] != 2 or 2 in tokens[:-1]:
                raise ValueError("saved EOS differs")
        elif row["finish_reason"] != "length" or len(tokens) != 512 or 2 in tokens:
            raise ValueError("saved cap finish differs")
        per_call.setdefault(row["call_index"], set()).add(row["effective_generation_sha256"])
    if any(len(values) != 1 for values in per_call.values()):
        raise ValueError("one call has inconsistent resolved config captures")


def replay_analysis(rows: list[dict]) -> dict:
    validate_batch_masks(rows)
    arms = {name: {} for name in ("reference", "replay")}
    for row in rows:
        validate_cache_capture(row["effective_generation"])
        if row["effective_generation_sha256"] != digest(row["effective_generation"]) or row[
            "generated_token_ids_sha256"
        ] != digest(row["generated_token_ids"]):
            raise ValueError("saved observed settings/token hash differs")
        if row["variant"] not in arms or row["id"] in arms[row["variant"]]:
            raise ValueError("duplicate/unknown replay row")
        arms[row["variant"]][row["id"]] = row
    if len(arms["reference"]) != 100 or set(arms["reference"]) != set(arms["replay"]):
        raise ValueError("100 aligned reference/replay pairs required")
    exact = approved = experimental = 0
    for identifier, a in arms["reference"].items():
        b = arms["replay"][identifier]
        for key in (
            "input_token_ids",
            "prompt_sha256",
            "left_pad_count",
            "attention_mask",
            "effective_generation_sha256",
        ):
            if a[key] != b[key]:
                raise ValueError("execution conditions differ; replay qualification invalid")
        same_tokens = a["generated_token_ids"] == b["generated_token_ids"]
        if same_tokens and a["raw_output"] != b["raw_output"]:
            raise ValueError("identical tokens have inconsistent saved decoded text")
        exact += same_tokens
        aa, bb = (
            strict_numeric_extraction(a["raw_output"]),
            strict_numeric_extraction(b["raw_output"]),
        )
        approved += aa is not None and aa == bb
        aa, bb = (
            experimental_extract(a["raw_output"]).answer,
            experimental_extract(b["raw_output"]).answer,
        )
        experimental += aa is not None and aa == bb
    return {
        "exact_tokens": exact,
        "n": 100,
        "approved_numeric_matching_valid": approved,
        "experimental_numeric_matching_valid": experimental,
        "fixed_condition_replay_passed": exact == 100,
        "gate_a_passed": False,
        "acceptance_requires_bound_receipts_and_human_approval": True,
    }


def json_value(value):
    if value is None or type(value) in (str, bool, int, float):
        return value
    if isinstance(value, (list, tuple)):
        return [json_value(v) for v in value]
    if isinstance(value, dict) and all(isinstance(k, str) for k in value):
        return {k: json_value(v) for k, v in value.items()}
    if hasattr(value, "detach") and hasattr(value, "tolist"):
        return json_value(value.detach().cpu().tolist())
    raise TypeError("unobserved nonserializable effective setting: " + type(value).__qualname__)


@contextlib.contextmanager
def observe_decode(model, sink):
    """Capture at class dispatch after resolution; forward original objects exactly."""
    cls = type(model)
    inherited = "_sample" not in cls.__dict__
    original = cls._sample
    required = {"generation_config", "logits_processor", "stopping_criteria"}
    if not required <= set(inspect.signature(original).parameters):
        raise ValueError("installed decoding accessor differs from reviewed source")

    @functools.wraps(original)
    def wrapped(instance, *args, **kwargs):
        if instance is model:
            if not required <= kwargs.keys():
                raise ValueError("required post-resolution settings missing")
            sink(
                {
                    "generation_config": json_value(kwargs["generation_config"].to_dict()),
                    "model_kwargs": {
                        "use_cache": kwargs.get("use_cache"),
                        "cache_class": (
                            type(kwargs["past_key_values"]).__module__
                            + "."
                            + type(kwargs["past_key_values"]).__qualname__
                            if kwargs.get("past_key_values") is not None
                            else None
                        ),
                    },
                    **{
                        key: [
                            {
                                "class": type(obj).__module__ + "." + type(obj).__qualname__,
                                "fields": json_value(vars(obj)),
                            }
                            for obj in kwargs[key]
                        ]
                        for key in ("logits_processor", "stopping_criteria")
                    },
                }
            )
        return original(instance, *args, **kwargs)

    cls._sample = wrapped
    try:
        yield
    finally:
        if inherited:
            del cls._sample
        else:
            cls._sample = original


def verify_files(root: Path, expected: dict) -> None:
    if not expected:
        raise ValueError("complete reviewed snapshot manifest required")
    for name, expected_hash in expected.items():
        p = Path(name)
        if p.is_absolute() or ".." in p.parts or file_hash(root / p) != expected_hash:
            raise ValueError("snapshot/source hash mismatch")


def make_hf(request: dict, model_root: Path, tokenizer_root: Path, runtime_sink) -> object:
    """Draft real adapter; package source/hash/compatibility still needs review."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, GenerationConfig

    s = request["settings"]
    if not torch.cuda.is_available() or torch.cuda.get_device_name(0) != s["gpu_name"]:
        raise ValueError("approved actual Tesla T4 required")
    if torch.version.cuda != s["cuda"]:
        raise ValueError("CUDA stack differs")
    tokenizer = AutoTokenizer.from_pretrained(
        tokenizer_root, local_files_only=True, trust_remote_code=False
    )
    tokenizer.padding_side = "left"
    tokenizer.pad_token_id = 2
    if tokenizer.eos_token_id != 2:
        raise ValueError("tokenizer EOS differs")
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.benchmark = False
    torch.use_deterministic_algorithms(False)
    model = AutoModelForCausalLM.from_pretrained(
        model_root,
        local_files_only=True,
        trust_remote_code=False,
        use_safetensors=True,
        dtype=torch.float16,
        device_map={"": 0},
        attn_implementation="eager",
    )
    model.eval()
    if str(model.dtype) != "torch.float16" or model.config._attn_implementation != "eager":
        raise ValueError("effective dtype/attention differs")
    runtime_sink(
        {
            "gpu_name": torch.cuda.get_device_name(0),
            "gpu_capability": list(torch.cuda.get_device_capability(0)),
            "cuda": torch.version.cuda,
            "python": platform.python_version(),
            "environment": {
                key: os.environ.get(key)
                for key in (
                    "CUDA_VISIBLE_DEVICES",
                    "PYTHONHASHSEED",
                    "CUBLAS_WORKSPACE_CONFIG",
                    "CUDA_LAUNCH_BLOCKING",
                    "NVIDIA_TF32_OVERRIDE",
                )
            },
            "dtype": str(model.dtype),
            "parameter_dtype_counts": dict(Counter(str(p.dtype) for p in model.parameters())),
            "attention": model.config._attn_implementation,
            "padding_side": tokenizer.padding_side,
            "pad_token_id": tokenizer.pad_token_id,
            "tokenizer_eos_token_id": tokenizer.eos_token_id,
            "model_class": type(model).__module__ + "." + type(model).__qualname__,
            "driver_version": subprocess.check_output(
                ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader", "--id=0"],
                text=True,
            ).strip(),
            "cache_policy": "fresh dynamic cache per generate; no past_key_values supplied",
            "tf32_matmul": torch.backends.cuda.matmul.allow_tf32,
            "cudnn_benchmark": torch.backends.cudnn.benchmark,
            "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
        }
    )

    def generate(items):
        for item in items:
            if (
                tokenizer.encode(item["prompt"], add_special_tokens=False)
                != item["input_token_ids"]
            ):
                raise ValueError("installed tokenizer differs")
        inputs = tokenizer(
            [i["prompt"] for i in items],
            add_special_tokens=False,
            padding=True,
            truncation=False,
            return_tensors="pt",
        ).to(model.device)
        config = GenerationConfig(
            do_sample=False,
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
        )
        observed = []
        with observe_decode(model, observed.append), torch.inference_mode():
            outputs = model.generate(**inputs, generation_config=config)
        if len(observed) != 1:
            raise ValueError("require exactly one effective decoding call")
        effective = observed[0]
        resolved = effective["generation_config"]
        required = {
            "do_sample": False,
            "num_beams": 1,
            "num_return_sequences": 1,
            "max_new_tokens": 512,
            "use_cache": True,
            "cache_implementation": "dynamic",
            "disable_compile": True,
        }
        if any(resolved.get(k) != v for k, v in required.items()):
            raise ValueError("effective generation differs from canonical settings")
        width, results = inputs["input_ids"].shape[1], []
        for input_ids, mask, output in zip(inputs["input_ids"], inputs["attention_mask"], outputs):
            ids, keep = input_ids.tolist(), mask.tolist()
            actual = [int(i) for i, k in zip(ids, keep) if k]
            tokens = output[width:].tolist()
            eos = tokens.index(2) + 1 if 2 in tokens else None
            tokens = tokens[:eos] if eos is not None else tokens
            results.append(
                {
                    "raw_output": tokenizer.decode(tokens, skip_special_tokens=True),
                    "input_token_ids": actual,
                    "generated_token_ids": tokens,
                    "left_pad_count": sum(k == 0 for k in keep),
                    "attention_mask": keep,
                    "n_output_tokens": len(tokens),
                    "finish_reason": "stop" if eos else "length",
                    "effective_generation": effective,
                }
            )
        return results

    return generate


def run(
    request: dict,
    authorization: dict,
    model_root: Path,
    tokenizer_root: Path,
    out: Path,
    freeze: dict | None = None,
    controller_preflight: dict | None = None,
    submission: dict | None = None,
) -> None:
    worker_started_at = time.time()
    validate_request(request)
    bindings = request["bindings"]
    controller_mode = (
        controller_preflight is not None or "controller_boundary" in bindings
        or "controller_preflight_sha256" in (freeze or {})
        or "controller_preflight_sha256" in authorization
    )
    if (
        authorization.get("stage") != "LAUNCH"
        or authorization.get("request_sha256") != digest(request)
        or not stage_leads_valid(Path(__file__).resolve().parents[3], authorization.get("approvals", {}))
        or not all(isinstance(reference, str) and reference.strip()
                   for reference in authorization["approvals"].values())
        or not freeze
        or authorization.get("freeze_sha256") != digest(freeze)
        or freeze.get("request_sha256") != digest(request)
        or (not controller_mode and freeze.get("approvals") != authorization.get("approvals"))
    ):
        raise PermissionError("valid lead records and exact FREEZE then separate LAUNCH required")
    required_bindings = {
        "source_commit",
        "source_files",
        "model_files",
        "tokenizer_files",
        "generation_source_sha256",
        "protocol_spec_sha256",
        "sample_manifest_sha256",
        "exclusion_inventory_sha256",
        "criteria_sha256",
        "prompt_version",
        "scorer_version",
        "driver_version",
        "validation_sha256",
        "scoring_versions",
    }
    if controller_mode:
        required_bindings.add("controller_boundary")
    if set(bindings) != required_bindings:
        raise ValueError("complete allowlisted provenance bindings required")
    resources = freeze.get("resource_review", {})
    numeric = (
        resources.get("charged_multiplier"),
        resources.get("available_quota_seconds"),
        resources.get("remaining_chain_reservation_seconds"),
    )
    if any(type(v) not in (int, float) for v in numeric):
        raise PermissionError("confirmed numeric quota/accounting fields required")
    if (
        resources.get("approved") is not True
        or not resources.get("whole_chain_plan_sha256")
        or resources.get("actual_accounting_confirmed") is not True
        or resources.get("charged_multiplier", 0) <= 0
        or resources.get("available_quota_seconds", 0)
        < max(
            resources.get("remaining_chain_reservation_seconds", 0),
            3500 * resources.get("charged_multiplier", 0) + 600,
        )
    ):
        raise PermissionError(
            "confirmed accounting/quota and reviewed whole-chain reservation required"
        )
    task = "T2.10" if request["kind"] == "pilot" else "T2.11"
    if controller_preflight is None:
        if (controller_mode or submission is not None or "controller_preflight_sha256" in freeze
            or "controller_preflight_sha256" in authorization):
            raise PermissionError("controller evidence missing; no local fallback")
        subprocess.run(
            [sys.executable, str(ROOT / "scripts/coord/check_ready.py"), task], check=True
        )
    else:
        from tinymath.eval.hf_prepare import (
            validate_controller_approvals,
            validate_controller_preflight,
            validate_submission,
        )

        validate_controller_approvals(request, controller_preflight, freeze, authorization)
        validate_controller_preflight(request, controller_preflight, root=ROOT)
        if submission is None:
            raise PermissionError("fresh one-run submission evidence required")
        validate_submission(request, controller_preflight, freeze, authorization, submission,
                            now=worker_started_at)
    if out.exists() or out.resolve().is_relative_to(ROOT):
        raise ValueError("fresh private output directory required")
    if controller_preflight is not None and out.name != controller_preflight["run_id"]:
        raise ValueError("remote output must retain the single approved run name")
    if platform.python_version() != SETTINGS["python"]:
        raise ValueError("installed Python differs from frozen protocol")
    for package in ("torch", "transformers", "tokenizers", "numpy"):
        if importlib.metadata.version(package) != SETTINGS[package]:
            raise ValueError("installed package version differs: " + package)
    dist = importlib.metadata.distribution("transformers")
    if (
        file_hash(Path(dist.locate_file("transformers/generation/utils.py")))
        != bindings["generation_source_sha256"]
    ):
        raise ValueError("installed generation source differs")
    must_bind = {
        "src/tinymath/eval/canonical_hf.py",
        "src/tinymath/eval/prompts.py",
        "src/tinymath/eval/scorer.py",
        "src/tinymath/eval/experimental_extraction.py",
        "src/tinymath/utils/seeds.py",
        "configs/prompts.yaml",
        "configs/revisions.yaml",
        "configs/eval/canonical_hf_v1.yaml",
    }
    from tinymath.eval.scoring_policy import SCORING_SOURCES

    must_bind.update(SCORING_SOURCES)
    if not must_bind <= bindings["source_files"].keys():
        raise ValueError("canonical source manifest incomplete")
    if (controller_preflight is not None
        and "src/tinymath/eval/hf_prepare.py" not in bindings["source_files"]):
        raise ValueError("controller implementation must be source-bound")
    verify_files(ROOT, bindings["source_files"])
    actual_commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip():
        raise ValueError("freeze requires clean source checkout")
    if actual_commit != bindings["source_commit"]:
        raise ValueError("source commit differs")
    verify_files(model_root, bindings["model_files"])
    verify_files(tokenizer_root, bindings["tokenizer_files"])
    weights = {p.name for p in model_root.glob("*.safetensors")}
    if not weights or weights != {p for p in bindings["model_files"] if p.endswith(".safetensors")}:
        raise ValueError("all loaded safetensors must be hash-bound")
    for name in ("config.json", "generation_config.json"):
        if (model_root / name).exists() and name not in bindings["model_files"]:
            raise ValueError("model config must be hash-bound")
    for p in tokenizer_root.iterdir():
        if (
            p.is_file()
            and p.suffix in {".json", ".txt", ".model", ".jinja"}
            and p.name not in bindings["tokenizer_files"]
        ):
            raise ValueError("all tokenizer files must be hash-bound")
    out.mkdir(parents=True)
    runtime, started = [], time.perf_counter()

    def capture_runtime(observed):
        if observed["driver_version"] != bindings["driver_version"]:
            raise ValueError("actual driver differs from frozen protocol")
        runtime.append(observed)

    try:
        with (out / "predictions.partial.jsonl").open("x") as stream:

            def persist(row):
                stream.write(json.dumps(row, sort_keys=True) + "\n")
                stream.flush()

            rows, receipt = collect(
                request,
                lambda r: make_hf(r, model_root, tokenizer_root, capture_runtime),
                on_record=persist,
            )
        (out / "predictions.partial.jsonl").rename(out / "predictions.jsonl")
        receipt.update(
            {
                "status": "COMPLETE_NOT_GATE_ACCEPTANCE",
                "protocol": PROTOCOL,
                "source_commit": actual_commit,
                "bindings": bindings,
                "runtime": runtime,
                "authorization_sha256": digest(authorization),
                "freeze_sha256": digest(freeze),
                "worker_started_at": worker_started_at,
                "controller_boundary": (
                    bindings["controller_boundary"] if controller_mode else None
                ),
                "run_id": controller_preflight["run_id"] if controller_mode else None,
                "controller_preflight_sha256": (
                    digest(controller_preflight) if controller_preflight is not None else None
                ),
                "submission_sha256": digest(submission) if submission is not None else None,
                "worker_elapsed_seconds": time.perf_counter() - started,
                "predictions_sha256": file_hash(out / "predictions.jsonl"),
                "versions": {
                    p: importlib.metadata.version(p)
                    for p in ("torch", "transformers", "tokenizers", "numpy")
                },
                "provider_charged_quota_seconds": None,
            }
        )
        atomic_write_text(
            out / "receipt.json", json.dumps(receipt, indent=2, sort_keys=True) + "\n"
        )
    except Exception as error:
        atomic_write_text(
            out / "failure.json",
            json.dumps(
                {
                    "status": "FAILED",
                    "error_type": type(error).__name__,
                    "worker_elapsed_seconds": time.perf_counter() - started,
                }
            )
            + "\n",
        )
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--model-snapshot", type=Path, required=True)
    parser.add_argument("--tokenizer-snapshot", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--controller-preflight", type=Path)
    parser.add_argument("--submission", type=Path)
    parser.add_argument("--controller-payload", type=Path)
    args = parser.parse_args()
    request = json.loads(args.request.read_text())
    authorization = json.loads(args.authorization.read_text())
    freeze = json.loads(args.freeze.read_text())
    preflight = (
        json.loads(args.controller_preflight.read_text()) if args.controller_preflight else None
    )
    submission = json.loads(args.submission.read_text()) if args.submission else None
    if any(x is not None for x in (preflight, submission, args.controller_payload)):
        if preflight is None or submission is None or args.controller_payload is None:
            parser.error("complete controller receipt/submission/payload required")
        from tinymath.eval.hf_prepare import validate_transfer_payload

        validate_transfer_payload(
            args.controller_payload, request, preflight, freeze, authorization, submission
        )
    run(
        request,
        authorization,
        args.model_snapshot,
        args.tokenizer_snapshot,
        args.out,
        freeze,
        preflight,
        submission,
    )


if __name__ == "__main__":
    main()
