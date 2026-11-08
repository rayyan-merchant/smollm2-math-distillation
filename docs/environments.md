# Kaggle T4 environments (T0.2)

T0.2 was verified on Kaggle T4 in private notebook
`rayyannmerchant/tinymath-t02-environments`, version 3, on 2026-11-07. Both real
environments passed imports and FP16 GPU checks; serving also passed vLLM
generation. The locks require Python 3.13 for replay. Teacher generation uses a
separate host. Full versions, signatures and provenance are in `docs/api_notes.md`.

```bash
# Place the reviewed project source at /kaggle/working/tinymath first.
# A private source bundle avoids putting GitHub credentials into the notebook.
cd /kaggle/working/tinymath
python3 --version
nvidia-smi
python3 -m pip install uv
export HF_HOME=/kaggle/working/tinymath-cache/huggingface
export PYTHONPYCACHEPREFIX=/kaggle/working/tinymath-cache/pycache
export TINYMATH_ENV_ROOT=/kaggle/working/tinymath-envs
bash setup_gpu.sh all --revision a10cc1512eabd3dde888204e902eca88bddb4951
```

The SHA above was resolved and used for student-tokenizer API discovery. It is
only the setup smoke revision; T1.1 separately pins experimental model/data
revisions. No benchmark questions or answers are read by setup or smoke checks.

For a new environment discovery, adding `--resolve` installs the `.in` inputs
instead of replaying the existing locks. This was used for the verified run.
It installs `envs/train.in` and `envs/serve.in` into separate
virtual environments, without Kaggle notebook site-packages. It uses uv's
automatic torch backend selection. Serving lets vLLM select its torch stack.
GPU checks use FP16. The serving smoke generates at most four tokens for `Hello`
with the pinned student, one GPU, and eager execution.

After imports, API discovery, `pip check` and GPU checks pass, setup writes:

- `envs/reports/{train,serve}.json`: actual Python/package versions, API signatures,
  GPU identity/capability, CUDA version, smoke revision and input/package hashes.
- `envs/{train,serve}.txt`: exact versions observed through `pip freeze`.
- `envs/{train,serve}.metadata.json`: evidence bound to those lock files.

Save these small files for review. Do not include environments, caches or model
weights. Turn off the Kaggle session/GPU when finished. Duration and driver
compatibility must be measured on each new image/driver combination. The recorded
run passed on Python 3.13.16, driver 580.178.04 and T4 capability 7.5.

On a fresh session with the reviewed locks available, omit `--resolve`:

```bash
bash setup_gpu.sh all --revision a10cc1512eabd3dde888204e902eca88bddb4951
```

This checks lock hashes and Python major/minor, installs the exact packages, and
repeats the smoke checks. A nonmatching existing environment is refused; use a
fresh external `--env-root`. Locks can also be refreshed explicitly after a
successful current smoke check:

```bash
bash scripts/freeze_env.sh train
bash scripts/freeze_env.sh serve
```

Use `/kaggle/working/tinymath-envs/env-train/bin/python` and
`/kaggle/working/tinymath-envs/env-serve/bin/python` to run later jobs. Export
`HF_HOME` and `PYTHONPYCACHEPREFIX` again in each session; subprocess exports do not persist
in the notebook kernel. No globally installed ML packages are replaced.
The external bytecode cache keeps imports from changing handoff-hashed source directories.

The committed CLI validation recipe is under `envs/kaggle/t02-validation/`.
It embeds an exact committed source snapshot, uses temporary directories outside
the saved notebook output, and preserves only small reports/locks/logs. It is an
acceptance recipe, not a training notebook. Its one-hour runtime bound and
per-command timeouts prevent indefinite GPU jobs.

T0.2 acceptance passed for the recorded run. HO-01 may be drafted from the
committed artifacts; its publication and consumer acknowledgements remain human
actions after review/merge. No experimental model-quality claim follows from
these setup checks.
