# Include from the Makefile:  include coord.mk
.PHONY: status owe ready gates handoffs blockers validate-coord test-coord
status:
	python3 scripts/coord/status.py
owe:
	python3 scripts/coord/status.py --owe
ready:
	python3 scripts/coord/check_ready.py --all
gates:
	python3 scripts/coord/gate.py status
handoffs:
	python3 scripts/coord/handoff.py list
blockers:
	python3 scripts/coord/blocker.py list
validate-coord:
	python3 scripts/coord/validate.py && python3 scripts/coord/render_tasks.py --check
test-coord:
	python3 -m pytest tests/coord -q
