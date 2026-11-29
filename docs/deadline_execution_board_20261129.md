# Execution board — updated 30 November 2026

Source: origin/main 9f2fc69, official Rayyan checks, current PR states and Rayyan's
30 November report that all 96 HF pilot generations passed evidence verification.
Private pilot results were not independently reopened here; Rija owns human
review/D21. This is a dated snapshot, not coordination state or approval.

| Task | Actual status | Genuine dependency / owner | Next executable action | Resource evidence / approval |
|---|---|---|---|---|
| T2.10 | Execution COMPLETE per Rayyan: all 96 generations evidence-verified; human review/D21 pending | Rija; independent review and final analysis | Finish existing review/D21; do not rerun the successful pilot | Actual elapsed time/cost receipt not inspected here |
| T2.11 / H19 / T2.7 / HO-07 | Pending canonical route | Rija; pilot, joint D21, qualification/applicable review, Gate A | Complete existing protocol from real pilot evidence; publish verified HO-07 | Approved runtime/forecast and applicable human decisions; no extra HF/vLLM study |
| T2.8 / D19 | Pending | Rija/both leads; Gate A | Required validation baselines/system ablation, then actual D19 decision | Measured forecast; training waits for D19 |
| T3.5 | Production BLOCKED; runner absent | Joint PR47 adoption unlocks T3.14 CPU prep; Rija HO-07 still gates real integration/execution | After adoption implement minimal teacher runner/report with fixtures; then accepted evaluator and authorized live pilot | 250 x 4 requests; conditional Batch $1 / standard $2 pilot caps; no paid approval |
| T3.8 | Implemented in PR44; progress conflict resolved at 660d703 | Rija peer review requested | Review/adopt existing code; task remains partial on its branch | Code/tests/evidence byte-identical after rebase; existing reported59 passes |
| T3.3 / T3.6 | BLOCKED | Rayyan; HO-07; T3.6 also existing T3.1/T3.2 | Implement real shared-scorer stages once handoff passes | CPU; no measured runtime |
| T3.7 / T3.9 / T3.10 | BLOCKED | Rayyan; verification, calculator handoff and dedup/balancing dependencies | Existing graph order; audit sheets require actual verified inputs | CPU and genuine human audit labels |
| T3.11 / HO-12 | BLOCKED | Rayyan; format hygiene, D7 and own H17h review | Build from accepted inputs, complete review and publish pool | Converted local human data is not an accepted frozen pool |
| T3.12 / HO-13 | BLOCKED | Rayyan; upstream filter/verify/balance/match stages, D7 and human audits | Build raw/verified OMI-2 pair under D9/D14 | Actual source availability and survivor counts must be checked; no invented pool size |
| T3.13 / HO-14 | BLOCKED | Rayyan; teacher generation plus downstream stages and reviews | Build own-teacher pair only after genuine generation evidence | Minimum full 2,000 x 2 remains a post-pilot D18 decision |
| T4.1 | PARTIAL; PR45 ready for CPU review, no blocking independent CPU finding | Rija peer approval; HO-07/D19/BL19 and bounded real acceptance | Merge only CPU preparation after peer review; preserve all real acceptance | Existing110/9 evidence inspected, not rerun; no GPU acceptance |
| T4.2 | BLOCKED | Rayyan; T4.1, accepted HO-12, D19 | Implement/run 200-step training pilot when permitted | Measure step time, tokens/s, peak memory and full-chain forecast |
| T4.3 / T4.4 | Production BLOCKED; scripts absent | Joint amendment unlocks T4.7 fixture coding; original production prerequisites stay | After adoption implement mock-tested fixed-LR selection/common-seed runners | No GPU or real training until original readiness and stage approval pass |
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

Immediate review items: PR44 dedup and PR45 CPU SFT preparation (Rija requested);
PR47 contains the only consolidated governance proposal and inert tested patch.
After joint adoption: Rayyan starts T3.14 and T4.7, Rija starts T6.6. No actual
implementation permission is inferred from this proposal or from the pilot result.
The single proposed
deadline reduction in deadline_experiment_reduction_PROPOSED_20261129.md needs both
leads. No reduction has changed D6/D13/D15 or current acceptance rules. Teacher
spending/transfer approval must bind a concrete implemented and validated request;
the cost packet alone cannot be approved as a launchable job.
