#!/usr/bin/env python3
"""Handoffs: how one lead gives work to another.

Lifecycle:  (none) -> DRAFT (agent runs `create`) -> READY (producer HUMAN runs `publish`)
            -> consumers' humans run `ack` (when the registry says requires_ack) ; or REVOKED.

  handoff.py create HO-07            # producer; all producing tasks must be done; hashes artifacts
  handoff.py publish HO-07           # producer's human; re-verifies hashes, gate, storage
  handoff.py ack HO-07               # a consumer's human; verifies local copy matches hashes
  handoff.py revoke HO-07 --reason   # producer; blocks every consumer until re-published
  handoff.py verify HO-07            # anyone; compares local files to recorded hashes
  handoff.py list
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c  # noqa: E402

BODY = """# {hid}: {name}

Producer: **{producer}**   Consumers: {consumers}

## What is included
{included}

## How it was produced
(commands, config files, git commit; fill in)

## Acceptance evidence
(test output, counts, Gate reports; fill in. Do not publish without evidence.)

## Known issues and caveats
(none / list)

## How to consume
{how}
"""


def reg_entry(hid: str) -> dict:
    r = c.registry()
    if hid not in r:
        c.die(f"unknown handoff {hid}")
    return r[hid]


def need_producer(r: dict, lead: str, hid: str) -> None:
    if not c.can_act(lead, [r["producer"]]):
        c.die(f"{hid} is produced by {r['producer']}; you are {lead}.", c.EXIT_NOT_YOURS)


def storage_uri(path: str = "") -> str | None:
    s = c.load_yaml("configs/storage.yaml") or {}
    u = s.get("shared_storage_uri")
    # Most-specific directory override wins; match whole path components.
    for prefix, uri in sorted(s.get("path_storage_uris", {}).items(),
                              key=lambda item: len(item[0]), reverse=True):
        prefix = prefix.rstrip("/")
        if path == prefix or path.startswith(prefix + "/"):
            u = uri
            break
    return None if (not u or str(u).upper() == "TBD") else str(u).rstrip("/")


def cmd_create(hid: str, lead: str) -> None:
    r = reg_entry(hid)
    need_producer(r, lead, hid)
    existing = c.load_handoff(hid)
    if existing and existing.get("status") in ("READY",):
        c.die(f"{hid} is already READY. Revoke it first if you must re-create it.")
    missing = []
    for tok in r.get("produced_by", []):
        ok, why = c.token_met(tok)
        if not ok:
            missing.append(why)
    if missing:
        c.die("Cannot create: producing tasks not finished:\n  - " + "\n  - ".join(missing), c.EXIT_BLOCKED)
    arts = []
    for a in r.get("artifacts", []):
        d = c.digest_path(a["path"])
        if d is None:
            c.die(f"artifact {a['path']} does not exist on this machine; cannot hand off what you do not have.")
        if a.get("kind", "git") == "git":
            prob = c.git_clean_and_tracked(a["path"])
            if prob:
                c.die(f"git artifact problem: {prob}")
        arts.append({"path": a["path"], "kind": a.get("kind", "git"), "sha256": d,
                     "storage_uri": (f"{storage_uri(a['path'])}/{a['path']}"
                                     if a.get("kind") == "external" and storage_uri(a['path']) else None)})
    rc, head = c.git("rev-parse", "HEAD")
    meta = {
        "id": hid, "name": r["name"], "status": "DRAFT", "producer": r["producer"],
        "consumers": r.get("consumers", []), "requires_ack": bool(r.get("requires_ack")),
        "created": c.now(), "git_commit": head if rc == 0 else None,
        "published_by": None, "published_at": None, "acked_by": {}, "artifacts": arts,
    }
    included = "\n".join(f"- `{a['path']}` ({a['kind']}), sha256 `{a['sha256'][:16]}...`" for a in arts) or "- (no artifacts listed)"
    how = r.get("how_to_consume") or "Pull main, then run `python scripts/coord/handoff.py verify " + hid + "` before using it."
    c.write_md(c.handoff_path(hid), meta, BODY.format(hid=hid, name=r["name"], producer=r["producer"],
                                                     consumers=", ".join(r.get("consumers", [])) or "-", included=included, how=how))
    print(f"{hid} DRAFT written to {c.handoff_path(hid)}. Fill in 'How it was produced', 'Acceptance evidence', 'Known issues'.\n"
          f"Then the producer's HUMAN reviews and runs: scripts/coord/handoff.py publish {hid}")


def cmd_publish(hid: str, lead: str) -> None:
    r = reg_entry(hid)
    need_producer(r, lead, hid)
    meta = c.load_handoff(hid)
    if not meta or meta.get("status") not in ("DRAFT", "REVOKED"):
        c.die(f"{hid} must be DRAFT to publish (is {meta.get('status') if meta else 'missing'}). Run 'create' first.")
    # producing tasks still done?
    for tok in r.get("produced_by", []):
        ok, why = c.token_met(tok)
        if not ok:
            c.die(f"producing task no longer done: {why}", c.EXIT_BLOCKED)
    probs = c.artifact_problems(meta, hid)
    if probs:
        c.die("Artifacts changed since the DRAFT was created. Re-run 'create'.\n  - " + "\n  - ".join(probs))
    for a in meta["artifacts"]:
        if a["kind"] == "git":
            prob = c.git_on_origin_main(a["path"])
            if prob:
                c.die(f"Consumers pull main, so git artifacts must be there first: {prob}")
    if r.get("gate"):
        unmet = c.gate_unmet(r["gate"])
        if unmet:
            c.die("Gate not passed:\n  - " + "\n  - ".join(m for m, _ in unmet), c.EXIT_BLOCKED)
    if any(a["kind"] == "external" and not storage_uri(a["path"]) for a in meta["artifacts"]):
        c.die("External artifacts need a shared storage location. Fill configs/storage.yaml (shared_storage_uri) and upload them first.")
    body = (c.ROOT / c.handoff_path(hid)).read_text()
    if "(fill in" in body or "fill in)" in body:
        c.die("The handoff body still has unfilled sections ('fill in'). Complete 'How it was produced', 'Acceptance evidence' and 'Known issues'.")
    meta.update(status="READY", published_by=lead, published_at=c.now(), acked_by={})
    _, b = c.read_md(c.handoff_path(hid))
    c.write_md(c.handoff_path(hid), meta, b)
    print(f"{hid} READY. Upload external artifacts to the shared storage (if not already), then commit and push "
          f"handoffs/{hid}.md to main and tell: {', '.join(r.get('consumers', []))}.")


def cmd_ack(hid: str, lead: str) -> None:
    r = reg_entry(hid)
    if lead not in r.get("consumers", []):
        c.die(f"{lead} is not a consumer of {hid}.", c.EXIT_NOT_YOURS)
    meta = c.load_handoff(hid)
    if not meta or meta.get("status") != "READY":
        c.die(f"{hid} is not READY (is {meta.get('status') if meta else 'missing'}).")
    probs = c.artifact_problems(meta, hid)
    if probs:
        c.die("Cannot acknowledge: your local copy does not match.\n  - " + "\n  - ".join(probs), c.EXIT_BLOCKED)
    meta.setdefault("acked_by", {})[lead] = c.now()
    _, b = c.read_md(c.handoff_path(hid))
    c.write_md(c.handoff_path(hid), meta, b)
    print(f"{lead} acknowledged {hid}. Commit and push handoffs/{hid}.md.")


def cmd_revoke(hid: str, lead: str, reason: str) -> None:
    r = reg_entry(hid)
    need_producer(r, lead, hid)
    if not reason:
        c.die("--reason is required")
    meta = c.load_handoff(hid)
    if not meta:
        c.die(f"{hid} does not exist")
    meta.update(status="REVOKED", revoked_reason=reason, revoked_at=c.now(), acked_by={})
    _, b = c.read_md(c.handoff_path(hid))
    c.write_md(c.handoff_path(hid), meta, b)
    downstream = [t for t, d in c.tasks_def().items() if hid in c.effective_task(t)["handoffs_in"]]
    done_down = [t for t in downstream if c.task_state(t)["status"] in ("done", "partial", "in_progress")]
    print(f"{hid} REVOKED. Consumers are blocked until it is re-published.")
    if done_down:
        print("Downstream tasks that already used it and may need rework: " + ", ".join(done_down))
        print("Open a blocker for each affected lead: scripts/coord/blocker.py open --blocks " + hid + " --waiting-on <lead> --reason '...'")


def cmd_verify(hid: str) -> int:
    meta = c.load_handoff(hid)
    if not meta:
        print(f"{hid}: no handoff record")
        return 1
    probs = c.artifact_problems(meta, hid)
    if probs:
        print("\n".join(probs))
        return 1
    print(f"{hid}: status {meta['status']}, all {len(meta.get('artifacts', []))} artifact hash(es) match.")
    return 0


def cmd_list() -> None:
    for hid, r in c.registry().items():
        m = c.load_handoff(hid)
        st = m["status"] if m else "-"
        ack = ""
        if m and r.get("requires_ack"):
            ack = " acks: " + ",".join(f"{x}:{'Y' if x in (m.get('acked_by') or {}) else 'n'}" for x in r["consumers"])
        print(f"{hid:12} {st:8} {r['producer']:>7} -> {','.join(r.get('consumers', [])):22} {r['name']}{ack}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["create", "publish", "ack", "revoke", "verify", "list"])
    ap.add_argument("handoff", nargs="?")
    ap.add_argument("--lead")
    ap.add_argument("--reason", default="")
    a = ap.parse_args()
    if a.cmd == "list":
        cmd_list()
        return 0
    if not a.handoff:
        c.die("give a handoff id")
    if a.cmd == "verify":
        return cmd_verify(a.handoff)
    lead = c.get_lead(a.lead)
    stale = c.stale_repo()
    if stale:
        c.die(f"STALE: {stale}", c.EXIT_STALE)
    {"create": lambda: cmd_create(a.handoff, lead), "publish": lambda: cmd_publish(a.handoff, lead),
     "ack": lambda: cmd_ack(a.handoff, lead), "revoke": lambda: cmd_revoke(a.handoff, lead, a.reason)}[a.cmd]()
    return 0


if __name__ == "__main__":
    sys.exit(main())
