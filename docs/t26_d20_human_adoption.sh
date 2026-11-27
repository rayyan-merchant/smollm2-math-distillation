#!/usr/bin/env bash
# HUMAN RUN ONLY: CLAUDE.md section 5 / DECISIONS.md require a human governance commit.
# Read the approved amendment and recorded approvals before running this script.
# Does not approve/merge a PR, change blockers, select questions or launch compute.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
if [ -n "$(git status --porcelain)" ]; then
  echo 'Stop: commit or preserve existing work; a clean checkout is required.' >&2
  exit 1
fi
: "${CPU_PYTHON:=python3}"
"$CPU_PYTHON" - <<'PY'
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

patch = Path('docs/t26_recovery_governance_v2_PROPOSED.patch')
expected = '552154e971ae7f805ba1cdc2a7b86a64ad0d4fbebb106cff7acf8b9da4c37d47'
if hashlib.sha256(patch.read_bytes()).hexdigest() != expected:
    raise SystemExit('Patch hash mismatch')
receipt = Path('results/runs/t26-D20-joint-approval-20261127.json')
a = json.loads(receipt.read_text())
if a['patch_sha256'] != expected or a['joint_human_approval_recorded'] is not True:
    raise SystemExit('Exact joint approval receipt required')
if a['approvals']['rayyan']['human'] != 'Rayyan Merchant':
    raise SystemExit('Rayyan approval missing')
if a['approvals']['rija']['human'] != 'Rija Ali':
    raise SystemExit('Rija approval missing')
subprocess.run(['git', 'apply', '--check', str(patch)], check=True)
subprocess.run(['git', 'apply', str(patch)], check=True)
p = Path('DECISIONS.md')
lines = p.read_text().splitlines()
if sum(line.startswith('| D20 |') for line in lines) != 1:
    raise SystemExit('Exactly one D20 row required')
for i, line in enumerate(lines):
    if line.startswith('| D20 |'):
        columns = line.split('|')
        if columns[4].strip() != 'TBD':
            raise SystemExit('Unexpected D20 state; inspect before adoption')
        columns[4] = ' DECIDED '
        columns[5] = (' ' + columns[3].strip() + ' Joint approval evidence: '
                      + str(receipt) + '. ')
        columns[6] = ' ' + datetime.now(timezone.utc).date().isoformat() + ' '
        columns[7] = ' Rayyan Merchant and Rija Ali (recorded named approvals) '
        lines[i] = '|'.join(columns)
if not any(line.startswith('| D21 |') and line.split('|')[4].strip() == 'TBD'
           for line in lines):
    raise SystemExit('D21 must remain TBD')
p.write_text('\n'.join(lines) + '\n')
PY
"$CPU_PYTHON" scripts/coord/validate.py
"$CPU_PYTHON" scripts/coord/render_tasks.py
"$CPU_PYTHON" scripts/coord/render_tasks.py --check
git diff --check
git diff --stat
# Review the actual changes before the human invokes the commit stage below.
if [ "${1:-}" != '--commit-reviewed' ]; then
  echo 'Applied locally; no commit. Review git diff, then use the printed human commands:'
  echo 'git add DECISIONS.md TASKS.md tasks.yaml CLAUDE.md COORDINATION.md gates/gates.yaml handoffs/registry.yaml agents/RIJA.md agents/RAYYAN.md HUMAN_TASKS.md'
  echo 'TINYMATH_ALLOW_GOVERNANCE=1 git commit -m "T2.10: adopt jointly approved D20 HF canonical governance"'
  echo 'git push origin HEAD:refs/heads/codex/t26-hf-recovery-review'
  exit 0
fi
git add DECISIONS.md TASKS.md tasks.yaml CLAUDE.md COORDINATION.md gates/gates.yaml handoffs/registry.yaml agents/RIJA.md agents/RAYYAN.md HUMAN_TASKS.md
TINYMATH_ALLOW_GOVERNANCE=1 git commit -m 'T2.10: adopt jointly approved D20 HF canonical governance'
echo 'Human governance commit created. Push to the existing review PR; no merge or launch occurred.'
