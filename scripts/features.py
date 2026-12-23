"""Explicit worktree/branch-local feature membership and separate suggestions."""
import json
import hashlib
import re
from functools import lru_cache

from history import git, line, meta, paths, digest, require, valid_path


def send(data):
    print(json.dumps(data, ensure_ascii=True, indent=2))


def catalog(h):
    ref = "refs/worktree/task-features/" + h.branch[11:]
    oid = line("rev-parse", "-q", "--verify", ref, codes=(0, 1))
    data = json.loads(line("cat-file", "blob", oid)) if oid else {}
    return ref, oid, data


def timeline(h):
    if not h.tip:
        return []
    log = line("log", "--no-notes", "--no-color", "--no-show-signature", "--first-parent",
               "--reverse", "--format=%H %s", h.tip)
    return [row.split(" ", 1)[0] for row in log.splitlines() if " [task] " in row and
            row.partition(" ")[2].startswith("[task] ")]


@lru_cache(maxsize=128)
def parts(task):
    """Only split ordinary modifications at complete, context-separated hunks."""
    result = {}
    for path in sorted(paths("diff", "--name-only", "--no-renames", task+"^", task)):
        raw = git("diff", "--full-index", "--binary", "--no-renames", "--no-color",
                  "--no-ext-diff", "--no-textconv", "--src-prefix=a/", "--dst-prefix=b/",
                  "--unified=2", "--inter-hunk-context=0", "--output-indicator-new=+",
                  "--output-indicator-old=-", "--output-indicator-context= ", "--diff-algorithm=myers", "--no-indent-heuristic",
                  task+"^", task, "--", path)
        starts = [m.start() for m in re.finditer(rb"(?m)^@@ -[0-9]", raw)]
        header = raw[:starts[0]] if starts else raw
        splittable = len(starts)>1 and not any(flag in header for flag in
                      (b"\nnew file mode",b"\ndeleted file mode",b"\nold mode",b"GIT binary patch"))
        if splittable:
            header = re.sub(rb"(?m)^index .*\n", b"", header)
            chunks = [raw[a:b] for a,b in zip(starts,starts[1:]+[len(raw)])]
        else:
            chunks = [raw]
            header = b""
        for i, chunk in enumerate(chunks):
            portion = digest(task, path, i, hashlib.sha256(chunk).hexdigest())[:16]
            result[portion] = dict(path=path, number=i+1, header=header, patch=chunk)
    return result


def check_parts(task, ids):
    require(ids and set(ids) <= parts(task).keys(), "Unknown or changed part. Inspect feature parts again.")


def ordered(h, members):
    ids = [task for task in timeline(h) if task in members]
    require(ids and len(ids)==len(members), "Feature is empty or has missing tasks on this branch.")
    for task in ids:
        check_parts(task, members[task])
    return ids


def overlaps(data, name):
    return [{"feature": k, "task": t, "parts": sorted(set(ids) & set(other.get(t,[])))}
            for k,other in data.items() if k!=name for t,ids in data[name].items()
            if set(ids) & set(other.get(t,[]))]


def commands(sub):
    p = sub.add_parser("feature", help="Manage and replay cross-session requirements")
    cmd = p.add_subparsers(dest="action", required=True)
    cmd.add_parser("list")
    cmd.add_parser("parts").add_argument("id")
    for name in ("create","add","remove","show","analyze","extract","undo","restore"):
        c = cmd.add_parser(name)
        c.add_argument("name")
        if name=="analyze":
            c.add_argument("--tree-sitter",action="store_true")
        if name=="create":
            c.add_argument("tasks", nargs="*")
        if name in ("add","remove"):
            c.add_argument("id")
            mode = c.add_mutually_exclusive_group()
            mode.add_argument("--path", action="append")
            mode.add_argument("--part", action="append")
        if name in ("extract","undo","restore"):
            c.add_argument("--apply", metavar="PREVIEW_CODE")
            c.add_argument("--allow-uncertain", action="store_true")
            c.add_argument("--allow-shared", action="store_true")
            c.add_argument("--review-risk", action="store_true")
        if name=="restore":
            c.add_argument("id", help="The [undo] entry for this feature")
        if name=="extract":
            c.add_argument("--base",required=True,help="Target commit or branch")
            out=c.add_mutually_exclusive_group(required=True)
            out.add_argument("--output",help="New patch file")
            out.add_argument("--branch",help="New branch; leave the checkout unchanged")
            out.add_argument("--commit",action="store_true",help="Create a commit under a private local ref")
            c.add_argument("--test", type=json.loads, help="Trusted test argv as a JSON array")
    for name in ("suggest","index"):
        c=cmd.add_parser(name)
        c.add_argument("--limit",type=int,default=80)
    c = sub.add_parser("deps",help="Inspect one task's prerequisite and dependent edits")
    c.add_argument("id")
    c.add_argument("--tree-sitter",action="store_true")


def handle(h,args):
    import dependencies
    dependencies.USE_TREESITTER=getattr(args,"tree_sitter",False)
    from dependencies import analyze, suggest, rebuild
    from extract import operation
    ref, old, data = catalog(h)
    if args.cmd=="deps":
        task=h.resolve(args.id)
        require(meta(task)["kind"]=="task","Choose a task.")
        return send(analyze(h,{task:list(parts(task))},data))
    op=args.action
    if op=="list":
        return send({k:{"tasks":len(v),"parts":sum(map(len,v.values()))} for k,v in data.items()})
    if op=="parts":
        task=h.resolve(args.id)
        require(meta(task)["kind"]=="task","Choose a finished task.")
        return send([dict(id=k,path=p["path"],hunk=p["number"],
                          ranges=[x.decode() for x in re.findall(rb"(?m)^@@ -[\d,]+ \+[\d,]+ @@",p["patch"])])
                     for k,p in parts(task).items()])
    if op in ("suggest","index"):
        require(args.limit>0, "Use a positive limit.")
        if op=="suggest":
            return send(suggest(h,data,args.limit))
        require(dependencies.sqlite3 is not None,"This Python build lacks sqlite3.")
        try:
            return send(rebuild(h,args.limit))
        except dependencies.sqlite3.Error as error:
            require(False,"Index unavailable: "+str(error))
    name=args.name
    require(name.strip()==name and name and name.isprintable() and len(name)<=120,"Use a short feature name.")
    if op=="create":
        require(name not in data,"Feature already exists.")
        data[name]={}
        for ident in args.tasks:
            task=h.resolve(ident)
            require(meta(task)["kind"]=="task" and parts(task),"Choose a nonempty task.")
            data[name][task]=list(parts(task))
    require(name in data,"Unknown feature on this worktree and branch.")
    members=data[name]
    if op in ("add","remove"):
        task=h.resolve(args.id)
        require(meta(task)["kind"]=="task","Choose a task.")
        items=parts(task)
        selected=set(args.part or items)
        if args.path:
            require(set(args.path) <= {p["path"] for p in items.values()},"File not in task.")
            selected={k for k,p in items.items() if p["path"] in args.path}
        check_parts(task,selected)
        active=set(members.get(task,[]))
        if op=="remove":
            require(active & selected,"No such membership.")
            active-=selected
        else:
            active|=selected
        if active:
            members[task]=sorted(active)
        else:
            members.pop(task,None)
    if op in ("create","add","remove"):
        blob=line("hash-object","-w","--stdin",data=json.dumps(data,sort_keys=True).encode())
        h.check()
        git("update-ref",ref,blob,old or "0"*len(h.head))
    if op in ("create","add","remove","show"):
        rows=[]
        for task in ordered(h,members) if members else []:
            doc=meta(task)
            rows.append(dict(id=task, actor=doc["actor"],label=doc["task"], commits=doc.get("commits",[]),
                             paths=sorted({parts(task)[i]["path"] for i in members[task]}),
                             parts=members[task],uncertain=doc.get("uncertain",False)))
        return send(dict(feature=name,tasks=rows,shared=overlaps(data,name)))
    if op=="analyze":
        return send(dict(analyze(h,members,data),shared=overlaps(data,name)))
    return operation(h,args,data,old)
