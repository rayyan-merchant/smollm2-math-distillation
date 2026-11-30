# Validation baselines

| Configuration | Correct /500 | Accuracy (Wilson95%) | Numeric format failure | Truncation | Mean tokens |
|---|---:|---|---:|---:|---:|
| V0_zero_A | 31 | 0.0620 (0.0440, 0.0867) | 0.1900 | 0.0680 | 176.03 |
| V0_five_A | 48 | 0.0960 (0.0732, 0.1250) | 0.1060 | 0.0280 | 109.31 |
| V1_A | 7 | 0.0140 (0.0068, 0.0286) | 0.6300 | 0.2580 | 288.23 |

D1 V0 reference under A: V0_five_A.
Secondary best of all three: V0_five_A.
TASKS.md records a historical 7.43% model-card five-shot result with different prompts/decoding; a different number is not itself an error.
Large-gap template/extraction review flagged: False.
Replay answers are excluded from all accuracy denominators.
