"""Replace the home directory with ``~`` in text files, and check files for the home path, login or host name
and the board / ASIC ids.

    python3 port/device/redact_paths.py PATH [PATH ...]           rewrite in place (directories recursively)
    python3 port/device/redact_paths.py --check PATH [PATH ...]   list the files that still name them
    python3 port/device/redact_paths.py --check --tracked         ... every file `git ls-files` lists (work tree)
    python3 port/device/redact_paths.py --check --staged          ... the staged content of every file in the
                                                                  index (the tree the next commit records)
    python3 port/device/redact_paths.py --check --objects         ... every object in the object database of the
                                                                  repository in the current directory
    --check ... --no-board-ids                                    without the board-id value list (says so)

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
from ``home path``, ``login name``, ``host name``, ``board id`` (below); the matched text is never printed, and
file names are printed with the home path, login and host name replaced.  Exit 1 if a file is listed or the
file list (or the board-id value list) could not be read, else 0.  A name shorter than 3 characters is not
checked as a word (it would match everywhere); the output says so.

Board ids (added 2026-12-08, user instruction: the hook must block board / ASIC ids too).  Check mode reads the
value list that ``port/device/board_ids.py`` writes from ``tt-smi -s`` OUTSIDE the repository:
``$TT_VGGT_OMEGA_BOARD_IDS`` if set, else ``${XDG_CONFIG_HOME:-~/.config}/tt-vggt-omega/board_ids.json``
(schema ``board-ids/1``: ``{"values": {<key>: [<value>, ...]}}`` for the eight snapshot keys of
``redact_ttsmi.KEYS``).  A missing or unreadable list, and one from which no search term follows (below;
``searchable_terms``, also used by ``board_ids.py``), makes every check FAIL (exit 1, nothing checked; the
message names the command that creates the list) unless ``--no-board-ids`` is given, and then stdout says that
board ids were not checked.  The rewrite does not read the list.  From the list, in memory only:
  - ``Hostname`` values are host names (whole word, first label too), like the host name read at run time;
  - every other value gives case-insensitive byte-substring search terms: the value as written; for a numeric
    value (hex with or without ``0x``; a value of decimal digits only is read both as hex digits and as a
    decimal number) its hex digits, the same without leading zeros, its decimal form, and the hex forms with
    ``0x`` in front; for ``BOARD_ID_HIGH``/``BOARD_ID_LOW`` and ``ASIC_ID_HIGH``/``ASIC_ID_LOW`` the high and
    low hex digits concatenated, the low part as is and zero-padded to 8 digits, with and without ``0x``, and
    the decimal form of the padded concatenation.  Only terms of at least 6 characters are searched (shorter
    ones coincide with measurement data) and terms that are only zeros (after ``0x``) are not searched; the
    output gives both counts, never a term.
A file holding a term is listed as ``board id``.  File names and object paths are printed with the terms
replaced by ``<board id>``.  No value or term is printed or written anywhere.

Objects (``--objects``): every object ``git cat-file --batch-all-objects`` lists, reachable or not -- blob
contents, tree entry names, the full text of commits and tags (author, committer, e-mail, message).  stdout:
``<object id> <type> <path>: <what>`` per listed object (``<path>`` = the first path ``git rev-list --objects
--all`` gives it, else ``-``) and a count line.  For the publication check in a fresh clone
(``port/PUBLISH_CHECK.md``).
"""
import argparse
import getpass
import json
import os
import re
import socket
import subprocess
import sys
import tempfile

BINARY_PROBE = 8000
RETRIES = 3
_TILDE = b"~"
BOARD_IDS_ENV = "TT_VGGT_OMEGA_BOARD_IDS"
BOARD_IDS_SCHEMA = "board-ids/1"
BOARD_IDS_CMD = "port/device/board_run.sh <name> 120 --logs <DIR> --owner <NAME> -- port/device/board_ids.py"
ID_KEYS = ("Hostname", "board_id", "BOARD_ID", "BOARD_ID_HIGH", "BOARD_ID_LOW", "ASIC_ID", "ASIC_ID_HIGH",
           "ASIC_ID_LOW")                                 # = redact_ttsmi.KEYS
ID_PAIRS = (("BOARD_ID_HIGH", "BOARD_ID_LOW"), ("ASIC_ID_HIGH", "ASIC_ID_LOW"))
MIN_TERM = 6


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
BOARD_IDS = None        # check mode: the loaded value list (_BoardIds, set by use_board_ids); None = not checked


def _word_re(name):
    return re.compile(rb"(?<![A-Za-z0-9_])" + re.escape(os.fsencode(name)) + rb"(?![A-Za-z0-9_])", re.I)


def board_ids_path():
    """Where the board-id value list is: $TT_VGGT_OMEGA_BOARD_IDS, else ${XDG_CONFIG_HOME:-~/.config}/..."""
    p = os.environ.get(BOARD_IDS_ENV, "")
    if p:
        return os.path.abspath(os.path.expanduser(p))
    base = os.environ.get("XDG_CONFIG_HOME", "")
    if not os.path.isabs(base):                       # unset, empty or relative: the XDG default
        base = os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "tt-vggt-omega", "board_ids.json")


def load_board_ids(path):
    """{key: [value, ...]} of a board-ids/1 value list.  Raises OSError, or ValueError with a text that never
    holds a value."""
    with open(path, "rb") as f:
        raw = f.read()
    try:
        doc = json.loads(raw.decode("utf-8"))
    except ValueError:                                # also UnicodeDecodeError; its text would show bytes
        raise ValueError("not UTF-8 JSON") from None
    if not isinstance(doc, dict) or doc.get("schema") != BOARD_IDS_SCHEMA or not isinstance(doc.get("values"), dict):
        raise ValueError("not a {} value list".format(BOARD_IDS_SCHEMA))
    values = {}
    for key, vs in doc["values"].items():
        if key not in ID_KEYS:
            raise ValueError("unknown key in the value list")
        if not isinstance(vs, list) or not all(isinstance(v, str) for v in vs):
            raise ValueError("the values of {} are not a list of strings".format(key))
        values[key] = [v.strip() for v in vs if v.strip()]
    if not any(values.get(k) for k in ID_KEYS if k != "Hostname"):
        raise ValueError("no board or ASIC id value in the list")
    searchable_terms(values)
    return values


_NUMERIC = re.compile(r"(0[xX])?([0-9A-Fa-f]+)\Z")


def _id_forms(value):
    """(set of lower-case forms of one id value, [the integers it may stand for])."""
    v = value.strip().lower()
    forms = {v}
    m = _NUMERIC.match(v)
    if m is None:
        return forms, []                              # not numeric: as written only
    digits = m.group(2)
    n = int(digits, 16)
    ints = [n]
    for h in (digits, digits.lstrip("0") or "0"):
        forms |= {h, "0x" + h}
    forms.add(str(n))
    if m.group(1) is None and digits.isdigit():       # decimal digits only: also a decimal number
        d = int(digits, 10)
        ints.append(d)
        forms |= {digits.lstrip("0") or "0", str(d), format(d, "x"), "0x" + format(d, "x")}
    return forms, ints


def id_terms(values):
    """(sorted search terms (bytes) of >= MIN_TERM characters, number of shorter or all-zero terms skipped) for
    the id values of the list (``Hostname`` excluded: it is a host name)."""
    forms = set()
    for key in ID_KEYS:
        if key != "Hostname":
            for v in values.get(key, ()):
                forms |= _id_forms(v)[0]
    for hk, lk in ID_PAIRS:
        for hv in values.get(hk, ()):
            for lv in values.get(lk, ()):
                for hi in _id_forms(hv)[1]:
                    for lo in _id_forms(lv)[1]:
                        for c in ("{:x}{:x}".format(hi, lo), "{:x}{:08x}".format(hi, lo)):
                            for t in (c, c.lstrip("0") or "0"):
                                forms |= {t, "0x" + t}
                        forms.add(str(int("{:x}{:08x}".format(hi, lo), 16)))

    def searched(t):
        body = t[2:] if t.startswith("0x") else t
        return len(t) >= MIN_TERM and set(body) - {"0"}
    terms = sorted((t.encode() for t in forms if searched(t)), key=lambda b: (-len(b), b))
    return terms, len(forms) - len(terms)


def searchable_terms(values):
    """id_terms(values), or ValueError (a text without any value) when there is no term: such a list would check
    no board id.  The one rule shared by the check (load_board_ids) and the reader (board_ids.py)."""
    terms, skipped = id_terms(values)
    if not terms:
        raise ValueError("no board or ASIC id search term of at least {} characters that is not all zeros: the list "
                         "would check no board id".format(MIN_TERM))
    return terms, skipped


class _BoardIds:
    """What check mode derives from the value list, in memory only."""

    def __init__(self, values):
        hosts = []
        for h in values.get("Hostname", ()):
            hosts += [h, h.split(".")[0]]
        hosts = [h for h in dict.fromkeys(hosts) if h]
        self.host_res = [_word_re(h) for h in hosts if len(h) >= 3]
        self.short_host = any(len(h) < 3 for h in hosts)
        terms, self.n_skipped = id_terms(values)
        self.n_terms = len(terms)
        self.id_re = re.compile(b"|".join(re.escape(t) for t in terms), re.I) if terms else None


def use_board_ids():
    """Load the value list for check mode: 0, or 1 after saying on stderr why the check cannot run."""
    global BOARD_IDS
    path = board_ids_path()
    try:
        BOARD_IDS = _BoardIds(load_board_ids(path))
        return 0
    except FileNotFoundError:
        why = "does not exist"
    except OSError as e:
        why = "cannot be read ({})".format(type(e).__name__)
    except ValueError as e:
        why = "cannot be used ({})".format(e)
    print("check FAILED: the board-id value list {} {}; nothing was checked.\n"
          "  It lives outside the repository and is created on the board host, under the board lock, by\n"
          "    {}\n"
          "  (another place: the environment variable {}; see port/PUBLISH_CHECK.md)"
          .format(display(path), why, BOARD_IDS_CMD, BOARD_IDS_ENV), file=sys.stderr)
    return 1


def _word_res():
    """WORD_RES plus the host names of the value list (check mode)."""
    if BOARD_IDS is None or not BOARD_IDS.host_res:
        return WORD_RES
    return dict(WORD_RES, **{"host name": WORD_RES["host name"] + BOARD_IDS.host_res})


def redact_text(data):
    """``data`` (bytes) with every home-directory prefix replaced by ``~``."""
    return PREFIX_RE.sub(_TILDE, data) if PREFIX_RE is not None else data


def findings(data):
    """Kinds of identifying text in ``data`` (bytes): a subset of home path, login name, host name, board id."""
    found = []
    if CHECK_PREFIX_RE is not None and CHECK_PREFIX_RE.search(data):
        found.append("home path")
    for kind, res in _word_res().items():
        if any(r.search(data) for r in res):
            found.append(kind)
    if BOARD_IDS is not None and BOARD_IDS.id_re is not None and BOARD_IDS.id_re.search(data):
        found.append("board id")
    return found


def display(path):
    """A file name safe to print: home path -> ~, login / host name words -> <login> / <host>, board-id terms
    -> <board id>."""
    b = redact_text(os.fsencode(path))
    for kind, res in _word_res().items():
        for r in res:
            b = r.sub(b"<login>" if kind == "login name" else b"<host>", b)
    if BOARD_IDS is not None and BOARD_IDS.id_re is not None:
        b = BOARD_IDS.id_re.sub(b"<board id>", b)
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


def _tree_names(data, hash_len):
    """The entry names of a raw tree object (``<mode> <name>\\0<hash>`` ...), one per line."""
    names, pos = [], 0
    while pos < len(data):
        sp = data.index(b" ", pos)
        nul = data.index(b"\0", sp)
        names.append(data[sp + 1:nul])
        pos = nul + 1 + hash_len
    return b"\n".join(names)


def object_contents():
    """(``<id> <type> <path or ->``, bytes) for every object of the repository in the current directory
    (``git cat-file --batch-all-objects``, reachable or not), streamed: blob contents, tree entry names, the full
    text of commits and tags.  The path (first one ``git rev-list --objects --all`` gives) is already display()ed."""
    paths = {}
    out = subprocess.run(["git", "rev-list", "--objects", "--all"], capture_output=True, check=True, timeout=300).stdout
    for line in out.split(b"\n"):
        oid, _, path = line.partition(b" ")
        if path and oid not in paths:
            paths[oid] = path
    p = subprocess.Popen(["git", "cat-file", "--batch-all-objects", "--batch", "--unordered"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        while True:
            header = p.stdout.readline()
            if not header:
                break
            parts = header.split()
            if len(parts) != 3:
                raise RuntimeError("unexpected git cat-file output")
            oid, otype, size = parts[0], os.fsdecode(parts[1]), int(parts[2])
            data = p.stdout.read(size)
            if len(data) != size or p.stdout.read(1) != b"\n":
                raise RuntimeError("short git cat-file output")
            if otype == "tree":
                data = _tree_names(data, len(oid) // 2)
            path = paths.get(oid)
            yield "{} {} {}".format(os.fsdecode(oid), otype, display(os.fsdecode(path)) if path else "-"), data
        p.stdout.close()
        if p.wait(timeout=60) != 0:
            raise RuntimeError("git cat-file --batch-all-objects failed")
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()


def check(source, what="file(s)", label=display):
    """Print the listed files (objects); return 1 if any (or the list could not be read), else 0."""
    listed = n = 0
    try:
        for name, data in source:
            n += 1
            kinds = findings(data)
            if kinds:
                listed += 1
                print("{}: {}".format(label(name), ", ".join(kinds)))
    except (OSError, subprocess.SubprocessError, RuntimeError, ValueError) as e:
        print("check FAILED: cannot read the {} ({})".format("objects" if what == "object(s)" else "files",
                                                             type(e).__name__), file=sys.stderr)
        return 1
    for kind in SHORT_NAMES:
        print("note: the {} has fewer than 3 characters and is not checked as a word".format(kind))
    if BOARD_IDS is None:
        print("note: board ids were NOT checked (--no-board-ids)")
        print("{} of {} {} name the home path, login or host".format(listed, n, what))
    else:
        if BOARD_IDS.short_host:
            print("note: a host name of the board-id value list has fewer than 3 characters and is not checked "
                  "as a word")
        print("note: board ids: {} search term(s) checked; {} term(s) shorter than {} characters or all zeros not "
              "checked".format(BOARD_IDS.n_terms, BOARD_IDS.n_skipped, MIN_TERM))
        print("{} of {} {} name the home path, login, host or a board id".format(listed, n, what))
    return 1 if listed else 0


def _path_contents(paths):
    for path, problem in iter_files(paths):
        if problem is not None and not problem.startswith("symbolic link"):
            raise OSError("{}: {}".format(display(path), problem))
        if problem is None:
            with open(path, "rb") as f:
                yield path, f.read()


def main(argv=None):
    global BOARD_IDS
    ap = argparse.ArgumentParser(prog="redact_paths.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true",
                    help="list files that name the home path, login or host, or hold a board id")
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--tracked", action="store_true", help="with --check: every file git ls-files lists")
    src.add_argument("--staged", action="store_true", help="with --check: the staged content of every index file")
    src.add_argument("--objects", action="store_true",
                     help="with --check: every object of the repository in the current directory, reachable or not")
    ap.add_argument("--no-board-ids", action="store_true",
                    help="with --check: run without the board-id value list (board ids are then NOT checked)")
    ap.add_argument("paths", nargs="*")
    a = ap.parse_args(argv)
    if (a.tracked or a.staged or a.objects) and (not a.check or a.paths):
        ap.error("--tracked / --staged / --objects go with --check and no PATH")
    if a.no_board_ids and not a.check:
        ap.error("--no-board-ids goes with --check")
    if not (a.paths or a.tracked or a.staged or a.objects):
        ap.error("no PATH given")
    BOARD_IDS = None
    if not a.check:
        return rewrite(a.paths)
    if not a.no_board_ids and use_board_ids() != 0:
        return 1
    if a.tracked:
        return check(tracked_contents())
    if a.staged:
        return check(staged_contents())
    if a.objects:
        return check(object_contents(), what="object(s)", label=str)
    return check(_path_contents(a.paths))


if __name__ == "__main__":
    sys.exit(main())
