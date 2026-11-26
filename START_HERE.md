# START_HERE.md — setting up the repo (30 minutes, once)

This folder is the repo skeleton: rules, task graph, handoff/gate/blocker tooling, per-person agent instructions. Nothing in it needs a GPU.

## 1. First person (anyone, once)
```
cd tinymath
git init -b main
git add -A && git commit -m "TinyMath: coordination skeleton"    # do this BEFORE set_lead.sh (the ownership hook would reject a mixed first commit)
git remote add origin <your-remote> && git push -u origin main
```
Set branch protection on `main` (pull requests need one reviewer who is not the author; direct pushes of coordination files stay allowed).

## 2. Everyone
```
git clone <your-remote> && cd tinymath
pip install pyyaml pytest
scripts/coord/set_lead.sh rayyan|rija      # writes .lead and installs the pre-commit ownership hook
python3 scripts/coord/validate.py               # graph has no deadlocks, references exist
python3 -m pytest tests/coord -q -k "not live"  # tooling tests (the 'live' simulation takes about 3 minutes)
python3 scripts/coord/status.py --owe
python3 scripts/coord/check_ready.py --all
```

## 3. Together (Day 1)
- Shared storage is configured in `configs/storage.yaml`: `tinymath-research/tinymath-data` (dataset) for data/pools/predictions and `tinymath-research/tinymath-checkpoints` (model) for `checkpoints/`. Confirm both active leads have access; see `COORDINATION.md` section 8 for transfer commands. Storage changes are governance changes: PR, both active leads approve, `TINYMATH_ALLOW_GOVERNANCE=1`.
- Start filling `DECISIONS.md`; every row except the pilot-dependent ones (D7, D18 at Gate C; D9 after the OMI-2 notes; D19 after the T2.8 ablation) by Day 7.
- Read `COORDINATION.md` and your own section of `HUMAN_TASKS.md`.

## 4. Starting your agent
Open your coding agent in the repo root and give it this first message (replace NAME):

> You are NAME's agent. Read CLAUDE.md, then agents/NAME.md, then COORDINATION.md. Run the session-start routine in CLAUDE.md section 2, tell me what status.py --owe and check_ready.py --all show, and propose which READY task to start. Do not start any task that check_ready reports as BLOCKED, and do not work around a block: open a blocker and tell me.

At the start of every later session use the same message (it re-reads the rules and pulls current state).

## 5. What the first week looks like
Rayyan's agent starts `T0.1` (scaffold); everyone else's first tasks are BLOCKED until Rayyan's handoffs HO-01 and HO-02 are published and acknowledged. That is intended: it is the first test that the process works. Rija's `T2.4` (scorer) and `T6.1` (calculator) become READY as soon as HO-02 is acknowledged and the decision they need (D4) is DECIDED.
