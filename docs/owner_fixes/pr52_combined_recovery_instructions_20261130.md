# Combined PR52 recovery integration aid

Owner Rija applies through normal review after governance adoption and branch rebase. No active checkout/lead/index/commit changed.

Baseline: main d3eb38f3d25f08e5b11d9394bc0b09f71f3b8d0b plus PR52 e23a408d3da05791c9634cd3e1850a6688df5054 introduced agent loop/runtime/verifier, run_v6 wrapper and loop/verifier test files. Current-main PR53 evaluator/error-analysis tests are preserved. The combined patch changes12 existing files relative to this post-rebase baseline; it does not include the introduced PR52 files as additions or replace the whole repository.

Apply ONE patch: docs/owner_fixes/pr52_combined_recovery_integration_20261130.patch, SHA25681de52740ca1b45271a6e70901f440af7a2191269657dbd5e3fd2c1b3b9280d6. Do not also apply the three separate aids.

Composition order checked: C3/native-sampling patch, T2.11 controller patch, D21 renderer/genuine golden patch. C3 patch CRLF was normalized to LF. Controller and C3 both append tests to test_evaluator.py; their EOF context conflicts. Combined file preserves current-main base, then C3 additions, then controller additions unchanged. No module alias or duplicate top-level declarations in evaluator/prompt/loop/verifier tests. Original non-ASCII test bytes were retained from the Git base. Other patch application was clean.

Verification on this combined isolated source:53 narrow tests passed,1 skipped. Includes changed C3 declarations/extraction/candidate loop/RNG seeds/native HF adapter mocks, official replay100 fixture with HO04+HO06, and39 prompt checks including actual pinned offline native-tokenizer goldens (the skipped test is private locked exemplars, deliberately disabled). No actual data/model generation/GPU/API access. No full-suite claim. Git apply --check passes against isolated exact baseline files. evidence.json lists exact file/base hashes.

Owner sequence: rebase PR52 against reviewed main preserving PR53 tests; verify this baseline matches; git apply --check <combined-patch>; git apply <combined-patch>; run focused tests/normal checks and review diff; commit/push using ownership hooks. If heads changed, reconcile first. Keep current graph/governance/history intact. Approval/adoption, private fresh100/exposure inventory, source binding, genuine FREEZE/LAUNCH and HO07 publication remain separate prerequisites.

From the repository root, after owner rebase and baseline verification:

```sh
git apply --check docs/owner_fixes/pr52_combined_recovery_integration_20261130.patch
git apply docs/owner_fixes/pr52_combined_recovery_integration_20261130.patch
```

Exact file hashes and focused verification: pr52_combined_recovery_test_evidence_20261130.json in this directory. Do not apply the standalone integration patch in addition to the combined patch.
