import csv
import os
import resource
import sys
import time
from pathlib import Path

path = Path(sys.argv[1])
output = Path("pagecache-results.csv")
chunk = 1024 * 1024  # 1 MiB per read()

def io_counters():
    lines = Path("/proc/self/io").read_text().splitlines()
    return {
        k: int(v.strip())
        for k, v in (line.split(":", 1) for line in lines)
    }

rows = []
fd = os.open(path, os.O_RDONLY)

try:
    for trial in range(1, 4):
        for mode in ("evict_attempt", "warm"):
            if mode == "evict_attempt":
                os.posix_fadvise(
                    fd, 0, 0, os.POSIX_FADV_DONTNEED
                )

            os.lseek(fd, 0, os.SEEK_SET)

            before = io_counters()
            cpu_before = resource.getrusage(
                resource.RUSAGE_SELF
            )
            start = time.perf_counter()

            total = 0
            calls = 0

            while True:
                data = os.read(fd, chunk)
                if not data:
                    break
                total += len(data)
                calls += 1

            elapsed = time.perf_counter() - start
            cpu_after = resource.getrusage(
                resource.RUSAGE_SELF
            )
            after = io_counters()

            rows.append({
                "trial": trial,
                "mode": mode,
                "app_bytes": total,
                "read_calls": calls,
                "rchar_delta":
                    after["rchar"] - before["rchar"],
                "proc_read_bytes":
                    after["read_bytes"] - before["read_bytes"],
                "wall_s": round(elapsed, 6),
                "user_s": round(
                    cpu_after.ru_utime - cpu_before.ru_utime, 6
                ),
                "sys_s": round(
                    cpu_after.ru_stime - cpu_before.ru_stime, 6
                ),
                "app_MiBps": round(
                    total / 2**20 / elapsed, 2
                ),
            })
finally:
    os.close(fd)

with output.open("w", newline="") as f:
    writer = csv.DictWriter(
        f, fieldnames=list(rows[0])
    )
    writer.writeheader()
    writer.writerows(rows)

for row in rows:
    print(row)