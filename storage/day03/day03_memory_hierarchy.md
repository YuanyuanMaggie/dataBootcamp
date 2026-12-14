# Day 03 — CPU Cache & Memory Hierarchy

## Environment
- Date / machine / VM provider: Nov 17th / VM / QEMU
- Kernel (`uname -r`): 6.8.0-149-generic
- Python / NumPy (`python3 -V`, `python3 -c 'import numpy; print(numpy.__version__)'`): 3.12.3 / 1.26.4
- vCPU / cache sizes & line size (`lscpu`, `lscpu -C`, `/sys/devices/system/cpu/cpu0/cache`):
Architecture:                aarch64
  CPU op-mode(s):            64-bit
  Byte Order:                Little Endian
CPU(s):                      4
  On-line CPU(s) list:       0-3
Vendor ID:                   Apple
  Model name:                -
    Model:                   0
    Thread(s) per core:      1
    Core(s) per socket:      4
    Socket(s):               1
    Stepping:                0x0
    BogoMIPS:                48.00
    Flags:                   fp asimd evtstrm aes pmull sha1 sha2 crc32 atomics fphp asimdhp cpuid asimdrdm jscvt fcma lrcpc dcpop sha
                             3 asimddp sha512 asimdfhm dit uscat ilrcpc flagm ssbs sb paca pacg dcpodp flagm2 frint
NUMA:                        
  NUMA node(s):              1
  NUMA node0 CPU(s):         0-3
Vulnerabilities:             
  Gather data sampling:      Not affected
  Indirect target selection: Not affected
  Itlb multihit:             Not affected
  L1tf:                      Not affected
  Mds:                       Not affected
  Meltdown:                  Not affected
  Mmio stale data:           Not affected
  Reg file data sampling:    Not affected
  Retbleed:                  Not affected
  Spec rstack overflow:      Not affected
  Spec store bypass:         Mitigation; Speculative Store Bypass disabled via prctl
  Spectre v1:                Mitigation; __user pointer sanitization
  Spectre v2:                Mitigation; CSV2, but not BHB
  Srbds:                     Not affected
  Tsa:                       Not affected
  Tsx async abort:           Not affected
  Vmscape:                   Not affected

NAME ONE-SIZE ALL-SIZE WAYS TYPE        LEVEL SETS PHY-LINE COHERENCY-SIZE
L1d                         Data            1               
L1i                         Instruction     1               
L2                          Unified         2 


- RAM (`free -h`):
               total        used        free      shared  buff/cache   available
Mem:           5.8Gi       1.5Gi       3.4Gi       5.2Mi       1.0Gi       4.2Gi
Swap:          4.0Gi          0B       4.0Gi

- Filesystem / disk (`findmnt -T .`, `df -h .`):
TARGET
  SOURCE                            FSTYPE OPTIONS
/ /dev/mapper/ubuntu--vg-ubuntu--lv ext4   rw,relatime

Filesystem                         Size  Used Avail Use% Mounted on
/dev/mapper/ubuntu--vg-ubuntu--lv   46G  7.6G   36G  18% /

- Host cache / CPU power settings / noisy-neighbor constraints (if known):

## Hypotheses (write before running)
- 8 MiB, stride 1 vs 16 vs 64: stride 1 is the fartest, then 16, then 64.
- 128 MiB, stride 1 vs 16 vs 64: stride 1 is the fartest, then 16, then 64.
- Why the array sizes might give different results: could be hit the cache line limit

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
| 8 MiB | 1 | 3.585 ms	| | | |
| 8 MiB | 16 | 12.664 ms| | | |
| 8 MiB | 64 | 11.138 ms	| | | |
| 128 MiB | 1 | 16.656 ms	| | | |
| 128 MiB | 16 | 141.065 ms	| | | |
| 128 MiB | 64 | 188.641 ms	| | | |

## Memory hierarchy (draw + annotate)
Registers -> L1 -> L2 -> L3 -> DRAM -> (OS page cache is in DRAM; disk only on appropriate misses/I/O) -> SSD

## Analysis
1. Which pattern is fastest on your VM? Does the difference vary with array size?
Sequential access. The bigger, the difference could be larger.
2. What did the benchmark control (equal logical visits/checksum)? What did it not control (Python-level calls, NumPy implementation, CPU prefetch, TLB, VM/host, frequency)?
3. Explain spatial vs temporal locality; distinguish CPU cache from OS page cache.
Spatial: neighbors will likely be visited next
temporal: visited data will likely be visited again
OS page cache is at the RAM. CPU cache is at the CPU.

4. Counterexample / surprising observation:
in 8MB one, stride 16 is slower than stride 64.
5. Repeatability: how to rerun, median variation, what would falsify hypothesis:

## EM judgment (1–3 sentences)
Workload: an analytics API scans 20–100 MiB per request; latency regression is suspected from memory access pattern, but RAM pressure has not been shown.
Options: (A) improve data layout/locality, (B) purchase more RAM, (C) measure then decide.
Decision, evidence required, and next action:
我会先测量 CPU utilization、cache misses、memory pressure 和 request latency breakdown，确定主要瓶颈。如果Cache Miss 较多，改变访问顺序后 CPU time 明显下降。Memory Locality 可能是瓶颈。如果RAM available 很低，持续发生 major faults 或 swap I/O，Memory Pressure可能是瓶颈。
