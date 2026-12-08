"""Host tests of ``port/device/redact_paths.py`` (home directory -> ``~``; check for the home path, login and
host name).  The identity the module reads at run time is faked: ``HOME`` / ``LOGNAME`` / ``USER`` and
``socket.gethostname`` are patched before the module is loaded, and its ``main()`` runs in this process (the
command-line run as ``board_run.sh`` starts it is covered by ``test_board_run_host.py``).

Covered: the prefix forms (followed by ``/``, by a delimiter, at the end, by a sentence-ending ``.``; not when
the name continues, also with ``.``; the ``/home/<login>`` and realpath variants), ``--check`` flagging what the
rewrite leaves, idempotence, binary files skipped, symlinks and ``.git`` left alone,
the file mode kept, ``--check`` on paths and on a temporary git repository (``--tracked`` = work tree of the
tracked files, ``--staged`` = the staged blobs of every index entry), exit codes, usage errors, short names,
and that no output ever contains the home path, login or host name -- nor the module source the values of
this machine.

Board ids (2026-12-08): check mode reads a FAKE value list (``TT_VGGT_OMEGA_BOARD_IDS`` -> ``tmp_path``; the
real default place is never read, whether a real list exists or not).  Covered: the term forms (as written,
hex with / without ``0x`` and leading zeros, decimal, digits-only values read both ways, high+low
concatenations), the 6-character and all-zero rules and their counts, the list's ``Hostname`` as a host name,
fail-closed on a missing / invalid list -- also one that gives no search term (review 2026-12-08) -- for every
source, ``--no-board-ids``, the rewrite without a list, ``--objects`` (blobs, tree entry names, commit and tag
text, an unreachable object, a ``git cat-file`` that fails only at its end), the 6 characters counting a ``0x``,
and that no value or derived term is ever printed.
"""
from __future__ import annotations

import getpass
import importlib.util
import json
import os
import shutil
import socket
import subprocess

import pytest

_R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MOD = os.path.join(_R, "port", "device", "redact_paths.py")
FAKE_LOGIN = "qzuser"
FAKE_HOST = "qzhost.example"
# fake value list (the forms of tt-smi -s: hex strings with 0x, board_id without, a digits-only value, a 3-digit
# high part, a null-like word, zeros)
FAKE_IDS = {"Hostname": ["qzlisthost.lan"], "board_id": ["fa4e0b0a4d1d7"], "BOARD_ID": ["7350918264"],
            "BOARD_ID_HIGH": ["0x317"], "BOARD_ID_LOW": ["0x00fa4e02"], "ASIC_ID": ["None"],
            "ASIC_ID_HIGH": ["0x0"], "ASIC_ID_LOW": ["0x00000000"]}


def _write_ids(path, values=FAKE_IDS, schema="board-ids/1"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"schema": schema, "read_at": "2026-12-08T00:00:00Z", "values": values}))
    return path


def _listed(out):
    """The per-file (per-object) lines of a check's stdout: notes and the count line left out."""
    return [ln for ln in out.splitlines()[:-1] if not ln.startswith("note: ")]


def _load(monkeypatch, home, login=FAKE_LOGIN, host=FAKE_HOST):
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("LOGNAME", login)
    monkeypatch.setenv("USER", login)
    monkeypatch.setattr(socket, "gethostname", lambda: host)
    spec = importlib.util.spec_from_file_location("redact_paths_under_test", MOD)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def home(tmp_path):
    h = tmp_path / "hm" / "qzuser-home"
    h.mkdir(parents=True)
    return h


@pytest.fixture
def cli(monkeypatch, capsys, home, tmp_path):
    """run(args, cwd) -> (rc, stdout, stderr) of main() with the fake identity and the fake value list; no output
    may hold a value or a derived search term."""
    m = _load(monkeypatch, home)
    monkeypatch.setenv("TT_VGGT_OMEGA_BOARD_IDS", str(_write_ids(tmp_path / "ids" / "board_ids.json")))
    terms = [t.decode() for t in m.id_terms(FAKE_IDS)[0]]
    secret = [v for vs in FAKE_IDS.values() for v in vs if len(v) >= 6] + ["qzlisthost"] + terms

    def run(args, cwd):
        monkeypatch.chdir(cwd)
        capsys.readouterr()
        try:
            rc = m.main(args)
        except SystemExit as e:          # argparse
            rc = e.code
        out, err = capsys.readouterr()
        for value in (str(home), FAKE_LOGIN, FAKE_HOST, FAKE_HOST.split(".")[0], *secret):
            assert value.lower() not in (out + err).lower(), "a matched value was printed"
        return rc, out, err
    run.module = m
    return run


def test_prefix_forms(monkeypatch, home):
    m = _load(monkeypatch, home)
    h = str(home)
    cases = [
        (f"cwd: {h}/tt-vggt-omega/x.py", "cwd: ~/tt-vggt-omega/x.py"),
        (f'{{"root": "{h}", "p": "{h}/a"}}', '{"root": "~", "p": "~/a"}'),
        (f"{h}:{h}/b {h}\n", "~:~/b ~\n"),
        (f"{h}2/x {h}x {h}.bak {h}-old {h}_y", f"{h}2/x {h}x {h}.bak {h}-old {h}_y"),    # another name: kept
        (f"/home/{FAKE_LOGIN}/repo and /home/{FAKE_LOGIN}2", f"~/repo and /home/{FAKE_LOGIN}2"),
        ("nothing here", "nothing here"),
        # a '.' after the home dir: the end of a sentence or of a quoted string -> replaced ...
        (f"saved in {h}.", "saved in ~."),
        (f"saved in {h}.\nnext {h}. and\t{h}.\tx", "saved in ~.\nnext ~. and\t~.\tx"),
        (f'"msg": "wrote {h}.", (\'{h}.\') [{h}.] {h}.; {h}.: {h}., `{h}.`',
         '"msg": "wrote ~.", (\'~.\') [~.] ~.; ~.: ~., `~.`'),
        # ... a '.' that continues a name -> kept (as before); /. is a path inside the home dir
        (f"{h}.bak {h}.. {h}.x/y {h}.1", f"{h}.bak {h}.. {h}.x/y {h}.1"),
        (f"{h}/.cache/ttnn and {h}/./x", "~/.cache/ttnn and ~/./x"),
    ]
    for text, want in cases:
        assert m.redact_text(text.encode()) == want.encode(), text
        assert m.redact_text(want.encode()) == want.encode()                       # idempotent
    link = home.parent / "qzlink"
    link.symlink_to(home)
    m2 = _load(monkeypatch, link)                     # HOME is a symlink: its realpath is replaced as well
    assert m2.redact_text(f"{link}/a {home}/b".encode()) == b"~/a ~/b"


def test_check_flags_everything_the_rewrite_leaves(monkeypatch, home):
    """What the rewrite keeps because the name continues with '.' or '-' is still a "home path" for --check,
    also when the login is too short to be checked as a word; only a letter, digit or '_' makes another name."""
    for login in (FAKE_LOGIN, "ab"):
        m = _load(monkeypatch, home, login=login)
        for prefix in (str(home), f"/home/{login}"):
            for left in (f"{prefix}.bak", f"{prefix}..", f"{prefix}.x/y", f"{prefix}-old/z"):
                data = m.redact_text(left.encode())
                assert data == left.encode() and "home path" in m.findings(data), (login, left)
            for other in (f"{prefix}2/x", f"{prefix}_y"):
                assert "home path" not in m.findings(other.encode()), (login, other)
            for gone in (f"x {prefix}.", f"{prefix}/.cache", f'"{prefix}."'):
                assert "home path" not in m.findings(m.redact_text(gone.encode())), (login, gone)


def test_findings_and_display(monkeypatch, home):
    m = _load(monkeypatch, home)
    assert m.findings(f"x {home}/y".encode()) == ["home path", "login name"]    # the home dir names the login
    assert m.findings(f"x /home/{FAKE_LOGIN}2/y".encode()) == []
    assert m.findings(f"user {FAKE_LOGIN} logged in".encode()) == ["login name"]
    assert m.findings(f"user {FAKE_LOGIN.upper()}: x".encode()) == ["login name"]          # case-insensitive
    assert m.findings(f"{FAKE_LOGIN}2 my_{FAKE_LOGIN} {FAKE_LOGIN}x".encode()) == []       # not whole words
    assert m.findings(b"Hostname: qzhost") == ["host name"]                                # first label too
    assert m.findings(b"qzhost.example") == ["host name"]
    assert m.findings(b"\x00binary " + str(home).encode()) == ["home path", "login name"]  # binary checked too
    assert m.display(f"{home}/logs/{FAKE_LOGIN}-x/qzhost.txt") == "~/logs/<login>-x/<host>.txt"


def test_short_names_are_not_checked_as_words(monkeypatch, home, capsys):
    m = _load(monkeypatch, home, login="ab", host="qzhost")
    assert m.findings(b"ab cd ab") == [] and m.SHORT_NAMES == ["login name"]
    assert m.check([("f", b"text")]) == 0
    assert "the login name has fewer than 3 characters" in capsys.readouterr().out


def test_rewrite_in_place(cli, home, tmp_path):
    top = tmp_path / "tree"
    (top / "sub").mkdir(parents=True)
    (top / ".git").mkdir()
    a, b, c, g = top / "a.log", top / "sub" / "b.json", top / "bin.pt", top / ".git" / "config"
    a.write_text(f"wrote {home}/out.json\n(log {home}/logs/a.log)\n")
    a.chmod(0o640)
    b.write_text(f'{{"golden": "{home}/golden/x.pt"}}\n')
    c.write_bytes(b"\x80\x02\x00" + f"{home}/w.pt".encode())
    g.write_text(f"[core]\n\tworktree = {home}/x\n")
    (top / "link.log").symlink_to(a)
    rc, out, err = cli(["tree"], tmp_path)
    assert rc == 0, err
    assert a.read_text() == "wrote ~/out.json\n(log ~/logs/a.log)\n" and (a.stat().st_mode & 0o777) == 0o640
    assert b.read_text() == '{"golden": "~/golden/x.pt"}\n'
    assert c.read_bytes().endswith(f"{home}/w.pt".encode())                 # binary: skipped
    assert g.read_text() == f"[core]\n\tworktree = {home}/x\n"                # .git: never entered
    assert out.splitlines() == ["tree/a.log: 2 home path(s) replaced", "tree/sub/b.json: 1 home path(s) replaced"]
    assert not [f for f in os.listdir(top) if f.endswith(".redact")]
    before = {p: p.read_bytes() for p in (a, b, c, g)}
    rc, out, err = cli(["tree"], tmp_path)                                    # idempotent
    assert rc == 0 and out == "" and {p: p.read_bytes() for p in before} == before
    rc, out, err = cli(["tree/.git/config"], tmp_path)                        # inside .git: refused
    assert rc == 1 and "inside a .git directory" in err and g.read_text().endswith(f"{home}/x\n")
    rc, out, err = cli(["missing"], tmp_path)
    assert rc == 1 and "not a file or directory" in err


def _git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, timeout=60)


@pytest.mark.skipif(not shutil.which("git"), reason="git not available")
def test_check_modes_on_a_git_repo(cli, home, tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    (repo / "clean.txt").write_text("nothing\n")
    (repo / "paths.json").write_text(f'{{"p": "{home}/x"}}\n')
    (repo / "untracked.txt").write_text(f"{home}/y\n")
    (repo / "later.txt").write_text("clean at first\n")
    _git(repo, "add", "clean.txt", "paths.json", "later.txt")
    rc, out, err = cli(["--check", "--tracked"], repo)
    assert rc == 1 and _listed(out) == ["paths.json: home path, login name"], out
    rc, out, err = cli(["--check", "--staged"], repo)
    assert rc == 1 and _listed(out) == ["paths.json: home path, login name"], out
    # work tree vs index: --tracked reads the work tree, --staged the staged blob
    (repo / "paths.json").write_text('{"p": "~/x"}\n')
    (repo / "later.txt").write_text(f"built on {FAKE_HOST}\n")
    rc, out, err = cli(["--check", "--tracked"], repo)
    assert rc == 1 and _listed(out) == ["later.txt: host name"], out
    rc, out, err = cli(["--check", "--staged"], repo)
    assert rc == 1 and _listed(out) == ["paths.json: home path, login name"], out
    _git(repo, "add", "paths.json")
    (repo / "later.txt").write_text("clean again\n")
    rc, out, err = cli(["--check", "--staged"], repo)
    assert rc == 0 and _listed(out) == [], out
    assert out.splitlines()[-1] == "0 of 3 file(s) name the home path, login, host or a board id", out
    rc, out, err = cli(["--check", "--tracked"], repo)
    assert rc == 0, out
    rc, out, err = cli(["--check", "repo"], tmp_path)                       # paths: untracked too, never .git
    assert rc == 1 and [ln.split(":")[0] for ln in _listed(out)] == ["repo/untracked.txt"], out
    rc, out, err = cli(["--check", "--tracked"], tmp_path)                  # not a repository
    assert rc == 1 and "check FAILED" in err


def test_usage_errors(cli, tmp_path):
    for args in (["--tracked"], ["--check"], [], ["--check", "--tracked", "x"], ["--check", "--tracked", "--staged"],
                 ["--objects"], ["--check", "--objects", "x"], ["--check", "--objects", "--staged"],
                 ["--no-board-ids", "x"], ["--check", "--no-board-ids"]):
        rc, out, err = cli(args, tmp_path)
        assert rc == 2, (args, out, err)


# ---------------------------------------------------------------------------------------------- board ids

def _ids_module(monkeypatch, home, values=FAKE_IDS):
    m = _load(monkeypatch, home)
    m.BOARD_IDS = m._BoardIds(values)
    return m


def test_board_id_forms(monkeypatch, home):
    """Every form of the brief is found (case-insensitive substring); forms shorter than 6 characters and
    all-zero forms are not; the list's Hostname is a host name (whole word)."""
    m = _ids_module(monkeypatch, home)
    hit = [
        "fa4e0b0a4d1d7", "FA4E0B0A4D1D7", "0xfa4e0b0a4d1d7", "id=0XFA4E0B0A4D1D7;",      # as written, 0x, case
        str(int("fa4e0b0a4d1d7", 16)),                                                     # decimal
        "0x00fa4e02", "00fa4e02", "fa4e02", "0xfa4e02", str(0xfa4e02),                     # leading zeros / decimal
        "7350918264", "0x7350918264", str(int("7350918264", 16)),                         # digits only: as hex ...
        format(7350918264, "x"), "0x" + format(7350918264, "x"),                          # ... and as decimal
        "31700fa4e02", "0x31700fa4e02", "317fa4e02", "0x317fa4e02",                       # high + low (padded / not)
        str(0x31700fa4e02),                                                                # decimal of the padded one
        "xx" + "fa4e0b0a4d1d7" + "yy",                                                     # substring, not a word
    ]
    for text in hit:
        assert m.findings(text.encode()) == ["board id"], text
    miss = ["0x317", "317", "time 0.317 s, 791 ms", "None", "0x0", "00000000", "0x00000000", "000000000",
            "fa4e0", "nothing"]
    for text in miss:
        assert m.findings(text.encode()) == [], text
    assert m.findings(b"built on qzlisthost") == ["host name"]                  # Hostname of the list, first label
    assert m.findings(b"QZLISTHOST.LAN") == ["host name"]
    assert m.findings(b"xqzlisthost qzlisthost_2") == []                        # not whole words
    assert m.findings(f"{home}/a qzlisthost 0xfa4e02".encode()) == ["home path", "login name", "host name", "board id"]
    assert m.display(f"{home}/run_fa4e02/qzlisthost.log") == "~/run_<board id>/<host>.log"


def test_six_characters_count_the_0x(monkeypatch, home):
    """Review note 15: the 6-character minimum counts a leading 0x (0xabcde is searched, abcde is not)."""
    m = _ids_module(monkeypatch, home, {"board_id": ["0xabcde"]})
    assert sorted(t.decode() for t in m.id_terms({"board_id": ["0xabcde"]})[0]) == ["0xabcde", str(0xabcde)]
    assert m.findings(b"id 0xABCDE") == ["board id"] and m.findings(b"id abcde") == []


def test_term_counts_and_note(monkeypatch, home, capsys):
    m = _ids_module(monkeypatch, home, {"board_id": ["0x00ab12cd", "0x317"]})
    terms, skipped = m.id_terms({"board_id": ["0x00ab12cd", "0x317"]})
    assert sorted(t.decode() for t in terms) == sorted(["0x00ab12cd", "00ab12cd", "ab12cd", "0xab12cd",
                                                        str(0xab12cd)])
    assert skipped == 3                                                         # 0x317, 317, 791
    assert m.check([("f", b"text"), ("g", b"x AB12CD y")]) == 1
    out = capsys.readouterr().out
    assert out.splitlines() == [
        "g: board id",
        "note: board ids: 5 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked",
        "1 of 2 file(s) name the home path, login, host or a board id"]


def test_value_list_place(monkeypatch, home):
    m = _load(monkeypatch, home)
    for var in ("TT_VGGT_OMEGA_BOARD_IDS", "XDG_CONFIG_HOME"):
        monkeypatch.delenv(var, raising=False)
    assert m.board_ids_path() == os.path.join(str(home), ".config", "tt-vggt-omega", "board_ids.json")
    monkeypatch.setenv("XDG_CONFIG_HOME", "relative/dir")                      # not absolute: ignored (XDG spec)
    assert m.board_ids_path() == os.path.join(str(home), ".config", "tt-vggt-omega", "board_ids.json")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / "cfg"))
    assert m.board_ids_path() == os.path.join(str(home), "cfg", "tt-vggt-omega", "board_ids.json")
    monkeypatch.setenv("TT_VGGT_OMEGA_BOARD_IDS", "~/elsewhere/ids.json")
    assert m.board_ids_path() == os.path.join(str(home), "elsewhere", "ids.json")


def test_missing_or_bad_list_fails_closed(cli, home, tmp_path, monkeypatch):
    m = cli.module
    data = tmp_path / "data"
    data.mkdir()
    (data / "a.txt").write_text("clean\n")
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    (repo / "a.txt").write_text("clean\n")
    _git(repo, "add", "a.txt")
    sources = ((["--check", "data"], tmp_path), (["--check", "--tracked"], repo), (["--check", "--staged"], repo),
               (["--check", "--objects"], repo))
    bad = tmp_path / "bad"
    bad.mkdir()
    lists = {"missing": (bad / "nothing.json", "does not exist"),
             "not json": (bad / "x.json", "cannot be used (not UTF-8 JSON)"),
             "schema": (_write_ids(bad / "s.json", schema="other/1"), "cannot be used (not a board-ids/1"),
             "no id": (_write_ids(bad / "h.json", {"Hostname": ["qzlisthost"]}), "no board or ASIC id value"),
             # values, but none gives a search term (review item 1): it would check no board id
             "no term": (_write_ids(bad / "t.json", {"Hostname": ["qzlisthost"], "board_id": ["N/A"],
                                                     "ASIC_ID": ["0x0"], "BOARD_ID_HIGH": ["0x1"]}),
                         "cannot be used (no board or ASIC id search term of at least 6 characters that is not all "
                         "zeros: the list would check no board id)"),
             "unreadable": (_write_ids(bad / "u.json"), "cannot be read (PermissionError)")}
    (bad / "x.json").write_bytes(b"\xff{not json")
    os.chmod(bad / "u.json", 0)
    try:
        for name, (path, why) in lists.items():
            monkeypatch.setenv("TT_VGGT_OMEGA_BOARD_IDS", str(path))
            for args, cwd in sources:
                rc, out, err = cli(args, cwd)
                assert rc == 1 and out == "", (name, args, out)
                assert err.startswith("check FAILED: the board-id value list ") and why in err, (name, err)
                assert "nothing was checked" in err and "port/device/board_ids.py" in err, err
            rc, out, err = cli(["--check", "--no-board-ids", "data"], tmp_path)    # explicit: runs, says so
            assert rc == 0 and out.splitlines() == ["note: board ids were NOT checked (--no-board-ids)",
                                                    "0 of 1 file(s) name the home path, login or host"], out
    finally:
        os.chmod(bad / "u.json", 0o600)
    # the rewrite does not read the list (board_run.sh header item 17 calls it)
    (data / "b.log").write_text(f"wrote {home}/x\n")
    rc, out, err = cli(["data"], tmp_path)
    assert rc == 0 and out == "data/b.log: 1 home path(s) replaced\n" and (data / "b.log").read_text() == "wrote ~/x\n"
    assert m.BOARD_IDS is None


def _gitc(repo, *args, env_extra=None, data=None):
    env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_NAME="tester",
               GIT_AUTHOR_EMAIL="tester@example.invalid", GIT_COMMITTER_NAME="tester",
               GIT_COMMITTER_EMAIL="tester@example.invalid", GIT_AUTHOR_DATE="2026-12-08T00:00:00+0000",
               GIT_COMMITTER_DATE="2026-12-08T00:00:00+0000")
    env.update(env_extra or {})
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, timeout=60, env=env,
                          input=data).stdout.decode().strip()


@pytest.mark.skipif(not shutil.which("git"), reason="git not available")
def test_check_objects(cli, home, tmp_path, monkeypatch):
    """--objects: blobs, tree entry names, commit and tag text, an unreachable blob; one line per object with a
    hit (id, type, first path or -), a count line equal to the number of objects."""
    repo = tmp_path / "objrepo"
    repo.mkdir()
    _gitc(repo, "init", "-q")
    (repo / "sub").mkdir()
    (repo / "clean.txt").write_text("nothing\n")
    (repo / "sub" / f"notes-{FAKE_LOGIN}.txt").write_text("clean content\n")      # tree entry name: login
    (repo / "sub" / "paths.json").write_text(f'{{"p": "{home}/x"}}\n')              # blob: home path (+ login)
    (repo / "sub" / "ids.txt").write_text(f"board {str(int('fa4e0b0a4d1d7', 16))}\n")  # blob: board id (decimal)
    _gitc(repo, "add", "-A")
    _gitc(repo, "commit", "-q", "-m", "first")
    (repo / "clean.txt").write_text("still nothing\n")
    _gitc(repo, "commit", "-q", "-a", "-m", "second: board 0X31700FA4E02 seen",        # commit message: board id
          env_extra={"GIT_AUTHOR_EMAIL": "tester@qzhost.example"})                    # author e-mail: host name
    _gitc(repo, "tag", "-a", "v1", "-m", "tag on qzlisthost")                         # tag text: list host name
    loose = _gitc(repo, "hash-object", "-w", "--stdin", data=b"dangling 0x7350918264\n")   # unreachable blob
    ids = {name: _gitc(repo, "rev-parse", rev) for name, rev in
           (("c2", "HEAD"), ("tag", "v1"), ("sub", "HEAD:sub"), ("paths", "HEAD:sub/paths.json"),
            ("ids", "HEAD:sub/ids.txt"))}
    n_objects = len(_gitc(repo, "cat-file", "--batch-all-objects", "--batch-check").splitlines())
    rc, out, err = cli(["--check", "--objects"], repo)
    assert rc == 1, (out, err)
    assert sorted(_listed(out)) == sorted([
        f"{ids['c2']} commit -: host name, board id",
        f"{ids['tag']} tag v1: host name",                     # rev-list names a tag object by its tag
        f"{ids['sub']} tree sub: login name",
        f"{ids['paths']} blob sub/paths.json: home path, login name",
        f"{ids['ids']} blob sub/ids.txt: board id",
        f"{loose} blob -: board id",
    ]), out
    assert out.splitlines()[-1] == f"6 of {n_objects} object(s) name the home path, login, host or a board id", out
    rc, out, err = cli(["--check", "--objects", "--no-board-ids"], repo)
    assert rc == 1 and len(_listed(out)) == 3 and "board ids were NOT checked" in out, out     # commit, tree, blob
    rc, out, err = cli(["--check", "--objects"], tmp_path / "hm")                  # not a repository
    assert rc == 1 and "check FAILED: cannot read the objects" in err, err
    # review note 16: git cat-file failing only at its end (all output given) still fails the check
    bin_dir = tmp_path / "gitbin"
    bin_dir.mkdir()
    (bin_dir / "git").write_text(f'#!/bin/sh\n"{shutil.which("git")}" "$@"\nrc=$?\n'
                                 '[ "$1" = cat-file ] && exit 3\nexit $rc\n')
    os.chmod(bin_dir / "git", 0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    rc, out, err = cli(["--check", "--objects"], repo)
    assert rc == 1 and "check FAILED: cannot read the objects (RuntimeError)" in err, err


def test_stalled_run_folder_by_hand(cli, home, tmp_path, monkeypatch):
    """The hand command for a run folder whose run ended STALLED / ORPHANED (board_run.sh skips header item 17
    there): ``redact_paths.py <folder>`` then ``redact_paths.py --check <folder>``.  Every text file class of a
    run folder is rewritten; a binary file is skipped by the rewrite but checked; a file that keeps changing is
    retried three times, then left as it was (exit 1); a program still writing to its log through an open
    descriptor would write past the rewrite (why the program must be gone first)."""
    logs = tmp_path / "P-x_device"
    logs.mkdir()
    name, ts = "px_run", "101500"
    h = str(home)
    texts = {
        f"{name}.log": f"cwd {h}/tt-vggt-omega\nloading {h}/tt-metal/x.so\n",
        f"{name}.json": json.dumps({"out": f"{h}/tt-vggt-omega/port/results/x.json"}) + "\n",
        f"{name}_stop_{ts}.txt": f"== last 20 log lines of {h}/tt-vggt-omega/port/results/P-x_device/{name}.log\n",
        f"{name}_gdb_{ts}.txt": f"#3 0x00007f in run () from {h}/tt-metal/build/lib/libtt_metal.so\n",
        "events.log": f"2026-12-08 10:15:00 [{name}] stop evidence -> {h}/tt-vggt-omega/x_stop.txt\n",
        f"{name}_ttsmi.json": '{"host_info": {"Hostname": "REDACTED"}}\n',
        f"{name}_ttsmi.err": "",
        f"{name}_ttsmi_check.txt": "tt-smi -s check passed: board p150a\n",
    }
    for f, text in texts.items():
        (logs / f).write_text(text)
    (logs / "taps.bin").write_bytes(b"\x00\x01binary tensor bytes\x02")
    rc, out, err = cli(["P-x_device"], tmp_path)
    assert rc == 0, err
    assert sorted(out.splitlines()) == sorted(f"P-x_device/{f}: {texts[f].count(h)} home path(s) replaced"
                                              for f in texts if h in texts[f])
    for f, text in texts.items():
        assert (logs / f).read_text() == text.replace(h, "~"), f
    rc, out, err = cli(["--check", "P-x_device"], tmp_path)
    assert rc == 0 and out.splitlines()[-1] == "0 of 9 file(s) name the home path, login, host or a board id", out
    # a binary file is not rewritten, but the check lists it
    (logs / "core.bin").write_bytes(b"\x00core " + f"{h}/x".encode())
    rc, out, err = cli(["P-x_device"], tmp_path)
    assert rc == 0 and out == "" and (logs / "core.bin").read_bytes().endswith(f"{h}/x".encode())
    rc, out, err = cli(["--check", "P-x_device"], tmp_path)
    assert rc == 1 and _listed(out) == ["P-x_device/core.bin: home path, login name"], out
    (logs / "core.bin").unlink()
    # a file that changes during every attempt: three tries, then an error; the file is left as it was
    m = cli.module
    log = logs / f"{name}.log"
    log.write_text(f"again {h}/x\n")
    real_mkstemp = m.tempfile.mkstemp

    def appending_mkstemp(*a, **kw):
        with open(log, "a") as f:
            f.write("appended line\n")
        return real_mkstemp(*a, **kw)
    monkeypatch.setattr(m.tempfile, "mkstemp", appending_mkstemp)
    rc, out, err = cli(["P-x_device"], tmp_path)
    monkeypatch.setattr(m.tempfile, "mkstemp", real_mkstemp)
    assert rc == 1 and "not rewritten (RuntimeError: the file kept changing while it was rewritten)" in err, err
    assert log.read_text() == f"again {h}/x\n" + "appended line\n" * 3
    assert not [f for f in os.listdir(logs) if f.endswith(".redact")]
    # a writer that keeps its descriptor (the program's stdout) writes past the rewrite
    log.write_text(f"start {h}/x\n")
    with open(log, "a") as program_stdout:
        rc, out, err = cli(["P-x_device"], tmp_path)
        program_stdout.write("written after the rewrite\n")
    assert rc == 0 and log.read_text() == "start ~/x\n"


def test_no_value_of_this_machine_in_the_tools():
    values = {getpass.getuser(), socket.gethostname(), os.path.expanduser("~")}
    for path in (MOD, os.path.join(_R, "port", "device", "board_run.sh")):
        text = open(path, encoding="utf-8").read()
        assert not [v for v in values if v and v in text], path
