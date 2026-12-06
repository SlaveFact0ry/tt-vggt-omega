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
"""
from __future__ import annotations

import getpass
import importlib.util
import os
import shutil
import socket
import subprocess

import pytest

_R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MOD = os.path.join(_R, "port", "device", "redact_paths.py")
FAKE_LOGIN = "qzuser"
FAKE_HOST = "qzhost.example"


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
def cli(monkeypatch, capsys, home):
    """run(args, cwd) -> (rc, stdout, stderr) of main() with the fake identity; no output may hold a value."""
    m = _load(monkeypatch, home)

    def run(args, cwd):
        monkeypatch.chdir(cwd)
        capsys.readouterr()
        try:
            rc = m.main(args)
        except SystemExit as e:          # argparse
            rc = e.code
        out, err = capsys.readouterr()
        for value in (str(home), FAKE_LOGIN, FAKE_HOST, FAKE_HOST.split(".")[0]):
            assert value not in out + err, "a matched value was printed"
        return rc, out, err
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
    assert rc == 1 and out.splitlines()[:-1] == ["paths.json: home path, login name"], out
    rc, out, err = cli(["--check", "--staged"], repo)
    assert rc == 1 and out.splitlines()[:-1] == ["paths.json: home path, login name"], out
    # work tree vs index: --tracked reads the work tree, --staged the staged blob
    (repo / "paths.json").write_text('{"p": "~/x"}\n')
    (repo / "later.txt").write_text(f"built on {FAKE_HOST}\n")
    rc, out, err = cli(["--check", "--tracked"], repo)
    assert rc == 1 and out.splitlines()[:-1] == ["later.txt: host name"], out
    rc, out, err = cli(["--check", "--staged"], repo)
    assert rc == 1 and out.splitlines()[:-1] == ["paths.json: home path, login name"], out
    _git(repo, "add", "paths.json")
    (repo / "later.txt").write_text("clean again\n")
    rc, out, err = cli(["--check", "--staged"], repo)
    assert rc == 0 and out.splitlines() == ["0 of 3 file(s) name the home path, login or host"], out
    rc, out, err = cli(["--check", "--tracked"], repo)
    assert rc == 0, out
    rc, out, err = cli(["--check", "repo"], tmp_path)                       # paths: untracked too, never .git
    assert rc == 1 and [ln.split(":")[0] for ln in out.splitlines()[:-1]] == ["repo/untracked.txt"], out
    rc, out, err = cli(["--check", "--tracked"], tmp_path)                  # not a repository
    assert rc == 1 and "check FAILED" in err


def test_usage_errors(cli, tmp_path):
    for args in (["--tracked"], ["--check"], [], ["--check", "--tracked", "x"], ["--check", "--tracked", "--staged"]):
        rc, out, err = cli(args, tmp_path)
        assert rc == 2, (args, out, err)


def test_no_value_of_this_machine_in_the_tools():
    values = {getpass.getuser(), socket.gethostname(), os.path.expanduser("~")}
    for path in (MOD, os.path.join(_R, "port", "device", "board_run.sh")):
        text = open(path, encoding="utf-8").read()
        assert not [v for v in values if v and v in text], path
