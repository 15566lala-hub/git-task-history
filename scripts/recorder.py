"""Coordinate independent local agents through a single per-worktree lock."""
import fcntl
import json
import os
from pathlib import Path
import tempfile
import time

from history import History, create, digest, document, git, line, paths
from hosts import ACTORS, HOME, codex_trust

STATE = HOME / ".local" / "state" / "git-task-history"
POLICY = STATE / "projects.json"
TTL = 12 * 3600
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
    if h.ref != pending["ref"]:
        return "branch-changed"
    if h.head != pending["head"]:
        return "head-changed"
    if h.tip != pending["tip"]:
        return "history-changed"
    old = set(pending["existing"])
    new = paths("ls-files", "--others", "--exclude-standard")
    include = [p for p in new if digest(p) not in old and eligible(p)]
    before = pending["tree"]
    after = h.snapshot(include)
    if before == after:
        return "no-eligible-change"
    added = paths("diff", "--name-only", "--no-renames", "--diff-filter=A", before, after)
    if any(digest(p) in old for p in added):
        return "no-baseline"
    changed = sorted(paths("diff", "--name-only", "--no-renames", before, after))
    label = ", ".join(Path(name).name for name in changed[:3])
    label = "".join(c if c.isprintable() else " " for c in label)[:110]
    if len(changed) > 3:
        label += f" +{len(changed)-3}"
    if event.action != "completed":
        label = event.action.capitalize() + " | " + label
    actor = ACTORS[event.host]
    # Publish both snapshots in one ref update. A manual record wins any race.
    parent = h.tip
    if not parent:
        parent = create(line("rev-parse", "HEAD^{tree}"), "",
                        document("base", "Initial HEAD", head=h.head))
    start = create(before, parent, document("start", label, actor, head=h.head))
    task = create(after, start, document("task", label, actor, head=h.head,
                                        turn=pending["turn"], automatic=True,
                                        provider=event.host, outcome=event.action))
    h.check()
    git("update-ref", h.ref, task, h.tip or "0" * len(task))
    return "captured"


def permitted(host, cwd, scope):
    if host == "codex":
        trust = codex_trust(cwd)
        if trust is False:
            return False
        if scope is None:
            return trust is True
    return any(cwd.is_relative_to(folder) for folder in (scope or []))


def advance(event, state):
    pending = read_json(state)
    now = time.time()
    expired = bool(pending and now - pending["time"] > TTL)
    if expired:
        state.unlink(missing_ok=True)
        pending = {}

    key = event.session
    if event.action == "begin":
        if not pending:
            h = History()
            if h.open:
                return "manual-active"
            snapshot = begin(h, event.turn or digest(key, now))
            snapshot["sessions"] = {key: event.turn}
            atomic(state, snapshot)
            return "started-after-timeout" if expired else "started"
        sessions = pending["sessions"]
        if key in sessions:
            previous = sessions[key]
            if not event.turn or not previous or event.turn == previous:
                return "in-progress"
            # A new turn appeared before the previous stop. Drop the ambiguous
            # interval, then allow the next completed turn to start afresh.
        sessions[key] = event.turn
        pending["mixed"] = True
        atomic(state, pending)
        return "overlap"

    if not pending or key not in pending["sessions"]:
        return "timeout" if expired else "no-start"
    started = pending["sessions"][key]
    if started and event.turn and started != event.turn:
        return "turn-mismatch"
    del pending["sessions"][key]
    if pending["sessions"]:
        atomic(state, pending)
        return "overlap"
    state.unlink(missing_ok=True)
    if pending.get("mixed"):
        return "overlap"
    h = History()
    if h.open:
        return "manual-active"
    return finish(h, pending, event)


def health_path(root, host):
    return STATE / (digest(str(root)) + "." + host + ".health.json")


def remember(root, event, result):
    # One fixed-size record per worktree and host. Do not save payloads,
    # exception messages, paths, tool arguments or user prompts.
    path = health_path(root, event.host)
    try:
        info = read_json(path)
        # Duplicate terminal deliveries have no pending start. Keep the first
        # outcome, but never coalesce distinct turns or missing Claude IDs.
        if event.action != "begin" and event.turn:
            key = digest(event.session, event.turn)
            if result == "no-start" and info.get("last_stop") == key:
                return
            info["last_stop"] = key
        now = int(time.time())
        info.update(event=now, result=result)
        if result == "captured":
            info["capture"] = now
        elif result not in ("started", "in-progress", "no-eligible-change"):
            info.update(skip=now, reason=result)
        atomic(path, info)
    except (OSError, ValueError, AttributeError):
        pass


def record(event, legacy=False):
    if event is None:
        return
    policy = read_json(POLICY)
    if event.host not in policy and not legacy:
        return
    scope = policy.get(event.host)
    if not permitted(event.host, event.cwd, scope):
        return
    os.chdir(event.cwd)
    root = Path(line("rev-parse", "--show-toplevel")).resolve()
    if not event.cwd.is_relative_to(root) or not permitted(event.host, root, scope):
        return
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    state = STATE / (digest(str(root)) + ".json")
    with state.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            outcome = advance(event, state)
        except Exception:
            remember(root, event, "record-error")
            raise
        remember(root, event, outcome)
