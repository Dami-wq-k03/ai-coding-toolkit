# 性能工具选择参考

按「指标 → 现有证据 → 最轻的可信工具」选择，只读相关小节。工具不是必装依赖。先查看项目文档和已安装版本；下面的工具只用于本地可信环境，或用于读取现有脱敏产物。不要默认安装工具、连接生产/共享端点、附加进程或上传剖析数据。

## 本机与系统层

| 症状 | 已有工具可选 | 主要盲区 |
| --- | --- | --- |
| 先看整体耗时或资源 | 项目基准、`time`、本地进程监视器；区分 wall time、用户态和系统态 CPU | 一次运行不能定性；进程退出时间不代表服务端尾延迟 |
| Linux CPU 热点与等待 | 已可用的 `perf` 采样（只启动本次本地命令）、`pidstat` 或已有 trace | 权限、采样频率、符号信息影响结果；CPU profile 通常不解释阻塞等待 |
| macOS 应用热点 | Instruments 的 Time Profiler、Allocations；优先离线读已有 trace | CPU 与 I/O 要用匹配的视图；采集本身会扰动延迟 |
| Windows 系统活动 | Windows Performance Recorder/Analyzer 的已有 ETW trace | 系统级采集可能需要额外权限且包含敏感元数据 |

## 运行时与数据层

| 项目 | 先选什么 | 对照时核对 |
| --- | --- | --- |
| Python | `cProfile` 看调用层级；`tracemalloc` 看 Python 分配；项目微基准看可重复差异 | `tracemalloc` 不等于总 RSS；CPU 时间表不直接等于 I/O 等待 |
| JS / TypeScript | 浏览器 DevTools 性能面板看长任务；Node 本地 CPU profile 看服务端热点 | 区分构建模式、JIT/GC 预热与开发模式；火焰图不能替代端到端时间 |
| JVM | 本地启动时录制 JFR 或分析现有 JFR；JMH 比较独立代码路径 | 核对 JVM、预热、分叉进程与 GC；不要用一次冷启动推导稳定态 |
| Go | `go test -bench` 和本地 `pprof` 产物；按症状选 CPU、分配、阻塞或锁 | `alloc_space` 是累计分配，`inuse_space` 是保留量；两者不能互换 |
| Rust / C / C++ | 项目基准与操作系统采样器；带符号的可比发布构建 | 比较相同优化级别和构建选项，注意编译器移除无用测试计算 |
| .NET | BenchmarkDotNet 或已有 `dotnet-trace`；用计数器先区分 GC 和线程池等待 | 核对相同运行时、预热和工作负载，不将采样百分比直接写成毫秒 |
| 数据库 | 已有慢查询统计和计划；本地脱敏副本的 `EXPLAIN` | `EXPLAIN ANALYZE` 会执行语句（包括写入），不能当只读；缓存、索引、数据分布必须可比 |

先用无 profiler 的基准衡量收益，再用 profiler 解释原因。如果环境不足，报告缺少哪种证据及下一步最小实验，不补造数值。
