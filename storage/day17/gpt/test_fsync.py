
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import fsync_benchmark as b


class DurabilityTests(unittest.TestCase):

    def test_same_data(self):
        records = b.make_records(35)

        for mode in b.MODES:
            with self.subTest(mode=mode):
                with tempfile.TemporaryFile() as f:
                    acks = []

                    b.write_records(
                        f.fileno(),
                        records,
                        mode,
                        lambda seq, start, end:
                            acks.append(seq),
                    )

                    f.seek(0)
                    self.assertEqual(
                        f.read(), b"".join(records)
                    )
                    self.assertEqual(
                        acks, list(range(35))
                    )

    def test_partial_batch_and_ack_order(self):
        records = b.make_records(35)
        events = []

        with tempfile.TemporaryFile() as f:
            with patch.object(
                b.os, "fsync",
                side_effect=lambda fd:
                    events.append("sync"),
            ):
                count = b.write_records(
                    f.fileno(),
                    records,
                    "batch",
                    lambda seq, start, end:
                        events.append(seq),
                )

        self.assertEqual(count, 2)
        self.assertEqual(
            events,
            ["sync", *range(32), "sync", 32, 33, 34],
        )

    def test_short_write(self):
        import os

        real_write = os.write
        record = b.make_records(1)[0]

        def short_write(fd, data):
            return real_write(fd, data[:1024])

        with tempfile.TemporaryFile() as f:
            with patch.object(
                b.os, "write", side_effect=short_write
            ):
                b.write_all(f.fileno(), record)

            f.seek(0)
            self.assertEqual(f.read(), record)

    def test_fsync_failure_no_early_ack(self):
        for mode in ["per_record", "batch"]:
            with self.subTest(mode=mode):
                acks = []

                with tempfile.TemporaryFile() as f:
                    with patch.object(
                        b.os, "fsync",
                        side_effect=OSError("injected"),
                    ):
                        with self.assertRaises(OSError):
                            b.write_records(
                                f.fileno(),
                                b.make_records(35),
                                mode,
                                lambda seq, start, end:
                                    acks.append(seq),
                            )

                self.assertEqual(acks, [])

    def test_second_batch_failure(self):
        acks = []

        with tempfile.TemporaryFile() as f:
            with patch.object(
                b.os, "fsync",
                side_effect=[None, OSError("injected")],
            ):
                with self.assertRaises(OSError):
                    b.write_records(
                        f.fileno(),
                        b.make_records(35),
                        "batch",
                        lambda seq, start, end:
                            acks.append(seq),
                    )

        self.assertEqual(acks, list(range(32)))


if __name__ == "__main__":
    unittest.main()
