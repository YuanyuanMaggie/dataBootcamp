"""Reproducible Day 20 test runner. Standard library only, no network.

Run from the storage/ directory:
    python3 minikv/run_day20_tests.py

Runs the Day 19 WAL tests (regression) and the Day 20 recovery tests as
separate unittest processes, prints and saves their raw output, and saves
the environment. Writes only:
    minikv/results/day20_env.txt
    minikv/results/day20_test_output.txt
It also prints one RecoveryResult per synthetic scenario (temp files only).
Exit code is non-zero if any suite fails.
"""

import datetime
import hashlib
import os
import platform
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
STORAGE = os.path.dirname(HERE)
RESULTS = os.path.join(HERE, "results")

SUITES = [
    ("day19_regression", "minikv.tests.test_log"),
    ("day20_recovery", "minikv.tests.test_recovery"),
]
SOURCES = ["log.py", "recovery.py", "tests/test_log.py",
           "tests/test_recovery.py", "tests/crash_child.py", "run_day20_tests.py"]


def _cmd_output(args):
    try:
        p = subprocess.run(args, cwd=STORAGE, capture_output=True, text=True, timeout=30)
        return (p.stdout + p.stderr).strip() or f"(no output, exit {p.returncode})"
    except (OSError, subprocess.SubprocessError) as e:
        return f"(unavailable: {e!r})"


def environment():
    tmpdir = tempfile.gettempdir()
    lines = [
        f"date_utc: {datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')}",
        f"python: {sys.version.split()[0]} ({sys.executable})",
        f"platform: {platform.platform()}",
        f"uname: {' '.join(platform.uname())}",
        f"cpu_count: {os.cpu_count()}",
        f"git_head: {_cmd_output(['git', 'rev-parse', '--short', 'HEAD'])}",
        "git_status_minikv:",
        _cmd_output(["git", "status", "--porcelain", "--", "minikv"]),
        f"tmpdir: {tmpdir}",
        "tmpdir_filesystem:",
        _cmd_output(["findmnt", "-T", tmpdir, "-o", "TARGET,SOURCE,FSTYPE,OPTIONS"]),
        "source_sha256:",
    ]
    for rel in SOURCES:
        with open(os.path.join(HERE, rel), "rb") as f:
            lines.append(f"  {hashlib.sha256(f.read()).hexdigest()}  minikv/{rel}")
    return "\n".join(lines) + "\n"


def scenario_reports():
    """Recover small synthetic WALs and format every RecoveryResult field."""
    sys.dont_write_bytecode = True
    sys.path.insert(0, STORAGE)
    from minikv.log import DELETE, PUT, append_record, sync_log
    from minikv.recovery import STRICT, TAIL_INSPECT, recover

    ops = [(PUT, b"frs01/ckpt", b"epoch=1"), (PUT, b"k1", b"v1"),
           (PUT, b"frs01/ckpt", b"epoch=2"), (DELETE, b"k1", b""), (PUT, b"k2", b"v2")]
    lines = []
    with tempfile.TemporaryDirectory(prefix="minikv_day20_report_") as tmp:
        path = os.path.join(tmp, "wal.log")
        with open(path, "wb") as f:
            starts = [append_record(f, *op) for op in ops]
            sync_log(f)
        with open(path, "rb") as f:
            good = f.read()
        last = starts[-1]
        mid = bytearray(good); mid[starts[2] + 18] ^= 0x04
        fin = bytearray(good); fin[-1] ^= 0x01
        cases = [
            ("healthy", good, STRICT, None),
            ("truncated_tail", good[: last + 12], STRICT, None),
            ("truncated_tail", good[: last + 12], TAIL_INSPECT, last),
            ("truncated_tail_acked_record_lost", good[: last + 12], TAIL_INSPECT, len(good)),
            ("middle_bit_flip", bytes(mid), TAIL_INSPECT, 0),
            ("final_frame_crc", bytes(fin), TAIL_INSPECT, last),
        ]
        for name, data, mode, ack in cases:
            with open(path, "wb") as f:
                f.write(data)
            r = recover(path, mode=mode, acked_offset=ack)
            lines.append(
                f"{name}: mode={r.mode} acked_offset={r.acked_offset} status={r.status} "
                f"replay_count={r.replay_count} last_good_offset={r.last_good_offset} "
                f"file_size={r.file_size} error_offset={r.error_offset} "
                f"error_type={r.error_type} append_allowed={r.append_allowed} "
                f"state_keys={None if r.state is None else sorted(r.state)} "
                f"elapsed_s={r.elapsed_s:.6f}"
            )
    return "\n".join(lines)


def main():
    os.makedirs(RESULTS, exist_ok=True)
    env_text = environment()
    with open(os.path.join(RESULTS, "day20_env.txt"), "w") as f:
        f.write(env_text)

    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    out = ["# Day 20 recovery test run", env_text.rstrip()]
    worst = 0
    for name, module in SUITES:
        cmd = [sys.executable, "-W", "error::ResourceWarning", "-m", "unittest", "-v", module]
        p = subprocess.run(cmd, cwd=STORAGE, env=env, capture_output=True, text=True)
        worst = worst or p.returncode
        out += [
            f"===== suite: {name} =====",
            "command (cwd=storage/): PYTHONDONTWRITEBYTECODE=1 python3 "
            + " ".join(cmd[1:]),
            "----- raw output -----",
            (p.stdout + p.stderr).rstrip(),
            f"----- exit_code: {p.returncode} -----",
        ]
    out += ["===== recovery reports (synthetic temp WALs) =====", scenario_reports()]
    text = "\n".join(out) + "\n"
    with open(os.path.join(RESULTS, "day20_test_output.txt"), "w") as f:
        f.write(text)
    sys.stdout.write(text)
    return worst


if __name__ == "__main__":
    sys.exit(main())
