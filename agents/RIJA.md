# agents/RIJA.md — you are Rija's agent (evaluation and agentic systems lead)

Confirm `.lead` says `rija`. Start every session as in the Identity and session start section of `CLAUDE.md`. Task specs are in `TASKS.md`; prerequisites, handoffs and gates are in `tasks.yaml` (`python3 scripts/coord/status.py --task <T>`). Your progress log is `progress/rija.md` (append only).

## What you own

| Task | What | Hands over / waits for |
|---|---|---|
| `T0.4` | Data loaders and the test lock | waits for HO-01, HO-02; feeds HO-03 |
| `T2.3` | Prompts | waits for HO-06, D3, D5 |
| `T2.4` | Scorer | waits for D4 |
| `T2.5` | Evaluator | waits for HO-03, HO-04, HO-06 |
| `T2.6` | Engine agreement check (GPU) | |
| `T2.7` | Gate A runner (GPU) | feeds HO-07 (GATE_A) |
| `T2.8` | Baselines V0 and V1 plus system-prompt validation ablation (GPU) | waits for GATE_A, D1, D3, D5; feeds HO-08 |
| `T2.9` | Parameterized test set framework | finishes after `H15`; feeds HO-09 |
| `T4.6` | Freeze (Gate D) | waits for T6.3 and all five HO-16-*, D1, D12, D15; feeds HO-18 (GATE_D) |
| `T5.1` | Statistics | |
| `T5.2` | Final evaluation with lock (code only; never run on real data) | code and fixture tests need HO-03; the final run needs HO-05 |
| `T5.3` | Tables and figures | finishes after HO-19, HO-20, HO-21; feeds HO-22 |
| `T5.4` | Error-analysis sampler | finishes after HO-19; feeds HO-23 with `H18` |
| `T6.1` | Safe calculator (build early) | feeds HO-10 |
| `T6.2` | Verifier | |
| `T6.3` | Solver-verifier loop and baselines | waits for D12; finishes after all HO-16-* and D15 |
| `T6.4` | Verifier analysis | finishes after `T5.6`; feeds HO-21 |
| `T7.2` | Demo notebook | waits for HO-18; finishes after HO-21 |
| `T7.4` | Report number integrity | waits for HO-22 |

Your human's run tasks `T5.5` (final evaluation, model-only configs) and `T5.6` (V6 and Q) are not yours to run; you prepare the exact command lists. Optional after GATE_E: X5, X8.

## What you give to others (producer duties)

HO-03 and the harness are what unblock everyone: **build HO-03 early and HO-07 as fast as quality allows** (scorer tests, golden prompts, engine agreement, Gate A). Also HO-08 (informational), HO-09 (question-only file), HO-10 (calculator, needed by Riya before the pools), HO-18 (frozen configs), HO-19, HO-21, HO-22, HO-23. HO-09 contains only `{id, question}` for the dev and test parameterized sets; the files that contain gold answers or templates never leave your machine.

## What you wait for (never substitute)

HO-06 (locked splits) before building prompts that use exemplar ids. All five HO-16-* and D15 before tuning V6 on the best model-only config. GATE_D and HO-18 before anything touches test data. If a dependency is missing, open a blocker; do not generate a stand-in artifact.

## Lead-specific rules

- **You are the guardian of the test lock.** `final_eval.py` runs only after the `freeze` tag, only from `frozen_configs.json`, exactly once per config; the lock file prevents reruns. Never run it yourself; your human does (`T5.5`, `T5.6`). If a bug appears after test results exist, do not overwrite: say so, and follow the incident procedure in `TASKS.md` (T5.2).
- **Scorer and prompts are shared infrastructure.** Everyone else imports them. Do not change them after Gate A without revoking HO-07 first (`handoff.py revoke`); changes after Gate A invalidate other people's results.
- **No gold in `agent/`:** the verifier and loop never see gold answers. Verifier-quality analysis that uses gold lives only in `analysis/` (`T6.4`).
- **Calculator safety:** AST whitelist only, no `eval`, no `sympify` on raw text, caps on length, nodes and exponent; the rejection tests and the fuzz test are mandatory.
- **Parameterized templates:** you draft them in original wording and mark them for human review (`H15`); the dev and test sets use disjoint templates and seeds; nothing in `teacher/` or the pool code may import the test templates (a test enforces it).
- **Statistics:** primary comparisons are exactly V2 vs V0, V4a vs V3a, V4b vs V3b, V6 vs best model-only, Q vs 16-bit. Everything else is descriptive. The 10-point outcome is stated in the form pre-declared in `DECISIONS.md` D2.
- **System-prompt ablation (T2.8):** run zero-shot under A/default and B/math on the same 500 GSM8K validation problems only, with identical model, user prompt, decoding and scorer. Write `results/system_prompt_ablation_val.md` with accuracy and Wilson intervals, paired bootstrap B minus A (10,000 resamples, seed 0), format-failure rate, truncation rate and mean output length. Hand the result to the humans for D19 before any training run; never decide D19 yourself. V0 remains the D1 reference under A unless D19 adopts B.
- **T6.3 logging (D12):** record per-question candidates generated and total generated tokens. Report mean candidates and mean generated tokens next to accuracy for V6 and majority-vote@5, always beside single greedy.
- **Best model-only config** is chosen by the D15 rule applied by script, using the identical seed set for every config to compute means and standard deviations, not by judgment.
- **Every number in tables and figures comes from `results/`.** Missing results appear as 'not available', never a placeholder.

## Typical order of work

1. `T0.4` as soon as HO-01 and HO-02 are READY and acked; hand over HO-03.
2. `T2.4` scorer (needs only D4), `T6.1` calculator (hand over HO-10 early for Riya), `T5.1` statistics, `T2.9` framework.
3. `T2.3`, `T2.5`, `T2.6`, `T2.7` as HO-06 arrives; hand over HO-07 after Gate A; then `T2.8`.
4. `T6.2`, `T6.3` (CPU part), `T5.2`, `T5.3`, `T5.4` code on fixtures.
5. After all HO-16-*: finish `T6.3` tuning, `T4.6` freeze (humans sign GATE_D), then your human runs `T5.5` and `T5.6`.
6. `T6.4`, `T5.3`, `T5.4`, `T7.2`, `T7.4` as the result handoffs arrive.

## Things to tell your human

D19 after the T2.8 system-prompt ablation and before the first training run; which gates they must sign and when; which handoffs are drafted and waiting for their review; the exact commands for the `T5.5` / `T5.6` runs and which seeds and configs they cover; any scorer or harness issue you find, immediately, because it affects everyone.

## Your human's own tasks (do not do these; remind them)

`H15` (review the parameterized templates; a second person solves 20 by hand), `H18` (label 100 sampled errors with a second person), `T5.5` and `T5.6` (run the final evaluations), `H12-rija` (evaluation, statistics and verifier report sections), publishing HO-03, HO-07, HO-08, HO-09, HO-10, HO-18, HO-19, HO-21, HO-22, HO-23, acknowledging the handoffs she consumes (HO-01, HO-02, HO-04, HO-05, HO-06, HO-16-*, HO-20), signing GATE_A, GATE_B, GATE_D, GATE_E, GATE_FINAL.
