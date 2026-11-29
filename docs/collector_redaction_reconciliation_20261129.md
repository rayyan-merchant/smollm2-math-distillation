# Collector fixes and pilot FREEZE preparation

## PR #43 correction

The generic negative lookahead in 8d9125a preserved equals-prefixed credentials,
including URL token parameters. Seven added synthetic regressions reproduced the
leak. It must not remain the general command-log sanitizer.

PR #43 now uses exactly PR #42's corrected collector:
`bdb56c75dbae9fdc4a1ee4ba27176edfce92cfe6d05e23136a93b75280b03d7a`.
Its 26-case test_collect.py also matches PR #42 byte-for-byte. General redact()
is conservative again. Only redact_freeze(), called for actual pip-freeze stdout,
preserves entire valid distribution-pin lines. All other freeze/log contexts use
general redaction. The complete-freeze guard is unchanged. Combined tests: 50 pass.
LF file bytes intentionally match the peer correction's hash; ignoring line-ending
spacing reveals only the sanitizer/helper/call-site changes in the collector.

There is no new infrastructure run. All 14 saved v1 and 16 saved v2 evidence files
on main were hash-verified and rescanned with the corrected context-specific
filters; no saved bytes need alteration. The genuine v1 incomplete receipt stays
incomplete. The v2 runtime observations stay genuine under their recorded original
collector/source hashes; the new collector is not claimed remotely executed here.
This is a covered-pattern rescan, not proof against every possible secret format.
BL-0015 remains closed on main. Physical/core/source evidence and live decoder/cache
qualification remain separate; pilot/Gate A/HO-07 acceptance is not inferred.

Own-account deltas are 20.519 + 20.991 = 41.510 seconds on k230063riyabhart.
Rija reports 58.147 seconds for separate syedarijaali runs. The latter is not an
independently verified measurement in this checkout and is never added to this
account's meter. A read-only fresh quota receipt is in the reconciliation audit.

## PR #42 coordination collision

Do not replace main's blockers/BL-0019.md with the historical file on PR #42.
Main's official BL-0019 is the open T4.1 HO-07/D19 wait, created by Rayyan.
PR #42's independently created BL-0019 was a closed T2.10 collector-owner request.
Those are different records. Before PR #42 merges, Rija must preserve her closed
record as immutable historical evidence outside the live blockers namespace and
reconcile the PR against main while retaining main's actual BL-0019. Do not invent
a new closure/open transition for the T4.1 record or manually reassign its identity.
This PR leaves both main's state and Rija's branch unchanged.

## Source-bound pilot package: Rija-owned next actions

Rayyan's collector/runtime inputs are reviewable; the actual private 48-question,
96-generation request must be prepared by Rija through hf_prepare, not replaced
by a Rayyan-created sample or template with claimed approvals.

1. Review the reconciled collector code. Pin the final generation-worker commit
   and every required source file, the installed HF generation-source hash,
   reviewed protocol/criteria/prompt/scorer versions, validation hash and actual
   driver evidence. Preserve both accounts' original capture provenance.
2. Use the latest genuine personal-attestation receipt on main:
   results/runs/t26-pilot-personal-exposure-confirmations-20261128.json.
   It identifies approved inventory hash
   8332dd0c2c7009ab4c2fbd80acc7556f3ad5aa823cdc4c7d93adca2dc87763d4.
   The earlier disputed-attribution receipt and inventory a77535ae are historical,
   not substitutes. Rija must verify the actual private inventory bytes; this
   checkout does not contain her approved private file.
3. Verify actual local model/tokenizer snapshot files against all expected pinned
   hashes. Metadata saying complete_native_snapshot is not proof that weights
   are present in the selected execution environment.
4. Bind the CPU scorer dependencies as well as the HF core. This account's base
   capture freeze has NumPy2.1.3 and SymPy1.14.0 but no math-verify distribution.
   Do not claim otherwise from core capture success. The prior isolated native
   training overlay imported Math-Verify0.9.0, but that ephemeral environment is
   not this base or a qualified pilot environment. Review/pin the scorer setup
   and verify installed versions in the selected worker. No additional GPU
   infrastructure capture is requested by this observation.
5. Bind one named account's current quota, stage/remaining-chain caps and an
   explicitly reviewed resource plan. The 7,600/22,800-second arithmetic on main
   is proposed, not approved, and is not measured new inference throughput.
   Never aggregate account balances or treat a collector run as pilot permission.
6. Generate the actual request and sample manifest with the approved inventory,
   reviewed bindings and pinned tokenizer. Validate 48 IDs and paired 96 calls.
   Use engine_agreement.digest_json for the request/FREEZE object digests required
   by canonical_hf, distinct from raw-file hashes used for individual artifacts.
7. Present those exact request/source/resource hashes for both genuine FREEZE
   approvals. Separate LAUNCH approval remains required afterward.

Owner command, after its prerequisites are verified (not executed here):

```sh
PYTHONPATH=src "$HF_PYTHON" -m tinymath.eval.hf_prepare --kind pilot \
  --inventory "$APPROVED_INVENTORY" --bindings "$REVIEWED_BINDINGS" \
  --tokenizer-snapshot "$TOKENIZER_SNAPSHOT" --out "$PRIVATE/pilot-request.json"
```

No generation questions were selected here. No FREEZE/LAUNCH, D21 decision,
H19 acceptance, qualification, Gate A signature or HO-07 publication is supplied
by this correction or checklist.
