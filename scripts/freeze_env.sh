#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PYTHONPYCACHEPREFIX="${PYTHONPYCACHEPREFIX:-/kaggle/working/tinymath-cache/pycache}"
exec "${PYTHON:-python3}" "$root/envs/manage.py" freeze "$@"
