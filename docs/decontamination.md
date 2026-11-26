# D8 decontamination

T3.4 implements the frozen D8 rules. It does not run an evaluator, tune prompts,
or inspect held-out answers. Real held-out questions come exclusively from
`load_heldout_questions()`. The CLI checks readiness, HO-09's hash and all five
published question counts before accepting inputs. Use a fresh output directory.

```powershell
python -m pip install -e '.[decontam]'
python scripts/decontam.py --pool data/pools/human_train.jsonl --pool-name human --out data/decontam/human-run-01
```

Run real acceptance through the private Kaggle workflow, consistent with the
team's compute plan. `envs/kaggle/t34-validation/run.py` consumes a hash-bound
private input bundle and embedded committed source. The input projection has
only training `id/problem/solution` and held-out `id/question`; no held-out gold
or parameterized templates. Its private T4 job must have a 3600-second bound.
Embedding inference explicitly runs on CPU, as specified by D8. Transfer and
launch require Rayyan's authorization. Never commit the input bundle or outputs
containing question text. No scored student or teacher model is used.

## Policy

- Exact normalized question matches are automatically removed. Normalization
  case-folds text and removes punctuation/whitespace, retaining numbers.
- MinHash/LSH uses 128 permutations, seed 42 and five-word shingles. Actual set
  Jaccard, not the sketch estimate, determines the action. Shared-shingle
  retrieval supplements LSH to avoid losing true threshold matches.
- Jaccard >= 0.8 automatically removes; >= 0.7 otherwise requests review.
- A shared word eight-gram, a number-masked match, number-masked Jaccard >= 0.7,
  or held-out question text copied into a training solution requests review.
  Number masking alone never automatically removes.
- Cosine >= 0.90 requests review. Cosine >= 0.95 **and** masked exact matching
  automatically remove. The pinned all-MiniLM-L6-v2 model runs on CPU; embeddings
  are cached by ordered texts, model ID and revision. Injected synthetic encoders
  use a separate cache namespace and are explicitly labelled in summaries.
- Human decisions use `pool_id,heldout_id,decision` CSV columns (`keep`/`remove`).
  Held-out IDs are namespaced, for example `gsm8k_val:123`. All flagged pairs
  affecting a record must be approved to keep it; auto-removal cannot be undone.
  Unreviewed flags default to exclusion and remain visible for H17.
- More than 300 distinct review pairs writes only `review_queue.csv` and
  `STOP.json`, then stops. It writes no usable pool. No threshold override or
  automatic acceptance of a larger queue is provided.

Outputs include kept/removed records, review queue, per-stage pool waterfall,
summary and a manifest binding the input, held-out question projection, human
decisions, D8 policy, model revision, package versions and output hashes. Stage
counts can overlap; the summary's unique removed/kept row counts partition the
input. Keep actual acceptance counts separate from synthetic test counts.

Only aggregate reports/manifests may be committed. After acceptance, retain the
per-pool waterfall under `reports/pool_waterfall.csv`. Nonzero validation flags
need investigation against the task's split-handling criterion; completion is
not inferred from process exit alone. Human queue review is H17, separate from
implementing T3.4. Do not mark the task done before its real human-pool run.
