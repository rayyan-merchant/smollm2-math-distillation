"""Published directory hashes must be portable across Windows and Linux."""

import hashlib
import importlib.util
from pathlib import Path, PurePosixPath, PureWindowsPath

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



def common_module(root):
    spec = importlib.util.spec_from_file_location('review_digest', ROOT/'scripts/coord/common.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.ROOT = root
    return module


def create_files(tmp_path, files):
    for name, data in files.items():
        path = tmp_path/'bundle'/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def historical_linux_hash(files):
    digest = hashlib.sha256()
    for relative in sorted(map(PurePosixPath, files)):
        digest.update(str(relative).encode())
        digest.update(hashlib.sha256(files[str(relative)]).hexdigest().encode())
    return digest.hexdigest()


def test_published_posix_directory_order_is_preserved(tmp_path):
    files = {'a.txt': b'sibling', 'a/child.txt': b'nested'}
    create_files(tmp_path, files)
    # Exact result of the pre-PR31 Linux algorithm, from independent review.
    expected = '20da606e4abafec0845d812be32980c65ef7d8049fb9dc1e0256bb9df9179660'
    assert historical_linux_hash(files) == expected
    assert common_module(tmp_path).digest_path('bundle') == historical_linux_hash(files)


class WindowsView:
    """Use real file bytes with PureWindowsPath ordering and relative names."""
    def __init__(self, real):
        self.real = Path(real)
    def __fspath__(self):
        return str(self.real)
    def __truediv__(self, relative):
        return WindowsView(self.real/relative)
    def exists(self):
        return self.real.exists()
    def is_file(self):
        return self.real.is_file()
    def is_dir(self):
        return self.real.is_dir()
    def rglob(self, pattern):
        return (WindowsView(p) for p in self.real.rglob(pattern))
    def relative_to(self, other):
        return PureWindowsPath(self.real.relative_to(other.real).as_posix())
    def open(self, *args, **kwargs):
        return self.real.open(*args, **kwargs)
    def __lt__(self, other):
        return PureWindowsPath(self.real.as_posix()) < PureWindowsPath(other.real.as_posix())


@pytest.mark.parametrize('files', [
    {'MANIFEST.json': b'manifest', 'alpha.jsonl': b'synthetic'},
    {'nested/data.txt': b'synthetic'},
    {'a.txt': b'sibling', 'a/child.txt': b'nested'},
])
def test_windows_view_preserves_historical_linux_hash(tmp_path, files):
    create_files(tmp_path, files)
    actual = common_module(WindowsView(tmp_path)).digest_path('bundle')
    assert actual == historical_linux_hash(files)
