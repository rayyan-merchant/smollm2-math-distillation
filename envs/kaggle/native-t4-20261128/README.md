# Measured Kaggle-native T4 profile — proposed

Core versions come from the real BL-0015 v2 receipt, not guessed compatibility.
The historical train/serve locks were also validated on Kaggle, in isolated
environments. This proposal aligns future work with the observed base image to
avoid replacing its core stack; it does not invalidate or rewrite that evidence.

Python3.13.16; torch2.11.0+cu130; transformers5.20.2; tokenizers0.23.3;
numpy2.1.3; torch CUDA build13.0; two TeslaT4s, driver580.178.04.
The model uses cuda:0 initially; two allocated cards do not authorize a new
multi-GPU training design. Check actual pins and hardware on every fresh image.

`profile.PROPOSED.json` binds the observed receipt and lists qualification gaps.
`constraints.PROPOSED.txt` pins the measured core; it is not a full environment
lock. `training.PROPOSED.in` is a discovery input, not install authorization.
The capture lacked TRL, bitsandbytes, MLflow, Math-Verify and Ruff. Installed
datasets was4.8.5, so the old training lock cannot be copied as a new native lock.

After explicit setup authorization, resolve the overlay in an isolated venv with
access to the base packages and preserve the core constraints. Review the resolver
plan first; stop on any core replacement, unavailable wheel or incompatible API.
Do not execute these inputs against the shared system Python. Verify all imports,
completion-only loss and the SFT API, then run an authorized tiny synthetic
forward/backward/optimizer smoke on T4 before freezing genuine requirements and
metadata. No benchmark questions, held-out answers or real training are needed.
Runtime package presence and source hashes alone are not training qualification.

Canonical evaluation must adopt matching source-bound pins through Rija's review
and the normal joint runtime amendment. The proposed patch is
`docs/kaggle_native_runtime_PROPOSED.patch`; it is not applied to owned code.
Old run failures, historical source audits, env locks, HO-01, model/tokenizer
revisions, prompts, scorers, thresholds and seeds remain as recorded. BL-0015 stays
open pending adoption, real acceptance and the applicable installed-source review.

No GPU run, package installation, model download, pilot FREEZE/LAUNCH or task
completion is authorized by these files.


## Bounded synthetic training diagnostic

`validate_training.py` verifies the exact five source/input hashes and measured
core packages before creating a fresh system-site-packages virtual environment
without ensurepip. It installs only the pinned candidate additions from
`training-overlay.PROPOSED.txt`, using the core constraints and an isolated public
PyPI configuration. It rejects core drift and any new pip-check violation.
System Python is never modified. The worker limit is480s and provider cap600s.

`training_smoke.py` discovers the installed SFT API, creates a tiny random Llama
configuration and a local tokenizer, checks completion masking and supervised
EOS, and runs two fp16-autocast SFT optimizer steps on synthetic word sequences.
It also exercises one bitsandbytes8bit optimizer step. Both allocated T4s remain
recorded; only the child uses CUDA_VISIBLE_DEVICES=0 for one compute device.
This does not claim a single-GPU allocation, canonical inference qualification,
production SFT completion, real-data training or model quality. No model weights,
student/tokenizer files or benchmark data are downloaded. A genuine overlay lock
is written only if the actual imports, mask checks and CUDA steps pass.

## Keep handoff directories immutable during development

HO-02's two published hashes were restored by quarantining11 ignored bytecode
files; the tracked artifacts and acknowledgements were unchanged. The local
project venv now redirects its bytecode to `.cache/pycache`. Other development
sessions should likewise set `PYTHONPYCACHEPREFIX` outside source/tests (or set
`PYTHONDONTWRITEBYTECODE=1`) before imports or tests. Both hashes still matched
after44 utility tests; T4.1 readiness is now READY. This does not start that task.


## Actual T4 result and frozen overlay

Private Kaggle notebook k230063riyabhart/tinymath-native-training-smoke version1
passed the isolated diagnostic at source4be9006. The five additions imported at
the exact candidate versions, all four base constraints stayed fixed, completion
masking/EOS checks passed and two fp16-autocast SFT steps updated parameters on a
random12,384-parameter model. A bitsandbytes8bit CUDA optimizer step also passed.
The worker completed in80.987s;87.014quota seconds were used and resources released.
Raw receipts are under envs/reports/kaggle-native-t4-20261128 and the verified
summary is results/runs/kaggle-native-training-smoke-20261128.json.

`training-overlay.lock.txt` is the genuine21-distribution overlay freeze written
only after those checks. Pair it with `constraints.PROPOSED.txt` and a verified
matching Kaggle base; it is not a standalone full-environment requirements file.
`training-overlay.metadata.json` preserves source/input/lock hashes and the image
reported by Kaggle. Recreate the isolated overlay from the frozen lock in each
future authorized job rather than relying on a stopped session's temporary venv.

The inherited base has8 pip-check warnings in unrelated packages. They are saved
in the evidence and unchanged by this overlay: the claim is no NEW dependency
violations, not a clean whole-image pip check. Production SFT, native student
prompt masking, canonical inference/cache qualification, runtime amendment
adoption and all task/pool gates remain separate.
