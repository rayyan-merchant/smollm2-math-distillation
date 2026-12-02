# V-WSP: targeted original-model weight editing

**Status:** Completed CPU-only exploratory calibration; negative outcome for the two tested edits. The frozen accuracy-first rule selects unmodified C0. Validation was not performed after that selection, per the frozen decision and resource priorities. No validation or final-test performance is claimed.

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
the original qualified evaluation path uses FP16/eager on Tesla T4; this CPU-only calibration used BF16.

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

| Arm | Edit | Correct / 50 | Valid numeric | Format failures | Repeated | Truncated | Mean / median / P95 tokens |
|---|---|---:|---:|---:|---:|---:|---:|
| C0 | Unmodified | 4 | 44 | 6 | 24 | 5 | 216.94 / 185 / 512 |
| C1 | Layer 31, 64 columns, α=0.10 | 3 | 45 | 5 | 27 | 6 | 219.74 / 208 / 512 |
| C2 | Layer 30, 64 columns, α=0.05 | 1 | 46 | 4 | 19 | 3 | 197.16 / 179 / 512 |

C1 changed one previously incorrect answer to correct and lost two correct
answers; repeated outputs increased. It did not support the proposed layer31
edit. C2 gained no correct answers and lost three, while seven repeated cases
were removed and two added. C2 therefore reduced repetition by five cases and
truncation by two, at a cost of three correct cases on this small calibration
set. Its paired calibration accuracy difference was−6 percentage points, with a
descriptive seed0 bootstrap 95% interval of[−14,0] points. This is not an
acceptance test or evidence of mathematical improvement.

The frozen accuracy-first rule ranks C0 above both edits. Per the accepted outcome, no edit was selected for validation and no GPU validation was launched. C2’s reduction in repeated outputs and truncation does not compensate for its lower accuracy under the frozen rule.

## Validation and resource status

Validation was not performed because the frozen accuracy-first selection outcome chose C0 and the user directed that the WSP study stop at CPU calibration. No validation or final-test performance is available or claimed.

| Evidence | Result |
|---|---|
| Frozen calibration IDs / seed | 50 / 0 |
| Saved calibration generations | 150 (50 per arm) |
| Failed unsaved initial C0 generations | 4 |
| Total attempted generations | 154; the user explicitly authorized four extra C0 generations after the failed attempt |
| Successful generation wall time | 1,888.761 s across three arms |
| Model/tokenizer load wall time | 1.339 s across three arms |
| Total measured successful-arm time | 1,890.100 s; failed-attempt and activation-replay wall times were not recorded |
| Focused WSP tests | 4 passed (388 deselected) |
| Validation generations | 0 |
| GPU provider seconds / paid API spend | 0 / $0 |

The initial C0 attempt generated four outputs but failed before saving them because the runner expected a `####` marker in a field that did not contain one. The failure was recorded; the scorer binding was corrected to use the split's provided `gold_answer`. The user then explicitly authorized the four extra C0 generations needed to complete a 50-item arm. With the two planned edit arms, the study used 154 attempted generations. No further generations were run.

## Limitations and current conclusion

Neither targeted edit improved calibration accuracy: C1 scored 3/50 and C2 1/50 versus 4/50 for C0. C2 reduced repeated outputs by five and truncations by two, but lost three correct answers. No mathematical-capability gain is claimed. This result covers two interventions on 50 training calibration questions; it does not show that WSP generally fails. There is no random-edit control. Repetition, answer format and mathematical correctness remain distinct outcomes.
Private manifests, prompts, predictions, activation summaries and sparse
patches are stored under `private-evidence/wsp-20261201/` and are not committed.
The aggregate results are recorded in
`results/runs/wsp-calibration-results-20261201.json`. The private artifact index
contains relative paths and hashes only; its SHA256 is
`6343440f71613d47afdfeb3272757b46e0f9b6a8ac523e8e49d922d1ef51e4c7`.
