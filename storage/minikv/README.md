# MiniKV — Day 19: Append-only WAL

## Objective
A minimal, reusable append-only write-ahead log (`minikv/log.py`) for synthetic
FRS-01 checkpoint and key-value updates, with a corruption-detecting reader.
Standard library only. Recovery policy (Day 20), the MemTable and performance
work are out of scope.

## Public API
| Function | Behavior |
|---|---|
| `append_record(file, op, key, value=b"") -> int` | Validates the input, then writes one record at EOF and returns its starting byte offset. Short writes are retried, and a write that makes no progress raises `OSError`. It does **not** flush or fsync. |
| `iter_records(file)` | Yields `(op, key, value)` from the current position. It returns normally only at a clean EOF on a record boundary. Otherwise it raises `CorruptionError`. |
| `sync_log(file)` | `file.flush()` then `os.fsync(file.fileno())`. Errors propagate unchanged. |
| `CorruptionError` | `.offset` is the start offset of the bad record and `.reason` describes the failure. |

`op` is `PUT = 1` or `DELETE = 2`.

## Record format (little-endian)
```
header  "<II"   payload_length (u32) | crc32(payload) (u32)
payload "<BBII" version=1 (u8) | op (u8) | key_len (u32) | value_len (u32)
        key bytes | value bytes
```
- The CRC is `zlib.crc32` over the whole payload (the prefix, key and value).
- The valid payload length is `10 <= len <= 1 MiB` (1,048,576 inclusive). The reader checks this
  before it reads or allocates the payload.
- The reader rejects these with `CorruptionError`, even when the CRC is valid:
  - a version other than 1
  - an unknown op
  - `10 + key_len + value_len != payload_length`
  - an empty key
  - a DELETE with a non-empty value
- A PUT may have an empty value. Keys and values may be arbitrary binary data.
- The writer applies the same rules up front (`ValueError`/`TypeError`), and
  writes nothing when an input is invalid.

## Contract and hypotheses
- **H1:** Records read back byte-for-byte and in append order, including after the file is closed and reopened.
- **H2:** Each of these raises `CorruptionError` with the correct
  offset, and nothing is skipped:
  - a partial header
  - a partial payload
  - any single-bit flip in a payload
  - an out-of-range length
  - structurally invalid fields
- **H3:** An out-of-range length is rejected before any payload-sized read.
- **H4:** Short writes are completed. Write, flush and fsync failures reach the caller.

Usage rules (they are not enforced in code):
- One writer, a binary regular file, and no concurrent reader/writer guarantee.
- After any exception from `append_record` or `sync_log`, **stop writing** until a
  recovery procedure (Day 20) has run. A failed append may leave a partial record.
  A later valid append would sit behind it and be unreachable by the reader.
- `append_record` returning is **not** a durable ACK. Only a successful `sync_log`
  may come before an ACK, subject to the limitations below.
- The reader never truncates or rewrites the file.
- **A newly created WAL file needs a separate directory durability
  protocol:** fsync the parent directory after creating the file. `sync_log` only fsyncs the
  file's own descriptor and does not make the directory entry durable.

## Test commands
From `storage/`:
```
PYTHONDONTWRITEBYTECODE=1 python3 -W error::ResourceWarning -m unittest -v minikv.tests.test_log
```
The raw output, with the date, Python version and kernel, is saved in
`minikv/results/day19_test_output.txt`.

## Results (from `results/day19_test_output.txt`)
- Environment: Python 3.12.3 on Linux 6.8.0-149-generic x86_64. The temporary files were on
  `/tmp`, which is on the root ext4 LVM volume.
- `Ran 32 tests in 0.100s` → `OK`, exit code 0, no ResourceWarnings.

| # | Required case | Test class | Result |
|---|---|---|---|
| 1 | Empty log | `Test01EmptyLog` | ok |
| 2 | PUT/DELETE round trip and offsets | `Test02RoundTrip` | ok |
| 3 | Ordered multi-record, repeated keys, delete | `Test03OrderPreserved` | ok |
| 4 | Empty PUT value, all 256 byte values, writer-side input rejection | `Test04EmptyValueAndBinary` | ok |
| 5 | Partial header (valid records are yielded first, then the error) | `Test05PartialHeader` | ok |
| 6 | Partial payload and header-only record | `Test06PartialPayload` | ok |
| 7 | Single-bit flip in record 2, and an exhaustive sweep of every payload bit of one record | `Test07BitFlip` | ok |
| 8 | Length of 1 MiB+1, 0xFFFFFFFF and 9 rejected with only the 8-byte header read; exactly 1 MiB accepted | `Test08PayloadLengthBounds` | ok |
| 9 | Bad version, bad op (0 and 3), inconsistent or overflowing lengths, empty key, DELETE with a value, all with a recomputed CRC | `Test09InvalidFieldsWithValidCrc` | ok |
| 10 | Short writes completed, no-progress write raises with a detectable tail, injected ENOSPC write error, EIO from fsync, flush failure, flush-before-fsync order | `Test10ShortWriteAndSyncFailure` | ok |
| 11 | Close and reopen gives the exact records; append after reopen starts at the old file size | `Test11CloseAndReopen` | ok |

No benchmarks were run for Day 19, so there are no performance results here.

## Limitations and untested failure modes
- **No power-loss durability claim.**
  - The tests run inside one process on the page cache.
  - Fsync failures are *simulated* with `unittest.mock`.
  - No crash, power cut, VM reset or device-level fault was injected.
  - Passing tests do not show that data survives a system crash.
- Fault injection covered only a stalled write, ENOSPC from `write()`, EIO from `fsync()` and an
  error from `flush()`. The tests did not cover:
  - real kernel short writes
  - EINTR
  - errors raised partway through `BufferedWriter` flushing
- After an fsync failure, the state of the page cache is unknown (fsyncgate semantics). The
  code only reports the error. Deciding what to do next belongs to recovery policy.
- CRC32 detects accidental corruption, not malicious tampering. A corrupted
  `payload_length` that still falls within bounds shows up as a partial payload or a CRC mismatch. It does not
  identify where the next valid record starts.
- The reader cannot tell a torn tail (an expected crash artifact) from corruption
  in the middle of the log. Both raise `CorruptionError`. Deciding which ones may be truncated is Day 20's job.
- There are no transactions, batching, group commit, concurrency control, log rotation
  or checkpoint truncation, and this is not a production transaction system.
- `append_record` seeks to EOF on every call (which flushes the Python buffer). This is
  correct for a single writer, and its cost has not been measured.

---

# MiniKV — Day 20: Crash recovery (WAL replay)

## Objective
`minikv/recovery.py` replays the Day 19 WAL (same format, same `iter_records`
validation) into a private dict and publishes the state only when recovery succeeds.
It is read-only and fails closed. There are no checkpoints, SSTables, transactions or concurrent writers.

The only change to `log.py` is that `CorruptionError` gained a machine-readable
`kind` (`partial_header`, `partial_payload`, `bad_length`, `crc_mismatch`,
`invalid_field`; the default `None` means unclassified). The format and validation are unchanged.

## API
`recover(path, mode="strict", acked_offset=None) -> RecoveryResult` with fields
`status`, `mode`, `state`, `replay_count`, `last_good_offset`, `file_size`,
`acked_offset`, `error_offset`, `error_type`, `error_reason`, `elapsed_s`, and
`append_allowed` (True only for `healthy`).

| Mode | Outcome |
|---|---|
| `strict` (default) | `healthy` only if every byte parses to a clean EOF. Any parse, CRC, semantic or I/O error, or a size change during replay, gives `failed` with `state=None`. |
| `tail_inspect` | Requires a trusted `acked_offset` supplied by the caller. Returns `recovered_prefix` only if all of these hold: (1) the error kind is `partial_header`/`partial_payload` **and** an independent size check shows the frame really runs past EOF; (2) the error is at the last good offset; (3) `acked_offset` is a record boundary seen in this replay and is `<= last_good_offset`. Everything else is `failed`, including a CRC error on a complete final frame. |

Rules:
- A WAL shorter than `acked_offset` is always rejected (`shorter_than_ack`).
- ACK history is never inferred from CRC or EOF.
- The source WAL is never truncated or modified.
- `recovered_prefix` sets `append_allowed=False`. The torn frame is still on disk, so a
  later append would be unreachable. Repairing or rewriting the WAL is a separate, out-of-scope step.

## Test commands
From `storage/`:
```
python3 minikv/run_day20_tests.py
```
This runs `minikv.tests.test_log` (the Day 19 regression tests) and `minikv.tests.test_recovery` with
`PYTHONDONTWRITEBYTECODE=1 -W error::ResourceWarning`. It writes the raw output to
`results/day20_test_output.txt` and the environment (with source SHA-256s) to `results/day20_env.txt`.

## Results (from `results/day20_test_output.txt`)
- Environment: Python 3.12.3, Linux 6.8.0-149-generic **aarch64**, 4 CPUs. The temp files were
  on `/tmp` (ext4 on an LVM root volume).
- Day 19 regression: `Ran 32 tests` → `OK`, exit 0.
- Day 20 recovery: `Ran 14 tests` → `OK`, exit 0.

| Required case | Test class | Key assertions | Result |
|---|---|---|---|
| Healthy control | `Test20aHealthyControl` | Exact reference state and `replay_count`; `last_good_offset == size`; ACK boundary, ACK that is not a boundary, ACK beyond EOF | ok |
| Truncated tail | `Test20bTruncatedTail` | strict → `failed`/`partial_payload` at the last record start; tail mode → `recovered_prefix`, exact prefix state, `append_allowed=False`; partial header; ACK beyond EOF, inside the torn frame, or not a boundary → `failed` | ok |
| Middle payload bit flip | `Test20cMiddlePayloadBitFlip` | `crc_mismatch` at record 2's offset in both modes, `state=None` | ok |
| Final complete-frame CRC | `Test20dFinalFrameCrc` | A flipped payload bit or stored-CRC bit → `failed`/`crc_mismatch`, even in tail mode | ok |
| Abrupt process exit | `Test20eAbruptProcessExit` | The child SIGKILLs itself after 5 ACKs; the parent checks every ACK offset before sending `GO`; all 5 ACKed records are present byte for byte and in order | ok |
| Strict semantic / I/O | `Test20fStrictSemanticAndIoErrors` | A tail record with a valid CRC but bad version, an unclassified parser error, injected EIO mid-read, and a missing file all → `failed` | ok |

Every recovery call in the tests runs with the WAL `chmod 0444`, and the test
asserts that its SHA-256, size and `mtime_ns` are unchanged.

Sample reports from the run (134-byte synthetic WAL with 5 records):

| Scenario | Mode / ACK | Status | Replayed | Last good | Error offset / type | Elapsed (s) |
|---|---|---|---|---|---|---|
| healthy | strict | healthy | 5 | 134 | – | 0.000040 |
| truncated tail | strict | failed | 4 | 112 | 112 / partial_payload | 0.000025 |
| truncated tail | tail, ACK=112 | recovered_prefix | 4 | 112 | 112 / partial_payload | 0.000028 |
| truncated tail, ACKed record lost | tail, ACK=134 | failed | 0 | 0 | 124 / shorter_than_ack | 0.000008 |
| middle bit flip | tail, ACK=0 | failed | 2 | 57 | 57 / crc_mismatch | 0.000020 |
| final-frame CRC | tail, ACK=112 | failed | 4 | 112 | 112 / crc_mismatch | 0.000019 |

The elapsed times are single runs on tiny files. They are not a benchmark.

## Limitations
- **The process-exit test covers process death only.** The child's records sat in the kernel page cache,
  so they survived SIGKILL. That includes one record that was flushed but **never synced or ACKed**, which the test asserts
  is present and which overwrites an ACKed key in the recovered state. Valid unACKed operations
  may survive. The contract does not promise that, and it would not hold for an OS crash or power
  loss. No OS crash, VM reset or power cut was tested, and passing tests do not show
  physical durability.
- **Losing a complete final record is invisible without trusted completeness metadata.** If
  the file ends exactly on a record boundary, strict replay reports `healthy`
  (`test_complete_final_record_loss_is_invisible_without_ack`). Only an `acked_offset`
  recorded elsewhere and trusted (rejected as `shorter_than_ack`) reveals it. Where that
  offset is stored and how it is made durable is not implemented here.
- If a length field is corrupted upward on the final frame, the frame looks the same as a torn
  tail. It is accepted only behind the ACK gate, so no ACKed record is dropped. The
  unACKed bytes are discarded without being identified.
- A zero-filled tail (length 0) is reported as `bad_length` and fails. It is never treated as a torn tail.
- No WAL repair, truncation, checkpoint or parent-directory fsync. There is a single writer only. After an
  append or sync failure the writer stops, as the child does.
