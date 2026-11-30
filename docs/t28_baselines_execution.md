# T2.8 baseline execution proposal

Rija owns this implementation. HO-07 is published, verified and acknowledged by
Rayyan on main. T2.8 can proceed; D19 remains TBD. No baseline GPU execution has
been authorized or performed. This is a review package, not a completed FREEZE.

## Fixed scientific conditions

Use all 500 locked GSM8K validation questions under the existing four conditions:
V0 zero-shot A, V0 five-shot A, V1 A, and auxiliary V0 zero-shot B. The D21
revision-3 zero-shot renderer, existing structured prompt and native chat template
are unchanged. Five-shot uses precisely the five locked D5 training examples,
converted through the shared producer API. No prompt candidate is added.

Reuse `canonical_hf.make_hf` unchanged: one model, greedy FP16/eager HF, batch 4,
seed 0 reset before each call, EOS 2, 512 new tokens, fresh dynamic cache, left
padding. Exact versions, generation-source hash, model/tokenizer hashes and actual
runtime captures remain bound. The generic evaluator's vLLM/batch-8 defaults are
not used. HO-07's 15 published artifacts remain unchanged.

Legacy-v1 is primary for every comparison and selection. V3 is a descriptive
secondary on the same saved outputs; it cannot select a configuration. No new
extractor, human labeling round, test-data access or teacher-policy change occurs.

## Proposed qualification and execution schedule — review required

Use one common deterministic order for all conditions. Its first 100 questions
are sampled from the 252 questions remaining after the recorded 248 exclusions;
append the other 400 validation IDs in sorted order. The seed is 20261127. This
order is part of the new baseline protocol and must be frozen before generation.
Both leads must reconcile intervening exposure; existing attestations are not
silently extended to unrecorded work.

For each condition, generate reference 100, identical replay 100, then reference
400. Require 100/100 exact-token replay with identical actual inputs, padding and
effective settings before proceeding. Abort on failure and preserve partial
evidence. This checks changed few-shot/structured/system conditions and gives
each condition the same call schedule. The shared 100-question support is one
paired cohort, not four independent question samples. Historical qualification
outputs are not reused: that run did not authorize baseline reuse.

This proposes **2,400 generations: 2,000 reference + 400 replay**, 600 batch calls,
one model construction and 601 seed resets. The extra 400 replay generations and
larger caps require explicit review in the new FREEZE; old pilot/qualification
approvals do not cover them. Accuracy denominators remain 500 per condition.

No automatic GPU retry or in-place partial restart is supported. Resuming after a
new model load changes call history; preserve the failed attempt and obtain a
specific recovery plan/authorization. Local analysis can be repeated into a fresh
private directory without repeating inference or replacing the original outputs.

## Analysis and acceptance

Verify the returned receipt against exact request, controller preflight, separate
human stage records, submission window, source/runtime and prediction hashes
before opening validation gold. Reject missing/static/disabled cache evidence,
changed inputs, tokens, masks, settings, versions, driver or schedule.

Report primary accuracy and Wilson 95% interval, valid numeric coverage, numeric
format failure, legacy-marker failure, truncation and token distributions
separately. A weak model remains measurable; there is no minimum accuracy or
format threshold. V3 descriptive counts are kept separate.

D1 chooses between V0 zero-shot A and five-shot A only; a tie is reported and
named zero-shot by a predeclared stable convention. V1 can win the secondary
best-of-three table but cannot become the V0 reference. D19 uses the paired B–A
accuracy bootstrap, 10,000 resamples/seed 0; positive lower bound indicates
eligibility, not automatic adoption. Both humans decide D19. Preserve its existing
requirements for adopting B, requalification and downstream rendering changes.

Write the two baseline/ablation tables and one RunLog per condition. Each log
points to the same physical job; worker time is recorded once in the shared-job
summary and provider quota remains unknown until independently measured. Do not
multiply one job's cost by four. Review a model-card gap above about 10 points as
TASKS.md requires; the historical 7.43% used different prompting/decoding.

## Compute proposal

The completed 200-generation qualification measured 589.438 s worker time and
614.535 s settled account quota. Linear scaling to 2,400 generations projects
7,073.257 s worker and 7,374.420 s account time. These are projections, not measured
baseline throughput: the longer five-shot/V1 prompts and output lengths remain
unmeasured. Do not run a separate GPU diagnostic merely to estimate them.

Propose a 24,000 s worker cap and 24,600 s outer provider cap, with the full
1,228,800-token output ceiling. A conservative 2× reservation is 49,200 quota
seconds (13 h 40 m), **not an assertion of actual provider billing**. This replaces
the earlier remaining-chain estimate and needs Rayyan's training-resource review.
The last settled evidence reported 106,249.91 s remaining and zero reserved at
2026-11-30 12:03 UTC; that is historical, not a current quota check. Refresh exact
quota, accounting assumptions and whole-chain reservations before FREEZE/LAUNCH.
Use the existing free account/T4 shape: two physical T4s are allocated, with only
CUDA0 used for inference. No paid compute or second account allocation is implied.

The 500-question/four-condition request is larger than the prior 100-question
request. Its measured compressed size is in the CPU receipt. Final standard Git
sparse transport and the complete notebook must pass the confirmed 1,000,000-byte
provider code limit before FREEZE. Preserve genuine commit/tag provenance; never
manufacture a repository or upload locked split exports/credentials. The private
payload contains validation prompts/native IDs and, only in the five-shot arm,
the five approved training demonstrations. No validation solutions/gold enter it.

## Commands and remaining approvals

Use the pinned CPU environment. Preparation is offline for models/tokenizers;
official coordination checks still fetch the remote state. The CLI's `--out`
must be a fresh private directory outside the repository:

```sh
export TINYMATH_LEAD=rija
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=/private/tmp/tinymath-owner-check-deps:src
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
CPU_PYTHON=/Library/Frameworks/Python.framework/Versions/3.12/bin/python3

"$CPU_PYTHON" scripts/run_baselines_val.py --prepare \
  --inventory "$INVENTORY" --snapshot "$SNAPSHOT" \
  --snapshot-receipt "$SNAPSHOT_RECEIPT" --out "$PRIVATE_PREP"
```

After Rayyan reviews/merges the CPU implementation and proposed schedule,
reprepare against clean adopted main. Keep the same ordered support unless a
genuine exposure reconciliation requires human review. Then:

```sh
"$CPU_PYTHON" -m tinymath.eval.baseline_runtime preflight \
  --request "$REQUEST" --run-id "$RUN_ID" --out "$PREFLIGHT"
```

Prepare exact source transport/resource evidence and obtain genuine joint FREEZE,
then separate genuine joint LAUNCH records. Only then place the four reviewed
request/preflight/freeze/launch JSON files in the private payload and run:

```sh
"$CPU_PYTHON" -m tinymath.eval.baseline_runtime prepare-submission --payload "$PAYLOAD"
"$CPU_PYTHON" -m tinymath.eval.baseline_runtime check-submission --payload "$PAYLOAD"
```

Submit exactly one bounded private backend job inside that window, retaining the
provider version and wrapper receipt. Its pinned-runtime worker command is:

```sh
python -m tinymath.eval.baseline_runtime worker \
  --payload "$PAYLOAD" --snapshot "$SNAPSHOT" --out "$WORKER_OUT/$RUN_ID"
```

After termination/download, verify provider evidence and settled quota, then:

```sh
"$CPU_PYTHON" -m tinymath.eval.baseline_runtime analyze \
  --payload "$PAYLOAD" --run "$RETURNED_RUN" --out "$PRIVATE_ANALYSIS"
```

Review actual tables, decide D19 jointly, and complete T2.8/HO-08 through official
scripts only after acceptance. This does not complete Rayyan's T4.1 GPU acceptance,
adopt system B, close BL-0019 or change the deferred T2.6 requirement.
