# Git Task History · v0.5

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

Requires Windows, macOS or Linux, Python 3.11+ and Git 2.43+. The recording tools run locally without an extra API key.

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

**Upgrading from v0.4?** Update the Skill and rerun `scripts/auto.py install` in your project. Review hook prompts and restart your sessions. Existing snapshots stay readable.

## What to ask

| Goal | Example request |
| --- | --- |
| See a timeline | Show today’s tasks across all three tools, with files and line counts. |
| Trace a change | Which task removed `retryLimit` from `src/login.ts`? Show the patch. |
| Undo selected files | Preview undoing only `src/login.ts` and `src/retry.ts` from that task. |
| Follow a commit | Which recorded tasks touched the files in commit `abc1234`? |
| Redo an undo | Preview reapplying just the files I undid last time. |
| Recover after a crash | Show unfinished windows and preview saving the changes. Leave my files in place. |
| Check authorship | Separate confirmed tool edits from mixed and unverified changes. |
| Group a feature | Find tasks for login retries across sessions. Flag unrelated edits before grouping them. |
| Check impact | What calls the retry helper? Show file and line evidence before removing it. |
| Extract a feature | Preview a branch based on main with login retries only. Leave out the copy edit. |
| Undo or restore | Undo login retries together. Keep my later edits. I may want to restore this undo later. |
| Investigate a regression | Rank tasks from this stack trace. Use my test to check before, after and with the suspect change reversed. |
| Compare approaches | Compare the Claude and Codex implementations and check whether they started from the same snapshot. |
| Label a task | Name this task “Login retries” and add a note to review the timeout. |
| Diagnose a gap | Check the last successful capture for each tool and explain any skipped events. |

Let your agent handle IDs and preview codes. Confirm the proposed grouping. Extraction checks that the patch applies to the requested base. Use project tests to verify behavior. For regressions, ask for the evidence behind each candidate.

## When work overlaps

History is shared on the **same Git worktree and branch**. Overlapping turns are grouped until the last one finishes. The recorder checks reported edits against file contents, including consecutive changes to one file. Conflicting evidence appears as **Mixed**. Changes without a matching edit event, including shell writes or possible manual edits, can appear as **Unverified**. Review the patch before claiming authorship.

Automatic tasks can link to ordinary commits on the same branch. Undo and redo change the working files without rewriting those commits. After a crash, stop all writers and ask for pending changes before choosing to save, restore or close the window.

Undo and redo show a preview before applying changes. They keep later edits that merge cleanly and stop on conflicts or staged changes to affected files. To recover an earlier state, ask to preview a snapshot restore.

[See commands, supported hooks and recovery steps →](docs/guide.md)
