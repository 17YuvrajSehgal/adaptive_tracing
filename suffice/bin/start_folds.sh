#!/usr/bin/env bash
# Detach the fold chain properly. `nohup ... &` inside an ssh command still dies when
# the session tears down, because the process stays in the session's process group and
# receives SIGHUP. setsid gives it its own session, so it survives.
pkill -f launch_folds.sh 2>/dev/null
sleep 1
cd /scratch/yuvraj17
setsid nohup bash /scratch/yuvraj17/suffice/bin/launch_folds.sh \
    > /scratch/yuvraj17/suffice-logs/folds2.log 2>&1 < /dev/null &
disown
sleep 8
echo "driver pid: $(pgrep -f launch_folds.sh | head -1)"
tail -3 /scratch/yuvraj17/suffice-logs/folds2.log
