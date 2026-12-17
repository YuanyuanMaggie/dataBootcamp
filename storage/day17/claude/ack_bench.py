#!/usr/bin/env python3
"""Day 17 ACK-policy durability benchmark (Python standard library only).

Compares three ACK policies on an identical, deterministic single-writer
append workload:

  buffered    ACK immediately after a successful full write().
  per_record  ACK only after fsync() of that record succeeds.
  batch       ACK all pending records only after one fsync() succeeds
              (batch size 32 by default; the final partial batch is flushed).

What "ACK" means here: the application has completed its policy step. It is
NOT evidence of power-loss durability. Readback verification reads through the
page cache and only proves application-level content correctness.
"""

import argparse
import csv
import datetime
import hashlib
import json
import math
import os
import platform
import random
import resource
import struct
import subprocess
import sys
import time

SEED = 42
RECORD_SIZE = 4096
NUM_RECORDS = 4099
BATCH_SIZE = 32
REPS = 3
MODES = ("buffered", "per_record", "batch")
HEADER = struct.Struct("<Q")  # 8-byte little-endian record index

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT_ROOT = os.path.join(HERE, "runs")

now_ns = time.perf_counter_ns


class ShortWriteError(OSError):
    """write() returned 0 (or a negative count) before all bytes were written."""


# --------------------------------------------------------------------------
# Workload
# --------------------------------------------------------------------------

def make_records(n=NUM_RECORDS, size=RECORD_SIZE, seed=SEED):
    """Deterministic records: 8-byte index header + seeded random payload."""
    if size < HEADER.size:
        raise ValueError(f"record size must be >= {HEADER.size}")
    rng = random.Random(seed)
    return [HEADER.pack(i) + rng.randbytes(size - HEADER.size) for i in range(n)]


def stream_sha256(records):
    h = hashlib.sha256()
    for r in records:
        h.update(r)
    return h.hexdigest()


# --------------------------------------------------------------------------
# I/O layer (injectable for tests)
# --------------------------------------------------------------------------

class IOBackend:
    """Counts write/fsync calls. Subclasses override _write/_fsync to inject faults."""

    def __init__(self):
        self.write_calls = 0
        self.bytes_written = 0
        self.fsync_calls = 0
        self.fsync_errors = 0

    def _write(self, fd, buf):
        return os.write(fd, buf)

    def _fsync(self, fd):
        os.fsync(fd)

    def write(self, fd, buf):
        self.write_calls += 1
        n = self._write(fd, buf)
        if n > 0:
            self.bytes_written += n
        return n

    def fsync(self, fd):
        self.fsync_calls += 1
        try:
            self._fsync(fd)
        except OSError:
            self.fsync_errors += 1
            raise


def write_all(fd, data, io):
    """Write every byte of data, looping over partial writes.

    os.write already retries EINTR (PEP 475). A return value of 0 means no
    progress is possible, so it is an error rather than an infinite loop.
    """
    view = memoryview(data)
    total = 0
    while total < len(view):
        n = io.write(fd, view[total:])
        if n is None or n <= 0:
            raise ShortWriteError(f"write returned {n!r} after {total}/{len(view)} bytes")
        total += n
    return total


def prepare_file(path):
    """Create the experiment file and make its existence durable (untimed)."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    try:
        os.fsync(fd)
        dfd = os.open(os.path.dirname(os.path.abspath(path)), os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except BaseException:
        os.close(fd)
        raise
    return fd


# --------------------------------------------------------------------------
# One run
# --------------------------------------------------------------------------

def percentile(sorted_vals, p):
    """Nearest-rank percentile on an already sorted list."""
    if not sorted_vals:
        return None
    k = max(1, math.ceil(p / 100.0 * len(sorted_vals)))
    return sorted_vals[k - 1]


def run_mode(mode, records, path, io=None, batch_size=BATCH_SIZE, expected_stream=None):
    """Run one mode. Returns (summary_dict, per_record_rows).

    Never raises for I/O failures inside the timed section: they are recorded
    in summary['status'] / summary['error'].
    """
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode!r}")
    if batch_size < 1:
        raise ValueError("batch_size must be >= 1")
    io = io or IOBackend()
    n = len(records)
    record_size = len(records[0]) if records else 0
    if expected_stream is None:
        expected_stream = b"".join(records)

    submit = [0] * n
    ack = [0] * n
    acked = [False] * n
    batch_of = [-1] * n
    status, error = "ok", ""

    fd = prepare_file(path)  # untimed: create + fsync file + fsync dir
    pending = []
    batch_id = 0
    ru0 = resource.getrusage(resource.RUSAGE_SELF)
    t_start = now_ns()
    try:
        for i, rec in enumerate(records):
            submit[i] = now_ns()
            write_all(fd, rec, io)
            if mode == "buffered":
                ack[i] = now_ns()
                acked[i] = True
            elif mode == "per_record":
                batch_of[i] = i
                io.fsync(fd)  # raises on failure -> record i is never ACKed
                ack[i] = now_ns()
                acked[i] = True
            else:  # batch
                batch_of[i] = batch_id
                pending.append(i)
                if len(pending) == batch_size or i == n - 1:
                    io.fsync(fd)  # raises -> no pending record is ACKed
                    t = now_ns()
                    for j in pending:
                        ack[j] = t
                        acked[j] = True
                    pending = []
                    batch_id += 1
    except Exception as e:  # recorded, not swallowed silently
        status, error = "failed", f"{type(e).__name__}: {e}"
    t_end = now_ns()
    ru1 = resource.getrusage(resource.RUSAGE_SELF)
    ack_fsync_count = io.fsync_calls
    ack_fsync_errors = io.fsync_errors

    # Final fsync, timed separately: exposes work deferred by buffered ACKs.
    # Skipped after a failed run: a retry after fsync failure proves nothing.
    final_fsync_s, final_fsync_ok = None, None
    if status == "ok":
        tf0 = now_ns()
        try:
            io.fsync(fd)
            final_fsync_ok = True
        except OSError as e:
            final_fsync_ok = False
            status, error = "failed_final_fsync", f"{type(e).__name__}: {e}"
        final_fsync_s = (now_ns() - tf0) / 1e9
    os.close(fd)

    # Validation, outside the performance window.
    with open(path, "rb") as f:
        data = f.read()
    n_acked = sum(acked)
    acked_bytes = n_acked * record_size  # ACKs are always a prefix (single writer)
    file_sha = hashlib.sha256(data).hexdigest()
    expected_sha = hashlib.sha256(expected_stream).hexdigest()
    verify_ok = data == expected_stream
    acked_prefix_ok = data[:acked_bytes] == expected_stream[:acked_bytes]

    lat_us = sorted((ack[i] - submit[i]) / 1e3 for i in range(n) if acked[i])
    wall_s = (t_end - t_start) / 1e9
    summary = {
        "mode": mode,
        "status": status,
        "error": error,
        "records_total": n,
        "records_acked": n_acked,
        "record_size": record_size,
        "batch_size": batch_size if mode == "batch" else (1 if mode == "per_record" else ""),
        "bytes_written": io.bytes_written,
        "write_calls": io.write_calls,
        "fsync_count": ack_fsync_count,
        "fsync_errors": ack_fsync_errors,
        "wall_s": wall_s,
        "user_s": ru1.ru_utime - ru0.ru_utime,
        "sys_s": ru1.ru_stime - ru0.ru_stime,
        "ack_throughput_rec_s": n_acked / wall_s if wall_s > 0 else None,
        "ack_throughput_mib_s": acked_bytes / wall_s / 2**20 if wall_s > 0 else None,
        "lat_p50_us": percentile(lat_us, 50),
        "lat_p99_us": percentile(lat_us, 99),
        "lat_max_us": lat_us[-1] if lat_us else None,
        "final_fsync_s": final_fsync_s,
        "final_fsync_ok": final_fsync_ok,
        "file_size": len(data),
        "file_sha256": file_sha,
        "expected_sha256": expected_sha,
        "verify_ok": verify_ok,
        "acked_prefix_ok": acked_prefix_ok,
    }
    rows = [
        {
            "record_idx": i,
            "batch_id": batch_of[i],
            "t_submit_ns": submit[i] - t_start if submit[i] else "",
            "t_ack_ns": ack[i] - t_start if acked[i] else "",
            "ack_latency_us": (ack[i] - submit[i]) / 1e3 if acked[i] else "",
            "acked": int(acked[i]),
        }
        for i in range(n)
    ]
    return summary, rows


# --------------------------------------------------------------------------
# Experiment
# --------------------------------------------------------------------------

SUMMARY_FIELDS = ["run_id", "rep", "order_pos", "path"] + [
    "mode", "status", "error", "records_total", "records_acked", "record_size",
    "batch_size", "bytes_written", "write_calls", "fsync_count", "fsync_errors",
    "wall_s", "user_s", "sys_s", "ack_throughput_rec_s", "ack_throughput_mib_s",
    "lat_p50_us", "lat_p99_us", "lat_max_us", "final_fsync_s", "final_fsync_ok",
    "file_size", "file_sha256", "expected_sha256", "verify_ok", "acked_prefix_ok",
]
RAW_FIELDS = ["run_id", "mode", "rep", "record_idx", "batch_id",
              "t_submit_ns", "t_ack_ns", "ack_latency_us", "acked"]


def run_order(rep):
    """Rotate mode order per repetition: B,P,C -> P,C,B -> C,B,P."""
    k = rep % len(MODES)
    return MODES[k:] + MODES[:k]


def find_mount(path):
    path = os.path.realpath(path)
    best = None
    try:
        with open("/proc/mounts") as f:
            for line in f:
                dev, mnt, fstype, opts = line.split()[:4]
                mnt = mnt.replace("\\040", " ")
                if (path == mnt or path.startswith(mnt.rstrip("/") + "/")) and (
                        best is None or len(mnt) > len(best["mount"])):
                    best = {"device": dev, "mount": mnt, "fstype": fstype, "options": opts}
    except OSError as e:
        return {"error": str(e)}
    return best


def git_commit():
    try:
        return subprocess.run(["git", "-C", HERE, "rev-parse", "HEAD"], capture_output=True,
                              text=True, timeout=5).stdout.strip()
    except Exception as e:
        return f"unavailable: {e}"


def run_experiment(out_root=DEFAULT_OUT_ROOT, n=NUM_RECORDS, size=RECORD_SIZE, seed=SEED,
                   reps=REPS, batch_size=BATCH_SIZE, io_factory=None, quiet=False):
    """Run all modes x reps into a NEW run directory. Returns (run_dir, summaries)."""
    os.makedirs(out_root, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    run_dir = os.path.join(out_root, f"run-{stamp}")
    os.makedirs(run_dir, exist_ok=False)  # never reuse an existing directory

    records = make_records(n, size, seed)
    expected_stream = b"".join(records)
    env = {
        "utc_start": stamp,
        "argv": sys.argv,
        "python": sys.version,
        "uname": platform.uname()._asdict(),
        "git_commit": git_commit(),
        "mount": find_mount(run_dir),
        "params": {"seed": seed, "record_size": size, "records": n, "reps": reps,
                   "batch_size": batch_size, "modes": list(MODES),
                   "orders": [list(run_order(r)) for r in range(reps)]},
        "expected_sha256": hashlib.sha256(expected_stream).hexdigest(),
        "note": "ACK and readback verification do not prove power-loss durability.",
    }
    with open(os.path.join(run_dir, "env.json"), "w") as f:
        json.dump(env, f, indent=2)

    summaries = []
    with open(os.path.join(run_dir, "summary.csv"), "w", newline="") as sf, \
         open(os.path.join(run_dir, "raw_records.csv"), "w", newline="") as rf:
        sw = csv.DictWriter(sf, fieldnames=SUMMARY_FIELDS)
        rw = csv.DictWriter(rf, fieldnames=RAW_FIELDS)
        sw.writeheader()
        rw.writeheader()
        for rep in range(reps):
            for pos, mode in enumerate(run_order(rep)):
                run_id = f"rep{rep}-pos{pos}-{mode}"
                path = os.path.join(run_dir, f"{run_id}.bin")
                meta = {"run_id": run_id, "rep": rep, "order_pos": pos, "path": path}
                io = io_factory(mode, rep) if io_factory else IOBackend()
                try:
                    summary, rows = run_mode(mode, records, path, io=io, batch_size=batch_size,
                                             expected_stream=expected_stream)
                except Exception as e:  # e.g. setup failure: record, don't skip
                    summary = {"mode": mode, "status": "failed_setup",
                               "error": f"{type(e).__name__}: {e}"}
                    rows = []
                summary = {**meta, **summary}
                summaries.append(summary)
                sw.writerow(summary)
                sf.flush()
                for row in rows:
                    rw.writerow({"run_id": run_id, "mode": mode, "rep": rep, **row})
                rf.flush()
                if not quiet:
                    print(format_summary(summary), flush=True)
    return run_dir, summaries


def _fmt(v, spec):
    return format(v, spec) if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v)


def format_summary(s):
    return (f"{s['run_id']:<24} {s.get('status', ''):<18} "
            f"acked={_fmt(s.get('records_acked'), 'd')} "
            f"wall={_fmt(s.get('wall_s'), '.4f')}s "
            f"thr={_fmt(s.get('ack_throughput_rec_s'), '.0f')}rec/s "
            f"p50={_fmt(s.get('lat_p50_us'), '.1f')}us "
            f"p99={_fmt(s.get('lat_p99_us'), '.1f')}us "
            f"fsync={s.get('fsync_count')} final={_fmt(s.get('final_fsync_s'), '.4f')}s "
            f"verify={s.get('verify_ok')}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out-root", default=DEFAULT_OUT_ROOT)
    p.add_argument("--records", type=int, default=NUM_RECORDS)
    p.add_argument("--record-size", type=int, default=RECORD_SIZE)
    p.add_argument("--seed", type=int, default=SEED)
    p.add_argument("--reps", type=int, default=REPS)
    p.add_argument("--batch-size", type=int, default=BATCH_SIZE)
    a = p.parse_args(argv)
    run_dir, summaries = run_experiment(a.out_root, a.records, a.record_size, a.seed,
                                        a.reps, a.batch_size)
    print(f"results: {run_dir}")
    return 0 if all(s.get("status") == "ok" for s in summaries) else 1


if __name__ == "__main__":
    sys.exit(main())
