"""Child process for the Day 20 abrupt-exit test. Synthetic data only.

Run as:  python3 -m minikv.tests.crash_child <wal_path>   (cwd = storage/)

Line protocol:
  child  -> parent  "ACK <seq> <end_offset>"  only after sync_log() returned
  child  -> parent  "FAIL <seq> <error>"      then exit 2 (stop after write/sync failure)
  child  -> parent  "WAITING"                 all ACKs sent
  parent -> child   "GO"                      parent has recorded every ACK
Then the child appends UNACKED_OPS (flushed to the kernel, never synced,
never ACKed), writes the first half of one more frame (a torn append), and
SIGKILLs itself: no close(), no atexit, no Python cleanup.
"""

import io
import os
import signal
import sys

from minikv.log import DELETE, PUT, append_record, sync_log

ACKED_OPS = [
    (PUT, b"frs01/ckpt/epoch", b"1"),
    (PUT, b"frs01/ckpt/epoch", b"2"),
    (PUT, b"frs01/shard/0", b"\x00\x01payload-0"),
    (DELETE, b"frs01/ckpt/epoch", b""),
    (PUT, b"frs01/shard/1", b"payload-1"),
]
UNACKED_OPS = [
    (PUT, b"frs01/shard/1", b"payload-1-unacked"),  # overwrites an acked key
]
TORN_OP = (PUT, b"frs01/shard/2", b"payload-2-torn")


def frame(op, key, value):
    """Encoded bytes of one record, via the public append API."""
    buf = io.BytesIO()
    append_record(buf, op, key, value)
    return buf.getvalue()


def torn_bytes():
    """First half of TORN_OP's frame: header complete, payload partial."""
    full = frame(*TORN_OP)
    return full[: len(full) // 2]


def main(path):
    out = sys.stdout
    f = open(path, "ab")
    for seq, (op, key, value) in enumerate(ACKED_OPS):
        try:
            append_record(f, op, key, value)
            sync_log(f)
        except OSError as e:
            out.write(f"FAIL {seq} {e!r}\n")
            out.flush()
            os._exit(2)  # stop writing after any write/sync failure
        out.write(f"ACK {seq} {f.tell()}\n")
        out.flush()
    out.write("WAITING\n")
    out.flush()
    if sys.stdin.readline().strip() != "GO":
        os._exit(3)
    for op, key, value in UNACKED_OPS:
        append_record(f, op, key, value)
    f.flush()  # in the kernel page cache, but never fsynced and never ACKed
    f.write(torn_bytes())
    f.flush()
    os.kill(os.getpid(), signal.SIGKILL)


if __name__ == "__main__":
    main(sys.argv[1])
