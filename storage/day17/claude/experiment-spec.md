假设	验证指标
H1：Buffered ACK 通常最快	ACK throughput、ACK p99
H2：Per-record fsync 通常吞吐最低	Throughput、fsync count、wall time
H3：Batch fsync 能提高 durable write throughput	B/C 吞吐比例
H4：Batch 内先到的 record 可能等待更长	Record-level ACK latency
H5：Buffered write 的快速完成可能将部分成本推迟	Final drain time