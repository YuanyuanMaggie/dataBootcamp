import csv
import os
import random
import resource
import time
from pathlib import Path

N = 2048
BS = 4096
REPS = 3

ROOT = Path("metadata-test")
ROOT.mkdir(exist_ok=False)

# 两组 workload 使用相同的 payload
PAYLOAD = random.Random(42).randbytes(BS)
rows = []


def proc_io():
    with open("/proc/self/io") as f:
        return {
            k: int(v)
            for k, v in (
                line.split(":") for line in f
            )
        }


def measure(mode, rep, phase, operations, byte_count, fn):
    io_before = proc_io()
    cpu_before = resource.getrusage(resource.RUSAGE_SELF)

    start = time.perf_counter()
    fn()
    elapsed = time.perf_counter() - start

    cpu_after = resource.getrusage(resource.RUSAGE_SELF)
    io_after = proc_io()

    row = {
        "mode": mode,
        "rep": rep,
        "phase": phase,
        "operations": operations,
        "app_bytes": byte_count,
        "wall_ms": elapsed * 1000,
        "user_ms": (
            cpu_after.ru_utime - cpu_before.ru_utime
        ) * 1000,
        "sys_ms": (
            cpu_after.ru_stime - cpu_before.ru_stime
        ) * 1000,
        "ops_per_sec": operations / elapsed,
        "mib_per_sec": byte_count / elapsed / 2**20,
        "proc_read_bytes": (
            io_after["read_bytes"] - io_before["read_bytes"]
        ),
        "proc_write_bytes": (
            io_after["write_bytes"] - io_before["write_bytes"]
        ),
    }

    rows.append(row)

    print(
        mode, rep, phase,
        f"wall={row['wall_ms']:.2f} ms",
        f"ops/s={row['ops_per_sec']:.0f}",
        flush=True
    )


def run(mode, rep):
    directory = ROOT / f"{mode}-{rep}"
    directory.mkdir()

    if mode == "many":
        paths = [
            directory / f"{i:05d}.bin"
            for i in range(N)
        ]
    else:
        paths = [directory / "large.bin"]

    def create():
        for path in paths:
            fd = os.open(
                path,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                0o600
            )
            try:
                count = 1 if mode == "many" else N
                for _ in range(count):
                    assert os.write(fd, PAYLOAD) == BS
            finally:
                os.close(fd)

    def metadata():
        total = sum(os.stat(p).st_size for p in paths)
        assert total == N * BS

    def read():
        total = 0
        for path in paths:
            fd = os.open(path, os.O_RDONLY)
            try:
                while True:
                    data = os.read(fd, BS)
                    if not data:
                        break
                    total += len(data)
            finally:
                os.close(fd)
        assert total == N * BS

    measure(
        mode, rep, "create",
        len(paths), N * BS, create
    )

    measure(
        mode, rep, "stat",
        len(paths), 0, metadata
    )

    measure(
        mode, rep, "read",
        N, N * BS, read
    )


for rep in range(1, REPS + 1):
    order = (
        ["many", "one"] if rep % 2
        else ["one", "many"]
    )

    for mode in order:
        run(mode, rep)


with open("metadata-results.csv", "w", newline="") as f:
    writer = csv.DictWriter(
        f, fieldnames=list(rows[0])
    )
    writer.writeheader()
    writer.writerows(rows)