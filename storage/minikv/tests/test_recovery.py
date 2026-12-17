"""Day 20 crash-recovery tests for minikv/recovery.py. Synthetic data only.

Run from the storage/ directory:
    python3 -m unittest -v minikv.tests.test_recovery
"""

import errno
import hashlib
import os
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from unittest import mock

from minikv import recovery
from minikv.log import DELETE, PUT, CorruptionError, append_record, iter_records, sync_log
from minikv.recovery import FAILED, HEALTHY, RECOVERED_PREFIX, STRICT, TAIL_INSPECT, recover
from minikv.tests import crash_child

STORAGE_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

OPS = [
    (PUT, b"frs01/ckpt", b"epoch=1"),
    (PUT, b"k1", b"v1"),
    (PUT, b"frs01/ckpt", b"epoch=2"),
    (DELETE, b"k1", b""),
    (PUT, b"bin", bytes(range(256))),
    (PUT, b"empty", b""),
]


def frame_size(op, key, value):
    return 8 + 10 + len(key) + len(value)


def reference_state(ops):
    """Independent model of replay: apply PUT/DELETE in order to a dict."""
    ref = {}
    for op, key, value in ops:
        if op == PUT:
            ref[key] = value
        else:
            ref.pop(key, None)
    return ref


class RecoveryTestBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="minikv_day20_")
        self.path = os.path.join(self._tmp.name, "wal.log")

    def tearDown(self):
        self._tmp.cleanup()

    def write_ops(self, ops):
        """Append and sync ops; return each record's (start, end) offsets."""
        spans = []
        with open(self.path, "ab") as f:
            for op, key, value in ops:
                start = append_record(f, op, key, value)
                spans.append((start, start + frame_size(op, key, value)))
            sync_log(f)
        return spans

    def rewrite(self, data):
        with open(self.path, "wb") as f:
            f.write(data)

    def read_bytes(self):
        with open(self.path, "rb") as f:
            return f.read()

    def snapshot(self):
        st = os.stat(self.path)
        return (hashlib.sha256(self.read_bytes()).hexdigest(), st.st_size, st.st_mtime_ns)

    def recover_readonly(self, **kwargs):
        """Recover with the WAL chmod'ed read-only; assert it is unchanged."""
        before = self.snapshot()
        mode = stat.S_IMODE(os.stat(self.path).st_mode)
        os.chmod(self.path, 0o444)
        try:
            res = recover(self.path, **kwargs)
        finally:
            os.chmod(self.path, mode)
        self.assertEqual(self.snapshot(), before, "source WAL was modified")
        self.assertGreaterEqual(res.elapsed_s, 0.0)
        return res

    def assert_failed(self, res, error_offset, error_type):
        self.assertEqual(res.status, FAILED)
        self.assertIsNone(res.state)
        self.assertFalse(res.append_allowed)
        self.assertEqual(res.error_offset, error_offset)
        self.assertEqual(res.error_type, error_type)


class Test20aHealthyControl(RecoveryTestBase):
    def test_strict_replay_matches_reference(self):
        spans = self.write_ops(OPS)
        size = os.path.getsize(self.path)
        res = self.recover_readonly()
        self.assertEqual(res.status, HEALTHY)
        self.assertEqual(res.mode, STRICT)
        self.assertEqual(res.state, reference_state(OPS))
        self.assertEqual(
            res.state,
            {b"frs01/ckpt": b"epoch=2", b"bin": bytes(range(256)), b"empty": b""},
        )
        self.assertEqual(res.replay_count, len(OPS))
        self.assertEqual(res.last_good_offset, size)
        self.assertEqual(spans[-1][1], size)
        self.assertIsNone(res.error_offset)
        self.assertIsNone(res.error_type)
        self.assertTrue(res.append_allowed)

    def test_empty_wal_is_healthy(self):
        open(self.path, "wb").close()
        res = self.recover_readonly()
        self.assertEqual((res.status, res.state, res.replay_count), (HEALTHY, {}, 0))

    def test_acked_offset_must_be_boundary_and_within_file(self):
        spans = self.write_ops(OPS)
        size = os.path.getsize(self.path)
        for ack in (0, spans[2][1], size):
            with self.subTest(ack=ack):
                self.assertEqual(self.recover_readonly(acked_offset=ack).status, HEALTHY)
        self.assert_failed(self.recover_readonly(acked_offset=spans[2][1] + 1),
                           spans[2][1] + 1, "ack_not_boundary")
        # A WAL shorter than the known ACK boundary is always rejected.
        self.assert_failed(self.recover_readonly(acked_offset=size + 1), size, "shorter_than_ack")

    def test_complete_final_record_loss_is_invisible_without_ack(self):
        spans = self.write_ops(OPS)
        self.rewrite(self.read_bytes()[: spans[-1][0]])  # drop last record exactly
        res = self.recover_readonly()
        self.assertEqual(res.status, HEALTHY)  # replay alone cannot see the loss
        self.assertEqual(res.state, reference_state(OPS[:-1]))
        # Only trusted completeness metadata reveals it.
        self.assert_failed(self.recover_readonly(acked_offset=spans[-1][1]),
                           spans[-1][0], "shorter_than_ack")


class Test20bTruncatedTail(RecoveryTestBase):
    def setUp(self):
        super().setUp()
        self.spans = self.write_ops(OPS)
        self.full_size = os.path.getsize(self.path)
        self.last_start = self.spans[-1][0]

    def test_partial_payload_tail(self):
        self.rewrite(self.read_bytes()[: self.last_start + 12])  # header + 4 bytes
        self.assert_failed(self.recover_readonly(), self.last_start, "partial_payload")
        self.assert_failed(self.recover_readonly(acked_offset=self.last_start),
                           self.last_start, "partial_payload")  # strict ignores ACK

        res = self.recover_readonly(mode=TAIL_INSPECT, acked_offset=self.last_start)
        self.assertEqual(res.status, RECOVERED_PREFIX)
        self.assertEqual(res.state, reference_state(OPS[:-1]))
        self.assertEqual(res.replay_count, len(OPS) - 1)
        self.assertEqual(res.last_good_offset, self.last_start)
        self.assertEqual(res.error_offset, self.last_start)
        self.assertEqual(res.error_type, "partial_payload")
        self.assertFalse(res.append_allowed)

        # An earlier ACK boundary is also acceptable.
        res = self.recover_readonly(mode=TAIL_INSPECT, acked_offset=self.spans[1][1])
        self.assertEqual(res.status, RECOVERED_PREFIX)
        self.assertEqual(res.state, reference_state(OPS[:-1]))

    def test_partial_header_tail(self):
        self.rewrite(self.read_bytes()[: self.last_start + 3])
        self.assert_failed(self.recover_readonly(), self.last_start, "partial_header")
        res = self.recover_readonly(mode=TAIL_INSPECT, acked_offset=self.last_start)
        self.assertEqual(res.status, RECOVERED_PREFIX)
        self.assertEqual(res.error_type, "partial_header")
        self.assertEqual(res.state, reference_state(OPS[:-1]))

    def test_ack_gate_rejects(self):
        cut = self.last_start + 12
        self.rewrite(self.read_bytes()[:cut])
        # The torn record was ACKed: WAL is shorter than the ACK boundary.
        self.assert_failed(
            self.recover_readonly(mode=TAIL_INSPECT, acked_offset=self.full_size),
            cut, "shorter_than_ack")
        # ACK inside the torn frame: beyond the last good offset.
        self.assert_failed(
            self.recover_readonly(mode=TAIL_INSPECT, acked_offset=self.last_start + 4),
            self.last_start, "ack_beyond_last_good")
        # ACK not on a verified record boundary.
        self.assert_failed(
            self.recover_readonly(mode=TAIL_INSPECT, acked_offset=5),
            self.last_start, "ack_not_boundary")
        # Tail inspection without a trusted ACK is refused outright.
        with self.assertRaises(ValueError):
            recover(self.path, mode=TAIL_INSPECT)


class Test20cMiddlePayloadBitFlip(RecoveryTestBase):
    def test_middle_corruption_fails_in_both_modes(self):
        spans = self.write_ops(OPS)
        bad_start = spans[2][0]
        data = bytearray(self.read_bytes())
        data[bad_start + 8 + 10] ^= 0x04  # first key byte of record 2
        self.rewrite(bytes(data))
        self.assert_failed(self.recover_readonly(), bad_start, "crc_mismatch")
        for ack in (0, spans[1][1]):
            with self.subTest(ack=ack):
                res = self.recover_readonly(mode=TAIL_INSPECT, acked_offset=ack)
                self.assert_failed(res, bad_start, "crc_mismatch")
                self.assertEqual(res.last_good_offset, bad_start)
                self.assertEqual(res.replay_count, 2)


class Test20dFinalFrameCrc(RecoveryTestBase):
    def test_complete_final_frame_crc_error_is_not_a_torn_tail(self):
        spans = self.write_ops(OPS)
        last_start = spans[-1][0]
        original = self.read_bytes()
        for label, index in (("payload bit", len(original) - 1),
                             ("stored crc bit", last_start + 4)):
            with self.subTest(label):
                data = bytearray(original)
                data[index] ^= 0x01
                self.rewrite(bytes(data))
                self.assertEqual(len(data), spans[-1][1])  # frame is complete
                self.assert_failed(self.recover_readonly(), last_start, "crc_mismatch")
                self.assert_failed(
                    self.recover_readonly(mode=TAIL_INSPECT, acked_offset=last_start),
                    last_start, "crc_mismatch")


class Test20eAbruptProcessExit(RecoveryTestBase):
    def test_acked_operations_survive_sigkill(self):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        proc = subprocess.Popen(
            [sys.executable, "-m", "minikv.tests.crash_child", self.path],
            cwd=STORAGE_ROOT, env=env, text=True,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        acks = []  # (seq, end_offset) observed by the parent, in order
        try:
            for line in proc.stdout:
                parts = line.split()
                if parts[0] == "ACK":
                    acks.append((int(parts[1]), int(parts[2])))
                elif parts[0] == "WAITING":
                    break
                else:
                    self.fail(f"unexpected child output: {line!r}")
            # Parent-side verification of every ACK, before the child continues.
            expected_end = 0
            for i, (seq, end) in enumerate(acks):
                expected_end += frame_size(*crash_child.ACKED_OPS[i])
                self.assertEqual((seq, end), (i, expected_end))
            self.assertEqual(len(acks), len(crash_child.ACKED_OPS))
            acked_offset = acks[-1][1]
            self.assertGreaterEqual(os.path.getsize(self.path), acked_offset)
            proc.stdin.write("GO\n")
            proc.stdin.flush()
            _, err = proc.communicate(timeout=30)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()
        self.assertEqual(proc.returncode, -signal.SIGKILL, err)

        unacked_end = acked_offset + sum(frame_size(*op) for op in crash_child.UNACKED_OPS)
        torn_len = len(crash_child.torn_bytes())
        self.assertEqual(os.path.getsize(self.path), unacked_end + torn_len)

        self.assert_failed(self.recover_readonly(), unacked_end, "partial_payload")
        res = self.recover_readonly(mode=TAIL_INSPECT, acked_offset=acked_offset)
        self.assertEqual(res.status, RECOVERED_PREFIX)
        self.assertFalse(res.append_allowed)
        self.assertEqual(res.error_offset, unacked_end)
        self.assertEqual(res.error_type, "partial_payload")

        # Every ACKed operation is in the log, in order, byte-for-byte.
        records = []
        with open(self.path, "rb") as f:
            with self.assertRaises(CorruptionError):
                for rec in iter_records(f):
                    records.append(rec)
        n_acked = len(crash_child.ACKED_OPS)
        self.assertEqual(records[:n_acked], crash_child.ACKED_OPS)
        # Valid but unACKed records may survive a process-only crash (they were
        # flushed to the page cache); here they did. The contract does not
        # promise this, and it would not hold for OS crash or power loss.
        self.assertEqual(records[n_acked:], crash_child.UNACKED_OPS)
        self.assertEqual(res.replay_count, len(records))
        self.assertEqual(res.last_good_offset, unacked_end)
        self.assertEqual(res.state, reference_state(records))
        self.assertEqual(
            res.state,
            {b"frs01/shard/0": b"\x00\x01payload-0", b"frs01/shard/1": b"payload-1-unacked"},
        )


class Test20fStrictSemanticAndIoErrors(RecoveryTestBase):
    def test_valid_crc_semantic_error_at_tail_fails_both_modes(self):
        spans = self.write_ops(OPS[:2])
        payload = struct.pack("<BBII", 9, PUT, 1, 1) + b"kv"  # unknown version
        with open(self.path, "ab") as f:
            f.write(struct.pack("<II", len(payload), zlib.crc32(payload)) + payload)
        end = spans[-1][1]
        self.assert_failed(self.recover_readonly(), end, "invalid_field")
        self.assert_failed(self.recover_readonly(mode=TAIL_INSPECT, acked_offset=end),
                           end, "invalid_field")

    def test_unclassified_parser_error_fails_closed(self):
        spans = self.write_ops(OPS[:2])
        with open(self.path, "ab") as f:
            f.write(b"\x01\x02")  # a real partial header...
        def mislabelled(f):  # ...but the parser gives no kind
            yield from ()
            raise CorruptionError(0, "no kind")
        with mock.patch.object(recovery, "iter_records", mislabelled):
            res = self.recover_readonly(mode=TAIL_INSPECT, acked_offset=0)
        self.assert_failed(res, 0, "unclassified")
        self.assertEqual(spans[0][0], 0)

    def test_read_io_error_fails(self):
        self.write_ops(OPS)
        real = recovery.iter_records
        def failing(f):
            it = real(f)
            yield next(it)
            raise OSError(errno.EIO, "injected EIO")
        with mock.patch.object(recovery, "iter_records", failing):
            res = self.recover_readonly()
        self.assert_failed(res, frame_size(*OPS[0]), "io_error")
        self.assertIn("EIO", res.error_reason)
        self.assertEqual(res.replay_count, 1)

    def test_missing_file_fails(self):
        res = recover(self.path)
        self.assert_failed(res, 0, "io_error")
        self.assertIsNone(res.file_size)


if __name__ == "__main__":
    unittest.main()
