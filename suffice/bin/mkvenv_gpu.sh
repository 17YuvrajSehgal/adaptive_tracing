#!/usr/bin/env bash
# Create the TRAINING venv (torch) for the GPU side of Trillium.
#
# Run this from trig-login01, not tri-login01:
#   ssh trillium 'ssh trig-login01 "bash /scratch/yuvraj17/suffice/bin/mkvenv_gpu.sh"'
#
# Kept separate from suffice-venv (the extraction env) because torch is large and
# the extraction nodes never need it.
set -euo pipefail

VENV=/scratch/yuvraj17/suffice-venv-gpu
PY=$(command -v python3)
echo "host        $(hostname)"
echo "base python $PY ($($PY --version))"

if [[ ! -d "$VENV" ]]; then
    "$PY" -m venv --system-site-packages "$VENV"
fi
source "$VENV/bin/activate"
python -m pip install --no-index --upgrade pip >/dev/null 2>&1 || true
python -m pip install --no-index numpy scipy pandas scikit-learn
python -m pip install --no-index torch || {
    echo "no-index torch failed; trying the cu12 wheel index"
    python -m pip install torch --index-url https://download.pytorch.org/whl/cu124
}

python - <<'PY'
import torch, numpy
print("torch     ", torch.__version__)
print("numpy     ", numpy.__version__)
print("cuda built", torch.version.cuda)
print("cuda avail", torch.cuda.is_available())
if torch.cuda.is_available():
    print("devices   ", torch.cuda.device_count(),
          torch.cuda.get_device_name(0))
PY
echo "OK: source $VENV/bin/activate"
