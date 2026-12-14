# Day 04 — Virtual Memory / Page Fault Lab

## Environment
- Kernel / Architecture / vCPU / RAM:
Linux yy 6.8.0-149-generic #149-Ubuntu SMP PREEMPT_DYNAMIC Fri Oct 23 13:37:55 UTC 2026 aarch64 aarch64 aarch64 GNU/Linux
4

- VM / Filesystem / Free disk:

               total        used        free      shared  buff/cache   available
Mem:           5.8Gi       999Mi       3.9Gi       5.2Mi       1.1Gi       4.8Gi
Swap:          4.0Gi          0B       4.0Gi

Filesystem                         Size  Used Avail Use% Mounted on
/dev/mapper/ubuntu--vg-ubuntu--lv   46G  7.6G   36G  18% /

TARGET
  SOURCE                            FSTYPE
/ /dev/mapper/ubuntu--vg-ubuntu--lv ext4

- Page size: 4096
- Test size: 64 MiB
- Access pattern: one touch per page, sequential
- I/O mode: anonymous mmap / file-backed mmap
- Concurrency: 1 process, 1 thread
- Warm-up: none for first touch; repeat within mapping
- Repetitions: 3 independent process runs

## Hypotheses
H1: Anonymous mapping 的首次写入会比重复写入产生更多 Minor Faults。
H2: File-backed mmap 即使文件内容在 Page Cache 中，首次访问也可能出现 Minor Fault。
H3: 首次访问产生 Minor Fault，不必然产生 read_bytes。
H4: 如果两次访问的 Wall Time 不同，不能直接把全部差异归因于 TLB。

## Raw Results
See vm-faults.csv and time-run*.txt

## Observations
- Anonymous first vs repeat: repeat is much faster in wall time
- File-backed first vs repeat: repeat is faster in wall time
- RSS:
- Minor / major: repeat has 0 minor fault, anonymous first has higher minor fault than failed-backed first. all major are 0s.
- Read bytes: all read bytes are zeros.

## Explanation
Why can page faults happen without disk reads?
Page faults not always need disk reads. it could just miss the mapping. it can just need to build tables or link the map.
--
A Minor Page Fault can occur when a virtual page does not yet have a valid page-table mapping, even though the required data is already in RAM. For anonymous memory, Linux may allocate and zero-fill a physical page. For file-backed mmap, the data may already be in the page cache, and the OS only needs to establish the process mapping. Neither case necessarily requires storage reads.

## Limitations
What this experiment cannot prove:
TLB not been validated.