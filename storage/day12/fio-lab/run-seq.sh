#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

AVAILABLE=$(df -PB1 . | awk 'NR==2 {print $4}')

if (( AVAILABLE < 3 * 1024 * 1024 * 1024 )); then
    echo "Not enough free disk space."
    exit 1
fi

RUN_DIR=$(mktemp -d "$PWD/results/seq-XXXXXX")
export TEST_FILE="$RUN_DIR/testfile.bin"

echo "Results directory: $RUN_DIR"

# Initialize the file with actual writes.
fio --name=prepare \
    --filename="$TEST_FILE" \
    --rw=write \
    --bs=256k \
    --size=1g \
    --ioengine=psync \
    --direct=1 \
    --refill_buffers=1 \
    --end_fsync=1 \
    --output-format=json \
    --output="$RUN_DIR/prepare.json"

stat "$TEST_FILE" > "$RUN_DIR/file-stat.txt"
du -h "$TEST_FILE" >> "$RUN_DIR/file-stat.txt"

# Collect guest block-device metrics.
iostat -dx -y -t 1 > "$RUN_DIR/iostat.log" &
MON_PID=$!

trap 'kill "$MON_PID" 2>/dev/null || true' EXIT

for rep in 1 2 3; do

    if (( rep == 2 )); then
        workloads=(
            seq-read-256k
            seq-read-4k
            seq-write-256k
            seq-write-4k
        )
    else
        workloads=(
            seq-read-4k
            seq-read-256k
            seq-write-4k
            seq-write-256k
        )
    fi

    for job in "${workloads[@]}"; do
        echo "$(date -Is) START $job r$rep" \
            | tee -a "$RUN_DIR/run-order.log"

        fio --section="$job" \
            --output-format=json \
            --output="$RUN_DIR/$job-r$rep.json" \
            jobs/seq.fio

        echo "$(date -Is) END $job r$rep" \
            | tee -a "$RUN_DIR/run-order.log"

        sleep 3
    done
done

echo "Completed: $RUN_DIR"