# Git Task History

**简体中文** · [English](README.md) · [快速安装](#快速安装) · [使用指南](docs/guide.zh-CN.md) · [v0.6.0](https://github.com/15566lala-hub/git-task-history/releases/tag/v0.6.0) · [MIT 许可证](LICENSE)

**同一个文件改了三次，只想撤销 AI 改的其中一次？**

Git Task History 让不同 AI 编程工具共用一份本地 Git 历史。只要 AI 能读项目说明、在同一工作树里运行 Python 和 Git，就能按任务记录、追溯、撤销和提取改动。代码还没提交也能用。

> 「只撤销 Claude Code 对 `login.py` 里重试次数的修改。保留我写的按钮文案和 Codex 调整的超时时间。先给我看差异。」

![撤销 Claude Code 的改动后，重试次数从 3 恢复到 1，按钮仍显示 Sign in，Codex 设置的 10 秒超时也保留了下来。](assets/undo-by-task.gif)

*15 秒演示根据三平台上的真实 Git 操作绘制，工具事件由测试程序模拟。还可以看[终端演示](assets/selective-undo.gif)，了解如何用命令行撤销任务。*

## 快速安装

支持 Windows、macOS 和 Linux，需要 **Python 3.11+** 和 **Git 2.43+**。记录功能在本地运行，无需额外的 API Key。

**一次安装**。使用 [Skills CLI](https://skills.sh/docs/cli) 需要 Node.js 22.20+。以下命令为当前用户的 Claude Code、Codex 和 Cursor 安装 Skill。保留 `-g`，避免在项目里新增 Skill 文件。想自己选客户端，去掉 `-a claude-code codex cursor -y`。已用 Git 克隆的用户请[按原方式升级](docs/guide.zh-CN.md#升级与验证)。

```sh
npx skills add 15566lala-hub/git-task-history -g -a claude-code codex cursor -y
```

**开启记录**。安装本身不会开启自动记录。在可信的 Git 项目里新开会话，确认当前分支已有至少一次提交，把下面这段话发给 AI。

```text
读取 git-task-history 安装目录中的 SKILL.md，在当前项目运行 scripts/history.py context。
如果支持自动记录，只为当前工具和当前项目开启并检查配置。
否则在本会话里按 Skill 说明代管我的编码任务。告诉我用了哪种方式，是否需要重启。
```

其他 AI 工具也可以直接读取 `~/.agents/skills/git-task-history/SKILL.md`。没有 Node.js 时可用下方的 Git 安装方式。

**通用模式**　AI 在修改前后代你记录快照。工具不识别 Skill 时，直接让它读取安装目录中的 `SKILL.md`。要在新会话中延续，可以把 `scripts/auto.py instructions` 输出的说明加入该工具的常驻规则。记录效果取决于 AI 是否遵循说明。

**自动模式**　内置 Claude Code、Codex、Cursor Agent、DeepSeek Harness（DSH）和 ZCode 适配。审核 Hook 或插件后重启对应工具，支持的编辑会自动记录。其他工具也可以[接入通用事件接口](docs/guide.zh-CN.md)。

<details>
<summary>用 Git 安装（无需 Node.js）</summary>

以下命令会为检测到的工具启用自动记录。只用通用模式时，完成克隆即可，跳过最后一条安装命令。

在要记录的项目目录中执行。macOS 和 Linux 使用以下命令。

```sh
skill="$HOME/.agents/skills/git-task-history"
mkdir -p "$HOME/.agents/skills" &&
git clone https://github.com/15566lala-hub/git-task-history.git "$skill" &&
python3 -I -B "$skill/scripts/auto.py" install
```

Windows 使用 PowerShell。确保工具能从 PATH 找到 `python.exe` 和 Git。

```powershell
$skill = Join-Path $HOME '.agents/skills/git-task-history'
git clone https://github.com/15566lala-hub/git-task-history.git $skill
if ($LASTEXITCODE -eq 0) { python.exe -I -B -X utf8 "$skill/scripts/auto.py" install }
```

[升级、配置多个项目或卸载](docs/guide.zh-CN.md)

</details>

## 第一次试用

1. 在示例项目里告诉 AI「用 Git Task History 记录这次任务，只改一个已跟踪文件中的一行注释，先不要提交。」
2. 等这一轮结束后，在下一轮，发送下面这句话。

   > 列出 Git Task History 最近一次记录的任务、执行工具和具体改动。预览撤销这次修改，先不要改文件。

3. 检查预览是否只撤销了刚才那行注释。确认无误后，再让 AI 应用。任务编号和预览码由 AI 处理。

**没看到记录？** 通用模式先让 AI 检查 `scripts/history.py context`，确认任务是否已结束。自动模式让 AI 在当前项目里运行已安装 Skill 的 `scripts/auto.py doctor`，检查最近一次成功记录、项目范围和 Hook 权限。[查看排查步骤](docs/guide.zh-CN.md)

## 四个常用场景

| 想做什么 | 可以直接这样说 |
| --- | --- |
| 追溯一行代码 | 「哪个任务删掉了 `retryLimit`？给我看补丁，说明能否确定是谁改的。」 |
| 单独提取需求 | 「找出这几天登录重试相关的任务，检查依赖。预览从 `main` 提取到新分支的结果，排除顺手改的文案。」 |
| 撤销整个需求 | 「预览撤销登录重试的全部任务，保留我后来改的代码。告诉我之后怎么恢复。」 |
| 定位回归 | 「根据这段调用栈找出可疑任务，列出证据，建议一个能缩小范围的测试。」 |

## 使用时需要知道

- 不同工具在**同一个 Git 工作树和分支**上共享记录。只能追溯已经记录的任务。编辑证据缺失时会标为 **Unverified**，证据冲突时会标为 **Mixed**。
- 撤销会保留能自动合并的后续修改。遇到冲突，或目标文件有暂存修改时，操作会停止。已有提交保持不变。
- 需求分组由你确认。即使补丁能顺利应用，也可能缺少其他依赖。排查 Bug 时，可以用你信任的项目测试验证候选任务。

[完整命令、恢复与卸载](docs/guide.zh-CN.md) · [反馈问题或建议](https://github.com/15566lala-hub/git-task-history/issues/new/choose)
