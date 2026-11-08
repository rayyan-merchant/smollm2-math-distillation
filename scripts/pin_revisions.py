#!/usr/bin/env python3
"""Pin Hub repository metadata only; never download weights or dataset rows."""

import argparse
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from tinymath.utils.io import atomic_write_text

REPOSITORIES = {
    "models": {
        "student": "HuggingFaceTB/SmolLM2-360M-Instruct",
        "teacher": "Qwen/Qwen3-8B",
    },
    "datasets": {
        "gsm8k": "openai/gsm8k",
        "omi2": "nvidia/OpenMathInstruct-2",
        "math500": "HuggingFaceH4/MATH-500",
    },
}
DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "configs/revisions.yaml"


def validate_revisions(config: Any) -> dict:
    """Refuse incomplete pins, changed repository IDs and mutable revisions."""
    if not isinstance(config, dict) or config.get("schema_version") != 1:
        raise ValueError("revisions require schema_version: 1")
    for group, repositories in REPOSITORIES.items():
        entries = config.get(group)
        if not isinstance(entries, dict):
            raise ValueError(f"missing revision group: {group}")
        for key, repo_id in repositories.items():
            entry = entries.get(key)
            if not isinstance(entry, dict) or entry.get("id") != repo_id:
                raise ValueError(f"{group}.{key} requires repository {repo_id}")
            sha = entry.get("sha")
            if not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{40}", sha):
                raise ValueError(f"{group}.{key} requires a full commit SHA revision")
            try:
                date = datetime.fromisoformat(entry["date"].replace("Z", "+00:00"))
            except (KeyError, TypeError, AttributeError, ValueError) as error:
                raise ValueError(f"{group}.{key} requires an ISO discovery date") from error
            if date.tzinfo is None:
                raise ValueError(f"{group}.{key} discovery date requires a timezone")
    return config


def load_revisions(path: str | Path = DEFAULT_CONFIG) -> dict:
    """Validate every pin before a downstream loader makes any Hub request."""
    return validate_revisions(yaml.safe_load(Path(path).read_text(encoding="utf-8")))


def revision_for(group: str, key: str, path: str | Path = DEFAULT_CONFIG) -> str:
    """Return a validated SHA for an explicit revision= argument; no fallback."""
    return load_revisions(path)[group][key]["sha"]


def discover(api: Any, date: str) -> dict:
    config: dict[str, Any] = {"schema_version": 1}
    for group, repositories in REPOSITORIES.items():
        lookup = api.model_info if group == "models" else api.dataset_info
        config[group] = {}
        for key, repo_id in repositories.items():
            info = lookup(repo_id, revision="main", timeout=30, files_metadata=False)
            if info.id != repo_id:
                raise ValueError(f"Hub resolved {repo_id} to another ID; review required")
            config[group][key] = {"id": info.id, "sha": info.sha, "date": date}
    return validate_revisions(config)


def write_pins(api: Any, path: str | Path, *, refresh: bool = False) -> dict:
    path = Path(path)
    if path.exists() and not refresh:
        raise FileExistsError(f"{path} already exists; use --check or explicitly --refresh")
    date = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    config = discover(api, date)
    atomic_write_text(path, yaml.safe_dump(config, sort_keys=False))
    return config


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_CONFIG)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="validate local pins without network")
    mode.add_argument("--refresh", action="store_true", help="explicitly replace existing pins")
    args = parser.parse_args()
    if args.check:
        load_revisions(args.out)
    else:
        from huggingface_hub import HfApi

        write_pins(HfApi(), args.out, refresh=args.refresh)
    print(args.out)


if __name__ == "__main__":
    main()
