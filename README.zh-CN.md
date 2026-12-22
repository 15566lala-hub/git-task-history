# Git Task History

**简体中文 · [English](README.md)**

**照常让 Codex 写代码，想撤销时直接说。** 每轮有改动的对话会在本地留下任务记录，无需每次调用 Skill。

## 安装一次

在 macOS 或 Linux 上使用本地 Codex，需要 Git 2.43+ 和 Python 3.11+。可以直接对 Codex 这样说。

> 请从 https://github.com/15566lala-hub/git-task-history 安装这个 Skill，并用它的 `scripts/auto.py install` 为受信任的 Git 项目开启自动记录。如果已安装，先更新。

<details>
<summary>也可以自己在终端安装</summary>

```sh
git clone https://github.com/15566lala-hub/git-task-history.git "$HOME/.agents/skills/git-task-history" &&
python3 "$HOME/.agents/skills/git-task-history/scripts/auto.py" install
```

</details>

打开 Codex **设置 → Hooks**（终端版输入 `/hooks`），审核并信任三条 Git Task History 命令。然后在受信任的 Git 项目里开启新会话。

## 以后直接说

> 把重试次数改成三次。

完成后，可以继续用下面这些说法。

- “刚才改了哪些文件？”
- “这行代码是哪次任务改的？”
- “只撤销调整重试次数那次，保留我后来改的文案。先给我看差异。”
- “把那次修改单独导出成补丁。”

撤销和恢复默认先预览。没有改动的对话不会生成任务。请避免在同一轮里同时手改代码。

[已安装旧版、查看记录、停用自动记录或使用其他 AI 工具 →](docs/guide.zh-CN.md)
