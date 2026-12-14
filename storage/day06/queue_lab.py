#!/usr/bin/env python3
"""Day 06: bounded vs unbounded application queue, using synthetic I/O wait.

Not a disk benchmark. Python 3.10+; standard library only.
"""
import argparse
import csv
import platform
import queue
import statistics
import threading
import time
from pathlib import Path


def percentile(values, p):
    if not values:
        return None
    xs = sorted(values)
    pos = (len(xs) - 1) * p / 100
    lo = int(pos)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def ms(seconds):
    return round(seconds * 1000, 3)


def experiment(mode, offered_rate, run_no, args):
    # qsize() 只是瞬时近似值，不是精确的全局并发计数。
    work = queue.Queue(maxsize=0 if mode == 'unbounded' else args.capacity)
    events, samples = [], []
    mutex = threading.Lock()
    stopped = threading.Event()
    first = time.monotonic()
    service_s = args.service_ms / 1000

    def worker():
        while True:
            try:
                request = work.get(timeout=0.05)
            except queue.Empty:
                if stopped.is_set():
                    return
                continue
            req_id, scheduled, arrived, enqueued, queued_before = request
            started = time.monotonic()
            # 模拟等待设备/网络；sleep 不是实际 SSD I/O，也不是 CPU 计算。
            time.sleep(service_s)
            finished = time.monotonic()
            with mutex:
                events.append({
                    'run': run_no, 'mode': mode, 'offered_rps': offered_rate,
                    'workers': args.workers, 'queue_capacity': work.maxsize,
                    'service_target_ms': args.service_ms, 'request_id': req_id,
                    'status': 'completed', 'scheduled_s': scheduled-first,
                    'arrival_s': arrived-first, 'admitted_s': enqueued-first,
                    'start_s': started-first, 'finish_s': finished-first,
                    'queue_depth_at_arrival': queued_before,
                    'schedule_lag_ms': ms(arrived-scheduled),
                    'admission_ms': ms(enqueued-arrived),
                    'queue_wait_ms': ms(started-enqueued),
                    'service_ms': ms(finished-started),
                    'response_ms': ms(finished-arrived),
                })
            work.task_done()

    def sample_depth():
        while not stopped.is_set():
            samples.append({
                'run': run_no, 'mode': mode, 'offered_rps': offered_rate,
                'time_s': round(time.monotonic()-first, 4),
                'queue_depth': work.qsize(),
            })
            time.sleep(0.02)

    pool = [threading.Thread(target=worker, daemon=True) for _ in range(args.workers)]
    for thread in pool:
        thread.start()
    monitor = threading.Thread(target=sample_depth, daemon=True)
    monitor.start()

    count = int(offered_rate * args.duration)
    for req_id in range(count):
        # Open-loop: 依预定时间发送，不因队列变长而减少生成请求数。
        scheduled = first + req_id / offered_rate
        time.sleep(max(0, scheduled - time.monotonic()))
        arrived = time.monotonic()
        before = work.qsize()
        try:
            work.put_nowait((req_id, scheduled, arrived, time.monotonic(), before))
        except queue.Full:
            rejected_at = time.monotonic()
            with mutex:
                events.append({
                    'run': run_no, 'mode': mode, 'offered_rps': offered_rate,
                    'workers': args.workers, 'queue_capacity': work.maxsize,
                    'service_target_ms': args.service_ms, 'request_id': req_id,
                    'status': 'rejected', 'scheduled_s': scheduled-first,
                    'arrival_s': arrived-first, 'admitted_s': '',
                    'start_s': '', 'finish_s': rejected_at-first,
                    'queue_depth_at_arrival': before,
                    'schedule_lag_ms': ms(arrived-scheduled),
                    'admission_ms': '', 'queue_wait_ms': '',
                    'service_ms': '', 'response_ms': ms(rejected_at-arrived),
                })

    # 必须 drain，才能保留已经接受的请求的完整响应时间。
    work.join()
    stopped.set()
    for thread in pool:
        thread.join()
    monitor.join()

    accepted = [r for r in events if r['status'] == 'completed']
    rejected = count - len(accepted)
    end = max((float(r['finish_s']) for r in accepted), default=args.duration)
    response = [r['response_ms'] for r in accepted]
    waiting = [r['queue_wait_ms'] for r in accepted]
    completed_by_deadline = sum(float(r['finish_s']) <= args.duration for r in accepted)
    summary = {
        'run': run_no, 'mode': mode, 'offered_rps': offered_rate,
        'workers': args.workers, 'service_target_ms': args.service_ms,
        'queue_capacity': work.maxsize, 'generation_seconds': args.duration,
        'offered': count, 'completed': len(accepted), 'rejected': rejected,
        'rejection_pct': round(100 * rejected / count, 2),
        'completion_rps_within_window': round(completed_by_deadline/args.duration, 2),
        'cohort_completion_rps_including_drain': round(len(accepted)/end, 2),
        'drain_finish_s': round(end, 3),
        'queue_mean_depth_sampled': round(statistics.mean(s['queue_depth'] for s in samples), 2),
        'queue_max_depth_sampled': max((s['queue_depth'] for s in samples), default=0),
        'queue_wait_p50_ms': round(percentile(waiting, 50) or 0, 2),
        'queue_wait_p99_ms': round(percentile(waiting, 99) or 0, 2),
        'response_p50_ms': round(percentile(response, 50) or 0, 2),
        'response_p99_ms': round(percentile(response, 99) or 0, 2),
    }
    return sorted(events, key=lambda r: r['request_id']), samples, summary


def write_csv(path, rows):
    if not rows:
        return
    with path.open('w', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description='Day 06 synthetic queue lab')
    parser.add_argument('--duration', type=float, default=5.0)
    parser.add_argument('--reps', type=int, default=3)
    parser.add_argument('--rates', type=int, nargs='+', default=[20, 60])
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--service-ms', type=float, default=100)
    parser.add_argument('--capacity', type=int, default=8)
    parser.add_argument('--out', default='.')
    args = parser.parse_args()
    if args.duration <= 0 or args.reps < 1 or min(args.rates) <= 0 or args.workers < 1 or args.capacity < 1 or args.service_ms <= 0:
        parser.error('duration, reps, rates, workers, capacity and service-ms must be positive')
    output = Path(args.out)
    output.mkdir(parents=True, exist_ok=True)
    print(f'Python {platform.python_version()}, platform {platform.platform()}')
    print(f'Theoretical capacity: {args.workers*1000/args.service_ms:.1f} req/s; simulated wait only')
    all_requests, all_samples, all_summaries = [], [], []
    for offered_rate in args.rates:
        for mode in ('unbounded', 'bounded_reject'):
            for run in range(1, args.reps+1):
                reqs, samples, summary = experiment(mode, offered_rate, run, args)
                all_requests.extend(reqs)
                all_samples.extend(samples)
                all_summaries.append(summary)
                print(f"{mode:14s} λ={offered_rate:2d} run={run} "
                      f"complete={summary['completed']:3d} reject={summary['rejected']:3d} "
                      f"queue_max={summary['queue_max_depth_sampled']:3d} "
                      f"p99={summary['response_p99_ms']:7.1f}ms "
                      f"Q99={summary['queue_wait_p99_ms']:7.1f}ms")
    write_csv(output/'queue_latency-rerun.csv', all_requests)
    write_csv(output/'queue_depth-rerun.csv', all_samples)
    write_csv(output/'queue_summary-rerun.csv', all_summaries)
    print('Saved queue_latency-rerun.csv, queue_depth-rerun.csv, queue_summary-rerun.csv')


if __name__ == '__main__':
    main()
