#!/usr/bin/env python3
"""Validate tasks.yaml, handoffs/registry.yaml and gates/gates.yaml: references exist, no deadlocks.

A deadlock is a cycle in the graph whose nodes are (task, start|partial|done), handoffs, gates and decisions.
Run in CI and after every change to a definition file. Exit 1 on any problem.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c  # noqa: E402


def main() -> int:
    tasks, reg, gates = c.tasks_def(), c.registry(), c.gates_def()
    probs: list[str] = []
    dec_ids = set(c.decisions_status())
    decision_after = c.decision_after_def()

    def need_task(tok: str, where: str):
        tid, mode = c.parse_token(tok)
        if tid not in tasks:
            probs.append(f"{where}: unknown task {tok}")
        if mode not in ("done", "partial"):
            probs.append(f"{where}: bad mode in {tok}")

    for did, tokens in decision_after.items():
        if did not in dec_ids:
            probs.append(f"decision_after: unknown decision {did}")
        for tok in tokens:
            need_task(tok, f"decision_after {did}")

    allowed_keys = {"title", "lead", "support", "kind", "compute", "needs", "handoffs_in", "gates", "decisions", "after_partial"}
    for tid, t in tasks.items():
        extra = set(t) - allowed_keys
        if extra:
            probs.append(f"{tid}: unknown key(s) {sorted(extra)} (a comma inside an unquoted title breaks YAML flow mappings; quote the title)")
        if not t.get("title"):
            probs.append(f"{tid}: missing title")
        if t.get("kind") not in ("agent", "human"):
            probs.append(f"{tid}: kind must be agent or human")
        e = c.effective_task(tid)
        if e["lead"] not in c.LEADS:
            probs.append(f"{tid}: bad lead {e['lead']}")
        for s in e["support"]:
            if s not in c.LEADS:
                probs.append(f"{tid}: bad support {s}")
        for tok in e["needs"] + e["after_partial"]["needs"]:
            need_task(tok, tid)
        for h in e["handoffs_in"] + e["after_partial"]["handoffs"]:
            if h not in reg:
                probs.append(f"{tid}: unknown handoff {h}")
        for g in e["gates"] + e["after_partial"]["gates"]:
            if g not in gates:
                probs.append(f"{tid}: unknown gate {g}")
        for d in e["decisions"] + e["after_partial"]["decisions"]:
            if d not in dec_ids:
                probs.append(f"{tid}: unknown decision {d}")
        if not re.fullmatch(r"[A-Za-z0-9._-]+", tid):
            probs.append(f"{tid}: bad id characters")
    produced = set()
    for hid, r in reg.items():
        if r["producer"] not in c.LEADS:
            probs.append(f"{hid}: bad producer")
        for x in r.get("consumers", []):
            if x not in c.LEADS:
                probs.append(f"{hid}: bad consumer {x}")
        for tok in r.get("produced_by", []):
            need_task(tok, hid)
            tid = c.parse_token(tok)[0]
            if tid in tasks and tasks[tid]["lead"] != r["producer"] and r["producer"] not in tasks[tid].get("support", []):
                probs.append(f"{hid}: producing task {tid} is led by {tasks[tid]['lead']}, not producer {r['producer']}")
        if r.get("gate") and r["gate"] not in gates:
            probs.append(f"{hid}: unknown gate {r['gate']}")
        if not r.get("artifacts") and not r.get("informational"):
            probs.append(f"{hid}: no artifacts listed")
        produced.add(hid)
    for gid, g in gates.items():
        for tok in g.get("requires_tasks", []):
            need_task(tok, gid)
        for s in g["signers"]:
            if s not in c.LEADS:
                probs.append(f"{gid}: bad signer {s}")
        for d in g.get("requires_gates", []):
            if d not in gates:
                probs.append(f"{gid}: unknown required gate {d}")
    used = {h for tid in tasks for h in c.effective_task(tid)["handoffs_in"] + c.effective_task(tid)["after_partial"]["handoffs"]}
    for hid, r in reg.items():
        if hid not in used and not r.get("informational"):
            probs.append(f"{hid}: no task consumes it (mark informational: true if intended)")


    # ---- producer/consumer consistency (uses effective tasks, so the bootstrap handoff is included)
    uses: dict[str, set] = {}
    for tid in tasks:
        e = c.effective_task(tid)
        for h in e["handoffs_in"] + e["after_partial"]["handoffs"]:
            if h in reg:
                uses.setdefault(h, set()).add(e["lead"])
                r = reg[h]
                if e["lead"] != r["producer"] and e["lead"] not in r.get("consumers", []):
                    probs.append(f"{tid}: lead {e['lead']} uses {h} but is not listed as a consumer of it")
    for hid, r in reg.items():
        if r.get("informational"):
            continue
        for cons in r.get("consumers", []):
            if cons not in uses.get(hid, set()):
                probs.append(f"{hid}: consumer {cons} has no task that depends on it (remove from consumers or add the dependency)")

    # ---- deadlock check
    graph: dict[tuple, set] = {}

    def node_for(tok: str):
        tid, mode = c.parse_token(tok)
        return ("task", tid, mode)

    def add(n, deps):
        graph.setdefault(n, set()).update(deps)

    def deps_of(needs, handoffs, gate_ids, decisions):
        d = {node_for(x) for x in needs}
        d |= {("handoff", h) for h in handoffs}
        d |= {("gate", g) for g in gate_ids}
        d |= {("decision", did) for did in decisions}
        return d

    for tid in tasks:
        e = c.effective_task(tid)
        add(("task", tid, "start"), deps_of(e["needs"], e["handoffs_in"], e["gates"], e["decisions"]))
        add(("task", tid, "partial"), {("task", tid, "start")})
        ap = e["after_partial"]
        add(("task", tid, "done"), {("task", tid, "partial")} | deps_of(ap["needs"], ap["handoffs"], ap["gates"], ap["decisions"]))
    for did in dec_ids:
        add(("decision", did), {node_for(x) for x in decision_after.get(did, [])})
    # token 'T@done' and 'T@partial' map onto the nodes above ('done' is the default mode)
    for hid, r in reg.items():
        add(("handoff", hid), {node_for(x) for x in r.get("produced_by", [])} | ({("gate", r["gate"])} if r.get("gate") else set()))
    for gid, g in gates.items():
        add(("gate", gid), {node_for(x) for x in g.get("requires_tasks", [])} | {("gate", d) for d in g.get("requires_gates", [])})

    WHITE, GREY, BLACK = 0, 1, 2
    color = {n: WHITE for n in graph}
    stack: list = []

    def dfs(n):
        color[n] = GREY
        stack.append(n)
        for m in graph.get(n, ()):
            if m not in color:
                continue
            if color[m] == GREY:
                cyc = stack[stack.index(m):] + [m]
                probs.append("DEADLOCK cycle: " + " -> ".join(":".join(map(str, x)) for x in cyc))
            elif color[m] == WHITE:
                dfs(m)
        stack.pop()
        color[n] = BLACK

    sys.setrecursionlimit(10000)
    for n in list(graph):
        if color[n] == WHITE:
            dfs(n)

    if probs:
        print("INVALID definitions:")
        for p in probs:
            print("  -", p)
        return 1
    print(f"definitions OK: {len(tasks)} tasks, {len(reg)} handoffs, {len(gates)} gates, {len(dec_ids)} decisions, no deadlocks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
