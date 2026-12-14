# Day 14 — fio Queue Depth & W2 Review

## Environment

- Kernel / fio version: 6.8.0-149-generic, fio-3.36
- VM / vCPU / RAM: qemu, 4, 5.8Gi
- Filesystem / Guest Block Device: ext4 on LVM，vda
- Host Cache Mode: Unknown
- Workload: 4 KiB Random Read, Direct I/O
- Engine: libaio
- File Size: 1 GiB
- Runtime / Ramp Time: 20s / 5s
- Repetitions: 3

## Hypotheses

H1	QD=4 的 IOPS 高于 QD=1
H2	随着 QD 增大，IOPS 增长逐渐放缓
H3	接近饱和后，p99 明显恶化
H4	实际 outstanding I/O 不一定等于配置值

## Results

QD | IOPS | MiB/s | Mean clat ms | Median p99 ms | Worst p99 ms | Est. inflight | IOPS spread %
 1 |   5390.9 |   21.06 |    0.181 |    0.391 |    0.473 |   0.95 |  35.59
 4 |  18465.5 |   72.13 |    0.223 |    0.395 |    0.815 |   3.88 |  54.82
 8 |  22408.4 |   87.53 |    0.336 |    0.717 |    1.028 |   7.37 |  35.29
16 |  34589.6 |  135.12 |    0.519 |    1.171 |    1.696 |  15.40 |  94.80
32 |  35087.6 |  137.07 |    1.004 |    1.925 |    1.991 |  31.16 |  82.38

## Analysis

1. At which QD does throughput growth begin to slow down?
QD = 8
2. How does p99 change as queue depth increases?
p99 increases as  queue depth increases. 
3. Was the configured queue depth achieved?
almost
4. Are the results consistent with Little's Law?
Yes
5. What evidence supports or contradicts my hypotheses?
These can find supports:
H1	QD=4 的 IOPS 高于 QD=1
H2	随着 QD 增大，IOPS 增长逐渐放缓
H3	接近饱和后，p99 明显恶化


## Limitations

- Guest block I/O is not proof of physical SSD I/O.
- Host cache effects:
- VM scheduling noise:
- Benchmark duration:
- Other confounders:

## Conclusion

- Recommended QD for a latency-sensitive workload: 4
- Supporting evidence: IOPS increases but P99 still managegable
- Next experiment:

14. W2 知识验收（15 min）
请先独立回答以下五道题。不需要很长，每题 3–5 句话即可。
Q1 · SSD Hardware
为什么 SSD 没有机械 seek，却仍然可能在持续写入过程中出现很高的 p99 latency？

请结合 FTL、Garbage Collection 和 Write Amplification 解释。
因为写入过程还是有别的消耗，比如FTL mapping时间。同时可能需要释放空间，进行Garbage Collection 和 Write Amplification。
关键不是 FTL mapping 本身需要时间，而是 GC 等内部工作可能与 foreground I/O 竞争有限资源。

Q2 · Linux I/O Path
假设一个 1 GiB Direct Read 实验得到：
- Application read bytes = 1 GiB
- Guest block read bytes = 1 GiB
- Guest Page Cache 基本被绕过
能否据此证明物理 SSD 读取了 1 GiB 的 NAND 数据？为什么？
不能。物理 SSD处于不同级别，并没有直接测量。比如有可能有host cache。

Q3 · fio Queue Depth
工程师运行：
ioengine=psync
numjobs=1
iodepth=32


并报告自己完成了 QD32 benchmark。

你认为这个 benchmark 存在什么问题？需要修改哪个参数，并查看什么证据？
ioengine为同步，并不能提高并发。需要修改模式为异步。并且iodepth只是目标值。
应查看：

iodepth_level，并结合平均 latency 和 IOPS 估算 outstanding I/O。

Q4 · Little's Law
假设某个稳定运行的 I/O 系统测得：
- Average Outstanding I/O = 16
- IOPS = 20,000
- p99 latency = 5 ms
回答：
1. Average latency 是多少？0.8 ms
2. 能不能用 p99 latency 计算平均 outstanding I/O？ 不能，因为不是平均数
3. 如果实际平均 outstanding I/O 增加到 32，但 IOPS 不变，平均 latency 会发生什么变化？增加到1.6ms
Q5 · Benchmark Validity
你在 QD sweep 中观察到：每组实验第二、三次的 IOPS 都比第一次更高。

如何设计实验来区分以下两种假设？
- QD 增加带来的性能提升。
- Host Cache warming 或其他运行顺序带来的性能提升。
请明确说出你会改变什么、保持什么不变，以及什么结果能够支持你的假设。

QD: disable host cache, 保持其他条件不变，只增加QD。观察QD增加是不是带来IOPS增加。
Host Cache warming: 改变enable和disable host cache，保持其他条件不变。看看结果是否是enable cache的时候，第二三次IOPS更高，但是disable cache时候，IOPS不变。

15. Guided EM Exercise（10 min）
Scenario：Research Data Storage Service
假设你管理一个为研究计算任务提供随机数据读取能力的 Storage Service。

业务需要：
Read Request Size4 KiB


Peak Demand25,000 IOPS


I/O completion p99 预算2 ms


主要目标低延迟读取



你的工程师提交了以下 benchmark（模拟数据）：
QD	IOPS	p99	CPU
4	18,000	0.8 ms	20%
8	29,000	1.2 ms	35%
16	34,000	3.8 ms	48%
32	35,000	9.5 ms	52%

工程师建议：
We should increase the queue depth to 32 because it delivers the highest IOPS.

我们一起拆解这个决策
第一步：Workload

这是 latency-sensitive random read，不是单纯追求总吞吐量的 offline batch job。

因此必须同时考虑吞吐和 p99。

第二步：Mechanism

QD 增加能够暴露更多底层并行能力。但当系统接近处理上限时，额外请求可能主要增加等待时间。

第三步：Metric

为什么必须观察这三个指标？
Metric	为什么需要
IOPS	能不能处理业务峰值需求？
p99	慢请求能否满足延迟预算？
CPU	提高并发是否消耗了额外计算资源？

第四步：Evidence

QD=32 相比 QD=8：
- IOPS 增长约 20.7%。
- p99 增长约 692%。
- CPU 使用率增加。
最高 IOPS 并不自动等于最好的系统配置。

第五步：Next Step

即使某个配置同时满足当前测试的 IOPS 和 p99 预算，也需要验证：
- 更长时间运行时能否保持性能？
- 峰值负载是否存在突发流量？
- 真实应用端到端 p99 是否达标？
- 是否有足够的 capacity headroom？

你会优先推荐哪个方案进入下一轮验证？
我会选B. QD=8：平衡吞吐和延迟。因为QD=4吞吐量小于Peak Demand，而QD=32	p99	高于P99预算2ms.
这个配置同时满足当前测试的 IOPS 和 p99 预算，也需要验证：
- 更长时间运行时能否保持性能？
- 峰值负载是否存在突发流量？
- 真实应用端到端 p99 是否达标？
- 是否有足够的 capacity headroom？