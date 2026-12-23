"""Replay selected task deltas without touching HEAD or the real index."""
import os
from pathlib import Path
import tempfile

from history import git, line, paths, meta, create, document, diff, emit, digest, require, valid_path
from features import parts, ordered, catalog, overlaps
from dependencies import analyze, DECL


def materialize(task, keys):
    chunks=parts(task)
    if set(keys)==set(chunks):
        return task
    files={}
    for k,p in chunks.items():
        if k in keys:
            files.setdefault(p["path"],[p["header"]]).append(p["patch"])
    with tempfile.TemporaryDirectory(prefix="gth-subset-") as folder:
        env=dict(os.environ,GIT_INDEX_FILE=os.path.join(folder,"index"))
        git("read-tree",task+"^",env=env)
        for body in files.values():
            git("apply","--cached","--whitespace=nowarn",env=env,data=b"".join(body))
        return create(line("write-tree",env=env),task+"^",document("partial","Selected parts"))


def replay(tasks,members,state,undo):
    current=create(state,None,document("plan","Target"))
    for task in reversed(tasks) if undo else tasks:
        side=materialize(task,members[task])
        base=task+"^"
        if undo:
            base,side=side,base
        tree=line("merge-tree","--write-tree","--merge-base="+base,current,side)
        current=create(tree,current,document("plan","Replay"))
    return tree


def roundtrip(base,goal,patch):
    with tempfile.TemporaryDirectory(prefix="gth-verify-") as folder:
        env=dict(os.environ,GIT_INDEX_FILE=os.path.join(folder,"index"))
        git("read-tree",base,env=env)
        git("apply","--cached","--check",data=patch,env=env)
        git("apply","--cached","--whitespace=nowarn",data=patch,env=env)
        require(line("write-tree",env=env)==goal,"Patch verification failed.")


def check_symbols(goal, graph, members, undo):
    selected={k for keys in members.values() for k in keys}
    # Cross-check historical edges against the proposed tree, not only past snapshots.
    names={s for n in graph["nodes"] if n["key"] in selected
           for s in (n["defs"] if undo else n["removed"])}
    names.update(e["symbol"] for e in graph["references"]
                 if e["target"] in selected and e["source"] not in selected)
    if not names:
        return
    for symbol in sorted(names):
        hits=git("grep","-n","-I","-w","-F","-e",symbol,goal,"--",codes=(0,1)).decode(errors="replace").splitlines()
        if hits and not any(any(symbol in m.groups() for m in DECL.finditer(row.split(":",3)[-1]))
                            for row in hits):
            require(False,f"High risk: unresolved reference to {symbol} at {hits[0].split(':',1)[-1][:180]}. "
                          "Review prerequisites and dependents before proceeding.")


def operation(h,args,data,version):
    require(not h.open,"Close the active task first.")
    h.check()
    name=args.name
    context=dict(name=name,version=version)
    if args.action=="restore":
        entry=meta(h.resolve(args.id))
        require(entry.get("feature")==name and entry["kind"]=="undo","Choose an undo of this feature.")
        args.cmd="redo"
        return h.change(args,feature=context)
    members=data[name]
    tasks=ordered(h,members)
    require(not overlaps(data,name) or args.allow_shared,
            "Shared changes. Review feature show, then explicitly allow with --allow-shared.")
    require(args.allow_uncertain or not any(meta(t).get("uncertain") for t in tasks),
            "Review uncertain origin, then use --allow-uncertain.")
    files=sorted({parts(t)[k]["path"] for t in tasks for k in members[t]})
    for path in files:
        valid_path(path)
    undo=args.action=="undo"
    graph=analyze(h,members,data)
    if undo:
        state=h.snapshot()
    else:
        base=line("rev-parse","--verify","--end-of-options",args.base+"^{commit}")
        state=line("rev-parse",base+"^{tree}")
    goal=replay(tasks,members,state,undo)
    require(paths("diff","--no-renames","--name-only",state,goal)<=set(files),
            "Replay touches unselected paths.")
    require(state!=goal,"No changes to replay.")
    check_symbols(goal,graph,members,undo)
    require(graph["risk"]=="low" or args.review_risk,
            "Review feature analyze first. Risk: "+graph["risk"]+". Repeat with --review-risk after review.")
    patch=diff(state,goal)
    roundtrip(state,goal,patch)
    if undo:
        args.cmd="undo"
        args.path=files
        return h.change(args,feature=dict(context,state=state,goal=goal))
    if args.branch:
        require(not args.branch.startswith(("-","@{")) and
                line("check-ref-format","--branch",args.branch)==args.branch,"Invalid new branch.")
        ref="refs/heads/"+args.branch
        require(not line("rev-parse","-q","--verify",ref,codes=(0,1)),"Branch already exists.")
    if args.output:
        output=Path(valid_path(args.output))
        require(not os.path.lexists(output) and output.parent.is_dir(),"Choose a new file in an existing directory.")
        require(output.resolve().is_relative_to(Path.cwd().resolve()) and
                not output.resolve().is_relative_to(Path(line("rev-parse","--absolute-git-dir")).resolve()),
                "Export outside Git metadata.")
    require(args.branch or args.output or args.commit,"Choose an output.")
    if args.test is not None:
        from snapshot_test import run
        result=run(goal,args.test)
        require(result=="pass","Extraction test: "+result)
        print("Extraction test passed.")
    h.check()
    require(catalog(h)[1]==version and line("rev-parse","--verify","--end-of-options",args.base+"^{commit}")==base,
            "Base or feature changed. Preview again.")
    code=digest(h.ref,h.tip,h.head,version,name,members,base,goal,args.output,args.branch,args.commit,args.test,
                args.allow_shared,args.allow_uncertain,args.review_risk)[:20]
    if not args.apply:
        print("Verified against",base,"| tasks:",len(tasks),"| risk:",graph["risk"])
        emit(patch)
        print(f"\nPreview only. Repeat with --apply {code}")
        return
    require(args.apply==code,"Stale preview. Review the current diff first.")
    if args.output:
        with output.open("xb") as stream:
            stream.write(patch)
        print(output)
        return
    commit=line("commit-tree",goal,"-p",base,data=("Feature: "+name+"\n").encode())
    if args.commit:
        ref="refs/worktree/task-extracts/"+commit
    git("update-ref",ref,commit,"0"*len(commit))
    print(commit,ref)
