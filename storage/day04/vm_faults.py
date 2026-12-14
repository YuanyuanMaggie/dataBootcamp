
import csv
import mmap
import os
import resource
import sys
import tempfile
import time
from pathlib import Path

RUN = int(sys.argv[1])
SIZE = 64 * 1024 * 1024  # 64 MiB
PAGE = os.sysconf("SC_PAGE_SIZE")
OUT = Path("vm-faults.csv")


def proc_value(path, key):
    with open(path) as f:
        for line in f:
            if line.startswith(key + ":"):
                return int(line.split()[1])
    raise RuntimeError(f"Missing {key} in {path}")


def snapshot():
    r = resource.getrusage(resource.RUSAGE_SELF)
    return (
        r.ru_minflt,
        r.ru_majflt,
        r.ru_utime,
        r.ru_stime,
        proc_value("/proc/self/status", "VmRSS"),
        proc_value("/proc/self/io", "read_bytes"),
    )


rows = []


def measure(label, action):
    before = snapshot()
    start = time.perf_counter()
    checksum = action()
    wall = 1000 * (time.perf_counter() - start)
    after = snapshot()

    rows.append({
        "run": RUN,
        "phase": label,
        "size_mib": 64,
        "page_bytes": PAGE,
        "wall_ms": round(wall, 3),
        "user_ms": round(
            1000 * (after[2] - before[2]), 3
        ),
        "sys_ms": round(
            1000 * (after[3] - before[3]), 3
        ),
        "minor": after[0] - before[0],
        "major": after[1] - before[1],
        "rss_delta_kib": after[4] - before[4], # 本阶段 Resident Set Size 变化
        "proc_read_bytes": after[5] - before[5], # Linux 进程 I/O 计数中的存储读取字节变化
        "checksum": checksum,
    })


def touch_write(mm):
    for i in range(0, SIZE, PAGE):
        mm[i] = 1
    return SIZE // PAGE


def touch_read(mm):
    total = 0
    for i in range(0, SIZE, PAGE):
        total += mm[i]
    return total


# A: 匿名私有内存映射。
# 首次写入通常需要分配物理页。
with mmap.mmap(
    -1,
    SIZE,
    flags=mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS,
    prot=mmap.PROT_READ | mmap.PROT_WRITE,
) as mm:
    measure(
        "anon_first_write",
        lambda: touch_write(mm)
    )
    measure(
        "anon_repeat_write",
        lambda: touch_write(mm)
    )


# B: 文件映射。
# 先写入安全临时文件，通常使内容留在 Page Cache。
with tempfile.TemporaryFile(dir=".") as f:
    chunk = b"A" * (1024 * 1024)

    for _ in range(SIZE // len(chunk)):
        f.write(chunk)

    f.flush()  # 不调用 fsync，不测试 durability。

    with mmap.mmap(
        f.fileno(),
        SIZE,
        access=mmap.ACCESS_READ
    ) as mm:
        measure(
            "file_first_read",
            lambda: touch_read(mm)
        )
        measure(
            "file_repeat_read",
            lambda: touch_read(mm)
        )


# 将每次运行的原始观测结果追加到 CSV。
fields = list(rows[0])

with OUT.open("a", newline="") as f:
    writer = csv.DictWriter(f, fields)
    if f.tell() == 0:
        writer.writeheader()
    writer.writerows(rows)

for row in rows:
    print(row)
