#!/usr/bin/env python3
"""Git Task History v0.5.0. Local hooks for Windows, macOS and Linux, Python 3.11+."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
from history import Stop, line, require
from hosts import ACTORS, CLAUDE, EVENTS, FILES, HOME, LEGACY, MARK, entry, normalize
from recorder import POLICY, STATE, TTL, atomic, health_path, permitted, read_json, record
from history import digest
from platform_utils import link_skill, linked, unlink_skill, utf8

SKILL = HERE.parent.parent
CLAUDE_LINK = CLAUDE / "skills" / "git-task-history"


def owns(item, host):
    if not isinstance(item, dict):
        return False
    cmd = item.get("command")
    return isinstance(cmd, str) and (cmd.endswith(" " + MARK + " " + host)
                                     or (host == "codex" and cmd.endswith(" " + LEGACY)))


def configure(config, host, install):
    if "hooks" not in config and not install:
        return
    if host == "cursor":
        require(config.get("version", 1) == 1, "Unsupported Cursor hook format.")
        if install:
            config["version"] = 1
    hooks = config.setdefault("hooks", {})
    require(isinstance(hooks, dict), "Expected a hooks object.")
    had_hooks = bool(hooks)
    for name in EVENTS[host]:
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
            keep.append(entry(host, name, HERE))
        if keep:
            hooks[name] = keep
        else:
            hooks.pop(name, None)
    if not install and had_hooks and not hooks:
        config.pop("hooks", None)


def current(path):
    require(not path.is_symlink(), f"Refusing to replace symlinked configuration: {path}")
    return path.read_bytes() if path.exists() else None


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


def selected(options, policy):
    if options.host:
        return list(dict.fromkeys(options.host))
    if options.mode != "install":
        return list(FILES)
    hosts = [host for host, path in FILES.items()
             if host in policy or path.parent.is_dir() or shutil.which(host)
             or (host == "cursor" and shutil.which("cursor-agent"))]
    require(hosts, "No hosts detected. Use --host codex, --host claude or --host cursor.")
    return hosts


def save(changes):
    # Parse every config before changing any. Avoid overwriting a concurrent edit.
    done = []
    try:
        for path, raw, updated in changes:
            if updated == parse(raw):
                continue
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            require(current(path) == raw, f"{path} changed. Retry setup.")
            atomic(path, updated)
            done.append((path, raw, updated))
    except BaseException:
        for path, raw, updated in reversed(done):
            if parse(current(path)) == updated:
                if raw is None:
                    path.unlink()
                else:
                    atomic(path, parse(raw))
        raise


def roots(options):
    result = set()
    for name in options.trust or []:
        path = Path(name).expanduser().resolve()
        require(path.is_dir() and path not in (Path("/"), HOME.resolve()),
                "Choose a specific trusted project or development folder.")
        result.add(str(path))
    return sorted(result)


def configured(host, config, policy):
    return (host in policy and (host != "cursor" or config.get("version") == 1) and
            all(entry(host, name, HERE) in config.get("hooks", {}).get(name, [])
                for name in EVENTS[host]))


HINTS = {
    "head-changed": "Nonlinear HEAD change. Check pending on the original branch.",
    "branch-changed": "Branch changed. Check pending on the original branch.",
    "history-changed": "History moved during capture. Check manual operations.",
    "manual-active": "Finish or cancel the manual task.",
    "overlap": "Overlapping turns. Retry in separate worktrees.",
    "no-start": "Unmatched stop. Check start hooks or a duplicate stop.",
    "no-baseline": "Existing untracked file. Use manual --include.",
    "timeout": "Recording window expired.",
    "started-after-timeout": "Previous recording window expired.",
    "turn-mismatch": "Stop belongs to another turn.",
    "record-error": "Check Git status, conflicts, permissions and workspace support.",
    "no-eligible-change": "No eligible file changes. Check ignored or excluded files.",
}


def stamp(value):
    return datetime.fromtimestamp(value).astimezone().isoformat(timespec="seconds") if value else "never"


def doctor(options):
    root = Path(line("rev-parse", "--show-toplevel")).resolve()
    policy = parse(current(POLICY))
    print("Git Task History v0.5.0 |", root)
    print("Configuration and observed events only. Verify hook approval in each client.")
    pending = read_json(STATE / (digest(str(root)) + ".json"))
    if pending:
        age = datetime.now().timestamp() - pending["time"]
        print("Pending window:", pending.get("id", "legacy"), "expired" if age > TTL else
              "parallel" if len(pending.get("sessions", {})) > 1 else "unfinished", "Use history.py pending.")
    parked = list(STATE.glob(digest(str(root)) + ".*.pending"))
    if parked:
        print("Parked windows:", len(parked), "Use history.py pending.")
    for host in selected(options, policy):
        try:
            config = parse(current(FILES[host]))
            ok = configured(host, config, policy)
            scope = host in policy and permitted(host, root, policy.get(host, []))
            info = read_json(health_path(root, host))
            print(ACTORS[host] + ":", "configured" if ok else "missing or different",
                  "|", "in scope" if scope else "out of scope or explicitly untrusted")
            print("  Last event", stamp(info.get("event")), info.get("result", "unobserved"))
            print("  Last capture", stamp(info.get("capture")))
            if info.get("reason"):
                reason = info["reason"]
                print("  Last skip", stamp(info["skip"]), reason, HINTS.get(reason, ""))
            if info.get("result") == "no-eligible-change":
                print(" ", HINTS["no-eligible-change"])
            if not ok:
                print("  Review the host config and rerun install if authorized.")
            elif not scope:
                print("  Check project scope and trust settings.")
            elif not info.get("capture"):
                print("  Verify trust and complete one tracked edit in a new session.")
        except (Stop, OSError, ValueError, AttributeError, TypeError, KeyError):
            print(ACTORS[host] + ": unreadable configuration or diagnostics. Check files and permissions.")


def setup(options):
    if options.mode == "doctor":
        doctor(options)
        return
    policy_raw = current(POLICY)
    policy = parse(policy_raw)
    hosts = selected(options, policy)
    install = options.mode == "install"
    scope = roots(options)
    require(install or not scope, "--trust belongs to install.")
    # Without an explicit folder, default to the project being worked on.
    if install and not scope:
        default = line("rev-parse", "--show-toplevel", codes=(0, 128))
        if default and Path(default).resolve() not in (SKILL, HOME.resolve(), Path("/")):
            scope = [str(Path(default).resolve())]
        else:
            require(all(policy.get(h) for h in hosts),
                    "Run install from your project or add --trust /path/to/projects.")
    changes = []
    for host in hosts:
        path = FILES[host]
        raw = current(path)
        config = parse(raw)
        if options.mode == "status":
            state = "configured" if configured(host, config, policy) else "missing or different"
            print(f"{ACTORS[host]}: {state}", *policy.get(host, []))
            continue
        configure(config, host, install)
        changes.append((path, raw, config))
        if install:
            policy[host] = sorted(set(policy.get(host, [])) | set(scope))
        else:
            policy.pop(host, None)
    if options.mode == "status":
        print("Check host trust and confirm a captured task with history.py list.")
        return

    # Claude Code discovers personal skills in its own skills directory.
    link = CLAUDE_LINK
    made_link = False
    remove_link = False
    if "claude" in hosts:
        if install and (link.is_symlink() or link.exists()):
            require(link.resolve() == SKILL, f"Existing Claude skill at {link}. Keep one installation.")
        elif install and link != SKILL:
            link.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            link_skill(link, SKILL)
            policy["managed_claude_link"] = str(link)
            made_link = True
        elif not install:
            remove_link = (policy.pop("managed_claude_link", None) == str(link)
                           and linked(link) and link.resolve() == SKILL)
    changes.append((POLICY, policy_raw, policy))
    try:
        save(changes)
    except BaseException:
        if made_link and linked(link) and link.resolve() == SKILL:
            unlink_skill(link)
        raise
    if remove_link:
        unlink_skill(link)
    print("Configured" if install else "Removed hooks for", ", ".join(ACTORS[h] for h in hosts))
    if install:
        print("Review host trust prompts and start new local sessions.")


def dispatch(host, legacy=False):
    data = {}
    try:
        data = json.load(sys.stdin)
        record(normalize(host, data), legacy)
    except Exception:
        # Keep stdout reserved for host JSON. Never echo private arguments.
        print("Git Task History: skipped this event.", file=sys.stderr)
    if host == "cursor":
        start = isinstance(data, dict) and data.get("hook_event_name") == "beforeSubmitPrompt"
        print(json.dumps({"continue": True} if start else {}))


if __name__ == "__main__":
    utf8()
    if sys.argv[1:] == [LEGACY]:
        dispatch("codex", legacy=True)
    elif len(sys.argv) == 3 and sys.argv[1] == MARK and sys.argv[2] in FILES:
        dispatch(sys.argv[2])
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("mode", choices=["install", "status", "doctor", "uninstall"])
        parser.add_argument("--host", action="append", choices=FILES, help="Repeat to select hosts")
        parser.add_argument("--trust", action="append", metavar="DIR", help="Add a trusted source folder")
        try:
            setup(parser.parse_args())
        except (Stop, OSError, ValueError, TypeError, KeyError) as exc:
            sys.exit(f"Setup stopped: {exc}")
