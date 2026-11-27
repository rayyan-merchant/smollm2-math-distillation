"""Inactive-until-approved canonical Gate A runner; no GPU or final-test execution."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from tinymath.eval.canonical_hf import (
    ROOT,
    SETTINGS,
    digest,
    file_hash,
    replay_analysis,
    validate_request,
    verify_files,
    verify_transcript,
)
from tinymath.eval.format_pilot import CANDIDATE, render_pair
from tinymath.eval.hf_recovery import reference_metrics
from tinymath.eval.prompts import ZERO_SHOT
from tinymath.eval.scorer import gsm8k_gold
from tinymath.eval.scoring_policy import (
    EXPERIMENTAL,
    LEGACY,
    score_with_policy,
    verify_scoring_bindings,
)
from tinymath.utils.config import load_yaml


def validate_policy(config: dict, *, require_active=False) -> None:
    if config.get("protocol") != "tinymath-hf-canonical-v1" or config.get("engine") != "hf":
        raise ValueError("canonical HF protocol required")
    if config.get("templates") != {"original-v1": ZERO_SHOT, "natural-language-r3": CANDIDATE}:
        raise ValueError("versioned prompt differs from reviewed original/revision 3")
    if config.get("system") != "default":
        raise ValueError("system A retained pending separate D19")
    if require_active and (
        config.get("status") != "APPROVED"
        or config.get("prompt_version") not in config["templates"]
        or config.get("scorer_version") not in {LEGACY, EXPERIMENTAL}
        or not all(config.get("approvals", {}).get(p) for p in ("rija", "rayyan"))
        or not all(config.get("decisions", {}).get(d) for d in ("D20", "D21"))
    ):
        raise PermissionError("actual joint D20/D21 policy approvals required")


def bound_run(request: dict, receipt: dict, predictions: Path) -> list[dict]:
    validate_request(request)
    verify_scoring_bindings(request["bindings"])
    if (
        request["kind"] != "replay"
        or receipt.get("status") != "COMPLETE_NOT_GATE_ACCEPTANCE"
        or receipt.get("request_sha256") != digest(request)
        or receipt.get("bindings") != request["bindings"]
        or receipt.get("source_commit") != request["bindings"]["source_commit"]
        or receipt.get("predictions_sha256") != file_hash(predictions)
        or receipt.get("versions")
        != {p: SETTINGS[p] for p in ("torch", "transformers", "tokenizers", "numpy")}
    ):
        raise ValueError("incomplete or mismatched canonical receipt")
    runtime = receipt.get("runtime", [])
    if len(runtime) != 1:
        raise ValueError("one initialized canonical runtime required")
    actual = runtime[0]
    expected = {
        "gpu_name": "Tesla T4",
        "gpu_capability": [7, 5],
        "cuda": SETTINGS["cuda"],
        "python": SETTINGS["python"],
        "dtype": "torch.float16",
        "attention": "eager",
        "padding_side": "left",
        "pad_token_id": 2,
        "tokenizer_eos_token_id": 2,
        "driver_version": request["bindings"]["driver_version"],
        "tf32_matmul": False,
        "cudnn_benchmark": False,
        "deterministic_algorithms": False,
    }
    if any(actual.get(k) != v for k, v in expected.items()) or not actual.get("model_class"):
        raise ValueError("actual runtime differs from canonical protocol")
    if set(actual.get("parameter_dtype_counts", {})) != {"torch.float16"}:
        raise ValueError("actual parameter precision missing or mixed")
    rows = [json.loads(line) for line in predictions.read_text().splitlines() if line.strip()]
    # Shared transcript validation rejects absent/disabled/non-dynamic actual
    # cache captures independently of the requested generation configuration.
    verify_transcript(request, rows)
    generation = {
        "do_sample": False,
        "num_beams": 1,
        "num_return_sequences": 1,
        "max_new_tokens": 512,
        "min_new_tokens": 0,
        "eos_token_id": 2,
        "pad_token_id": 2,
        "use_cache": True,
        "cache_implementation": "dynamic",
        "disable_compile": True,
        "repetition_penalty": 1.0,
        "no_repeat_ngram_size": 0,
        "forced_eos_token_id": None,
        "forced_bos_token_id": None,
        "suppress_tokens": None,
        "begin_suppress_tokens": None,
        "stop_strings": None,
    }
    for row in rows:
        effective = row["effective_generation"]
        resolved = effective.get("generation_config", {})
        if (
            not generation.keys() <= resolved.keys()
            or any(resolved[k] != v for k, v in generation.items())
            or not all(
                k in effective for k in ("logits_processor", "stopping_criteria", "model_kwargs")
            )
        ):
            raise ValueError("actual resolved decoding capture differs or is incomplete")
    return rows


def mutate_digit(answer: str) -> str:
    """Predeclared existing mutation rule: change first nonzero digit, else first digit."""
    index = next((i for i, c in enumerate(answer) if c in "123456789"), None)
    if index is None:
        index = next(i for i, c in enumerate(answer) if c.isdigit())
    return answer[:index] + ("1" if answer[index] != "1" else "2") + answer[index + 1 :]


def validation_acceptance(rows: list[dict], policy: str) -> dict:
    from tinymath.data.gsm8k_convert import convert_solution

    if len(rows) != 500 or len({r["id"] for r in rows}) != 500:
        raise ValueError("entire locked 500-item validation required")
    gold_correct = mutated_correct = 0
    for row in rows:
        gold = gsm8k_gold("#### " + row["gold_answer"])
        source = row["solution"].rstrip() + "\n#### " + gold
        gold_correct += score_with_policy(
            convert_solution(source), gold, "stop", policy=policy
        ).correct
        mutated_correct += score_with_policy(
            r"\boxed{" + mutate_digit(gold) + "}", gold, "stop", policy=policy
        ).correct
    return {
        "n": 500,
        "gold_correct": gold_correct,
        "mutations_correct": mutated_correct,
        "passed": gold_correct == 500 and mutated_correct == 0,
        "converter_sha256": file_hash(ROOT / "src/tinymath/data/gsm8k_convert.py"),
    }


def native_inputs(request: dict, validation: list[dict], tokenizer, prompt_version: str) -> None:
    questions = {r["id"]: r["question"] for r in validation}
    for item in request["items"]:
        if item["id"] not in questions:
            raise ValueError("qualification question outside locked validation")
        expected = render_pair(tokenizer, questions[item["id"]])[
            "control" if prompt_version == "original-v1" else "candidate"
        ]
        if item["selected"] != expected:
            raise ValueError("versioned native prompt/tokenization differs")


def extraction_applicable(config: dict, evidence: dict, request: dict, receipt_sha: str) -> bool:
    if config["scorer_version"] == LEGACY:
        return bool(
            evidence.get("scope") == "NO_NEW_GRAMMAR"
            and all(evidence.get("approvals", {}).get(p) for p in ("rija", "rayyan"))
            and evidence.get("scorer_sha256") == file_hash(ROOT / "src/tinymath/eval/scorer.py")
        )
    return bool(
        evidence.get("review_evidence_qualifies") is True
        and evidence.get("confirmation_request_sha256") == digest(request)
        and evidence.get("confirmation_receipt_sha256") == receipt_sha
        and evidence.get("criteria_sha256") == request["bindings"]["criteria_sha256"]
        and evidence.get("extractor_sha256")
        == file_hash(ROOT / "src/tinymath/eval/experimental_extraction.py")
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--tokenizer-snapshot", type=Path, required=True)
    parser.add_argument("--extraction-review", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    # The live graph/BL-0007 cannot be bypassed with a draft config or fabricated flags.
    subprocess.run([sys.executable, str(ROOT / "scripts/coord/check_ready.py"), "T2.7"], check=True)
    config = load_yaml(args.config)
    validate_policy(config, require_active=True)
    request = json.loads(args.request.read_text())
    if (
        request["bindings"]["prompt_version"] != config["prompt_version"]
        or request["bindings"]["scorer_version"] != config["scorer_version"]
    ):
        raise ValueError("D21 policy differs from frozen generation")
    receipt_path = args.run / "receipt.json"
    receipt = json.loads(receipt_path.read_text())
    rows = bound_run(request, receipt, args.run / "predictions.jsonl")
    if file_hash(ROOT / "data/splits/gsm8k_val.jsonl") != request["bindings"]["validation_sha256"]:
        raise ValueError("locked validation differs")
    from tinymath.data.loaders import load_split

    validation = load_split("gsm8k_val")
    verify_files(args.tokenizer_snapshot, request["bindings"]["tokenizer_files"])
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        args.tokenizer_snapshot, local_files_only=True, trust_remote_code=False
    )
    native_inputs(request, validation, tokenizer, config["prompt_version"])
    gold = validation_acceptance(validation, config["scorer_version"])
    replay = replay_analysis(rows)
    human_path = args.extraction_review
    human = json.loads(human_path.read_text())
    applicable = extraction_applicable(config, human, request, file_hash(receipt_path))
    # Execute CPU acceptance checks now; an earlier test-count string is not gate evidence.
    env = dict(os.environ, TINYMATH_SCORER_ACCEPTANCE="1", TINYMATH_PROMPT_TOKENIZER_CHECK="1")
    command = [
        sys.executable,
        "-m",
        "pytest",
        "tests/test_scorer.py",
        "tests/test_prompts.py",
        "tests/test_evaluator.py",
        "tests/test_no_test_access.py",
        "-q",
    ]
    tests = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True)
    reference = {r["id"]: r for r in rows if r["variant"] == "reference"}
    references = {r["id"]: r["gold_answer"] for r in validation}
    scores = [
        score_with_policy(
            r["raw_output"], references[i], r["finish_reason"], policy=config["scorer_version"]
        )
        for i, r in reference.items()
    ]
    checks = {
        "validation_gold_and_mutations": gold["passed"],
        "fresh_fixed_condition_replay": replay["fixed_condition_replay_passed"],
        "human_extraction_applicability": applicable,
        "current_cpu_acceptance": tests.returncode == 0,
        "native_prompt_and_provenance": True,
        "aligned_reference_metrics": len(scores) == 100,
    }
    report = {
        "protocol": config["protocol"],
        "passed": all(checks.values()),
        "checks": checks,
        "request_sha256": digest(request),
        "receipt_sha256": file_hash(receipt_path),
        "config_sha256": file_hash(args.config),
        "human_review_sha256": file_hash(human_path),
        "scorer_version": config["scorer_version"],
        "prompt_version": config["prompt_version"],
        "source_files": request["bindings"]["source_files"],
        "gold_acceptance": gold,
        "replay": replay,
        "tests": {
            "command": command,
            "exit_code": tests.returncode,
            "stdout": tests.stdout,
            "stderr": tests.stderr,
        },
        "reference_metrics": {
            "n": len(scores),
            "correct": sum(s.correct for s in scores),
            "format_failures": sum(s.format_failure for s in scores),
            "truncations": sum(s.truncated for s in scores),
        },
        "per_arm_policy_metrics": reference_metrics(rows, {i: references[i] for i in reference}),
        "human_signature_required": True,
        "handoff_published": False,
    }
    with args.out.open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
