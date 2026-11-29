# TinyMath execution runbook — partial

29 November 2026. Durations below are unknown unless backed by the named genuine
run receipt. Do not infer execution approval from this runbook. Follow current
readiness and the exact source/request/resource authorization for each job.

| Stage / owner | Executable entry or prerequisite | Duration/resource evidence | Required output and stop condition |
|---|---|---|---|
| Input verification / consuming lead | `python scripts/coord/handoff.py verify HO-06` (and the task's other handoffs) | CPU hash verification; no GPU needed | Every registered artifact matches. Missing data stops that consumer; never rebuild locked splits. |
| HF pilot / Rija | Adopted hf_prepare/canonical_hf interfaces and docs/t26_controller_boundary_execution_20261129.md; exact private frozen package retained by Rija | 48 questions / 96 planned generations; 3,500-second worker cap, 4,100-second provider cap in reviewed plan; actual duration unknown | Separate genuine LAUNCH approval, current resource evidence, fresh official controller checks and one named submission. Preserve the returned receipt and terminal status; verify before local gold analysis. Release GPU; no duplicate submission. |
| Canonical qualification/baselines / Rija | T2.11, applicable H19, T2.7 and T2.8 readiness; D21 then D19 | Runtime forecast must use actual pilot timing | Qualification, Gate A/HO-07 and baseline evidence. No additional prompt search or HF/vLLM study. |
| Luna API / Rayyan | T3.5 readiness, adopted D11; see docs/t35_execution_packet_20261129.md | Required pilot 1,000 candidate requests; live price/access/throughput and numeric USD envelope pending | Supported-field evidence, durable submission/custom IDs, raw response/error/usage ledger, local scoring/quality report and Gate C decisions. Stop on ambiguous submission or unsupported settings; reconcile before retry. No successful request duplication. |
| Pool stages / Rayyan | Task-specific accepted inputs and D7; H16/H17 reviews where required | CPU; real-pool runtime not measured | Text-free manifests and review/audit evidence; default exclusion for unresolved contamination; accepted pool handoffs before training. |
| SFT acceptance / Rayyan | PR #45 preparation; HO-07, D19 and official T4.1 readiness before real acceptance | No native SFT acceptance measured yet | Authorized 20-step dry run and 10-example overfit with approved criterion, actual serialization/masking/renderer evidence. Verify terminal state and release GPU. |
| Training pilot / Rayyan | T4.2, accepted HO-12 and completed T4.1 | 200 steps required; step time, throughput, peak memory and full-run projection pending | reports/train_pilot.json, decreasing loss and required non-reported validation integration. Release GPU and update resource ledger. |
| Five configurations / Rayyan | T4.3/T4.4/T4.5-* and configuration-specific accepted pool | Current D6/D13 unless joint reduction adopted; measured GPU forecast required | Checkpoints, per-epoch validation selection, common approved seeds and actual run/token/accounting receipts; publish HO-16-* only after acceptance. |
| Freeze/final evaluation / Rija | T4.6 and Gate D, frozen configurations, final-evaluation permissions | Forecast after measured evaluator/training pilot | Locked one-time final outputs; no development use of test results. Release GPU and retain rerun-lock evidence. |
| Verifier/quantization/report / Rija with Rayyan support | Applicable tasks and accepted frozen checkpoint; pending report inputs remain explicit | No timing claim before actual run | Genuine analysis/tables, quality/latency/memory evidence, final report and clean-clone acceptance. |

Before every GPU job: verify no conflicting reservation, the approved account,
current quota/charging evidence and runtime/source/profile hashes. After every
terminal success or failure: confirm the provider has stopped and reservations
are released, record actual usage, download only permitted small evidence and
authorized artifacts, preserve failure logs and do not relaunch automatically.

No end-to-end generation/training command is invented here. Teacher runner,
pool builders, sweep and seed runner are absent on current main; SFT and dedup
implementations are in review PRs. Add exact tested commands as those tasks land.
T7.1 remains partial until its command-help and final clean-clone requirements pass.
