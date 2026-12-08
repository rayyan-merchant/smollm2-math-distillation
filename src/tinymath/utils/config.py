"""YAML configuration loading and deterministic content hashes."""

import hashlib
import json
from pathlib import Path
from typing import Any

import yaml


def load_yaml(path: str | Path) -> dict[str, Any]:
    value = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected a YAML mapping")
    return value


def independent_leads(root: Path | None) -> bool:
    return (root is not None and (Path(root) / "OWNERS.yaml").is_file()
            and load_yaml(Path(root) / "OWNERS.yaml").get("independent_leads") is True)


def lead_allowed(root: Path, lead: str | None, assigned: str) -> bool:
    return lead == assigned or (independent_leads(root) and lead in {"rayyan", "rija"})


def stage_leads_valid(root: Path | None, records: dict) -> bool:
    leads = set(records) if isinstance(records, dict) else set()
    return leads == {"rayyan", "rija"} or (
        independent_leads(root) and len(leads) == 1 and leads <= {"rayyan", "rija"}
    )


def config_hash(config: dict[str, Any]) -> str:
    canonical = json.dumps(
        config, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
