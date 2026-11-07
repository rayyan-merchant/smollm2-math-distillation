"""Bounded, private Kaggle T0.2 acceptance run; retains only small evidence files."""

import base64
import datetime as dt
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
import threading
import time
import traceback
from pathlib import Path

SOURCE_COMMIT = 'f74feb4961b44268dbe0fef9446601d30df3b7b5'
STUDENT_REVISION = "a10cc1512eabd3dde888204e902eca88bddb4951"
SOURCE_ARCHIVE_SHA256 = '1b99471eca7b9ab1e00290cd6fe56de92f3b5942b95138a31786105155c8f320'
SOURCE_ARCHIVE = (
    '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'
    '9V9w/T+l3adyAMgAAA=='
)
TEMP = Path("/kaggle/temp/tinymath-t02")
OUTPUT = Path("/kaggle/working/tinymath-t02-evidence")


def run(command: list[str], log: Path, timeout: int = 1500) -> None:
    """Stream live setup output while preserving the exact failure log."""
    with log.open("w", encoding="utf-8") as stream:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, bufsize=1, start_new_session=True)
        timer = threading.Timer(timeout, lambda: os.killpg(process.pid, signal.SIGKILL))
        timer.start()
        try:
            for line in process.stdout:
                print(line, end="", flush=True)
                stream.write(line)
                stream.flush()
            code = process.wait(timeout=timeout)
            if code:
                raise subprocess.CalledProcessError(code, command)
        finally:
            timer.cancel()
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()


def main() -> None:
    started = time.monotonic()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    TEMP.mkdir(parents=True, exist_ok=True)
    receipt = {
        "started_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "source_commit": SOURCE_COMMIT, "source_archive_sha256": SOURCE_ARCHIVE_SHA256,
        "student_smoke_revision": STUDENT_REVISION,
        "python_version": sys.version, "platform": platform.platform(),
        "status": "running", "completed_environments": [],
    }
    try:
        gpu = subprocess.run(["nvidia-smi"], check=True, capture_output=True, text=True).stdout
        (OUTPUT / "nvidia-smi.txt").write_text(gpu, encoding="utf-8")
        print(gpu, flush=True)
        os.environ.update({
            "CUDA_VISIBLE_DEVICES": "0", "HF_HOME": str(TEMP / "cache/huggingface"),
            "PYTHONPYCACHEPREFIX": str(TEMP / "cache/pycache"),
            "UV_CACHE_DIR": str(TEMP / "cache/uv"), "UV_NO_CACHE": "1",
            "PIP_NO_CACHE_DIR": "1", "PYTHONUNBUFFERED": "1",
        })
        repo = TEMP / "repo"
        archive_bytes = base64.b64decode(SOURCE_ARCHIVE)
        if hashlib.sha256(archive_bytes).hexdigest() != SOURCE_ARCHIVE_SHA256:
            raise RuntimeError("Source bundle hash mismatch")
        with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:gz") as archive:
            for member in archive.getmembers():
                destination = (repo / member.name).resolve()
                if not destination.is_relative_to(repo.resolve()):
                    raise RuntimeError("Unexpected source bundle path")
                if member.isfile():
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_bytes(archive.extractfile(member).read())
                elif not member.isdir():
                    raise RuntimeError("Source bundle contains a non-regular file")
        tools = TEMP / "tools"
        run([sys.executable, "-m", "pip", "install", "--target", str(tools), "uv"],
            OUTPUT / "tools.log")
        os.environ["PATH"] = str(tools / "bin") + os.pathsep + os.environ["PATH"]
        os.environ["PYTHONPATH"] = str(tools) + os.pathsep + os.environ.get("PYTHONPATH", "")
        receipt["uv_version"] = subprocess.check_output(["uv", "--version"], text=True).strip()
        for mode in ["train", "serve"]:
            run(["bash", str(repo / "setup_gpu.sh"), mode, "--resolve", "--revision",
                 STUDENT_REVISION, "--env-root", str(TEMP / "environments")],
                OUTPUT / f"{mode}.log")
            for name in [f"{mode}.txt", f"{mode}.metadata.json"]:
                shutil.copy2(repo / "envs" / name, OUTPUT / name)
            shutil.copy2(repo / "envs/reports" / f"{mode}.json", OUTPUT / f"{mode}.report.json")
            receipt["completed_environments"].append(mode)
            # Release the first stack before installing the second; caches stay out of outputs.
            environment = (TEMP / "environments" / f"env-{mode}").resolve()
            if not environment.is_relative_to(TEMP.resolve()):
                raise RuntimeError("Unexpected environment cleanup path")
            shutil.rmtree(environment)
        receipt["status"] = "passed"
    except BaseException as error:
        receipt["status"] = "failed"
        receipt["error"] = f"{type(error).__name__}: {error}"
        (OUTPUT / "failure.txt").write_text(traceback.format_exc(), encoding="utf-8")
        raise
    finally:
        receipt["finished_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
        receipt["elapsed_seconds"] = time.monotonic() - started
        (OUTPUT / "run.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(receipt, indent=2), flush=True)


if __name__ == "__main__":
    main()
