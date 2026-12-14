import csv
import json
import sys
from pathlib import Path

run = Path(sys.argv[1])

with open(run / "meminfo.csv") as f:
    samples = list(csv.DictReader(f))

columns = [
    "run",
    "throughput_mib_s",
    "wall_s",
    "user_s",
    "sys_s",
    "p50_write_ms",
    "p99_write_ms",
    "max_write_ms",
    "peak_dirty_mib",
    "peak_writeback_mib",
    "write_bytes_delta",
]

writer = csv.writer(sys.stdout)
writer.writerow(columns)

for path in sorted(run.glob("*-summary.json")):
    d = json.loads(path.read_text())

    window = [
        row for row in samples
        if d["start_epoch"]
        <= float(row["timestamp"])
        <= d["end_epoch"] + 45
    ]

    peak_dirty = max(
        (int(row["dirty_kib"]) for row in window),
        default=None,
    )

    peak_wb = max(
        (int(row["writeback_kib"]) for row in window),
        default=None,
    )

    writer.writerow([
        path.stem,
        round(d["throughput_mib_s"], 3),
        round(d["wall_s"], 4),
        round(d["user_s"], 4),
        round(d["sys_s"], 4),
        round(d["p50_write_ms"], 4),
        round(d["p99_write_ms"], 4),
        round(d["max_write_ms"], 4),
        round(peak_dirty / 1024, 2)
            if peak_dirty is not None else "",
        round(peak_wb / 1024, 2)
            if peak_wb is not None else "",
        d["write_bytes_delta"],
    ])