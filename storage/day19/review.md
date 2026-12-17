5. Review Questions（15 min）
建议先不看前面的内容，尝试用自己的语言回答。
Q1. WAL Performance

WAL 最终还是要写入磁盘，数据库之后还需要写 data file。为什么 WAL 仍然可能改善 transaction throughput？
重点：I/O pattern、critical path、batching。
因为WAL是squencial write，比起直接更新data file，写入效率大大提高。然后data file可以batch writeback，这样能保证transaction不持续等待，同时保证数据更新保留记录。

---
第一，WAL 的 sequential append 是逻辑文件层面的连续追加，不一定代表 SSD 上物理连续写入。

第二，WAL 可以让多个 transaction 共享一次 fsync，也就是 Group Commit。对于 durability-sensitive workload，减少同步操作次数可能比改善顺序写入本身更重要。

建议记住这个完整因果关系：

Sequential append + fewer synchronous operations + deferred data-page writes → potentially higher transaction throughput.
---

Q2. WAL Ordering

假设 MiniKV 执行以下操作：
memtable[key] = value
append_record(wal, PUT, key, value)
send_ack()
sync_log(wal)




这段代码有什么问题？你会如何修改？为什么？
acK 在记录持久化之前，如果中间发生crash, 这个更新可能无法恢复。
append_record -> sync_log -> memtable -> send_ack。 因为这样能保证更新的内容先持续化保持在log

Q3. Record Framing

假设一个 WAL 只有 CRC32 和 payload，没有 length field。

CRC32 能否帮助 parser 可靠地确定每一条 record 的边界？为什么需要 length validation？
不能。因为需要知道payload的长度看读取多长。有没有长度不一致的情况。

---
防止 parser 相信损坏的 length，执行不受控制的读取或内存分配。
---

Q4. Corruption vs Durability

WAL record 的 CRC 检查通过，是否能够证明这条记录在断电后仍然存在？

反过来，成功调用 fsync 是否意味着文件中的数据一定正确？

不能。只能证明没有Corruption， 并不代表数据已经持久存储。
不能。写入过程可能发生 Corruption。

---
No corruption was detected.（没有检测到数据损坏。）
---

Q5. Recovery

WAL 中有以下记录：
PUT AAPL 150
PUT MSFT 420
DELETE AAPL
PUT AAPL 155


Replay 后的状态是什么？

如果第三条 DELETE 被静默跳过，在某些 workload 中可能导致什么正确性问题？
MSFT 420
AAPL 155

如果没有PUT AAPL 155，可能访问错误数据AAPL 150。


6. EM Training（15 min）
Case Study：Research Checkpoint Storage
假设你的团队提供一项 Research Job Checkpoint Service。

业务需求如下（虚构训练场景）：
Requirement	Target
Peak offered write QPS	10,000
Average record size	256 bytes
Write ACK p99	≤10 ms
Error rate	≤0.1%
Process crash 后已确认记录丢失	0
单个存储设备永久损坏	暂不在本次保证范围

团队提出三个候选方案。
Option A — Per-record fsync

每写入一条 checkpoint record 就执行 fsync，成功后立即 ACK。

优点：提交协议简单，没有 batch-fill waiting。缺点：大量同步操作可能限制 throughput。


Option B — Group Commit

最多收集 32 条 record，或等待最多 2 ms 后提交，fsync 成功后统一 ACK。

优点：降低平均每条 record 的同步成本。缺点：存在额外等待、队列积压和 batch failure handling。


Option C — Asynchronous Commit

Append 后立即 ACK，后台每 100 ms 执行一次 fsync。

优点：ACK latency 可能较低。缺点：没有满足同步契约的持久化边界；进程缓冲或 OS/电源故障可能造成已确认数据丢失，具体取决于实现和故障模型。


Guided Reasoning：为什么要看这些指标？
Metric	为什么重要
ACK throughput	是否能够持续处理 10k QPS
End-to-end p99	是否满足用户实际感受到的延迟要求
Batch-fill waiting	判断低负载时 batching 是否带来不必要的延迟
fsync latency	判断同步提交的主要成本
Queue depth	判断高负载时请求是否正在积压
Error rate	避免通过拒绝大量请求来获得漂亮的 p99
Missing acknowledged records	验证 recovery contract 是否被违反

注意，你之前 Day 17 的实验已经表明 Group Commit 可能明显改善 throughput，但没有证明它在真实 arrival pattern 下能够满足 10 ms p99。

因为当时的实验并没有完整测量请求进入系统前的等待、低负载 batch-fill waiting，也没有进行完整的 sustained-load 测试。
请你做出 EM 判断
EM Q1： 你会优先选择 A、B 还是 C？为什么？

EM Q2： 如果 Option B 的 batch throughput 达到了 18,000 records/s，但在真实 10,000 offered QPS 下，ACK p99 为 15 ms，你会批准上线吗？下一步优先检查什么？

EM Q3： 如果某一次 batch 中有 32 条记录，append 全部成功，但 fsync 失败，系统应该向这 32 个请求返回什么结果？是否能断定这 32 条记录都没有被持久化？

每题回答 1–3 句话即可。今天仍然是 Guided EM 阶段，不需要撰写完整 ADR。

EM Q1：优先选择B。因为A很大程度会有thoughput 限制，大量request的时候由于处理能力有限，会导致挤压而提高p99。C最大的问题是如果100ms内设备有问题，这段时间的数据都有可能丢失。
EM Q2：不会。检查p99 breakdown。看看是哪里占用较多时间。比如是不是fsync占用时间。看看下游有没有IO挤压。
---
如果测量发现主要问题是 Application Queue Waiting，就不应该直接购买更快的 SSD。

如果主要问题是 Batch-fill Waiting，就应该考虑 Max Batch Delay。

如果主要问题是 fsync latency，再调查底层 storage latency、I/O contention、filesystem journal 和设备性能。

这就是我们一直强调的 Evidence-driven Engineering Decision。
---
EM Q3：返回状态unknown。不能断定没有被持久化。