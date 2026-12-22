# Git Task History · v0.3

**简体中文 · [English](README.md)**

**一次安装，Codex、Claude Code 和 Cursor Agent 共用一份本地修改记录。** 在同一个 Git 工作树和分支上，换工具也能查历史、导出补丁或撤销某次修改。

## 先安装一次

在你信任的 Git 项目里打开任一工具，发送这句话。

> 请把 https://github.com/15566lala-hub/git-task-history 安装到 ~/.agents/skills/git-task-history，已有版本先快进更新。在当前项目运行它的 scripts/auto.py install，为检测到的三款工具开启自动记录，并检查配置。

按工具提示审核 Hooks，然后开启新会话。需要 macOS 或 Linux、Python 3.11+、Git 2.43+ 和仓库读取权限。

<details>
<summary>也可以在项目目录用终端安装</summary>

```sh
skill="$HOME/.agents/skills/git-task-history"
mkdir -p "$HOME/.agents/skills" &&
git clone https://github.com/15566lala-hub/git-task-history.git "$skill" &&
python3 -I -B "$skill/scripts/auto.py" install
```

[升级旧版、一次启用多个项目或只设置某个工具](docs/guide.zh-CN.md)

</details>

## 以后照常写代码

1. 在 Claude Code 里说「把重试次数改成三次」。
2. 等这一轮结束，再让 Cursor Agent「修改错误提示文案」。
3. 在 Codex 里说「预览撤销 Claude Code 调整重试次数的那次修改，保留 Cursor 的文案，等我确认」。

## 查找或撤销修改

直接在当前 AI 工具里提问，无需每次修改前点名 Skill。

| 想做什么 | 可以这样说 |
| --- | --- |
| 看时间线 | 列出今天的任务，显示改过的文件、函数和增删行数。 |
| 找代码 | 昨天 Claude 哪次修改删掉了 `src/login.ts` 里的 `retryLimit`？ |
| 只撤销部分文件 | 预览撤销那次任务对 `src/login.ts` 和 `src/retry.ts` 的修改，保留我后来的编辑。 |
| 标记任务 | 把这次任务命名为「登录重试」，备注「等待确认超时时间」。 |
| 排查漏记 | 检查三款工具最近一次成功记录的时间，解释上次为什么跳过。 |

撤销前先核对文件和差异，确认后再应用。遇到漏记时查看当前项目最近一次成功记录的时间，并核对工具里的 Hook 信任设置。

本地会话有文件变化才生成记录。检测到多个工具同时修改同一个工作树时会跳过自动归因。撤销遇到冲突会停止。

[查看记录、使用范围、故障排查与卸载 →](docs/guide.zh-CN.md)
