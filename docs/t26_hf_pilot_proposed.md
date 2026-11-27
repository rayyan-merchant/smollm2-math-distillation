# HF-only paired development pilot — amendment proposal

**Not a registered/frozen/launched study.** Preserve both earlier two-engine drafts.
No real IDs have been selected. This amendment requires joint approval under D20,
complete exclusions, source/runtime review, FREEZE and a separate LAUNCH.

The single candidate exactly matches revision 3 (verified by bytes/hash):

```text
Solve the following math problem step by step.

Show your calculations clearly.

Write your final numerical answer on a separate line starting with "The final answer is", followed by the number you calculated.

Problem: {question}
```

Control is the existing zero-shot boxed-placeholder prompt. No fixed numeric
example, few-shot additions, LaTeX placeholder in the candidate, constrained
output, retries, repairs or new candidate search. This is a user-template study,
not system-B adoption. Native default system A stays fixed under D3/D19.

## Design and isolation

48 validation questions never previously generated/probed or used for prompt
selection, after complete hash-bound exclusions and both-human completeness
attestation. Sort eligible IDs, `random.Random(20261126).sample(...,48)`, preserve
returned order. Stop for a human decision if inventory or eligible support fails.

One pinned HF model/tokenizer, one initialization, batch 4; 12 paired blocks.
Even zero-based blocks run control then candidate; odd run candidate then control.
The same four IDs occupy the same positions in both calls. Reset shared seeds to
0 before construction and each batch. No process restarts, extra warmups,
extra generations or vLLM session. Exactly 24 batch calls, **96 generations**,
maximum **49,152 generated tokens**. Actual GPU/model/precision/attention/cache/
stack/decoding are fixed to the canonical proposal and observed, not inferred.
These explicit settings differ from the old auto-default study, so its replay
result cannot qualify this configuration.

Score each saved output twice locally, without gold in inference:

| Cell | Prompt | Extraction policy |
|---|---|---|
| A | Original | Original approved scorer (primary) |
| B | Original | Frozen experimental grammar (secondary) |
| C | Revision 3 | Original approved scorer (primary) |
| D | Revision 3 | Frozen experimental grammar (secondary) |

For validity and mathematical correctness, report paired C-A (prompt effect under
original scorer), D-B, B-A, D-C and interaction `(D-C)-(B-A)`. All use the same 48
question pairs; no unpaired denominators or regenerated outputs. Accuracy uses
the unchanged mathematical comparator after each explicitly named extraction.
Report Wilson coverage/accuracy intervals and paired percentile bootstrap 95%
(10,000 resamples, seed 0). The interaction bootstrap resamples questions jointly,
retaining all four cells. These are development descriptions, not independent
acceptance or a family of new confirmatory hypothesis tests.

Report strict numeric format failure separately from legacy marker failure;
truncation; mean/median/p95/min/max tokens and paired token/truncation differences;
placeholder copying; repeated lines; identical output concentration; distinct
numeric values. Automated flags are screens, not proof of good reasoning.
Two humans independently review reasoning/answer consistency for all 96 outputs,
blinded to prompt identity where possible, before joint selection. Do not show
gold to extraction reviewers; any separate mathematical review must stay separate.

## Proposed predeclared selection and safeguards

1. Invalid/incomplete sample, schedule, hashes, actual token/settings or hardware
   receipts -> INVALID; preserve partial evidence, no automatic retry.
2. Primary C-A correctness CI upper bound <0 -> harm stop for joint review.
   Secondary D-B correctness CI upper bound <0 -> explicit secondary harm stop;
   a negative secondary point estimate also requires review. Neither can produce
   an unqualified candidate-adoption recommendation.
3. Negative primary correctness point estimate, constant-answer concentration or
   repetition flags -> review required, no automatic adoption. Report secondary
   scorer/prompt correctness losses to the same review; they do not disappear
   because primary formatting improved.
4. Human reasoning-quality review must be complete and accepted by both leads.
5. Candidate is eligible for joint adoption review only when original-scorer
   validity difference C-A has CI lower bound >0, no previous stop applies and
   primary correctness point estimate is nonnegative. Otherwise retain the
   original prompt as the predeclared default; no further candidate search.
6. Any inconclusive or overlapping correctness interval is **not** proof of
   noninferiority. The humans must explicitly acknowledge remaining uncertainty.
   Experimental-scoring gains alone do not select the prompt or adopt that grammar.

There is **no 47/48 cross-engine screen**, no required 48/48 candidate validity,
no minimum math accuracy for Gate A, and no automatic formal pass. A retained
original prompt with poor output compliance remains a measurable weak baseline
under the proposed architecture. New grammar adoption separately requires H19.
If humans want a different selection rule, approve it before outputs; not afterward.

## Preparation and analysis status

CPU-tested code implements schedule, strict packets, seeded call counts, actual
input/output token checks, EOS/count checks, resolved-setting capture/forwarding,
failure preservation, all four scoring cells/contrasts, harm and quality routing,
and sample selection refusal without complete exclusions. Synthetic adapter tests
exercise actual orchestration with fake HF/Torch objects, not real T4 compatibility.

Pending: complete-inventory attestation; real snapshot/native tokenizer and installed
source verification; final source/config review; all human approvals; fresh frozen
request; actual GPU evidence and reasoning review. `hf_recovery` reports only
review recommendations and always keeps production adoption/Gate A false.

Resource cap proposal: one 3,500-second worker including setup/capture under an
outer timeout, plus the 3,500-second canonical replay session. No Study02/vLLM
reservation. See compute JSON and canonical runbook for projections, accounting
uncertainty and required whole-chain resource review before launch.
