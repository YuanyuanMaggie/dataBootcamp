import csv
import json
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
rows = []

for path in sorted(root.glob("qd*_r*.json")):
    match = re.fullmatch(
        r"qd(\d+)_r(\d+)", path.stem
    )
    qd, rep = map(int, match.groups())

    data = json.loads(path.read_text())
    job = data["jobs"][0]
    read = job["read"]

    if job["error"] != 0:
        raise RuntimeError(f"Failed job: {path}")

    if read["total_ios"] <= 0:
        raise RuntimeError(f"No completed I/O: {path}")

    clat = read["clat_ns"]
    lat = read["lat_ns"]
    depth = job["iodepth_level"]

    iops = read["iops"]
    mean_clat_ms = clat["mean"] / 1e6

    rows.append({
        "qd": qd,
        "rep": rep,
        "iops": iops,
        "mib_s": read["bw_bytes"] / 2**20,
        "total_ios": read["total_ios"],
        "runtime_ms": read["runtime"],
        "mean_clat_ms": mean_clat_ms,
        "clat_p50_ms":
            clat["percentile"]["50.000000"] / 1e6,
        "clat_p99_ms":
            clat["percentile"]["99.000000"] / 1e6,
        "mean_lat_ms": lat["mean"] / 1e6,
        "lat_p99_ms":
            lat["percentile"]["99.000000"] / 1e6,
        "estimated_inflight_clat":
            iops * clat["mean"] / 1e9,
        "target_depth_bucket_pct":
            depth.get(str(qd), 0),
        "depth_distribution":
            json.dumps(depth, sort_keys=True),
        "usr_cpu": job["usr_cpu"],
        "sys_cpu": job["sys_cpu"]
    })

if len(rows) != 15:
    raise RuntimeError(
        f"Expected 15 results, found {len(rows)}"
    )

rows.sort(key=lambda r: (r["qd"], r["rep"]))

output = root / "qd-results.csv"

with output.open("w", newline="") as f:
    writer = csv.DictWriter(
        f, fieldnames=rows[0].keys()
    )
    writer.writeheader()
    writer.writerows(rows)

print(f"Saved {len(rows)} results to {output}")