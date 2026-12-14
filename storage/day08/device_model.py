from pathlib import Path
import csv

OUT = Path("throughput-table.csv")

BLOCKS_KIB = (4, 16, 256, 1024)
IOPS_VALUES = (100, 1_000, 10_000, 100_000)

def mb_per_s(iops, block_bytes):
    return iops * block_bytes / 1_000_000

# 1. Generate theoretical throughput table
with OUT.open("w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow([
        "block_KiB", "IOPS",
        "MB_per_s", "MiB_per_s"
    ])

    for block in BLOCKS_KIB:
        for iops in IOPS_VALUES:
            bytes_per_second = iops * block * 1024

            writer.writerow([
                block, iops,
                f"{bytes_per_second / 1_000_000:.2f}",
                f"{bytes_per_second / (1024**2):.2f}",
            ])

assert abs(mb_per_s(100_000, 4096) - 409.6) < 1e-9
assert abs(mb_per_s(10_000, 256 * 1024) - 2621.44) < 1e-9

# 2. Simplified HDD random-read model
rpm = 7200
seek_ms = 4.0
transfer_MB_s = 200.0
block_bytes = 4 * 1024

rotation_ms = (60_000 / rpm) / 2
transfer_ms = (
    block_bytes / (transfer_MB_s * 1_000_000)
) * 1000

hdd_random_ms = seek_ms + rotation_ms + transfer_ms
hdd_iops = 1000 / hdd_random_ms

print("MODEL ONLY — NOT DEVICE MEASUREMENTS")

print(
    f"HDD random 4KiB: {hdd_random_ms:.3f} ms, "
    f"{hdd_iops:.1f} IOPS, "
    f"{mb_per_s(hdd_iops, block_bytes):.3f} MB/s"
)

# 3. Hypothetical SSD, QD=1
ssd_latency_us = 80.0
ssd_serial_iops = 1_000_000 / ssd_latency_us

print(
    f"SSD hypothetical 4KiB: "
    f"{ssd_serial_iops:,.0f} IOPS, "
    f"{mb_per_s(ssd_serial_iops, block_bytes):.2f} MB/s"
)

print(f"Saved: {OUT} (16 rows)")