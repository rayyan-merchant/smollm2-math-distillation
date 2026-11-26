"""License collection binds raw evidence to pins without interpreting it."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "license_info", ROOT / "scripts/fetch_license_info.py",
)
collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)


def test_collection_keeps_raw_card_and_exact_license_fields(tmp_path):
    readme = tmp_path / "raw-card"
    readme.write_bytes(b"---\nlicense: other\n---\nRaw card\n")
    revision = "a" * 40
    api = Mock()
    api.repo_info.return_value = SimpleNamespace(
        sha=revision, siblings=[SimpleNamespace(rfilename="README.md"),
                               SimpleNamespace(rfilename="weights.safetensors")],
        card_data=SimpleNamespace(to_dict=lambda: {"license": "other"}),
    )
    download = Mock(return_value=readme)
    result = collector.fetch_source(
        api, download, ("fixture", "model", "team/model", revision), tmp_path / "out",
    )
    api.repo_info.assert_called_once_with("team/model", repo_type="model", revision=revision)
    download.assert_called_once_with(
        "team/model", "README.md", repo_type="model", revision=revision,
    )
    assert (tmp_path / "out/fixture/README.md").read_bytes() == readme.read_bytes()
    assert result["license_fields"] == {
        "license": "other", "license_name": None, "license_link": None,
    }
    with pytest.raises(FileExistsError):
        collector.fetch_source(
            api, download, ("fixture", "model", "team/model", revision), tmp_path / "out",
        )


def test_revision_mismatch_refuses_before_download(tmp_path):
    api = Mock()
    api.repo_info.return_value = SimpleNamespace(sha="b" * 40)
    download = Mock()
    with pytest.raises(ValueError, match="differs from the pin"):
        collector.fetch_source(
            api, download, ("fixture", "dataset", "team/data", "a" * 40), tmp_path,
        )
    download.assert_not_called()
