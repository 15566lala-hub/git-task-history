# Git Task History · v0.4

**简体中文** · [English](README.md) · [快速安装](#快速安装) · [使用指南](docs/guide.zh-CN.md) · [MIT 许可证](LICENSE)

**只撤销 AI 的某一次修改，保留后来写的代码。**

Git Task History 是一款基于 Git 的本地 Skill，让 **Claude Code、Codex 和 Cursor Agent** 共用一份任务历史。即使还没提交代码，也能查到某次修改，单独撤销它。

> 「把 Claude 在 `login.py` 里改的重试次数撤销。保留 Cursor 改的错误提示、我写的按钮文案和 Codex 调整的超时时间。先给我看差异。」

![按任务撤销演示。重试次数从 3 恢复到 1，错误提示、按钮文案和超时时间保持不变。](assets/selective-undo.gif)

*这段 15 秒动画展示了模拟 Agent 事件下的真实 Git 撤销结果。日常可以直接向 AI 工具提问，也可以用动画里的 [gth 终端快捷命令](docs/guide.zh-CN.md)。*

## 快速安装

在你信任的 Git 项目里打开 AI 编程工具，发送一次这句话。

> 请把 https://github.com/15566lala-hub/git-task-history 安装到 ~/.agents/skills/git-task-history，已有版本先快进更新。在当前项目运行它的 scripts/auto.py install，为检测到的工具开启自动记录，并检查配置。

在各工具里审核 Hook 提示，然后开启新会话。让 AI 对一个已跟踪的文件做个小改动。**等这轮结束后**，再问「列出最近一次记录的任务，给我看修改前后的差异」。

支持 macOS 和 Linux，需要 Python 3.11+、Git 2.43+。记录功能在本地运行，无需额外的 API Key。

<details>
<summary>也可以在终端安装</summary>

在需要记录的项目目录中执行。

```sh
skill="$HOME/.agents/skills/git-task-history"
mkdir -p "$HOME/.agents/skills" &&
git clone https://github.com/15566lala-hub/git-task-history.git "$skill" &&
python3 -I -B "$skill/scripts/auto.py" install
```

[升级、配置多个项目或卸载](docs/guide.zh-CN.md)

</details>

**从 v0.3 升级时**，请更新 Skill，在项目中重新运行 `scripts/auto.py install`，审核新增的编辑 Hook，再开启新会话。旧记录可以继续查询。

## 日常怎么用

| 想做什么 | 可以这样说 |
| --- | --- |
| 查看时间线 | 按时间列出今天三款工具完成的任务，带上文件和增删行数。 |
| 查找改动 | 哪次任务删掉了 `src/login.ts` 里的 `retryLimit`？给我看补丁。 |
| 只撤销部分文件 | 预览撤销那次任务对 `src/login.ts` 和 `src/retry.ts` 的修改。 |
| 查提交 | 哪些任务改过提交 `abc1234` 涉及的文件？ |
| 撤销后重做 | 先预览重做上次撤销的那几个文件，保留后续修改。 |
| 异常恢复 | 看看上次中断后有哪些改动，先预览保存记录，不改工作文件。 |
| 核对来源 | 把有编辑证据的修改和来源不确定的改动分开列出。 |
| 提取需求 | 把那次任务单独导出为补丁，检查它依赖哪些早先的改动。 |
| 比较方案 | 对比 Claude 和 Codex 的实现，先确认两者是否从同一份快照开始。 |
| 标记任务 | 把这次任务命名为「登录重试」，备注「待确认超时时间」。 |
| 排查漏记 | 检查每个工具上次成功记录的时间，解释为什么有些事件被跳过。 |

## 多个工具同时工作时

三款工具在**同一个 Git 工作树和分支**上共享记录。并行任务会等最后一轮结束后一起核对。工具报告的编辑能与文件内容对应时，会按任务拆分，同一文件连续发生的改动也可以分开记录。证据冲突时标为 **Mixed**（混合来源）。缺少对应编辑事件的改动，包括终端命令或可能的手工编辑，会标为 **Unverified**（待确认）。认领前请先核对补丁。

自动记录可以关联同一分支上的普通提交。撤销和重做只改工作文件，保留提交历史。异常退出后，先停止所有写入，再查看未完成的记录，选择保存、恢复或关闭。

撤销和重做前先预览，确认后再应用。能自动合并的后续编辑会保留。遇到冲突或目标文件有暂存修改时，撤销会停止。要回到之前的开发状态，可以先让 AI 预览恢复指定快照。

[查看命令、支持的 Hook 和恢复步骤 →](docs/guide.zh-CN.md)
