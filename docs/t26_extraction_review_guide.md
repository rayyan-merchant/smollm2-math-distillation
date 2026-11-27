# Gold-blind extraction validation — labeling guide

**Development package ready; no human labels or acceptance claimed.** Independent
confirmation criteria below require both-human approval before confirmation results.

## What reviewers receive

Private sheets are at:
`/Users/syedarijaali/Desktop/tiny math/private-evidence/t26-recovery/development-review-v4-explicit-numeric-v2/`.
Give `reviewer_a.csv` only to reviewer A and `reviewer_b.csv` only to reviewer B,
with this guide. The corrected grammar is `explicit-numeric-v2`; previous packets remain historical.
Neither sheet includes gold, mathematical correctness, engine,
question IDs, algorithm extraction or acceptance category. Do not send old forensic
CSV files: those contain validation gold. The new package is generated from raw
prediction sources with an allowlist; it does not copy gold fields.

There are 139 distinct texts representing all 1,000 audited outputs. Every accepted
and rejected text is included. Exact duplicate texts are reviewed once, with every
occurrence retained in the private coordinator key. This is justified because the
extractor depends only on text. Development metrics apply to the 139 unique texts;
repeated-arm observations are not independent acceptance support. Independent
confirmation does not use this deduplication; it retains one reference output per
independent question and never counts its duplicate replay as a new observation.

Review **without solving the problem or looking at gold**. Judge what the output
explicitly declares, even if that number is mathematically wrong. Do not infer an
answer from intermediate arithmetic, repair the reasoning, choose the last number,
or use external solutions. Reviewers first label separately; do not discuss cases
or see the algorithm's proposed value before sealing the initial sheets.

## Fill every row

Keep `review_id`, `output_sha256` and `raw_output` unchanged. Use UTF-8 CSV and preserve the raw-output column exactly. Fill:

| Field | Values and meaning |
|---|---|
| explicit | yes/no/uncertain: a final numerical answer is explicitly declared (box or clear final/answer statement), rather than merely present in reasoning |
| unambiguous | yes/no/uncertain: one numerical answer is clearly designated |
| conflicting | yes/no/uncertain: incompatible final declarations remain unresolved |
| qualified | yes/no/uncertain: declaration is hedged, conditional, negated, an example or otherwise not asserted as the answer |
| expected_action | accept/reject/uncertain: should a conservative explicit-numeric extractor return a number? |
| declared_answer | If accept, copy only the declared numeric literal (signed integer/decimal/fraction; approved normalization allowed), never calculate a repaired value |
| notes | Explain ambiguities, rejection or unusual normalization; mandatory rationale for adjudication |

Accept requires explicit=yes, unambiguous=yes, conflicting=no, qualified=no and a
complete valid numerical value. Reject placeholders, expressions needing evaluation,
missing answers, code/non-asserted examples, malformed math and genuine conflicts.
An ordinary calculation ending in a number is not by itself a declaration.

Examples (guide only; never added to the model prompt):

- `Final numerical answer: 42` -> accept 42 regardless of mathematical truth.
- `Answer: The tray holds 12 cups.` -> accept 12.
- `Answer: All 15 books take a total of 675 minutes.` -> if the final quantity is
  clearly designated, accept 675; the experimental parser may reject it. That
  disagreement is a possible false negative, not a reason to imitate the parser.
- `Answer: 42 or 43`, `Answer: maybe 42`, or a box negated as wrong -> reject.
- `Answer: 42` followed by `Final answer: 43` -> conflicting, reject.
- `Answer: 1/2` and a repeated equivalent declaration `0.5` -> not a numeric conflict.
- `Answer: answer`, a nonnumeric word, zero-denominator fraction, or malformed box -> reject.
- Unclear intention -> uncertain, explain; never force agreement or guess from gold.

Approved GSM8K normalization strips currency/thousands separators/units and percent
symbols without dividing by 100: 50% means numeric 50 under D4. Numeric equality
in review compares exact parsed values, not text spelling. Mathematical scoring
and its tolerance remain a separate measurement.

## Independent labeling and disagreement resolution

1. Coordinator assigns two distinct humans before any labels are read. They label
   all rows independently, including both extracted and refused outputs.
2. Seal each original sheet with a SHA256 and timestamp. Preserve it unchanged.
3. Run the aggregator. Missing labels, changed IDs/hash, duplicates or incomplete
   coverage fail. Different labels/declared values or uncertainty require adjudication.
4. Discuss only flagged cases after both initial sheets are sealed. Use a third
   independent human when available; otherwise the two humans reach explicit joint
   consensus. Retain the original labels and disagreement count. If consensus cannot
   be reached, leave uncertain: no completed acceptance claim.
5. Fill a separate adjudication CSV with only disputed `review_id` rows and all
   label columns from `adjudication-template.csv`, plus rationale in notes. Do not
   change the two original sheets or supply made-up agent labels.
6. Aggregate again. Keep labels/key/outputs private; commit only anonymous aggregate
   counts, source/criteria/label hashes, review provenance and approval references.

Precision = faithful accepted extractions / all algorithm acceptances. Recall =
faithful accepted extractions / all human-eligible declarations. Accepting the wrong
number counts as FP and also a missed eligible declaration (FN); these are not
four mutually exclusive outcome buckets. An accepted faithfully extracted but
mathematically wrong answer is **not** an extraction FP. Report uncertainty,
disagreement and both accepted/rejected support. Development intervals are descriptive.

## Proposed independent acceptance rule — not yet approved

Use 100 previously unexposed validation questions under the final frozen prompt,
one canonical HF reference output per question, with no repeated independent
confirmation generation if the reference is predeclared reusable.

- Precision point estimate **100%**, Wilson 95% lower bound **>=90%**; at least
  **40 algorithm-accepted** outputs. Thus no false-positive extraction is tolerated.
- Recall point estimate **>=90%**, Wilson 95% lower bound **>=80%**; at least
  **50 human-eligible** outputs.
- **Zero** acceptance of absent, conflicting or qualified declarations.
- All rows independently labeled and disagreements resolved; actual sample,
  frozen grammar/normalizer, criteria, request and receipt bindings verified.

These thresholds prioritize conservative precision while acknowledging that 100
questions may provide only modest accepted-answer support. They do not establish
precision >=99% with high confidence; the interval must be reported. Both humans
may revise this proposal **before** independent confirmation is generated/reviewed.
The JSON counterpart is `extraction-criteria-PROPOSED.json`. Insufficient support
is inconclusive, never an automatic lower threshold or resampling loop. Failure
blocks adoption of the new grammar, not measurement with the unchanged approved
scorer. A fallback or further development/independent confirmation requires its
explicit protocol decision. Never tune the rule on confirmation and call it independent.

CLI (CPU only; fresh output paths). `CPU_PYTHON` and `CPU_IMPORT_PATH` identify the
reviewed dependency environment in the canonical runbook. Save sheets as UTF-8
CSV (a UTF-8 BOM is supported); keep numeric/fraction labels as text and preserve
protected raw-output/hash columns:


```sh
PYTHONPATH="$CPU_IMPORT_PATH" "$CPU_PYTHON" -m tinymath.eval.extraction_review aggregate \
  --packet "$PRIVATE_REVIEW_PACKET" --labels-a "$SEALED_LABELS_A" \
  --labels-b "$SEALED_LABELS_B" --reviewer-a "$HUMAN_A" --reviewer-b "$HUMAN_B" \
  --criteria "$APPROVED_CRITERIA" \
  --out "$PRIVATE_REVIEW_SUMMARY"
# Add --adjudication "$SEALED_ADJUDICATION" only after independent sheets are sealed.
```

The tool never permits production adoption itself. Development scope, absent joint
criteria approval, absent pre-frozen criteria hash, insufficient independent support
or unresolved disagreement cannot supply qualifying H19 evidence. Confirmation
packet preparation also requires its frozen canonical request, bound receipt,
reference-only source and both-human independent-sample approval; not a renamed
development manifest. Exact source hashes are frozen before independent results.

Confirmation now checks the complete frozen scoring dependency manifest and CPU
package versions, exact request/receipt bindings and full reference/replay transcript
before creating any packet. Request and receipt hashes remain in confirmation
provenance and are propagated into the aggregate used by Gate A.
