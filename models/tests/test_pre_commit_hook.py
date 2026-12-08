"""Behavioural host tests of the pre-commit hook ``port/device/pre-commit.hook`` (review item 5, 2026-12-08).

Each test makes a throwaway repository in ``tmp_path`` (plain ``git init``), copies the tool
``port/device/redact_paths.py`` and the hook into it, installs the hook the documented way
(``install -m 755 port/device/pre-commit.hook .git/hooks/pre-commit``, checked with ``cmp``) and runs real
``git commit`` attempts.  The identity is fake: ``HOME`` a directory in ``tmp_path``, ``LOGNAME`` / ``USER`` a fake
login, a FAKE board-id value list through ``TT_VGGT_OMEGA_BOARD_IDS`` (whose ``Hostname`` stands for the host
name), the committer identity set in the throwaway repository only, and no global or system git configuration.
The real value list is never read.

Covered: the install procedure; a clean commit passes; refused: a fake id as written, in a derived decimal form
and as a high+low concatenation, the home path, the login name, the list's host name, a missing value list (named
by the variable, and at the default place under the fake HOME), a missing tool, no ``python3`` on PATH;
``git commit -a``, ``git commit <path>`` and commits from a subdirectory are checked the same way.  A refused
commit creates no commit, and no output ever holds a fake value or a derived search term.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import stat
import subprocess

import pytest

_R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TOOL = os.path.join(_R, "port", "device", "redact_paths.py")
HOOK = os.path.join(_R, "port", "device", "pre-commit.hook")
FAKE_LOGIN = "qzuser"
FAKE_IDS = {"Hostname": ["qzlisthost.lan"], "board_id": ["fa4e0b0a4d1d7"], "BOARD_ID": [],
            "BOARD_ID_HIGH": ["0x317"], "BOARD_ID_LOW": ["0x00fa4e02"], "ASIC_ID": ["None"],
            "ASIC_ID_HIGH": ["0x0"], "ASIC_ID_LOW": ["0x00000000"]}
GIT = shutil.which("git")

pytestmark = pytest.mark.skipif(not (GIT and shutil.which("python3") and shutil.which("install")
                                     and shutil.which("cmp")), reason="needs git, python3, install and cmp")


def _terms():
    spec = importlib.util.spec_from_file_location("redact_paths_for_hook_test", TOOL)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return [t.decode() for t in m.id_terms(FAKE_IDS)[0]]


SECRETS = [v for vs in FAKE_IDS.values() for v in vs if len(v) >= 6] + ["qzlisthost", FAKE_LOGIN] + _terms()


class Repo:
    def __init__(self, tmp_path):
        self.base = tmp_path
        self.repo = tmp_path / "repo"
        self.home = tmp_path / "fakehome"
        self.ids = tmp_path / "ids" / "board_ids.json"
        self.home.mkdir()
        self.ids.parent.mkdir(mode=0o700)
        self.ids.write_text(json.dumps({"schema": "board-ids/1", "read_at": "2026-12-08T00:00:00Z",
                                        "values": FAKE_IDS}))
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "TT_VGGT_OMEGA", "XDG_"))}
        self.env.update(HOME=str(self.home), LOGNAME=FAKE_LOGIN, USER=FAKE_LOGIN, GIT_CONFIG_NOSYSTEM="1",
                        GIT_CONFIG_GLOBAL=os.devnull, TT_VGGT_OMEGA_BOARD_IDS=str(self.ids),
                        PYTHONDONTWRITEBYTECODE="1")
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "hooktest")                 # identity local to this repository
        self.git("config", "user.email", "hooktest@example.invalid")
        (self.repo / "port" / "device").mkdir(parents=True)
        shutil.copy(TOOL, self.repo / "port" / "device")
        shutil.copy(HOOK, self.repo / "port" / "device")
        (self.repo / "clean.txt").write_text("nothing here\n")

    def run(self, *cmd, cwd=None, env=None):
        p = subprocess.run(list(cmd), cwd=str(cwd or self.repo), env=env or self.env, capture_output=True,
                           text=True, timeout=60)
        out = p.stdout + p.stderr
        leaked = [s for s in SECRETS if s.lower() in out.lower()]
        assert not leaked, "a fake value or derived term was printed"
        return p.returncode, out

    def git(self, *args, **kw):
        rc, out = self.run(GIT, *args, **kw)
        assert rc == 0, out
        return out

    def head(self):
        p = subprocess.run([GIT, "rev-parse", "-q", "--verify", "HEAD"], cwd=str(self.repo), env=self.env,
                           capture_output=True, text=True, timeout=60)
        return p.stdout.strip()

    def install(self):
        """The documented installation (port/PUBLISH_CHECK.md 2.2), from the top level."""
        rc, out = self.run("install", "-m", "755", "port/device/pre-commit.hook", ".git/hooks/pre-commit")
        assert rc == 0, out
        rc, out = self.run("cmp", "port/device/pre-commit.hook", ".git/hooks/pre-commit")
        assert rc == 0 and out == "", out
        return self

    def commit(self, files=None, args=("commit", "-q", "-m", "t"), cwd=None, env=None, stage=True):
        """(git exit code, output, whether a commit was made) for one attempt; a refused attempt is unstaged."""
        for rel, text in (files or {}).items():
            (self.repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / rel).write_text(text)
            if stage:
                self.git("add", rel)
        before = self.head()
        rc, out = self.run(GIT, *args, cwd=cwd, env=env)
        made = self.head() != before
        if rc != 0 and files and stage:
            if before:
                self.git("reset", "-q", "--", *files)
            else:
                self.git("rm", "-q", "--cached", "--", *files)
        return rc, out, made


REFUSED = "pre-commit: commit refused: "


@pytest.fixture
def repo(tmp_path):
    r = Repo(tmp_path).install()
    r.git("add", "port", "clean.txt")
    rc, out, made = r.commit()                 # the tool, the hook copy and a clean file: through the hook
    assert rc == 0 and made, out
    return r


def test_install_procedure(tmp_path):
    r = Repo(tmp_path).install()
    hook = r.repo / ".git" / "hooks" / "pre-commit"
    assert stat.S_IMODE(os.stat(hook).st_mode) == 0o755
    assert hook.read_bytes() == open(HOOK, "rb").read()


def test_clean_commit_passes(repo):
    rc, out, made = repo.commit({"notes.txt": "a clean line, 0x317 and 791 are short\n"})
    assert rc == 0 and made, out
    assert "note: board ids: " in out and "0 of 4 file(s) name the home path, login, host or a board id" in out


@pytest.mark.parametrize("text", ["board fa4e0b0a4d1d7\n",                       # as written
                                  f"id {int('fa4e0b0a4d1d7', 16)}\n",           # derived: decimal
                                  "0X31700FA4E02\n"],                            # high + low, upper case
                         ids=["as-written", "decimal", "high-low"])
def test_board_id_refused(repo, text):
    rc, out, made = repo.commit({"ids.txt": text})
    assert rc == 1 and not made, out
    assert "ids.txt: board id" in out and REFUSED in out, out


@pytest.mark.parametrize("kind", ["home path", "login name", "host name"])
def test_names_refused(repo, kind):
    text = {"home path": f"{repo.home}/x\n", "login name": f"user {FAKE_LOGIN}\n",
            "host name": "built on qzlisthost\n"}[kind]
    rc, out, made = repo.commit({"n.txt": text})
    assert rc == 1 and not made and f"n.txt: {kind}" in out, out


def test_missing_list_refused(repo):
    env = dict(repo.env, TT_VGGT_OMEGA_BOARD_IDS=str(repo.base / "ids" / "nothing.json"))
    rc, out, made = repo.commit({"m.txt": "clean\n"}, env=env)
    assert rc == 1 and not made, out
    assert "check FAILED: the board-id value list " in out and "nothing.json does not exist" in out, out
    assert "port/device/board_ids.py" in out and REFUSED in out, out
    env = {k: v for k, v in repo.env.items() if k != "TT_VGGT_OMEGA_BOARD_IDS"}        # default place, fake HOME
    rc, out, made = repo.commit({"m.txt": "clean\n"}, env=env)
    assert rc == 1 and not made, out
    assert "the board-id value list ~/.config/tt-vggt-omega/board_ids.json does not exist" in out, out


def test_missing_tool_refused(repo):
    os.rename(repo.repo / "port" / "device" / "redact_paths.py", repo.base / "away.py")
    rc, out, made = repo.commit({"t.txt": "clean\n"})
    assert rc == 1 and not made, out
    assert REFUSED + "port/device/redact_paths.py is missing, the check cannot run" in out, out


def test_no_python3_refused(repo):
    bin_dir = repo.base / "gitonly"
    bin_dir.mkdir()
    os.symlink(GIT, bin_dir / "git")
    env = dict(repo.env, PATH=str(bin_dir))
    rc, out, made = repo.commit({"t.txt": "clean\n"}, env=env)
    assert rc == 1 and not made, out
    assert REFUSED + "python3 could not run port/device/redact_paths.py (exit 127)" in out, out


def test_commit_all_and_paths(repo):
    rc, out, made = repo.commit({"clean.txt": "now 0xfa4e02\n"}, args=("commit", "-q", "-a", "-m", "t"),
                                stage=False)
    assert rc == 1 and not made and "clean.txt: board id" in out, out
    rc, out, made = repo.commit(args=("commit", "-q", "-m", "t", "clean.txt"))         # partial commit of a path
    assert rc == 1 and not made and "clean.txt: board id" in out, out
    rc, out, made = repo.commit({"clean.txt": "still nothing\n"}, args=("commit", "-q", "-a", "-m", "t"),
                                stage=False)
    assert rc == 0 and made, out


def test_from_a_subdirectory(repo):
    sub = repo.repo / "sub"
    sub.mkdir()
    rc, out, made = repo.commit({"sub/s.txt": "fa4e0b0a4d1d7\n"}, cwd=sub)
    assert rc == 1 and not made and "sub/s.txt: board id" in out, out
    rc, out, made = repo.commit({"sub/s.txt": "clean\n"}, cwd=sub)
    assert rc == 0 and made, out
