# Git Task History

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

## 日常怎么用

| 想做什么 | 可以这样说 |
| --- | --- |
| 查看时间线 | 按时间列出今天三款工具完成的任务，带上文件和增删行数。 |
| 查找改动 | 哪次任务删掉了 `src/login.ts` 里的 `retryLimit`？给我看补丁。 |
| 只撤销部分文件 | 预览撤销那次任务对 `src/login.ts` 和 `src/retry.ts` 的修改。 |
| 提取需求 | 把那次任务单独导出为补丁，检查它依赖哪些早先的改动。 |
| 比较方案 | 对比 Claude 和 Codex 的实现，先确认两者是否从同一份快照开始。 |
| 标记任务 | 把这次任务命名为「登录重试」，备注「待确认超时时间」。 |
| 排查漏记 | 检查每个工具上次成功记录的时间，解释为什么有些事件被跳过。 |

三款工具在**同一个 Git 工作树和分支**上共享记录。等上一轮完成后再开始下一轮。并行编辑、任务中途提交或切换分支都可能导致漏记。

撤销前先预览，确认后再应用。能自动合并的后续编辑会保留。遇到冲突或目标文件有暂存修改时，撤销会停止。要回到之前的开发状态，可以先让 AI 预览恢复指定快照。

[查看命令、支持的 Hook 和恢复步骤 →](docs/guide.zh-CN.md)
