# handoffs/

`registry.yaml` defines every handoff (producer, consumers, producing tasks, artifacts, gate). It is a governance file.
`HO-xx.md` are the records, written by `scripts/coord/handoff.py` (never by hand): front matter holds status (DRAFT, READY, REVOKED), who published, who acknowledged and the sha256 of every artifact; the body explains how it was produced, the acceptance evidence and known issues.

Quick reference:
```
handoff.py list                 # all handoffs and their state
handoff.py create HO-xx         # producer's agent: after producing tasks are done
handoff.py publish HO-xx        # producer's human
handoff.py ack HO-xx            # each consumer's human
handoff.py verify HO-xx         # anyone: do my local files match the recorded hashes?
handoff.py revoke HO-xx --reason "..."
```
Full protocol: `COORDINATION.md` section 3.
