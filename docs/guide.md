# Usage guide

[Home](../README.md) · [简体中文](guide.zh-CN.md)

## Automatic capture

Use a local Codex session with command hooks, macOS or Linux, Git 2.43+ and Python 3.11+. A private repository requires GitHub read access. For an older installation, run `git pull --ff-only` in its folder before installing hooks.

```sh
python3 "$HOME/.agents/skills/git-task-history/scripts/auto.py" install
```

Review and trust all three hooks in Settings → Hooks or CLI `/hooks` on first use and after hook command changes. Open a new local session. To troubleshoot, check the configuration and then list actual captures from the target repository.

```sh
python3 "$HOME/.agents/skills/git-task-history/scripts/auto.py" status
python3 "$HOME/.agents/skills/git-task-history/scripts/history.py" list
```

To disable automatic capture, run this command and start a new session. Existing snapshots remain available.

```sh
python3 "$HOME/.agents/skills/git-task-history/scripts/auto.py" uninstall
```

### What gets recorded

- Open the Git project directly. Both the session directory and repository root must be trusted in the Codex user configuration, including inherited trust. A shell command that changes directory to another project can be missed.
- The first shell or patch call in a turn captures a baseline. On completion, a changed tree produces one task named after the changed files. Unchanged turns leave no task. Interruptions are captured on a best-effort basis. Crashes and timeouts can miss a turn.
- Capture includes tracked working files and eligible newly created, non-ignored source and documentation files up to 1 MiB. The helper filters extensions, directories and names. Use manual recording for existing untracked files. Filename checks cannot identify secrets inside files.
- Overlapping capture windows in one worktree, a branch or HEAD change, or a manual history update can skip automatic attribution. Manual tasks take priority. Edits between turns are unattributed. Edits by a human during the same turn cannot be distinguished.
- There is no background watcher. To name an operation, include specific new paths or use another Skill host, use the manual mode below with Python 3.9+.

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
