# Contains code derived from changh95/tt-vggt @51e97e7, test_vggt.py (Apache-2.0; see NOTICE, third_party/APACHE-2.0.txt).
# Modified (수정함) in tt-vggt-omega.
"""Host tests of ``port/device/ttvggt_runner.py`` (P-4 tt-vggt runner, design sections 4-6).  No device, no real
ttnn, no ``~/tt-vggt``: every test builds its own stand-ins in a temporary directory.

- ``template`` (module): a fake tt-vggt git repository (``tt-vggt``) whose HEAD holds ``FAKE_EXPORT``, a pristine
  export of it (``export``), a clean fake ``VGGT_REF`` git repository (namespace package ``vggt`` like the real
  clone) and a fake weights file.  ``rv.TTVGGT`` / ``COMMIT`` / ``COMMIT_SHORT`` point at the fake repository.
- ``FAKE_EXPORT``: ``test_vggt.py`` (the real import-root code, ``pcc`` / ``multi_pcc`` / ``print_result`` /
  ``_make_inputs`` / ``_PCC_KEYS``), ``torch_vggt.py`` (offline weights resolution from ``FAKE_TTVGGT_WEIGHTS``, a
  host reference model), ``ttnn_vggt.py`` (the fused branch of ``_ensure_installed`` / ``vggt_forward`` /
  ``release_device_state``) and ``ttnn_vggt_fused.py`` (``TtVggt`` with tt-vggt's control flow: ``warm`` eager-warms
  every S then captures, ``_capture`` keeps its begin/end without a SIGINT guard, ``__call__`` replays; its on-demand
  branch RAISES and is counted).  The runner's own membership checks of ``_traces`` are logged.
- ``TtnnStandIn``: ``sys.modules["ttnn"]`` for one test (open/close bookkeeping, device tensors, a trace log, a graph
  op that is eager or recorded into the open capture, memory views from the live tensors and traces, one injected
  SIGINT / error / file change; per-call distinguishable outputs, one differing call, a non-default config, a
  missing output key).  ``SEQ`` is the ordered event log (every copy with its S, every execute with its trace id
  and input S, the clean-up sync); ``_Clock`` logs the window clock reads.  Fake-export switches by environment:
  ``FAKE_TTVGGT_PEAK`` (what ``device_peak_dram_mb`` returns), ``FAKE_TTVGGT_REF_DROP`` (a reference key dropped).
- Refusals run ``main()`` in this process with an import hook that records and fails any ``import ttnn``.
"""
from __future__ import annotations

import ast
import copy
import hashlib
import importlib.abc
import importlib.util
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import types
from types import SimpleNamespace

import pytest
import torch

_R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _R not in sys.path:
    sys.path.insert(0, _R)
from models.demos.vggt_omega import metrics  # noqa: E402  (float32 pcc = test_vggt's, float64 pcc64)

RUNNER = os.path.join(_R, "port", "device", "ttvggt_runner.py")
SEQ = []
PCC_KEYS = ("depth", "depth_conf", "world_points", "world_points_conf", "pose_enc")


def _load_runner():
    saved = sys.dont_write_bytecode
    spec = importlib.util.spec_from_file_location("ttvggt_runner_under_test", RUNNER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.dont_write_bytecode = saved          # the runner sets it for its own process; not for this one
    return mod


rv = _load_runner()

# ---------------------------------------------------------------------------- the fake export

FAKE_TEST_VGGT = '''"""Fake tt-vggt test_vggt.py (runner host tests)."""
from __future__ import annotations

import os
import sys

_CODE_ROOT = os.path.dirname(os.path.abspath(__file__))
if _CODE_ROOT not in sys.path:
    sys.path.insert(0, _CODE_ROOT)
_VGGT_REF = os.environ.get("VGGT_REF")
if _VGGT_REF and _VGGT_REF not in sys.path:
    sys.path.insert(0, _VGGT_REF)

import torch  # noqa: E402

from models.demos.vggt.reference import torch_vggt as _tsv  # noqa: E402
from models.demos.vggt.reference.torch_vggt import load_vggt  # noqa: E402


def pcc(a, b):
    a = a.float().flatten()
    b = b.float().flatten()
    a = a - a.mean()
    b = b - b.mean()
    denom = (a.norm() * b.norm()).item()
    if denom == 0:
        return 0.0
    return float((a @ b).item() / denom)


def multi_pcc(ref, out, keys):
    _tsv.CALLS.append(("multi_pcc", tuple(keys)))
    scores = {}
    for k in keys:
        if k in ref and k in out and isinstance(ref[k], torch.Tensor) and isinstance(out[k], torch.Tensor):
            scores[k] = pcc(ref[k], out[k])
    if not scores:
        return 0.0, scores
    return min(scores.values()), scores


def device_peak_dram_mb(device):
    _tsv.CALLS.append(("peak",))
    return float(os.environ.get("FAKE_TTVGGT_PEAK", "123.0"))


def print_result(layer, pcc_val, latency_ms, status, peak_dram_mb=0.0, per_key_pcc=None, seq=1):
    _tsv.CALLS.append(("print_result", layer, pcc_val, latency_ms, status, peak_dram_mb, dict(per_key_pcc or {}), seq))
    print(f"--- layer: {layer}\\npcc: {pcc_val:.4f}\\nlatency_ms: {latency_ms:.2f}\\nstatus: {status}\\n---")


def _make_inputs(batch, seq, img_size, seed=0):
    _tsv.CALLS.append(("make_inputs", batch, seq, img_size))
    torch.manual_seed(seed)
    return torch.rand(batch, seq, 3, 8, 8)


_PCC_KEYS = ("depth", "depth_conf", "world_points", "world_points_conf", "pose_enc")
'''

FAKE_TORCH_VGGT = '''"""Fake torch_vggt.py: offline weights from FAKE_TTVGGT_WEIGHTS, a host reference model."""
import os
from pathlib import Path

from models.demos.vggt.tt import fused_tables as ft

CALLS = []


def weights_revision():
    return os.environ.get("TT_WEIGHTS_REVISION") or None


def resolve_weights_path(filename="model.safetensors"):
    p = os.environ.get("FAKE_TTVGGT_WEIGHTS", "")
    if not p or not os.path.exists(p):
        raise FileNotFoundError(f"fake: {filename} is not in the cache")
    return Path(p)


class _Ref:
    def __call__(self, images):
        out = ft.heads(images[0].float())
        out["images"] = images
        out.pop(os.environ.get("FAKE_TTVGGT_REF_DROP", ""), None)
        return out


def load_vggt(eval_mode=True, enable_track=None, weights_path=None):
    CALLS.append(("load_vggt", eval_mode))
    resolve_weights_path()
    return _Ref()
'''

FAKE_FUSED_TABLES = '''"""Fake fused_tables.py: the knob readers and the fake heads."""
import os

import torch


def fused_enabled(env=None):
    env = os.environ if env is None else env
    raw = str(env.get("TT_FUSED", "1")).strip().lower()
    return (raw or "1") in ("1", "true", "yes", "on")


def trace_region_bytes(env=None):
    return 1536 * 1024 * 1024 if fused_enabled(env) else 0


def l1_small_bytes(env=None):
    return 64 * 1024 if fused_enabled(env) else 32 * 1024


def heads(raw):
    x = raw.permute(0, 2, 3, 1).unsqueeze(0)
    return {"depth": 1000.0 + x[..., :1], "depth_conf": 1.0 + x[..., 1], "world_points": x,
            "world_points_conf": 2.0 + x[..., 2],
            "pose_enc": torch.cat([raw.mean(dim=(2, 3)), raw.std(dim=(2, 3)), raw.amax(dim=(2, 3))], dim=1)[None]}
'''

FAKE_TTNN_VGGT = '''"""Fake ttnn_vggt.py: the fused branch of tt-vggt's entry points (51e97e7 control flow)."""
import torch

_CACHED_MODEL = None
_INSTALL_DONE = {}
_FUSED_ACTIVE = None
_FUSED_MODEL = None


def _get_model():
    global _CACHED_MODEL
    if _CACHED_MODEL is None:
        from models.demos.vggt.reference.torch_vggt import load_vggt
        _CACHED_MODEL = load_vggt(eval_mode=True)
    return _CACHED_MODEL


def fused_enabled():
    if _FUSED_ACTIVE is not None:
        return bool(_FUSED_ACTIVE)
    from models.demos.vggt.tt.fused_tables import fused_enabled as _read
    return _read()


def trace_region_bytes():
    from models.demos.vggt.tt.fused_tables import trace_region_bytes as _b
    return _b()


def l1_small_bytes():
    from models.demos.vggt.tt.fused_tables import l1_small_bytes as _b
    return _b()


def fused_model():
    return _FUSED_MODEL


def _ensure_installed(device, prewarm_seqs=(1,), s_canon=None):
    global _FUSED_ACTIVE, _FUSED_MODEL
    if _INSTALL_DONE.get(id(device)):
        return
    import ttnn
    ttnn.ev(("ensure_installed", tuple(prewarm_seqs)))
    model = _get_model()
    if _FUSED_ACTIVE is None:
        from models.demos.vggt.tt.fused_tables import fused_enabled as _read_knob
        _FUSED_ACTIVE = bool(_read_knob())
    from models.demos.vggt.tt.ttnn_vggt_fused import TtVggt
    seqs = tuple(prewarm_seqs or (1,))
    if _FUSED_MODEL is None:
        _FUSED_MODEL = TtVggt(model, device)
    _INSTALL_DONE[id(device)] = True
    _FUSED_MODEL.warm(seqs)


def vggt_forward(images, device=None, query_points=None, prewarm_seqs=(1,)):
    import ttnn
    ttnn.ev(("vggt_forward", int(images.shape[1])))
    if device is None:
        raise RuntimeError("ttnn device handle required")
    _ensure_installed(device, prewarm_seqs=prewarm_seqs)
    with torch.no_grad():
        return _FUSED_MODEL(images)


def release_device_state():
    global _CACHED_MODEL, _FUSED_ACTIVE, _FUSED_MODEL
    import ttnn
    ttnn.ev(("release_device_state",))
    released = 0
    if _FUSED_MODEL is not None:
        try:
            released += _FUSED_MODEL.release()
        finally:
            _FUSED_MODEL = None
    _FUSED_ACTIVE = None
    _INSTALL_DONE.clear()
    _CACHED_MODEL = None
    return released
'''

FAKE_FUSED = '''"""Fake ttnn_vggt_fused.py: TtVggt with tt-vggt's control flow; the on-demand branch raises."""
import os
import sys

import torch

from models.demos.vggt.tt import fused_tables as ft


class FusedConfig:
    def __init__(self, env=None):
        env = os.environ if env is None else env
        self.trace_mode = str(env.get("VGGT_FUSED_TRACE", "multi")) or "multi"
        self.attn = str(env.get("VGGT_FUSED_ATTN", "matmul")) or "matmul"

    def as_dict(self):
        return {"trace": self.trace_mode, "attn": self.attn}


class _Traces(dict):
    def __contains__(self, S):
        if sys._getframe(1).f_code.co_filename.endswith("ttvggt_runner.py"):
            import ttnn
            ttnn.ev(("contains", S))
        return dict.__contains__(self, S)


class TtVggt:
    def __init__(self, ref_model, device, cfg=None):
        import ttnn
        self.ttnn = ttnn
        self.model = ref_model
        self.device = device
        self.cfg = cfg or FusedConfig()
        if ttnn.odd_knobs:
            self.cfg.attn = "sdpa"
        self.weights = ttnn.to_device(ttnn.from_torch(torch.ones(4), dtype=ttnn.float32, layout=ttnn.TILE_LAYOUT),
                                      device)
        self._per_s = {}
        self._traces = _Traces()
        self._capturing = False
        ttnn.fm = self

    @staticmethod
    def _free(*ts):
        import ttnn
        for t in ts:
            if t is not None:
                ttnn.deallocate(t)

    def _graph(self, x_in, S):
        return {"raw": self.ttnn.graph_op(x_in)}

    @staticmethod
    def _flat_outs(outs):
        return list(outs.values())

    def host_embed(self, images):
        self.ttnn.ev(("embed",))
        return images[0].float().clone()

    def host_input(self, tokens):
        self.ttnn.ev(("hin",))
        return self.ttnn.from_torch(tokens, dtype=self.ttnn.float32, layout=self.ttnn.ROW_MAJOR_LAYOUT)

    def _read(self, outs):
        return {k: self.ttnn.to_torch(v).float() for k, v in outs.items()}

    def _finish(self, got, images, S):
        self.ttnn.ev(("finish",))
        preds = ft.heads(got["raw"])
        preds["images"] = images
        preds.pop(self.ttnn.drop_key, None)
        return preds

    def _eager_warm(self, S):
        ttnn = self.ttnn
        self._per_s[S] = True
        x_in = ttnn.to_device(self.host_input(torch.zeros(S, 3, 8, 8)), self.device)
        outs = self._graph(x_in, S)
        self._finish(self._read(outs), torch.zeros(1, S, 3, 8, 8), S)
        self._free(*self._flat_outs(outs), x_in)
        ttnn.synchronize_device(self.device)

    def _capture(self, S):
        ttnn = self.ttnn
        dev_in = ttnn.to_device(self.host_input(torch.zeros(S, 3, 8, 8)), self.device)
        if not self._traces:
            outs = self._graph(dev_in, S)
            ttnn.synchronize_device(self.device)
            self._free(*self._flat_outs(outs))
        self._capturing = True
        try:
            tid = ttnn.begin_trace_capture(self.device, cq_id=0)
            outs = self._graph(dev_in, S)
            ttnn.end_trace_capture(self.device, tid, cq_id=0)
        finally:
            self._capturing = False
        ttnn.synchronize_device(self.device)
        self._traces[S] = {"tid": tid, "in": dev_in, "outs": outs}

    def _release_trace(self, S):
        tr = self._traces.pop(S, None)
        if tr is None:
            return
        self.ttnn.release_trace(self.device, tr["tid"])
        self._free(*self._flat_outs(tr["outs"]), tr["in"])

    def warm(self, seqs):
        seqs = tuple(sorted(set(int(s) for s in seqs)))
        for S in seqs:
            self._eager_warm(S)
        if self.cfg.trace_mode == "multi":
            for S in seqs:
                if S != self.ttnn.skip_capture:
                    self._capture(S)

    def __call__(self, images):
        ttnn = self.ttnn
        S = int(images.shape[1])
        ttnn.ev(("call", S))
        host_in = self.host_input(self.host_embed(images))
        if S not in self._traces:
            ttnn.on_demand.append(S)
            raise RuntimeError(f"fake tt-vggt: on-demand path for S={S} (eager warm-up / recapture, traces live)")
        tr = self._traces[S]
        ttnn.copy_host_to_device_tensor(host_in, tr["in"], cq_id=0)
        ttnn.execute_trace(self.device, tr["tid"], cq_id=0, blocking=False)
        out = self._finish(self._read(tr["outs"]), images, S)
        ttnn.ev(("call_end", S))
        return out

    def release(self):
        n = 0
        for S in list(self._traces):
            self._release_trace(S)
            n += 1
        self._free(self.weights)
        del self.weights, self._per_s
        return n + 2
'''

FAKE_EXPORT = {
    "README.md": "fake export of the runner host tests\n",
    "test_vggt.py": FAKE_TEST_VGGT,
    "models/demos/vggt/__init__.py": "",
    "models/demos/vggt/reference/__init__.py": "",
    "models/demos/vggt/reference/torch_vggt.py": FAKE_TORCH_VGGT,
    "models/demos/vggt/tt/__init__.py": "",
    "models/demos/vggt/tt/fused_tables.py": FAKE_FUSED_TABLES,
    "models/demos/vggt/tt/ttnn_vggt.py": FAKE_TTNN_VGGT,
    "models/demos/vggt/tt/ttnn_vggt_fused.py": FAKE_FUSED,
}
FAKE_REF = {"vggt/models/vggt.py": "VGGT = object\n", "vggt/heads/head_act.py": "activate_head = None\n"}


def _heads(raw):
    x = raw.permute(0, 2, 3, 1).unsqueeze(0)
    return {"depth": 1000.0 + x[..., :1], "depth_conf": 1.0 + x[..., 1], "world_points": x,
            "world_points_conf": 2.0 + x[..., 2],
            "pose_enc": torch.cat([raw.mean(dim=(2, 3)), raw.std(dim=(2, 3)), raw.amax(dim=(2, 3))], dim=1)[None]}


# ---------------------------------------------------------------------------- stand-ins

class FakeTensor:
    n = 0

    def __init__(self, data=None, device=None, layout=None):
        FakeTensor.n += 1
        self.id, self.data, self.device, self.layout = FakeTensor.n, data, device, layout


class _Device:
    def __init__(self, t):
        self.t = t

    def compute_with_storage_grid_size(self):
        return SimpleNamespace(x=13, y=10)

    def arch(self):
        return "Arch.BLACKHOLE"

    def enable_program_cache(self):
        self.t.program_cache += 1


def _sigign():
    return signal.getsignal(signal.SIGINT) == signal.SIG_IGN


def _device_f(x, noise, vary, k):
    """What the fake device computes from its input for the k-th execute_trace (k = 0: an eager graph op)."""
    y = x + noise * torch.sin(37.0 * x)
    return y + (vary * k) * torch.cos(11.0 * x) if vary else y


class TtnnStandIn:
    """``sys.modules["ttnn"]`` for one test.  ``traces`` = live traces {tid: [(out, src)]}, ``capturing`` = the tid
    of an open capture; a graph op outside a capture computes ``_device_f(x, noise, vary, 0)`` now (counted in
    ``eager_while_live`` when a trace is live), inside one it is replayed by the k-th ``execute_trace`` as
    ``_device_f(x, noise, vary, k)`` (``vary`` != 0: every call's output differs; ``differ_exec`` = k: only the k-th
    differs).  Logged: ``("copy", S of the host input)``, ``("exec", tid, S of the trace input, blocking)``, the
    clean-up sync of ``main`` as ``("cleanup_sync", SIGINT ignored)``; a sync raises while a capture is open (as
    tt-metal).  Variants: ``odd_knobs`` (the wrapper's config is not the default), ``drop_key`` (outputs lack that key),
    ``skip_capture``.  ONE ``event``:
      open / install (2nd begin) / timed (2nd execute_trace) / decomp (1st runner sync with traces live) / release
          the watchdog's SIGINT inside that call (after its effect)
      install_raises (2nd end, after it) / release_raises (1st release_trace, before it) /
      cleanup_sync_raises (the clean-up sync)   RuntimeError
      lose_trace      the 1st execute_trace releases the trace of S=2 through the wrapper
      swap_model      the 1st execute_trace replaces ttnn_vggt._FUSED_MODEL by a copy sharing its traces
      new_file / touched   the 1st execute_trace creates / re-dates a file of the fake ~/tt-vggt"""

    float32, ROW_MAJOR_LAYOUT, TILE_LAYOUT = "float32", "ROW_MAJOR", "TILE"
    BufferType = SimpleNamespace(DRAM="DRAM", L1="L1", L1_SMALL="L1_SMALL", TRACE="TRACE")

    def __init__(self, event=None, noise=1e-3, vary=0.0, differ_exec=None):
        self.event, self.noise, self.vary, self.differ_exec = event, noise, vary, differ_exec
        self.opened, self.closed, self.open_kw = [], [], []
        self.live, self.traces, self.capturing = set(), {}, None
        self.begun, self.ended, self.released = [], [], []
        self.eager_while_live, self.on_demand, self.n_exec, self.program_cache = 0, [], 0, 0
        self.fm = self.skip_capture = self.tree = self.drop_key = None
        self.odd_knobs = False

    def ev(self, e):
        SEQ.append((e[0], _sigign()) if e[0] == "release_device_state" else e)

    def _fire(self, name):
        if self.event != name:
            return
        self.event = None
        if name.endswith("_raises"):
            raise RuntimeError(f"injected {name}")
        signal.raise_signal(signal.SIGINT)

    def open_device(self, **kw):
        dev = _Device(self)
        self.opened.append(dev)
        self.open_kw.append(kw)
        self._fire("open")
        return dev

    def close_device(self, dev):
        SEQ.append(("close", _sigign(), not self.traces and self.capturing is None))
        self.closed.append(dev)

    def get_memory_view(self, dev, bt):
        SEQ.append(("mv",))
        banks, total = {"DRAM": (8, 3882 << 20), "L1": (110, 1 << 20), "L1_SMALL": (110, 64 << 10),
                         "TRACE": (8, 192 << 20)}[bt]
        alloc = {"DRAM": 1000 * len(self.live), "TRACE": 4096 * len(self.traces)}.get(bt, 0)
        return SimpleNamespace(num_banks=banks, total_bytes_per_bank=total, total_bytes_allocated_per_bank=alloc,
                               total_bytes_free_per_bank=total - alloc, largest_contiguous_bytes_free_per_bank=total)

    def from_torch(self, t, dtype=None, layout=None, device=None):
        assert device is None, "the fake export uploads through to_device only"
        return FakeTensor(t.detach().clone(), None, layout)

    def to_device(self, t, dev):
        out = FakeTensor(t.data.clone(), dev, t.layout)
        self.live.add(out.id)
        return out

    def deallocate(self, t):
        self.live.discard(t.id)

    def to_torch(self, t):
        SEQ.append(("read",))
        return t.data.clone()

    def copy_host_to_device_tensor(self, host, dev_t, cq_id=None):
        SEQ.append(("copy", int(host.data.shape[0])))
        dev_t.data = host.data.clone()

    def synchronize_device(self, dev):
        caller = sys._getframe(1).f_code
        if caller.co_filename == RUNNER_FILE[0] and caller.co_name == "main":
            SEQ.append(("cleanup_sync", _sigign()))
            self._fire("cleanup_sync_raises")
        else:
            SEQ.append(("sync",))
        if self.capturing is not None:
            raise RuntimeError("fake tt-metal: synchronize_device while a trace capture is open")
        if self.traces and caller.co_filename == RUNNER_FILE[0] and caller.co_name != "main":
            self._fire("decomp")

    def graph_op(self, x_in):
        out = FakeTensor(None, x_in.device, "TILE")
        self.live.add(out.id)
        if self.capturing is not None:
            self.traces[self.capturing].append((out, x_in))
        else:
            self.eager_while_live += bool(self.traces)
            out.data = _device_f(x_in.data, self.noise, self.vary, 0)
        return out

    def begin_trace_capture(self, dev, cq_id=None):
        assert self.capturing is None
        tid = len(self.begun) + 1
        self.begun.append(tid)
        self.capturing, self.traces[tid] = tid, []
        if len(self.begun) == 2:
            self._fire("install")
        return tid

    def end_trace_capture(self, dev, tid, cq_id=None):
        assert self.capturing == tid
        self.capturing = None
        self.ended.append(tid)
        if len(self.ended) == 2:
            self._fire("install_raises")

    def execute_trace(self, dev, tid, cq_id=None, blocking=True):
        self.n_exec += 1
        k = self.n_exec
        SEQ.append(("exec", tid, int(self.traces[tid][0][1].data.shape[0]), blocking))
        for out, src in self.traces[tid]:
            out.data = _device_f(src.data, self.noise, self.vary, k)
            if k == self.differ_exec:
                out.data = out.data + 0.25 * torch.cos(11.0 * src.data)
        if k == 1:
            if self.event == "lose_trace":
                self.event = None
                self.fm._release_trace(2)
            elif self.event == "swap_model":
                self.event = None
                m = sys.modules[rv.TTNN_VGGT]
                m._FUSED_MODEL = copy.copy(m._FUSED_MODEL)
            elif self.event == "new_file":
                self.event = None
                with open(os.path.join(self.tree, "written_during_run.txt"), "w") as f:
                    f.write("x\n")
            elif self.event == "touched":
                self.event = None
                os.utime(os.path.join(self.tree, "README.md"))
        if k == 2:
            self._fire("timed")

    def release_trace(self, dev, tid):
        self._fire("release_raises")
        SEQ.append(("release_trace", tid))
        self.released.append(tid)
        del self.traces[tid]
        self._fire("release")


RUNNER_FILE = [rv.__file__]


class _Clock:
    """``rv.time`` for one test: the window functions' ``perf_counter`` reads go to SEQ as ("t", caller)."""

    WINDOWS = ("_e2e_call", "_decomposed_replay")

    def __getattr__(self, name):
        return getattr(time, name)

    def perf_counter(self):
        caller = sys._getframe(1).f_code.co_name
        if caller in self.WINDOWS:
            SEQ.append(("t", caller))
        return time.perf_counter()


class _TtnnGuard(importlib.abc.MetaPathFinder):
    def __init__(self):
        self.attempts = []

    def find_spec(self, name, path=None, target=None):
        if name == "ttnn" or name.startswith("ttnn."):
            self.attempts.append(name)
            raise ImportError("test guard: import ttnn attempted")
        return None


# ---------------------------------------------------------------------------- fixtures

def _git(cwd, *args):
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="t",
               GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True).stdout


def _write(root, files):
    for rel, text in files.items():
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(text)


def _repo(root, files):
    _write(root, files)
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "fake")
    return _git(root, "rev-parse", "HEAD").strip()


@pytest.fixture(scope="module")
def template(tmp_path_factory):
    base = tmp_path_factory.mktemp("ttvggt_template")
    commit = _repo(str(base / "tt-vggt"), FAKE_EXPORT)
    _write(str(base / "export"), FAKE_EXPORT)
    ref_head = _repo(str(base / "vggt_ref"), FAKE_REF)
    (base / "weights.safetensors").write_bytes(b"\0" * 1000)
    return SimpleNamespace(base=base, commit=commit, ref_head=ref_head)


def _purge():
    for k in [k for k in sys.modules if k in ("vggt", "models.demos.vggt", "omega_metrics")
              or k.startswith(("vggt.", "models.demos.vggt."))]:
        del sys.modules[k]


@pytest.fixture
def env(template, tmp_path, monkeypatch):
    base = tmp_path / "w"
    shutil.copytree(template.base, base, symlinks=True)
    tree, export, ref = base / "tt-vggt", base / "export", base / "vggt_ref"
    monkeypatch.setattr(rv, "TTVGGT", str(tree))
    monkeypatch.setattr(rv, "COMMIT", template.commit)
    monkeypatch.setattr(rv, "COMMIT_SHORT", template.commit[:7])
    ppid = os.getppid()
    lock = base / "BOARD.lock"
    lock.write_text(f"owner=hosttest pid={ppid} start=2026-12-07T23:00:00+09:00 cmd=port/device/ttvggt_runner.py\n")
    monkeypatch.setattr(rv.gd, "LOCK", str(lock))
    monkeypatch.setattr(rv.gd, "gpu_compute_apps", lambda: ([], None))
    monkeypatch.setattr(rv.gd, "allow_ptrace", lambda: None)
    monkeypatch.setattr(rv, "time", _Clock())
    drop = (*rv.MUST_BE_UNSET, *rv.td.REFUSED_ENV, *rv.gd.REFUSED_ENV, "TT_FUSED", "TT_DEVICE_ID", "TT_METAL_HOME")
    for k in [k for k in os.environ if k.startswith(("VGGT_", "BOARD_")) or k in drop]:
        monkeypatch.delenv(k)
    for k, v in {"BOARD_LOCK_PID": str(ppid), "TT_WEIGHTS_REVISION": rv.WEIGHTS_REVISION, "HF_HUB_OFFLINE": "1",
                 "VGGT_REF": str(ref), "FAKE_TTVGGT_WEIGHTS": str(base / "weights.safetensors"),
                 "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    monkeypatch.delitem(sys.modules, "ttnn", raising=False)
    for k in [k for k in sys.modules if k == "vggt" or k.startswith("vggt.")]:
        monkeypatch.delitem(sys.modules, k)
    guard = _TtnnGuard()
    monkeypatch.setattr(sys, "meta_path", [guard, *sys.meta_path])
    SEQ.clear()
    saved = signal.getsignal(signal.SIGINT)
    signal.signal(signal.SIGINT, signal.default_int_handler)      # as board_run.sh starts the program
    yield SimpleNamespace(base=base, tree=tree, export=export, ref=ref, out=base / "r.json", guard=guard,
                          commit=template.commit, ref_head=template.ref_head)
    signal.signal(signal.SIGINT, saved)
    _purge()
    SEQ.clear()


def _main(env, monkeypatch, t, argv):
    monkeypatch.setitem(sys.modules, "ttnn", t)
    t.tree = str(env.tree)
    rc = rv.main(["--export", str(env.export), *argv, "--out", str(env.out)])
    assert _sigign(), "the clean-up ignores SIGINT"
    assert env.guard.attempts == [], "the stand-in was bypassed"
    return rc, (json.loads(env.out.read_text()) if env.out.exists() else None)


def _calls():
    return sys.modules[rv.TORCH_VGGT].CALLS


def _assert_cleanup(t, live_ok=True):
    """SIGINT ignored, then synchronize_device, release_device_state(), a memory view, close_device (once), nothing
    live at the close."""
    got = [e for e in SEQ if e[0] in ("cleanup_sync", "release_device_state", "close")]
    assert got == [("cleanup_sync", True), ("release_device_state", True), ("close", True, live_ok)], got
    i, j = SEQ.index(got[1]), SEQ.index(got[2])
    assert ("mv",) in SEQ[i:j], "no memory view between the release and the close"
    assert len(t.opened) == 1 and t.closed == t.opened, "the device was not closed exactly once"


def _assert_traces(t, n):
    """n captures begun, each ended and released once, the releases after the last replay; never eager with a trace
    live, never tt-vggt's on-demand path."""
    assert len(t.begun) == n and t.ended == t.begun and sorted(t.released) == t.begun, (t.begun, t.ended, t.released)
    rel = [i for i, e in enumerate(SEQ) if e[0] == "release_trace"]
    ex = [i for i, e in enumerate(SEQ) if e[0] == "exec"]
    assert not ex or not rel or min(rel) > max(ex), "a trace was released before the last replay"
    assert t.eager_while_live == 0 and t.on_demand == [] and t.capturing is None


def _main_window(S, tid):
    T = ("t", "_e2e_call")
    return [("contains", S), T, ("vggt_forward", S), ("call", S), ("embed",), ("hin",), ("copy", S),
            ("exec", tid, S, False), ("read",), ("finish",), ("call_end", S), T]


def _decomp_window(S, tid):
    D = ("t", "_decomposed_replay")
    return [("contains", S), D, ("embed",), D, ("hin",), D, ("sync",), D, ("copy", S), ("sync",), D,
            ("exec", tid, S, False), D, ("sync",), D, ("read",), D, ("finish",), D]


TOP_FIELDS = ("schema", "argv", "start", "end", "exit_code", "interrupted", "all_ok", "git", "env", "host", "phases_s",
              "runner", "export", "vggt_ref", "weights", "ttvggt_tree", "device", "knobs", "prewarm", "install_s",
              "mem", "cases", "released")
CASE_FIELDS = ("S", "status", "warmup_ms", "latency_ms_all", "latency_ms", "repeat_identical", "pcc_min",
               "pcc_per_key", "pcc64_per_key", "pcc64_min", "pcc_keys_complete", "test_vggt_status", "decomp",
               "decomp_min", "loadavg", "timing_valid", "timing_valid_sample", "checks")


# ---------------------------------------------------------------------------- in-process runs

INVOCATIONS = {"s1_p1": ("1", "1"), "s2_p12": ("2", "1,2"), "s12_p1234": ("1,2", "1,2,3,4")}


@pytest.mark.parametrize("inv", INVOCATIONS)
def test_happy_path(env, monkeypatch, inv):
    S_arg, P_arg = INVOCATIONS[inv]
    S_list, prewarm = [int(s) for s in S_arg.split(",")], [int(s) for s in P_arg.split(",")]
    t = TtnnStandIn()
    rc, r = _main(env, monkeypatch, t, ["--S", S_arg, "--prewarm", P_arg, "--runs", "2", "--decomp", "1"])
    assert rc == 0 and r["all_ok"] is True and r["exit_code"] == 0 and r["interrupted"] is False, r.get("error")
    for f in TOP_FIELDS:
        assert f in r, f
    assert r["schema"] == "p4-ttvggt/1" and r["prewarm"] == prewarm and r["S"] == S_list and "cleanup_errors" not in r
    assert t.open_kw == [{"device_id": 0, "l1_small_size": 64 << 10, "trace_region_size": 1536 << 20}]
    assert t.program_cache == 1 and r["device"]["enable_program_cache_called"] is True
    assert [e for e in SEQ if e[0] == "ensure_installed"] == [("ensure_installed", tuple(prewarm))]
    _assert_traces(t, len(prewarm))
    _assert_cleanup(t)
    assert r["export"] == {"dir": os.path.realpath(env.export), "commit": env.commit,
                           "files_checked": len(FAKE_EXPORT), "ok": True}
    assert r["vggt_ref"] == {"path": str(env.ref), "head": env.ref_head, "clean": True}
    assert r["weights"] == {"path": str(env.base / "weights.safetensors"), "size": 1000,
                            "revision": rv.WEIGHTS_REVISION}
    assert r["knobs"] == {"trace": "multi", "attn": "matmul"} and all(c["ok"] for c in r["install_checks"])
    assert r["ttvggt_tree"]["untouched"] is True and r["ttvggt_tree"]["changed_since_start"] == []
    mem = r["mem"]
    assert {"after_open", "after_install", "after_replays", "after_release"} <= set(mem)
    assert mem["derived"] == {"trace_total": 4096 * len(prewarm), "dram_install": 1000 * (1 + 2 * len(prewarm))}
    assert mem["peak_dram_mb_test_vggt"] == mem["peak_dram_mb_test_vggt_raw"] == 123.0 and mem["peak_dram_available"]
    assert r["released"] == len(prewarm) + 2
    with open(RUNNER, "rb") as f:
        assert r["runner"] == {"path": os.path.join("port", "device", "ttvggt_runner.py"),
                               "sha256": hashlib.sha256(f.read()).hexdigest()}
    assert len(r["host"]["loadavg_at_device_phase_start"]) == 3
    assert [c["S"] for c in r["cases"]] == S_list
    for c in r["cases"]:
        for f in CASE_FIELDS:
            assert f in c, f
        assert c["status"] == "pass" and c["repeat_identical"] is True and c["test_vggt_status"] == "PASS", c
        assert len(c["latency_ms_all"]) == 2 and c["latency_ms"] == min(c["latency_ms_all"])
        assert set(c["pcc_per_key"]) == set(c["pcc64_per_key"]) == set(PCC_KEYS)
        assert len(c["decomp"]) == 1 and c["decomp"][0]["identical_to_timed"] is True
        assert set(c["decomp_min"]) == set(rv.DECOMP_FIELDS) and c["pcc_keys_complete"] is True
        assert [k["name"] for k in c["checks"]] == ["repeat_identical", "pcc_keys_complete"]
    calls = _calls()
    assert [c for c in calls if c[0] == "make_inputs"] == [("make_inputs", 1, S, 518) for S in S_list]
    assert [c for c in calls if c[0] == "multi_pcc"] == [("multi_pcc", PCC_KEYS)] * len(S_list)
    assert [c for c in calls if c[0] == "print_result"] == [
        ("print_result", "end_to_end", c["pcc_min"], c["latency_ms"], "PASS", 123.0, c["pcc_per_key"], c["S"])
        for c in r["cases"]]
    assert [c for c in calls if c[0] == "load_vggt"] == [("load_vggt", True)] * 2       # reference + install


def test_window_and_decomposition_order(env, monkeypatch):
    """Per S: one warm-up call, then --runs timed calls, each ``[S in _traces, t, vggt_forward(S) ... , t]`` with no
    sync inside; then --decomp decomposed replays in the design 3.3 order; S ascending, nothing else in between."""
    t = TtnnStandIn()
    rc, r = _main(env, monkeypatch, t, ["--S", "1,2", "--prewarm", "1,2", "--runs", "2", "--decomp", "2"])
    assert rc == 0, r.get("error")
    expected = []
    for S in (1, 2):                                 # prewarm (1, 2): the trace of S has tid S
        expected += _main_window(S, S) * 3 + _decomp_window(S, S) * 2
    assert SEQ.count(("t", "_e2e_call")) == 2 * 3 * 2 and SEQ.count(("t", "_decomposed_replay")) == 2 * 2 * 9
    i = SEQ.index(("contains", 1))
    assert SEQ[i:i + len(expected)] == expected, SEQ[i:i + len(expected)]
    assert SEQ[i + len(expected)] == ("mv",), "something ran between the last replay and the memory view"
    assert ("ensure_installed", (1, 2)) in SEQ[:i] and not [e for e in SEQ[:i] if e[0] in ("vggt_forward", "call")]


def test_metrics_float32_from_export_and_float64_from_omega(env, monkeypatch):
    """``pcc`` = the export's ``multi_pcc`` (float32, test_vggt's formula) of the LAST timed output; ``pcc64`` =
    ``metrics.pcc64`` (float64) of the same pair; they differ (the float32 one is not reused)."""
    t = TtnnStandIn()
    rc, r = _main(env, monkeypatch, t, ["--S", "1,2", "--prewarm", "1,2", "--runs", "1", "--decomp", "0"])
    assert rc == 0, r.get("error")
    differ = 0
    for c in r["cases"]:
        torch.manual_seed(0)
        x = torch.rand(1, c["S"], 3, 8, 8)[0]
        ref, got = _heads(x), _heads(x + 1e-3 * torch.sin(37.0 * x))
        assert c["pcc_per_key"] == {k: metrics.pcc(ref[k], got[k]) for k in PCC_KEYS}
        assert c["pcc64_per_key"] == {k: metrics.pcc64(ref[k], got[k]) for k in PCC_KEYS}
        assert c["pcc_min"] == min(c["pcc_per_key"].values()) and c["pcc64_min"] == min(c["pcc64_per_key"].values())
        differ += sum(c["pcc_per_key"][k] != c["pcc64_per_key"][k] for k in PCC_KEYS)
        assert c["decomp"] == [] and c["decomp_min"] is None
    assert differ > 0, "float32 and float64 PCC agree everywhere: the test cannot tell them apart"


def test_low_pcc_is_recorded_not_a_check(env, monkeypatch):
    t = TtnnStandIn(noise=0.5)
    rc, r = _main(env, monkeypatch, t, ["--S", "1", "--prewarm", "1", "--runs", "1", "--decomp", "1"])
    assert rc == 0 and r["all_ok"] is True, r.get("error")
    c = r["cases"][0]
    assert c["test_vggt_status"] == "FAIL" and c["pcc_min"] < 0.99 and c["pcc64_min"] < 0.99 and c["status"] == "pass"
    assert [e[4] for e in _calls() if e[0] == "print_result"] == ["FAIL"]


def test_lost_trace_never_reaches_the_on_demand_path(env, monkeypatch):
    """The trace of S=2 disappears after the install: the runner records an error for S=2 without calling
    vggt_forward (whose on-demand branch would eager-warm / recapture with traces live)."""
    t = TtnnStandIn("lose_trace")
    rc, r = _main(env, monkeypatch, t, ["--S", "1,2", "--prewarm", "1,2", "--runs", "1", "--decomp", "1"])
    assert rc == 3 and t.event is None and r["all_ok"] is False
    assert [(c["S"], c["status"]) for c in r["cases"]] == [(1, "pass"), (2, "error")]
    assert "no live trace" in r["cases"][1]["error"]
    assert ("vggt_forward", 2) not in SEQ and ("call", 2) not in SEQ and t.on_demand == []
    assert t.eager_while_live == 0
    _assert_cleanup(t)


def test_short_install_skips_every_call(env, monkeypatch):
    t = TtnnStandIn()
    t.skip_capture = 2
    rc, r = _main(env, monkeypatch, t, ["--S", "1,2", "--prewarm", "1,2", "--runs", "1"])
    assert rc == 1 and r["all_ok"] is False
    assert r["install_checks"][0]["ok"] is False and r["install_checks"][0]["value"] == [1]
    assert r["cases"] == [{"S": 1, "status": "skipped"}, {"S": 2, "status": "skipped"}]
    assert not [e for e in SEQ if e[0] in ("vggt_forward", "call", "exec")] and t.on_demand == []
    _assert_traces(t, 1)
    _assert_cleanup(t)


def test_knobs_check_can_fail(env, monkeypatch):
    """The installed wrapper's config differs from FusedConfig({}): no vggt_forward call, cases skipped, rc 1."""
    t = TtnnStandIn()
    t.odd_knobs = True
    rc, r = _main(env, monkeypatch, t, ["--S", "1", "--prewarm", "1"])
    assert rc == 1 and r["all_ok"] is False and r["knobs"]["attn"] == "sdpa"
    assert [c["ok"] for c in r["install_checks"]] == [True, False]
    assert r["cases"] == [{"S": 1, "status": "skipped"}]
    assert not [e for e in SEQ if e[0] in ("vggt_forward", "call", "exec")] and t.on_demand == []
    _assert_traces(t, 1)
    _assert_cleanup(t)


def test_repeat_mismatch_fails_the_case_only(env, monkeypatch):
    """The 3rd execute_trace (2nd timed call of S=1) differs: repeat_identical False, that case fails (rc 1); the
    next S still runs and passes."""
    t = TtnnStandIn(differ_exec=3)
    rc, r = _main(env, monkeypatch, t, ["--S", "1,2", "--prewarm", "1,2", "--runs", "3", "--decomp", "0"])
    c1, c2 = r["cases"]
    assert rc == 1 and r["exit_code"] == 1 and r["all_ok"] is False
    assert c1["repeat_identical_all"] == [True, False, True] and c1["repeat_identical"] is False
    assert c1["status"] == "fail" and c1["fail_reasons"] == ["repeat_identical failed"]
    assert c2["status"] == "pass" and c2["repeat_identical_all"] == [True, True, True]
    _assert_traces(t, 2)
    _assert_cleanup(t)


def test_last_timed_output_is_scored(env, monkeypatch):
    """Every execute_trace returns its own output (k = 1 warm-up, 2-3 timed, 4 decomposed): float32 and float64 PCC
    are those of the LAST timed output (k = 3), the other calls' values differ; repeat_identical and
    identical_to_timed are False."""
    t = TtnnStandIn(vary=1e-2)
    rc, r = _main(env, monkeypatch, t, ["--S", "1", "--prewarm", "1", "--runs", "2", "--decomp", "1"])
    c = r["cases"][0]
    assert rc == 1 and [e[1:] for e in SEQ if e[0] == "exec"] == [(1, 1, False)] * 4
    torch.manual_seed(0)
    x = torch.rand(1, 1, 3, 8, 8)[0]
    ref = _heads(x)
    for k in (1, 2, 3):
        got = _heads(_device_f(x, 1e-3, 1e-2, k))
        p32 = {key: metrics.pcc(ref[key], got[key]) for key in PCC_KEYS}
        p64 = {key: metrics.pcc64(ref[key], got[key]) for key in PCC_KEYS}
        assert (c["pcc_per_key"] == p32) is (k == 3) and (c["pcc64_per_key"] == p64) is (k == 3), k
    assert c["repeat_identical_all"] == [False, False] and c["decomp"][0]["identical_to_timed"] is False
    assert c["status"] == "fail" and c["fail_reasons"] == ["repeat_identical failed"]


def test_output_missing_key_fails_pcc_keys_complete(env, monkeypatch):
    t = TtnnStandIn()
    t.drop_key = "world_points_conf"
    rc, r = _main(env, monkeypatch, t, ["--S", "1", "--prewarm", "1", "--runs", "1", "--decomp", "1"])
    c = r["cases"][0]
    four = sorted(set(PCC_KEYS) - {"world_points_conf"})
    assert rc == 1 and c["status"] == "fail" and c["fail_reasons"] == ["pcc_keys_complete failed"]
    assert c["pcc_keys_complete"] is False and c["repeat_identical"] is True
    assert sorted(c["pcc_per_key"]) == sorted(c["pcc64_per_key"]) == four
    chk = [k for k in c["checks"] if k["name"] == "pcc_keys_complete"]
    assert chk == [{"name": "pcc_keys_complete", "value": {"pcc": four, "pcc64": four}, "threshold": sorted(PCC_KEYS),
                    "ok": False, "reason": "pcc_keys_complete failed"}]


def test_reference_missing_key_stops_before_the_device(env, monkeypatch):
    monkeypatch.setenv("FAKE_TTVGGT_REF_DROP", "depth_conf")
    t = TtnnStandIn()
    rc, r = _main(env, monkeypatch, t, ["--S", "1", "--prewarm", "1"])
    assert rc == 2 and r["exit_code"] == 2 and t.opened == [] and "device" not in r and "import" not in r["phases_s"]
    assert "lack ['depth_conf']" in r["error"] and r["interrupted"] is False and r["cases"] == []
    assert not [e for e in SEQ if e[0] in ("cleanup_sync", "release_device_state", "close")]


def test_peak_dram_zero_is_recorded_as_unavailable(env, monkeypatch):
    monkeypatch.setenv("FAKE_TTVGGT_PEAK", "0.0")
    t = TtnnStandIn()
    rc, r = _main(env, monkeypatch, t, ["--S", "1", "--prewarm", "1", "--runs", "1", "--decomp", "0"])
    mem = r["mem"]
    assert rc == 0 and r["all_ok"] is True
    assert mem["peak_dram_mb_test_vggt"] is None and mem["peak_dram_available"] is False
    assert mem["peak_dram_mb_test_vggt_raw"] == 0.0
    assert [e[5] for e in _calls() if e[0] == "print_result"] == [0.0]     # tt-vggt's own line keeps its format


def test_swapped_wrapper_stops_and_skips(env, monkeypatch):
    """fused_model() is no longer the installed wrapper (same traces): S=1 stops with an error at its next call,
    S=2 is skipped (rc 3)."""
    t = TtnnStandIn("swap_model")
    rc, r = _main(env, monkeypatch, t, ["--S", "1,2", "--prewarm", "1,2", "--runs", "2", "--decomp", "0"])
    assert t.event is None and rc == 3 and r["all_ok"] is False
    assert [(c["S"], c["status"]) for c in r["cases"]] == [(1, "error"), (2, "skipped")]
    assert "no live trace" in r["cases"][0]["error"]
    assert [e for e in SEQ if e[0] == "vggt_forward"] == [("vggt_forward", 1)]
    _assert_cleanup(t)


def test_cleanup_sync_error_still_releases_and_closes(env, monkeypatch):
    t = TtnnStandIn("cleanup_sync_raises")
    rc, r = _main(env, monkeypatch, t, ["--S", "1", "--prewarm", "1,2", "--runs", "1", "--decomp", "0"])
    assert t.event is None and rc == 3 and r["all_ok"] is False and r["cases"][0]["status"] == "pass"
    assert r["cleanup_errors"] == ["synchronize_device before release: RuntimeError: injected cleanup_sync_raises"]
    _assert_traces(t, 2)
    _assert_cleanup(t)


def test_every_export_file_is_hashed(env, tmp_path):
    assert rv.verify_export(str(env.export), env.commit) == len(FAKE_EXPORT)
    for i, rel in enumerate(FAKE_EXPORT):
        d = tmp_path / f"tampered_{i}"
        shutil.copytree(env.export, d)
        with open(d / rel, "a") as f:
            f.write(" ")
        with pytest.raises(rv.gd.Refusal, match=re.escape(f"['{rel}']")):
            rv.verify_export(str(d), env.commit)


WHERE = ("open", "install", "timed", "decomp", "release", "install_raises", "release_raises")


@pytest.mark.parametrize("where", WHERE)
def test_cleanup_and_interrupts(env, monkeypatch, where):
    t = TtnnStandIn(where)
    rc, r = _main(env, monkeypatch, t, ["--S", "1,2", "--prewarm", "1,2,3,4", "--runs", "2", "--decomp", "1"])
    assert t.event is None, "the injected event never fired"
    expect_rc = {"open": 130, "install": 130, "timed": 130, "decomp": 130, "release": 0, "install_raises": 3,
                 "release_raises": 3}[where]
    assert rc == expect_rc and r["exit_code"] == rc, (rc, r.get("error"), r.get("cleanup_errors"))
    assert r["interrupted"] is (rc == 130)
    if where == "open":
        assert "device" not in r and t.begun == [] and r["cases"] == []
        _assert_cleanup(t)
    elif where == "install":
        # SIGINT held through _ensure_installed: every capture completed, none left open, all released
        assert r["install_s"] is not None and r["cases"] == []
        _assert_traces(t, 4)
        _assert_cleanup(t)
    elif where in ("timed", "decomp"):
        assert r["cases"][-1]["status"] == "interrupted" and len(r["cases"]) == 1
        _assert_traces(t, 4)
        _assert_cleanup(t)
    elif where == "release":
        assert r["all_ok"] is True
        _assert_traces(t, 4)
        _assert_cleanup(t)
    elif where == "install_raises":
        assert "injected install_raises" in r["error"] and r["cases"] == []
        assert t.begun == t.ended == [1, 2] and t.released == [1]     # tt-vggt registers a trace only after end
        _assert_cleanup(t, live_ok=False)
    else:
        # tt-vggt's release() stops at the first failing release_trace (finding F8); the device is still closed
        assert r["cleanup_errors"] and "release_device_state" in r["cleanup_errors"][0]
        assert all(c["status"] == "pass" for c in r["cases"]) and r["all_ok"] is False
        _assert_cleanup(t, live_ok=False)
    assert r["ttvggt_tree"]["untouched"] is True


@pytest.mark.parametrize("change", ("new_file", "touched"))
def test_untouched_check(env, monkeypatch, change):
    t = TtnnStandIn(change)
    rc, r = _main(env, monkeypatch, t, ["--S", "1", "--prewarm", "1", "--runs", "1", "--decomp", "0"])
    tree = r["ttvggt_tree"]
    assert t.event is None and rc == 1 and r["all_ok"] is False and tree["untouched"] is False
    assert r["cases"][0]["status"] == "pass"
    if change == "new_file":
        assert "written_during_run.txt" in tree["changed_since_start"] and tree["status_unchanged"] is False
    else:
        assert tree["changed_since_start"] == ["README.md"] and tree["status_unchanged"] is True


def test_host_check_stops_before_models(env, monkeypatch):
    rc = rv.main(["--export", str(env.export), "--host-check", "--out", str(env.out)])
    r = json.loads(env.out.read_text())
    assert rc == 0 and r["exit_code"] == 0 and r["all_ok"] is True and r["host_check"] is True
    assert env.guard.attempts == [] and "ttnn" not in sys.modules
    assert r["export"]["files_checked"] == len(FAKE_EXPORT) and r["export"]["ok"] is True
    assert r["weights"]["size"] == 1000 and r["vggt_ref"]["head"] == env.ref_head
    assert r["ttvggt_tree"]["untouched"] is True and "device" not in r and r["cases"] == []
    assert _calls() == [], "the host check loaded a model or made inputs"
    for name in rv.EXPORT_MODULES:
        assert sys.modules[name].__file__.startswith(os.path.realpath(env.export) + os.sep), name


# ---------------------------------------------------------------------------- refusals (in this process)

def _refusal_setup(case, env, monkeypatch):
    """(argv, expected text, whether the export may have been imported)."""
    argv = ["--export", str(env.export), "--S", "1", "--prewarm", "1", "--out", str(env.out)]
    env_cases = {**{k: (k, "1") for k in rv.MUST_BE_UNSET}, "tt_fused_0": ("TT_FUSED", "0"),
                 "tt_device_id": ("TT_DEVICE_ID", "1"), "revision_wrong": ("TT_WEIGHTS_REVISION", "0" * 40),
                 "alloc_tracking": ("TT_METAL_TRACE_ALLOC_TRACKING", "1"), "fused_knob": ("VGGT_FUSED_ATTN", "sdpa"),
                 "empty_pin": ("VGGT_S_CANON", "")}
    expect = {"tt_fused_0": "TT_FUSED='0'", "tt_device_id": "TT_DEVICE_ID", "revision_wrong": "TT_WEIGHTS_REVISION",
              "alloc_tracking": "TT_METAL_TRACE_ALLOC_TRACKING", "fused_knob": "VGGT_FUSED_* set"}
    if case in env_cases:
        k, v = env_cases[case]
        monkeypatch.setenv(k, v)
        return argv, expect.get(case, f"['{k}'] set"), False
    if case in ("revision_unset", "offline_unset"):
        monkeypatch.delenv("TT_WEIGHTS_REVISION" if case == "revision_unset" else "HF_HUB_OFFLINE")
        return argv, "TT_WEIGHTS_REVISION=None" if case == "revision_unset" else "HF_HUB_OFFLINE=None", False
    if case == "no_lock_env":
        monkeypatch.delenv("BOARD_LOCK_PID")
        return argv, "BOARD_LOCK_PID unset", False
    if case == "lock_not_ours":
        with open(rv.gd.LOCK, "w") as f:
            f.write("owner=user pid=4242 start=x cmd=y\n")
        return argv, "is not held by pid", False
    if case == "gpu_busy":
        monkeypatch.setattr(rv.gd, "gpu_compute_apps", lambda: (["123, python"], None))
        return argv, "GPU busy", False
    if case == "no_out":
        return argv[:-2], "no --out", False
    if case in ("cwd_in_tree", "cwd_in_export"):
        monkeypatch.chdir(env.tree if case == "cwd_in_tree" else env.export)
        return argv, "working directory", False
    if case == "vggt_ref_missing":
        monkeypatch.setenv("VGGT_REF", str(env.base / "absent"))
        return argv, "is not a directory (the upstream vggt clone", False
    if case == "vggt_ref_dirty":
        (env.ref / "local_edit.py").write_text("x = 1\n")
        return argv, "is not clean", False
    if case == "export_in_tree":
        inner = env.tree / "export_copy"
        shutil.copytree(env.export, inner)
        argv[1] = str(inner)
        return argv, "is under ~/tt-vggt", False
    if case == "export_in_repo":
        monkeypatch.setattr(rv, "R", str(env.base))
        return argv, "is under this repo", False
    if case == "export_missing":
        argv[1] = str(env.base / "absent_export")
        return argv, "is not a directory", False
    if case == "wrong_commit":
        monkeypatch.setattr(rv, "COMMIT", "0" * 40)
        return argv, "resolves to", False
    if case == "tampered":
        with open(env.export / "models/demos/vggt/tt/ttnn_vggt.py", "a") as f:
            f.write("# edited\n")
        return argv, "differ from the git blobs", False
    if case == "missing_file":
        (env.export / "README.md").unlink()
        return argv, "missing ['README.md']", False
    if case == "extra_file":
        (env.export / "models/demos/vggt/tt/extra.py").write_text("")
        return argv, "extra ['models/demos/vggt/tt/extra.py']", False
    if case == "symlink":
        (env.export / "link.md").symlink_to(env.export / "README.md")
        return argv, "symbolic links", False
    if case == "upstream_elsewhere":
        m = types.ModuleType("vggt.models.vggt")
        m.__file__ = str(env.base / "elsewhere" / "vggt.py")
        monkeypatch.setitem(sys.modules, "vggt.models.vggt", m)
        return argv, "not from the export / VGGT_REF", True
    if case == "module_elsewhere":
        m = types.ModuleType(rv.TTNN_VGGT)
        m.__file__ = str(env.base / "elsewhere" / "ttnn_vggt.py")
        monkeypatch.setitem(sys.modules, rv.TTNN_VGGT, m)
        return argv, "not from the export / VGGT_REF", True
    if case == "weights_not_a_file":
        monkeypatch.setenv("FAKE_TTVGGT_WEIGHTS", str(env.base))
        return argv, "is not a file", True
    if case == "weights_missing":
        monkeypatch.delenv("FAKE_TTVGGT_WEIGHTS")
        return argv, "weights do not resolve offline", True
    if case == "S_not_in_prewarm":
        argv[3:6] = ["2", "--prewarm", "1"]
        return argv, "is not a subset of --prewarm", False
    if case == "bad_S":
        argv[3] = "1,5"
        return argv, "--S '1,5'", False
    if case == "runs_0":
        return argv + ["--runs", "0"], "--runs must be >= 1", False
    assert case == "no_export"
    return argv[2:], "--export", False


REFUSALS = (*rv.MUST_BE_UNSET, "tt_fused_0", "tt_device_id", "revision_wrong", "revision_unset", "offline_unset",
            "alloc_tracking", "fused_knob", "empty_pin", "no_lock_env", "lock_not_ours", "gpu_busy", "no_out",
            "cwd_in_tree", "cwd_in_export", "vggt_ref_missing", "vggt_ref_dirty", "export_in_tree", "export_in_repo",
            "export_missing", "wrong_commit", "tampered", "missing_file", "extra_file", "symlink", "module_elsewhere",
            "upstream_elsewhere", "weights_not_a_file", "weights_missing", "S_not_in_prewarm", "bad_S", "runs_0",
            "no_export")


@pytest.mark.parametrize("case", REFUSALS)
def test_refusals(env, monkeypatch, capsys, case):
    argv, expect, may_import = _refusal_setup(case, env, monkeypatch)
    try:
        rc = rv.main(argv)
    except SystemExit as e:                  # argparse errors
        rc = e.code
    out = capsys.readouterr()
    text = out.out + out.err
    assert rc == 2, text
    assert expect in text, text
    assert env.guard.attempts == [] and "ttnn" not in sys.modules, "import ttnn attempted"
    assert not env.out.exists(), "a refused run wrote a report"
    if not may_import:
        assert rv.TORCH_VGGT not in sys.modules and rv.TTNN_VGGT not in sys.modules, "the export was imported"


# ---------------------------------------------------------------------------- source contract and process checks

def _calls_of(tree):
    return [n for n in ast.walk(tree) if isinstance(n, ast.Call)]


def _recv(call):
    v = call.func.value if isinstance(call.func, ast.Attribute) else None
    return v.id if isinstance(v, ast.Name) else (v.attr if isinstance(v, ast.Attribute) else None)


def test_runner_source_contract():
    tree = ast.parse(open(RUNNER, encoding="utf-8").read())
    funcs = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    names = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | \
            {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    forbidden = {"begin_trace_capture", "end_trace_capture", "release_trace", "mark_corruptible", "from_torch",
                 "to_device", "deallocate", "_capture", "_eager_warm", "warm", "_graph", "_release_trace", "release"}
    assert not names & forbidden, names & forbidden
    calls = _calls_of(tree)
    by = {}
    for c in calls:
        if isinstance(c.func, ast.Attribute):
            by.setdefault(_recv(c), []).append(c.func.attr)
    assert set(by["ttnn"]) == {"open_device", "close_device", "synchronize_device", "copy_host_to_device_tensor",
                               "execute_trace"}, by["ttnn"]
    assert set(by["tvm"]) == {"_ensure_installed", "vggt_forward", "fused_model", "release_device_state",
                              "l1_small_bytes", "trace_region_bytes"}, by["tvm"]
    assert set(by["fm"]) == {"host_embed", "host_input", "_read", "_finish"}, by["fm"]
    for name, where in (("vggt_forward", "_e2e_call"), ("_ensure_installed", "_measure"),
                        ("release_device_state", "main")):
        assert by["tvm"].count(name) == 1 and name in [c.func.attr for c in _calls_of(funcs[where])
                                                       if isinstance(c.func, ast.Attribute)], name
    # _ensure_installed only inside _deferred(lambda: ...)
    deferred = [c for c in _calls_of(funcs["_measure"]) if isinstance(c.func, ast.Name) and c.func.id == "_deferred"]
    assert len(deferred) == 1 and isinstance(deferred[0].args[0], ast.Lambda)
    assert deferred[0].args[0].body.func.attr == "_ensure_installed"
    # the main window: trace check, t0, the call, t1 -- nothing else
    body = funcs["_e2e_call"].body[1:]
    assert ast.unparse(body[0]) == "_require_trace(ctx, S)"
    assert [ast.unparse(s) for s in body[1:4]] == ["t0 = time.perf_counter()",
                                                   "out = ctx.tvm.vggt_forward(images, device=ctx.dev)",
                                                   "t1 = time.perf_counter()"]
    assert isinstance(body[4], ast.Return) and len(body) == 5
    assert ast.unparse(funcs["_decomposed_replay"].body[2]) == "_require_trace(ctx, S)"
    # git: read-only commands only, always --no-optional-locks, only through _git
    runs = [c for c in calls if isinstance(c.func, ast.Attribute) and c.func.attr == "run"]
    assert len(runs) == 1 and runs[0] in _calls_of(funcs["_git"])
    assert [ast.literal_eval(e) for e in runs[0].args[0].elts[:2]] == ["git", "--no-optional-locks"]
    gits = [c for c in calls if isinstance(c.func, ast.Name) and c.func.id == "_git"]
    assert gits and {ast.literal_eval(c.args[1]) for c in gits} <= {"rev-parse", "ls-tree", "status"}
    assert all(ast.literal_eval(c.args[2]) == "--porcelain" for c in gits if ast.literal_eval(c.args[1]) == "status")


_SUBPROCESS = r"""
import importlib.abc, sys, types
class _NoTtnn(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name == "ttnn" or name.startswith("ttnn."):
            raise ImportError("test guard: import ttnn attempted")
        return None
sys.meta_path.insert(0, _NoTtnn())
print("DONT_WRITE_BYTECODE_AT_START", sys.dont_write_bytecode)
rv = types.ModuleType("ttvggt_runner")            # exec of the source: no .pyc of the runner itself
rv.__file__ = sys.argv[1]
sys.modules["ttvggt_runner"] = rv
exec(compile(open(sys.argv[1], encoding="utf-8").read(), sys.argv[1], "exec"), rv.__dict__)
print("DONT_WRITE_BYTECODE", sys.dont_write_bytecode)
try:
    rc = rv.main(sys.argv[2:])
except SystemExit as e:
    rc = e.code
print("TTNN_IMPORTED", "ttnn" in sys.modules)
sys.exit(rc)
"""


def test_help_and_unguarded_start_in_a_fresh_process(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("BOARD_", "VGGT_"))}
    env.pop("PYTHONDONTWRITEBYTECODE", None)
    for argv, want_rc, want in ((["--help"], 0, "--export"),
                                (["--export", str(tmp_path), "--out", str(tmp_path / "r.json")], 2,
                                 "refusing (rc 2, device not opened)")):
        p = subprocess.run([sys.executable, "-c", _SUBPROCESS, RUNNER, *argv], capture_output=True, text=True,
                           env=env, timeout=120, cwd=_R)
        out = p.stdout + p.stderr
        assert p.returncode == want_rc and want in out, out
        assert "DONT_WRITE_BYTECODE_AT_START False" in out and "DONT_WRITE_BYTECODE True" in out, out
        assert "TTNN_IMPORTED False" in out, out
    assert not (tmp_path / "r.json").exists()


def test_no_real_ttnn_in_this_process():
    assert "ttnn" not in sys.modules, "the runner host tests must not import the real ttnn"
