#!/usr/bin/env python3
"""Day 11: safe read-only buffered-vs-direct I/O comparison on dedicated files.

Run from an Ubuntu VM on a disk-backed directory (not /tmp or tmpfs):
    python3 day11_io_modes.py --size-mib 512 --block-kib 1024 --rounds 3

Creates its own test files; never writes to raw devices. O_DIRECT failures are
reported as unsupported, NOT silently retried as buffered reads.
"""
import argparse
import csv
import errno
import mmap
import os
from pathlib import Path
import resource
import statistics
import sys
import time


def proc_io():
    vals = {}
    with open('/proc/self/io', encoding='utf-8') as f:
        for line in f:
            k, v = line.split(':', 1)
            vals[k] = int(v.strip())
    return vals


def dev_read_bytes(device):
    path = Path('/sys/block') / device / 'stat'
    if not path.exists():
        return None
    try:
        fields = path.read_text().split()
        return int(fields[2]) * 512  # Linux diskstats sectors are 512-byte units
    except (ValueError, OSError, IndexError):
        return None


def percentile_ms(times, pct):
    data = sorted(times)
    if not data:
        return None
    idx = (len(data) - 1) * pct / 100
    lo, hi = int(idx), min(int(idx) + 1, len(data) - 1)
    return data[lo] + (data[hi] - data[lo]) * (idx - lo)


def make_file(path, size_bytes, chunk):
    if path.exists():
        if path.stat().st_size != size_bytes:
            raise RuntimeError(f'{path} exists with unexpected size; stop rather than overwrite it')
        print(f'REUSING {path} ({size_bytes} bytes)')
        return
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = os.open(path, flags, 0o600)
    try:
        for _ in range(size_bytes // len(chunk)):
            data = memoryview(chunk)
            while data:
                n = os.write(fd, data)
                data = data[n:]
        os.fsync(fd)
    except Exception:
        os.close(fd)
        path.unlink(missing_ok=True)
        raise
    else:
        os.close(fd)
    print(f'CREATED {path} ({size_bytes} bytes; fsync done)')


def hint_evict(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        if hasattr(os, 'posix_fadvise') and hasattr(os, 'POSIX_FADV_DONTNEED'):
            os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
            return 'hint-issued-not-guaranteed'
        return 'unavailable'
    finally:
        os.close(fd)


def read_case(path, mode, name, bs, dev):
    flags = os.O_RDONLY | (os.O_DIRECT if mode == 'direct' else 0)
    output = dict(case=name, mode=mode, file=path.name, block_bytes=bs,
                  status='ok', error='', hint='none')
    fd = None
    mm = None
    view = None
    try:
        fd = os.open(path, flags)
        mm = mmap.mmap(-1, bs)  # anonymous mmap: page-aligned userspace buffer
        view = memoryview(mm)
        size = os.fstat(fd).st_size
        if size % bs:
            raise ValueError('file size must be a multiple of block size')
        start_io, start_ru = proc_io(), resource.getrusage(resource.RUSAGE_SELF)
        start_dev = dev_read_bytes(dev)
        wall_start = time.perf_counter_ns()
        call_latencies = []
        total = 0
        for pos in range(0, size, bs):
            t0 = time.perf_counter_ns()
            got = os.preadv(fd, [view], pos)
            t1 = time.perf_counter_ns()
            if got != bs:
                raise IOError(f'short read at offset {pos}: {got} != {bs}')
            call_latencies.append((t1 - t0) / 1e6)
            total += got
        wall_s = (time.perf_counter_ns() - wall_start) / 1e9
        end_dev = dev_read_bytes(dev)
        end_ru, end_io = resource.getrusage(resource.RUSAGE_SELF), proc_io()
        output.update(bytes_read=total, wall_ms=round(wall_s * 1000, 3),
                      user_ms=round((end_ru.ru_utime - start_ru.ru_utime) * 1000, 3),
                      sys_ms=round((end_ru.ru_stime - start_ru.ru_stime) * 1000, 3),
                      throughput_MiBs=round(total / (1024 * 1024) / wall_s, 2),
                      calls=len(call_latencies),
                      call_p50_ms=round(percentile_ms(call_latencies, 50), 4),
                      call_p99_ms=round(percentile_ms(call_latencies, 99), 4),
                      proc_rchar=end_io.get('rchar', 0) - start_io.get('rchar', 0),
                      proc_read_bytes=end_io.get('read_bytes', 0) - start_io.get('read_bytes', 0),
                      guest_device_read_bytes=(end_dev - start_dev)
                      if start_dev is not None and end_dev is not None else '')
    except (OSError, ValueError, IOError) as ex:
        output.update(status='unsupported-or-error', error=f'{type(ex).__name__}: {ex}')
    finally:
        if view is not None:
            view.release()
        if mm is not None:
            mm.close()
        if fd is not None:
            os.close(fd)
    return output


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--size-mib', type=int, default=512)
    ap.add_argument('--block-kib', type=int, default=1024)
    ap.add_argument('--rounds', type=int, default=3)
    ap.add_argument('--device', default='vda', help='single guest block device, e.g. vda; do not sum with dm-0')
    args = ap.parse_args()
    size, bs = args.size_mib * 1024 * 1024, args.block_kib * 1024
    if args.size_mib < 16 or args.size_mib > 1024 or args.block_kib < 4 or args.rounds < 1 or args.rounds > 5:
        ap.error('safe limits: size-mib 16..1024; block-kib >=4; rounds 1..5')
    if bs % 4096 or size % bs:
        ap.error('use multiples of 4096 bytes and size divisible by block size')
    if not hasattr(os, 'O_DIRECT'):
        ap.error('O_DIRECT unavailable: run this on Linux (Ubuntu VM)')
    root = Path.cwd() / 'day11_testdata'
    root.mkdir(exist_ok=True)
    chunks = os.urandom(1024 * 1024)
    for name in ('buffered.bin', 'direct.bin'):
        make_file(root / name, size, chunks)
    fields = ['case','mode','file','block_bytes','status','error','hint',
              'bytes_read','wall_ms','user_ms','sys_ms','throughput_MiBs','calls',
              'call_p50_ms','call_p99_ms','proc_rchar','proc_read_bytes','guest_device_read_bytes']
    rows = []
    for rnd in range(1, args.rounds + 1):
        bpath = root / 'buffered.bin'
        hint = hint_evict(bpath)
        for label, mode, file in ((f'round{rnd}_buffered_hint', 'buffered', bpath),
                                  (f'round{rnd}_buffered_warm', 'buffered', bpath),
                                  (f'round{rnd}_direct', 'direct', root / 'direct.bin')):
            row = read_case(file, mode, label, bs, args.device)
            row['hint'] = hint if label.endswith('_hint') else 'none'
            rows.append(row)
            print(f'{label}: {row["status"]}; wall_ms={row.get("wall_ms", "NA")}; '
                  f'proc_read_bytes={row.get("proc_read_bytes", "NA")}; '
                  f'device_read_bytes={row.get("guest_device_read_bytes", "NA")}', flush=True)
    out = Path.cwd() / 'io-modes-results.csv'
    with out.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f'RAW OUTPUT: {out}')
    print('CAUTION: read_bytes is guest storage-layer accounting; vda includes VM device traffic; neither proves physical NAND I/O.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
