Implement Day 20 crash recovery in the existing MiniKV project.

First inspect AGENTS.md, the existing Day 19 WAL implementation and tests (under the folder /storage/minikv). Explain the current record format, append API, parser errors, and sync contract. Propose a small implementation plan before editing.

Reuse the existing binary format and validation logic. Implement recovery.py to replay PUT and DELETE records in order into a private temporary dictionary. Publish a healthy state only after successful recovery. Strict mode is the default and must reject all parsing, checksum, semantic and I/O errors.

Implement explicit conservative tail-recovery inspection: only a genuinely incomplete final frame may be considered for recovery, and only when a separately supplied trusted expected ACK offset is a verified record boundary not beyond the last good offset. Never infer ACK history from CRC or EOF. Full-frame CRC errors must fail even at the end. If the parser cannot distinguish the error, fail closed. Do not truncate or modify the source WAL; a recovered prefix must not authorize further appends to a damaged WAL.

Report status, replay count, last good byte offset, error offset, error type and elapsed time. Reject a WAL shorter than the known ACK boundary. Document that complete final record loss may be invisible without trusted completeness metadata.

Use existing tests and add a healthy control plus four failure tests: truncated tail, middle payload bit corruption, final complete frame CRC corruption, and abrupt subprocess exit without normal cleanup after verified ACKs. Use temporary synthetic files only. For the process-exit test, independently observe ACKs in the parent before the child exits abruptly. Verify all acknowledged operations survive under this process-only test, and explain that valid unacknowledged operations may survive too.

Include test assertions for exact reference state, error offsets and source-file immutability. Run the existing Day 19 tests as regression tests. Add a reproducible test runner and capture raw output and environment automatically. Draft a concise existing project README section from actual results. Do not invent results.

Constraints: Python standard library, single writer, no cloud, no network, no package installation, no production data, no destructive commands. No checkpoint implementation, no SSTable, no transactions, no concurrent writers. Stop after write or sync failures. Keep the diff minimal. Show the critical code paths and actual test output for human review.