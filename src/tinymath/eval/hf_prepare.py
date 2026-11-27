"""Post-approval CPU request preparation for the proposed HF recovery protocol."""

import argparse
import json
import random
import subprocess
import sys
from pathlib import Path

from tinymath.eval.canonical_hf import (
    PROTOCOL,
    REVISION,
    ROOT,
    SETTINGS,
    digest,
    file_hash,
    validate_request,
    verify_files,
)
from tinymath.eval.format_pilot import render_pair


def sample_manifest(kind: str, ids: list[str], inventory_sha256: str) -> dict:
    return {
        "kind": kind,
        "ordered_ids": list(ids),
        "selection_seed": 20261126 if kind == "pilot" else 20261127,
        "exclusion_inventory_sha256": inventory_sha256,
    }


def choose_ids(validation_ids: list[str], inventory: dict, n: int) -> list[str]:
    if inventory.get("complete") is not True or not all(
        isinstance(inventory.get("approvals", {}).get(p), str) and inventory["approvals"][p]
        for p in ("rija", "rayyan")
    ):
        raise PermissionError(
            "complete exclusions and both human attestations required before selection"
        )
    if n not in (48, 100) or len(set(validation_ids)) != len(validation_ids):
        raise ValueError("invalid selection support")
    excluded = set(inventory["excluded_ids"])
    if not excluded <= set(validation_ids):
        raise ValueError("exclusion inventory contains non-validation IDs")
    eligible = sorted(set(validation_ids) - excluded)
    if len(eligible) < n:
        raise ValueError("insufficient unexposed validation questions; human decision required")
    return random.Random(20261126 if n == 48 else 20261127).sample(eligible, n)


def build_request(
    kind: str,
    ids: list[str],
    questions: dict[str, str],
    tokenizer,
    bindings: dict,
    selected_prompt: str | None = None,
) -> dict:
    if kind not in {"pilot", "replay"} or (
        kind == "replay" and selected_prompt not in {"control", "candidate"}
    ):
        raise ValueError("frozen prompt selection required")
    bindings = dict(bindings)
    sample_sha = digest(sample_manifest(kind, ids, bindings["exclusion_inventory_sha256"]))
    if bindings.get("sample_manifest_sha256") not in (None, sample_sha):
        raise ValueError("approved sample hash differs from deterministic selection")
    bindings["sample_manifest_sha256"] = sample_sha
    items = []
    for identifier in ids:
        rendered = render_pair(tokenizer, questions[identifier])
        item = {"id": identifier}
        if kind == "pilot":
            item.update(rendered)
        else:
            item["selected"] = rendered[selected_prompt]
        items.append(item)
    request = {
        "protocol": PROTOCOL,
        "kind": kind,
        "revision": REVISION,
        "settings": dict(SETTINGS),
        "bindings": bindings,
        "items": items,
    }
    validate_request(request)
    return request


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=["pilot", "replay"], required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--bindings", type=Path, required=True)
    parser.add_argument("--tokenizer-snapshot", type=Path, required=True)
    parser.add_argument("--selected-prompt", choices=["control", "candidate"])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    sample_path = args.out.with_suffix(".sample.json")
    if args.out.exists() or sample_path.exists() or args.out.resolve().is_relative_to(ROOT):
        parser.error("fresh private request path required")
    inventory = json.loads(args.inventory.read_text())
    # Fail before data/tokenizer access if the inventory is not authorized complete.
    if not inventory.get("complete"):
        raise PermissionError("exposure inventory incomplete; no sample selected")
    task = "T2.10" if args.kind == "pilot" else "T2.11"
    subprocess.run([sys.executable, str(ROOT / "scripts/coord/check_ready.py"), task], check=True)
    from tinymath.data.loaders import load_split

    rows = load_split("gsm8k_val")
    if file_hash(ROOT / "data/splits/gsm8k_val.jsonl") != inventory["validation_sha256"]:
        raise ValueError("validation differs from reviewed inventory")
    selected = choose_ids([r["id"] for r in rows], inventory, 48 if args.kind == "pilot" else 100)
    bindings = json.loads(args.bindings.read_text())
    if bindings["exclusion_inventory_sha256"] != file_hash(args.inventory):
        raise ValueError("bindings do not match approved inventory")
    verify_files(args.tokenizer_snapshot, bindings["tokenizer_files"])
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        args.tokenizer_snapshot, local_files_only=True, trust_remote_code=False
    )
    request = build_request(
        args.kind,
        selected,
        {r["id"]: r["question"] for r in rows},
        tokenizer,
        bindings,
        args.selected_prompt,
    )
    with sample_path.open("x") as stream:
        json.dump(
            sample_manifest(args.kind, selected, file_hash(args.inventory)),
            stream,
            sort_keys=True,
            indent=2,
        )
        stream.write("\n")
    with args.out.open("x") as stream:
        json.dump(request, stream, sort_keys=True, separators=(",", ":"))
        stream.write("\n")


if __name__ == "__main__":
    main()
