device-paths.md

Host read request -> SSD Controller -> FTL address mapping -> NAND flash read -> data return

Hypotheses：
1. 同样读取 1 GiB，HDD Random 4KiB 比 Sequential 256KiB 会有更高的机械定位开销。
2. 在 IOPS 相同的情况下，增大 block size 会线性提高计算所得的 throughput。
3. NVMe 支持更多并发，不代表单个请求的 latency 一定同比下降。

画四条访问路径
HDD — Random 4KiB Read
1. Application 发起 read 请求（假设 page cache miss）
2. OS block layer / device driver 提交请求
3. HDD controller 接收请求
4. Seek：移动磁头到目标 track
5. Rotational delay：等待目标 sector 到达磁头下方
6. Transfer：读取数据并完成请求

HDD — Sequential 256KiB Read
1. Application 发起 read 请求（假设 page cache miss）
2. OS block layer / device driver 提交请求
3. HDD controller 接收请求
4. Seek：移动磁头到目标 track
5. Rotational delay：等待目标 sector 到达磁头下方, 由于是sequential，可能seek跟rotation更快
6. Transfer：读取数据并完成请求

SSD — Random 4KiB Read
1. Application 发起 read 请求（假设 page cache miss）
2. OS block layer / device driver 提交请求
3. SSD controller 接收请求
4. FTL查询地址
5. NAND fash read
6. Data return

这条路径能观测什么指标？

### SSD — Random 4KiB Read：可观测指标

**Application 层**
- Read latency：wall time、p50、p99
- Request size：4KiB
- Application throughput：完成的读取字节数 / wall time

**OS / Block Layer**
- Page cache：确认是否命中，避免把缓存读取当作设备读取
- Block IOPS：实际提交并完成的 block requests/s
- Block throughput：MB/s、MiB/s
- Queueing：in-flight I/O、平均队列深度
- Block latency：请求在 guest block 层的排队与完成耗时

**SSD 内部**
- FTL mapping latency、NAND read latency、GC activity
- 普通 Linux VM 通常不能直接观测这些内部指标

**实验限制**
- Application latency 不等于 device latency
- Guest block I/O 不等于 host physical SSD I/O
- 需要区分理论模型、guest 层测量和真实物理设备测量

### SSD — Sequential 256KiB Read

1. Application 发起连续读取请求（假设 page cache miss）
2. Filesystem / OS block layer 处理请求，可能使用 readahead 或合并相邻 I/O
3. SSD controller 接收请求
4. FTL 将逻辑地址映射到物理 NAND 位置
5. NAND 读取数据，controller 返回数据
6. Application 收到结果

**关注指标：** Sequential throughput、IOPS、read latency、block size、queue depth。

**与 Random 4KiB 的区别：** 更大的连续请求可以减少每字节的请求处理开销，更容易利用设备带宽；但 SSD 不需要机械 seek，并且逻辑连续不保证 NAND 物理地址连续。