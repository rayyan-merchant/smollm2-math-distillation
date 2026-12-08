"""Prepare or run a review-bound GSM8K validation configuration."""

import argparse
import json
import os
import subprocess
import sys
from dataclasses import asdict, replace
from pathlib import Path

from tinymath.eval.evaluator import EvalConfig, run_eval
from tinymath.eval.final_eval import SUBMISSION_CONFIGS, checkpoint_digest
from tinymath.train.orchestration import validate_launch_file
from tinymath.train.sft import verify_local_snapshot
from tinymath.utils.config import load_yaml
from tinymath.utils.io import atomic_write_text, sha256_file

ROOT = Path(__file__).resolve().parents[1]


def validation_request(cfg, root):
    student = load_yaml(root / "configs/revisions.yaml")["models"]["student"]
    if (
        cfg.config_id not in SUBMISSION_CONFIGS
        or (cfg.prompt_id, cfg.n_fewshot) != SUBMISSION_CONFIGS[cfg.config_id]
        or cfg.split != "gsm8k_val" or cfg.engine != "hf" or cfg.system != "default"
        or cfg.revision != student["sha"] or cfg.batch_size != 4 or cfg.seed != 0
        or cfg.n_items not in (None, 500)
    ):
        raise PermissionError("Validation must use an exact current-scope GSM8K configuration")
    checkpoint = (root / cfg.model_path).resolve()
    allowed = root / "checkpoints"
    if cfg.config_id in ("V2", "V3b"):
        allowed = allowed / cfg.config_id
    if not checkpoint.is_relative_to(allowed.resolve()) or not checkpoint.is_dir():
        raise FileNotFoundError(f"Restore the local {cfg.config_id} checkpoint under {allowed}")
    if cfg.config_id not in ("V2", "V3b"):
        receipt = root / "results/runs/t26-pinned-snapshot-20261128.json"
        verify_local_snapshot(checkpoint, json.loads(receipt.read_text()), student["sha"])
    cfg = replace(cfg, model_path=checkpoint.relative_to(root).as_posix())
    return cfg, {
        "scope": "gsm8k-validation",
        "source_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True,
        ).strip(),
        "config": asdict(cfg),
        "checkpoint_sha256": checkpoint_digest(checkpoint),
        "split_manifest_sha256": sha256_file(root / "data/splits/MANIFEST.json"),
        "prompt_sha256": sha256_file(root / "configs/prompts.yaml"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--request-only", action="store_true")
    parser.add_argument("--authorization", type=Path)
    parser.add_argument("--authorization-sha256")
    args = parser.parse_args()
    try:
        if not args.request_only and (not args.authorization or not args.authorization_sha256):
            raise PermissionError("Inspect --request-only and obtain a separate hashed LAUNCH")
        if subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"],
                                   cwd=ROOT).strip():
            raise PermissionError("Validation requires clean committed source")
        cfg, request = validation_request(EvalConfig(**load_yaml(args.config)), ROOT)
        if args.request_only:
            print(json.dumps(request, indent=2, sort_keys=True))
            return 0
        if os.environ.get("TINYMATH_SKIP_FETCH"):
            raise PermissionError("Normal coordination freshness is required")
        validate_launch_file(args.authorization, args.authorization_sha256, request, root=ROOT)
        ready = subprocess.run(
            [sys.executable, str(ROOT / "scripts/coord/check_ready.py"), "T2.5"], cwd=ROOT,
            check=False,
        )
        if ready.returncode not in (0, 20):
            return ready.returncode
        if Path(os.environ.get("TINYMATH_ROOT", ROOT)).resolve() != ROOT:
            raise PermissionError("Evaluation and data loader roots must match")
        os.chdir(ROOT)
        predictions, summary = run_eval(cfg)
        if request != validation_request(cfg, ROOT)[1]:
            raise PermissionError("Validation source or checkpoint changed during the run")
        receipt = summary.parent.with_name(summary.parent.name + "-validation-binding.json")
        atomic_write_text(receipt, json.dumps({
            "request": request, "summary_sha256": sha256_file(summary),
            "authorization_sha256": args.authorization_sha256,
        }, sort_keys=True, indent=2) + "\n")
        for path in (predictions, summary, receipt):
            print(path)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(f"VALIDATION STOPPED: {error}", file=sys.stderr)
        return 10
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
