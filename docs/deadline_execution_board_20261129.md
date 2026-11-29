# Execution board — 29 November 2026

Source: live origin/main 9f2fc69, official Rayyan check_ready --all and targeted
T7.1/T3.5 checks. This is a dated snapshot, not coordination state or approval.

| Task | Actual status | Genuine dependency / owner | Next executable action | Resource evidence / approval |
|---|---|---|---|---|
| T2.10 | PR46 adopted; pilot FREEZE reported in chat, no run result verified here | Rija; exact private package and separate LAUNCH records | Rija verifies current resources and submits the existing approved pilot once stage authorization passes | 48 questions/96 generations; reviewed 3,500s worker and 4,100s provider limits; no actual duration yet |
| T2.11 / H19 / T2.7 / HO-07 | Pending canonical route | Rija; pilot, joint D21, qualification/applicable review, Gate A | Complete existing protocol from real pilot evidence; publish verified HO-07 | Approved runtime/forecast and applicable human decisions; no extra HF/vLLM study |
| T2.8 / D19 | Pending | Rija/both leads; Gate A | Required validation baselines/system ablation, then actual D19 decision | Measured forecast; training waits for D19 |
| T3.5 | BLOCKED; adopted policy but runner absent | Rija HO-07; Rayyan implementation and stage approvals; BL-0021 | Prepare docs now; implement/test after base readiness, then approved field preflight and required pilot | 250 x 4 requests; conditional proposed $0.01 preflight/$1 pilot caps, not approved or measured |
| T3.8 | READY on main; implementation already in open PR44 | Rayyan; Rija peer review of 36f8b76 | Review/adopt existing deterministic dedup implementation; do not duplicate unchanged work | Existing reported 59 synthetic passes; no new compute needed for unchanged review |
| T3.3 / T3.6 | BLOCKED | Rayyan; HO-07; T3.6 also existing T3.1/T3.2 | Implement real shared-scorer stages once handoff passes | CPU; no measured runtime |
| T3.7 / T3.9 / T3.10 | BLOCKED | Rayyan; verification, calculator handoff and dedup/balancing dependencies | Existing graph order; audit sheets require actual verified inputs | CPU and genuine human audit labels |
| T3.11 / HO-12 | BLOCKED | Rayyan; format hygiene, D7 and own H17h review | Build from accepted inputs, complete review and publish pool | Converted local human data is not an accepted frozen pool |
| T3.12 / HO-13 | BLOCKED | Rayyan; upstream filter/verify/balance/match stages, D7 and human audits | Build raw/verified OMI-2 pair under D9/D14 | Actual source availability and survivor counts must be checked; no invented pool size |
| T3.13 / HO-14 | BLOCKED | Rayyan; teacher generation plus downstream stages and reviews | Build own-teacher pair only after genuine generation evidence | Minimum full 2,000 x 2 remains a post-pilot D18 decision |
| T4.1 | PARTIAL; draft PR45 CPU preparation | Rayyan/Rija; HO-07, D19, BL-0019 and bounded GPU acceptance | Review existing code, then real renderer/checkpoint/dry-run/overfit acceptance | No accepted native SFT timing; actual stage approval required |
| T4.2 | BLOCKED | Rayyan; T4.1, accepted HO-12, D19 | Implement/run 200-step training pilot when permitted | Measure step time, tokens/s, peak memory and full-chain forecast |
| T4.3 / T4.4 | BLOCKED; scripts absent | Rayyan; T4.1/HO-07 then T4.3; no after_partial allowance | Preserve graph; implement when ready using adopted D6/D13 | Reduction proposal needs both leads before code adopts changed settings |
| T4.5-* (all five) | BLOCKED | Rayyan; T4.2-4, relevant frozen pool handoff, D19 | Start each configuration as its actual prerequisites pass | Proposed minimum five two-epoch runs; hours unknown until measured pilot |
| T7.1 | READY at start; now scripted PARTIAL | Rayyan; future interfaces and T5.6 for completion | README/jobs written; extend exact command sequence as actual interfaces land | Five current CLI help checks pass; no GPU/API cost |

Every other READY Rayyan task is human work: **H2, H11, H12-rayyan, H12-riya**.
H2 needs genuine card/licence review; H11 needs genuine assigned-paper reading.
The H12 report tasks can draft methods now, but final results sections wait for
their task-defined handoffs. Agents must not record human reading or labels on
their behalf. Optional X tasks are blocked and outside the deadline plan.

After accepted HO-07 is actually verified/acknowledged, close BL-0021 through
blocker.py with that evidence, commit/push and rerun readiness. Do not leave a
resolved blocker open or close it before its cause is removed.

Immediate review items: PR44 dedup and PR45 SFT preparation; the single proposed
deadline reduction in deadline_experiment_reduction_PROPOSED_20261129.md needs both
leads. No reduction has changed D6/D13/D15 or current acceptance rules. Teacher
spending/transfer approval must bind a concrete implemented and validated request;
the cost packet alone cannot be approved as a launchable job.
