#!/usr/bin/env python3
"""Day 05: safe, self-contained CPU vs simulated wait concurrency lab.

No filesystem I/O benchmarks or network calls are performed.
"""
import argparse
import asyncio
import csv
import os
import platform
import random
import resource
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from multiprocessing import get_context


def cpu_work(job_id, loops):
    # Pure Python bytecode intentionally exercises the GIL in standard CPython.
    accumulator = job_id + 1
    for i in range(loops):
        accumulator = (accumulator * 1664525 + i + 1013904223) & 0xFFFFFFFF
    return accumulator


def worker(kind, job_id, amount):
    started_ns = time.perf_counter_ns()
    if kind == "cpu":
        value = cpu_work(job_id, amount)
    elif kind == "wait":
        time.sleep(amount / 1000)
        value = job_id
    else:
        raise ValueError(kind)
    return job_id, value, started_ns, time.perf_counter_ns()


async def async_worker(job_id, wait_ms, semaphore):
    # Limit active requests to the same worker count as the pools.
    async with semaphore:
        started_ns = time.perf_counter_ns()
        await asyncio.sleep(wait_ms / 1000)
        return job_id, job_id, started_ns, time.perf_counter_ns()


async def async_batch(tasks, wait_ms, workers):
    semaphore = asyncio.Semaphore(workers)
    return await asyncio.gather(*(async_worker(i, wait_ms, semaphore) for i in range(tasks)))


def cpu_counters():
    # RUSAGE_CHILDREN includes terminated/reaped children, after pool shutdown.
    mine = resource.getrusage(resource.RUSAGE_SELF)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return mine.ru_utime + children.ru_utime, mine.ru_stime + children.ru_stime


def percentile(values, p):
    values = sorted(values)
    position = (len(values) - 1) * p / 100.0
    lower = int(position)
    fraction = position - lower
    upper = min(lower + 1, len(values) - 1)
    return values[lower] * (1.0 - fraction) + values[upper] * fraction


def measure(kind, mode, tasks, workers, amount):
    user0, sys0 = cpu_counters()
    batch_start = time.perf_counter_ns()
    if mode == "serial":
        results = [worker(kind, i, amount) for i in range(tasks)]
    elif mode in ("thread", "process"):
        if mode == "thread":
            pool = ThreadPoolExecutor(max_workers=workers)
        else:
            # Explicit spawn for reproducibility across VM configurations.
            pool = ProcessPoolExecutor(max_workers=workers, mp_context=get_context("spawn"))
        with pool:
            futures = [pool.submit(worker, kind, i, amount) for i in range(tasks)]
            results = [future.result() for future in futures]
    elif mode == "asyncio" and kind == "wait":
        results = asyncio.run(async_batch(tasks, amount, workers))
    else:
        raise ValueError((kind, mode))
    batch_end = time.perf_counter_ns()
    user1, sys1 = cpu_counters()
    # End-to-end latencies measured from common batch arrival (t=0).
    request_ms = [(end - batch_start) / 1e6 for _, _, _, end in results]
    active_ms = [(end - started) / 1e6 for _, _, started, end in results]
    wall_ms = (batch_end - batch_start) / 1e6
    return {
        "workload": kind, "mode": mode, "tasks": tasks, "workers": (workers if mode != "serial" else 1),
        "amount": amount, "wall_ms": round(wall_ms, 3),
        "tasks_per_s": round(tasks * 1000 / wall_ms, 3),
        "request_p50_ms": round(percentile(request_ms, 50), 3),
        "request_p99_ms": round(percentile(request_ms, 99), 3),
        "active_p50_ms": round(statistics.median(active_ms), 3),
        "user_cpu_ms": round((user1 - user0) * 1000, 3),
        "sys_cpu_ms": round((sys1 - sys0) * 1000, 3),
        "checksum": sum(value for _, value, _, _ in results),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tasks", type=int, default=12)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--loops", type=int, default=1_000_000)
    parser.add_argument("--wait-ms", type=int, default=120)
    parser.add_argument("--reps", type=int, default=3)
    parser.add_argument("--output", default="concurrency.csv")
    args = parser.parse_args()
    if min(args.tasks, args.workers, args.loops, args.wait_ms, args.reps) <= 0:
        parser.error("All numeric parameters must be positive")
    conditions = [(kind, mode) for kind in ("cpu", "wait") for mode in ("serial", "thread", "process")]
    conditions += [("wait", "asyncio")]
    print(f"python={sys.version.split()[0]} implementation={platform.python_implementation()} "
          f"kernel={platform.release()} arch={platform.machine()} vcpus={os.cpu_count()}")
    print(f"tasks={args.tasks} workers={args.workers} loops={args.loops} wait_ms={args.wait_ms} "
          f"reps={args.reps}; per-job arrivals are simultaneous for latency accounting")
    cpu_work(0, min(args.loops, 10000))  # tiny unmeasured warm-up
    all_rows = []
    randomizer = random.Random(20261119)
    for rep in range(1, args.reps + 1):
        order = conditions[:]
        randomizer.shuffle(order)
        for kind, mode in order:
            amount = args.loops if kind == "cpu" else args.wait_ms
            row = measure(kind, mode, args.tasks, args.workers, amount)
            row["rep"] = rep
            all_rows.append(row)
            print(f"rep={rep} {kind:4s}/{mode:7s}: wall={row['wall_ms']:>9.2f} ms "
                  f"rate={row['tasks_per_s']:>8.2f}/s p50={row['request_p50_ms']:>8.2f} ms "
                  f"user_cpu={row['user_cpu_ms']:>8.2f} ms")
    fields = ["rep", "workload", "mode", "tasks", "workers", "amount", "wall_ms", "tasks_per_s",
              "request_p50_ms", "request_p99_ms", "active_p50_ms", "user_cpu_ms", "sys_cpu_ms", "checksum"]
    with open(args.output, "w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=fields)
        writer.writeheader()
        writer.writerows(all_rows)
    print(f"Saved {len(all_rows)} rows to {args.output}")


if __name__ == "__main__":
    main()
