"""Stable manifests containing portable paths and file content hashes."""

import json
from pathlib import Path

from tinymath.utils.io import atomic_write_text, read_jsonl, sha256_file


def write_manifest(directory: str | Path) -> Path:
    directory = Path(directory)
    if not directory.is_dir():
        raise FileNotFoundError(directory)
    destination = directory / "MANIFEST.json"
    files = []
    for path in sorted(directory.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Manifest inputs must not be symlinks: {path}")
        if not path.is_file() or path == destination:
            continue
        before = path.stat()
        record = {
            "path": path.relative_to(directory).as_posix(),
            "size": before.st_size,
            "sha256": sha256_file(path),
        }
        if path.suffix == ".jsonl":
            record["rows"] = sum(1 for _ in read_jsonl(path))
        after = path.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise RuntimeError(f"Manifest input changed while being read: {path}")
        files.append(record)
    atomic_write_text(destination, json.dumps({"files": files}, sort_keys=True, indent=2) + "\n")
    return destination
