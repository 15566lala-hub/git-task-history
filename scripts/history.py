#!/usr/bin/env python3
"""Task snapshots in a private per-worktree Git ref. Python 3.11+, Git 2.43+."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


class Stop(Exception):
    pass


def require(ok, message):
    if not ok:
        raise Stop(message)


def git(*args, data=None, env=None, codes=(0,)):
    p = subprocess.run(["git", "--no-pager", *args], input=data, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, env=env)
    if args[0] == "merge-tree" and p.returncode == 1:
        raise Stop("Merge conflict. Original files preserved.\n" + p.stdout.decode(errors="replace"))
    if p.returncode not in codes:
        raise Stop((p.stderr or p.stdout).decode(errors="replace").strip()
                   or f"git {args[0]} failed ({p.returncode})")
    return p.stdout


def line(*args, **options):
    return git(*args, **options).decode().rstrip("\n")


def paths(*args):
    return set(os.fsdecode(x) for x in git(*args, "-z").split(b"\0") if x)


def digest(*values):
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


def valid_path(name):
    unsafe = any(part.lower() in {"", ".", "..", ".git"} for part in name.split("/"))
    require(not unsafe and not Path(name).is_absolute(),
            "Use an exact path relative to the repository root.")
    p = Path(name)
    if os.name == "nt":
        from platform_utils import linked
        require(not p.drive and "\\" not in name and ":" not in name and
                not any(linked(item) for item in (p, *p.parents)), "Use a safe Git path with forward slashes.")
    require(not any(d.is_symlink() for d in p.parents), f"Symlink parent: {name}")
    require(not p.is_symlink() and (not p.exists() or p.is_file()),
            f"Expected a regular file: {name}")
    return name


def diff(a, b):
    return git("diff", "--binary", "--full-index", "--no-renames", "--no-color",
               "--no-ext-diff", "--no-textconv", "--src-prefix=a/", "--dst-prefix=b/",
               a, b, "--")


def emit(data):
    sys.stdout.flush()
    sys.stdout.buffer.write(data)
    sys.stdout.buffer.flush()


def meta(oid):
    raw = line("show", "-s", "--no-notes", "--no-show-signature", "--format=%b", oid)
    doc = json.loads(raw)
    require(doc.get("format") == "gth1", "Unrecognized history.")
    return doc


def title(doc):
    if doc['kind'] == 'start':
        return f"[start] unknown | Before {doc['task']}"
    return f"[{doc['kind']}] {doc['actor']} | {doc['task']}"


def create(tree, parent, doc):
    args = ["-p", parent] if parent else []
    author = {"GIT_" + who + "_" + field: value
              for who in ("AUTHOR", "COMMITTER")
              for field, value in (("NAME", "Git Task History"), ("EMAIL", "local@localhost"))}
    message = title(doc) + "\n\n" + json.dumps(doc, sort_keys=True) + "\n"
    return line("commit-tree", tree, *args, data=message.encode(), env={**os.environ, **author})


def document(kind, task, actor="unknown", **options):
    require(all(s.strip() and s.isprintable() for s in (actor, task)), "Use single-line labels.")
    return dict(format="gth1", kind=kind, actor=actor, task=task, **options)


class History:
    def __init__(self):
        require(not any(os.environ.get(k) for k in ("GIT_INDEX_FILE", "GIT_DIR", "GIT_WORK_TREE")),
                "Run outside hooks with the normal Git working directory and index.")
        os.environ["GIT_LITERAL_PATHSPECS"] = "1"
        os.environ["GIT_OPTIONAL_LOCKS"] = "0"
        os.environ["GIT_NO_REPLACE_OBJECTS"] = "1"
        os.chdir(line("rev-parse", "--show-toplevel"))
        self.head = line("rev-parse", "-q", "--verify", "HEAD", codes=(0, 1))
        require(self.head, "Make an initial Git commit first.")
        self.branch = line("symbolic-ref", "-q", "HEAD", codes=(0, 1))
        require(self.branch.startswith("refs/heads/"), "Check out a named branch first.")
        self.ref = "refs/worktree/task-history/" + self.branch[11:]
        self.tip = self.read_tip()
        self.last = meta(self.tip) if self.tip else {}
        self.open = self.last.get("kind") == "start"

    def read_tip(self):
        return line("rev-parse", "--verify", "-q", self.ref, codes=(0, 1))

    def check(self):
        require(self.head == line("rev-parse", "HEAD") and
                self.branch == line("symbolic-ref", "HEAD") and self.tip == self.read_tip(),
                "Branch, HEAD or history changed. Start a fresh preview.")
        require(not git("ls-files", "-u"), "Resolve index conflicts first.")
        require(line("config", "--bool", "core.sparseCheckout", codes=(0, 1)) != "true",
                "Sparse checkouts are unsupported.")
        for state in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-apply",
                      "rebase-merge", "sequencer", "index.lock"):
            require(not Path(line("rev-parse", "--git-path", state)).exists(),
                    f"Git operation in progress: {state}")
        require(b"\x00160000 " not in b"\x00" + git("ls-files", "--stage", "-z"),
                "Submodules are unsupported.")

    def snapshot(self, include=()):
        self.check()
        extra = paths("diff", "--cached", "--name-only", "--no-renames", "--diff-filter=A", self.head)
        if self.tip:
            extra.update(paths("diff", "--name-only", "--no-renames", "--diff-filter=A",
                               self.head, self.tip))
        for name in include:
            valid_path(name)
            require(not git("check-ignore", "-z", "--stdin", data=os.fsencode(name) + b"\0",
                            env={**os.environ, "GIT_LITERAL_PATHSPECS": "0"}, codes=(0, 1)),
                    f"Ignored path: {name}")
            extra.add(name)
        with tempfile.TemporaryDirectory(prefix="task-history-") as folder:
            env = dict(os.environ, GIT_INDEX_FILE=os.path.join(folder, "index"))
            git("read-tree", self.head, env=env)
            git("add", "-u", "--", env=env)
            files = [os.fsencode(p) for p in sorted(extra) if os.path.lexists(valid_path(p))]
            if files:
                git("add", "--pathspec-from-file=-", "--pathspec-file-nul",
                    env=env, data=b"\0".join(files) + b"\0")
            return line("write-tree", env=env)

    def record(self, tree, doc):
        self.check()
        oid = create(tree, self.tip, {**doc, "head": self.head})
        git("update-ref", self.ref, oid, self.tip or "0" * len(oid))
        self.tip = oid
        print(oid[:12], title(doc), flush=True)
        return oid

    def start(self, args):
        require(not self.open, "A task is active. Finish or cancel it first.")
        document("start", args.task, args.actor)
        tree = self.snapshot(args.include)
        if not self.tip:
            self.record(line("rev-parse", "HEAD^{tree}"), document("base", "Initial HEAD"))
        other = paths("ls-files", "--others", "--exclude-standard")
        self.record(tree, document("start", args.task, args.actor, include=args.include,
                                   existing=sorted(digest(p) for p in other)))

    def finish(self, args):
        require(self.open, "No active task on this branch.")
        if args.expect_start:
            require(self.resolve(args.expect_start) == self.tip, "This is a different edit window. Stop and inspect it.")
        if args.cmd == "cancel":
            self.record(self.snapshot(), document("cancel", "Unassigned edits"))
            return
        require(self.head == self.last["head"], "HEAD changed during the task. Cancel to keep edits unattributed.")
        old = set(self.last["existing"])
        selected = set(self.last["include"]) | set(args.include)
        for p in args.include:
            require(os.path.isfile(valid_path(p)), f"Missing file: {p}")
        tree = self.snapshot(selected)
        added = paths("diff", "--name-only", "--diff-filter=A", "--no-renames", self.tip, tree)
        require(all(digest(p) not in old for p in added),
                "An existing untracked file lacks a baseline. Cancel and start again with --include.")
        self.record(tree, document("task", self.last["task"], self.last["actor"]))
        remaining = paths("ls-files", "--others", "--exclude-standard")
        skipped = [p for p in remaining if digest(p) not in old and p not in selected]
        if skipped:
            print(f"{len(skipped)} new untracked file(s) outside this task. Check git status.")

    def resolve(self, prefix):
        require(self.tip and len(prefix) >= 6 and all(c in "0123456789abcdef" for c in prefix),
                "Provide a listed snapshot ID (at least six hex digits).")
        hits = [x for x in line("rev-list", "--first-parent", self.tip).splitlines() if x.startswith(prefix)]
        require(len(hits) == 1, "Unknown or ambiguous ID on this branch.")
        return hits[0]

    def blame(self, path):
        require(self.tip, "No tasks recorded.")
        valid_path(path)
        tree = self.snapshot(self.last.get("include", []))
        live = create(tree, self.tip, document("live", "Unrecorded edits"))
        lines = git("blame", "--line-porcelain", live, "--", path).split(b"\n")
        for row in lines:
            if row.startswith(b"summary "):
                summary = row[8:]
            elif row.startswith(b"\t"):
                emit(b"%5d " % number + oid[:12] + b" " + summary + b"  " + row[1:] + b"\n")
            elif row[:1] in b"0123456789abcdef" and len(row.split(b" ", 1)[0]) == len(live):
                oid, _, n, *_ = row.split(b" ")
                number = int(n)

    def reverse_side(self, target, selected):
        if not selected:
            return target + "^"
        changed = paths("diff", "--name-only", "--no-renames", target + "^", target)
        require(set(selected) <= changed, "Select exact files changed by this task.")
        for name in selected:
            valid_path(name)
        # Construct the other side of the merge from the task result, reverting
        # only selected entries. Unselected conflicting edits never enter it.
        with tempfile.TemporaryDirectory(prefix="task-undo-") as folder:
            env = dict(os.environ, GIT_INDEX_FILE=os.path.join(folder, "index"))
            git("read-tree", target, env=env)
            git("restore", "--staged", "--source=" + target + "^", "--", *selected, env=env)
            tree = line("write-tree", env=env)
        return create(tree, target, document("partial", "Selected files"))

    def change(self, args, recovery=None, feature=None):
        require(not self.open, "Finish or cancel the active task first.")
        target = (feature["version"] if feature and args.cmd == "undo" else
                  recovery["tree"] if recovery else self.resolve(args.id))
        state = self.snapshot(recovery["extra"]) if recovery else self.snapshot()
        index = git("ls-files", "--stage", "-z")
        selected = sorted(set(getattr(args, "path", [])))
        before = document("before", f"{args.cmd} {target[:12]}", selected=selected)
        if feature and args.cmd == "undo":
            require(state == feature["state"], "Files changed. Preview again.")
            goal = feature["goal"]
        elif args.cmd in ("undo", "redo"):
            doc = meta(target)
            if args.cmd == "undo":
                require(doc["kind"] == "task", "Undo requires a finished task ID.")
                require(not doc.get("uncertain") or args.allow_uncertain,
                        "Mixed or unverified origin. Review export first, then use --allow-uncertain explicitly.")
            else:
                require(doc["kind"] == "undo" and meta(target + "^")["kind"] == "before",
                        "Redo requires the ID of an [undo] operation.")
                require(not any(meta(x).get("reapplies") == target
                                for x in line("rev-list", "--first-parent", target + ".." + self.tip).splitlines()),
                        "This undo was already redone. Choose another [undo] ID.")
            current = create(state, self.tip, before)
            # Reverse the operation by merging its parent into the live tree, using
            # the completed task as an explicit common base. Git touches no files here.
            side = self.reverse_side(target, selected)
            goal = line("merge-tree", "--write-tree", "--merge-base=" + target, current, side)
        else:
            goal = line("rev-parse", target + "^{tree}")
        patch = diff(state, goal)
        if not patch:
            print("No changes.")
            return
        affected = paths("diff", "--no-renames", "--name-only", state, goal)
        if selected:
            require(affected <= set(selected), "Merge would affect unselected files. Nothing applied.")
        staged = paths("diff", "--cached", "--no-renames", "--name-only", self.head)
        require(not affected & staged, "Affected files have staged edits. Review them first.")
        for p in affected:
            valid_path(p)
        apply = ["-c", "apply.ignoreWhitespace=no", "apply", "--whitespace=nowarn"]
        git(*apply, "--check", data=patch)
        ticket = digest(self.ref, self.tip, args.cmd, target, selected, self.head, state, goal,
                        index.hex(), recovery, feature)[:20]
        if not args.apply:
            emit(patch)
            print(f"\nPreview only. To apply, repeat with --apply {ticket}")
            return
        require(args.apply == ticket, "Stale preview. Review the current diff first.")
        require(self.snapshot(recovery["extra"] if recovery else ()) == state and git("ls-files", "--stage", "-z") == index,
                "Files or index changed. Preview again.")
        if feature:
            from features import catalog
            require(catalog(self)[1] == feature["version"], "Feature changed. Preview again.")
        backup = self.record(state, before)
        try:
            git(*apply, data=patch)
            restored = paths("diff", "--name-only", "--no-renames", "--diff-filter=A", state, goal)
            actual = self.snapshot(restored)
            require(actual == goal and git("ls-files", "--stage", "-z") == index,
                    "Post-apply state differs. Inspect the worktree and index.")
            self.record(actual, document(args.cmd, target[:12], "git-task-history", selected=selected,
                                         feature=(feature or {}).get("name"),
                                         reapplies=target if args.cmd == "redo" else None))
            return True
        except (Stop, OSError):
            print(f"Inspect current files. Recovery snapshot {backup[:12]}", file=sys.stderr)
            raise


def main():
    # Direct execution under python -I omits the scripts directory.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.modules.setdefault("history", sys.modules[__name__])
    import task_view
    from platform_utils import utf8
    utf8()

    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    start = sub.add_parser("start", help="Capture a baseline immediately before an edit")
    start.add_argument("task")
    start.add_argument("--actor", required=True, help="Declared agent or human name")
    finish = sub.add_parser("finish", help="Record one completed operation")
    for p in (start, finish):
        p.add_argument("--include", action="append", default=[], metavar="PATH",
                       help="Include an untracked file by its exact root-relative path")
    cancel = sub.add_parser("cancel", help="Close a task as unknown, keeping edits")
    for p in (finish, cancel):
        p.add_argument("--expect-start", help="Only close the task started by this snapshot ID")
    sub.add_parser("context", help="Read current worktree and capture state as JSON")
    sub.add_parser("list", help="List snapshots on this branch, newest first")
    sub.add_parser("status", help="Show branch, open task and changed paths")
    sub.add_parser("blame", help="Show last recorded changes by line").add_argument("path")
    sub.add_parser("export", help="Write one task as a binary-safe Git patch to stdout").add_argument("id")
    cmp = sub.add_parser("compare", help="Compare two recorded implementations")
    cmp.add_argument("a")
    cmp.add_argument("b")
    task_view.commands(sub)
    import features, diagnose
    features.commands(sub)
    diagnose.commands(sub)
    sub.add_parser("pending", help="Inspect an unfinished automatic window in this worktree")
    recovery = sub.add_parser("recover", help="Preview closing a pending window after all writers stop")
    recovery.add_argument("id", metavar="WINDOW_ID")
    recovery.add_argument("mode", choices=("save", "discard", "restore"))
    recovery.add_argument("--apply", metavar="PREVIEW_CODE")
    for action in ("undo", "redo", "restore"):
        p = sub.add_parser(action, help="Preview a reverse merge" if action != "restore"
                           else "Preview restoring a snapshot")
        p.add_argument("id")
        if action == "undo":
            p.add_argument("--allow-uncertain", action="store_true", help="Include an explicitly reviewed mixed or unverified task")
            p.add_argument("--path", action="append", default=[], metavar="FILE",
                           help="Reverse only this exact project-relative file. Repeat for several.")
        p.add_argument("--apply", metavar="PREVIEW_CODE", help="Apply a reviewed, unchanged plan")
    args = parser.parse_args()
    h = History()
    if args.cmd in ("feature", "deps"):
        features.handle(h, args)
    elif args.cmd in ("diagnose", "bisect"):
        diagnose.handle(h, args)
    elif args.cmd in ("pending", "recover"):
        from recorder import recover
        recover(h, args)
    elif args.cmd in ("timeline", "search"):
        task_view.show(h, args)
    elif args.cmd == "annotate":
        task_view.annotate(h, args)
    elif args.cmd == "context":
        from recorder import STATE, read_json
        batch = read_json(STATE / (digest(str(Path.cwd().resolve())) + ".json"))
        print(json.dumps(dict(format="gth-context-v1", branch=h.branch[11:], head=h.head,
                              history_tip=h.tip or None, manual_start=h.tip if h.open else None,
                              pending_window=batch.get("id"), automatic_window=bool(batch),
                              writers=sorted({m["host"] for m in batch.get("members",{}).values()}),
                              project=str(Path.cwd())), ensure_ascii=True))
    elif args.cmd == "start":
        from recorder import STATE, read_json
        from platform_utils import lock_file
        # Coordinate manual starts with automatic writers, including other clients.
        state = STATE / (digest(str(Path.cwd().resolve())) + ".json")
        if STATE.is_dir():
            with state.with_suffix(".lock").open("a") as lock:
                lock_file(lock)
                require(not read_json(state), "Automatic window active. Check pending before starting a task.")
                h.start(args)
        else:
            h.start(args)
    elif args.cmd in ("finish", "cancel"):
        h.finish(args)
    elif args.cmd == "list":
        if h.tip:
            emit(git("log", "--first-parent", "--no-decorate", "--no-color", "--no-show-signature",
                     "--format=%h %ci %s", "--abbrev=12", h.tip))
        else:
            print("No recorded history.")
    elif args.cmd == "status":
        print(h.branch, f"active: {h.last['actor']} | {h.last['task']}" if h.open else "idle")
        emit(git("status", "--short", "--untracked-files=all"))
    elif args.cmd == "blame":
        h.blame(args.path)
    elif args.cmd == "export":
        task = h.resolve(args.id)
        require(meta(task)["kind"] == "task", "Export requires a finished task ID.")
        emit(diff(task + "^", task))
    elif args.cmd == "compare":
        a, b = h.resolve(args.a), h.resolve(args.b)
        for oid in (a, b):
            info = meta(oid)
            require(info["kind"] == "task", "Compare two finished tasks.")
            print(oid[:12], title(info))
            emit(diff(oid + "^", oid))
        if line("rev-parse", a + "~1^{tree}") == line("rev-parse", b + "~1^{tree}"):
            print("Same baseline. Result A -> B")
            emit(diff(a, b))
        else:
            print("Different baselines. Only the two individual patches are shown.")
    else:
        h.change(args)


if __name__ == "__main__":
    try:
        main()
    except (Stop, OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"Stopped: {error}")
