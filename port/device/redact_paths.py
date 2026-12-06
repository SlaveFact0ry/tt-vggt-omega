"""Replace the home directory with ``~`` in text files, and check files for the home path, login or host name.

    python3 port/device/redact_paths.py PATH [PATH ...]           rewrite in place (directories recursively)
    python3 port/device/redact_paths.py --check PATH [PATH ...]   list the files that still name them
    python3 port/device/redact_paths.py --check --tracked         ... every file `git ls-files` lists (work tree)
    python3 port/device/redact_paths.py --check --staged          ... the staged content of every file in the
                                                                  index (the tree the next commit records)

Added 2026-12-06 (user instruction: hide the host name).  On the machine of this port the host name equals
the account name, and the tools write it as part of absolute paths (/home/<account>/...).  Nothing about any
machine is written in this file: the home directory, the login name and the host name are read when it runs
(``os.path.expanduser("~")``, ``getpass.getuser()``, ``socket.gethostname()``).  Standard library only (the
system ``python3`` runs it from ``port/device/board_run.sh``).

Rewrite: every occurrence of the home directory -- also its realpath and ``/home/<login>`` where those differ
-- becomes ``~`` when the next character ends the name: ``/``, the end of the text, or any character other than
a letter, digit, ``_``, ``-`` or ``.``.  A ``.`` ends it only when it is followed by whitespace, the end of the
text or one of ``"'`)]}>,;:`` (a sentence or a quoted string ends there: ``<home>.`` -> ``~.``); otherwise the
``.`` continues the name and nothing is replaced (``<home>.bak``, ``<home>..``), as for ``<home>2``,
``<home>_x`` and ``<home>-old`` (other directories).  ``<home>/.cache`` is ``~/.cache``.  Binary files (a NUL byte in the first 8000 bytes, git's test) are
skipped, symbolic links are not followed, a directory named ``.git`` is never entered and a path inside one is
refused.  Idempotent.  A changed file is written through a temporary file in its directory and ``os.replace``,
and only if its size and mtime did not change since it was read (a concurrent append makes it start over, at
most three times, then it is an error).  Exit 0 when every file was processed, 1 otherwise.  stdout: one line
per rewritten file; file names are printed with the same replacement applied.

Check: a file is listed when it contains the home path (any form above) followed by anything but a letter,
digit or ``_`` -- so also ``<home>.bak`` and ``<home>-old``, which the rewrite leaves -- or the login name or the
host name
(also its first label) as a whole word, case-insensitive (not preceded or followed by a letter, digit or
``_``).  Binary files are checked too.  stdout: one line per listed file, ``<path>: <what>`` with ``<what>``
from ``home path``, ``login name``, ``host name``; the matched text is never printed, and file names are
printed with the home path, login and host name replaced.  Exit 1 if a file is listed or the file list could
not be read, else 0.  A name shorter than 3 characters is not checked as a word (it would match everywhere);
the output says so.
"""
import argparse
import getpass
import os
import re
import socket
import subprocess
import sys
import tempfile

BINARY_PROBE = 8000
RETRIES = 3
_TILDE = b"~"


def _identity():
    """(home path prefixes, {kind: [names]}) of the user running this, read now."""
    home = os.path.expanduser("~").rstrip("/")
    login = getpass.getuser()
    host = socket.gethostname()
    prefixes = []
    for p in (home, os.path.realpath(home) if home else "", "/home/" + login if login else ""):
        p = p.rstrip("/")
        if p and p not in prefixes:
            prefixes.append(p)
    names = {"login name": [login], "host name": [host, host.split(".")[0]]}
    for kind in names:
        names[kind] = [n for n in dict.fromkeys(names[kind]) if n]
    return sorted(prefixes, key=len, reverse=True), names


PREFIXES, NAMES = _identity()
_PREFIXES_RE = b"(?:" + b"|".join(re.escape(os.fsencode(p)) for p in PREFIXES) + b")"
# rewrite: the next character ends the name (see the docstring: a '.' only before whitespace, the end or "'`)]}>,;:)
PREFIX_RE = re.compile(_PREFIXES_RE + rb"""(?![A-Za-z0-9_\-]|\.(?![\s"'`)\]}>,;:]|\Z))""") if PREFIXES else None
# check: also <home>.bak, <home>-old (left by the rewrite); only a letter, digit or '_' makes it another name
CHECK_PREFIX_RE = re.compile(_PREFIXES_RE + rb"(?![A-Za-z0-9_])") if PREFIXES else None
WORD_RES = {kind: [re.compile(rb"(?<![A-Za-z0-9_])" + re.escape(os.fsencode(n)) + rb"(?![A-Za-z0-9_])", re.I)
                   for n in ns if len(n) >= 3]
            for kind, ns in NAMES.items()}
SHORT_NAMES = sorted(kind for kind, ns in NAMES.items() if any(len(n) < 3 for n in ns))


def redact_text(data):
    """``data`` (bytes) with every home-directory prefix replaced by ``~``."""
    return PREFIX_RE.sub(_TILDE, data) if PREFIX_RE is not None else data


def findings(data):
    """Kinds of identifying text in ``data`` (bytes): a subset of home path, login name, host name."""
    found = []
    if CHECK_PREFIX_RE is not None and CHECK_PREFIX_RE.search(data):
        found.append("home path")
    for kind, res in WORD_RES.items():
        if any(r.search(data) for r in res):
            found.append(kind)
    return found


def display(path):
    """A file name safe to print: home path -> ~, login / host name words -> <login> / <host>."""
    b = redact_text(os.fsencode(path))
    for kind, res in WORD_RES.items():
        for r in res:
            b = r.sub(b"<login>" if kind == "login name" else b"<host>", b)
    return os.fsdecode(b)


def is_binary(data):
    return b"\0" in data[:BINARY_PROBE]


def _in_git_dir(path):
    return ".git" in os.path.normpath(os.path.abspath(path)).split(os.sep)


def iter_files(paths):
    """(path, problem) for every regular file under ``paths``: no symlinks, never inside .git."""
    for top in paths:
        if _in_git_dir(top):
            yield top, "inside a .git directory: not touched"
        elif os.path.islink(top):
            yield top, "symbolic link: not followed"
        elif os.path.isdir(top):
            for dirpath, dirnames, filenames in os.walk(top):
                dirnames[:] = sorted(d for d in dirnames if d != ".git" and not os.path.islink(os.path.join(dirpath, d)))
                for f in sorted(filenames):
                    p = os.path.join(dirpath, f)
                    if not os.path.islink(p) and os.path.isfile(p):
                        yield p, None
        elif os.path.isfile(top):
            yield top, None
        else:
            yield top, "not a file or directory"


def rewrite_file(path):
    """Number of replacements written (0 = unchanged or binary).  Raises OSError / RuntimeError."""
    for _ in range(RETRIES):
        st = os.stat(path)
        with open(path, "rb") as f:
            data = f.read()
        if is_binary(data):
            return 0
        new, n = PREFIX_RE.subn(_TILDE, data) if PREFIX_RE is not None else (data, 0)
        if n == 0:
            return 0
        fd, tmp = tempfile.mkstemp(prefix="." + os.path.basename(path) + ".", suffix=".redact", dir=os.path.dirname(path) or ".")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(new)
            os.chmod(tmp, st.st_mode & 0o7777)
            now = os.stat(path)
            if (now.st_size, now.st_mtime_ns) == (st.st_size, st.st_mtime_ns):
                os.replace(tmp, path)
                tmp = None
                return n
        finally:
            if tmp is not None and os.path.exists(tmp):
                os.unlink(tmp)
    raise RuntimeError("the file kept changing while it was rewritten")


def rewrite(paths):
    rc = 0
    for path, problem in iter_files(paths):
        if problem is not None:
            print("{}: {}".format(display(path), problem), file=sys.stderr)
            if not problem.startswith("symbolic link"):
                rc = 1
            continue
        try:
            n = rewrite_file(path)
        except (OSError, RuntimeError) as e:
            print("{}: not rewritten ({}: {})".format(display(path), type(e).__name__,
                                                      getattr(e, "strerror", None) or e), file=sys.stderr)
            rc = 1
            continue
        if n:
            print("{}: {} home path(s) replaced".format(display(path), n))
    return rc


def _git(top, *args, data=None):
    return subprocess.run(["git", "-C", top, *args], input=data, capture_output=True, check=True, timeout=300).stdout


def _git_top():
    return os.fsdecode(subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, check=True,
                                      timeout=60).stdout).strip()


def tracked_contents():
    """(path relative to the repo top, bytes) for every tracked regular file in the work tree."""
    top = _git_top()
    for rel in os.fsdecode(_git(top, "ls-files", "-z")).split("\0"):
        p = os.path.join(top, rel)
        if rel and not os.path.islink(p) and os.path.isfile(p):
            with open(p, "rb") as f:
                yield rel, f.read()


def staged_contents():
    """(path, bytes) for every stage-0 regular file in the index, its staged blob (git cat-file --batch)."""
    top = _git_top()
    entries = []
    for line in os.fsdecode(_git(top, "ls-files", "-s", "-z")).split("\0"):
        if not line:
            continue
        meta, rel = line.split("\t", 1)
        mode, sha, stage = meta.split()
        if stage == "0" and mode in ("100644", "100755"):
            entries.append((rel, sha))
    if not entries:
        return
    out = _git(top, "cat-file", "--batch", data="".join(sha + "\n" for _, sha in entries).encode())
    pos = 0
    for rel, sha in entries:
        nl = out.index(b"\n", pos)
        header = out[pos:nl].split()
        if len(header) != 3 or header[1] != b"blob":
            raise RuntimeError("unexpected git cat-file output for {}".format(display(rel)))
        size = int(header[2])
        yield rel, out[nl + 1:nl + 1 + size]
        pos = nl + 1 + size + 1


def check(source):
    """Print the listed files; return 1 if any (or the list could not be read), else 0."""
    listed = n = 0
    try:
        for name, data in source:
            n += 1
            what = findings(data)
            if what:
                listed += 1
                print("{}: {}".format(display(name), ", ".join(what)))
    except (OSError, subprocess.SubprocessError, RuntimeError, ValueError) as e:
        print("check FAILED: cannot read the files ({})".format(type(e).__name__), file=sys.stderr)
        return 1
    for kind in SHORT_NAMES:
        print("note: the {} has fewer than 3 characters and is not checked as a word".format(kind))
    print("{} of {} file(s) name the home path, login or host".format(listed, n))
    return 1 if listed else 0


def _path_contents(paths):
    for path, problem in iter_files(paths):
        if problem is not None and not problem.startswith("symbolic link"):
            raise OSError("{}: {}".format(display(path), problem))
        if problem is None:
            with open(path, "rb") as f:
                yield path, f.read()


def main(argv=None):
    ap = argparse.ArgumentParser(prog="redact_paths.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="list files that name the home path, login or host")
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--tracked", action="store_true", help="with --check: every file git ls-files lists")
    src.add_argument("--staged", action="store_true", help="with --check: the staged content of every index file")
    ap.add_argument("paths", nargs="*")
    a = ap.parse_args(argv)
    if (a.tracked or a.staged) and (not a.check or a.paths):
        ap.error("--tracked / --staged go with --check and no PATH")
    if not (a.paths or a.tracked or a.staged):
        ap.error("no PATH given")
    if not a.check:
        return rewrite(a.paths)
    if a.tracked:
        return check(tracked_contents())
    if a.staged:
        return check(staged_contents())
    return check(_path_contents(a.paths))


if __name__ == "__main__":
    sys.exit(main())
