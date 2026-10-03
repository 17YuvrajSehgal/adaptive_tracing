#!/usr/bin/env bash
# Push the suffice/ tree to Trillium and normalise line endings.
# The Write tool produces CRLF on Windows and sbatch rejects DOS line breaks
# outright ("Batch script contains DOS line breaks"), so this is not optional.
set -euo pipefail
LOCAL="/mnt/c/workplace/adaptive_tracing/suffice"
REMOTE="/scratch/yuvraj17/suffice"
wsl -d Ubuntu -- bash -lc "rsync -az --delete --exclude '__pycache__' --exclude '*.pyc' '$LOCAL/' trillium:'$REMOTE/' && ssh trillium \"find '$REMOTE' -type f \( -name '*.sh' -o -name '*.py' -o -name '*.sbatch' \) -exec sed -i 's/\r\$//' {} +\""
echo "synced -> trillium:$REMOTE (CRLF stripped)"
