"""Build and validate the deterministic GSM8K splits."""

import argparse
from pathlib import Path

from tinymath.data.splits import run


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument("--out", type=Path, default=Path("data/splits"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    run(args.raw, args.out, args.seed)
