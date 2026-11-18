#!/usr/bin/env python3
"""Fine-tune the pinned student, or check an SFT configuration offline."""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tinymath.train.sft import run_training, validate_config  # noqa: E402
from tinymath.utils.config import load_yaml  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/train/base.yaml")
    parser.add_argument("--seed", type=int, choices=(0, 1, 2), default=0)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--mode", choices=("train", "dry-run", "overfit"), default="train")
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--check-config", action="store_true")
    args = parser.parse_args()
    if args.check_config:
        validate_config(load_yaml(args.config))
        print(args.config)
    else:
        print(run_training(
            args.config, root=ROOT, seed=args.seed, out=args.out,
            mode=args.mode, resume=args.resume,
        ))


if __name__ == "__main__":
    main()
