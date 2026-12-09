# V6 exploratory GSM8K validation

This amendment removes the obsolete V3a/V4a/V3b/V4b dependency from T6.3 and
requires the completed submission, frozen V2 handoff, and HO-18. It does not
change D22's submission or either freeze. No test data may be mounted. The
validation data is private. Only the scorer receives its reference answers,
after candidates and verifier decisions are saved or fixed.

The predeclared IDs and policy are in `configs/agent/v6_validation.json`.
Select 100 IDs by ascending SHA-256 of `0:<id>`, then ID. Candidate one is
greedy. Four candidates are sampled individually with per-question seeds,
temperature 0.5 and top-p 0.95. C1-C3 stop on the first pass, otherwise V6
uses the majority with greedy ties. All methods share the same outputs.
There is no prompt or threshold sweep.

## Qualification and validation launch

Use one visible Tesla T4 with the exact D20/D21 stack. Restore the pinned base
tokenizer and frozen V2 epoch 3 under the paths in `frozen_configs.json`.
Restore only the V2 training handoff artifacts needed for coordination. Neither
job needs test or gold data mounted beyond the locked validation file used in
validation scoring. Keep outputs in an exclusive private directory.

Use `scripts/run_v6.py` with `--config configs/agent/v6_validation.json`,
`--authorization <reviewed LAUNCH JSON>`, `--runtime-receipt <pinned JSON>`, and
`--output <fresh private directory>`. The launch envelopes use task T6.3, mode
`shared`, the adopted source SHA, the ordered question-text fingerprint, policy
fingerprint, frozen V2 checkpoint SHA, SHA-256 of `src/tinymath/agent/v6_hf.py`,
and the prior runtime receipt SHA. Use the repository's existing lead LAUNCH
record format. This PR creates no approval. The guarded runner reserves each exact signed
subject once under the fixed `.cache/v6-launch-journal/` directory. For synthetic Kaggle, the durable local submission journal described below is authoritative. Changing `--output` or resupplying the same approval cannot clear the
reservation. An interrupted launch is consumed and must never be retried.

1. Separately authorize the four synthetic questions declared in
   `src/tinymath/agent/v6_validation.py`. Use purpose `synthetic_qualification`,
   max questions 4, max generated tokens 10,240, worker bound 600 seconds,
   and a 900-second provider hard cap. Bind the existing amended T4 canonical
   receipt as the prior runtime receipt. Expect 20 candidates. Inspect the
   synthetic outputs and runtime summary before approving validation. The synthetic
   run exercises the same shared comparator and real scorer with known answers
   (5, 10, 7, 12); model accuracy is reported without an artificial pass target.
   The receipt includes the observed runtime, all 17 effective decoding calls,
   and actual setup and decode compilation counts, both required to be zero.
   Estimated
   2â€“5 minutes with checkpoints staged.
2. Separately authorize the exact 100-question order and successful synthetic
   receipt for purpose `validation_tuning`. Max questions 100, max generated
   tokens 256,000, worker bound 5,400 seconds, provider hard cap 6,000 seconds.
   Both jobs have zero automatic retries, $0 incremental paid budget and no
   paid fallback. Reserve approximately 1 hour 40 minutes of provider session
   time for validation (at most 3.34 physical GPU-hours on T4Ã—2).
3. Report the three accuracies, paired bootstrap intervals, verifier confusion
   counts/precision/recall, failure categories, and actual token counts.
   Physical work includes all 500 candidates. V6 consumes only its saved prefix
   algorithmically. It does not claim wall-clock savings from this replay.

Measured V2 validation took 866 seconds for 500 batch-4 outputs. Scaling the
greedy portion and treating 400 sampled singleton calls as up to four times
the batch-4 per-item time gives about 49 minutes before setup. Plan for 35â€“70
minutes, subject to actual output lengths and sampling throughput.

To try the separate demo on a compatible local GPU, run
`PYTHONPATH=src streamlit run app/app.py` and open Solverâ€“verifier. It generates
on demand for one user-entered question, shows the arithmetic checks and
candidate decisions, and displays the selected fallback when all checks fail.

## README evidence check

The existing README assertion fails independently of V6. The checker only
consumes the legacy baseline, pilot and WSP aggregates and categorically rejects
V2, V3b and final-test claims. The README also lists old percentages and lacks
four exact pilot strings (935/1,000, 999/1,000, $0.062589, 76.7 minutes).
Reconcile the README and checker separately against approved privacy-safe final
aggregate evidence. This PR changes neither those published claims nor results.

### Synthetic Kaggle submission amendment

Use one designated local account and host for all submissions. Keep
`~/.tinymath/v6-kaggle-submissions/` on its private persistent local disk and
preserve it across restarts, checkouts and backups. Use the controller as the
only submission path. Restrict Kaggle submission credentials to the designated
operator and leave the Kaggle workspace inert until launch. Direct Kaggle
submissions and additional controller hosts are outside this authorization.

Before separate launch approval, bind `submission_protocol: local-kaggle-v1`,
the SHA-256 of the exact reviewed Kaggle runner template as
`kaggle_runner_sha256`, and the adopted commit into a fresh unsigned subject.
The template must contain one `__V6_AUTHORIZATION_JSON__` Python expression
where the controller injects the signed envelope. It must invoke the official
synthetic worker and retain the existing worker-side attempt journal.

Run `python -m tinymath.agent.v6_submit --authorization <signed-json>
--runner-template <reviewed-template>` from clean adopted main. The controller
claims the subject on local disk before contacting Kaggle, then submits once
with `--timeout 900`. The worker bound stays at 600 seconds. Every claim is
permanent, including CLI failure, timeout, interruption, or unknown provider
status. Check Kaggle status on ambiguity and preserve the claim.

### Synthetic qualification version 2

Kaggle version 2 consumed subject
`51c7c3f02dccb1e3c64cbff86ad46d30bb4e5a2228d3e8105818ffc43066723b`
and remains a failed qualification. All 20 candidates were saved. Descriptive
CPU rescoring recovered greedy 3/4, majority@5 3/4, and V6 4/4. The verifier
counts were 15 true positives, 1 false positive, 1 false negative and 3 true
negatives. The complete observed runtime and compilation receipt was lost
when the summary failed to serialize.

The effective logits-processor capture includes
`TopPLogitsWarper.fields.filter_value`, the negative-infinity mask used for
excluded token logits. V6 encodes non-finite runtime values as
`{"nonfinite_float": "NaN"}`, `{"nonfinite_float": "Infinity"}` or
`{"nonfinite_float": "-Infinity"}`. It saves `runtime-evidence.json` before
scoring and keeps strict JSON for all receipts.

The [completed validation results and CPU diagnostics](v6_validation_results.md) record the final metrics and reproducibility evidence.
