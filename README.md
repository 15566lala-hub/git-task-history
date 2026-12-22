# Git Task History

**[简体中文](README.zh-CN.md) · English**

**Ask Codex to edit code as usual. Ask to undo a particular change later.** Local task history records turns with edits automatically.

## Set up once

Use local Codex on macOS or Linux with Git 2.43+ and Python 3.11+. Ask Codex to install it for you.

> Install the Skill from https://github.com/15566lala-hub/git-task-history and enable automatic recording for trusted Git projects using its `scripts/auto.py install`. Update it first if already installed.

<details>
<summary>Or install from the terminal</summary>

```sh
git clone https://github.com/15566lala-hub/git-task-history.git "$HOME/.agents/skills/git-task-history" &&
python3 "$HOME/.agents/skills/git-task-history/scripts/auto.py" install
```

</details>

In Codex, open **Settings → Hooks** (or `/hooks` in the CLI). Review and trust the three Git Task History commands. Start a new local session in a trusted Git project.

## Talk to Codex

> Change the retry limit to three.

Then try any of these requests.

- “Which files changed in the last task?”
- “Which task changed this line?”
- “Undo the retry change and keep my later copy edits. Show me the diff first.”
- “Export just that change as a patch.”

Undo and restore show a preview first. Turns without changes leave no task. Avoid editing files manually while Codex is working.

[Update an existing install, inspect captures, disable hooks or use another agent →](docs/guide.md)
