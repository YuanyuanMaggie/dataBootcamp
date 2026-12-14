# Day 13 — Random I/O Benchmark

## 1. Hypotheses
- H1: Random Read 可能比 Sequential Read 慢
- H2: 16 KiB Random Read 的带宽可能更高
- H3：Random Write 的尾延迟可能更不稳定
- H4：相同配置下仍可能存在明显波动

## 2. Environment
- Kernel / VM: 6.8.0-149-generic， QEMU / UTM
- CPU / RAM: 4 vCPU， 5.8 GiB
- Filesystem / Guest device: ext4 on LVM，vda
- Host cache: unknown

## 3. Results

| Workload | IOPS | MiB/s | p50 (μs) | p99 (μs) |
|---|---:|---:|---:|---:|
| 4K Seq Read | 4,435.68	| 17.33	| 201.05	| 579.58|
| 4K Rand Read | 4,424.53	| 17.28	| 181.93	| 530.43|
| 16K Rand Read | 4,166.77	| 65.11	| 211.97	| 594.60|
| 4K Rand Write | 4,613.64	| 18.02	| 183.98	| 607.57|
| 16K Rand Write | 4,535.21	| 70.86	| 199.68	| 545.45|

## 4. Findings
- Random I/O penalty: 0.25%
- Block size impact: 3.77×(Read)， 3.93×（write)
- Tail latency:
- Variation across repetitions:

## 5. Evidence and Limitations
- Guest block I/O evidence: Guest block device activity was observed, but physical SSD performance was not independently measured.
- Host cache uncertainty: QEMU host caching or storage device caching unknown
- Durability limitations: The measured write throughput does not establish fsync or crash-safe write performance.
- Potential confounding variables:

## 6. Conclusion
- Supported conclusion: 16 KiB Random Read 的带宽可能更高, 相同配置下仍可能存在明显波动
- Unverified hypothesis: Random Read 可能比 Sequential Read 慢, Random Write 的尾延迟可能更不稳定
- Next experiment:

在当前 VM、QD1、4 KiB、Direct I/O 和 1 GiB 数据集的测试条件下，没有观察到明显的 Random Read 性能劣势。
Random Write 不一定具有更差的 Tail Latency
所有 workload 都随着实验轮次变快了

Q1. Random I/O Mechanism
为什么 HDD 的 Random Read 通常明显慢于 Sequential Read，而 SSD 上的差距可能小很多？
因为HDD的Random Read需要大量磁头移动，such as seeking delay和rotation delay。所以导致明显延迟。而SSD没有没有这些cost。所以Random和sequential的差距可能没有这么大。

Q2. Performance Calculation
假设你的实验结果如下：
	4 KiB Rand Read	16 KiB Rand Read
IOPS	20,000	12,000
分别计算两组的 MiB/s。
78 MiB/s，187.5 MiB/s

为什么第二组的 IOPS 下降了，但 Throughput 仍然可能增加？
因为单个block size变大了

Q3. Read Amplification
一个 API 每次需要读取 4 KiB 数据，团队将 storage block size 从 4 KiB 增加到 16 KiB。

在完全没有数据复用的情况下：
- Read Amplification 是多少？4
- 为什么这个改变可能导致其他 API 的 p99 恶化？因为多余读取的数据可能会浪费资源，导致bandwidth被占用，从而导致API恶化

Q4. Experimental Reasoning
你的 VM 测试结果显示：
Workload	IOPS
4 KiB Sequential Read	5,000
4 KiB Random Read	5,200

同事说：“我们的 SSD 在 Random Read 上比 Sequential Read 更快。”

你是否接受这个结论？需要哪些额外证据？
不能。因为VM的测试结果不能代表SSD。需要在SSD上测量。

Q5. Durability & Latency
Random Write p99 = 200 μs，Random Read p99 = 350 μs。

是否可以据此证明数据持久化到 SSD 的速度，比从 SSD 读取数据更快？为什么？
不能。因为没有证明数据已经持久化了。


# Guided EM Exercise
场景：Research Data Lookup Service
假设有一个研究数据服务，负责根据 instrument ID 和 timestamp 查询历史数据。

这是一个虚构的通用 storage workload，不假设任何企业内部架构。

业务特点：
- 每次请求在 cache miss 时读取 4 KiB 有用数据。
- 数据访问位置高度分散。
- 目标峰值为 30,000 QPS。
- Application p99 SLO 为 2 ms。
- 同一 storage system 还运行大规模 Sequential Scan Job。
Storage Engineering Team 提出了两个候选配置，以下是虚构的 benchmark 数据：
一位 engineer 建议选择 Option B，因为它的 Throughput 是 Option A 的 2.5 倍。
我们逐步分析这个决策
第一步：确定 Workload 真正需要什么。

这里不是读取整个 Parquet 文件，而是处理大量分散的 Lookup 请求。每个请求只需要 4 KiB，因此需要优先研究每秒能够处理多少次查询。

第二步：把业务 QPS 转换成 Storage IOPS。

假设每次请求都 cache miss，每次只需要一次 I/O，没有其他 I/O：
\[
30,000\text{ QPS}=30,000\text{ IOPS}
\]

如果缓存命中率提高，这个关系会发生变化。
第三步：为什么仅比较 Throughput 不够？

Option B 虽然能够传输更多 bytes，但如果应用不需要那些额外 bytes，它们并不会直接转化成更高的 Application QPS。

第四步：为什么还需要 Application p99？

2 ms 是整个 Application 的 SLO，其中还包含 CPU processing、Serialization、Application Queue 和其他开销。

Storage p99 = 1.5 ms 不代表 Application p99 一定能低于 2 ms。不同组件的 p99 也不能简单相加。

第五步：为什么还要测试 Sequential Scan？

因为两个 workload 共享存储资源。单独运行 Lookup Benchmark 时的性能，不代表 Lookup 和 Scan 同时运行时的性能。
现在轮到你做决定
请用 3–5 句话回答：
1. 在 cache hit ratio = 0% 时，你倾向 Option A 还是 Option B？为什么？
倾向Option A。因为Option B的IOPS为25,000，在 cache hit ratio = 0% 时, 并不能处理30,000 30,000 QPS。而Option A在条件相同时，较大可能满足SLO需求。

2. 如果 cache hit ratio = 80%，Option B 是否就可以直接上线？
不能。我们不了解实际Application 的 P99，还要测试 Sequential Scan。

3. 你会要求团队做什么对照实验，来判断 Sequential Scan 是否影响 Lookup Service 的 p99？
我们需要Sequential Scan在同步运行时，测量Lookup Service 的 p99

保持 Lookup QPS、Cache Hit Ratio、Block Size、数据集和其他实验条件一致，只改变是否运行 Sequential Scan。
然后比较下面这些指标：
1.Lookup Application p99	是否违反 2 ms SLO
2.Achieved QPS / Error Rate	是否通过拒绝或减少请求换取较低延迟
3.Lookup Storage p99	存储路径是否出现延迟增长
4.Storage Bandwidth	Sequential Scan 是否消耗大量共享带宽
5.aqu-sz	是否存在更多 outstanding I/O
6.Scan Job Throughput	保护 Lookup 的同时是否过度损害 Scan 性能