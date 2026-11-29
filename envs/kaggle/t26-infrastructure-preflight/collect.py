"""Model-free runtime capture. No install, data access, selection or generation."""

import argparse
import ast
import csv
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


def redact(text):
    text = re.sub(r"(https?://)[^\s/@]+@", r"\1<redacted>@", text)
    return re.sub(r"(?i)((?:token|key|secret|password)=)[^&\s]+", r"\1<redacted>", text)


def redact_freeze(text):
    """Preserve exact distribution pins; sanitize every other freeze/log line.

    This helper is for trusted `pip freeze` output only. General command logs
    still use redact(), including credentials whose values start with '='.
    """
    pin = r"[A-Za-z0-9][A-Za-z0-9._-]*==v?[0-9][A-Za-z0-9.!+_-]*"
    return "".join(
        line if re.fullmatch(pin, line.rstrip("\r\n"), flags=re.I) else redact(line)
        for line in text.splitlines(keepends=True)
    )


def expected_settings(repo):
    tree = ast.parse((repo / "src/tinymath/eval/canonical_hf.py").read_text())
    return next(
        ast.literal_eval(n.value)
        for n in tree.body
        if isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "SETTINGS" for t in n.targets)
    )


def installed_versions():
    result = {}
    for name in ("torch", "transformers", "tokenizers", "numpy"):
        try:
            result[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            result[name] = None
    return result


def real_runner(repo):
    deadline = time.monotonic() + 240

    def run(args):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("infrastructure worker budget exhausted")
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(repo / "src")
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        return subprocess.run(
            args,
            cwd=repo,
            env=environment,
            capture_output=True,
            text=True,
            timeout=min(60, remaining),
            check=False,
        )

    return run


def collect(
    repo,
    out,
    expected_commit,
    *,
    expected_physical_gpus=1,
    run=None,
    versions=None,
    python_version=None,
):
    if expected_physical_gpus not in (1, 2):
        raise ValueError("expected physical GPU count must be 1 or 2")
    repo, out = Path(repo).resolve(), Path(out).resolve()
    if out.exists() or out.is_relative_to(repo):
        raise ValueError("fresh output directory outside the source checkout required")
    expected = expected_settings(repo)
    run = run or real_runner(repo)
    out.mkdir(parents=True)
    report = {
        "status": "INCOMPLETE",
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "command_exit_codes": {},
        "model_constructed": False,
        "generation_performed": False,
        "question_selection_performed": False,
        "packages_installed_or_upgraded": False,
        "runtime_accessor_verified": False,
        "expected_source_commit": expected_commit,
        "expected_physical_GPU_count": expected_physical_gpus,
        "expected_settings": expected,
    }

    def command(name, args):
        result = run(args)
        report["command_exit_codes"][name] = result.returncode
        (out / (name + ".txt")).write_text(redact(result.stdout + result.stderr))
        return result

    try:
        head = command("git-head", ["git", "rev-parse", "HEAD"])
        clean = command("git-status", ["git", "status", "--short"])
        report.update(source_commit=head.stdout.strip(), git_clean=not clean.stdout.strip())
        if (
            head.returncode
            or clean.returncode
            or head.stdout.strip() != expected_commit
            or clean.stdout.strip()
        ):
            report["status"] = "SOURCE_NOT_APPROVED_OR_DIRTY"
            return report
        command("nvidia-smi", ["nvidia-smi"])
        gpu = command(
            "gpu-query", ["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"]
        )
        devices = list(csv.reader(gpu.stdout.splitlines())) if not gpu.returncode else []
        report["GPU_devices"] = [[v.strip() for v in row] for row in devices]
        if len(devices) != expected_physical_gpus or any(
            len(row) != 2 or row[0].strip() != "Tesla T4" or not row[1].strip() for row in devices
        ):
            report["status"] = "EXPECTED_T4_ALLOCATION_NOT_PRESENT_STOP"
            return report
        report["python"] = (python_version or platform.python_version)()
        report["versions"] = (versions or installed_versions)()
        command("python-version", [sys.executable, "--version"])
        command(
            "pip-show",
            [sys.executable, "-m", "pip", "show", "torch", "transformers", "tokenizers", "numpy"],
        )
        frozen = run([sys.executable, "-m", "pip", "freeze"])
        safe_lock = redact_freeze(frozen.stdout)
        (out / "hf-lock.txt").write_text(safe_lock)
        (out / "hf-lock-stderr.txt").write_text(redact(frozen.stderr))
        report["lock_redacted"] = safe_lock != frozen.stdout
        audit = command(
            "source-audit-log",
            [
                sys.executable,
                "-m",
                "tinymath.eval.runtime_source_audit",
                "--stack",
                "hf",
                "--out",
                str(out / "hf-source.json"),
            ],
        )
        if (out / "hf-source.json").exists():
            report["source_audit"] = json.loads((out / "hf-source.json").read_text())
        # Imports torch only for build/device metadata: no model or tensor operation.
        probe_code = (
            "import json,torch; print(json.dumps({'cuda':torch.version.cuda,"
            "'device_count':torch.cuda.device_count()}))"
        )
        probe = command("torch-build-device", [sys.executable, "-c", probe_code])
        if not probe.returncode:
            report["torch_build_device"] = json.loads(probe.stdout)
        mismatches = {
            k: {"expected": expected[k], "observed": report["versions"].get(k)}
            for k in ("torch", "transformers", "tokenizers", "numpy")
            if report["versions"].get(k) != expected[k]
        }
        if report["python"] != expected["python"]:
            mismatches["python"] = {"expected": expected["python"], "observed": report["python"]}
        actual_cuda = report.get("torch_build_device", {}).get("cuda")
        if actual_cuda != expected["cuda"]:
            mismatches["cuda"] = {"expected": expected["cuda"], "observed": actual_cuda}
        report["mismatches"] = mismatches
        ok = (
            not mismatches
            and not frozen.returncode
            and not audit.returncode
            and not probe.returncode
            and not report["lock_redacted"]
            and not any(report["command_exit_codes"].values())
            and report.get("torch_build_device", {}).get("device_count") == expected_physical_gpus
            and report.get("source_audit", {}).get("status") == "SOURCE_CAPTURED_REVIEW_REQUIRED"
        )
        report["status"] = (
            "CAPTURED_REVIEW_REQUIRED" if ok else "MISMATCH_OR_INCOMPLETE_REVIEW_REQUIRED"
        )
        return report
    except (OSError, ValueError, TimeoutError, subprocess.TimeoutExpired) as error:
        report["error"] = redact(str(error))
        return report
    finally:
        report["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
        report["artifact_hashes"] = {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()
        }
        (out / "receipt.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--infrastructure-only", action="store_true", required=True)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--expected-source-commit", required=True)
    parser.add_argument("--expected-physical-gpus", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    result = collect(
        args.repo,
        args.out,
        args.expected_source_commit,
        expected_physical_gpus=args.expected_physical_gpus,
    )
    print(json.dumps({"status": result["status"], "receipt": str(args.out / "receipt.json")}))
    raise SystemExit(0 if result["status"] == "CAPTURED_REVIEW_REQUIRED" else 2)


if __name__ == "__main__":
    main()
