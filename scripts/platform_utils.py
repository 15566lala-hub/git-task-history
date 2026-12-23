"""Host integration for Windows, macOS and Linux."""
import os
from pathlib import Path
import shlex
import shutil
import stat
import sys
import time


def lock_file(file):
    # Held until the context manager closes the descriptor.
    if os.name == "nt":
        import msvcrt
        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_LOCK, 1)
    else:
        import fcntl
        fcntl.flock(file, fcntl.LOCK_EX)


def replace(src, dest):
    for attempt in range(5):
        try:
            os.replace(src, dest)
            return
        except PermissionError:
            if os.name != "nt" or attempt == 4:
                raise
            time.sleep(0.05 * (attempt + 1))


def hook_command(script, marker, host):
    if os.name != "nt":
        return shlex.join([sys.executable, "-I", "-B", str(script), marker, host])
    # A bare executable name works in PowerShell, cmd and Git Bash. Avoid
    # interpolating shell metacharacters inside a double-quoted argument.
    path = script.as_posix()
    if any(c in path for c in '"$%\x60!\r\n'):
        raise ValueError("Choose a Skill path without shell expansion characters.")
    if not shutil.which("python.exe"):
        raise ValueError("Add Python 3.11+ to PATH, then retry setup.")
    return f'python.exe -I -B -X utf8 "{path}" {marker} {host}'


def junction(path):
    return os.name == "nt" and getattr(path.lstat(), "st_reparse_tag", None) == stat.IO_REPARSE_TAG_MOUNT_POINT


def linked(path):
    return path.is_symlink() or (path.exists() and junction(path))


def link_skill(link, source):
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(source), str(link))
    else:
        link.symlink_to(source, target_is_directory=True)


def unlink_skill(link):
    if junction(link):
        link.rmdir()
    elif link.is_symlink():
        link.unlink()


def utf8():
    if os.name == "nt":
        for stream in (sys.stdin, sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8")
