# 复现机械重构

此工具只证明：一份可审阅的配方在**给定范围和快照**内，能从基线重建目标的文件路径与字节。它不证明可观察行为等价，也不评判配方本身是否真是机械改动。不要用目标实现倒灌配方，或只取迁移的一小部分后宣称整个改动已证明。

## 工作流

1. **冻结范围与快照。** 建立两个隔离的目录，按相同的项目相对路径保存受影响文件和必要的对照文件；记录包含的范围、排除项、基线提交或快照身份，以及目标状态。提交不是前提：编辑前保留基线，编辑后复制当前范围；已有已提交基线可用可信的只读 Git 命令取得。脚本会比较这两个目录内的全部文件；未包含的路径不在证明范围。仅选入真实文件，不包含 `.git`、符号链接、依赖或敏感数据。
2. **从基线写配方。** 用原本存在的精确块、目标路径及必要的引用替换，按顺序记录操作。别把整个目标文件写作替换。引用替换需人工核对是否只改接线；配方不足以表达的格式化、语法改写、权限变更等列为未覆盖。复杂格式化可使用另行审阅的本地复现步骤，记录格式化工具版本及命令，不自动执行配方外代码。
3. **重跑并独立校验。** 保持输入快照不变，交付脚本路径、配方、复跑命令与实际退出码；不自动发布任何文件。另跑受影响的行为验证，包括真实导入、公开契约与测试；即使机械验证通过也不能省略。

## 配方与命令

需要 Python 3.8+，仅使用标准库。不执行被测源码或任何配方中的命令；不写入输入目录。UTF-8 JSON 中路径使用相对于快照根的 `/` 路径；文本按 UTF-8 精确编码，保留换行，不做格式化。

```json
{
  "version": 1,
  "operations": [
    {"op":"move-file","from":"src/legacy.py","to":"src/core.py"},
    {"op":"move-block","from":"src/handlers.py","to":"src/parsers.py","text":"def parse(value):\n    return value.strip()\n"},
    {"op":"replace-reference","path":"src/app.py","old":"from handlers import parse","new":"from parsers import parse"}
  ]
}
```

- `move-file`：目标必须不存在。移动在内存中模拟，不在磁盘删除或重命名文件。
- `move-block`：源文件中的 `text` 必须恰好出现一次，目标与源不同。默认追加到目标（不存在则创建在内存中）；可选 `before` 在目标中唯一锚点前插入。源文件保留，即使迁出后为空。
- `replace-reference`：`old` 和 `new` 只支持不同的非空单行文本，`old` 必须恰好出现一次；它不是语法解析器，不会判断这条替换是否只是改引用。

以下命令从工具包仓库根运行。安装后请使用技能实际位置下的 `scripts/verify_relocation.py`，例如 `~/.claude/skills/safe-refactor/scripts/verify_relocation.py`。

```sh
python3 -I skills/safe-refactor/scripts/verify_relocation.py \
  --base /path/to/before --target /path/to/after --recipe /path/to/recipe.json
```

| 退出码 | 结果 | 如何解读 |
| --- | --- | --- |
| `0` | `PASS` | 配方复现的路径与字节一致；不比较模式位、空目录和范围外文件。 |
| `1` | `RESIDUAL` | 有预计外文件、文件缺失或内容差异。逐项说明，不把它们归在已证明的机械改动里。 |
| `2` | `UNSUPPORTED` | 输入无法读取、配方无效或操作不能无歧义应用。报告原因，不当作通过或行为回归。 |
