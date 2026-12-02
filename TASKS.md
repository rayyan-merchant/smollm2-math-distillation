# TASKS.md — TinyMath implementation tasks for the coding agent

How to use: this file holds the SPEC of each task (what to build, how it is tested). WHO does it, WHAT it waits for and WHAT it hands over live in `tasks.yaml`, `handoffs/registry.yaml` and `gates/gates.yaml`, and are enforced by scripts. The `Coordination` line under each task is generated from those files; never edit it by hand (`python3 scripts/coord/render_tasks.py` regenerates it; a test fails if it is out of date).

Before you touch ANY task: `python3 scripts/coord/check_ready.py <TASK>`. If it says BLOCKED, do not start, do not work around it, do not guess; follow its instructions (open a blocker, pick another READY task, or stop). Details: `COORDINATION.md` and `CLAUDE.md`.

Tags: `(CPU)` runs and tests on CPU; `(GPU)` needs a GPU: finish the CPU-testable part, mark the task `partial` with a note that gives the exact human command, and wait. Nothing here overrides a `DECIDED` value in `DECISIONS.md`.

## Gates (defined in `gates/gates.yaml`; see `python3 scripts/coord/gate.py status`)

| Gate | Passes when | Tag |
|---|---|---|
| GATE_B | Splits locked: sizes, zero overlap, manifest committed | `splits-locked` |
| GATE_A | `reports/gate_a.json` all green | `gate-a-passed` |
| GATE_C | Teacher pilot reviewed; D7 and D18 decided | none |
| GATE_POOL_HUMAN / _OMI2 / _QWEN3 | Each pool built, decontaminated, audited, budget-matched | `pool-*-frozen` |
| GATE_POOLS | The human and raw Luna pool gates passed | `pools-frozen` |
| GATE_D | Freeze: configs, checkpoints, and GSM8K test spec final | `freeze` |
| GATE_E | Optional work go/no-go | none |
| GATE_FINAL | Submission package complete | `final` |

Dependency spine: T0.* -> T2.1 -> T2.2 -> T2.3/T2.4 -> T2.5 -> T2.7 (Gate A) -> pools and training. T6.1 (calculator) is built early because T3.7 and T3.9 use it. D22 limits the submission path to GSM8K, V2 and raw V3b. Other task rows preserve deferred protocols.

---

## PHASE 0 — Scaffold and shared utilities

### T0.1 Repo scaffold (CPU)
- Coordination: lead **rayyan** | feeds handoff: HO-01
- Do: create the layout in the Repository layout section of `CLAUDE.md`; `pyproject.toml` (src layout, package `tinymath`); `Makefile` that includes `coord.mk` (`include coord.mk`) plus targets `setup-train`, `setup-serve`, `test`, `lint`, `splits`, `param`, `gate-a`, `baselines-val`, `pools`, `sweep CONFIG=V2`, `freeze`, `tables`, `clean-clone-test` (stubs allowed; GPU targets warn and exit non-zero without a GPU); do NOT overwrite `.gitignore` (it is a governance file and already correct); ruff config; `docs/progress.md` header.
- Accept: `make test` and `make lint` run and pass (empty test suite allowed).

### T0.2 Environments (CPU, vLLM smoke test needs GPU)
- Coordination: lead **rayyan** | needs tasks: T0.1 | feeds handoff: HO-01
- Do: `envs/train.in` and `envs/serve.in` with the package lists in the Environments section of `CLAUDE.md`; `scripts/freeze_env.sh train|serve` (writes `envs/*.txt` from `pip freeze`); `setup_gpu.sh` (creates both envs from the frozen files, sets `HF_HOME`, runs smoke tests). Install, record exact versions and Python version in `docs/api_notes.md`.
- Accept: import smoke test passes in each env (train: torch, transformers, trl, datasets, accelerate, bitsandbytes, math_verify, sympy; serve: vllm, math_verify, sympy, datasketch, sentence_transformers). vLLM GPU smoke test marked `PARTIAL - needs GPU` if no GPU.

### T0.3 Utilities (CPU)
- Coordination: lead **rayyan** | needs tasks: T0.1 | feeds handoff: HO-02
- Files: `utils/io.py`, `seeds.py`, `manifest.py`, `tokens.py`, `runlog.py`, `config.py`; tests in `tests/utils/`.
- Spec:
  - `read_jsonl(path) -> Iterator[dict]`, `write_jsonl(path, rows)` (atomic: temp file then rename), `sha256_file(path) -> str`, `iter_shards(dir, pattern)`.
  - `set_all_seeds(seed: int) -> None` (python, numpy, torch if installed).
  - `write_manifest(dir) -> Path` writes `MANIFEST.json` with relative path, size, sha256, row count (for `.jsonl`) per file; stable across runs on unchanged data.
  - `tokens.py`: `get_student_tokenizer(revision)`, `count_tokens(text) -> int` using the student tokenizer.
  - `RunLog` dataclass with the run-log fields in the Data schemas section of `CLAUDE.md`; `RunLog.write()` saves `results/runs/{run_id}.json` and appends a row to `results/results.csv`.
  - `config.py`: `load_yaml(path) -> dict`, `config_hash(cfg) -> str` (stable sha256 of canonical JSON).
- Accept: tests for roundtrip, atomic write (interrupted write leaves no partial file), manifest stability, config hash stability under key reordering.

### T0.4 Data loaders and the test lock (CPU)
- Coordination: lead **rija** | needs handoffs: HO-01, HO-02 | feeds handoff: HO-03
- Files: `data/loaders.py`, `tests/test_no_test_access.py`.
- Spec: `load_split(name, *, final=False) -> list[dict]` where `name` in `gsm8k_train, gsm8k_val, gsm8k_test, math500, param_dev, param_test`. Test splits (`gsm8k_test`, `math500`, `param_test`) raise unless `final=True` and env `TINYMATH_FINAL=1`. `load_heldout_questions() -> dict[str, list[dict]]` returns only `{id, question}` for val, test, math500, param_dev, param_test (no gold) and is the only path decontamination may use for test text. Parameterized questions are read from `data/param/param_heldout_questions.jsonl` (the file handed over in HO-09), never from the templates or the gold files.
- Accept: tests check the raise behavior; a grep-based test fails if any file under `src/` other than `data/loaders.py` and `eval/final_eval.py` references the test file names or `final=True`; a test fails if anything under `src/tinymath/agent/` imports `tinymath.data` loaders.

---

## PHASE 1 — Support for literature, licences and pinning

### T1.1 Pin revisions (CPU, needs network)
- Coordination: lead **rayyan** | needs tasks: T0.3 | feeds handoff: HO-04
- Do: `scripts/pin_revisions.py` queries the Hugging Face Hub for the current commit SHA of: `HuggingFaceTB/SmolLM2-360M-Instruct`, `Qwen/Qwen3-8B` (models); `openai/gsm8k`, `nvidia/OpenMathInstruct-2`, and the MATH-500 dataset (candidate id `HuggingFaceH4/MATH-500`; if it does not exist, stop and ask) (datasets). Writes `configs/revisions.yaml` with id, sha, date. All loaders must take `revision` from this file.
- Accept: file written; a test confirms loaders refuse to run without a revision. HUMAN review (H3).

### T1.2 Licence raw material (CPU, needs network)
- Coordination: lead **rayyan** | needs handoffs: HO-04
- Do: `scripts/fetch_license_info.py` saves each dataset/model card's licence field and README text to `docs/licenses_raw/`. Do not interpret or decide. `LICENSES.md` is human-owned (H2).
- Accept: files saved; no claims about publishability made by the agent.

---

## PHASE 2 — Data, splits, evaluation harness, baselines

### T2.1 Download and discovery (CPU, needs network)
- Coordination: lead **rayyan** | needs handoffs: HO-02, HO-04 | feeds handoff: HO-05
- Do: `scripts/download_data.py`.
  1. GSM8K `main` config: assert 7,473 train, 1,319 test.
  2. MATH-500: assert 500 rows; record field names.
  3. OpenMathInstruct-2: do NOT download in full. First print the available splits, columns and `problem_source` value counts from a small sample into `docs/api_notes.md`; then load one smaller subset split (or stream) and keep only GSM8K-type rows by `problem_source`.
  4. Write raw dumps to `data/raw/` (read-only) and a manifest.
- Accept: assertions pass; `docs/api_notes.md` lists the real OMI-2 splits, columns and source values; if any of these differ from the assumptions (fields `problem`, `generated_solution`, `expected_answer`, `problem_source`), stop and report.

### T2.2 Splits — Gate B (CPU)
- Coordination: lead **rayyan** (support: rija) | needs tasks: T2.1 | needs handoffs: HO-02, HO-03 | needs decisions: D5 | feeds handoff: HO-06
- Do: `scripts/make_splits.py --seed 42` and `data/splits.py`.
  - Assign ids from original index: `gsm8k_train_{i}`, `gsm8k_test_{i}`.
  - `rng = random.Random(42)`; shuffle indices 0..7472; first 500 -> `gsm8k_val.jsonl`; remaining 6,973 (sorted) -> `gsm8k_train.jsonl`; official test -> `gsm8k_test.jsonl`. Record fields: `id, question, solution, gold_answer` (`gold_answer` = text after `####`, commas removed).
  - Normalized-text duplicate check across all pairs of splits (lowercase, strip punctuation and whitespace). Log duplicates; remove any train-side copy of a val/test item; log it.
  - Choose 5 few-shot exemplar ids from the train split with `random.Random(43)` among problems whose solution has 2-4 lines; save `data/splits/fewshot_ids.json`. (D5 may override: ask if TBD.)
  - Write `data/splits/MANIFEST.json` with seed and sha256s.
- Accept tests: sizes 500 / 6,973 (or fewer only if duplicates were removed, then logged) / 1,319; no id overlap; no normalized-text overlap between splits; re-running gives byte-identical files. Gate: GATE_B (one eligible signer verifies and signs), then handoff HO-06.

### T2.3 Prompts (CPU)
- Coordination: lead **rija** | needs handoffs: HO-02 | needs decisions: D3, D5 | to finish also needs: handoffs HO-04, HO-06 | feeds handoff: HO-07
- Files: `configs/prompts.yaml`, `eval/prompts.py`, `scripts/make_golden.py`, `tests/golden_prompts.txt`, `tests/test_prompts.py`.
- Spec: templates from the Prompts section of `CLAUDE.md` (`zero_shot`, `v1`). `configs/prompts.yaml` stores `system_prompts.default` (A) and `system_prompts.math` (B). Extract A by script from the pinned tokenizer's chat template, never type it by hand: render a conversation without a system message and with the extracted default explicitly supplied, confirm they match, and record the template behavior in `docs/api_notes.md`. B is exactly: "You are a mathematical reasoning assistant. Solve each problem carefully using logical, step-by-step reasoning. Verify your arithmetic and provide the final numerical answer in the requested format." `build_messages(prompt_id: str, question: str, fewshot: list[dict] | None, system='default') -> list[dict]` accepts only `'default'` or `'math'`. `render(tokenizer, messages, system='default') -> str` uses `tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)` with the selected system setting. Training uses the same `render` (with the completion appended) so training and evaluation prompts cannot diverge. D3 selects A for all core configurations unless the humans adopt B through D19.
- Accept: golden tests cover zero-shot, 5-shot and V1 under `default`, and zero-shot under `math`, for 3 fixed questions in `tests/golden_prompts.txt`. Tests confirm that `math` differs from `default` only in the system message. Template code and fixture tests can start early. Before finishing, verify the pinned tokenizer from HO-04 and the five locked exemplars from HO-06. The training renderer integration is checked in T4.1.

### T2.4 Scorer (CPU)
- Coordination: lead **rija** | needs handoffs: HO-02 | needs decisions: D4 | feeds handoff: HO-07
- Files: `eval/scorer.py`, `tests/test_scorer.py`.
- Spec:
  - `extract_answer(text) -> Extraction(answer: str | None, method: 'boxed' | 'marked' | 'none')`. Take the LAST `\boxed{...}` with balanced-brace parsing (nested braces OK). Else the last match of a clear 'final answer is X' pattern (case-insensitive). Else `none`. No fallback to the last number in the text.
  - `normalize_answer(s) -> str`: strip `$`, thousands commas, markdown bold, trailing period, surrounding whitespace, trailing unit words; map `\dfrac`/`\tfrac` to `\frac`; percent per D4 (if `TBD`, stop and ask).
  - `gsm8k_gold(solution: str) -> str`: text after `####`, commas removed.
  - `is_correct(pred: str | None, gold: str) -> bool`: `None` is wrong. Use Math-Verify (`parse`/`verify`) after writing a discovery script that shows how the pinned version parses plain numbers (wrap values in `$...$` or `\boxed{}` if needed; record in `docs/api_notes.md`); fallback numeric comparison with relative tolerance 1e-6.
  - `score_item(output: str, gold: str, finish_reason: str) -> ItemScore(correct, format_failure, truncated, extracted)`; `truncated = finish_reason == 'length'`; a missing answer is `format_failure=True`, counted wrong.
- Required test cases (at least 30; each as a parametrized case): `1,000` vs `1000`; `$5.00` vs `5`; `5.0` vs `5`; `50%` per D4; `\frac{1}{2}` vs `0.5`; negatives; `18 dollars` vs `18`; two boxed answers (last wins); nested braces `\boxed{\frac{3}{4}}`; `**18**`; 'The final answer is 18.'; no answer; output cut at 512 tokens (no answer, `truncated=True`); wrong sign; very large numbers; `\boxed{ 18 }` with spaces; `\boxed{18}.`; `18.0` vs `18`; `0.50` vs `0.5`; decimal vs fraction; text before and after the boxed answer; empty string; `None`.
- Acceptance tests: (a) every val gold solution converted via the T3.1 conversion function (use a local stub until T3.1 exists) scores 100%; (b) changing one digit in every correct answer drops the score to 0%.

### T2.5 Evaluator (CPU logic; GPU run)
- Coordination: lead **rija** | needs tasks: T2.3, T2.4 | needs handoffs: HO-01, HO-03, HO-04, HO-06 | feeds handoff: HO-07
- Files: `eval/evaluator.py`, `scripts/run_eval.py`, `configs/eval/*.yaml`, `tests/test_evaluator.py`.
- Spec: `EvalConfig(run_id, config_id, model_path, revision, prompt_id, split, n_fewshot, max_new_tokens=512, temperature=0.0, engine='vllm'|'hf', batch_size)`. `run_eval(cfg, generate_fn=None) -> tuple[Path, Path]` returns the predictions JSONL and summary JSON paths. Loads data through `load_split(cfg.split)` with `final=False` (test splits therefore fail here by design). Generation is injectable (`generate_fn(prompts: list[str], params) -> list[GenResult(text, finish_reason, n_tokens)]`). vLLM engine: offline `LLM`, temperature 0, `max_tokens=512`, stop at EOS only. HF engine: batched `generate`, left padding, greedy. Summary: `n`, accuracy, Wilson 95% CI, format-failure rate, truncation rate, mean/median/p95 output tokens, wall time, config hash, data manifest hash. Write a `RunLog`.
- Accept: with a mock `generate_fn` the pipeline runs end to end on 20 val items on CPU; test confirms test splits are refused; `(GPU)` run of 20 val items with the real base model succeeds with both engines (else `PARTIAL - needs GPU`).

### T2.6 Deferred student-engine substitution qualification (GPU)
- Coordination: lead **rija** | needs tasks: T2.5 | needs decisions: D20
- Preserve the original failed check, corrected 0/100, all predictions/hashes and studies. Historical acceptance was not met.
- Independent future HF-vLLM qualification retains at least 97/100 matching valid normalized numeric answers; missing/invalid pairs fail. Report replay, tokens, accuracy, format, batch/order and performance separately.
- This task is not a prerequisite for the canonical Gate A or HO-07. Defer new GPU work unless required by an approved core decision. Never mix student engines before qualification.

### T2.7 Canonical HF Gate A runner (CPU + GPU)
- Coordination: lead **rija** | needs tasks: T2.4, T2.5, T2.11, H19 | needs handoffs: HO-06 | needs decisions: D20, D21 | feeds handoff: HO-07
- Implement the versioned acceptance suite in docs/t26_gate_a_v2_proposed.md, once D20/D21 are DECIDED. Validate current source/runtime receipts, fixed-condition HF replay 100/100 exact tokens, scorer gold/mutation/invalid tests, native tokenization/provenance, test protection and end-to-end metrics.
- H19 independently validates any adopted new extraction grammar. No minimum model accuracy or format compliance; report them separately.
- Accept: actual bound reports/gate_a.json, all required checks pass, eligible human signature and gate-a-passed tag. Then draft/publish HO-07 through normal human lifecycle. No T2.6 substitution prerequisite.

### T2.10 HF-only paired development pilot (CPU + GPU)
- Coordination: lead **rija** | needs tasks: T2.5 | needs handoffs: HO-06 | needs decisions: D20 | feeds handoff: HO-07
- Exactly the single revision-3 natural-language candidate and unchanged control; 48 unexposed validation questions, complete approved exclusions, native system A, 96 generations, counterbalanced batch-4 order. Both scorers score the same saved outputs locally.
- Follow docs/t26_hf_pilot_proposed.md. Original scorer is primary for prompt selection. Report paired harm/quality/uncertainty and human review; no 47/48 cross-engine screen or format minimum.
- Accept: frozen protocol and separate LAUNCH, complete verified outputs and review, all predeclared analysis; inconclusive keeps original prompt. This is development, never independent extraction acceptance.
- Review-method exception for run `t26-hf-pilot-20261129-01`: `docs/t26_pilot_review_method_amendment_20261130.md` replaces independent human reasoning review with the jointly accepted AI-assisted review. This is a disclosed post-results amendment; correlated labels are not independent human evidence. Preserve adverse findings; D21 remains a separate explicit selection. H19 and all other acceptance requirements remain unchanged.

### T2.11 Canonical HF fixed-condition qualification (CPU + GPU)
- Coordination: lead **rija** | needs tasks: T2.10 | needs handoffs: HO-04, HO-06 | needs decisions: D20, D21 | feeds handoff: HO-07
- After D21 freezes final candidate configuration, collect a fresh 100-question reference plus identical replay under docs/t26_canonical_hf_v1_proposed.md. Require 100/100 exact raw generated token sequences and matching actual inputs/settings; report valid numeric replay separately.
- Reference questions are independent of all earlier generation exposure including pilot; freeze support and all source/runtime/weight/tokenizer bindings. No gold enters inference. Preserve failures; changed configurations require new review and qualification.
- Reference may also serve H19 and the exact matched V0 prefix only when predeclared and jointly approved. No duplicate replay counts as independent support.

### T2.8 Baselines V0 and V1 on validation (GPU)
- Coordination: lead **rija** | needs tasks: T2.7 | needs gates: GATE_A | needs decisions: D1, D3, D5 | feeds handoff: HO-08
- Do: `scripts/run_baselines_val.py` evaluates the base model on val with zero-shot, 5-shot and V1; writes `results/baselines_val.md` (accuracy with Wilson CI, format-failure rate, truncation rate, mean tokens). Applies the D1 rule to name the V0 reference (stop if D1 is `TBD`). Note in the output that the model card's 7.43% five-shot number used different prompts and decoding, so a different number is not by itself an error; a gap above about 10 points means re-check template and extraction first.
- System-prompt ablation (D3): run zero-shot on the same 500 GSM8K validation problems under `default` (A) and `math` (B), with identical student, user prompt, decoding and scorer. Write `results/system_prompt_ablation_val.md` with accuracy and Wilson intervals, the paired bootstrap accuracy difference B minus A (10,000 resamples, seed 0), format-failure rate, truncation rate and mean output length. Validation only; never test data. This auxiliary ablation is separate from the V0 reference and the +10 point target: V0 stays the D1 reference under A unless D19 favors B. Hand the result to the humans for D19; do not decide it. If they adopt B, follow D19: change-log entry, update D3, regenerate golden prompts, rerun V0 and V1 under B and recompute D1; A becomes the auxiliary ablation.
- Accept: baseline and ablation tables written; each run has a RunLog.

### T2.9 Parameterized test set framework (CPU)
- Coordination: lead **rija** (support: rayyan) | needs handoffs: HO-02 | to finish also needs: tasks H15 | feeds handoff: HO-09
- Files: `data/param/framework.py`, `data/param/templates_dev/*.py`, `data/param/templates_test/*.py`, `scripts/make_param_set.py`, `tests/test_param.py`.
- Spec: `Template` dataclass: `template_id, topic, steps, text, sampler(rng) -> dict, solve(slots) -> Fraction, check(slots) -> Fraction` (`check` recomputes the answer by a different method). `generate(templates, n_per_template, seed_base, split) -> list[dict]` with fields `id, question, gold_answer, template_id, topic, steps`. Constraints: answers positive, integer or at most 2 decimals; no duplicate instances; dev and test use disjoint templates AND disjoint seeds. Topics: rates, percent, ratios, unit conversion, multi-item purchase, time. Target: test about 200 instances (30-40 templates x 5-6), dev about 50 (about 10 templates).
- Authoring: draft the templates in original wording (do not paraphrase GSM8K problems). Put `# HUMAN-REVIEW REQUIRED` at the top of every template file. A human approves each (H15).
- Outputs: `data/param/param_dev.jsonl`, `param_test.jsonl` (with gold; stay with Rija, never shared) and `data/param/param_heldout_questions.jsonl` (id and question only, dev and test; this is what handoff HO-09 gives Rayyan for decontamination).
- State flow: draft the templates and tooling, mark `partial`; a human reviews (H15); then finish and mark done.
- Accept: `solve == check` for 1,000 random instances per template; generation is deterministic; a static test confirms nothing in `teacher/` or `data/pools.py` imports `templates_test`; dev/test template ids are disjoint.

---

## PHASE 3 — Dataset engineering

Pool definitions: **raw** = after hygiene and decontamination, no correctness check. **verified** = raw steps plus answer verification, consistency screening, dedup and balancing. Hygiene and decontamination apply to every pool and condition.

### T3.1 Human pool conversion (CPU)
- Coordination: lead **rayyan** | needs handoffs: HO-02, HO-06
- Files: `data/gsm8k_convert.py`, tests.
- Spec: `convert_solution(solution: str) -> str`: remove calculator spans with regex `<<[^>]*>>`; replace the `#### N` line with `The final answer is \boxed{N}.`; keep line breaks. `convert_solution_annotated(solution)` keeps the `<<...>>` spans (only for optional extensions). Build `data/pools/human_train.jsonl` (6,973 rows; schema in the Data schemas section of `CLAUDE.md`) and `human_train_annotated.jsonl`.
- Accept: for every example the extracted answer of the converted solution equals the gold answer; no `<<` remains in the plain version.

### T3.2 OpenMathInstruct-2 ingest (CPU)
- Coordination: lead **rayyan** | needs tasks: T2.1 | needs handoffs: HO-06 | to finish also needs: decisions D9
- Do: `data/omi2.py`: load the chosen subset, keep GSM8K-type rows via `problem_source`, map to the pool schema (`source='omi2'`, `meta.problem_source`, `meta.expected_answer`, `meta.gold_kind` = `gold` for original GSM8K-source rows, `voted` for augmented rows). Write `docs/omi2_notes.md` with a summary of the dataset card (what the release says it filtered). State flow: ingest, write the notes, mark `partial`. The humans then decide D9 (subset split and original:augmented ratio) from `docs/omi2_notes.md`; only after D9 is DECIDED do you sample and mark the task done.
- Hard requirement: remove every row whose problem is one of the 500 validation problems (original-GSM8K-source rows are solutions to GSM8K train problems, which includes validation). Log the count.
- Accept: counts per `problem_source` and `gold_kind` written to `reports/omi2_stats.json`; test confirms zero validation problems remain.

### T3.3 Format hygiene (CPU)
- Coordination: lead **rayyan** | needs handoffs: HO-07
- Files: `data/hygiene.py`, tests.
- Spec: `hygiene(record, cap_tokens) -> tuple[bool, str]` with reasons: `empty`, `no_answer`, `multiple_boxed` (more than one distinct final answers), `leaked_tags` (`<think>`, `<|im_start|>`, `assistant:`), `loop` (the same line 3 or more times, or the same 8-gram 5 or more times; thresholds in config), `language_switch` (non-ASCII letter ratio above a configured value, ignoring math symbols), `too_long` (student-token count above `cap_tokens`). Cap comes from D7 (`TBD` until the pilot; support `--cap-from-percentile 90` for exploration but do not freeze on it).
- Accept: tests with one positive and one negative example per reason.

### T3.4 Decontamination (CPU)
- Coordination: lead **rayyan** | needs handoffs: HO-03, HO-06 | needs decisions: D8
- Files: `decontam/normalize.py`, `ngram.py`, `minhash.py`, `embed.py`, `run.py`, `scripts/decontam.py`, tests.
- Spec: held-out sets via `load_heldout_questions()` (question text only): val (500), test (1,319), MATH-500, param dev and test.
  1. Exact match on normalized text (lowercase, strip punctuation and whitespace, keep numbers).
  2. 1 or more shared word 8-grams between a training problem and a held-out problem goes to the review queue, never auto-removed; also flag a training solution that copies held-out problem text for review.
  3. MinHash LSH (`datasketch`) on 5-word shingles; flag Jaccard >= 0.7.
  4. Embedding cosine >= 0.90 using a small sentence-transformer (CPU; cache embeddings to disk).
  5. Number-masked variants of steps 1 and 3.
  - `decontaminate(pool, heldout, cfg) -> (kept, removed, review_queue)`. Auto-remove: exact normalized matches; MinHash Jaccard >= 0.8 on 5-word shingles; or embedding cosine >= 0.95 together with a number-masked exact match. Review (never automatic removal): the 8-gram rule above, Jaccard 0.7 to 0.8, embedding cosine 0.90 to 0.95, a number-masked match alone, or copied held-out problem text in a solution. Everything else flagged goes to `data/decontam/review_queue.csv` (columns: pool id, held-out id, method, score, both texts). Read `data/decontam/review_decisions.csv` (human) if present; unreviewed flags default to removal. Thresholds come from `configs/decontam.yaml` (values from D8), frozen before model results and never tuned on them. If the review queue exceeds 300 pairs, stop and ask (D8); humans may accept the larger queue or raise the 8-gram rule to 2 or more shared 8-grams through a change-log entry.
  - Log counts per stage and pool to `reports/pool_waterfall.csv`.
- Accept (synthetic tests): exact copy, case/whitespace variant, 8-gram copy inside a longer problem, number-changed variant (flagged for review), MinHash near-duplicate, unrelated negative (kept). Run decontamination on the human GSM8K training pool and report flags by held-out split and detection method. Acceptance requires zero shared train/validation IDs, zero normalized exact question overlaps, and no confirmed split-handling errors. Non-exact validation similarity flags must be reviewed to distinguish genuine contamination, source-level near-duplicates and incidental similarities. Their existence alone does not establish a split-handling bug. All D8 thresholds, automatic removal rules and default exclusion of unresolved flags remain unchanged. Completion of T3.4 does not constitute H17 completion or final training-pool approval.
- Clarification status: proposed on 2026-11-27 after observing the Kaggle v4 decontamination results; Rayyan explicitly approved on 2026-11-27; Rija explicitly approved PR #34 and the exact validation decisions in GitHub reviews. PR #34 merged as 2e6beca. Clarification adopted; see DECISIONS.md. T3.4 still requires applied-output verification and scripted finish-readiness; H17 remains separate.
- HUMAN: review queue (H17).

### T3.5 API teacher generation: pilot, then full run (CPU runner + paid API)
- Coordination: lead **rayyan** | needs handoffs: HO-01, HO-03, HO-07 | needs decisions: D11 | to finish also needs: gates GATE_C; decisions D7, D18 | feeds handoff: HO-11
- Jointly approved teacher amendment: PR #33; effective on main after merge with D11 DECIDED. Student-recovery work and this policy review proceed independently. No HO-07 requirement is removed for T3.5 execution.
- Files (future implementation): `teacher/gen.py`, `scripts/gen_teacher.py`, `scripts/teacher_pilot_report.py`, `configs/teacher.yaml`; proposed inert schema `docs/t35_teacher_api.PROPOSED.yaml`.
- Input only `load_split('gsm8k_train')`; unchanged shared zero-shot/default-system message content, no solutions/gold/hints or held-out data. Send API messages, not serialized Qwen/SmolLM chat tokens. Settings and provenance come from adopted D11 and docs/t35_api_teacher_amendment_PROPOSED.md. Do not use the legacy HF teacher SHA as a cloud-model revision.
- Pilot: 250 seeded train problems x four independent requests. Identical API settings in pilot/full. Full N/k from D18 and student length cap D7 are decided only from the real pilot at Gate C; prefer k=2, k=3 only if explicitly justified. D10 selection cap remains two.
- Persist stable custom IDs and submission IDs; map responses by ID, retain raw output/error/status/usage, reject missing/duplicate/unknown IDs, bound retries and reconcile ambiguous submissions. Atomically resume 250-problem shards under `data/teacher/gpt6_luna/` without regenerating successes. Preserve candidate order and distinguish provider billing tokens from pinned student completion tokens.
- Before every API submission enforce explicit stage USD/data-transfer authorization and D16 whole-chain accounting including in-flight liability. No credential, upload or paid request is authorized by adopting this specification. Actual supported-field/account preflight is separately authorized and cost bounded; unsupported settings stop for review.
- Pilot report keeps per-candidate accuracy, ordered pass@1/2/3/4, format/truncation/duplicate rates, student mean/p90 lengths and quality review; add actual billable usage/USD, latency, successful requests/s, tokens/s, retry/failure rates, account constraints, model provenance and full-run cost/deadline projections. Use accepted HO-07 scorer locally with train gold, never in requests. API GPU memory/hours are not observable; do not fabricate them.
- State flow: implement/test under applicable readiness, execute explicitly authorized preflight/pilot, record actual pilot evidence and mark partial; HO-11 and Gate C follow. Only after Gate C, D7/D18 and a separate full-run spend envelope may full generation execute and task.py mark done.
- Accept (CPU): synthetic five-problem fake transport yields valid shards; train-only/no-gold access, interrupted resume, shuffled/duplicate/error/refusal/incomplete responses, bounded retries, ambiguous-submit handling, atomic export, secret redaction and reservation-aware cost caps pass. These are fixture checks, not live quality. Actual API pilot/full results remain required for task acceptance.

### T3.6 Answer verification (CPU)
- Coordination: lead **rayyan** | needs tasks: T3.1, T3.2 | needs handoffs: HO-07
- Do: `data/verify.py`: `verify_pool(pool) -> pool` sets `verified` using the same scorer as evaluation (never a separate comparison). Gold sources: GSM8K gold for the Qwen pool and original-GSM8K OMI-2 rows; OMI-2 `expected_answer` for augmented rows (mark `gold_kind='voted'`). For the Qwen verified set, among correct candidates keep a random one (not the shortest), subject to the candidates-per-problem cap (D10).
- Accept: tests on handcrafted candidates; pass rate reported per difficulty bucket (T3.9).

### T3.7 Consistency screening and audit sheets (CPU)
- Coordination: lead **rayyan** | needs tasks: T3.6 | needs handoffs: HO-10
- Do: `data/consistency.py` flags: a stated equation that is wrong (via calculator), a final answer that appears nowhere in the working, repeated lines or loops, language switch. `scripts/make_audit_sheet.py` writes `reports/audit/{pool}.csv` with 105 random verified examples per pool (columns: id, problem, solution, labeler, label, notes; Rayyan assigned 53 and Rija assigned 52 before labels are read) and `scripts/audit_summary.py` computes label rates per pool from the filled sheet.
- Accept: tests on synthetic bad examples; sheets generated; summary script runs on a fake filled sheet. HUMAN: labeling (H16).

### T3.8 Deduplication (CPU)
- Coordination: lead **rayyan** | needs tasks: T3.4
- Do: `data/dedup.py`: within-pool dedup (verified branch only) using the same exact, MinHash and embedding methods; keep one random member per cluster (seeded). Log removals per method.
- Accept: synthetic duplicate clusters collapse to one member; deterministic with a fixed seed.

### T3.9 Balancing (CPU)
- Coordination: lead **rayyan** | needs tasks: T3.6 | needs handoffs: HO-10
- Do: `data/balance.py`: bucket by `problem_source` type (original/augmented), number of calculation steps (1-2, 3-4, 5+; count with `calculator.extract_equations`, falling back to lines containing digits and `=`), and completion-length tercile computed on the pre-verification pool. `balance_to(reference_pool, candidate_pool, n, seed)` samples the verified set to match the reference bucket proportions as closely as possible. Report both distributions and correct rate per bucket to `reports/pool_buckets.json`.
- Accept: proportions match within a configured tolerance when supply allows; report written.

### T3.10 Budget matching (CPU)
- Coordination: lead **rayyan** | needs tasks: T3.8, T3.9 | needs decisions: D14
- Do: `data/match_budget.py`: `match(verified, raw_pool, n, tol=0.02, hard_max=0.05, seed=0) -> (verified_set, raw_set, report)`. Fix N as the largest size both can supply; draw the verified set (balanced); draw the raw set by stratified random sampling on length bucket to match N and total completion tokens; swap examples within the same length stratum until total tokens differ by at most the 2% target `tol` (D14). If 2% cannot be reached, accept up to the hard maximum 5% and record the achieved value; if 5% cannot be reached, stop and ask. Report: N, unique problem count, total and mean completion tokens, tolerance achieved, for both sets. Also list problems present in both sets (diagnostic).
- Accept: target `abs(raw_tokens - ver_tokens) / ver_tokens <= 0.02`; any fallback is recorded and never exceeds `hard_max=0.05`; stop and ask if the hard maximum cannot be met; deterministic; report written.

### T3.11 Build the human pool (CPU)
- Coordination: lead **rayyan** | needs tasks: T3.1, T3.3, T3.4 | needs handoffs: HO-07 | needs decisions: D7 | to finish also needs: tasks H17h | feeds handoff: HO-12
- Do: `scripts/build_pools.py --source human`: ingest -> normalize -> hygiene -> decontam -> export `data/pools/human/` with `MANIFEST.json`, a rejection waterfall, a dataset card at `reports/pools/human_card.md` (counts, unique problems, token statistics) and rows in `reports/pool_waterfall.csv`. Generic pipeline order for all pools (this task defines it): ingest -> normalize -> hygiene -> decontam -> [raw: random sample | verified: verify -> consistency -> dedup -> balance] -> budget match -> export. Candidates per problem capped by D10 in both conditions.
- State flow: after the first build, mark `partial` (review queue and report written). A human reviews decontamination flags (H17h); the agent re-runs the build to apply `review_decisions.csv`, then marks done.
- Accept: pool passes schema validation; decontam flags against validation and test are zero after review decisions; manifests and card written. Gate: GATE_POOL_HUMAN, then handoff HO-12.

### T3.12 Build the OMI-2 pools: V3a raw and V4a verified (CPU)
- Coordination: lead **rayyan** | needs tasks: T3.2, T3.3, T3.4, T3.6, T3.7, T3.8, T3.9, T3.10 | needs handoffs: HO-09 | needs decisions: D7, D9, D10, D14 | to finish also needs: tasks H16o, H17o | feeds handoff: HO-13
- Do: `scripts/build_pools.py --source omi2` with the pipeline from T3.11, using D9 (subset and original:augmented ratio), D10 and D14. Outputs `data/pools/omi2/` (raw and verified sets, budget-matched to target 2%, hard maximum 5% on total completion tokens under D14; record a fallback above 2%, and stop and ask if 5% cannot be met), card `reports/pools/omi2_card.md`, audit sheet from T3.7, waterfall rows, bucket distributions.
- State flow: first build, then mark `partial`. Humans fill the audit sheet (H16o) and decide decontamination flags (H17o). Re-run to apply them; if the audit shows more than about 10% 'right answer, wrong reasoning', stop and ask before changing any filter rule. Then mark done.
- Accept: five conditions per T3.11 plus matched pair report meets tolerance; zero validation problems remain. Gate: GATE_POOL_OMI2, then handoff HO-13.

### T3.13 Build own-teacher pools: V3b raw and V4b verified (CPU)
- Coordination: lead **rayyan** | needs tasks: T3.1, T3.5, T3.3, T3.4 | needs handoffs: HO-07 | needs decisions: D7, D10, D18, D22 | to finish also needs: tasks H17q | feeds handoff: HO-14
- Current D22 deliverable: build and review only the raw Luna pool with the shared hygiene and contamination rules. Keep eligible incorrect answers and cap at two candidates per problem. The verified and budget-matched protocol below is deferred.
- Do: future `scripts/build_pools.py --source teacher_api` adapters consume adopted T3.5 API shards with actual provider/model provenance, using the same pipeline/rules as T3.12. Legacy stable output paths remain `data/pools/qwen3/` and `reports/pools/qwen3_card.md`; they do not imply Qwen identity. Never label API output as Qwen or mix teachers in one condition. Stable H16q/H17q/HO-14/gate identifiers and acceptance remain unchanged.
- State flow and acceptance: identical to T3.12 with H16q and H17q. Gate: GATE_POOL_QWEN3, then handoff HO-14. Tag `pools-frozen` (GATE_POOLS) once all three pool gates have passed.

---

## PHASE 4 — Training

### T4.1 SFT script (CPU logic tests; GPU run)
- Coordination: lead **rayyan** | needs tasks: T0.2 | needs handoffs: HO-02 | needs decisions: D3, D6 | to finish also needs: handoffs HO-07; decisions D19
- Files: `train/sft.py`, `scripts/train_sft.py`, `configs/train/*.yaml`, `tests/test_sft.py`.
- Spec: model at the pinned revision; full fine-tuning (LoRA only if memory forces it, rank 64, alpha 128, all linear layers, and say so in the run log); bf16 where supported, otherwise fp32 weights with fp16 mixed precision. Data: conversational prompt/completion pairs rendered via `eval/prompts.py::render`, loss on completion tokens only, end-of-turn token after the completion so the model learns to stop; padding, no packing; max length from D6 with an assertion that no completion is truncated. Optimizer and schedule from D6 (AdamW, cosine schedule, warmup ratio 0.03, gradient clipping 1.0, weight decay 0.01, effective batch 32 sequences via gradient accumulation, max length 1024). Fixed LR2e-5, two epochs, checkpoint every epoch and validation-selected epoch (exact tie: earlier), identical for all five. No LR search, edge extension or automatic expansion (D6). Use TRL's SFT trainer only if prompt/completion with completion-only loss works at the pinned version (discovery script first); otherwise a minimal custom collator with label masking. Save a checkpoint at the end of each epoch (safetensors + tokenizer + data manifest hash + config). Write a `RunLog` (trained tokens = completion tokens x epochs; GPU-hours = wall time x GPUs).
- Tests: prompt tokens have label -100 and completion tokens do not; the end-of-turn token is present at the end of the completion; training rendering equals evaluation rendering for the same question; a 10-example overfit run reaches near-zero loss `(GPU)`.
- Accept: tests pass; a 20-step dry run works on whatever hardware is available. Develop and test masking and collation on synthetic fixtures while HO-07 is pending. Before finishing, use the real shared renderer from HO-07 and verify matching training and evaluation rendering. Run the overfit and dry-run checks only after HO-07 is usable and D19 is DECIDED.

### T4.2 Training pilot (GPU)
- Coordination: lead **rayyan** | needs tasks: T4.1 | needs handoffs: HO-12 | needs decisions: D19 | feeds handoff: HO-15
- Do: `scripts/train_pilot.py` runs 200 steps on `human_train.jsonl`; records step time, tokens/s, peak memory; projects the time and GPU-hours of a full run; verifies that loss decreases; generates on 20 val problems end to end (not reported). Writes `reports/train_pilot.json`.
- Accept: file written; human uses it to set batch size and update the compute table.

### T4.3 Fixed-LR orchestration (CPU preparation; GPU execution)
- Coordination: lead **rayyan** | needs tasks: T4.1 | needs handoffs: HO-07 | needs decisions: D6
- Do: scripts/run_sweep.py retains its interface name but records selection_mode=fixed_lr. At LR2e-5 and seed0 train all two epochs; evaluate each saved epoch on validation, select highest accuracy and earlier epoch on exact tie. Do not search LRs or extend automatically. Save source/pool/config/policy/checkpoint hashes, all epoch scores and resume receipts; never duplicate matching successful runs. CPU preparation uses T4.7; real execution retains the original T4.3 prerequisites and D19.
- Accept: mock trainer interruption/resume, fixed-LR enforcement, two-checkpoint provenance, deterministic epoch choice and selection schema pass; actual production evidence remains required. Reject blocked/stale/wrong-owner production before I/O.

### T4.4 Common-seed runner (CPU preparation; GPU execution)
- Coordination: lead **rayyan** | needs tasks: T4.3 | needs decisions: D13
- Do: scripts/run_seeds.py uses common seed0 and reuses the selected successful run. An extra uniform seed1 needs separate joint measured-throughput/resource approval for all five configs. Record actual seed set, per-seed scores, mean and SD=null/unavailable for one seed; never fabricate SD0 or unequal support.
- Accept: mock resume/no-duplicate-success, common-seed enforcement and null-SD schema tests pass; real per-seed/checkpoint evidence is still required by T4.4/T4.5. CPU preparation is T4.7 only.

### T4.5 Execute fixed-LR selection and approved common seeds, one task per config (GPU)
- Coordination: one task per config. `T4.5-V2`: lead **rayyan** | needs tasks: T4.2 | needs handoffs: HO-07, HO-12 | needs decisions: D6, D13, D19, D22 | feeds handoff: HO-16-V2 ;; `T4.5-V3a`: lead **rayyan** | needs tasks: T4.2, T4.3, T4.4 | needs handoffs: HO-07, HO-13 | needs decisions: D6, D13, D19 | feeds handoff: HO-16-V3a ;; `T4.5-V4a`: lead **rayyan** | needs tasks: T4.2, T4.3, T4.4 | needs handoffs: HO-07, HO-13 | needs decisions: D6, D13, D19 | feeds handoff: HO-16-V4a ;; `T4.5-V3b`: lead **rayyan** | needs tasks: T4.2 | needs handoffs: HO-07, HO-14 | needs decisions: D6, D13, D19, D22 | feeds handoff: HO-16-V3b ;; `T4.5-V4b`: lead **rayyan** | needs tasks: T4.2, T4.3, T4.4 | needs handoffs: HO-07, HO-14 | needs decisions: D6, D13, D19 | feeds handoff: HO-16-V4b
- Do: for the config named in the task id (`V2`, `V3a`, `V4a`, `V3b`, `V4b`), run `scripts/run_sweep.py --config X` then `scripts/run_seeds.py --config X`. Train only from the pool delivered by the handoff listed for that task. Write `results/selection/X.json`, the checkpoints under `checkpoints/X/`, run logs, and a validation results table. A human runs the GPU jobs; the agent prepares the exact commands and verifies the outputs.
- Execution order: V2 first (human pool); V3a and V4a when HO-13 is READY and acked; V3b and V4b when HO-14 is; the identical approved seed set for all five configs before freeze (D13). Training pilot and sweeps wait for D19. Never start a config before its pool handoff is READY.
- Accept: fixed-LR selection and approved seed runs complete and logged for that config; selection file validates; checkpoint hashes recorded; validation table written. Then create the handoff `HO-16-X`.

### T4.6 Freeze (CPU) — Gate D
- Coordination: lead **rija** (support: rayyan) | needs tasks: T2.8 | needs handoffs: HO-16-V2, HO-16-V3b | needs decisions: D1, D15, D19, D22 | feeds handoff: HO-18
- Do: `scripts/freeze.py`: builds `frozen_configs.json` listing, for every config that will appear in the final table: `config_id`, checkpoint path and sha256, prompt id, decoding settings, scorer version (git commit), seeds, verifier settings and sampling temperature for V6, quantization format for Q. Prints a human-readable diff and requires `--confirm`.
- Inputs: T2.8 and the V2 and V3b selection handoffs. Apply D15 within those trained models using GSM8K validation, shared seed 0, and the existing tie order V2 then V3b. One-seed SD is null/unavailable. Freeze all five D22 conditions with the GSM8K-only schema-2 validator.
- Accept: file validates against a schema; refuses without `--confirm`. Gate: GATE_D (one eligible signer verifies and signs, then run `gate.py tag GATE_D`), then handoff HO-18.

---

## PHASE 5 — Evaluation and statistics

### T5.1 Statistics (CPU)
- Coordination: lead **rija** | needs handoffs: HO-02
- Files: `eval/stats.py`, `tests/test_stats.py`.
- Spec: `wilson_ci(k, n, z=1.96)`; `paired_bootstrap(a, b, n_boot=10000, seed=0, clusters=None) -> (mean_diff, (lo, hi))` over per-item scores in [0,1] (cluster version resamples cluster ids, for `template_id`); `mcnemar_exact(a, b) -> p_value` on the discordant pairs; `seed_average(scores_by_seed) -> per-item mean`.
- Accept: identical arrays give diff 0 and CI [0, 0]; all-ones vs all-zeros gives diff 1 with CI [1, 1]; Wilson matches a known reference value; cluster bootstrap on a hand-built example behaves as expected; deterministic for a fixed seed.

### T5.2 Final evaluation with lock (CPU logic; GPU run)
- Coordination: lead **rija** | needs tasks: T5.1 | needs handoffs: HO-03
- Files: `eval/final_eval.py`, `scripts/final_eval.py`.
- Spec: refuses to run unless `frozen_configs.json` exists and its git tag `freeze` is present, the config is listed, the checkpoint sha256 matches, and no result file exists for it (it writes a lock file per config). Evaluates GSM8K test, MATH-500 and the parameterized test once each, per seed. Uses `load_split(..., final=True)` with `TINYMATH_FINAL=1` set by the script. A rerun is refused with a message that explains the incident procedure (record in `DECISIONS.md`, fix, rerun everything affected).
- Accept: tests with a mock generator: first run succeeds, second is refused; a modified checkpoint hash is refused; missing tag is refused. Finish this code task using fixtures once its lock tests pass. Real data is used only for T5.5 and T5.6, by a human after the freeze. Verify the raw data through HO-05 before T5.5.

### T5.3 Tables and figures (CPU)
- Coordination: lead **rija** | needs tasks: T5.1 | to finish also needs: handoffs HO-19 | feeds handoff: HO-22
- Current D22 deliverable: report only the five GSM8K conditions plus the supporting A/B, teacher-pilot and WSP aggregates. Any unavailable measurements remain pending.
- Files: `analysis/tables.py`, `analysis/figures.py`, `scripts/make_tables.py`.
- Spec: generate from `results/` only: Table 1 main results (every config, three benchmarks, intervals, seed sd); Table 2 paired differences for the five primary comparisons (pp with 95% CI and McNemar p); Table 3 pool statistics and waterfalls; Table 4 GPU-hours and cost per stage vs budget (from `results/gpu_ledger.csv` and run logs); Table 5 V6 vs greedy vs majority-vote@5; Table 6 16-bit vs 4-bit. Figures: accuracy with intervals; val vs test; error categories; accuracy vs output tokens. Emit Markdown and CSV. Also state the D2 10-point outcome from the GSM8K test paired bootstrap (10,000 resamples, seed 0) of seed-averaged per-item correctness of the D15 best model-only config minus the D1 reference: reached if the lower bound is >= 10 points; reached in point estimate only if the estimate is >= 10 and the lower bound < 10; not reached if the estimate < 10. Always report the per-seed range alongside it.
- State flow: build and test on fixtures, mark `partial`; when HO-19, HO-20 and HO-21 are READY, generate the real tables and mark done; then handoff HO-22.
- Accept: runs on fixture data; every number is traceable to a results file; missing results produce an explicit 'not available' cell, never a placeholder number.

### T5.4 Error-analysis sampler (CPU)
- Coordination: lead **rija** | needs tasks: T5.1 | to finish also needs: handoffs HO-19 | feeds handoff: HO-23
- Do: `analysis/error_sample.py`: from the best model's test predictions, sample 100 errors (50 GSM8K test, 25 parameterized, 25 MATH-500), seeded; write `reports/audit/errors.csv` with columns for two independent labelers and the categories: arithmetic slip, misread quantity, wrong operation or setup, missing step, invented number, scorer or extraction error, truncation or looping, format failure. Script to compute agreement and category counts, and a V0-vs-best comparison on the same questions; parameterized breakdown by template. A scorer-error label triggers a note to fix the scorer first.
- State flow: build and test on fixtures, mark `partial`; when HO-19 is READY, sample the real errors and write the labeling sheet. Humans label (H18). Then summarize into `reports/audit/errors_summary.json` and mark done; handoff HO-23.
- Accept: runs on fixtures.

### T5.5 Run final evaluation: model-only configs (human, GPU)
- Coordination: lead **rija** | needs tasks: T5.2 | needs handoffs: HO-06, HO-18 | needs gates: GATE_D | needs decisions: D22 | feeds handoff: HO-19
- Current D22 deliverable: human-only locked GSM8K evaluation of the five schema-2 configurations. Criteria below for additional benchmarks and model variants describe the historical scope.
- Do (human, Rija): after the `freeze` tag, run `scripts/final_eval.py` for V0 (zero-shot and 5-shot), V1, and V2, V3a, V4a, V3b, V4b with the identical approved seed set frozen under D13. Summaries go to `results/final/model_only/` (small, committed); predictions go to shared storage. Agents prepare the command list but never run it on real data.
- Accept: every frozen model-only config has exactly one result; lock files exist; then handoff HO-19.

### T5.6 Run final evaluation: V6 and Q (human, GPU)
- Coordination: lead **rija** | needs tasks: T5.5, T6.3 | needs handoffs: HO-18 | needs gates: GATE_D | feeds handoff: HO-21
- Do (human, Rija): run `scripts/final_eval.py` for the frozen V6 (solver-verifier) and Q (4-bit) configs, plus the tool-free majority-vote@5 baseline. Outputs to `results/final/system/`.
- Accept: each config has exactly one result. Then T6.4 finishes the verifier analysis and handoff HO-21 is created.

---

## PHASE 6 — Solver-verifier and quantization

### T6.1 Safe calculator (CPU) — build early
- Coordination: lead **rija** | needs handoffs: HO-02 | feeds handoff: HO-10
- Files: `agent/calculator.py`, `tests/test_calculator.py`.
- Spec: parse with Python's `ast` and a whitelist evaluator. Allowed nodes: `Expression`, `BinOp` (Add, Sub, Mult, Div, Pow), `UnaryOp` (UAdd, USub), numeric `Constant`. Reject everything else (names, calls, attributes, subscripts, lambdas, comprehensions). Exact arithmetic with `fractions.Fraction`/SymPy `Rational`. Caps: expression length (for example 200 chars), node count (for example 100), exponent magnitude (for example 10). Never `eval` or `sympify` raw text.
  - `normalize_expr(text) -> str`: strip `$` and thousands commas; `\times`, `\cdot`, `×` -> `*`; `\div`, `÷` -> `/`; `\frac{a}{b}` -> `(a)/(b)`; `^` -> `**`; explicit percent handling.
  - `safe_eval(expr: str) -> Fraction | None`.
  - `extract_equations(text) -> list[Equation(lhs, rhs, span)]` finds `lhs = rhs` where both sides are arithmetic.
  - `check_equation(eq, decimals=2) -> Literal['ok','bad','unparsable']` (exact, or equal after rounding to the stated decimals).
  - `final_answer(text) -> str | None` (boxed answer; reuses the scorer extraction).
- Accept: tests that must pass: `2*(3+4)` = 14; `1/3 + 1/6` = 1/2 exactly; `\frac{3}{4}*8` = 6; percent cases; and these must be REJECTED without executing anything: `__import__('os').system('x')`, `open('f')`, `a+1`, `(1).__class__`, `9**9**9`, a 10,000-character string, `lambda: 1`, `[1,2][0]`. Fuzz test with random strings never raises an unhandled exception and never hangs (timeout).

### T6.2 Verifier (CPU)
- Coordination: lead **rija** | needs tasks: T6.1 | needs handoffs: HO-03, HO-07
- Files: `agent/verifier.py`, `tests/test_verifier.py`.
- Spec: `verify(question: str, solution: str, *, enabled: frozenset[str]) -> VerifierResult(passed: bool, checks: dict[str, CheckResult], final_answer: str | None)`. No parameter for a gold answer. Checks:
  - C1 arithmetic: every extracted equation is `ok` (unparsable equations are ignored, bad ones fail).
  - C2 answer support: the final answer equals the right-hand side of some equation or appears as a number in the working.
  - C3 format: exactly one boxed answer and the generation ended on its own (caller passes `finish_reason` via `solution` metadata or an extra argument; define it explicitly).
  - C4 number grounding (optional): numbers in the first step appear in the question or are simple derivations.
  - C5 plausibility (optional): 'how many' questions give a non-negative whole number.
  - `passed` is true only if every enabled check passes.
- Accept: tests with handcrafted passing and failing solutions per check; the static test from T0.4 (no gold/data imports under `agent/`) passes.

### T6.3 Solver-verifier loop and baselines (CPU logic; GPU run)
- Coordination: lead **rija** | needs tasks: T6.2 | needs handoffs: HO-07 | needs decisions: D12 | to finish also needs: handoffs HO-16-V2, HO-16-V3a, HO-16-V4a, HO-16-V3b, HO-16-V4b; decisions D15
- Files: `agent/loop.py`, `scripts/run_v6.py`, `tests/test_loop.py`.
- Spec: `solve_batch(questions, generate_fn, cfg) -> list[SolveResult(answer, n_candidates, checks, trace, total_tokens)]`.
  1. Candidate 1 greedy from the frozen best model.
  2. If the verifier passes, return it.
  3. Otherwise sample up to 4 more at temperature T (from D12), top-p 0.95, stop at the first candidate that passes; at most 5 candidates in total.
  4. If none passes, apply the D12 fallback (majority vote over the five answers, tie to the greedy candidate; or the greedy answer).
  - Efficiency: run all questions greedily first, then resample only the failures in batch.
  - Log per-question candidates generated and total generated tokens (D12). Report V6 and tool-free majority-vote@5 with mean candidates, mean generated tokens and accuracy, always next to the single greedy baseline, to separate verifier gains from extra inference compute. Primary comparison is V6 vs the best model-only config; secondary is V6 vs majority-vote@5 at the same T. Choose T from {0.5, 0.7} by higher pooled system accuracy on validation plus dev parameterized data; within 0.5 points choose lower T (D12).
  - Baselines in the same script: single greedy; tool-free majority-vote@5 at the same T (tie to the first); optional oracle pass@5 (analysis only, labeled as using gold and written by `analysis/verifier_eval.py`, not by `agent/`).
- State flow: build and unit-test the loop (CPU), then mark `partial`. The validation tuning runs (T, checks, fallback) use the best model-only config, so they wait for the five `HO-16-*` handoffs and D15. After that, tune on validation and the dev parameterized set only, then mark done.
- Accept: tests with a scripted mock generator covering: first candidate passes; second passes; none passes (fallback each way); ties; budget never exceeds 5 candidates; no gold access (static test). `(GPU)` run on val and the dev param set for tuning T and the checks.

### T6.4 Verifier analysis (CPU)
- Coordination: lead **rija** | needs tasks: T6.3 | to finish also needs: tasks T5.6 | feeds handoff: HO-21
- Do: `analysis/verifier_eval.py`: using gold (analysis only), compute the verifier's precision and recall as an error detector, share solved on the first try, share flagged, mean candidates used and total generated tokens, and paired comparisons V6 vs greedy and V6 vs majority-vote@5 (via `stats.py`). Also list examples where the verifier passed a wrong answer (for the report and demo).
- State flow: build on fixtures, mark `partial`; after T5.6 has produced V6 final results, run on them and mark done.
- Accept: runs on fixtures; outputs saved under `results/`.

### T6.5 Quantization benchmark (GPU)
- Coordination: lead **rija** | to finish also needs: handoffs HO-07, HO-18; gates GATE_D | feeds handoff: HO-20
- Files: `quant/bench.py`, `scripts/run_quant.py`.
- Develop the benchmark with fixtures. Run the real comparison only after HO-07 and HO-18 are usable and Gate D passes.
- Spec: one method for the core. Primary: bitsandbytes NF4 via `BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4', bnb_4bit_compute_dtype=torch.bfloat16)` (fp16 on GPUs without bf16; confirm API at the pinned version first). Alternative only if time allows: GGUF Q4_K_M via llama.cpp.
  - Accuracy: measured by Rija in T5.6 through `final_eval` (frozen config `Q`), not by you; this task measures speed, memory, load time and size only.
  - Speed and memory: same GPU, nothing else running; 200 fixed val prompts; greedy, 512 tokens; 10 warm-up requests; `torch.cuda.synchronize()` around timing; batch sizes 1 and 16; per-request p50 and p95 latency; generated tokens per second (total new tokens over wall time); peak memory (`torch.cuda.max_memory_allocated`, or process peak from `nvidia-smi` for engines outside PyTorch); load time; size on disk; 3 repetitions, report the median. Compare HF 16-bit vs HF 4-bit (same engine), with vLLM 16-bit as a separately labeled reference.
  - Interpretation: report whatever the numbers show; a smaller footprint is not evidence of faster inference.
- State flow: build and test the harness (CPU), mark `partial`; the benchmark itself needs the frozen checkpoint (HO-18) and GATE_D, then a human runs it on the final GPU; finish and hand off HO-20.
- Accept: harness runs end to end with a tiny model on CPU for the non-GPU parts; `(GPU)` benchmark by a human on the final GPU.

---

## PHASE 7 — Documentation and reproducibility

### T7.1 README and runbook (CPU)
- Coordination: lead **rayyan** | needs tasks: T0.1
- Do: `README.md` with exact commands in order (splits, param set, baselines, teacher pilot, pools, teacher full run, training, selection, freeze, final eval, verifier, quantization, tables); `jobs.md` runbook (command, expected duration, output path, shutdown step); `setup_gpu.sh` referenced.
- Accept: every command in the README exists and runs with `--help`.

### T7.2 Demo notebook (CPU/GPU)
- Coordination: lead **rija** | needs tasks: T2.8
- Current D22 deliverable: verify the CPU demo and source-bound notebook wrappers against committed aggregate evidence and graceful missing checkpoints.
- Do: `notebooks/demo.ipynb` builder script: loads the frozen best checkpoint and the verifier; five curated questions (two solved, two where the verifier catches an error and resampling fixes it, one where arithmetic passes but the reading is wrong); shows candidates and per-check results; fixed seeds; includes a note that the model is experimental and not for high-stakes use. Curated examples come from `results/` (T6.4), never typed by hand.
- Accept: notebook executes top to bottom on a free GPU or CPU with the checkpoint present.

### T7.3 Clean-clone test (CPU/GPU)
- Coordination: lead **rija** | needs tasks: T0.1 | to finish also needs: tasks T7.1; handoffs HO-22; gates GATE_D
- Develop the script with fixtures before the final inputs are ready. Run the final check only after T7.1, HO-22 and Gate D are ready.
- Do: `scripts/clean_clone_test.sh`: clone to a temp dir, create envs from frozen files, run `make test`, regenerate splits and compare manifest hashes, reproduce the V0 validation number, and run a 200-step training pilot; compare against recorded results within noise.
- Accept: script exits 0 on a fresh machine; any mismatch is reported, not hidden. HUMAN: tag `final` (H10).

### T7.4 Report number integrity (CPU)
- Coordination: lead **rija** | needs tasks: T5.3 | needs handoffs: HO-22
- Do: `scripts/check_report_numbers.py`: given the report's Markdown tables (or the generated table files), verify each number appears in `results/` and is not hand-typed; list mismatches.
- Accept: flags a deliberately altered number in a fixture.

---

## OPTIONAL — only after GATE_E (all tasks X1-X8 list it as a gate, so check_ready blocks them until it passes)

Gate E conditions (human confirms): validation results exist for V0-V4b, V6, Q; model-only test runs are done or ready; core report sections drafted; at least 5 days and US$10 of the US$40 GPU budget remain. Each extension is time-boxed to 2 days, runs on free or leftover GPU capacity, is reported in a separate extensions table, never changes a core result, and follows the same pre-declare-and-lock rule for any test evaluation.

| ID | Extension | Key points | Stop rule |
|---|---|---|---|
| X1 | Data-scaling curve | Best recipe at 2k, 5k, 15k as nested subsets, same seed and LR; use OMI-2 for 15k to avoid extra generation | Stop if the 15k point does not fit the budget |
| X2 | Curriculum loop | Run the best checkpoint on TRAIN-split problems it fails; categorize errors; Qwen3-8B writes targeted problems and solutions; keep those whose answers agree across several samples; decontaminate; retrain; control with the same number of random pool examples; 1-2 rounds | Stop after round 2 or if round 1 equals control |
| X3 | GRPO (V5) | From best SFT checkpoint; problems with 10-90% pass rate over 8 samples; group size 8; Math-Verify reward plus small format reward; short run; verify the pinned TRL GRPO API first | Stop if reward is flat after a preset number of steps or budget line reached |
| X4 | Calculator-in-the-loop decoding | Fine-tune on the annotated variant (T3.1); at decode time evaluate finished calculator spans with the safe calculator and inject the result; reported as its own system row | Stop if the decoding loop is not working after one day |
| X5 | GSM1k | Only after access, split size and licence are confirmed by a human; evaluate V0 and the best model once | Skip if access is unclear |
| X6 | Qwen2.5-0.5B-Instruct second student | Best recipe plus V2 only; separate table | Stop after the two runs |
| X7 | RAG over solved problems | Retrieve similar solved train-split problems as few-shot examples; index from the train split only; compare to fixed few-shot on val | Stop if no val gain |
| X8 | A2A, GGUF/CPU, web demo | A2A: solver and verifier as two services with a small message schema, behaviorally identical to direct calls. GGUF: report CPU tokens/s. Demo: small Gradio or Streamlit app | Demonstrations only; do last |


## Synthetic preparation subtasks (deadline amendment)

T3.14 (Rayyan), T4.7 (Rayyan) and T6.6 (Rija) permit CPU implementation,
unit tests and mocked end-to-end interfaces only, independently of unavailable
production prerequisites. Use existing task.py/check_ready; no new coordination
engine. Existing ownership applies. T3.14 covers teacher runner/pilot reporting,
format hygiene, verification, consistency, balancing, token matching and pool
builders for T3.3-T3.13; do not reopen completed T3.4 or duplicate PR44 dedup.
T4.7 covers T4.2-T4.4 runners and CPU alignment of the existing T4.1 configuration/guards/tests with adopted D6/D13; no T4.1 GPU acceptance is granted. T6.6 covers T6.2-T6.3 verifier/loop.

Fixtures must be synthetic, local and deterministic; transport/scorer/renderer/
trainer interfaces may be mocked. No real dataset/model/checkpoint access,
network, paid API, GPU, private human review material, accepted-pool export or
final-test access is granted. Fixture outputs remain separate from scientific
outputs and are labeled synthetic. No new prompts/scorers/experiment variants.

Every production CLI and callable execution entry must enforce the existing
parent task's applicable start/finish readiness, actual identity/freshness and
stage-specific scientific/resource/spending/transfer approval before real I/O.
Start readiness alone does not authorize T3.5 full generation: Gate C/D7/D18 and
its full-stage envelope still apply. Likewise retain training pool acceptance,
D19, canonical integration, frozen checkpoint/verifier and final-test conditions.
Do not use bare evaluate() as a substitute for its CLI freshness checks. Reject
already-done parent reruns unless the supported reopen/stage authorization permits
them. A fixture-mode option must never turn a real operation into authorized work.

Prep acceptance requires component fixtures, restart/idempotency/error tests as
applicable and regression tests proving blocked/wrong-owner/stale/unapproved real
entries do not open data, construct models, dispatch requests or publish outputs.
Document the production entrypoint inventory and real checks still pending.
Prep done means CPU preparation only; it never completes a parent, clears its
blocker, satisfies a gate/registry producer or publishes a handoff. Parents remain
unchanged. Integrate accepted real renderer/scorer only after HO-07 verification;
real production and acceptance are recorded under their original tasks.

### T3.14 CPU data and teacher preparation
- Coordination: lead **rayyan** | needs tasks: T0.3
- Accept: synthetic five-problem teacher request/submit/collect/resume/report/shard tests; no-gold/train-only schema; stable candidate IDs; bounded retries and real usage/cost accounting fixtures. Synthetic format/verify/consistency/dedup/balance/match/pool components use mock accepted scorer/renderer/calculator interfaces. Keep original parent production guards before real I/O; no parent completion or real output.

### T4.7 CPU training runner preparation
- Coordination: lead **rayyan** | needs tasks: T0.3
- Accept: synthetic T4.2 200-step-pilot driver, fixed-LR two-epoch orchestration, common-seed resume and selection schemas; no GPU/models/data. Include no-double-run and blocked-production tests. Actual training pilot, renderer/precision/serialization/dry-run/overfit evidence remain original-parent acceptance.

### T6.6 CPU verifier and loop preparation
- Coordination: lead **rija** | needs tasks: T0.3
- Accept: existing calculator/mock generator tests for checks, first-pass/second-pass/fallback/ties and at-most-five budget; static no-gold imports; blocked real entry tests. Preserve D12, original T6.2/T6.3 production prerequisites and checkpoint-dependent tuning/final evaluation conditions.
