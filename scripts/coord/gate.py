#!/usr/bin/env python3
"""Gates are explicit human sign-offs. A gate passes after one eligible signer verifies it and signs,
its prerequisites are met, and its required tag exists.

  gate.py status
  gate.py sign GATE_B     # a signer's HUMAN; requires the gate's prerequisite tasks to be done
  gate.py tag GATE_B      # after one eligible signature: creates the annotated git tag (then push tags)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["status", "sign", "tag"])
    ap.add_argument("gate", nargs="?")
    ap.add_argument("--lead")
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    gates = c.gates_def()

    if a.cmd == "status":
        for gid, g in gates.items():
            st = c.gate_state(gid)
            signed = st.get("signed_by") or {}
            unmet = c.gate_unmet(gid)
            flag = "PASSED" if not unmet else "open"
            sigs = " ".join(f"{s}:{'Y' if s in signed else 'n'}" for s in g["signers"])
            print(f"{gid:18} {flag:7} {sigs:28} tag={g.get('tag') or '-':20} {g['title']}")
        return 0

    if not a.gate or a.gate not in gates:
        c.die(f"unknown gate {a.gate}")
    g = gates[a.gate]
    lead = c.get_lead(a.lead)
    stale = c.stale_repo()
    if stale:
        c.die(f"STALE: {stale}", c.EXIT_STALE)

    if a.cmd == "sign":
        if lead not in g["signers"]:
            c.die(f"{lead} is not a signer of {a.gate} (signers: {', '.join(g['signers'])}).", c.EXIT_NOT_YOURS)
        problems = []
        for tok in g.get("requires_tasks", []):
            ok, why = c.token_met(tok)
            if not ok:
                problems.append(why)
        for dep in g.get("requires_gates", []):
            for m, _ in c.gate_unmet(dep):
                problems.append(m)
        if problems:
            c.die("Cannot sign yet. Prerequisites not met:\n  - " + "\n  - ".join(problems), c.EXIT_BLOCKED)
        st = c.gate_state(a.gate)
        st.setdefault("signed_by", {})[lead] = {"at": c.now(), "note": a.note}
        st["gate"] = a.gate
        c.dump_yaml(f"gates/state/{a.gate}.yaml", st)
        print(f"{lead} signed {a.gate}. One eligible signature is sufficient.")
        print("Commit and push gates/state/" + a.gate + ".yaml")
        if g.get("tag"):
            print(f"Create the tag from the signed commit: scripts/coord/gate.py tag {a.gate}")
    elif a.cmd == "tag":
        problems = c.gate_unmet(a.gate, require_tag=False)
        if problems:
            c.die("Cannot tag: " + "; ".join(message for message, _ in problems), c.EXIT_BLOCKED)
        signed = c.gate_signatures(g, c.gate_state(a.gate))
        tag = g.get("tag")
        if not tag:
            c.die(f"{a.gate} has no tag")
        rc, out = c.git("tag", "-l", tag)
        if tag in out.split():
            print(f"tag {tag} already exists")
            return 0
        rc, out = c.git("tag", "-a", tag, "-m", f"{a.gate}: {g['title']} (signed by {', '.join(signed)})")
        if rc != 0:
            c.die(f"git tag failed: {out}")
        print(f"created tag {tag}. Push it: git push origin {tag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
