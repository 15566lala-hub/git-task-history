# Git Task History

**English** · [简体中文](README.zh-CN.md) · [Quick start](#quick-start) · [Usage guide](docs/guide.md) · [MIT](LICENSE)

**Undo one AI task. Keep your later edits.**

Git Task History is a local Git skill for **Claude Code, Codex and Cursor Agent**. It records changes by task, so you can find and undo an earlier edit even before you commit.

> “Undo Claude’s retry change in `login.py`. Keep Cursor’s error message, my button label and Codex’s timeout. Show me the diff first.”

![Selective undo in login.py. The retry limit returns from 3 to 1 while the error message, button label and timeout stay unchanged.](assets/selective-undo.gif)

*15-second walkthrough of a real Git undo using simulated agent events. Use your agent or the [gth terminal shortcut](docs/guide.md) shown here.*

## Quick start

Open a trusted Git project in your agent and send this once.

> Install https://github.com/15566lala-hub/git-task-history in ~/.agents/skills/git-task-history, or fast-forward the existing installation. From this project, run its scripts/auto.py install for detected tools and check the configuration.

Review the hook prompts in each tool, then start a new session. Ask for a small edit to a tracked file. **After the turn finishes**, ask “Show my latest recorded task and its diff.”

Requires macOS or Linux, Python 3.11+ and Git 2.43+. The recording tools run locally without an extra API key.

<details>
<summary>Install from a terminal instead</summary>

Run from the project you want to record.

```sh
skill="$HOME/.agents/skills/git-task-history"
mkdir -p "$HOME/.agents/skills" &&
git clone https://github.com/15566lala-hub/git-task-history.git "$skill" &&
python3 -I -B "$skill/scripts/auto.py" install
```

[Upgrade, configure more projects or uninstall](docs/guide.md)

</details>

## What to ask

| Goal | Example request |
| --- | --- |
| See a timeline | Show today’s tasks across all three tools, with files and line counts. |
| Trace a change | Which task removed `retryLimit` from `src/login.ts`? Show the patch. |
| Undo selected files | Preview undoing only `src/login.ts` and `src/retry.ts` from that task. |
| Reuse a change | Export that task as a patch and check what it depends on. |
| Compare approaches | Compare the Claude and Codex implementations and check whether they started from the same snapshot. |
| Label a task | Name this task “Login retries” and add a note to review the timeout. |
| Diagnose a gap | Check the last successful capture for each tool and explain any skipped events. |

History is shared on the **same Git worktree and branch**. Let one task finish before starting the next. Overlapping sessions, a commit or a branch switch during a task can prevent recording.

Undo shows a preview before applying changes. It keeps later edits that merge cleanly and stops on conflicts or staged changes to affected files. To recover an earlier state, ask to preview a snapshot restore.

[See commands, supported hooks and recovery steps →](docs/guide.md)
