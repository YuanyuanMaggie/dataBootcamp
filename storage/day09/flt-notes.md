Hypothesis
H1： 首次写入未使用的 Logical Addresses，不需要 GC，WAF 接近 1。
H2： 持续覆盖更新可能产生 Invalid Pages、触发 GC，使 WAF 大于 1。
H3： 不同写入热点分布可能改变 GC 搬迁量和 WAF。

1. 你的三条 Hypotheses 得到了什么支持或反例？
WAF: 
Random 20 LBAs - 1.350X
Hot 4 LBAs - 1.017X

GC:
Random 20 LBAs - 21
Hot 4 LBAs - 1
验证不同写入热点可能影响WAF和GC。Random 20 LBAs 造成了更多 Valid Page 搬迁，因此 WAF 更高。

2. 两个 workload 的 WAF 为什么不同？请从 Victim Block 中 Valid Pages 的数量解释。
3. 找出一个触发 GC 的请求，解释其 toy_work_units 为什么高。
Step 29， 先进行了一次 GC：
- 搬迁 1 个仍然有效的 Page，产生 1 次额外 NAND Program。
- Erase 一个 Victim Block。
- 写入新的 LBA 16 版本，再产生 1 次 NAND Program。
其 Toy Work Units：1+2 * 1+5 * 1=8

4. 模拟器缺少什么机制？
这个模拟器没有实现真实 NAND 并行调度、GC 后台执行、SLC Cache、TRIM、完整 Wear Leveling、物理时序、断电恢复或真实磁盘读写。没有跑 fio，也没有任何物理 SSD 的观测结果。

EM:
某 SSD 在前 5 分钟可以提供 60k random-write IOPS，但持续运行 30 分钟后，p99 latency 从 1 ms 上升到 8 ms。

你需要满足 p99 低于 2 ms 的 SLO。

你会要求团队增加哪两个指标或对照测试，以确认是否与 GC 有关？为什么？

Workload： 持续 4 KiB random writes，50k+ IOPS
Mechanism: GC 可能消耗内部 NAND 带宽和设备资源
Metric: p99、IOPS、GC 活动、WAF
Evidence: GC 增加是否与 p99 恶化同时发生？
Next Step: 做负载和温度等条件受控的对照测试，排除其他因素

如果 p99 恶化与 GC 活动增加有关联，这只是支持 GC 假设的证据，还不能单独证明 GC 是根因。需要排除 Thermal Throttling、缓存耗尽和队列饱和等其他可能原因。

例如，一个完整的对照实验可以这样设计：

保持 4 KiB Random Write、Offered IOPS、Queue Depth、测试时长和温度条件一致。比较不同预处理与可用空闲空间条件下的持续写入表现，观察 GC 活动、WAF 和 p99 是否同步变化。如果更容易触发 GC 的条件出现更明显的 p99 恶化，并且排除了其他因素，就能加强 GC 是主要原因的假设。