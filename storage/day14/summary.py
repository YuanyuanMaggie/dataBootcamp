import csv
import sys
import statistics as st
from collections import defaultdict

groups = defaultdict(list)

with open(sys.argv[1]) as f:
    for row in csv.DictReader(f):
        groups[int(row["qd"])].append(row)

print(
    "QD | IOPS | MiB/s | Mean clat ms | "
    "Median p99 ms | Worst p99 ms | "
    "Est. inflight | IOPS spread %"
)

for qd, rows in sorted(groups.items()):

    def values(key):
        return [float(r[key]) for r in rows]

    iops = values("iops")
    mean_iops = st.mean(iops)
    p99 = values("clat_p99_ms")

    spread = (
        (max(iops) - min(iops))
        / mean_iops * 100
    )

    print(
        f"{qd:2d} | "
        f"{mean_iops:8.1f} | "
        f"{st.mean(values('mib_s')):7.2f} | "
        f"{st.mean(values('mean_clat_ms')):8.3f} | "
        f"{st.median(p99):8.3f} | "
        f"{max(p99):8.3f} | "
        f"{st.mean(values('estimated_inflight_clat')):6.2f} | "
        f"{spread:6.2f}"
    )