"""Pinning contract tests, outside the already published HO-02 directory."""

import importlib.util
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import yaml

SPEC = importlib.util.spec_from_file_location(
    "pin_revisions", Path(__file__).resolve().parents[1] / "scripts/pin_revisions.py",
)
pins = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pins)
DATE = "2026-11-08T00:00:00Z"


def fake_api():
    def info(repo_id, **kwargs):
        assert kwargs == {"revision": "main", "timeout": 30, "files_metadata": False}
        return SimpleNamespace(id=repo_id, sha="a" * 40)

    return SimpleNamespace(model_info=Mock(side_effect=info), dataset_info=Mock(side_effect=info))


def test_metadata_only_discovery():
    api = fake_api()
    config = pins.discover(api, DATE)
    assert api.model_info.call_count == 2
    assert api.dataset_info.call_count == 3
    assert config["datasets"]["math500"]["id"] == "HuggingFaceH4/MATH-500"
    assert config["models"]["student"]["date"] == DATE


@pytest.mark.parametrize("sha", [None, "", "main", "v1.0", "a" * 39, "z" * 40])
def test_missing_or_mutable_revision_refused_before_loader_request(tmp_path, sha):
    config = pins.discover(fake_api(), DATE)
    config["datasets"]["gsm8k"]["sha"] = sha
    path = tmp_path / "revisions.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    downstream_request = Mock()
    with pytest.raises(ValueError, match="full commit SHA"):
        downstream_request(revision=pins.revision_for("datasets", "gsm8k", path))
    downstream_request.assert_not_called()


def test_revision_lookup_and_missing_file(tmp_path):
    path = tmp_path / "revisions.yaml"
    with pytest.raises(FileNotFoundError):
        pins.revision_for("models", "student", path)
    pins.write_pins(fake_api(), path)
    assert pins.revision_for("models", "student", path) == "a" * 40


def test_existing_pins_need_explicit_refresh(tmp_path):
    path = tmp_path / "revisions.yaml"
    pins.write_pins(fake_api(), path)
    original = path.read_bytes()
    api = fake_api()
    with pytest.raises(FileExistsError):
        pins.write_pins(api, path)
    api.model_info.assert_not_called()
    assert path.read_bytes() == original


def test_failed_refresh_preserves_existing_file(tmp_path):
    path = tmp_path / "revisions.yaml"
    pins.write_pins(fake_api(), path)
    original = path.read_bytes()
    api = fake_api()
    api.dataset_info.side_effect = RuntimeError("missing dataset or network failure")
    with pytest.raises(RuntimeError):
        pins.write_pins(api, path, refresh=True)
    assert path.read_bytes() == original
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("mutation", ["id", "date", "group", "entry", "schema"])
def test_incomplete_or_wrong_identity_refused(mutation):
    config = deepcopy(pins.discover(fake_api(), DATE))
    if mutation == "id":
        config["datasets"]["math500"]["id"] = "other/dataset"
    elif mutation == "date":
        config["models"]["teacher"]["date"] = "2026-11-08"
    elif mutation == "group":
        del config["datasets"]
    elif mutation == "entry":
        del config["models"]["student"]
    else:
        config["schema_version"] = 2
    with pytest.raises(ValueError):
        pins.validate_revisions(config)


def test_hub_redirect_or_invalid_sha_refused():
    for result in [SimpleNamespace(id="other/model", sha="a" * 40),
                   SimpleNamespace(id="HuggingFaceTB/SmolLM2-360M-Instruct", sha="main")]:
        api = fake_api()
        api.model_info.return_value = result
        api.model_info.side_effect = None
        with pytest.raises(ValueError):
            pins.discover(api, DATE)
