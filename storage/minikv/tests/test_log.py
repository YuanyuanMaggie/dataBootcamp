"""Correctness tests for minikv/log.py (Day 19). Synthetic data only.

Run from the storage/ directory:
    python3 -m unittest -v minikv.tests.test_log
"""

import errno
import io
import os
import struct
import tempfile
import unittest
import zlib
from unittest import mock

from minikv import log
from minikv.log import (
    DELETE,
    MAX_PAYLOAD,
    PUT,
    CorruptionError,
    append_record,
    iter_records,
    sync_log,
)


def _raw_record(version, op, key_len, value_len, body, length=None, crc=None):
    """Build a record by hand, recomputing CRC unless one is given."""
    payload = struct.pack("<BBII", version, op, key_len, value_len) + body
    if length is None:
        length = len(payload)
    if crc is None:
        crc = zlib.crc32(payload)
    return struct.pack("<II", length, crc) + payload


class _ShortWriter:
    """Wraps a binary file; each write() accepts at most ``max_chunk`` bytes."""

    def __init__(self, inner, max_chunk):
        self.inner = inner
        self.max_chunk = max_chunk
        self.calls = 0

    def write(self, data):
        self.calls += 1
        return self.inner.write(bytes(data[: self.max_chunk]))

    def seek(self, *args):
        return self.inner.seek(*args)


class _StalledWriter(_ShortWriter):
    """Writes ``budget`` bytes in total, then returns 0 (no progress)."""

    def __init__(self, inner, budget):
        super().__init__(inner, budget)
        self.budget = budget

    def write(self, data):
        self.calls += 1
        if self.budget == 0:
            return 0
        n = self.inner.write(bytes(data[: self.budget]))
        self.budget -= n
        return n


class _ReadSizeRecorder:
    """Wraps a binary reader and records every read() size requested."""

    def __init__(self, inner):
        self.inner = inner
        self.sizes = []

    def read(self, n=-1):
        self.sizes.append(n)
        return self.inner.read(n)

    def tell(self):
        return self.inner.tell()


class WalTestBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="minikv_day19_")
        self.path = os.path.join(self._tmp.name, "wal.log")

    def tearDown(self):
        self._tmp.cleanup()

    def write_records(self, records):
        offsets = []
        with open(self.path, "ab") as f:
            for rec in records:
                offsets.append(append_record(f, *rec))
            sync_log(f)
        return offsets

    def write_raw(self, data):
        with open(self.path, "wb") as f:
            f.write(data)

    def read_bytes(self):
        with open(self.path, "rb") as f:
            return f.read()

    def read_all(self):
        with open(self.path, "rb") as f:
            return list(iter_records(f))

    def assert_corrupt(self, expected_offset, reason_substring):
        size_before = os.path.getsize(self.path)
        with open(self.path, "rb") as f:
            with self.assertRaises(CorruptionError) as cm:
                list(iter_records(f))
        self.assertEqual(cm.exception.offset, expected_offset)
        self.assertIn(reason_substring, cm.exception.reason)
        # The reader must never modify or truncate the file.
        self.assertEqual(os.path.getsize(self.path), size_before)
        return cm.exception


class Test01EmptyLog(WalTestBase):
    def test_empty_file_yields_nothing(self):
        open(self.path, "wb").close()
        self.assertEqual(self.read_all(), [])


class Test02RoundTrip(WalTestBase):
    def test_put_and_delete(self):
        offsets = self.write_records(
            [(PUT, b"frs01:ckpt", b"epoch=7"), (DELETE, b"frs01:ckpt")]
        )
        self.assertEqual(offsets[0], 0)
        self.assertEqual(offsets[1], 8 + 10 + len(b"frs01:ckpt") + len(b"epoch=7"))
        self.assertEqual(
            self.read_all(),
            [(PUT, b"frs01:ckpt", b"epoch=7"), (DELETE, b"frs01:ckpt", b"")],
        )


class Test03OrderPreserved(WalTestBase):
    def test_repeated_updates_and_delete_in_order(self):
        records = [
            (PUT, b"k1", b"v1"),
            (PUT, b"k2", b"a"),
            (PUT, b"k1", b"v2"),
            (DELETE, b"k2", b""),
            (PUT, b"k1", b"v3"),
            (PUT, b"k2", b"b"),
            (DELETE, b"k1", b""),
        ]
        offsets = self.write_records(records)
        self.assertEqual(offsets, sorted(offsets))
        self.assertEqual(len(set(offsets)), len(offsets))
        self.assertEqual(self.read_all(), records)


class Test04EmptyValueAndBinary(WalTestBase):
    def test_empty_put_value_and_all_byte_values(self):
        binary = bytes(range(256)) * 4
        records = [
            (PUT, b"empty", b""),
            (PUT, b"\x00\xff\n\r", binary),
            (PUT, bytes(range(256)), b"\x00"),
        ]
        self.write_records(records)
        self.assertEqual(self.read_all(), records)

    def test_writer_rejects_invalid_inputs_without_writing(self):
        with open(self.path, "ab") as f:
            with self.assertRaises(ValueError):
                append_record(f, PUT, b"")
            with self.assertRaises(ValueError):
                append_record(f, DELETE, b"k", b"x")
            with self.assertRaises(ValueError):
                append_record(f, 3, b"k")
            with self.assertRaises(ValueError):
                append_record(f, PUT, b"k", b"x" * MAX_PAYLOAD)
            with self.assertRaises(TypeError):
                append_record(f, PUT, "k")
        self.assertEqual(os.path.getsize(self.path), 0)


class Test05PartialHeader(WalTestBase):
    def test_partial_header_after_valid_record(self):
        self.write_records([(PUT, b"k", b"v")])
        first_size = os.path.getsize(self.path)
        with open(self.path, "ab") as f:
            f.write(b"\x01\x02\x03")  # 3 of 8 header bytes
        err = self.assert_corrupt(first_size, "partial header")
        self.assertIn("3 of 8", err.reason)

    def test_yields_valid_prefix_before_raising(self):
        self.write_records([(PUT, b"k", b"v")])
        with open(self.path, "ab") as f:
            f.write(b"\x00")
        seen = []
        with open(self.path, "rb") as f:
            with self.assertRaises(CorruptionError):
                for rec in iter_records(f):
                    seen.append(rec)
        self.assertEqual(seen, [(PUT, b"k", b"v")])


class Test06PartialPayload(WalTestBase):
    def test_truncated_payload(self):
        full = _raw_record(1, PUT, 3, 5, b"keyvalue")
        self.write_raw(full[:-2])
        self.assert_corrupt(0, "partial payload")

    def test_header_only(self):
        full = _raw_record(1, PUT, 3, 5, b"keyvalue")
        self.write_raw(full[:8])
        self.assert_corrupt(0, "partial payload (0 of")


class Test07BitFlip(WalTestBase):
    def test_single_bit_flip_in_payload_of_second_record(self):
        offsets = self.write_records([(PUT, b"a", b"1"), (PUT, b"b", b"2")])
        data = bytearray(self.read_bytes())
        flip_at = offsets[1] + 8 + 10  # first key byte of record 2
        data[flip_at] ^= 0x01
        self.write_raw(bytes(data))
        self.assert_corrupt(offsets[1], "crc mismatch")

    def test_every_single_bit_flip_in_payload_is_detected(self):
        self.write_records([(PUT, b"frs01", b"checkpoint-42")])
        original = self.read_bytes()
        for byte_index in range(8, len(original)):
            for bit in range(8):
                data = bytearray(original)
                data[byte_index] ^= 1 << bit
                self.write_raw(bytes(data))
                with self.subTest(byte=byte_index, bit=bit):
                    self.assert_corrupt(0, "crc mismatch")


class Test08PayloadLengthBounds(WalTestBase):
    def _assert_rejected_without_payload_read(self, length):
        self.write_raw(struct.pack("<II", length, 0) + b"\x00" * 16)
        with open(self.path, "rb") as raw:
            f = _ReadSizeRecorder(raw)
            with self.assertRaises(CorruptionError) as cm:
                list(iter_records(f))
        self.assertEqual(cm.exception.offset, 0)
        self.assertIn("outside", cm.exception.reason)
        # Only the 8-byte header was requested: no payload-sized read.
        self.assertEqual(f.sizes, [8])

    def test_oversized_length(self):
        self._assert_rejected_without_payload_read(MAX_PAYLOAD + 1)

    def test_huge_length(self):
        self._assert_rejected_without_payload_read(0xFFFFFFFF)

    def test_undersized_length(self):
        self._assert_rejected_without_payload_read(9)

    def test_max_payload_is_accepted(self):
        value = b"\xab" * (MAX_PAYLOAD - 10 - 1)
        self.write_records([(PUT, b"k", value)])
        self.assertEqual(self.read_all(), [(PUT, b"k", value)])


class Test09InvalidFieldsWithValidCrc(WalTestBase):
    def test_unknown_version(self):
        self.write_raw(_raw_record(2, PUT, 1, 1, b"kv"))
        self.assert_corrupt(0, "unknown version 2")

    def test_unknown_op(self):
        self.write_raw(_raw_record(1, 3, 1, 1, b"kv"))
        self.assert_corrupt(0, "unknown op 3")

    def test_op_zero(self):
        self.write_raw(_raw_record(1, 0, 1, 1, b"kv"))
        self.assert_corrupt(0, "unknown op 0")

    def test_lengths_exceed_payload(self):
        self.write_raw(_raw_record(1, PUT, 5, 5, b"kv"))
        self.assert_corrupt(0, "inconsistent lengths")

    def test_lengths_shorter_than_payload(self):
        self.write_raw(_raw_record(1, PUT, 1, 0, b"kv"))
        self.assert_corrupt(0, "inconsistent lengths")

    def test_length_overflow_values(self):
        self.write_raw(_raw_record(1, PUT, 0xFFFFFFFF, 3, b"kv"))
        self.assert_corrupt(0, "inconsistent lengths")

    def test_empty_key(self):
        self.write_raw(_raw_record(1, PUT, 0, 2, b"vv"))
        self.assert_corrupt(0, "empty key")

    def test_delete_with_value(self):
        self.write_raw(_raw_record(1, DELETE, 1, 1, b"kv"))
        self.assert_corrupt(0, "DELETE with non-empty value")

    def test_offset_points_at_bad_record(self):
        offsets = self.write_records([(PUT, b"ok", b"1")])
        with open(self.path, "ab") as f:
            f.write(_raw_record(9, PUT, 1, 1, b"kv"))
        self.assert_corrupt(os.path.getsize(self.path) - 20, "unknown version")
        self.assertEqual(offsets, [0])


class Test10ShortWriteAndSyncFailure(WalTestBase):
    def test_short_writes_are_completed(self):
        with open(self.path, "ab") as raw:
            w = _ShortWriter(raw, max_chunk=3)
            off1 = append_record(w, PUT, b"key", b"value-bytes")
            off2 = append_record(w, DELETE, b"key")
            sync_log(raw)
        self.assertGreater(w.calls, 2)
        self.assertEqual(off1, 0)
        self.assertEqual(off2, 8 + 10 + 3 + 11)
        self.assertEqual(
            self.read_all(), [(PUT, b"key", b"value-bytes"), (DELETE, b"key", b"")]
        )

    def test_no_progress_write_raises_and_leaves_detectable_tail(self):
        with open(self.path, "ab") as raw:
            append_record(raw, PUT, b"a", b"1")
            w = _StalledWriter(raw, budget=5)
            with self.assertRaises(OSError):
                append_record(w, PUT, b"b", b"2")
            raw.flush()
        # The partial record is not hidden: the reader reports it.
        self.assert_corrupt(8 + 10 + 2, "partial header")

    def test_underlying_write_error_propagates(self):
        f = mock.Mock()
        f.seek.return_value = 0
        f.write.side_effect = OSError(errno.ENOSPC, "injected ENOSPC")
        with self.assertRaises(OSError) as cm:
            append_record(f, PUT, b"k", b"v")
        self.assertEqual(cm.exception.errno, errno.ENOSPC)

    def test_fsync_failure_propagates(self):
        with open(self.path, "ab") as f:
            append_record(f, PUT, b"k", b"v")
            with mock.patch.object(
                log.os, "fsync", side_effect=OSError(errno.EIO, "injected EIO")
            ) as fake_fsync:
                with self.assertRaises(OSError) as cm:
                    sync_log(f)
            fake_fsync.assert_called_once_with(f.fileno())
        self.assertEqual(cm.exception.errno, errno.EIO)

    def test_flush_failure_propagates_and_skips_fsync(self):
        f = mock.Mock()
        f.flush.side_effect = OSError(errno.EIO, "injected flush EIO")
        with mock.patch.object(log.os, "fsync") as fake_fsync:
            with self.assertRaises(OSError):
                sync_log(f)
        fake_fsync.assert_not_called()

    def test_sync_calls_flush_then_fsync(self):
        order = []
        f = mock.Mock()
        f.flush.side_effect = lambda: order.append("flush")
        f.fileno.return_value = 99
        with mock.patch.object(
            log.os, "fsync", side_effect=lambda fd: order.append(("fsync", fd))
        ):
            sync_log(f)
        self.assertEqual(order, ["flush", ("fsync", 99)])


class Test11CloseAndReopen(WalTestBase):
    def test_reopen_reads_exact_records_and_appends_after(self):
        first = [(PUT, b"frs01/ckpt", b"\x00\x01seq=1"), (PUT, b"k", b"")]
        self.write_records(first)
        size_after_first = os.path.getsize(self.path)
        self.assertEqual(self.read_all(), first)

        second = [(DELETE, b"k", b""), (PUT, b"frs01/ckpt", b"seq=2")]
        offsets = self.write_records(second)
        self.assertEqual(offsets[0], size_after_first)
        self.assertEqual(self.read_all(), first + second)

        expected_size = sum(8 + 10 + len(k) + len(v) for _, k, v in first + second)
        self.assertEqual(os.path.getsize(self.path), expected_size)

    def test_in_memory_reader_matches(self):
        self.write_records([(PUT, b"x", b"y")])
        data = self.read_bytes()
        self.assertEqual(list(iter_records(io.BytesIO(data))), [(PUT, b"x", b"y")])


if __name__ == "__main__":
    unittest.main()
