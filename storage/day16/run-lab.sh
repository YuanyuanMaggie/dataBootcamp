#!/usr/bin/env bash
set -euo pipefail

cd ~/dataBootcamp/storage/day16

available=$(df -PB1 . | awk 'NR==2 {print $4}')

if (( available < 5 * 1024 * 1024 * 1024 )); then
    echo "Insufficient free disk space."
    exit 1
fi

RUN=$(mktemp -d "$PWD/run-XXXXXX")
echo "Results directory: $RUN"

python3 monitor.py > "$RUN/meminfo.csv" &
MON_PID=$!

vmstat -y -t 1 > "$RUN/vmstat.log" &
VM_PID=$!

cleanup() {
    kill "$MON_PID" "$VM_PID" 2>/dev/null || true
    wait "$MON_PID" "$VM_PID" 2>/dev/null || true
}

trap cleanup EXIT

# Collect baseline.
sleep 5

for rep in 1 2 3; do
    if (( rep % 2 == 1 )); then
        modes="burst paced"
    else
        modes="paced burst"
    fi

    for mode in $modes; do
        echo "$(date -Is) START $mode $rep" \
            | tee -a "$RUN/events.log"

        python3 write_test.py \
            "$mode" \
            "$RUN/$mode-$rep" \
            512

        echo "$(date -Is) OBSERVE $mode $rep" \
            | tee -a "$RUN/events.log"

        sleep 45
    done
done

echo "Finished: $RUN"