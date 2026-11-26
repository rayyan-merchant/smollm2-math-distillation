"""Published directory hashes must be portable across Windows and Linux."""

import hashlib
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("files", [
    {"MANIFEST.json": b"manifest", "alpha.jsonl": b"synthetic"},
    {"nested/data.txt": b"synthetic"},
])
def test_directory_digest_uses_posix_names_in_case_sensitive_order(tmp_path, files):
    spec = importlib.util.spec_from_file_location(
        "portable_digest_common", ROOT / "scripts/coord/common.py",
    )
    common = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(common)
    common.ROOT = tmp_path
    for name, data in files.items():
        path = tmp_path / "bundle" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    expected = hashlib.sha256()
    for name in sorted(files):
        expected.update(name.encode())
        expected.update(hashlib.sha256(files[name]).hexdigest().encode())
    assert common.digest_path("bundle") == expected.hexdigest()
