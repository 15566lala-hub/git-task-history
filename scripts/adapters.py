"""Configuration adapters. Plan bytes first so installation can roll back as a unit."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys

from history import require
from platform_utils import hook_command

SCRIPT = Path(__file__).resolve().with_name("auto.py")
HOME = Path.home()
CODEX = Path(os.environ.get("CODEX_HOME") or HOME / ".codex").expanduser().resolve()
CLAUDE = Path(os.environ.get("CLAUDE_CONFIG_DIR") or HOME / ".claude").expanduser().resolve()
CURSOR = HOME / ".cursor"
MARK = "--git-task-history-hook-v2"
LEGACY = "--git-task-history-hook-v1"


def entry(host, name, script):
    command = hook_command(script, MARK, host)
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


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def parse(data):
    result = {} if data is None else json.loads(data, object_pairs_hook=unique_pairs)
    require(isinstance(result, dict), "Expected a JSON object.")
    return result


def encode(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode()


@dataclass(frozen=True)
class Adapter:
    key: str
    label: str
    path: Path
    events: dict
    commands: tuple = ()

    def detected(self):
        return self.path.parent.is_dir() or any(shutil.which(cmd) for cmd in (self.key, *self.commands))

    def plan(self, raw, install, policy):
        config = parse(raw)
        if not install and not config:
            return raw
        configure(config, self.key, install, self.events)
        return raw if config == parse(raw) else encode(config)

    def ready(self, raw):
        config = parse(raw)
        return ((self.key != "cursor" or config.get("version") == 1) and
                all(entry(self.key, name, SCRIPT) in config.get("hooks", {}).get(name, [])
                    for name in self.events))

    def translate(self, data):
        if self.key == "cursor":
            roots = data.get("workspace_roots")
            if not isinstance(roots, list) or len(roots) != 1:
                return {}
            return dict(data, cwd=roots[0], session_id=data.get("conversation_id"),
                        turn_id=data.get("generation_id"))
        if self.key == "claude":
            if data.get("agent_id") or data.get("cursor_version"):
                return {}
            return dict(data, turn_id=data.get("prompt_id") or "")
        return data


def owns(item, host):
    if not isinstance(item, dict):
        return False
    cmd = item.get("command")
    return isinstance(cmd, str) and (cmd.endswith(" " + MARK + " " + host)
                                     or (host == "codex" and cmd.endswith(" " + LEGACY)))


def configure(config, host, install, events):
    if "hooks" not in config and not install:
        return
    if host == "cursor":
        require(config.get("version", 1) == 1, "Unsupported Cursor hook format.")
        if install:
            config["version"] = 1
    hooks = config.setdefault("hooks", {})
    require(isinstance(hooks, dict), "Expected a hooks object.")
    had_hooks = bool(hooks)
    for name in events:
        groups = hooks.get(name, [])
        require(isinstance(groups, list), f"Unexpected {name} configuration.")
        if not groups and not install:
            continue
        keep = []
        for group in groups:
            if host == "cursor":
                if not owns(group, host):
                    keep.append(group)
                continue
            require(isinstance(group, dict) and isinstance(group.get("hooks"), list),
                    f"Unexpected group for {name}.")
            handlers = [item for item in group["hooks"] if not owns(item, host)]
            if handlers or not group["hooks"]:
                keep.append({**group, "hooks": handlers})
        if install:
            keep.append(entry(host, name, SCRIPT))
        if keep:
            hooks[name] = keep
        else:
            hooks.pop(name, None)
    if not install and had_hooks and not hooks:
        config.pop("hooks", None)



def tool_data(data):
    """Map edit schemas to the evidence checker's small set of operations."""
    result = dict(data)
    for name, alias in (("hook_event_name", "hookEventName"), ("session_id", "sessionId"),
                        ("tool_name", "toolName"), ("tool_input", "toolInput"),
                        ("tool_use_id", "toolUseId"), ("is_interrupt", "isInterrupt")):
        if name not in result and alias in data:
            result[name] = data[alias]
    kind = result.get("tool_name")
    result["tool_name"] = {"write":"Write", "edit":"Edit", "multi_edit":"MultiEdit",
                           "ApplyPatch":"apply_patch"}.get(kind, kind)
    inp = result.get("tool_input")
    if isinstance(inp, dict):
        inp = dict(inp)
        for key, alias in (("file_path","filePath"), ("old_string","oldString"),
                           ("new_string","newString"), ("replace_all","replaceAll")):
            if key not in inp and alias in inp:
                inp[key] = inp[alias]
        if result["tool_name"] == "apply_patch":
            inp["command"] = inp.get("patch") or inp.get("input") or inp.get("command")
        result["tool_input"] = inp
    # Never verify a new adapter's edit without a matching call identity.
    if not result.get("tool_use_id"):
        result.pop("tool_input", None)
    return result


class ZCode(Adapter):
    def detected(self):
        return self.path.parent.parent.is_dir() or super().detected()

    def translate(self, data):
        # Stop has a session identifier but no guaranteed turn identifier.
        return dict(tool_data(data), turn_id="")

    def group(self, event):
        item = {"type":"process", "command":sys.executable, "enabled":True,
                "args":["-I", "-B", "-X", "utf8", str(SCRIPT), MARK, self.key],
                "timeoutMs":30000}
        group = {"hooks":[item]}
        if event in ("PreToolUse", "PostToolUse", "PostToolUseFailure"):
            group["matcher"] = "Write|Edit|MultiEdit|ApplyPatch|Bash|PowerShell|Shell|NotebookEdit"
        return group

    def ready(self, raw):
        hooks = parse(raw).get("hooks", {})
        return (hooks.get("enabled") is True and
                all(self.group(k) in hooks.get("events", {}).get(k, []) for k in self.events))

    def plan(self, raw, install, policy):
        config = parse(raw)
        if not install and self.key not in policy:
            return raw
        hooks = config.setdefault("hooks", {})
        require(isinstance(hooks, dict), "Invalid ZCode hooks.")
        events = hooks.setdefault("events", {})
        require(isinstance(events, dict), "Invalid ZCode events.")
        if install:
            require(hooks.get("enabled") is True or not any(events.values()),
                    "ZCode has disabled hooks. Review and enable them in ZCode before installing.")
            policy.setdefault("zcode_prior", {"created":raw is None, "enabled":hooks.get("enabled"),
                                              "hooks":"hooks" in parse(raw),
                                              "events":"events" in parse(raw).get("hooks", {})})
            hooks["enabled"] = True
        for name in self.events:
            groups = events.get(name, [])
            require(isinstance(groups, list), "Invalid ZCode hooks for " + name)
            kept = []
            for group in groups:
                require(isinstance(group, dict) and isinstance(group.get("hooks"),list),
                        "Invalid ZCode hook group.")
                other = [item for item in group["hooks"] if not
                         (isinstance(item, dict) and isinstance(item.get("args"),list)
                          and item["args"][-2:] == [MARK,self.key])]
                if other or not group["hooks"]:
                    kept.append(dict(group, hooks=other))
            if install:
                kept.append(self.group(name))
            if kept:
                events[name] = kept
            else:
                events.pop(name, None)
        if not install:
            saved = policy.pop("zcode_prior", {})
            if not events:
                if not saved.get("events"):
                    hooks.pop("events", None)
                if saved.get("enabled") is None:
                    hooks.pop("enabled", None)
                else:
                    hooks["enabled"] = saved["enabled"]
                if not hooks and not saved.get("hooks"):
                    config.pop("hooks", None)
            if not config and saved.get("created"):
                return None
        return raw if config == parse(raw) else encode(config)


class DSH(Adapter):
    """Manage one checksummed block in the home-level Cordis patch list."""
    start = b"# git-task-history:begin "
    end = b"# git-task-history:end\n"

    def translate(self, data):
        return tool_data(data)

    def block(self):
        spec = {"id":"git-task-history", "name":SCRIPT.with_name("dsh.mjs").as_uri(),
                "config":{"python":sys.executable}}
        row = ("- insert: " + json.dumps([spec], ensure_ascii=True) + "\n").encode()
        return self.start + hashlib.sha256(row).hexdigest().encode() + b"\n" + row + self.end

    def ready(self, raw):
        return bool(raw and raw.replace(b"\r\n", b"\n").count(self.block()) == 1)

    def plan(self, raw, install, policy):
        if not install and self.key not in policy:
            return raw
        value = raw or b""
        value.decode("utf-8")
        mark = self.start
        end = self.end.rstrip()
        require(value.count(mark) == value.count(end) <= 1, "Check DSH managed block markers.")
        if mark in value:
            a = value.index(mark)
            b = value.index(end) + len(end)
            require((not a or value[a-1:a] == b"\n") and value[b:b+1] in (b"",b"\r",b"\n"),
                    "Check DSH managed block boundaries.")
            block = value[a:b].replace(b"\r\n", b"\n").split(b"\n")
            require(len(block) == 3 and block[0] == mark + hashlib.sha256(block[1] + b"\n").hexdigest().encode(),
                    "DSH registration was edited. Review the managed block first.")
            if install:
                return value[:a] + self.block().rstrip() + value[b:]
            tail = value[b:].removeprefix(b"\r\n") if value[b:].startswith(b"\r\n") else value[b:].removeprefix(b"\n")
            prior = policy.pop("dsh_patch", {})
            head = value[:a]
            if not tail and digest_bytes(head) == prior.get("prefix"):
                if prior.get("newline"):
                    head = head[:-1]
                if prior.get("empty"):
                    head = prior["empty"].encode()
                if not head and prior.get("created"):
                    return None
            return head + tail
        if not install:
            policy.pop("dsh_patch", None)
            return raw
        # Do not reserialize YAML. Leave custom tags, comments and quoting intact.
        empty = value if value.strip() == b"[]" else b""
        if empty:
            value = b""
        content = [r for r in value.splitlines() if r.strip() and not r.lstrip().startswith(b"#")]
        require(not content or (content[0].startswith(b"- ") and
                not any(r.startswith((b"---",b"...")) for r in content)),
                "DSH patch must be a single YAML block list. Existing file unchanged.")
        require(b"git-task-history" not in value, "Check existing DSH registration first.")
        newline = bool(value and not value.endswith(b"\n"))
        prefix = value + (b"\n" if newline else b"")
        policy["dsh_patch"] = dict(prefix=digest_bytes(prefix), newline=newline,
                                   empty=empty.decode(), created=raw is None)
        return prefix + self.block()


def digest_bytes(value):
    return hashlib.sha256(value).hexdigest()


TOOLS = {"PreToolUse":"begin", "PostToolUse":"edit", "Stop":"completed"}
DSH_HOME = Path(os.environ.get("DSH_HOME") or HOME / ".dsh").expanduser().resolve()
ADAPTERS = {a.key:a for a in (
    Adapter("codex", "Codex", CODEX / "hooks.json", dict(TOOLS, Interrupt="interrupted")),
    Adapter("claude", "Claude Code", CLAUDE / "settings.json",
            dict(TOOLS, StopFailure="error", Interrupt="interrupted")),
    Adapter("cursor", "Cursor", CURSOR / "hooks.json",
            {"beforeSubmitPrompt":"begin", "afterFileEdit":"edit", "stop":"completed"}, ("cursor-agent",)),
    ZCode("zcode", "ZCode", HOME / ".zcode" / "cli" / "config.json",
          dict(TOOLS, UserPromptSubmit="begin", PostToolUseFailure="failed-call")),
    DSH("dsh", "DSH", DSH_HOME / "cordis.patch.yml",
        dict(TOOLS, Interrupt="interrupted", StopFailure="error")),
)}
