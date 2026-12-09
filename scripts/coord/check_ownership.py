#!/usr/bin/env python3
"""Fail if the current lead's changes touch files owned by someone else.

  check_ownership.py --staged            # used by the pre-commit hook
  check_ownership.py --base origin/main  # all changes on this branch vs base (use in review/CI)

Governance files (definitions, rules, DECISIONS.md) can only be changed by a human who sets
TINYMATH_ALLOW_GOVERNANCE=1, normally via a pull request both active leads approve.
A file that no pattern covers is a violation: add it to OWNERS.yaml first (governance change).
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c  # noqa: E402


def allowed(path: str, lead: str, o: dict) -> tuple[bool, str]:
    if o.get("independent_leads") is True and lead in o.get("owners", {}):
        assigned = [*o.get("governance", []), *o.get("shared", [])]
        for paths in o["owners"].values():
            assigned.extend(paths)
        if c.path_matches(path, assigned):
            return True, ""
    if c.path_matches(path, o.get("governance", [])):
        if os.environ.get("TINYMATH_ALLOW_GOVERNANCE") == "1":
            return True, ""
        return False, ("governance file: only a human may change it "
                       "(set TINYMATH_ALLOW_GOVERNANCE=1 and get both active leads "
                       "to approve in the PR)")
    m = re.fullmatch(r"state/tasks/(.+)\.yaml", path)
    if m:
        t = c.tasks_def().get(m.group(1))
        if t and c.can_act(lead, [t["lead"], *t.get("support", [])]):
            return True, ""
        return False, f"task state for {m.group(1)} belongs to {t['lead'] if t else '?'}"
    m = re.fullmatch(r"handoffs/(HO-[^/]+)\.md", path)
    if m:
        r = c.registry().get(m.group(1))
        if r and c.can_act(lead, [r["producer"], *r.get("consumers", [])]):
            return True, ""
        return False, f"handoff {m.group(1)} is produced by {r['producer'] if r else '?'}"
    # The replacement freeze has a distinct receipt, owned by the same Gate D signers.
    if path == "gates/state/GATE_D_D20_D21.json":
        return allowed("gates/state/GATE_D.yaml", lead, o)
    m = re.fullmatch(r"gates/state/(.+)\.yaml", path)
    if m:
        g = c.gates_def().get(m.group(1))
        if g and c.can_act(lead, g["signers"]):
            return True, ""
        return False, f"{lead} is not a signer of {m.group(1)}"
    m = re.fullmatch(r"progress/(.+)\.md", path)
    if m:
        return (m.group(1) == lead), f"progress log of {m.group(1)}"
    if c.path_matches(path, o.get("shared", [])):
        return True, ""
    if c.path_matches(path, o.get("owners", {}).get(lead, [])):
        return True, ""
    for other, pats in o.get("owners", {}).items():
        if other != lead and c.path_matches(path, pats):
            return False, f"owned by {other}. Open a blocker or ask {other}'s human to make the change"
    return False, "no owner in OWNERS.yaml"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--staged", action="store_true")
    ap.add_argument("--base")
    ap.add_argument("--lead")
    a = ap.parse_args()
    lead = c.get_lead(a.lead)
    o = c.load_yaml("OWNERS.yaml") or {}
    if a.staged:
        rc, out = c.git("diff", "--cached", "--name-only")
    elif a.base:
        rc, out = c.git("diff", "--name-only", f"{a.base}...HEAD")
    else:
        c.die("use --staged or --base")
    files = [f for f in out.splitlines() if f.strip()]
    bad = []
    for f in files:
        ok, why = allowed(f, lead, o)
        if not ok:
            bad.append((f, why))
    if bad:
        print(f"OWNERSHIP VIOLATION for lead '{lead}':")
        for f, why in bad:
            print(f"  - {f}: {why}")
        return 1
    print(f"ownership OK ({len(files)} file(s) for {lead})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
