# H17h and data-acceptance handoff

No main/source, threshold, split, scorer or human decision is changed by this
handoff. H17h remains a human task owned by Rayyan with Rija supporting review.
Private question text, solutions and review packets are not committed here.

## Completed data processing and transfer

- Human: unchanged transferred processing script, pinned input and accepted
  scorer ran successfully on macOS CPU. All 6,973 records verified correct;
  input, producer manifest, script and scorer hashes matched before/after.
- Private human results: dataset `tinymath-research/tinymath-data`, revision
  `747880b4719c9a8547a1eb67a609a3506714d418`, folder
  `transfers/rija-human-verification-results-20261201/`.
- Human row-level output: `output/records.jsonl`, SHA256
  `9ce42dd84958f4457e51c4853d6f4e7b72512e8eca5cd7a7f1dc9497d50e3b90`.
- OMI-2: recovered the original ingestion-worktree export, rather than
  reconstructing or resampling it. Exact SHA256
  `c7a4cbbf37b0d626e9744c984922a80c03d193330250b96183e8cb7f435d3031`;
  13,776 candidates across 6,930 training questions. The unchanged CPU pipeline
  marked 13,760 correct and 16 incorrect, retaining all rows with their flags.
  Producer input, manifest and scorer hashes remained unchanged.
- Private OMI-2 recovery/results: same dataset, revision
  `98bb303374fbee713dc8a41ce32b223d82fc4019`, folder
  `transfers/rija-omi2-recovery-20261201/`.
- Both transfers include exact-hash manifests; all uploaded files were downloaded
  back at their pinned revisions and hash-verified. Rayyan was sent direct links
  and asked to stop duplicate reconstruction after verifying the original export.

Aggregate evidence: `results/runs/human-macos-verification-20261201.json` and
`results/runs/omi2-recovery-verification-20261201.json`. Outputs are intermediate
verification artifacts, not accepted/frozen pools. Retain decontamination,
hygiene, consistency, balance, token matching, human audits and normal gate/task
requirements. No filtering threshold or candidate-selection rule was changed.

## H17h: exact remaining review input

The accepted T3.4 source queue has SHA256
`830e3c07abce732e1b52a4f8b8449cf7463362ac7d6dc4020306622eec575ec4`.
Its 104 unresolved test pairs affect 89 training records. The previously approved
40 validation decisions are preserved: 24 KEEP and 16 REMOVE. The existing
derived result is 6,868 retained and 105 excluded records; six validation KEEP
records still have unresolved test flags and cannot be reinstated automatically.
These are the existing recorded counts, not a newly regenerated pool.

The local ingestion-worktree queue is an older artifact: SHA256
`7f05dc8ba2972ab7c0d19d448f2d675dd800631baffe7efd164dba1010f49608`,
107 test pairs and 43 validation pairs. It does not match the approved run and
must not substitute for the 104-pair review packet. LF/CRLF normalization does
not produce the required source hash. Its original bytes remain untouched.

Requested from Rayyan: the minimal approved question-only projection for those
104 pairs, containing `pool_id`, `heldout_id`, `training_question`,
`heldout_question`, and the source queue hash. No gold, answers, solutions or
private parameterized templates. Automatic approval review rejected retrieval
of the broader private queue; a minimal authorized projection is the safe route.
No held-out gold or evaluator was opened to prepare this handoff.

## Human review procedure under existing rules

1. Verify the projection's source binding, exact 104 distinct pairs and 89
   training IDs before creating review sheets. Reject an older or incomplete
   queue; do not regenerate embeddings to replace the missing artifact.
2. Each lead records a genuine KEEP/REMOVE decision and a question-based reason in a
   private sheet. Model recommendations are not human labels. Do not use model
   accuracy, held-out answers or mathematical answer repair to decide overlap.
3. Resolve disagreements explicitly with both humans. Preserve original sheets,
   decisions and reasons. Retain the approved validation decisions unchanged.
4. Produce the existing supported `pool_id,heldout_id,decision` CSV only after
   genuine agreement. D8 auto-removals cannot be reversed. A training record can
   be retained only if every applicable review flag is approved KEEP; any
   unresolved or REMOVE flag keeps it excluded.
5. Apply only through the existing accepted processing path with before/after
   hashes and an independent membership/count check. Keep the original T3.4
   outputs and the derived artifacts separate. Complete H17h/pool acceptance only
   through its normal human workflow and producer prerequisites.

Until that review occurs, preserve conservative exclusion of all unresolved
flags. This is policy exclusion, not a fabricated human REMOVE decision. No
review sheet has been filled, H17h has not been marked complete, and no accepted
training pool has been published by this work.
