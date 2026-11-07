# Kaggle T4 environments (T0.2)

Rayyan runs these commands in a Kaggle notebook with T4 enabled and Internet on.
The agent has not run the GPU checks. Teacher generation uses a separate host.

```bash
cd /kaggle/working
git clone https://github.com/rayyan-merchant/smollm2-math-distillation.git tinymath
cd tinymath
# Before merge, check out rayyan/T0.2-T0.3-foundation.
python3 --version
nvidia-smi
python3 -m pip install uv
export HF_HOME=/kaggle/working/tinymath-cache/huggingface
export PYTHONPYCACHEPREFIX=/kaggle/working/tinymath-cache/pycache
export TINYMATH_ENV_ROOT=/kaggle/working/tinymath-envs
bash setup_gpu.sh all --resolve --revision a10cc1512eabd3dde888204e902eca88bddb4951
```

The SHA above was resolved and used for student-tokenizer API discovery. It is
only the setup smoke revision; T1.1 separately pins experimental model/data
revisions. No benchmark questions or answers are read by setup or smoke checks.

Initial `--resolve` installs `envs/train.in` and `envs/serve.in` into separate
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
compatibility must be measured on the actual Kaggle session; none is claimed yet.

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

T0.2 remains **partial** until both real environments pass and their reports and
locks are reviewed. HO-01 cannot be drafted before those acceptance checks.
