import os
import sys
import time

MIB = 1024 * 1024
path = sys.argv[1]


def read_bytes():
    with open("/proc/self/io") as f:
        for line in f:
            if line.startswith("read_bytes:"):
                return int(line.split()[1])


for rep in range(1, 4):
    before = read_bytes()
    start = time.perf_counter()
    total = 0

    fd = os.open(path, os.O_RDONLY)

    try:
        while True:
            data = os.read(fd, MIB)

            if not data:
                break

            total += len(data)
    finally:
        os.close(fd)

    wall = time.perf_counter() - start
    after = read_bytes()

    print(
        f"rep={rep}, "
        f"size_mib={total / MIB:.1f}, "
        f"wall_s={wall:.4f}, "
        f"throughput={total / MIB / wall:.1f} MiB/s, "
        f"read_bytes={after - before}"
    )