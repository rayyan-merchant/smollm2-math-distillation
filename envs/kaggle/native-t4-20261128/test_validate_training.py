import hashlib
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "native_training_validator", Path(__file__).with_name("validate_training.py")
)
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)


def test_native_version_drift_cannot_pass():
    with pytest.raises(ValueError, match="versions drifted"):
        validator.check_versions({"torch": "other"}, {"torch": "2.11.0+cu130"})


def test_modified_source_is_rejected(tmp_path):
    for name in validator.REQUIRED_FILES:
        (tmp_path / name).write_text("original")
    proof = {
        "files_sha256": {
            name: hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()
            for name in validator.REQUIRED_FILES
        }
    }
    validator.verify_source(tmp_path, proof)
    (tmp_path / "training_smoke.py").write_text("modified")
    with pytest.raises(ValueError, match="Unapproved source"):
        validator.verify_source(tmp_path, proof)


def test_source_traversal_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="escapes"):
        validator.verify_source(tmp_path, {"files_sha256": {"../outside.py": "unused"}})


def test_incomplete_source_binding_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="Complete source"):
        validator.verify_source(tmp_path, {"files_sha256": {}})
