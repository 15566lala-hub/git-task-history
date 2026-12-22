# Git Task History v0.3 guide

[Home](../README.md) · [简体中文](guide.zh-CN.md)

## Upgrade and verify

Run from the root of the project you want to record. Existing snapshots stay in place.

```sh
skill="$HOME/.agents/skills/git-task-history"
git -C "$skill" pull --ff-only &&
python3 -I -B "$skill/scripts/auto.py" install
```

The installer detects tools by their config directories or executables, merges user hooks and links the shared Skill into Claude Code’s personal skills directory. Resolve any conflicting skill, malformed JSON or symlinked config before retrying.

```sh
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

Repeat `--host` with `codex`, `claude` or `cursor` as needed. Without `--trust`, installation adds the current Git project by default. Trusted paths are additive. To narrow a host’s scope, uninstall its hooks and install them again for the desired folders. Restart sessions after removal. History remains available. To remove the Skill itself, uninstall hooks before removing the Skill folder.

## Capture by host

| Local host | User configuration | Capture window |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/hooks/) | `~/.codex/hooks.json` | First shell or patch call until stop or interruption. Review in Settings → Hooks or CLI `/hooks`. |
| [Claude Code](https://code.claude.com/docs/en/hooks) | `~/.claude/settings.json` | First write, edit or shell call until stop, failure or interruption. Falls back to session matching when the prompt ID is absent. |
| [Cursor Agent](https://cursor.com/docs/agent/hooks) | `~/.cursor/hooks.json` | Prompt submission to agent stop in a single-root workspace. Tab completions are outside this integration. |

- Custom `CODEX_HOME` and `CLAUDE_CONFIG_DIR` are respected. The shared folder policy and pending windows live under `~/.local/state/git-task-history`. Explicit Codex trust denials take precedence. Use local sessions with command hooks in trusted projects. Cloud agents are outside this setup.
- Open the target directly. Both the current directory and the Git root must be in scope. For missing records, check branch, worktree, hook trust, supported events and trusted paths. Unobserved tools, branch changes, commits during capture, host crashes and timeouts can miss edits.
- Each turn gets a filename label. Capture includes tracked working files and eligible new non-ignored source and documentation files up to 1 MiB each. Name filters cannot detect secrets inside files. Use manual mode for existing untracked files.
- Detected overlapping sessions, manual tasks and competing history updates can skip capture. Abandoned windows expire after 12 hours. Avoid simultaneous manual edits. The recorder cannot distinguish unobserved writers within one turn.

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
- History is local to the worktree and branch in `refs/worktree/task-history/`. Finish before committing or switching branches. Snapshots retain file contents in Git's object store. Removing the Skill leaves the history in place.
- Attribution uses the declared actor for all captured edits in a window. It cannot distinguish concurrent writers or reconstruct unrecorded authors. Use one writer at a time. Unrecorded lines show `unknown`. Undo and restore appear as their own changes.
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
- `auto_history doctor` reports registration, scope, last event, last capture and recent skip reason by worktree and host since v0.3. Missing events cannot establish host approval. Commits, branch switches and concurrent edits can skip attribution. Events outside trusted scope leave no diagnostics.
