import hashlib
import json

import pytest

from tinymath.eval import final_eval as final
from tinymath.utils.config import config_hash


@pytest.mark.parametrize(
    "fault",
    [
        None,
        "missing_approval",
        "old_gate_signature",
        "wrong_manifest",
        "wrong_source",
        "wrong_receipt",
        "failed_receipt",
        "wrong_checkpoint",
        "missing_checkpoint",
        "compiled_bridge",
        "compiled_direct",
        "missing_compile_count",
    ],
)
def test_replacement_freeze_requires_exact_amendment_authorization(tmp_path, monkeypatch, fault):
    (tmp_path / "OWNERS.yaml").write_text("independent_leads: true\n")
    commit, original, freeze = "a" * 40, "b" * 40, "c" * 40
    manifest = json.dumps(
        {
            "configs": [
                {"config_id": name, "checkpoints": {"0": {"sha256": str(index) * 64}}}
                for index, name in enumerate(final.QUALIFICATION_CONFIGS)
            ]
        }
    ).encode()

    def sha(data):
        return hashlib.sha256(data).hexdigest()

    receipt = {
        "status": "pass",
        "amendment_commit": commit,
        "manifest_sha256": sha(manifest),
        "checks": {
            name: {
                "checkpoint_sha256": str(index) * 64,
                "prompts": 4,
                "differences": [],
                "torch_compile_calls": {"bridge": 0, "direct": 0},
            }
            for index, name in enumerate(final.QUALIFICATION_CONFIGS)
        },
    }
    if fault == "failed_receipt":
        receipt["status"] = "different"
    if fault == "wrong_checkpoint":
        receipt["checks"]["V2"]["checkpoint_sha256"] = "9" * 64
    if fault == "missing_checkpoint":
        del receipt["checks"]["V2"]
    if fault in {"compiled_bridge", "compiled_direct"}:
        receipt["checks"]["V2"]["torch_compile_calls"][fault.removeprefix("compiled_")] = 1
    if fault == "missing_compile_count":
        del receipt["checks"]["V2"]["torch_compile_calls"]
    raw = json.dumps(receipt).encode()
    subject = {
        "amendment_commit": commit,
        "original_freeze_commit": original,
        "manifest_sha256": sha(manifest),
        "qualification_sha256": sha(raw),
    }
    if fault in {"wrong_manifest", "wrong_receipt"}:
        field = "manifest_sha256" if fault == "wrong_manifest" else "qualification_sha256"
        subject[field] = "9" * 64
    record = {
        "human": "rayyan",
        "stage": "FREEZE-D20-D21",
        "reference": "Synthetic approval fixture",
        "subject_sha256": config_hash(subject),
    }
    record["record_sha256"] = config_hash(record)
    approval = {
        "stage": "FREEZE-D20-D21",
        "subject": subject,
        "human_authorizations": {"rayyan": record},
    }
    if fault == "old_gate_signature":
        approval = {"gate": "GATE_D", "signed_by": {"rayyan": {"note": "Original freeze"}}}

    def blob(root, revision, path):
        if path == "OWNERS.yaml":
            return (root / path).read_bytes()
        if path == final.AMENDMENT_AUTHORIZATION:
            if fault == "missing_approval":
                raise final.FinalEvalRefused("Missing amendment authorization")
            return json.dumps(approval).encode()
        if path == final.AMENDMENT_RECEIPT:
            return raw
        if fault == "wrong_source" and revision == commit:
            return b"different source"
        return b"same source"

    monkeypatch.setattr(final, "_blob", blob)
    monkeypatch.setattr(final, "_git", lambda *args: "")
    if fault is None:
        final._verify_amendment_authorization(tmp_path, freeze, original, manifest)
    else:
        with pytest.raises(final.FinalEvalRefused):
            final._verify_amendment_authorization(tmp_path, freeze, original, manifest)
