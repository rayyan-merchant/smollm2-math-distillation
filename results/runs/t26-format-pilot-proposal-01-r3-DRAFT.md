# T2.6 format pilot, revision 3 — proposal for both leads

Owner: Rija. Date: 26 November 2026. **DRAFT: not frozen or approved for GPU launch.**
The machine-readable companion is `t26-format-pilot-plan-01-r3-DRAFT.json`.
Revision 2 remains intact. This revision proposes replacing its boxed candidate
with the user's simpler natural-language candidate. No approved protocol is silently changed.

```
Solve the following math problem step by step.

Show your calculations clearly.

Write your final numerical answer on a separate line starting with "The final answer is", followed by the number you calculated.

Problem: {question}
```

Keep the native default system, zero-shot control, pinned student/tokenizer,
fp16, seed 0, greedy decoding, 512-token cap and EOS-only stopping. Use the
unchanged approved scorer for primary pilot metrics. The experimental extractor
is a separately named exploratory re-score, never substituted into pilot readiness.

Retain revision 2's 48 validation questions, complete prior-exposure exclusions,
seeded selection algorithm, twelve paired four-question blocks, alternating
control/candidate call order, serial HF then vLLM, and all 96 candidate outputs
reviewed by Rija plus an independent teammate. **No actual IDs selected here.**
Freeze the complete exclusion inventory before selection; stop if fewer than
48 eligible questions remain. Do not replace them with train or test questions.

Retain the three clarified guards: stop for human review if either paired
candidate-minus-control correctness CI has upper bound below zero; exclude
cross-engine counts from readiness if actual GPU models differ or deviate from
Tesla T4; reserve both pilot and formal-run quota before launch. Zero on the
correctness CI boundary is inconclusive, not evidence of harmlessness.
Retain the remaining revision 2 outcome order and 47/48 descriptive readiness
criterion. Readiness means candidate for review, never a formal 97/100 pass.

Completed CPU helpers: synthetic sample/exclusion checks, paired schedule,
native-renderer helper with synthetic tokenizer checks, aligned unchanged-scorer
analysis, paired bootstrap intervals, hardware and quality review guards, quota
arithmetic, and no-import installed-source hashing. `format_pilot --fixture-out`
creates explicitly synthetic evidence. It is **not a real worker or a launch CLI**.
Provenance, receipt binding, actual tokenizer verification, a reviewed frozen
worker and complete exposure inventory remain required before execution.

The provisional reservation is 14,600 seconds for this pilot plus 7,600 for the
formal rerun: 22,200 seconds, exceeding six hours by 600 seconds. These are caps,
not runtime estimates. Confirm actual provider accounting and reviewed formal
settings; do not cut support or switch hardware silently. Study 02 stays source/CPU
review and has no joint launch authorization.

Both active humans must approve the exact diagnostic prompt/protocol exception.
Then review source and CPU evidence, finish the real-worker/provenance checks,
freeze exact artifacts, and request a separate LAUNCH. This file changes no
prompt registry, golden prompts, task state, blocker, gate, handoff or decision.
