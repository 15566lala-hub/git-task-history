"""Task views computed from immutable snapshots, including older gth1 records."""
from datetime import date, datetime
import json
import os
import re

from history import git, line, meta, require


def commands(sub):
    for name in ("timeline", "search"):
        p = sub.add_parser(name, help="Show matching tasks on this branch, newest first")
        p.add_argument("query", nargs="?", help="Literal text in title, note, file, symbol or changed line")
        for key in ("actor", "path", "text", "function", "code", "added", "removed"):
            p.add_argument("--" + key, help="Case-insensitive substring")
        p.add_argument("--commit", help="Linked commit ID or prefix (at least seven hex digits)")
        for key in ("since", "until"):
            p.add_argument("--" + key, type=date.fromisoformat, metavar="YYYY-MM-DD")
        p.add_argument("--limit", type=int, default=20, help="Maximum matches, 0 for all")
        p.add_argument("--json", action="store_true")
    p = sub.add_parser("annotate", help="Set a local task title or note without changing its ID")
    p.add_argument("id")
    p.add_argument("--title")
    p.add_argument("--note")
    p.add_argument("--human", action="store_true", help="Confirm a reviewed unverified task as your own edits")


def annotation(oid):
    ref = "refs/worktree/task-history-labels/" + oid
    blob = line("rev-parse", "--verify", "-q", ref, codes=(0, 1))
    data = json.loads(line("cat-file", "blob", blob)) if blob else {}
    return ref, blob, data


def annotate(h, args):
    oid = h.resolve(args.id)
    require(meta(oid)["kind"] == "task", "Choose a finished task.")
    require(args.title is not None or args.note is not None or args.human, "Provide --title, --note or --human.")
    ref, old, data = annotation(oid)
    if args.human:
        require(meta(oid).get("evidence") == "unverified", "Only an unverified task can be marked human.")
        data["human"] = True
    for key, size in (("title", 160), ("note", 1000)):
        value = getattr(args, key)
        if value is not None:
            require(value.isprintable() and len(value) <= size, f"{key} must be one line up to {size} characters.")
            data[key] = value.strip()
    new = line("hash-object", "-w", "--stdin", data=json.dumps(data).encode())
    git("update-ref", ref, new, old or "0" * len(oid))
    print(oid[:12], "annotation saved")


def contains(term, *values):
    return not term or any(term.casefold() in value.casefold() for value in values)


# Recognize common declarations and Git's hunk heading. No source is stored here.
DECL = re.compile(r"\b(?:def|function|fn|func|fun|class|struct|interface|enum)\s+([\w$]+)"
                  r"|\b(?:const|let|var)\s+([\w$]+)\s*=\s*(?:async\s+)?(?:\([^)]*\)|[\w$]+)\s*=>"
                  r"|^\s*(?:(?:[\w.$<>?*]+\s+)+)?([\w$]+)\s*\([^;]*\)\s*(?:\{|=>|:)")
IGNORE = {"if", "while", "for", "switch", "catch", "return"}


def inspect_file(oid, path):
    raw = git("diff", "--no-ext-diff", "--no-textconv", "--no-renames", "--no-color",
              "--no-relative", "--unified=0", "--output-indicator-new=+",
              "--output-indicator-old=-", oid + "^", oid, "--", path)
    added, removed, symbols, settings = [], [], {}, {}
    in_hunk = False
    for row in raw.decode(errors="replace").split("\n"):
        if row.startswith("@@ "):
            in_hunk = True
            value = row.partition(" @@")[2].strip()
        elif in_hunk and row.startswith(("+", "-")):
            value = row[1:]
            (added if row[0] == "+" else removed).append(value)
        else:
            continue
        # Name settings without reproducing values, prompts or full code lines.
        if row.startswith(("+", "-")):
            assignment = re.match(r"\s*(?:(?:const|let|var|val)\s+)?([\w.]+)\s*=(?!=|>)", value[:500])
            if assignment:
                settings[assignment[1]] = None
        match = DECL.search(value[:500])
        if match:
            name = next(x for x in match.groups() if x)
            if name not in IGNORE:
                symbols[name] = None
    return added, removed, symbols, settings


def stats(oid):
    data = git("diff", "--numstat", "-z", "--no-renames", "--no-ext-diff",
               "--no-textconv", oid + "^", oid)
    for record in data.split(b"\0"):
        if record:
            plus, minus, path = record.split(b"\t", 2)
            yield os.fsdecode(path), plus, minus


def describe(oid, stamp, doc, args):
    _, _, labels = annotation(oid)
    actor = "Human" if labels.get("human") else doc["actor"]
    if not contains(args.actor, actor):
        return None
    texts = [doc["task"], labels.get("title", ""), labels.get("note", "")]
    if not contains(args.text, *texts):
        return None
    files, symbols, hits, settings = [], [], [], []
    plus = minus = binary = 0
    query_in_title = contains(args.query, *texts)
    for path, a, d in stats(oid):
        files.append(path)
        if a == b"-":
            binary += 1
        else:
            plus += int(a)
            minus += int(d)
        if not contains(args.path, path):
            continue
        added, removed, names, keys = inspect_file(oid, path) if a != b"-" else ([], [], [], [])
        symbols.extend(names)
        settings.extend(keys)
        if (contains(args.function, *names) and contains(args.added, *added)
                and contains(args.removed, *removed) and contains(args.code, *added, *removed)
                and (query_in_title or contains(args.query, path, *names, *added, *removed))):
            hits.append(path)
    if not hits and (files or not query_in_title or any(
            (args.path, args.function, args.added, args.removed, args.code))):
        return None
    symbols = list(dict.fromkeys(symbols))
    settings = list(dict.fromkeys(settings))
    title = labels.get("title") or doc["task"]
    if doc.get("automatic") and not labels.get("title"):
        action = "Update"
        if plus and not minus:
            action = "Add"
        elif minus and not plus:
            action = "Remove"
        names = symbols or settings
        subject = ", ".join(names[:4])
        if subject:
            title = f"{action} {subject} in "
        else:
            title = {"Add": "Add lines to ", "Remove": "Remove lines from "}.get(action, "Change ")
        title += ", ".join(files[:3])
        if len(files) > 3:
            title += f" +{len(files)-3}"
    elif symbols and not labels.get("title"):
        title += " · " + ", ".join(symbols[:4])
    return dict(id=oid, time=stamp.isoformat(timespec="seconds"), actor=actor, recorded_actor=doc["actor"],
                commits=doc.get("commits", []), evidence=doc.get("evidence", "declared"),
                recovered=doc.get("recovered", False), uncertain=doc.get("uncertain", False),
                participants=doc.get("participants", []),
                summary=title, note=texts[2], label=doc["task"], files=files, matched=hits,
                symbols=symbols, added=plus, removed=minus, binary=binary,
                outcome=doc.get("outcome", "completed"))


def clean(value):
    return "".join(c if c.isprintable() else "?" for c in value)


def show(h, args):
    require(args.limit >= 0, "Use a nonnegative limit.")
    require(not args.since or not args.until or args.since <= args.until, "Invalid date range.")
    if args.commit:
        require(re.fullmatch("[a-fA-F0-9]{7,64}", args.commit), "Provide at least seven hex digits.")
    results = []
    if h.tip:
        entries = line("log", "--first-parent", "--no-notes", "--no-show-signature", "--no-color",
                       "--format=%H%x09%ct%x09%s", h.tip)
        for row in entries.splitlines():
            oid, seconds, subject = row.split("\t", 2)
            if not subject.startswith("[task] "):
                continue
            stamp = datetime.fromtimestamp(int(seconds)).astimezone()
            if (args.since and stamp.date() < args.since) or (args.until and stamp.date() > args.until):
                continue
            doc = meta(oid)
            if args.commit and not any(c.startswith(args.commit.lower()) for c in doc.get("commits", [])):
                continue
            item = describe(oid, stamp, doc, args)
            if item:
                results.append(item)
                if len(results) == args.limit:
                    break
    if args.json:
        print(json.dumps(results))
        return
    if not results:
        print("No matching tasks.")
    for item in results:
        print(item["id"][:12], item["time"], clean(item["actor"]), item["outcome"])
        print("  ", clean(item["summary"]), f"({len(item['files'])} files, "
              f"+{item['added']} -{item['removed']}, {item['binary']} binary)")
        if item["commits"]:
            print("   Related commits", " ".join(c[:12] for c in item["commits"]))
        if item["recovered"]:
            print("   Recovered from an unfinished window")
        if item["uncertain"]:
            print("   Review attribution before undo.")
        if item["note"]:
            print("  ", clean(item["note"]))
        if item["matched"] != item["files"]:
            print("   Matched", clean(", ".join(item["matched"])))
