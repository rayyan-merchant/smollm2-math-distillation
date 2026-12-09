"""Original-parent production guards and delayed accepted-driver integration.

No model backend or benchmark loader is supplied by CPU preparation. A reviewed,
accepted driver must provide the actual renderer/checkpoint/runtime checks later.
"""

import argparse
import importlib
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

from tinymath.agent.loop import (
    _BACKEND_TOKEN,
    Config,
    _PreparedBackend,
    _questions,
    fingerprint,
    majority_vote_batch,
    solve_batch,
)
from tinymath.utils.config import lead_allowed, stage_leads_valid
from tinymath.utils.io import sha256_file

ROOT = Path(__file__).resolve().parents[3]


def require_parent_ready(root, *, runner=None):
    root = Path(root)
    lead = os.environ.get("TINYMATH_LEAD")
    if lead is None and (root / ".lead").is_file():
        lead = (root / ".lead").read_text().strip()
    if not lead_allowed(root, lead, "rija") or os.environ.get("TINYMATH_SKIP_FETCH"):
        raise PermissionError("actual Rija identity and normal freshness checks required")
    result = (runner or subprocess.run)(
        [sys.executable, str(root / "scripts/coord/check_ready.py"), "T6.3", "--finish"],
        cwd=root, capture_output=True, text=True, timeout=120, check=False,
    )
    if result.returncode:
        raise PermissionError((result.stdout + result.stderr).strip())


def validate_authorization(envelope, cfg, root, *, git_fn=None):
    """Bind genuine external LAUNCH records; never infer approval from a config flag."""
    if not isinstance(envelope, dict):
        raise PermissionError("explicit approved stage envelope required")
    subject = fingerprint({k: v for k, v in envelope.items() if k != "human_authorizations"})
    if (envelope.get("task") != "T6.3" or envelope.get("stage") != "LAUNCH"
            or envelope.get("purpose") not in {"validation_tuning", "synthetic_qualification"}
            or envelope.get("mode") not in {"v6", "majority", "shared"}
            or (envelope.get("purpose") == "synthetic_qualification"
                and envelope.get("mode") != "shared")
            or envelope.get("policy_sha256") != fingerprint(cfg.manifest())):
        raise PermissionError("exact validation-stage/policy authorization required")
    for name in ("source_commit", "questions_sha256", "checkpoint_sha256",
                 "runtime_receipt_sha256", "driver_source_sha256"):
        size = 40 if name == "source_commit" else 64
        if not re.fullmatch(r"[a-f0-9]{" + str(size) + "}", envelope.get(name, "")):
            raise PermissionError("complete source/input/checkpoint/runtime/driver hashes required")
    for name in ("max_questions", "max_generated_tokens", "max_wall_seconds"):
        if type(envelope.get(name)) is not int or envelope[name] <= 0:
            raise PermissionError("explicit positive stage resource limits required")
    records = envelope.get("human_authorizations", {})
    if not stage_leads_valid(root, records):
        raise PermissionError("valid lead LAUNCH record required")
    for human, record in records.items():
        if (not isinstance(record, dict) or record.get("human") != human
                or record.get("stage") != "LAUNCH" or record.get("subject_sha256") != subject
                or not isinstance(record.get("reference"), str) or not record["reference"].strip()
                or not re.fullmatch(r"[a-f0-9]{64}", record.get("record_sha256", ""))):
            raise PermissionError("traceable independent stage record required")
        if envelope["mode"] == "shared":
            payload = {k: v for k, v in record.items() if k != "record_sha256"}
            if record["record_sha256"] != fingerprint(payload):
                raise PermissionError("shared stage record hash differs")
    git_fn = git_fn or (lambda *args: subprocess.check_output(
        ["git", *args], cwd=root, text=True,
    ).strip())
    if (git_fn("status", "--porcelain") or git_fn("rev-parse", "HEAD") != envelope["source_commit"]
            or git_fn("rev-parse", "origin/main") != envelope["source_commit"]):
        raise PermissionError("clean adopted source required")


def prepare_production_backend(load_questions, build_backend, cfg, envelope, *, root=ROOT,
                               runner=None, git_fn=None):
    """Guard before either injected real reader or model factory can be invoked."""
    require_parent_ready(root, runner=runner)
    validate_authorization(envelope, cfg, root, git_fn=git_fn)
    started = time.monotonic()
    questions = _questions(load_questions(envelope))
    if (fingerprint(questions) != envelope["questions_sha256"]
            or len(questions) > envelope["max_questions"]
            or len(questions) * 5 * 512 > envelope["max_generated_tokens"]):
        raise PermissionError("actual input/support exceeds the exact stage authorization")
    backend = build_backend(envelope, cfg)
    if not callable(backend):
        raise TypeError("accepted driver must return a generator callable")

    def bounded(questions, params):
        if time.monotonic() - started >= envelope["max_wall_seconds"]:
            raise TimeoutError("stage time exhausted before generation")
        outputs = backend(questions, params)
        if time.monotonic() - started > envelope["max_wall_seconds"]:
            raise TimeoutError("stage time exhausted during generation")
        return outputs

    mode = "majority" if envelope["mode"] == "shared" else envelope["mode"]
    return questions, _PreparedBackend(
        bounded, fingerprint(cfg.manifest()), fingerprint(questions), mode, _BACKEND_TOKEN,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("--output", type=Path, help="Fresh private shared-run directory")
    parser.add_argument("--runtime-receipt", type=Path)
    args = parser.parse_args()
    # Even metadata/driver files are opened only after actual parent eligibility.
    require_parent_ready(ROOT)
    config = json.loads(args.config.read_text())
    if "policy" in config:
        config = config["policy"]
    config["enabled"] = frozenset(config["enabled"])
    cfg = Config(**config)
    envelope = json.loads(args.authorization.read_text())
    validate_authorization(envelope, cfg, ROOT)
    if args.check_only:
        print("READY: parent and stage authorization passed; no driver/model/data opened")
        return
    if envelope["mode"] == "shared":
        from tinymath.agent.v6_validation import run_shared

        if not args.output or not args.runtime_receipt:
            parser.error("shared run needs --output and --runtime-receipt")
        run_shared(ROOT, cfg, envelope, args.output, args.runtime_receipt)
        return
    module = envelope.get("driver_module", "")
    if not re.fullmatch(r"tinymath\.eval\.[a-zA-Z_][a-zA-Z_0-9]*", module):
        raise PermissionError("reviewed evaluation driver required")
    source = ROOT / "src" / Path(*module.split(".")).with_suffix(".py")
    if source.is_symlink() or sha256_file(source) != envelope["driver_source_sha256"]:
        raise PermissionError("driver source differs from the stage-bound version")
    driver = importlib.import_module(module)
    questions, backend = prepare_production_backend(
        driver.load_questions, driver.build_backend, cfg, envelope,
    )
    solve = solve_batch if envelope["mode"] == "v6" else majority_vote_batch
    results = solve(questions, backend, cfg)
    # A reviewed outer runner owns durable storage and hard process-group limits.
    # stdout is a structured handoff, not publication or production acceptance.
    print(json.dumps({"policy": cfg.manifest(), "results": [asdict(r) for r in results]},
                     allow_nan=False))


if __name__ == "__main__":
    main()
