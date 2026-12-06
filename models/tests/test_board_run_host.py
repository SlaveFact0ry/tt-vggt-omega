"""Host tests of ``port/device/board_run.sh`` (the generic device-run watchdog) in its test mode only:
``BOARD_LOCK_FILE`` in a temporary directory, ``BOARD_TT_SMI`` a stub that prints a canned snapshot,
``BOARD_TEST_STOP_WAIT_S`` / ``BOARD_TEST_LOCK_POLL_S`` short.  Never the real ``port/BOARD.lock``, never
the real tt-smi, no device: the programs are tiny Python stubs, and the one driver run goes through a
wrapper whose import hook makes ``import ttnn`` fail (and the driver refuses anyway, rc 2, because the
test overrides are set).  The override-refusal cases name a program that does not exist, so even a
broken refusal would stop at the usage check before any lock or snapshot.

Independent scenarios run concurrently (module fixture), each with its own lock and logs directory:
rc passthrough (0, 7), busy lock (exit 75, the other owner's lock untouched), ``--wait`` polling until the
lock goes away, board anomaly (bad snapshot, tt-smi rc != 0: exit 2, program not started), the limit path
with a program that ignores SIGINT and dies on SIGTERM (exit 124, lock removed, stop evidence + gdb file),
and with one that ignores both (exit 124, lock kept with a STALLED mark), the driver refusing in test mode,
and the snapshot redaction (header item 16): a stub snapshot and stub stderr carrying fake host / board /
ASIC id values, accepted and refused -- no fake value in any file under the logs nor in the runner's stdout,
the stored snapshot equal to the original with the eight fields replaced; a value the redaction cannot
handle -> exit 2 with nothing of the snapshot kept; every scenario's TMPDIR (raw snapshot) empty afterwards;
the home directory replaced by ~ in this run's files after a normal exit (header item 17; a fake HOME), an
earlier run's file untouched, the exit code unchanged when that step fails, no such step on STALLED / ORPHANED.
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time

import pytest

_R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BOARD_RUN = os.path.join(_R, "port", "device", "board_run.sh")
DRIVER = os.path.join(_R, "port", "device", "golden_driver.py")
REAL_LOCK = os.path.join(_R, "port", "BOARD.lock")
ENV_SH = os.path.expanduser("~/tt-vggt/env.sh")

pytestmark = pytest.mark.skipif(not (os.path.isfile(ENV_SH) and shutil.which("bash") and shutil.which("setsid")),
                                reason="board_run.sh needs bash, setsid and ~/tt-vggt/env.sh")

SNAPSHOT = {"time": "2026-12-06T20:30:00", "host_info": {"OS": "Linux"}, "host_sw_vers": {"tt_smi": "5.3.1"},
            "device_info": [{"board_info": {"bus_id": "0000:08:00.0", "board_type": "p150a", "dram_status": True},
                             "telemetry": {"asic_temperature": "45.0", "aiclk": "1350", "power": " 40.0"},
                             "firmwares": {"cm_fw": "0.20.0.0"}}]}

STUB_TT_SMI = """#!/bin/sh
[ "$1" = "-s" ] || { echo "stub tt-smi: unexpected arguments $*" >&2; exit 9; }
cat "$STUB_SNAPSHOT"
if [ -n "${STUB_STDERR:-}" ]; then cat "$STUB_STDERR" >&2; fi
exit "${STUB_RC:-0}"
"""

# fake identifier values (redaction tests): none of them may reach a file under the logs or the runner's stdout
FAKE_IDS = {"Hostname": "fakehost-q7zx3", "board_id": "fa4e0b0a4d1d7", "BOARD_ID": "0xfa4e0b0a4d1d8",
            "BOARD_ID_HIGH": "0xfa4e0001",
            "BOARD_ID_LOW": "0xfa4e0002", "ASIC_ID": "0xfa4e0003", "ASIC_ID_HIGH": "0xfa4e0004",
            "ASIC_ID_LOW": "0xfa4e0005"}


def _snapshot_with_ids(dram_status=True, board_id=None):
    """SNAPSHOT plus the eight identifier fields (fake values) in the places tt-smi -s puts them."""
    snap = json.loads(json.dumps(SNAPSHOT))
    snap["host_info"]["Hostname"] = FAKE_IDS["Hostname"]
    dev = snap["device_info"][0]
    dev["board_info"]["board_id"] = FAKE_IDS["board_id"] if board_id is None else board_id
    dev["board_info"]["dram_status"] = dram_status
    dev["smbus_telem"] = {k: FAKE_IDS[k] for k in ("BOARD_ID", "BOARD_ID_HIGH", "BOARD_ID_LOW", "ASIC_ID",
                                                    "ASIC_ID_HIGH", "ASIC_ID_LOW")}
    dev["smbus_telem"]["DDR_STATUS"] = "0x55555555"
    return snap


def _redacted(snap):
    out = json.loads(json.dumps(snap))
    out["host_info"]["Hostname"] = "REDACTED"
    out["device_info"][0]["board_info"]["board_id"] = "REDACTED"
    for k in ("BOARD_ID", "BOARD_ID_HIGH", "BOARD_ID_LOW", "ASIC_ID", "ASIC_ID_HIGH", "ASIC_ID_LOW"):
        out["device_info"][0]["smbus_telem"][k] = "REDACTED"
    return out


STDERR_WITH_ID = 'warning from the stub: {"board_id": "%s"}\n' % FAKE_IDS["board_id"]
PROG_EXIT = """import os, signal, sys
print("ENV", os.getppid(), os.environ.get("BOARD_LOCK_PID"), os.environ.get("STAGE1_LOCK_PID"),
      os.environ.get("BOARD_RUN_NAME"), os.environ.get("BOARD_LOGS"), os.getcwd(), os.getpid(), os.getpgid(0),
      os.getsid(0), os.environ.get("PYTHONDONTWRITEBYTECODE"), repr(os.environ.get("CUDA_VISIBLE_DEVICES")),
      signal.getsignal(signal.SIGINT) is signal.default_int_handler, sep="|")
print("LOCK", open(os.environ["TEST_LOCK"]).read().strip(), flush=True)
sys.exit(int(sys.argv[1]))
"""
PROG_IGNORE_INT = """import os, signal, sys, time
signal.signal(signal.SIGINT, signal.SIG_IGN)
open(os.environ["TEST_PIDFILE"], "w").write(str(os.getpid()))
print("ready: ignoring SIGINT, default SIGTERM", flush=True)
time.sleep(120)
"""
PROG_IGNORE_BOTH = """import os, signal, sys, time
signal.signal(signal.SIGINT, signal.SIG_IGN)
signal.signal(signal.SIGTERM, signal.SIG_IGN)
open(os.environ["TEST_PIDFILE"], "w").write(str(os.getpid()))
print("ready: ignoring SIGINT and SIGTERM", flush=True)
time.sleep(float(sys.argv[1]))
print("exiting by itself", flush=True)
"""
PROG_INT_EXITS = """import os, sys, time
open(os.environ["TEST_PIDFILE"], "w").write(str(os.getpid()))
print("ready: exits 1 s after SIGINT", flush=True)
try:
    time.sleep(120)
except KeyboardInterrupt:
    time.sleep(1.0)
    present = os.path.exists(os.environ["TEST_LOCK"])
    open(os.environ["TEST_PIDFILE"] + ".exit", "w").write(f"lock_present_at_exit={present}\\n")
    print("exiting after SIGINT; lock present:", present, flush=True)
    sys.exit(130)
"""
PROG_SLEEPER = """import os, sys, time
open(os.environ["TEST_PIDFILE"], "w").write(str(os.getpid()))
print("ready: sleeping", flush=True)
time.sleep(float(sys.argv[1]))
"""
PROG_GROUP_SENTINEL = """import os, signal, sys, time
base = os.environ["TEST_PIDFILE"]
child = os.fork()
if child == 0:      # sentinel: same process group as the program (and, without setsid, as the runner)
    def note(sig, frame):
        open(base + ".sentinel", "a").write(f"got signal {sig}\\n")
    signal.signal(signal.SIGINT, note)
    signal.signal(signal.SIGTERM, note)
    open(base + ".sentinel", "a").write("sentinel started\\n")
    time.sleep(8)
    open(base + ".sentinel", "a").write("sentinel done\\n")
    os._exit(0)
open(base + ".sentinel_pid", "w").write(str(child))
open(base, "w").write(str(os.getpid()))
print("ready: program pid", os.getpid(), "pgid", os.getpgid(0), "sentinel", child, flush=True)
try:
    time.sleep(120)
except KeyboardInterrupt:
    open(base + ".main", "w").write("program got SIGINT\\n")
    sys.exit(130)
"""
GUARDED_DRIVER = """import importlib.abc, importlib.util, os, sys
class _NoTtnn(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name == "ttnn" or name.startswith("ttnn."):
            raise ImportError("test guard: import ttnn attempted")
        return None
sys.meta_path.insert(0, _NoTtnn())
spec = importlib.util.spec_from_file_location("golden_driver", os.environ["TEST_DRIVER"])
gd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gd)
rc = gd.main(sys.argv[1:])
print("TTNN_IMPORTED", "ttnn" in sys.modules, flush=True)
sys.exit(rc)
"""

PROG_HOME_PATHS = """import json, os, sys
home, logs, name = os.environ["HOME"], os.environ["BOARD_LOGS"], os.environ["BOARD_RUN_NAME"]
print("HOME_PATHS", os.path.join(home, "data", "input.pt"), "cwd:", os.getcwd(), "logs:", logs, flush=True)
with open(os.path.join(logs, name + ".json"), "w") as f:
    json.dump({"golden": os.path.join(home, "golden", "case.pt"), "argv": sys.argv}, f)
with open(os.path.join(logs, "extra_notes.txt"), "w") as f:     # not <name>*, but written during the run
    f.write("wrote " + os.path.join(home, "out", "x.json") + "\\n")
if sys.argv[2] == "lock_logs_dir":
    os.chmod(logs, 0o555)           # the redaction cannot write its temporary files any more -> it fails
sys.exit(int(sys.argv[1]))
"""

PROG_INSTANT = """import sys
sys.exit(3)
"""
STUB_PYTHON = """#!/bin/sh
exit 3
"""

FOREIGN_LOCK = "owner=user pid=999999 start=2026-12-06T20:00:00+09:00 cmd=port/stage1/harness.py --stage register\n"

# name -> (program, program args, limit, extra board_run options, scenario settings)
SCENARIOS = {
    "ok": ("exit.py", ["0"], 60, [], {}),
    "rc7": ("exit.py", ["7"], 60, [], {}),
    "busy": ("exit.py", ["0"], 60, [], {"pre_lock": FOREIGN_LOCK}),
    "wait": ("exit.py", ["0"], 60, ["--wait", "1"], {"pre_lock": FOREIGN_LOCK, "remove_lock_after": 2.5}),
    "bad_snapshot": ("exit.py", ["0"], 60, [], {"snapshot": dict(SNAPSHOT, device_info=SNAPSHOT["device_info"] * 2)}),
    "smi_fail": ("exit.py", ["0"], 60, [], {"stub_rc": "1"}),
    "sigterm": ("ignore_int.py", [], 2, [], {}),
    "stalled": ("ignore_both.py", ["16"], 2, [], {}),
    "driver": ("guarded_driver.py", ["--stage", "smoke"], 60, [], {}),
    # SIGHUP to the runner once the program runs = a stop request (normal stop sequence)
    "hup_int": ("int_exits.py", [], 60, [], {"signal": signal.SIGHUP}),
    "hup_stalled": ("ignore_both.py", ["16"], 60, [], {"signal": signal.SIGHUP}),
    # an untrapped fatal signal kills the runner: its EXIT trap must keep the lock (ORPHANED)
    "orphaned": ("sleeper.py", ["10"], 60, [], {"signal": signal.SIGUSR1}),
    # no setsid (test-only override): the program shares the runner's group -> pid-only signals
    "nosetsid": ("group_sentinel.py", [], 2, [], {"env": {"BOARD_TEST_NO_SETSID": "1"}}),
    # snapshot identifiers (header item 16): accepted and refused runs keep only redacted copies
    "ids_ok": ("exit.py", ["0"], 60, [], {"snapshot": _snapshot_with_ids(), "stderr": STDERR_WITH_ID}),
    "ids_refused": ("exit.py", ["0"], 60, [], {"snapshot": _snapshot_with_ids(dram_status=False),
                                               "stderr": STDERR_WITH_ID}),
    # an identifier value of an unexpected form (an object): the redaction self-check fails -> nothing kept, 2
    "redact_fail": ("exit.py", ["0"], 60, [], {"snapshot": _snapshot_with_ids(board_id={"hi": FAKE_IDS["board_id"]})}),
    # home directory -> ~ in this run's files after the lock is released (header item 17); HOME is a fake
    # directory and the logs dir lies inside it, so the runner's own notes name it as well
    "home_ok": ("home_paths.py", ["0", "-"], 60, [], {"fake_home": True}),
    "home_fail": ("home_paths.py", ["7", "lock_logs_dir"], 60, [], {"fake_home": True}),
    # a program that exits at once: no WARNING about its session.  instant_stub: the test HOME's env.sh puts a
    # stub `python` (a shell script exiting 3) first on PATH, so the program is gone before the first poll
    "instant": ("instant.py", [], 60, [], {}),
    "instant_stub": ("instant.py", [], 60, [], {"fake_home": True, "stub_python": True}),
}


def _base_env():
    return {k: v for k, v in os.environ.items() if not k.startswith(("BOARD_", "STAGE1_", "VGGT_"))}


def _write(path, text, mode=0o644):
    with open(path, "w") as f:
        f.write(text)
    os.chmod(path, mode)


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    real_lock_before = os.path.exists(REAL_LOCK)
    root = tmp_path_factory.mktemp("board_run")
    progs = root / "progs"
    progs.mkdir()
    for name, text in (("exit.py", PROG_EXIT), ("ignore_int.py", PROG_IGNORE_INT),
                       ("ignore_both.py", PROG_IGNORE_BOTH), ("guarded_driver.py", GUARDED_DRIVER),
                       ("int_exits.py", PROG_INT_EXITS), ("sleeper.py", PROG_SLEEPER),
                       ("group_sentinel.py", PROG_GROUP_SENTINEL), ("home_paths.py", PROG_HOME_PATHS),
                       ("instant.py", PROG_INSTANT)):
        _write(str(progs / name), text)
    stub = str(root / "tt-smi-stub")
    _write(stub, STUB_TT_SMI, 0o755)

    procs, info = {}, {}
    for name, (prog, pargs, limit, opts, sc) in SCENARIOS.items():
        d = root / name
        d.mkdir()
        lock, logs = str(d / "BOARD.lock"), str(d / "logs")
        env_extra = dict(sc.get("env", {}))
        if sc.get("fake_home"):
            home = d / "home-7qz"
            (home / "tt-vggt").mkdir(parents=True)
            env_sh = "# test HOME: nothing to set up\n"
            if sc.get("stub_python"):
                (d / "bin").mkdir()
                _write(str(d / "bin" / "python"), STUB_PYTHON, 0o755)
                env_sh = f'# test HOME: a stub python first on PATH\nPATH="{d / "bin"}:$PATH"\nexport PATH\n'
            _write(str(home / "tt-vggt" / "env.sh"), env_sh)
            logs = str(home / "logs")
            os.makedirs(logs)
            old = os.path.join(logs, "old_run.log")          # an earlier run's file: not this run's, untouched
            _write(old, f"earlier run: {home}/x\n")
            os.utime(old, (time.time() - 3600, time.time() - 3600))
            env_extra["HOME"] = str(home)
        snap = str(d / "snapshot.json")
        _write(snap, json.dumps(sc.get("snapshot", SNAPSHOT), indent=4) + "\n")
        stderr_file = ""
        if "stderr" in sc:
            stderr_file = str(d / "stderr.txt")
            _write(stderr_file, sc["stderr"])
        if "pre_lock" in sc:
            _write(lock, sc["pre_lock"])
        tmpdir = d / "tmp"            # the runner's raw-snapshot temp dir goes here (must be empty afterwards)
        tmpdir.mkdir()
        env = _base_env()
        env.update(BOARD_LOCK_FILE=lock, BOARD_TT_SMI=stub, BOARD_TEST_STOP_WAIT_S="2", BOARD_TEST_LOCK_POLL_S="1",
                   STUB_SNAPSHOT=snap, STUB_STDERR=stderr_file, STUB_RC=sc.get("stub_rc", "0"), TEST_LOCK=lock,
                   TEST_PIDFILE=str(d / "prog.pid"), TEST_DRIVER=DRIVER, TMPDIR=str(tmpdir), **env_extra)
        cmd = ["bash", BOARD_RUN, f"t_{name}", str(limit), *opts, "--logs", logs, "--owner", "hosttest", "--",
               str(progs / prog), *pargs]
        info[name] = {"dir": d, "lock": lock, "logs": logs, "tmpdir": tmpdir, "snapshot": sc.get("snapshot", SNAPSHOT),
                      "home": env_extra.get("HOME"), "t0": time.monotonic()}
        # own session: even a wrong group signal from a runner could never reach pytest
        procs[name] = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                       cwd=str(root), start_new_session=True)
        info[name]["runner_pid"] = procs[name].pid
        if "remove_lock_after" in sc:
            threading.Timer(sc["remove_lock_after"], os.remove, args=(lock,)).start()
        if "signal" in sc:
            threading.Thread(target=_signal_when_started, args=(d / "prog.pid", procs[name].pid, sc["signal"], info[name]),
                             daemon=True).start()
    for name, p in procs.items():
        out, _ = p.communicate(timeout=120)
        info[name].update(rc=p.returncode, out=out, secs=time.monotonic() - info[name]["t0"])
    os.chmod(info["home_fail"]["logs"], 0o755)        # made read-only by its program
    # programs that outlive their runner by design (STALLED, ORPHANED, the untracked sentinel): wait for them
    for name, extra in (("stalled", "prog.pid"), ("hup_stalled", "prog.pid"), ("orphaned", "prog.pid"),
                        ("nosetsid", "prog.pid.sentinel_pid")):
        f = info[name]["dir"] / extra
        if f.exists():
            info[name]["lock_at_runner_exit"] = _read(info[name]["lock"]) if os.path.exists(info[name]["lock"]) else None
            info[name]["prog_gone"] = _wait_gone(int(f.read_text()), 30)
    yield info
    assert os.path.exists(REAL_LOCK) == real_lock_before, "the real port/BOARD.lock changed during the test"


def _gone(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    return False


def _wait_gone(pid, secs):
    t_end = time.monotonic() + secs
    while time.monotonic() < t_end and not _gone(pid):
        time.sleep(0.25)
    return _gone(pid)


def _signal_when_started(pidfile, runner_pid, sig, rec):
    """Send ``sig`` to the RUNNER (not the program) once the program has written its pid file."""
    t_end = time.monotonic() + 30
    while time.monotonic() < t_end and not pidfile.exists():
        time.sleep(0.1)
    time.sleep(0.5)
    rec["signal_sent"] = pidfile.exists()
    if rec["signal_sent"]:
        os.kill(runner_pid, sig)


def _read(path):
    with open(path) as f:
        return f.read()


def _events(r):
    return _read(os.path.join(r["logs"], "events.log"))


def test_rc_passthrough_and_lock_released(runs):
    for name, rc in (("ok", 0), ("rc7", 7)):
        r = runs[name]
        assert r["rc"] == rc, r["out"]
        assert not os.path.exists(r["lock"]), f"{name}: lock not removed"
        ev = _events(r)
        assert "TEST MODE" in ev and "lock taken: owner=hosttest pid=" in ev and "tt-smi -s ok: board_type=p150a" in ev
        assert f"program exit rc={rc}" in ev
        assert ("program failed (rc=7)" in ev) == (rc == 7)
        log = _read(os.path.join(r["logs"], f"t_{name}.log"))
        env_line = next(ln for ln in log.splitlines() if ln.startswith("ENV|"))
        _, ppid, lock_pid, s1_pid, run_name, logs, cwd, pid, pgid, sid, nobc, cuda, sigint_default = env_line.split("|")
        assert sigint_default == "True", "the program must get the default SIGINT (KeyboardInterrupt) handler"
        assert ppid == lock_pid == s1_pid, env_line                    # BOARD_LOCK_PID = the runner = parent
        assert pid == pgid == sid, env_line                            # own session (setsid)
        assert run_name == f"t_{name}" and os.path.realpath(logs) == os.path.realpath(r["logs"]), env_line
        assert os.path.realpath(os.path.expanduser(cwd)) == os.path.realpath(_R), env_line   # ~ since item 17
        assert nobc == "1" and cuda == "''", env_line
        lock_line = next(ln for ln in log.splitlines() if ln.startswith("LOCK "))
        assert lock_line.startswith(f"LOCK owner=hosttest pid={lock_pid} start=") and "cmd=" in lock_line
        for f in (f"t_{name}_ttsmi.json", f"t_{name}_ttsmi.err", f"t_{name}_ttsmi_check.txt"):
            assert os.path.isfile(os.path.join(r["logs"], f)), f
        assert json.loads(_read(os.path.join(r["logs"], f"t_{name}_ttsmi.json"))) == SNAPSHOT


def test_busy_lock_exit_75_and_foreign_lock_untouched(runs):
    r = runs["busy"]
    assert r["rc"] == 75, r["out"]
    assert _read(r["lock"]) == FOREIGN_LOCK
    assert "owner=user pid=999999" in r["out"]
    assert not os.path.exists(os.path.join(r["logs"], "t_busy.log")), "the program must not start"


def test_wait_polls_until_the_lock_is_gone(runs):
    r = runs["wait"]
    assert r["rc"] == 0, r["out"]
    assert r["secs"] >= 2.5 and "owner=user pid=999999" in r["out"]
    assert "program exit rc=0" in _events(r) and not os.path.exists(r["lock"])


@pytest.mark.parametrize("name,reason", [("bad_snapshot", "lists 2 device(s)"), ("smi_fail", "tt-smi -s rc=1")])
def test_board_anomaly_exit_2_program_not_started(runs, name, reason):
    r = runs[name]
    assert r["rc"] == 2, r["out"]
    assert reason in r["out"] and "tt-smi -s check FAILED" in r["out"]
    ev = _events(r)
    assert "board anomaly" in ev and reason in ev
    assert not os.path.exists(os.path.join(r["logs"], f"t_{name}.log")), "the program must not start"
    assert not os.path.exists(r["lock"]), "our lock must be removed after a refused snapshot"
    chk = _read(os.path.join(r["logs"], f"t_{name}_ttsmi_check.txt"))
    assert chk.startswith("tt-smi -s check FAILED") and "----- stdout (" in chk


def test_limit_sigint_ignored_then_sigterm(runs):
    r = runs["sigterm"]
    assert r["rc"] == 124, r["out"]
    ev = _events(r)
    for part in ("STOP: limit 2s reached", "stop evidence -> ", "kernel-cache files written <2 min:",
                 "gdb stacks -> ", "SIGINT sent to group", "SIGTERM sent to group",
                 "program stopped after: limit 2s reached (program rc="):
        assert part in ev, (part, ev)
    assert "STALLED" not in ev and not os.path.exists(r["lock"]), "no STALLED: the lock must be removed"
    assert "    | ready: ignoring SIGINT" in ev                     # the last log lines are copied to events.log
    stops = [f for f in os.listdir(r["logs"]) if f.startswith("t_sigterm_stop_")]
    gdbs = [f for f in os.listdir(r["logs"]) if f.startswith("t_sigterm_gdb_")]
    assert len(stops) == 1 and len(gdbs) == 1, os.listdir(r["logs"])
    stop = _read(os.path.join(r["logs"], stops[0]))
    assert "== ps -o pid,ppid,stat,etimes,times,comm -g" in stop and "python" in stop
    assert "modified in the last 2 min:" in stop and "ready: ignoring SIGINT" in stop
    assert _gone(int((r["dir"] / "prog.pid").read_text()))


def test_limit_stalled_program_keeps_lock_with_mark(runs):
    r = runs["stalled"]
    assert r["rc"] == 124, r["out"]
    ev = _events(r)
    assert "SIGTERM sent to group" in ev and "lock kept with a STALLED mark" in ev and "no kill -9" in ev
    lock = _read(r["lock"])
    assert lock.startswith("owner=hosttest pid=") and "\nSTALLED " in lock and "reason=limit 2s reached" in lock
    assert r.get("prog_gone"), "the stub should have exited by itself after its sleep"


def test_hup_is_a_stop_request_lock_released_after_the_program(runs):
    """SIGHUP to the runner: normal stop sequence; the program (exits 1 s after SIGINT) still saw the lock
    when it exited, and the lock is gone only afterwards."""
    r = runs["hup_int"]
    assert r.get("signal_sent") and r["rc"] == 124, r["out"]
    ev = _events(r)
    assert "STOP: stop requested (SIGINT/SIGTERM/SIGHUP to the runner)" in ev, ev
    assert "SIGINT sent to group" in ev and "SIGTERM sent" not in ev and "program stopped after" in ev
    assert "program rc=130" in ev
    assert (r["dir"] / "prog.pid.exit").read_text().strip() == "lock_present_at_exit=True"
    assert not os.path.exists(r["lock"]), "lock must be released once the program is gone"
    assert "ORPHANED" not in ev and "STALLED" not in ev


def test_hup_with_a_program_ignoring_int_and_term_keeps_a_stalled_lock(runs):
    r = runs["hup_stalled"]
    assert r.get("signal_sent") and r["rc"] == 124, r["out"]
    ev = _events(r)
    assert "STOP: stop requested (SIGINT/SIGTERM/SIGHUP to the runner)" in ev and "SIGTERM sent to group" in ev
    assert "lock kept with a STALLED mark" in ev
    lock = r["lock_at_runner_exit"]
    assert lock and lock.startswith("owner=hosttest pid=") and "\nSTALLED " in lock
    assert "reason=stop requested (SIGINT/SIGTERM/SIGHUP to the runner)" in lock and "ORPHANED" not in lock
    assert os.path.exists(r["lock"]) and r.get("prog_gone")


def test_runner_killed_by_untrapped_signal_keeps_lock_orphaned(runs, tmp_path):
    """SIGUSR1 (not trapped) kills the runner while the program runs: the EXIT trap must not remove the lock;
    it appends ORPHANED, and the next runner is kept out (75)."""
    r = runs["orphaned"]
    assert r.get("signal_sent") and r["rc"] == -signal.SIGUSR1, (r["rc"], r["out"])   # bash re-raises the signal
    prog_pid = int((r["dir"] / "prog.pid").read_text())
    lock = r["lock_at_runner_exit"]
    assert lock and lock.startswith(f"owner=hosttest pid={r['runner_pid']} ")
    assert f"\nORPHANED " in lock and f"pid={prog_pid} runner={r['runner_pid']}" in lock, lock
    assert "lock kept with an ORPHANED mark" in _events(r)
    assert r.get("prog_gone") and os.path.exists(r["lock"])
    stub = tmp_path / "stub"
    _write(str(stub), STUB_TT_SMI, 0o755)
    prog = tmp_path / "p.py"
    prog.write_text("print('must not run')\n")
    rc, out = _run(["t_after_orphan", "10", "--logs", str(tmp_path / "logs"), "--", str(prog)],
                   {"BOARD_LOCK_FILE": r["lock"], "BOARD_TT_SMI": str(stub)}, str(tmp_path))
    assert rc == 75 and "ORPHANED" in out, out
    assert _read(r["lock"]) == lock


def test_program_sharing_the_runner_group_gets_pid_only_signals(runs):
    """BOARD_TEST_NO_SETSID=1: the program shares the runner's group, so the runner falls back to the pid:
    the program gets SIGINT, its sentinel child in the same group gets nothing, the runner survives to the
    end of its stop sequence (exit 124)."""
    r = runs["nosetsid"]
    assert r["rc"] == 124, r["out"]
    ev = _events(r)
    prog_pid = int((r["dir"] / "prog.pid").read_text())
    assert f"WARNING: program pid {prog_pid} has pgid '{r['runner_pid']}'" in ev, ev
    assert "signals, ps and gdb go to pid" in ev and f"SIGINT sent to pid {prog_pid}" in ev
    assert "sent to group" not in ev and "SIGTERM sent" not in ev
    assert "program stopped after: limit 2s reached (program rc=130" in ev
    assert (r["dir"] / "prog.pid.main").read_text().strip() == "program got SIGINT"
    assert r.get("prog_gone"), "the sentinel should have exited by itself"
    sentinel = (r["dir"] / "prog.pid.sentinel").read_text()
    assert sentinel.startswith("sentinel started") and "sentinel done" in sentinel
    assert "got signal" not in sentinel, f"a group signal reached the program's group: {sentinel}"
    stops = [f for f in os.listdir(r["logs"]) if f.startswith("t_nosetsid_stop_")]
    assert len(stops) == 1 and f"comm -p {prog_pid}" in _read(os.path.join(r["logs"], stops[0]))
    # pid-only mode tracks the program pid only (board_run.sh header item 13): the lock went with it
    assert not os.path.exists(r["lock"])


def _files_under(top):
    for dirpath, _, files in os.walk(top):
        for f in files:
            yield os.path.join(dirpath, f)


def _assert_no_fake_ids(r, where):
    leaks = []
    for path in _files_under(r["logs"]):
        with open(path, "rb") as f:
            data = f.read()
        leaks += [(path, k) for k, v in FAKE_IDS.items() if v.encode() in data]
    leaks += [("runner stdout", k) for k, v in FAKE_IDS.items() if v in r["out"]]
    assert not leaks, (where, leaks)


def test_raw_snapshot_temp_dir_never_outlives_the_runner(runs):
    """Header item 16: the raw snapshot lives only in a temp dir under TMPDIR, removed on every path."""
    for name, r in runs.items():
        assert os.listdir(r["tmpdir"]) == [], (name, os.listdir(r["tmpdir"]))


@pytest.mark.parametrize("name,rc", [("ids_ok", 0), ("ids_refused", 2)])
def test_snapshot_identifiers_redacted(runs, name, rc):
    """Accepted and refused runs: the checker judged the raw snapshot (accept: board_type/dram_status read;
    refuse: dram_status false), and no fake identifier value is in any file under the logs (snapshot,
    stderr copy, checker output with "what it received", events.log, program log) nor in the runner's
    stdout.  The stored snapshot is the original with exactly the eight fields replaced, same formatting."""
    r = runs[name]
    assert r["rc"] == rc, r["out"]
    _assert_no_fake_ids(r, name)
    ev = _events(r)
    assert "snapshot files stored with the identifier fields redacted" in ev
    assert "ttsmi.json: 8 field(s) redacted" in ev and "ttsmi.err: 1 field(s) redacted" in ev, ev
    stored = _read(os.path.join(r["logs"], f"t_{name}_ttsmi.json"))
    assert stored == json.dumps(_redacted(r["snapshot"]), indent=4) + "\n"
    err = _read(os.path.join(r["logs"], f"t_{name}_ttsmi.err"))
    assert err == 'warning from the stub: {"board_id": "REDACTED"}\n'
    chk = _read(os.path.join(r["logs"], f"t_{name}_ttsmi_check.txt"))
    if rc == 0:
        assert "tt-smi -s ok: board_type=p150a" in chk and "program exit rc=0" in ev
    else:
        assert chk.startswith("tt-smi -s check FAILED") and "dram_status is False" in chk
        assert '"Hostname": "REDACTED"' in chk and '"ASIC_ID_LOW": "REDACTED"' in chk     # what it received
        assert "board anomaly" in ev and "tt-smi -s check FAILED" in r["out"]
        assert not os.path.exists(os.path.join(r["logs"], f"t_{name}.log")), "the program must not start"
    assert not os.path.exists(r["lock"])


def test_redaction_failure_fails_closed(runs):
    """The redaction self-check fails (an identifier value that is an object): exit 2, the program does not
    start, no snapshot file reaches the logs, the temp dir is gone, the lock is released."""
    r = runs["redact_fail"]
    assert r["rc"] == 2, r["out"]
    ev = _events(r)
    assert "snapshot not stored: redaction failed" in ev and "not opening the board" in ev, ev
    assert "the input is JSON but the redacted text does not parse" in ev
    assert sorted(os.listdir(r["logs"])) == ["events.log"], os.listdir(r["logs"])
    assert os.listdir(r["tmpdir"]) == [] and not os.path.exists(r["lock"])
    _assert_no_fake_ids(r, "redact_fail")


def _has_home(path, home):
    with open(path, "rb") as f:
        return os.fsencode(home) in f.read()


def test_home_paths_replaced_after_a_normal_run(runs):
    """Header item 17, fake HOME with the logs dir inside it: after the run no file of this run in the logs dir
    names the home directory (the runner's notes, the program log and JSON, a file the program wrote under
    another name); an earlier run's file is left alone; the note about the step names no path."""
    r = runs["home_ok"]
    assert r["rc"] == 0, r["out"]
    home, logs = r["home"], r["logs"]
    files = sorted(os.listdir(logs))
    assert files == ["events.log", "extra_notes.txt", "old_run.log", "t_home_ok.json", "t_home_ok.log",
                     "t_home_ok_ttsmi.err", "t_home_ok_ttsmi.json", "t_home_ok_ttsmi_check.txt"], files
    for f in files:
        if f != "old_run.log":
            assert not _has_home(os.path.join(logs, f), home), f
    assert _read(os.path.join(logs, "old_run.log")) == f"earlier run: {home}/x\n"
    ev = _events(r)
    assert ev.rstrip("\n").endswith("home directory replaced by ~ in this run's files (port/device/redact_paths.py): "
                                    "4 of 7 file(s) rewritten"), ev[-300:]
    assert "(log ~/logs/t_home_ok.log)" in ev and "lock taken: owner=hosttest" in ev
    assert json.loads(_read(os.path.join(logs, "t_home_ok.json")))["golden"] == "~/golden/case.pt"
    assert "HOME_PATHS ~/data/input.pt" in _read(os.path.join(logs, "t_home_ok.log"))
    assert _read(os.path.join(logs, "extra_notes.txt")) == "wrote ~/out/x.json\n"
    assert home in r["out"]          # stdout lines printed before the step still show it (header item 17)
    assert not os.path.exists(r["lock"])


def test_home_path_redaction_failure_keeps_the_exit_code(runs):
    """The program left the logs dir read-only, so the redaction cannot write: the runner still exits with the
    program's rc 7, the failure is noted (without the home path), the files stay as they were."""
    r = runs["home_fail"]
    assert r["rc"] == 7, r["out"]
    ev = _events(r)
    warn = [ln for ln in ev.splitlines() if "WARNING: home-directory redaction of this run's files failed" in ln]
    assert len(warn) == 1 and "exit code unchanged" in warn[0] and "not rewritten" in warn[0], ev[-600:]
    assert r["home"] not in warn[0] and "WARNING: home-directory redaction" in r["out"]
    assert "program exit rc=7" in ev and "home directory replaced by ~" not in ev
    assert _has_home(os.path.join(r["logs"], "t_home_fail.log"), r["home"])
    assert not [f for f in os.listdir(r["logs"]) if f.endswith(".redact")]
    assert not os.path.exists(r["lock"])


def test_no_home_path_step_on_stalled_orphaned_or_busy_exits(runs):
    for name in ("stalled", "hup_stalled", "orphaned", "busy"):
        assert "home directory replaced by ~" not in _events(runs[name]), name
    for name in ("ok", "rc7", "sigterm", "hup_int", "nosetsid", "bad_snapshot", "redact_fail"):
        assert "home directory replaced by ~ in this run's files" in _events(runs[name]), name


@pytest.mark.parametrize("name", ["instant", "instant_stub"])
def test_program_that_exits_at_once_gets_no_session_warning(runs, name):
    """A program that is gone before its session could be read is not reported as "not its own session": no
    WARNING, the exit code passed through, the lock released.  With the stub python the program has always
    exited before the first poll, so the plain note is written; the real one may still be found as its own
    session leader (then neither line is written)."""
    r = runs[name]
    assert r["rc"] == 3, r["out"]
    ev = _events(r)
    assert "WARNING" not in ev and "not its own session" not in ev, ev
    assert "program exit rc=3" in ev and "program failed (rc=3)" in ev
    assert not os.path.exists(r["lock"])
    import re

    m = re.search(r"program pid (\d+) \((pid|group) (\d+)\), limit 60s", ev)
    assert m and m.group(3) == m.group(1), ev
    pid, target = m.group(1), m.group(2)
    note = f"program pid {pid} already exited before its session could be read"
    if name == "instant_stub":
        assert note in ev and target == "pid", ev
    else:
        assert (note in ev and target == "pid") or (note not in ev and target == "group"), ev


def test_driver_refuses_in_test_mode(runs):
    r = runs["driver"]
    assert r["rc"] == 2, r["out"]
    log = _read(os.path.join(r["logs"], "t_driver.log"))
    assert "refusing (rc 2, device not opened)" in log and "BOARD_TT_SMI" in log and "TTNN_IMPORTED False" in log
    assert "program exit rc=2" in _events(r) and not os.path.exists(r["lock"])


# ---------------------------------------------------------------------------- refusals before any lock

def _run(args, env_extra, cwd):
    env = _base_env()
    env.update(env_extra)
    p = subprocess.run(["bash", BOARD_RUN, *args], env=env, capture_output=True, text=True, timeout=60, cwd=cwd)
    return p.returncode, p.stdout + p.stderr


@pytest.mark.parametrize("case", ["tt_smi_only", "lock_file_only", "lock_file_is_real", "wait_override_only",
                                  "no_setsid_only"])
def test_test_overrides_refused_outside_test_mode(tmp_path, case):
    real_before = os.path.exists(REAL_LOCK)
    tmp_lock = str(tmp_path / "BOARD.lock")
    env = {"tt_smi_only": {"BOARD_TT_SMI": "/bin/true"},
           "lock_file_only": {"BOARD_LOCK_FILE": tmp_lock},
           "lock_file_is_real": {"BOARD_LOCK_FILE": REAL_LOCK, "BOARD_TT_SMI": "/bin/true"},
           "wait_override_only": {"BOARD_TEST_STOP_WAIT_S": "1"},
           "no_setsid_only": {"BOARD_TEST_NO_SETSID": "1"}}[case]
    rc, out = _run(["t_refuse", "10", "--logs", str(tmp_path / "logs"), "--", str(tmp_path / "no_such_program.py")],
                   env, str(tmp_path))
    assert rc == 64 and "refusing: the test-only overrides" in out, out
    assert os.path.exists(REAL_LOCK) == real_before and not os.path.exists(tmp_lock)
    assert not os.path.exists(tmp_path / "logs")


def test_usage_errors_exit_64(tmp_path):
    prog = tmp_path / "p.py"
    prog.write_text("print('hi')\n")
    stub = tmp_path / "stub"
    _write(str(stub), STUB_TT_SMI, 0o755)
    env = {"BOARD_LOCK_FILE": str(tmp_path / "BOARD.lock"), "BOARD_TT_SMI": str(stub)}
    logs = str(tmp_path / "logs")
    cases = [
        (["a/b", "10", "--logs", logs, "--", str(prog)], "bad <name>"),
        (["n", "ten", "--logs", logs, "--", str(prog)], "bad <limit_s>"),
        (["n", "10", "--", str(prog)], "--logs DIR is required"),
        (["n", "10", "--logs", logs, "--owner", "a b", "--", str(prog)], "bad --owner"),
        (["n", "10", "--logs", logs, "--", str(tmp_path / "missing.py")], "not found"),
        (["n", "10", "--logs", logs, "--bogus", "--", str(prog)], "usage:"),
    ]
    for args, msg in cases:
        rc, out = _run(args, env, str(tmp_path))
        assert rc == 64 and msg in out, (args, out)
    if shutil.which("script"):              # job control on (needs a pty): setsid could fork -> refused, no lock
        import shlex

        e = _base_env()
        e.update(env)
        inner = " ".join(shlex.quote(a) for a in ["bash", "-m", BOARD_RUN, "n_jc", "10", "--logs", logs, "--", str(prog)])
        p = subprocess.run(["script", "-qec", inner, "/dev/null"], env=e, capture_output=True, text=True, timeout=60,
                           cwd=str(tmp_path), stdin=subprocess.DEVNULL)
        assert p.returncode == 64 and "job control is on" in p.stdout + p.stderr, p.stdout + p.stderr
        assert not os.path.exists(tmp_path / "BOARD.lock")
    os.makedirs(logs)
    (tmp_path / "logs" / "n.log").write_text("earlier evidence\n")
    rc, out = _run(["n", "10", "--logs", logs, "--", str(prog)], env, str(tmp_path))
    assert rc == 64 and "never overwritten" in out, out
    assert (tmp_path / "logs" / "n.log").read_text() == "earlier evidence\n"
    assert not os.path.exists(tmp_path / "BOARD.lock")


def test_no_forbidden_commands_in_the_script():
    """No SIGKILL and no board reset anywhere executable in board_run.sh: comments and the text of
    double-quoted messages (``note "... no kill -9; reset (tt-smi -r 0) only with user approval"``) are
    removed first."""
    import re

    code = "\n".join(re.sub(r'(^|\s)#.*$', "", ln) for ln in _read(BOARD_RUN).splitlines())
    code = re.sub(r'"[^"\n]*"', '""', code)
    for bad in ("kill -9", "-KILL", "SIGKILL", "tt-smi -r", "-r 0", "--signal=KILL", "-s KILL", "-s 9", "kill -s"):
        assert bad not in code, bad
    assert "set -o noclobber" in code and "kill -INT" in code and "kill -TERM" in code
