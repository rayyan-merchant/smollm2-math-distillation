#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export HF_HOME="${HF_HOME:-/kaggle/working/tinymath-cache/huggingface}"
export PYTHONPYCACHEPREFIX="${PYTHONPYCACHEPREFIX:-/kaggle/working/tinymath-cache/pycache}"
export PYTHONPYCACHEPREFIX="${PYTHONPYCACHEPREFIX:-/kaggle/working/tinymath-cache/pycache}"
exec "${PYTHON:-python3}" "$root/envs/manage.py" setup "$@"
