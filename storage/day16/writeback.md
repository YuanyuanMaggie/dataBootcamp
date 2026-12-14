# Day 16 — Page Cache Dirty Pages / Writeback

## 1. Environment

- Kernel: 6.8.0-149-generic
- VM: QEMU / ARM64
- RAM: 5.8 GiB
- CPU: 4 vCPU
- filesystem: ext4 on LVM
- Guest Block Device: vda
- Sampling interval: 约 204 ms（实测平均）
- Dirty background threshold: 10%
- Dirty threshold: 20%
- Dirty expiration: 30s
- Writeback interval: 5s

## 2. Hypotheses

- Burst Write: Burst Write 更容易快速积累 Dirty Pages。
- Paced Write: Paced Write 为后台 Writeback 提供更多时间。
- Read After Write: Dirty Page 完成 Writeback 后并不一定从 Page Cache 消失。

## 3. Workload

- File size: 512 MiB
- Block size: 1 MiB
- Concurrency: 1
- I/O mode: Buffered
- Paced rate: 32 MiB/s
- Repetitions: 3 per mode
- fsync: No
- Observation window: 45 seconds

## 4. Results

run,throughput_mib_s,wall_s,user_s,sys_s,p50_write_ms,p99_write_ms,max_write_ms,peak_dirty_mib,peak_writeback_mib,write_bytes_delta
burst-1-summary,810.726,0.6315,0.0097,0.6213,0.7472,8.4915,35.442,441.34,20.03,536870912
burst-2-summary,231.525,2.2114,0.0027,2.2085,3.5392,14.2316,20.6427,424.34,13.86,536870912
burst-3-summary,237.493,2.1559,0.0,2.1555,3.3064,17.2739,35.2254,432.11,16.8,536870912
paced-1-summary,32.036,15.9821,0.0704,3.6406,4.4291,41.2914,305.4324,438.16,23.81,536870912
paced-2-summary,32.046,15.977,0.0467,3.7196,6.66,24.578,35.3709,437.03,24.0,536870912
paced-3-summary,32.044,15.9783,0.0388,3.803,6.5279,27.2271,43.9879,434.03,7.99,536870912


## 5. Findings

- Did Dirty Pages accumulate? Yes. All six runs accumulated approximately 416–440 MiB of dirty data by application completion, followed by background writeback.
- Did writeback continue after application completion? Yes
- Was there evidence of throttling? No. Write throttling was not established by the collected evidence.
- Were the repeated reads served by Page Cache? Yes

## 6. Limitations

- Guest vs host caching: Unknown caching for host
- Sampling interval:
- System-wide counters and background noise: Could have other noise.
- Durability limitations: No gurantee Durability

## 7. Conclusion

What does a successful buffered write guarantee, and what does it not guarantee?

## 5. Findings

- **Did Dirty Pages accumulate?** Yes. All six runs accumulated approximately 416–440 MiB of dirty data by application completion.
- **Did writeback continue after application completion?** Yes. Dirty data dropped below 10 MiB approximately 4.69–5.86 seconds after application completion, with corresponding guest block write activity.
- **Was there evidence of throttling?** Write throttling was not established by the collected evidence. Increased CPU time suggests that kernel CPU overhead should be investigated before attributing the slowdown to storage I/O blocking.
- **Did paced writes reduce dirty page accumulation?** No significant reduction was observed under the tested workload and configuration.
- **Were repeated reads served by Page Cache?** The three read operations each returned 512 MiB with zero process-level read_bytes, supporting page cache residency.

## 7. Conclusion

A successful buffered write indicates that the operating system has accepted the written data, but does not guarantee persistence.

Process I/O accounting, application completion, background writeback, and durable storage completion represent different stages of the write path.

Short-term buffered write throughput may exceed sustained storage throughput because RAM absorbs pending writes. Increasing memory capacity can extend burst duration but cannot eliminate a sustained writeback capacity bottleneck.

Storage engineering decisions must consider sustained throughput, tail latency, and durability requirements together.

6. Review — Comprehension Questions
建议闭卷回答，每题 2–4 句话。不需要重复教材原话。

Q1. Dirty vs Clean

一个 4 KiB Page 在内存中从 A 修改为 B，磁盘上仍然是 A。

如果 Linux 此时需要回收内存，为什么不能直接丢掉这个 Page？Writeback 完成以后，这个 Page 是否一定会被释放？
因为这个Page的内容还没有写入磁盘，属于Dirty Page。在Writeback 完成以后，这个Page可能还是原来内容，并没有eviction.

Q2. Application Throughput vs Storage Throughput

假设一个程序在 1 秒内成功执行了 1 GiB Buffered Write，而同一时间窗口内 Guest Block Layer 只观察到 200 MiB 的写入。

这两个结果是否矛盾？剩余数据可能在哪里？你需要观察哪些指标才能支持你的判断？
不矛盾。可能还在Page Cache。只有一部分数据写入Block Layer。需要观察Dirty Pages，Writeback等指标。

Q3. Writeback & Backpressure

假设：
- Application 写入速率：600 MiB/s。
- Writeback 速率：200 MiB/s。
- Dirty Data Budget：1,200 MiB。
- 数据持续写入不同位置，没有重复覆盖。
在简化模型中，多久会耗尽 Dirty Data Budget？长期持续写入吞吐最多能维持在多少？增加 RAM 会改变哪个结果？
3秒。200 MiB/s。只可能增加Dirty Data Budget，瓶颈还是在Writeback 速率。长期持续写入吞吐量还是受限。

Q4. Durability

一个 Python 程序执行：
f.write(record)f.flush()f.close()



然后 API 返回 HTTP 200。

分别解释以下情况中数据为什么可能保留或丢失：
- Python Process Crash。
- Linux Kernel Crash。
- 整台机器突然断电。
是否可以把 HTTP 200 定义为 Durable Acknowledgement？

- Python Process Crash。数据可能保留，因为已经提交到OS。
- Linux Kernel Crash。数据可能丢失，因为可能数据还在page cache。没有提交到硬件。
- 整台机器突然断电。数据可能丢失，因为以上程序并不能保证数据已经永久存储成功。所以数据还是可能丢失。

因为 HTTP 200 只是应用协议层的响应，实际保证取决于应用在返回之前完成了哪些操作。

Q5. Observability

实验发现：
Dirty:        0 kB
Writeback:    0 kB
write_bytes:  536870912


你能否据此证明 512 MiB 数据已经安全写入物理 SSD？为什么？
不能，因为观察的只是V Device layer，不知道物理SSD的情况。可能还有Host Cache。

7. Guided EM Exercise
Scenario — Research Data Storage Service
假设你的团队负责一个研究数据写入服务，接收计算任务产生的中间结果和关键 Checkpoint。

团队中的工程师提出三个方案：
Option A — Buffered Write + Immediate ACK
Application 在 write() 成功后立即返回Throughput1,200
MiB/s · 短时测试
ACK p99 0.8 ms


优点：低 ACK Latency。风险：已确认数据可能尚未持久化。


Option B — Per-request fsync + ACK
每次请求写入后，等待 fsync 成功再返回Throughput 180
MiB/s
ACK p99 12 ms


优点：持久化确认边界更明确。代价：每个请求都承担同步成本。


Option C — Group Commit
多条记录共享一次 fsync，成功后统一 ACK Throughput 650
MiB/s
ACK p99 6 ms


优点：分摊同步成本。代价：引入 Batching Wait 和额外实现复杂度。

所有性能数据均为虚构的教学场景，不代表实际存储产品或公司内部系统。

第一步：Workload → Mechanism

Intermediate Results 如果丢失，可以重新计算，因此可以考虑放宽 Durability Requirement，换取更低的写入延迟。

Critical Checkpoints 一旦确认成功，就必须满足约定的故障恢复保证，因此不能只考虑 write() 有多快。


第二步：Mechanism → Metrics

需要的指标	为什么需要
Sustained Throughput	排除 RAM 暂时吸收大量写入所产生的虚高吞吐
ACK p99	确认用户看到的延迟是否满足 10 ms SLO
Dirty/Writeback	判断当前写入速率是否依靠积累待写回数据
fsync Latency	判断同步操作是否成为性能瓶颈
Crash Recovery Result	验证已经 ACK 的数据是否能够在指定故障后恢复

第三步：Evidence → Trade-offs

Option A 的 1,200 MiB/s 来自短时测试。我们还不知道它的长期持续吞吐，因此不能仅凭这个数字批准上线。

Option B 的持久化边界更明确，但给出的 Throughput 和 p99 都无法满足两个 Workload 的性能目标。

Option C 的示例性能满足两个 Workload 的性能目标，但仍需要验证完整的 Durability Contract，尤其是正确的 ACK 顺序和底层存储栈保证。

你会分别为 Intermediate Results 和 Critical Checkpoints 推荐哪个方案？如果只能要求工程师再做两个实验，你会选择哪两个？为什么？

Intermediate Results：推荐A，低延迟，大吞吐，容错率较大。
Critical Checkpoints：推荐C，满足SLO，但是对数据持久要求较高。需要验证 Durability Contract。
设计实验一：在production workload下，Option C对比Option A对Intermediate Results的结果，测量metrics P99, Thoughput, latency, Crash Recovery Result
实际实验二：在production workload下，Option C对比Option B对Critical Checkpoints的结果，测量metrics P99, Thoughput, latency, Crash Recovery Result

假设故障发生前，客户端已经收到了 7,821 条成功 ACK。

恢复之后：
- 如果 7,821 条全部正确恢复，该次测试通过。
- 如果仅恢复了 7,820 条，Durability Test 失败。
- 如果恢复了 7,822 条，不一定是错误，因为可能有一条记录已持久化，但 ACK 尚未送达客户端。
当然，Process Crash、Kernel Crash 和 Power Loss 是不同的测试，不能用一次进程重启证明全部故障场景的持久化保证。

这就是从 Performance Benchmark 转向 Correctness Benchmark。

作为 Storage EM，你需要同时关注两个问题：
1. 系统能不能足够快？
2. 系统能不能兑现它对客户端承诺的语义？
第二个问题不能仅靠性能指标回答。