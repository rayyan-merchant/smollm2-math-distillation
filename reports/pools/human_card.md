# V2 human training pool

The frozen pool contains 6,815 human completions and 674,081 pinned student
completion tokens. All retained answers match the locked GSM8K training answers
exactly after numeric normalization. Retained questions and solutions match
the approved training split and original human producer, respectively.

Rayyan authorized approval on December 8, 2026, conditional on correctness.
Codex verified the pool and applied the conservative D8 disposition under
that delegation. The 40 approved validation decisions remain in force. All
104 unresolved test pairs are excluded by policy. The review did not enter
per-pair human labels.

| Outcome | Rows |
|---|---:|
| Human source | 6,973 |
| Pinned contamination exclusions | 105 |
| Completion limit exclusions | 53 |
| Retained | 6,815 |

- Pool manifest SHA-256: `c9c44c659a2e0b2723d18135fcea1690694ec0a1c40df89c2e9cf421fbd51c91`
- Records SHA-256: `602fb4e3bc1ab29f87ff465496a429385ba4055c807edc573ff35c47c341a5df`
- Retained answers matching locked training gold: 6,815 of 6,815
