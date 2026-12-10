# Public-tree validation

The approved cleanup was tested in a new Git clone with no private datasets,
model weights, credentials or reviewer sheets copied into it.

Executed checks:

- 371 tests passed for solver orchestration, demo helpers, calculator, verifier,
  statistics, report generation and held-out access guards.
- Three cases were deselected: two Windows symlink-privilege tests and the
  synthetic training smoke test, because release work excludes training.
- The full suite was started and interrupted before completion. It is not
  reported as passed.
- The public README aggregate-number audit passed.
- The Streamlit app started with zero exceptions, exposed all four tabs, and
  populated its example input successfully.
- The wheel built and installed into a fresh Python 3.11 environment.
  Dependency consistency checks passed.
- Changed Python files passed scoped Ruff checks. Repository-wide Ruff found
  40 pre-existing findings, including frozen-source formatting. These were
  left unchanged under the freeze-preservation requirement.
- The final index has no environment key file, checkpoint weights, execution
  logs, final-prediction JSONL, or private error-review CSV.
- Local Markdown link targets were checked.
- The frozen manifest, canonical final evaluator, canonical adapter, solver
  loop and verifier source bytes were preserved.
- Original freeze, replacement freeze and v1.0-submission tag targets were
  preserved. The existing GitHub release and assets were untouched.

These checks validate the cleaned public application and its aggregate reports.
They do not certify every historical research artifact in Git history. The
automated history pattern scan found no common credential matches in the
locally reachable objects. Historical source archives remain available under
the preserved tags and prior commits.

The existing release notes are obsolete. Prepared replacement notes are in
release-notes.md, pending the authors' version and publication decision.
The final university report, project license and independent human error
labels remain author deliverables. The unchanged historical guarded
reproduction tools require their original private inputs and approval records.
