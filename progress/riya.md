# progress log: riya

Append only your own entries (one per task step). Format:

## <date> T<id> <state>
- Files: ...
- Commands run: ...
- Tests: <passed/failed counts>
- Open questions / next step: ...

## 2026-11-18 T2.2 / T2.3 blocker fixes proposed

- BL-0003 proposal adds `scripts/make_golden.py` to Rija's ownership. The ownership checker confirms the path is permitted for Rija and rejected for Riya.
- BL-0004 proposal documents the initial raw GSM8K export preparation exception and narrows the source guard accordingly. The builder refuses preparation after the Git split lock before reading raw data, while retaining deterministic pre-lock rebuilds. Added synthetic regression checks and corrected split-module and wrapper lint.
- Verification: 76 split/isolation tests passed. Broad CPU suite passed 326 tests with 11 opt-in tests skipped and four live-named checks selected separately. Ruff passed for src, tests, envs, and the split wrapper. Graph validation and generated task documentation checks passed.
- Compared all five synthetic exports against the original implementation at 8335c94. Outputs matched byte for byte. The actual checkout's split lock also blocked a preparation attempt before raw reads. Locked artifacts and published handoff records have an empty diff.
- Next step: all three leads review the governance proposal, including Rija's source-guard change, before merge. BL-0003 and BL-0004 remain open pending approval and integration.

- Final verification: both coordination simulations passed. Together with the broader CPU checks and the two live-harness prompt tests, all 330 tests passed, with 11 opt-in integration checks skipped.
