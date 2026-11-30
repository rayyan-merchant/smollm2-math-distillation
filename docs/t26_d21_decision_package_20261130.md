# D21 decision package — existing HF pilot only

**Proposal, not a recorded decision or launch request.** D21 remains TBD. The
user chose to continue the AI-assisted review-method replacement. PR48 merged its
proposal, but the actual review-method TASKS/DECISIONS patch is still unapplied.
That patch's SHA256 is
`1d92f71f792993922895e1e443e532539df585a68c2889f485dd5d2a7bde5807`.
The independently approved/adopted PR47 deadline amendment does not apply it.

## Proposed choice

Adopt the existing revision3 candidate as the shared zero-shot user prompt and
retain unchanged **legacy-v1** as the production scorer. Default system A stays
fixed; V3 remains a descriptive secondary policy only. There is no new prompt,
scorer or search. Candidate template SHA256:
`479478b49fa73b888c035cf8cbba08acf331efff3c35e2da17ca7945ed7890a8`.

```text
Solve the following math problem step by step.

Show your calculations clearly.

Write your final numerical answer on a separate line starting with "The final answer is", followed by the number you calculated.

Problem: {question}
```

The predeclared fallback remains the original zero-shot prompt plus legacy-v1.
Neither option has been selected by the agent. Source/scorer/config changes must
be committed and reviewed before fresh canonical qualification.

## Existing evidence and safeguards

| Saved pilot condition | Valid numeric answers | Correct under that scorer |
|---|---:|---:|
| Original + primary legacy-v1 | 0/48 | 0/48 |
| Revision3 + primary legacy-v1 | 38/48 | 6/48 |
| Original + descriptive V3 | 32/48 | 3/48 |
| Revision3 + descriptive V3 | 16/48 | 0/48 |

Primary paired coverage gain:79.17percentage points, bootstrap95% interval
[66.67,89.58]. Primary correctness gain:12.5points,[4.17,22.92]. Descriptive V3
correctness difference:-6.25points,[-14.58,0]. These are development descriptions;
a noninferiority claim is not established. The negative secondary point estimate
and repetition flags trigger review, not automatic adoption. The frozen outcome
remains QUALITY_OR_CORRECTNESS_REVIEW_REQUIRED.

The endorsed AI-assisted assessment flags quality concerns in46/48 original and
47/48 candidate outputs. It calls2 original and1 candidate responses coherent;
12 candidate responses have unclear reasoning (including answer-only outputs).
Repetition impairing quality is flagged9/48 original and6/48 candidate. These
qualitative labels are correlated AI-assisted assessments, not validated new
accuracy estimates or independent human agreement. Preserve them, their original
DRAFT provenance and both-lead endorsement. No draft statement is rewritten as a
claim of personal independent inspection. There are no label disagreements to
adjudicate between the identical submissions.

Choosing the candidate therefore requires explicit joint acceptance that better
primary measurability does not establish good reasoning or mathematical
noninferiority. Choosing the original is the conservative predeclared fallback.
A weak model remains measurable; no mathematical accuracy threshold is added to
Gate A. No further extractor development or historical extraction study is proposed.

## Concrete next actions and ownership

1. Complete formal adoption of the run-specific AI-assisted review replacement;
   finish T2.10 through its official script only after all acceptance checks pass.
2. Both leads explicitly choose candidate+legacy-v1 or control+legacy-v1, record
   D21 through the human governance workflow and preserve the above limitations.
3. Rija aligns shared renderer/config/goldens and evaluator consumers. Rayyan
   aligns teacher messages, training rendering and any affected pool/token receipts
   using the accepted HO07 policy; existing locked data are not rewritten.
4. T2.11 controller transport currently refuses replay requests: its boundary,
   receipt task and official checks are hardcoded to T2.10/pilot. This is a concrete
   implementation-review prerequisite. Extend it with T2.11 readiness/HO04+HO06
   verification, preserving all source/data/authorization safeguards. No new
   architecture investigation is required. Bind accepted source before FREEZE.
5. T6.2's current C3 says exactly one boxed answer. If the natural-language prompt
   is adopted, explicitly align this consumer with the unchanged approved scorer
   policy during D21 integration; the CPU verifier prep preserves current C3.
   Existing greedy-only generation adapter also cannot supply D12 sampling;
   the fixture loop uses an injected interface until genuine integration.
6. Include all48 pilot IDs in subsequent exposure exclusions. Fresh100-question
   reference plus identical replay needs predeclared support, native bindings,
   separate FREEZE and LAUNCH. No historical replay or pilot auto-qualification.
7. With unchanged legacy-v1, H19 records the genuine no-new-grammar applicability
   and bound regression evidence; do not demand new V3 confirmation labels.
   Controlled shared-converter check now passes500/500 gold and0/500 mutations.
8. Run operational T2.7/Gate A, verify/sign/tag under the human workflow, then
   publish HO07 and have Rayyan verify/ack. T2.8's full validation baselines and
   D19 follow. No test dataset or final evaluation is accessed in this package.

## Compute planning from the actual pilot

Measured worker (model construction/capture/generation):330.926s;
bootstrap+worker:345.727s; actual account quota delta:351.470s.
These are distinct measurements. At the pilot's average,200 formal generations
project to732.2s
account time; the four500-question baseline variants project to
7322.3s.
Combined planning estimate:
8054.5s
(about2h14m). This is not a measured completion time or quota guarantee.

Unchanged five-session4100s provider caps imply20500s provider reservation;
conservative2x charging planning implies41000s quota. Neither is a new approved
reservation or execution envelope. Baselines with longer completions/five-shot
prefixes may exceed a3500s worker; checkpointed/chunked execution must be reviewed
before launch without reducing500-question support. No optional vLLM/Study02 job
or independent extraction-confirmation generation is budgeted. Compatible reference
reuse is optional only when explicitly predeclared and source/order/batch-bound;
it is not assumed in the conservative estimates.

Machine evidence and complete intervals:
`results/runs/t26-d21-decision-and-compute-package-20261130.json` and the original
pilot run record. This document does not change D21, grant a launch or publish HO07.
