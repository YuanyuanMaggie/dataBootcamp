import csv
import json
import statistics
import sys
from pathlib import Path

root = Path(sys.argv[1])
rows = []

for path in sorted(root.glob("*-rep*.json")):
    with path.open() as f:
        data = json.load(f)

    job = data["jobs"][0]
    workload, rep = path.stem.rsplit("-rep", 1)

    direction = "write" if "write" in workload else "read"
    block_kib = 16 if "16k" in workload else 4

    io = job[direction]
    clat = io["clat_ns"]
    pct = clat["percentile"]

    bw_mib = io["bw_bytes"] / 1024**2
    calculated_bw = io["iops"] * block_kib / 1024

    assert job["error"] == 0, path
    assert io["total_ios"] > 0, path
    assert io["short_ios"] == 0, path
    assert io["drop_ios"] == 0, path

    assert abs(bw_mib - calculated_bw) / bw_mib < 0.02

    rows.append({
        "workload": workload,
        "rep": int(rep),
        "block_kib": block_kib,
        "iops": io["iops"],
        "bw_mib_s": bw_mib,
        "io_mib": io["io_bytes"] / 1024**2,
        "total_ios": io["total_ios"],
        "runtime_ms": io["runtime"],
        "mean_us": clat["mean"] / 1000,
        "p50_us": pct["50.000000"] / 1000,
        "p95_us": pct["95.000000"] / 1000,
        "p99_us": pct["99.000000"] / 1000,
        "p999_us": pct["99.900000"] / 1000,
        "usr_cpu_pct": job["usr_cpu"],
        "sys_cpu_pct": job["sys_cpu"],
        "depth1_pct": job["iodepth_level"]["1"],
        "error": job["error"],
    })

assert len(rows) == 15, f"Expected 15 runs, got {len(rows)}"

output = root / "random-results.csv"

with output.open("w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

for workload in sorted({r["workload"] for r in rows}):
    group = [r for r in rows if r["workload"] == workload]

    iops = [r["iops"] for r in group]
    mean_iops = statistics.mean(iops)

    mean_bw = statistics.mean(r["bw_mib_s"] for r in group)
    median_p99 = statistics.median(r["p99_us"] for r in group)

    spread = (max(iops) - min(iops)) / mean_iops * 100

    print(
        f"{workload:22s} "
        f"IOPS={mean_iops:9.1f} "
        f"MiB/s={mean_bw:8.2f} "
        f"median-p99={median_p99:9.1f} us "
        f"spread={spread:6.2f}%"
    )

print(f"\nCSV saved to: {output}")