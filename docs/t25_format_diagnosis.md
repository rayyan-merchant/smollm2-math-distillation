# T2.5 raw-output diagnosis, 2026-11-20

The transferred outputs explain the missing extractions: all 40 outputs omit both
boxed answers and the predeclared explicit final-answer marker. The evaluator is
not discarding a valid formatted answer in these captures. This establishes the
proximate cause of the score failures (noncompliant model output), not why the
model ignored the formatting instruction. No evaluator defect has been identified
that would justify changing generation, prompts or extraction to repair these
specific results.

## Verified evidence

Rayyan's private HF bundle at revision
`5f272073d0b147dd0b214ce67f5f952e435f35a9` has SHA256
`7e48c8b9a4333dc5c0cc414b9769000f3ef6566caca5964ed7bd3722b1af2e7a`.
Rija downloaded that exact revision and verified all six original file hashes and
sizes. Both original output manifests bind the transferred predictions/summaries;
their checkpoint entries remain deliberately unverified because checkpoints were
not transferred. The immutable evaluated source blobs match recorded hashes.

All 20 IDs, gold answers and prompt hashes match the same locked validation rows.
Current pinned native chat-template tokenization also matches rendered/encoded
prompt token IDs for all 20. Reapplying the unchanged scorer reproduces all 40
saved extracted-answer/correct/format-failure/truncation values and the reported
summary rates and token statistics. Raw outputs remain exclusively in temporary
private storage; the committed audit contains only aggregates and hashes.

The machine-readable evidence is `results/runs/t25-format-audit.json`:

| Observation | HF | vLLM |
|---|---:|---:|
| Nonempty outputs | 20 | 20 |
| Outputs containing a boxed-answer command | 0 | 0 |
| Outputs with a line labeled `Final numerical answer:` | 14 | 15 |
| Correct under the unchanged scoring protocol | 0/20 | 0/20 |
| Format failures | 20/20 | 20/20 |
| Truncated | 1/20 | 1/20 |

Other outputs use alternative prose labels, finish without a marked answer, or
loop/truncate. Some contain incorrect arithmetic as well. No last-number fallback,
label expansion or post-hoc unofficial accuracy is introduced. The two engines
have 19 identical raw strings, but zero items with two nonempty extractions;
answer agreement is therefore unavailable, not 100%. This 20-item observation is
not T2.6's 100-item agreement test or Gate A acceptance.

BL-0006's missing-receipt condition is resolved. The original quality failures
remain in the evidence; T2.5 has not been marked done by this diagnosis.

## Reproduce the audit

With the tokenizer/scorer dependencies installed and the private archive already
downloaded, run:

```sh
python -m tinymath.eval.audit_validation \
  --archive /path/to/t25-kaggle-v2.zip \
  --sha256 7e48c8b9a4333dc5c0cc414b9769000f3ef6566caca5964ed7bd3722b1af2e7a \
  --out results/runs/t25-format-audit.json
```

The audit refuses archive/member/source/prompt/gold/score/summary inconsistencies.
It does not extract or rewrite the original raw files, load weights, or run a model.

## Measured remediation still required

Two new, unexecuted configs prepare bounded human-run format probes on the same
first 20 validation items. They use the already declared V1 or five-shot variants,
the same default system prompt, pinned base weights/tokenizer, greedy decoding,
512 tokens and EOS-only stopping. They do not revise the zero-shot prompt, accept
invalid output, or overwrite old smoke results. The five-shot variant consumes
Riya's actual T3.1 converter and the locked train exemplar IDs.

After reviewing/merging this diagnostic code/config, a human can run these in the
existing HF environment on their GPU:

```sh
python scripts/run_eval.py --config configs/eval/format_probe_v1_hf.yaml
python scripts/run_eval.py --config configs/eval/format_probe_five_shot_hf.yaml
```

For Kaggle, Rayyan must rebuild the bounded worker's source payload/config
invocations from the reviewed commit; the original version-2 payload remains
unchanged evidence. These probes have new run IDs and are diagnostic only. Their
format rates and correctness must be inspected independently; improved formatting
is not guaranteed. They cannot replace V0, count as accepted baselines before
Gate A, or establish engine agreement. Any new prompt/protocol design beyond the
predeclared variants requires the existing human decision process. No such change
or GPU run was performed during this investigation.
