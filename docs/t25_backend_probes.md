# T2.5 private backend format probes

The explicitly approved private Kaggle notebook
`syedarijaali/tinymath-t25-format-probes`, version 1, completed both predeclared
HF probes on the same first 20 locked validation IDs. This is validation-only
format diagnosis, not T2.6 acceptance, Gate A, or full-validation baselines.

The exact sealed source was commit `2875f4762ddeace423212f9c32ece079419f6796`;
probe configuration source was `ff0e94af76f65b1e78dc861a3528f1c74bb7eb17`.
The worker/payload hashes, source/input/config revisions, raw prediction hashes,
ordered IDs, prompt hashes, pinned package versions, finish/token contracts and
truncation counts were verified before local scoring. The GPU tokenizer checked
all 40 rendered token-sequence hashes. HO-06 and HO-03 still verify.

All values below come from
`results/runs/t25_format_probes_kaggle_v1/verified_results.json`.

| Variant | Correct | Format failures | Truncated | Nonempty |
|---|---:|---:|---:|---:|
| Structured V1, HF | 0/20 | 4/20 | 4/20 | 20/20 |
| Fixed five-shot, HF | 2/20 | 2/20 | 2/20 | 20/20 |

The predeclared variants reduced format failures relative to the earlier
zero-shot diagnostic (20/20 failures), but correctness remains poor. The sample
is small and does not establish full-validation performance. No scorer, prompt,
decoding limit or acceptance threshold was changed. No missing extraction may
count as engine agreement. Original zero-shot evidence is preserved.

The remote worker received rendered prompts and the five fixed training
examples only; validation gold, held-out test files, private templates and
credentials were excluded. Gold was joined and scored locally with the unchanged
scorer after download. Full predictions remain Git-ignored under
`results/predictions/format_probe_*`; only aggregate reports, safe receipts and
file hashes are committed. No real final evaluation was run.

The worker receipt records 211.025 seconds of execution (including setup),
excluding provider startup/cleanup. It is not a claim about billed GPU hours.
Kaggle reports terminal COMPLETE; no further GPU job was launched.

Next: human acceptance of T2.5 and peer review/merge of the evaluator evidence
and diagnosis are still required before T2.6. Then run the actual 100-item
HF/vLLM extracted-answer agreement check; Gate A and the full validation
baselines remain separate tasks. This diagnostic does not finalize them.
