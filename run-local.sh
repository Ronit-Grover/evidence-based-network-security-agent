#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export MPLCONFIGDIR="$PWD/.local/mpl" XDG_CACHE_HOME="$PWD/.local/cache"
if [ -x "$PWD/.local/bin/tectonic" ]; then export PATH="$PWD/.local/bin:$PATH"; fi
export TECTONIC_CACHE_DIR="$PWD/.local/tectonic-cache"
mkdir -p "$PWD/.local/mpl" "$PWD/.local/tectonic-cache"
exec "$PWD/.venv/bin/python" -B -m soc_report.cli "$@"
