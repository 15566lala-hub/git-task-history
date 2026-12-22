#!/usr/bin/env python3
"""Opt-in local Codex hooks. Install with Python 3.11+ on macOS or Linux."""
import argparse
import contextlib
import fcntl
import json
import os
from pathlib import Path
import shlex
import sys
import tempfile
import time
import tomllib

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
from history import History, Stop, create, digest, document, git, line, paths, require

HOME = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser().resolve()
HOOKS = HOME / "hooks.json"
STATE = HOME / "git-task-history"
EVENTS = ("PreToolUse", "Stop", "Interrupt")
MARK = "--git-task-history-hook-v1"
CODE = set("c cc cpp cs css dart ex go h hpp html java js jsx json kt kts lua m md mm php py rb rs scala sh sql swift toml ts tsx vue xml yaml yml ets".split())
OMIT = {"node_modules", "build", "out", "vendor", "dist", "target", "coverage", "generated"}
PRIVATE = ("secret", "credential", "password", "private_key", "api_key", "token.", "keyfile")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def atomic(path, data):
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8") as f:
        tmp = Path(f.name)
        try:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def entry(event):
    command = shlex.join([sys.executable, "-I", "-B", str(HERE), MARK])
    group = {"hooks": [{"type": "command", "command": command,
                        "timeout": 3 if event == "Interrupt" else 30}]}
    if event == "PreToolUse":
        group["matcher"] = "^(Bash|apply_patch)$"
    return group


def ours(item):
    return (item.get("type") == "command" and
            item.get("command", "").endswith(" " + MARK))


def configure(config, install):
    hooks = config.setdefault("hooks", {})
    for event in EVENTS:
        groups = []
        for group in hooks.get(event, []):
            original = group["hooks"]
            keep = [item for item in original if not ours(item)]
            if keep or not original:
                groups.append({**group, "hooks": keep})
        if install:
            groups.append(entry(event))
        if groups:
            hooks[event] = groups
        else:
            hooks.pop(event, None)
    return config


def setup(mode):
    require(not HOOKS.is_symlink(), "Refusing to replace a symlinked hooks.json.")
    original = HOOKS.read_bytes() if HOOKS.exists() else None
    config = json.loads(original) if original is not None else {}
    if mode == "status":
        for event in EVENTS:
            present = entry(event) in config.get("hooks", {}).get(event, [])
            print(event, "configured" if present else "missing or different")
        print("Check trust in Codex. A successful capture appears in history.py list.")
        return
    if mode == "uninstall" and original is None:
        return
    if mode == "uninstall" and "hooks" not in config:
        return
    new = configure(config, mode == "install")
    if new != (json.loads(original) if original else {}):
        HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
        require((HOOKS.read_bytes() if HOOKS.exists() else None) == original,
                "hooks.json changed. Try again.")
        atomic(HOOKS, new)
    print("Review the three hooks in Codex, then start a new local session."
          if mode == "install" else "Hooks removed. Start a new session.")


def trusted(cwd, projects):
    # A more specific deny overrides trust inherited from a parent workspace.
    for parent in (cwd, *cwd.parents):
        level = projects.get(str(parent), {}).get("trust_level")
        if level is not None:
            return level == "trusted"
    return False


def eligible(name):
    p = Path(name)
    return (not p.is_absolute() and p.suffix.lower()[1:] in CODE and
            not any(x.startswith(".") or x.lower() in OMIT for x in p.parts) and
            not any(word in name.lower() for word in PRIVATE) and
            not p.is_symlink() and p.is_file() and p.stat().st_size <= 1024 * 1024)


def begin(h, key):
    return {"turn": key, "head": h.head, "ref": h.ref, "tip": h.tip,
            "time": time.time(), "tree": h.snapshot(),
            "existing": [digest(p) for p in paths("ls-files", "--others", "--exclude-standard")]}


def finish(h, pending, event):
    if (h.head, h.ref, h.tip) != (pending["head"], pending["ref"], pending["tip"]):
        return
    old = set(pending["existing"])
    new = paths("ls-files", "--others", "--exclude-standard")
    include = [p for p in new if digest(p) not in old and eligible(p)]
    before = pending["tree"]
    after = h.snapshot(include)
    if before == after:
        return
    added = paths("diff", "--name-only", "--no-renames", "--diff-filter=A", before, after)
    if any(digest(p) in old for p in added):
        return
    changed = sorted(paths("diff", "--name-only", "--no-renames", before, after))
    label = ", ".join(Path(name).name for name in changed[:3])
    label = "".join(c if c.isprintable() else " " for c in label)[:110]
    if len(changed) > 3:
        label += f" +{len(changed)-3}"
    if event == "Interrupt":
        label = "Interrupted | " + label
    # Publish both snapshots in one ref update. A manual record wins any race.
    parent = h.tip
    if not parent:
        parent = create(line("rev-parse", "HEAD^{tree}"), "",
                        document("base", "Initial HEAD", head=h.head))
    start = create(before, parent, document("start", label, "Codex", head=h.head))
    task = create(after, start, document("task", label, "Codex", head=h.head,
                                        turn=pending["turn"], automatic=True))
    h.check()
    git("update-ref", h.ref, task, h.tip or "0" * len(task))


def handle(h, key, event, state):
    now = time.time()
    pending = read_json(state)
    if pending and now - pending["time"] > 12 * 3600:
        state.unlink(missing_ok=True)
        pending = {}
    if event == "PreToolUse":
        if h.open:
            return
        if not pending:
            atomic(state, begin(h, key))
        elif key not in pending.get("overlap", [pending["turn"]]):
            keys = pending.get("overlap", [pending["turn"]])
            atomic(state, {**pending, "overlap": keys + [key]})
        return
    if not pending:
        return
    if "overlap" in pending:
        remaining = [t for t in pending["overlap"] if t != key]
        if remaining:
            atomic(state, {**pending, "overlap": remaining})
        else:
            state.unlink(missing_ok=True)
        return
    if key != pending["turn"]:
        return
    state.unlink(missing_ok=True)
    if not h.open:
        finish(h, pending, event)


def hook(payload):
    event = payload.get("hook_event_name")
    if event not in EVENTS or not all(payload.get(k) for k in ("session_id", "turn_id", "cwd")):
        return
    if not Path(payload["cwd"]).is_absolute():
        return
    cwd = Path(payload["cwd"]).resolve()
    config = tomllib.loads((HOME / "config.toml").read_text(encoding="utf-8"))
    projects = config.get("projects", {})
    if not trusted(cwd, projects):
        return
    os.chdir(cwd)
    root = Path(line("rev-parse", "--show-toplevel")).resolve()
    if not trusted(root, projects) or not cwd.is_relative_to(root):
        return
    STATE.mkdir(mode=0o700, exist_ok=True)
    state = STATE / (digest(str(root)) + ".json")
    key = digest(payload["session_id"], payload["turn_id"])
    with state.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if event == "PreToolUse":
            active = read_json(state)
            if (active and key in active.get("overlap", [active["turn"]])
                    and time.time() - active["time"] <= 12 * 3600):
                return
        elif not state.exists():
            return
        handle(History(), key, event, state)


if __name__ == "__main__":
    if sys.argv[1:] == [MARK]:
        # Never gate the user's tools on a history capture.
        try:
            hook(json.load(sys.stdin))
        except (Stop, OSError, ValueError, TypeError, KeyError):
            pass
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("mode", choices=["install", "status", "uninstall"])
        try:
            setup(parser.parse_args().mode)
        except (Stop, OSError, ValueError, TypeError, KeyError) as exc:
            sys.exit(f"Setup stopped: {exc}")
