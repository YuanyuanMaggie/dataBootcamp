#!/usr/bin/env python3
"""Day 03: compare sequential and strided NumPy reads with equal logical element visits.

Not a direct CPU-cache-miss or DRAM-bandwidth measurement.
"""
import argparse
import csv
import gc
import random
import statistics
import sys
import time

import numpy as np


def traverse_all(a: np.ndarray, stride: int) -> int:
    """Visit every element exactly once, in stride-sized interleaved passes."""
    result = 0
    for offset in range(stride):
        result += int(a[offset::stride].sum(dtype=np.uint64))
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--sizes-mib', type=int, nargs='+', default=[8, 128])
    parser.add_argument('--strides', type=int, nargs='+', default=[1, 16, 64])
    parser.add_argument('--repeats', type=int, default=5)
    parser.add_argument('--out', default='memory-locality.csv')
    args = parser.parse_args()
    if args.repeats < 3 or min(args.sizes_mib) <= 0 or min(args.strides) <= 0:
        parser.error('Use positive sizes/strides and repeats >= 3')
    rng = random.Random(20261117)
    records = []
    print(f'Python={sys.version.split()[0]} numpy={np.__version__}', flush=True)

    for mib in args.sizes_mib:
        n = mib * 1024 * 1024 // 8
        a = np.ones(n, dtype=np.uint64)  # 8 bytes per element, contiguous allocation
        assert a.flags['C_CONTIGUOUS']
        rounds = 10 if mib <= 8 else 3
        for stride in args.strides:
            if n % stride:
                parser.error('element count must be divisible by each stride')
            assert traverse_all(a, stride) == n  # warm-up + correctness check
        # Rotate pattern order to reduce frequency/temperature/time-order bias.
        for rep in range(1, args.repeats + 1):
            order = list(args.strides)
            rng.shuffle(order)
            for stride in order:
                gc_was_enabled = gc.isenabled()
                gc.disable()
                start_wall = time.perf_counter_ns()
                start_cpu = time.process_time_ns()
                checksum = 0
                for _ in range(rounds):
                    checksum += traverse_all(a, stride)
                cpu_ns = time.process_time_ns() - start_cpu
                wall_ns = time.perf_counter_ns() - start_wall
                if gc_was_enabled:
                    gc.enable()
                assert checksum == n * rounds, 'unexpected checksum'
                logical_mib = mib * rounds
                record = dict(size_mib=mib, stride_elements=stride,
                              stride_bytes=stride * 8, rep=rep, rounds=rounds,
                              logical_mib=logical_mib,
                              wall_ms=round(wall_ns / 1e6, 3),
                              cpu_ms=round(cpu_ns / 1e6, 3),
                              logical_mib_per_sec=round(logical_mib / (wall_ns / 1e9), 2),
                              checksum=checksum)
                records.append(record)
                print(record, flush=True)
        del a

    with open(args.out, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    print('\nMEDIANS:')
    for mib in args.sizes_mib:
        for stride in args.strides:
            values = [r['wall_ms'] for r in records if r['size_mib'] == mib
                      and r['stride_elements'] == stride]
            print(f'  {mib:>3} MiB stride={stride:<3}: median wall={statistics.median(values):.3f} ms')
    print(f'\nRaw results: {args.out}')


if __name__ == '__main__':
    main()
