# Recovery corrections and execution readiness

27 November 2026 · Rija implementation, following independent review `11aac87`.
Architecture agreement is in principle only. No joint decision, active policy,
FREEZE, LAUNCH, blocker transition or Gate A pass is recorded by this package.

| Component | Previous issue / root cause | Correction and regression | Remaining limitation |
|---|---|---|---|
| Confirmation provenance | Preparation checked request/sample/criteria but not the prefrozen scorer dependencies | Requires exact extractor/comparator/analysis/review/native-renderer source manifest, CPU dependency versions, matching receipt bindings and full verified transcript. Request/file/receipt hashes survive into confirmation and its aggregate. Wrong extractor, normalizer, dependency, receipt or mask is rejected before packet creation. | Real approvals and independent labels remain human work. Existing outputs need no regeneration merely for a tool repair when their frozen provenance remains usable. |
| Exact-answer grammar | Prose fallback and standalone-box context missed bounds/hedging/conditions | `explicit-numeric-v2` rejects the seven reported examples, equivalent bounds/inequalities/uncertainty and conflicts; positive signed/decimal/fraction/percent/unit answers retain coverage. Previous module copied byte-for-byte to `experimental_extraction_v1.py`. | Conservative language rules can still miss nuances; development and independent review remain required. No gold input, repair or last-number fallback. |
| Attention masks | Captured metadata was not validated or compared | Collector/transcript/replay require binary one-dimensional masks, actual batch width, input lengths, exact pad counts and left-padding layout; corresponding replay masks must match. All-zero/missing/nonbinary/dimensional/right-padding/count cases fail; valid variable-length left-padding passes. | This fixes acceptance validation; it does not establish that the historical real HF adapter generated bad masks. |
| Pilot harm routing | Only primary C-A harm controlled recommendations | D-B CI upper <0 now yields `SECONDARY_CORRECTNESS_HARM_STOP_FOR_REVIEW`; a negative secondary point estimate also requires review. Original scorer remains primary. The exact [-1,-1] counterexample no longer recommends adoption. | No nonsignificance/noninferiority inference or automatic policy adoption. |
| Governance | Ambiguous D20/D21 staging; outdated converter statement | New exact ten-file `t26_recovery_governance_v2_PROPOSED.patch`; D20 enables T2.10, then D21 enables final qualification. Actual tracked shared converter used. Original patch/receipts remain preserved. | Both leads must approve and adopt through governance PR; live graph and BL-0007 remain intact. |
| Gate A preparation | No operational runner or explicit policy dispatch | Added inactive config, versioned registry, and guarded `scripts/gate_a.py` / `gate_a_v2.py`: bound runtime/transcript, real converter gold/mutations, native prompt/token checks, extraction applicability, current CPU tests, replay and evidence-bound metrics/report. MATH-500 retains symbolic/percentage-aware legacy dispatch. | No passing report is produced today. Final policy activation, selected native goldens, and primary evaluator/final/V6 consumer routing still require approved D20/D21 and normal task authorization before HO-07. |

## Corrected historical development results

| Original 100-question diagnostic | Preserved v1 | Corrected v2 |
|---|---:|---:|
| HF numeric coverage | 55/100 | 54/100 |
| vLLM numeric coverage | 58/100 | 57/100 |
| Matching valid pairs | 50/100 | 49/100 |
| Conditional agreement | 50/54 | 49/53 |
| HF / vLLM mathematical accuracy | 5/100 · 6/100 | 5/100 · 6/100 |
| Original strict agreement | 0/100 | 0/100 |

Across all 1,000 saved outputs, ten acceptances become rejections; no new
acceptances or changed accepted numeric values. This is a development re-score,
not a new GPU run or independent precision/recall estimate. Original evidence and
its 55/58 results remain immutable in their existing receipts and prior source.
Aggregate: `results/runs/t26-corrections-20261127/corrected-grammar-audit.json`.

The final versioned gold-blind packet is private at:
`/Users/syedarijaali/Desktop/tiny math/private-evidence/t26-recovery/development-review-v4-explicit-numeric-v2/`.
It maps **139 distinct texts to all 1,000 occurrences**, with **75 accepted / 64
rejected**. Give each reviewer only their own `reviewer_a.csv` or `reviewer_b.csv`
and `docs/t26_extraction_review_guide.md`. Do not send the coordinator key, old
gold-bearing forensic CSV, algorithm values/decisions or engine identities. Both
sheets have blank labels. Original v2 and intermediate v3 packets are preserved.
Review independently, seal each original sheet, then adjudicate disagreements in
a separate sheet with reasons. Development labels cannot replace confirmation.

## Validation and preservation

Machine-readable test counts, source hashes, preservation checks and commands are
in `results/runs/t26-corrections-20261127/validation.json`. Actual shared-converter
checks pass for **both policies: 500/500 gold correct and 0/500 mutations correct**.
Full CPU suite: **1,016 passed / 14 skipped**, with real-converter acceptance enabled.
Final scorer/evaluator scope: **436 passed / 2 opt-in skips**. Scoped lint/format
checks pass. The 14 full-suite skips are the remaining native/private opt-ins,
not evidence that native tokenizer/runtime acceptance has passed.
The original independent script now stops at its all-zero-mask counterexample
with the required validation error; all four original cases also have dedicated
regressions. Old independent evidence files were not overwritten. The operational
runner's live-readiness guard rejects T2.7 before reading nonexistent run paths;
no report is written. The proposed config is `PROPOSED_NOT_ACTIVE` with null
selections/approvals, and active scorer/prompt/evaluator defaults are unchanged.

The v2 governance patch applies cleanly. Isolated post-images validate **76 tasks,
26 handoffs, 10 gates, 21 decisions, no deadlocks** and generated task documentation.
The scripted BL-0007 scope transition is retained: only after joint D20 adoption,
open a T2.6-only replacement, then close BL-0007 as scope superseded, never as a
passing T2.6. No coordination state was edited or blocker closed here.

## Human approval sequence and parallel work

1. Both leads review the four corrections and their CPU evidence.
2. Jointly approve D20 and the exact v2 governance amendment; adopt through the
   required PR. D21 is not a prerequisite for this pilot.
3. Both attest complete exposure history; add any unrecorded probes before sampling.
4. Two humans independently label the updated development packet.
5. Rayyan/Rija verify installed HF source/accessors, actual model/tokenizer snapshots,
   environment pins and native tokenizer compatibility.
6. Verify actual free quota/accounting and a feasible remaining resource plan.
7. Freeze the pilot source/request/support and exact protocol.
8. Obtain a separate pilot LAUNCH approval.
9. Review pilot results and all 96 outputs for reasoning quality and correctness harm.
10. Jointly record D21 final prompt/scorer selection; freeze grammar/confirmation
    criteria before independent outputs. Record explicit reference reuse approval.
11. Freeze and separately authorize fresh 100-reference + 100-repeat HF qualification;
    require 100/100 exact tokens. Label only references for independent new-grammar
    confirmation; duplicate replays are not independent support. If retaining the
    unchanged scorer, record the no-new-grammar applicability review instead.
12. Complete authorized production consumer integration/selected goldens before the
    step-11 replay freeze wherever possible, then execute all
    operational Gate A criteria and obtain the eligible human signature/tag. Avoid
    execution-affecting changes after replay freeze; incompatible changes require
    fresh qualification. The isolated runner alone does not finish this integration.
13. Merge all required artifacts, publish HO-07 as the producer human, then Rayyan
    verifies bytes and acknowledges. No deferred cross-engine pass is required
    under the jointly adopted graph.

Steps 3–6 can proceed in parallel with governance review and CPU integration
preparation. No real sample selection until inventory attestation; no GPU until
the applicable graph, freeze and separate launch are authorized. Independent
source/environment review, development labeling and ready SFT fixtures can run
in parallel. No final-test data are needed for any of these preparations.

## Commands and compute

From repository root, with actual reviewed interpreter/private paths. Publication
is of code and anonymous manifests only; no data, keys or labels are staged:

```sh
git push origin HEAD:refs/heads/codex/t26-hf-recovery-review
```

After the human decisions and scripted transition, the exact preparation and
separate freeze/LAUNCH commands remain in `docs/t26_canonical_hf_v1_proposed.md`.
The pilot is still **48 questions / 96 generations / four CPU scoring cells**;
replay is **100 reference + 100 repeat**, with no Study 02 or student-vLLM job.
Bindings now include `scoring_versions` and all `SCORING_SOURCES`; regenerate
freezes from the final committed source, never reuse a pre-correction source hash.

```sh
# Only once amended readiness and the actual approved inputs are present:
"$CPU_PYTHON" scripts/coord/check_ready.py T2.10
PYTHONPATH=src "$HF_PYTHON" -m tinymath.eval.hf_prepare --kind pilot \
  --inventory "$APPROVED_EXCLUSIONS" --bindings "$PILOT_BINDINGS" \
  --tokenizer-snapshot "$TOKENIZER_SNAPSHOT" --out "$PRIVATE/pilot-request.json"
# Only after pilot FREEZE and its separate LAUNCH:
PYTHONPATH=src timeout --signal=TERM 3500s "$HF_PYTHON" -m tinymath.eval.canonical_hf \
  --request "$PRIVATE/pilot-request.json" --freeze "$PRIVATE/pilot-freeze.json" \
  --authorization "$PRIVATE/pilot-launch.json" --model-snapshot "$MODEL_SNAPSHOT" \
  --tokenizer-snapshot "$TOKENIZER_SNAPSHOT" --out "$PRIVATE/pilot-run"
# After D21, the final replay uses its own request/freeze/LAUNCH and fresh run path.
# Gate A is CPU analysis, after all amended prerequisites and actual human review:
PYTHONPATH=src "$CPU_PYTHON" scripts/gate_a.py \
  --config configs/eval/canonical_hf_v1.yaml --request "$PRIVATE/replay-request.json" \
  --run "$PRIVATE/replay-run" --tokenizer-snapshot "$TOKENIZER_SNAPSHOT" \
  --extraction-review "$PRIVATE/extraction-acceptance.json" --out "$PRIVATE/gate_a.json"
```

The Gate A interpreter must support the reviewed native tokenizer and pinned CPU
scoring dependencies. The local temporary import path is not a portable environment.
Provider submission remains the separately authorized private human workflow.

Reservations remain **4h03m20s recovery**, **12h10m including baselines**, as caps
under provisional multiplier2; actual charges and availability remain unconfirmed.
Use the required pilot's observed time to refine the remaining forecast. No extra
timing study, silent cap change, quota refresh assumption or paid resource launch.

Shortest remaining path: **review/publish corrections → joint D20 → pilot → D21 →
fresh HF qualification + applicable independent extraction acceptance → authorized
operational integration/Gate A → HO-07**. This package does not authorize any of
those human-only actions or claim that original T2.6 passed.
