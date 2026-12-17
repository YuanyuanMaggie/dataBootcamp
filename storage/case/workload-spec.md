# FRS-01 — Synthetic Financial Research Storage Platform

## Scope
Fictional research storage workload. All production-scale inputs are modeling assumptions, not measured capacity.

## Workloads
| Workload | Provisional requirements |
|---|---|
| Market ingestion | Timestamp, symbol, sequence, price, volume; duplicates and late corrections |
| Interactive research | 10,000 read QPS, average 64 KiB; p99 ≤ 50 ms; error rate ≤ 0.1% |
| Backtesting | Shared versioned data, 100/300/1000 workers; measure job wall time and cost/job |
| Checkpoint | Explicit durable ACK and recovery contract |
| Scratch | Recomputable data; temporary data loss is acceptable |
| Migration | Illustrative 1 PB dataset; model 1×/3×/10× growth |

## Day 17 Local Fixture
- Seed: 42
- Record size: 4096 bytes
- Records: 4099
- Single writer, sequential append
- Identical deterministic records across policies
- Checkpoint durability: zero acknowledged-record loss within the explicitly supported failure model
- Scratch durability: no per-record persistence requirement

## Unknowns
- Production write QPS and write latency SLO
- Acceptable checkpoint recovery time
- Node-level failure protection and replication requirements
- Cloud storage configuration, pricing and limits
- Real workload distribution

## Evidence
Day 17: ACK policy benchmark and durability contract.
Day 29: versioned market dataset and access trace manifest.