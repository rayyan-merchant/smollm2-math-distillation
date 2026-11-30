# Teacher pilot acceptance and D7/D18 review

Ready to review the actual completed pilot; no result or decision is invented
here. Keep main at the active teacher source until the owner confirms the pilot
and local exporter have settled. No optional run or additional paid request is
needed to prepare this review.

## Evidence to receive and check once

Use Rayyan's existing exporter and previously verified 1,000-candidate manifest
and 250 count receipts. Do not recount inputs, rerun successful generations or
re-audit unchanged inputs. Verify the final ledger/export binding, zero unresolved
in-flight liability, request and response provenance, first-candidate inclusion,
cost reconciliation and output/report hashes. Preserve failed, refused,+incomplete and unknown outcomes separately; no automatic retry or silent loss.

Review the actual settled total and peak liability against the $0.58 combined
scope, unique successful candidates/response IDs, and import/resume accounting.
Count the capability candidate once within the 1,000. Examine measured service
throughput at the actual concurrency and account limits; do not substitute
projected or provider-advertised throughput for the observed run.

The report must distinguish local mathematical correctness, format failure,
truncation, refusal/incomplete status, ordered pass@k, completion lengths under
the pinned **student** tokenizer/native end-of-turn, duplication and filtering
counts. Provider usage tokens remain separate from student training-token
budgets. Human reasoning quality remains an applicable human review, not an
automatic consequence of answer correctness or AI-assisted labels.

## D7: completion cap

DECISIONS.md leaves D7 TBD: choose a percentile of the actual teacher pilot
student-completion distribution, well under 512 tokens. Its working default is
400 student tokens, not an adopted final value. Present the actual distribution,
candidate cap options and their retained/dropped counts and tokens; apply the
chosen rule consistently across pools. Do not choose a cap from model validation
scores or silently drop incomplete/long records. Both humans decide at Gate C.

## D18: N and generated candidates per problem

Use actual settled cost, active-request liability, observed throughput and time
remaining to project the complete chain. Prefer all 6,973 training problems with
k=2 if conservative cost/time fits. k=3 requires explicit pilot-based
justification; otherwise reduce N deterministically, never below 2,000 without
the prescribed joint decision. D10 still caps training use at two candidates per
problem. Do not equate a hosted API seed with backend determinism.

Bind the full manifest to the deterministic original prefix/order and reuse all
eligible overlapping successful pilot candidates without score-based selection.
Subtract only exact matched successes from projected new paid generations;
failed/incomplete/unknown overlap needs the existing reviewed reconciliation
path, not an automatic replacement request. Count historical costs once and new
liability separately. Preserve the D14 target 2%/hard maximum 5% raw-versus-verified
student completion-token matching and D16 whole-chain spending/reserve limits.

Deliver one concise table of actual pilot metrics, candidate D7 effects and N/k
cost/time options, then request the joint D7/D18 decisions and normal Gate C/full
stage authorization. The approved pilot does not authorize full generation.
