"""HUMAN ONLY: execute one frozen final config/seed after Gate D."""

import argparse
import os

from tinymath.eval.final_eval import run_final


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config-id", required=True)
    parser.add_argument("--seed", required=True, type=int)
    args = parser.parse_args()
    os.environ["TINYMATH_FINAL"] = "1"
    for path in run_final(args.config_id, args.seed):
        print(path)


if __name__ == "__main__":
    main()
