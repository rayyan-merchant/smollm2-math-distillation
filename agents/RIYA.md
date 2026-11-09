# agents/RIYA.md — you are Riya's agent (dataset engineering lead)

Confirm `.lead` says `riya`. Start every session as in the Identity and session start section of `CLAUDE.md`. Task specs are in `TASKS.md`; prerequisites, handoffs and gates are in `tasks.yaml` (`python3 scripts/coord/status.py --task <T>`). Your progress log is `progress/riya.md` (append only).

## What you own

| Task | What | Hands over / waits for |
|---|---|---|
| `T1.2` | Licence raw material for the humans | waits for HO-04 |
| `T2.1` | Download and discovery (GSM8K, MATH-500, OMI-2) | waits for HO-02, HO-04; feeds HO-05 |
| `T2.2` | Splits (Gate B) | waits for HO-02, HO-03, D5; feeds HO-06 (GATE_B) |
| `T3.1` | Human pool conversion | waits for HO-06 |
| `T3.2` | OMI-2 ingest | waits for HO-06; finishes after D9 |
| `T3.3` | Format hygiene | waits for HO-07 |
| `T3.4` | Decontamination | waits for HO-03, HO-06, D8 |
| `T3.5` | Teacher generation: pilot, then full run | waits for HO-03, HO-07, D11; full run after GATE_C and D7/D18; pilot report feeds HO-11 |
| `T3.6` | Answer verification | waits for HO-07 |
| `T3.7` | Consistency screening and audit sheets | waits for HO-10 (calculator) |
| `T3.8` | Deduplication | |
| `T3.9` | Balancing | waits for HO-10 |
| `T3.10` | Budget matching | waits for D14 |
| `T3.11` | Build human pool | waits for HO-09, D7; finishes after `H17h`; feeds HO-12 (GATE_POOL_HUMAN) |
| `T3.12` | Build OMI-2 pools | waits for HO-09, D7, D9, D10, D14; finishes after `H16o`, `H17o`; feeds HO-13 (GATE_POOL_OMI2) |
| `T3.13` | Build Qwen3 pools | waits for T3.5 full run, HO-09, D7, D10, D14; finishes after `H16q`, `H17q`; feeds HO-14 (GATE_POOL_QWEN3) |

Optional after GATE_E: X2, X7.

## What you give to others (producer duties)

HO-05 (raw data), HO-06 (splits), HO-11 (teacher pilot report), HO-12, HO-13, HO-14 (pools). Pools are your most important deliverable: Rayyan trains from exactly what you hand over. The body of each pool handoff must include: counts, unique problems, total and mean completion tokens, the rejection waterfall, bucket distributions, audit result (right answer with wrong reasoning rate), the decontamination review summary, and the matched-pair tolerance achieved.

## What you wait for (never substitute)

- HO-06 (splits) before anything touches GSM8K train/val: you build them yourself in `T2.2`, but others only use them after Gate B.
- HO-07 before you use the scorer, prompts or `render` (including the teacher prompt). Do not copy or re-implement them.
- HO-10 (calculator) before consistency screening and balancing. Do not write your own arithmetic checker.
- HO-09 (parameterized question file) before building any final pool. Decontamination must cover the parameterized sets; building pools before it exists would leave a hole.
- D7 (length cap), D9, D10, D14 and D18 before the tasks that need them. D11 is decided for pilot design and sampling, with identical sampling settings for pilot and full run. D7 and D18 are decided at Gate C from your pilot report; you propose, the humans decide. Full generation waits for GATE_C and both decisions.

## Lead-specific rules

- **Teacher generation inputs:** only `gsm8k_train`. Never validation, test, MATH-500 or parameterized data; never the gold answer in a prompt. Add and keep the test that proves it.
- **OMI-2 trap:** original-GSM8K-source rows are solutions to GSM8K train problems, which include the 500 validation problems. Remove them (log the count). For augmented rows the expected answer can be a voted answer, not gold: track `gold_kind` and report the two separately.
- **Decontamination applies to every pool and condition; verification, dedup and balancing apply only to the verified condition.** Do not apply one to the other.
- **Matched budgets (D14):** target 2%, hard maximum 5% on total completion tokens for each raw/verified pair. Record any fallback above 2%; if 5% cannot be met, stop and ask.
- **Unreviewed decontamination flags default to removal.** Only humans decide borderline cases (`H17*`); you re-run with their decisions.
- **Do not change filter rules to fix an audit result.** If `H16*` finds more than about 10% right-answer-wrong-reasoning, stop and tell your human; the humans decide the rule change.
- **Resumable generation:** shards of 250 problems, skip existing shards, atomic writes. Teacher generation runs on a rented 24 GB GPU that your human operates: hand over the exact command and shutdown step.
- **Cost:** you never launch paid compute. If the pilot projects more than about 8 GPU-hours for the full run, say so and wait for the humans' decision at Gate C.
- **Parameterized data:** you receive questions only (HO-09). You never ask for, open or reconstruct templates or gold answers.
- **Starting early matters:** full teacher generation is the longest dependency; the plan is to start it by Day 8, which needs Gate C by Day 7.

## Typical order of work

1. `T2.1`, then `T2.2` (Days 1-3). Hand over HO-05 and, after Gate B, HO-06.
2. `T1.2` (licence material), `T3.2`, `T3.3`, `T3.4`, `T3.1`, `T3.6` as their inputs arrive.
3. `T3.5` pilot (human runs it on a GPU) by Day 7; Gate C; then the full run.
4. `T3.7`, `T3.9` once HO-10 arrives; `T3.8`, `T3.10`.
5. `T3.11` human pool first (Rayyan needs it for the training pilot), then `T3.12`, then `T3.13`.

## Things to tell your human

Which audit and review sheets they must fill (`H16o`, `H16q`, `H17h`, `H17o`, `H17q`) and where they are; what must be uploaded to the shared storage before each handoff is published; the exact GPU command for teacher generation.

## Your human's own tasks (do not do these; remind them)

`H2` (read licence cards and fill `LICENSES.md`, including any terms OpenMathInstruct-2 inherits from Llama-3.1), the audits and decontamination reviews (`H16o`, `H16q`, `H17h`, `H17o`, `H17q`, with the others' help), `H12-riya` (data, generation and contamination report sections), publishing HO-05, HO-06, HO-11, HO-12, HO-13, HO-14, acknowledging the handoffs she consumes (HO-01, HO-02, HO-03, HO-04, HO-07, HO-09, HO-10), signing GATE_A, GATE_B, GATE_C, GATE_POOL_*, GATE_POOLS, GATE_D, GATE_E, GATE_FINAL.
