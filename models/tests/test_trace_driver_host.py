"""Host tests of ``port/device/trace_driver.py`` (P-2 item 3 trace driver).  No device: the real ttnn is never
imported here (an import hook in the subprocess of the refusal cases makes any ``import ttnn`` fail).

``main()`` runs in this process on the shape fake ``fake_ttnn`` behind ``TtnnStandIn``, installed as
``sys.modules["ttnn"]`` for one test: ``CONFIG``, open/close bookkeeping, a log of the trace calls (with the launch
and device-buffer counts at every call), ``numeric_ttnn``'s static ``get_memory_view`` / ``BufferType``, data for the
persistent inputs (what ``from_torch`` / ``to_device`` / ``copy_host_to_device_tensor`` put there is what ``to_torch``
reads back), the four aggregator outputs told apart by a per-cache value, and one injected SIGINT, error or data
change.  The port class main() builds is ``HookedPort`` (``TtVggtOmega`` plus a SIGINT hook in ``_block``, the cache
tags and an event log).  ``SEQ`` is one run's ordered event log: the stand-in's device calls, the port's graph entries,
``release`` and eager frees, and the driver's window clock reads (``_Clock``).  Fixture ``driver_env``: the lock guard
reads a lock in a temporary directory (``td.gd.LOCK``, ``BOARD_LOCK_PID`` = our parent), the GPU check and prctl are
stubbed, the golden is ``_golden_tensor`` (row-, key-, kind- and S-dependent values of the right shapes;
``golden_io.case_path`` / ``load_case`` patched, ``targets.json`` in a temporary ``GOLDEN_ROOT``), the checkpoint is
the dry run's random model, ``metrics.pcc`` / ``pcc64`` return a fixed value.  The stage-1 module is the user's
``port/stage1/user_impl.py``, its sha256 prefix checked as on the board.

What is checked: refusals before ``import ttnn``; a clean run per graph (rc 0, one begin / end / release per S, only
``execute_trace`` launches and no new device buffer between end and release, the timing windows of design 3.5, the
clean-up order SIG_IGN -> ``port.release()`` -> ``close_device``, the JSON fields and its rewrite after every replay
round); the watchdog's SIGINT at every point (rc 130, the device closed once after the release, every begun trace ended
and released once, no capture open); every judging check (pcc, repeat_identical, input_intact, replay_identical,
trace_input_intact) and an ``end_trace_capture`` error stop the remaining S; every ``gd.compare`` pairs an output with its
own golden key in port order (``patch_first``, where the order matters) and the loader equals golden_driver's; the
driver's source contract (AST).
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
import numeric_ttnn as nt  # noqa: E402
import test_omega_graph_dryrun as dry  # noqa: E402  (the shared random model)
from models.demos.vggt_omega import metrics  # noqa: E402
from models.demos.vggt_omega.reference import golden_io as gio  # noqa: E402
from models.demos.vggt_omega.tt import omega_constants as K  # noqa: E402
from models.demos.vggt_omega.tt import omega_host  # noqa: E402
from models.demos.vggt_omega.tt import omega_tables as T  # noqa: E402
from models.demos.vggt_omega.tt import ttnn_vggt_omega as tvo  # noqa: E402

DRIVER = os.path.join(_R, "port", "device", "trace_driver.py")
USER_IMPL = os.path.join(_R, "port", "stage1", "user_impl.py")
CACHES = tuple(f"cache_{i:02d}" for i in K.CACHE_LAYERS)
TAGS = {k: float(i + 1) for i, k in enumerate(CACHES)}     # what to_torch reads from the port's output of cache k
INPUT = {"agg": ("agg_tokens_in", K.AGG_N_SPECIAL), "bbagg": ("bb_tokens_in", K.BB_N_SPECIAL)}
SEQ = []


def _load_driver():
    spec = importlib.util.spec_from_file_location("trace_driver_under_test", DRIVER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


td = _load_driver()


def _user_sha():
    with open(USER_IMPL, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


# ---------------------------------------------------------------------------- stand-ins

class _Device(fake.FakeDevice):
    def compute_with_storage_grid_size(self):
        return SimpleNamespace(x=13, y=10)


def _live():
    return bool(fake.Stats.trace_ops) or fake.Stats.capturing


class TtnnStandIn:
    """``sys.modules["ttnn"]`` for one test: ``fake_ttnn`` plus ``CONFIG``, open/close bookkeeping, the trace-call log
    ``trace`` = [(call, tid, len(Stats.launches), len(Stats.buffers))], data for the persistent inputs (``data``:
    buffer -> host tensor; ``uploads`` = what every ``to_device`` carried, ``copies`` = what every
    ``copy_host_to_device_tensor`` carried), ``disk`` = the JSON on disk at every ``execute_trace``, and ONE ``event``:
      open / begin / end / replay / release   the watchdog's SIGINT inside that call, after its effect
      after_capture   SIGINT inside the first get_memory_view while a trace is live and not yet replayed
      end_raises      RuntimeError after the fake ended the capture (e.g. a trace region overflow)
      ones            to_torch returns ones after an execute_trace until the release (replay != eager)
      eager_read      the EAGER_READ_K-th read of a port output while no trace is live is off by 0.5
      eager_input     the first eager input tilize changes its (persistent) input
      trace_input     every execute_trace changes the trace input"""

    EAGER_READ_K = 13      # agg: run 0 reads 1-4, run_stage("aggregator") 5-8, timed run 1 9-12, timed run 2 13-16

    def __init__(self, event=None):
        self.event = event
        self.CONFIG = type("Config", (), {})()
        self.BufferType = nt.BufferType
        self.opened, self.closed, self.open_kw, self.trace = [], [], [], []
        self.data, self.uploads, self.copies, self.disk = {}, [], [], []
        self.replayed, self.trace_in, self.tag_reads, self.out_path = False, None, 0, None

    def __getattr__(self, name):
        return getattr(fake, name)

    def _fire(self, name):
        if self.event != name:
            return
        self.event = None                               # one shot
        if name.endswith("_raises"):
            raise RuntimeError(f"injected {name}")
        signal.raise_signal(signal.SIGINT)

    def _log(self, call, tid):
        self.trace.append((call, tid, len(fake.Stats.launches), len(fake.Stats.buffers)))

    def open_device(self, **kw):
        dev = _Device()
        self.opened.append(dev)
        self.open_kw.append(kw)
        self._fire("open")
        return dev

    def close_device(self, dev):
        SEQ.append(("close", signal.getsignal(signal.SIGINT) == signal.SIG_IGN, not _live()))
        self.closed.append(dev)

    def get_memory_view(self, dev, buffer_type):
        if fake.Stats.trace_ops and not fake.Stats.capturing and not self.replayed:
            self._fire("after_capture")
        return nt.get_memory_view(dev, buffer_type)

    def from_torch(self, t, *args, **kw):
        out = fake.from_torch(t, *args, **kw)
        if kw.get("device") is None and out.layout is fake.ROW_MAJOR_LAYOUT:      # host_input: a persistent input
            self.data[out.buf] = t.detach().float().clone()
        return out

    def to_device(self, t, device, **kw):
        out = fake.to_device(t, device, **kw)
        if t.buf in self.data:
            self.data[out.buf] = self.data[t.buf].clone()
        self.uploads.append(self.data.get(out.buf))
        return out

    def copy_host_to_device_tensor(self, host, dev, cq_id=None):
        fake.copy_host_to_device_tensor(host, dev, cq_id=cq_id)
        self.data[dev.buf] = self.data[host.buf].clone()
        self.copies.append(self.data[dev.buf])
        self.trace_in = dev.buf
        SEQ.append(("copy",))

    def tilize_with_zero_padding(self, t, **kw):
        if self.event == "eager_input" and not _live() and t.buf in self.data:
            self.event = None
            self.data[t.buf] = self.data[t.buf] + 1.0      # the graph wrote into its persistent input
        return fake.tilize_with_zero_padding(t, **kw)

    def synchronize_device(self, dev):
        SEQ.append(("sync",))
        fake.synchronize_device(dev)

    def to_torch(self, t, *args, **kw):
        SEQ.append(("read",))
        if t.buf in self.data:
            return self.data[t.buf].clone()
        tag = getattr(t, "tag", None)
        if tag is not None:
            out = torch.full(tuple(t.shape), tag)
            if not _live():
                self.tag_reads += 1
                if self.event == "eager_read" and self.tag_reads == self.EAGER_READ_K:
                    out += 0.5
        else:
            out = fake.to_torch(t, *args, **kw)
        return torch.ones_like(out) if self.event == "ones" and self.replayed else out

    def begin_trace_capture(self, dev, cq_id=None):
        tid = fake.begin_trace_capture(dev, cq_id=cq_id)
        self._log("begin", tid)
        self._fire("begin")
        return tid

    def end_trace_capture(self, dev, tid, cq_id=None):
        fake.end_trace_capture(dev, tid, cq_id=cq_id)
        self._log("end", tid)
        self._fire("end")
        self._fire("end_raises")

    def execute_trace(self, dev, tid, cq_id=None, blocking=True):
        if self.out_path is not None and os.path.exists(self.out_path):
            with open(self.out_path) as f:
                e = json.load(f)["traces"][-1]
            self.disk.append((e["S"], "capture" in e, sum(len(v) for v in e.get("replay_ms_all", {}).values())))
        fake.execute_trace(dev, tid, cq_id=cq_id, blocking=blocking)
        SEQ.append(("exec", blocking))
        self.replayed = True
        self._log("execute", tid)
        if self.event == "trace_input":
            self.data[self.trace_in] = self.data[self.trace_in] + 1.0
        self._fire("replay")

    def release_trace(self, dev, tid):
        fake.release_trace(dev, tid)
        self._log("release", tid)
        self.replayed = False
        self._fire("release")


class HookedPort(tvo.TtVggtOmega):
    """The port class main() builds here: the watchdog's SIGINT in the first ``_block`` of an eager case
    (``eager``), of ``_capture``'s warm run (``warm``) or of the captured run (``capture``); the 4 aggregator outputs
    carry ``tag`` (what the stand-in's ``to_torch`` returns for them); graph entries, ``release`` and the frees of
    ``trace_driver._eager_run`` go to SEQ."""

    event = None

    def _capture(self, S, *, graph="full"):
        self._in_capture = True
        try:
            return super()._capture(S, graph=graph)
        finally:
            self._in_capture = False

    def _block(self, *args, **kw):
        ev = type(self).event
        in_capture = getattr(self, "_in_capture", False)
        if (ev == "eager" and not in_capture) or (ev == "warm" and in_capture and not self._capturing) \
                or (ev == "capture" and self._capturing):
            type(self).event = None
            signal.raise_signal(signal.SIGINT)
        return super()._block(*args, **kw)

    def _aggregator(self, tokens, S):
        inters = super()._aggregator(tokens, S)
        for k, t in zip(CACHES, inters):
            t.tag = TAGS[k]
        return inters

    def _graph_agg(self, x_in, S):
        SEQ.append(("fn", sys._getframe(1).f_code.co_name))
        out = super()._graph_agg(x_in, S)
        SEQ.append(("fn_end",))
        return out

    def _graph_bbagg(self, x_in, S):
        SEQ.append(("fn", sys._getframe(1).f_code.co_name))
        out = super()._graph_bbagg(x_in, S)
        SEQ.append(("fn_end",))
        return out

    def _free(self, *ts):
        if sys._getframe(1).f_code.co_name == "_eager_run":
            SEQ.append(("free",))
        return super()._free(*ts)

    def release(self):
        SEQ.append(("release", signal.getsignal(signal.SIGINT) == signal.SIG_IGN))
        return super().release()


class _Clock:
    """``td.time`` for one test: the ``perf_counter`` calls the driver's ``_eager_run`` / ``_live_window`` make go to
    SEQ as ("t", caller); everything else is the real time module."""

    WINDOWS = ("_eager_run", "_live_window")

    def __getattr__(self, name):
        return getattr(time, name)

    def perf_counter(self):
        caller = sys._getframe(1).f_code.co_name
        if caller in self.WINDOWS:
            SEQ.append(("t", caller))
        return time.perf_counter()


def _shapes(S):
    C, C2 = K.EMBED_DIM, 2 * K.EMBED_DIM
    return {"bb_tokens_in": (S, K.BB_TOKENS, C), "bb_out_norm": (S, K.BB_TOKENS, C),
            "agg_tokens_in": (S, K.AGG_TOKENS, C), "camera_and_register_tokens": (1, S, K.AGG_N_SPECIAL, C2),
            **{k: (S, K.AGG_TOKENS, C2) for k in CACHES}}


def _golden_tensor(kind, S, key, shape=None):
    """Upstream-order golden ``key`` of (kind, S): row index + an offset per key, kind and S (every pairing and every
    row move shows in the values)."""
    shape = shape or _shapes(S)[key]
    keys = ("bb_tokens_in", "bb_out_norm", "bb_out_prenorm", "agg_tokens_in", "reg2_stage_out",
            "camera_and_register_tokens", *CACHES)
    base = 1000.0 * keys.index(key) + 100.0 * gio.KINDS.index(kind) + 10.0 * S
    rows = shape[-2]
    return (torch.arange(rows, dtype=torch.float32).view(rows, 1) + base).expand(*shape).contiguous()


def _fake_case(kind, S, precision="fp32", keys=None, mmap=True):
    return {k: _golden_tensor(kind, S, k) for k in keys}


@pytest.fixture
def driver_env(monkeypatch, tmp_path):
    ppid = os.getppid()
    lock = tmp_path / "BOARD.lock"
    lock.write_text(f"owner=hosttest pid={ppid} start=2026-12-07T19:00:00+09:00 cmd=port/device/trace_driver.py\n")
    monkeypatch.setattr(td.gd, "LOCK", str(lock))
    monkeypatch.setattr(td.gd, "gpu_compute_apps", lambda: ([], None))
    monkeypatch.setattr(td.gd, "allow_ptrace", lambda: None)
    monkeypatch.setattr(td, "time", _Clock())
    monkeypatch.setenv("BOARD_LOCK_PID", str(ppid))
    for k in [k for k in os.environ if k.startswith("VGGT_FUSED_") or k in td.gd.REFUSED_ENV or k in td.REFUSED_ENV]:
        monkeypatch.delenv(k)
    root = tmp_path / "golden"
    root.mkdir()
    (root / "targets.json").write_text(json.dumps({"min_over_cases_pcc64": {"camera_and_register_tokens": 0.9999952}}))
    case = tmp_path / "fake_case.pt"
    case.write_bytes(b"")
    monkeypatch.setattr(gio, "GOLDEN_ROOT", str(root))
    monkeypatch.setattr(gio, "case_path", lambda kind, S, precision="fp32": str(case))
    monkeypatch.setattr(gio, "load_case", _fake_case)
    ckpt = tmp_path / "ckpt.pt"
    ckpt.write_bytes(b"")
    model = dry._model()
    monkeypatch.setattr(omega_host, "ckpt_path", lambda: str(ckpt))
    monkeypatch.setattr(omega_host, "load_model", lambda *a, **k: model)
    monkeypatch.setattr(metrics, "pcc", lambda a, b: 1.0)
    monkeypatch.setattr(metrics, "pcc64", lambda a, b: 1.0)
    monkeypatch.setattr(tvo, "TtVggtOmega", HookedPort)
    HookedPort.event = None
    SEQ.clear()
    fake.Stats.reset()
    saved = signal.getsignal(signal.SIGINT)
    signal.signal(signal.SIGINT, signal.default_int_handler)     # as board_run.sh starts the program
    yield tmp_path
    signal.signal(signal.SIGINT, saved)
    HookedPort.event = None
    SEQ.clear()
    fake.Stats.reset()


def _main(env, monkeypatch, stand_in, argv):
    monkeypatch.setitem(sys.modules, "ttnn", stand_in)
    out = env / "r.json"
    stand_in.out_path = str(out)
    rc = td.main([*argv, "--impl-sha256", _user_sha()[:16], "--out", str(out)])
    assert signal.getsignal(signal.SIGINT) == signal.SIG_IGN      # the clean-up ignores SIGINT
    return rc, (json.loads(out.read_text()) if out.exists() else None)


def _assert_trace_log(t, n_traces):
    """Per tid: begin, end, [execute ...], release, the tids one after the other (at most one trace live); between
    end and release only execute_trace launches and no new device buffer; no capture open, nothing left captured."""
    tids = list(dict.fromkeys(c[1] for c in t.trace))
    assert len(tids) == n_traces, t.trace
    assert [c[1] for c in t.trace] == sorted((c[1] for c in t.trace), key=tids.index), "traces interleaved"
    for tid in tids:
        calls = [c for c in t.trace if c[1] == tid]
        names = [c[0] for c in calls]
        assert names[:2] == ["begin", "end"] and names[-1] == "release" and set(names[2:-1]) <= {"execute"}, names
        end, rel = calls[1], calls[-1]
        assert set(fake.Stats.launches[end[2]:rel[2]]) <= {"execute_trace"}, "graph ops while a trace was live"
        assert rel[3] == end[3], "a device buffer was created while a trace was live"
    assert fake.Stats.capturing is False and fake.Stats.trace_ops == {}


def _assert_cleanup(port_built=True):
    """Clean-up order: SIG_IGN first, then port.release() (it releases a live trace), then close_device with no
    trace live and no capture open."""
    got = [e for e in SEQ if e[0] in ("release", "close")]
    assert got == ([("release", True)] if port_built else []) + [("close", True, True)], got


def _assert_windows(n_eager, n_replays):
    """Design 3.5.  Eager: sync, t0, fn, t_ret, sync, t1, then the read-back and the free.  Replay: upload + sync
    (timed), then sync, t0, execute_trace(blocking=False), t_ret, sync, t1, then the read-back."""
    E, L = ("t", "_eager_run"), ("t", "_live_window")
    eager = [i for i, e in enumerate(SEQ) if e == ("fn", "_eager_run")]
    assert len(eager) == n_eager, len(eager)
    for i in eager:
        j = SEQ.index(("fn_end",), i)
        assert SEQ[i - 2:i] == [("sync",), E], SEQ[i - 2:i]
        assert set(SEQ[i + 1:j]) <= {("sync",)}, "the eager window holds more than the graph call"   # instr: clock syncs
        assert SEQ[j + 1:j + 9] == [E, ("sync",), E] + [("read",)] * 4 + [("free",)], SEQ[j + 1:j + 9]
    replays = [i for i, e in enumerate(SEQ) if e[0] == "exec"]
    assert len(replays) == n_replays, len(replays)
    for i in replays:
        assert SEQ[i] == ("exec", False), SEQ[i]
        assert SEQ[i - 6:i] == [L, ("copy",), ("sync",), L, ("sync",), L], SEQ[i - 6:i]
        assert SEQ[i + 1:i + 8] == [L, ("sync",), L] + [("read",)] * 4, SEQ[i + 1:i + 8]


TOP_FIELDS = ("schema", "graph", "argv", "start", "end", "exit_code", "interrupted", "all_ok", "git", "env", "host",
              "phases_s", "device", "parts", "knobs", "order", "targets_pcc64", "ckpt", "mem", "released", "stage1",
              "replays", "cases", "traces")
CASE_FIELDS = ("kind", "S", "golden", "status", "first_call_s", "loadavg", "gpu_compute_apps", "timing_valid",
               "eager_ms_all", "dispatch_ms_all", "eager_ms", "breakdown_ms", "sync_overhead_ms", "repeat_identical",
               "repeat_identical_all", "input_intact", "metrics", "checks", "fail_reasons")
TRACE_FIELDS = ("S", "graph", "status", "kinds", "tid", "capture", "upload_ms_all", "replay_ms_all",
                "replay_dispatch_ms_all", "replay_ms", "replay_identical", "replay_repeat_identical",
                "replay_identical_all", "trace_input_intact", "mem", "checks", "fail_reasons")
BREAKDOWN = {"agg": {"frame", "global", "register", "glue"},
             "bbagg": {"backbone", "final_ln", "assemble", "frame", "global", "register", "glue"}}


# ---------------------------------------------------------------------------- in-process runs

@pytest.mark.parametrize("graph", td.GRAPHS)
def test_happy_path(driver_env, monkeypatch, graph):
    t = TtnnStandIn()
    rc, r = _main(driver_env, monkeypatch, t, ["--graph", graph, "--kind", "synthetic,real", "--S", "1,2",
                                               "--replays", "3"])
    assert rc == 0 and r["all_ok"] is True and r["exit_code"] == 0 and r["interrupted"] is False, r.get("error")
    assert len(t.opened) == 1 and t.closed == t.opened
    assert t.open_kw == [{"device_id": 0, "l1_small_size": 64 << 10, "trace_region_size": 1536 << 20}]
    _assert_trace_log(t, 2)
    _assert_cleanup()
    _assert_windows(n_eager=2 * 2 * 6, n_replays=2 * 3 * 2)
    for f in TOP_FIELDS:
        assert f in r, f
    assert r["schema"] == "p2-trace/1" and r["graph"] == graph and r["parts"] == list(td.PARTS[graph])
    assert r["stage1"]["label"] == td.STAGE1_LABEL and r["stage1"]["path"] == os.path.join("port", "stage1", "user_impl.py")
    assert r["stage1"]["sha256"] == _user_sha() and r["replays"] == 3
    assert {"after_open", "after_weights", "weights_mib_per_bank"} <= set(r["mem"])
    assert [(c["kind"], c["S"]) for c in r["cases"]] == [("synthetic", 1), ("real", 1), ("synthetic", 2), ("real", 2)]
    for c in r["cases"]:
        for f in CASE_FIELDS:
            assert f in c, f
        assert c["status"] == "pass" and c["repeat_identical"] and c["input_intact"], c
        assert len(c["repeat_identical_all"]) == 6 and len(c["eager_ms_all"]) == 3
        assert set(c["breakdown_ms"]) - {"instr_total_all"} == BREAKDOWN[graph], c["breakdown_ms"]
        assert set(c["metrics"]) == {*CACHES, "camera_and_register_tokens"}
        assert c["metrics"]["camera_and_register_tokens"]["target_scope"] == td.TARGET_SCOPE[graph]
        if graph == "agg":
            assert c["same_as_run_stage"] is True and "taps" not in c
        else:
            assert c["taps"]["assemble_patch_rows_exact"] is True and "same_as_run_stage" not in c
            assert set(c["taps"]) == {"bb_norm_patch", "agg_tokens", "assemble_patch_rows_exact"}
    assert [e["S"] for e in r["traces"]] == [1, 2]
    for e in r["traces"]:
        for f in TRACE_FIELDS:
            assert f in e, f
        assert e["status"] == "pass" and e["graph"] == graph and e["trace_input_intact"] is True, e
        assert set(e["capture"]) == {"warm_s", "begin_end_s", "sync_s", "total_s", "call_s"}
        for kind in ("synthetic", "real"):
            assert len(e["replay_ms_all"][kind]) == len(e["upload_ms_all"][kind]) == 3
            assert e["replay_identical"][kind] and e["replay_repeat_identical"][kind]
        assert "replay_metrics" not in e and "release_error" not in e
        assert {"before", "after_eager", "trace_live", "after_replays", "after_release", "trace_bytes_per_bank",
                "trace_live_extra_dram_per_bank", "leak_bytes_per_bank"} <= set(e["mem"])
        assert e["mem"]["leak_bytes_per_bank"] == 0
        assert [c[0] for c in t.trace if c[1] == e["tid"]].count("execute") == 3 * 2
        # the JSON on disk at every execute_trace: the capture before the first replay, every finished round
        assert [d for d in t.disk if d[0] == e["S"]] == [(e["S"], True, n) for n in (0, 0, 2, 2, 4, 4)], t.disk
    assert r["released"] > 0


WHERE = ("open", "eager", "warm", "begin", "capture", "end", "after_capture", "replay", "release")
PORT_EVENTS = {"eager", "warm", "capture"}


@pytest.mark.parametrize("where", WHERE)
def test_interrupt_paths(driver_env, monkeypatch, where):
    t = TtnnStandIn(None if where in PORT_EVENTS else where)
    HookedPort.event = where if where in PORT_EVENTS else None
    rc, r = _main(driver_env, monkeypatch, t, ["--graph", "agg", "--kind", "synthetic", "--S", "1,2", "--replays", "2"])
    assert rc == 130 and r["interrupted"] is True and r["exit_code"] == 130 and r["all_ok"] is False
    assert t.event is None and HookedPort.event is None, "the injected SIGINT never fired"
    assert len(t.opened) == 1 and t.closed == t.opened, "the device was not closed exactly once"
    _assert_trace_log(t, 0 if where in ("open", "eager", "warm") else 1)
    _assert_cleanup(port_built=where != "open")
    if where == "open":
        assert "device" not in r and r["cases"] == [] and r["traces"] == []
    else:
        assert r["traces"][-1]["S"] == 1 and r["traces"][-1]["status"] == "interrupted", r["traces"]
        assert len(r["traces"]) == 1, "an S after the interrupt was started"
    if where == "eager":
        assert r["cases"] == [{"kind": "synthetic", "S": 1, "status": "interrupted"}]


def _assert_eager_failure(t, r, rc, reason):
    """rc 1; the first case failed with exactly ``reason``; no capture began; the rest skipped; clean-up in order."""
    assert rc == 1 and r["all_ok"] is False
    assert t.trace == [], "a capture began after a failed eager check"
    assert r["cases"][0]["status"] == "fail" and r["cases"][0]["fail_reasons"] == [reason], r["cases"][0]
    assert all(c["status"] == "skipped" for c in r["cases"][1:]), r["cases"]
    assert [(e["S"], e["status"]) for e in r["traces"]] == [(1, "skipped: eager checks failed"), (2, "skipped")]
    assert t.closed == t.opened
    _assert_cleanup()


def test_check_failure_stops_remaining_S(driver_env, monkeypatch):
    monkeypatch.setattr(metrics, "pcc64", lambda a, b: 0.5)
    t = TtnnStandIn()
    rc, r = _main(driver_env, monkeypatch, t, ["--graph", "agg", "--kind", "synthetic,real", "--S", "1,2"])
    _assert_eager_failure(t, r, rc, td.gd.MANDATORY_BELOW)
    assert [(c["kind"], c["S"]) for c in r["cases"]] == [("synthetic", 1), ("real", 1), ("synthetic", 2), ("real", 2)]


def test_eager_repeat_mismatch_fails(driver_env, monkeypatch):
    t = TtnnStandIn("eager_read")
    rc, r = _main(driver_env, monkeypatch, t, ["--graph", "agg", "--kind", "synthetic", "--S", "1,2"])
    _assert_eager_failure(t, r, rc, "repeat_identical failed")
    assert r["cases"][0]["repeat_identical_all"] == [True, False, True, True, True, True]   # timed run 2 read back wrong
    assert r["cases"][0]["same_as_run_stage"] is True and r["cases"][0]["input_intact"] is True


def test_eager_input_changed_fails(driver_env, monkeypatch):
    t = TtnnStandIn("eager_input")
    rc, r = _main(driver_env, monkeypatch, t, ["--graph", "bbagg", "--kind", "synthetic", "--S", "1,2"])
    _assert_eager_failure(t, r, rc, "input_intact failed")
    assert r["cases"][0]["input_intact"] is False and r["cases"][0]["repeat_identical"] is True


def test_trace_input_changed_fails(driver_env, monkeypatch):
    t = TtnnStandIn("trace_input")
    rc, r = _main(driver_env, monkeypatch, t, ["--graph", "agg", "--kind", "synthetic,real", "--S", "1,2",
                                               "--replays", "2"])
    assert rc == 1 and r["all_ok"] is False
    _assert_trace_log(t, 1)                     # captured, replayed, released
    _assert_cleanup()
    e1, e2 = r["traces"]
    assert e1["status"] == "fail" and e1["fail_reasons"] == ["trace_input_intact failed"], e1
    assert e1["trace_input_intact"] is False and all(e1["replay_identical"].values())
    assert e2 == {"S": 2, "graph": "agg", "status": "skipped"}
    assert [c["status"] for c in r["cases"]] == ["pass", "pass", "skipped", "skipped"]


def test_replay_mismatch_fails(driver_env, monkeypatch):
    t = TtnnStandIn("ones")
    rc, r = _main(driver_env, monkeypatch, t, ["--graph", "bbagg", "--kind", "synthetic", "--S", "1,2", "--replays", "2"])
    assert rc == 1 and r["all_ok"] is False
    _assert_trace_log(t, 1)
    _assert_cleanup()
    e1, e2 = r["traces"]
    assert e1["status"] == "fail" and e1["replay_identical"]["synthetic"] is False, e1
    assert "replay_identical.synthetic failed" in e1["fail_reasons"] and "synthetic" in e1["replay_metrics"]
    assert e2 == {"S": 2, "graph": "bbagg", "status": "skipped"}
    assert r["cases"][1]["status"] == "skipped" and t.closed == t.opened


def test_end_error_releases_and_stops(driver_env, monkeypatch):
    t = TtnnStandIn("end_raises")
    rc, r = _main(driver_env, monkeypatch, t, ["--graph", "agg", "--kind", "synthetic", "--S", "1,2"])
    assert rc == 3 and r["all_ok"] is False
    _assert_trace_log(t, 1)                     # begin, end, then _abandon_capture's release: exactly once each
    _assert_cleanup()
    e1, e2 = r["traces"]
    assert e1["status"] == "error" and "injected end_raises" in e1["error"], e1
    assert {"DRAM", "TRACE"} <= set(e1["mem"]["after_release"]), "no memory views after the failed capture"
    assert e2["status"] == "skipped" and t.closed == t.opened


# ---------------------------------------------------------------------------- reference pairing

@pytest.mark.parametrize("graph", td.GRAPHS)
def test_reference_pairing(driver_env, monkeypatch, graph):
    """``patch_first`` (port order != upstream order): every ``gd.compare`` pairs the port's output of a key with that
    key's golden of the same case converted by ``to_port_order`` with the right n_special (17 for aggregator rows, 5
    for backbone rows; camera_and_register_tokens unconverted, cut from cache_23); the eager uploads carry the converted
    golden input of their case and the replays upload each kind's own input."""
    monkeypatch.setattr(K, "TOKEN_ORDER", K.PATCH_FIRST)
    order = K.PATCH_FIRST
    calls = []
    compare = td.gd.compare

    def spy(name, got, ref, **kw):
        calls.append((name, got, ref, kw))
        return compare(name, got, ref, **kw)

    monkeypatch.setattr(td.gd, "compare", spy)
    t = TtnnStandIn()
    rc, r = _main(driver_env, monkeypatch, t, ["--graph", graph, "--kind", "synthetic,real", "--S", "1,2",
                                               "--replays", "2"])
    assert rc == 0 and r["all_ok"] is True and r["order"] == order, r.get("error")
    key, n = INPUT[graph]
    names = [*CACHES, "camera_and_register_tokens"] + (["bb_norm_patch", "agg_tokens"] if graph == "bbagg" else [])
    it = iter(calls)
    for S in (1, 2):
        x = {kind: T.to_port_order(_golden_tensor(kind, S, key), n, order) for kind in gio.KINDS}
        for kind in gio.KINDS:
            assert torch.equal(t.uploads.pop(0), x[kind]), f"eager upload {kind} S={S} is not its converted golden input"
            for name in names:
                got_name, got, ref, kw = next(it)
                assert got_name == name, (got_name, name)
                if name in CACHES:
                    assert torch.equal(ref, T.to_port_order(_golden_tensor(kind, S, name), K.AGG_N_SPECIAL, order)), name
                    assert torch.equal(got, torch.full(_shapes(S)[name], TAGS[name])), f"{name}: not the port's {name}"
                elif name == "camera_and_register_tokens":
                    assert torch.equal(ref, _golden_tensor(kind, S, name)) and kw["target_key"] == name
                    assert torch.equal(got, torch.full(_shapes(S)[name], TAGS[CACHES[-1]])), "not cut from cache_23"
                elif name == "bb_norm_patch":
                    assert torch.equal(ref, T.to_port_order(_golden_tensor(kind, S, "bb_out_norm"), K.BB_N_SPECIAL, order))
                    assert kw["rows"] == K.bb_patch_rows(order)
                else:
                    assert torch.equal(ref, T.to_port_order(_golden_tensor(kind, S, "agg_tokens_in"), K.AGG_N_SPECIAL,
                                                            order))
        assert torch.equal(t.uploads.pop(0), torch.zeros(S, {"agg": K.AGG_TOKENS, "bbagg": K.BB_TOKENS}[graph],
                                                         K.EMBED_DIM))         # the trace's own input
        for _ in range(2):
            for kind in gio.KINDS:
                assert torch.equal(t.copies.pop(0), x[kind]), f"replay upload {kind} S={S}"
    assert next(it, None) is None and t.uploads == [] and t.copies == []


@pytest.mark.parametrize("order", K.TOKEN_ORDERS)
def test_load_golden_matches_golden_driver(tmp_path, monkeypatch, order):
    """``load_golden`` == golden_driver's ``load_case_inputs`` (backbone / aggregator stages) on a temporary golden of
    narrow tensors with row-dependent values: the same inputs and references, in port order, for both graphs."""
    monkeypatch.setattr(K, "TOKEN_ORDER", order)
    monkeypatch.setattr(gio, "GOLDEN_ROOT", str(tmp_path))
    W = 3
    for kind in gio.KINDS:
        for S in (1, 2):
            shapes = {"bb_tokens_in": (S, K.BB_TOKENS, W), "bb_out_norm": (S, K.BB_TOKENS, W),
                      "bb_out_prenorm": (S, K.BB_TOKENS, W), "agg_tokens_in": (S, K.AGG_TOKENS, W),
                      "reg2_stage_out": (S, K.AGG_TOKENS, W), "camera_and_register_tokens": (1, S, K.AGG_N_SPECIAL, W),
                      **{k: (S, K.AGG_TOKENS, W) for k in CACHES}}
            path = gio.case_path(kind, S, "fp32")
            os.makedirs(os.path.dirname(path))
            torch.save({k: _golden_tensor(kind, S, k, shape) for k, shape in shapes.items()}, path)
    for kind in gio.KINDS:
        for S in (1, 2):
            agg, bb = (td.load_golden(g, kind, S, K, T) for g in ("agg", "bbagg"))
            ga, gb = (td.gd.load_case_inputs(st, kind, S, K, T, td.gd.parse_args(["--stage", st, "--kind", kind,
                                                                                   "--S", str(S)]))
                      for st in ("aggregator", "backbone"))
            assert agg["golden"] == bb["golden"] == ga.golden == gb.golden and agg["order"] == ga.order == order
            assert torch.equal(agg["x"], ga.inputs["agg_tokens"]) and torch.equal(bb["x"], gb.inputs["bb_tokens"])
            assert torch.equal(bb["refs"]["bb_out_norm"], gb.refs["bb_out_norm"])
            assert torch.equal(bb["refs"]["agg_tokens_in"], ga.inputs["agg_tokens"])
            for k in (*CACHES, "camera_and_register_tokens"):
                assert torch.equal(agg["refs"][k], ga.refs[k]) and torch.equal(bb["refs"][k], ga.refs[k]), k
            raw = _golden_tensor(kind, S, "agg_tokens_in", (S, K.AGG_TOKENS, W))
            assert torch.equal(agg["x"], raw) == (order == K.SPECIAL_FIRST)     # patch_first really moves rows


# ---------------------------------------------------------------------------- source contract

def _calls(node):
    return [n for n in ast.walk(node) if isinstance(n, ast.Call)]


def _attr_calls(node, receiver):
    return [n.func.attr for n in _calls(node) if isinstance(n.func, ast.Attribute)
            and isinstance(n.func.value, ast.Name) and n.func.value.id == receiver]


def test_driver_source_contract():
    src = open(DRIVER, encoding="utf-8").read()
    tree = ast.parse(src)
    funcs = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    names = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | \
            {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    forbidden = {"begin_trace_capture", "end_trace_capture", "release_trace", "mark_corruptible", "from_torch",
                 "warm", "_eager_warm", "_graph"}
    assert not names & forbidden, names & forbidden
    assert not [n for n in _calls(tree) if isinstance(n.func, ast.Name) and n.func.id == "port"], "port(...) replays"
    port_calls = _attr_calls(tree, "port")
    assert port_calls.count("_capture") == 1 and port_calls.count("_release_trace") == 1, port_calls
    assert set(_attr_calls(tree, "ttnn")) <= {"open_device", "close_device", "to_device", "synchronize_device", "to_torch",
                                              "copy_host_to_device_tensor", "execute_trace"}, set(_attr_calls(tree, "ttnn"))

    # the capture is followed only by the live window, and the release is the finally of that same try
    def stmt_call(stmt):
        return stmt.value.func if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call) else None

    tries = [n for n in ast.walk(funcs["run_S"]) if isinstance(n, ast.Try)
             and any(isinstance(stmt_call(s), ast.Attribute) and stmt_call(s).attr == "_capture" for s in n.body)]
    assert len(tries) == 1
    first, second = [stmt_call(s) for s in tries[0].body]
    assert first.attr == "_capture" and first.value.id == "port", ast.dump(tries[0])[:400]
    assert isinstance(second, ast.Name) and second.id == "_live_window", ast.dump(tries[0])[:400]
    assert "_release_trace" in [a for s in tries[0].finalbody for a in _attr_calls(s, "port")]
    # inside the live window: device calls only copy / execute / synchronize / to_torch (+ port._read and
    # gd.memory_view); everything else is host bookkeeping, and its helpers make no device call
    win = funcs["_live_window"]
    assert set(_attr_calls(win, "ttnn")) == {"copy_host_to_device_tensor", "execute_trace", "synchronize_device",
                                             "to_torch"}
    assert set(_attr_calls(win, "port")) == {"_read"}
    assert set(_attr_calls(win, "gd")) == {"memory_view", "_same", "write_json"}
    called = {n.func.id if isinstance(n.func, ast.Name) else n.func.attr for n in _calls(win)}
    allowed = {"perf_counter", "round", "int", "bool", "all", "min", "range", "append", "items", "float", "log",
               "equal", "_cache_metrics", "memory_view", "_same", "write_json", "_read", "to_torch",
               "copy_host_to_device_tensor", "execute_trace", "synchronize_device"}
    assert called <= allowed, called - allowed
    for helper in ("_cache_metrics", "_compare"):
        used = {n.func.id if isinstance(n.func, ast.Name) else n.func.attr for n in _calls(funcs[helper])}
        assert used <= {"_compare", "compare", "agg_special_rows", "reshape", "len"}, (helper, used)


# ---------------------------------------------------------------------------- refusals in a subprocess

_SUBPROCESS = r"""
import importlib.abc, importlib.util, sys
class _NoTtnn(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name == "ttnn" or name.startswith("ttnn."):
            raise ImportError("test guard: import ttnn attempted")
        return None
sys.meta_path.insert(0, _NoTtnn())
spec = importlib.util.spec_from_file_location("trace_driver", sys.argv[1])
td = importlib.util.module_from_spec(spec)
spec.loader.exec_module(td)
if sys.argv[2] != "-":
    td.gd.LOCK = sys.argv[2]
td.gd.gpu_compute_apps = lambda: ([], None)
td.gd.allow_ptrace = lambda: None
try:
    rc = td.main(sys.argv[3:])
except SystemExit as e:
    rc = e.code
print("TTNN_IMPORTED", "ttnn" in sys.modules)
sys.exit(rc)
"""


def _run_main(argv, lock="-", env_extra=None):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("BOARD_", "VGGT_", "STAGE1_")) and k not in td.gd.REFUSED_ENV and k not in td.REFUSED_ENV}
    env.update(env_extra or {})
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    p = subprocess.run([sys.executable, "-c", _SUBPROCESS, DRIVER, lock, *argv], capture_output=True, text=True,
                       env=env, timeout=180, cwd=_R)
    return p.returncode, p.stdout + p.stderr


REFUSALS = ("no_lock_env", "lock_not_ours", "stalled", "orphaned", "fused", "alloc_tracking", "placeholder",
            "missing_impl", "sha_mismatch", "golden_missing", "bad_S", "bad_graph", "bad_replays", "short_sha")


@pytest.mark.parametrize("case", REFUSALS)
def test_refusals(tmp_path, case):
    me = str(os.getpid())                       # the subprocess's parent
    held = f"owner=agent-P2 pid={me} start=2026-12-07T19:00:00+09:00 cmd=port/device/trace_driver.py\n"
    lock = tmp_path / "BOARD.lock"
    lock.write_text(held)
    argv = ["--graph", "agg", "--kind", "synthetic", "--S", "1", "--out", str(tmp_path / "r.json")]
    env = {"BOARD_LOCK_PID": me}
    expect = {"no_lock_env": "BOARD_LOCK_PID unset", "lock_not_ours": "is not held by pid", "stalled": "STALLED mark",
              "orphaned": "ORPHANED mark", "fused": "VGGT_FUSED_* set", "alloc_tracking": "TT_METAL_TRACE_ALLOC_TRACKING",
              "placeholder": "is the 자리 구현", "missing_impl": "stage-1 module missing",
              "sha_mismatch": "does not start with --impl-sha256", "golden_missing": "golden case missing",
              "bad_S": "--S", "bad_graph": "--graph", "bad_replays": "--replays must be >= 1",
              "short_sha": "expected 8 to 64 hex digits"}[case]
    if case == "no_lock_env":
        env = {}
    elif case == "lock_not_ours":
        lock.write_text("owner=user pid=4242 start=x cmd=y\n")
    elif case in ("stalled", "orphaned"):
        lock.write_text(held + f"{case.upper()} 2026-12-07T19:10:00+09:00 pid=1 reason=test\n")
    elif case == "fused":
        env["VGGT_FUSED_ATTN"] = "sdpa"
    elif case == "alloc_tracking":
        env["TT_METAL_TRACE_ALLOC_TRACKING"] = "1"
    elif case == "placeholder":
        argv += ["--impl-path", os.path.join("models", "demos", "vggt_omega", "tt", "placeholder_stage1.py")]
    elif case == "missing_impl":
        argv += ["--impl-path", str(tmp_path / "absent_impl.py")]
    elif case == "sha_mismatch":
        argv += ["--impl-sha256", "00000000"]
    elif case == "golden_missing":
        env["OMEGA_GOLDEN"] = str(tmp_path / "no_golden")
    elif case == "bad_S":
        argv[5] = "1,5"
    elif case == "bad_graph":
        argv[1] = "heads"
    elif case == "bad_replays":
        argv += ["--replays", "0"]
    else:
        argv += ["--impl-sha256", "848c7e9"]
    rc, out = _run_main(argv, str(lock), env)
    assert rc == 2, out
    assert expect in out, out
    assert "TTNN_IMPORTED False" in out, out
    assert not (tmp_path / "r.json").exists(), "a refused run wrote a report"


def test_help_does_not_import_ttnn():
    rc, out = _run_main(["--help"])
    assert rc == 0 and "--graph" in out and "--impl-sha256" in out and "TTNN_IMPORTED False" in out, out


def test_no_real_ttnn_in_this_process():
    assert "ttnn" not in sys.modules, "the trace driver host tests must not import the real ttnn"
