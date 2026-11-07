"""Create isolated Kaggle environments and freeze only observed, tested installs."""

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tinymath.utils.io import atomic_write_text  # noqa: E402


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def frozen_requirements(python: Path) -> bytes:
    result = subprocess.run(
        [str(python), "-m", "pip", "freeze", "--all", "--exclude-editable"],
        check=True, capture_output=True, text=True,
    )
    lines = [line.strip() for line in result.stdout.splitlines()
             if line.strip() and not line.startswith("#")]
    if not lines or any(not re.fullmatch(r"[A-Za-z0-9_.-]+==\S+", line) for line in lines):
        raise ValueError("Freeze needs portable exact versions, not local paths or editable URLs")
    return ("\n".join(sorted(lines, key=str.lower)) + "\n").encode("utf-8")


def freeze(mode: str, python: Path, envs: Path = ROOT / "envs") -> Path:
    report = json.loads((envs / "reports" / f"{mode}.json").read_text(encoding="utf-8"))
    requirements = frozen_requirements(python)
    expected = {
        "mode": mode, "status": "passed", "gpu_smoke": True, "system": "Linux",
        "python_executable": str(python.absolute()),
        "requirements_sha256": digest(requirements),
        "inputs_sha256": digest((envs / f"{mode}.in").read_bytes()),
    }
    if any(report.get(key) != value for key, value in expected.items()):
        raise ValueError("Smoke evidence is missing, failed or stale; rerun the target environment")
    destination = envs / f"{mode}.txt"
    atomic_write_text(destination, requirements.decode("utf-8"))
    atomic_write_text(
        envs / f"{mode}.metadata.json", json.dumps(report, indent=2, sort_keys=True) + "\n",
    )
    return destination


def replay_requirements(mode: str, envs: Path = ROOT / "envs") -> Path:
    path = envs / f"{mode}.txt"
    if not path.exists():
        raise FileNotFoundError(f"{path} is not frozen yet. First run with --resolve on Kaggle T4.")
    metadata = json.loads((envs / f"{mode}.metadata.json").read_text(encoding="utf-8"))
    if (metadata.get("status") != "passed" or metadata.get("gpu_smoke") is not True
            or metadata.get("system") != "Linux" or metadata.get("mode") != mode):
        raise ValueError("Lock metadata does not describe a passed Linux GPU smoke test")
    if metadata["requirements_sha256"] != digest(path.read_bytes()):
        raise ValueError("Frozen requirements hash mismatch")
    if metadata["inputs_sha256"] != digest((envs / f"{mode}.in").read_bytes()):
        raise ValueError("Environment inputs changed; resolve and test again before freezing")
    if metadata["python_minor"] != list(sys.version_info[:2]):
        raise ValueError("Use the Python major/minor recorded in the lock metadata")
    return path


def setup(mode: str, env_root: Path, resolve: bool, revision: str) -> None:
    if platform.system() != "Linux" or not (3, 11) <= sys.version_info[:2] <= (3, 14):
        raise RuntimeError("Run setup on Linux with Python 3.11-3.14 (Kaggle), not Windows")
    if not re.fullmatch(r"[a-fA-F0-9]{40}", revision):
        raise ValueError("--revision must be a pinned student commit SHA for the smoke test")
    env_root = env_root.resolve()
    if env_root.is_relative_to(ROOT):
        raise ValueError("Keep large GPU environments outside the git checkout")
    requirements = ROOT / "envs" / f"{mode}.in" if resolve else replay_requirements(mode)
    uv = shutil.which("uv")
    if uv is None:
        raise RuntimeError("Install the uv CLI first: python3 -m pip install uv")
    environment = env_root / f"env-{mode}"
    python = environment / "bin" / "python"
    if not python.exists():
        subprocess.run(
            [uv, "venv", "--python", sys.executable, "--seed", str(environment)], check=True,
        )
    # vLLM owns its torch dependencies; never reuse Kaggle's notebook site-packages.
    subprocess.run(
        [uv, "pip", "install", "--python", str(python), "--torch-backend", "auto",
         "-r", str(requirements)], check=True,
    )
    subprocess.run([str(python), "-m", "pip", "install", "--no-deps", "-e", str(ROOT)], check=True)
    subprocess.run([str(python), "-m", "pip", "check"], check=True)
    if not resolve and frozen_requirements(python) != requirements.read_bytes():
        raise RuntimeError("Installed packages differ from the lock; use a fresh --env-root")
    os.environ.setdefault("HF_HOME", "/kaggle/working/tinymath-cache/huggingface")
    subprocess.run(
        [str(python), str(ROOT / "envs/smoke.py"), mode, "--revision", revision], check=True,
    )
    if resolve:
        print(freeze(mode, python))
    print(f"Use {python} for {mode} jobs; HF_HOME={os.environ['HF_HOME']}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ["setup", "freeze"]:
        sub = commands.add_parser(command)
        sub.add_argument("mode", choices=["train", "serve", "all"] if command == "setup"
                         else ["train", "serve"])
        sub.add_argument("--env-root", type=Path,
                         default=Path(os.environ.get(
                             "TINYMATH_ENV_ROOT", "/kaggle/working/tinymath-envs")))
        if command == "setup":
            sub.add_argument("--resolve", action="store_true",
                             help="Initial install from .in; freeze only after passing GPU smoke")
            sub.add_argument("--revision", required=True, help="Pinned student SHA for smoke only")
    args = parser.parse_args()
    if args.command == "setup":
        for mode in ["train", "serve"] if args.mode == "all" else [args.mode]:
            setup(mode, args.env_root, args.resolve, args.revision)
    else:
        print(freeze(args.mode, args.env_root / f"env-{args.mode}" / "bin/python"))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, FileNotFoundError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from error
