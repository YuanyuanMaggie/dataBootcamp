# High Performance Storage & AI-native Engineering — Curriculum Tracker

Curriculum source: `storage_ai_engineering_syllabus_v3.1_2026-12-14.md` (60-session v3.1, effective 2026-12-14). v3, v2 and v1 are historical; all earlier entries refer to their then-current syllabus.
Last curriculum migration: 2026-12-14 (no new learning evidence). Historical assessment dates retained.
Session numbers are study sessions, not calendar dates; breaks do not advance the syllabus.
Status values: `not started | in progress | complete | blocked`.

**Current position: Day 01–16 closed. W2 closed by user-directed waiver; full Exit Gate not met. Day 15 complete by user-directed closure (86/100); Day 16 complete by user-directed closure (93/100), W3 · Filesystems & Durability.**

## Workspace

- Ubuntu VM / QEMU-UTM, aarch64, Linux `6.8.0-149-generic`, 4 vCPU, ~5.8 GiB RAM, ext4 guest filesystem.
- Lab root: `~/dataBootcamp/storage/`; use `dayXX` subdirectories.
- Commands for new labs should have preceding Chinese explanations. Do not claim guest I/O counters prove physical SSD I/O.

## Progress

| Session | Authoritative topic | Status | Submitted evidence / assessment |
|---|---|---|---|
| Day 01 | 简短 Baseline Review + Ubuntu 实验环境核验 | complete | `baseline.md`, environment, CPU-bound vs paced I/O-wait benchmark, concept and EM answers; **85/100**. |
| Day 02 | Process、Syscall 与 Scheduling | complete | 1/2/4 processes × 3 repetitions, 8M iterations, checksum consistency; original wall means 0.4330/0.2451/0.1281 s, speedup 1/1.77/3.38; **82/100 provisional**. Clean rerun later accepted during Day 07, including `/usr/bin/time` CPU evidence. |
| Day 03 | CPU Cache 与 Memory Hierarchy | complete | NumPy locality test, 2 sizes × 3 strides × 5 repetitions, experiment interpretation and guided EM; **82/100**. |
| Day 04 | Virtual Memory / TLB / Page Fault | complete | Anonymous and file-backed `mmap`, 3 process runs, phase faults/RSS/`read_bytes`, concept and guided EM; **91/100 provisional**. |
| Day 05 | Threads、Processes、Async 与 GIL | complete | 21-row concurrency experiment (7 configurations × 3 repetitions), CPU-bound and synthetic I/O-wait comparisons, guided EM; **89/100**. |
| Day 06 | Queueing、Backpressure 与 Little’s Law | complete | 12 runs, request-level latency, queue-depth and summary CSVs; offered 20/60 QPS, 4 workers × 100ms simulated service, unbounded vs bounded reject; **91/100**. |
| Day 07 | W1 综合验收 / Computing 基础 | complete | Closed-book Q1–Q5 and targeted corrections; **W1 competencies 8/10**; Day 02 and Day 06 clean reruns accepted from `day02_day06.tar.gz`; Guided EM diagnosis **17/20**; `computing-cheatsheet.md` content submitted and key misconceptions corrected through follow-up answers. User elected to close the session with submitted evidence. |
| Day 08 | HDD、SSD、NVMe 与性能单位 | complete | `device-paths.md` (paths and corrections), `throughput-table.csv` (16/16 calculations), `model-output.txt` (baseline), `env.txt`, sensitivity-analysis answers, Q1–Q5 and guided EM decision; original course `device_model.py` used unchanged, not independently implemented; **89/100**. |
| Day 09 | FTL、Garbage Collection、Write Amplification | complete | 8 × 4-page Python FTL toy simulation, random20/hot4 CSV and outputs, environment, concept Q1–Q7, workload interpretation and Guided EM; **87/100** (28/30, 26/30, 18/20, 15/20). Reference starter code modified for hot workload, not independently implemented. |
| Day 10 | Linux I/O Path + Page Cache | complete | 1 GiB × 3 evict/warm pairs, `pagecache-results.csv`, `/proc/self/io`, `iostat.log`, `strace` excerpt, `env.txt`, concept answers, Guided EM response; **85/100**. User explicitly requested closure on 2026-12-03. `io-path.md` **not submitted**; missing artifact documented as waived for session closure, not falsely marked delivered. |
| Day 11 | Buffered vs Direct I/O / Measurement Caveats | complete | Nine successful reads, environment, filesystem, CSV, iostat, concept and EM answers, two remediation answers; **86/100**. User-directed closure; `io-modes.md` waived for session closure, not submitted; independent rerun not verified. |
| Day 12 | fio Sequential I/O | complete | Four workloads × three repetitions, CSV, environment, job configuration, script, initialization JSON, file allocation, iostat/run-order evidence, concept answers, summary draft and Guided EM; **89/100**. User-directed closure on 2026-12-07; formal raw JSON and final report completion waived for session closure, not delivered. |
| Day 13 | fio Random I/O | complete | Five configurations × three repetitions, 15 raw JSON, CSV, scripts, environment, iostat/run-order, Q1–Q5, Guided EM and two remediation answers; **89/100**. User-directed closure on 2026-12-08; unfinished report sections waived. |
| Day 14 | W2 Review: iodepth / p99 / fio validity | complete | 15 raw JSON, QD sweep, CSV, iostat, partial report, Q1–Q5, Guided EM and R1–R4; **88/100**. User-directed closure 2026-12-08; remaining deliverables waived, not delivered. W2 8/10; full Exit Gate not met. |
| Day 15 | Files、Directories、Inodes、Extents | complete | `day15.tar.gz`: five labs, 18 benchmark rows, scripts, environment, path diagram, partial `inode-notes.md`, Q1–Q5, Guided EM; **86/100 after R1–R3**. Unlink corrected; metadata diagnosis and conditional EM reasoning improved. Offset arithmetic check and corrected/completed report waived for session closure by user; independent clean rerun not verified. |
| Day 16 | Page Cache Dirty Pages / Writeback | complete | `day16-results.tar.gz`: six runs, 3,072 write latency rows, 1,615 monitor rows, scripts, report, Q1–Q5 and Guided EM; **93/100 after R1–R3**. Oral remediation passed; corrected report submission waived by user-directed closure (2026-12-12). |
| Day 17 | fsync / fdatasync / Durable Boundaries + AI kickoff | not started | Next session; no new evidence. |
| Day 18 | Crash Consistency / Journaling / Atomicity | not started | — |
| Day 19 | WAL / Append-only Log v0 | not started | — |
| Day 20 | Crash-tail Recovery / Checkpoint / Corruption | not started | — |
| Day 21 | W3 Gate — Durability + AI foundations | not started | — |
| Day 22 | Database Architecture / OLTP vs OLAP | not started | — |
| Day 23 | Database Pages / Buffer Pool / B+Tree | not started | — |
| Day 24 | LSM / RocksDB / Read and Write Paths | not started | — |
| Day 25 | MiniKV CRUD / WAL / MemTable / Restart | not started | — |
| Day 26 | MiniKV SSTable / Flush / Read Path | not started | — |
| Day 27 | Compaction / Bloom / Amplification | not started | — |
| Day 28 | W4 Gate — MiniKV + real RocksDB compaction | not started | — |
| Day 29 | Time Series Model / Ingestion / Partitioning | not started | — |
| Day 30 | Columnar Storage / Parquet / Compression / Query Execution | not started | — |
| Day 31 | Time Series Workloads / Partition Keys / Backfill | not started | — |
| Day 32 | Block / File / Object + Storage Adapter | not started | — |
| Day 33 | S3 APIs / Consistency / Request Performance | not started | — |
| Day 34 | GCS APIs / Generations / Migration Semantics | not started | — |
| Day 35 | W5 Gate — Time Series + Object interim | not started | — |
| Day 36 | Object Performance / Range / Concurrency | not started | — |
| Day 37 | Object Metadata / Small Objects / FUSE | not started | — |
| Day 38 | Cloud Economics / Block / VM Limits / Migration Cost | not started | — |
| Day 39 | Cloud File / Parallel FS / Migration Cutover | not started | — |
| Day 40 | Network I/O / TCP / RPC / Distributed Filesystem | not started | — |
| Day 41 | Metadata / Partitioning / Hotspots / Online Rebalance | not started | — |
| Day 42 | W6 Gate — Cloud Migration + Sharding / Distributed interim | not started | — |
| Day 43 | Replication / Consistency / Quorum / Raft | not started | — |
| Day 44 | Two-process Replication Prototype | not started | — |
| Day 45 | Failure Injection / Erasure Coding / Backup and Restore | not started | — |
| Day 46 | Database Transactions / Distributed Storage Integration | not started | — |
| Day 47 | Multi-tier Cache / Working Set / Data Locality | not started | — |
| Day 48 | HPC Read Path / Parallel FS / Prefetch / Data Locality | not started | — |
| Day 49 | W7 Gate — Distributed + Cache interim | not started | — |
| Day 50 | Cache Performance / Economics / Multi-tenancy | not started | — |
| Day 51 | Blind RCA I / End-to-end Observability / Profiling | not started | — |
| Day 52 | Blind RCA II / Saturation / Backpressure / QoS | not started | — |
| Day 53 | AI Workflow / Spec / Reusable Runner | not started | — |
| Day 54 | AI Review / Automation / Evaluation | not started | — |
| Day 55 | 10× Capacity / FinOps / Build vs Buy | not started | — |
| Day 56 | W8 Gate — Independent AI rapid prototype + performance | not started | — |
| Day 57 | Cross-team Architecture / Baseline Retest | not started | — |
| Day 58 | ADR / Storage Reliability / Annual Portfolio Roadmap | not started | — |
| Day 59 | Reproducibility / Packaging / Targeted Gate Gaps | not started | — |
| Day 60 | Final Mock EM Review / Ten Competency Defenses | not started | — |

## Accepted experiment evidence

### Day 02 — Parallel processes

- Original means: 1 worker 0.4330 s; 2 workers 0.2451 s; 4 workers 0.1281 s. Speedup 1.00× / 1.77× / 3.38×; parallel efficiency 100% / 88.3% / 84.5%.
- Day 07 archive included `cpu_benchmark.py`, `process-benchmark.csv`, and `/usr/bin/time` rerun records for 1/2/4 workers. Reported aggregate CPU utilization ~100% / 193% / 356%, consistent with CPU parallelism. CPU utilization above 100% uses multi-core aggregation, not a single core exceeding its capacity.
- Whole-script `/usr/bin/time` wall measurements and per-benchmark CSV wall measurements use different scopes; do not equate them.

### Day 03 — CPU cache locality

- 8 MiB and 128 MiB uint64 arrays, strides 1/16/64, five repetitions per configuration. Sequential access was generally faster; some stride comparisons were non-monotonic.
- Interpretation accounts for cache-line locality, TLB effects, prefetch, NumPy implementation, number of operations and VM noise. No direct hardware cache-miss count was measured.

### Day 04 — Virtual memory

- 64 MiB anonymous and file-backed mmap, three independent processes; first anonymous write 16,384 minor faults; first file read 1,024 minor faults; repeated access 0 phase minor faults; phase major faults and `proc_read_bytes` 0.
- Minor fault does not imply disk I/O. Page-fault counters, process I/O counters and host physical-device reads have distinct scopes.

### Day 05 — Concurrency

- CPU serial ~976.9 ms, threads ~1003.1 ms, processes ~333.7 ms; synthetic wait serial ~1465.3 ms, threads ~369.5 ms, asyncio ~372.4 ms, processes ~486.1 ms.
- Conventional CPython GIL constrains concurrent Python bytecode execution within one interpreter, not all native code. Concurrency does not necessarily mean simultaneous CPU execution.

### Day 06 — Queueing and overload

- Original 60 offered QPS: unbounded accepted p99 ~2,717 ms, queue maximum ~103–104, 0% rejection; bounded reject accepted p99 ~319 ms, queue maximum 8, rejection ~32.1%. Rerun accepted p99 ~2.72 s vs ~306–309 ms; rejection 96/300 per rerun.
- Simulated 4 workers × 100ms service yields ~40 requests/s nominal capacity. Accepted p99 improvement does not by itself establish end-to-end SLO improvement; rejection and retries matter.
- `bounded_reject` is admission control/load shedding. Blocking backpressure instead delays the producer and can propagate waiting or timeouts upstream. Little’s Law uses stable averages and consistent system boundaries, not p99.

### Day 08 — HDD, SSD, NVMe and performance units (complete)

- **Concepts 27/30:** Q1–Q5 answered; corrected the distinction between Flash Page, Erase Block and out-of-place update; follow-up confirmed FTL remaps logical addresses to new physical pages, while GC later reclaims blocks.
- **Implementation / Reproducibility 27/30:** `throughput-table.csv` submitted with 16 correct combinations (4/16/256/1024 KiB × 100/1,000/10,000/100,000 IOPS), both MB/s and MiB/s. `model-output.txt` submitted with HDD random 4 KiB 8.187 ms / 122.1 IOPS / 0.500 MB/s and hypothetical SSD 4 KiB 12,500 IOPS / 51.20 MB/s. User confirmed the supplied `device_model.py` was used unchanged; independent code implementation **not assessed**. `env.txt` submitted: Ubuntu 6.8.0-149-generic aarch64, Python 3.12.3, 4 vCPU, 5.8 GiB RAM, ext4, 50 GB virtio `vda`, 36 GB free. Guest `ROTA=1` does **not** establish the host's physical device type.
- **Experimental Reasoning 18/20:** Explained seek increase → higher random-read latency and lower QD1 IOPS; larger blocks → higher per-request transfer time but potentially much higher throughput; SSD latency 80→160 µs → QD1 IOPS 12,500→6,250. Quantified modeled HDD changes: seek 4→8 ms gives 8.187→12.187 ms and 122.1→82.1 IOPS; block 4→256 KiB gives 8.187→9.478 ms and 0.50→27.66 MB/s. These are **model predictions, not measured device performance**.
- **Technical Communication / EM 17/20:** Selected NVMe SSD provisionally for 4 KiB random-read workload and HDD provisionally for sequential cost-sensitive scan; on comparative evidence, chose less expensive SATA SSD when both SATA and NVMe satisfied the stated 20k IOPS and p99<2 ms SLO. Follow-up identified headroom, peak traffic, and representative sustained measurements as decision conditions.
- **Final score: 89/100. Status: complete.** `device-paths.md` submitted with hypotheses and HDD random/sequential plus SSD random paths; SSD sequential path and observability limitations were supplied and corrected in discussion. No claim of independent physical SSD benchmark or standalone implementation. No requirement to resubmit unchanged course starter code.
- **Carry-over / review:** Revisit FTL/GC/write amplification on Day 09; distinguish logical vs physical I/O, and HDD positioning cost vs transfer cost. Review after approximately 1/3/7/14 *study sessions*.

## Day 09 — FTL/GC/WA accepted evidence

- Submitted Ubuntu 6.8.0-149-generic, Python 3.12.3, 5.8 GiB RAM, ext4 on LVM, VM virtio block information; guest ROTA is not evidence of host physical media.
- 8 flash blocks × 4 pages, 60 host writes per workload. Random20: 81 NAND programs, 21 GC copies, 14 erases, WAF 1.35, max toy work 10. Hot4: 61 NAND programs, 1 GC copy, 9 erases, WAF ~1.017, max toy work 8.
- Explains GC victim valid page copying, WAF versus p99 scope, and static wear-leveling role; corrected misconception that repeated logical LBA updates necessarily wear the same physical block.
- Guided EM: recognizes competing explanations (thermal throttling, cache depletion, queue saturation), recommends controlled experiments; carry-over: articulate precise changed variable, controlled conditions, predicted result and reversal rule on Day 12–14.
- **Score 87/100; Day 09 complete.** Review after approximately Day 10/12/16/23 study sessions.

## Day 10 — Linux I/O Path + Page Cache (closed 2026-12-03)

- **Score: 85/100** (Concepts 25/30; Implementation/Reproducibility 27/30; Experimental Reasoning 18/20; Technical Communication/EM 15/20). Score reflects submitted work and the outstanding missing `io-path.md`; no score increase was inferred from selecting correct review answers.
- **Experiment:** six 1 GiB reads, 1,024 read calls each. Evict attempts `read_bytes=1,073,741,824` each; warm reads `read_bytes=0` each. Wall times evict 2.268/0.503/0.388 s; warm 0.717/0.080/0.118 s. Application throughput varies widely even for identical `read_bytes`, so do not infer physical SSD bandwidth from these rates.
- **Environment:** Ubuntu 6.8.0-149-generic, aarch64, Python 3.12.3, 4 vCPU, 5.8 GiB RAM, 4 KiB page size; ext4 on `/dev/mapper/ubuntu--vg-ubuntu--lv` (LVM/dm-0), backed by guest virtual `vda` (50 GiB). `findmnt` and `lsblk` submitted.
- **Guest block evidence:** `iostat -dx` samples show both `dm-0` and `vda` with overlapping read traffic; sample `vda` peak ~1,383,424 kB/s, `r_await` 0.38 ms, `aqu-sz` 0.56, `%util` 29%. Do not add stacked device bytes or assume sampling aligns exactly to six individual reads. Host cache and physical NAND reads were not measured.
- **Syscall evidence:** `strace` excerpt includes `openat("syscall-demo.txt")`, `read(...,131072)=6`, `read(...)=0` (EOF), and `close`; this establishes syscall activity, not disk I/O.
- **Concepts:** Original Day 10 Q1/Q3/Q4/Q5 correct; Q2 misconception: `POSIX_FADV_DONTNEED` is a cache-eviction hint, not an I/O read and not forced direct I/O. User then selected correct answer **B** in targeted check. Also selected **C** on p99 SLO/Cache Miss/Block I/O correlation check. Follow-up confirms recognition; independent free-text explanation of DONTNEED remains a review item.
- **EM:** Asked for cold/warm vs production, repetitions, p99, block I/O and SLO; initially phrased p99 below SLO as evidence of SLO failure, corrected to distinguish bottleneck from SLO violation. Review production cache-hit ratio, cold-request p99 and causal alignment before choosing storage upgrades.
- **Acceptance exception:** `io-path.md` (required by v2) **not submitted**. User explicitly requested Day 10 closure; session recorded `complete` by user-directed closure with a documented outstanding artifact, **not** a claim that all Required deliverables were met. W2 Exit Gate cannot count this artifact as delivered. Suggested minimal carry-over: a one-page path diagram and observation boundaries, optionally in Day 11 `io-modes.md`.
- **Review queue:** revisit DONTNEED vs subsequent read, `dm-0` vs `vda` double-counting, host cache boundary, cache-hit ratio/p99/SLO decision after ~1/3/7/14 study sessions (roughly Day 11/13/17/24 if no breaks or skipped sessions).

## Day 11 — Buffered vs Direct I/O (closed 2026-12-04)

- **Score: 86/100** (Concepts 27/30; Implementation/Reproducibility 27/30; Experimental Reasoning 16/20; Technical Communication/EM 16/20).
- Accepted evidence: `env.txt`, `filesystem.txt`, `io-modes-results.csv`, `iostat.log`, five free-text answers, Guided EM and two remediation answers. Ubuntu ARM64, 4 vCPU, 5.8 GiB RAM, ext4/LVM/vda, Python 3.12.3; 512 MiB per read, 1 MiB blocks, single blocking reader, three repetitions per mode.
- All nine reads successful. Buffered hint and Direct each accounted for 512 MiB process and guest block reads per run; warm reads accounted for zero. Mean wall times 255.05/50.26/169.65 ms (hint/warm/direct); mean system times 197.33/49.68/15.53 ms. Host cache and physical SSD activity unknown; CPU overhead mechanisms are hypotheses without profiling. iostat windows are not attributable to individual runs.
- Independently explained DONTNEED as an eviction hint, not a read; distinguished process waiting from CPU execution after correction. Direct I/O bypasses ordinary page-cache data path, not block I/O or application buffer pool. Controlled experiment and double-caching reasoning still developing; user recognizes host cache as a possible, unverified cause.
- **Acceptance exception:** user explicitly requested closure and declined `io-modes.md` on 2026-12-04. Report waived for session closure, not delivered. Independent clean rerun not verified. No further Day 11 submission required; do not count missing artifacts as delivered at W2 Exit Gate.
- Review queue: Day 12/14/18/25 approximately; controlled variables, host cache evidence boundary, application vs OS cache hits, double caching, CPU cost vs latency.

## Day 12 — fio Sequential I/O (closed 2026-12-07)

- **Final score: 89/100** (Concepts 29/30; Implementation/Reproducibility 29/30; Experimental Reasoning 15/20; Technical Communication/EM 16/20).
- Accepted: `env.txt`, `jobs/seq.fio`, `run-seq.sh`, `prepare.json`, `file-stat.txt`, `seq-results.csv`, iostat/run-order evidence, `seq-summary.md` draft, five original concept answers, two follow-up answers, Guided EM.
- QEMU ARM64, 4 vCPU, 5.8 GiB RAM, ext4/LVM/vda, fio 3.36; 1 GiB dedicated file, psync, direct=1, QD1, one worker, fixed size, no explicit warm-up, three repetitions per workload. All 12 CSV rows report full 1 GiB. Initialization error=0, 4096 writes, no short/drop I/O, end_fsync configured; file allocation verified. Formal writes did not configure per-write fsync; durability not established.
- Mean IOPS / MiB/s / median per-run p99 (µs): 4 KiB read 4971.9 / 19.42 / 292.9; 256 KiB read 4554.0 / 1138.50 / 411.6; 4 KiB write 5145.3 / 20.10 / 309.2; 256 KiB write 4525.5 / 1131.37 / 544.8. Read/write bandwidth gains ~58.6×/~56.3×; 256 KiB read spread 36.87%; short runs and host cache limit sustained-performance inference. Guest block activity does not establish physical SSD performance.
- Concepts: correctly computes IOPS, explains block-size/latency trade-off, time-based repeated reads, measurement boundary and confounding variables; independently calculates CPU time 4 s vs 0.08 s. Read amplification recognized, cross-workload contention mechanism still developing. Sampling-window reasoning not independently assessed.
- EM: chose conditional validation of larger requests for end-to-end Research Job runtime; shared-resource contention, concrete test design and SLO guardrails supplied in coaching, not independently demonstrated in full.
- **Acceptance exception:** user explicitly requested closure without further evidence on 2026-12-07. Twelve formal raw fio JSON files not submitted/verified; final report blanks waived. No further Day 12 submission required. Four distinct workloads are supported by CSV, not verified raw JSON; do not count missing raw artifacts as delivered at W2 Exit Gate. Independent clean rerun not verified. Score retained as previously assessed, not increased for waiver.
- Review queue: Day 13/15/19/26 (~1/3/7/14 sessions); Day 14 weekly review additionally covers queue depth, saturation, sampling windows, and reproduction. Reinforce read amplification, CPU efficiency, controlled experiments, and cross-workload SLO trade-offs.

## Day 13 — fio Random I/O (closed 2026-12-08)

- **Final score: 89/100** (Concepts 28/30; Implementation/Reproducibility 29/30; Experimental Reasoning 16/20; Technical Communication/EM 16/20). Retains assessed score after two remediation answers; no increase for closure waiver.
- Evidence: `day13-results.tar.gz`, environment, job file, runner/parser, initialization JSON, file allocation, 15 formal raw JSON, CSV, iostat/run-order logs, partial `random-summary.md`, Q1–Q5 and Guided EM. All 15 formal jobs report error=0. fio 3.36, psync, direct=1, QD1, one worker, 1 GiB file, 20.001 s measured runtime, 5 s configured ramp, three seeds. Corrected invalid `random_distribution=uniform` to `random` after two failed attempts; add syntax validation to future scripts.
- Mean IOPS / MiB/s / median per-run p99 (µs): 4K sequential read 4435.68 / 17.33 / 528.384; 4K random read 4424.53 / 17.28 / 544.768; 16K random read 4166.77 / 65.11 / 651.264; 4K random write 4613.64 / 18.02 / 577.536; 16K random write 4535.21 / 70.86 / 552.960. Random-read penalty ~0.25%, smaller than run-to-run spread; no demonstrated meaningful difference under tested conditions. All five configurations improved across repetitions; host cache warming remains a hypothesis, not a finding. Guest block I/O does not prove physical SSD I/O; write completion does not establish durability.
- Concepts and EM: correctly chose 4K option for 30k QPS at zero cache hits; recognized application p99 and scan contention require testing at 80% hits. Baseline/control design and queueing causal chain required coaching. Remediation: correctly identified conditional 4x QD scaling and proposed cache-mode A/B repetitions; latency growth/saturation, controlled variables and supporting/refuting outcomes supplied in coaching, not independently fully demonstrated.
- **Acceptance exception:** user explicitly closed Day 13 on 2026-12-08. Unfinished tail latency, variation, confounders and next-experiment report sections waived for session closure, not delivered. Independent clean rerun and actual host cache mode not verified. No further Day 13 submission required.
- Review queue: Day 14/16/20/27 approximately; QD versus actual outstanding I/O, saturation, tail latency, systematic bias and controlled contention experiments.

## Day 07 — W1 Exit Gate (complete)

- [x] Review Process, Virtual Memory, CPU Cache, Concurrency, Queueing and Backpressure.
- [x] Reproduce at least two experiments: Day 02 and Day 06 clean reruns accepted.
- [x] Complete closed-book Q1–Q5, targeted remediation and five-competency assessment.
- [x] Submit Computing Cheat Sheet content and resolve key conceptual errors in follow-up answers.
- [x] Guided EM diagnosis accepted: **17/20**.
- [x] Knowledge Map updated below.

**W1 competency scores (0–2 each; total 8/10):**

| Competency | Score |
|---|---:|
| Process / CPU / Scheduling | 1/2 |
| CPU Cache / Memory Hierarchy | 2/2 |
| Virtual Memory / Page Fault | 2/2 |
| Concurrency / GIL / Parallelism | 1/2 |
| Queueing / Backpressure / Little’s Law | 2/2 |
| **Total** | **8/10** |

These are weekly knowledge ratings, not the four-category 100-point lab grade. The user has explicitly accepted closure of Day 07; no further Day 07 submission is required.

## Knowledge Map

Levels: L0 unknown; L1 recognize; L2 explain; L3 apply; L4 analyze trade-offs; L5 teach/lead. Ratings reflect demonstrated evidence, not claims of comprehensive mastery.

| Topic | Level | Evidence |
|---|---|---|
| Wall/user/sys and CPU-bound vs waiting | L3 | Day 01 experiment and explanation. |
| Multiprocessing, speedup, efficiency | L3 | Day 02 1/2/4-process experiment and Day 07 rerun. |
| CPU cache, locality and memory hierarchy | L3 | Day 03 stride experiment; Day 07 explained RAM-resident Page Cache can serve an L3 miss without SSD I/O. |
| Virtual memory and minor/major page faults | L3 | Day 04 mmap experiment and Day 07 interpretation. |
| Concurrency, CPython GIL, processes/threads/asyncio | L3 (developing) | Day 05 experiment; Day 07 corrections distinguish concurrency from simultaneous execution. |
| Queueing, Little’s Law, SLO and load shedding | L3 | Day 06 experiment; Day 07 correctly applied system boundary and accounted for rejected requests. |
| Guided EM overload diagnosis | L3 | Day 07 17/20: latency breakdown, worker states, queue/completion rates, conditional action before scaling. |
| HDD/SSD/NVMe device mechanisms | L3 | Day 08 paths, flash-page/erase-block correction, seek/rotation vs transfer, NVMe protocol vs PCIe interconnect. |
| IOPS, throughput, latency and performance units | L3 | Day 08 16-row calculation table, model-output verification and parameter sensitivity explanations. |
| Guided EM storage device choice | L3 | Day 08 17/20: conditional SATA/NVMe/HDD choices using workload, p99 SLO, throughput, headroom and cost. |
| FTL / GC / Write Amplification | L3 | Day 09 two workloads with WAF 1.35 vs ~1.017; GC copy and erase counts; conceptual and experimental explanations. |
| Wear Leveling | L2 | Day 09 explains wear balance and extra migrations; static wear-leveling mechanism corrected. |
| Guided EM SSD p99 diagnosis | L2 | Day 09 15/20; controlled confounders recognized but treatment variable/predictions not independently fully specified. |
| Linux VFS, page cache and guest block observability | L3 (developing) | Day 10 evict/warm ×3, process counters, `iostat`, `strace`, filesystem map; cannot infer physical SSD I/O. `io-path.md` not submitted. |
| `POSIX_FADV_DONTNEED` and cache semantics | L3 | Day 11 independently explained eviction hint versus subsequent read; supported by counters. |
| Buffered vs Direct I/O | L3 | Day 11 nine reads; block I/O distinction corrected. |
| Guest vs Host Cache | L3 (developing) | Day 11 counters and qualified host-cache hypothesis. |
| Controlled Experiment | L3 (developing) | Day 12 identifies confounding variables and isolates block size; falsification and cache controls need practice. |
| Application Buffer Pool / Double Caching | L2 (developing) | Day 11 correction: application hits unaffected directly; OS-only hits may be lost. |
| I/O Architecture Trade-offs | L2–L3 | Day 11 Guided EM 16/20; workload/SLO reasoning, causal links need review. |
| Guided EM cache benchmark / SLO diagnosis | L2–L3 (developing) | Day 10 asks for cold/warm/production evidence, p99 and block I/O; revisit production hit ratio and correlation vs causality. |

| fio sequential benchmark and parameters | L3 | Day 12 four workloads × three repetitions; size/runtime/time_based explained. |
| CPU efficiency / CPU time per GiB | L3 | Day 12 independently calculated 4 s vs 0.08 s at equal utilization. |
| Read Amplification | L2 | Day 12 recognizes unnecessary data transfer; resource contention reasoning developing. |
| Cross-workload contention / Performance RCA | L2 | Day 12 plausible hypotheses; causal verification and SLO guardrails need practice. |
| Guided EM sequential workload decision | L3 | Day 12 16/20; prioritizes end-to-end job runtime, conditional validation. |

| fio Random I/O benchmark / mechanism | L3 | Day 13 five configurations × three repetitions, raw JSON and concepts. |
| Tail Latency Analysis | L3 (developing) | Day 14 R4 correctly explains queue waiting and end-to-end latency; independent variability analysis remains incomplete. |
| Systematic Bias | L2 | Day 13 proposed cache-mode A/B; controls and outcome criteria coached. |
| Queue Depth / Little’s Law | L3 | Day 14 async sweep, depth distribution and correct average-latency calculations. |
| Single-thread Bottleneck | L3 | Day 14 R3 explains single-worker saturation despite low aggregate CPU and potential benefit of multiple jobs. |
| Queue Accumulation | L3 | Day 14 R4 correctly calculates 50,000 requests after 10 seconds. |
| Sustainable Capacity | L3 (developing) | Day 14 R2–R4; unstable benchmark interpretation coached. |
| Bottleneck Diagnosis | L2–L3 | Day 14 R1–R3; controlled causal experiment not independently demonstrated. |
| Async I/O Benchmark | L3 | Day 14 libaio depth sweep with raw JSON. |

## Day 14 — W2 Review accepted evidence and closure

- Final assessed score **88/100**: Concepts 29/30, Implementation/Reproducibility 25/30, Experimental Reasoning 17/20, Technical Communication/EM 17/20. Retains the score after R3–R4; no increase for waiver.
- Evidence recorded from Day 14 assessment: `day14-results.tar.gz`, 15 formal raw JSON (five QDs × three repetitions), CSV, environment, scripts, iostat/run-order logs, partial `fio-report.md`, Q1–Q5, Guided EM and R1–R4. All formal jobs reported zero errors. 4 KiB random read, libaio, direct=1, one job, 1 GiB file, 20 s runtime and 5 s ramp.
- QD 1/4/8/16/32 mean IOPS approximately 5391/18466/22408/34590/35088; median per-run completion p99 0.391/0.395/0.717/1.171/1.925 ms. Target depth buckets reported 100%; estimated fio inflight 0.95/3.88/7.37/15.40/31.16. Guest aqu-sz is a different measurement boundary, not physical SSD depth.
- QD16 runs 23304/24372/56093 IOPS; substantial variation prevents reliable saturation or sustainable-capacity claims. CPU/host cache/virtualization explanations remain hypotheses. Independent causal diagnosis not verified.
- R3 correctly explained single-worker CPU limitation and potential multi-core benefit of numjobs. R4 correctly calculated 50,000 accumulated requests and explained application queue waiting. Guided EM 17/20.
- **User-directed closure (2026-12-08):** user explicitly requested skipping all remaining improvements. Three missing sequential raw JSON workload configurations, two clean reruns, and unfinished Limitations/Next Experiment sections are waived for closure, not submitted or verified. No mandatory carry-over or rescheduling of these waived tasks.
- Review queue (concepts only): approximately Day 15/17/21/28; actual QD, single-worker bottlenecks, tail latency, controlled experiments and sustainable capacity.

## W2 Exit Gate — closed by exception, not fully met

| Competency | Score |
|---|---:|
| SSD / FTL / GC / WA | 1/2 |
| Linux I/O Path / Page Cache | 2/2 |
| Buffered / Direct I/O | 2/2 |
| fio Benchmark / Performance Units | 2/2 |
| Queue Depth / Tail Latency / Saturation | 1/2 |
| **Total** | **8/10** |

- Completed: QD sweep, actual-depth verification, concept assessment, Guided EM, Knowledge Map update.
- Raw workload coverage: **9/12** conservatively counted (five Day 13 configurations plus four new QD configurations; libaio QD1 baseline not counted twice). Three sequential raw configurations remain missing. Two clean reruns not verified. Partial report remains incomplete. Historical Day 10–13 waived artifacts remain undelivered.
- W2 is administratively closed at user direction, not a claim that all syllabus acceptance criteria were met. No further W2 submissions required. All future syllabus modules retained; the program-level 12-workload evidence target remains historically unmet, not silently marked delivered.
- **Historical next: Day 15 · Files、Directories、Inodes、Extents (subsequently closed by user; see assessment below).**

## Historical W2 entry point — Day 08

Authoritative topic: **HDD、SSD、NVMe 与性能单位**.

- Required 60 min theory: OSTEP *Hard Disk Drives* and *Flash-based SSD*; seek, flash page/block, NVMe queues, IOPS, throughput and latency.
- Required 90 min lab: draw random/sequential read paths for different device types; produce a block-size × IOPS → throughput calculation table.
- Required 30 min assessment: `device-paths.md` and a performance-units table; do not memorize unverified device performance numbers.
- Guided EM: choose a preliminary device for random small reads versus sequential scans.

**Day 08 status: complete as of 2026-11-23 (89/100).** Historical description retained for syllabus traceability.

## File scope

This downloadable tracker is a revised project record, updated 2026-12-08 following explicit Day 14 closure and W2 waiver. It does **not** automatically replace the copy on the Ubuntu VM. Historical provisional grades are retained as provisional; no unsubmitted experiment or physical SSD measurement is asserted as complete.

## Day 15 — Submitted evidence and provisional assessment (2026-12-10)

- `day15.tar.gz` inspected: environment, A–E raw logs, unlink/offset/metadata scripts, 18 CSV rows (2 layouts × 3 reps × 3 phases), summary, `inode-notes.md`, Q1–Q5 and Guided EM. No independent clean rerun verified.
- Provisional **80/100**: Concepts 23/30, Implementation/Reproducibility 28/30, Experimental Reasoning 13/20, Technical Communication/EM 16/20.
- A: rename inode 2102976 unchanged, copy inode 2102977; ctime changed, mtime unchanged. B: hard link inode 2112063, symlink 2112149, nlink 2→1; open-unlinked inode 2116528 nlink 0, path absent, FD readable. C: independent open offsets, dup shares offset, pread leaves offset unchanged. D: 64 MiB logical, dense 64 MiB allocated (2 extents), sparse 0 then 12 KiB allocated (3 extents); report reverses sizes and conflates rename/link inode IDs. Hole-read output not captured.
- E: 2048 × 4 KiB vs 1 × 8 MiB, buffered, no fsync, alternating layout order, 3 reps. Median wall ms many/one: create 70.440/13.024, stat 2.427/0.01033, read 6.186/1.695. All read phases proc_read_bytes=0; create proc_write_bytes=8 MiB each (not durability). Inode delta 6158 system-wide; 6147 generated regular files, 7 workload directories, additional artifacts/background possible. Entire process 0.34 s, 99% CPU; iostat only initial cumulative snapshot, no isolated device measurement. Read path includes different EOF syscall counts; cannot isolate pure metadata or infer physical SSD performance.
- Q2 wrongly attributes open-unlinked file to cache; Q3 intra-block offset should be 1808, not 6928. Q1 needs directory entry and ctime precision. Q4/Q5 correct. Guided EM chooses consolidation and A/B metrics; needs controlled cache/workload conditions, attribution, and conditional end-to-end decision.
- Required remediation: correct Q2/Q3, complete benchmark interpretation and correct inode/size fields in report; short guided EM refinement. No need to repeat all labs. Day 15 remains in progress pending evidence or explicit user-directed closure.

### Knowledge Map additions (provisional)

| Topic | Level | Evidence / next review |
|---|---|---|
| Directory entry / inode / rename | L3 (developing) | A log, Q1; distinguish ctime from inode identity; Day 16/18/22/29. |
| Hard link / symlink | L3 | B raw logs; Day 16/18/22/29. |
| Unlink / open file lifetime | L2 (developing) | B raw evidence, Q2 misconception; immediate remediation then Day 16/18/22/29. |
| Open file description / pread | L3 | C logs, Q4; Day 16/18/22/29. |
| Sparse files / extent / offset mapping | L2–L3 (developing) | D logs, report size reversal and Q3 arithmetic; immediate remediation then Day 16/18/22/29. |
| Metadata overhead / small-file workload | L2–L3 (developing) | E controlled layouts and metrics; interpretation incomplete; Day 16/18/22/29. |
| Guided EM metadata diagnosis | L3 (developing) | 16/20; chooses consolidation, conditional trade-offs and controls need refinement. |

## Day 15 — Supplemental assessment R1–R3 (2026-12-10)

- Updated evidence score **86/100**: Concepts 26/30, Implementation/Reproducibility 28/30, Experimental Reasoning 15/20, Technical Communication/EM 17/20. Previous 80/100 remains historical; no new implementation evidence.
- R1 passed: second process retains open-file reference; correctly identifies `sudo lsof +L1`. Unlink/file lifetime now L3, supported by prior experiment and corrected explanation.
- R2 basically passed: recognizes more file-related overhead and CPU as a possible limiting factor; does not infer faster SSD will help. Metadata reasoning L3 developing. Correction: measured read phase performs open/read/close on preconstructed paths, not explicit directory listing/stat. All read phases have proc_read_bytes=0; use observed CPU times and syscall counts to support explanation, rather than treating metadata I/O as established.
- R3 passed guided conditional reasoning: user distinguishes interactive research and batch goals, SLO and compute cost. Guided EM L3 developing (17/20); time to first result, quantitative thresholds and controlled A/B evidence remain future review topics.
- Day 15 status remains **in progress**: Q3 intra-block offset has not been independently corrected; revised `inode-notes.md` with correct inode IDs, logical/allocated sizes and completed benchmark/limitations sections not submitted. No new full lab or clean rerun requested. All five lab executions have prior raw evidence. No waiver requested in this turn.
- Review queue: Day 16/18/22/29 (study-session intervals): open-file lifetime, offset arithmetic, metadata diagnosis, conditional decisions. Day 16 remains the next syllabus session, not started.
- This is an updated downloadable copy; original Project tracker and Ubuntu VM files are not automatically replaced.


## Day 15 — User-directed closure (2026-12-10)

- Status: **complete** by explicit user request; final evidence score **86/100**, unchanged.
- Waived for session closure: independent Q3 intra-block offset correction and revised/completed `inode-notes.md`. Independent clean rerun remains unverified; no additional evidence inferred.
- Review queue: offset arithmetic and evidence-supported metadata diagnosis around Day 16/18/22/29, subject to session cadence. No mandatory Day 15 carry-over. Weekly Exit Gate and program-wide raw fio coverage requirements remain unchanged.
- Next: Day 16 · Page Cache Dirty Pages / Writeback (`not started`).


## Day 16 — Submitted evidence and provisional assessment (2026-12-11)

- **86/100 provisional:** Concepts 27/30, Implementation/Reproducibility 29/30, Experimental Reasoning 13/20, Technical Communication/EM 17/20.
- Archive inspected: five scripts, environment/config, six JSON and latency CSV pairs (512 writes of 1 MiB per run), 1,615 system-wide monitor samples (~204 ms mean interval), vmstat, event log, summary and read results, partial writeback.md, Q1–Q5, Guided EM. No independent clean rerun verified.
- Kernel 6.8.0-149-generic, aarch64 QEMU, 4 vCPU, 5.8 GiB RAM, ext4/LVM/vda; dirty ratios 10/20, byte overrides zero, expiration 30 s, periodic interval 5 s. 512 MiB per run, buffered, no fsync, burst/paced at 32 MiB/s, three repetitions, 45 s post-write observation.
- Burst throughput 810.73/231.52/237.49 MiB/s; paced ~32.04 MiB/s by design. Median per-run p99 14.23 vs 27.23 ms; mean peak Dirty 432.60 vs 436.41 MiB. All runs Dirty before 12–252 KiB, at application completion ~416–440 MiB; first post-completion sample below 10 MiB after ~4.69–5.86 s. Burst 1 vmstat bo 450560 at 15:47:25 UTC, after application completion at ~15:47:19; supports delayed guest writeback, not physical durability. System-wide counters, no definitive trigger or per-file completion proof.
- Burst wall/CPU times almost equal, with sys CPU increasing from 0.621 to 2.209/2.155 s; blocking storage wait not supported as primary explanation, exact CPU mechanism unknown. Paced mean CPU time ~3.77 s vs burst ~1.67 s; paced sleep outside syscall latency timer. No causal proof of throttling or reason for latency spike. Three readbacks 512 MiB each, read_bytes=0, 275.8/24.4/24.1 ms; supports guest page cache residency, not physical SSD throughput.
- Concepts: Q1–Q3 largely correct, clarify retained page contains latest B; Q4 failure boundaries correct, explicit HTTP 200 durability answer missing; Q5 host-cache limitation correct, clarify write_bytes attribution not completion. Report incorrectly says Dirty did not accumulate; conclusion blank, sampling interval missing.
- Guided EM: A for recomputable intermediate results, C for checkpoints conditionally; proposes workload A/B and crash recovery, needs sustained throughput plus explicit ACK/failure acceptance criteria.
- Required remediation: R1 correct report accumulation with numbers and conclusion; R2 interpret wall/sys evidence and paced sleep boundary; R3 define sustained performance and acknowledged-record recovery tests. No full rerun required. Day 16 remains in progress, no waiver requested.

### Knowledge Map additions (provisional)

| Topic | Level | Evidence / review |
|---|---|---|
| Dirty page lifecycle / writeback vs eviction | L2–L3 developing | Q1 and readback evidence; accumulation interpretation needs correction; Day 17/19/23/30. |
| Writeback / dirty backlog | L2–L3 developing | Q2/Q3 correct, report contradicts counters; Day 17/19/23/30. |
| Write throttling / diagnosis | L2 developing | No direct causal evidence; CPU and latency analysis coached. |
| Durability and failure boundaries | L2–L3 developing | Q4/Q5; explicit ACK contract and counter semantics review Day 17. |
| Group commit / Guided EM | L2–L3 developing | 17/20; conditional choices and proposed comparisons, explicit acceptance criteria pending. |

This downloadable tracker copy does not automatically replace the Project source or VM copy.

## Day 16 — Supplemental assessment (2026-12-12)

- Updated score **93/100**: Concepts 28/30, Implementation/Reproducibility 29/30, Experimental Reasoning 17/20, Technical Communication/EM 19/20. No new implementation evidence.
- R1 passed with clarification: write_bytes attribution can precede completion; Dirty is system-wide, not a per-file durable-byte ledger. Dirty lifecycle L3; accounting L2–L3.
- R2 passed: increased wall time tracks CPU time; prioritize kernel CPU investigation, not a proven root cause. CPU vs I/O diagnosis L3; throttling diagnosis L2, not established.
- R3 passed: rejects A because sustained throughput misses requirement; ACKed records must recover correctly under specified failure model. Durability boundary L3, ACK invariant L3 developing, guided EM L3; group commit L2.
- Status remains in progress: corrected writeback.md Findings and Conclusion not submitted; no waiver requested. No rerun required. Review Day 17/19/23/30.
- Downloadable copy only; original Project and VM trackers not replaced.

## Day 16 — User-directed closure (2026-12-12)

- Status: **complete**; final evidence score **93/100** unchanged.
- R1–R3 passed. User explicitly requested completion; revised `writeback.md` Findings and Conclusion not independently submitted and submission requirement waived for closure. No new implementation evidence or rerun.
- No mandatory Day 16 carry-over. Retain spaced review Day 17/19/23/30 and existing weekly Exit Gate requirements.
- Next: Day 17 — fsync / fdatasync / Durable Boundaries (`not started`).


## v3 curriculum migration — 2026-12-14

- User requested formal revision after sharing peer teams and possible rapid prototyping needs. New v3 syllabus is authoritative prospectively; all historical evidence, scores, waivers and closed statuses remain intact. No new score, completion or experiment inferred.
- Day 17 next; 16/60 closed; 44 sessions / 132 planned hours remaining. W2 Exit Gate exception remains; verified fio raw configurations 9/12. No mandatory historical carry-over; optional new evidence may close program-level gap within integrated labs.
- Review references in older entries are historical study-session suggestions; retain spaced cadence but map displaced topics to v3 (durability 17–21, engines 22–28, cloud 32–39, distributed 40–46, cache/performance 47–52). No historical assessment retroactively changed.
- New Knowledge Map domains (not assessed, L0/unknown until evidence): time-series layout, cloud object APIs, cloud decision-making, AI coding workflow, distributed metadata/replication, multi-tier cache. Prior baseline familiarity remains historical; unknown here means no new assessed evidence, not no knowledge.
- P1 MiniKV, P2 time series, P3 object benchmark, P4 replication, P5 cache, P6 AI evaluation workflow: not started under v3. Preserve prior fio evidence; cloud/tool selection and approval still unconfirmed.
- This is a downloadable migrated copy; Project and VM files are not automatically replaced.

## v3.1 outcome migration — 2026-12-14

User approved shared FRS-01 case, ten independent competencies and gap remediation. Day 01–16 historical evidence, scores, closure waivers and W2 9/12 raw fio gap unchanged. Day 17 next; 44 sessions / 132h planned remain. No new study evidence. C tracking is separate from topic Knowledge Map and daily/weekly scores; unassessed means no independent scenario assessment, not zero knowledge. Update at checkpoint and Day60, record evidence type/scope and gaps; no automatic mastery.

| C | Outcome | Checkpoint | Status / demonstrated level | Evidence / missing |
|---|---|---|---|---|
| C1 | Cloud migration | Day 42, 60 | unassessed / L0 (no scenario assessment) | none yet; see syllabus gate |
| C2 | Blind p99 RCA | Day 56, 60 | unassessed / L0 (no scenario assessment) | none yet; see syllabus gate |
| C3 | SSD cache ROI | Day 56, 60 | unassessed / L0 (no scenario assessment) | none yet; see syllabus gate |
| C4 | Real RocksDB compaction | Day 28, 60 | unassessed / L0 (no scenario assessment) | none yet; see syllabus gate |
| C5 | Build vs Buy / TCO | Day 58, 60 | unassessed / L0 (no scenario assessment) | none yet; see syllabus gate |
| C6 | Sharding / online rebalance | Day 42, 60 | unassessed / L0 (no scenario assessment) | none yet; see syllabus gate |
| C7 | 10× capacity | Day 56, 60 | unassessed / L0 (no scenario assessment) | none yet; see syllabus gate |
| C8 | Annual portfolio roadmap | Day 58, 60 | unassessed / L0 (no scenario assessment) | none yet; see syllabus gate |
| C9 | Cross-team architecture | Day 58, 60 | unassessed / L0 (no scenario assessment) | none yet; see syllabus gate |
| C10 | Independent AI rapid prototype | Day 56, 60 | unassessed / L0 (no scenario assessment) | none yet; see syllabus gate |

Case FRS-01 and P1–P6 not started in v3.1. Live engine availability, chosen agent and authorized cloud resources unconfirmed. This downloaded tracker does not automatically replace Project or VM files.
