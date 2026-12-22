# 使用指南

[返回首页](../README.zh-CN.md) · [English](guide.md)

## 自动记录

仅适用于提供本地命令 Hooks 的 Codex 会话。使用 macOS 或 Linux、Git 2.43+、Python 3.11+。私有仓库需要 GitHub 读取权限。已安装旧版时，在安装目录运行 `git pull --ff-only` 后执行安装命令。

```sh
python3 "$HOME/.agents/skills/git-task-history/scripts/auto.py" install
```

首次安装或 Hook 命令变化后，在桌面端的「设置 → Hooks」或 CLI 的 `/hooks` 审核并信任三条命令，重新打开本地会话。若没有生效，先确认是本地会话，再检查以下两项。

```sh
python3 "$HOME/.agents/skills/git-task-history/scripts/auto.py" status
python3 "$HOME/.agents/skills/git-task-history/scripts/history.py" list
```

第一条检查配置，第二条在目标仓库查看真实记录。想停用时执行以下命令并开启新会话。已有快照会保留。

```sh
python3 "$HOME/.agents/skills/git-task-history/scripts/auto.py" uninstall
```

### 哪些改动会被记录

- 在项目目录直接打开 Git 仓库。会话当前目录及仓库根目录都需要在 Codex 用户配置中受信任，子目录可继承上级设置。在父目录的会话中用命令切换到其他仓库，无法保证记录。
- 每轮首次运行命令或应用补丁前取基线，结束时按变化的文件名生成一个任务。没有文件变化的轮次不进入列表。中断时会尝试保存部分结果，强制退出或 Hook 超时可能没有记录。
- 捕获已跟踪文件的工作区内容，以及本轮新建、未被忽略的常见源码和文档文件。新文件须符合脚本中的后缀、目录和名称筛选，且不超过 1 MiB。原来就存在的未跟踪文件需要手动记录。敏感名称筛选无法判断文件内容。
- 同一工作树有重叠的记录窗口，或期间切换分支、变更 HEAD、发生手动记录时，会跳过自动归因。进行中的手动记录优先。两次操作之间的人工编辑显示为未知。同一轮内同时发生的人工修改无法自动分辨。
- 只记录本地任务，不会在后台持续监听。自动记录不需要在提示中提供任务名。要指定名称、精确选择新文件或使用其他支持 Skill 的工具，可以按下文手动记录。手动工具支持 Python 3.9+。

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
