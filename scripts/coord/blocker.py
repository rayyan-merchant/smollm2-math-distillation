#!/usr/bin/env python3
"""Blockers stop work until removed. While a blocker is open, check_ready fails for every task it names.

  blocker.py open --task T2.4 --waiting-on rija --reason "Math-Verify parses '5' as a string"
  blocker.py open --blocks HO-07 --waiting-on rayyan --reason "splits manifest hash mismatch"
  blocker.py close BL-0003 --resolution "fixed in commit abc123"
  blocker.py list [--all]

Who may close: the person it is waiting on, or whoever opened it. Closing means the cause is removed,
not that someone chose to work around it.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c  # noqa: E402


def next_id() -> str:
    nums = [int(p.stem.split("-")[1]) for p in (c.ROOT / "blockers").glob("BL-*.md") if p.stem.split("-")[1].isdigit()]
    return f"BL-{(max(nums) + 1 if nums else 1):04d}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["open", "close", "list"])
    ap.add_argument("blocker", nargs="?")
    ap.add_argument("--lead")
    ap.add_argument("--task")
    ap.add_argument("--blocks", nargs="*", default=[])
    ap.add_argument("--waiting-on", dest="waiting_on")
    ap.add_argument("--reason", default="")
    ap.add_argument("--resolution", default="")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()

    if a.cmd == "list":
        for b in c.blockers(only_open=not a.all):
            tg = ",".join(([b["task"]] if b.get("task") else []) + (b.get("blocks") or []))
            print(f"{b['id']} [{b['status']}] {b['opened_by']} -> waiting on {b['waiting_on']}: {tg} :: {b['_body'].strip().splitlines()[0] if b['_body'].strip() else ''}")
        return 0

    lead = c.get_lead(a.lead)
    if a.cmd == "open":
        if not a.reason or not a.waiting_on or not (a.task or a.blocks):
            c.die("open needs --reason, --waiting-on <rayyan|rija|all|gpu|external> "
                  "and --task or --blocks")
        if a.task and a.task not in c.tasks_def():
            c.die(f"unknown task {a.task}")
        # de-duplicate: same task/blocks and still open
        for b in c.blockers():
            if b.get("task") == a.task and set(b.get("blocks") or []) == set(a.blocks) and b.get("waiting_on") == a.waiting_on:
                print(f"already open as {b['id']}")
                return 0
        bid = next_id()
        meta = {"id": bid, "status": "open", "task": a.task, "blocks": list(a.blocks), "opened_by": lead,
                "waiting_on": a.waiting_on, "opened": c.now(), "closed": None, "closed_by": None, "resolution": None}
        c.write_md(f"blockers/{bid}.md", meta, a.reason.strip() + "\n")
        print(f"{bid} opened. Commit and push blockers/{bid}.md so {a.waiting_on} sees it.")
    elif a.cmd == "close":
        if not a.blocker or not a.resolution:
            c.die("close needs a blocker id and --resolution")
        p = f"blockers/{a.blocker}.md"
        if not (c.ROOT / p).exists():
            c.die(f"no such blocker {a.blocker}")
        meta, body = c.read_md(p)
        if meta["status"] != "open":
            print("already closed")
            return 0
        allowed = {meta["opened_by"], meta["waiting_on"]}
        if not c.can_act(lead, allowed) and meta["waiting_on"] not in ("all", "gpu", "external"):
            c.die(f"only {meta['opened_by']} or {meta['waiting_on']} may close {a.blocker}", c.EXIT_NOT_YOURS)
        meta.update(status="closed", closed=c.now(), closed_by=lead, resolution=a.resolution)
        c.write_md(p, meta, body)
        print(f"{a.blocker} closed. Commit and push it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
