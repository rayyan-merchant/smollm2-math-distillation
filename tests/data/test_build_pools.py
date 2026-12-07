import json
import pytest

from scripts.build_pools import HUMAN, MANIFEST, main
from tinymath.train.sft import load_pool
from tinymath.utils.io import sha256_file


def test_build_pools_fixture_exports_deterministic_trainer_inputs(tmp_path):
    paths = [tmp_path / label for label in ("first", "repeat")]
    for path in paths:
        assert main(["--fixture", "--cap", "240", "--output", str(path)]) == 0
    for family, retained in (("human", 2), ("luna", 4)):
        output = paths[0] / family
        report = json.loads((output / "report.json").read_text(encoding="utf-8"))
        assert report["scope"] == "synthetic_fixture"
        assert report["accepted_training_pool"] is False
        assert report["retained_rows"] == retained
        assert report["rejections"]["contamination"] == (1 if family == "human" else 3)
        for item in ("records.jsonl", "report.json", "MANIFEST.json"):
            assert sha256_file(output / item) == sha256_file(paths[1] / family / item)
        manifest = output / "MANIFEST.json"
        rows = load_pool(output / "records.jsonl", manifest, sha256_file(manifest),
                         allowed_root=output, verified=False)
        token_total = sum(row["n_completion_tokens"] for row in rows)
        assert token_total == report["retained_completion_tokens"]
        assert HUMAN.as_posix() in report["source_sha256"]
        assert MANIFEST.as_posix() in report["source_sha256"]
        assert all(len(x) == 64 for x in report["source_sha256"].values())
        if family == "luna":
            assert report["rejections"]["candidate_limit"] == 2
            assert {row["final_answer"] for row in rows} == {"99"}


def test_real_builder_is_gated_before_input_access(monkeypatch, capsys):
    monkeypatch.setenv("TINYMATH_SKIP_FETCH", "1")
    assert main(["--source", "human", "--dry-run"]) == 10
    assert "normal coordination freshness" in capsys.readouterr().err


def test_human_fixture_manifest_rejects_changed_bytes(tmp_path):
    import pytest

    from scripts.build_pools import build, fixture_inputs

    tokenizer, _ = fixture_inputs(tmp_path)
    path = tmp_path / HUMAN
    path.write_bytes(path.read_bytes() + b"\n")
    out = tmp_path / "out"
    with pytest.raises(ValueError, match="SHA256 mismatch"):
        build(tmp_path, "human", out, tokenizer, 240, fixture=True)
    assert not out.exists()


def test_pool_builder_includes_only_terminal_replacement_for_unresolved_slot(tmp_path, monkeypatch):
    from copy import deepcopy
    import scripts.build_pools as pools
    from tinymath.teacher.preparation import digest, SETTINGS

    logical = "a" * 64
    original = {"logical_id":logical,"status":"ambiguous","attempt":1,
                "reservation_microusd":399,"request_body":{"metadata":{"attempt":"1"}}}
    original_hash = digest(original)
    attempt_id = "T35-FULL-RECOVERY-20261206-001"
    replacement = {"logical_id":logical,"status":"completed","response_id":"resp_new",
        "text":"raw teacher answer","cost_microusd":38,"attempt":2,
        "attempt_id":attempt_id,"replaces_unresolved_attempt_sha256":original_hash,
        "possible_duplicate_provider_processing":True,
        "possible_duplicate_spend_cap_microusd":399}
    state = {"records":{logical:replacement},"counts":{},"spent_microusd":38,
        "reserved_microusd":399,"unresolved_submissions":{logical:{
            "logical_id":logical,"disposition":"unresolved_possible_processing",
            "possible_provider_processing":True,"reserved_liability_microusd":399,
            "possible_duplicate_spend_cap_microusd":399,"original_intent_sha256":original_hash,
            "intent":original}},"recovery_attempts":{attempt_id:{
            "attempt_id":attempt_id,"logical_id":logical,"original_intent_sha256":original_hash,
            "status":"completed","possible_duplicate_spend_cap_microusd":399}}}
    request = {"problem_id":"gsm8k_train_1","candidate":0,"logical_id":logical,
               "body":{**deepcopy(SETTINGS),"input":[]}}
    manifest = {"split":"gsm8k_train","renderer_sha256":"b"*64,"requests":[request]}
    envelope = {}
    authorization = {}
    files = {"manifest.json":manifest,"envelope.json":envelope,
             "authorization.json":authorization,"ledger.json":state}
    monkeypatch.setattr(pools,"json_file",lambda path: files[path.name])
    monkeypatch.setattr(pools,"renderer_binding",lambda root: "b"*64)
    monkeypatch.setattr(pools,"candidate_id",lambda row: logical)
    monkeypatch.setattr(pools,"build_messages",lambda *args,**kwargs: [])

    paths = [tmp_path / name for name in files]
    rows, rejected = pools.teacher_records(tmp_path, {"gsm8k_train_1":{"problem":"2+2?"}},
        *paths, fixture=True)
    assert len(rows) == 1
    assert rows[0]["id"] == logical
    assert rows[0]["meta"]["attempt_id"] == attempt_id
    assert rows[0]["meta"]["possible_duplicate_provider_processing"] is True
    assert not rejected

    state["records"]["duplicate-original"] = deepcopy(original)
    with pytest.raises(ValueError):
        pools.teacher_records(tmp_path, {"gsm8k_train_1":{"problem":"2+2?"}},
            *paths, fixture=True)


def test_pool_excludes_project_lead_removed_candidate_but_preserves_reserved_intent(
        tmp_path, monkeypatch):
    from copy import deepcopy
    import scripts.build_pools as pools
    from tinymath.teacher.preparation import digest, SETTINGS

    logical = "b" * 64
    intent = {"logical_id":logical,"status":"ambiguous","attempt":1,
              "reservation_microusd":402,"request_body":{"metadata":{"attempt":"1"}},
              "error":"Remote end closed connection without response"}
    row = {"problem_id":"gsm8k_train_1","candidate":0,"logical_id":logical,
           "body":{**deepcopy(SETTINGS),"input":[]}}
    manifest = {"split":"gsm8k_train","renderer_sha256":"b"*64,"requests":[row]}
    envelope = {"source_commit":"a"*40}
    base = {"logical_id":logical,"disposition":"excluded_from_final_pool",
        "intent_sha256":digest(intent),"reserved_liability_microusd":402,
        "manifest_sha256":digest(manifest),"envelope_sha256":digest(envelope)}
    human = {"human":"rayyan","basis":"direct_project_lead_instruction",
        "reference":"Rayyan instruction in Codex on 2026-12-07: exclude this unresolved candidate from the final pool; preserve its ledger and reserve.",
        "subject_sha256":digest(base)}
    human["record_sha256"] = digest(human)
    exclusion = {**base,"human_authorization":human}
    exclusion["record_sha256"] = digest(exclusion)
    state = {"records":{logical:intent},"counts":{},"spent_microusd":0,
        "reserved_microusd":402,"candidate_exclusions":{logical:exclusion}}
    files = {"manifest.json":manifest,"envelope.json":envelope,
             "authorization.json":{},"ledger.json":state}
    monkeypatch.setattr(pools,"json_file",lambda path: files[path.name])
    monkeypatch.setattr(pools,"renderer_binding",lambda root: "b"*64)
    monkeypatch.setattr(pools,"candidate_id",lambda request: logical)
    monkeypatch.setattr(pools,"build_messages",lambda *args,**kwargs: [])
    paths = [tmp_path/name for name in files]

    teacher_rows, rejected = pools.teacher_records(tmp_path,
        {"gsm8k_train_1":{"problem":"2+2?"}}, *paths, fixture=True)
    assert teacher_rows == []
    assert rejected["project_lead_exclusion"] == 1
    assert state["records"][logical] == intent
    assert state["reserved_microusd"] == 402

    exclusion["reserved_liability_microusd"] = 0
    with pytest.raises(ValueError, match="Candidate exclusion authorization"):
        pools.teacher_records(tmp_path, {"gsm8k_train_1":{"problem":"2+2?"}},
                              *paths, fixture=True)
