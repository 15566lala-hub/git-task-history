#!/usr/bin/env python3
"""Git Task History v0.6.0. Local hooks for Windows, macOS and Linux, Python 3.11+."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
from history import Stop, line, require
from adapters import ADAPTERS, CLAUDE, HOME, LEGACY, MARK, encode, parse
from hosts import ACTORS, normalize
from recorder import POLICY, STATE, TTL, write_bytes, health_path, permitted, read_json, record
from history import digest
from platform_utils import link_skill, linked, unlink_skill, utf8

SKILL = HERE.parent.parent
CLAUDE_LINK = CLAUDE / "skills" / "git-task-history"


def current(path):
    require(not path.is_symlink(), f"Refusing to replace symlinked configuration: {path}")
    return path.read_bytes() if path.exists() else None


def selected(options, policy):
    if options.host:
        return list(dict.fromkeys(options.host))
    if options.mode == "uninstall":
        return [k for k in ACTORS if k in policy or
                (k in ("codex", "claude", "cursor") and ADAPTERS[k].path.exists())]
    return [k for k in ACTORS if k in policy or (k in ADAPTERS and ADAPTERS[k].detected())]


def configured(host, raw, policy):
    return host in policy and (host == "generic" or ADAPTERS[host].ready(raw))


def save(changes):
    # Parse every config before changing any. Avoid overwriting a concurrent edit.
    done = []
    try:
        for path, raw, updated in changes:
            if updated == raw:
                continue
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            require(current(path) == raw, f"{path} changed. Retry setup.")
            write_bytes(path, updated)
            done.append((path, raw, updated))
    except BaseException:
        for path, raw, updated in reversed(done):
            if current(path) == updated:
                write_bytes(path, raw)
        raise


def roots(options):
    result = set()
    for name in options.trust or []:
        path = Path(name).expanduser().resolve()
        require(path.is_dir() and path not in (Path("/"), HOME.resolve()),
                "Choose a specific trusted project or development folder.")
        result.add(str(path))
    return sorted(result)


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
    print("Git Task History v0.6.0 |", root)
    if not selected(options, policy):
        print("Skill only. No automatic adapter detected.")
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
            config = None if host == "generic" else current(ADAPTERS[host].path)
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


def instructions():
    # Portable project-rule snippet. The caller chooses whether and where to save it.
    print(f"Read the Git Task History instructions at {SKILL / 'SKILL.md'}.")
    print(f"Run {HERE.with_name('history.py')} with Python 3.11+ from this Git project.")
    print("Before authorized edits without active recording hooks, inspect context. "
          "If idle, start a task using start TASK --actor NAME and keep the [start] ID. "
          "After editing use finish --expect-start ID, adding --include for intended new files. "
          "Never close another writer's task. Check the resulting history and report gaps. "
          "Do not open an edit window for queries or history operations. Preview undo before applying.")


def setup(options):
    if options.mode == "instructions":
        instructions()
        return
    if options.mode == "doctor":
        doctor(options)
        return
    policy_raw = current(POLICY)
    policy = parse(policy_raw)
    hosts = selected(options, policy)
    if not hosts:
        print("Skill only. Use history.py start and finish for assisted recording. No hooks detected.")
        return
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
        adapter = ADAPTERS.get(host)
        raw = current(adapter.path) if adapter else None
        if options.mode == "status":
            state = "configured" if configured(host, raw, policy) else "missing or different"
            print(f"{ACTORS[host]}: {state}", *policy.get(host, []))
            continue
        if adapter:
            changes.append((adapter.path, raw, adapter.plan(raw, install, policy)))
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
    changes.append((POLICY, policy_raw, encode(policy)))
    try:
        save(changes)
    except BaseException:
        if made_link and linked(link) and link.resolve() == SKILL:
            unlink_skill(link)
        raise
    if remove_link:
        unlink_skill(link)
    if install and "generic" in hosts:
        print("External event input enabled. Connect your adapter to auto.py event separately.")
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
    if sys.argv[1:] == ["event"]:
        dispatch("generic")
    elif sys.argv[1:] == [LEGACY]:
        dispatch("codex", legacy=True)
    elif len(sys.argv) == 3 and sys.argv[1] == MARK and sys.argv[2] in ADAPTERS:
        dispatch(sys.argv[2])
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("mode", choices=["install", "status", "doctor", "uninstall", "instructions"])
        parser.add_argument("--host", action="append", choices=ACTORS, help="Repeat to select hosts")
        parser.add_argument("--trust", action="append", metavar="DIR", help="Add a trusted source folder")
        try:
            setup(parser.parse_args())
        except (Stop, OSError, ValueError, TypeError, KeyError) as exc:
            sys.exit(f"Setup stopped: {exc}")
