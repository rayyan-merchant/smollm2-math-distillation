# Recovery: actions for Rija and Rayyan

Prepared 27 November 2026 for package `cdd53ab`, recovery `1b60ed7`, review `11aac87`.
These are **unsigned statements and commands**, not recorded approvals. No push,
governance adoption, sample selection, freeze, launch or HO-07 publication occurred.

## Exact amendment to review

`docs/t26_recovery_governance_v2_PROPOSED.patch`
SHA256: `552154e971ae7f805ba1cdc2a7b86a64ad0d4fbebb106cff7acf8b9da4c37d47`.
It changes exactly DECISIONS.md, TASKS.md, tasks.yaml, CLAUDE.md, COORDINATION.md,
gates/gates.yaml, handoffs/registry.yaml, agents/RIJA.md, agents/RAYYAN.md and
HUMAN_TASKS.md. The patch remains unapplied; D20/D21 are proposed TBD rows.

Proposed D20 value, verbatim from the patch:

> HF canonical for all applicable student comparisons; vLLM teacher retained; 97/100 retained for separate substitution qualification. Gate A follows docs/t26_gate_a_v2_proposed.md; historical T2.6 failure remains failed. D20 authorizes the bounded T2.10 pilot protocol in principle; its source/request freeze and separate LAUNCH remain required. D21 is selected after T2.10, never before that pilot. Both leads must approve before changing this row to DECIDED.

The unchanged students/teacher are SmolLM2-360M-Instruct and Qwen3-8B. The patch
removes T2.6 from core Gate A/HO-07 prerequisites, retains 97/100 for substitution,
adds T2.10 → D21 → T2.11 → H19 → T2.7, and preserves the scripted blocker transition.
One eligible human still verifies/signs the actual gate; the normal tag and HO-07
publish/verify/ack lifecycle remain required. D21 does not precede its own pilot.

Gate A specification: `docs/t26_gate_a_v2_proposed.md`, SHA256
`6c5b71c725721bbc31bd1941bb931cea5ee5373f5045f4bbdaa7e83cac9d7940`.
Pilot protocol: `docs/t26_hf_pilot_proposed.md`, SHA256
`877d4867ec3d92807c85cc7609cf7265d86aabc7c411b6857b6b9705262fd7aa`.

Each lead must independently return this completed statement (or requested changes):

> I, [Rija / Rayyan], have reviewed correction commit cdd53ab and approve the exact D20 governance patch SHA256 552154e971ae7f805ba1cdc2a7b86a64ad0d4fbebb106cff7acf8b9da4c37d47, the Gate A specification and HF-only pilot protocol identified above. This is formal approval of the architecture, task/handoff transition and pilot design, subject to a separately approved source/request FREEZE and subsequent LAUNCH. T2.6 remains historically failed, with 97/100 substitution qualification unresolved. D21 remains undecided until pilot and applicable review evidence. This does not adopt the experimental scorer or authorize a GPU job, gate signature or HO-07 publication. [Name, date, approval reference]

Only after both genuine approvals: adopt the exact amendment via governance PR,
record D20 DECIDED with actual references, retain D21 TBD, validate/render the graph,
and use the existing blocker scripts. Approval does not apply files by itself.

## Single action checklist

| Action | Responsible | Exact artifact / required action | Required evidence or output |
|---|---|---|---|
| Publish review code | Rija; human authorizes push | Clean branch including cdd53ab and ancestors plus this checklist; use statement P below, then command P | Remote review branch SHA; no private files uploaded |
| Joint D20 | Rija and Rayyan separately | Read exact patch, Gate A and pilot hashes above; return named D20 statement; approve governance PR | Two actual approvals, merged amendment and D20 decision reference; D21 remains TBD |
| Exposure inventory | Both separately; Rija reconciles | `results/runs/t26-recovery/exposure-inventory-proposed.json`; review known runs and each person's other validation exposures; statement I | Additional IDs/runs or explicit NONE, two attestations, reconciled private approved inventory hash; complete=true only after reconciliation |
| Development extraction review | Rija=A, Rayyan=B | Each receives only their own private zip below; independently fill every CSV row before discussing | Two sealed original 139-row sheets, human names/time/SHA256; separate adjudication only after sealing |
| Installed runtime/source | Rayyan prepares; Rija reviews | Actual pinned worker/interpreter; run R below; inspect `SETTINGS`, `observe_decode`, `make_hf` in canonical_hf.py | Exact installed source/lock/version/device/driver receipt; source review reference. Source capture alone is not accessor or GPU qualification |
| Model/tokenizer | Rayyan prepares; Rija verifies | Pinned revision a10cc1512eabd3dde888204e902eca88bddb4951; complete local snapshot(s), model/tokenizer file hashes in bindings | All loaded safetensors/configs and tokenizer/template files hashed; revision provenance and native compatibility reviewed; no missing weights |
| Available compute/quota | Actual account holder supplies; both approve plan | Current provider dashboard/accounting and `compute-PROPOSED.json`; statement Q | Timestamped account/free-GPU availability, actual remaining allowance, charge multiplier and feasible whole-chain plan hash; not old receipts |
| Pilot FREEZE | Both | Approved inventory, final committed source, request/sample/bindings, resource review; command F then statement F | Bound request/sample hashes and separate freeze JSON with real approval references; no generation yet |
| Pilot LAUNCH | Both, then authorized operator | Exact frozen request/freeze hashes; statement L, authorization JSON and command L | Separate LAUNCH approval; 96 saved generations, complete receipts, no retries or undeclared arms |

P — human publication authorization:

> I authorize Rija to publish the code, tests, reports and anonymous manifests on the review branch with `git push origin HEAD:refs/heads/codex/t26-hf-recovery-review`. This does not authorize a main merge, private-data upload, governance adoption or HO-07 publication.

```sh
git push origin HEAD:refs/heads/codex/t26-hf-recovery-review
```

I — each person's exposure attestation:

> I, [name], reviewed the listed known runs and all validation generation, probing and prompt-tuning work I performed or commissioned. Additional exposures absent from this inventory are [run names and validation IDs, or NONE]. After adding those, the inventory covers my exposures. [Name, date, inventory SHA256, evidence reference]

No automated tool can attest unrecorded human history. Known excluded union is
100; 400 remain before new runs, not a completed joint attestation. Do not sample
until both attestations and the amended readiness checks pass.

## Private reviewer deliveries

Rija only: `/Users/syedarijaali/Desktop/tiny math/private-evidence/t26-recovery/human-delivery-cdd53ab/rija-review.zip`.
Rayyan only: `/Users/syedarijaali/Desktop/tiny math/private-evidence/t26-recovery/human-delivery-cdd53ab/rayyan-review.zip`.
Each contains exactly its assigned `reviewer_a.csv` or `reviewer_b.csv`, and a
reviewer-only `LABELING-GUIDE.md`. No gold/engine/algorithm columns, coordinator
key, other reviewer's sheet or algorithm decisions are included. Copies are
prepared locally and have not been sent/uploaded. Rija can transfer only the
Rayyan zip privately; do not put either archive in Git or a public PR.

Label explicitness, ambiguity, conflict/qualification and the faithfully declared
number, not mathematical correctness. Do not repair reasoning or choose a number
from gold. Preserve each completed original before adjudication:

```sh
# On the reviewer's machine; replace with the actual completed sheet path:
shasum -a 256 "$COMPLETED_REVIEW_SHEET"
date -u '+%Y-%m-%dT%H:%M:%SZ'
```

Return the sheet, digest, name and sealing time independently. Development review
can guide grammar development; it cannot replace independent confirmation.

## Runtime, snapshot and compute evidence

The inspected local interpreter is Python3.12.4/Darwin, Torch2.7.0, CUDA absent,
Transformers/Tokenizers absent. Installed-source capture returns INCOMPLETE.
The local pinned cache has five tokenizer/config files, no safetensors. It does
not qualify the proposed Python3.13.16/Torch2.15.0+cu132/Transformers5.22.2 T4 path.
No live provider allocation/account quota was accessible through the available
local runtime. Historical T4 receipts establish previous hardware only.

R — on the actual reviewed environment, without generating answers:

```sh
PYTHONPATH=src "$HF_PYTHON" -m tinymath.eval.runtime_source_audit \
  --stack hf --out "$PRIVATE/source-capture.json"
"$HF_PYTHON" -m pip freeze > "$PRIVATE/installed-lock.txt"
nvidia-smi --query-gpu=name,driver_version --format=csv
# If no complete reviewed student snapshot is available, Rayyan can download
# the pinned public model files; no model execution is involved:
hf download HuggingFaceTB/SmolLM2-360M-Instruct \
  --revision a10cc1512eabd3dde888204e902eca88bddb4951 --local-dir "$MODEL_SNAPSHOT"
```

Use actual existing approved environment paths; these commands do not provision
a GPU. Missing/mismatched source, files or native accessors remain blocking. Record
reviewed hashes in `bindings-TEMPLATE.json`, including all SCORING_SOURCES and the
separately pinned CPU Math-Verify/SymPy/NumPy versions. Do not copy old source hashes
or infer revision identity solely from a folder name. Keep complete snapshot manifests
private; commit only safe aggregate/hash evidence as appropriate.

Q — both humans' resource-plan approval:

> I, [name], approve resource plan [SHA256] using free [provider/account] [GPU allocation], with [seconds] available as of [UTC time], confirmed charging multiplier [value and evidence], and [seconds] reserved for the remaining approved chain. The plan includes canonical qualification and remaining baselines. No paid resource or unverified quota refresh is authorized. [Name/date/reference]

Historical measurements are 1,869.75 worker seconds/400 completions and 211.03/40.
Pilot projections are 449–506 seconds; qualification 935–1,055. They are estimates
under a different capture path, not measured new performance. Caps remain 3,500
seconds per recovery session, with provisional reservations 4h03m20s recovery and
12h10m including baselines at multiplier2. Confirm real charges/resources; these
caps are neither an invoice nor proof that a six-hour allowance fits. Use the
required pilot to refine the remaining forecast; no separate timing experiment.

## Exact request, FREEZE and separate LAUNCH

F — only after adopted D20, complete exclusions and reviewed bindings:

```sh
"$CPU_PYTHON" scripts/coord/check_ready.py T2.10
PYTHONPATH=src "$HF_PYTHON" -m tinymath.eval.hf_prepare --kind pilot \
  --inventory "$APPROVED_EXCLUSIONS" --bindings "$PILOT_BINDINGS" \
  --tokenizer-snapshot "$TOKENIZER_SNAPSHOT" --out "$PRIVATE/pilot-request.json"
```

Expected: private request and ordered-ID sidecar; exactly 48 pairs/96 HF generations
scheduled, no gold in request, no generations yet. Inspect both before freezing.
Copy freeze/launch templates to fresh private paths; do not alter template approvals
or the tracked exposure proposal to simulate approval. Digests use the worker's
canonical JSON conventions, as documented in the canonical runbook.

> I, [name], approve FREEZE of pilot request [canonical SHA256], source commit [SHA], reviewed bindings and sample/exclusion hashes, protocol and resource plan [SHA256]. Freeze record [SHA256] binds those artifacts. This approves no generation; LAUNCH remains separate. [Name/date/reference]

The freeze's approvals map contains both humans' actual freeze references; its
resource_review fields must be complete and true based on evidence, not defaults.

L — each human's subsequent launch statement:

> I, [name], authorize LAUNCH of the HF-only pilot request [SHA256], bound to freeze [SHA256], on the approved free T4 environment under the 3,500-second cap and resource plan [SHA256]. Exactly 96 scheduled generations; no retries, extra arms, paid compute or Study02. [Name/date/reference]

Record the separate launch decision/reference outside the request; authorization
JSON stage=LAUNCH binds request_sha256 and freeze_sha256. Its approvals map must
retain the same freeze-reference map required by the current worker, while the
distinct human launch statements remain preserved as the separate authorization
evidence. Neither a filled JSON nor this draft is an approval.

```sh
PYTHONPATH=src timeout --signal=TERM 3500s "$HF_PYTHON" -m tinymath.eval.canonical_hf \
  --request "$PRIVATE/pilot-request.json" --freeze "$PRIVATE/pilot-freeze.json" \
  --authorization "$PRIVATE/pilot-launch.json" --model-snapshot "$MODEL_SNAPSHOT" \
  --tokenizer-snapshot "$TOKENIZER_SNAPSHOT" --out "$PRIVATE/pilot-run"
PYTHONPATH="$CPU_IMPORT_PATH" "$CPU_PYTHON" -m tinymath.eval.hf_recovery \
  --request "$PRIVATE/pilot-request.json" --run "$PRIVATE/pilot-run" \
  --out "$PRIVATE/pilot-analysis.json"
```

After real pilot/quality review, both decide D21; align authorized production
consumers and native goldens before final replay freeze. Then fresh 100+100 replay,
applicable independent extraction acceptance, actual Gate A, human signature/tag,
and HO-07 publish/verify/ack. Development review, inventory attestations and source/
resource review can run in parallel now; source sampling, freeze and launch cannot.
