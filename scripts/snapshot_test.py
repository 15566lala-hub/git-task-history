"""Run an explicitly trusted argv in a disposable export. No security isolation."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from history import git, require


def run(tree, argv, timeout=60):
    require(isinstance(argv,list) and argv and all(isinstance(v,str) for v in argv)
            and argv[0] and all("\0" not in v for v in argv), "Supply a test command as an argument list.")
    require(0 < timeout <= 600, "Use a timeout of 1 to 600 seconds.")
    command=list(argv)
    if command[0] in ("python","python3"):
        command[0]=sys.executable
    with tempfile.TemporaryDirectory(prefix="gth-probe-") as folder:
        root=Path(folder)/"src"
        root.mkdir()
        index=dict(os.environ,GIT_INDEX_FILE=str(Path(folder)/"index"))
        git("read-tree",tree,env=index)
        for entry in git("ls-files","-s","-z",env=index).split(b"\0"):
            if entry:
                require(entry.startswith((b"100644 ",b"100755 ")),
                        "Tests require regular files. Symlinks and submodules are unsupported.")
        git("checkout-index","-a","--prefix="+root.as_posix()+"/",env=index)
        env={k:v for k,v in os.environ.items() if k.upper() in
             {"PATH","SYSTEMROOT","WINDIR","COMSPEC","PATHEXT","LANG","LC_ALL","SYSTEMDRIVE"}}
        env.update(HOME=folder,USERPROFILE=folder,TEMP=folder,TMP=folder,TMPDIR=folder,PYTHONUTF8="1")
        try:
            status=subprocess.run(command,cwd=root,env=env,timeout=timeout,stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode
        except subprocess.TimeoutExpired:
            return "timeout"
        return {0:"pass",1:"fail"}.get(status,"unknown")
