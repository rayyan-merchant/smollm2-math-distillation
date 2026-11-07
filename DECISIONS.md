# DECISIONS.md — pre-declarations (human-owned)

Rules: the three team members fill this in together (a PR all three approve; the human committing sets `TINYMATH_ALLOW_GOVERNANCE=1`) and date it by Day 7 (11 Nov 2026), before any final run. The coding agent must not edit values here and must not proceed on any item whose status is `TBD`. The "Proposed" column is a starting point, not a decision. To change a decided value later, add a dated reason in the log at the bottom.

Status values: `TBD` (not decided) or `DECIDED`. The coordination scripts read the Status column of this table: keep the column order and the `| D<number> |` row format. `check_ready.py` blocks any task that needs a decision while its row says TBD; `python3 scripts/coord/status.py --owe` lists the TBD rows that are currently blocking something.

| ID | Decision | Proposed | Status | Decided value | Date | Decided by |
|---|---|---|---|---|---|---|
| D1 | What V0 means for the +10 point target | The stronger of zero-shot and 5-shot, chosen on validation; also report the gain over zero-shot | TBD | | | |
| D2 | How the 10-point outcome is stated | One of: reached (CI lower bound >= 10), reached in point estimate only, not reached | TBD | | | |
| D3 | System-prompt policy for the SmolLM2 chat template (it can insert a default system prompt) | One explicit policy used everywhere, including training; saved in golden prompts | TBD | | | |
| D4 | Percent handling in the scorer (`50%` vs `50`) | Strip `%` and compare the number | TBD | | | |
| D5 | Few-shot count and exemplar rule | 5 exemplars, chosen by seed from the train split before any result is seen | TBD | | | |
| D6 | Training hyperparameters | LR grid {1e-5, 2e-5, 5e-5} (extend one step if best is at an edge); 2 epochs; cosine; warmup 0.03; grad clip 1.0; effective batch about 32; max length 1024; weight decay 0.0 | TBD | | | |
| D7 | Completion length cap for training data | A percentile (for example p90) of the teacher pilot length distribution, well under 512 tokens | TBD | | | |
| D8 | Decontamination thresholds | Auto-remove: exact normalized match, MinHash Jaccard >= 0.8. Review queue: 8-gram overlap, Jaccard >= 0.7, embedding cosine >= 0.90, number-masked matches. Unreviewed flags default to removal | TBD | | | |
| D9 | OMI-2 subset split used, and ratio of original to augmented rows (identical in raw and verified) | Decide after docs/omi2_notes.md | TBD | | | |
| D10 | Max candidates per problem in both raw and verified | 2 | TBD | | | |
| D11 | Teacher sampling and size | temperature 0.7, top-p 0.8, top-k 20 (confirm on model card), max_tokens 768; N problems and k candidates set from the pilot so generation costs at most about 8 GPU-hours | TBD | | | |
| D12 | Verifier settings | Sampling temperature chosen from {0.5, 0.7}; fallback rule (majority vote vs greedy) chosen on validation; optional checks C4 and C5 kept only if they help on validation + dev param set | TBD | | | |
| D13 | Seeds | Sweeps seed 0; final runs seeds 0, 1, 2 | TBD | | | |
| D14 | Budget-match tolerance | 5% on total completion tokens | TBD | | | |
| D15 | "Best model-only config" selection rule | Highest mean validation accuracy across seeds | TBD | | | |
| D16 | Spending stop rules and cut order | Cut order: optional work, non-primary seeds, candidates per problem, N. Never cut the test protocol or the primary comparisons | TBD | | | |
| D17 | Publishing policy for checkpoints and derived datasets | Nothing published until LICENSES.md column "can we publish derived artifacts" is filled | TBD | | | |

## Change log

| Date | ID | Old value | New value | Reason | By |
|---|---|---|---|---|---|
