"""CPU-only T2.8 preparation. This is not a submission or inference entry point."""

import argparse
import importlib.metadata
import json
import os
import subprocess
import sys
from pathlib import Path

import yaml

from tinymath.utils.config import independent_leads, lead_allowed
from tinymath.eval import baselines
from tinymath.eval.canonical_hf import REVISION, ROOT, SETTINGS, digest, file_hash, verify_files
from tinymath.eval.scoring_policy import SCORING_SOURCES
from tinymath.utils.config import load_yaml
from tinymath.utils.io import atomic_write_text

SOURCES = tuple(sorted({*SCORING_SOURCES,
    "src/tinymath/eval/baselines.py", "src/tinymath/eval/baseline_prepare.py",
    "src/tinymath/eval/baseline_runtime.py", "src/tinymath/eval/hf_prepare.py",
    "src/tinymath/eval/evaluator.py", "src/tinymath/data/loaders.py",
    "src/tinymath/data/gsm8k_convert.py", "src/tinymath/utils/config.py",
    "src/tinymath/utils/tokens.py", "src/tinymath/utils/runlog.py",
    "src/tinymath/utils/seeds.py", "configs/prompts.yaml", "configs/revisions.yaml",
    "results/runs/t211-canonical-hf-qualification-20261130/worker-receipt.json",
    "configs/eval/canonical_hf_v1.yaml", "configs/eval/baselines_val.yaml",
    "docs/t28_baselines_execution.md",
    "scripts/run_baselines_val.py"}))
SNAPSHOT_FILES = {"config.json", "generation_config.json", "merges.txt", "model.safetensors",
                  "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json",
                  "vocab.json"}


def guard_preparation(root: Path = ROOT) -> dict:
    """Official owner/freshness/readiness/handoff checks before data or tokenizer I/O.

    A development tree may be dirty: every source hash is reported and the output
    is explicitly a proposal. A final controller preflight must require clean,
    reviewed main and independent FREEZE/LAUNCH records before any live run.
    """
    root = Path(root)
    lead = os.environ.get("TINYMATH_LEAD")
    if lead is None and (root / ".lead").is_file():
        lead = (root / ".lead").read_text().strip()
    if (not lead_allowed(root, lead, "rija") or os.environ.get("TINYMATH_SKIP_FETCH")
            or Path(os.environ.get("TINYMATH_ROOT", root)).resolve() != root.resolve()):
        raise PermissionError("actual Rija controller, fixed repository and real fetch required")
    subprocess.run(["git", "fetch", "--quiet", "--tags", "origin"], cwd=root, check=True,
                   timeout=120)
    checks = []
    for script, arguments in [("check_ready.py", ["T2.8"]),
                              ("handoff.py", ["verify", "HO-04"]),
                              ("handoff.py", ["verify", "HO-06"]),
                              ("handoff.py", ["verify", "HO-07"])]:
        result = subprocess.run([sys.executable, str(root / "scripts/coord" / script),
                                 *arguments], cwd=root, check=True, capture_output=True,
                                text=True, timeout=120)
        checks.append({"script": script, "arguments": arguments, "returncode": result.returncode,
                       "stdout_sha256": digest(result.stdout)})
    for hid in ("HO-04", "HO-06"):
        metadata = yaml.safe_load((root / f"handoffs/{hid}.md").read_text().split("---", 2)[1])
        if metadata.get("status") != "READY" or (
                not independent_leads(root) and not metadata.get("acked_by", {}).get("rija")
        ):
            raise PermissionError("genuine Rija consumer acknowledgment required: " + hid)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root,
                                     text=True, timeout=120).strip()
    dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=root,
                                        text=True, timeout=120).strip())
    return {"source_commit": commit, "development_tree_dirty": dirty, "checks": checks}


def prepare(inventory_path: Path, snapshot: Path, snapshot_receipt: Path, out: Path) -> Path:
    """Prepare private prompts using accepted train/validation exports; never test data.

    No model is constructed, inference called or provider contacted. Existing
    output directories are refused rather than replaced or resumed implicitly.
    """
    provenance = guard_preparation()
    plan = load_yaml(ROOT / "configs/eval/baselines_val.yaml")
    expected = {"schema_version": 1, "status": "PROPOSED_CPU_PREPARATION_ONLY",
                "task": "T2.8", "protocol": baselines.PROTOCOL, "engine": "hf",
                "model": "HuggingFaceTB/SmolLM2-360M-Instruct", "revision": REVISION,
                "runtime_contract": "tinymath.eval.canonical_hf.SETTINGS",
                "primary_scorer": "legacy-v1",
                "descriptive_secondary_scorer": "explicit-numeric-v3",
                "split": "gsm8k_val", "reference_questions_per_condition": 500,
                "replay_questions_per_condition": 100, "conditions": baselines.ARMS,
                "limits": baselines.LIMITS,
                "authorization": "Separate reviewed FREEZE and LAUNCH required."}
    if digest(plan) != digest(expected):
        raise ValueError("baseline YAML and reviewed implementation must agree exactly")
    out = Path(out).resolve()
    if out == ROOT or ROOT in out.parents or out.exists():
        raise ValueError("fresh private output directory outside the repository required")
    inventory_path, snapshot, snapshot_receipt = map(Path,
        (inventory_path, snapshot, snapshot_receipt))
    inventory = json.loads(inventory_path.read_text())
    receipt = json.loads(snapshot_receipt.read_text())
    if receipt["revision"] != REVISION or set(receipt["files"]) != SNAPSHOT_FILES:
        raise ValueError("complete pinned snapshot receipt required")
    if not all(r.get("revision_verified") is True and r.get("etag_verified") is True
               for r in receipt["files"].values()):
        raise ValueError("original revision/etag verification required")
    snapshot_hashes = {name: r["sha256"] for name, r in receipt["files"].items()}
    verify_files(snapshot, snapshot_hashes)
    for package in ("transformers", "tokenizers"):
        if importlib.metadata.version(package) != SETTINGS[package]:
            raise ValueError("native preparation package differs from qualified runtime: "
                             + package)
    # These imports intentionally follow the actual controller checks.
    from transformers import AutoTokenizer

    from tinymath.data.loaders import load_split
    from tinymath.eval.evaluator import _fewshot

    validation = load_split("gsm8k_val")
    examples = _fewshot(ROOT)
    tokenizer = AutoTokenizer.from_pretrained(snapshot, local_files_only=True,
                                               trust_remote_code=False)
    qualified = json.loads((ROOT / "results/runs/t211-canonical-hf-qualification-20261130/"
                           "worker-receipt.json").read_text())
    bindings = {
        "source_commit": provenance["source_commit"],
        "source_files": {p: file_hash(ROOT / p) for p in SOURCES},
        "snapshot_files": snapshot_hashes,
        "snapshot_receipt_sha256": file_hash(snapshot_receipt),
        "exposure_inventory_sha256": file_hash(inventory_path),
        "split_manifest_sha256": file_hash(ROOT / "data/splits/MANIFEST.json"),
        "fewshot_ids_sha256": file_hash(ROOT / "data/splits/fewshot_ids.json"),
        "validation_sha256": file_hash(ROOT / "data/splits/gsm8k_val.jsonl"),
        "generation_source_sha256": qualified["bindings"]["generation_source_sha256"],
        "driver_version": qualified["bindings"]["driver_version"],
        "runtime_environment": qualified["runtime"][0]["environment"],
        "scoring_versions": {p: importlib.metadata.version(p)
                             for p in ("math-verify", "sympy", "numpy")},
    }
    request = baselines.prepare_request(validation, examples, inventory, tokenizer, bindings)
    fresh = [i["id"] for i in request["items"][:100]]
    if set(fresh) & set(inventory["excluded_ids"]):
        raise ValueError("replay prefix overlaps known prior exposure")
    lengths = {a: [len(i[a]["input_token_ids"]) for i in request["items"]]
               for a in baselines.ARMS}
    context_limit = json.loads((snapshot / "config.json").read_text())["max_position_embeddings"]
    if any(max(values) + 512 > context_limit for values in lengths.values()):
        raise ValueError("native prompt plus full output cap exceeds pinned model context")
    # Detect source drift during real preparation; this is not a clean-main preflight.
    verify_files(ROOT, bindings["source_files"])
    out.mkdir(parents=True, exist_ok=False)
    atomic_write_text(out / "request.PROPOSED.json", json.dumps(request, indent=2) + "\n")
    manifest = {
        "status": "CPU_PREPARATION_ONLY_NOT_FROZEN_NOT_AUTHORIZED",
        "protocol": baselines.PROTOCOL,
        "request_file_sha256": file_hash(out / "request.PROPOSED.json"),
        "request_canonical_sha256": digest(request), "source": provenance,
        "n_validation": 500, "conditions": list(baselines.ARMS),
        "planned_reference_outputs": 2000, "planned_replay_outputs": 400,
        "planned_calls": len(baselines.schedule(request)),
        "fresh_prefix_known_overlap": 0, "known_exclusions": len(set(inventory["excluded_ids"])),
        "sample_order_sha256": digest([i["id"] for i in request["items"]]),
        "fresh_prefix_sha256": digest(fresh),
        "prompt_tokens": {a: {"min": min(v), "max": max(v), "total": sum(v)}
                          for a, v in lengths.items()},
        "model_context_limit": context_limit, "bindings": bindings,
        "generation_performed": False, "new_human_attestation_inferred": False,
        "pending": ["peer review and main integration", "review added per-condition replay plan",
                    "compact transport size check", "fresh account/resource evidence",
                    "reconcile intervening exposure at FREEZE", "joint FREEZE",
                    "separate joint LAUNCH"],
    }
    atomic_write_text(out / "preparation.json", json.dumps(manifest, indent=2) + "\n")
    return out / "preparation.json"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", action="store_true", required=True,
                        help="CPU preparation only; no inference/submission mode is implemented")
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--snapshot-receipt", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    print(prepare(args.inventory, args.snapshot, args.snapshot_receipt, args.out))
