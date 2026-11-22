"""Private, bounded T2.5 GPU acceptance worker with small saved receipts.

The staging builder prepends SOURCE_COMMIT, PAYLOAD_SHA256 and PART_COUNT.
Payloads contain committed source and the unchanged private HO-06 split export.
"""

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
import time
import traceback
from pathlib import Path

TEMP = Path("/kaggle/temp/tinymath-t25")
OUTPUT = Path("/kaggle/working/tinymath-t25-evidence")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def use_bootstrap_tools(tools):
    # uv's native executable needs PATH only. Exposing its distribution through
    # PYTHONPATH would shadow the target environment's independently pinned uv.
    os.environ["PATH"] = str(tools / "bin") + os.pathsep + os.environ["PATH"]
    os.environ.pop("PYTHONPATH", None)


def run(command, name, *, cwd=None, timeout=1200):
    with (OUTPUT / name).open("w", encoding="utf-8") as stream:
        process = subprocess.Popen(
            command, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT,
            start_new_session=True,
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


def unpack():
    parts = sorted(Path("/kaggle/input").rglob("tinymath-t25-part-*.bin"), key=lambda p: p.name)
    if [p.name for p in parts] != [
        f"tinymath-t25-part-{i:03d}.bin" for i in range(PART_COUNT)  # noqa: F821
    ]:
        raise RuntimeError("private input chunks are missing or duplicated")
    payload = b"".join(path.read_bytes() for path in parts)
    if hashlib.sha256(payload).hexdigest() != PAYLOAD_SHA256:  # noqa: F821
        raise RuntimeError("payload SHA256 mismatch")
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as archive:
        for member in archive.getmembers():
            path = (TEMP / "input" / member.name).resolve()
            if not path.is_relative_to((TEMP / "input").resolve()) or not member.isfile():
                raise RuntimeError("unexpected payload member")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(archive.extractfile(member).read())


def export_results(repo, engine, mode):
    run_id = f"smoke_{engine}_lr0_s0"
    source = repo / "results/predictions" / run_id
    summary = json.loads((source / "summary.json").read_text())
    provenance = summary["provenance"]
    config = provenance["config"]
    rows = [json.loads(line) for line in (source / "predictions.jsonl").read_text().splitlines()]
    # Inspect only validation IDs. The test export is used solely for opaque
    # whole-handoff hash verification by the existing coordination guard.
    with (repo / "data/splits/gsm8k_val.jsonl").open() as stream:
        expected_ids = [json.loads(next(stream))["id"] for _ in range(20)]
    assert summary["n"] == len(rows) == 20
    assert [row["id"] for row in rows] == expected_ids
    assert provenance["generation_mode"] == engine
    assert provenance["git_commit"] == SOURCE_COMMIT  # noqa: F821
    assert "T4" in provenance["gpu_type"]
    assert config["split"] == "gsm8k_val" and config["max_new_tokens"] == 512
    assert config["temperature"] == 0 and config["n_items"] == 20
    assert summary["predictions_sha256"] == digest(source / "predictions.jsonl")
    target = OUTPUT / engine
    shutil.copytree(source, target)
    shutil.copy2(repo / "results/runs" / f"{run_id}.json", target / "runlog.json")
    shutil.copy2(repo / "envs/reports" / f"{mode}.json", target / "environment.json")
    return {"run_id": run_id, "n": 20, "ids": expected_ids,
            "predictions_sha256": summary["predictions_sha256"],
            "summary_sha256": digest(source / "summary.json")}


def main():
    TEMP.mkdir(parents=True, exist_ok=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()

    def runtime_expired(signum, frame):
        raise TimeoutError("acceptance worker exceeded its 3500-second budget")

    signal.signal(signal.SIGALRM, runtime_expired)
    signal.alarm(3500)
    receipt = {
        "source_commit": SOURCE_COMMIT, "payload_sha256": PAYLOAD_SHA256,  # noqa: F821
        "worker_sha256": digest(Path(__file__)),
        "started_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "executor": "rayyan", "readiness_role": "rija (task owner)",
        "python": sys.version, "platform": platform.platform(),
        "status": "running", "completed_engines": {},
    }
    try:
        if sys.version_info[:2] != (3, 13):
            raise RuntimeError("locked environments require Python 3.13")
        unpack()
        os.environ.update({
            "CUDA_VISIBLE_DEVICES": "0", "HF_HOME": str(TEMP / "huggingface"),
            "PYTHONPYCACHEPREFIX": str(TEMP / "pycache"),
            "UV_CACHE_DIR": str(TEMP / "uv-cache"), "UV_NO_CACHE": "1",
            "PIP_NO_CACHE_DIR": "1", "PYTHONUNBUFFERED": "1",
            # Used for the unchanged read-only T2.5 readiness guard. This worker
            # writes no task states, signatures, acknowledgements or handoffs.
            "TINYMATH_LEAD": "rija",
        })
        repo = TEMP / "repo"
        run(["git", "clone", "--branch", "main", str(TEMP / "input/source.bundle"), str(repo)],
            "clone.log")
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
        assert head == SOURCE_COMMIT  # noqa: F821
        shutil.copytree(TEMP / "input/data/splits", repo / "data/splits", dirs_exist_ok=True)
        receipt["split_source"] = json.loads((TEMP / "input/hf-revision.json").read_text())
        run(["nvidia-smi"], "nvidia-smi.txt")
        tools = TEMP / "tools"
        run([sys.executable, "-m", "pip", "install", "--target", str(tools), "uv"], "tools.log")
        use_bootstrap_tools(tools)
        revision = "a10cc1512eabd3dde888204e902eca88bddb4951"
        for engine, mode in [("hf", "train"), ("vllm", "serve")]:
            run(["bash", str(repo / "setup_gpu.sh"), mode, "--revision", revision,
                 "--env-root", str(TEMP / "environments")], f"{engine}-setup.log", cwd=repo)
            python = TEMP / f"environments/env-{mode}/bin/python"
            run([str(python), "scripts/coord/check_ready.py", "T2.5"],
                f"{engine}-readiness.log", cwd=repo, timeout=120)
            run([str(python), "-m", "tinymath.eval.discover_evaluator", "--engine", engine],
                f"{engine}-discovery.json", cwd=repo, timeout=120)
            run([str(python), "scripts/run_eval.py", "--config",
                 f"configs/eval/base_val20_{engine}.yaml"],
                f"{engine}-eval.log", cwd=repo, timeout=900)
            receipt["completed_engines"][engine] = export_results(repo, engine, mode)
            environment = TEMP / f"environments/env-{mode}"
            assert environment.resolve().is_relative_to(TEMP.resolve())
            shutil.rmtree(environment)
            print(engine, "real 20-item acceptance passed", flush=True)
        assert (
            receipt["completed_engines"]["hf"]["ids"]
            == receipt["completed_engines"]["vllm"]["ids"]
        )
        receipt["status"] = "passed"
    except BaseException as error:
        receipt["status"] = "failed"
        receipt["error"] = f"{type(error).__name__}: {error}"
        (OUTPUT / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        receipt["finished_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
        receipt["elapsed_seconds"] = time.monotonic() - started
        (OUTPUT / "run.json").write_text(json.dumps(receipt, indent=2) + "\n")
        print(json.dumps(receipt, indent=2), flush=True)


if __name__ == "__main__":
    main()
