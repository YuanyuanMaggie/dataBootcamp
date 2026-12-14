#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

mkdir -p runs

# Require at least 3 GiB free space
free_kib=$(df -Pk . | awk 'END {print $4}')

if (( free_kib < 3 * 1024 * 1024 )); then
    echo "Insufficient free disk space"
    exit 1
fi

RUN=$(mktemp -d "$PWD/runs/day13-XXXXXX")

export TESTFILE="$RUN/benchmark.bin"
export RANDSEED=13001

cp env.txt "$RUN/"
cp jobs/random.fio "$RUN/"
cp "$0" "$RUN/"

echo "Results directory: $RUN"

# Initialize the complete test file
fio --name=prepare \
    --filename="$TESTFILE" \
    --rw=write \
    --bs=256k \
    --size=1g \
    --ioengine=psync \
    --direct=1 \
    --iodepth=1 \
    --numjobs=1 \
    --end_fsync=1 \
    --output-format=json \
    --output="$RUN/prepare.json"

stat "$TESTFILE" > "$RUN/file-stat.txt"
du -h "$TESTFILE" >> "$RUN/file-stat.txt"

# Monitor guest block devices
if command -v iostat >/dev/null 2>&1; then
    iostat -dx -y -t 1 > "$RUN/iostat.log" &
    MONITOR_PID=$!

    trap 'kill "$MONITOR_PID" 2>/dev/null || true' EXIT
fi

workloads=(
    randread-4k
    randread-16k
    randwrite-4k
    randwrite-16k
    seqread-4k-control
)

for rep in 1 2 3; do

    export RANDSEED=$((13000 + rep))

    # Rotate workload order between repetitions
    for j in 0 1 2 3 4; do

        idx=$(((j + 2 * (rep - 1)) % 5))
        workload="${workloads[$idx]}"

        echo "$(date -Is) START $workload rep=$rep seed=$RANDSEED" \
            | tee -a "$RUN/run-order.log"

        fio jobs/random.fio \
            --section="$workload" \
            --output-format=json \
            --output="$RUN/${workload}-rep${rep}.json"

        echo "$(date -Is) END $workload rep=$rep" \
            | tee -a "$RUN/run-order.log"

        sleep 2

    done
done

echo "Completed. Results: $RUN"