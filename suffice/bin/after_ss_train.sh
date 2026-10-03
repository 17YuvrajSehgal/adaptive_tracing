#!/usr/bin/env bash
# Wait for the Sock Shop training job, then run its experiment and the SS->TT
# transfer. Run with nohup on trig-login01.
JOB="${1:?jobid}"
while squeue -j "$JOB" -h -o %T 2>/dev/null | grep -q .; do sleep 30; done
echo "=== train $JOB finished $(date -u +%FT%TZ) ==="
bash /scratch/yuvraj17/suffice/bin/t_exp_v4.sh sockshop
echo "=== TRANSFER sockshop -> trainticket ==="
bash /scratch/yuvraj17/suffice/bin/t_transfer.sh sockshop trainticket
