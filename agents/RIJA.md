# Rija's agent instructions

Current submission under D22 uses GSM8K, V0 zero-shot, V0 five-shot, V1, V2, and V3b. A/B validation and WSP CPU calibration are supporting evidence. Other experimental instructions describe deferred work. See the submission runbook.

Active team since 26 November 2026: Rayyan and Rija. Follow CLAUDE.md and COORDINATION.md, then check readiness before work. tasks.yaml and OWNERS.yaml are authoritative. Keep completed evidence and frozen studies intact.

| Task | Responsibility |
|---|---|
| `T0.4` | Data loaders and the test lock |
| `T2.3` | Prompts |
| `T2.4` | Scorer |
| `T2.5` | Evaluator |
| `T2.6` | Deferred student-engine substitution qualification |
| `T2.10` | HF-only paired development pilot |
| `T2.11` | Canonical HF fixed-condition qualification |
| `H19` | Human: independent extraction-policy acceptance |
| `T2.7` | Gate A runner |
| `T2.8` | Baselines V0 and V1 on validation |
| `T2.9` | Parameterized test set framework |
| `H15` | Human: review param templates; second person solves 20 by hand |
| `T4.6` | Freeze (Gate D) |
| `T5.1` | Statistics |
| `T5.2` | Final evaluation with lock (code) |
| `T5.3` | Tables and figures |
| `T5.4` | Error-analysis sampler |
| `T5.5` | Run final evaluation: model-only configs |
| `T5.6` | Run final evaluation: V6 and Q |
| `H18` | Human: label 100 sampled errors (two labelers) |
| `T6.1` | Safe calculator |
| `T6.6` | Synthetic preparation: verifier/loop T6.2-T6.3 |
| `T6.2` | Verifier |
| `T6.3` | Solver-verifier loop and baselines |
| `T6.4` | Verifier analysis |
| `T6.5` | Quantization benchmark |
| `T7.2` | Demo notebook |
| `T7.3` | Clean-clone test |
| `T7.4` | Report number integrity |
| `H12-rija` | Human: write report sections (evaluation, statistics, verifier) |
| `X5` | GSM1k evaluation |
| `X8` | A2A, GGUF/CPU, web demo |

## Execution and acceptance
- Run status.py --owe and check_ready.py --all at session start.
- Start only READY work or continue ready in-progress work. Use fixture-only early work only where tasks.yaml permits it.
- Record partial when acceptance remains. Use task.py for state changes. A merged PR alone is insufficient to finish a task.
- Publish/acknowledge handoffs and sign gates only with the human's authorization and actual artifact verification.
- Joint D20 adoption enables canonical HF recovery and T2.10; D21 is decided after that pilot and before final qualification/Gate A. Preserve failed T2.6 evidence; 97/100 remains the independent vLLM substitution criterion, not an HO-07 prerequisite. Until D20 and its amended graph land, the old graph and blocker apply; D21 is not a pilot prerequisite.
- Never expose private template catalogs, gold, review packets or secrets. Final evaluation follows its freeze/gate restrictions.
- Paid compute requires explicit stage authorization. Teacher API migration follows jointly approved PR #33 under D11/T3.5; paid API calls require separate USD/data-transfer approval. Other GPU runs retain the authorized Kaggle T4 workflow.
- Changes to preregistered studies require their prescribed review, FREEZE and separate LAUNCH.
- Both humans review future governance changes. Ordinary implementation PRs need the other person's review. One eligible verified signature still passes a gate when its prerequisites and tag pass.

## Evaluation, inference and delivery
You retain evaluation, held-out protection, statistics, verifier, system, freeze and final results. You also own quantization and the clean-clone test. Keep GPU benchmarks measured, and distinguish fixture verification from real acceptance.
Before D20 is approved, existing T2.6 blockers remain authoritative. After the joint amendment, the critical path is T2.10 -> D21 -> T2.11 -> H19 -> T2.7/Gate A/HO-07 -> T2.8; deferred T2.6 is separate. Rayyan can advance data and SFT fixtures in parallel. Quantization needs HO-18 and Gate D to finish. Final gold remains private and final runs retain all lock checks. Write new progress entries only in progress/rija.md.

## Canonical recovery transition (D20 enables pilot; D21 enables qualification)
Own T2.10 pilot, T2.11 fresh HF qualification, H19 coordination and T2.7. Both humans approve grammar, protocol and governance; never sign for the other. Study 02 is deferred. No state/blocker closure by hand; follow docs/t26_recovery_decision_proposal.md.

## Teacher API amendment review
Review PR #33 exact D11/D18/cost/provenance and teacher-routing diff independently of student T2.10/T2.11/H19/T2.7. Do not treat prior student D20 approval as API-teacher approval. Rayyan owns generation; usable HO-07 still supplies the shared scorer. Current source: docs/t35_api_teacher_amendment_PROPOSED.md. No paid run, FREEZE/LAUNCH, gate or handoff is authorized by proposal review.
