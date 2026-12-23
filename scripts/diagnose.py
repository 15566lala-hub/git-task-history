"""Rank evidence and probe recorded task boundaries, including uncommitted states."""
import argparse
from datetime import date
import re

from history import line, meta, require, Stop
from features import catalog, timeline, parts, send
from dependencies import fact, declarations, analyze, DECL
from task_view import annotation
from snapshot_test import run


def commands(sub):
    p=sub.add_parser("diagnose",help="Rank task candidates from a symptom, trace or location")
    p.add_argument("query",nargs="?",default="")
    p.add_argument("--log",default="",help="Trace text, not a filename")
    p.add_argument("--path")
    p.add_argument("--line",type=int)
    p.add_argument("--symbol")
    p.add_argument("--since",type=date.fromisoformat)
    p.add_argument("--limit",type=int,default=10)
    p=sub.add_parser("bisect",help="Probe trusted tests in temporary task exports")
    p.add_argument("--good",required=True)
    p.add_argument("--bad",required=True)
    p.add_argument("--timeout",type=int,default=60)
    p.add_argument("--run",nargs=argparse.REMAINDER,required=True)


def describe(task,data):
    doc=meta(task)
    labels=annotation(task)[2]
    return dict(id=task,actor="Human" if labels.get("human") else doc["actor"],
                task=labels.get("title") or doc["task"],uncertain=bool(doc.get("uncertain")),
                features=[k for k,v in data.items() if task in v],commits=doc.get("commits",[]))


def rank(h,args,data):
    text=(args.query+" "+args.log).strip().replace("\\","/")
    require(args.limit>0 and (text or args.path or args.symbol),"Provide symptom, location, log or symbol.")
    require(args.line is None or args.path and args.line>0,"Supply --path and a positive line.")
    terms={w.lower() for w in declarations(text) if len(w)>2}
    hits=[]
    for task in reversed(timeline(h)):
        if args.since and line("show","-s","--format=%cs",task)<str(args.since):
            continue
        doc=describe(task,data)
        best={}
        evidence=[]
        for k,p in parts(task).items():
            info=fact(task,k)
            path=p["path"]
            reasons={}
            loc=args.line if path==args.path else None
            trace=re.search(re.escape(path)+r"""(?:["']?, line |:)(\d+)""",text)
            if trace:
                loc=int(trace[1])
            if path==args.path or path in text:
                reasons["path"]=30
                if loc and any(i<=loc<=j for i,j in info["ranges"]):
                    reasons["hunk"]=25
            names=set(info["defs"])|set(info["removed"])|set(info["uses"])
            for row in p["patch"].decode(errors="replace").splitlines():
                if row.startswith((" ","@@ ")):
                    names.update(next(x for x in m.groups() if x)
                                 for m in DECL.finditer(row.split(" @@ ",1)[-1][:2000]))
            if args.symbol in names or any(s.lower() in terms for s in names):
                reasons["symbol"]=30
            edits="\n".join(r[1:] for r in p["patch"].decode(errors="replace").splitlines()
                            if r.startswith(("+","-")) and not r.startswith(("+++","---")))
            if terms & {w.lower() for w in declarations(edits)} or args.query and args.query.lower() in edits.lower():
                reasons["edit"]=15
            if args.query and args.query.lower() in " ".join([doc["task"],*doc["features"]]).lower():
                reasons["label"]=25
            if reasons:
                evidence.append(dict(path=path,ranges=info["ranges"],part=k,reasons=reasons))
                if sum(reasons.values())>sum(best.values()):
                    best=reasons
        if best:
            hits.append(dict(doc,score=sum(best.values()),evidence=evidence))
    hits.sort(key=lambda d:-d["score"])
    if hits:
        top=hits[0]["id"]
        graph=analyze(h,{top:list(parts(top))},data)
        hits[0]["related"]=[dict(id=n["task"],part=n["key"],path=n["path"])
                            for n in graph["nodes"] if n["task"]!=top]
        hits[0]["references"]=graph["references"]
    send(dict(conclusion="candidates only",candidates=hits[:args.limit]))


def probe(h,args,data):
    require(args.run,"Supply a trusted command after --run.")
    ids=timeline(h)
    good,bad=h.resolve(args.good),h.resolve(args.bad)
    require(good in ids and bad in ids and ids.index(good)<ids.index(bad),"Choose ordered good and bad task IDs.")
    ids=ids[ids.index(good):ids.index(bad)+1]
    observations={}
    def check(rev):
        if rev not in observations:
            results=[run(rev,args.run,args.timeout) for _ in range(2)]
            observations[rev]=results[0] if results[0]==results[1] else "unstable"
        return observations[rev]
    lo,hi=0,len(ids)-1
    endpoints=[check(good),check(bad)]
    if endpoints==["pass","fail"]:
        while hi-lo>1:
            mid=(hi+lo)//2
            result=check(ids[mid])
            if result=="pass":
                lo=mid
            elif result=="fail":
                hi=mid
            else:
                break
    # Audit all intervals. A midpoint search alone can miss a temporary regression.
    states=[check(t) for t in ids]
    flags=[]
    if endpoints!=["pass","fail"]:
        flags.append("endpoints-not-reproduced")
    if any(s not in ("pass","fail") for s in states):
        flags.append("inconclusive")
    if any("fail" in states[:i] and s=="pass" for i,s in enumerate(states)):
        flags.append("non-monotone")
    candidates=[]
    for i,t in enumerate(ids[1:],1):
        if states[i-1:i+1]!=["pass","fail"]:
            continue
        before=check(t+"^")
        if before!="pass":
            flags.append("gap-before-task")
        doc=describe(t,data)
        if doc["uncertain"]:
            flags.append("uncertain-origin")
        try:
            reverse=line("merge-tree","--write-tree","--merge-base="+t,bad,t+"^")
            counter=check(reverse)
        except Stop:
            counter="conflict-or-unavailable"
        if counter!="pass":
            flags.append("reverse-not-confirmed")
        candidates.append(dict(doc,before=before,after=states[i],reverse_on_bad=counter))
    send(dict(conclusion="inconclusive" if flags or len(candidates)!=1 else "reproduced boundary",
              method="linear audit" if flags else "bisect and linear audit",flags=sorted(set(flags)),
              candidates=candidates,observations=observations))


def handle(h,args):
    data=catalog(h)[2]
    if args.cmd=="diagnose":
        rank(h,args,data)
    else:
        probe(h,args,data)
