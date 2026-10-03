#!/usr/bin/env bash
# Create the extraction/analysis venv on /scratch.
#
# The cluster python3 (3.11.4, from cvmfs) has no numpy, and bt2 lives outside any
# venv at $BT213_PREFIX/lib/python3.11/site-packages -- so the venv is created with
# --system-site-packages and bt2 is reached via PYTHONPATH (see bin/bt213_env.sh).
# Both must be python3.11 or the bt2 native extension will not load.
set -euo pipefail

VENV=/scratch/yuvraj17/suffice-venv
PY=$(command -v python3)

echo "base python: $PY ($($PY --version))"
if [[ ! -d "$VENV" ]]; then
    "$PY" -m venv --system-site-packages "$VENV"
fi
source "$VENV/bin/activate"
python -m pip install --no-index --upgrade pip 2>/dev/null || python -m pip install --upgrade pip
# Alliance clusters ship a local wheelhouse; --no-index uses it and is much faster.
# NOT pyarrow: its wheel here is a dummy that insists on `module load arrow` first.
# We store everything as .npz/.npy anyway, so parquet is not needed.
python -m pip install --no-index numpy scipy pandas scikit-learn

source /scratch/yuvraj17/suffice/bin/bt213_env.sh
python - <<'PY'
import numpy, sys
print("python ", sys.version.split()[0])
print("numpy  ", numpy.__version__)
import bt2
print("bt2    ", bt2.__file__)
PY
echo "OK: source $VENV/bin/activate"
