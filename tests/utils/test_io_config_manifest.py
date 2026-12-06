import json
import os

import pytest

from tinymath.utils import manifest
from tinymath.utils.config import config_hash, load_yaml
from tinymath.utils.io import atomic_write_text, iter_shards, read_jsonl, sha256_file, write_jsonl
from tinymath.utils.manifest import write_manifest


def test_jsonl_roundtrip_unicode_and_order(tmp_path):
    path = tmp_path / "nested" / "rows.jsonl"
    rows = [{"id": 1, "text": "café"}, {"id": 2, "text": "\\boxed{3}"}]
    write_jsonl(path, iter(rows))
    assert list(read_jsonl(path)) == rows
    assert path.read_bytes().endswith(b"\n")


@pytest.mark.parametrize("existing", [False, True])
def test_interrupted_write_preserves_destination(tmp_path, existing):
    path = tmp_path / "rows.jsonl"
    if existing:
        path.write_bytes(b'{"old":true}\n')

    def interrupted():
        yield {"id": 1}
        raise RuntimeError("interrupted")

    with pytest.raises(RuntimeError, match="interrupted"):
        write_jsonl(path, interrupted())
    assert path.read_bytes() == b'{"old":true}\n' if existing else not path.exists()
    assert list(tmp_path.iterdir()) == ([path] if existing else [])


def test_atomic_replace_retries_transient_permission_error(tmp_path, monkeypatch):
    path = tmp_path / "ledger.json"
    path.write_text('{"old":true}\n', encoding="utf-8")
    replace = os.replace
    calls = 0

    def transient_once(source, destination):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise PermissionError("transient Windows file lock")
        return replace(source, destination)

    monkeypatch.setattr("tinymath.utils.io.os.replace", transient_once)
    atomic_write_text(path, '{"new":true}\n')
    assert calls == 2
    assert path.read_text(encoding="utf-8") == '{"new":true}\n'


def test_bad_record_has_file_and_line(tmp_path):
    path = tmp_path / "bad.jsonl"
    path.write_text('{"id":1}\n\nnot json\n', encoding="utf-8")
    with pytest.raises(ValueError, match=r"bad.jsonl:3"):
        list(read_jsonl(path))


def test_non_object_records_are_rejected(tmp_path):
    with pytest.raises(TypeError):
        write_jsonl(tmp_path / "bad.jsonl", [[1, 2]])
    path = tmp_path / "list.jsonl"
    path.write_text("[1,2]\n", encoding="utf-8")
    with pytest.raises(ValueError, match="object"):
        list(read_jsonl(path))


def test_shards_and_hash(tmp_path):
    for name in ["shard_02.jsonl", "shard_01.jsonl"]:
        (tmp_path / name).write_bytes(b"abc")
    assert [p.name for p in iter_shards(tmp_path, "shard_*.jsonl")] == [
        "shard_01.jsonl", "shard_02.jsonl"
    ]
    assert sha256_file(tmp_path / "shard_01.jsonl") == (
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )


def test_manifest_is_stable_and_excludes_itself(tmp_path):
    write_jsonl(tmp_path / "a.jsonl", [{"id": 1}, {"id": 2}])
    (tmp_path / "nested").mkdir()
    (tmp_path / "nested" / "b.txt").write_bytes(b"abc")
    path = write_manifest(tmp_path)
    first = path.read_bytes()
    assert write_manifest(tmp_path).read_bytes() == first
    records = json.loads(first)["files"]
    assert [r["path"] for r in records] == ["a.jsonl", "nested/b.txt"]
    assert records[0]["rows"] == 2
    assert records[1]["size"] == 3
    assert all(r["sha256"] == sha256_file(tmp_path / r["path"]) for r in records)
    (tmp_path / "nested" / "b.txt").write_bytes(b"changed")
    assert write_manifest(tmp_path).read_bytes() != first


def test_yaml_mapping_and_empty_file(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("seed: 42\nmodel:\n  name: student\n", encoding="utf-8")
    assert load_yaml(path) == {"seed": 42, "model": {"name": "student"}}
    path.write_text("", encoding="utf-8")
    assert load_yaml(path) == {}
    path.write_text("- invalid\n", encoding="utf-8")
    with pytest.raises(ValueError, match="mapping"):
        load_yaml(path)


def test_config_hash_is_canonical_and_rejects_nan():
    a = {"seed": 42, "nested": {"a": 1, "b": 2}}
    b = {"nested": {"b": 2, "a": 1}, "seed": 42}
    assert config_hash(a) == config_hash(b)
    assert config_hash(a) != config_hash({**a, "seed": 43})
    with pytest.raises(ValueError):
        config_hash({"loss": float("nan")})


def test_manifest_refuses_a_changing_input(tmp_path, monkeypatch):
    path = tmp_path / "file.txt"
    path.write_bytes(b"before")
    write_manifest(tmp_path)
    original = (tmp_path / "MANIFEST.json").read_bytes()

    def changing_hash(file):
        file.write_bytes(b"changed content")
        return sha256_file(file)

    monkeypatch.setattr(manifest, "sha256_file", changing_hash)
    with pytest.raises(RuntimeError, match="changed"):
        write_manifest(tmp_path)
    assert (tmp_path / "MANIFEST.json").read_bytes() == original
