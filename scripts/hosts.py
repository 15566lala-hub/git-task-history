"""Validate one cross-host event protocol without reading transcripts."""
from dataclasses import dataclass
from pathlib import Path
import re
import tomllib

from adapters import ADAPTERS, CODEX, HOME
from history import digest

ACTORS = {key:adapter.label for key,adapter in ADAPTERS.items()}
ACTORS["generic"] = "External"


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
    source: str = ""


def normalize(host, data):
    if not isinstance(data, dict):
        return None
    source = ""
    if host == "generic":
        from adapters import tool_data
        source = data.get("source")
        if not isinstance(source, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,48}", source):
            return None
        data = tool_data(data)
        action = data.get("event")
        if action not in ("begin", "edit", "completed", "interrupted", "error"):
            return None
    else:
        adapter = ADAPTERS[host]
        data = adapter.translate(data)
        action = adapter.events.get(data.get("hook_event_name"))
        if not action:
            return None
        if action == "failed-call":
            # A failed tool may be retried within the same ZCode turn.
            if not data.get("is_interrupt"):
                return None
            action = "interrupted"
        if host == "cursor" and action == "completed":
            action = {"completed":"completed", "aborted":"interrupted"}.get(data.get("status","completed"),"error")
    cwd, session, turn = data.get("cwd"), data.get("session_id"), data.get("turn_id")
    if not isinstance(cwd, str) or not Path(cwd).is_absolute():
        return None
    if not isinstance(session, str) or not session or not isinstance(turn, str):
        return None
    if not turn and host not in ("claude","zcode"):
        return None
    if source:
        session = digest(source, session)
    payload = {key:data[key] for key in ("tool_name","tool_input","tool_use_id","file_path","edits") if key in data}
    return Event(host, Path(cwd).resolve(), digest(host, session),
                 digest(host, session, turn) if turn else "", action, payload, source)
