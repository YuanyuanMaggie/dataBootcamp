# Day 15 — Files, Inodes, Extents

## 1. Environment
- Kernel / fio version: 6.8.0-149-generic, fio-3.36
- VM / vCPU / RAM: qemu, 4, 5.8Gi
- Filesystem / Guest Block Device: ext4 on LVM，vda

## 2. File Lookup Path
Path -> Directory Entry -> Inode -> Block Mapping

## 3. Inode and Link Evidence
- Original inode: 2112063
- Renamed inode: 2112063
- Hard link inode: 2112063
- Symbolic link inode: 2112149
- Link count before/after: 2/1

## 4. File Descriptor and Offset
- Independent open: different offset
- dup: same offset
- pread: offset stay the same

## 5. Dense vs Sparse File
- Logical size: 64 MiB	/ 64 MiB
- Allocated size: 64 MiB	/ 12 KiB	
- Extent observations:2 / 3 extents

## 6. Metadata Benchmark
- Hypothesis:
- Median wall/user/sys:
- Inode usage: 170,520	/ 176,678
- Observed differences:
观察 1：文件数量对执行时间的影响. 即使数据量完全相同，小文件 workload 的创建时间仍然是大文件的 5.4 倍，读取时间是 3.65 倍。虽然写入的数据量和 write syscall 数量一样，但是文件创建、目录操作、inode 分配、路径查找以及其他 syscall 的数量并不一样。
观察 2：瓶颈更可能在 CPU / Kernel，而不是 SSD 带宽
证据一： 整个 Python benchmark 的 CPU utilization 是 99%，意味着基本占用一个 CPU core 的计算能力。它并不是在花费大量时间等待 I/O。

证据二： 所有 read phase 的 /proc/self/io 中 read_bytes 都是 0。结合刚刚写入文件的 workload，说明读取很可能由 Page Cache 服务，没有观测到归属于这些读取操作的 storage-layer read bytes。

所以，即使换成更快的 SSD，也未必能显著加速这个实验。

观察 3：Inode 本身也是一种有限的资源

## 7. Interpretation and Limitations
- Supported conclusions:
- Unverified hypotheses:
- Next experiment:

Q1–Q5 理解题
请尽量使用自己的语言回答，不要照抄上面的定义。

Q1. 假设 /data/prices.csv 的 inode number 为 1024。现在把它 rename 成 /data/prices-new.csv。

哪些数据结构需要改变？哪些不需要改变？为什么通常不需要重新写入整个 CSV 文件？
metadat更新，inode, block size都不用改变。
因为metadata是分开存储的，文件数据并不需要更新。
--
Directory Entry：文件名到 inode number 的映射发生变化。
Inode Number：不变。
Inode Metadata：部分字段可能更新，例如 ctime。
Data Blocks / Extent Mapping：通常不需要改变。
--
Q2. 一个程序打开了一个 100 GB 的日志文件。运维人员执行 rm，发现文件已经消失，但是磁盘空间没有明显增加。

解释这个现象，并说明你需要查看什么证据来验证原因。
删除文件并不一定会立即清除文件，而且可能存在缓存。可以invalid cache。
Linux 删除文件涉及两个不同的条件：
1. 文件的 Hard Link Count 变为 0。
2. 文件不再有打开的 FD 或其他活跃引用。
正确的处理方式通常是让应用程序关闭相应的 FD，例如通过正常的 log rotation 机制，而不是清理 Page Cache。

Q3. 一个 16 KiB 文件的 filesystem block size 为 4 KiB，其 mapping 如下：
Logical Block	Filesystem Block
0	1000
1	1001
2	8000
3	8001

如果读取 File Offset = 10,000 bytes：
- 对应哪个 logical block？2	
- 对应哪个 filesystem block？8000
- 在 block 内部的 byte offset 是多少？6928
- 最少可以用几个 extent 描述上述映射？2

Q4. 两个 Python 线程共享一个 File Descriptor。线程 A 执行 lseek(fd, 0)，线程 B 执行 lseek(fd, 4096)，随后线程 A 执行 read(fd, 4096)。

线程 A 一定能读取文件开头的数据吗？为什么 pread() 在这种场景下更合适？
不能。因为offset由于线程B执行已经变成4096。pread可以不改变offset，而直接读取指定位置。所以不受线程B影响，比较适合。

Q5. 假设服务器的监控显示：
Disk Capacity Used:  35%
Inodes Used:         100%
Disk Utilization:    10%


为什么系统可能无法创建新文件？增加 SSD 的 IOPS 能否直接解决这个问题？
因为inode 已经满了。不能。

7. Required — Guided EM Exercise（15 min）
Case Study：Research Data Platform 的小文件问题
假设一个 Research Computing Platform，每天生成 200 GiB 数据。

目前的数据布局是：
每日文件数量2,097,152
平均每个文件 100 KiB

每日新增数据200 GiB
假设文件大小均匀


最近 Research Jobs 的启动时间变得越来越长，但是 SSD 的实际 bandwidth 使用率并不高。

团队提出三个方案：
方案	设计
A	升级到更快的 SSD
B	增加更多并发 reader workers
C	合并小文件，生成较大的 Parquet 文件

Step 1. 理解 Workload
首先区分 Research Job 的两个阶段。
Phase 1 — Metadata Operations

List directory → stat files → open files
可能受目录查找、CPU、metadata cache 或 metadata I/O 影响。

Phase 2 — Data Operations

Read file data → decode Parquet → compute
可能受 storage bandwidth、CPU decode 和数据处理效率影响。

如果 Phase 1 占据了 80% 的 Job Startup Time，而 Phase 2 只占 20%，单纯提升数据读取带宽就可能收效有限。
Step 2. 理解文件合并的潜在收益
Small File Consolidation Calculator
每日数据量固定为 200 GiB，假设合并前后数据总量不变。目标文件大小
1 MiB

16 MiB

64 MiB

128 MiB

256 MiB

512 MiB

合并前文件数2,097,152

合并后文件数1,600

文件数量降低倍数1,310.7×

文件数量减少99.92%


文件数量的下降不等于 Job latency 同比例下降。计算没有包含 Parquet 编码、压缩、分区布局或合并成本。
为什么方案 C 值得优先验证？

因为它直接改变 workload 本身：
Fewer files
    ↓
Fewer file discovery / open operations
    ↓
Potentially lower metadata overhead
    ↓
Potentially shorter job startup time


但不是文件越大越好。更大的文件可能影响 task parallelism、partition pruning、随机读取效率，并引入额外的合并成本。
Step 3. 作为 EM，你应该要求哪些证据？
Metric	为什么重要
Job Startup p50 / p99	验证是否改善用户实际痛点
Directory listing latency	验证文件发现是否占主要时间
open/stat latency	验证 metadata access 是否慢
Per-core CPU / Sys time	排查 kernel 和单线程瓶颈
Data throughput	判断是否真的是 data path 饱和
Inode utilization	判断小文件造成的容量风险
End-to-end job runtime	防止 startup 变快但后续处理变慢

这里也要复习 Day 14：整体 CPU utilization 不高，不代表某一个关键线程没有饱和。 同样，整体 disk utilization 不高，也不能排除 metadata path 的串行等待或其他瓶颈。
Step 4. 你的决策题
假设工程师提供以下数据：
Metric	当前系统
Job Startup p99	45 s
Metadata Operations	36 s
Other Startup Operations	9 s
Disk Bandwidth Utilization	20%
Inode Utilization	70%

请回答：
1. 你优先验证 A、B、C 中哪个方案？为什么？C。因为大量小文件会影响目录查找、CPU、metadata cache 或 metadata I/O. 而合并文件可能会极大减少这些cost同时不影响读取目标。
2. 如何设计一个 A/B benchmark，证明改善确实来自减少 metadata overhead？
实验A：现有workload, 持续一段时间，测量Job Startup p99，End-to-end Job Runtime,Metadata Operations，Inode Utilization， Disk Bandwidth Utilization
实验B：合并小文件，同样的production workload, 持续一段时间，测量相同metrics
3. 如果合并文件后 Startup p99 从 45 秒下降到 5 秒，但 End-to-end Job Runtime 反而增加了 20%，你还会批准这个方案吗？
不会。需要衡量整体outcome。如果整体Job反而更慢，得不偿失。

例如 Interactive Research Platform 的用户可能希望尽快看到第一批结果。相反，对于每天凌晨执行的数据 pipeline，整体完成时间和 Compute Cost 可能更重要。

作为 EM，要根据系统的 objective 和 SLO 决定，而不是单独优化某一个 metric。