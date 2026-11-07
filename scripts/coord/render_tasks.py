#!/usr/bin/env python3
"""Fill the '- Coordination:' line under every '### Txx' heading in TASKS.md from tasks.yaml.

  render_tasks.py          # rewrite TASKS.md
  render_tasks.py --check  # exit 1 if TASKS.md is out of date (used by tests)

Families: a heading 'T4.5' with no task of that exact id is rendered from every task whose id starts with 'T4.5-'.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as c  # noqa: E402


def produces(tid: str) -> list[str]:
    return [h for h, r in c.registry().items() if any(c.parse_token(x)[0] == tid for x in r.get("produced_by", []))]


def describe(tid: str) -> str:
    t = c.effective_task(tid)
    ap = t["after_partial"]
    parts = [f"lead **{t['lead']}**" + (f" (support: {', '.join(t['support'])})" if t["support"] else "")]
    if t["needs"]:
        parts.append("needs tasks: " + ", ".join(t["needs"]))
    if t["handoffs_in"]:
        parts.append("needs handoffs: " + ", ".join(t["handoffs_in"]))
    if t["gates"]:
        parts.append("needs gates: " + ", ".join(t["gates"]))
    if t["decisions"]:
        parts.append("needs decisions: " + ", ".join(t["decisions"]))
    later = []
    for k, label in (("needs", "tasks"), ("handoffs", "handoffs"), ("gates", "gates"), ("decisions", "decisions")):
        if ap[k]:
            later.append(f"{label} {', '.join(ap[k])}")
    if later:
        parts.append("to finish also needs: " + "; ".join(later))
    out = produces(tid)
    if out:
        parts.append("feeds handoff: " + ", ".join(out))
    return " | ".join(parts)


def render(text: str) -> str:
    lines = text.splitlines()
    cur = None
    res = []
    for ln in lines:
        m = re.match(r"^### (T\d+\.\d+[A-Za-z]?)\b", ln)
        if m:
            cur = m.group(1)
        if ln.startswith("- Coordination:") and cur:
            defs = c.tasks_def()
            if cur in defs:
                ln = f"- Coordination: {describe(cur)}"
            else:
                fam = [t for t in defs if t.startswith(cur + "-")]
                if fam:
                    ln = "- Coordination: one task per config. " + " ;; ".join(f"`{t}`: {describe(t)}" for t in fam)
                else:
                    ln = f"- Coordination: UNKNOWN TASK {cur} (add it to tasks.yaml)"
        res.append(ln)
    return "\n".join(res) + ("\n" if text.endswith("\n") else "")


def main() -> int:
    p = c.ROOT / "TASKS.md"
    old = p.read_text(encoding="utf-8")
    new = render(old)
    if "--check" in sys.argv:
        if new != old:
            print("TASKS.md is out of date. Run: python3 scripts/coord/render_tasks.py")
            return 1
        print("TASKS.md in sync with tasks.yaml")
        return 0
    p.write_text(new, encoding="utf-8")
    print("TASKS.md updated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
