import csv
import json
import sys
from pathlib import Path
from collections import defaultdict
from statistics import mean, median

run_dir = Path(sys.argv[1])
rows = []
expected_bytes = 1024 ** 3

for path in sorted(run_dir.glob("seq-*-r*.json")):
    with path.open() as f:
        data = json.load(f)

    job = data["jobs"][0]

    if job["error"] != 0:
        print(f"ERROR: {path.name}")
        continue

    name = job["jobname"]
    direction = "read" if "-read-" in name else "write"
    bs_kib = 256 if "256k" in name else 4

    stats = job[direction]
    latency = stats["lat_ns"]
    pct = latency["percentile"]

    bw_bytes = stats.get("bw_bytes", stats["bw"] * 1024)

    row = {
        "workload": name,
        "repeat": path.stem.rsplit("-r", 1)[1],
        "bs_kib": bs_kib,
        "io_bytes": stats["io_bytes"],
        "total_ios": stats["total_ios"],
        "iops": stats["iops"],
        "bw_mib_s": bw_bytes / 1024 ** 2,
        "runtime_s": stats["runtime"] / 1000,
        "mean_us": latency["mean"] / 1000,
        "p50_us": pct["50.000000"] / 1000,
        "p99_us": pct["99.000000"] / 1000,
        "usr_cpu_pct": job["usr_cpu"],
        "sys_cpu_pct": job["sys_cpu"],
        "full_size": stats["io_bytes"] == expected_bytes,
    }

    rows.append(row)

if not rows:
    raise SystemExit("No valid fio results found")

output = run_dir / "seq-results.csv"

with output.open("w") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

groups = defaultdict(list)

for row in rows:
    groups[row["workload"]].append(row)

print(
    f"{'Workload':<24} {'Runs':>4} "
    f"{'IOPS':>10} {'MiB/s':>10} "
    f"{'Median p99(us)':>15} {'BW spread %':>12}"
)

for name, group in sorted(groups.items()):
    valid = [r for r in group if r["full_size"]]

    if not valid:
        print(f"{name}: no full-size runs")
        continue

    bws = [r["bw_mib_s"] for r in valid]
    spread = (max(bws) - min(bws)) / mean(bws) * 100

    print(
        f"{name:<24} {len(valid):>4} "
        f"{mean(r['iops'] for r in valid):>10.1f} "
        f"{mean(bws):>10.2f} "
        f"{median(r['p99_us'] for r in valid):>15.1f} "
        f"{spread:>12.1f}"
    )

print(f"\nCSV saved: {output}")

for row in rows:
    if not row["full_size"]:
        print("WARNING: Incomplete data transfer:", row["workload"],
              row["repeat"])