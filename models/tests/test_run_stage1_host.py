"""Host tests of ``port/stage1/run_stage1.sh``, the thin wrapper over ``port/device/board_run.sh`` (user
decision 1, 2026-12-06), in board_run.sh's test mode only.

How, without touching production paths: every scenario copies the wrapper, ``board_run.sh``,
``ttsmi_check.py`` and ``redact_ttsmi.py`` byte for byte into a private tree ``<tmp>/repo/port/...``.
Both scripts locate everything from their own path, so in the copy the logs land in
``<tmp>/repo/port/stage1/logs`` and the program is ``<tmp>/repo/port/stage1/harness.py`` -- a stub
that loads the REAL ``port/stage1/harness.py`` and runs its lock guard ``check_guarded()`` against the
test lock, then prints its argv / environment and exits with ``STUB_RC`` (or sleeps).  Two scenarios run
the real harness itself in the copy (``--help``: rc 0; a run: the guard refuses, rc 2, because the copy's
``port/BOARD.lock`` is not the test lock).  ``BOARD_LOCK_FILE`` (outside the copy) and ``BOARD_TT_SMI`` (a
stub printing a snapshot with fake identifier values) are always set; the real ``port/BOARD.lock`` and
the real tt-smi are never used, and nothing is written under the repository.

Checked: name, limit, ``--wait`` and the harness arguments (one with a space) pass through; the logs go to
``port/stage1/logs`` of the tree; the lock line is ``owner=${STAGE1_OWNER:-user} pid=<wrapper pid> ...
cmd=port/stage1/harness.py ...`` and the real guard accepts it; ``STAGE1_LOCK_PID`` = the wrapper's pid
(exec) = the harness's parent; ``STAGE1_TTSMI_DEVICE_KEY`` reaches the checker as
``BOARD_TTSMI_DEVICE_KEY``; exit codes 0, 7, 2, 75 (foreign lock untouched), 124 (limit, the harness
stopped by SIGINT), 64 (usage); the redacted snapshot; a TMPDIR inside the repo is refused; the wrapper
has no watchdog logic of its own.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time

import pytest

_R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
WRAPPER = os.path.join(_R, "port", "stage1", "run_stage1.sh")
REAL_HARNESS = os.path.join(_R, "port", "stage1", "harness.py")
REAL_LOCK = os.path.join(_R, "port", "BOARD.lock")
COPIED = {"port/stage1/run_stage1.sh": WRAPPER,
          "port/device/board_run.sh": os.path.join(_R, "port", "device", "board_run.sh"),
          "port/device/ttsmi_check.py": os.path.join(_R, "port", "device", "ttsmi_check.py"),
          "port/device/redact_ttsmi.py": os.path.join(_R, "port", "device", "redact_ttsmi.py")}
ENV_SH = os.path.expanduser("~/tt-vggt/env.sh")

pytestmark = pytest.mark.skipif(not (os.path.isfile(ENV_SH) and shutil.which("bash") and shutil.which("setsid")),
                                reason="board_run.sh needs bash, setsid and ~/tt-vggt/env.sh")

FAKE_IDS = {"Hostname": "fakehost-w8rt2", "board_id": "fa4e0c0ffee17", "BOARD_ID": "0xfa4e0c0ffee18",
            "BOARD_ID_HIGH": "0xfa4e1001",
            "BOARD_ID_LOW": "0xfa4e1002", "ASIC_ID": "0xfa4e1003", "ASIC_ID_HIGH": "0xfa4e1004",
            "ASIC_ID_LOW": "0xfa4e1005"}
SNAPSHOT = {"time": "2026-12-06T22:50:00", "host_info": {"OS": "Linux", "Hostname": FAKE_IDS["Hostname"]},
            "host_sw_vers": {"tt_smi": "5.3.1"},
            "device_info": [{"smbus_telem": {k: FAKE_IDS[k] for k in ("BOARD_ID", "BOARD_ID_HIGH", "BOARD_ID_LOW",
                                                                       "ASIC_ID", "ASIC_ID_HIGH", "ASIC_ID_LOW")},
                             "board_info": {"bus_id": "0000:08:00.0", "board_type": "p150a",
                                            "board_id": FAKE_IDS["board_id"], "dram_status": True},
                             "telemetry": {"asic_temperature": "45.0", "aiclk": "800", "power": " 20.0"},
                             "firmwares": {"cm_fw": "0.33.0.0"}}]}
STUB_TT_SMI = """#!/bin/sh
[ "$1" = "-s" ] || { echo "stub tt-smi: unexpected arguments $*" >&2; exit 9; }
cat "$STUB_SNAPSHOT"
"""
STUB_HARNESS = """import importlib.util, json, os, signal, sys, time
spec = importlib.util.spec_from_file_location("stage1_harness_real", os.environ["TEST_REAL_HARNESS"])
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)
h.LOCK = os.environ["BOARD_LOCK_FILE"]          # the real guard, pointed at the test lock
print("GUARD", repr(h.check_guarded()), flush=True)
print("ARGV", json.dumps(sys.argv[1:]), flush=True)
print("ENV", json.dumps({"ppid": os.getppid(), "STAGE1_LOCK_PID": os.environ.get("STAGE1_LOCK_PID"),
                         "BOARD_TTSMI_DEVICE_KEY": os.environ.get("BOARD_TTSMI_DEVICE_KEY"), "cwd": os.getcwd(),
                         "sigint_default": signal.getsignal(signal.SIGINT) is signal.default_int_handler}), flush=True)
print("LOCK", open(os.environ["BOARD_LOCK_FILE"]).read().strip(), flush=True)
if os.environ.get("STUB_MODE") == "sleep":
    try:
        time.sleep(60)
    except KeyboardInterrupt:
        print("stub harness: KeyboardInterrupt", flush=True)
        sys.exit(130)
sys.exit(int(os.environ.get("STUB_RC", "0")))
"""
FOREIGN_LOCK = "owner=agent-P23 pid=999999 start=2026-12-06T20:00:00+09:00 cmd=port/device/golden_driver.py --stage smoke\n"
HARNESS_ARGS = ["--stage", "register", "--kind", "real", "--impl", "user", "--trace", "--replays", "5", "--tag", "a b"]

# name -> (wrapper args after <name> <limit>, harness kind, scenario settings)
SCENARIOS = {
    "pass": (["60", "--", *HARNESS_ARGS], "stub",
             {"env": {"STAGE1_OWNER": "tester", "STAGE1_TTSMI_DEVICE_KEY": "device_info"}}),
    "rc7": (["60", "--", "--stage", "assemble"], "stub", {"env": {"STUB_RC": "7"}}),
    "busy": (["60", "--", "--stage", "assemble"], "stub", {"pre_lock": FOREIGN_LOCK}),
    "wait": (["60", "--wait", "1", "--", "--stage", "assemble"], "stub",
             {"pre_lock": FOREIGN_LOCK, "remove_lock_after": 2.5}),
    "limit": (["2", "--", "--stage", "assemble"], "stub", {"env": {"STUB_MODE": "sleep"}}),
    "devkey": (["60", "--", "--stage", "assemble"], "stub", {"env": {"STAGE1_TTSMI_DEVICE_KEY": "no_such_key"}}),
    "real_help": (["60", "--", "--help"], "real", {}),
    "real_guard": (["60", "--", "--stage", "assemble", "--kind", "synthetic", "--impl", "placeholder"], "real", {}),
    "tmp_in_repo": (["60", "--", "--stage", "assemble"], "stub", {"tmp_in_repo": True}),
}


def _base_env():
    return {k: v for k, v in os.environ.items() if not k.startswith(("BOARD_", "STAGE1_", "VGGT_", "STUB_"))}


def _write(path, text, mode=0o644):
    with open(path, "w") as f:
        f.write(text)
    os.chmod(path, mode)


def _tree(root, harness_kind):
    """A private copy of the four scripts plus a harness (stub or the real file) under root/repo."""
    repo = root / "repo"
    for rel, src in COPIED.items():
        dst = repo / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    harness = repo / "port" / "stage1" / "harness.py"
    if harness_kind == "real":
        shutil.copy2(REAL_HARNESS, harness)
    else:
        _write(str(harness), STUB_HARNESS)
    return repo


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    real_lock_before = os.path.exists(REAL_LOCK)
    root = tmp_path_factory.mktemp("run_stage1")
    stub = str(root / "tt-smi-stub")
    _write(stub, STUB_TT_SMI, 0o755)
    snap = str(root / "snapshot.json")
    _write(snap, json.dumps(SNAPSHOT, indent=4) + "\n")
    procs, info = {}, {}
    for name, (args, harness_kind, sc) in SCENARIOS.items():
        d = root / name
        d.mkdir()
        repo = _tree(d, harness_kind)
        lock = str(d / "BOARD.lock")          # outside the copy: board_run.sh test mode
        if "pre_lock" in sc:
            _write(lock, sc["pre_lock"])
        tmpdir = (repo / "port") if sc.get("tmp_in_repo") else (d / "tmp")
        tmpdir.mkdir(exist_ok=True)
        env = _base_env()
        env.update(BOARD_LOCK_FILE=lock, BOARD_TT_SMI=stub, BOARD_TEST_STOP_WAIT_S="2", BOARD_TEST_LOCK_POLL_S="1",
                   STUB_SNAPSHOT=snap, TEST_REAL_HARNESS=REAL_HARNESS, TMPDIR=str(tmpdir), **sc.get("env", {}))
        cmd = ["bash", str(repo / "port" / "stage1" / "run_stage1.sh"), f"w_{name}", *args]
        info[name] = {"dir": d, "repo": repo, "lock": lock, "logs": str(repo / "port" / "stage1" / "logs"),
                      "tmpdir": tmpdir, "t0": time.monotonic()}
        procs[name] = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                       cwd=str(d), start_new_session=True)
        info[name]["wrapper_pid"] = procs[name].pid
        if "remove_lock_after" in sc:
            threading.Timer(sc["remove_lock_after"], os.remove, args=(lock,)).start()
    for name, p in procs.items():
        out, _ = p.communicate(timeout=180)
        info[name].update(rc=p.returncode, out=out, secs=time.monotonic() - info[name]["t0"])
    yield info
    assert os.path.exists(REAL_LOCK) == real_lock_before, "the real port/BOARD.lock changed during the test"


def _read(path):
    with open(path) as f:
        return f.read()


def _events(r):
    return _read(os.path.join(r["logs"], "events.log"))


def _harness_log(r, name):
    return _read(os.path.join(r["logs"], f"w_{name}.log"))


def _line(log, tag):
    return next(ln[len(tag) + 1:] for ln in log.splitlines() if ln.startswith(tag + " "))


def test_pass_through_and_logs_in_port_stage1_logs(runs):
    r = runs["pass"]
    assert r["rc"] == 0, r["out"]
    log = _harness_log(r, "pass")
    assert json.loads(_line(log, "ARGV")) == HARNESS_ARGS                 # every argument, the one with a space
    env = json.loads(_line(log, "ENV"))
    pid = r["wrapper_pid"]
    assert env["STAGE1_LOCK_PID"] == str(pid) and env["ppid"] == pid, (env, pid)   # exec kept the wrapper's pid
    assert env["BOARD_TTSMI_DEVICE_KEY"] == "device_info" and env["sigint_default"] is True
    assert os.path.realpath(env["cwd"]) == os.path.realpath(r["repo"])
    assert _line(log, "GUARD") == "None", log                            # the real harness guard accepts
    lock = _line(log, "LOCK")
    assert re.fullmatch(rf"owner=tester pid={pid} start=\S+ cmd=port/stage1/harness\.py "
                        r"--stage register --kind real --impl user --trace --replays 5 --tag a b", lock), lock
    assert sorted(os.listdir(r["logs"])) == ["events.log", "w_pass.log", "w_pass_ttsmi.err",
                                             "w_pass_ttsmi.json", "w_pass_ttsmi_check.txt"]
    ev = _events(r)
    assert "limit 60s: port/stage1/harness.py --stage register" in ev and "program exit rc=0" in ev
    assert "TEST MODE" in ev and "tt-smi -s ok: board_type=p150a" in ev
    assert not os.path.exists(r["lock"])


def test_rc_passthrough_7(runs):
    r = runs["rc7"]
    assert r["rc"] == 7, r["out"]
    assert "program exit rc=7" in _events(r) and not os.path.exists(r["lock"])
    lock = _line(_harness_log(r, "rc7"), "LOCK")
    assert lock.startswith(f"owner=user pid={r['wrapper_pid']} ")              # STAGE1_OWNER unset -> user


def test_foreign_lock_exit_75_untouched(runs):
    r = runs["busy"]
    assert r["rc"] == 75, r["out"]
    assert _read(r["lock"]) == FOREIGN_LOCK and "owner=agent-P23 pid=999999" in r["out"]
    assert not os.path.exists(os.path.join(r["logs"], "w_busy.log")), "the harness must not start"


def test_wait_passes_through(runs):
    r = runs["wait"]
    assert r["rc"] == 0, r["out"]
    assert r["secs"] >= 2.5 and "owner=agent-P23 pid=999999" in r["out"]
    assert "program exit rc=0" in _events(r) and not os.path.exists(r["lock"])


def test_limit_stops_the_harness_with_sigint(runs):
    """Limit 2 s: the shared stop sequence; the harness gets SIGINT (KeyboardInterrupt, rc 130), runner 124."""
    r = runs["limit"]
    assert r["rc"] == 124, r["out"]
    ev = _events(r)
    assert "STOP: limit 2s reached" in ev and "SIGINT sent to group" in ev and "SIGTERM sent" not in ev
    assert "program stopped after: limit 2s reached (program rc=130" in ev
    assert "stub harness: KeyboardInterrupt" in _harness_log(r, "limit")
    assert any(f.startswith("w_limit_stop_") for f in os.listdir(r["logs"]))
    assert not os.path.exists(r["lock"])


def test_stage1_device_key_reaches_the_checker(runs):
    """STAGE1_TTSMI_DEVICE_KEY=no_such_key -> BOARD_TTSMI_DEVICE_KEY -> the checker refuses: board anomaly, 2."""
    r = runs["devkey"]
    assert r["rc"] == 2, r["out"]
    assert "no 'no_such_key' key at the top level" in r["out"] and "board anomaly" in _events(r)
    assert not os.path.exists(os.path.join(r["logs"], "w_devkey.log"))


def test_real_harness_help_and_guard_refusal(runs):
    r = runs["real_help"]
    assert r["rc"] == 0, r["out"]
    assert "usage: harness.py" in _harness_log(r, "real_help")
    r = runs["real_guard"]
    assert r["rc"] == 2, r["out"]
    log = _harness_log(r, "real_guard")
    assert "[stage1] refusing to open the device:" in log and "missing although STAGE1_LOCK_PID=" in log, log
    assert "program exit rc=2" in _events(r) and not os.path.exists(r["lock"])


def test_snapshot_redacted_in_stage1_logs(runs):
    for name in ("pass", "rc7", "wait", "limit", "devkey", "real_help", "real_guard"):
        r = runs[name]
        for f in os.listdir(r["logs"]):
            with open(os.path.join(r["logs"], f), "rb") as fh:
                data = fh.read()
            assert not [k for k, v in FAKE_IDS.items() if v.encode() in data], (name, f)
        assert not [k for k, v in FAKE_IDS.items() if v in r["out"]], name
        assert os.listdir(r["tmpdir"]) == [], (name, os.listdir(r["tmpdir"]))
    stored = json.loads(_read(os.path.join(runs["pass"]["logs"], "w_pass_ttsmi.json")))
    assert stored["host_info"]["Hostname"] == "REDACTED" and stored["device_info"][0]["board_info"]["board_id"] == "REDACTED"


def test_tmpdir_inside_the_repo_is_refused(runs):
    r = runs["tmp_in_repo"]
    assert r["rc"] == 2, r["out"]
    assert "is inside the repo" in _events(r)
    assert sorted(os.listdir(r["tmpdir"])) == ["device", "stage1"], os.listdir(r["tmpdir"])   # nothing created
    assert sorted(os.listdir(r["logs"])) == ["events.log"] and not os.path.exists(r["lock"])


def _run_wrapper(args, env_extra, cwd):
    env = _base_env()
    env.update(env_extra)
    p = subprocess.run(["bash", WRAPPER, *args], env=env, capture_output=True, text=True, timeout=60, cwd=cwd)
    return p.returncode, p.stdout + p.stderr


def test_usage_errors_exit_64_before_anything(tmp_path):
    """Run in place (the repository's own wrapper): every case ends before board_run.sh creates the logs
    directory or a lock; the test overrides are set anyway."""
    logs_before = os.path.exists(os.path.join(_R, "port", "stage1", "logs"))
    env = {"BOARD_LOCK_FILE": str(tmp_path / "BOARD.lock"), "BOARD_TT_SMI": "/bin/false"}
    cases = [
        (["n"], "usage:"),
        (["n", "10", "--logs", "x", "--", "--help"], "usage:"),          # only --wait before --
        (["n", "10", "--owner", "x", "--", "--help"], "usage:"),
        (["n", "10", "--wait"], "usage:"),
        (["n", "10", "--help"], "usage:"),                                # no --
        (["a/b", "10", "--", "--help"], "bad <name>"),                    # board_run.sh's checks
        (["n", "ten", "--", "--help"], "bad <limit_s>"),
        (["n", "10", "--wait", "x", "--", "--help"], "bad --wait"),
    ]
    for args, msg in cases:
        rc, out = _run_wrapper(args, env, str(tmp_path))
        assert rc == 64 and msg in out, (args, out)
    rc, out = _run_wrapper(["n", "10", "--", "--help"], dict(env, STAGE1_OWNER="a b"), str(tmp_path))
    assert rc == 64 and "bad --owner" in out, out
    assert not os.path.exists(tmp_path / "BOARD.lock")
    assert os.path.exists(os.path.join(_R, "port", "stage1", "logs")) == logs_before


def test_wrapper_has_no_watchdog_logic():
    code = "\n".join(re.sub(r'(^|\s)#.*$', "", ln) for ln in _read(WRAPPER).splitlines())
    code = re.sub(r'"[^"\n]*"', '""', code)
    for bad in ("kill", "trap", "setsid", "gdb", "BOARD.lock", "tt-smi", "timeout", "sleep", "rm "):
        assert bad not in code, bad
    assert code.count("exec ") == 1 and "port/device/board_run.sh" in _read(WRAPPER)
