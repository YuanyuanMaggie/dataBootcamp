Read the repository AGENTS.md and case/workload-spec.md.

Implement a small Python durability benchmark under day17/ using only the standard library.

Compare three ACK policies:
1. Buffered: ACK immediately after a successful full write.
2. Per-record fsync: ACK only after fsync succeeds.
3. Batch fsync: ACK all pending records only after fsync succeeds, with batch size 32.

Experiment requirements:
- 4099 deterministic records, each 4096 bytes, seed 42.
- Same record bytes, ordering and workload across all modes.
- Single writer, three repetitions per mode, rotated run order.
- Use os.open/os.write with correct handling of partial writes.
- Pre-create and synchronize each experiment file and its directory outside the timed section.
- Correctly handle the final partial batch.
- Never ACK a record if its required fsync fails.
- Record per-record ACK latency, including batch waiting.
- Record wall/user/sys time, ACK throughput, p50/p99, bytes, fsync count, errors and SHA-256 verification.
- Measure a final fsync after buffered ACK completion separately so deferred work is visible.
- Validate the exact file contents outside the performance timing window.

Write raw per-record CSV and per-run summary CSV. Record failed runs rather than silently skipping them.

Add tests for content equality, partial batches, short writes and injected fsync failures.

Constraints:
- Only write to newly created experiment directories inside day17.
- No sudo, drop_caches, external services, package installs, or existing file deletion.
- Do not modify previous day folders.
- Do not claim that readback proves power-loss durability.

First propose your implementation and test plan. Wait for my approval before editing files.

After implementation, present the diff, test commands, test output and remaining limitations. Do not invent any benchmark results.