"""Coordinate independent local agents through a single per-worktree lock."""
from platform_utils import lock_file, replace
import json
import os
from pathlib import Path
import tempfile
import time

from evidence import groups, observe, overlay
from history import Stop, emit, diff, require, History, create, digest, document, git, line, paths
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
    from adapters import encode
    write_bytes(path, encode(data))


def write_bytes(path, data):
    if data is None:
        path.unlink(missing_ok=True)
        return
    with tempfile.NamedTemporaryFile("wb", dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        replace(tmp, path)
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


def pin(batch):
    return "refs/worktree/task-pending/" + batch["id"]


def window(h, key):
    batch = begin(h, key)
    batch.update(id=digest(h.ref, key, batch["time"])[:16], sessions={}, members={},
                 writes={}, calls={}, ambiguous={})
    # A tree mentioned only in a JSON file can be pruned by Git.
    git("update-ref", pin(batch), batch["tree"], "0" * len(h.head))
    return batch


def close_window(state, batch):
    state.unlink(missing_ok=True)
    if batch.get("id"):
        git("update-ref", "-d", pin(batch), batch["tree"])


def commits_between(start, end):
    if start == end:
        return {}
    rows = line("rev-list", "--parents", "--reverse", start + ".." + end).splitlines()
    commits = {}
    parent = start
    for row in rows:
        oid, *parents = row.split()
        if parents != [parent]:
            return None
        commits[oid] = paths("diff", "--no-renames", "--name-only", parent, oid)
        parent = oid
    return commits if parent == end else None


def current_tree(h, batch):
    old = set(batch["existing"])
    include = sorted(p for p in paths("ls-files", "--others", "--exclude-standard")
                     if digest(p) not in old and eligible(p))
    tree = h.snapshot(include)
    added = paths("diff", "--name-only", "--no-renames", "--diff-filter=A", batch["tree"], tree)
    require(not any(digest(p) in old for p in added), "An existing untracked file lacks a baseline.")
    return tree, include


def finish(h, batch, recovered=False, expected=None):
    if h.ref != batch["ref"]:
        return "branch-changed"
    if h.tip != batch["tip"] or h.open:
        return "history-changed"
    commits = commits_between(batch["head"], h.head)
    if commits is None:
        return "head-changed"
    before = batch["tree"]
    after, extra = current_tree(h, batch)
    require(expected is None or after == expected, "Stale recovery preview.")
    if before == after:
        return "no-eligible-change"
    changed = paths("diff", "--name-only", "--no-renames", before, after)
    plan = groups(batch, changed, after)
    # Compose each delta on its predecessor so export/undo isolate that writer.
    pieces = []
    tree = before
    try:
        for key, updates in plan or []:
            next_tree = overlay(tree, updates)
            if tree != next_tree:
                pieces.append((key, tree, next_tree))
            tree = next_tree
    except Stop:
        tree = None
    if tree != after:
        pieces = [("mixed", before, after)]
    parent = h.tip or create(line("rev-parse", batch["head"] + "^{tree}"), "",
                             document("base", "Initial HEAD", head=batch["head"]))
    for key, original, result in pieces:
        member = batch["members"].get(key)
        host = member["host"] if member else None
        actor = ACTORS[host] if host else ("Mixed" if key == "mixed" else "Unverified")
        if member and member.get("source"):
            actor += " (" + member["source"] + ")"
        outcome = member.get("outcome", "interrupted") if member else "unverified"
        if not member and len(batch["members"]) == 1:
            outcome = next(iter(batch["members"].values())).get("outcome", "interrupted")
        names = paths("diff", "--name-only", "--no-renames", original, result)
        label = ", ".join(Path(p).name for p in sorted(names)[:3])
        label = "".join(c if c.isprintable() else " " for c in label)[:110].strip() or "Change"
        if outcome != "completed":
            label = outcome.capitalize() + " | " + label
        linked = [oid for oid, files in commits.items() if files & names]
        start = create(original, parent, document("start", label, actor, head=batch["head"]))
        parent = create(result, start, document(
            "task", label, actor, turn=key, automatic=True, provider=host, head=h.head,
            outcome=outcome, commits=linked, uncertain=not member, recovered=recovered,
            window=batch["id"], evidence="verified-edit" if member else key,
            participants=sorted({m["host"] for m in batch["members"].values()})))
    h.check()
    require(current_tree(h, batch)[0] == after, "Files changed while recording.")
    git("update-ref", h.ref, parent, h.tip or "0" * len(parent))
    batch["published"] = parent
    batch["verified"] = [batch["members"][key]["host"] for key, _, _ in pieces if key in batch["members"]]
    return "captured"


def permitted(host, cwd, scope):
    if host == "codex":
        trust = codex_trust(cwd)
        if trust is False:
            return False
        if scope is None:
            return trust is True
    return any(cwd.is_relative_to(folder) for folder in (scope or []))


def archive(state, batch, reason):
    # A changed branch or rewritten HEAD must not cause a second branch's
    # changes to be attributed to the original writer.
    batch["blocked"] = reason
    file = state.with_suffix("." + batch["id"] + ".pending")
    atomic(file, batch)
    state.unlink(missing_ok=True)


def seal(h, state, batch, recovered=False):
    result = finish(h, batch, recovered)
    if result in ("head-changed", "branch-changed"):
        archive(state, batch, result)
    else:
        close_window(state, batch)
    if result == "captured":
        for host in set(batch["verified"]):
            save_health(Path.cwd(), host, "captured")
    return result


def advance(event, state):
    batch = read_json(state)
    now = time.time()
    key = event.session
    if not batch and event.action != "begin":
        return "no-start"
    h = History()
    if batch and not batch.get("id"):
        # Carry an old v0.3 baseline forward without treating old labels as proof.
        batch.update(id=digest(batch["tree"], batch["time"])[:16], sessions={}, members={},
                     calls={}, writes={}, ambiguous={})
        git("update-ref", pin(batch), batch["tree"])
        archive(state, batch, "legacy")
        batch = {}
    previous = batch.get("sessions", {}).get(key)
    turn = batch.get("members", {}).get(previous, {}).get("turn")
    expired = bool(batch and now - batch["time"] > TTL)
    rollover = event.action == "begin" and turn and event.turn and event.turn != turn
    if batch and (expired or (rollover and len(batch["sessions"]) == 1)):
        seal(h, state, batch, recovered=True)
        h = History()
        batch = {}
        if event.action != "begin":
            return "timeout"
    if event.action == "begin":
        if not batch:
            if h.open:
                return "manual-active"
            batch = window(h, event.turn or digest(key, now))
        if batch["ref"] != h.ref:
            return "branch-changed"
        sessions = batch["sessions"]
        if rollover and key in sessions:
            batch["members"][sessions.pop(key)]["outcome"] = "interrupted"
        new_member = key not in sessions
        if new_member:
            owner = digest(key, event.turn, now)
            sessions[key] = owner
            batch["members"][owner] = dict(host=event.host, turn=event.turn, source=event.source)
        observe(batch, event, sessions[key], eligible)
        atomic(state, batch)
        return "parallel" if len(sessions) > 1 else "started" if new_member else "in-progress"

    if not batch or key not in batch["sessions"]:
        return "no-start"
    owner = batch["sessions"][key]
    member = batch["members"][owner]
    if member["turn"] and event.turn and member["turn"] != event.turn:
        return "turn-mismatch"
    if event.action == "edit":
        if batch["ref"] != h.ref:
            return "branch-changed"
        observe(batch, event, owner, eligible)
        atomic(state, batch)
        return "edit-observed"
    member["outcome"] = event.action
    del batch["sessions"][key]
    if batch["sessions"]:
        atomic(state, batch)
        return "waiting"
    result = seal(h, state, batch)
    if result == "captured" and event.host not in batch["verified"]:
        return "unverified"
    return result


def recover(h, args):
    root = Path.cwd()
    state = STATE / (digest(str(root)) + ".json")
    if not STATE.exists():
        print("No pending windows.")
        return
    with state.with_suffix(".lock").open("a") as lock:
        lock_file(lock)
        h.check()
        windows = [(p, read_json(p)) for p in [state, *sorted(STATE.glob(state.stem + ".*.pending"))]
                   if p.exists()]
        if args.cmd == "pending":
            if not windows:
                print("No pending windows.")
            for path, batch in windows:
                if "id" not in batch:
                    print("Pending v0.3 window. Run the upgraded hooks once to migrate it.")
                    continue
                hosts = sorted({ACTORS[m["host"]] for m in batch["members"].values()})
                print(batch["id"], batch.get("blocked", "unfinished"), batch["ref"],
                      ", ".join(hosts) or "unknown", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(batch["time"])))
                if batch["ref"] == h.ref and commits_between(batch["head"], h.head) is not None:
                    tree, _ = current_tree(h, batch)
                    emit(git("diff", "--stat", "--no-ext-diff", "--no-textconv", batch["tree"], tree))
            return
        matches = [(p,b) for p,b in windows if b.get("id") == args.id]
        require(len(matches) == 1, "Choose the exact window ID from pending.")
        path, batch = matches[0]
        require(not h.open, "Finish the manual task first.")
        print("Selected window", args.id, args.mode, "after all writers stop.")
        if args.mode == "discard":
            code = digest(batch, args.mode, h.ref, h.tip, h.head)[:20]
            print("Close this window only. All files and commits stay in place.")
        else:
            require(h.ref == batch["ref"] and h.tip == batch["tip"],
                    "Branch or history changed. Review the original branch before recovery.")
            require(commits_between(batch["head"], h.head) is not None, "Commit ancestry changed.")
            tree, extra = current_tree(h, batch)
            if args.mode == "restore":
                require(h.head == batch["head"], "HEAD moved. Save and preview undo instead.")
                if h.change(args, dict(tree=batch["tree"], extra=extra, window=batch)):
                    close_window(path, batch)
                return
            emit(diff(batch["tree"], tree))
            code = digest(batch, args.mode, h.head, tree, git("ls-files","--stage","-z").hex())[:20]
        if not args.apply:
            print("Preview only. To apply, repeat with --apply", code)
            return
        require(args.apply == code, "Stale recovery preview.")
        if args.mode == "save":
            result = finish(h, batch, recovered=True, expected=tree)
            require(result in ("captured", "no-eligible-change"), result)
            print(result, batch.get("published", "")[:12])
        close_window(path, batch)


def health_path(root, host):
    return STATE / (digest(str(root)) + "." + host + ".health.json")


def save_health(root, host, result, event=None):
    # One fixed-size record per worktree and host. Do not save payloads,
    # exception messages, paths, tool arguments or user prompts.
    path = health_path(root, host)
    try:
        info = read_json(path)
        # Duplicate terminal deliveries have no pending start. Keep the first
        # outcome, but never coalesce distinct turns or missing Claude IDs.
        if event and event.action not in ("begin", "edit") and event.turn:
            key = digest(event.session, event.turn)
            if result == "no-start" and info.get("last_stop") == key:
                return
            info["last_stop"] = key
        now = int(time.time())
        info.update(event=now, result=result)
        if result == "captured":
            info["capture"] = now
        elif result not in ("started", "in-progress", "no-eligible-change", "parallel", "waiting", "edit-observed", "unverified"):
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
        lock_file(lock)
        try:
            outcome = advance(event, state)
        except Exception:
            save_health(root, event.host, "record-error", event)
            raise
        save_health(root, event.host, outcome, event)
