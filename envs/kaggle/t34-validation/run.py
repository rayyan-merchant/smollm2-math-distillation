"""Private T3.4 acceptance worker; builder injects committed source and hashes.

Input dataset contains training id/problem/solution and held-out id/question only.
No evaluated model, held-out answers, template catalogs, or scoring are used.
"""

import base64
import gzip
import hashlib
import io
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import tarfile
import time
import traceback
from pathlib import Path

TEMP = Path("/kaggle/temp/tinymath-t34")
OUT = Path("/kaggle/working/t34-evidence")


def find_nvidia_smi(candidates=None):
    found = shutil.which("nvidia-smi")
    if found:
        return found
    if candidates is None:
        candidates = [Path("/usr/local/nvidia/bin/nvidia-smi"), Path("/usr/bin/nvidia-smi")]
    return next((str(path) for path in candidates if path.is_file()), None)


def load_inputs(root, archive_sha, content_sha):
    paths = [*root.rglob("inputs.json.gz"), *root.rglob("inputs.json")]
    if len(paths) != 1:
        raise ValueError("expected exactly one compressed or expanded input file")
    raw = paths[0].read_bytes()
    if paths[0].name.endswith(".gz"):
        if hashlib.sha256(raw).hexdigest() != archive_sha:
            raise ValueError("compressed input hash mismatch")
        raw = gzip.decompress(raw)
    if hashlib.sha256(raw).hexdigest() != content_sha:
        raise ValueError("decoded input hash mismatch")
    return json.loads(raw)


def command(args, name, timeout):
    with (OUT / name).open("w") as stream:
        process = subprocess.Popen(
            args, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True
        )
        try:
            code = process.wait(timeout=timeout)
            if code:
                raise subprocess.CalledProcessError(code, args)
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()


def main():
    started = time.monotonic()
    OUT.mkdir(parents=True, exist_ok=True)
    TEMP.mkdir(parents=True, exist_ok=True)
    receipt = {
        "source_commit": SOURCE_COMMIT,  # noqa: F821
        "source_sha256": SOURCE_SHA256,  # noqa: F821
        "input_sha256": INPUT_SHA256,  # noqa: F821
        "input_content_sha256": INPUT_CONTENT_SHA256,  # noqa: F821
        "status": "running",
        "python": sys.version,
        "platform": platform.platform(),
        "embedding_device": "cpu",
        "heldout_answers_present": False,
    }
    try:
        payload = base64.b64decode(SOURCE_B64)  # noqa: F821
        assert hashlib.sha256(payload).hexdigest() == SOURCE_SHA256  # noqa: F821
        with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as archive:
            for member in archive.getmembers():
                path = (TEMP / member.name).resolve()
                if not path.is_relative_to(TEMP.resolve()) or not member.isfile():
                    raise ValueError("unsafe source archive member")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(archive.extractfile(member).read())
        os.chdir(TEMP)
        os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
        inputs = load_inputs(
            Path("/kaggle/input"),
            INPUT_SHA256,  # noqa: F821
            INPUT_CONTENT_SHA256,  # noqa: F821
        )
        assert all(set(r) == {"id", "problem", "solution"} for r in inputs["pool"])
        assert all(
            set(r) == {"id", "question"} for rows in inputs["heldout"].values() for r in rows
        )
        assert len(inputs["pool"]) == 6973
        assert {k: len(v) for k, v in inputs["heldout"].items()} == {
            "gsm8k_val": 500,
            "gsm8k_test": 1319,
            "math500": 500,
            "param_dev": 50,
            "param_test": 204,
        }
        os.environ["PYTHONPATH"] = str(TEMP / "src")
        os.environ["HF_HOME"] = str(TEMP / "huggingface")
        smi = find_nvidia_smi()
        preflight = {
            "nvidia_smi": smi,
            "path": os.environ.get("PATH", ""),
            "nvidia_devices": [str(p) for p in Path("/dev").glob("nvidia*")],
            "driver_present": Path("/proc/driver/nvidia/version").exists(),
        }
        (OUT / "accelerator-preflight.json").write_text(json.dumps(preflight, indent=2) + "\n")
        if smi is None:
            raise RuntimeError(
                "NVIDIA tool absent from PATH and vendor paths; inspect accelerator-preflight.json"
            )
        command([smi], "nvidia-smi.txt", 30)
        names = subprocess.check_output(
            [smi, "--query-gpu=name", "--format=csv,noheader"], text=True
        ).splitlines()
        if not names or any("T4" not in name for name in names):
            raise RuntimeError("T3.4 acceptance requires the authorized T4 accelerator")
        receipt["gpu_names"] = names
        command(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "datasketch==2.0.0",
                "sentence-transformers==6.2.0",
                "pytest",
                "pyyaml",
            ],
            "install.log",
            1200,
        )
        command(
            [
                sys.executable,
                "-m",
                "pytest",
                str(TEMP / "tests/test_decontam.py"),
                str(TEMP / "tests/test_decontam_cli.py"),
                "-q",
                "-p",
                "no:cacheprovider",
                "-o",
                "pythonpath=" + str(TEMP / "src"),
            ],
            "tests.log",
            300,
        )
        # Tests resolve the frozen configuration relative to their working directory.
        sys.path.insert(0, str(TEMP / "src"))
        from tinymath.decontam.cli import load_config, run_export
        from tinymath.decontam.run import ReviewLimitExceeded
        from tinymath.utils.io import write_jsonl

        source = TEMP / "human-projected.jsonl"
        write_jsonl(source, inputs["pool"])
        cfg = load_config(TEMP / "configs/decontam.yaml")
        try:
            summary = run_export(source, inputs["heldout"], cfg, OUT / "result", pool_name="human")
        except ReviewLimitExceeded:
            receipt["status"] = "review_limit_stop"
        else:
            receipt["status"] = "acceptance_run_completed"
            receipt["summary"] = summary
        command([sys.executable, "-m", "pip", "freeze"], "installed.txt", 60)
    except BaseException as error:
        receipt["status"] = "failed"
        receipt["error"] = f"{type(error).__name__}: {error}"
        (OUT / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        receipt["elapsed_seconds"] = time.monotonic() - started
        (OUT / "run.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    main()
