# Git Task History

**English** · [简体中文](README.zh-CN.md) · [Quick start](#quick-start) · [Guide](docs/guide.md) · [v0.6.0](https://github.com/15566lala-hub/git-task-history/releases/tag/v0.6.0) · [MIT](LICENSE)

**Undo one AI task, even when later edits are in the same file.**

Share local Git history across coding agents. Any agent that can read instructions and run Python and Git in the same checkout can record, trace, undo and extract tasks, even before you commit.

> “In `login.py`, undo only Claude Code’s change to the retry limit. Keep my button label and Codex’s timeout. Show me the diff first.”

![Undoing Claude Code’s edit restores the retry limit from 3 to 1. My Sign in label and Codex’s 10-second timeout stay in place.](assets/undo-by-task.gif)

*This 15-second animation illustrates real Git operations tested on three platforms with simulated agent events. See the [terminal walkthrough](assets/selective-undo.gif) for the command-line version.*

## Quick start

You need **Python 3.11+** and **Git 2.43+** on Windows, macOS or Linux. Recording runs locally without an extra API key.

**Install once** with the [Skills CLI](https://skills.sh/docs/cli) and Node.js 22.20+. This example installs for Claude Code, Codex and Cursor in your user account. Keep `-g` to avoid adding Skill files to your project. Omit `-a claude-code codex cursor -y` to choose clients interactively. If you already cloned the Skill, [update that copy](docs/guide.md#upgrade-and-verify) instead.

```sh
npx skills add 15566lala-hub/git-task-history -g -a claude-code codex cursor -y
```

**Start a new session** in a trusted Git project with at least one commit on a named branch. Installation alone leaves automatic recording off. Send this to your agent once.

```text
Read the installed git-task-history SKILL.md and run scripts/history.py context here.
Enable automatic recording for this client and this project only if supported.
Otherwise record my coding tasks in this session using the portable workflow.
Tell me which mode is active and whether I need to restart.
```

Using another agent? Point it at `~/.agents/skills/git-task-history/SKILL.md`. The Git install below also works without Node.js.

**Portable recording** lets the agent take snapshots around an edit. If your client does not discover Skills, point it to the installed `SKILL.md`. For future sessions, add the output of `scripts/auto.py instructions` to your client's persistent instructions. Recording depends on the agent following them.

**Automatic recording** has built-in adapters for Claude Code, Codex, Cursor Agent, DeepSeek Harness (DSH) and ZCode. Review the hooks or plugin and restart the client. Other tools can use the [generic event protocol](docs/guide.md).

<details>
<summary>Install with Git instead (no Node.js required)</summary>

These commands configure all detected adapters. For portable recording, clone the repository and skip the final Python command.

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

1. In a test project, ask “Record this task with Git Task History. Change one comment in a tracked file and leave it uncommitted.”
2. Wait until that turn finishes. In the next turn, ask the following.

   > Show me the latest Git Task History task, its tool and the exact diff. Preview undoing it. Leave my files unchanged.

3. Look for the file you edited and a preview that reverses just that change. If it looks right, ask the agent to apply it. The agent handles the task ID and preview code.

**No task appeared?** For portable recording, check `scripts/history.py context` for an unfinished task. For hooks, ask the agent to run `scripts/auto.py doctor` from the installed Skill in this project. Check the last capture, project scope and hook permissions. [Setup and troubleshooting](docs/guide.md)

## Four things to ask your agent

| Goal | Try asking |
| --- | --- |
| Trace a line | “Which recorded task removed `retryLimit`? Show me the patch and how sure you are about who made the change.” |
| Extract a feature | “Find the login retry tasks across sessions. Check dependencies and preview a new branch from `main` without the copy edits.” |
| Undo a feature | “Preview undoing the login retries together. Keep my later edits and show me how to restore this change.” |
| Investigate a regression | “Which tasks could explain this stack trace? Show the evidence and suggest a test to narrow it down.” |

## What to expect

- Agents share history on the **same worktree and branch**. Only recorded tasks are available. Missing or conflicting edit evidence can appear as **Unverified** or **Mixed**.
- Undo preserves later edits that merge cleanly. It stops on conflicts or staged changes to affected files. It leaves commit history intact.
- Review suggested feature groups before applying them. A patch that applies cleanly can still need other code. Use a trusted project test to check a suspected regression.

[Commands, recovery and uninstall](docs/guide.md) · [Report a bug or request a feature](https://github.com/15566lala-hub/git-task-history/issues/new/choose)
