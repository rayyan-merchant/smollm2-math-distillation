"""T2.8 adapter to the existing controller architecture and qualified HF decoder.

No provider submission API exists here. Live execution needs a clean adopted
source, official controller checks, and separately traceable FREEZE and LAUNCH.
"""

import argparse
import importlib.metadata
import json
import math
import os
import platform
import re
import subprocess
import time
from pathlib import Path

from tinymath.eval import baseline_prepare as prep
from tinymath.eval import baselines as b
from tinymath.eval import canonical_hf as core
from tinymath.eval import hf_prepare as controller
from tinymath.eval.scoring_policy import verify_scoring_bindings
from tinymath.utils.io import atomic_write_text
from tinymath.utils.runlog import RunLog

BINDINGS = {"source_commit", "source_files", "snapshot_files", "snapshot_receipt_sha256",
            "exposure_inventory_sha256", "split_manifest_sha256", "fewshot_ids_sha256",
            "scoring_versions", "validation_sha256", "generation_source_sha256", "driver_version",
            "runtime_environment"}
CHECKS = [("check_ready.py", ["T2.8"]), *(('handoff.py', ['verify', h])
          for h in ("HO-04", "HO-06", "HO-07"))]


def validate_bindings(request):
    b.validate_request(request)
    bindings = request["bindings"]
    if (set(bindings) != BINDINGS
            or not re.fullmatch(r"[a-f0-9]{40}", bindings["source_commit"])
            or set(bindings["source_files"]) != set(prep.SOURCES)
            or set(bindings["snapshot_files"]) != prep.SNAPSHOT_FILES
            or set(bindings["scoring_versions"]) != {"math-verify", "sympy", "numpy"}
            or not isinstance(bindings["driver_version"], str) or not bindings["driver_version"]
            or bindings["runtime_environment"] != {
                "CUDA_VISIBLE_DEVICES": "0", "PYTHONHASHSEED": None,
                "CUBLAS_WORKSPACE_CONFIG": None, "CUDA_LAUNCH_BLOCKING": None,
                "NVIDIA_TF32_OVERRIDE": None}):
        raise ValueError("complete allowlisted baseline provenance required")
    hashes = [*bindings["source_files"].values(), *bindings["snapshot_files"].values(), *(
        bindings[k] for k in BINDINGS - {"source_commit", "source_files", "snapshot_files",
                                       "scoring_versions", "driver_version",
                                       "runtime_environment"})]
    if any(not isinstance(h, str) or not re.fullmatch(r"[a-f0-9]{64}", h) for h in hashes):
        raise ValueError("complete SHA256 provenance required")


def _git(root, *arguments):
    return subprocess.check_output(["git", *arguments], cwd=root, text=True, timeout=120).strip()


def preflight(request, run_id, root=core.ROOT):
    """Actual official checks on clean current main, before FREEZE or submission."""
    validate_bindings(request)
    if not isinstance(run_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", run_id):
        raise ValueError("one safe run name required")
    before = controller.coordination_snapshot(root)
    evidence = prep.guard_preparation(root)
    if (evidence["development_tree_dirty"]
            or evidence["source_commit"] != request["bindings"]["source_commit"]
            or evidence["source_commit"] != _git(root, "rev-parse", "origin/main")):
        raise ValueError("clean current adopted main required for final controller preflight")
    core.verify_files(root, request["bindings"]["source_files"])
    after = controller.coordination_snapshot(root)
    if before != after or _git(root, "status", "--porcelain"):
        raise ValueError("coordination/source changed during baseline preflight")
    return {"boundary": controller.CONTROLLER_BOUNDARY, "task": "T2.8", "run_id": run_id,
            "request_sha256": core.digest(request), "evidence": evidence,
            "coordination": after}


def validate_preflight(request, receipt):
    """Offline receipt binding. Analysis does not rerun historical readiness."""
    validate_bindings(request)
    if (set(receipt) != {"boundary", "task", "run_id", "request_sha256", "evidence",
                         "coordination"}
            or receipt["boundary"] != controller.CONTROLLER_BOUNDARY
            or receipt["task"] != "T2.8" or receipt["request_sha256"] != core.digest(request)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", receipt["run_id"])):
        raise ValueError("exact baseline controller/task/request/run required")
    evidence = receipt["evidence"]
    if (set(evidence) != {"source_commit", "development_tree_dirty", "checks"}
            or evidence["development_tree_dirty"] is not False
            or evidence["source_commit"] != request["bindings"]["source_commit"]
            or len(evidence["checks"]) != len(CHECKS)):
        raise ValueError("actual clean baseline controller checks required")
    for record, (script, arguments) in zip(evidence["checks"], CHECKS):
        if (set(record) != {"script", "arguments", "returncode", "stdout_sha256"}
                or record["script"] != script or record["arguments"] != arguments
                or type(record["returncode"]) is not int or record["returncode"] != 0
                or not re.fullmatch(r"[a-f0-9]{64}", record["stdout_sha256"])):
            raise ValueError("successful exact official T2.8 checks required")


def validate_approvals(request, receipt, freeze, launch):
    validate_preflight(request, receipt)
    controller.validate_controller_approvals(request, receipt, freeze, launch)
    resources = freeze["resource_review"]
    reserve = b.LIMITS["provider_seconds"] * resources["charged_multiplier"]
    if (resources["remaining_chain_reservation_seconds"] < reserve
            or resources["available_quota_seconds"] < reserve):
        raise PermissionError("baseline provider cap and remaining chain must be reserved")
    freeze_fields = {"status", "request_sha256", "approvals", "resource_review",
                     "controller_boundary", "controller_preflight_sha256", "run_id",
                     "human_authorizations"}
    launch_fields = {"stage", "request_sha256", "freeze_sha256", "approvals",
                     "controller_boundary", "controller_preflight_sha256", "run_id",
                     "human_authorizations"}
    resource_fields = {"approved", "actual_accounting_confirmed", "whole_chain_plan_sha256",
                       "available_quota_seconds", "remaining_chain_reservation_seconds",
                       "charged_multiplier"}
    if (set(freeze) - freeze_fields or set(launch) != launch_fields
            or set(resources) != resource_fields):
        raise ValueError("unexpected authorization metadata; no gold/data fields allowed")


def prepare_submission(request, receipt, freeze, launch, root=core.ROOT):
    validate_approvals(request, receipt, freeze, launch)
    if preflight(request, receipt["run_id"], root) != receipt:
        raise ValueError("baseline evidence changed since FREEZE")
    now = time.time()
    return {"boundary": controller.CONTROLLER_BOUNDARY, "run_id": receipt["run_id"],
            "request_sha256": core.digest(request), "preflight_sha256": core.digest(receipt),
            "freeze_sha256": core.digest(freeze), "launch_sha256": core.digest(launch),
            "issued_at": now, "submit_before": now + controller.SUBMIT_WINDOW_SECONDS,
            "worker_start_before": now + controller.QUEUE_WINDOW_SECONDS}


def validate_payload(payload):
    """Strict flat five-JSON payload; duplicate keys, symlinks and extra files fail."""
    payload = Path(payload)
    names = {"request", "preflight", "freeze", "launch", "submission"}
    if (payload.is_symlink() or not payload.is_dir()
            or {p.name for p in payload.iterdir()} != {n + ".json" for n in names}):
        raise ValueError("exact flat five-file baseline payload required")

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON field forbidden")
            result[key] = value
        return result

    records = {}
    for name in names:
        path = payload / (name + ".json")
        if path.is_symlink() or not path.is_file():
            raise ValueError("plain baseline payload files required")
        records[name] = json.loads(path.read_text(), object_pairs_hook=unique)
    validate_approvals(*(records[n] for n in ("request", "preflight", "freeze", "launch")))
    return records


def run(payload, snapshot, out):
    """Bound worker. Every stage/source/runtime check precedes model construction."""
    started_at = time.time()
    records = validate_payload(payload)
    request, receipt, freeze, launch, submission = (records[n] for n in (
        "request", "preflight", "freeze", "launch", "submission"))
    bindings = request["bindings"]
    controller.validate_submission(request, receipt, freeze, launch, submission, now=started_at)
    if (receipt["coordination"] != controller.coordination_snapshot(core.ROOT)
            or _git(core.ROOT, "rev-parse", "HEAD") != bindings["source_commit"]
            or _git(core.ROOT, "status", "--porcelain")):
        raise ValueError("frozen clean source and complete coordination snapshot required")
    core.verify_files(core.ROOT, bindings["source_files"])
    if {k: os.environ.get(k) for k in bindings["runtime_environment"]} != bindings[
            "runtime_environment"]:
        raise ValueError("actual worker environment differs from qualified CUDA0 settings")
    if platform.python_version() != core.SETTINGS["python"]:
        raise ValueError("installed Python differs from canonical HF protocol")
    versions = {p: importlib.metadata.version(p)
                for p in ("torch", "transformers", "tokenizers", "numpy")}
    if any(v != core.SETTINGS[p] for p, v in versions.items()):
        raise ValueError("installed HF runtime differs")
    dist = importlib.metadata.distribution("transformers")
    if core.file_hash(dist.locate_file("transformers/generation/utils.py")) != bindings[
            "generation_source_sha256"]:
        raise ValueError("installed HF generation source differs")
    snapshot, out = Path(snapshot), Path(out)
    core.verify_files(snapshot, bindings["snapshot_files"])
    if {p.name for p in snapshot.iterdir() if p.is_file()} != prep.SNAPSHOT_FILES:
        raise ValueError("unbound snapshot files forbidden")
    if (out.exists() or out.resolve().is_relative_to(core.ROOT)
            or out.name != receipt["run_id"]):
        raise ValueError("fresh private directory retaining approved run name required")
    runtime = []

    def capture(observed):
        if observed["driver_version"] != bindings["driver_version"]:
            raise ValueError("actual GPU driver differs")
        runtime.append(observed)

    out.mkdir(parents=True, exist_ok=False)
    try:
        with (out / "predictions.partial.jsonl").open("x") as stream:
            def persist(row):
                stream.write(json.dumps(row) + "\n")
                stream.flush()

            _, worker = b.collect(request, lambda r: core.make_hf(r, snapshot, snapshot, capture),
                                  on_record=persist)
        (out / "predictions.partial.jsonl").rename(out / "predictions.jsonl")
        worker.update(status="COMPLETE_NOT_BASELINE_ACCEPTANCE", protocol=b.PROTOCOL,
                      request_sha256=core.digest(request), source_commit=bindings["source_commit"],
                      bindings=bindings, runtime=runtime, versions=versions,
                      worker_started_at=started_at, run_id=receipt["run_id"],
                      controller_preflight_sha256=core.digest(receipt),
                      freeze_sha256=core.digest(freeze), authorization_sha256=core.digest(launch),
                      submission_sha256=core.digest(submission),
                      predictions_sha256=core.file_hash(out / "predictions.jsonl"),
                      provider_charged_quota_seconds=None)
        atomic_write_text(out / "receipt.json", json.dumps(worker, indent=2) + "\n")
    except Exception as error:
        atomic_write_text(out / "failure.json", json.dumps({"status": "FAILED_NO_AUTO_RETRY",
                          "error_type": type(error).__name__, "request_sha256": core.digest(request)
                          }) + "\n")
        raise


def verify_worker(records, worker, predictions):
    """Verify authorization and returned evidence before opening any local gold."""
    request, receipt, freeze, launch, submission = (records[n] for n in (
        "request", "preflight", "freeze", "launch", "submission"))
    validate_approvals(request, receipt, freeze, launch)
    expected = {"status": "COMPLETE_NOT_BASELINE_ACCEPTANCE", "protocol": b.PROTOCOL,
                "request_sha256": core.digest(request), "bindings": request["bindings"],
                "source_commit": request["bindings"]["source_commit"],
                "run_id": receipt["run_id"], "controller_preflight_sha256": core.digest(receipt),
                "freeze_sha256": core.digest(freeze), "authorization_sha256": core.digest(launch),
                "submission_sha256": core.digest(submission), "n": 2400, "calls": 600,
                "model_constructions": 1, "seed_resets": 601,
                "versions": {p: core.SETTINGS[p] for p in (
                    "torch", "transformers", "tokenizers", "numpy")},
                "predictions_sha256": core.file_hash(predictions)}
    if any(worker.get(k) != v for k, v in expected.items()):
        raise ValueError("returned baseline worker/controller evidence differs")
    if (type(worker.get("worker_started_at")) not in (int, float)
            or any(type(worker.get(k)) is not int for k in (
                "n", "calls", "model_constructions", "seed_resets"))):
        raise ValueError("actual worker start and integer counters required")
    controller.validate_submission(request, receipt, freeze, launch, submission,
                                   now=worker["worker_started_at"])
    runtime = worker.get("runtime")
    if not isinstance(runtime, list) or len(runtime) != 1:
        raise ValueError("one actual model/runtime capture required")
    actual = runtime[0]
    required = {"gpu_name": "Tesla T4", "gpu_capability": [7, 5], "cuda": core.SETTINGS["cuda"],
                "python": core.SETTINGS["python"], "dtype": "torch.float16", "attention": "eager",
                "padding_side": "left", "pad_token_id": 2, "tokenizer_eos_token_id": 2,
                "driver_version": request["bindings"]["driver_version"], "tf32_matmul": False,
                "cudnn_benchmark": False, "deterministic_algorithms": False,
                "environment": request["bindings"]["runtime_environment"],
                "cache_policy": "fresh dynamic cache per generate; no past_key_values supplied"}
    if (core.digest({k: actual.get(k) for k in required}) != core.digest(required)
            or not actual.get("model_class")
            or set(actual.get("parameter_dtype_counts", {})) != {"torch.float16"}
            or type(actual["parameter_dtype_counts"]["torch.float16"]) is not int
            or actual["parameter_dtype_counts"]["torch.float16"] <= 0):
        raise ValueError("actual baseline runtime capture differs")
    duration = worker.get("worker_seconds")
    if (type(duration) not in (float, int) or not math.isfinite(duration)
            or not 0 < duration < b.LIMITS["worker_seconds"]):
        raise ValueError("actual bounded worker duration required")
    rows = [json.loads(line) for line in Path(predictions).read_text().splitlines() if line]
    replay = b.verify_rows(request, rows)
    if worker.get("qualifications") != replay:
        raise ValueError("worker qualification receipt differs from actual transcript")
    return rows


def analyze(payload, run_dir, out):
    """Local-only scoring after strict evidence verification; no automatic publication."""
    records = validate_payload(payload)
    request = records["request"]
    run_dir, out = Path(run_dir), Path(out)
    worker = json.loads((run_dir / "receipt.json").read_text())
    rows = verify_worker(records, worker, run_dir / "predictions.jsonl")
    prep.guard_preparation()
    verify_scoring_bindings(request["bindings"])
    core.verify_files(core.ROOT, request["bindings"]["source_files"])
    if core.file_hash(core.ROOT / "data/splits/gsm8k_val.jsonl") != request["bindings"][
            "validation_sha256"]:
        raise ValueError("locked validation hash differs")
    from tinymath.data.loaders import load_split

    gold = {r["id"]: r["gold_answer"] for r in load_split("gsm8k_val")}
    report = b.summarize(request, rows, gold)
    report["shared_job"] = {"run_id": worker["run_id"], "wall_time_s": worker["worker_seconds"],
                            "provider_charged_quota_seconds": None,
                            "note": "Provider quota delta requires separate backend evidence."}
    b.write_tables(report, out)
    # Each scientific condition gets its own RunLog; charge/time is shared once,
    # not assigned four times or invented from an unmeasured per-arm duration.
    revisions = prep.load_yaml(core.ROOT / "configs/revisions.yaml")
    for arm in b.ARMS:
        RunLog(config_id=arm, run_id=f"{worker['run_id']}_{arm}", seed=0,
               git_commit=worker["source_commit"], library_versions=worker["versions"],
               model_revisions={"student": core.REVISION},
               dataset_revisions={"gsm8k": revisions["datasets"]["gsm8k"]["sha"]},
               data_manifest_hash=request["bindings"]["split_manifest_sha256"],
               source_sample_count=500,
               unique_problem_count=500, batch_size=4, max_length=512, gpu_type="Tesla T4",
               validation_metrics=[{**report["metrics"][arm], "shared_job_id": worker["run_id"]}],
               output_dir=str(out.resolve())).write(out)
    return out / "summary.json"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    p = sub.add_parser("preflight")
    p.add_argument("--request", type=Path, required=True)
    p.add_argument("--run-id", required=True)
    p.add_argument("--out", type=Path, required=True)
    for name in ("prepare-submission", "check-submission", "worker", "analyze"):
        p = sub.add_parser(name)
        p.add_argument("--payload", type=Path, required=True)
        if name == "worker":
            p.add_argument("--snapshot", type=Path, required=True)
        if name == "analyze":
            p.add_argument("--run", type=Path, required=True)
        if name in {"worker", "analyze"}:
            p.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.operation == "preflight":
        if args.out.exists():
            raise ValueError("never overwrite a controller preflight")
        receipt = preflight(json.loads(args.request.read_text()), args.run_id)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x") as stream:
            json.dump(receipt, stream, indent=2)
        print(args.out)
    elif args.operation == "prepare-submission":
        names = ("request", "preflight", "freeze", "launch")
        if (args.payload.is_symlink() or not args.payload.is_dir()
                or {p.name for p in args.payload.iterdir()} != {n + ".json" for n in names}
                or any(p.is_symlink() or not p.is_file() for p in args.payload.iterdir())):
            raise ValueError("exact four plain approval files required before submission marker")
        records = [json.loads((args.payload / (n + ".json")).read_text()) for n in names]
        submission = prepare_submission(*records)
        with (args.payload / "submission.json").open("x") as stream:
            json.dump(submission, stream, indent=2)
        validate_payload(args.payload)
        print(args.payload / "submission.json")
    elif args.operation == "check-submission":
        records = validate_payload(args.payload)
        controller.validate_submission(*(records[n] for n in (
            "request", "preflight", "freeze", "launch", "submission")), for_submission=True)
        if preflight(records["request"], records["preflight"]["run_id"]) != records["preflight"]:
            raise ValueError("coordination changed after submission preparation")
        print("VERIFIED_FOR_ONE_NAMED_SUBMISSION; no provider API called")
    elif args.operation == "worker":
        run(args.payload, args.snapshot, args.out)
        print(args.out / "receipt.json")
    else:
        print(analyze(args.payload, args.run, args.out))


if __name__ == "__main__":
    main()
