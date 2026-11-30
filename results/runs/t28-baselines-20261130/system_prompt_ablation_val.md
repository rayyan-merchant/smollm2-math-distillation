# System-prompt ablation (validation only)

| Configuration | Correct /500 | Accuracy (Wilson95%) | Numeric format failure | Truncation | Mean tokens |
|---|---:|---|---:|---:|---:|
| V0_zero_A | 31 | 0.0620 (0.0440, 0.0867) | 0.1900 | 0.0680 | 176.03 |
| V0_zero_B | 45 | 0.0900 (0.0679, 0.1183) | 0.1900 | 0.0880 | 247.16 |

Paired B minus A: 0.028000;95% interval (0.0, 0.056).
10,000 paired resamples;seed0. No noninferiority claim.
D19 positive-lower-bound rule eligible: False.
Both humans must decide D19. Production system A remains unchanged.
