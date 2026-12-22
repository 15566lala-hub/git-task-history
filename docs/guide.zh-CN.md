# Git Task History v0.3 使用指南

[返回首页](../README.zh-CN.md) · [English](guide.md)

## 升级与验证

在需要记录的项目根目录执行。已安装旧版的用户可以保留原有记录。

```sh
skill="$HOME/.agents/skills/git-task-history"
git -C "$skill" pull --ff-only &&
python3 -I -B "$skill/scripts/auto.py" install
```

安装器根据配置目录或命令检测工具，合并用户级 Hooks。Claude Code 还会获得指向同一份 Skill 的个人目录链接。遇到已有的其他同名 Skill、异常 JSON 或符号链接配置，先处理提示再重试。

```sh
auto_history() { python3 -I -B "$HOME/.agents/skills/git-task-history/scripts/auto.py" "$@"; }
auto_history status
```

`configured` 只表示配置匹配。审核各工具的信任提示，重新启动本地会话。让一个工具改一行已跟踪的代码，等这一轮结束，再到另一工具里问「列出最近的 Git Task History 任务」。也可以运行文末的 `gth list` 核对执行者和时间。

| 目标 | 在定义以上快捷命令后运行 |
| --- | --- |
| 添加开发目录及其下所有可信项目 | `auto_history install --trust "$HOME/Developer"` |
| 只配置 Claude Code | `auto_history install --host claude --trust "$PWD"` |
| 只停用 Cursor 自动记录 | `auto_history uninstall --host cursor` |
| 移除所有自动记录 Hooks | `auto_history uninstall` |

`--host` 支持 `codex`、`claude`、`cursor`，可重复。未指定 `--trust` 时安装器默认添加当前 Git 项目。传入目录会追加授权，缩小范围时先卸载对应工具的 Hooks，再按新范围安装。卸载后重启会话，历史仍保留。若要完全移除，请先停用 Hooks，再移除 Skill 文件夹。

## 各工具如何记录

| 本地工具 | 用户配置 | 一次记录的范围 |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/hooks/) | `~/.codex/hooks.json` | 首次命令或补丁至结束或中断。请在设置的 Hooks 或 CLI 的 `/hooks` 审核。 |
| [Claude Code](https://code.claude.com/docs/en/hooks) | `~/.claude/settings.json` | 首次写入、编辑或命令至结束、失败或中断。缺少提示 ID 时按会话匹配。 |
| [Cursor Agent](https://cursor.com/docs/agent/hooks) | `~/.cursor/hooks.json` | 单根工作区中提交提示至 Agent 停止。Tab 补全不单独记录。 |

- 支持自定义 `CODEX_HOME` 和 `CLAUDE_CONFIG_DIR`。授权目录与等待中的轮次保存在 `~/.local/state/git-task-history`。Codex 明确拒绝信任的项目会被跳过。仅在已授权的项目中使用本地命令 Hooks，不覆盖云端代理。
- 在本地直接打开目标项目。当前工作目录和 Git 根目录都必须在授权范围内。若记录缺失，请检查当前分支、工作树、Hook 信任状态、是否启用相关事件以及项目范围。仅用未监听的工具编辑、切换分支、轮次内提交、异常退出或 Hook 超时都可能漏记。
- 每轮按变动的文件名生成标签。默认记录已跟踪文件，以及本轮新建、未忽略且符合类型和名称筛选的常见源码或文档文件，每个新文件最多 1 MiB。名称筛选无法识别文件内的敏感内容。需要处理已有未跟踪文件时请用手动模式。
- 同一工作树的重叠会话、手动记录和历史变更可能使自动归因跳过该轮。未结束的窗口在 12 小时后过期。请避免在 AI 操作期间手动编辑，工具无法准确分辨同一轮中未被观察到的其他写入者。

## 在终端使用

进入**要开发的项目**，在当前终端定义快捷命令。若安装在其他位置，请替换脚本路径。

```sh
gth() { python3 "$HOME/.agents/skills/git-task-history/scripts/history.py" "$@"; }
gth status
gth start "调整重试次数" --actor "Codex"
# 在这里完成本次代码修改
gth finish
gth list
```

在列表中找到 `[task]` 行的任务 ID。对应的 `[start]` 行是这次修改前的状态。使用时把下表中的大写占位符换成实际 ID。

| 想做什么 | 命令 |
| --- | --- |
| 查看每行最后一次修改来源 | `gth blame src/retry.ts` |
| 将一个任务导出到新的补丁文件 | `gth export TASK_ID > retry.patch` |
| 对比两个任务的实现 | `gth compare TASK_A TASK_B` |
| 预览撤销一次任务 | `gth undo TASK_ID` |
| 预览恢复到指定快照 | `gth restore SNAPSHOT_ID` |
| 结束未完成的记录，保留修改并将来源标为未知 | `gth cancel` |

### 应用预览

先看差异，再用预览输出的确认码执行同一条命令，例如 `gth undo TASK_ID --apply PREVIEW_CODE`。计划变化后需要重新预览。若操作涉及已有暂存修改的文件，或发生合并冲突，工具会停止。

**撤销任务**通过三方合并反向应用一次修改，尽量保留后续编辑。**恢复快照**把记录范围内的工作文件恢复到指定状态，可能覆盖之后的改动。两者在写入前都会先保存一份 `[before]` 快照。需要反悔时，用 `gth restore BEFORE_ID` 预览恢复。操作不会移动 HEAD 或暂存文件。完成后请核对结果并运行相关测试。

### 新文件和多方案比较

- 默认记录已跟踪文件的工作区内容。已有的未跟踪文件，在开始时用 `gth start "调整重试次数" --actor "Human" --include src/retry.ts` 纳入。任务中新建的文件可以在结束时用 `gth finish --include src/new.ts` 纳入。多个文件重复使用该选项，路径相对仓库根目录。上次快照中仍存在的文件会继续跟踪。忽略规则排除的未跟踪文件不会加入。
- 比较两种实现时，先记录 A，恢复到 A 的开始快照，再记录 B。若起点不同，工具会分别展示两个补丁。要在其他分支使用导出的补丁，先在目标分支执行 `git apply --check retry.patch`。补丁可能依赖之前的修改。
- 任务历史按本地工作树和分支保存在 `refs/worktree/task-history/`。请在提交或切换分支前结束任务。快照内容保存在 Git 对象库中，移除 Skill 后仍会保留。
- 记录期间的改动都归到声明的执行者名下。请避免多人或多个 AI 同时编辑。无法推断未记录操作的作者。来源未知的行显示 `unknown`，撤销和恢复会单独标记。
- 请使用常规工作树。暂不支持稀疏检出、子模块和未解决的合并冲突。

## 时间线、搜索与按文件撤销

先定义上面的两个快捷命令。把任务 ID、路径和预览码替换为实际值。最后一条撤销命令会应用改动，确认预览后才执行。

```sh
gth timeline --limit 10
gth search --actor Claude --path login --removed retryLimit
gth search --function retry --since 2026-01-01 --until 2026-01-31 --json
gth search --added 'retry = 3'
gth search --code timeout --text login
gth annotate TASK_ID --title "Login retries" --note "Review timeout"
gth undo TASK_ID --path src/login.ts --path src/retry.ts
gth undo TASK_ID --path src/login.ts --path src/retry.ts --apply PREVIEW_CODE
auto_history doctor
```

- 时间线按当前分支从新到旧显示任务，默认最多 20 条，`--limit 0` 显示全部。已撤销的任务仍可搜索，用 `gth list` 核对后续操作。旧快照可直接查询，无需迁移。
- `gth search 登录` 搜索原标签、标题、备注、路径、符号和改动行。各筛选条件同时生效，按不区分大小写的子串匹配。日期为本机时区，包含首尾日。路径、函数、代码和增删行条件须在同一文件命中。行数为整个任务的文本增删量，二进制文件另计。
- 函数名来自常见声明和 Git 差异标题，可能遗漏或误判，需结合补丁确认。摘要按需生成，AI 可在查询时解释意图。标题和备注单独保存在本地 Git 引用中，不改写任务 ID。传空字符串清除对应字段。
- `--path` 只接受项目根目录下的精确文件路径，可重复。重命名要同时选中旧路径和新路径。预览和应用须选择相同文件，冲突时停止。省略路径会撤销整个任务。
- `auto_history doctor` 按工作树和工具显示配置、授权范围、最近事件、上次成功记录与上次跳过原因。诊断从 v0.3 开始累计。未收到事件时无法判断客户端是否已信任。轮次中提交、切换分支或并行编辑可能导致跳过，工具不会擅自回退提交或猜测归属。尚未进入受信任项目的事件不会写入诊断。
