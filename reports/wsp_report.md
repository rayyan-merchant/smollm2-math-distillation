# V-WSP: targeted original-model weight editing

**Status:** CPU calibration and two bounded training-only edits are complete.
The frozen accuracy-first rule selects unmodified C0. No validation or GPU run
has started. These are calibration results, not validation performance.

## Research question and related work

Can a coding agent improve SmolLM2-360M-Instruct's measured mathematical
performance through direct weight edits without gradients? This is an independent
extension; it does not replace the five-shot V0 reference or combine weight
editing with distillation. There is no random-edit control, so any future gain
cannot establish superiority over arbitrary perturbations.

The [original WSP study](https://rikiyat.github.io/blog/weight-space-programming/)
motivates evidence-driven edits, but its looping Qwen model and sampling protocol
differ from this greedy SmolLM2 experiment. Its [released author
implementation](https://github.com/RikiyaT/lm_understand-logs/blob/main/exp8_math/code/apply_edit.py)
reconstructs exact edits and hashes; that integrity approach was reused without
copying Qwen-specific indices. The original study's non-looping Gemma result
cautions against assuming weight edits improve mathematical ability.
[OpenWSP](https://github.com/openwsp/openwsp) is an independent replication,
not the original authors' implementation. The
[implementation directory](https://weightspaceprogramming.tech/build/code-and-implementations/)
is secondary; its training-based methods are outside scope.

## Model and edit integrity

The pinned model is `HuggingFaceTB/SmolLM2-360M-Instruct` revision
`a10cc1512eabd3dde888204e902eca88bddb4951`; the original safetensors SHA256 is
`e6bffe7435d7ddc10fd3b9a9efd429dafbacb1cb17015fb5562664e7532bf86e`.
Inspection confirmed 32 Llama layers, hidden size960, intermediate size2560,
15 query heads,5 KV heads and361,821,120 unique parameters. The MLP
`down_proj.weight` tensors have shape `[960,2560]`. Stored weights are BF16;
the qualified validation runtime is FP16/eager on Tesla T4.

Both calibration edits were temporary in-memory changes, saved as sparse BF16
patches. Each changed61,440 parameters (0.0170% of unique parameters), below the
0.1% cap. Before/after tensor hashes, patch reconstruction and reversal were
verified. The pinned checkpoint file remained byte-identical. No optimizer,
gradient, final-test data or paid API was used.

## Data and frozen calibration

The exclusion manifest was fetched from private HF revision
`6f8d9d305efccf88f7580170d4ad44f47ce2307d`; SHA256
`ffd11056651e355b7e56508d3bfc330d6c36e90cb5968627825f282546efe061`.
It contains105 unique IDs:89 unresolved test-related exclusions and16 approved
validation removals. All105 match the6,973-ID original training inventory; the16
validation removals match the approved decision CSV. The five locked exemplars
are training members and disjoint from exclusions. A deterministic seed0 sample
of50 IDs was frozen from6,863 remaining records. Question text and IDs stay in
private artifacts.

Prompts used the adopted zero-shot system A renderer and native pinned tokenizer.
The scorer was unchanged `legacy-v1`. CPU calibration used greedy decoding,
batch size4, seed0 and a512-token limit. All three valid arms ran BF16 on CPU with
the same inputs and settings. The frozen repetition metric flags any exact
eight-token ngram occurring at least three times without overlap.

The original calibration plan capped aggregate generations at150. After an initial C0 attempt generated four unsaved outputs before a scorer error, the user explicitly authorized four extra C0 generations (54 C0 total). The complete rerun produced50 saved C0 outputs; with the two planned50-generation edit arms, the actual total is154, exactly the revised authorized cap. No further generation was performed.

## Diagnosis and bounded edits

Unedited C0 produced4/50 correct answers,44 extractable numeric answers,24
repeated outputs and5 truncations. A teacher-forced replay of those saved
training traces streamed MLP `down_proj` activation summaries; it generated no
new tokens. The strongest repeated-token association was in layer31 (score
186.04), followed by layer30 (101.75). These associations are correlational,
not evidence of causation.

| Arm | Edit | Correct / 50 | Valid numeric | Format failures | Repeated | Truncated | Mean output tokens |
|---|---|---:|---:|---:|---:|---:|---:|
| C0 | Unmodified | 4 | 44 | 6 | 24 | 5 | 216.94 |
| C1 | Layer31,64 columns,10% attenuation | 3 | 45 | 5 | 27 | 6 | 219.74 |
| C2 | Layer30,64 columns,5% attenuation | 1 | 46 | 4 | 19 | 3 | 197.16 |

C1 changed one previously incorrect answer to correct and lost two correct
answers; repeated outputs increased. It did not support the proposed layer31
edit. C2 gained no correct answers and lost three, while seven repeated cases
were removed and two added. C2 therefore reduced repetition by five cases and
truncation by two, at a cost of three correct cases on this small calibration
set. Its paired calibration accuracy difference was−6 percentage points, with a
descriptive seed0 bootstrap 95% interval of[−14,0] points. This is not an
acceptance test or evidence of mathematical improvement.

The frozen accuracy-first rule ranks C0 above both edits. C2 may be considered
for the stated bounded-validation fallback because it reduced the targeted
failure and truncation measures, but its calibration accuracy was worse. That
tradeoff requires human direction and separate exact FREEZE and LAUNCH approvals.

## Validation and resource status

The proposed C0 validation control is the first100 zero-shot A reference
predictions from the prior baseline: the first25 complete batches in original
order. This reuses prior validation/development observations, not independent
test evidence. WSP edit design used no selected validation question text or
individual outcome. If the fallback is authorized, a fresh C2 model must apply
the same layer30/columns/5% formula at the qualified FP16 precision; the BF16
calibration patch cannot be copied directly. No FP16 validation patch or GPU
request has been finalized.

| Evidence | Result |
|---|---|
| Frozen calibration IDs / seed | 50 / 0 |
| Valid calibration generations | 150 (50 per arm) |
| Failed unsaved initial C0 generations | 4 |
| Total actual calibration generations | 154; four above the original150 total cap |
| Focused WSP tests / Ruff | 3 passed / passed |
| Validation generations | 0 |
| GPU provider seconds / paid API spend | 0 / $0 |

The initial C0 attempt generated four outputs but failed before saving them
because the runner expected a `####` marker in a field that did not contain one.
The failure was recorded; the scorer binding was corrected to use the split's
provided `gold_answer`. After approval to rerun all50 C0 items, the valid C0 arm
completed. In combination with the two edit arms this reached154 total
generations, four above the original aggregate cap of150. This budget deviation
is disclosed. No further generations have run. Any validation still requires
fresh quota and resource checks, the1,800-second combined GPU ceiling, and
separate human FREEZE/LAUNCH approvals.

## Limitations and current conclusion

This experiment has not measured WSP-C0 versus WSP-C1 on validation. The two
training-only edits did not improve calibration accuracy; one reduced repeated
outputs but lost correctness cases. Therefore no mathematical-capability gain
is claimed. The calibration sample is small, previous validation predictions
are reused for the proposed control, and there is no random-edit control. The
tested hypothesis is narrow; repetition reduction, answer format and
mathematical correctness are distinct outcomes.

Private manifests, prompts, predictions, activation summaries and sparse
patches are stored under `private-evidence/wsp-20261201/` and are not committed.
The aggregate results are recorded in
`results/runs/wsp-calibration-results-20261201.json`.
