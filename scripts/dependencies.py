"""Conservative evidence for grouping, impact analysis and incident lookup."""
import ast
import json
import re
try:
    import sqlite3
except ImportError:
    sqlite3=None
from pathlib import Path
from functools import lru_cache

from history import git, line, meta, require
from features import parts, timeline, ordered
from task_view import annotation

LANG = {"py":"python","js":"javascript","jsx":"javascript","ts":"typescript","tsx":"tsx",
        "java":"java","kt":"kotlin","swift":"swift","m":"objc","mm":"objc","cpp":"cpp",
        "c":"c","cc":"cpp","hpp":"cpp","h":"c","dart":"dart","ets":"typescript"}
DECL = re.compile(r"\b(?:def|func|fun|function|class|struct|interface|enum|protocol|typealias|const|let|var|val|type)\s+([^\W\d]\w*)"
                  r"|^\s*(?:(?:public|static|private|virtual|final|async|inline)\s+)*"
                  r"(?!return\b|if\b|for\b|while\b)[\w.:<>*?]+\s+([^\W\d]\w*)\s*\("
                  r"|^\s*[-+]\s*\([^)]+\)\s*(\w+)")
IMPORT = re.compile(r'^\s*(?:from\s+|(?:#\s*)?import\s+|#\s*include\s*|export\s+.*from\s+|.*\brequire\()')
WORD = re.compile(r"[^\W\d]\w*")
STOP = set("self this true True False false return else import from void int null class for with and the def function var let const new public static print str".split())


@lru_cache(maxsize=24)
def parser_for(lang):
    try:
        import importlib
        from tree_sitter import Language, Parser
        module=importlib.import_module("tree_sitter_"+("typescript" if lang=="tsx" else lang))
        factory="language_"+lang if lang in ("typescript","tsx") else "language"
        return Parser(Language(getattr(module,factory)()))
    except (ImportError, LookupError, OSError, RuntimeError, ValueError, TypeError, AttributeError):
        return None


def syntax(source, lang, optional=False):
    names = set()
    if lang == "python":
        try:
            for node in ast.walk(ast.parse(source)):
                if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
                    names.add(node.name)
            return names, "python-ast"
        except (SyntaxError,ValueError,RecursionError):
            pass
    parser = parser_for(lang) if optional and lang else None
    if parser:
        tree = parser.parse(source.encode())
        nodes = [tree.root_node]
        while nodes:
            node=nodes.pop()
            if node.type.endswith(("_definition","_declaration")):
                ident=node.child_by_field_name("name")
                if ident:
                    names.add(ident.text.decode(errors="replace"))
            nodes.extend(node.named_children)
        return names,"tree-sitter"
    return names,"pattern" if lang else "unknown"


def declarations(text):
    return {x for x in WORD.findall(text[:4000]) if x not in STOP}


def fact(task,key):
    p=parts(task)[key]
    lang=LANG.get(Path(p["path"]).suffix.lower().lstrip("."))
    raw=p["patch"]
    defs,uses,intervals,deleted,imports={}, {}, [], {}, []
    plus=[]
    active=False
    for row in raw.decode(errors="replace").split("\n"):
        span=re.match(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@",row)
        if span:
            active=True
            n=int(span[3])
            intervals.append([n,n+max(1,int(span[4] or 1))-1])
            continue
        if not active or not row:
            continue
        text=row[1:]
        if row[0] in "+-":
            named={next(x for x in m.groups() if x) for m in DECL.finditer(text[:2000])}
            if row.startswith("+"):
                plus.append((n,text))
                if IMPORT.match(text):
                    imports.append([n,text[:200]])
                for name in named:
                    defs[name]=n
                for name in declarations(text)-named:
                    uses.setdefault(name,n)
            else:
                for name in named:
                    deleted[name]=n
        if row[0] in " +":
            n+=1
    backend="unknown"
    if plus:
        # Parsing is advisory. Do not import or execute project modules.
        source="\n".join(t for _,t in plus)
        names,backend=syntax(source,lang,optional=USE_TREESITTER)
        for name in names:
            defs.setdefault(name,next((i for i,s in plus if name in s),plus[0][0]))
    return dict(task=task,key=key,path=p["path"],defs=defs,uses=uses,imports=imports,
                removed=sorted(set(deleted)-set(defs)),ranges=intervals,parser=backend,
                binary=b"GIT binary patch" in raw or b"\x00" in raw)


USE_TREESITTER=False


def cache_path():
    return Path(line("rev-parse","--git-path","task-history-v5.sqlite3")).absolute()


def rebuild(h,limit):
    require(sqlite3 is not None,"This Python build lacks sqlite3.")
    tasks=timeline(h)[-limit:]
    path=cache_path()
    require(not path.is_symlink() and (not path.exists() or path.is_file() and path.stat().st_nlink==1),
            "Invalid cache path.")
    db=sqlite3.connect(path)
    try:
        with db:
            db.execute("DROP TABLE IF EXISTS facts")
            db.execute("CREATE TABLE facts (id TEXT PRIMARY KEY, data TEXT)")
            for task in tasks:
                db.execute("INSERT INTO facts VALUES (?,?)",(task,json.dumps([fact(task,k) for k in parts(task)])))
    finally:
        db.close()
    return dict(indexed=len(tasks),cache=str(path))


def cached(tasks):
    """The optional cache only guides suggestions. Never trust it for writes."""
    found={}
    if sqlite3 and not cache_path().is_symlink() and cache_path().is_file():
        try:
            db=sqlite3.connect(cache_path().as_uri()+"?mode=ro",uri=True)
            try:
                for task in tasks:
                    row=db.execute("SELECT data FROM facts WHERE id=?",(task,)).fetchone()
                    if row:
                        found[task]=json.loads(row[0])
            finally:
                db.close()
        except (sqlite3.Error,ValueError):
            found.clear()
    return {t:found[t] if t in found else [fact(t,k) for k in parts(t)] for t in tasks}


def intersects(a,b):
    return a["path"]==b["path"] and any(i<=l and k<=j for i,j in a["ranges"] for k,l in b["ranges"])


def suggest(h,data,limit):
    tasks=timeline(h)[-limit:]
    rows=cached(tasks)
    info={}
    for t in tasks:
        labels=annotation(t)[2]
        text=" ".join([meta(t)["task"],labels.get("title",""),labels.get("note","")])
        info[t]=(set(WORD.findall(text.casefold()))-{"py","ts","js","the","and"},
                 int(line("show","-s","--no-show-signature","--format=%ct",t)))
    pairs=[]
    for j,t in enumerate(tasks):
        for prev in tasks[:j]:
            match=[(a,b) for a in rows[prev] for b in rows[t]]
            reasons={}
            if any(intersects(a,b) or a["defs"].keys() & b["defs"].keys() for a,b in match):
                reasons["region_or_symbol"]=35
            if any(a["path"]==b["path"] for a,b in match):
                reasons["path"]=20
            if any(a["defs"].keys() & b["uses"].keys() or b["defs"].keys() & a["uses"].keys() for a,b in match):
                reasons["reference"]=20
            if info[t][0]&info[prev][0]:
                reasons["label"]=15
            if abs(info[t][1]-info[prev][1])<=1800:
                reasons["time"]=10
            score=sum(reasons.values())
            if score>=25:
                pairs.append(dict(task=t,related=prev,score=score,reasons=reasons,
                                  candidate_features=[k for k,v in data.items() if prev in v]))
    return dict(confirmed=False, pairs=sorted(pairs,key=lambda x:-x["score"]),
                unassigned=[t for t in tasks if not any(t in v for v in data.values())])


def analyze(h,members,data):
    ordered(h,members)
    facts=[]
    selected=set()
    for task in timeline(h):
        for k in parts(task):
            f=fact(task,k)
            facts.append(f)
            if k in members.get(task,[]):
                selected.add(k)
    owners={f["key"]:[k for k,v in data.items() if f["key"] in v.get(f["task"],[])] for f in facts}
    edges=[]
    providers={}
    for a in facts:
        for name in a["defs"]:
            providers.setdefault(name,[]).append(a)
    # Consumers can be recorded before a provider, including in the same task.
    for b in facts:
        for symbol,number in b["uses"].items():
            for a in providers.get(symbol,[]):
                if a["key"]==b["key"]:
                    continue
                edges.append(dict(source=a["key"],target=b["key"],symbol=symbol,
                                  definition=[a["path"],a["defs"][symbol]],reference=[b["path"],number],
                                  reason="symbol",risk="potential"))
    graph={f["key"]:f for f in facts}
    def closure(reverse):
        reach=set(selected)
        while True:
            new=set()
            for e in edges:
                a,b=e["source"],e["target"]
                if reverse:
                    a,b=b,a
                if a in reach:
                    new.add(b)
            if new<=reach:
                return reach-selected
            reach.update(new)
    up,down=closure(True),closure(False)
    relevant=selected|up|down
    overlap=[dict(source=a["key"],target=b["key"],path=a["path"],reason="overlap" if intersects(a,b) else "same-file")
             for a in facts if a["key"] in selected for b in facts
             if b["key"] not in selected and b["path"]==a["path"]]
    unknown=any(f["binary"] or f["parser"]=="unknown" for f in facts if f["key"] in selected)
    return dict(risk="review" if up or down or overlap else "unknown" if unknown else "low",
                prerequisites=sorted(up), dependents=sorted(down), shared_paths=overlap,
                references=[e for e in edges if e["source"] in relevant and e["target"] in relevant],
                nodes=[dict(graph[k],features=owners[k]) for k in sorted(relevant|{x["target"] for x in overlap})],
                incomplete=unknown)
