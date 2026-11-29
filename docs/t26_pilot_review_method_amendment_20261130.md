# T2.10 review-method replacement — 30 November 2026

Status: user authorized this specific replacement after endorsing both supplied
AI-assisted label files. The exact governance diff is prepared for the required
human commit / both-lead PR workflow. It is not yet adopted on main.

## Replacement and narrow scope

For run `t26-hf-pilot-20261129-01`, replace the requirement that two humans
independently review all 96 outputs with **the jointly accepted AI-assisted
reasoning/answer-consistency review**. Name the method
`jointly-accepted-ai-assisted-development-review-v1`.

The user relayed acceptance on behalf of Rayyan and Rija, then explicitly asked
to replace the independent-review requirement with this method. Record that
acceptance as endorsement of the submitted labels. Do not assert that either
human personally inspected every output, that the labels were independently
produced, or that either human made an attestation not present in the record.
Original reviewer statements explicitly describe AI-assisted DRAFT preparation;
preserve them and store the endorsement/replacement authorization separately.

## Evidence and limits

Both submissions contain all 96 expected unique IDs and the matching run,
prediction and blinded-review HTML hashes, with valid complete label fields.
Their labels, notes and findings are identical. They therefore provide one
correlated AI-assisted assessment endorsed by both leads, not two independent
human measurements or independent confirmation of extraction performance.
Source hashes, exact user statements and checked counts are recorded in
`results/runs/t26-pilot-review-method-request-20261130.json`; private original
files and the intake audit remain immutable outside Git.

This is a **post-results protocol amendment**, made after generation, scoring and
label inspection. Do not describe the revised review method as preregistered.
The lower independence of the evidence must be disclosed in D21 and later reports.
No acceptance threshold is silently relaxed elsewhere and no labels are altered.

## Effect after formal adoption

The accepted AI-assisted submissions then satisfy this run's review-method
requirement. Do not ask the leads to repeat independent labeling as a condition
of this run's T2.10 review. Retain all adverse findings and the frozen analysis
outcome `QUALITY_OR_CORRECTNESS_REVIEW_REQUIRED`. Review endorsement does not
turn poor reasoning into good reasoning or automatically authorize a prompt.

D21 remains TBD and requires a separate explicit prompt/scorer choice acknowledging
quality concerns, the secondary-scoring decline and statistical uncertainty.
The original scorer remains primary and V3 descriptive only. T2.10 completion
still uses the official readiness/finish/task scripts after the amended review
requirement is effective and all other acceptance evidence is checked.

H19's independent validation of any newly adopted extraction grammar, canonical
HF replay, Gate A, test protection, teacher/training dependencies and HO-07 are
unaffected. There is no production V3 adoption, new prompt search, further
extractor development, GPU launch, blocker closure or handoff publication here.
The original frozen protocol, requests, authorizations, predictions and analyses
remain unchanged; this dated addendum records the later exception openly.

## Human governance integration

`CLAUDE.md` section 5 says governance files are changed only by humans through a
PR approved by both active leads. The prepared patch changes only `TASKS.md` and
the change log in `DECISIONS.md`. It does not alter the task graph, gate or handoff
registry, D20's original approval record, or D21's TBD row. No additional edits to
`tasks.yaml`, `CLAUDE.md`, `COORDINATION.md` or lead instructions are needed for
this run-specific exception.

After review, from this repository root:

```sh
git apply --check docs/t26_pilot_review_method_governance_PROPOSED.patch
git apply docs/t26_pilot_review_method_governance_PROPOSED.patch
/Library/Frameworks/Python.framework/Versions/3.12/bin/python3 scripts/coord/render_tasks.py --check
/Library/Frameworks/Python.framework/Versions/3.12/bin/python3 scripts/coord/validate.py
git diff -- DECISIONS.md TASKS.md
git add DECISIONS.md TASKS.md
PATH=/Library/Frameworks/Python.framework/Versions/3.12/bin:$PATH \
TINYMATH_ALLOW_GOVERNANCE=1 git commit -m "T2.10: adopt jointly accepted AI-assisted pilot review"
```

Publish the review branch and obtain genuine named approvals on the final PR
commit under the existing process before merging. Empty GitHub checks do not
substitute for local checks. The user has authorized the method replacement;
this document does not fabricate final-patch GitHub reviews. After merge, verify
main and use the official task scripts for any eligible completion. Keep D21 TBD.
