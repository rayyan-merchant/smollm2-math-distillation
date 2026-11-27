# HO-01 refresh audit and producer review

Status: official replacement READY on main at
d7eecad, published through handoff.py under Rayyan's separate approval of the
exact DRAFT at 595e0f38662e1a0962506684d0293fe929b20f78. All five artifact
hashes match; Rija independently verified and acknowledged on main at 236c7d7. The exact approved body was left
unchanged; current frontmatter and results/runs/ho01-publication-20261127.json
record publication after the body preview. Rija's recorded acknowledgement is retained; no acknowledgement was supplied by Rayyan's agent.

Historical evidence commit: fc219e51bed7f71b22c756b93f500829b5534471.
Full old/current hashes: results/runs/ho01-refresh-audit-20261127.json.

## Findings

- pyproject.toml changed only by adding optional decontam dependencies datasketch
  and sentence-transformers. Base dependencies and all previous extras match.
- docs/api_notes.md retains its historical bytes and appends T3.4 notes/evidence.
- Makefile, envs/train.txt, envs/serve.txt, envs/train.in, envs/serve.in and
  setup_gpu.sh are byte-identical to the historical commit.
- The two optional packages already appear in the original serving lock:
  datasketch 2.0.0 and sentence-transformers 6.2.0. No lock was regenerated.
- Original train/serve GPU reports, both metadata records and the T0.2 run
  receipt are also byte-identical to the historical evidence commit.
- A local wheel built successfully and its metadata contains the expected
  optional extra while preserving base requirements. Targeted utility,
  environment, decontamination and access-guard tests ran without GPU execution.

This diff does not invalidate the historical validated environment stacks and
does not warrant an unrequested full GPU/environment replay. It also does not
establish compatibility on all new images. Preserve the original scope: Linux,
Python 3.13.16, Tesla T4, original smoke/import/pip-check results, provenance,
warnings and limitations. Fresh lock replay remains unverified.

The later T3.4 worker used torch 2.11.0+cu130/numpy 2.1.3, while the original
serving lock has torch 2.14.0+cu132/numpy 2.4.6. Its successful execution is NOT a
fresh validation of the original serving or training locks.

## Actual consumer impact

HO-01 directly feeds T0.4 (done), T2.5 (done) and T3.5 (not started). The audited
diff requires no automatic rework of the completed test-lock/evaluator evidence.
Do not reopen those tasks or revoke other handoffs without a specific defect.
Historical consumer evidence and producing-task states remain intact. Current
registry routing has only Rija as consumer; the retired Riya acknowledgement
must not be converted into another person's approval.

## Lifecycle (revoke/create/verify/publish executed; Rija acknowledgement completed)

1. Rayyan authorizes revocation of this specific outdated HO-01 after reading
   this audit and docs/ho01_replacement_body_preview.md.
2. Run handoff.py revoke HO-01 with the actual hash-drift reason, then
   handoff.py create HO-01. Do not replace hashes or frontmatter manually.
3. Complete the generated body accurately, preserving historical T0.2 evidence
   and distinguishing appended T3.4 results. Old acknowledgements remain cleared.
4. Commit the replacement DRAFT, run handoff.py verify HO-01 and present that
   exact verified DRAFT for Rayyan's publication approval.
5. Only after actual producer approval, run handoff.py publish HO-01 and commit
   the record to main through the normal coordination workflow.
6. Rija pulls main, reads/verifies the replacement and acknowledges it personally:

```sh
git pull --rebase origin main
python scripts/coord/handoff.py verify HO-01
python scripts/coord/handoff.py ack HO-01
git add handoffs/HO-01.md
git commit -m "Acknowledge refreshed HO-01 after verification"
git push origin main
```

These are future consumer commands, not a claim they have been run. No new GPU
run, dataset transfer, automatic acknowledgement or publication is authorized
merely by this audit.
