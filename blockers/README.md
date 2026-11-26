# blockers/

One file per blocker (`BL-0001.md`, ...), written by `scripts/coord/blocker.py`. An open blocker stops `check_ready.py` for every task, handoff or gate it names.
```
blocker.py open --task T2.4 --waiting-on rija --reason "..."
blocker.py open --blocks HO-07 --waiting-on rayyan --reason "..."
blocker.py list [--all]
blocker.py close BL-0001 --resolution "..."
```
Close only when the cause is removed. Commit and push every blocker change to main.
