"""Correctness tests for ack_bench.py. Run: python3 -m unittest -v test_ack_bench

All files are written under a TemporaryDirectory created inside day17/claude/.
"""

import csv
import errno
import hashlib
import os
import random
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import ack_bench as ab  # noqa: E402


class FakeIO(ab.IOBackend):
    """Injects short writes, zero-byte writes and fsync failures."""

    def __init__(self, max_chunk=None, seed=0, zero_write_on=None,
                 fail_fsync_on=None, fsync_noop=False):
        super().__init__()
        self.max_chunk = max_chunk
        self.rng = random.Random(seed)
        self.zero_write_on = zero_write_on    # 1-based write call that returns 0
        self.fail_fsync_on = fail_fsync_on    # 1-based fsync call that raises EIO
        self.fsync_noop = fsync_noop

    def _write(self, fd, buf):
        if self.zero_write_on is not None and self.write_calls == self.zero_write_on:
            return 0
        if self.max_chunk is not None:
            buf = buf[: self.rng.randint(1, self.max_chunk)]
        return os.write(fd, buf)

    def _fsync(self, fd):
        if self.fail_fsync_on is not None and self.fsync_calls == self.fail_fsync_on:
            raise OSError(errno.EIO, "injected fsync failure")
        if not self.fsync_noop:
            os.fsync(fd)


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(dir=HERE, prefix="test-tmp-")
        self.dir = self._tmp.name
        self._n = 0

    def tearDown(self):
        self._tmp.cleanup()

    def path(self):
        self._n += 1
        return os.path.join(self.dir, f"f{self._n}.bin")

    def run_mode(self, mode, records, **kw):
        return ab.run_mode(mode, records, self.path(), **kw)


class TestWorkload(Base):
    def test_records_deterministic_and_indexed(self):
        a = ab.make_records(50, 256, 42)
        b = ab.make_records(50, 256, 42)
        self.assertEqual(a, b)
        self.assertNotEqual(a, ab.make_records(50, 256, 43))
        for i, r in enumerate(a):
            self.assertEqual(len(r), 256)
            self.assertEqual(ab.HEADER.unpack(r[:8])[0], i)

    def test_default_fixture_shape(self):
        recs = ab.make_records()
        self.assertEqual(len(recs), 4099)
        self.assertTrue(all(len(r) == 4096 for r in recs))

    def test_run_order_rotates(self):
        self.assertEqual([ab.run_order(r) for r in range(3)], [
            ("buffered", "per_record", "batch"),
            ("per_record", "batch", "buffered"),
            ("batch", "buffered", "per_record")])


class TestContentEquality(Base):
    def test_all_modes_produce_identical_files(self):
        recs = ab.make_records(40, 512, 42)
        expected = hashlib.sha256(b"".join(recs)).hexdigest()
        shas = {}
        for mode in ab.MODES:
            s, rows = self.run_mode(mode, recs)
            self.assertEqual(s["status"], "ok", s["error"])
            self.assertTrue(s["verify_ok"])
            self.assertEqual(s["file_sha256"], expected)
            self.assertEqual(s["records_acked"], 40)
            self.assertEqual(s["bytes_written"], 40 * 512)
            self.assertTrue(s["final_fsync_ok"])
            shas[mode] = s["file_sha256"]
        self.assertEqual(len(set(shas.values())), 1)

    def test_fsync_counts_per_mode(self):
        recs = ab.make_records(40, 64, 42)
        counts = {m: self.run_mode(m, recs)[0]["fsync_count"] for m in ab.MODES}
        self.assertEqual(counts, {"buffered": 0, "per_record": 40, "batch": 2})


class TestPartialBatch(Base):
    def test_70_records_batches_32_32_6(self):
        recs = ab.make_records(70, 64, 42)
        s, rows = self.run_mode("batch", recs, batch_size=32)
        self.assertEqual(s["status"], "ok")
        self.assertEqual(s["fsync_count"], 3)
        sizes = {}
        acks = {}
        for r in rows:
            sizes[r["batch_id"]] = sizes.get(r["batch_id"], 0) + 1
            acks.setdefault(r["batch_id"], set()).add(r["t_ack_ns"])
        self.assertEqual(sizes, {0: 32, 1: 32, 2: 6})
        # all records in a batch share one ACK instant
        self.assertTrue(all(len(v) == 1 for v in acks.values()))
        # first record of a batch waits at least as long as the last
        b0 = [r["ack_latency_us"] for r in rows if r["batch_id"] == 0]
        self.assertGreaterEqual(b0[0], b0[-1])

    def test_full_fixture_schedule_4099(self):
        recs = ab.make_records(4099, 16, 42)
        s, rows = self.run_mode("batch", recs, io=FakeIO(fsync_noop=True), batch_size=32)
        self.assertEqual(s["status"], "ok")
        self.assertEqual(s["fsync_count"], 129)
        self.assertEqual(s["records_acked"], 4099)
        self.assertEqual(sum(1 for r in rows if r["batch_id"] == 128), 3)
        self.assertTrue(s["verify_ok"])

    def test_exact_multiple_has_no_empty_batch(self):
        recs = ab.make_records(64, 16, 42)
        s, _ = self.run_mode("batch", recs, io=FakeIO(fsync_noop=True), batch_size=32)
        self.assertEqual(s["fsync_count"], 2)


class TestShortWrites(Base):
    def test_short_writes_all_modes(self):
        recs = ab.make_records(20, 4096, 42)
        for mode in ab.MODES:
            io = FakeIO(max_chunk=300, seed=7)
            s, _ = self.run_mode(mode, recs, io=io)
            self.assertEqual(s["status"], "ok", s["error"])
            self.assertTrue(s["verify_ok"], mode)
            self.assertGreater(s["write_calls"], 20 * 10)  # really were split
            self.assertEqual(s["bytes_written"], 20 * 4096)

    def test_write_all_single_byte_writes(self):
        p = self.path()
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
        try:
            io = FakeIO(max_chunk=1)
            self.assertEqual(ab.write_all(fd, b"abcdefgh", io), 8)
            self.assertEqual(io.write_calls, 8)
        finally:
            os.close(fd)
        with open(p, "rb") as f:
            self.assertEqual(f.read(), b"abcdefgh")

    def test_zero_write_fails_and_never_acks(self):
        recs = ab.make_records(10, 128, 42)
        for mode in ab.MODES:
            # write call 4 returns 0 -> record index 3 fails
            s, rows = self.run_mode(mode, recs, io=FakeIO(zero_write_on=4, fsync_noop=True),
                                    batch_size=32)
            self.assertEqual(s["status"], "failed", mode)
            self.assertIn("ShortWriteError", s["error"])
            self.assertEqual(rows[3]["acked"], 0)
            self.assertFalse(s["verify_ok"])
            self.assertTrue(s["acked_prefix_ok"])


class TestFsyncFailure(Base):
    def test_per_record_fsync_failure(self):
        recs = ab.make_records(10, 128, 42)
        s, rows = self.run_mode("per_record", recs, io=FakeIO(fail_fsync_on=5))
        self.assertEqual(s["status"], "failed")
        self.assertIn("injected fsync failure", s["error"])
        self.assertEqual(s["records_acked"], 4)
        self.assertEqual([r["acked"] for r in rows], [1] * 4 + [0] * 6)
        self.assertEqual(s["fsync_errors"], 1)
        self.assertEqual(s["bytes_written"], 5 * 128)  # stopped after failing record
        self.assertIsNone(s["final_fsync_s"])  # no retry after fsync failure
        self.assertTrue(s["acked_prefix_ok"])

    def test_batch_fsync_failure_acks_nothing_pending(self):
        recs = ab.make_records(100, 64, 42)
        s, rows = self.run_mode("batch", recs, io=FakeIO(fail_fsync_on=2), batch_size=32)
        self.assertEqual(s["status"], "failed")
        self.assertEqual(s["records_acked"], 32)
        self.assertTrue(all(r["acked"] == 0 for r in rows[32:]))
        self.assertEqual(s["bytes_written"], 64 * 64)

    def test_batch_fsync_failure_on_final_partial_batch(self):
        recs = ab.make_records(70, 64, 42)
        s, rows = self.run_mode("batch", recs, io=FakeIO(fail_fsync_on=3), batch_size=32)
        self.assertEqual(s["status"], "failed")
        self.assertEqual(s["records_acked"], 64)
        self.assertEqual([r["acked"] for r in rows[64:]], [0] * 6)

    def test_buffered_final_fsync_failure_is_visible(self):
        recs = ab.make_records(10, 128, 42)
        s, _ = self.run_mode("buffered", recs, io=FakeIO(fail_fsync_on=1))
        # Buffered already ACKed everything: the failure is only seen afterwards.
        self.assertEqual(s["records_acked"], 10)
        self.assertEqual(s["status"], "failed_final_fsync")
        self.assertFalse(s["final_fsync_ok"])


class TestExperiment(Base):
    def test_failed_runs_recorded_in_csv(self):
        def factory(mode, rep):
            return FakeIO(fail_fsync_on=3) if mode == "per_record" else ab.IOBackend()

        run_dir, summaries = ab.run_experiment(out_root=self.dir, n=40, size=64, reps=3,
                                               io_factory=factory, quiet=True)
        with open(os.path.join(run_dir, "summary.csv")) as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 9)
        failed = [r for r in rows if r["status"] != "ok"]
        self.assertEqual(len(failed), 3)
        self.assertTrue(all(r["mode"] == "per_record" for r in failed))
        self.assertTrue(all(r["records_acked"] == "2" for r in failed))
        with open(os.path.join(run_dir, "raw_records.csv")) as f:
            self.assertEqual(sum(1 for _ in csv.DictReader(f)), 9 * 40)
        self.assertTrue(os.path.exists(os.path.join(run_dir, "env.json")))
        self.assertEqual(len({r["expected_sha256"] for r in rows}), 1)

    def test_run_dir_never_reused(self):
        d1, _ = ab.run_experiment(out_root=self.dir, n=4, size=16, reps=1, quiet=True)
        d2, _ = ab.run_experiment(out_root=self.dir, n=4, size=16, reps=1, quiet=True)
        self.assertNotEqual(d1, d2)

    def test_refuses_existing_file(self):
        p = self.path()
        open(p, "wb").close()
        with self.assertRaises(FileExistsError):
            ab.run_mode("buffered", ab.make_records(2, 16), p)


if __name__ == "__main__":
    unittest.main()
