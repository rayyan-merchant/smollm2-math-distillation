"""Submit an authorized V6 job once from the designated local host."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from tinymath.agent.loop import Config
from tinymath.agent.runtime import ROOT, validate_authorization
from tinymath.agent.v6_validation import reserve_launch

QUALIFICATION_KERNEL = "rayyannmerchant/tinymath-v6-synthetic-qualification"
VALIDATION_KERNEL = "rayyannmerchant/tinymath-v6-validation"
VALIDATION_DATASET = "rayyannmerchant/tinymath-epoch-val-input-20261208"
CHECKPOINT_SOURCE = "rayyannmerchant/tinymath-five-epoch-v2-seed0-20261209"
PLACEHOLDER = "__V6_AUTHORIZATION_JSON__"
JOURNAL = Path.home() / ".tinymath" / "v6-kaggle-submissions"


def submit(root, template, envelope):
    validate_authorization(envelope, Config(), root)
    payload = template.read_bytes()
    qualification = envelope["purpose"] == "synthetic_qualification"
    worker_seconds, provider_seconds = (600, 900) if qualification else (5400, 6000)
    if (
        envelope.get("submission_protocol") != "local-kaggle-v1"
        or envelope["mode"] != "shared"
        or tuple(envelope.get(key) for key in (
            "max_wall_seconds", "provider_max_seconds", "automatic_retries", "paid_budget_usd",
        )) != (worker_seconds, provider_seconds, 0, 0)
        or hashlib.sha256(payload).hexdigest() != envelope.get("kaggle_runner_sha256")
    ):
        raise PermissionError("exact local Kaggle runner and submission bounds required")
    source = payload.decode("utf-8")
    if source.count(PLACEHOLDER) != 1:
        raise ValueError("runner must have exactly one authorization placeholder")
    with TemporaryDirectory(prefix="tinymath-v6-kaggle-") as staging:
        stage = Path(staging)
        (stage / "run.py").write_text(
            source.replace(PLACEHOLDER, repr(json.dumps(envelope))), encoding="utf-8",
        )
        metadata = {
            "id": QUALIFICATION_KERNEL if qualification else VALIDATION_KERNEL,
            "title": (
                "TinyMath V6 Synthetic Qualification" if qualification else "TinyMath V6 Validation"
            ),
            "code_file": "run.py",
            "language": "python",
            "kernel_type": "script",
            "is_private": True,
            "enable_gpu": True,
            "enable_internet": True,
            "dataset_sources": [] if qualification else [VALIDATION_DATASET],
            "kernel_sources": (
                [CHECKPOINT_SOURCE] if qualification else [CHECKPOINT_SOURCE, QUALIFICATION_KERNEL]
            ),
            "competition_sources": [],
            "model_sources": [],
        }
        (stage / "kernel-metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
        reserve_launch(JOURNAL, envelope)
        subprocess.run(
            ["kaggle", "kernels", "push", "-p", staging, "--accelerator",
             "NvidiaTeslaT4", "--timeout", str(provider_seconds)],
            check=True, timeout=120,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--runner-template", type=Path, required=True)
    args = parser.parse_args()
    subprocess.run(["git", "fetch", "origin", "main"], cwd=ROOT, check=True, timeout=60)
    submit(ROOT, args.runner_template, json.loads(args.authorization.read_bytes()))


if __name__ == "__main__":
    main()
