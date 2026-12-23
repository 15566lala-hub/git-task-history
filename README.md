# Git Task History

**English** · [简体中文](README.zh-CN.md) · [Quick start](#quick-start) · [Guide](docs/guide.md) · [MIT](LICENSE)

**Undo one AI task, even when later edits are in the same file.**

A local Git skill for **Claude Code, Codex and Cursor Agent**. It automatically records edits by task, so you can ask your agent to undo a change before you commit.

> “In `login.py`, undo Claude’s retry change. Keep Cursor’s error message, my button label and Codex’s timeout. Show me the diff first.”

![Selective undo in login.py. The retry limit returns from 3 to 1 while the error message, button label and timeout stay unchanged.](assets/selective-undo.gif)

*In this 15-second demo, the retry limit goes from 3 back to 1. The other three edits stay in place. It uses real Git operations, simulated agent events and the [gth shortcut](docs/guide.md).*

## Quick start

You need **Python 3.11+** and **Git 2.43+** on Windows, macOS or Linux. Recording runs locally without an extra API key.

Open a trusted project with at least one commit on a named branch. Send this to your coding agent once.

```text
Install https://github.com/15566lala-hub/git-task-history in ~/.agents/skills/git-task-history.
If already installed, update by fast-forward only.
From this project, run the Skill’s scripts/auto.py install for detected tools, then scripts/auto.py status.
Tell me which tools are configured and what permissions I need to review.
```

Review the hook prompts in each tool and start a new session. You can keep using your usual coding prompts. Hooks record supported edits without a manual Skill call each turn.

<details>
<summary>Install from a terminal instead</summary>

In the project you want to record, run the following on macOS or Linux.

```sh
skill="$HOME/.agents/skills/git-task-history"
mkdir -p "$HOME/.agents/skills" &&
git clone https://github.com/15566lala-hub/git-task-history.git "$skill" &&
python3 -I -B "$skill/scripts/auto.py" install
```

On Windows, use PowerShell. Make sure your tools can find `python.exe` and Git on PATH.

```powershell
$skill = Join-Path $HOME '.agents/skills/git-task-history'
git clone https://github.com/15566lala-hub/git-task-history.git $skill
if ($LASTEXITCODE -eq 0) { python.exe -I -B -X utf8 "$skill/scripts/auto.py" install }
```

[Upgrade, configure more projects or uninstall](docs/guide.md)

</details>

## Try your first undo

1. In a test project, ask your agent to make one small change to a tracked file, such as editing one line of a comment. Leave it uncommitted.
2. Wait until that turn finishes. In the next turn, ask the following.

   > Show me the latest Git Task History task, its tool and the exact diff. Preview undoing it. Leave my files unchanged.

3. Look for the file you edited and a preview that reverses just that change. If it looks right, ask the agent to apply it. The agent handles the task ID and preview code.

**No task appeared?** Ask the agent to run `scripts/auto.py doctor` from the installed Skill in this project. Check the last capture, project scope and hook permissions. [Setup and troubleshooting](docs/guide.md)

## Four things to ask your agent

| Goal | Try asking |
| --- | --- |
| Trace a line | “Which recorded task removed `retryLimit`? Show me the patch and how sure you are about who made the change.” |
| Extract a feature | “Find the login retry tasks across sessions. Check dependencies and preview a new branch from `main` without the copy edits.” |
| Undo a feature | “Preview undoing the login retries together. Keep my later edits and show me how to restore this change.” |
| Investigate a regression | “Which tasks could explain this stack trace? Show the evidence and suggest a test to narrow it down.” |

## What to expect

- Tools share history on the **same worktree and branch**. Recording starts after setup. Missing or conflicting edit evidence can appear as **Unverified** or **Mixed**.
- Undo preserves later edits that merge cleanly. It stops on conflicts or staged changes to affected files. It leaves commit history intact.
- Review suggested feature groups before applying them. A patch that applies cleanly can still need other code. Use a trusted project test to check a suspected regression.

[Commands, recovery and uninstall](docs/guide.md) · [Report an issue](https://github.com/15566lala-hub/git-task-history/issues)
