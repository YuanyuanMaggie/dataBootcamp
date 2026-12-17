# Day 17 — Durability Contract

## 1. Workload
FRS-01 checkpoint and recomputable scratch records.

假设	验证指标
H1：Buffered ACK 通常最快	ACK throughput、ACK p99
H2：Per-record fsync 通常吞吐最低	Throughput、fsync count、wall time
H3：Batch fsync 能提高 durable write throughput	B/C 吞吐比例
H4：Batch 内先到的 record 可能等待更长	Record-level ACK latency
H5：Buffered write 的快速完成可能将部分成本推迟	Final drain time

## 2. ACK Semantics

  buffered    ACK immediately after a successful full write().
  per_record  ACK only after fsync() of that record succeeds.
  batch       ACK all pending records only after one fsync() succeeds
              (batch size 32 by default; the final partial batch is flushed).

What "ACK" means here: the application has completed its policy step. It is
NOT evidence of power-loss durability. Readback verification reads through the
page cache and only proves application-level content correctness.

## 3. Correctness Invariant
Every successfully acknowledged checkpoint record must be recoverable with its original contents under the explicitly supported failure model.

## 4. Failure Model
| Failure | Expected guarantee | Verified or untested |
|---|---|---|
| Application process crash | | |
| Kernel crash | | |
| Host power loss | | |
| Device failure | | |
| fsync returns an error | | |
| Newly created filename lost | | |

## 5. Benchmark Evidence
Benchmark output (one run, ext4 on LVM, kernel 6.8.0-149, commit 3f87b9d)

  ┌─────────────────┬───────────────┬───────────┬───────────┬────────┬─────────────┬────────────────┐
  │       Run       │ ACK records/s │    p50    │    p99    │ fsyncs │ Final fsync │ user / sys (s) │
  ├─────────────────┼───────────────┼───────────┼───────────┼────────┼─────────────┼────────────────┤
  │ rep0 buffered   │ 99,839        │ 5.9 µs    │ 57.5 µs   │ 0      │ 0.0108 s    │ 0.004 / 0.037  │
  ├─────────────────┼───────────────┼───────────┼───────────┼────────┼─────────────┼────────────────┤
  │ rep1 buffered   │ 137,652       │ 3.1 µs    │ 29.6 µs   │ 0      │ 0.0120 s    │ 0.001 / 0.028  │
  ├─────────────────┼───────────────┼───────────┼───────────┼────────┼─────────────┼────────────────┤
  │ rep2 buffered   │ 132,116       │ 3.2 µs    │ 38.0 µs   │ 0      │ 0.0082 s    │ 0.005 / 0.026  │
  ├─────────────────┼───────────────┼───────────┼───────────┼────────┼─────────────┼────────────────┤
  │ rep0 per_record │ 634           │ 1431.8 µs │ 4124.2 µs │ 4099   │ 0.0001 s    │ 0.050 / 0.289  │
  ├─────────────────┼───────────────┼───────────┼───────────┼────────┼─────────────┼────────────────┤
  │ rep1 per_record │ 588           │ 1591.2 µs │ 3283.9 µs │ 4099   │ 0.0001 s    │ 0.037 / 0.337  │
  ├─────────────────┼───────────────┼───────────┼───────────┼────────┼─────────────┼────────────────┤
  │ rep2 per_record │ 680           │ 1377.9 µs │ 2770.2 µs │ 4099   │ 0.0001 s    │ 0.043 / 0.299  │
  ├─────────────────┼───────────────┼───────────┼───────────┼────────┼─────────────┼────────────────┤
  │ rep0 batch      │ 17,986        │ 1602.3 µs │ 2352.2 µs │ 129    │ 0.0002 s    │ 0.002 / 0.038  │
  ├─────────────────┼───────────────┼───────────┼───────────┼────────┼─────────────┼────────────────┤
  │ rep1 batch      │ 14,662        │ 1803.9 µs │ 4098.0 µs │ 129    │ 0.0002 s    │ 0.008 / 0.059  │
  ├─────────────────┼───────────────┼───────────┼───────────┼────────┼─────────────┼────────────────┤
  │ rep2 batch      │ 17,882        │ 1567.6 µs │ 3153.5 µs │ 129    │ 0.0002 s    │ 0.005 / 0.039  │
  └─────────────────┴───────────────┴───────────┴───────────┴────────┴─────────────┴────────────────┘

  Against the hypotheses in your experiment spec:
  - H1: supported. Buffered had the highest throughput and the lowest p99 in every repetition.
  - H2: supported. Per-record fsync had the lowest throughput, at about 6–7 s of wall time per run.
  - H3: supported. Batch throughput was about 25–30× per-record throughput (B/C ratio).
  - H4: supported. Batch p50 (about 1.6 ms) is higher than per-record p50 (about 1.4 ms), because early records in a batch wait for it to fill.
  - H5: buffered mode's final fsync took about 8–12 ms. That is the deferred cost, and it is not in buffered's ACK numbers.

## 6. Decision
Recommended checkpoint policy:

Recommended scratch policy:

Conditions that would reverse the decision:

## 7. Limitations
 - These numbers don't prove durability. The readback is served from the page cache, so it only shows the application wrote the right bytes. No
    power loss or crash was tested.
- The VM may be hiding real fsync cost. Writing back 16 MiB in about 10 ms, and roughly 1.5 ms per fsync, look fast for physical media. The
    hypervisor's disk cache mode may be acknowledging flushes early, and I can't check that from inside the guest.
- Small sample. Each mode ran 3 times on a warm cache, with Python overhead included in the timings. One batch run (rep1) was clearly slower than
    the other two, so the spread between runs matters.
- Not tested: fdatasync, preallocation (each fsync here also updates the file size), O_DIRECT, multiple writers, ENOSPC, and real (non-injected)
    EIO.
- Fault injection is simulated. It works through an injected I/O wrapper, not a real failing device.

## 8. Next Experiment
State one hypothesis and a controlled experiment that could falsify it.

7. Review Questions — 15 min（Required）
今天共五道题。希望你用自己的话解释，每题 2–4 句话即可。
Q1. Python Buffer vs Page Cache

Python 执行 f.write(data) 后，没有调用 f.flush()，直接执行 os.fsync(f.fileno())。

是否能够保证刚才的 data 全部持久化？为什么？

不能。没有调用 f.flush()，data可能还没有提交给os。执行的 os.fsync可能不包含新的data。

Q2. fsync vs fdatasync

一个数据库不断向已有的 WAL 文件追加记录。

为什么 fdatasync() 不一定需要同步 mtime，却依然需要同步新的 file size？
因为对于file读取，需要正确的file size。

Q3. Group Commit

假设每条 record 的 write 耗时 20 µs，fsync 耗时 2 ms。

分别计算 per-record fsync 和 batch size=100 的理论 records/s。两种策略都在 fsync 成功后才 ACK，为什么可以拥有相同的已确认数据持久性保证？
大约是495, 25000。都保证Ack是recornd fsync了

Q4. Crash & Failure Boundary

你创建了一个新文件，写入数据并成功执行 file fsync，然后返回 HTTP 200。

为什么系统重启后，这个文件仍可能无法通过原来的文件名找到？还需要什么操作？

还需要确保更新文件metadata。

---
文件内容和 Inode 可能已经持久化，但是目录中 Filename → Inode 的映射未必持久化。

因此创建新文件时，需要同步文件所在的 Directory。
---

Q5. AI-generated Benchmark Review

Agent 生成的程序在每次 write() 完成后立即记录 ACK，之后每 32 条调用一次 fsync。

Agent 宣称实现了 durable Group Commit，并且 benchmark 显示吞吐很高。

这个结论有什么问题？你会怎样编写一个测试来发现这个 bug？

write() 完成后立即记录 ACK， 所以吞吐量不是真正durable的。测试就是系统crash，内容可能会lost。

---
更可靠、成本更低的单元测试是主动让 fsync 抛出错误，再检查 ACK 记录。
---

8. EM Exercise — 15 min（Required）
Case: Research Checkpoint Service
假设你负责一个 research storage service，为 backtesting jobs 提供 checkpoint 和 scratch data 的存储能力。

现在 team 提出了三种写入策略，benchmark 得到以下结果。

以下数据是教学假设，不是今日实测结果。
Metric	A: Buffered	B: Per-record fsync	C: Batch fsync
Throughput	100,000 records/s	800 records/s	18,000 records/s
p99 ACK latency	0.2 ms	3 ms	8 ms
ACK after fsync	No	Yes	Yes
已 ACK 数据可能因系统崩溃丢失	Yes	有条件保护	有条件保护、

现在有两类 workload：
Requirement	Workload 1	Workload 2
Data type	Scratch intermediate data	Critical checkpoint
可重新计算	Yes	已确认 checkpoint 不允许因支持范围内的系统崩溃丢失
Sustained write rate	50,000 records/s	10,000 records/s
p99 SLO	≤ 5 ms	≤ 10 ms

请回答：
1. 对 Workload 1，你会选择 A、B 还是 C？为什么？选择A， 因为B不满足Sustained write rate 50,000 records/s， C不满足p99 SLO≤ 5 ms
2. 对 Workload 2，你会选择什么？它的性能和 durability 是否都符合要求？C。18,000 records/s， 8 ms满足性能要求，durabLity需要验证已确认 checkpoint 不允许因支持范围内的系统崩溃丢失。
3. 在批准上线之前，还需要哪两个关键实验？什么结果会让你撤回推荐？
durabLity需要验证已确认 checkpoint 不允许因支持范围内的系统崩溃丢失。
在productionw workload条件下，验证SLO是否满足持续需求 （Sustained write rate， p99, thoughput）,同时检测系统健康，上下游健康 （CPU，queue, end to end latency）。

---
Experiment 1 — Sustained Performance Validation

使用代表性的 Arrival Rate、并发数、数据规模和后台负载，持续运行足够长时间，验证吞吐、End-to-end p99、Error Rate、Queue Depth 和资源消耗，而不是只测 16 MiB 的短时 Burst。

Experiment 2 — Acknowledged-record Recovery

明确故障模型，由独立客户端记录已经收到 ACK 的 Record ID。注入支持范围内的故障，恢复系统后验证这些记录是否完整存在且内容正确。

我的拒绝上线条件是：Checkpoint 丢失任意一条已成功 ACK 的记录，或者持续负载下吞吐低于 10,000 records/s、端到端 p99 超过 10 ms。
---