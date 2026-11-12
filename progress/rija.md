# progress log: rija

Append only your own entries (one per task step). Format:

## <date> T<id> <state>
- Files: ...
- Commands run: ...
- Tests: <passed/failed counts>
- Open questions / next step: ...

## 2026-11-12 T0.4 partial (implementation verified; peer review next)
- Rija explicitly approved acknowledging HO-01 and HO-02. Both verified against
  their published hashes, and acknowledgements plus task start were pushed to
  main in eb3d7f6. Lead identity and the ownership hook are configured for Rija.
- Files: `src/tinymath/data/loaders.py`, `tests/test_no_test_access.py`,
  `docs/loaders.md`; implementation branch `rija/T0.4-loaders`.
- Implemented six local split readers, the two-part test-answer lock before I/O,
  immutable source-revision validation, strict question-only decontamination
  exports, and source guards against direct test access and agent data imports.
- Revision integration exercises the real local loader and confirms missing or
  mutable pins fail before export access; the configured SHA reaches its reader
  explicitly. This is not a Hub download test. Upstream downloaders still need
  their own explicit `revision=` handling and artifact provenance review.
- Tests: `python3.12 -m pytest tests/test_no_test_access.py -q -p no:cacheprovider`
  passed 68; `python3.12 -m pytest tests envs/test_revisions.py -q -p no:cacheprovider`
  passed all 156, including live coordination simulations (210.85 seconds).
  Ruff 0.17.4 passed `src tests envs` and `scripts/pin_revisions.py`. Graph
  validation, generated task documentation and ownership checks passed.
- Bytecode was routed outside handoff directories. No real datasets, benchmark
  answers, model weights, GPU jobs or paid resources were accessed. Published
  utility/environment artifacts were preserved.
- Next: another lead reviews and merges the implementation. Rija then pulls main,
  checks finish-readiness, marks T0.4 done with merge/check evidence, and creates
  the HO-03 draft through the coordination scripts. Publication remains a human
  action. BL-0001 remains open pending review/confirmation; Rayyan must also
  review revision pins and complete T1.1 before HO-04.
- Integration contract: normalized MATH-500 export at `data/raw/math500.jsonl`;
  HO-09 question-only ids prefixed `param_dev_` / `param_test_`. These conventions
  are documented for the upcoming producer implementations, not claimed as
  verified against nonexistent upstream exports.
