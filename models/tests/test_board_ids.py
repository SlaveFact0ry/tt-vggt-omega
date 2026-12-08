"""Host tests of ``port/device/board_ids.py`` (board / ASIC ids from ``tt-smi -s`` into a value list outside the
repository).  No board, no real tt-smi, no real lock: a fake ``tt-smi`` script in ``tmp_path`` prints a canned
snapshot with FAKE values, the watchdog environment is faked (``BOARD_LOCK_PID`` = the parent of the process
that runs ``main()``, a lock file in ``tmp_path`` held by that pid), and ``main()`` gets the fake tt-smi and
lock as keyword arguments (the program has no option or variable for them).  The value list always goes to
``TT_VGGT_OMEGA_BOARD_IDS`` under ``tmp_path``; the real default place is never written or read.

Covered: the written list (schema, values at any depth, integers, null skipped, duplicates once, modes 700 /
600, atomic, readable by ``redact_paths.load_board_ids``, and the check finding the ids with it), stdout
(path with ``~``, per key counts and lengths), the refusals (no watchdog, foreign / missing / marked lock,
wrong parent, the watchdog's test overrides, a list path or TMPDIR inside the repository -- also through a
symlink --, a directory with group / other permissions, usage) with nothing run or written, the failures
(tt-smi rc, timeout, missing binary, not JSON, too deeply nested JSON, no id key, values without a search term,
a missing TMPDIR, write failure) leaving an existing list untouched, the raw output always removed, the
JSON-prefix fallback, linked work trees, runs under the system ``python3`` (refusal and success through a
wrapper), the refusal under ``board_run.sh``'s test mode, and that no output ever holds a value or a derived
search term.  After the review of 2026-12-08 (``port/results/PUBLISH_tools_verify.md``): the exact command
``timeout 60 <tt-smi> -s`` (the fake tt-smi fails unless its only argument is ``-s``), a symbolic link to the
list (its target is replaced), and SIGINT / SIGTERM / SIGHUP while tt-smi runs (raw output removed, tt-smi and
its child ended through ``timeout``, no list written or replaced, exit 128 + n; a tt-smi that ends late is
waited for).
"""
from __future__ import annotations

import getpass
import importlib.util
import json
import os
import shutil
import signal
import socket
import stat
import subprocess
import sys
import time

import pytest

_R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DEV = os.path.join(_R, "port", "device")
MOD = os.path.join(DEV, "board_ids.py")
REDACT_PATHS = os.path.join(DEV, "redact_paths.py")
BOARD_RUN = os.path.join(DEV, "board_run.sh")
FAKE_LOGIN = "qzuser"
FAKE_HOST = "qzhost.example"
KEYS = ("Hostname", "board_id", "BOARD_ID", "BOARD_ID_HIGH", "BOARD_ID_LOW", "ASIC_ID", "ASIC_ID_HIGH", "ASIC_ID_LOW")

# exactly one argument, "-s", or it fails (exit 9); records where it ran and its arguments; prints the snapshot,
# then (STUB_SLEEP) stays with a child process, writing "<own pid> <child pid>" to STUB_PIDS; STUB_LINGER: on
# SIGTERM it stays that many seconds more, then writes <STUB_MARK>.ended
STUB = """#!/bin/sh
[ "$#" -eq 1 ] && [ "$1" = "-s" ] || { echo "stub tt-smi: unexpected arguments" >&2; exit 9; }
pwd > "$STUB_MARK"
printf '%s\\n' "$@" > "$STUB_MARK.argv"
cat "$STUB_SNAPSHOT"
echo 'stub warning: {"board_id": "fa4e0b0a4d1d7"}' >&2
if [ -n "${STUB_SLEEP:-}" ]; then
    if [ -n "${STUB_LINGER:-}" ]; then
        trap 'sleep "$STUB_LINGER"; echo ended > "$STUB_MARK.ended"; exit 0' TERM
    fi
    sleep "$STUB_SLEEP" &
    if [ -n "${STUB_PIDS:-}" ]; then echo "$$ $!" > "$STUB_PIDS"; fi
    wait
fi
exit "${STUB_RC:-0}"
"""


def _snapshot():
    """The tt_smi 5.3.1 layout with fake ids: board_id twice (once deeper), BOARD_ID null, an integer ASIC_ID."""
    return {
        "time": "2026-12-08T10:00:00.000000",
        "host_info": {"OS": "Linux", "Hostname": "fakehost-q7zx3"},
        "host_sw_vers": {"tt_smi": "5.3.1"},
        "device_info": [{
            "smbus_telem": {"BOARD_ID": None, "BOARD_ID_HIGH": "0xfa4e0001", "BOARD_ID_LOW": "0xfa4e0002",
                            "ASIC_ID": "N/A", "ASIC_ID_HIGH": "0xfa4e0004", "ASIC_ID_LOW": "0xfa4e0005",
                            "DDR_STATUS": "0x55555555"},
            "board_info": {"bus_id": "0000:08:00.0", "board_type": "p150a", "board_id": "fa4e0b0a4d1d7",
                           "dram_status": True},
            "extra": {"deep": [{"board_id": "fa4e0b0a4d1d7"}, {"ASIC_ID": 734591, "ASIC_ID_LOW": True}]},
        }],
    }


WANT = {"Hostname": ["fakehost-q7zx3"], "board_id": ["fa4e0b0a4d1d7"], "BOARD_ID": [],
        "BOARD_ID_HIGH": ["0xfa4e0001"], "BOARD_ID_LOW": ["0xfa4e0002"], "ASIC_ID": ["N/A", "734591"],
        "ASIC_ID_HIGH": ["0xfa4e0004"], "ASIC_ID_LOW": ["0xfa4e0005"]}
WANT_STDOUT = """board ids: value list written: ~/cfg/board_ids.json (values are never printed)
  Hostname: 1 value(s), length(s) 14
  board_id: 1 value(s), length(s) 13
  BOARD_ID: 0 value(s)
  BOARD_ID_HIGH: 1 value(s), length(s) 10
  BOARD_ID_LOW: 1 value(s), length(s) 10
  ASIC_ID: 2 value(s), length(s) 3 6
  ASIC_ID_HIGH: 1 value(s), length(s) 10
  ASIC_ID_LOW: 1 value(s), length(s) 10
"""


def _write(path, text, mode=0o644):
    with open(path, "w") as f:
        f.write(text)
    os.chmod(path, mode)


def _load_redact_paths():
    spec = importlib.util.spec_from_file_location("redact_paths_for_board_ids_test", REDACT_PATHS)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _secrets():
    """Every fake value and every search term the check derives from them (none may ever be printed)."""
    rp = _load_redact_paths()
    terms = [t.decode() for t in rp.id_terms(WANT)[0]]
    return [v for vs in WANT.values() for v in vs] + ["fakehost"] + terms


SECRETS = _secrets()


def _assert_no_secret(*texts):
    blob = "\n".join(texts).lower()
    leaked = [s for s in SECRETS if s.lower() in blob]
    assert not leaked, "a value or derived term was printed"


@pytest.fixture
def fake(tmp_path, monkeypatch):
    """The fake watchdog environment; returns a namespace with run(), the module and the paths."""
    home = tmp_path / "hm" / "qzuser-home"
    home.mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("LOGNAME", FAKE_LOGIN)
    monkeypatch.setenv("USER", FAKE_LOGIN)
    monkeypatch.setattr(socket, "gethostname", lambda: FAKE_HOST)
    for var in ("BOARD_LOCK_FILE", "BOARD_TT_SMI", "XDG_CONFIG_HOME"):
        monkeypatch.delenv(var, raising=False)
    tmpdir = tmp_path / "tmp"
    tmpdir.mkdir()
    monkeypatch.setenv("TMPDIR", str(tmpdir))
    lst = home / "cfg" / "board_ids.json"
    monkeypatch.setenv("TT_VGGT_OMEGA_BOARD_IDS", str(lst))
    lock = tmp_path / "BOARD.lock"
    ppid = os.getppid()          # main() runs in this process: its parent is ours
    lock.write_text(f"owner=hosttest pid={ppid} start=2026-12-08T10:00:00+00:00 cmd=port/device/board_ids.py\n")
    monkeypatch.setenv("BOARD_LOCK_PID", str(ppid))
    stub = tmp_path / "tt-smi-stub"
    _write(str(stub), STUB, 0o755)
    snap = tmp_path / "snapshot.json"
    snap.write_text(json.dumps(_snapshot(), indent=4) + "\n")
    mark = tmp_path / "stub_ran"
    monkeypatch.setenv("STUB_SNAPSHOT", str(snap))
    monkeypatch.setenv("STUB_MARK", str(mark))
    for var in ("STUB_RC", "STUB_SLEEP", "STUB_LINGER", "STUB_PIDS"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.delitem(sys.modules, "redact_paths", raising=False)     # board_ids imports it: fresh identity
    spec = importlib.util.spec_from_file_location("board_ids_under_test", MOD)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)

    class F:
        pass
    f = F()
    f.m, f.home, f.tmpdir, f.list, f.lock, f.stub, f.snap, f.mark = m, home, tmpdir, lst, lock, stub, snap, mark

    def run(argv=(), tt_smi=None, lock_path=None):
        rc = m.main(list(argv), tt_smi=str(stub) if tt_smi is None else tt_smi,
                    lock_path=str(lock) if lock_path is None else lock_path)
        return rc
    f.run = run
    return f


def _run(fake, capsys, **kw):
    capsys.readouterr()
    rc = fake.run(**kw)
    out, err = capsys.readouterr()
    _assert_no_secret(out, err)
    assert os.listdir(fake.tmpdir) == [], "the raw tt-smi output was left behind"
    return rc, out, err


def test_writes_the_list(fake, capsys):
    rc, out, err = _run(fake, capsys)
    assert rc == 0, err
    assert out == WANT_STDOUT and err == ""
    doc = json.loads(fake.list.read_text())
    assert doc["schema"] == "board-ids/1" and doc["values"] == WANT and list(doc["values"]) == list(KEYS)
    assert time.strptime(doc["read_at"], "%Y-%m-%dT%H:%M:%SZ")
    assert stat.S_IMODE(os.stat(fake.list).st_mode) == 0o600
    assert stat.S_IMODE(os.stat(fake.list.parent).st_mode) == 0o700
    assert os.listdir(fake.list.parent) == ["board_ids.json"]                  # no temporary file left
    ran_in = fake.mark.read_text().strip()                                    # tt-smi ran in the private temp dir
    assert os.path.dirname(ran_in) == os.path.realpath(fake.tmpdir)
    assert os.path.basename(ran_in).startswith("board_ids.")
    # the check reads it: the fake ids (also a derived form) are found, the list's host name too
    data = fake.home.parent / "data"
    data.mkdir()
    (data / "ids.txt").write_text("x FA4E0001FA4E0002 y\n")                    # high + low concatenated
    (data / "dec.txt").write_text(f"{int('fa4e0b0a4d1d7', 16)}\n")            # decimal form
    (data / "host.txt").write_text("built on fakehost-q7zx3\n")
    (data / "short.txt").write_text("N/A\n")                                  # 3 characters: not a term
    p = subprocess.run(["python3", REDACT_PATHS, "--check", "data"], capture_output=True, text=True, timeout=60,
                       env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"), cwd=str(data.parent))
    _assert_no_secret(p.stdout, p.stderr)
    listed = [ln for ln in p.stdout.splitlines()[:-1] if not ln.startswith("note: ")]
    assert p.returncode == 1 and listed == ["data/dec.txt: board id", "data/host.txt: host name",
                                            "data/ids.txt: board id"], p.stdout


def test_rewrite_keeps_dir_mode_and_replaces_atomically(fake, capsys):
    fake.list.parent.mkdir(mode=0o700)
    fake.list.write_text("old list\n")
    rc, out, err = _run(fake, capsys)
    assert rc == 0 and json.loads(fake.list.read_text())["values"] == WANT
    assert stat.S_IMODE(os.stat(fake.list).st_mode) == 0o600


def test_json_prefix_fallback(fake, capsys):
    fake.snap.write_text("Detected chips: 1\nwarning: x\n" + json.dumps(_snapshot()) + "\n")
    rc, out, err = _run(fake, capsys)
    assert rc == 0 and json.loads(fake.list.read_text())["values"] == WANT


@pytest.mark.parametrize("case", ["no_pid", "lock_missing", "lock_foreign", "stalled", "orphaned", "wrong_parent",
                                  "override_lock", "override_smi", "list_in_repo", "list_in_repo_symlink",
                                  "xdg_in_repo", "tmpdir_in_repo", "dir_mode"])
def test_refusals(fake, capsys, monkeypatch, tmp_path, case):
    """Refused (2) before tt-smi runs; nothing written anywhere, nothing created in the repository."""
    in_repo = os.path.join(_R, "port", "device", "_board_ids_never_written")
    lock_path = None
    want = {
        "no_pid": "not started by port/device/board_run.sh",
        "lock_missing": "missing although BOARD_LOCK_PID",
        "lock_foreign": "is not held by pid",
        "stalled": "carries a STALLED mark",
        "orphaned": "carries a ORPHANED mark",
        "wrong_parent": "!= BOARD_LOCK_PID",
        "override_lock": "never run under board_run.sh's test-only overrides",
        "override_smi": "never run under board_run.sh's test-only overrides",
        "list_in_repo": "is inside a work tree of this repository",
        "list_in_repo_symlink": "is inside a work tree of this repository",
        "xdg_in_repo": "is inside a work tree of this repository",
        "tmpdir_in_repo": "is inside a work tree of this repository (the raw snapshot must stay outside it)",
        "dir_mode": "must be a directory of this user with mode 700 (it has mode 755)",
    }[case]
    if case == "no_pid":
        monkeypatch.delenv("BOARD_LOCK_PID")
    elif case == "lock_missing":
        lock_path = str(tmp_path / "no.lock")
    elif case == "lock_foreign":
        fake.lock.write_text("owner=user pid=999999 start=x cmd=port/stage1/harness.py\n")
    elif case in ("stalled", "orphaned"):
        with open(fake.lock, "a") as f:
            f.write(f"{case.upper()} 2026-12-08T10:05:00+00:00 pid=1234 reason=limit\n")
    elif case == "wrong_parent":
        fake.lock.write_text("owner=hosttest pid=1 start=x cmd=port/device/board_ids.py\n")
        monkeypatch.setenv("BOARD_LOCK_PID", "1")
    elif case == "override_lock":
        monkeypatch.setenv("BOARD_LOCK_FILE", str(fake.lock))
    elif case == "override_smi":
        monkeypatch.setenv("BOARD_TT_SMI", str(fake.stub))
    elif case == "list_in_repo":
        monkeypatch.setenv("TT_VGGT_OMEGA_BOARD_IDS", os.path.join(in_repo, "board_ids.json"))
    elif case == "list_in_repo_symlink":
        (tmp_path / "repo_link").symlink_to(_R)
        monkeypatch.setenv("TT_VGGT_OMEGA_BOARD_IDS", str(tmp_path / "repo_link" / "port" / "x" / "board_ids.json"))
    elif case == "xdg_in_repo":
        monkeypatch.delenv("TT_VGGT_OMEGA_BOARD_IDS")
        monkeypatch.setenv("XDG_CONFIG_HOME", in_repo)
    elif case == "tmpdir_in_repo":
        monkeypatch.setenv("TMPDIR", in_repo)
    elif case == "dir_mode":
        fake.list.parent.mkdir(mode=0o755)
        os.chmod(fake.list.parent, 0o755)
    rc, out, err = _run(fake, capsys, lock_path=lock_path)
    assert rc == 2 and out == "" and err.startswith("board_ids.py: refused: ") and want in err, err
    assert not fake.mark.exists(), "tt-smi ran although refused"
    assert not fake.list.exists() and not os.path.exists(in_repo)
    assert not os.path.exists(os.path.join(_R, "port", "x"))
    assert str(fake.home) not in err                                          # paths shown with ~


def test_usage(fake):
    with pytest.raises(SystemExit) as e:
        fake.m.main(["--anything"])
    assert e.value.code == 2


@pytest.mark.parametrize("case", ["rc", "timeout", "no_binary", "not_json", "deep_json", "no_id", "no_term",
                                  "no_tmpdir", "write"])
def test_failures_leave_the_old_list(fake, capsys, monkeypatch, case):
    fake.list.parent.mkdir(mode=0o700)
    fake.list.write_text("old list\n")
    os.chmod(fake.list, 0o600)
    tt_smi = None
    want = {"rc": "tt-smi -s exited with rc=3", "timeout": "tt-smi -s exited with rc=124",
            "no_binary": "tt-smi -s exited with rc=127", "not_json": "the tt-smi -s output is not JSON",
            "deep_json": "the tt-smi -s output is not JSON",
            "no_id": "no board or ASIC id value in the tt-smi -s output",
            "no_term": "the tt-smi -s output gives no board or ASIC id search term of at least 6 characters that "
                       "is not all zeros: the list would check no board id",
            "no_tmpdir": "the temporary directory could not be created (FileNotFoundError)",
            "write": "the value list could not be written (PermissionError)"}[case]
    if case == "rc":
        monkeypatch.setenv("STUB_RC", "3")
    elif case == "timeout":
        monkeypatch.setattr(fake.m, "TT_SMI_TIMEOUT_S", 1)
        monkeypatch.setenv("STUB_SLEEP", "4")
    elif case == "no_binary":
        tt_smi = str(fake.stub) + "-missing"
    elif case == "not_json":
        fake.snap.write_text("tt-smi: no devices\n{ broken\n")
    elif case == "deep_json":                                 # json.loads: RecursionError, not a traceback
        fake.snap.write_text("[" * 200000)
    elif case == "no_id":
        fake.snap.write_text(json.dumps({"host_info": {"Hostname": "fakehost-q7zx3"},
                                         "device_info": [{"board_info": {"board_id": None}}]}))
    elif case == "no_term":                                   # values, but none gives a search term (review 1)
        fake.snap.write_text(json.dumps({"host_info": {"Hostname": "fakehost-q7zx3"}, "device_info": [
            {"board_info": {"board_id": "N/A"}, "smbus_telem": {"ASIC_ID": "0x0", "BOARD_ID_HIGH": "0x1"}}]}))
    elif case == "no_tmpdir":
        monkeypatch.setenv("TMPDIR", str(fake.tmpdir.parent / "no_such_tmp"))
    elif case == "write":
        os.chmod(fake.list.parent, 0o500)
    try:
        rc, out, err = _run(fake, capsys, tt_smi=tt_smi)
    finally:
        os.chmod(fake.list.parent, 0o700)
    assert rc == 1 and out == "" and err.startswith("board_ids.py: FAILED: ") and want in err, err
    assert err.rstrip().endswith("nothing written")
    assert fake.list.read_text() == "old list\n" and os.listdir(fake.list.parent) == ["board_ids.json"]


def test_only_timeout_tt_smi_dash_s(fake, capsys, monkeypatch):
    """The one command on the board is exactly ``timeout 60 <tt-smi> -s`` (review item 4: an extra argument such
    as -r must fail a test); the fake tt-smi itself fails (exit 9) unless its only argument is -s."""
    calls = []

    class Recording(fake.m.subprocess.Popen):
        def __init__(self, args, *a, **kw):
            calls.append(list(args))
            super().__init__(args, *a, **kw)
    monkeypatch.setattr(fake.m.subprocess, "Popen", Recording)
    rc, out, err = _run(fake, capsys)
    assert rc == 0, err
    assert [c for c in calls if c[0] != "git"] == [["timeout", "60", str(fake.stub), "-s"]]
    assert (fake.mark.parent / (fake.mark.name + ".argv")).read_text() == "-s\n"
    monkeypatch.setattr(fake.m, "tt_smi_command", lambda t: ["timeout", "60", t, "-s", "-r"])
    rc, out, err = _run(fake, capsys)
    assert rc == 1 and "tt-smi -s exited with rc=9" in err, err


def test_symlinked_list_replaces_its_target(fake, capsys, monkeypatch):
    """Review note 9: a symbolic link to the list -> the file it points to is replaced, the link stays."""
    real = fake.home / "real"
    real.mkdir(mode=0o700)
    target = real / "target.json"
    target.write_text("old list\n")
    links = fake.home / "links"
    links.mkdir(mode=0o700)
    link = links / "sl.json"
    link.symlink_to(target)
    monkeypatch.setenv("TT_VGGT_OMEGA_BOARD_IDS", str(link))
    rc, out, err = _run(fake, capsys)
    assert rc == 0, err
    assert link.is_symlink() and os.readlink(link) == str(target) and os.listdir(links) == ["sl.json"]
    assert json.loads(target.read_text())["values"] == WANT and os.listdir(real) == ["target.json"]
    assert stat.S_IMODE(os.stat(target).st_mode) == 0o600


def _g(repo, *args):
    env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_NAME="t",
               GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, timeout=60, env=env)


@pytest.mark.skipif(not shutil.which("git"), reason="git not available")
def test_linked_work_trees(fake, tmp_path):
    repo, linked = tmp_path / "repo", tmp_path / "linked"
    repo.mkdir()
    _g(repo, "init", "-q")
    (repo / "a.txt").write_text("a\n")
    _g(repo, "add", "a.txt")
    _g(repo, "commit", "-q", "-m", "a")
    _g(repo, "worktree", "add", "-q", str(linked))
    m = fake.m
    assert m.inside_work_tree(str(linked / "x" / "ids.json"), root=str(repo)) == os.path.realpath(linked)
    assert m.inside_work_tree(str(repo / "ids.json"), root=str(repo)) == os.path.realpath(repo)
    assert m.inside_work_tree(str(tmp_path / "elsewhere" / "ids.json"), root=str(repo)) is None
    assert m.inside_work_tree(os.path.join(_R, "x.json")) == os.path.realpath(_R)        # this repository


WRAPPER = """import importlib.util, sys
sys.dont_write_bytecode = True        # a module loaded from a spec is byte-compiled before its own code runs
spec = importlib.util.spec_from_file_location("board_ids", sys.argv[1])
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
sys.exit(m.main([], tt_smi=sys.argv[2], lock_path=sys.argv[3]))
"""


def _pycache_state():
    """port/device and its __pycache__ (another tool's test run may have made one; this test must add nothing)."""
    cache = os.path.join(DEV, "__pycache__")
    return sorted(os.listdir(DEV)), sorted(os.listdir(cache)) if os.path.isdir(cache) else None


@pytest.mark.skipif(not shutil.which("python3"), reason="system python3 not available")
def test_system_python3(fake, tmp_path):
    """The tool runs under the system python3: refused without the watchdog; through a wrapper that passes the
    fake tt-smi and lock (parent = this process), the list is written; no __pycache__ in the repository."""
    before = _pycache_state()
    env = dict(os.environ)
    env.pop("BOARD_LOCK_PID")
    env.pop("PYTHONDONTWRITEBYTECODE", None)            # board_ids.py sets sys.dont_write_bytecode itself
    p = subprocess.run(["python3", MOD], capture_output=True, text=True, timeout=60, env=env, cwd=str(tmp_path))
    assert p.returncode == 2 and p.stdout == "", p.stderr
    assert p.stderr.startswith("board_ids.py: refused: not started by port/device/board_run.sh"), p.stderr
    assert not fake.mark.exists() and not fake.list.exists()
    wrapper = tmp_path / "wrapper.py"
    wrapper.write_text(WRAPPER)
    fake.lock.write_text(f"owner=hosttest pid={os.getpid()} start=x cmd=port/device/board_ids.py\n")
    env["BOARD_LOCK_PID"] = str(os.getpid())
    p = subprocess.run(["python3", str(wrapper), MOD, str(fake.stub), str(fake.lock)], capture_output=True,
                       text=True, timeout=60, env=env, cwd=str(tmp_path))
    _assert_no_secret(p.stdout, p.stderr)
    assert p.returncode == 0 and p.stdout == WANT_STDOUT and p.stderr == "", p.stderr
    assert json.loads(fake.list.read_text())["values"] == WANT
    assert os.listdir(fake.tmpdir) == []
    after = _pycache_state()
    assert after == before, "a byte-code cache was written into the repository"
    assert not [f for f in after[1] or () if f.startswith(("board_ids.", "redact_paths."))]


def _start_reader(fake, tmp_path, **env_extra):
    """board_ids.py under the system python3 in a session of its own (as board_run.sh starts it), through the
    wrapper (fake tt-smi and lock; BOARD_LOCK_PID = this process, its parent)."""
    wrapper = tmp_path / "wrapper.py"
    wrapper.write_text(WRAPPER)
    fake.lock.write_text(f"owner=hosttest pid={os.getpid()} start=x cmd=port/device/board_ids.py\n")
    env = dict(os.environ, BOARD_LOCK_PID=str(os.getpid()), **env_extra)
    return subprocess.Popen(["python3", str(wrapper), MOD, str(fake.stub), str(fake.lock)], env=env,
                            cwd=str(tmp_path), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            start_new_session=True)


def _until(cond, secs):
    t_end = time.monotonic() + secs
    while time.monotonic() < t_end:
        if cond():
            return True
        time.sleep(0.05)
    return cond()


def _alive(pid):
    try:
        with open(f"/proc/{pid}/stat") as f:
            return f.read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


def _raw_snapshot_written(tmpdir):
    return any(os.path.getsize(os.path.join(tmpdir, d, "ttsmi.json")) > 0 for d in os.listdir(tmpdir)
               if os.path.isfile(os.path.join(tmpdir, d, "ttsmi.json")))


def _stop_reader(fake, tmp_path, sig, **env_extra):
    """Start the reader with a fake tt-smi that prints the snapshot and stays; once the raw snapshot is on disk,
    send ``sig`` to the reader's process group (as board_run.sh does).  (rc, stdout, stderr, seconds from the
    signal to the reader's exit, the stub's pids)."""
    pids_file = tmp_path / "stub.pids"
    proc = _start_reader(fake, tmp_path, STUB_SLEEP="30", STUB_PIDS=str(pids_file), **env_extra)
    stub_pids = []
    try:
        assert _until(lambda: pids_file.exists() and len(pids_file.read_text().split()) == 2
                      and _raw_snapshot_written(fake.tmpdir), 20), "the fake tt-smi did not start"
        stub_pids = [int(x) for x in pids_file.read_text().split()]
        t0 = time.monotonic()
        os.killpg(proc.pid, sig)
        out, err = proc.communicate(timeout=30)
        secs = time.monotonic() - t0
    finally:
        if proc.poll() is None:              # test clean-up only (a host process, never a device program)
            proc.kill()
            proc.wait()
        for pid in stub_pids:
            if _alive(pid):
                os.kill(pid, signal.SIGTERM)
    return proc.returncode, out, err, secs, stub_pids


@pytest.mark.parametrize("sig, existing", [(signal.SIGINT, True), (signal.SIGTERM, True), (signal.SIGHUP, True),
                                           (signal.SIGTERM, False)], ids=["INT", "TERM", "HUP", "TERM-no-list"])
def test_stop_signal_while_tt_smi_runs(fake, tmp_path, sig, existing):
    """Review note 6: SIGINT, SIGTERM and SIGHUP while tt-smi runs -> SIGTERM passed to timeout and tt-smi (both
    gone, also tt-smi's child), the raw snapshot removed, no list written or replaced, exit 128 + n, nothing of the
    snapshot printed."""
    if existing:
        fake.list.parent.mkdir(mode=0o700)
        fake.list.write_text("old list\n")
        os.chmod(fake.list, 0o600)
    rc, out, err, secs, stub_pids = _stop_reader(fake, tmp_path, sig)
    _assert_no_secret(out, err)
    name = signal.Signals(sig).name
    assert rc == 128 + sig and out == "", err
    assert "stopping tt-smi -s: SIGTERM to timeout" in err and f"stopped by {name}" in err, err
    assert os.listdir(fake.tmpdir) == [], "the raw tt-smi output was left behind"
    assert _until(lambda: not any(_alive(p) for p in stub_pids), 5), "the fake tt-smi or its child still runs"
    if existing:
        assert fake.list.read_text() == "old list\n" and os.listdir(fake.list.parent) == ["board_ids.json"]
    else:
        assert not fake.list.exists() and not fake.list.parent.exists()


def test_stop_waits_until_tt_smi_has_ended(fake, tmp_path):
    """A tt-smi that takes 2 s to end after SIGTERM: the reader ends only after it (no SIGKILL, never gone while
    tt-smi runs)."""
    rc, out, err, secs, stub_pids = _stop_reader(fake, tmp_path, signal.SIGTERM, STUB_LINGER="2")
    _assert_no_secret(out, err)
    assert rc == 128 + signal.SIGTERM, err
    assert (fake.mark.parent / (fake.mark.name + ".ended")).exists() and secs >= 1.5, (secs, err)
    assert os.listdir(fake.tmpdir) == [] and not fake.list.exists()


ENV_SH = os.path.expanduser("~/tt-vggt/env.sh")


@pytest.mark.skipif(not (shutil.which("bash") and shutil.which("setsid") and shutil.which("python")),
                    reason="board_run.sh needs bash, setsid and a python on PATH")
def test_refused_under_board_run_test_mode(fake, tmp_path):
    """board_run.sh in its test mode (fake lock, fake tt-smi, a fake HOME whose env.sh sets nothing) starts the
    real board_ids.py: it refuses (the test overrides are set), the runner passes its rc 2 through, nothing is
    written, and no fake value reaches the logs or the runner's output."""
    home = tmp_path / "runhome"
    (home / "tt-vggt").mkdir(parents=True)
    (home / "tt-vggt" / "env.sh").write_text("# test HOME: nothing to set up\n")
    logs = tmp_path / "logs"
    lock = tmp_path / "run.lock"
    env = {k: v for k, v in os.environ.items() if not k.startswith(("BOARD_", "STAGE1_", "VGGT_"))}
    env.update(HOME=str(home), BOARD_LOCK_FILE=str(lock), BOARD_TT_SMI=str(fake.stub), BOARD_TEST_STOP_WAIT_S="2",
               BOARD_TEST_LOCK_POLL_S="1", TMPDIR=str(fake.tmpdir),
               TT_VGGT_OMEGA_BOARD_IDS=str(tmp_path / "never" / "board_ids.json"))
    p = subprocess.run(["bash", BOARD_RUN, "t_ids", "60", "--logs", str(logs), "--owner", "hosttest", "--", MOD],
                       env=env, capture_output=True, text=True, timeout=120, cwd=str(tmp_path), start_new_session=True)
    log = (logs / "t_ids.log").read_text()
    assert p.returncode == 2, p.stdout + p.stderr
    assert log.startswith("board_ids.py: refused: ['BOARD_LOCK_FILE', 'BOARD_TT_SMI'] set"), log
    assert not (tmp_path / "never").exists() and not lock.exists() and os.listdir(fake.tmpdir) == []
    texts = [p.stdout, p.stderr] + [(logs / f).read_text(errors="replace") for f in os.listdir(logs)]
    _assert_no_secret(*texts)


def test_same_keys_as_the_snapshot_redaction():
    spec = importlib.util.spec_from_file_location("redact_ttsmi_for_board_ids_test",
                                                  os.path.join(DEV, "redact_ttsmi.py"))
    rt =importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rt)
    assert _load_redact_paths().ID_KEYS == rt.KEYS == KEYS


def test_no_value_of_this_machine_in_the_new_files():
    values = {getpass.getuser(), socket.gethostname(), os.path.expanduser("~")}
    for path in (MOD, os.path.join(DEV, "pre-commit.hook"), os.path.join(_R, "port", "PUBLISH_CHECK.md"),
                 os.path.abspath(__file__), os.path.join(_R, "models", "tests", "test_pre_commit_hook.py")):
        if os.path.exists(path):
            text = open(path, encoding="utf-8").read()
            assert not [v for v in values if v and v in text], path
