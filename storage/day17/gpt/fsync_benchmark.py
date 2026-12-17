
import csv
import hashlib
import math
import os
import random
import resource
import tempfile
import time

from pathlib import Path

BLOCK_SIZE = 4096
N = 4099
BATCH_SIZE = 32
REPS = 3
SEED = 42

MODES = ["buffered", "per_record", "batch"]


def make_records(n):
    rng = random.Random(SEED)
    return [
        i.to_bytes(8, "little")
        + rng.randbytes(BLOCK_SIZE - 8)
        for i in range(n)
    ]


def write_all(fd, data):
    """Handle partial writes correctly."""
    remaining = memoryview(data)

    while remaining:
        written = os.write(fd, remaining)
        if written <= 0:
            raise OSError("Incomplete write")
        remaining = remaining[written:]


def percentile(values, p):
    """Nearest-rank percentile."""
    values = sorted(values)
    index = max(0, math.ceil(len(values) * p) - 1)
    return values[index]


def write_records(fd, records, mode, on_ack):
    if mode not in MODES:
        raise ValueError(mode)

    pending = []
    sync_count = 0

    def commit_pending():
        nonlocal sync_count

        # Errors propagate. No ACK if fsync fails.
        os.fsync(fd)
        sync_count += 1

        ack_time = time.perf_counter_ns()

        for seq, start in pending:
            on_ack(seq, start, ack_time)

        pending.clear()

    for seq, record in enumerate(records):
        start = time.perf_counter_ns()
        write_all(fd, record)

        if mode == "buffered":
            on_ack(seq, start, time.perf_counter_ns())
            continue

        pending.append((seq, start))

        if mode == "per_record":
            commit_pending()

        elif len(pending) >= BATCH_SIZE:
            commit_pending()

    # Flush the final partial batch.
    if pending:
        commit_pending()

    return sync_count


def run_one(path, records, expected_hash, mode, rep):
    # Create an exclusive experiment file.
    fd = os.open(
        path,
        os.O_CREAT | os.O_EXCL | os.O_WRONLY,
        0o600,
    )

    acks = []

    def on_ack(seq, start, end):
        acks.append((seq, start, end))

    try:
        # Setup: outside the timed section.
        os.fsync(fd)

        dir_fd = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)

        cpu0 = resource.getrusage(resource.RUSAGE_SELF)
        t0 = time.perf_counter_ns()

        sync_count = write_records(
            fd, records, mode, on_ack
        )

        t1 = time.perf_counter_ns()
        cpu1 = resource.getrusage(resource.RUSAGE_SELF)

        # Measure deferred synchronization separately.
        drain_ms = 0.0
        if mode == "buffered":
            d0 = time.perf_counter_ns()
            os.fsync(fd)
            drain_ms = (
                time.perf_counter_ns() - d0
            ) / 1e6

    finally:
        os.close(fd)

    # Verify outside the benchmark timing window.
    with path.open("rb") as f:
        actual_hash = hashlib.file_digest(
            f, "sha256"
        ).hexdigest()

    expected_bytes = len(records) * BLOCK_SIZE

    if actual_hash != expected_hash:
        raise ValueError("Content verification failed")

    if path.stat().st_size != expected_bytes:
        raise ValueError("File size mismatch")

    if [a[0] for a in acks] != list(range(len(records))):
        raise ValueError("Missing or duplicated ACK")

    latencies = [
        (end - start) / 1e6
        for _, start, end in acks
    ]

    raw_path = path.with_suffix(".csv")

    with raw_path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "seq", "start_ns",
            "ack_ns", "ack_latency_ms"
        ])

        for (seq, start, end), latency in zip(
            acks, latencies
        ):
            w.writerow([seq, start, end, latency])

    wall_s = (t1 - t0) / 1e9
    total_s = wall_s + drain_ms / 1000

    return {
        "mode": mode,
        "rep": rep,
        "records": len(records),
        "bytes": expected_bytes,
        "wall_s": wall_s,
        "user_s": cpu1.ru_utime - cpu0.ru_utime,
        "sys_s": cpu1.ru_stime - cpu0.ru_stime,
        "ack_records_s": len(records) / wall_s,
        "ack_mib_s": expected_bytes / 2**20 / wall_s,
        "p50_ack_ms": percentile(latencies, 0.50),
        "p99_ack_ms": percentile(latencies, 0.99),
        "timed_fsync_calls": sync_count,
        "final_drain_ms": drain_ms,
        "total_sync_wall_s": total_s,
        "total_sync_mib_s": expected_bytes / 2**20 / total_s,
        "sha256": actual_hash,
        "verified": True,
        "error": "",
    }


def main():
    results = Path("results")
    results.mkdir(exist_ok=True)

    root = Path(tempfile.mkdtemp(
        prefix="run-", dir=results
    ))

    records = make_records(N)
    expected_hash = hashlib.sha256(
        b"".join(records)
    ).hexdigest()

    rows = []

    for rep in range(REPS):
        order = MODES[rep:] + MODES[:rep]

        for mode in order:
            path = root / f"{mode}-{rep}.bin"

            try:
                row = run_one(
                    path, records, expected_hash,
                    mode, rep
                )
            except Exception as e:
                row = {
                    "mode": mode,
                    "rep": rep,
                    "verified": False,
                    "error": repr(e),
                }

            rows.append(row)
            print(row, flush=True)

    fields = list(dict.fromkeys(
        key for row in rows for key in row
    ))

    with (root / "fsync-results.csv").open(
        "w", newline=""
    ) as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    print("Results directory:", root)

    if not all(row["verified"] for row in rows):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
