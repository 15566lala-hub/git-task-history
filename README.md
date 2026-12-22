# Git Task History

**[简体中文](README.zh-CN.md) · English**

Undo one AI edit while keeping later work. Record each task before you edit, then trace lines, export a patch or compare implementations without adding commits to your branch.

> You ask an agent to change retry logic. You then edit the error message in the same file. Run `undo` on the retry task to preview removing just that change. If Git cannot merge the two edits cleanly, the tool stops before writing files.

## Install

Use Git 2.43+ and Python 3.9+ in a trusted local repository with an initial commit and a named branch. The helper uses the Python standard library.

Clone this folder into the skills directory your agent reads. For a host using `~/.agents/skills`, run the following in a POSIX shell.

```sh
mkdir -p "$HOME/.agents/skills"
git clone https://github.com/15566lala-hub/git-task-history.git "$HOME/.agents/skills/git-task-history"
```

For another host, change the destination or import the folder containing [SKILL.md](SKILL.md). Reload skills or start a new session. You can also use the helper directly without an agent.

## Ask your agent

> Use git-task-history to record the next change as “Retry limit” with actor Codex. Change the retry limit to three. Finish the task and show its ID and patch. Leave my Git index alone.

> Show who last changed each line of src/retry.ts. Preview undoing “Retry limit” while keeping my later edits. Wait for my confirmation.

Recording starts when you ask for it. Each start/finish pair is one reversible operation. Use separate windows for separate authors or independent edits.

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
- Attribution uses the declared actor for all captured edits in a window. It cannot distinguish concurrent writers or reconstruct unrecorded authors. Use one writer at a time. Unrecorded lines show `unknown`. Undo and restore appear as their own changes. The tool does not monitor your editor.
- Use a regular checkout. Sparse checkouts, submodules and unresolved merges are unsupported.
