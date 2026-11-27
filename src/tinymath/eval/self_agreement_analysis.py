"""Mechanical pre-registered self-agreement metrics; no inference or gate changes."""

import argparse
import json
from pathlib import Path

from tinymath.eval.engine_agreement import compare_rows, digest_json
from tinymath.eval.self_agreement import ARMS, token_hash
from tinymath.eval.stats import wilson_ci
from tinymath.eval.t26_triage import diagnostic_flexible, first_divergence
from tinymath.utils.io import read_jsonl, sha256_file

COMPARISONS = {"D_H": ("H0", "H1"), "D_V": ("V0", "V1"),
               "B_H": ("H0", "H2"), "B_V": ("V0", "V2"),
               "O_H": ("H0", "H3"), "O_V": ("V0", "V3"), "X": ("H0", "V0")}


def normalize_generated_ids(ids, eos_ids=(2,)):
    """Identical normalization for both engines: remove one terminal declared EOS.

    Never remove an internal token, padding token by identity, or fabricate an
    EOS. The raw ID arrays and the adapter's n_tokens remain untouched.
    """
    ids = tuple(ids)
    if any(type(token) is not int for token in ids):
        raise ValueError("Generated IDs must be Python ints")
    return ids[:-1] if ids and ids[-1] in eos_ids else ids


def aligned(plan, records):
    expected = {item["id"]: item for item in plan["items"]}
    by_id = {record["id"]: record for record in records}
    if len(records) != 100 or len(by_id) != 100 or set(by_id) != set(expected):
        raise ValueError("Require100 unique matching item IDs per arm")
    for key, record in by_id.items():
        if token_hash(record["input_token_ids"]) != expected[key]["token_ids_sha256"]:
            raise ValueError("Observed engine input IDs differ from pre-registered prompt")
        if record["input_token_ids_sha256"] != token_hash(record["input_token_ids"]):
            raise ValueError("Input token hash changed")
        if record["prompt_hash"] != expected[key]["prompt_sha256"]:
            raise ValueError("Prompt hash changed")
        if (record["generated_token_ids_sha256"] != token_hash(record["generated_token_ids"])
                or len(record["generated_token_ids"]) != record["n_output_tokens"]):
            raise ValueError("Output token IDs/hash/count differ")
    return [by_id[item["id"]] for item in plan["items"]]


def pair_metrics(plan, left, right):
    left, right = aligned(plan, left), aligned(plan, right)
    text_identical = sum(a["raw_output"] == b["raw_output"] for a, b in zip(left, right))
    char_positions, token_positions = {}, {}
    token_identical, flexible_both, flexible_agree = 0, 0, 0
    for a, b in zip(left, right):
        char = first_divergence(a["raw_output"], b["raw_output"])
        if char is not None:
            char_positions[a["id"]] = char
        aa = normalize_generated_ids(a["generated_token_ids"], plan["normalization_eos_ids"])
        bb = normalize_generated_ids(b["generated_token_ids"], plan["normalization_eos_ids"])
        token = first_divergence(aa, bb)
        token_identical += token is None
        if token is not None:
            token_positions[a["id"]] = token
        fa, _ = diagnostic_flexible(a["raw_output"])
        fb, _ = diagnostic_flexible(b["raw_output"])
        flexible_both += fa is not None and fb is not None
        flexible_agree += fa is not None and fb is not None and fa == fb
    primary = {
        "match_basis": "exact generated-token identity after one-terminal-EOS2 removal",
        "n": 100, "identical": token_identical, "rate": token_identical / 100,
        "wilson95": list(wilson_ci(token_identical, 100)),
        "raw_text": {"n": 100, "identical": text_identical, "rate": text_identical / 100,
                     "wilson95": list(wilson_ci(text_identical, 100))},
    }
    strict = compare_rows(plan["items"], left, right)
    secondary = {
        "diagnostic_only": True, "first_divergence_char": char_positions,
        "normalized_generated_token_identical": token_identical,
        "first_divergence_generated_token_after_normalization": token_positions,
        "truncations_left": sum(r["finish_reason"] == "length" for r in left),
        "truncations_right": sum(r["finish_reason"] == "length" for r in right),
        "flexible_both": flexible_both, "flexible_agree_over_all": flexible_agree,
        "strict_corrected_agree_over_all": strict["agreeing"],
        "strict_is_not_a_gate_attempt": True,
    }
    return primary, secondary


def decision_rules(metrics, *, gpu_names):
    if set(gpu_names) != {"hf", "vllm"} or any(
        not isinstance(name, str) or not name.strip() for name in gpu_names.values()
    ):
        raise ValueError("Require gpu_name from both session receipts")
    nondeterministic = [engine for engine, key in (("hf", "D_H"), ("vllm", "D_V"))
                        if metrics[key]["identical"] < 100]
    reason = None
    if nondeterministic:
        rule, reason = "R3", "replay-nondeterministic"
    elif (all(metrics[key]["identical"] >= 97 for key in ("B_H", "B_V", "O_H", "O_V"))
          and metrics["X"]["identical"] <= 93):
        if gpu_names["hf"] == gpu_names["vllm"]:
            rule = "R2"
        else:
            rule, reason = "R3", "hardware-confounded"
    elif any(metrics[a]["identical"] <= 93 and metrics[b]["identical"] <= 93
             for a, b in (("B_H", "B_V"), ("O_H", "O_V"))):
        rule = "R1"
    else:
        rule, reason = "R3", "inconclusive"
    return {"rule": rule, "reason": reason, "gpu_names": dict(gpu_names),
            "nondeterministic_engines": nondeterministic,
            "nondeterminism_message": "engine nondeterministic under same-process replay"
            if nondeterministic else None,
            "next": "inconclusive; escalate; any fp32 arm needs separate pre-registration"
            if rule == "R3" else "report diagnostic criterion; no gate or causal claim"}


def analyze(plan, runs, originals, *, session_receipts):
    if set(runs) != set(ARMS["hf"] + ARMS["vllm"]):
        raise ValueError("Exactly the eight frozen arms are permitted")
    primary, secondary = {}, {}
    for name, (a, b) in COMPARISONS.items():
        primary[name], secondary[name] = pair_metrics(plan, runs[a], runs[b])
    reproducibility = {}
    for arm, engine in (("H0", "hf"), ("V0", "vllm")):
        fresh = aligned(plan, runs[arm])
        old = originals[engine]
        if [r["id"] for r in fresh] != [r["id"] for r in old]:
            raise ValueError("Original reference IDs differ")
        if any(a["prompt_hash"] != b["prompt_hash"] for a, b in zip(fresh, old)):
            raise ValueError("Original reference prompt hashes differ")
        count = sum(a["raw_output"] == b["raw_output"] for a, b in zip(fresh, old))
        reproducibility[engine] = {"n": 100, "identical": count, "rate": count / 100,
                                  "wilson95": list(wilson_ci(count, 100))}
    return {"diagnostic_only": True, "primary": primary, "secondary": secondary,
            "secondary_original_text_reproducibility": reproducibility,
            "decision": decision_rules(
                primary, gpu_names={e: session_receipts[e].get("gpu_name")
                                    for e in ("hf", "vllm")}),
            "gate_state": "BL-0007 remains open; Gate A remains blocked"}


def load_session(plan, directory, engine, *, prereg_sha256, source_commit):
    directory = Path(directory)
    receipt = json.loads((directory / "receipt.json").read_text())
    if (receipt["status"], receipt["engine"], receipt["plan_sha256"],
        receipt["prereg_sha256"], receipt["source_commit"]) != (
            "complete", engine, digest_json(plan), prereg_sha256, source_commit):
        raise ValueError("Session receipt differs from frozen identity")
    if not isinstance(receipt.get("gpu_name"), str) or not receipt["gpu_name"].strip():
        raise ValueError("Require gpu_name in each session receipt")
    arms = ARMS[engine]
    if set(receipt["arms"]) != set(arms):
        raise ValueError("Session arm set differs")
    runs = {}
    for arm in arms:
        path = directory / f"{arm}.jsonl"
        if sha256_file(path) != receipt["arms"][arm]["sha256"]:
            raise ValueError("Private prediction file changed")
        records = list(read_jsonl(path))
        ids = [r["id"] for r in records]
        wanted = (plan["shuffled_ids"] if arm in plan["shuffled_arms"]
                  else [r["id"] for r in plan["items"]])
        if ids != wanted or ids != receipt["arms"][arm]["submitted_ids"]:
            raise ValueError("Submitted item order differs from frozen plan")
        if receipt["arms"][arm].get("outer_batch_size") != plan["arms"][arm]:
            raise ValueError("Recorded outer batch size differs from frozen plan")
        aligned(plan, records)
        runs[arm] = records
    return runs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorization", choices=["RESULTS_READY"], required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--prereg", type=Path, required=True)
    parser.add_argument("--prereg-sha256", required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--hf", type=Path, required=True)
    parser.add_argument("--vllm", type=Path, required=True)
    parser.add_argument("--original-hf", type=Path, required=True)
    parser.add_argument("--original-vllm", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if sha256_file(args.prereg) != args.prereg_sha256:
        raise PermissionError("Pre-registration bytes differ")
    plan = json.loads(args.plan.read_text())
    runs = {}
    for engine in ("hf", "vllm"):
        runs.update(load_session(
            plan, getattr(args, engine), engine,
            prereg_sha256=args.prereg_sha256, source_commit=args.source_commit,
        ))
    originals = {"hf": list(read_jsonl(args.original_hf)),
                 "vllm": list(read_jsonl(args.original_vllm))}
    for engine, records in originals.items():
        expected = plan["original_prediction_sha256"][engine]
        if sha256_file(getattr(args, "original_" + engine)) != expected:
            raise ValueError("Original prediction hash differs")
    receipts = {e: json.loads((getattr(args, e) / "receipt.json").read_text())
                for e in ("hf", "vllm")}
    report = analyze(plan, runs, originals, session_receipts=receipts)
    report["private_predictions_sha256"] = {
        arm: sha256_file((args.hf if arm.startswith("H") else args.vllm) / f"{arm}.jsonl")
        for arm in runs}
    with args.out.open("x") as stream:
        json.dump(report, stream, sort_keys=True, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
