# Proposed submission-scope amendment (review only)

**Status: proposal only. No task, decision, gate, handoff or blocker state has been changed. Joint approval by both active leads and the official coordination workflow are required before adoption.**

## Proposed current submission scope

The evaluated student remains `HuggingFaceTB/SmolLM2-360M-Instruct` at revision `a10cc1512eabd3dde888204e902eca88bddb4951`; the benchmark for all core comparisons is GSM8K. Current required configurations are V0 zero-shot A, V0 five-shot A (official reference), V1 structured A, V2 human SFT and V3b raw GPT-6 Luna response distillation. The completed system A/B validation ablation remains a supporting result. V-WSP remains an independent, CPU-only exploratory calibration with no validation result; the result packet is on PR #68.

Only V2 and V3b require conventional student training. They start from the same original student checkpoint and use the adopted shared recipe. Raw V3b response data are not answer-correctness filtered. Final model comparison is on GSM8K; no result is filled until an accepted run artifact supports it.

## Proposed deferrals

Keep the implementations and historical evidence, but remove these from the current required execution path: OpenMathInstruct-2 training, V3a/V4a/V4b, verified-pool comparisons, agentic solver-verifier and voting, NF4, MATH-500, parameterized benchmark, GRPO, curriculum, RAG, MCP/A2A and additional student architectures. Record them as future work; do not mark them complete.

## Proposed governance changes, once jointly approved

1. Add a dated scope decision to `DECISIONS.md`; preserve every previous decision row and log entry.
2. Update only affected current-scope task rows and dependency edges in `TASKS.md`, `tasks.yaml` and generated task documentation. Retain the data, teacher, SFT, distillation, baseline, final GSM8K evaluation and test-protection requirements.
3. Update gate and handoff criteria so final current-scope acceptance covers the five required student configurations and GSM8K only; preserve separate harness, teacher-pool, training and final-test safeguards.
4. Keep WSP as descriptive CPU calibration and do not insert its calibration accuracy as a core model comparison. Integrate its evidence after PR #68 merges.
5. Keep `COORDINATION.md`, `CLAUDE.md`, role files and owner boundaries synchronized only through the repository governance workflow. Do not manually edit state files, close blockers or imply a gate passed.

## Required evidence before adoption

Both leads must approve the exact amendment patch. The repository graph validator, documentation generator and relevant coordination regressions must pass on the proposed commit. A final diff review must confirm that no completed history, artifact hashes, test-data lock, owner boundary or production authorization was removed.

## Ownership and integration boundary

The draft README, dependency edits, and `.env.example` are Rayyan-owned under the current `OWNERS.yaml`. `.gitignore` and `OWNERS.yaml` are governance-controlled. The proposed demo paths (`app/app.py`, `src/tinymath/demo.py`, `src/tinymath/eval/offline_smoke.py`, report/figure scripts, and their tests) have no complete owner mapping. Proposed allocation for joint review: Rayyan owns `.env.example`; Rija owns the demo, evaluation smoke, report-number/figure scripts, demo tests and notebooks. Do not apply this allocation or ignore-rule change until both leads approve the exact governance diff. Review files and the generated owner patch are proposals only; the patch hash is recorded alongside the branch submission materials.

## Current execution decisions and report branch

D7 and D18 remain TBD in the current graph; this proposal does not select values. The evidence-bound evaluation/methodology section at `3409f04e4f05419e70066996d4d59b71d4573fe5` is already included in the inspected `origin/main` history; keep that single source. The WSP CPU calibration result is on branch commit `94dba57ee6c6a2e6b1940e4ec57750b66a020e92` and is integrated into this consolidation branch, but not into `main`.
