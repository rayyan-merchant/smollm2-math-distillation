# PR41 conflict-resolution aid

Prepared for Rija, the owning lead. No active checkout, branch, index, lead, or commit was changed.

Exact reviewed PR41: d79f2f9f5399a988eba1eca7f79e5ede0bee06f8
Exact current main: d3eb38f3d25f08e5b11d9394bc0b09f71f3b8d0b
Merge base: e74774d0fa8a364cd3e27e13cac77fd51a345d08

`resolved/tests/test_stats.py` retains main's error-analysis imports and tests followed by PR41 reporting fixtures/tests. Main's `module` alias remains error_sample; reporting imports remain local. AST inspection found no duplicate top-level functions/classes. No tests were renamed or removed.

`resolved/progress/rija.md` retains the common historical log, PR41's Nov29 T5.3 entry, then every current-main addition. Historical statements are preserved as historical entries.

The portable `conflict-resolution.patch` transforms the two ORIGINAL PR41 files into these resolved files. Its application was checked against isolated exact PR41 copies. It is not a patch against main or against conflict-marker files.

Owner workflow: update the PR41 branch against the exact main above using the normal merge/rebase workflow. At these two conflicts, use the supplied resolved file bytes; review every other automatically merged file and the resulting diff. Stage/commit as Rija through normal hooks and update the existing PR. If either head differs, compare again before applying these files. Do not use this aid to overwrite newer work.

Checks: isolated combined tests/test_stats.py with current-main src plus unchanged PR41 tables/figures: 123 passed, 1 skipped (matplotlib unavailable), 2 deselected (Windows symlink-creation privilege absent). All fixtures synthetic. No real result/data/model/GPU/API access. The isolated test export is not a full merged checkout or full-suite result.

Exact SHA256 values for input and resolved files and patch are in resolution-hashes.json. Only the two conflict files belong in this resolution; source reporting implementations remain unchanged. The cache tree and this aid are local review material.
