#!/usr/bin/env python3
"""Is this task allowed to start (or finish)? Agents MUST run this before touching a task.

Usage:
  check_ready.py T2.4                # can I start T2.4?
  check_ready.py T3.12 --finish      # can I mark T3.12 done (after_partial conditions)?
  check_ready.py --all               # readiness of every task of my lead

Exit codes: 0 ready | 10 blocked | 11 stale checkout (pull first) | 12 not your task | 20 already done | 2 usage
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c  # noqa: E402


def evaluate(tid: str, lead: str, finish: bool = False, allow_support: bool = True,
             project_lead_authorization: Path | None = None,
             launch_envelope: Path | None = None, launch_manifest: Path | None = None):
    defs = c.tasks_def()
    if tid not in defs:
        return c.EXIT_USAGE, [f"unknown task {tid}"], []
    t = c.effective_task(tid)
    assigned = [t["lead"], *(t["support"] if allow_support else [])]
    mine = c.can_act(lead, assigned)
    if not mine:
        return c.EXIT_NOT_YOURS, [f"{tid} belongs to {t['lead']}; you are {lead}. Do not work on it."], []
    st = c.task_state(tid)["status"]
    if st == "done" and not finish:
        return c.EXIT_DONE, [f"{tid} is already done"], []
    phase = "finish" if (finish or st == "partial") else "start"
    unmet = c.unmet_conditions(tid, lead, phase)
    if (tid == "T3.5" and finish and project_lead_authorization
            and c.valid_t35_project_lead_override(project_lead_authorization, lead,
                                                   launch_envelope, launch_manifest)):
        unmet = [item for item in unmet if not item[0].startswith("open blocker BL-0022:")]
    if unmet:
        return c.EXIT_BLOCKED, [m for m, _ in unmet], [w for _, w in unmet]
    return c.EXIT_READY, [], []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("task", nargs="?")
    ap.add_argument("--lead")
    ap.add_argument("--finish", action="store_true")
    ap.add_argument("--project-lead-authorization", type=Path,
                    help="Rayyan's exact T3.5 full-run waiver record; waives BL-0022 only")
    ap.add_argument("--launch-envelope", type=Path,
                    help="Exact launch envelope bound by the project-lead authorization")
    ap.add_argument("--launch-manifest", type=Path,
                    help="Exact launch manifest bound by the project-lead authorization")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    lead = c.get_lead(a.lead)

    stale = c.stale_repo()
    if stale:
        print(f"STALE: {stale}\nCoordination state may be outdated. Pull first, then re-run.")
        return c.EXIT_STALE

    if a.all:
        rows = []
        for tid, t in c.tasks_def().items():
            if not c.can_act(lead, [t["lead"]]):
                continue
            code, msgs, who = evaluate(tid, lead)
            st = c.task_state(tid)["status"]
            label = {0: "READY", 10: "BLOCKED", 20: "done"}.get(code, str(code))
            if st in ("in_progress", "partial") and code == c.EXIT_READY:
                label = st.upper()
            rows.append((tid, label, t["title"], sorted(set(who))))
        for tid, label, title, who in rows:
            extra = f"  waiting on: {', '.join(who)}" if who else ""
            print(f"{tid:10} {label:12} {title}{extra}")
        return 0

    if not a.task:
        c.die("give a task id or --all")
    code, msgs, who = evaluate(a.task, lead, a.finish,
                               project_lead_authorization=a.project_lead_authorization,
                               launch_envelope=a.launch_envelope,
                               launch_manifest=a.launch_manifest)
    if code == c.EXIT_READY:
        suffix = " under the recorded Rayyan full-run override" if a.project_lead_authorization else ""
        print(f"READY: {a.task} may {'be marked done' if a.finish else 'start'}{suffix}.")
        return code
    if code == c.EXIT_BLOCKED:
        print(f"BLOCKED: {a.task} must NOT proceed. Unmet conditions:")
        for m, w in zip(msgs, who):
            print(f"  - {m}   [waiting on: {w}]")
        print("\nWhat to do: do not work around this. Record it with\n"
              f"  scripts/coord/blocker.py open --task {a.task} --waiting-on <person> --reason '...'\n"
              "then pick another READY task (check_ready.py --all) or stop and tell your human.")
        return code
    print(f"{'NOT YOURS' if code == c.EXIT_NOT_YOURS else 'INFO'}: {msgs[0]}")
    return code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        sys.exit(0)
