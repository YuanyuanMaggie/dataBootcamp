import os
import sys
import csv
import time
import json
import math
import resource
from pathlib import Path

MIB = 1024 * 1024
BLOCK = MIB

mode = sys.argv[1]
prefix = Path(sys.argv[2])
size_mib = int(sys.argv[3]) if len(sys.argv) > 3 else 512

assert mode in ("burst", "paced")
assert 0 < size_mib <= 1024

RATE = 32 * MIB
SIZE = size_mib * MIB

path = Path(str(prefix) + ".bin")
rows = []


def proc_io():
    with open("/proc/self/io") as f:
        return {
            k.rstrip(":"): int(v)
            for k, v in (line.split() for line in f)
        }


def meminfo():
    with open("/proc/meminfo") as f:
        result = {}

        for line in f:
            p = line.split()

            if p[0] in ("Dirty:", "Writeback:"):
                result[p[0].rstrip(":")] = int(p[1])

        return result


def percentile(values, p):
    ordered = sorted(values)
    index = max(0, math.ceil(p * len(ordered)) - 1)
    return ordered[index]


# Prepare payload before timing.
payload = os.urandom(BLOCK)

# O_EXCL prevents overwriting existing files.
fd = os.open(
    path,
    os.O_WRONLY | os.O_CREAT | os.O_EXCL,
    0o600,
)

before_mem = meminfo()
before_io = proc_io()
before_cpu = resource.getrusage(resource.RUSAGE_SELF)

start_epoch = time.time()
start = time.perf_counter()
total = 0

try:
    for _ in range(SIZE // BLOCK):

        if mode == "paced":
            deadline = start + total / RATE
            remaining = deadline - time.perf_counter()

            if remaining > 0:
                time.sleep(remaining)

        t0 = time.perf_counter()
        n = os.write(fd, payload)
        t1 = time.perf_counter()

        if n != BLOCK:
            raise RuntimeError(f"Short write: {n}")

        total += n

        rows.append([
            time.time(),
            t1 - start,
            total,
            (t1 - t0) * 1000,
        ])

    # Timing includes close(), but no fsync().
    os.close(fd)
    fd = None

finally:
    if fd is not None:
        os.close(fd)

wall = time.perf_counter() - start
end_epoch = time.time()

after_cpu = resource.getrusage(resource.RUSAGE_SELF)
after_io = proc_io()
after_mem = meminfo()

latencies = [r[3] for r in rows]

summary = {
    "mode": mode,
    "file": str(path),
    "size_mib": size_mib,
    "block_bytes": BLOCK,
    "start_epoch": start_epoch,
    "end_epoch": end_epoch,
    "wall_s": wall,
    "user_s": after_cpu.ru_utime - before_cpu.ru_utime,
    "sys_s": after_cpu.ru_stime - before_cpu.ru_stime,
    "throughput_mib_s": total / MIB / wall,
    "p50_write_ms": percentile(latencies, 0.50),
    "p99_write_ms": percentile(latencies, 0.99),
    "max_write_ms": max(latencies),
    "wchar_delta": after_io["wchar"] - before_io["wchar"],
    "write_bytes_delta": (
        after_io["write_bytes"] - before_io["write_bytes"]
    ),
    "dirty_before_kib": before_mem["Dirty"],
    "dirty_after_kib": after_mem["Dirty"],
    "writeback_before_kib": before_mem["Writeback"],
    "writeback_after_kib": after_mem["Writeback"],
}

with open(str(prefix) + "-latency.csv", "w") as f:
    writer = csv.writer(f)

    writer.writerow([
        "timestamp",
        "elapsed_s",
        "cumulative_bytes",
        "write_latency_ms",
    ])

    writer.writerows(rows)

with open(str(prefix) + "-summary.json", "w") as f:
    json.dump(summary, f, indent=2)

print(json.dumps(summary, indent=2))