# Git Task History v0.6 guide

[Home](../README.md) · [简体中文](guide.zh-CN.md)

## Use any coding agent

Keep the full Skill folder where the agent can read it and point it at `SKILL.md`. Execute the installed scripts by absolute path from the target Git checkout. Clients without a Skill registry, plugins or hooks can follow the same instructions with local command access.

1. **Inspect** with `history.py context` and `history.py timeline --json`. No hook configuration is required. Below, `gth` means running `scripts/history.py` with Python.
2. **Delegate recording** for an authorized edit. The agent checks for active manual or automatic writers, runs `gth start "task" --actor "client"`, keeps the printed `[start]` ID and closes its own window with `gth finish --expect-start START_ID`. A stale ID stops the command. Include intended new files with `--include`. The actor is a declaration for the window, not independent evidence for every line.
3. **Carry the workflow forward** with `scripts/auto.py instructions`. It prints a rule you can save in your client's instructions without changing any project rules itself. If the agent misses a step, a record may be missing. Verify with `gth list`.
4. **When hooks are active** for the current client, avoid manual wrapping. A different client's registration does not cover this session. Scripts and the checkout must be accessible in the same execution environment.

## Upgrade and verify

### Skills CLI

For a global Skills CLI install, confirm the location with `npx skills list -g`. The shared directory is normally `~/.agents/skills/git-task-history`. For an install without `-g`, look under the project’s `.agents/skills/` and use its actual path. Prefer the global copy for persistent hooks. Avoid mixing a clone and a CLI install at the same path.

- **Update** by rerunning the original [installation command](../README.md#quick-start) with the same scope and clients after saving any local edits. Skip the Git pull commands below.
- **Check** from a trusted project using the Python shortcuts below. Run `gth context` to check access. Automatic recording is optional. For example, run `auto_history install --host claude` and `auto_history status` to configure Claude Code for this project.
- **Remove** any hooks you enabled first, for example with `auto_history uninstall --host claude`. Then run `npx skills remove git-task-history -g` and review the selected clients. Omit `-g` for a project install.

### Git clone

Only use the following Git upgrade commands if the Skill directory is itself a clean clone of this repository.

### Windows PowerShell

Put Git and Python 3.11+ on the host PATH. Use local storage and forward slashes in Git paths. Claude Code discovery uses a directory junction. These functions last for the current PowerShell session. For a new install, see the README.

```powershell
$skill = Join-Path $HOME '.agents/skills/git-task-history'
function auto_history { python.exe -I -B -X utf8 "$skill/scripts/auto.py" @args }
function gth { python.exe -I -B -X utf8 "$skill/scripts/history.py" @args }
if (Test-Path -LiteralPath "$skill/.git") {
    git -C $skill pull --ff-only
    if ($LASTEXITCODE -eq 0) { auto_history install }
}
auto_history status
gth list
```

Older PowerShell redirection can re-encode patch bytes. Prefer `feature extract --output` below.

### macOS / Linux

Run from the root of the project you want to record. Existing snapshots stay in place.

```sh
skill="$HOME/.agents/skills/git-task-history"
test -d "$skill/.git" && git -C "$skill" pull --ff-only &&
python3 -I -B "$skill/scripts/auto.py" install
```

The installer detects tools by their config directories or executables, merges user hooks and links the shared Skill into Claude Code’s personal skills directory. Resolve any conflicting skill, malformed JSON or symlinked config before retrying.

```sh
gth() { python3 -I -B "$HOME/.agents/skills/git-task-history/scripts/history.py" "$@"; }
auto_history() { python3 -I -B "$HOME/.agents/skills/git-task-history/scripts/auto.py" "$@"; }
auto_history status
```

`configured` checks registration only. Review host trust prompts and start new local sessions. Ask one agent to edit one tracked line, wait for that turn to finish, then ask another agent to list recent Git Task History tasks. Alternatively use `gth list` below to check the actor and timestamp.

| Goal | After defining the shortcut above |
| --- | --- |
| Add a trusted parent folder and its projects | `auto_history install --trust "$HOME/Developer"` |
| Configure only Claude Code | `auto_history install --host claude --trust "$PWD"` |
| Disable only Cursor capture | `auto_history uninstall --host cursor` |
| Remove all automatic hooks | `auto_history uninstall` |

Repeat `--host` with `codex`, `claude`, `cursor`, `dsh` or `zcode` as needed. Without `--trust`, installation adds the current Git project by default. Trusted paths are additive. To narrow a host’s scope, uninstall its hooks and install them again for the desired folders. Restart sessions after removal. History remains available. To remove the Skill itself, uninstall hooks before removing the Skill folder.

## Capture by host

| Local host | User configuration | Capture window |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/hooks/) | `~/.codex/hooks.json` | First shell or patch call until stop or interruption. Review in Settings → Hooks or CLI `/hooks`. |
| [Claude Code](https://code.claude.com/docs/en/hooks) | `~/.claude/settings.json` | First write, edit or shell call until stop, failure or interruption. Falls back to session matching when the prompt ID is absent. |
| [Cursor Agent](https://cursor.com/docs/agent/hooks) | `~/.cursor/hooks.json` | Prompt submission to agent stop in a single-root workspace. Tab completions are outside this integration. |
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/blob/master/apps/cli/reference/README.md) | `$DSH_HOME/cordis.patch.yml`, default home `~/.dsh` | Native plugin observes local writes, edits, patches, shell calls and turn completion. Explicit execution hosts are skipped. |
| [ZCode Agent](https://zcode.z.ai/en/docs/hooks) | `~/.zcode/cli/config.json` | Prompt or first matching tool call through Stop, matched by session. Failed tools may retry. |

Use `auto_history install --host dsh --host zcode` to select these clients. DSH needs a local profile that loads home-level Cordis patches. The installer manages a marked YAML list entry and stops on unsupported layouts or a modified block. ZCode uses process argument arrays. Review disabled external hooks in ZCode before enabling them. Restart clients and verify a capture.

- Custom `CODEX_HOME` and `CLAUDE_CONFIG_DIR` are respected. The shared folder policy and pending windows live under `~/.local/state/git-task-history`. Explicit Codex trust denials take precedence. Use local sessions with command hooks in trusted projects. Cloud agents are outside this setup.
- Open the target directly. Both the current directory and the Git root must be in scope. For missing records, check branch, worktree, hook trust, supported events and trusted paths. Unobserved tools, branch changes, rewritten commits, host crashes and timeouts can miss edits.
- Each turn gets a filename label. Capture includes tracked working files and eligible new non-ignored source and documentation files up to 1 MiB each. Name filters cannot detect secrets inside files. Use manual mode for existing untracked files.
- After upgrading, rerun install and approve the new edit hooks. Leave other writers idle during any rollback or recovery.

## Run it yourself

In the **project you are editing**, define a shortcut for this shell. Adjust the path if you installed elsewhere.

```sh
gth() { python3 "$HOME/.agents/skills/git-task-history/scripts/history.py" "$@"; }
gth status
gth start "Retry limit" --actor "Codex"
# Make the change now.
gth finish
gth list
```

Copy the ID on the `[task]` line for a completed operation. The matching `[start]` ID represents the state just before it. Replace the uppercase placeholders below.

| Goal | Command |
| --- | --- |
| Inspect last changes by line | `gth blame src/retry.ts` |
| Extract one task into a new patch file | `gth export TASK_ID > retry.patch` |
| Compare two recorded implementations | `gth compare TASK_A TASK_B` |
| Preview reversing one task | `gth undo TASK_ID` |
| Preview returning to a recorded state | `gth restore SNAPSHOT_ID` |
| Close an unfinished window and keep edits unattributed | `gth cancel` |

### Apply a preview

Review the diff. Repeat the same command with the code printed by the preview, for example `gth undo TASK_ID --apply PREVIEW_CODE`. A changed plan needs a new preview. Changes to a staged path or a merge conflict block the operation.

**Undo** reverses one recorded delta using a three-way merge. **Restore** replaces the recorded working files with the selected snapshot and can discard subsequent edits. Both save a `[before]` recovery ID before applying. To go back, preview `gth restore BEFORE_ID`. Neither operation moves HEAD or stages files. Check the result and run relevant tests.

### Track new files and compare alternatives

- Working copies of tracked files are included. For an existing untracked file, use `gth start "Retry limit" --actor "Human" --include src/retry.ts`. For a newly created file, use `gth finish --include src/new.ts`. Repeat the option for each path, relative to the project root. Included files remain in scope while present in the latest snapshot. Ignored untracked files are excluded.
- To compare alternatives, record A, restore its start snapshot, then record B. For different starting states, compare shows each patch separately. To reuse an exported patch, run `git apply --check retry.patch` on the intended base first. Earlier changes may be required.
- History is local to the worktree and branch in `refs/worktree/task-history/`. Finish manual tasks before committing. End all tasks before switching branches. Snapshots retain file contents in Git's object store. Removing the Skill leaves the history in place.
- Manual windows use the declared actor for all included edits. Use one writer at a time in manual mode.
- Use a regular checkout. Sparse checkouts, submodules and unresolved merges are unsupported.

## Timeline, search and file selection

Define both shortcuts above. Substitute actual IDs, paths and preview codes. Run the apply command only after reviewing the preview.

```sh
gth timeline --limit 10
gth search --actor Claude --path login --removed retryLimit
gth search --function retry --since 2026-01-01 --until 2026-01-31 --json
gth search --added 'retry = 3'
gth search --code timeout --text login
gth annotate TASK_ID --title "Login retries" --note "Review timeout"
gth undo TASK_ID --path src/login.ts --path src/retry.ts
gth undo TASK_ID --path src/login.ts --path src/retry.ts --apply PREVIEW_CODE
auto_history doctor
```

- Timeline shows tasks on this branch, newest first, including tasks later undone. Check `gth list` for intervening operations. Default 20 results, `--limit 0` for all. Older snapshots work without migration.
- `gth search login` checks the original label, title, note, paths, symbols and changed lines. Filters combine using case-insensitive substrings. Dates include both endpoints in local time. File, symbol and code filters must match in the same file. Totals cover text lines across the entire task, with binaries counted separately.
- Symbols come from common declarations and Git hunk headings. Verify guesses against the patch. Summaries are computed on demand. The agent can explain intent at query time. Titles and notes live in local Git refs and preserve task IDs. Pass an empty string to clear a field.
- Repeat `--path` for exact root-relative files. Include both paths for a rename. Select the same files when applying. Conflicts stop the operation. Omitting paths reverses the whole task.
- `auto_history doctor` reports registration, scope, last event, last capture and recent skip reason by worktree and host since v0.3. Missing events cannot establish host approval. Check pending windows after a crash or branch switch. Events outside trusted scope leave no diagnostics.

## v0.4 commits, overlapping sessions and recovery

Use the shortcuts above. Choose the relevant example, substitute real IDs and review each plan before running the matching apply command.

```sh
gth search --commit abc1234 --json
gth pending
gth recover WINDOW_ID save
gth recover WINDOW_ID save --apply PREVIEW_CODE
gth list
gth redo UNDO_ID
gth redo UNDO_ID --apply PREVIEW_CODE
```

### Interpreting authorship

- Overlapping turns in one worktree publish together after the last turn. The recorder checks reported edits against actual file versions using Codex patch and Claude Code edit events (`PreToolUse` and `PostToolUse`) and Cursor `afterFileEdit`. Sequential edits within a file can be separated when replayable. Task order may differ from commit order.
- `Mixed` signals conflicting or overlapping evidence. `Unverified` means no reliable file event. Shell writes, unsupported patches, formatters, files over 1 MiB and manual edits can all be uncertain. Use the manual workflow for explicit human attribution. After personally reviewing a whole unverified patch, you can use `gth annotate ID --human` to label it as your own. The original evidence remains intact.
- Undo blocks uncertain records by default. Review `gth export ID`, then explicitly authorize `gth undo ID --allow-uncertain` for a preview and retain the flag on apply. Never assume a mixed patch belongs entirely to one agent.
- Automatic recording links ordinary sequential commits on one branch by changed paths. Use at least seven hex digits. Related commits can include someone else's staged edits. Tasks reflect net changes, so edits canceled within a turn can disappear. Merges, rewritten history and branch switches can park a window.

### Recovery and redo

- `pending` lists windows and available change statistics for this worktree. An unfinished window can still be active. Stop all writers first. A new turn in the same session or the next event after 12 hours can seal an interrupted window. Check timeline JSON for `recovered`.
- `recover WINDOW_ID save` previews and records the current net change from the baseline, potentially including later edits. Unverified changes remain separate. Substitute `discard` to stop tracking and keep files, or `restore` to return files to the baseline, potentially removing new files or later work. Branch, history and HEAD checks can block recovery. For committed work save first and undo the task. Inspect parked windows on their original branch.
- Use the `[undo]` operation ID from `gth list` for redo. It reverses the actual undo delta, including any file selection, keeping later mergeable edits. Conflicts, staged changes to affected files, stale previews and duplicate redos stop the operation. Both undo and redo preserve HEAD and commit history and create a `[before]` snapshot on apply.


## Feature history and extraction

Ask your agent to “Find the login retry tasks, exclude the copy edit and extract a new branch based on main.” The agent can handle these commands. Pick the examples you need and replace uppercase placeholders.

```sh
gth feature list
gth feature suggest
gth feature create retry TASK_A TASK_B
gth feature parts TASK_C
gth feature add retry TASK_C --part PART_ID
gth feature remove retry TASK_B --path src/copy.ts
gth feature show retry
gth deps TASK_A
gth feature analyze retry
```

- Each worktree and branch has its own groups. Suggestions look at the latest 80 tasks by default. Overlapping regions or matching definitions score 35, same file 20, references 20, shared label words 15 and timestamps within 30 minutes 10. Pairs scoring at least 25 appear for review. Optionally rebuild the local SQLite suggestion cache with `feature index --limit 200`.
- Create, add and remove update local membership immediately. Start empty with `feature create NAME`. Repeat either `--path` or `--part` to select files or complete hunks. Adjacent edits, additions, deletions and binary files can be indivisible. Groups can share parts.
- Dependency reports identify definitions, references, paths, lines and upstream and downstream relationships by part. Python tries AST. Common languages use patterns. Add `--tree-sitter` to use locally installed tree-sitter and matching grammar packages in this Python environment, with pattern fallback. Historical fragments can miss runtime calls, confuse names or include obsolete references.
- Inspect sharing with `feature show` and risks with `feature analyze`. Use `--allow-shared`, `--allow-uncertain` or `--review-risk` only after review. Conflicts and detected unresolved references block replay. Adjust membership or baseline and preview again.

```sh
gth feature extract retry --base main --output retry.patch
gth feature extract retry --base main --branch feature/retry
gth feature extract retry --base main --commit
gth feature undo retry
gth feature restore retry UNDO_ID
```

Extraction starts from the chosen commit, replays selected deltas chronologically and verifies the patch in a temporary index. Choose a new patch file, a new local branch or a standalone commit with a private ref. Branches and commits require a Git identity. The checkout and staging area stay in place. Nothing is pushed. Feature undo works in reverse order. Restore uses the actual change from the specified `[undo]` entry. Preview each operation and repeat with the same arguments plus `--apply PREVIEW_CODE` after review.

## Investigate a regression

Supply trace text, symbols or file locations. Scores rank evidence. Historical hunk ranges can drift. Confirm behavior with known good and bad task IDs, including uncommitted snapshots.

```sh
gth diagnose "request failed" --log "at src/login.ts:42" --symbol retry
gth diagnose --path src/login.ts --line 42 --since 2026-01-01
gth bisect --good TASK_A --bad TASK_B --run python check.py
gth feature extract retry --base main --commit --test '["python","check.py"]'
```

Use only authorized tests in trusted projects. All arguments after `--run` form the command. `--test` takes a JSON argument array and runs during preview and apply. Temporary copies contain snapshot files without `.git`, unrecorded dependencies or inherited credentials. Commands still have your system privileges. Exit 0 means pass, 1 means fail, other results and timeouts are inconclusive. Bisect defaults to 60 seconds per invocation, tests each state twice, audits the entire range and reverses candidates on the bad snapshot for a further check. Flaky tests, intermittent regressions, gaps and failed reversal checks limit attribution.


## Connect another event source

Skip this for portable recording. If a client emits events, run `auto_history install --host generic` to allow input for this project. This does not configure any third-party tool. Wire the client to invoke `scripts/auto.py event` synchronously before and after each edit and when a turn ends, with one JSON object on stdin per invocation. Example before a write follows.

```json
{
  "source": "ExampleAgent", "cwd": "/absolute/project",
  "session_id": "s1", "turn_id": "t1", "event": "begin",
  "tool_use_id": "write-1", "tool_name": "write",
  "tool_input": {"file_path": "hello.py", "content": "print(42)\n"}
}
```

Use the real absolute `cwd`. After success repeat the object with `event` set to `edit`. Finish with the same source, directory, session and turn, omit the tool fields and use `completed`, `interrupted` or `error`. Use a unique tool call ID for each pair. Source names allow 1–48 ASCII letters, digits, dots, underscores or hyphens. Supported operations include `write`, `edit` and `apply_patch`. Changes without matching evidence remain uncertain. Inspect with `auto_history doctor --host generic` and disable with `auto_history uninstall --host generic`.
