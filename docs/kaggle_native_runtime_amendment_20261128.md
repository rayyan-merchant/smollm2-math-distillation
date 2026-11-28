# Kaggle-native runtime amendment â€” proposed 28 November 2026

Rayyan requested alignment with the measured Kaggle image for future training.
This is a reviewable proposal, not adoption or a passing BL-0015 receipt.

## Exact target

| Component | Historical canonical stack | Measured Kaggle-native target |
|---|---|---|
| Python | 3.13.16 | 3.13.16 |
| PyTorch | 2.15.0+cu132 | 2.11.0+cu130 |
| Transformers | 5.22.2 | 5.20.2 |
| Tokenizers | 0.23.3 | 0.23.3 |
| NumPy | 2.5.4 | 2.1.3 |
| Torch CUDA build | 13.2 | 13.0 |
| Observed allocation | T4 required; actual bindings pending | two Tesla T4s, driver 580.178.04 |

The real v2 receipt is `results/runs/bl15-kaggle-v2/receipt.json`. Its earlier
comparison against historical pins remains failed; never relabel it as a pass.
The historical training stack also ran on Kaggle using an isolated environment.
This amendment chooses the measured base image, rather than asserting Kaggle
cannot support the older lock. Future base-image drift must fail pin checks.

## Scientific and governance scope

This change is proposed **after observing infrastructure versions**, before the
new pilot or qualification. It is not tuned against model accuracy, answer
formats, held-out questions or any new generated output. Record the exact runtime
amendment and its two named approvals in the decision change log at adoption.
D20's canonical-HF architecture is retained; D21 is still selected after T2.10.
No threshold, prompt, scorer, seed, model/tokenizer revision, batch size, attention
mode, dynamic-cache requirement, precision or qualification criterion changes.

All previous results retain their original environment labels. Do not pool old
and new runtime outputs into a purported fixed-condition replay or rewrite old
receipts, exposure records, source reviews, locks or handoffs. New source/runtime
bindings change request hashes: previous FREEZE/LAUNCH receipts cannot authorize
execution of the changed stack. A new source-bound capture and applicable source
review precede the exact pilot request, joint FREEZE and separate LAUNCH.

The current T4x2 allocation consumes one GPU-quota hour per notebook hour under
Kaggle's published statement; record both physical count and quota accounting.
Using cuda:0 does not turn the allocation into a physical single-T4 session.
No new multi-GPU training behavior is approved. Use actual account quota, not the
unverified aggregate60h report. Per-stage runtime and resource authorizations
remain separate from this policy.

## Prepared artifacts and ownership

- `envs/kaggle/native-t4-20261128/profile.PROPOSED.json` binds actual evidence,
  measured dependencies and remaining validation gaps.
- `constraints.PROPOSED.txt` in that directory pins the four core distributions.
- `training.PROPOSED.in` is discovery input for a constrained isolated overlay,
  not a complete lock, an installation command or a training qualification.
- `docs/kaggle_native_runtime_PROPOSED.patch` contains the minimal proposed changes
  to canonical settings, HF source-audit target, synthetic fixtures and the current
  protocol document. **It is not applied to Rija-owned files.**
- `results/runs/kaggle-native-runtime-proposal-20261128.json` binds that patch and
  documents the static installed-source comparison and its limits.

The installed generation/utils.py hash for5.20.2 matches the official upstream
tag: `7944240ff1ee27a7b3acc16571b7a480cc14f16e7222aeb1a79d289ebc96e3ea`.
Its `_sample` AST/signature matches5.22.2; full `generate` AST differs. This is
static compatibility evidence only. Rija must review the changed installed-source
bindings and apply owned-code changes after joint approval. No upstream hash is
substituted for installed evidence, and no live decoder/cache pass is claimed.

## Training qualification is still required

TRL, bitsandbytes, MLflow, Math-Verify and Ruff were not installed in the captured
base. Other measured packages include accelerate1.15.0 and datasets4.8.5.
Resolve the overlay while holding the measured core constraints fixed; stop on
conflicts rather than upgrading those pins silently. Verify the actual TRL SFT
API, completion-only loss/token masking and dependency imports. With separate
setup/GPU authorization, run a tiny synthetic forward/backward/optimizer smoke;
then freeze the genuine resulting package lock and metadata. No benchmark rows
or production training are part of that smoke.

HO-02 readiness was repaired without changing its artifacts:11 ignored bytecode
files were quarantined and the local venv redirects future bytecode outside the
hashed directories. Both published hashes verify after44 utility tests, and T4.1
is READY. No revocation or acknowledgement change was needed. Training
implementation files are not yet present; the profile and synthetic environment
diagnostic do not mark T4.1 complete.

## Approval and acceptance sequence

1. Rayyan and Rija approve the exact measured-runtime amendment and patch.
2. Rija applies and tests the owned evaluator/source-audit changes; record the
   dated adopted change and actual approval references through normal governance.
3. Recapture against the newly adopted source-bound profile; validate the package,
   GPU/driver, source and resource bindings. Keep BL-0015 open until its actual
   requirements are satisfied; use blocker.py for any legitimate closure.
4. Resolve/validate the training overlay and independent HO-02 readiness issue.
   Preserve old env/train/serve locks and HO-01 while this is still a proposal.
5. Prepare the fresh pilot request, obtain joint FREEZE and separate LAUNCH.

No new GPU run, install, data transfer, model download, task completion or handoff
action was performed by preparing this amendment.

## Applying the reviewed patch

The patch uses zero context so the patch artifact itself passes whitespace checks.
Before application, verify every current target file SHA256 against target_files
before_sha256 in the proposal audit; stop if any differs. Then use:

```sh
git apply --unidiff-zero --check docs/kaggle_native_runtime_PROPOSED.patch
git apply --unidiff-zero docs/kaggle_native_runtime_PROPOSED.patch
```

The regenerated patch produces exactly the same target bytes exercised by the
51 passing synthetic tests; reapplication and all after-file hashes were checked.


## Completed Rayyan-owned prerequisite repairs

HO-02's two original hashes now verify after bytecode quarantine and44 utility
tests; T4.1 is READY without replacing the handoff or its acknowledgements.
The missing packages have been installed and validated in an isolated real T4
environment, with a genuine21-distribution overlay lock and unchanged core pins.
Completion-only masking, supervised EOS, two fp16-autocast SFT updates on a tiny
random model and a bitsandbytes GPU optimizer update passed. Source/archive
hashes and all11 driver artifacts were independently verified. Resources are
released. Evidence: results/runs/kaggle-native-training-smoke-20261128.json.
The8 inherited base pip-check warnings remain unchanged and are recorded.

These results address environment compatibility using synthetic fixtures only.
They do not implement the production trainer, qualify canonical inference,
authorize a pilot or adopt this runtime amendment. Rija's review/application of
the owned-code patch and the normal joint amendment remain the next boundary.
