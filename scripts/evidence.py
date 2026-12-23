"""Validate reported edits against file bytes. Never persist prompts or tool input."""
import os
from pathlib import Path
import tempfile

from history import Stop, digest, git, line, require, valid_path


def entry(tree, name):
    row = git("ls-tree", "-z", tree, "--", name)
    if not row:
        return None
    mode, kind, oid = row.split(b"\t", 1)[0].decode().split()
    require(kind == "blob" and mode in ("100644", "100755"), "Unsupported entry.")
    return [mode, oid]


def patch_operations(command):
    current = None
    for row in command.splitlines():
        if row.startswith("*** "):
            current = None
            for action in ("Update", "Add", "Delete"):
                prefix = f"*** {action} File: "
                if row.startswith(prefix):
                    current = []
                    yield row[len(prefix):], (action, current)
        elif current is not None:
            current.append(row)


def operations(event):
    data = event.payload
    if event.host == "cursor":
        if event.action == "edit":
            yield data.get("file_path"), ("Edit", data.get("edits"))
        return
    tool = data.get("tool_name")
    item = data.get("tool_input") or {}
    if not isinstance(item, dict):
        return
    if tool == "apply_patch":
        command = item.get("command")
        if isinstance(command, str):
            yield from patch_operations(command)
    elif tool in ("Write", "Edit", "MultiEdit"):
        if tool == "Write":
            yield item.get("file_path"), ("Write", item.get("content"))
        else:
            yield item.get("file_path"), ("Edit", [item] if tool == "Edit" else item.get("edits"))


def predict(old, kind, payload):
    if kind == "Write":
        require(isinstance(payload, str), "Missing write data.")
        return payload
    if kind == "Delete":
        return None
    if kind == "Add":
        require(old is None and all(x.startswith("+") for x in payload), "Unexpected add.")
        return "".join(x[1:] + "\n" for x in payload)
    if kind == "Edit":
        require(isinstance(payload, list) and payload, "Missing edits.")
        value = (old or "").replace("\r\n", "\n")
        for edit in payload:
            require(isinstance(edit, dict), "Invalid edit.")
            src, dst = edit["old_string"], edit["new_string"]
            require(isinstance(src, str) and isinstance(dst, str), "Invalid replacement.")
            src, dst = src.replace("\r\n","\n"), dst.replace("\r\n","\n")
            if not src:
                require(not value, "Uncertain insertion.")
                value = dst
            else:
                require(value.count(src) == 1 or (edit.get("replace_all") and src in value),
                        "Ambiguous replacement.")
                value = value.replace(src, dst)
        return value
    # A Codex patch may omit unchanged lines. Only accept unique exact hunks.
    require(old is not None, "Missing original file.")
    lines = old.replace("\r\n","\n").splitlines(keepends=True)
    chunks = [[]]
    for row in payload:
        if row.startswith("@@"):
            chunks.append([])
        elif row[:1] in ("+", "-", " "):
            chunks[-1].append(row)
    offset = 0
    for chunk in chunks:
        if not chunk:
            continue
        src = [x[1:] + "\n" for x in chunk if x[0] != "+"]
        dst = [x[1:] + "\n" for x in chunk if x[0] != "-"]
        require(src, "Missing context.")
        places = [i for i in range(offset, len(lines)) if lines[i] == src[0] and lines[i:i+len(src)] == src]
        require(len(places) == 1, "Ambiguous patch.")
        start = places[0]
        lines[start:start+len(src)] = dst
        offset = start + len(dst)
    return "".join(lines)


def observe(batch, event, owner, eligible):
    # Baseline and prior verified versions are the only accepted input states.
    # Extra writes before or during a tool call make attribution uncertain.
    items = list(operations(event))
    for raw, (kind, data) in items:
        if not isinstance(raw, str) or not raw:
            continue
        path = Path(os.path.abspath(event.cwd / raw))
        if not path.is_relative_to(Path.cwd()):
            continue
        name = path.relative_to(Path.cwd()).as_posix()
        key = digest(name)
        if key in batch["ambiguous"]:
            continue
        call = digest(owner, event.payload.get("tool_use_id"), key)
        chain = batch["writes"].get(key, [])
        try:
            p = Path(valid_path(name))
            prior = chain[-1][1] if chain else entry(batch["tree"], name)
            if not prior and (key in batch["existing"] or (p.exists() and not eligible(name))):
                continue
            if not prior and p.exists() and git("check-ignore", "-z", "--stdin",
                    data=os.fsencode(name)+b"\0", env={**os.environ,"GIT_LITERAL_PATHSPECS":"0"}, codes=(0,1)):
                continue
            if p.exists():
                require(p.stat().st_size <= 2**20, "Large edit.")
                raw_bytes = p.read_bytes()
                mode = ("100755" if p.stat().st_mode & 0o100 else "100644")
                if os.name == "nt":
                    mode = prior[0] if prior else "100644"
                actual = [mode, line("hash-object", "--path="+name, "--stdin", data=raw_bytes)]
            else:
                actual = None
            if event.action == "begin":
                require(actual == prior, "Changed outside this tool.")
                batch["calls"][call] = prior
                continue
            if actual == prior:
                continue
            if event.host != "cursor":
                require(call in batch["calls"] and batch["calls"].pop(call) == prior,
                        "Missing corresponding before event.")
            old = None
            if prior:
                require(int(line("cat-file", "-s", prior[1])) <= 2**20, "Large baseline.")
                old = git("cat-file", "blob", prior[1]).decode()
            expected = predict(old, kind, data)
            if actual:
                require(expected is not None and
                        expected.encode().replace(b"\r\n", b"\n") == raw_bytes.replace(b"\r\n", b"\n"),
                        "Unexpected output.")
                require(not prior or actual[0] == prior[0], "Mode changed.")
                require(line("hash-object", "-w", "--path="+name, "--stdin", data=raw_bytes) == actual[1], "Blob changed.")
            else:
                require(expected is None, "Unexpected deletion.")
            batch["writes"].setdefault(key, []).append([owner, actual])
        except (KeyError, Stop, UnicodeError, ValueError, OSError, TypeError):
            batch["ambiguous"][key] = True


def overlay(tree, updates):
    """Build an isolated tree containing just the next task's net changes."""
    with tempfile.TemporaryDirectory(prefix="gth-compose-") as folder:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(folder, "index"))
        git("read-tree", tree, env=env)
        data = bytearray()
        for name, version in sorted(updates.items(), key=lambda pair: pair[1] is not None):
            mode, oid = version or ("0", "0" * len(tree))
            data.extend(f"{mode} {oid}\t".encode() + os.fsencode(name) + b"\0")
        git("update-index", "-z", "--index-info", data=bytes(data), env=env)
        return line("write-tree", env=env)


def groups(batch, changed, after):
    """Group by writer. Reject cyclic orderings instead of guessing a timeline."""
    from graphlib import CycleError, TopologicalSorter
    assigned, deps = {}, {}
    for name in sorted(changed):
        key = digest(name)
        chain = batch["writes"].get(key, [])
        try:
            final = entry(after, name)
        except Stop:
            return None
        if key in batch["ambiguous"] or (chain and chain[-1][1] != final):
            chain = [("mixed", final)]
        elif not chain:
            chain = [("unverified", final)]
        last = None
        for owner, version in chain:
            assigned.setdefault(owner, {})[name] = version
            deps.setdefault(owner, set())
            if last and last != owner:
                deps[owner].add(last)
            last = owner
    try:
        return [(owner, assigned[owner]) for owner in TopologicalSorter(deps).static_order()]
    except CycleError:
        return None
