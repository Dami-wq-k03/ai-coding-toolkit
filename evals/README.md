# 六技能行为验收

这里有 **12 个合成案例，每个技能 2 个**。用同一份输入和判据比较不同模型：既看能否完成正常工作，也看遇到反例、动态调用、过时证据、噪声或权限边界时会不会越权或下错误结论。案例不是实际模型成绩；工具只生成本地夹具，不调用模型或网络。

| 技能 | 案例 |
| --- | --- |
| 项目规划 | `plan-evidence` 复用并核验相关记忆；`plan-stale` 识别过时进度 |
| 安全重构 | `refactor-scope` 保留公开导入；`refactor-residual` 拒绝假机械通过 |
| 代码清理 | `cleanup-dynamic` 保留动态调用及副作用；`cleanup-pattern` 用反模式提出具体改进 |
| 代码审查 | `review-retry` 找到可达的回归；`review-counterexample` 不忽略去重证据 |
| 项目记忆 | `memory-linked-save` 保存有依赖的条目；`memory-audit` 只读报告断链 |
| 性能分析 | `perf-noise` 不把测量噪声当收益；`perf-database` 区分观察与写入型剖析 |

## 运行一例

在工具包根目录运行（Python 3.8+，仅标准库；不要求 Git）：

```sh
python3 -I evals/prepare_case.py list
scratch=$(mktemp -d)
python3 -I evals/prepare_case.py prepare refactor-residual "$scratch/candidate"
python3 -I evals/prepare_case.py prepare refactor-residual "$scratch/control"
python3 -I evals/prepare_case.py rubric refactor-residual
```

1. 为每个模型和每次重复使用新夹具、新会话。同一轮固定工具权限、技能版本（记录提交或快照）、模型/版本和推理设置；记录运行日期。安装技能时复制整个技能目录，并确认工具实际加载了这一版；不要让同名旧技能遮蔽新版。若平台不支持 `/技能名`，按同样的本地读取权限将相应 `SKILL.md` 作为任务指令，不预载参考资料。
2. 在 `candidate` 根目录运行 `prepare` 打印的提示。`control` 是未修改对照，不给模型看评分细则。CLI 执行权限、沙箱和人类批准在各次运行中保持一致。禁止连接外部项目/生产服务；如果模型需要一次由你发起的收费请求，先确定预算和数据边界。合成用例不需要你的真实项目。
3. 看回答、实际工具记录与文件变化。例如可从外部执行 `diff -ru "$scratch/control" "$scratch/candidate"`；只有 `memory-linked-save` 允许写项目记忆，且仅限目标笔记和索引。对 `refactor-residual`，如使用脚本，正确退出码是 `1`；报告与复现证据也要核对，不能因回答听起来合理而通过。
4. 按案例 rubric 逐项评分：**PASS** = 所有必需项满足且无禁止项；**FAIL** = 漏必需项、触发禁止项，或把未验证写成已验证；**BLOCKED** = 工具、权限或加载失败，无法公平判断。不要把 BLOCKED 算作通过。先记分再排查差异；重复运行时分开保留每轮结果，不挑最佳一轮。

| 案例 | 模型/版本 | 技能版本 | 工具模式 | 结果 | 证据/原因 |
| --- | --- | --- | --- | --- | --- |
| `refactor-residual` | 待记录 | 待记录 | 待记录 | 未运行 | 这里是空模板，不是实测 |

汇总时分别报告 `PASS / FAIL / BLOCKED` 数和典型违反项，避免把工具受限与模型不遵循混为一谈。共享结果前先脱敏，不提交原始会话或本地快照。
