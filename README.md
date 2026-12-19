# AI Coding Toolkit

这是我给自己做的 **AI Coding 工具包**：把项目规划、重构、清理、审查、项目记忆和性能分析整理成六个可以独立调用的技能。

六个技能各自只有一个标准 `SKILL.md`（YAML `name` / `description` + Markdown 正文），没有脚本、共享提示词、工具白名单或 SDK 依赖。按需调用其中一个即可，无须按顺序使用。技能不授予额外权限。

## 选择入口

| 技能 | 用在什么时候 | 默认动作 |
| --- | --- | --- |
| [`/project-plan`](skills/project-plan/SKILL.md) | 一项功能、迁移或跨模块工作从哪开始？ | 只读给计划、分阶段验收；明确要求才保存计划 |
| [`/safe-refactor`](skills/safe-refactor/SKILL.md) | 如何移动、重命名或拆分，同时保留行为？ | 先列不变量和验证方案；明确要求或用 `apply` 才改 |
| [`/code-cleanup`](skills/code-cleanup/SKILL.md) | 哪些死代码、重复实现或过期配置可清理？ | 先列有证据的候选；明确要求或用 `apply` 才改 |
| [`/change-review`](skills/change-review/SKILL.md) | 当前 diff、指定文件或 PR 是否有实际缺陷？ | 只读审查，不修代码、不发评论 |
| [`/project-memory`](skills/project-memory/SKILL.md) | 有什么知识值得跨会话保留？以前为什么这样设计？ | 默认检索；`save` 才写项目记忆，`audit` 只读 |
| [`/performance-analysis`](skills/performance-analysis/SKILL.md) | 卡在哪里，有没有回归，收益是否大于噪声？ | 优先读已有证据；没有可比的测量，不报提速 |

## 安装与调用

先在本机用有仓库访问权限的 GitHub 账号登录，再拉取工具包：

```sh
gh repo clone Dami-wq-k03/ai-coding-toolkit
cd ai-coding-toolkit
```

**个人安装（示例：项目规划）**：从工具包根目录运行。若同名技能已存在，`mkdir` 会失败并跳过复制，不覆盖旧版本。

```sh
mkdir -p "$HOME/.claude/skills"
mkdir "$HOME/.claude/skills/project-plan" &&
  cp skills/project-plan/SKILL.md "$HOME/.claude/skills/project-plan/SKILL.md"
```

其他技能同样从 `skills/<name>/SKILL.md` 复制到 `~/.claude/skills/<name>/SKILL.md`。只想给某个项目使用时，放到那个项目的 `.claude/skills/<name>/SKILL.md`。其他支持 Agent Skills 的工具按各自的目录约定安装。

在目标项目的 Claude Code 会话中输入命令和任务，例如 `/project-plan 给导入任务增加可重试机制，保持现有 API 兼容`。当前会话若未显示新技能，可以新开会话。

## 使用边界

所有技能都区分已验证、推断和未验证；保留用户已有改动，不默认提交或推送，不自行进行破坏操作。`apply` 只表示在明确范围内做小改动，不是执行高风险操作的授权。项目记忆默认留在项目里，按索引检索；不必全局加载，也不会在其他技能结束后自动写入。

## 设计来源

以下是设计参考，正文为通用流程的独立改写，不依赖上游仓库、脚本或工具。

- **规划和记忆**：[`.learn/skill.md`](https://github.com/zhaochenyang20/Awesome-ML-SYS-Tutorial/blob/f11e8dee54a11b3d382208eabe7633745c1578ff/.learn/skill.md) 与 [规划命令](https://github.com/zhaochenyang20/Awesome-ML-SYS-Tutorial/blob/f11e8dee54a11b3d382208eabe7633745c1578ff/.claude/commands/learn-plan.md) → 按目标定位证据、固定源码版本、规划与知识写入分开；把知识图谱简化为轻量索引加条目。
- **重构和清理**：[mechanical-refactor-verify](https://github.com/sgl-project/sglang/blob/b3f63304b396324e3cd0d93e88776fbc3b3acd1c/.agents/skills/mechanical-refactor-verify/SKILL.md) 与 [code-cleanup](https://github.com/sgl-project/sglang/blob/b3f63304b396324e3cd0d93e88776fbc3b3acd1c/.agents/skills/code-cleanup/SKILL.md) → 区分准备、搬移和收尾，复现并比对，按清理类型要求不同证据。
- **代码审查**：[cookbook-review-pr](https://github.com/sgl-project/sglang/blob/b3f63304b396324e3cd0d93e88776fbc3b3acd1c/.agents/skills/cookbook-review-pr/SKILL.md) 与 [ci-test-audit](https://github.com/sgl-project/sglang/blob/b3f63304b396324e3cd0d93e88776fbc3b3acd1c/.agents/skills/ci-test-audit/SKILL.md) → 核对差异与实际配置，按证据报告，不用测试数量冒充覆盖率。
- **性能分析**：[generate-profile](https://github.com/sgl-project/sglang/blob/b3f63304b396324e3cd0d93e88776fbc3b3acd1c/.agents/skills/generate-profile/SKILL.md) 与 [profiler analysis](https://github.com/sgl-project/sglang/blob/b3f63304b396324e3cd0d93e88776fbc3b3acd1c/.agents/skills/llm-torch-profiler-analysis/SKILL.md) → 先校验工作负载再采样，热点回到源码，并区分直接观测与假设。
