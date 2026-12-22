# Git Task History

**[简体中文](README.zh-CN.md) · English**

**One install, one local history for Codex, Claude Code and Cursor Agent.** Switch tools on the same Git worktree and branch to inspect edits, export a patch or undo an earlier task.

## Set up once

Open a trusted Git project in any supported agent and send this request.

> Install https://github.com/15566lala-hub/git-task-history in ~/.agents/skills/git-task-history. If already installed, update it by fast-forward only. From this project, run its scripts/auto.py install for all detected hosts and check the configuration.

Review any hook prompts and start new sessions. Requires macOS or Linux, Python 3.11+, Git 2.43+ and read access to this repository.

<details>
<summary>Or install from a terminal in your project</summary>

```sh
skill="$HOME/.agents/skills/git-task-history"
mkdir -p "$HOME/.agents/skills" &&
git clone https://github.com/15566lala-hub/git-task-history.git "$skill" &&
python3 -I -B "$skill/scripts/auto.py" install
```

[Upgrade, enable multiple projects or configure a single host](docs/guide.md)

</details>

## Work as usual

1. Ask Claude Code to “Change the retry limit to three.”
2. After that turn finishes, ask Cursor Agent to “Improve the error message.”
3. In Codex, ask “Preview undoing Claude Code’s retry change. Keep Cursor’s wording and wait for my confirmation.”

You can also ask “Which task touched this line?” or “Export the last edit as a patch.” No need to invoke the Skill before each change.

Only local turns with file changes produce records. Detected overlapping edits in one worktree skip automatic attribution. Undo stops on a merge conflict.

[Check captures, troubleshoot or uninstall →](docs/guide.md)
