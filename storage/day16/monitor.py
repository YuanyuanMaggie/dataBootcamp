import csv
import sys
import time

FIELDS = [
    "MemAvailable",
    "Cached",
    "Dirty",
    "Writeback",
]

def read_meminfo():
    result = {}

    with open("/proc/meminfo") as f:
        for line in f:
            parts = line.split()
            key = parts[0].rstrip(":")

            if key in FIELDS:
                result[key] = int(parts[1])

    return result


def read_vmstat():
    with open("/proc/vmstat") as f:
        values = dict(line.split() for line in f)

    return {
        "nr_dirtied": int(values["nr_dirtied"]),
        "nr_written": int(values["nr_written"]),
    }


writer = csv.writer(sys.stdout)

writer.writerow([
    "timestamp",
    "available_kib",
    "cached_kib",
    "dirty_kib",
    "writeback_kib",
    "nr_dirtied",
    "nr_written",
])

sys.stdout.flush()

while True:
    mem = read_meminfo()
    vm = read_vmstat()

    writer.writerow([
        time.time(),
        mem["MemAvailable"],
        mem["Cached"],
        mem["Dirty"],
        mem["Writeback"],
        vm["nr_dirtied"],
        vm["nr_written"],
    ])

    sys.stdout.flush()
    time.sleep(0.2)