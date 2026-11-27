# Gate A v2 — canonical HF harness acceptance (proposal)

**Not effective until jointly approved D20/D21 and implementation.** Preserve the
old failing Gate A prerequisite result. Proposed operational protocol is versioned
HF-v1; no silent changes to old reports, prompts, scorer or task acceptance.

| Check | Required evidence / acceptance |
|---|---|
| 1 Scorer tests | Comprehensive numeric/normalization/regression/adversarial tests; version/source hash bound to report. No expression execution, gold-dependent extraction or last-number fallback. |
| 2 Converted validation gold | All 500 converted validation gold solutions score correct under the selected production policy. Re-run after integration; identify converter/version. No test data. |
| 3 Digit mutations | All 500 predeclared digit-mutated validation answers score incorrect. No convenient subset or mutation-rule tuning after outputs. |
| 4 Invalid rejection | Empty/missing, nonnumeric placeholders, code, malformed/ambiguous/conflicting declarations rejected under accepted grammar; independent human check for a newly adopted grammar. |
| 5 Prompt/tokenization | Exact versioned user/system text, fixed D5 examples and native template hash; rendered goldens and actual native input-token equality. No extra BOS, silent truncation or unreviewed demonstration. |
| 6 Model/tokenizer | Student unchanged; exact HF revision, every loaded safetensors/config and tokenizer file hash, source snapshot/revision receipt, actual model class/precision. |
| 7 Test access | Existing test-lock/agent isolation checks pass. No final/test evaluation or gold in generation packets. |
| 8 Fixed HF replay | Fresh final-config reference/replay, 100 identical raw generated-token sequences out of 100; actual IDs/order/batches/masks/settings match, receipt bindings verify. No historical auto-qualification. |
| 9 End-to-end metrics | Synthetic injected runs and real 100-reference scoring locally align IDs, preserve raw outputs, calculate counts/denominators/CIs correctly, and bind predictions to summaries. Re-score with no inference regeneration. |
| 10 Provenance | Clean source commit, source/request/protocol/sample/exclusions/criteria/model/tokenizer/stack hashes, observed per-call decoding/processors/stops/cache, actual GPU/driver/CUDA, times/token counts/failures and quota accounting. Missing required capture means incomplete, not guessed defaults. |
| 11 New grammar human validation | Two independent gold-blind label sets on genuinely independent confirmation, adjudication, preapproved precision/recall/support/unsafe criteria, hashes and approval references. Development evidence alone is insufficient. If the old grammar is retained, humans record no-new-grammar applicability and unchanged regression evidence; no invented labels. |

**No minimum mathematical accuracy or model-format compliance is required for
harness validity.** Report numeric coverage, accuracy/Wilson interval, strict numeric
format failure, legacy marker failure (separately named), truncation and output
lengths. A perfectly repeatable weak/invalid-answer model remains measurable.
Numeric replay is separately reported; missing/missing never counts as a valid
numeric match, but does not invalidate otherwise exact fixed-condition token replay.

Replay uses exactly equal recorded sequences including terminal EOS, not a
last-number comparison or retokenized text. All 100 pairs remain in the denominator.
Required actual setting differences invalidate the replay comparison. Extra arms,
changed batch/order, source, hardware or precision require reviewed requalification.

Gate report must include protocol/config/scorer/prompt identifiers/hashes, every
check result and evidence path/hash, status of human grammar review, actual
reference/replay count, independent source sample ID binding, applicable reused
evidence and its preapproval. Schema/receipt validation must precede a `passed`
value. New worker/analysis code always returns `gate_a_passed: false` until the
operational runner performs the complete suite; it cannot sign a gate.

The proposed graph is T2.10 -> D21 -> T2.11 -> H19 -> T2.7 -> GATE_A -> HO-07.
T2.6 remains separate, failed/deferred at 97/100 substitution qualification. BL-0007's
old direct scope needs the authorized script transition described in the decision
proposal. It remains blocking today. The current signature rule is unchanged:
one eligible human personally verifies/signs; the required tag and normal HO-07
publication/consumer acknowledgement still apply.
