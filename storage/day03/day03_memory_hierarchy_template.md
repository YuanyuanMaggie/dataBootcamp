# Day 03 — CPU Cache & Memory Hierarchy

## Environment
- Date / machine / VM provider:
- Kernel (`uname -r`):
- Python / NumPy (`python3 -V`, `python3 -c 'import numpy; print(numpy.__version__)'`):
- vCPU / cache sizes & line size (`lscpu`, `lscpu -C`, `/sys/devices/system/cpu/cpu0/cache`):
- RAM (`free -h`):
- Filesystem / disk (`findmnt -T .`, `df -h .`):
- Host cache / CPU power settings / noisy-neighbor constraints (if known):

## Hypotheses (write before running)
- 8 MiB, stride 1 vs 16 vs 64:
- 128 MiB, stride 1 vs 16 vs 64:
- Why the array sizes might give different results:

## Experiment configuration
- Program: `day03_memory_locality.py`
- Array type: contiguous NumPy uint64 (8 bytes/element), initialized to 1
- Sizes (MiB): 8, 128
- Strides (elements): 1, 16, 64
- One measurement traverses all elements exactly once per round. Rounds: 10 for 8 MiB; 3 for 128 MiB.
- Repeats per condition: 5
- Warmup: one traversal per condition before timing
- Order: pseudo-randomized by fixed seed for each repetition
- I/O mode: anonymous in-memory array; **not a disk I/O benchmark**
- Raw output: `memory-locality.csv`

## Results (fill from your VM)
| size | stride | median wall ms | median process CPU ms | useful MiB/s | Notes |
|---|---:|---:|---:|---:|---|
| 8 MiB | 1 | | | | |
| 8 MiB | 16 | | | | |
| 8 MiB | 64 | | | | |
| 128 MiB | 1 | | | | |
| 128 MiB | 16 | | | | |
| 128 MiB | 64 | | | | |

## Memory hierarchy (draw + annotate)
Registers -> L1 -> L2 -> L3 -> DRAM -> (OS page cache is in DRAM; disk only on appropriate misses/I/O) -> SSD

## Analysis
1. Which pattern is fastest on your VM? Does the difference vary with array size?
2. What did the benchmark control (equal logical visits/checksum)? What did it not control (Python-level calls, NumPy implementation, CPU prefetch, TLB, VM/host, frequency)?
3. Explain spatial vs temporal locality; distinguish CPU cache from OS page cache.
4. Counterexample / surprising observation:
5. Repeatability: how to rerun, median variation, what would falsify hypothesis:

## EM judgment (1–3 sentences)
Workload: an analytics API scans 20–100 MiB per request; latency regression is suspected from memory access pattern, but RAM pressure has not been shown.
Options: (A) improve data layout/locality, (B) purchase more RAM, (C) measure then decide.
Decision, evidence required, and next action:

## Acceptance checklist
- [ ] Reproducible command and environment captured
- [ ] 2 array sizes × 3 strides × >=3 repetitions in CSV
- [ ] Same checksum for all patterns of the same size (for the same number of rounds)
- [ ] Median table and prediction-vs-observation explanation
- [ ] CPU registers -> caches -> DRAM -> storage diagram with page cache distinction
- [ ] One counterexample and at least two confounders
- [ ] EM judgment 1–3 sentences
