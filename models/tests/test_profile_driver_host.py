"""Host tests of ``port/device/profile_driver.py`` (P-5 profile driver).  No device, no real ttnn, no tracy tooling.

The tracy child (``--child``) runs ``main()`` in this process on the shape fake ``fake_ttnn`` behind ``StandIn``
(``sys.modules["ttnn"]``; any trace API call is logged and raises), with a fake ``tracy`` module whose ``signpost``
logs, the profiler environment the stock ``python -m tracy -r --sync-host-device`` child has, a lock file the guard
accepts (pid = this process's parent), and a real stand-in capture tool: a plain child of this process that writes the
.tracy file and exits 0 on SIGINT.  The port class is ``HookedPort`` (``TtVggtOmega`` logging graph entries, reads,
frees and every call of FullStageClock's wrapped methods with its own nesting depth and an independently computed
kind).  ``SEQ`` is one run's ordered event log.  The launcher is run with ``os.execve`` and ``subprocess.Popen``
replaced by recorders (Popen still starts a harmless real process with the same keyword arguments).
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import signal
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

_R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_UPSTREAM = os.environ.get("OMEGA_UPSTREAM") or os.path.join(_R, "vggt-omega")
for _p in (_TESTS_DIR, _UPSTREAM, _R):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import torch  # noqa: E402

import fake_ttnn as fake  # noqa: E402
import test_omega_graph_dryrun as dry  # noqa: E402  (the shared random model)
from models.demos.vggt_omega.reference import golden_io as gio  # noqa: E402
from models.demos.vggt_omega.tt import omega_constants as K  # noqa: E402
from models.demos.vggt_omega.tt import omega_host  # noqa: E402
from models.demos.vggt_omega.tt import ttnn_vggt_omega as tvo  # noqa: E402

DRIVER = os.path.join(_R, "port", "device", "profile_driver.py")
USER_IMPL = os.path.join(_R, "port", "stage1", "user_impl.py")
TRACE_API = ("begin_trace_capture", "end_trace_capture", "execute_trace", "release_trace", "capture_trace",
             "replay_trace", "load_trace")
WRAPPED = ("_block", "_ln32", "_assemble", "_register_stage", "_camera_head", "_dense_head")
NAMED = {"_ln32": "final_ln", "_assemble": "assemble", "_register_stage": "register", "_camera_head": "camera",
         "_dense_head": "dense"}
SEQ = []


def _load_driver():
    spec = importlib.util.spec_from_file_location("profile_driver_under_test", DRIVER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pd = _load_driver()
REAL_PREREQS = pd.tracy_prereqs
REAL_FIND_SPEC = importlib.util.find_spec


def _user_sha():
    with open(USER_IMPL, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


# ---------------------------------------------------------------------------- stand-ins

class _Device(fake.FakeDevice):
    def compute_with_storage_grid_size(self):
        return SimpleNamespace(x=13, y=10)


class StandIn:
    """``sys.modules["ttnn"]``: fake_ttnn plus CONFIG, open/close/sync logging; every trace API logs and raises."""

    def __init__(self, event=None):
        self.CONFIG = type("Config", (), {})()
        self.opened, self.closed, self.open_kw = [], [], []
        self.event = event

    def __getattr__(self, name):
        if name in TRACE_API:
            def refused(*a, **k):
                SEQ.append(("TRACE_API", name))
                raise AssertionError(f"trace API {name} called")
            return refused
        return getattr(fake, name)

    def open_device(self, **kw):
        SEQ.append(("open",))
        dev = _Device()
        self.opened.append(dev)
        self.open_kw.append(kw)
        return dev

    def close_device(self, dev):
        SEQ.append(("close", signal.getsignal(signal.SIGINT) == signal.SIG_IGN))
        self.closed.append(dev)

    def synchronize_device(self, dev):
        SEQ.append(("sync",))


def _kind(port, name, args, kw):
    if name != "_block":
        return NAMED[name]
    p = args[1] if len(args) > 1 else kw.get("p")
    for attr, kind in (("dino_blocks", "backbone"), ("frame_blocks", "frame"), ("inter_blocks", "global")):
        if any(p is q for q in getattr(port, attr, ())):
            return kind
    return "other_block"


_BASE = tvo.TtVggtOmega          # the real class (tvo.TtVggtOmega is replaced by HookedPort inside the tests)


class HookedPort(_BASE):
    """Logs graph entries / ends, reads, the frees of ``profiled_run`` and every wrapped-method call (own depth, own
    kind).  ``perturb`` = forward index whose reads differ (pose_raw + 1)."""

    perturb = None
    sigint_at = None       # forward index whose _graph raises SIGINT at entry
    current = None

    def __init__(self, *args, **kw):
        type(self).current = self
        self._n_graph, self._mdepth = -1, 0
        super().__init__(*args, **kw)

    def _graph(self, x_in, S):
        self._n_graph += 1
        SEQ.append(("graph", self._n_graph))
        if type(self).sigint_at == self._n_graph:
            signal.raise_signal(signal.SIGINT)
        outs = super()._graph(x_in, S)
        SEQ.append(("graph_end",))
        return outs

    def _read(self, outs):
        SEQ.append(("read",))
        got = super()._read(outs)
        if type(self).perturb == self._n_graph:
            got["pose_raw"] = got["pose_raw"] + 1.0
        return got

    def _free(self, *ts):
        if sys._getframe(1).f_code.co_name == "profiled_run":
            SEQ.append(("free",))
        return super()._free(*ts)


def _logged(name):
    def method(self, *args, **kw):
        SEQ.append(("m", name, _kind(self, name, args, kw), self._mdepth))
        self._mdepth += 1
        try:
            return getattr(_BASE, name)(self, *args, **kw)
        finally:
            self._mdepth -= 1
    return method


for _n in WRAPPED:
    setattr(HookedPort, _n, _logged(_n))


class _Clock:
    """``pd.time``: perf_counter reads of ``profiled_run`` go to SEQ; the rest is the real time module."""

    def __getattr__(self, name):
        return getattr(time, name)

    def perf_counter(self):
        if sys._getframe(1).f_code.co_name == "profiled_run":
            SEQ.append(("t",))
        return time.perf_counter()


CAPTURE_SRC = (
    "import signal, sys, time\n"
    "path = sys.argv[1]\n"
    "def h(*a):\n"
    "    open(path, 'wb').write(b'tracy')\n"
    "    sys.exit(0)\n"
    "signal.signal(signal.SIGINT, h)\n"
    "print('ready', flush=True)\n"
    "while True:\n"
    "    time.sleep(0.05)\n")


def _start_capture(tracy_file):
    """A stand-in capture tool: a PLAIN child of this process (same group and session)."""
    p = subprocess.Popen([sys.executable, "-c", CAPTURE_SRC, tracy_file], stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "ready"
    return p


@pytest.fixture
def env(monkeypatch, tmp_path):
    ppid = os.getppid()
    lock = tmp_path / "BOARD.lock"
    lock.write_text(f"owner=hosttest pid={ppid} start=2026-12-08T23:00:00+09:00 cmd=port/device/profile_driver.py\n")
    monkeypatch.setattr(pd.gd, "LOCK", str(lock))
    monkeypatch.setattr(pd.gd, "gpu_compute_apps", lambda: ([], None))
    monkeypatch.setattr(pd.gd, "allow_ptrace", lambda: None)
    monkeypatch.setattr(pd, "time", _Clock())
    for k in [k for k in os.environ if k.startswith("VGGT_FUSED_") or k in pd.gd.REFUSED_ENV
              or k in pd.td.REFUSED_ENV or k in pd.PROFILER_ENV or k in pd.FOREIGN_ENV]:
        monkeypatch.delenv(k)
    logs = tmp_path / "logs"
    tracy_dir = logs / "tracy"
    (tracy_dir / ".logs").mkdir(parents=True)
    monkeypatch.setenv("BOARD_LOCK_PID", str(ppid))
    monkeypatch.setenv("BOARD_LOGS", str(logs))
    monkeypatch.setenv("BOARD_RUN_NAME", "p5test")
    for k, v in pd.expected_child_env(str(tracy_dir), 12000, "8123").items():
        monkeypatch.setenv(k, v)
    case = tmp_path / "fp32.pt"
    case.write_bytes(b"")
    ckpt = tmp_path / "ckpt.pt"
    ckpt.write_bytes(b"")

    def load_case(kind, S, precision="fp32", keys=None, mmap=True):
        assert (kind, keys) == ("synthetic", ("images",))
        n = 3 * K.IMG_H * K.IMG_W
        img = (torch.arange(S * n, dtype=torch.float32) % 997 / 997.0).reshape(1, S, 3, K.IMG_H, K.IMG_W)
        return {"images": img}

    monkeypatch.setattr(gio, "case_path", lambda kind, S, precision="fp32": str(case))
    monkeypatch.setattr(gio, "load_case", load_case)
    model = dry._model()
    monkeypatch.setattr(omega_host, "ckpt_path", lambda: str(ckpt))
    monkeypatch.setattr(omega_host, "load_model", lambda *a, **k: model)
    monkeypatch.setattr(tvo, "TtVggtOmega", HookedPort)
    monkeypatch.setitem(sys.modules, "tracy", SimpleNamespace(signpost=lambda h, m=None: SEQ.append(("sp", h))))
    HookedPort.perturb = HookedPort.sigint_at = None
    SEQ.clear()
    fake.Stats.reset()
    saved = signal.getsignal(signal.SIGINT)
    signal.signal(signal.SIGINT, signal.default_int_handler)     # as board_run.sh starts the program
    cap = _start_capture(str(tracy_dir / ".logs" / pd.TRACY_FILE))
    yield SimpleNamespace(tmp=tmp_path, logs=logs, tracy=tracy_dir, cap=cap, out=tmp_path / "r.json")
    signal.signal(signal.SIGINT, saved)
    if cap.poll() is None:
        cap.send_signal(signal.SIGINT)
        cap.wait(timeout=30)
    cap.stdout.close()
    HookedPort.perturb = HookedPort.sigint_at = None
    SEQ.clear()
    fake.Stats.reset()


def _child(e, monkeypatch, stand_in, *extra, capture_pid=None):
    monkeypatch.setitem(sys.modules, "ttnn", stand_in)
    argv = ["--child", "--capture-pid", str(e.cap.pid if capture_pid is None else capture_pid), "--tracy-port", "8123",
            "--S", "1", "--impl-sha256", _user_sha()[:16], "--flush-wait", "0", "--capture-wait", "20",
            "--out", str(e.out), *extra]
    rc = pd.main(argv)
    assert signal.getsignal(signal.SIGINT) == signal.SIG_IGN      # the clean-up ignores SIGINT
    return rc, (json.loads(e.out.read_text()) if e.out.exists() else None)


def _forward_segments():
    """[(i, kind, events between its BEGIN and END signposts)] from SEQ."""
    segs, cur = [], None
    for ev in SEQ:
        if ev[0] == "sp" and ev[1].startswith("P5_FWD_BEGIN_"):
            _, _, _, i, kind = ev[1].split("_")
            cur = (int(i), kind, [])
        elif ev[0] == "sp" and ev[1].startswith("P5_FWD_END_"):
            assert cur is not None and ev[1] == f"P5_FWD_END_{cur[0]}_{cur[1]}"
            segs.append(cur)
            cur = None
        elif cur is not None:
            cur[2].append(ev)
    assert cur is None
    return segs


# ---------------------------------------------------------------------------- the tracy child

def test_child_plan_window_signposts_and_json(env, monkeypatch):
    t = StandIn()
    rc, r = _child(env, monkeypatch, t, "--plain", "2", "--marked", "1")
    assert rc == 0, r.get("error") or r.get("refused")
    assert not [e for e in SEQ if e[0] == "TRACE_API"] and not fake.Stats.trace_ops and not fake.Stats.capturing
    # plan: warm, plain, plain, marked; every forward bracketed by its own BEGIN / END signposts
    segs = _forward_segments()
    assert [(i, k) for i, k, _ in segs] == [(0, "warm"), (1, "plain"), (2, "plain"), (3, "marked")]
    sp_fwd = [e[1] for e in SEQ if e[0] == "sp" and e[1].startswith("P5_FWD_")]
    assert sp_fwd == [f"P5_FWD_{b}_{i}_{k}" for i, k in pd.forward_plan(2, 1) for b in ("BEGIN", "END")]
    # the P-4 eager window inside the signposts: sync, t0, _graph, t_ret, sync, t1 -- nothing else of the driver
    for i, kind, ev in segs:
        top = [e for e in ev if e[0] in ("sync", "t", "graph", "graph_end", "read", "free", "sp")
               and not (e[0] == "sp" and e[1].startswith("P5_STAGE_"))]
        assert top == [("sync",), ("t",), ("graph", i), ("graph_end",), ("t",), ("sync",), ("t",)], (i, top)
    # read and free after the END signpost, before the next BEGIN
    ends = [n for n, e in enumerate(SEQ) if e[0] == "sp" and e[1].startswith("P5_FWD_END_")]
    for n in ends:
        nxt = next((m for m in range(n + 1, len(SEQ)) if SEQ[m][0] == "sp" and SEQ[m][1].startswith("P5_FWD_BEGIN")),
                   len(SEQ))
        between = [e[0] for e in SEQ[n + 1:nxt]]
        assert "read" in between and "free" in between and between.index("read") < between.index("free")
        assert "graph" not in between
    # stage signposts only in the marked forward
    for i, kind, ev in segs:
        has = any(e[0] == "sp" and e[1].startswith("P5_STAGE_") for e in ev)
        assert has == (kind == "marked"), (i, kind)
    # device: opened once with e2e_driver's sizes, closed once (SIGINT ignored), then the capture tool stopped
    assert t.open_kw == [{"device_id": 0, "l1_small_size": pd.e2e.EXPECTED_L1_SMALL,
                          "trace_region_size": pd.e2e.EXPECTED_TRACE_REGION}]
    assert len(t.closed) == 1 and ("close", True) in SEQ
    assert env.cap.poll() == 0 and (env.tracy / ".logs" / pd.TRACY_FILE).read_bytes() == b"tracy"
    # JSON
    for key in ("schema", "argv", "exec_argv", "start", "end", "exit_code", "interrupted", "all_ok", "git", "S",
                "kind", "plan", "support_count", "sha256", "host", "process", "forwards", "first_call_s",
                "phases_s", "profiler_env", "tracy", "stage1", "golden", "device", "parts", "knobs",
                "repeat_identical", "python_profile_hook"):
        assert key in r, key
    assert r["schema"] == "p5-profile/1" and r["exit_code"] == 0 and r["all_ok"] is True and r["interrupted"] is False
    assert r["S"] == 1 and r["support_count"] == 12000 and r["support_count_source"] == "default"
    assert not [n for n in pd.e2e.SHADOWED if n in vars(HookedPort.current)]     # every wrapper removed
    assert r["knobs"] == pd.e2e.EXPECTED_KNOBS and r["parts"] == list(tvo.PARTS)
    assert set(r["sha256"]) == {"profile_driver", "e2e_driver", "port_class", "stage1_impl"}
    assert r["sha256"]["stage1_impl"] == _user_sha() == r["stage1"]["sha256"]
    assert r["device"] == {"arch": "blackhole", "grid": [13, 10], "l1_small_size": pd.e2e.EXPECTED_L1_SMALL,
                           "trace_region_size": pd.e2e.EXPECTED_TRACE_REGION}
    assert set(r["profiler_env"]) == set(pd.PROFILER_ENV)
    assert r["tracy"]["dir"] == os.path.relpath(str(env.tracy), _R)
    assert r["tracy"]["capture"]["rc"] == 0 and r["tracy"]["capture"]["sigint_sent"] is True
    assert r["tracy"]["capture"]["left_alive"] is False and r["tracy"]["tracy_file_bytes"] == 5
    assert [f["kind"] for f in r["forwards"]] == ["warm", "plain", "plain", "marked"]
    for f in r["forwards"]:
        assert set(f) >= {"i", "kind", "eager_ms", "dispatch_ms", "loadavg", "identical_to_first_plain"}
        assert f["eager_ms"] >= f["dispatch_ms"] >= 0
    assert [f["identical_to_first_plain"] for f in r["forwards"]] == [None, None, True, True]
    assert r["first_call_s"] == round(r["forwards"][0]["eager_ms"] / 1e3, 3)
    assert {"golden_load", "model_load", "open_device", "upload_weights", "forwards", "close_device",
            "capture_stop"} <= set(r["phases_s"])
    assert "stage_signposts" in r["forwards"][3] and "stage_signposts" not in r["forwards"][1]


def test_marked_stage_signposts_equal_fullstageclock_and_never_nest(env, monkeypatch):
    rc, r = _child(env, monkeypatch, StandIn(), "--plain", "1", "--marked", "1")
    assert rc == 0
    (_, kind, ev), = [s for s in _forward_segments() if s[1] == "marked"]
    stage = [e for e in ev if e[0] == "sp"]
    calls = [e for e in ev if e[0] == "m"]
    top = [e for e in calls if e[3] == 0]
    expected = [s for e in top for s in (("sp", f"P5_STAGE_BEGIN_{e[2]}"), ("sp", f"P5_STAGE_END_{e[2]}"))]
    assert stage == expected
    assert {e[2] for e in top} >= {"backbone", "final_ln", "assemble", "frame", "register", "camera", "dense"}
    # never nested: BEGIN / END alternate, every top-level call between its own pair, nested calls inside it
    depth = 0
    for e in ev:
        if e[0] == "sp":
            depth += 1 if "_BEGIN_" in e[1] else -1
            assert depth in (0, 1)
        elif e[0] == "m":
            assert depth == 1, e          # every wrapped-method call (top-level or nested) inside one stage pair
    assert r["forwards"][-1]["stage_signposts"] == {k: sum(1 for e in top if e[2] == k) for k in {e[2] for e in top}}
    # the same wrapped names and classification as FullStageClock, inherited (not copied)
    assert pd.SignpostClock.WRAPPED is pd.e2e.FullStageClock.WRAPPED and pd.SignpostClock.NAMED is \
        pd.e2e.FullStageClock.NAMED
    assert pd.SignpostClock.install is pd.e2e.FullStageClock.install
    assert set(pd.e2e.FullStageClock.WRAPPED["full"]) == set(WRAPPED)
    # no synchronize_device between the stage signposts (the wrapper never syncs): only the window's two syncs
    assert [e for e in ev if e[0] == "sync"] == [("sync",), ("sync",)]
    assert not [n for n in pd.e2e.SHADOWED if n in vars(HookedPort.current)]     # the wrappers were removed


def test_forward_not_identical_is_a_failed_check(env, monkeypatch):
    HookedPort.perturb = 2
    rc, r = _child(env, monkeypatch, StandIn(), "--plain", "2", "--marked", "1")
    assert rc == 1 and r["exit_code"] == 1 and r["all_ok"] is False
    assert [f["identical_to_first_plain"] for f in r["forwards"]] == [None, None, False, True]
    assert r["repeat_identical"] is False


def test_sigint_in_a_forward_closes_device_then_capture(env, monkeypatch):
    HookedPort.sigint_at = 1
    t = StandIn()
    rc, r = _child(env, monkeypatch, t)
    assert rc == 130 and r["interrupted"] is True and r["exit_code"] == 130
    assert len(t.closed) == 1 and env.cap.poll() == 0
    assert r["tracy"]["capture"]["left_alive"] is False
    assert not [e for e in SEQ if e[0] == "TRACE_API"]


@pytest.mark.parametrize("case", ["lock_pid", "env_missing", "env_foreign", "sha", "golden", "knobs", "not_child"])
def test_child_refusals_before_the_device(env, monkeypatch, case):
    capture_pid = None
    if case == "lock_pid":
        monkeypatch.setenv("BOARD_LOCK_PID", str(os.getppid() + 100000))
    elif case == "env_missing":
        monkeypatch.delenv("TT_METAL_PROFILER_TRACE_TRACKING")
    elif case == "env_foreign":
        monkeypatch.setenv("TT_METAL_PROFILER_MID_RUN_DUMP", "1")
    elif case == "golden":
        monkeypatch.setattr(gio, "case_path", lambda kind, S, precision="fp32": str(env.tmp / "absent.pt"))
    elif case == "knobs":
        monkeypatch.setattr(pd.e2e, "EXPECTED_KNOBS", {**pd.e2e.EXPECTED_KNOBS, "attn": "other"})
    elif case == "not_child":
        capture_pid = os.getpid()
    t = StandIn()
    argv_sha = "0" * 16 if case == "sha" else None
    monkeypatch.setitem(sys.modules, "ttnn", t)
    argv = ["--child", "--capture-pid", str(env.cap.pid if capture_pid is None else capture_pid), "--tracy-port",
            "8123", "--S", "1", "--impl-sha256", argv_sha or _user_sha()[:16], "--flush-wait", "0",
            "--capture-wait", "20", "--out", str(env.out)]
    rc = pd.main(argv)
    assert rc == 2
    assert t.opened == [] and not [e for e in SEQ if e[0] in ("open", "graph", "TRACE_API")]
    r = json.loads(env.out.read_text())
    assert r["exit_code"] == 2 and r["refused"]
    if case != "not_child":
        assert env.cap.poll() == 0 and r["tracy"]["capture"]["sigint_sent"] is True   # the capture tool was stopped
    else:     # this process's own pid: refused as not a child, and never signalled
        assert "not a child" in r["refused"] and r["tracy"]["capture"]["skipped"]
        assert r["tracy"]["capture"]["sigint_sent"] is False and r["tracy"]["capture"]["sigterm_sent"] is False


# ---------------------------------------------------------------------------- the launcher

class _Exec(Exception):
    pass


@pytest.fixture
def launcher(monkeypatch, tmp_path):
    ppid = os.getppid()
    lock = tmp_path / "BOARD.lock"
    lock.write_text(f"owner=hosttest pid={ppid} start=2026-12-08T23:00:00+09:00 cmd=port/device/profile_driver.py\n")
    monkeypatch.setattr(pd.gd, "LOCK", str(lock))
    monkeypatch.setattr(pd.gd, "gpu_compute_apps", lambda: ([], None))
    for k in [k for k in os.environ if k.startswith("VGGT_FUSED_") or k in pd.gd.REFUSED_ENV
              or k in pd.td.REFUSED_ENV or k in pd.PROFILER_ENV or k in pd.FOREIGN_ENV]:
        monkeypatch.delenv(k)
    logs = tmp_path / "logs"
    logs.mkdir()
    monkeypatch.setenv("BOARD_LOCK_PID", str(ppid))
    monkeypatch.setenv("BOARD_LOGS", str(logs))
    monkeypatch.setenv("BOARD_RUN_NAME", "p5launch")
    monkeypatch.setenv("TT_METAL_HOME", str(tmp_path / "metal"))
    monkeypatch.setattr(pd, "tracy_prereqs", lambda environ, d, fresh=True: [])
    host = []
    monkeypatch.setattr(pd, "host_refusals", lambda args, report: host.append(args.S) or (None, None))
    monkeypatch.setattr(pd, "free_port", lambda: "8123")
    rec = SimpleNamespace(popen=[], execve=[], procs=[], host=host, logs=logs)
    real_popen = subprocess.Popen

    def popen(cmd, **kw):
        rec.popen.append((list(cmd), dict(kw)))
        p = real_popen([sys.executable, "-c", "import time; time.sleep(60)"], **kw)
        rec.procs.append(p)
        return p

    def execve(path, argv, environ):
        rec.execve.append((path, list(argv), dict(environ)))
        raise _Exec()

    monkeypatch.setattr(pd.subprocess, "Popen", popen)
    monkeypatch.setattr(pd.os, "execve", execve)
    yield rec
    for p in rec.procs:
        if p.poll() is None:
            p.terminate()
            p.wait(timeout=30)


def test_launcher_capture_plain_child_then_exec_stock_child(launcher):
    with pytest.raises(_Exec):
        pd.main(["--S", "4", "--impl-sha256", "848c7e9a78d79fbd"])
    assert launcher.host == [4]
    (cmd, kw), = launcher.popen
    tracy_dir = str(launcher.logs / "tracy")
    # the capture tool: run_report_setup's command, a plain child (no new session / group, no preexec)
    assert cmd[:4] == [cmd[0], "--pdeathsig", "TERM", "--"] and os.path.basename(cmd[0]) == "setpriv"
    assert cmd[4].endswith(os.path.join("build", "tools", "profiler", "bin", "tracy-capture"))
    assert cmd[5:] == ["-o", os.path.join(tracy_dir, ".logs", pd.TRACY_FILE), "-f", "-p", "8123"]
    assert not {"start_new_session", "preexec_fn", "process_group", "shell"} & set(kw)
    p = launcher.procs[0]
    assert (os.getpgid(p.pid), os.getsid(p.pid)) == (os.getpgid(0), os.getsid(0))
    assert os.path.isdir(os.path.join(tracy_dir, ".logs"))
    # exec: the stock child of `python -m tracy -r --sync-host-device -o DIR -n NAME script ...`
    (path, argv, environ), = launcher.execve
    assert path == sys.executable
    assert argv[:11] == [sys.executable, "-m", "tracy", "--no-capture-tool", "-r", "--sync-host-device", "-o",
                         tracy_dir, "-n", "p5launch", pd.THIS]
    tail = argv[11:]
    assert tail[:5] == ["--child", "--capture-pid", str(p.pid), "--tracy-port", "8123"]
    assert tail[tail.index("--S") + 1] == "4" and tail[tail.index("--support-count") + 1] == "20000"
    assert tail[tail.index("--plain") + 1] == "2" and tail[tail.index("--marked") + 1] == "1"
    assert {k: environ.get(k) for k in pd.PARENT_ENV} == pd.parent_env(tracy_dir, 20000, "8123")
    assert not [k for k in pd.CHILD_ENV + pd.FOREIGN_ENV if k in environ]
    child = pd.parse_args(tail)
    assert child.child and child.S == 4 and child.capture_pid == p.pid and child.support_count == 20000


@pytest.mark.parametrize("case", ["preset_profiler", "lock_pid", "tracy_dir_exists", "host_refusal"])
def test_launcher_refusals_before_capture(launcher, monkeypatch, case):
    if case == "preset_profiler":
        monkeypatch.setenv("TT_METAL_DEVICE_PROFILER", "1")
    elif case == "lock_pid":
        monkeypatch.setenv("BOARD_LOCK_PID", str(os.getppid() + 100000))
    elif case == "tracy_dir_exists":
        monkeypatch.setattr(pd, "tracy_prereqs", lambda environ, d, fresh=True: ["exists"] if os.path.isdir(d) else [])
        (launcher.logs / "tracy").mkdir()
    elif case == "host_refusal":
        def refuse(args, report):
            raise pd.gd.Refusal("stage-1 sha256 mismatch")
        monkeypatch.setattr(pd, "host_refusals", refuse)
    rc = pd.main(["--S", "1", "--impl-sha256", "848c7e9a78d79fbd"])
    assert rc == 2 and launcher.popen == [] and launcher.execve == []


def test_tracy_prereqs_refuse_a_folder_inside_metal_home(tmp_path, monkeypatch):
    home = tmp_path / "metal"
    (home / "build" / "profiler" / "build_wasm" / "traces").mkdir(parents=True)
    probs = pd.tracy_prereqs({"TT_METAL_HOME": str(home)}, str(home / "generated" / "x"))
    assert any("inside TT_METAL_HOME" in p for p in probs)
    probs = pd.tracy_prereqs({}, str(tmp_path / "run" / "tracy"))
    assert probs and "TT_METAL_HOME" in probs[0]


def test_capture_stop_never_sigkill(monkeypatch):
    sent = []
    p = subprocess.Popen([sys.executable, "-c", "import signal, time\nsignal.signal(signal.SIGINT, signal.SIG_IGN)\n"
                          "print('ready', flush=True)\ntime.sleep(60)"], stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "ready"
    real_kill = os.kill
    monkeypatch.setattr(pd.os, "kill", lambda pid, sig: (sent.append(sig), real_kill(pid, sig))[1])
    rec = pd.Capture(p.pid).stop(0.0, 1.0, lambda m: None, term_wait_s=20)
    p.stdout.close()
    assert sent == [signal.SIGINT, signal.SIGTERM] and rec["left_alive"] is False and rec["rc"] == -signal.SIGTERM


@pytest.mark.parametrize("case", ["gone", "alive_exits_on_sigint", "alive_eperm_stays"])
def test_capture_not_waitable(monkeypatch, case):
    """A capture pid that is not this process's child: gone only on ESRCH from kill(pid, 0); alive (also EPERM) ->
    flush wait, SIGINT, bounded wait, SIGTERM, bounded wait, liveness by kill(pid, 0); never SIGKILL."""
    pid = 4242424                     # os.waitpid / os.kill are replaced: nothing is signalled for real
    st = {"alive": case != "gone", "sent": []}

    def waitpid(p, flags):
        raise ChildProcessError(10, "No child processes")

    def kill(p, sig):
        assert p == pid
        if sig != 0:
            st["sent"].append(sig)
        if sig == 0 and not st["alive"]:
            raise ProcessLookupError(3, "No such process")
        if case == "alive_eperm_stays":
            raise PermissionError(1, "Operation not permitted")
        if case == "alive_exits_on_sigint" and sig == signal.SIGINT:
            st["alive"] = False

    monkeypatch.setattr(pd.os, "waitpid", waitpid)
    monkeypatch.setattr(pd.os, "kill", kill)
    cap = pd.Capture(pid)
    assert cap.poll() == (None if st["alive"] else "gone (not a child)") and cap.waitable is False
    rec = cap.stop(0.0, 0.6, lambda m: None, term_wait_s=0.6)
    assert signal.SIGKILL not in st["sent"]
    if case == "gone":
        assert st["sent"] == [] and rec["alive_before_stop"] is False and rec["left_alive"] is False
        assert rec["rc"] == "gone (not a child)" and rec["flush_wait_s"] is None
    elif case == "alive_exits_on_sigint":
        assert st["sent"] == [signal.SIGINT] and rec["flush_wait_s"] == 0.0 and rec["sigint_sent"] is True
        assert rec["left_alive"] is False and rec["rc"] == "gone (not a child)"
    else:
        assert st["sent"] == [signal.SIGINT, signal.SIGTERM] and rec["left_alive"] is True and rec["rc"] is None
        assert rec["signal_errors"] == ["SIGINT: PermissionError", "SIGTERM: PermissionError"]


def _fake_metal(home):
    (home / "build" / "profiler" / "build_wasm" / "traces").mkdir(parents=True)
    b = home / "build" / "tools" / "profiler" / "bin"
    b.mkdir(parents=True)
    for n in ("tracy-capture", "tracy-csvexport"):
        (b / n).write_text("#!/bin/sh\n")
        (b / n).chmod(0o755)
    (home / "tools" / "tracy").mkdir(parents=True)
    (home / "tools" / "tracy" / "__init__.py").write_text("")


def test_launcher_refuses_missing_tracy_child_modules(launcher, monkeypatch, tmp_path, capsys):
    assert set(pd.TRACY_CHILD_MODULES) >= {"seaborn", "websockets", "click", "pandas", "yaml", "numpy", "loguru"}
    home = tmp_path / "metal"
    _fake_metal(home)
    pkg = str(home / "tools" / "tracy" / "__init__.py")

    def find_spec(name, *a, **k):
        if name == "tracy":
            return SimpleNamespace(origin=pkg)
        if name in ("seaborn", "websockets"):
            return None
        return REAL_FIND_SPEC(name, *a, **k)

    monkeypatch.setattr(pd, "tracy_prereqs", REAL_PREREQS)
    monkeypatch.setattr(pd.importlib.util, "find_spec", find_spec)
    probs = pd.tracy_prereqs({"TT_METAL_HOME": str(home)}, str(tmp_path / "x" / "tracy"))
    assert probs == ["python modules the tracy child imports are missing: ['seaborn', 'websockets']"], probs
    rc = pd.main(["--S", "1", "--impl-sha256", "848c7e9a78d79fbd"])
    assert rc == 2 and launcher.popen == [] and launcher.execve == [] and launcher.host == []
    assert "['seaborn', 'websockets']" in capsys.readouterr().out
    monkeypatch.setattr(pd.importlib.util, "find_spec",
                        lambda name, *a, **k: SimpleNamespace(origin=pkg) if name == "tracy" else REAL_FIND_SPEC(name))
    assert REAL_PREREQS({"TT_METAL_HOME": str(home)}, str(tmp_path / "x" / "tracy")) == []   # all present here


# ---------------------------------------------------------------------------- --post

def _post_run(tmp_path, monkeypatch, run_log_text, make_csv=True):
    run = tmp_path / "run"
    (run / "tracy" / ".logs").mkdir(parents=True)
    (run / "tracy" / ".logs" / pd.TRACY_FILE).write_bytes(b"x")
    (run / "p5run.log").write_text(run_log_text)
    monkeypatch.setattr(pd, "tracy_prereqs", lambda environ, d, fresh=True: [])
    calls = []

    def run_(cmd, cwd=None, env=None, **kw):
        calls.append((cmd, cwd, env))
        if make_csv:
            d = run / "tracy" / "reports" / "2026_12_08_23_00_00"
            d.mkdir(parents=True)
            rows = ["OP CODE,OP TYPE,DEVICE KERNEL DURATION [ns]", "P5_FWD_BEGIN_0_warm,signpost,",
                    "Matmul,tt_dnn_device,100", "P5_FWD_END_0_warm,signpost,"]
            (d / "ops_perf_results_2026_12_08_23_00_00.csv").write_text("\n".join(rows) + "\n")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(pd.subprocess, "run", run_)
    return run, calls


def test_post_counts_rows_and_signposts(tmp_path, monkeypatch, capsys):
    run, calls = _post_run(tmp_path, monkeypatch, "fine\n")
    rc = pd.main(["--post", str(run)])
    out = capsys.readouterr().out
    assert rc == 0, out
    (cmd, cwd, env), = calls
    assert cmd == [sys.executable, "-m", "tracy", "--process-logs-only", "-o", str(run / "tracy")]
    assert cwd == str(run / "tracy") and env["TT_METAL_PROFILER_DIR"] == str(run / "tracy")
    assert "rows: 3  signpost rows: 2" in out and "last forward signpost: P5_FWD_END_0_warm" in out
    assert "markers dropped / buffers full: False" in out


def test_post_fails_on_dropped_markers_or_no_csv(tmp_path, monkeypatch, capsys):
    run, _ = _post_run(tmp_path, monkeypatch, "Profiler DRAM buffers were full, markers were dropped! device 0\n")
    assert pd.main(["--post", str(run)]) == 1
    assert "markers dropped / buffers full: True" in capsys.readouterr().out
    run2, _ = _post_run(tmp_path / "b", monkeypatch, "fine\n", make_csv=False)
    assert pd.main(["--post", str(run2)]) == 1


# ---------------------------------------------------------------------------- source contract

def _calls(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            yield node


def test_source_contract_no_new_session_no_sigkill_no_trace():
    with open(DRIVER) as f:
        src = f.read()
    tree = ast.parse(src)
    names = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | \
        {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    assert not names & {"setsid", "setpgid", "setpgrp", "killpg", "SIGKILL", "warm", "_capture", "_eager_warm",
                        "execute_trace", "begin_trace_capture", "end_trace_capture", "capture_trace"}
    kws = {k.arg for c in _calls(tree) for k in c.keywords}
    assert not kws & {"start_new_session", "preexec_fn", "process_group", "shell"}
    for c in _calls(tree):
        f = c.func
        if isinstance(f, ast.Attribute) and f.attr == "kill":     # liveness probe (0), SIGINT, SIGTERM only
            sig = c.args[1]
            assert (isinstance(sig, ast.Attribute) and sig.attr in ("SIGINT", "SIGTERM")) or \
                (isinstance(sig, ast.Constant) and sig.value == 0)
        if isinstance(f, ast.Name) and f.id == "port":
            raise AssertionError("port(...) call (the traced path) in the driver")
    assert "kill -9" not in src and os.path.expanduser("~") not in src
