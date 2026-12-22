# Git Task History

**简体中文 · [English](README.md)**

单独撤销一次 AI 修改，保留之后的工作。每次编辑前记录任务，就能按行查看来源、提取补丁、对比方案，或恢复到某次快照。任务记录不会出现在当前分支的提交历史中。

> 例如，AI 改了重试逻辑，你随后在同一文件里改了错误提示。对重试任务执行 `undo`，可以预览只撤销重试逻辑的结果。如果两次修改无法自动合并，工具会在写入文件前停止。

## 安装

需要 Git 2.43+ 和 Python 3.9+。在可信的本地项目中使用，仓库应已有首次提交并处于具名分支上。Python 工具只使用标准库。

把仓库克隆到你的 AI 工具读取的 Skill 目录。如果工具使用 `~/.agents/skills`，在 macOS 或 Linux 终端执行以下命令。

```sh
mkdir -p "$HOME/.agents/skills"
git clone https://github.com/15566lala-hub/git-task-history.git "$HOME/.agents/skills/git-task-history"
```

其他工具可以替换安装路径，或导入包含 [SKILL.md](SKILL.md) 的整个文件夹。安装后重新加载 Skill 或开启新会话。也可以直接在终端使用，无需连接 AI。

## 直接对 AI 说

> 用 git-task-history 记录接下来的修改，任务叫“调整重试次数”，执行者为 Codex。把重试次数改为三次，完成后告诉我任务 ID 并展示补丁，保留我的暂存区。

> 查看 src/retry.ts 每一行最后由哪个任务修改。预览撤销“调整重试次数”，保留我后来的改动，等我确认后再执行。

每组 `start` 和 `finish` 对应一次可撤销的操作。不同执行者接手，或希望分别撤销两次修改时，请分开记录。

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
- 记录期间的改动都归到声明的执行者名下。请避免多人或多个 AI 同时编辑。工具不在后台监听，无法推断未记录操作的作者。来源未知的行显示 `unknown`，撤销和恢复会单独标记。
- 请使用常规工作树。暂不支持稀疏检出、子模块和未解决的合并冲突。
