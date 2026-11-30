# V-WSP: targeted original-model weight editing

Status: real CPU inspection and focused implementation checks complete;
calibration, evidence-driven edit selection and validation have not executed.
No improvement or negative mathematical result is claimed at this stage.

## Research motivation

Can a Codex coding agent improve the original SmolLM2-360M-Instruct model's
measured math performance by editing weights without gradients? This independent
extension does not replace TinyMath's five-shot V0 reference or combine with
distillation. The only planned comparison is unmodified WSP-C0 versus one frozen
targeted edit WSP-C1. There is no random-edit control, so even an observed gain
cannot establish superiority over arbitrary perturbations.

The [original WSP study](https://rikiyat.github.io/blog/weight-space-programming/)
motivates direct evidence-driven editing, but its looping Qwen model and sampling
protocol differ from SmolLM2's greedy bounded evaluation. Its non-looping Gemma
follow-up cautions against assuming a sparse edit can supply missing math skills.
The [released author implementation](https://github.com/RikiyaT/lm_understand-logs/blob/main/exp8_math/code/apply_edit.py)
reconstructs exact edits and checks tensor hashes; our reconstruction checks follow
that integrity principle, without copying Qwen indices or BF16 transformations.
[OpenWSP](https://github.com/openwsp/openwsp) explicitly identifies itself as an
independent replication, not the original authors' implementation. The
[implementation directory](https://weightspaceprogramming.tech/build/code-and-implementations/)
is a secondary resource; its training-based methods are outside this experiment.

## Actual pinned architecture inspection

Revision: `a10cc1512eabd3dde888204e902eca88bddb4951`.
Original safetensors SHA256:
`e6bffe7435d7ddc10fd3b9a9efd429dafbacb1cb17015fb5562664e7532bf86e`.

The snapshot contains 32 Llama layers, hidden size960, intermediate size2560,
15 query heads and5 KV heads, SiLU gated MLPs and bias-free attention/MLP
projections. Relevant down-projection tensors have orientation
`model.layers.L.mlp.down_proj.weight[960,2560]`; gate/up projections are
`[2560,960]`. There are290 stored tensors and361,821,120 unique parameters.
Input embeddings `[49152,960]` and the output head are tied. Tying was verified
on the actual loaded CPU model, not inferred solely from configuration.

Stored weights are BF16. The CPU-only inspection loaded FP32 with Torch2.7.0,
disabled global gradients and all parameter gradients, instantiated no optimizer,
and left original checkpoint bytes unchanged. Primary validation must retain
the separately qualified FP16/eager/T4 protocol. The measured model-load and
runtime-inspection portion took0.674s, excluding hash scans; this is not a claim
about inference throughput. No GPU was allocated for this inspection.

The maximum changed-element budget is361,821 (floor of0.1% of unique parameters).
The implementation counts actual target-precision differences rather than rank.
It supports selected output-column attenuation or a dimension-checked projected
component subtraction, with bounded strength, finite-value checks, exact sparse
before/after reconstruction and reversal. These are tested tools, not a selected
intervention. No model tensor has been edited.

## Calibration, hypothesis and selection

No failure mode or neuron has been chosen without training evidence. The50-item
seed0 calibration selection requires a complete source-bound training exclusion
ID ledger and excludes the five locked few-shot exemplars. The approved
decontamination exclusion IDs are not currently available in this worktree; an
older mismatched queue is not treated as a complete ledger. Selection and
generation therefore remain paused at this essential dependency.

Before candidate results, the selection rule is fixed: highest calibration
accuracy, then lower frequency of the diagnosed failure, then smaller
perturbation. At most two training-only attempts are allowed. The repetition
metric is an exact eight-token ngram appearing at least three times without
overlap. Training traces will support diagnosis and targeted streaming activation
statistics; validation examples or outcomes must not select the mechanism.
Agent identifier: Codex; exact deployed model ID is not exposed by this runtime.

## Control reuse and matched validation

The original T2.8 prediction file's hash,31 bound source hashes, original model
and tokenizer identities, and canonical settings were verified without exposing
individual validation outcomes to edit design. Proposed C0 reuse is the first100
zero-shot A reference items, comprising the first25 complete original batches
in their original order. A private manifest binds those IDs. These are existing
validation/development observations, not new independent test evidence.

C1 requires a fresh model instance with the frozen sparse patch applied before
its first validation batch, matching the original25 batches, seed resets,
native rendering, cache, precision and runtime. Incompatible conditions require
a fresh matched100-item C0, never a500-item rerun, within the same total budget.
No per-item C0 accuracy has been calculated for WSP yet. Prior TinyMath validation
exposure and aggregate knowledge are disclosed; WSP design has used no selected
validation question text or individual outcome.

## Results and resource status

| Evidence | Status |
|---|---|
| Original checkpoint hash and actual unique count | Verified |
| Runtime tied embeddings and disabled gradients | Verified |
| Sparse transform/count/reversal/artifact tests | 3 passed |
| Original-model calibration generations | 0 |
| Targeted model-edit attempts | 0 |
| WSP validation generations | 0 |
| WSP GPU provider time / paid API spend | 0 / $0 |

No model accuracy comparison, edited model artifact or outcome plot exists yet.
Those require the eligible calibration and an evidence-supported hypothesis.
After selection, report all100 paired outcomes, Wilson intervals,10,000-resample
seed0 paired bootstrap, regressions/improvements, numeric coverage, marker failure,
repetition, truncation and token lengths. Separate repetition/format changes from
answer correctness; an interval including zero is inconclusive.

All combined WSP GPU activity, including initialization and saving, is capped at
1,800 provider seconds, with no retry. The original and edited primary comparison
must use matched qualified numerical settings. Account quota, core reservations,
scope and exact execution authorization remain prerequisites. No final-test
access, core state/decision changes, main merge or additional compute was used.

## Reproduction of completed CPU work

```sh
python -m tinymath.eval.wsp --inspect-snapshot "$PINNED_LOCAL_SNAPSHOT" --out "$PRIVATE_ARCHITECTURE_JSON"
python -m pytest tests/test_evaluator.py -k wsp -q -p no:cacheprovider
```

This reproduces inspection/tests, not an unperformed end-to-end experiment.
CPU evidence and the sealed reuse manifest are private under
`private-evidence/wsp-20261201/`; no private questions/checkpoints enter Git.
