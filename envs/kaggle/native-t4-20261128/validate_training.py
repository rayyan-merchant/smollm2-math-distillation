"""Bounded isolated overlay validation; never installs into the Kaggle system Python."""

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REQUIRED_FILES = {
    "validate_training.py",
    "training_smoke.py",
    "profile.PROPOSED.json",
    "constraints.PROPOSED.txt",
    "training-overlay.PROPOSED.txt",
}


def verify_source(root, proof):
    for name, expected in proof["files_sha256"].items():
        path = (root / name).resolve()
        if not path.is_relative_to(root.resolve()):
            raise ValueError("Source path escapes source root")
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("Unapproved source bytes: " + name)
    if set(proof["files_sha256"]) != REQUIRED_FILES:
        raise ValueError("Complete source and input bindings required")


def check_versions(observed, expected):
    different = {
        p: {"observed": observed.get(p), "expected": v}
        for p, v in expected.items()
        if observed.get(p) != v
    }
    if different:
        raise ValueError("Native core versions drifted: " + json.dumps(different, sort_keys=True))


def installed_versions(packages):
    return {p: importlib.metadata.version(p) for p in packages}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--diagnostic-only", action="store_true", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--env-root", type=Path, required=True)
    parser.add_argument("--proof", type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    proof = json.loads(args.proof.read_text())
    verify_source(source, proof)
    if args.out.exists() or args.env_root.exists():
        raise ValueError("Fresh output and isolated environment directories required")
    args.out.mkdir(parents=True)
    deadline = time.monotonic() + 480
    report = {
        "status": "FAILED",
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_proof": proof,
        "system_packages_modified": False,
        "benchmark_data_read": False,
        "downloaded_model_weights": False,
        "canonical_evaluator_qualified": False,
        "command_exit_codes": {},
    }
    env = os.environ.copy()
    env.update(
        PYTHONDONTWRITEBYTECODE="1",
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        USE_TF="0",
        WANDB_MODE="disabled",
        TOKENIZERS_PARALLELISM="false",
    )

    def run(name, command, timeout=45, child_env=None, require=True):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("480-second worker budget exhausted")
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=min(timeout, remaining),
            env=child_env or env,
            check=False,
        )
        text = result.stdout + result.stderr
        text = re.sub(r"(https?://)[^\s/@]+@", r"\1<redacted>@", text)
        (args.out / (name + ".txt")).write_text(text)
        report["command_exit_codes"][name] = result.returncode
        if require and result.returncode:
            raise RuntimeError(name + " failed; inspect saved diagnostic log")
        return result

    try:
        profile = json.loads((source / "profile.PROPOSED.json").read_text())
        expected = profile["base_image_observation"]["packages"]
        report["base_versions"] = installed_versions(expected)
        check_versions(report["base_versions"], expected)
        assert platform.python_version() == profile["base_image_observation"]["python"]
        gpu = run(
            "physical-GPUs",
            ["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"],
        ).stdout
        devices = [line.split(", ") for line in gpu.strip().splitlines()]
        assert devices == profile["base_image_observation"]["devices"]
        report["physical_GPUs"] = devices
        baseline = run("baseline-pip-check", [sys.executable, "-m", "pip", "check"], require=False)
        assert baseline.returncode in (0, 1), "Baseline pip check could not execute"
        args.env_root.parent.mkdir(parents=True, exist_ok=True)
        run(
            "create-overlay",
            [
                sys.executable,
                "-m",
                "venv",
                "--without-pip",
                "--system-site-packages",
                str(args.env_root),
            ],
        )
        python = str(args.env_root / "bin/python")
        plan = args.env_root.parent / "install-plan.json"
        run(
            "install-overlay",
            [
                python,
                "-m",
                "pip",
                "--isolated",
                "install",
                "--no-input",
                "--disable-pip-version-check",
                "--index-url",
                "https://pypi.org/simple",
                "--constraint",
                str(source / "constraints.PROPOSED.txt"),
                "--requirement",
                str(source / "training-overlay.PROPOSED.txt"),
                "--report",
                str(plan),
            ],
            timeout=300,
        )
        inspect_code = (
            "import importlib.metadata,json;"
            "print(json.dumps({p:importlib.metadata.version(p) for p in "
            + repr(list(expected))
            + "}))"
        )
        observed = json.loads(run("overlay-core-versions", [python, "-c", inspect_code]).stdout)
        check_versions(observed, expected)
        report["overlay_core_versions"] = observed
        post = run("overlay-pip-check", [python, "-m", "pip", "check"], require=False)
        assert post.returncode in (0, 1), "Overlay pip check could not execute"
        assert post.returncode == 0 or post.stdout.strip(), "Missing pip check evidence"
        violations = set(post.stdout.splitlines()) - set(baseline.stdout.splitlines())
        violations.discard("No broken requirements found.")
        assert not violations, "New dependency violations: " + repr(sorted(violations))
        report["no_new_pip_check_violations"] = True
        run("ruff-version", [python, "-m", "ruff", "--version"])
        # Physical allocation stays two T4s. Only the diagnostic child uses GPU0.
        child = env.copy()
        child["CUDA_VISIBLE_DEVICES"] = "0"
        run(
            "training-smoke",
            [
                python,
                str(source / "training_smoke.py"),
                "--out",
                str(args.out / "training-smoke.json"),
                "--scratch",
                str(args.env_root.parent / "synthetic-trainer"),
            ],
            timeout=120,
            child_env=child,
        )
        smoke = json.loads((args.out / "training-smoke.json").read_text())
        assert smoke["status"] == "PASSED"
        additions = dict(
            line.split("==", 1)
            for line in (source / "training-overlay.PROPOSED.txt").read_text().splitlines()
            if line and not line.startswith("#")
        )
        check_versions(smoke["versions"], additions)
        report["training_smoke"] = smoke
        overlay = run("freeze-overlay", [python, "-m", "pip", "freeze", "--local"]).stdout
        (args.out / "overlay.lock.txt").write_text(overlay)
        if plan.exists():
            installs = json.loads(plan.read_text()).get("install", [])
            report["installed_overlay_distributions"] = [
                {
                    "name": item["metadata"]["name"],
                    "version": item["metadata"]["version"],
                    "archive_sha256": item.get("download_info", {})
                    .get("archive_info", {})
                    .get("hashes", {})
                    .get("sha256"),
                }
                for item in installs
            ]
        report["status"] = "TRAINING_ENV_SMOKE_PASSED"
    except Exception as error:
        report["error_type"] = type(error).__name__
        report["error"] = str(error)
    finally:
        report["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
        report["artifact_hashes"] = {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in args.out.iterdir()
            if p.is_file()
        }
        (args.out / "training-environment.json").write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n"
        )
    print(json.dumps({"status": report["status"]}))
    raise SystemExit(0 if report["status"] == "TRAINING_ENV_SMOKE_PASSED" else 2)


if __name__ == "__main__":
    main()
