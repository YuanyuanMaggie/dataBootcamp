Part 4. Knowledge Check（15 min）
请先不看教材，用自己的语言回答下面五道题。
Q1. WAL Replay
MiniKV 收到了三条操作：
PUT AAPL=200
PUT AAPL=205
DELETE AAPL


三条操作均已经持久化，但在 MemTable 更新完成之前，进程崩溃了。

重启之后，AAPL 应该是什么状态？为什么 replay order 很重要？
应该已经被删除。如果不保证顺序，旧数据可能覆盖新数据，从而导致错误的结果。

Q2. CRC vs Completeness
一个 WAL 原本有 100 条合法记录，突然丢失最后 10 条完整记录。

现在剩下的 90 条记录 CRC 全部通过。

数据库能否仅通过 CRC 知道发生了数据丢失？如果不能，还需要什么信息？
不能。需要知道应该有多少条合法记录。
需要额外的可信信息，例如独立持久化的 expected committed position、WAL manifest 或副本中的已知日志边界。

Q3. ACK Boundary
假设 R1–R100 都执行了 append：
Records	Status
R1–R80	fsync completed + ACK
R81–R99	Written，未 ACK
R100	Partial write

重启后发现 R1–R95 完整且校验通过，R96 不完整，后续记录不存在。

哪些记录必须恢复？哪些记录允许恢复但不是已 ACK 的保证？什么条件下可以接受 tail recovery？

R1–R80必须恢复，因为已经ACK。
R81-R95允许恢复。
当设置业务允许tail recovery，并且ACK在合法的校验通过的record之前

Q4. Checkpoint
假设：
- WAL generation rate = 80 MB/s
- Replay speed = 200 MB/s
- 距离最近有效 checkpoint 已过去 10 分钟
请计算需要 replay 的数据量和理论 replay time。
48,000 MB, 240s

如果把 checkpoint interval 减半，正常运行时可能产生什么代价？为什么？
可能会占用前台资源比如CPU等，导致速度变慢。还有更频繁的后台写入。

Q5. Process Crash
为什么使用 os._exit() 模拟 process crash 后，发现没有执行 fsync 的记录也成功恢复，并不能证明 fsync 没有必要？

请结合 Application Buffer、OS Page Cache 和 Persistent Storage 回答。

process crash会影响Application buffer. 但只要数据已经提交到os, 后续os的活动也会继续更新OS Page Cache和persistent Storage。但不保证。所以不能证明fsync没有必要。

Part 5. EM Training — Availability vs Correctness（15 min）
Guided Decision Exercise

今天你是一名负责 Financial Research Storage Platform 的 Engineering Manager。

周一早上，数据库重启时检测到 WAL 中的 corruption，导致研究任务无法正常读取数据。

假设有以下三个恢复方案：
Option A — Fail Closed

停止提供服务，从可信备份和日志恢复，并校验已 ACK 数据。
Availability
暂时不可用

预计恢复时间（场景假设）

30 min

Correctness

恢复后验证



Option B — Recover Valid Prefix

恢复到最后一个确认安全的位置，暂时只读，等待缺失数据修复。
Availability
部分可用

预计恢复时间（场景假设）

5 min

Correctness

可能缺少最新数据



Option C — Skip Corrupted Records

跳过损坏记录，尽可能恢复全部其他记录，快速重新开放服务。
Availability
快速恢复

预计恢复时间（场景假设）

1 min

Correctness
存在静默错误风险



在做决定之前，需要理解的指标
Metric	为什么重要
RPO	业务可以接受丢失多少数据
RTO	业务可以接受多长的停机时间
ACK boundary	系统已经对哪些写入作出承诺
Corruption location	损坏是否影响后续 replay 的正确性
Data reconciliation	能否通过可信来源补齐并验证数据
Data freshness	恢复旧版本是否会影响研究结果

EM Q1
Workload 是已经完成 ACK 的历史金融数据修正记录，下游研究人员要求结果准确，不能接受静默数据丢失，但能够容忍 30 分钟暂停。

你会选择 A、B 还是 C？为什么？
首先排除C，因为不能接受静默数据丢失。
A能在30分钟恢复，但刚好卡在时间，时间会比较紧张。
B恢复时间较为宽裕，但要知道研究人员能否接受数据不是最新的。如果结果准确需要保证数据是最新的就不能选择B，

EM Q2
假设 workload 变成了可以重新计算的 intermediate backtest results。这些数据即便全部丢失，也可以在 10 分钟内重新计算。

你的恢复策略是否会改变？为什么？

如果数据丢失不重要，而要求快速恢复服务，那么C可以考虑。快速恢复服务器运行。

EM Q3
如果 Storage TL 告诉你：
We recovered 99.99% of the WAL records. I think it's safe to bring the service back online.

你会要求他进一步提供哪些证据，才会批准重新上线？


这里希望你养成一个习惯：不要只看恢复比例，还要关注丢失记录的业务含义、ACK 保证以及正确性验证。

我们需要知道 99.99%是否对于业务可接受。比如提供以下数据。
RPO	业务可以接受丢失多少数据
ACK boundary	系统已经对哪些写入作出承诺