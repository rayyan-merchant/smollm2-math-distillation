# Rayyan's agent instructions

Current submission under D22 uses GSM8K, V0 zero-shot, V0 five-shot, V1, V2, and V3b. A/B validation and WSP CPU calibration are supporting evidence. Other experimental instructions describe deferred work. See the submission runbook.

Active team since 26 November 2026: Rayyan and Rija. Follow CLAUDE.md and COORDINATION.md, then check readiness before work. tasks.yaml and OWNERS.yaml are authoritative. Keep completed evidence and frozen studies intact.

| Task | Responsibility |
|---|---|
| `T0.1` | Repo scaffold |
| `T0.2` | Environments |
| `T0.3` | Utilities |
| `T1.1` | Pin revisions |
| `T1.2` | Licence raw material |
| `H2` | Human: read cards and fill LICENSES.md |
| `H11` | Human: read assigned papers, write docs/lit notes |
| `T2.1` | Download and discovery |
| `T2.2` | Splits (Gate B) |
| `T3.1` | Human pool conversion |
| `T3.2` | OpenMathInstruct-2 ingest |
| `T3.3` | Format hygiene |
| `T3.4` | Decontamination |
| `T3.5` | Teacher generation (pilot, then full run) |
| `T3.6` | Answer verification |
| `T3.7` | Consistency screening and audit sheets |
| `T3.8` | Deduplication |
| `T3.9` | Balancing |
| `T3.10` | Budget matching |
| `T3.11` | Build human pool |
| `T3.12` | Build OMI-2 pools |
| `T3.13` | Build Qwen3 pools |
| `T3.14` | CPU preparation of data and teacher components |
| `H17h` | Human: decontamination review, human pool |
| `H16o` | Human: manual audit, OMI-2 verified pool |
| `H17o` | Human: decontamination review, OMI-2 pools |
| `H16q` | Human: manual audit, Qwen3 verified pool |
| `H17q` | Human: decontamination review, Qwen3 pools |
| `T4.1` | SFT script |
| `T4.7` | Synthetic preparation: training runners T4.2-T4.4 |
| `T4.2` | Training pilot |
| `T4.3` | Sweep orchestrator |
| `T4.4` | Seed runner |
| `T4.5-V2` | Run sweep and seeds: V2 |
| `T4.5-V3a` | Run sweep and seeds: V3a |
| `T4.5-V4a` | Run sweep and seeds: V4a |
| `T4.5-V3b` | Run sweep and seeds: V3b |
| `T4.5-V4b` | Run sweep and seeds: V4b |
| `T7.1` | README and runbook |
| `H12-rayyan` | Human: write report sections (training, distillation, quantization) |
| `H12-riya` | Human: write data, generation and contamination report sections (Rayyan) |
| `X1` | Data-scaling curve |
| `X2` | Curriculum loop |
| `X3` | GRPO (V5) |
| `X4` | Calculator-in-the-loop decoding |
| `X6` | Qwen2.5-0.5B-Instruct second student |
| `X7` | RAG over solved problems |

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

## Data and training
You own the former Riya data/licensing/teacher/pool work as well as training, environments and shared utilities. Review HO-03, HO-07, HO-09 and HO-10 when needed. Owned outputs still need complete tasks, actual acceptance and the required publication, even if their handoff has no external consumer.
Training and scoring must use the exact reviewed prompt renderer. Verify completion-only loss and end-of-turn handling. Keep tokenizer accounting consistent across pool budgets and training. Use locked seeds, learning-rate grid, candidate caps and matched token budgets. D7/D18 follow the teacher pilot; D19 follows the baseline ablation. Never train on unfinished pools.
H12-riya remains a stable task ID for your data/generation/contamination report. Write new progress entries only in progress/rayyan.md.

## Canonical recovery review (D20 enables pilot; D21 enables qualification)
Review environment/source/snapshot pins, exposure inventory and compute accounting. Independently label H19 and review pilot reasoning. Own all teacher/training/data alignment; HF student changes do not decide teacher backend; jointly approved API teacher policy is governed separately by D11/T3.5 in PR #33. Accept HO-07 only after the canonical gate, signature/tag, publication and artifact verification.
