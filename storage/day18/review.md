5.1 Knowledge Check（15 min）
请尽量不参考前面的内容，用自己的语言回答。

Q1. 为什么 ext4 有 Journaling，数据库仍然需要自己的 WAL？
crash recovery作用对象不同。保护的是不同层级的一致性。数据库可能有transaction更多复杂的操作，为保证原子性，在发生崩溃时候，WAL可以进行修复，而不仅仅依靠文件系统的Journaling。

Q2. 如果我们这样更新文件：
write_temp_file()
fsync_temp_file()
rename_temp_to_target()
return_success()



这个实现保证了什么？还缺少什么？
保证更新目标文件时候，不损坏原始文件。还缺少确保更新文件名的持久性。

Q3. Reader 已经打开 manifest.json，此时 writer 通过 os.replace() 完成替换。Reader 继续通过原来的 file descriptor 读取，会得到 V1 还是 V2？为什么？
会得到V1。因为writer会创造新的文件，原来的文件不受影响，V1文件还在原来的地址。Reader 打开文件后，通过 File Descriptor 引用内核中的文件对象。

Q4. 如果 directory fsync 报错，但是 rename 已经成功，能否直接重试整个 publication？可能存在什么风险？
如果直接重试，可能导致重复发布、覆盖其他 Writer 的更新，或者让版本状态变得更加混乱。

Q5. 两个实验中，带 fsync 和不带 fsync 的 writer 都被 kill -9 终止，之后文件均能正确读取。为什么不能由此得出 fsync 没有必要的结论？
因为 Process Crash 不等于 System Crash。杀死应用进程之后，操作系统仍然可能保留这些数据，并在之后将它们写入存储设备。

5.2 Guided EM Exercise（10 min）
今天继续使用我们贯穿六个项目的 FRS-01 案例。

Scenario：Financial Research Dataset Publication

每天 Research Platform 都会生成一份新的市场历史数据集，500 个 research workers 可能同时读取数据。

假设：
Requirement	Value
Dataset size	20 GiB
Files per dataset	100
Publication frequency	每小时一次
Manifest size	64 KiB
Publication p99 SLO	100 ms
Correctness	一个 job 不允许混用 V1/V2 数据
Durability	已确认发布的版本在约定系统故障后可恢复

注意：以上都是教学假设，100 ms SLO 专指数据文件准备完成后的 manifest publication，不包含生成 20 GiB 数据的时间。

工程师提出三个方案。
Option A — In-place Dataset Update

逐个覆盖现有的 100 个数据文件，然后直接覆盖 manifest。
实现简单，但需要考虑读者可能遇到什么状态。

Option B — Immutable Dataset + Atomic Manifest

生成新的、不可变的版本文件，验证内容与 checksum，确保文件和必要目录项满足持久化要求，最后原子替换 manifest 并完成目录同步。
额外空间和旧版本生命周期管理。

Option C — Transactional Metadata Service

将数据版本的发布交给支持事务的 metadata service，并定义并发发布、版本冲突和恢复协议。
更丰富的协调能力，同时增加服务依赖及运维成本。

如何思考这三个方案？
作为 EM，你需要先理解 workload，再选择技术，而不是看到 Transaction 就直接认为 Option C 一定更好。

例如，Option B 可以让 reader 先读取一次 manifest，将整个 research job 固定在同一个 dataset version 上。但是前提是：

数据文件已经完整生成，manifest 引用正确的不可变文件，而且旧版本在仍有 reader 使用时不能被删除。

如果同时有多个 writer 发布不同版本，仅靠 atomic rename 并不能解决 lost update 问题。
Metric	对决策的意义
Mixed-version reads	验证最关键的业务正确性
Publication p99	是否满足 100 ms SLO
Recovery correctness	已 ACK 的版本能否恢复
Temporary storage overhead	新旧 dataset 共存的成本
Concurrent writer conflicts	是否需要额外协调机制

请回答下面三道 EM 问题，每道 1–3 句话即可：
1. 如果只有一个 publisher，你会选择 A、B 还是 C？为什么？首先排除A， 因为A不能满足一个 job 不允许混用 V1/V2 数据。如果B和C都能满足SLO，对比B的额外空间和C的服务依赖，延迟成本和运维成本。由于只哟一个publisher,大概率B会很实用，因为不需要太多的协调能力。
2. 如果 Option B 已经实现 atomic rename，为什么还不能直接认为 100 个文件组成的 dataset 已经具备 transactional consistency？rename之后还得保证更新目录等其他信息。如果同时有多个 writer 发布不同版本，仅靠 atomic rename 并不能解决 lost update 问题。单个文件的Atomicity并不代表dataset的Atomicity

不是让 100 个文件同时完成 rename，而是让 100 个不可变文件通过同一个 Manifest 一次性发布，并要求 Reader 在整个 Job 中固定使用同一个 Manifest Version。

3. 如果未来增加到 10 个 publisher 同时发布，你会继续使用 Option B，还是需要引入新的协调机制？你会先验证什么？需要协调conflict问题，引入支持transation，保证原子性。
这里的 Option B 和你以前接触过的 Iceberg snapshot publication 有一定的思想关联：准备不可变的数据，通过元数据提交发布新版本。但这只是设计思想上的类比，不能把本地文件 rename 的保证直接推广到 Iceberg Catalog 或 GCS/S3 的 object API。我们需要验证B和C的延迟成本P99，运维成本，和事务并发处理能力。


在决定技术方案之前，我会先了解以下 workload 特征：
需要了解的问题	为什么重要
10 个 Publisher 是否更新同一个 Dataset？	不同 Dataset 可能完全不冲突
是否允许 Last Writer Wins？	决定覆盖更新是否属于正确性问题
每个版本是否依赖之前的版本？	决定是否存在 Lost Update
是否需要跨多个 Dataset 原子提交？	决定事务机制的复杂度
Publisher 实际冲突频率是多少？	决定协调成本是否值得


我们至少有三个选择。
方案	适用场景	Trade-off
Single Committer / Lock	发布频率低，允许串行提交	简单，但存在等待和协调者故障问题
Compare-and-Swap (CAS)	单个 Manifest，支持条件更新	乐观并发，冲突时需要重试或重新计算
Transactional Metadata Service	多对象事务、复杂并发规则	更丰富的保证，但增加系统复杂度