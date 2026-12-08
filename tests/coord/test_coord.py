"""Integration tests for the coordination tooling. Run: pytest tests/coord -q"""
from __future__ import annotations

import os
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REAL = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("path,expected", [
    ("data/splits/train.jsonl", "hf://datasets/team/data"),
    ("results/predictions/run.jsonl", "hf://datasets/team/data"),
    ("checkpoints/V2/seed0", "hf://models/team/checkpoints"),
    ("checkpoints-old/file", "hf://datasets/team/data"),
    ("checkpoints/V2/special/file", "hf://models/team/special"),
])
def test_storage_directory_routing(monkeypatch, path, expected):
    monkeypatch.syspath_prepend(str(REAL / "scripts/coord"))
    spec = importlib.util.spec_from_file_location("handoff_storage_test", REAL / "scripts/coord/handoff.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.c, "load_yaml", lambda _: {
        "shared_storage_uri": "hf://datasets/team/data/",
        "path_storage_uris": {
            "checkpoints": "hf://models/team/checkpoints",
            "checkpoints/V2/special": "hf://models/team/special",
        },
    })
    assert module.storage_uri(path) == expected

FIX_TASKS = {
    "tasks": {
        "A1": {"title": "produce", "lead": "rayyan", "kind": "agent"},
        "B1": {"title": "consume", "lead": "riya", "kind": "agent", "handoffs_in": ["HO-X"], "decisions": ["D1"]},
        "B2": {"title": "partial one", "lead": "riya", "kind": "agent", "after_partial": {"needs": ["H1"]}},
        "H1": {"title": "human review", "lead": "riya", "kind": "human", "needs": ["B2@partial"]},
        "C1": {"title": "gated", "lead": "rija", "kind": "agent", "needs": ["B2"], "gates": ["GATE_X"], "handoffs_in": ["HO-G"]},
    }
}
FIX_REG = {
    "handoffs": {
        "HO-X": {"name": "x", "producer": "rayyan", "consumers": ["riya"], "produced_by": ["A1"], "requires_ack": True,
                 "artifacts": [{"path": "out/file.txt", "kind": "git"}]},
        "HO-G": {"name": "g", "producer": "riya", "consumers": ["rija"], "produced_by": ["B2"], "requires_ack": True, "gate": "GATE_X",
                 "artifacts": [{"path": "data/big.bin", "kind": "external"}]},
    }
}
FIX_GATES = {"gates": {"GATE_X": {"title": "x gate", "signers": ["riya", "rija"], "requires_tasks": ["B2"], "tag": "gx"}}}
FIX_DEC = "| ID | Decision | Proposed | Status | Value | Date | By |\n|---|---|---|---|---|---|---|\n| D1 | thing | p | TBD | | | |\n"
FIX_OWN = {"governance": ["tasks.yaml", "scripts/coord/*"], "shared": ["blockers/*"],
           "owners": {"rayyan": ["out/*"], "riya": ["data/*"], "rija": ["src/*"]}}


def run(repo, lead, script, *args, env=None):
    e = dict(os.environ, TINYMATH_LEAD=lead, TINYMATH_SKIP_FETCH="1")
    e.pop("TINYMATH_ALLOW_GOVERNANCE", None)
    e.update(env or {})
    r = subprocess.run([sys.executable, str(repo / "scripts/coord" / script), *args], cwd=repo, capture_output=True, text=True, env=e)
    return r.returncode, r.stdout + r.stderr


def git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def make_repo(tmp, tasks=FIX_TASKS, reg=FIX_REG, gates=FIX_GATES, dec=FIX_DEC, own=FIX_OWN):
    repo = Path(tmp)
    shutil.copytree(REAL / "scripts/coord", repo / "scripts/coord", ignore=shutil.ignore_patterns("__pycache__"))
    (repo / "handoffs").mkdir()
    (repo / "gates/state").mkdir(parents=True)
    (repo / "state/tasks").mkdir(parents=True)
    (repo / "blockers").mkdir()
    (repo / "configs").mkdir()
    (repo / "tasks.yaml").write_text(yaml.safe_dump(tasks))
    (repo / "handoffs/registry.yaml").write_text(yaml.safe_dump(reg))
    (repo / "gates/gates.yaml").write_text(yaml.safe_dump(gates))
    (repo / "OWNERS.yaml").write_text(yaml.safe_dump(own))
    (repo / "DECISIONS.md").write_text(dec)
    (repo / "configs/storage.yaml").write_text("shared_storage_uri: TBD\n")
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "t@t")
    git(repo, "config", "user.name", "t")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "init")
    return repo


def fill_body(repo, hid):
    p = repo / f"handoffs/{hid}.md"
    p.write_text(p.read_text().replace("(commands, config files, git commit; fill in)", "ran X").replace(
        "(test output, counts, Gate reports; fill in. Do not publish without evidence.)", "tests ok").replace("(none / list)", "none"))


@pytest.mark.parametrize("lead", ["rayyan", "rija"])
def test_independent_lead_can_close_another_leads_task(tmp_path, lead):
    repo = make_repo(tmp_path, own={**FIX_OWN, "independent_leads": True})
    assert run(repo, lead, "task.py", "start", "A1")[0] == 0
    assert run(repo, lead, "task.py", "done", "A1", "--evidence", "Fixture verified")[0] == 0
    state = yaml.safe_load((repo / "state/tasks/A1.yaml").read_text())
    assert state["status"] == "done"
    assert state["by"] == lead


@pytest.fixture()
def repo(tmp_path):
    return make_repo(tmp_path)


def test_real_definitions_valid():
    r = subprocess.run([sys.executable, str(REAL / "scripts/coord/validate.py")], cwd=REAL, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_t35_project_lead_override_is_exact_and_hash_bound(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(REAL / "scripts/coord"))
    import common

    monkeypatch.setattr(common, "ROOT", tmp_path)
    source = "a" * 40
    monkeypatch.setattr(common, "git", lambda *args: (0, source))
    import time
    manifest = {"split": "gsm8k_train", "requests": [{} for _ in range(4000)]}
    envelope = {
        "task": "T3.5", "stage": "full", "source_commit": source,
        "transfer_authorized": True, "expires_at": int(time.time()) + 3600,
        "manifest_sha256": __import__("hashlib").sha256(
            __import__("json").dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        "max_requests": 4000,
        "reuse_policy": {"successful_candidates": 500, "completed_count_receipts": 250},
        "count_policy": {"phase": "full"},
    }
    scope = {
        "principal": "rayyan", "basis": "project_lead_directive",
        "task": "T3.5", "stage": "full",
        "waived_requirements": ["manual_rpm", "manual_tpm",
            "manual_whole_chain_bound", "rija_ho01_acknowledgment"],
    }
    human = {
        "human": "rayyan", "stage": "LAUNCH",
        "subject_sha256": "",
        "reference": "Synthetic fixture only; no real human authorization",
    }
    digest = lambda value: __import__("hashlib").sha256(
        __import__("json").dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    subject = digest(envelope)
    human["subject_sha256"] = subject
    human["record_sha256"] = digest(human)
    authorization = tmp_path / "authorization.json"
    envelope_path = tmp_path / "envelope.json"
    manifest_path = tmp_path / "manifest.json"
    authorization.write_text(__import__("json").dumps({
        "stage": "LAUNCH", "request_sha256": subject,
        "source_commit": source, "readiness_waivers": ["BL-0022"],
        "project_lead_override": scope,
        "human_authorizations": {"rayyan": human},
    }))
    envelope_path.write_text(__import__("json").dumps(envelope))
    manifest_path.write_text(__import__("json").dumps(manifest))
    assert common.valid_t35_project_lead_override(
        authorization, "rayyan", envelope_path, manifest_path)
    assert not common.valid_t35_project_lead_override(
        authorization, "rija", envelope_path, manifest_path)
    authorization.write_text(authorization.read_text().replace("BL-0022", "BL-0023"))
    assert not common.valid_t35_project_lead_override(
        authorization, "rayyan", envelope_path, manifest_path)


def test_validate_detects_cycle_and_bad_refs(tmp_path):
    tasks = yaml.safe_load(yaml.safe_dump(FIX_TASKS))
    tasks["tasks"]["A1"]["needs"] = ["C1"]            # A1 -> C1 -> B2 ... and HO-X <- A1 ; B1 needs HO-X
    tasks["tasks"]["B2"]["needs"] = ["B1"]            # B2 -> B1 -> HO-X -> A1 -> C1 -> B2  (cycle)
    repo = make_repo(tmp_path, tasks=tasks)
    code, out = run(repo, "rayyan", "validate.py")
    assert code == 1 and "DEADLOCK" in out
    tasks2 = yaml.safe_load(yaml.safe_dump(FIX_TASKS))
    tasks2["tasks"]["B1"]["handoffs_in"] = ["HO-NOPE"]
    repo2 = make_repo(tmp_path / "x", tasks=tasks2) if (tmp_path / "x").mkdir() is None else None
    code, out = run(repo2, "rayyan", "validate.py")
    assert code == 1 and "unknown handoff HO-NOPE" in out


@pytest.mark.parametrize("phase,prerequisite,indirect", [
    ("start", "P@partial", False),
    ("finish", "P", False),
    ("start", "Q@partial", True),
])
def test_validate_detects_decision_deadlock(tmp_path, phase, prerequisite, indirect):
    # D1 is the prompt's symbolic X, using the existing D<number> row format.
    p = {"title": "pilot", "lead": "rayyan", "kind": "agent"}
    p.update({"decisions": ["D1"]} if phase == "start" else {"after_partial": {"decisions": ["D1"]}})
    tasks = {"decision_after": {"D1": [prerequisite]}, "tasks": {"P": p}}
    if indirect:
        tasks["tasks"]["Q"] = {"title": "review", "lead": "rayyan", "kind": "human", "needs": ["P"]}
    repo = make_repo(tmp_path, tasks=tasks, reg={}, gates={})
    code, out = run(repo, "rayyan", "validate.py")
    assert code == 1 and "DEADLOCK" in out and "decision:D1" in out, out


@pytest.mark.parametrize("decision_after,message", [
    ({"D99": ["A1"]}, "unknown decision D99"),
    ({"D1": ["NOPE@partial"]}, "unknown task NOPE@partial"),
    ({"D1": ["A1@started"]}, "bad mode in A1@started"),
])
def test_validate_rejects_bad_decision_prerequisites(tmp_path, decision_after, message):
    tasks = yaml.safe_load(yaml.safe_dump(FIX_TASKS))
    tasks["decision_after"] = decision_after
    repo = make_repo(tmp_path, tasks=tasks)
    code, out = run(repo, "rayyan", "validate.py")
    assert code == 1 and message in out, out


def test_validate_allows_decision_after_own_partial_for_finish(tmp_path):
    tasks = {"decision_after": {"D1": ["P@partial"]}, "tasks": {
        "P": {"title": "pilot", "lead": "rayyan", "kind": "agent", "after_partial": {"decisions": ["D1"]}},
    }}
    repo = make_repo(tmp_path, tasks=tasks, reg={}, gates={})
    code, out = run(repo, "rayyan", "validate.py")
    assert code == 0, out


def test_blocked_until_handoff_ack_decision(repo):
    code, out = run(repo, "riya", "check_ready.py", "B1")
    assert code == 10 and "HO-X" in out and "D1" in out
    # producer side
    assert run(repo, "rayyan", "task.py", "start", "A1")[0] == 0
    (repo / "out").mkdir()
    (repo / "out/file.txt").write_text("hello")
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "artifact")
    assert run(repo, "rayyan", "task.py", "done", "A1")[0] != 0            # evidence required
    assert run(repo, "rayyan", "task.py", "done", "A1", "--evidence", "ok")[0] == 0
    code, out = run(repo, "rayyan", "handoff.py", "create", "HO-X")
    assert code == 0, out
    code, out = run(repo, "rayyan", "handoff.py", "publish", "HO-X")
    assert code != 0 and "unfilled" in out                                      # cannot publish an unfilled draft
    fill_body(repo, "HO-X")
    code, out = run(repo, "rayyan", "handoff.py", "publish", "HO-X")
    assert code == 0, out
    code, out = run(repo, "riya", "check_ready.py", "B1")
    assert code == 10 and "not acknowledged" in out and "D1" in out
    assert run(repo, "riya", "handoff.py", "ack", "HO-X")[0] == 0
    (repo / "DECISIONS.md").write_text(FIX_DEC.replace("TBD", "DECIDED"))
    assert run(repo, "riya", "check_ready.py", "B1")[0] == 0
    # tamper with the handed-off artifact: consumer is blocked again
    (repo / "out/file.txt").write_text("changed")
    code, out = run(repo, "riya", "check_ready.py", "B1")
    assert code == 10 and "sha256" in out
    # not your task
    assert run(repo, "rija", "task.py", "start", "B1")[0] == 12


def test_cannot_hand_off_unfinished_or_dirty(repo):
    code, out = run(repo, "rayyan", "handoff.py", "create", "HO-X")
    assert code != 0 and "not finished" in out
    run(repo, "rayyan", "task.py", "start", "A1")
    (repo / "out").mkdir()
    (repo / "out/file.txt").write_text("x")           # untracked: not committed
    run(repo, "rayyan", "task.py", "done", "A1", "--evidence", "ok")
    code, out = run(repo, "rayyan", "handoff.py", "create", "HO-X")
    assert code != 0 and "uncommitted" in out or "untracked" in out
    # wrong producer
    assert run(repo, "riya", "handoff.py", "create", "HO-X")[0] == 12


def test_blocker_blocks_until_closed(repo):
    (repo / "DECISIONS.md").write_text(FIX_DEC.replace("TBD", "DECIDED"))
    run(repo, "rayyan", "task.py", "start", "A1")
    (repo / "out").mkdir(); (repo / "out/file.txt").write_text("x")
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "a")
    run(repo, "rayyan", "task.py", "done", "A1", "--evidence", "ok")
    run(repo, "rayyan", "handoff.py", "create", "HO-X"); fill_body(repo, "HO-X"); run(repo, "rayyan", "handoff.py", "publish", "HO-X")
    run(repo, "riya", "handoff.py", "ack", "HO-X")
    assert run(repo, "riya", "check_ready.py", "B1")[0] == 0
    code, out = run(repo, "riya", "blocker.py", "open", "--task", "B1", "--waiting-on", "rayyan", "--reason", "schema mismatch")
    assert code == 0, out
    code, out = run(repo, "riya", "check_ready.py", "B1")
    assert code == 10 and "BL-0001" in out
    assert run(repo, "rija", "blocker.py", "close", "BL-0001", "--resolution", "x")[0] == 12   # a bystander cannot close it
    assert run(repo, "rayyan", "blocker.py", "close", "BL-0001", "--resolution", "fixed")[0] == 0
    assert run(repo, "riya", "check_ready.py", "B1")[0] == 0
    # revocation blocks the consumer again
    assert run(repo, "rayyan", "handoff.py", "revoke", "HO-X", "--reason", "bad data")[0] == 0
    code, out = run(repo, "riya", "check_ready.py", "B1")
    assert code == 10 and "REVOKED" in out


def test_partial_flow_gate_external_handoff(repo):
    # B2 partial -> H1 can start -> B2 cannot finish before H1 done
    assert run(repo, "riya", "task.py", "start", "B2")[0] == 0
    code, out = run(repo, "riya", "task.py", "done", "B2", "--evidence", "Fixture only")
    assert code == 10 and "H1" in out
    assert run(repo, "riya", "handoff.py", "create", "HO-G")[0] != 0
    assert run(repo, "riya", "task.py", "partial", "B2")[0] != 0                  # note required
    assert run(repo, "riya", "task.py", "partial", "B2", "--note", "draft built; human review H1 next")[0] == 0
    assert run(repo, "riya", "check_ready.py", "H1")[0] == 0
    code, out = run(repo, "riya", "task.py", "done", "B2", "--evidence", "ok")
    assert code == 10 and "H1" in out
    assert run(repo, "riya", "task.py", "start", "H1")[0] == 0
    assert run(repo, "riya", "task.py", "done", "H1", "--evidence", "reviewed")[0] == 0
    assert run(repo, "riya", "task.py", "done", "B2", "--evidence", "ok")[0] == 0
    # One eligible signature is enough, and the required tag still blocks the task.
    assert run(repo, "rayyan", "gate.py", "sign", "GATE_X")[0] == 12            # not a signer
    assert run(repo, "riya", "gate.py", "tag", "GATE_X")[0] == 10
    assert run(repo, "riya", "gate.py", "sign", "GATE_X", "--note", "Verified fixture")[0] == 0
    code, out = run(repo, "rija", "check_ready.py", "C1")
    assert code == 10 and "tag 'gx' is missing" in out and "HO-G" in out
    assert "SIGN GATE_X" not in run(repo, "rija", "status.py", "--owe")[1]
    assert run(repo, "riya", "gate.py", "tag", "GATE_X")[0] == 0
    annotation = subprocess.check_output(
        ["git", "for-each-ref", "--format=%(contents:subject)", "refs/tags/gx"],
        cwd=repo, text=True,
    )
    assert "signed by riya)" in annotation
    # external handoff needs storage and an existing artifact
    (repo / "data").mkdir(); (repo / "data/big.bin").write_bytes(b"0" * 100)
    code, out = run(repo, "riya", "handoff.py", "create", "HO-G"); assert code == 0, out
    fill_body(repo, "HO-G")
    code, out = run(repo, "riya", "handoff.py", "publish", "HO-G")
    assert code != 0 and "shared storage" in out
    (repo / "configs/storage.yaml").write_text("shared_storage_uri: hf://team/tinymath-shared\n")
    code, out = run(repo, "riya", "handoff.py", "create", "HO-G"); assert code == 0, out
    fill_body(repo, "HO-G")
    code, out = run(repo, "riya", "handoff.py", "publish", "HO-G"); assert code == 0, out
    # consumer without the local file is blocked and told where to fetch it
    big = repo / "data/big.bin"; saved = big.read_bytes(); big.unlink()
    assert run(repo, "rija", "handoff.py", "ack", "HO-G")[0] != 0
    big.write_bytes(saved)
    assert run(repo, "rija", "handoff.py", "ack", "HO-G")[0] == 0
    assert run(repo, "rija", "check_ready.py", "C1")[0] == 0


def test_gate_cannot_be_signed_early(repo):
    code, out = run(repo, "riya", "gate.py", "sign", "GATE_X")
    assert code == 10 and "B2" in out


def test_reopen_refused_while_handoff_live(repo):
    (repo / "out").mkdir(); (repo / "out/file.txt").write_text("x")
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "a")
    run(repo, "rayyan", "task.py", "start", "A1"); run(repo, "rayyan", "task.py", "done", "A1", "--evidence", "ok")
    run(repo, "rayyan", "handoff.py", "create", "HO-X"); fill_body(repo, "HO-X"); run(repo, "rayyan", "handoff.py", "publish", "HO-X")
    code, out = run(repo, "rayyan", "task.py", "reopen", "A1", "--reason", "bug")
    assert code != 0 and "revoke" in out
    assert run(repo, "rayyan", "handoff.py", "revoke", "HO-X", "--reason", "bug")[0] == 0
    assert run(repo, "rayyan", "task.py", "reopen", "A1", "--reason", "bug")[0] == 0


def test_ownership_hook(repo):
    (repo / "src").mkdir(); (repo / "src/a.py").write_text("x")
    (repo / "data").mkdir(); (repo / "data/b.csv").write_text("x")
    git(repo, "add", "-A")
    code, out = run(repo, "rija", "check_ownership.py", "--staged")
    assert code == 1 and "data/b.csv" in out and "owned by riya" in out and "src/a.py" not in out
    git(repo, "reset", "-q")
    (repo / "tasks.yaml").write_text((repo / "tasks.yaml").read_text() + "\n# edit\n")
    git(repo, "add", "tasks.yaml")
    code, out = run(repo, "riya", "check_ownership.py", "--staged")
    assert code == 1 and "governance" in out
    code, out = run(repo, "riya", "check_ownership.py", "--staged", env={"TINYMATH_ALLOW_GOVERNANCE": "1"})
    assert code == 0
    git(repo, "reset", "-q")
    (repo / "state/tasks/B1.yaml").write_text("id: B1\nstatus: done\n")        # rija editing riya's task state
    git(repo, "add", "-f", "state/tasks/B1.yaml")
    code, out = run(repo, "rija", "check_ownership.py", "--staged")
    assert code == 1 and "task state" in out


def test_owe_view(repo):
    code, out = run(repo, "rayyan", "status.py", "--owe")
    assert code == 0
    run(repo, "rayyan", "task.py", "start", "A1")
    (repo / "out").mkdir(); (repo / "out/file.txt").write_text("x")
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "a")
    run(repo, "rayyan", "task.py", "done", "A1", "--evidence", "ok")
    code, out = run(repo, "rayyan", "status.py", "--owe")
    assert "CREATE HO-X" in out and "B1" in out                                  # tells him who is waiting


def test_publish_requires_artifact_on_origin_main(repo, tmp_path):
    bare = tmp_path.parent / (tmp_path.name + "_origin.git")
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    git(repo, "remote", "add", "origin", str(bare))
    git(repo, "push", "-q", "origin", "main")
    (repo / "out").mkdir(); (repo / "out/file.txt").write_text("x")
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "artifact")
    env = {"TINYMATH_SKIP_FETCH": "0"}
    run(repo, "rayyan", "task.py", "start", "A1", env=env)
    run(repo, "rayyan", "task.py", "done", "A1", "--evidence", "ok", env=env)
    assert run(repo, "rayyan", "handoff.py", "create", "HO-X", env=env)[0] == 0
    fill_body(repo, "HO-X")
    code, out = run(repo, "rayyan", "handoff.py", "publish", "HO-X", env=env)
    assert code != 0 and "origin/main" in out                                    # artifact committed locally but not pushed
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "handoff draft")
    git(repo, "push", "-q", "origin", "main")
    code, out = run(repo, "rayyan", "handoff.py", "publish", "HO-X", env=env)
    assert code == 0, out


def test_stale_checkout_refused(repo, tmp_path):
    bare = tmp_path.parent / (tmp_path.name + "_origin2.git")
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    git(repo, "remote", "add", "origin", str(bare)); git(repo, "push", "-q", "origin", "main")
    other = tmp_path.parent / (tmp_path.name + "_other")
    subprocess.run(["git", "clone", "-q", "-b", "main", str(bare), str(other)], check=True)
    (other / "x.txt").write_text("x")
    subprocess.run(["git", "-C", str(other), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(other), "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "ahead"], check=True)
    subprocess.run(["git", "-C", str(other), "push", "-q", "origin", "main"], check=True)
    code, out = run(repo, "riya", "check_ready.py", "B1", env={"TINYMATH_SKIP_FETCH": "0"})
    assert code == 11 and "git pull" in out
    code, out = run(repo, "riya", "task.py", "start", "B2", env={"TINYMATH_SKIP_FETCH": "0"})
    assert code == 11


def test_docs_and_definitions_in_sync():
    import re
    r = subprocess.run([sys.executable, str(REAL / "scripts/coord/render_tasks.py"), "--check"], cwd=REAL, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
    tasks = yaml.safe_load((REAL / "tasks.yaml").read_text(encoding="utf-8"))["tasks"]
    human = (REAL / "HUMAN_TASKS.md").read_text(encoding="utf-8")
    for tid, t in tasks.items():
        if t.get("kind") == "human" and tid.startswith("H"):
            assert f"`{tid}`" in human, f"{tid} missing from HUMAN_TASKS.md"
    agents = {l: (REAL / f"agents/{l.upper()}.md").read_text(encoding="utf-8") for l in ("rayyan", "riya", "rija")}
    for tid, t in tasks.items():
        if t["kind"] == "agent" and not tid.startswith("X"):
            assert f"`{tid}`" in agents[t["lead"]], f"{tid} missing from agents/{t['lead'].upper()}.md"


SIM = r'''
import sys, re, yaml, subprocess
sys.path.insert(0, "scripts/coord")
import common as c

# Start from undecided even if real rows have already been decided. Otherwise
# existing decisions could conceal a circular dependency in the definitions.
decision_after = c.decision_after_def()
decisions = c.decisions_status()
def write_decisions():
    p = c.ROOT / "DECISIONS.md"
    lines = p.read_text().splitlines(keepends=True)
    for i, line in enumerate(lines):
        if not line.startswith("| D"): continue
        cells = line.split("|")
        did = cells[1].strip()
        if did in decisions:
            cells[4] = " " + decisions[did] + " "
            lines[i] = "|".join(cells)
    p.write_text("".join(lines))
for did in decisions:
    decisions[did] = "TBD"
write_decisions()
for did in decisions:
    if not decision_after.get(did): decisions[did] = "DECIDED"
write_decisions()

tasks, reg, gates = c.tasks_def(), c.registry(), c.gates_def()
order = []
for it in range(1000):
    progress = False
    for did in decisions:
        if decisions[did] != "DECIDED" and all(c.token_met(x)[0] for x in decision_after.get(did, [])):
            decisions[did] = "DECIDED"
            progress = True
    if progress: write_decisions()
    for tid in tasks:
        st = c.task_state(tid)["status"]
        e = c.effective_task(tid)
        has_after = any(e["after_partial"][k] for k in e["after_partial"])
        if st == "todo" and not c.unmet_conditions(tid, e["lead"], "start"):
            c.set_task_state(tid, status="partial" if has_after else "done"); progress = True; order.append(tid)
        elif st == "partial" and not c.unmet_conditions(tid, e["lead"], "finish"):
            c.set_task_state(tid, status="done"); progress = True; order.append(tid + "(finish)")
    for gid, g in gates.items():
        if not c.gate_unmet(gid): continue
        if all(c.token_met(x)[0] for x in g.get("requires_tasks", [])) and all(not c.gate_unmet(d) for d in g.get("requires_gates", [])):
            st = c.gate_state(gid)
            for s in g["signers"]:
                st.setdefault("signed_by", {})[s] = {"at": "t", "note": ""}
            st["gate"] = gid
            c.dump_yaml(f"gates/state/{gid}.yaml", st)
            if g.get("tag"):
                subprocess.run(["git", "tag", g["tag"]], cwd=c.ROOT, capture_output=True)
            progress = True
    for hid, r in reg.items():
        m = c.load_handoff(hid)
        if m and m["status"] == "READY": continue
        if all(c.token_met(x)[0] for x in r.get("produced_by", [])) and (not r.get("gate") or not c.gate_unmet(r["gate"])):
            c.write_md(c.handoff_path(hid), {"id": hid, "status": "READY", "producer": r["producer"], "acked_by": {x: "t" for x in r.get("consumers", [])}, "artifacts": []}, "x")
            progress = True
    if not progress: break
undone = [t for t in tasks if c.task_state(t)["status"] != "done"]
open_gates = [g for g in gates if c.gate_unmet(g)]
print("UNDONE:", undone); print("OPEN GATES:", open_gates); print("STEPS:", len(order))
print("FIRST:", order[:12])
sys.exit(1 if undone or open_gates else 0)
'''


@pytest.mark.parametrize("finish_only", [False, True])
def test_simulation_waits_for_decision_prerequisites(tmp_path, finish_only):
    p = {"title": "pilot", "lead": "rayyan", "kind": "agent"}
    p.update({"after_partial": {"decisions": ["D1"]}} if finish_only else {"decisions": ["D1"]})
    tasks = {"decision_after": {"D1": ["P@partial"]}, "tasks": {"P": p}}
    # A stale DECIDED row must not hide the circular start requirement.
    repo = make_repo(tmp_path, tasks=tasks, reg={}, gates={}, dec=FIX_DEC.replace("TBD", "DECIDED"))
    e = dict(os.environ, TINYMATH_SKIP_FETCH="1", TINYMATH_ROOT=str(repo))
    r = subprocess.run([sys.executable, "-c", SIM], cwd=repo, capture_output=True, text=True, env=e)
    assert r.returncode == (0 if finish_only else 1), r.stdout + r.stderr
    assert ("| DECIDED |" if finish_only else "| TBD |") in (repo / "DECISIONS.md").read_text()
    if finish_only:
        assert "P(finish)" in r.stdout


def test_full_pipeline_is_live(tmp_path):
    """Walk the REAL task graph: every task, handoff and gate must eventually become satisfiable (no deadlock)."""
    repo = make_repo(tmp_path, tasks=yaml.safe_load((REAL / "tasks.yaml").read_text()),
                     reg=yaml.safe_load((REAL / "handoffs/registry.yaml").read_text()),
                     gates=yaml.safe_load((REAL / "gates/gates.yaml").read_text()),
                     dec=(REAL / "DECISIONS.md").read_text(), own=yaml.safe_load((REAL / "OWNERS.yaml").read_text()))
    e = dict(os.environ, TINYMATH_SKIP_FETCH="1", TINYMATH_ROOT=str(repo))
    r = subprocess.run([sys.executable, "-c", SIM], cwd=repo, capture_output=True, text=True, env=e)
    assert r.returncode == 0, r.stdout + r.stderr
    print(r.stdout)
