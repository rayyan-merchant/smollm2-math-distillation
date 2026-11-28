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
