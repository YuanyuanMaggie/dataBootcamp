Implement Day 19 of MiniKV in the existing storage repository. Read the applicable AGENTS.md and inspect git status first. Preserve existing files and propose a concise implementation plan before editing.

Goal: implement a minimal, reusable append-only WAL for synthetic FRS-01 checkpoint and key-value updates.

Files: minikv/log.py, minikv/tests/test_log.py, and minikv/README.md.

Public API:
- append_record(file, op, key, value=b"") -> starting byte offset
- iter_records(file) -> iterator of (op, key, value)
- sync_log(file) -> flush Python buffers then os.fsync
- CorruptionError exception including the offending byte offset

Format:
- Header: struct "<II", payload length and CRC32.
- Payload prefix: struct "<BBII", version=1, operation PUT=1 or DELETE=2, key length, value length.
- Followed by key bytes and value bytes.
- Compute zlib.crc32 over the entire payload.
- Reject payload lengths below 10 bytes or above 1 MiB before reading or allocating payload memory.
- Reject empty keys, unknown versions or operations, inconsistent field lengths, and DELETE records with non-empty values.
- Allow empty values for PUT and arbitrary binary bytes.
- Use a binary regular file with one writer and no concurrent reader/writer contract.
- Handle short writes and propagate I/O failures. After a failed append, the caller must stop writing until recovery.
- append_record does not imply a durable ACK.
- sync_log must propagate flush/fsync failures.
- At clean EOF return normally. At partial header, partial payload or checksum mismatch raise CorruptionError. Do not silently skip corrupted records or truncate existing files.
- Document that newly created WAL files require a separate directory durability protocol.

Tests using standard-library unittest and tempfile:
1. Empty log.
2. PUT and DELETE round trip.
3. Multiple records, including repeated key updates and deletion, preserve order.
4. Empty PUT value and arbitrary binary data.
5. Partial header.
6. Partial payload.
7. Single-bit payload corruption.
8. Oversized payload length.
9. Invalid version, op and inconsistent internal lengths with recomputed CRC.
10. Short write and injected fsync failure.
11. Close and reopen file then read exact original records.

Use synthetic data and temporary test files only. No external network, dependencies, cloud resources, destructive commands or automatic commits.

Run correctness tests and capture their raw output. Draft a short README from actual evidence: objective, format, hypotheses, test commands, results, limitations. Do not claim power-loss durability or production transaction support. Do not invent benchmark results.

Show changed files, critical code locations and the actual diff for human review. Keep Day 20 recovery policy, MemTable and performance optimization out of scope.