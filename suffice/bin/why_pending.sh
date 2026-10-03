#!/usr/bin/env bash
J="${1:?jobid}"
echo "=== reason ==="
squeue -j "$J" -o "%.9i %.8j %.9T %.10l %.20S %R"
echo
echo "=== priority vs others ==="
sprio -j "$J" 2>/dev/null | head -4
echo
echo "=== what the partition looks like ==="
sinfo -p compute -o "%.10T %.6D %.14C" | head -8
echo
echo "=== my usage / fairshare ==="
sshare -U 2>/dev/null | head -4
echo
echo "=== queue ahead of me on compute ==="
squeue -p compute -t PENDING -o "%.9i %.9u %.10l %.11L %R" 2>/dev/null | head -6
echo "pending total: $(squeue -p compute -h -t PENDING -o %i 2>/dev/null | wc -l)"
echo "running total: $(squeue -p compute -h -t RUNNING -o %i 2>/dev/null | wc -l)"
