"""MiniKV Day 20: crash recovery by WAL replay (read-only, fail-closed).

recover(path, mode=STRICT, acked_offset=None) replays PUT/DELETE records in
log order into a private dict and returns a RecoveryResult. The state is
attached to the result only if recovery succeeded; on failure it is None.

Modes
- STRICT (default): any parse, checksum, semantic or I/O error -> FAILED.
- TAIL_INSPECT: conservative inspection of a torn final frame. Requires a
  separately supplied, trusted ``acked_offset`` (the end offset of the last
  record whose sync_log() succeeded before an ACK). A prefix is returned
  (RECOVERED_PREFIX) only if ALL of these hold:
    1. the parser error kind is PARTIAL_HEADER or PARTIAL_PAYLOAD, and an
       independent size check confirms the frame really runs past EOF;
    2. the error is at the replay's last good offset;
    3. acked_offset is a record boundary observed during this replay and
       is not beyond the last good offset.
  Anything else (CRC mismatch even on the last frame, bad length, invalid
  fields, unclassified errors) -> FAILED.

Invariants
- The WAL is opened read-only; it is never truncated or rewritten.
- ACK history is never inferred from CRC or EOF; only acked_offset counts.
- A WAL shorter than acked_offset is always rejected.
- RECOVERED_PREFIX has append_allowed == False: the source WAL still ends
  in a torn frame, and appending after it would make new records
  unreachable. Repairing/rewriting the WAL is out of scope.
- Losing a complete final record (file cut exactly at a boundary) is
  invisible to replay alone; only a trusted acked_offset can reveal it.
"""

import os
import time
from dataclasses import dataclass
from typing import Optional

from minikv import log
from minikv.log import (
    DELETE,
    HEADER_SIZE,
    MAX_PAYLOAD,
    MIN_PAYLOAD,
    PUT,
    CorruptionError,
    iter_records,
)

__all__ = [
    "STRICT",
    "TAIL_INSPECT",
    "HEALTHY",
    "RECOVERED_PREFIX",
    "FAILED",
    "RecoveryResult",
    "recover",
]

STRICT = "strict"
TAIL_INSPECT = "tail_inspect"

HEALTHY = "healthy"
RECOVERED_PREFIX = "recovered_prefix"
FAILED = "failed"

_TAIL_KINDS = (log.PARTIAL_HEADER, log.PARTIAL_PAYLOAD)


@dataclass(frozen=True)
class RecoveryResult:
    status: str                     # HEALTHY | RECOVERED_PREFIX | FAILED
    mode: str
    state: Optional[dict]           # None unless status != FAILED
    replay_count: int               # records applied to the private state
    last_good_offset: int           # end of the last fully valid record
    file_size: Optional[int]        # size snapshot at open (None if not opened)
    acked_offset: Optional[int]     # trusted ACK boundary supplied by caller
    error_offset: Optional[int]
    error_type: Optional[str]
    error_reason: Optional[str]
    elapsed_s: float

    @property
    def append_allowed(self):
        """Only a fully healthy WAL may be appended to after recovery."""
        return self.status == HEALTHY


def _check_incomplete_tail(err, fd, size, last_good):
    """Return None if ``err`` is a genuinely incomplete final frame, else why not.

    Cross-checks the parser's classification against the file size so that a
    mislabelled or unclassified error fails closed.
    """
    if err.kind not in _TAIL_KINDS:
        return f"error kind {err.kind!r} is not an incomplete final frame"
    if err.offset != last_good:
        return f"error offset {err.offset} != last good offset {last_good}"
    remaining = size - err.offset
    if err.kind == log.PARTIAL_HEADER:
        if 0 < remaining < HEADER_SIZE:
            return None
        return f"partial header claimed but {remaining} bytes remain"
    # PARTIAL_PAYLOAD: header must be complete, in bounds, and frame past EOF.
    if remaining < HEADER_SIZE:
        return f"partial payload claimed but only {remaining} bytes remain"
    header = os.pread(fd, HEADER_SIZE, err.offset)
    if len(header) != HEADER_SIZE:
        return "could not re-read the frame header"
    length, _crc = log._HEADER.unpack(header)
    if not (MIN_PAYLOAD <= length <= MAX_PAYLOAD):
        return f"re-read payload length {length} out of bounds"
    if remaining >= HEADER_SIZE + length:
        return "frame is complete on disk; not a torn tail"
    return None


def recover(path, mode=STRICT, acked_offset=None):
    """Replay the WAL at ``path`` read-only and return a RecoveryResult."""
    if mode not in (STRICT, TAIL_INSPECT):
        raise ValueError(f"unknown mode {mode!r}")
    if acked_offset is not None and (
        type(acked_offset) is not int or acked_offset < 0
    ):
        raise ValueError("acked_offset must be a non-negative int")
    if mode == TAIL_INSPECT and acked_offset is None:
        raise ValueError("TAIL_INSPECT requires a trusted acked_offset")

    start = time.perf_counter()
    state = {}          # private until published via the result
    boundaries = {0}    # verified record boundaries seen in this replay
    replay_count = 0
    last_good = 0
    size = None

    def result(status, error_offset=None, error_type=None, reason=None):
        return RecoveryResult(
            status=status,
            mode=mode,
            state=None if status == FAILED else state,
            replay_count=replay_count,
            last_good_offset=last_good,
            file_size=size,
            acked_offset=acked_offset,
            error_offset=error_offset,
            error_type=error_type,
            error_reason=reason,
            elapsed_s=time.perf_counter() - start,
        )

    try:
        with open(path, "rb") as f:
            fd = f.fileno()
            size = os.fstat(fd).st_size
            if acked_offset is not None and size < acked_offset:
                return result(
                    FAILED, size, "shorter_than_ack",
                    f"WAL size {size} < trusted ACK offset {acked_offset}",
                )
            try:
                for op, key, value in iter_records(f):
                    if op == PUT:
                        state[key] = value
                    elif op == DELETE:
                        state.pop(key, None)
                    else:  # unreachable: the parser validates op
                        return result(FAILED, last_good, "unclassified", f"op {op}")
                    replay_count += 1
                    last_good += HEADER_SIZE + MIN_PAYLOAD + len(key) + len(value)
                    boundaries.add(last_good)
            except CorruptionError as err:
                kind = err.kind or "unclassified"
                if mode == STRICT:
                    return result(FAILED, err.offset, kind, err.reason)
                why_not = _check_incomplete_tail(err, fd, size, last_good)
                if why_not is not None:
                    return result(FAILED, err.offset, kind, f"{err.reason}; {why_not}")
                if acked_offset > last_good:
                    return result(
                        FAILED, err.offset, "ack_beyond_last_good",
                        f"ACK offset {acked_offset} > last good offset {last_good}",
                    )
                if acked_offset not in boundaries:
                    return result(
                        FAILED, err.offset, "ack_not_boundary",
                        f"ACK offset {acked_offset} is not a record boundary",
                    )
                if os.fstat(fd).st_size != size:
                    return result(FAILED, err.offset, "file_changed", "size changed during recovery")
                return result(RECOVERED_PREFIX, err.offset, kind, err.reason)

            end_size = os.fstat(fd).st_size
            if end_size != size or last_good != size:
                return result(
                    FAILED, last_good, "file_changed",
                    f"size {size} at open, {end_size} at end, replayed to {last_good}",
                )
            if acked_offset is not None and acked_offset not in boundaries:
                return result(
                    FAILED, acked_offset, "ack_not_boundary",
                    f"ACK offset {acked_offset} is not a record boundary",
                )
            return result(HEALTHY)
    except OSError as err:
        return result(FAILED, last_good, "io_error", f"{type(err).__name__}: {err}")
