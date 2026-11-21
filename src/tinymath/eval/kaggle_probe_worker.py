"""Private bounded Kaggle bootstrap, staged with a sealed prompt/source payload."""

import base64
import datetime as dt
import hashlib
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import traceback
import zipfile
from pathlib import Path

PAYLOAD_B64 = globals().get("PAYLOAD_B64", "")
PAYLOAD_SHA256 = globals().get("PAYLOAD_SHA256", "")

TEMP = Path("/kaggle/temp/tinymath-rija-probes")
OUTPUT = Path("/kaggle/working/tinymath-rija-probes")


def unpack(payload, expected_sha256, destination):
    if hashlib.sha256(payload).hexdigest() != expected_sha256:
        raise ValueError("staged payload hash mismatch")
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        if sum(i.file_size for i in archive.infolist()) > 2_000_000:
            raise ValueError("source/prompt package exceeds bound")
        for item in archive.infolist():
            relative = Path(item.filename)
            target = destination / relative
            if (
                relative.is_absolute()
                or ".." in relative.parts
                or item.is_dir()
                or not target.resolve().is_relative_to(destination.resolve())
            ):
                raise ValueError("unsafe payload member")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(item))
    manifest = json.loads((destination / "SOURCE.json").read_text())
    for relative, expected in manifest["files"].items():
        actual = hashlib.sha256((destination / relative).read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError("packaged source/input hash mismatch")
    return manifest


def run(command, name, *, cwd=None, timeout=1200):
    with (OUTPUT / name).open("w") as stream:
        process = subprocess.Popen(
            command, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True
        )
        try:
            code = process.wait(timeout=timeout)
            if code:
                raise subprocess.CalledProcessError(code, command)
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
    print(name, "passed", flush=True)


def use_bootstrap_tools(tools):
    os.environ["PATH"] = str(tools / "bin") + os.pathsep + os.environ["PATH"]
    os.environ.pop("PYTHONPATH", None)


def main():
    TEMP.mkdir(parents=True, exist_ok=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()

    def expired(signum, frame):
        raise TimeoutError("private GPU worker exceeded its 1800-second bound")

    signal.signal(signal.SIGALRM, expired)
    signal.alarm(1800)
    receipt = {
        "status": "running",
        "executor": "rija agent with explicit Rija authorization",
        "started_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "worker_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "payload_sha256": PAYLOAD_SHA256,
    }  # noqa: F821
    try:
        if sys.version_info[:2] != (3, 13):
            raise RuntimeError("original locked environment requires Python 3.13")
        manifest = unpack(base64.b64decode(PAYLOAD_B64), PAYLOAD_SHA256, TEMP / "payload")  # noqa: F821
        receipt["source"] = manifest
        repo = TEMP / "payload/repo"
        os.environ.update(
            {
                "CUDA_VISIBLE_DEVICES": "0",
                "HF_HOME": str(TEMP / "hf"),
                "PYTHONPYCACHEPREFIX": str(TEMP / "pycache"),
                "UV_CACHE_DIR": str(TEMP / "uv-cache"),
                "UV_NO_CACHE": "1",
                "PIP_NO_CACHE_DIR": "1",
                "PYTHONUNBUFFERED": "1",
            }
        )
        os.environ.pop("PYTHONPATH", None)
        run(["nvidia-smi"], "nvidia-smi.txt", timeout=30)
        tools = TEMP / "tools"
        run([sys.executable, "-m", "pip", "install", "--target", str(tools), "uv"], "tools.log")
        # Native uv executable only; never let bootstrap packages shadow the frozen environment.
        use_bootstrap_tools(tools)
        revision = json.loads((TEMP / "payload/prompts.json").read_text())["requests"][0]["config"][
            "revision"
        ]
        run(
            [
                "bash",
                str(repo / "setup_gpu.sh"),
                "train",
                "--revision",
                revision,
                "--env-root",
                str(TEMP / "environments"),
            ],
            "setup.log",
            cwd=repo,
            timeout=1200,
        )
        python = TEMP / "environments/env-train/bin/python"
        run(
            [
                str(python),
                "-m",
                "tinymath.eval.kaggle_probe_task",
                "--input",
                str(TEMP / "payload/prompts.json"),
                "--out",
                str(OUTPUT / "generation"),
            ],
            "generation.log",
            cwd=repo,
            timeout=500,
        )
        result = json.loads((OUTPUT / "generation/generation.json").read_text())
        if result["status"] != "passed":
            raise RuntimeError("both generation probes did not finish")
        receipt["status"] = "passed"
    except BaseException as error:
        receipt.update(status="failed", error_type=type(error).__name__, error=str(error))
        (OUTPUT / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        signal.alarm(0)
        receipt.update(
            finished_at=dt.datetime.now(dt.timezone.utc).isoformat(),
            elapsed_seconds=time.monotonic() - started,
        )
        (OUTPUT / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        if (TEMP / "environments").exists():
            shutil.rmtree(TEMP / "environments")
        print(json.dumps({k: v for k, v in receipt.items() if k != "source"}, indent=2), flush=True)


if __name__ == "__main__":
    main()
