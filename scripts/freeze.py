"""Prepare an unfrozen GSM8K-only plan from locked split metadata and selected checkpoints."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from tinymath.eval.final_eval import (
    FEWSHOT_INPUTS,
    SUBMISSION_CONFIGS,
    checkpoint_digest,
    validate_frozen_document,
)
from tinymath.train.sft import verify_local_snapshot
from tinymath.utils.config import load_yaml
from tinymath.utils.io import sha256_file

ROOT = Path(__file__).resolve().parents[1]


def selected_variant(root, variant, summaries):
    """Validate two real validation summaries; keep the earlier epoch on ties."""
    manifest = sha256_file(root / "data/splits/MANIFEST.json")
    epochs = {}
    for path in summaries:
        result = json.loads(path.read_text(encoding="utf-8"))
        provenance = result["provenance"]
        config = provenance["config"]
        accuracy = result["accuracy"]
        if (
            result["n"] != 500 or result["data_manifest_hash"] != manifest
            or provenance["generation_mode"] != "hf" or config["config_id"] != variant
            or config["split"] != "gsm8k_val" or config["system"] != "default"
            or config["prompt_id"] != "zero_shot" or config["n_fewshot"] != 0
            or type(accuracy) not in (int, float) or not 0 <= accuracy <= 1
            or config["seed"] != 0 or config["batch_size"] != 4
        ):
            raise ValueError(f"{variant}: canonical 500-item validation summary required")
        checkpoint = (root / config["model_path"]).resolve()
        if not checkpoint.is_relative_to((root / "checkpoints" / variant).resolve()):
            raise ValueError(f"{variant}: validation checkpoint outside its canonical directory")
        receipt = json.loads((checkpoint / "training-provenance.json").read_text(encoding="utf-8"))
        epoch = receipt["epoch"]
        digest = checkpoint_digest(checkpoint)
        path_binding = path.parent.with_name(path.parent.name + "-validation-binding.json")
        validation = json.loads(path_binding.read_text(encoding="utf-8"))
        if (
            receipt["scope"] != "production-training" or receipt["config_id"] != variant
            or epoch not in (1, 2) or epoch in epochs
            or validation["summary_sha256"] != sha256_file(path)
            or validation["request"]["config"] != config
            or validation["request"]["checkpoint_sha256"] != digest
            or validation["request"]["split_manifest_sha256"] != manifest
            or validation["request"]["source_commit"] != provenance["git_commit"]
        ):
            raise ValueError(f"{variant}: validation summary and epoch checkpoint differ")
        identity = receipt["run_id"], receipt["data_manifest_hash"]
        epochs[epoch] = (accuracy, checkpoint, digest, identity)
    if set(epochs) != {1, 2} or epochs[1][3] != epochs[2][3]:
        raise ValueError(f"{variant}: both epochs must come from the same training run")
    epoch = min(epochs, key=lambda item: (-epochs[item][0], item))
    accuracy, checkpoint, digest, _ = epochs[epoch]
    return {"path": checkpoint.relative_to(root).as_posix(), "sha256": digest}, epoch, accuracy


def selected_study_variant(root, variant):
    """Use the exact study receipt adopted in the D6 change log."""
    evidence = root / "results/runs/five-epoch-validation-study-20261209.json"
    decision = (root / "DECISIONS.md").read_text(encoding="utf-8")
    if "D6 submission checkpoint selection" not in decision or sha256_file(evidence) not in decision:
        raise ValueError("Five-epoch selection requires the adopted evidence digest")
    results = json.loads(evidence.read_bytes())
    study = results["models"][variant.lower()]["five_epoch_study"]
    scores = study["scores"]
    if (results["scope"] != "gsm8k-validation-only" or results["seed"] != 0
            or [row["epoch"] for row in scores] != list(range(1, 6))
            or any(row["n"] != 500 or type(row["correct"]) is not int
                   or not 0 <= row["correct"] <= 500 for row in scores)):
        raise ValueError("Complete five-epoch validation evidence required")
    winner = min(scores, key=lambda row: (-row["correct"], row["epoch"]))
    epoch = winner["epoch"]
    path = f"checkpoints/{variant}/study/epoch-{epoch}"
    if study["selected_epoch"] != epoch or checkpoint_digest(root / path) != winner["checkpoint_sha256"]:
        raise ValueError("Adopted study checkpoint does not match the validation winner")
    return {"path": path, "sha256": winner["checkpoint_sha256"]}, epoch, winner["correct"] / 500


def prepare(root, snapshot, v2, v3b, *, adopted_study=False):
    student = load_yaml(root / "configs/revisions.yaml")["models"]["student"]
    snapshot = snapshot.resolve()
    if not snapshot.is_relative_to((root / "checkpoints").resolve()):
        raise ValueError("Place the pinned original snapshot under checkpoints/")
    receipt = root / "results/runs/t26-pinned-snapshot-20261128.json"
    verify_local_snapshot(snapshot, json.loads(receipt.read_text()), student["sha"])
    baseline = {
        "path": snapshot.relative_to(root).as_posix(), "sha256": checkpoint_digest(snapshot),
    }
    if adopted_study:
        v2_binding, v2_epoch, v2_accuracy = selected_study_variant(root, "V2")
        v3_binding, v3_epoch, v3_accuracy = selected_study_variant(root, "V3b")
    else:
        v2_binding, v2_epoch, v2_accuracy = selected_variant(root, "V2", v2)
        v3_binding, v3_epoch, v3_accuracy = selected_variant(root, "V3b", v3b)
    bindings = {"V2": v2_binding, "V3b": v3_binding}
    source = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    splits = root / "data/splits/MANIFEST.json"
    files = {e["path"]: e for e in json.loads(splits.read_text())["files"]}
    test = files["gsm8k_test.jsonl"]
    plan = {
        "schema_version": 2,
        "tokenizer_revision": student["sha"],
        "datasets": {"gsm8k_test": {"path": "data/splits/gsm8k_test.jsonl",
                                   "rows": test["rows"], "sha256": test["sha256"]}},
        "fewshot_inputs": {
            name: {"path": rel, "sha256": sha256_file(root / rel)}
            for name, rel in FEWSHOT_INPUTS.items()
        },
        "selection": {
            "V2": {"epoch": v2_epoch, "validation_accuracy": v2_accuracy},
            "V3b": {"epoch": v3_epoch, "validation_accuracy": v3_accuracy},
            "best_trained": "V2" if v2_accuracy >= v3_accuracy - 0.005 else "V3b",
        },
        "configs": [
            {
                "config_id": variant, "kind": "model_only", "prompt_id": prompt,
                "system": "default", "n_fewshot": fewshot, "seeds": [0],
                "revision": student["sha"], "scorer_commit": source,
                "prompt_config_sha256": sha256_file(root / "configs/prompts.yaml"),
                "checkpoints": {"0": bindings.get(variant, baseline)},
                "decoding": {"engine": "hf", "batch_size": 4, "max_new_tokens": 512,
                             "temperature": 0, "stop": "eos"},
            }
            for variant, (prompt, fewshot) in SUBMISSION_CONFIGS.items()
        ],
    }
    for name in ("ids", "training"):
        item = plan["fewshot_inputs"][name]
        if files[Path(item["path"]).name]["sha256"] != item["sha256"]:
            raise ValueError("Five-shot inputs differ from the locked split manifest")
    validate_frozen_document(plan)
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--v2", nargs=2, type=Path, metavar="VALIDATION_SUMMARY")
    parser.add_argument("--v3b", nargs=2, type=Path, metavar="VALIDATION_SUMMARY")
    parser.add_argument("--adopted-study", action="store_true")
    args = parser.parse_args()
    if args.adopted_study and (args.v2 or args.v3b):
        parser.error("--adopted-study cannot be combined with two-epoch summaries")
    if not args.adopted_study and not (args.v2 and args.v3b):
        parser.error("supply --adopted-study or both sets of two-epoch summaries")
    try:
        print(json.dumps(prepare(ROOT, args.snapshot, args.v2, args.v3b, adopted_study=args.adopted_study), indent=2, sort_keys=True))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(f"FREEZE DRAFT STOPPED: {error}", file=sys.stderr)
        return 10
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
