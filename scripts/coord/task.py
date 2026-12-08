#!/usr/bin/env python3
"""Change task state. Enforces check_ready rules.

  task.py start T2.4
  task.py partial T3.12 --note "draft pools built; waiting on audit + decontam review"
  task.py done T2.4 --evidence "pytest tests/test_scorer.py: 34 passed; acceptance (a),(b) pass"
  task.py reopen T2.4 --reason "scorer bug found"
  task.py show T2.4

States: todo -> in_progress -> (partial) -> done.  partial = everything that can be done now is done,
the rest waits on after_partial conditions (human review, GPU run, gate, handoff).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_ready  # noqa: E402
import common as c  # noqa: E402


def must_own(tid: str, lead: str) -> dict:
    if tid not in c.tasks_def():
        c.die(f"unknown task {tid}")
    t = c.effective_task(tid)
    if not c.can_act(lead, [t["lead"], *t["support"]]):
        c.die(f"{tid} belongs to {t['lead']}; {lead} may not change its state.", c.EXIT_NOT_YOURS)
    return t


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["start", "partial", "done", "reopen", "show"])
    ap.add_argument("task")
    ap.add_argument("--lead")
    ap.add_argument("--note", default="")
    ap.add_argument("--evidence", default="")
    ap.add_argument("--reason", default="")
    a = ap.parse_args()
    lead = c.get_lead(a.lead)
    t = must_own(a.task, lead)
    st = c.task_state(a.task)

    if a.cmd == "show":
        print(c.yaml.safe_dump({"definition": t, "state": st}, sort_keys=False))
        return 0

    stale = c.stale_repo()
    if stale:
        c.die(f"STALE: {stale}", c.EXIT_STALE)

    if a.cmd == "start":
        if st["status"] in ("in_progress",):
            print(f"{a.task} already in progress")
            return 0
        code, msgs, _ = check_ready.evaluate(a.task, lead, finish=False)
        if code == c.EXIT_DONE:
            c.die(f"{a.task} is done. Use 'reopen' with a reason if it must be redone.", c.EXIT_DONE)
        if code != c.EXIT_READY:
            c.die("Cannot start. " + "; ".join(msgs), code)
        c.set_task_state(a.task, status="in_progress", lead=t["lead"], by=lead, started=st.get("started") or c.now())
        print(f"{a.task} -> in_progress")
    elif a.cmd == "partial":
        if st["status"] != "in_progress":
            c.die(f"{a.task} must be in_progress (is {st['status']}).")
        if not a.note:
            c.die("--note is required: say what is finished and exactly what the human must do next (command, hardware).")
        c.set_task_state(a.task, status="partial", partial_note=a.note, by=lead)
        print(f"{a.task} -> partial. Next steps recorded. Commit and push state/tasks/{a.task}.yaml.")
    elif a.cmd == "done":
        if st["status"] not in ("in_progress", "partial"):
            c.die(f"{a.task} must be in_progress or partial (is {st['status']}).")
        if not a.evidence:
            c.die("--evidence is required: tests run, counts, acceptance checks and their results.")
        unmet = c.unmet_conditions(a.task, lead, "finish")
        if unmet:
            c.die("Cannot finish. Unmet:\n" + "\n".join(f"  - {m} [waiting on: {w}]" for m, w in unmet), c.EXIT_BLOCKED)
        c.set_task_state(a.task, status="done", evidence=a.evidence, by=lead, finished=c.now())
        produced = [h for h, r in c.registry().items() if any(c.parse_token(x)[0] == a.task for x in r.get("produced_by", []))]
        print(f"{a.task} -> done. Commit and push state/tasks/{a.task}.yaml.")
        if produced:
            print(f"This task contributes to handoff(s): {', '.join(produced)}. When all their producing tasks are done run: "
                  "scripts/coord/handoff.py create <HO-id>")
    elif a.cmd == "reopen":
        if not a.reason:
            c.die("--reason is required")
        live = []
        for h, r in c.registry().items():
            if any(c.parse_token(x)[0] == a.task for x in r.get("produced_by", [])):
                m = c.load_handoff(h)
                if m and m.get("status") in ("READY", "DRAFT"):
                    live.append(h)
        if live:
            c.die(f"{a.task} feeds handoff(s) {', '.join(live)} that are still live. The producer must revoke them first:\n"
                  f"  scripts/coord/handoff.py revoke {live[0]} --reason '...'")
        c.set_task_state(a.task, status="in_progress", reopened_reason=a.reason, by=lead)
        print(f"{a.task} reopened. Consumers of its handoffs are blocked until they are re-published.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
