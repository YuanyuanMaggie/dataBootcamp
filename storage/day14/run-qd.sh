#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

ROOT="$PWD"
mkdir -p "$ROOT/results"

AVAILABLE=$(df -Pk . | awk 'END {print $4}')

if (( AVAILABLE < 3 * 1024 * 1024 )); then
    echo "Not enough free disk space"
    exit 1
fi

RUN_DIR=$(mktemp -d "$ROOT/results/qd-XXXXXX")
export TEST_FILE="$RUN_DIR/benchmark.bin"

echo "Results: $RUN_DIR"

# Initialize a dedicated regular file.
fio --name=prepare \
    --filename="$TEST_FILE" \
    --rw=write \
    --bs=256k \
    --size=1G \
    --ioengine=psync \
    --direct=1 \
    --refill_buffers=1 \
    --end_fsync=1 \
    --output-format=json \
    --output="$RUN_DIR/prepare.json"

test -f "$TEST_FILE"
stat "$TEST_FILE" > "$RUN_DIR/file-stat.txt"

# Record guest block device statistics.
iostat -dx -y -t 1 > "$RUN_DIR/iostat.log" &
IOSTAT_PID=$!

trap 'kill "$IOSTAT_PID" 2>/dev/null || true' EXIT

# Counterbalanced order across repetitions.
ORDERS=(
    "1 4 8 16 32"
    "32 16 8 4 1"
    "8 1 32 4 16"
)

for rep in 1 2 3; do

    export SEED=$((100 + rep))

    for depth in ${ORDERS[$((rep - 1))]}; do

        export QD="$depth"

        OUT="$RUN_DIR/qd${depth}_r${rep}.json"

        fio --parse-only jobs/qd-read.fio

        echo "$(date -Is) START qd=$depth rep=$rep" \
            | tee -a "$RUN_DIR/run-order.log"

        fio --readonly jobs/qd-read.fio \
            --output-format=json \
            --output="$OUT"

        echo "$(date -Is) END qd=$depth rep=$rep" \
            | tee -a "$RUN_DIR/run-order.log"

        sleep 2
    done
done

echo "Benchmark complete: $RUN_DIR"