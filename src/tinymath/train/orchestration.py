"""T4.7 CPU fixture orchestration; no model, dataset or training backend imports.

Pure callbacks below are explicitly synthetic. Production entrypoints use the
original parent checks and require separate bound LAUNCH authority before an
operation can perform real I/O. Synthetic completion never completes a parent.
"""

import argparse
import json
import math
import re
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

from tinymath.utils.config import stage_leads_valid
from tinymath.train.sft import DEFAULTS, VARIANTS
from tinymath.utils.config import config_hash
from tinymath.utils.io import atomic_write_text, sha256_file

ROOT = Path(__file__).resolve().parents[3]
FIXTURE_SCOPE = "synthetic-training-preparation-v1"
TASKS = {"pilot": "T4.2", "selection": "T4.3", "seeds": "T4.4"}
BINDING_KEYS = ("source_commit", "pool_sha256", "config_sha256", "policy_sha256", "snapshot_sha256")


def _finite(value, name, *, low=0, high=None):
    if (type(value) not in (int, float) or not math.isfinite(value)
            or value < low or (high is not None and value > high)):
        raise ValueError(f"invalid {name}")
    return value


def fixture_plan(variant, bindings):
    if variant not in VARIANTS or set(bindings) != set(BINDING_KEYS):
        raise ValueError("known variant and complete provenance bindings required")
    for key, value in bindings.items():
        size = 40 if key == "source_commit" else 64
        if not isinstance(value, str) or not re.fullmatch(f"[a-f0-9]{{{size}}}", value):
            raise ValueError(f"invalid {key}")
    if bindings["config_sha256"] != config_hash(DEFAULTS):
        raise ValueError("fixed D6 configuration hash differs")
    return {"scope": FIXTURE_SCOPE, "variant": variant, "bindings": dict(bindings),
            "learning_rate": 2e-5, "epochs": 2, "seed": 0, "selection_mode": "fixed_lr"}


def _validate_plan(plan):
    expected = fixture_plan(plan.get("variant"), plan.get("bindings", {}))
    if config_hash(plan) != config_hash(expected):
        raise ValueError("fixture plan differs from adopted fixed-LR/common-seed policy")


def _write(path, value):
    atomic_write_text(path, json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def _checkpoint(value, plan, epoch, run_id):
    if (not isinstance(value, dict) or type(value.get("epoch")) is not int
            or value.get("epoch") != epoch
            or value.get("run_id") != run_id or value.get("plan_sha256") != config_hash(plan)
            or not re.fullmatch(r"[a-f0-9]{64}", value.get("checkpoint_sha256", ""))):
        raise ValueError("checkpoint lacks exact epoch/run/plan/hash provenance")
    return value


@contextmanager
def _exclusive(path):
    marker = Path(str(path) + ".lock")
    marker.parent.mkdir(parents=True, exist_ok=True)
    with marker.open("x") as stream:
        stream.write("synthetic fixture operation in progress\n")
    try:
        yield
    finally:
        marker.unlink()


def select_epochs(plan, output, train_epoch, evaluate_checkpoint, *, recover=None):
    """Exactly two mock epochs; reuse trained checkpoints and completed scores.

    An exception during training is ambiguous. A restart cannot call the trainer
    again unless an explicit recovery callback returns that attempt's checkpoint.
    Evaluation failure retains the trained checkpoint for a safe resumed score.
    """
    _validate_plan(plan)
    with _exclusive(output):
        return _select_epochs(plan, output, train_epoch, evaluate_checkpoint, recover=recover)


def _select_epochs(plan, output, train_epoch, evaluate_checkpoint, *, recover=None):
    output = Path(output)
    plan_sha = config_hash(plan)
    if output.exists():
        journal = json.loads(output.read_text())
        if journal.get("plan_sha256") != plan_sha or journal.get("scope") != FIXTURE_SCOPE:
            raise ValueError("resume identity differs; preserve prior run")
    else:
        journal = {"scope": FIXTURE_SCOPE, "plan_sha256": plan_sha, "epochs": {}}
    previous = None
    for epoch in (1, 2):
        key = str(epoch)
        run_id = f"synthetic-{plan['variant']}-s0-e{epoch}-{plan_sha[:12]}"
        item = journal["epochs"].get(key)
        if item is None:
            item = {"status": "TRAINING_STARTED", "run_id": run_id}
            journal["epochs"][key] = item
            _write(output, journal)
            checkpoint = train_epoch(plan, epoch, run_id, previous)
        elif item["status"] == "TRAINING_STARTED":
            if recover is None:
                raise RuntimeError("ambiguous prior trainer call; recover before resubmission")
            checkpoint = recover(run_id)
        else:
            checkpoint = item["checkpoint"]
        checkpoint = _checkpoint(checkpoint, plan, epoch, run_id)
        if item["status"] == "TRAINING_STARTED":
            item.update(status="TRAINED", checkpoint=checkpoint)
            _write(output, journal)
        if item["status"] == "TRAINED":
            score = evaluate_checkpoint(checkpoint)
            _finite(score, "validation accuracy", high=1)
            item.update(status="EVALUATED", validation_accuracy=score)
            _write(output, journal)
        elif item["status"] != "EVALUATED":
            raise ValueError("unknown journal phase")
        _finite(item["validation_accuracy"], "saved validation accuracy", high=1)
        previous = checkpoint
    chosen = min((1, 2), key=lambda e: (-journal["epochs"][str(e)]["validation_accuracy"], e))
    result = {"scope": FIXTURE_SCOPE, "selection_mode": "fixed_lr", "plan": plan,
              "selected_epoch": chosen, "seed": 0,
              "validation_accuracy": journal["epochs"][str(chosen)]["validation_accuracy"],
              "checkpoint": journal["epochs"][str(chosen)]["checkpoint"],
              "epoch_results": journal["epochs"], "production_acceptance": False}
    journal["result"] = result
    _write(output, journal)
    return result


def _validate_selection(result):
    _validate_plan(result["plan"])
    if (result.get("scope") != FIXTURE_SCOPE or type(result.get("seed")) is not int
            or result["seed"] != 0 or set(result.get("epoch_results", {})) != {"1", "2"}):
        raise ValueError("complete synthetic two-epoch seed0 result required")
    for epoch in (1, 2):
        row = result["epoch_results"][str(epoch)]
        if row.get("status") != "EVALUATED":
            raise ValueError("every epoch must have a saved validation result")
        _finite(row["validation_accuracy"], "saved validation accuracy", high=1)
        _checkpoint(row["checkpoint"], result["plan"], epoch, row["run_id"])
    selected = min((1, 2), key=lambda e: (
        -result["epoch_results"][str(e)]["validation_accuracy"], e,
    ))
    row = result["epoch_results"][str(selected)]
    if (result.get("selected_epoch") != selected or result.get("checkpoint") != row["checkpoint"]
            or result.get("validation_accuracy") != row["validation_accuracy"]):
        raise ValueError("selected epoch/checkpoint/score differs from saved evidence")


def common_seed_summary(results):
    """Require all five configs and identical seed0 support; implement D15 ties."""
    if set(results) != set(VARIANTS):
        raise ValueError("all five trained configurations required")
    provenance = set()
    records = {}
    for variant in VARIANTS:
        per_seed = results[variant]
        if set(per_seed) != {0} or any(type(key) is not int for key in per_seed):
            raise ValueError("only common seed0 is adopted; seed1 requires separate review")
        result = per_seed[0]
        _validate_selection(result)
        plan = result["plan"]
        _validate_plan(plan)
        if plan["variant"] != variant or result["seed"] != 0:
            raise ValueError("config/seed identity differs")
        value = _finite(result["validation_accuracy"], "accuracy", high=1)
        bindings = plan["bindings"]
        provenance.add(tuple(bindings[k] for k in BINDING_KEYS if k != "pool_sha256"))
        records[variant] = {"seeds": [0], "mean_accuracy": value, "seed_sd": None,
                            "selected_epoch": result["selected_epoch"],
                            "checkpoint": result["checkpoint"]}
    if len(provenance) != 1:
        raise ValueError("configurations use different source/config/policy/snapshot bindings")
    maximum = max(r["mean_accuracy"] for r in records.values())
    best = next(v for v in VARIANTS if maximum - records[v]["mean_accuracy"] <= .005 + 1e-12)
    return {"scope": FIXTURE_SCOPE, "approved_seeds": [0], "configs": records,
            "best_model_only": best, "seed_uncertainty_available": False,
            "production_acceptance": False}


def pilot_fixture(plan, step_fn, validate_fn):
    """200 synthetic steps and one 20-question mock validation probe.

    The observations are injected fixture values, never measured GPU evidence.
    Full training-time arithmetic is tested without claiming real projections.
    """
    _validate_plan(plan)
    steps = [step_fn(step) for step in range(1, 201)]
    for number, row in enumerate(steps, 1):
        if row.get("step") != number:
            raise ValueError("pilot must finish exactly 200 ordered steps")
        for field in ("loss", "seconds", "completion_tokens", "peak_memory_bytes"):
            _finite(row.get(field), field)
        if any(type(row[field]) is not int for field in ("completion_tokens", "peak_memory_bytes")):
            raise ValueError("token and byte counts must be integers")
        if row["seconds"] == 0:
            raise ValueError("positive step time required")
    probe = validate_fn([f"Synthetic training-probe question {i}" for i in range(20)])
    if len(probe) != 20:
        raise ValueError("20 mock validation probe outputs required")
    wall = sum(r["seconds"] for r in steps)
    tokens = sum(r["completion_tokens"] for r in steps)
    return {"scope": FIXTURE_SCOPE, "steps": 200, "probe_outputs": 20,
            "loss_decreased": steps[-1]["loss"] < steps[0]["loss"],
            "fixture_step_seconds": wall / 200, "fixture_tokens_per_second": tokens / wall,
            "fixture_peak_memory_bytes": max(r["peak_memory_bytes"] for r in steps),
            "GPU_measurement": False, "validation_accuracy_reported": False,
            "production_acceptance": False}


def require_parent_readiness(root, task, *, runner=None):
    allowed = {*TASKS.values(), "T4.1", *(f"T4.5-{v}" for v in VARIANTS)}
    if task not in allowed:
        raise ValueError("known original training parent required")
    runner = runner or subprocess.run
    checks = [[task], ["T4.1", "--finish"]]
    for arguments in checks:
        completed = runner(
            [sys.executable, str(Path(root) / "scripts/coord/check_ready.py"), *arguments],
            cwd=root, capture_output=True, text=True, check=False, timeout=120,
        )
        if completed.returncode:
            raise PermissionError((completed.stdout + completed.stderr).strip())


def validate_launch(authorization, request, *, root=None):
    """Bind separate genuine human launch records; this code creates no approval."""
    subject = config_hash(request)
    if (not isinstance(authorization, dict) or authorization.get("stage") != "LAUNCH"
            or authorization.get("request_sha256") != subject):
        raise PermissionError("separate exact stage LAUNCH authorization required")
    records = authorization.get("human_authorizations", {})
    if not stage_leads_valid(root, records):
        raise PermissionError("valid lead LAUNCH record required")
    for human, record in records.items():
        if (record.get("human") != human or record.get("stage") != "LAUNCH"
                or record.get("subject_sha256") != subject or not record.get("reference")
                or not re.fullmatch(r"[a-f0-9]{64}", record.get("record_sha256", ""))):
            raise PermissionError("missing or mismatched human stage authorization record")
    return subject


def validate_launch_file(path, expected_sha256, request, *, root=None):
    if (path is None or not isinstance(expected_sha256, str)
            or not re.fullmatch(r"[a-f0-9]{64}", expected_sha256)):
        raise PermissionError("separate hashed LAUNCH file is required before real inputs")
    path = Path(path)
    if sha256_file(path) != expected_sha256:
        raise PermissionError("LAUNCH file hash differs")
    value = json.loads(path.read_text())
    validate_launch(value, request, root=root)
    return expected_sha256


def execute_stage(root, task, request, authorization, operation, *, runner=None):
    """Guarded callable for future real adapters; never accepts fixture receipts."""
    require_parent_readiness(root, task, runner=runner)
    if (request.get("task") != task or request.get("scope") != "production-training"
            or type(request.get("seed")) is not int or request["seed"] != 0
            or request.get("learning_rate") != 2e-5
            or request.get("epochs") != 2 or request.get("config_id") not in VARIANTS
            or type(request.get("max_wall_seconds")) is not int
            or not 0 < request["max_wall_seconds"] <= 3600
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,199}", request.get("run_id", ""))
            or not re.fullmatch(r"[a-f0-9]{64}", request.get("resource_plan_sha256", ""))):
        raise PermissionError("approved real stage/configuration binding required")
    for field in BINDING_KEYS:
        size = 40 if field == "source_commit" else 64
        if not re.fullmatch(f"[a-f0-9]{{{size}}}", request.get(field, "")):
            raise PermissionError("complete source/pool/config/policy/snapshot binding required")
    if request["config_sha256"] != config_hash(DEFAULTS):
        raise PermissionError("actual fixed configuration differs")
    variant = request["config_id"]
    if (task == "T4.2" and variant != "V2"
            or task.startswith("T4.5-") and task != f"T4.5-{variant}"):
        raise PermissionError("stage parent and requested training pool differ")
    # T4.3/T4.4 cannot require T4.5 readiness: they are its prerequisites.
    # Reuse the existing handoff validator for the selected accepted pool.
    pool_handoff = {"V2": "HO-12", "V3a": "HO-13", "V4a": "HO-13",
                    "V3b": "HO-14", "V4b": "HO-14"}[variant]
    completed = (runner or subprocess.run)(
        [sys.executable, "-c",
         "import sys; sys.path.insert(0, sys.argv[1]); import common as c; "
         "problems = c.handoff_unmet(sys.argv[2], c.get_lead()); "
         "print('\\n'.join(message for message, _ in problems)); "
         "sys.exit(10 if problems else 0)",
         str(Path(root) / "scripts/coord"), pool_handoff],
        cwd=root, capture_output=True, text=True, check=False, timeout=120,
    )
    if completed.returncode:
        raise PermissionError((completed.stdout + completed.stderr).strip())
    dirty = subprocess.check_output(["git", "-C", str(root), "status", "--porcelain"], text=True)
    source = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True,
    ).strip()
    if dirty or request["source_commit"] != source:
        raise PermissionError("clean source must match the approved stage request")
    validate_launch(authorization, request, root=root)
    return operation()


def main(stage):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    require_parent_readiness(ROOT, TASKS[stage])
    if args.check_only:
        print("READY prerequisites only; no LAUNCH authorization, data or model accessed")
        return
    raise PermissionError("real adapter/integration and separate LAUNCH remain parent acceptance")
