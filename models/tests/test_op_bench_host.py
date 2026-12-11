"""Host tests of ``port/device/op_bench.py`` (OPT-0 item 3, the port's fc2 alone on the device).  No device: the real
ttnn is never imported here (an import hook in the subprocess of the refusal cases makes any ``import ttnn`` fail).

``main()`` runs in this process on ``StandIn``, installed as ``sys.modules["ttnn"]`` for one test: ``numeric_ttnn``
(exact fp32 numerics, its bf16 tag holds the bf16-rounded values exactly) plus ``CONFIG``, open/close bookkeeping, a
program cache (``num_program_cache_entries`` = distinct program_configs seen by ``linear``, the auto call resolving
to ``StandIn.auto``), the five program-config classes, ``CoreCoord`` / ``CoreRange`` / ``CoreRangeSet`` /
``UnaryWithParam`` / ``UnaryOpType`` as argument recorders, tile-padded shapes and a DRAM memory config on every
tensor, the log ``SEQ`` of open / synchronize / linear / read / free / close and the timing window's clock reads
(``_Clock``), one injected SIGINT or an error at call A, and optionally a separate bias-add cache entry per call.
``linear`` returns an output whose values are computed (``numeric_ttnn.linear``) only when ``to_torch`` reads it: the
driver reads one output per run.

Tests (design T5-T11): T5 config validation (the shipped files pass; every malformed document is refused with rc 2
before ``import ttnn``; an object ttnn cannot build is refused with rc 2, device not opened); T6 the call, the kernel
config and the uploads pinned against the port's ``_linear`` / ``kcfg_hifi4`` / ``_bf16``; T7 a clean run per shape
and mode (schema, rank-3 shapes, the window, min / median, program-cache bookkeeping, how the config was obtained,
the data, pcc64 = 1 against the bf16-operand reference); T8 the identity branches (call A must add exactly one
program-cache entry) and the other rc-1 checks, an error at call A and in the accuracy (rc 3); T9 refusals (also a
profiler variable and no output path) and ``--help`` without ttnn; T10 the watchdog's SIGINT at open, an upload,
call A, call B, the timed loop and the read-back (rc 130, device closed, JSON written), an inherited SIG_IGN restored
before the device opens; T11 no real ttnn in this process.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import signal
import statistics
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

import numeric_ttnn as nt  # noqa: E402
import test_omega_graph_dryrun as dry  # noqa: E402  (the shared random model)
from models.demos.vggt_omega import metrics as omega_metrics  # noqa: E402  (the module main() imports)
from models.demos.vggt_omega.tt import ttnn_vggt_omega as tvo  # noqa: E402

DRIVER = os.path.join(_R, "port", "device", "op_bench.py")
CONFIG_DIR = os.path.join(_R, "port", "device", "op_bench_configs")
FIVE = ("MatmulMultiCoreReuseProgramConfig", "MatmulMultiCoreReuseMultiCastProgramConfig",
        "MatmulMultiCoreReuseMultiCast1DProgramConfig", "MatmulMultiCoreReuseMultiCastDRAMShardedProgramConfig",
        "MatmulMultiCoreReuseMultiCastBatchedDRAMShardedProgramConfig")
SEQ = []


def _load_driver():
    spec = importlib.util.spec_from_file_location("op_bench_under_test", DRIVER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ob = _load_driver()


def _ref_path(shape):
    return os.path.join(CONFIG_DIR, f"p5_auto_{shape}.json")


def _ref_doc(shape):
    with open(_ref_path(shape)) as f:
        return json.load(f)


def _pad(n):
    return -(-n // 32) * 32


# ---------------------------------------------------------------------------- stand-ins

class CoreCoord:
    def __init__(self, x, y):
        self.x, self.y = x, y


class CoreRange:
    def __init__(self, start, end):
        self.start, self.end = start, end


class CoreRangeSet:
    def __init__(self, ranges):
        self._ranges = list(ranges)

    def ranges(self):
        return list(self._ranges)


class UnaryWithParam:
    def __init__(self, op_type, *params):
        self.op_type, self.params = op_type, params


class UnaryOpType:
    RELU = "RELU"


class _ProgramConfig:
    """One of the five program-config classes: keyword-only, every field an attribute."""

    def __init__(self, **kw):
        self.kw = kw
        self.__dict__.update(kw)

    def to_json(self):
        return json.dumps(_plain(self))

    def __repr__(self):
        return f"{type(self).__name__}({self.kw})"


CONFIG_CLASSES = {name: type(name, (_ProgramConfig,), {}) for name in FIVE}


def _plain(v):
    """The config-file form of a stand-in value (``{"class", "fields"}`` for a program config)."""
    if isinstance(v, _ProgramConfig):
        return {"class": type(v).__name__, "fields": {k: _plain(x) for k, x in v.kw.items()}}
    if isinstance(v, CoreCoord):
        return {"x": v.x, "y": v.y}
    if isinstance(v, CoreRangeSet):
        return [{"start": _plain(r.start), "end": _plain(r.end)} for r in v.ranges()]
    if isinstance(v, UnaryWithParam):
        return {"op_type": v.op_type, "params": list(v.params)}
    return v


def _key(doc):
    """A program-cache key: the config's file form (``repr`` for anything else, e.g. a test sentinel)."""
    return json.dumps({"class": doc["class"], "fields": doc["fields"]} if isinstance(doc, dict) else doc,
                      sort_keys=True, default=repr)


class _Tensor(nt.Tensor):
    """numeric_ttnn's tensor with what the driver reads on a device tensor: the tile-padded shape, a memory config."""

    __slots__ = ()
    memory = nt.DRAM_MEMORY_CONFIG

    @property
    def padded_shape(self):
        s = list(self.shape)
        return nt.Shape(s[:-2] + [_pad(d) for d in s[-2:]])

    def memory_config(self):
        return self.memory


class _L1Tensor(_Tensor):
    __slots__ = ()
    memory = nt.L1_MEMORY_CONFIG


class _Device(nt.Device):
    def __init__(self, cache):
        self._cache = cache

    def compute_with_storage_grid_size(self):
        return SimpleNamespace(x=11, y=10)

    def num_program_cache_entries(self):
        return len(self._cache)


class StandIn:
    """``sys.modules["ttnn"]`` for one test (module docstring).  Options:
      auto           program-cache key the auto selection resolves to (``_key(<reference doc>)``: the P-5 config)
      event          where the watchdog's SIGINT arrives: "open" inside open_device; "upload" inside the 2nd upload
                     (weight), before it allocates; "call_A" / "call_B" inside the 1st / 2nd linear and "loop" inside
                     the 2nd timed linear, each before the output is allocated; "read" inside to_torch
      fail_call_A    the 1st linear raises (an error ttnn reports at call A), before it allocates
      no_cache       the program cache stays empty (as if disabled)
      bias_add       every linear also adds a separate bias-add entry (call A adds two entries)
      grow_in_loop   every timed linear adds a cache entry (a compile inside the timed loop)
      output_l1      the outputs report an L1 memory config"""

    CoreCoord, CoreRange, CoreRangeSet, UnaryWithParam, UnaryOpType = (CoreCoord, CoreRange, CoreRangeSet,
                                                                      UnaryWithParam, UnaryOpType)

    def __init__(self, auto=None, event=None, fail_call_A=False, no_cache=False, bias_add=False, grow_in_loop=False,
                 output_l1=False):
        self.CONFIG = SimpleNamespace()
        self.auto, self.event, self.no_cache, self.grow_in_loop, self.output_l1 = (auto, event, no_cache,
                                                                                    grow_in_loop, output_l1)
        self.fail_call_A, self.bias_add = fail_call_A, bias_add
        self.cache = set()
        self.opened, self.closed, self.open_kw = [], [], []
        self.calls = []            # (op, args, kwargs, result): from_torch, init_device_compute_kernel_config, linear
        self.made = []             # every device tensor created
        self.pending = {}          # linear output -> (a, b, kwargs), computed by to_torch
        self.leaked_at_close = None
        for name, cls in CONFIG_CLASSES.items():
            setattr(self, name, cls)

    def __getattr__(self, name):
        return getattr(nt, name)

    def _fire(self, name):
        if self.event == name:
            self.event = None                               # one shot
            signal.raise_signal(signal.SIGINT)

    def open_device(self, **kw):
        SEQ.append(("open",))
        dev = _Device(self.cache)
        self.opened.append(dev)
        self.open_kw.append(kw)
        self._fire("open")
        return dev

    def close_device(self, dev):
        SEQ.append(("close", signal.getsignal(signal.SIGINT) == signal.SIG_IGN))
        self.leaked_at_close = [t for t in self.made if not t._freed]
        self.closed.append(dev)

    def synchronize_device(self, dev):
        SEQ.append(("sync",))

    def init_device_compute_kernel_config(self, arch, **kw):
        out = nt.init_device_compute_kernel_config(arch, **kw)
        self.calls.append(("init_device_compute_kernel_config", (arch,), kw, out))
        return out

    def from_torch(self, t, *args, **kw):
        if sum(1 for c in self.calls if c[0] == "from_torch") == 1:
            self._fire("upload")                            # the 2nd upload, before it allocates
        x = nt.from_torch(t, *args, **kw)
        out = _Tensor(x._data, x.dtype, x.layout, x.on_device)
        self.calls.append(("from_torch", (t, *args), kw, out))
        self.made.append(out)
        return out

    def linear(self, a, b, **kw):
        SEQ.append(("linear",))
        self.calls.append(("linear", (a, b), kw, None))
        n_linear = sum(1 for c in self.calls if c[0] == "linear")
        if n_linear == 1 and self.fail_call_A:
            raise RuntimeError("stand-in: the program_config does not fit the shape (call A)")
        timed = n_linear > ob.WARM_CALLS + 1                 # calls A, B and WARM_CALLS - 1 warm calls are untimed
        if not self.no_cache:
            pc = kw.get("program_config")
            self.cache.add(f"timed call {n_linear}" if timed and self.grow_in_loop
                           else self.auto if pc is None else _key(_plain(pc)))
            if self.bias_add:
                self.cache.add("separate bias add")
        if n_linear in (1, 2):
            self._fire(("call_A", "call_B")[n_linear - 1])
        if timed and n_linear == ob.WARM_CALLS + 3:
            self._fire("loop")
        out = (_L1Tensor if self.output_l1 else _Tensor)(torch.empty(*a.shape[:-1], b.shape[-1]), kw["dtype"],
                                                         nt.TILE_LAYOUT)
        self.pending[out] = (a, b, kw)
        self.made.append(out)
        return out

    def to_torch(self, t, **kw):
        SEQ.append(("read",))
        self._fire("read")
        a, b, lin_kw = self.pending[t]
        return nt.to_torch(nt.linear(a, b, **lin_kw), **kw)

    def deallocate(self, t, force=True):
        SEQ.append(("free",))
        self.pending.pop(t, None)
        nt.deallocate(t, force)


class _Clock:
    """``ob.time`` for one test: the ``perf_counter`` reads of ``_call_window`` go to SEQ as ("t",)."""

    def __getattr__(self, name):
        return getattr(time, name)

    def perf_counter(self):
        if sys._getframe(1).f_code.co_name == "_call_window":
            SEQ.append(("t",))
        return time.perf_counter()


class _Signals:
    """``ob.signal`` for one test: the driver's ``signal.signal`` calls for SIGINT go to SEQ as ("sigint", handler)."""

    def __getattr__(self, name):
        return getattr(signal, name)

    def signal(self, signum, handler):
        if signum == signal.SIGINT:
            SEQ.append(("sigint", handler))
        return signal.signal(signum, handler)


@pytest.fixture
def driver_env(monkeypatch, tmp_path):
    ppid = os.getppid()
    lock = tmp_path / "BOARD.lock"
    lock.write_text(f"owner=hosttest pid={ppid} start=2026-12-11T12:00:00+09:00 cmd=port/device/op_bench.py\n")
    monkeypatch.setattr(ob.gd, "LOCK", str(lock))
    monkeypatch.setattr(ob.gd, "gpu_compute_apps", lambda: ([], None))
    monkeypatch.setattr(ob.gd, "allow_ptrace", lambda: None)
    monkeypatch.setattr(ob, "time", _Clock())
    monkeypatch.setenv("BOARD_LOCK_PID", str(ppid))
    for k in [k for k in os.environ if k.startswith("VGGT_FUSED_") or k in ob.gd.REFUSED_ENV]:
        monkeypatch.delenv(k)
    SEQ.clear()
    saved = signal.getsignal(signal.SIGINT)
    signal.signal(signal.SIGINT, signal.default_int_handler)     # as board_run.sh starts the program
    yield tmp_path
    signal.signal(signal.SIGINT, saved)
    SEQ.clear()


def _main(env, monkeypatch, stand_in, argv):
    monkeypatch.setitem(sys.modules, "ttnn", stand_in)
    out = env / "r.json"
    rc = ob.main([*argv, "--out", str(out)])
    assert signal.getsignal(signal.SIGINT) == signal.SIG_IGN      # the clean-up ignores SIGINT
    return rc, (json.loads(out.read_text()) if out.exists() else None)


def _linear_calls(t):
    return [c for c in t.calls if c[0] == "linear"]


def _assert_windows(n_calls):
    """Every linear: (sync, t0) right before, (t_ret, sync, t1) right after; an output is freed (or, the last one,
    read and freed) only after t1; then the clean-up frees input, weight, bias and closes the device under SIG_IGN."""
    T = ("t",)
    idx = [i for i, e in enumerate(SEQ) if e == ("linear",)]
    assert len(idx) == n_calls, len(idx)
    for k, i in enumerate(idx):
        assert SEQ[i - 2:i] == [("sync",), T], SEQ[i - 2:i]
        assert SEQ[i + 1:i + 4] == [T, ("sync",), T], SEQ[i + 1:i + 4]
        if k < n_calls - 1:
            assert SEQ[i + 4:i + 6] == [("free",), ("sync",)], SEQ[i + 4:i + 6]
    assert SEQ[idx[-1] + 4:] == [("read",), ("free",)] + [("free",)] * 3 + [("close", True)], SEQ[idx[-1] + 4:]


TOP_FIELDS = ("schema", "argv", "start", "end", "exit_code", "interrupted", "all_ok", "status", "fail_reasons", "git",
              "env", "host", "phases_s", "device", "shape", "repeat", "data", "call", "compute_kernel_config",
              "tensors", "program_config", "warm", "loadavg_before_timing", "gpu_compute_apps_before_timing",
              "timing_valid", "times_ms", "host_return_ms", "min_ms", "median_ms", "host_return_median_ms", "accuracy",
              "checks")
PC_FIELDS = ("mode", "config_file", "reference_file", "constructed", "used", "how_obtained", "how_obtained_note",
             "cache_entries", "auto_equals_config")


# ---------------------------------------------------------------------------- T7 clean runs

@pytest.mark.parametrize("mode", ("auto", "config"))
@pytest.mark.parametrize("shape", tuple(ob.SHAPES))
def test_happy_path(driver_env, monkeypatch, shape, mode):
    ref = _ref_doc(shape)
    t = StandIn(auto=_key(ref))
    repeat = 3
    argv = ["--shape", shape, "--repeat", str(repeat)]
    if mode == "config":
        argv += ["--config", os.path.join("port", "device", "op_bench_configs", f"p5_auto_{shape}.json")]
    rc, r = _main(driver_env, monkeypatch, t, argv)
    assert rc == 0 and r["exit_code"] == 0 and r["all_ok"] is True and r["status"] == "pass", r.get("error")
    for f in TOP_FIELDS:
        assert f in r, f
    assert "error" not in r and "cleanup_errors" not in r
    assert len(t.opened) == 1 and t.closed == t.opened and t.leaked_at_close == []
    assert t.open_kw == [{"device_id": 0, "l1_small_size": 64 << 10, "trace_region_size": 1536 << 20}]
    n_calls = ob.WARM_CALLS + 1 + repeat
    _assert_windows(n_calls)
    assert r["schema"] == "opt0-op-bench/1" and r["shape"] == shape and r["repeat"] == repeat
    assert r["device"] == {"arch": "numeric_ttnn", "grid": [11, 10], "l1_small_size": 64 << 10,
                           "trace_region_size": 1536 << 20}

    # data (D5): seed 0, one generator, input / weight / bias in that order, bf16-rounded before the upload
    B, M = ob.SHAPES[shape]
    g = torch.Generator().manual_seed(0)
    h = torch.randn(B, M, 4096, generator=g)
    w = torch.randn(4096, 1024, generator=g) / 64
    b = 0.1 * torch.randn(1024, generator=g)
    up = [c for c in t.calls if c[0] == "from_torch"]
    assert len(up) == 3
    for (_, args, kw, _), want in zip(up, (h, w, b.reshape(1, 1, 1024))):
        assert args[0].dtype == torch.bfloat16 and torch.equal(args[0], want.to(torch.bfloat16))
        assert kw == {"dtype": nt.bfloat16, "layout": nt.TILE_LAYOUT, "device": t.opened[0]}
    assert r["data"] == ob.DATA and r["data"]["seed"] == 0

    # tensors: rank 3 input / output, tile padding, dtypes, all DRAM interleaved
    tens = r["tensors"]
    assert tens["input"]["shape"] == [B, M, 4096] and tens["input"]["padded_shape"] == [B, _pad(M), 4096]
    assert tens["weight"]["shape"] == tens["weight"]["padded_shape"] == [4096, 1024]
    assert tens["bias"]["shape"] == [1, 1, 1024] and tens["bias"]["padded_shape"] == [1, 32, 1024]
    assert tens["output"]["shape"] == [B, M, 1024] and tens["output"]["padded_shape"] == [B, _pad(M), 1024]
    assert tens["output"]["dtype"] == str(nt.float32) and tens["input"]["dtype"] == str(nt.bfloat16)
    assert all(v["memory_config"] == nt.DRAM_MEMORY_CONFIG for v in tens.values())

    # the calls: A (measured), B (other), warm (measured), timed (measured); same tensors and kernel config each time
    (kc,) = [c for c in t.calls if c[0] == "init_device_compute_kernel_config"]
    assert kc[2] == r["compute_kernel_config"]["requested"] == ob.KERNEL_CONFIG
    calls = _linear_calls(t)
    assert len(calls) == n_calls
    measured = None if mode == "auto" else ref
    other = ref if mode == "auto" else None
    for k, (_, args, kw, _) in enumerate(calls):
        assert args[0] is up[0][3] and args[1] is up[1][3]
        assert kw["bias"] is up[2][3] and kw["compute_kernel_config"] is kc[3] and kw["dtype"] is nt.float32
        want = other if k == 1 else measured
        if want is None:
            assert set(kw) == {"bias", "compute_kernel_config", "dtype"}, (k, set(kw))
        else:
            assert set(kw) == {"bias", "compute_kernel_config", "dtype", "program_config"}, (k, set(kw))
            assert _plain(kw["program_config"]) == {"class": ref["class"], "fields": ref["fields"]}
    assert r["call"] == {"op": "ttnn.linear", "kwargs": list(calls[-1][2]), "dtype": "float32"}
    labels = ["auto", "explicit"] if mode == "auto" else ["explicit", "auto"]
    assert r["warm"]["calls"] == [f"A:{labels[0]}", f"B:{labels[1]}"] + [f"warm:{labels[0]}"] * (ob.WARM_CALLS - 1)
    assert len(r["warm"]["untimed_ms"]) == ob.WARM_CALLS + 1
    assert r["warm"]["first_call_s"] == round(r["warm"]["untimed_ms"][0] / 1e3, 3)

    # timing
    assert len(r["times_ms"]) == len(r["host_return_ms"]) == repeat
    assert r["min_ms"] == min(r["times_ms"]) and r["median_ms"] == statistics.median(r["times_ms"])
    assert r["host_return_median_ms"] == statistics.median(r["host_return_ms"])
    assert isinstance(r["timing_valid"], bool) and r["gpu_compute_apps_before_timing"] == []

    # the program_config record
    pc = r["program_config"]
    for f in PC_FIELDS:
        assert f in pc, f
    assert pc["cache_entries"] == {"before": 0, "after_call_A": 1, "after_call_B": 1, "after_timed_loop": 1}
    assert pc["auto_equals_config"] is True and pc["used"] == {"class": ref["class"], "fields": ref["fields"]}
    with open(_ref_path(shape), "rb") as f:
        rec = {"path": os.path.join("port", "device", "op_bench_configs", f"p5_auto_{shape}.json"),
               "sha256": hashlib.sha256(f.read()).hexdigest(), "given": ref}
    if mode == "auto":
        assert pc["mode"] == "auto" and pc["reference_file"] == rec and pc["config_file"] is None
        assert pc["how_obtained"] == ob.HOW_IDENTIFIED == "identified by program-cache identity"
        assert "not extracted" in pc["how_obtained_note"] and rec["path"] in pc["how_obtained_note"]
    else:
        assert pc["mode"] == "config" and pc["config_file"] == rec and pc["reference_file"] is None
        assert pc["how_obtained"] == ob.HOW_GIVEN == "passed with --config"
    con = pc["constructed"]
    assert con["class"] == ref["class"] and con["fields_readback"] == ref["fields"]
    assert json.loads(con["to_json"]) == {"class": ref["class"], "fields": ref["fields"]}
    assert ref["class"] in con["repr"]
    names = [c["name"] for c in r["checks"]]
    assert names == ["tensor.input", "tensor.weight", "tensor.bias", "tensor.output",
                     "program_cache.call_A_added_one_entry", "program_cache.no_compile_in_timed_loop"] + (
                         ["program_config.identified"] if mode == "auto" else [])

    # accuracy (D4): the exact fake matches the bf16-operand reference up to fp32 summation order; the fp32-original
    # reference shows the bf16 rounding of the inputs (so the two are not swapped)
    acc = r["accuracy"]
    assert acc["output_from"] == "last timed call" and acc["primary"] == "ref_bf16_operands"
    bf, orig = acc["ref_bf16_operands"], acc["ref_fp32_originals"]
    assert bf["pcc64"] == pytest.approx(1.0, abs=1e-12) and bf["max_abs_err"] < 1e-5
    assert 1e-4 < orig["max_abs_err"] < 0.1 and 0.999 < orig["pcc64"] < bf["pcc64"]


# ---------------------------------------------------------------------------- T8 identity branches, other checks

CHECK_CASES = {
    # case: (mode, StandIn options, rc, auto_equals_config, how_obtained, failing checks)
    "auto_differs": ("auto", {"auto": "another config"}, 1, False, ob.HOW_UNKNOWN, ["program_config.identified"]),
    "no_cache": ("auto", {"no_cache": True}, 1, None, ob.HOW_UNKNOWN,
                 ["program_cache.call_A_added_one_entry", "program_config.identified"]),
    "two_entries": ("auto", {"bias_add": True}, 1, None, ob.HOW_UNKNOWN,
                    ["program_cache.call_A_added_one_entry", "program_config.identified"]),
    "config_auto_differs": ("config", {"auto": "another config"}, 0, False, ob.HOW_GIVEN, []),
    "config_two_entries": ("config", {"bias_add": True}, 1, None, ob.HOW_GIVEN,
                           ["program_cache.call_A_added_one_entry"]),
    "compile_in_loop": ("auto", {"grow_in_loop": True}, 1, True, ob.HOW_IDENTIFIED,
                        ["program_cache.no_compile_in_timed_loop"]),
    "output_in_l1": ("auto", {"output_l1": True}, 1, True, ob.HOW_IDENTIFIED, ["tensor.output"]),
}
A_ADDED = {"no_cache": 0, "two_entries": 2, "config_two_entries": 2}     # entries call A adds (default 1)


@pytest.mark.parametrize("case", tuple(CHECK_CASES))
def test_check_branches(driver_env, monkeypatch, case):
    mode, opts, want_rc, equal, how, failing = CHECK_CASES[case]
    shape = "1x1x689"
    ref = _ref_doc(shape)
    t = StandIn(**{"auto": _key(ref), **opts})
    argv = ["--shape", shape, "--repeat", "2"] + (["--config", _ref_path(shape)] if mode == "config" else [])
    rc, r = _main(driver_env, monkeypatch, t, argv)
    pc = r["program_config"]
    assert rc == want_rc and r["exit_code"] == want_rc and r["all_ok"] is (want_rc == 0), r.get("error")
    assert pc["auto_equals_config"] is equal and pc["how_obtained"] == how
    assert t.closed == t.opened and t.leaked_at_close == [] and "accuracy" in r
    assert [c["name"] for c in r["checks"] if not c["ok"]] == failing
    a_added = A_ADDED.get(case, 1)
    n = pc["cache_entries"]                                  # the raw counts are kept
    assert n["before"] == 0 and n["after_call_A"] == a_added
    (c,) = [c for c in r["checks"] if c["name"] == "program_cache.call_A_added_one_entry"]
    assert c["value"] == a_added and c["threshold"] == 1 and c["ok"] is (a_added == 1)
    if how == ob.HOW_UNKNOWN:
        assert pc["used"] is None and pc["how_obtained_note"] in r["fail_reasons"]
        assert (f"added {a_added} program-cache entries, not exactly one" in pc["how_obtained_note"]) is (
            a_added != 1)
    else:
        assert pc["used"] == {"class": ref["class"], "fields": ref["fields"]}


@pytest.mark.parametrize("mode", ("auto", "config"))
@pytest.mark.parametrize("a_added", (0, 1, 2))
def test_identify_needs_exactly_one_entry(mode, a_added):
    """``identify``: call A must add exactly one program-cache entry (the fc2 program, bias fused).  With 0, or 2 (a
    separate bias add), ``auto_equals_config`` is null and auto mode is "unknown" although call B added nothing; the
    counts are left as they are."""
    rec = ob.load_config(_ref_path("1x1x689"))
    counts = {"before": 3, "after_call_A": 3 + a_added, "after_call_B": 3 + a_added}
    pc = {"cache_entries": dict(counts), "reference_file": rec if mode == "auto" else None,
          "config_file": rec if mode == "config" else None}
    ob.identify(pc, mode == "auto")
    assert pc["cache_entries"] == counts
    given = {"class": rec["given"]["class"], "fields": rec["given"]["fields"]}
    if mode == "config":
        assert pc["how_obtained"] == ob.HOW_GIVEN and pc["used"] == given
        assert pc["auto_equals_config"] is (True if a_added == 1 else None)
    elif a_added == 1:
        assert pc["auto_equals_config"] is True and pc["how_obtained"] == ob.HOW_IDENTIFIED and pc["used"] == given
    else:
        assert pc["auto_equals_config"] is None and pc["how_obtained"] == ob.HOW_UNKNOWN and pc["used"] is None
        assert f"added {a_added} program-cache entries, not exactly one" in pc["how_obtained_note"]


# ---------------------------------------------------------------------------- errors on the open device

def test_error_at_call_A(driver_env, monkeypatch):
    """An error ttnn reports at call A (e.g. a config that does not fit the shape): rc 3, the report written with
    ``error`` / ``traceback``, the three uploads freed and the device closed."""
    t = StandIn(auto=_key(_ref_doc("1x1x689")), fail_call_A=True)
    rc, r = _main(driver_env, monkeypatch, t, ["--shape", "1x1x689", "--repeat", "2"])
    assert rc == 3 and r["exit_code"] == 3 and r["all_ok"] is False and r["interrupted"] is False
    assert r["error"] == "RuntimeError: stand-in: the program_config does not fit the shape (call A)"
    assert "RuntimeError" in r["traceback"] and "fc2_call" in r["traceback"]
    assert len(t.opened) == 1 and t.closed == t.opened and t.leaked_at_close == [] and len(t.made) == 3
    assert len(_linear_calls(t)) == 1 and SEQ[-4:] == [("free",)] * 3 + [("close", True)], SEQ[-4:]
    assert "device" in r and "accuracy" not in r and r["warm"]["calls"] == [] and r["times_ms"] == []


def test_error_in_accuracy(driver_env, monkeypatch):
    """An exception while the accuracy is computed (step 9, on the host): rc 3, recorded as ``accuracy.error``; the
    device was closed before the accuracy started."""
    def failing_pcc64(a, b):
        SEQ.append(("pcc64",))
        raise ValueError("stand-in: pcc64 failed")

    monkeypatch.setattr(omega_metrics, "pcc64", failing_pcc64)
    t = StandIn(auto=_key(_ref_doc("1x1x689")))
    rc, r = _main(driver_env, monkeypatch, t, ["--shape", "1x1x689", "--repeat", "2"])
    assert rc == 3 and r["exit_code"] == 3 and r["all_ok"] is False and r["interrupted"] is False
    assert r["accuracy"] == {"error": "ValueError: stand-in: pcc64 failed"} and "error" not in r
    assert r["status"] == "pass"                            # the device checks passed; the accuracy error gives rc 3
    assert t.closed == t.opened and t.leaked_at_close == []
    assert SEQ.index(("close", True)) < SEQ.index(("pcc64",)), SEQ[-6:]


# ---------------------------------------------------------------------------- T10 the watchdog's SIGINT

@pytest.mark.parametrize("where", ("open", "upload", "call_A", "call_B", "loop", "read"))
def test_interrupt(driver_env, monkeypatch, where):
    """The watchdog's SIGINT at each stage of the device phase (``StandIn`` ``event``): rc 130, ``interrupted``,
    the JSON written, every device tensor freed and the device closed under SIG_IGN, no accuracy."""
    t = StandIn(auto=_key(_ref_doc("1x1x689")), event=where)
    rc, r = _main(driver_env, monkeypatch, t, ["--shape", "1x1x689", "--repeat", "5"])
    assert t.event is None, "the injected SIGINT never fired"
    assert rc == 130 and r["exit_code"] == 130 and r["interrupted"] is True and r["all_ok"] is False
    assert len(t.opened) == 1 and t.closed == t.opened and t.leaked_at_close == []
    assert SEQ[-1] == ("close", True)
    assert "accuracy" not in r and "error" not in r
    uploads = [c for c in t.calls if c[0] == "from_torch"]
    if where == "open":
        assert "device" not in r and uploads == [] and _linear_calls(t) == []
    elif where == "upload":
        assert len(uploads) == 1 and len(t.made) == 1 and _linear_calls(t) == [] and r["tensors"] == {}
    elif where in ("call_A", "call_B"):
        k = 1 if where == "call_A" else 2
        assert len(_linear_calls(t)) == k and r["warm"]["calls"] == ["A:auto"][:k - 1] and r["times_ms"] == []
    elif where == "loop":
        assert len(r["times_ms"]) == 1 and len(_linear_calls(t)) == ob.WARM_CALLS + 3
    else:
        assert len(r["times_ms"]) == 5 and "output" in r["tensors"] and SEQ.count(("read",)) == 1
        assert r["program_config"]["cache_entries"]["after_timed_loop"] == 1


def test_inherited_sigint_ignore_is_restored(driver_env, monkeypatch, capsys):
    """An inherited SIG_IGN for SIGINT is replaced by the default handler before the device opens, so the watchdog's
    SIGINT still stops the run (here inside the timed loop: rc 130)."""
    monkeypatch.setattr(ob, "signal", _Signals())
    signal.signal(signal.SIGINT, signal.SIG_IGN)                # as inherited from a parent that ignores SIGINT
    t = StandIn(auto=_key(_ref_doc("1x1x689")), event="loop")
    rc, r = _main(driver_env, monkeypatch, t, ["--shape", "1x1x689", "--repeat", "5"])
    assert "SIGINT was ignored at start (inherited); default handler restored" in capsys.readouterr().out
    i = SEQ.index(("open",))
    before = [e[1] for e in SEQ[:i] if e[0] == "sigint"]
    assert len(before) == 2 and before[0] is signal.default_int_handler, before   # restored, then the open hold
    assert SEQ[i + 1] == ("sigint", signal.default_int_handler), SEQ[i + 1]       # the hold gives the default back
    assert t.event is None and rc == 130 and r["interrupted"] is True and t.closed == t.opened


# ---------------------------------------------------------------------------- T6 the call pinned to the port

@pytest.mark.parametrize("program_config", (None, "sentinel"))
def test_call_pinned_to_the_port(program_config):
    """``fc2_call`` = ``TtVggtOmega._linear(..., fp32_out=True, program_config=X)`` (same op, same positional
    arguments, same keywords and values), ``kernel_config`` = the port's ``kcfg_hifi4`` call, ``upload_bf16`` = the
    port's ``_bf16`` (input, weight; bias with shape (1, 1, -1))."""
    pc = object() if program_config == "sentinel" else None
    rec = StandIn()
    dev = _Device(rec.cache)
    port = tvo.TtVggtOmega(dry._model(), dev, tvo.FusedConfig({}), parts=(), ttnn_module=rec)

    (port_kc,) = [c for c in rec.calls if c[0] == "init_device_compute_kernel_config" and c[3] is port.kcfg_hifi4]
    ob.kernel_config(rec, dev)
    ours_kc = rec.calls[-1]
    assert ours_kc[:3] == port_kc[:3], (ours_kc[:3], port_kc[:3])

    data = ob.host_data(torch, 2, 40)
    rec.calls.clear()
    ours = [ob.upload_bf16(rec, dev, data["h_bf"]), ob.upload_bf16(rec, dev, data["w_bf"]),
            ob.upload_bf16(rec, dev, data["b_bf"].reshape(1, 1, -1))]
    for t, shape in ((data["h"], None), (data["w"], None), (data["b"], (1, 1, -1))):     # the port's own uploads
        port._bf16(t, shape)
    assert len(rec.calls) == 6 and {c[0] for c in rec.calls} == {"from_torch"}
    for (_, a1, k1, _), (_, a2, k2, _) in zip(rec.calls[:3], rec.calls[3:]):
        assert len(a1) == len(a2) == 1 and a1[0].dtype == a2[0].dtype == torch.bfloat16
        assert a1[0].shape == a2[0].shape and torch.equal(a1[0], a2[0]) and a1[0].is_contiguous()
        assert k1.keys() == k2.keys() and all(k1[k] is k2[k] for k in k1), (k1, k2)

    h, w, b = ours
    rec.calls.clear()
    port._linear(h, w, b, fp32_out=True, program_config=pc)
    ob.fc2_call(rec, h, w, b, port.kcfg_hifi4, pc)
    (op1, a1, k1, _), (op2, a2, k2, _) = rec.calls
    assert op1 == op2 == "linear" and len(a1) == len(a2) == 2 and a1[0] is a2[0] is h and a1[1] is a2[1] is w
    assert list(k1) == list(k2) and all(k1[k] is k2[k] for k in k1), (k1, k2)
    assert ("program_config" in k1) is (pc is not None)


# ---------------------------------------------------------------------------- T5 config validation

def test_shipped_configs_pass():
    assert set(ob.CONFIG_CLASSES) == set(FIVE) and "MatmulMultiCoreProgramConfig" in ob.NOT_CONSTRUCTIBLE
    for shape in ob.SHAPES:
        rec = ob.load_config(_ref_path(shape))
        assert rec["path"] == os.path.join("port", "device", "op_bench_configs", f"p5_auto_{shape}.json")
        doc = rec["given"]
        assert doc["format"] == ob.CONFIG_FORMAT and doc["class"] == "MatmulMultiCoreReuseMultiCastProgramConfig"
        assert "programs.csv program_id" in doc["source"] and "program_hash" in doc["source"]
    assert sorted(os.listdir(CONFIG_DIR)) == sorted(f"p5_auto_{s}.json" for s in ob.SHAPES)


def test_config_object_error_is_a_refusal(driver_env, monkeypatch):
    """A document that passes validation but that ttnn cannot build (an unknown UnaryOpType name): rc 2, the device
    is not opened, no report."""
    doc = _ref_doc("1x1x689")
    doc["fields"]["fused_activation"] = {"op_type": "NOT_AN_OP", "params": []}
    path = driver_env / "bad_op.json"
    path.write_text(json.dumps(doc))
    t = StandIn()
    rc, r = _main(driver_env, monkeypatch, t, ["--shape", "1x1x689", "--config", str(path)])
    assert rc == 2 and r is None and t.opened == [] and _linear_calls(t) == []


def _bad_doc(case):
    doc = _ref_doc("1x4x689")
    f = doc["fields"]
    if case == "unknown_class":
        doc["class"] = "MatmulFancyProgramConfig"
    elif case == "multicore_class":
        doc["class"] = "MatmulMultiCoreProgramConfig"
    elif case == "unknown_field":
        f["per_core_K"] = 1
    elif case == "missing_field":
        del f["fuse_batch"]
    elif case == "bool_for_int":
        f["in0_block_w"] = True
    elif case == "float_for_int":
        f["per_core_M"] = 3.0
    elif case == "bad_coord":
        f["compute_with_storage_grid_size"] = {"x": 11}
    elif case == "bad_range":
        f["allowed_worker_cores"] = [{"start": {"x": 0, "y": 0}}]
    elif case == "bad_activation":
        f["fused_activation"] = {"op_type": "RELU", "params": [1, 2, 3]}
    elif case == "null_not_allowed":
        f["per_core_N"] = None
    elif case == "bad_format":
        doc["format"] = "op_bench-program-config/0"
    elif case == "extra_top_key":
        doc["note"] = "x"
    return doc


BAD_CONFIGS = {  # case -> what the refusal message says
    "unknown_class": "unknown class", "multicore_class": "is not supported",
    "unknown_field": "unknown ['per_core_K']", "missing_field": "missing ['fuse_batch']",
    "bool_for_int": "fields.in0_block_w: expected an integer", "float_for_int": "fields.per_core_M: expected",
    "bad_coord": "fields.compute_with_storage_grid_size: expected", "bad_range": "fields.allowed_worker_cores:",
    "bad_activation": "fields.fused_activation: expected", "null_not_allowed": "fields.per_core_N: null",
    "bad_format": "format 'op_bench-program-config/0'", "extra_top_key": "unknown top-level keys ['note']",
    "not_json": "not JSON"}


# ---------------------------------------------------------------------------- T5 / T9 refusals in a subprocess

_SUBPROCESS = r"""
import importlib.abc, importlib.util, sys
class _NoTtnn(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name == "ttnn" or name.startswith("ttnn."):
            raise ImportError("test guard: import ttnn attempted")
        return None
sys.meta_path.insert(0, _NoTtnn())
spec = importlib.util.spec_from_file_location("op_bench", sys.argv[1])
ob = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ob)
if sys.argv[2] != "-":
    ob.gd.LOCK = sys.argv[2]
busy = sys.argv[3] == "busy"
ob.gd.gpu_compute_apps = lambda: ((["4242, python"] if busy else []), None)
ob.gd.allow_ptrace = lambda: None
try:
    rc = ob.main(sys.argv[4:])
except SystemExit as e:
    rc = e.code
print("TTNN_IMPORTED", "ttnn" in sys.modules)
sys.exit(rc)
"""


def _run_main(argv, lock="-", env_extra=None, gpu="-"):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("BOARD_", "VGGT_", "STAGE1_")) and k not in ob.gd.REFUSED_ENV}
    env.update(env_extra or {})
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    p = subprocess.run([sys.executable, "-c", _SUBPROCESS, DRIVER, lock, gpu, *argv], capture_output=True, text=True,
                       env=env, timeout=180, cwd=_R)
    return p.returncode, p.stdout + p.stderr


def _held_lock(tmp_path):
    me = str(os.getpid())                       # the subprocess's parent
    lock = tmp_path / "BOARD.lock"
    lock.write_text(f"owner=agent-OPT0 pid={me} start=2026-12-11T12:00:00+09:00 cmd=port/device/op_bench.py\n")
    return str(lock), {"BOARD_LOCK_PID": me}


@pytest.mark.parametrize("case", tuple(BAD_CONFIGS))
def test_config_refusals(tmp_path, case):
    path = tmp_path / "cfg.json"
    path.write_text("{not json" if case == "not_json" else json.dumps(_bad_doc(case)))
    lock, env = _held_lock(tmp_path)
    rc, out = _run_main(["--shape", "1x4x689", "--config", str(path), "--out", str(tmp_path / "r.json")], lock, env)
    assert rc == 2, out
    assert BAD_CONFIGS[case] in out and "refusing (rc 2, device not opened)" in out, out
    assert "TTNN_IMPORTED False" in out, out
    assert not (tmp_path / "r.json").exists(), "a refused run wrote a report"


REFUSALS = {"no_lock_env": "BOARD_LOCK_PID unset", "lock_not_ours": "is not held by pid", "gpu_busy": "GPU busy",
            "fused": "VGGT_FUSED_* set", "profiler": "['TT_METAL_DEVICE_PROFILER'] set", "bad_shape": "--shape",
            "repeat_0": "--repeat must be >= 1", "no_out": "no --out and BOARD_LOGS / BOARD_RUN_NAME unset",
            "missing_file": "config file missing"}


@pytest.mark.parametrize("case", tuple(REFUSALS))
def test_refusals(tmp_path, case):
    lock, env = _held_lock(tmp_path)
    argv = ["--shape", "1x4x689", "--out", str(tmp_path / "r.json")]
    gpu = "-"
    if case == "no_lock_env":
        env = {}
    elif case == "lock_not_ours":
        with open(lock, "w") as f:
            f.write("owner=user pid=4242 start=x cmd=y\n")
    elif case == "gpu_busy":
        gpu = "busy"
    elif case == "fused":
        env["VGGT_FUSED_ATTN"] = "sdpa"
    elif case == "profiler":
        assert "TT_METAL_DEVICE_PROFILER" in ob.gd.REFUSED_ENV
        env["TT_METAL_DEVICE_PROFILER"] = "1"
    elif case == "bad_shape":
        argv[1] = "1x2x689"
    elif case == "repeat_0":
        argv += ["--repeat", "0"]
    elif case == "no_out":
        argv = argv[:2]                              # no --out; _run_main passes no BOARD_LOGS / BOARD_RUN_NAME
        assert not {"BOARD_LOGS", "BOARD_RUN_NAME"} & set(env)
    else:
        argv += ["--config", str(tmp_path / "absent.json")]
    rc, out = _run_main(argv, lock, env, gpu)
    assert rc == 2, out
    assert REFUSALS[case] in out, out
    assert "TTNN_IMPORTED False" in out, out
    assert not (tmp_path / "r.json").exists(), "a refused run wrote a report"


def test_help_does_not_import_ttnn():
    rc, out = _run_main(["--help"])
    assert rc == 0 and "--shape" in out and "--config" in out and "--repeat" in out and "--out" in out, out
    assert "TTNN_IMPORTED False" in out, out


# ---------------------------------------------------------------------------- T11

def test_no_real_ttnn_in_this_process():
    assert "ttnn" not in sys.modules, "the op_bench host tests must not import the real ttnn"
