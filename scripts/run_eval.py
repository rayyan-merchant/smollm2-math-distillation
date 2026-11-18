"""Run one configured validation evaluation (human-run for real engines)."""

import argparse
import subprocess
import sys
from pathlib import Path

from tinymath.eval.evaluator import EvalConfig, run_eval
from tinymath.utils.config import load_yaml


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    cfg = EvalConfig(**load_yaml(args.config))
    root = Path(__file__).resolve().parents[1]
    ready = subprocess.run(
        [sys.executable, str(root / "scripts/coord/check_ready.py"), "T2.5"], check=False,
    )
    if ready.returncode not in (0, 20):
        raise SystemExit(ready.returncode)
    for path in run_eval(cfg):
        print(path)


if __name__ == "__main__":
    main()
