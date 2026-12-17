"""MiniKV Day 19: minimal append-only write-ahead log (WAL).

On-disk record layout (all integers little-endian):

    header  : struct "<II"   -> payload_length, crc32(payload)
    payload : struct "<BBII" -> version, op, key_length, value_length
              key bytes (key_length)
              value bytes (value_length)

Contract (see README.md for details and limitations):
- One writer, binary regular file, no concurrent reader/writer guarantee.
- append_record() returns after handing bytes to the Python file object;
  it does NOT imply durability. Call sync_log() before acknowledging.
- After any exception from append_record() or sync_log(), the caller must
  stop writing to the log until a recovery procedure (out of scope) runs.
- iter_records() returns normally only at a clean record boundary EOF.
  Any partial/invalid record raises CorruptionError; nothing is skipped
  and the file is never modified or truncated by the reader.
- Creating a new WAL file additionally requires fsync of the parent
  directory (separate protocol, not implemented here).
"""

import os
import struct
import zlib

__all__ = [
    "PUT",
    "DELETE",
    "VERSION",
    "MIN_PAYLOAD",
    "MAX_PAYLOAD",
    "CorruptionError",
    "PARTIAL_HEADER",
    "PARTIAL_PAYLOAD",
    "BAD_LENGTH",
    "CRC_MISMATCH",
    "INVALID_FIELD",
    "append_record",
    "iter_records",
    "sync_log",
]

PUT = 1
DELETE = 2
VERSION = 1

_HEADER = struct.Struct("<II")    # payload_length, crc32
_PREFIX = struct.Struct("<BBII")  # version, op, key_length, value_length

HEADER_SIZE = _HEADER.size        # 8
MIN_PAYLOAD = _PREFIX.size        # 10
MAX_PAYLOAD = 1 << 20             # 1 MiB, inclusive

_VALID_OPS = (PUT, DELETE)

# CorruptionError.kind values (Day 20). Only the two PARTIAL_* kinds mean
# "the file ended inside this frame"; the others describe a frame whose
# bytes are all present but invalid.
PARTIAL_HEADER = "partial_header"
PARTIAL_PAYLOAD = "partial_payload"
BAD_LENGTH = "bad_length"
CRC_MISMATCH = "crc_mismatch"
INVALID_FIELD = "invalid_field"


class CorruptionError(Exception):
    """Raised when the log contains an incomplete or invalid record.

    ``offset`` is the absolute byte offset of the start of the offending
    record (its header), so a recovery policy can decide what to do.
    ``kind`` is one of the kind constants above, or None if unclassified.
    """

    def __init__(self, offset, reason, kind=None):
        super().__init__(f"corrupt WAL record at offset {offset}: {reason}")
        self.offset = offset
        self.reason = reason
        self.kind = kind


def _encode(op, key, value):
    """Validate inputs and return the full record bytes (header + payload)."""
    if op not in _VALID_OPS:
        raise ValueError(f"unknown op {op!r}")
    if not isinstance(key, (bytes, bytearray)):
        raise TypeError("key must be bytes")
    if not isinstance(value, (bytes, bytearray)):
        raise TypeError("value must be bytes")
    if len(key) == 0:
        raise ValueError("key must be non-empty")
    if op == DELETE and len(value) != 0:
        raise ValueError("DELETE record must have an empty value")
    payload_len = MIN_PAYLOAD + len(key) + len(value)
    if payload_len > MAX_PAYLOAD:
        raise ValueError(
            f"payload length {payload_len} exceeds MAX_PAYLOAD {MAX_PAYLOAD}"
        )
    payload = _PREFIX.pack(VERSION, op, len(key), len(value)) + bytes(key) + bytes(value)
    return _HEADER.pack(len(payload), zlib.crc32(payload)) + payload


def _write_all(file, data):
    """Write all of ``data``, looping on short writes.

    Raises OSError if the file object makes no progress (returns 0 or None),
    and lets any OSError from the underlying write propagate.
    """
    view = memoryview(data)
    written = 0
    while written < len(view):
        n = file.write(view[written:])
        if n is None or n <= 0:
            raise OSError(
                f"short write: wrote {written} of {len(view)} bytes, no progress"
            )
        written += n


def append_record(file, op, key, value=b""):
    """Append one record to ``file`` and return its starting byte offset.

    ``file`` must be a binary file object opened for writing (e.g. "ab").
    Inputs are fully validated before any byte is written. This does not
    flush or fsync; call sync_log() before treating the record as durable.
    On any exception the log may hold a partial record: stop writing.
    """
    record = _encode(op, key, value)
    offset = file.seek(0, os.SEEK_END)
    _write_all(file, record)
    return offset


def _read_exact(file, n):
    """Read up to ``n`` bytes, looping on short reads; shorter only at EOF."""
    chunks = []
    remaining = n
    while remaining > 0:
        chunk = file.read(remaining)
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def iter_records(file):
    """Yield ``(op, key, value)`` for each record from the current position.

    ``file`` must be a binary file object opened for reading (e.g. "rb").
    Returns normally only at a clean EOF on a record boundary. Raises
    CorruptionError (with the record's start offset) on a partial header,
    out-of-range length, partial payload, CRC mismatch or invalid fields.
    """
    offset = file.tell()
    while True:
        header = _read_exact(file, HEADER_SIZE)
        if len(header) == 0:
            return  # clean EOF
        if len(header) < HEADER_SIZE:
            raise CorruptionError(
                offset,
                f"partial header ({len(header)} of {HEADER_SIZE} bytes)",
                PARTIAL_HEADER,
            )
        length, crc = _HEADER.unpack(header)
        # Bounds check BEFORE reading/allocating the payload.
        if length < MIN_PAYLOAD or length > MAX_PAYLOAD:
            raise CorruptionError(
                offset,
                f"payload length {length} outside [{MIN_PAYLOAD}, {MAX_PAYLOAD}]",
                BAD_LENGTH,
            )
        payload = _read_exact(file, length)
        if len(payload) < length:
            raise CorruptionError(
                offset,
                f"partial payload ({len(payload)} of {length} bytes)",
                PARTIAL_PAYLOAD,
            )
        actual_crc = zlib.crc32(payload)
        if actual_crc != crc:
            raise CorruptionError(
                offset,
                f"crc mismatch (stored {crc:#010x}, computed {actual_crc:#010x})",
                CRC_MISMATCH,
            )
        version, op, key_len, value_len = _PREFIX.unpack_from(payload, 0)
        if version != VERSION:
            raise CorruptionError(offset, f"unknown version {version}", INVALID_FIELD)
        if op not in _VALID_OPS:
            raise CorruptionError(offset, f"unknown op {op}", INVALID_FIELD)
        if MIN_PAYLOAD + key_len + value_len != length:
            raise CorruptionError(
                offset,
                f"inconsistent lengths: {MIN_PAYLOAD}+{key_len}+{value_len} != {length}",
                INVALID_FIELD,
            )
        if key_len == 0:
            raise CorruptionError(offset, "empty key", INVALID_FIELD)
        if op == DELETE and value_len != 0:
            raise CorruptionError(offset, "DELETE with non-empty value", INVALID_FIELD)
        key_start = MIN_PAYLOAD
        value_start = key_start + key_len
        yield op, payload[key_start:value_start], payload[value_start:]
        offset += HEADER_SIZE + length


def sync_log(file):
    """Flush Python buffers, then fsync the file descriptor.

    Exceptions from flush() or os.fsync() propagate unchanged. After a
    failure the caller must not assume any appended record is durable and
    must stop writing until recovery. A successful return covers the file's
    data and metadata only, not the directory entry of a newly created file.
    """
    file.flush()
    os.fsync(file.fileno())
