"""Translate host events without reading transcripts or storing prompts."""
from dataclasses import dataclass
import os
from pathlib import Path
import shlex
import sys
import tomllib

from history import digest

HOME = Path.home()
CODEX = Path(os.environ.get("CODEX_HOME") or HOME / ".codex").expanduser().resolve()
CLAUDE = Path(os.environ.get("CLAUDE_CONFIG_DIR") or HOME / ".claude").expanduser().resolve()
CURSOR = HOME / ".cursor"
FILES = {"codex": CODEX / "hooks.json", "claude": CLAUDE / "settings.json",
         "cursor": CURSOR / "hooks.json"}
ACTORS = {"codex": "Codex", "claude": "Claude Code", "cursor": "Cursor"}
EVENTS = {
    "codex": {"PreToolUse": "begin", "PostToolUse": "edit", "Stop": "completed", "Interrupt": "interrupted"},
    "claude": {"PreToolUse": "begin", "PostToolUse": "edit", "Stop": "completed", "StopFailure": "error",
               "Interrupt": "interrupted"},
    "cursor": {"beforeSubmitPrompt": "begin", "afterFileEdit": "edit", "stop": "completed"},
}
MARK = "--git-task-history-hook-v2"
LEGACY = "--git-task-history-hook-v1"


def entry(host, name, script):
    command = shlex.join([sys.executable, "-I", "-B", str(script), MARK, host])
    if host == "cursor":
        return {"command": command, "timeout": 30}
    group = {"hooks": [{"type": "command", "command": command,
                        "timeout": 3 if name == "Interrupt" else 30}]}
    if name == "PreToolUse":
        group["matcher"] = ("^(Bash|apply_patch)$" if host == "codex" else
                            "^(Bash|Edit|MultiEdit|Write|NotebookEdit|PowerShell)$")
    if name == "PostToolUse":
        group["matcher"] = "^apply_patch$" if host == "codex" else "^(Edit|MultiEdit|Write)$"
    return group


def codex_trust(path):
    config = CODEX / "config.toml"
    if not config.exists():
        return None
    projects = tomllib.loads(config.read_text(encoding="utf-8")).get("projects", {})
    for parent in (path, *path.parents):
        level = projects.get(str(parent), {}).get("trust_level")
        if level is not None:
            return level == "trusted"
    return None


@dataclass(frozen=True)
class Event:
    host: str
    cwd: Path
    session: str
    turn: str
    action: str
    payload: dict


def normalize(host, data):
    if not isinstance(data, dict):
        return None
    action = EVENTS[host].get(data.get("hook_event_name"))
    if not action:
        return None
    if host == "cursor":
        roots = data.get("workspace_roots")
        if not isinstance(roots, list) or len(roots) != 1:
            return None
        cwd = roots[0]
        session = data.get("conversation_id")
        turn = data.get("generation_id")
        if action == "completed":
            action = {"completed": "completed", "aborted": "interrupted",
                      "error": "error"}.get(data.get("status", "completed"), "error")
    else:
        cwd = data.get("cwd")
        session = data.get("session_id")
        if host == "claude":
            if data.get("agent_id") or data.get("cursor_version"):
                return None
            # Claude can omit prompt_id, especially for a failed or cancelled turn.
            turn = data.get("prompt_id") or ""
        else:
            turn = data.get("turn_id")
    if not isinstance(cwd, str) or not Path(cwd).is_absolute():
        return None
    if not isinstance(session, str) or not session or not isinstance(turn, str):
        return None
    if not turn and host != "claude":
        return None
    return Event(host, Path(cwd).resolve(), digest(host, session),
                 digest(host, session, turn) if turn else "", action, data)
