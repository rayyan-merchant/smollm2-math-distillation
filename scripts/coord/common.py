"""Shared helpers for the TinyMath coordination tooling.

State lives in plain files in git:
  tasks.yaml, handoffs/registry.yaml, gates/gates.yaml   -> definitions (governance, humans edit via PR)
  state/tasks/<id>.yaml                                  -> task state (written by task.py)
  handoffs/<HO-id>.md                                    -> handoff records (written by handoff.py)
  gates/state/<GATE>.yaml                                -> gate sign-offs (written by gate.py)
  blockers/BL-xxxx.md                                    -> open/closed blockers (written by blocker.py)
  DECISIONS.md                                           -> human decisions (status column parsed)
"""
from __future__ import annotations

import datetime as dt
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(os.environ.get("TINYMATH_ROOT") or Path(__file__).resolve().parents[2])
# Known identities include historical records; OWNERS.yaml selects active identities.
LEADS = ("rayyan", "riya", "rija")

EXIT_READY = 0
EXIT_USAGE = 2
EXIT_BLOCKED = 10
EXIT_STALE = 11
EXIT_NOT_YOURS = 12
EXIT_DONE = 20


# ---------------------------------------------------------------- basics
def today() -> str:
    return dt.date.today().isoformat()


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def die(msg: str, code: int = EXIT_USAGE) -> None:
    print(msg, file=sys.stderr)
    sys.exit(code)


def load_yaml(rel: str | Path):
    p = ROOT / rel
    if not p.exists():
        return None
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def dump_yaml(rel: str | Path, data) -> None:
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    tmp.replace(p)


def get_lead(cli: str | None = None, required: bool = True) -> str | None:
    lead = cli or os.environ.get("TINYMATH_LEAD")
    if not lead:
        f = ROOT / ".lead"
        if f.exists():
            lead = f.read_text().strip()
    if lead is None:
        if required:
            die("Lead identity not set. Run: scripts/coord/set_lead.sh <rayyan|rija> "
                "(or export TINYMATH_LEAD).")
        return None
    lead = lead.lower()
    active = tuple((load_yaml("OWNERS.yaml") or {}).get("owners", {})) or LEADS
    if lead not in LEADS or lead not in active:
        die(f"Unknown lead '{lead}'. Must be one of {active}.")
    return lead


def independent_leads() -> bool:
    """Each active lead may act independently when the repository enables it."""
    return (load_yaml("OWNERS.yaml") or {}).get("independent_leads") is True


def can_act(lead: str, assigned) -> bool:
    policy = load_yaml("OWNERS.yaml") or {}
    return lead in assigned or (
        policy.get("independent_leads") is True and lead in policy.get("owners", {})
    )


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def digest_path(rel: str) -> str | None:
    """sha256 of a file, or a digest over (relative path, sha256) of every file in a directory. None if missing."""
    p = ROOT / rel
    if p.is_file():
        return sha256_file(p)
    if p.is_dir():
        h = hashlib.sha256()
        files = (x for x in p.rglob("*") if x.is_file())
        for q in sorted(files, key=lambda x: x.relative_to(p).parts):
            h.update(q.relative_to(p).as_posix().encode())
            h.update(sha256_file(q).encode())
        return h.hexdigest()
    return None


def git(*args: str) -> tuple[int, str]:
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def git_clean_and_tracked(rel: str) -> str | None:
    """Return a problem string if rel is untracked or has uncommitted changes, else None."""
    rc, out = git("status", "--porcelain", "--", rel)
    if rc != 0:
        return f"git status failed for {rel}: {out}"
    if out:
        return f"{rel} has uncommitted or untracked changes (commit it first)"
    rc, out = git("ls-files", "--", rel)
    if not out:
        return f"{rel} is not tracked by git"
    return None


def git_on_origin_main(rel: str) -> str | None:
    """If an 'origin' remote exists, the artifact must already be on origin/main (others pull main). None = fine."""
    if os.environ.get("TINYMATH_SKIP_FETCH") == "1":
        return None
    rc, remotes = git("remote")
    if rc != 0 or "origin" not in remotes.split():
        return None
    git("fetch", "--quiet", "origin")
    rc, out = git("ls-tree", "-r", "--name-only", "origin/main", "--", rel)
    if rc != 0 or not out:
        return f"{rel} is not on origin/main yet (merge your pull request / push to main first)"
    rc, out = git("diff", "--name-only", "origin/main", "--", rel)
    if out:
        return f"{rel} differs from origin/main (push or merge your latest version first)"
    return None


# ---------------------------------------------------------------- markdown with front matter
def read_md(rel: str | Path) -> tuple[dict, str]:
    p = ROOT / rel
    text = p.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if not m:
        return {}, text
    return yaml.safe_load(m.group(1)) or {}, m.group(2)


def write_md(rel: str | Path, meta: dict, body: str) -> None:
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    front = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True).strip()
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(f"---\n{front}\n---\n{body}", encoding="utf-8")
    tmp.replace(p)


# ---------------------------------------------------------------- definitions
def tasks_def() -> dict:
    d = load_yaml("tasks.yaml") or {}
    return d.get("tasks", {})


def defaults_def() -> dict:
    d = load_yaml("tasks.yaml") or {}
    return d.get("defaults", {})


def decision_after_def() -> dict:
    d = load_yaml("tasks.yaml") or {}
    return d.get("decision_after", {})


def registry() -> dict:
    d = load_yaml("handoffs/registry.yaml") or {}
    return d.get("handoffs", {})


def gates_def() -> dict:
    d = load_yaml("gates/gates.yaml") or {}
    return d.get("gates", {})


def effective_task(tid: str) -> dict:
    """Task definition with defaults applied (bootstrap handoff for everyone except its producer)."""
    t = dict(tasks_def()[tid])
    for k in ("support", "needs", "handoffs_in", "gates", "decisions"):
        t.setdefault(k, [])
    t.setdefault("after_partial", {})
    for k in ("needs", "handoffs", "gates", "decisions"):
        t["after_partial"].setdefault(k, [])
    boot = defaults_def().get("bootstrap_handoff")
    if boot and boot in registry():
        producer = registry()[boot]["producer"]
        if t["lead"] != producer and boot not in t["handoffs_in"] and not tid.startswith("T0."):
            t["handoffs_in"] = [boot] + t["handoffs_in"]
    return t


# ---------------------------------------------------------------- state
def task_state(tid: str) -> dict:
    s = load_yaml(f"state/tasks/{tid}.yaml")
    return s or {"id": tid, "status": "todo"}


def set_task_state(tid: str, **kw) -> dict:
    s = task_state(tid)
    s.update(kw)
    s["id"] = tid
    s["updated"] = now()
    dump_yaml(f"state/tasks/{tid}.yaml", s)
    return s


def parse_token(tok: str) -> tuple[str, str]:
    """'T3.12@partial' -> ('T3.12', 'partial'); 'T3.12' -> ('T3.12', 'done')."""
    if "@" in tok:
        a, b = tok.split("@", 1)
        return a, b
    return tok, "done"


def token_met(tok: str) -> tuple[bool, str]:
    tid, mode = parse_token(tok)
    if tid not in tasks_def():
        return False, f"unknown task {tid}"
    st = task_state(tid)["status"]
    ok = st == "done" or (mode == "partial" and st == "partial")
    return ok, f"{tid} is '{st}' (need {'done or partial' if mode == 'partial' else 'done'})"


def decisions_status() -> dict[str, str]:
    p = ROOT / "DECISIONS.md"
    out: dict[str, str] = {}
    if not p.exists():
        return out
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| D"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 4 and re.fullmatch(r"D\d+", cells[0]):
            out[cells[0]] = cells[3].upper()
    return out


def blockers(only_open: bool = True) -> list[dict]:
    res = []
    d = ROOT / "blockers"
    if not d.exists():
        return res
    for p in sorted(d.glob("BL-*.md")):
        meta, body = read_md(p.relative_to(ROOT))
        meta["_path"] = str(p.relative_to(ROOT))
        meta["_body"] = body
        if only_open and meta.get("status") != "open":
            continue
        res.append(meta)
    return res


# ---------------------------------------------------------------- handoffs
def handoff_path(hid: str) -> str:
    return f"handoffs/{hid}.md"


def load_handoff(hid: str) -> dict | None:
    p = ROOT / handoff_path(hid)
    if not p.exists():
        return None
    meta, _ = read_md(handoff_path(hid))
    return meta


def artifact_problems(meta: dict, hid: str) -> list[str]:
    """Check recorded sha256 against local files."""
    probs = []
    for a in meta.get("artifacts", []) or []:
        cur = digest_path(a["path"])
        if cur is None:
            where = a.get("storage_uri") or "the shared storage named in configs/storage.yaml"
            probs.append(f"{hid}: artifact {a['path']} is not present locally (fetch it from {where})")
        elif cur != a.get("sha256"):
            probs.append(f"{hid}: artifact {a['path']} does not match the recorded sha256 (local copy differs from what was handed off)")
    return probs


def handoff_unmet(hid: str, lead: str) -> list[tuple[str, str]]:
    """List of (message, waiting_on) why handoff hid is not usable by `lead`. Empty = usable."""
    reg = registry()
    if hid not in reg:
        return [(f"unknown handoff {hid}", "all")]
    r = reg[hid]
    meta = load_handoff(hid)
    producer = r["producer"]
    if meta is None:
        return [(f"{hid} ({r['name']}) has not been created by {producer}", producer)]
    st = meta.get("status")
    if st == "REVOKED":
        return [(f"{hid} ({r['name']}) was REVOKED: {meta.get('revoked_reason', 'no reason given')}", producer)]
    if st == "DRAFT":
        return [(f"{hid} ({r['name']}) is DRAFT; {producer} must review and publish it", producer)]
    if st not in ("READY",):
        return [(f"{hid} has unexpected status {st}", producer)]
    out: list[tuple[str, str]] = []
    if not independent_leads() and r.get("requires_ack") and lead in r.get("consumers", []) and lead not in (meta.get("acked_by") or {}):
        out.append((f"{hid} ({r['name']}) is READY but {lead} has not acknowledged it (run: scripts/coord/handoff.py ack {hid})", lead))
    for p in artifact_problems(meta, hid):
        out.append((p, lead))
    return out


# ---------------------------------------------------------------- gates
def gate_state(gid: str) -> dict:
    return load_yaml(f"gates/state/{gid}.yaml") or {"gate": gid, "signed_by": {}}


def gate_signatures(g: dict, st: dict) -> list[str]:
    """Return the eligible people whose signatures are recorded."""
    signed = st.get("signed_by") or {}
    return [lead for lead in g["signers"] if lead in signed]


def gate_unmet(gid: str, *, require_tag: bool = True) -> list[tuple[str, str]]:
    g = gates_def().get(gid)
    if g is None:
        return [(f"unknown gate {gid}", "all")]
    st = gate_state(gid)
    out = []
    signed = gate_signatures(g, st)
    if not signed and not independent_leads():
        eligible = ", ".join(g["signers"])
        out.append((f"{gid} ({g['title']}) needs one signature from: {eligible}", "all"))
    for tok in g.get("requires_tasks", []):
        ok, why = token_met(tok)
        if not ok:
            owner = tasks_def().get(parse_token(tok)[0], {}).get("lead", "all")
            out.append((f"{gid} prerequisite: {why}", owner))
    for dep in g.get("requires_gates", []):
        out.extend(gate_unmet(dep))
    tag = g.get("tag")
    if require_tag and tag and not out:
        rc, o = git("tag", "-l", tag)
        if tag not in o.split():
            out.append((f"{gid}: git tag '{tag}' is missing (run: scripts/coord/gate.py tag {gid}, push tags, and git fetch --tags)", signed[0] if signed else "all"))
    return out


# ---------------------------------------------------------------- readiness
def unmet_conditions(tid: str, lead: str, phase: str) -> list[tuple[str, str]]:
    """phase 'start' checks base requirements; 'finish' also checks after_partial requirements."""
    t = effective_task(tid)
    out: list[tuple[str, str]] = []

    def check_block(needs, handoffs, gates, decisions):
        for tok in needs:
            ok, why = token_met(tok)
            if not ok:
                dep = parse_token(tok)[0]
                out.append((f"upstream task not finished: {why}", tasks_def().get(dep, {}).get("lead", "all")))
        for hid in handoffs:
            out.extend(handoff_unmet(hid, lead))
        for gid in gates:
            out.extend(gate_unmet(gid))
        ds = decisions_status()
        for d in decisions:
            if ds.get(d, "TBD") != "DECIDED":
                out.append((f"decision {d} is TBD in DECISIONS.md", "all"))

    check_block(t["needs"], t["handoffs_in"], t["gates"], t["decisions"])
    if phase == "finish":
        ap = t["after_partial"]
        check_block(ap["needs"], ap["handoffs"], ap["gates"], ap["decisions"])

    # open blockers touching this task or any of its inputs
    watch = {tid, *t["handoffs_in"], *t["gates"], *t["decisions"]}
    if phase == "finish":
        ap = t["after_partial"]
        watch |= set(ap["handoffs"]) | set(ap["gates"]) | set(ap["decisions"])
    for b in blockers():
        targets = set(b.get("blocks") or [])
        if b.get("task"):
            targets.add(b["task"])
        if targets & watch:
            out.append((f"open blocker {b['id']}: {b['_body'].strip().splitlines()[0] if b['_body'].strip() else ''}", b.get("waiting_on", "all")))
    return out


def valid_t35_project_lead_override(path: str | Path, lead: str,
                                   envelope_path: str | Path | None,
                                   manifest_path: str | Path | None) -> bool:
    """Verify Rayyan's exact, full-stage one-run waiver without changing blocker state."""
    try:
        if envelope_path is None or manifest_path is None:
            return False
        record = json.loads(Path(path).read_text(encoding="utf-8"))
        envelope = json.loads(Path(envelope_path).read_text(encoding="utf-8-sig"))
        manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8-sig"))
        scope = record["project_lead_override"]
        humans = record["human_authorizations"]
        human = humans["rayyan"]
        digest = lambda value: hashlib.sha256(json.dumps(
            value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        expected_scope = {
            "principal": "rayyan", "basis": "project_lead_directive",
            "task": "T3.5", "stage": "full",
            "waived_requirements": ["manual_rpm", "manual_tpm",
                "manual_whole_chain_bound", "rija_ho01_acknowledgment"],
        }
        unsigned = {k: v for k, v in human.items() if k != "record_sha256"}
        _, head = git("rev-parse", "HEAD")
        _, origin_main = git("rev-parse", "origin/main")
        if (lead != "rayyan" or record.get("stage") != "LAUNCH"
                or record.get("readiness_waivers") != ["BL-0022"]
                or scope != expected_scope or set(humans) != {"rayyan"}
                or not re.fullmatch(r"[a-f0-9]{40}", record.get("source_commit", ""))
                or record.get("source_commit") != head or head != origin_main
                or record.get("source_commit") != envelope.get("source_commit")
                or record.get("request_sha256") != digest(envelope)
                or record.get("request_sha256") != human.get("subject_sha256")
                or human.get("human") != "rayyan" or human.get("stage") != "LAUNCH"
                or not human.get("reference")
                or human.get("record_sha256") != digest(unsigned)
                or envelope.get("task") != "T3.5" or envelope.get("stage") != "full"
                or envelope.get("transfer_authorized") is not True
                or type(envelope.get("expires_at")) is not int
                or envelope["expires_at"] <= int(time.time())
                or not re.fullmatch(r"[a-f0-9]{64}", envelope.get("manifest_sha256", ""))
                or envelope.get("manifest_sha256") != digest(manifest)
                or manifest.get("split") != "gsm8k_train"
                or len(manifest.get("requests", [])) != 4000
                or envelope.get("max_requests") != 4000
                or envelope.get("reuse_policy") != {
                    "successful_candidates": 500, "completed_count_receipts": 250}
                or envelope.get("count_policy", {}).get("phase") != "full"
                or any(key in envelope for key in ("rpm", "tpm", "chain_available_microusd"))):
            return False
        return True
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return False


def stale_repo() -> str | None:
    """Return a message if the local checkout is behind origin (so state may be outdated)."""
    if os.environ.get("TINYMATH_SKIP_FETCH") == "1":
        return None
    rc, remotes = git("remote")
    if rc != 0 or "origin" not in remotes.split():
        return None
    git("fetch", "--quiet", "--tags", "origin")
    rc, branch = git("rev-parse", "--abbrev-ref", "HEAD")
    rc2, behind = git("rev-list", "--count", "HEAD..origin/main")
    if rc2 == 0 and behind.isdigit() and int(behind) > 0 and branch == "main":
        return f"your main is {behind} commit(s) behind origin/main. Run: git pull --rebase origin main"
    return None


# ---------------------------------------------------------------- ownership
def path_matches(path: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(path, pat) for pat in patterns)
