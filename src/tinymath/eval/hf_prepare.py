"""Post-approval CPU request preparation for the proposed HF recovery protocol."""

import argparse
import json
import math
import os
import random
import re
import subprocess
import sys
import time
from pathlib import Path

from tinymath.utils.config import independent_leads, lead_allowed, stage_leads_valid
from tinymath.eval.canonical_hf import (
    PROTOCOL,
    REVISION,
    ROOT,
    SETTINGS,
    digest,
    file_hash,
    validate_request,
    verify_files,
)
from tinymath.eval.format_pilot import render_pair

CONTROLLER_BOUNDARY = "controller-verified-ho06-v1"
COORD_DIRS = ("scripts/coord", "state/tasks", "gates", "handoffs", "blockers")
COORD_FILES = ("tasks.yaml", "DECISIONS.md", "OWNERS.yaml")
SUBMIT_WINDOW_SECONDS = 300
QUEUE_WINDOW_SECONDS = 86400


def _git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=root, text=True, timeout=120).strip()


def coordination_snapshot(root: Path) -> dict:
    """Cover input membership/absence, not just the files named in a prior receipt.

    These directories include all task/default/bootstrap, handoff, gate, blocker
    and decision inputs read by the unchanged coordination scripts. Bytecode is
    excluded because it is not authoritative coordination state.
    """
    root = Path(root)
    files, directories = {}, []
    for rel in COORD_FILES:
        if (root / rel).is_symlink():
            raise ValueError("coordination symlinks are not accepted")
        files[rel] = file_hash(root / rel)
    for rel in COORD_DIRS:
        base = root / rel
        if not base.is_dir() or base.is_symlink():
            raise ValueError("complete coordination directories required")
        directories.append(rel)
        for p in sorted(base.rglob("*")):
            if "__pycache__" in p.parts or p.suffix == ".pyc":
                continue
            if p.is_symlink():
                raise ValueError("coordination symlinks are not accepted")
            name = p.relative_to(root).as_posix()
            if p.is_dir():
                directories.append(name)
            elif p.is_file():
                files[name] = file_hash(p)
    return {
        "files": files,
        "directories": sorted(directories),
        "tags": _git(root, "show-ref", "--tags") if _git(root, "tag", "-l") else "",
    }


def _controller_scope(request: dict) -> tuple[str, tuple[str, ...]]:
    """Only existing pilot and fixed-condition replay tasks use this boundary."""
    validate_request(request)
    if request["bindings"].get("controller_boundary") != CONTROLLER_BOUNDARY:
        raise ValueError("unapproved controller boundary")
    if request["kind"] == "pilot":
        return "T2.10", ("HO-06",)
    return "T2.11", ("HO-04", "HO-06")


def _controller_checks(request: dict) -> tuple:
    task, handoffs = _controller_scope(request)
    return (("check_ready.py", [task]), *(
        ("handoff.py", ["verify", hid]) for hid in handoffs
    ))


def _controller_evidence(root: Path, request: dict) -> dict:
    """Run real owner checks, with no skip flag, replacement files or gold export."""
    import yaml

    _, handoffs = _controller_scope(request)
    lead = os.environ.get("TINYMATH_LEAD") or (root / ".lead").read_text().strip()
    if not lead_allowed(root, lead, "rija") or os.environ.get("TINYMATH_SKIP_FETCH"):
        raise PermissionError("actual Rija controller without skip-fetch required")
    # Failed fetch is a failure, not evidence that cached origin/main is current.
    _git(root, "fetch", "--quiet", "--tags", "origin")
    commit = _git(root, "rev-parse", "HEAD")
    if (
        _git(root, "status", "--porcelain")
        or commit != request["bindings"]["source_commit"]
        or commit != _git(root, "rev-parse", "origin/main")
    ):
        raise ValueError("clean, current adopted main source required on controller")
    verify_files(root, request["bindings"]["source_files"])
    before = coordination_snapshot(root)
    env = {**os.environ, "TINYMATH_LEAD": lead, "TINYMATH_ROOT": str(root),
           "PYTHONDONTWRITEBYTECODE": "1"}
    commands = []
    for script, arguments in _controller_checks(request):
        result = subprocess.run(
            [sys.executable, str(root / "scripts/coord" / script), *arguments],
            cwd=root, env=env, capture_output=True, text=True, timeout=120, check=True,
        )
        commands.append({"script": script, "arguments": arguments, "returncode": result.returncode,
                         "stdout_sha256": digest(result.stdout)})
    after = coordination_snapshot(root)
    if (before != after or _git(root, "status", "--porcelain")
        or commit != _git(root, "rev-parse", "origin/main")):
        raise ValueError("coordination changed during official verification")
    # References only: the scripts, not this parser, establish artifact usability.
    records = {}
    for hid in handoffs:
        path = root / f"handoffs/{hid}.md"
        meta = yaml.safe_load(path.read_text().split("---", 2)[1])
        if meta.get("status") != "READY" or (
                not independent_leads(root) and not meta.get("acked_by", {}).get("rija")
        ):
            raise ValueError(f"genuine published and acknowledged {hid} required")
        records[hid.replace("-", "") + "_record_sha256"] = file_hash(path)
    return {"source_commit": commit, "coordination": after, "checks": commands, **records}


def controller_preflight(request: dict, run_id: str, *, root: Path = ROOT) -> dict:
    """Create freeze-review evidence only after actual official checks pass."""
    if not isinstance(run_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", run_id):
        raise ValueError("one safe named run required")
    return {
        "boundary": CONTROLLER_BOUNDARY, "task": _controller_scope(request)[0], "run_id": run_id,
        "request_sha256": digest(request),
        "sample_sha256": request["bindings"]["sample_manifest_sha256"],
        "evidence": _controller_evidence(Path(root), request),
    }


def validate_controller_preflight(request: dict, receipt: dict, *, root: Path = ROOT) -> None:
    """GPU verification uses source/state hashes; it never opens split answers."""
    validate_controller_receipt_bindings(request, receipt)
    evidence = receipt["evidence"]
    if (evidence["coordination"] != coordination_snapshot(Path(root))
        or any(evidence[hid.replace("-", "") + "_record_sha256"]
               != file_hash(Path(root) / f"handoffs/{hid}.md")
               for hid in _controller_scope(request)[1])):
        raise ValueError("controller source/coordination membership or hashes differ")


def validate_controller_receipt_bindings(request: dict, receipt: dict) -> None:
    """Validate approved evidence, without mistaking later analysis for readiness.

    Post-run analysis binds the exact approved snapshot; it must not demand that
    live coordination or tags remain unchanged after the authorized run.
    """
    task, handoffs = _controller_scope(request)
    if set(receipt) != {"boundary", "task", "run_id", "request_sha256", "sample_sha256",
                        "evidence"}:
        raise ValueError("strict text-free controller receipt required")
    if (
        receipt["boundary"] != CONTROLLER_BOUNDARY or receipt["task"] != task
        or request["bindings"].get("controller_boundary") != CONTROLLER_BOUNDARY
        or receipt["request_sha256"] != digest(request)
        or receipt["sample_sha256"] != request["bindings"]["sample_manifest_sha256"]
        or not isinstance(receipt["run_id"], str)
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", receipt["run_id"])
    ):
        raise ValueError("controller boundary/request/sample/run mismatch")
    evidence = receipt["evidence"]
    record_keys = {hid.replace("-", "") + "_record_sha256" for hid in handoffs}
    if set(evidence) != {"source_commit", "coordination", "checks", *record_keys}:
        raise ValueError("strict controller evidence required")
    if (evidence["source_commit"] != request["bindings"]["source_commit"]
        or any(evidence[hid.replace("-", "") + "_record_sha256"]
               != evidence["coordination"]["files"].get(f"handoffs/{hid}.md")
               for hid in handoffs)):
        raise ValueError("controller source or required handoff record binding differs")
    checks = evidence["checks"]
    expected_checks = _controller_checks(request)
    if not isinstance(checks, list) or len(checks) != len(expected_checks):
        raise ValueError("all official controller checks required")
    for record, (script, arguments) in zip(checks, expected_checks):
        if (set(record) != {"script", "arguments", "returncode", "stdout_sha256"}
            or record["script"] != script or record["arguments"] != arguments
            or type(record["returncode"]) is not int or record["returncode"] != 0
            or not re.fullmatch(r"[a-f0-9]{64}", record["stdout_sha256"])):
            raise ValueError("successful official checks missing")


def validate_controller_approvals(request: dict, receipt: dict, freeze: dict, launch: dict, *, root=None) -> None:
    """The exact receipt, boundary and named run must be in BOTH approval stages."""
    expected = {"controller_boundary": CONTROLLER_BOUNDARY,
                "controller_preflight_sha256": digest(receipt), "run_id": receipt["run_id"]}
    if any(any(record.get(k) != v for k, v in expected.items()) for record in (freeze, launch)):
        raise PermissionError("exact controller receipt/boundary/run needs FREEZE and LAUNCH")
    if (freeze.get("request_sha256") != digest(request)
        or launch.get("request_sha256") != digest(request)
        or launch.get("freeze_sha256") != digest(freeze) or launch.get("stage") != "LAUNCH"):
        raise PermissionError("genuine two-stage authorization required")
    validate_stage_authorizations(request, freeze, launch, root=root)
    resources = freeze.get("resource_review", {})
    numeric = [resources.get(k) for k in (
        "charged_multiplier", "available_quota_seconds", "remaining_chain_reservation_seconds"
    )]
    if (any(type(v) not in (int, float) or not math.isfinite(v) for v in numeric)
        or resources.get("approved") is not True
        or resources.get("actual_accounting_confirmed") is not True
        or not re.fullmatch(r"[a-f0-9]{64}", resources.get("whole_chain_plan_sha256", ""))
        or numeric[0] <= 0 or numeric[2] <= 0
        or numeric[1] < max(numeric[2], 3500 * numeric[0] + 600)):
        raise PermissionError("confirmed resource approval required before submission")


def freeze_authorization_subject(freeze: dict) -> str:
    """Bind every frozen scope/resource field without circular approval references."""
    return digest({k: v for k, v in freeze.items()
                   if k not in {"approvals", "human_authorizations"}})


def validate_stage_authorizations(request: dict, freeze: dict, launch: dict, *, root=None) -> None:
    """Require traceable, separately recorded approvals for each actual stage.

    References identify genuine human records retained by the controller; their
    content hashes identify the exact records. This validates provenance, not a
    cryptographic signature or an invented human statement. A joint record can
    cover both leads, but a FREEZE record cannot double as LAUNCH authorization.
    """
    for stage, record, subject in (("FREEZE", freeze, freeze_authorization_subject(freeze)),
                                   ("LAUNCH", launch, digest(freeze))):
        records = record.get("human_authorizations")
        if not stage_leads_valid(root, records):
            raise PermissionError("independently traceable human stage records required")
        for human, evidence in records.items():
            if (not isinstance(evidence, dict)
                or set(evidence) != {"human", "stage", "reference", "record_sha256",
                                    "subject_sha256"}
                or evidence["human"] != human or evidence["stage"] != stage
                or evidence["subject_sha256"] != subject
                or not isinstance(evidence["reference"], str) or not evidence["reference"].strip()
                or record.get("approvals", {}).get(human) != evidence["reference"]
                or not isinstance(evidence["record_sha256"], str)
                or not re.fullmatch(r"[a-f0-9]{64}", evidence["record_sha256"])):
                raise PermissionError("human record has wrong stage/subject/reference")
    for human in freeze["human_authorizations"].keys() & launch["human_authorizations"].keys():
        frozen = freeze["human_authorizations"][human]
        launched = launch["human_authorizations"][human]
        if (frozen["reference"] == launched["reference"]
            or frozen["record_sha256"] == launched["record_sha256"]):
            raise PermissionError("FREEZE approval cannot be reused as LAUNCH authorization")


def prepare_submission(
    request: dict, receipt: dict, freeze: dict, launch: dict, *,
    root: Path = ROOT, now: float | None = None,
) -> dict:
    """Immediately before submission, rerun official checks; retain freeze hash.

    A new check must yield exactly the previously reviewed evidence. This detects
    new/revoked blockers/handoffs/tags and changed external artifact bytes even
    when the originally frozen receipt remains syntactically valid.
    """
    validate_controller_preflight(request, receipt, root=root)
    validate_controller_approvals(request, receipt, freeze, launch, root=root)
    fresh = controller_preflight(request, receipt["run_id"], root=root)
    if fresh != receipt:
        raise ValueError("controller evidence changed since FREEZE; review again")
    at = time.time() if now is None else now
    if type(at) not in (int, float) or not math.isfinite(at):
        raise ValueError("finite submission time required")
    return {"boundary": CONTROLLER_BOUNDARY, "run_id": receipt["run_id"],
            "request_sha256": digest(request), "preflight_sha256": digest(receipt),
            "freeze_sha256": digest(freeze), "launch_sha256": digest(launch),
            "issued_at": at, "submit_before": at + SUBMIT_WINDOW_SECONDS,
            "worker_start_before": at + QUEUE_WINDOW_SECONDS}


def validate_submission(request, receipt, freeze, launch, submission, *, now=None,
                        for_submission=False):
    at = time.time() if now is None else now
    expected = {"boundary": CONTROLLER_BOUNDARY, "run_id": receipt["run_id"],
                "request_sha256": digest(request), "preflight_sha256": digest(receipt),
                "freeze_sha256": digest(freeze), "launch_sha256": digest(launch)}
    if set(submission) != {*expected, "issued_at", "submit_before", "worker_start_before"}:
        raise ValueError("strict one-run submission evidence required")
    if any(submission[k] != v for k, v in expected.items()):
        raise ValueError("submission reused for another run or changed approvals/request")
    times = [submission[k] for k in ("issued_at", "submit_before", "worker_start_before")]
    if (any(type(t) not in (int, float) or not math.isfinite(t) for t in [at, *times])
        or not times[0] <= at <= times[2]
        or times[1] != times[0] + SUBMIT_WINDOW_SECONDS
        or times[2] != times[0] + QUEUE_WINDOW_SECONDS):
        raise ValueError("stale/future submission or altered queue window")
    if for_submission and at > times[1]:
        raise ValueError("controller submission window expired; do not submit")


def validate_transfer_payload(directory: Path, request, receipt, freeze, launch, submission):
    """Only five bound metadata/request JSON files may enter the private payload.

    Reviewed source and the public pinned model are acquired separately. Never
    bundle a split, CSV, JSONL, directory, symlink, credential or arbitrary helper.
    """
    validate_request(request)
    expected = {"request.json": request, "preflight.json": receipt, "freeze.json": freeze,
                "launch.json": launch, "submission.json": submission}
    directory = Path(directory)
    if directory.is_symlink():
        raise ValueError("transfer directory cannot be a symlink")
    paths = list(directory.iterdir())
    if ({p.name for p in paths} != set(expected)
        or any(p.is_symlink() or not p.is_file() for p in paths)):
        raise ValueError("only the five question-only/bound metadata files may be transferred")
    def unique_fields(pairs):
        if len({key for key, _ in pairs}) != len(pairs):
            raise ValueError("duplicate JSON fields could hide unbound transfer data")
        return dict(pairs)

    for p in paths:
        if json.loads(p.read_text(), object_pairs_hook=unique_fields) != expected[p.name]:
            raise ValueError("transfer payload differs from approved objects")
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
        or set(freeze.get("resource_review", {})) != resource_fields):
        raise ValueError("unexpected authorization metadata; no data/gold fields permitted")


def controller_main(argv=None) -> None:
    """Preparation only: no provider API call, allocation or automatic retry."""
    parser = argparse.ArgumentParser(description="Verified controller/GPU boundary")
    parser.add_argument("operation", choices=["controller-preflight", "prepare-submission",
                                              "check-submission"])
    parser.add_argument("--request", type=Path)
    parser.add_argument("--run-id")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--payload", type=Path)
    args = parser.parse_args(argv)
    if args.operation == "controller-preflight":
        if (not args.request or not args.out or args.out.exists()
            or args.out.resolve().is_relative_to(ROOT)):
            parser.error("request and fresh private receipt output required")
        request = json.loads(args.request.read_text())
        receipt = controller_preflight(request, args.run_id, root=ROOT)
        with args.out.open("x") as stream:
            json.dump(receipt, stream, sort_keys=True, indent=2)
            stream.write("\n")
        return
    if (not args.payload or args.payload.is_symlink()
        or args.payload.resolve().is_relative_to(ROOT)):
        parser.error("private flat payload directory required")
    names = {"request.json", "preflight.json", "freeze.json", "launch.json"}
    if args.operation == "check-submission":
        names.add("submission.json")
    paths = list(args.payload.iterdir())
    if {p.name for p in paths} != names or any(p.is_symlink() or not p.is_file() for p in paths):
        parser.error("unexpected payload member or reused submission; do not transfer")
    request, receipt, freeze, launch = [
        json.loads((args.payload / name).read_text())
        for name in ("request.json", "preflight.json", "freeze.json", "launch.json")
    ]
    fresh = prepare_submission(request, receipt, freeze, launch, root=ROOT)
    if args.operation == "prepare-submission":
        # Atomic one-shot marker. Preserve this directory on ambiguity/failure;
        # never delete/recreate the marker as an automatic resubmission strategy.
        with (args.payload / "submission.json").open("x") as stream:
            json.dump(fresh, stream, sort_keys=True, indent=2)
            stream.write("\n")
        submission = fresh
    else:
        submission = json.loads((args.payload / "submission.json").read_text())
    validate_transfer_payload(args.payload, request, receipt, freeze, launch, submission)
    validate_submission(request, receipt, freeze, launch, submission, for_submission=True)
    print("VERIFIED_FOR_ONE_NAMED_SUBMISSION; no provider call performed")


def sample_manifest(kind: str, ids: list[str], inventory_sha256: str) -> dict:
    return {
        "kind": kind,
        "ordered_ids": list(ids),
        "selection_seed": 20261126 if kind == "pilot" else 20261127,
        "exclusion_inventory_sha256": inventory_sha256,
    }


def choose_ids(validation_ids: list[str], inventory: dict, n: int, *, root=None) -> list[str]:
    approvals = inventory.get("approvals", {})
    if (inventory.get("complete") is not True or not stage_leads_valid(root, approvals)
            or not all(isinstance(reference, str) and reference.strip()
                       for reference in approvals.values())):
        raise PermissionError(
            "complete exclusions and traceable lead evidence required before selection"
        )
    if n not in (48, 100) or len(set(validation_ids)) != len(validation_ids):
        raise ValueError("invalid selection support")
    excluded = set(inventory["excluded_ids"])
    if not excluded <= set(validation_ids):
        raise ValueError("exclusion inventory contains non-validation IDs")
    eligible = sorted(set(validation_ids) - excluded)
    if len(eligible) < n:
        raise ValueError("insufficient unexposed validation questions; human decision required")
    return random.Random(20261126 if n == 48 else 20261127).sample(eligible, n)


def build_request(
    kind: str,
    ids: list[str],
    questions: dict[str, str],
    tokenizer,
    bindings: dict,
    selected_prompt: str | None = None,
) -> dict:
    if kind not in {"pilot", "replay"} or (
        kind == "replay" and selected_prompt not in {"control", "candidate"}
    ):
        raise ValueError("frozen prompt selection required")
    bindings = dict(bindings)
    sample_sha = digest(sample_manifest(kind, ids, bindings["exclusion_inventory_sha256"]))
    if bindings.get("sample_manifest_sha256") not in (None, sample_sha):
        raise ValueError("approved sample hash differs from deterministic selection")
    bindings["sample_manifest_sha256"] = sample_sha
    items = []
    for identifier in ids:
        rendered = render_pair(tokenizer, questions[identifier])
        item = {"id": identifier}
        if kind == "pilot":
            item.update(rendered)
        else:
            item["selected"] = rendered[selected_prompt]
        items.append(item)
    request = {
        "protocol": PROTOCOL,
        "kind": kind,
        "revision": REVISION,
        "settings": dict(SETTINGS),
        "bindings": bindings,
        "items": items,
    }
    validate_request(request)
    return request


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=["pilot", "replay"], required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--bindings", type=Path, required=True)
    parser.add_argument("--tokenizer-snapshot", type=Path, required=True)
    parser.add_argument("--selected-prompt", choices=["control", "candidate"])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    sample_path = args.out.with_suffix(".sample.json")
    if args.out.exists() or sample_path.exists() or args.out.resolve().is_relative_to(ROOT):
        parser.error("fresh private request path required")
    inventory = json.loads(args.inventory.read_text())
    # Fail before data/tokenizer access if the inventory is not authorized complete.
    if not inventory.get("complete"):
        raise PermissionError("exposure inventory incomplete; no sample selected")
    task = "T2.10" if args.kind == "pilot" else "T2.11"
    subprocess.run([sys.executable, str(ROOT / "scripts/coord/check_ready.py"), task], check=True)
    from tinymath.data.loaders import load_split

    rows = load_split("gsm8k_val")
    if file_hash(ROOT / "data/splits/gsm8k_val.jsonl") != inventory["validation_sha256"]:
        raise ValueError("validation differs from reviewed inventory")
    selected = choose_ids([r["id"] for r in rows], inventory, 48 if args.kind == "pilot" else 100, root=ROOT)
    bindings = json.loads(args.bindings.read_text())
    if bindings["exclusion_inventory_sha256"] != file_hash(args.inventory):
        raise ValueError("bindings do not match approved inventory")
    verify_files(args.tokenizer_snapshot, bindings["tokenizer_files"])
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        args.tokenizer_snapshot, local_files_only=True, trust_remote_code=False
    )
    request = build_request(
        args.kind,
        selected,
        {r["id"]: r["question"] for r in rows},
        tokenizer,
        bindings,
        args.selected_prompt,
    )
    with sample_path.open("x") as stream:
        json.dump(
            sample_manifest(args.kind, selected, file_hash(args.inventory)),
            stream,
            sort_keys=True,
            indent=2,
        )
        stream.write("\n")
    with args.out.open("x") as stream:
        json.dump(request, stream, sort_keys=True, separators=(",", ":"))
        stream.write("\n")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in {
        "controller-preflight", "prepare-submission", "check-submission"
    }:
        controller_main()
    else:
        main()
