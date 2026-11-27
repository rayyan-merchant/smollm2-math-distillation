# T2.10 infrastructure-only preflight (NOT LAUNCH APPROVED)

Rayyan requested bounded preparation when no existing running T4 can be used.
CLI saved-job inventory found only completed T3.4; interactive session status is
unverified because browser control could not initialize. Do not assume no live
draft session. Confirm sessions before any allocation; never launch a duplicate.

Proposed maximum: one physical Tesla T4, 600-second provider lifetime and an
outer 240-second worker timeout. Free quota only; no paid fallback. Verify the
actual single-T4 provider selector and charging rule before approval/launch.
Installed CLI labels NvidiaTeslaT4 as T4x2: that selector is NOT approved here.
Do not hide a second device with CUDA_VISIBLE_DEVICES to pretend single billing.
If single T4 is unavailable, stop and obtain an explicit resource-plan amendment.

## Scope

Capture clean approved source commit, nvidia-smi/driver, actual Python/package
versions, pip freeze, installed HF generation source hashes and torch CUDA build /
visible device count. No model construction, tokenizer/model downloads, data
attachments, validation selection, generation, training or package upgrades.
Mismatches are evidence, not permission to install/change frozen pins. Preserve
source audit's runtime_accessor_verified=false: source capture and model-free
device metadata do not prove live decoding/cache observation. Rija reviews the
installed source/accessor evidence before a final pilot FREEZE.

## Preparation and command (future approved run only)

Prepare the clean private checkout and dependencies before GPU allocation using
the existing authenticated repository workflow. Never embed credentials in the
notebook/source. Check out the exact source commit identified in the reviewed
preflight request. No package installation is included in this capture job.

```sh
cd /kaggle/working/smollm2-math-distillation
git rev-parse HEAD
git status --short
timeout --signal=TERM 240s python3 envs/kaggle/t26-infrastructure-preflight/collect.py \
  --infrastructure-only --repo "$PWD" \
  --expected-source-commit APPROVED_SOURCE_COMMIT \
  --out /kaggle/working/t26-infra-APPROVED_RUN_ID
```

Use a new output directory. The collector refuses source drift/dirty checkout,
non-single-T4 hardware and overwriting output. It reports actual versions and
keeps incomplete evidence. CLI status and all five audit flags never imply pilot
acceptance. Capture errors are not successful qualification.

Download only these small receipts/logs/hf-source.json/hf-lock.txt. No weights,
environments or data. URL credentials are redacted; a redacted lock is explicitly
not accepted as an exact replay lock. Do not cat unreviewed pip output into public
logs. End the session immediately and confirm provider terminal status/resources.

## Resource/attestation inputs still required

For each contributing account, obtain timestamped remaining quota and account
identity, actual hardware availability and the platform charging rule. Supported
read-only CLI: `kaggle quota --format json`; exact API seconds were captured for
the current account in results/runs/t26-kaggle-readonly-evidence-20261128.json.
That reading is not evidence of 60 combined hours, another account or a multiplier.
Recheck after reset/before use. Obtain UI screenshot/rule evidence where needed.

BL-0015 stays open pending actual runtime/quota review. BL-0017 separately records
the disputed joint exposure attribution. Rayyan's own yes is recorded; Rija's own
genuine confirmation must be independently verified and additions reconciled.
Never select 48 questions or mark an inventory complete merely from a reported
both-leads assertion. FREEZE and separate pilot LAUNCH remain entirely separate.

The adjacent request.PROPOSED.json is inert. Approving infrastructure capture
does not approve the pilot, resource-rule changes, package installation or policy
changes. Stop at the genuine hardware/account and human authorization boundaries.
