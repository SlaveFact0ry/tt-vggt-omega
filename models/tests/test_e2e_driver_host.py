"""Host tests of ``port/device/e2e_driver.py`` (P-4 end-to-end driver).  No device: the real ttnn is never imported here (an
import hook in the subprocess of the refusal cases makes any ``import ttnn`` fail).

``main()`` runs in this process on the shape fake ``fake_ttnn`` behind ``TtnnStandIn``, installed as ``sys.modules["ttnn"]``
for one test: ``CONFIG``, open/close bookkeeping, a log of the trace calls with the launch and device-buffer counts at every
call, ``numeric_ttnn``'s static ``get_memory_view`` / ``BufferType``, data for the persistent inputs (what ``host_input`` /
``to_device`` / ``copy_host_to_device_tensor`` put there is what ``to_torch`` reads back), and a conservative model of
replays with several traces live (design 3.1.2): a trace's outputs read correctly only between its own ``execute_trace``
and the next ``execute_trace`` of another trace, and another trace's replay overwrites a trace's persistent input until the
next copy into it; a stale read comes back off by 0.25.  One injected SIGINT, error or data change per run.  The port
class main() builds is ``HookedPort`` (``TtVggtOmega`` with tags on the aggregator concats and on the four device outputs,
SIGINT points, and an event log).  ``SEQ`` is one run's ordered event log: the stand-in's device calls, the port's graph
entries / eager warms / captures / calls / finishes / release, and the driver's window clock reads (``_Clock``).
Fixture ``driver_env``: the lock guard reads a lock in a temporary directory, the GPU check and prctl are stubbed, golden_io
is pointed at a temporary ``GOLDEN_ROOT`` (``MANIFEST.json`` with the scene ``real_tabletop`` (S = 1, 2), ``targets.json``),
``case_path`` / ``load_case`` give ``_golden_tensor`` (row-, key-, kind- and S-dependent values of the right shapes), the
checkpoint is the dry run's random model, ``metrics.pcc`` / ``pcc64`` return a fixed value.  The stage-1 module is the
user's ``port/stage1/user_impl.py``, its sha256 prefix checked as on the board.

What is checked (design section 6): refusals before ``import ttnn``; the case matrix from golden_io incl. an absent
pending scene; four coexisting full-graph traces from one ``port.warm`` (S = 1 with a warm run, the others on the no-warm
branch); the live-window rule over the whole run (``_assert_no_eager_after_first_capture``); the watchdog's SIGINT at
every point; capture and release failures; every check; the windows; the reference pairing; the pair round (the
user's order of 17 replays, its 16 pairs, the kind rotation, the eager reference, each output, a failed step, a missing
trace, skip, stop); the output digests (``_digest4``: bytes, dtype, shape, a flipped bit; fin0 and the first timed output
in the records); the driver's source contract.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import signal
import struct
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

DRIVER = os.path.join(_R, "port", "device", "e2e_driver.py")
USER_IMPL = os.path.join(_R, "port", "stage1", "user_impl.py")
CACHES = tvo.CACHE_KEYS
OUTPUTS = gio.OUT_KEYS
KIND_IDS = ("synthetic", "real", "real_tabletop", "real_indoor")
SCENES = {"real_tabletop": (1, 2)}
TAGS = {**{k: float(i + 1) for i, k in enumerate(CACHES)}, "cam_special": 0.5, "pose_raw": 0.25, "dense_raw": 0.01}
TARGET_LINE = {"pose_enc": 0.9999960748, "depth": 0.9988832511, "depth_conf": 0.9996969706,
               "camera_and_register_tokens": 0.9999952035}
TARGET_ALL = {k: v - 1e-6 for k, v in TARGET_LINE.items()}
SEQ, CALLS, FINISH, LOADS = [], [], [], []
PAIR_SEQ = (1, 1, 2, 2, 1, 3, 3, 1, 4, 4, 2, 3, 2, 4, 3, 4, 1)      # the user's order of the pair round, literally
PAIR_PAIRS = [(1, 1), (1, 2), (2, 2), (2, 1), (1, 3), (3, 3), (3, 1), (1, 4), (4, 4), (4, 2), (2, 3), (3, 2), (2, 4),
              (4, 3), (3, 4), (4, 1)]                               # its 16 consecutive pairs, as listed with the order
PAIR_AT = 10                                    # the pair-round step (S 4 -> 2) the injected pair-round events hit


def _case_target(kind, S, name):
    return round(0.99 + 0.001 * KIND_IDS.index(kind) + 0.0001 * S + 0.00001 * OUTPUTS.index(name), 6)


def _load_driver():
    spec = importlib.util.spec_from_file_location("e2e_driver_under_test", DRIVER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


e2e = _load_driver()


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
    """``sys.modules["ttnn"]`` for one test: ``fake_ttnn`` plus ``CONFIG``, open/close bookkeeping, ``trace`` =
    [(call, tid, len(Stats.launches), len(Stats.buffers))] for begin / end / execute / release, ``to_dev`` = [(buffer,
    made inside ``_capture``, index in Stats.buffers)], ``uploads`` / ``copies`` = what every ``to_device`` /
    ``copy_host_to_device_tensor`` carried, ``disk`` = the JSON on disk at every begin and execute, ``pair_disk`` = the
    pair-round step statuses on disk at every execute, the replay model of the module docstring, and ONE ``event``:
      open, begin_2, end_2, after_end_2, mark_2   SIGINT inside that call (the 2nd capture: one trace live), after its effect
      after_warm      SIGINT inside the first get_memory_view after port.warm returned
      replay / read   SIGINT inside the first execute_trace / the first read after it
      decomp_sync     SIGINT inside the first synchronize_device of a decomposed replay
      release         SIGINT inside the first release_trace (the clean-up ignores it)
      end_raises_3    RuntimeError after the fake ended the 3rd capture;  release_raises_1  the 1st release_trace raises
      ones            every read after an execute_trace returns ones (replay != eager)
      call_ones / decomp_ones   reads of ``_read`` called by ``__call__`` / by the decomposed replay return ones
      first_call_value   the reads of the first end-to-end call are off by 0.5;  cross_value  those of the cross-S round
      pair_value      the reads of pair-round step PAIR_AT are off by 1e-3
      eager_read      the EAGER_READ_K-th read of a tagged output while no trace is live is off by 0.5
      eager_input     the first eager input tilize changes its persistent input;  trace_input  every replay changes it"""

    EAGER_READ_K = 9       # first eager case: run 0 reads 4 taps + 3 outputs (1-7), timed run 1 reads 8-10
    TRACE_BYTES_PER_OP = 1024        # memory views: TRACE allocated = captured launches of the live traces x this,
    DRAM_BYTES_PER_BUFFER = 4096     # DRAM allocated = live device buffers x this (per bank)

    def __init__(self, event=None, sync_raises=False):
        self.event = event
        self.sync_raises = sync_raises   # the clean-up's synchronize_device (caller main) raises
        self.ops = {}                    # tid -> launches captured (Stats.trace_ops at its end)
        self.CONFIG = type("Config", (), {})()
        self.BufferType = nt.BufferType
        self.opened, self.closed, self.open_kw = [], [], []
        self.trace, self.to_dev, self.uploads, self.copies, self.disk = [], [], [], [], []
        self.pair_disk = []
        self.data, self.clobbered, self.fresh = {}, set(), set()
        self.n_begin = self.n_end = self.n_release = self.tag_reads = 0
        self.replayed, self.out_path = False, None

    def __getattr__(self, name):
        return getattr(fake, name)

    def _fire(self, name):
        if self.event != name:
            return
        self.event = None                               # one shot
        if name.endswith(("_raises_3", "_raises_1")):
            raise RuntimeError(f"injected {name}")
        signal.raise_signal(signal.SIGINT)

    def _log(self, call, tid):
        self.trace.append((call, tid, len(fake.Stats.launches), len(fake.Stats.buffers)))
        SEQ.append(("release_trace" if call == "release" else call, tid))

    def _disk(self):
        if self.out_path is None or not os.path.exists(self.out_path):
            return None
        with open(self.out_path) as f:
            return json.load(f)

    def _trace_bufs(self):
        """{tid: (input buffer, [output buffers])} of the registered traces."""
        port = HookedPort.current
        out = {}
        for tr in (port._traces.values() if port is not None else ()):
            out[tr["tid"]] = (tr["in"].buf, [t.buf for t in port._flat_outs(tr["outs"])])
        return out

    def open_device(self, **kw):
        dev = _Device()
        self.opened.append(dev)
        self.open_kw.append(kw)
        SEQ.append(("open",))
        self._fire("open")
        return dev

    def close_device(self, dev):
        SEQ.append(("close", signal.getsignal(signal.SIGINT) == signal.SIG_IGN, not _live()))
        self.closed.append(dev)

    def get_memory_view(self, dev, buffer_type):
        port = HookedPort.current
        if port is not None and port._warm_done:
            self._fire("after_warm")
        if sys._getframe(2).f_code.co_name == "main":
            SEQ.append(("mv_main",))
        mv = nt.get_memory_view(dev, buffer_type)
        if buffer_type not in ("DRAM", "TRACE"):
            return mv
        alloc = (sum(fake.Stats.trace_ops.values()) * self.TRACE_BYTES_PER_OP if buffer_type == "TRACE"
                 else len(fake.Stats.live()) * self.DRAM_BYTES_PER_BUFFER)
        free = mv.total_bytes_per_bank - alloc
        return SimpleNamespace(num_banks=mv.num_banks, total_bytes_per_bank=mv.total_bytes_per_bank,
                               total_bytes_allocated_per_bank=alloc, total_bytes_free_per_bank=free,
                               largest_contiguous_bytes_free_per_bank=free)

    def from_torch(self, t, *args, **kw):
        out = fake.from_torch(t, *args, **kw)
        if kw.get("device") is None and t.dim() == 3 and tuple(t.shape[1:]) == (K.BB_TOKENS, K.EMBED_DIM):
            self.data[out.buf] = t.detach().float().clone()                # host_input: a persistent input's data
        return out

    def to_device(self, t, device, **kw):
        out = fake.to_device(t, device, **kw)
        if t.buf in self.data:
            self.data[out.buf] = self.data[t.buf].clone()
        port = HookedPort.current
        in_capture = bool(port is not None and port._in_capture)
        self.to_dev.append((out.buf, in_capture, len(fake.Stats.buffers) - 1))
        self.uploads.append(self.data.get(out.buf))
        SEQ.append(("to_device", in_capture))
        return out

    def copy_host_to_device_tensor(self, host, dev, cq_id=None):
        fake.copy_host_to_device_tensor(host, dev, cq_id=cq_id)
        self.data[dev.buf] = self.data[host.buf].clone()
        self.clobbered.discard(dev.buf)
        self.copies.append(self.data[dev.buf])
        SEQ.append(("copy",))

    def tilize_with_zero_padding(self, t, **kw):
        if self.event == "eager_input" and not _live() and t.buf in self.data:
            self.event = None
            self.data[t.buf] = self.data[t.buf] + 1.0      # the graph wrote into its persistent input
        return fake.tilize_with_zero_padding(t, **kw)

    def synchronize_device(self, dev):
        if sys._getframe(1).f_code.co_name == "main":           # the clean-up's synchronize
            SEQ.append(("sync_main", signal.getsignal(signal.SIGINT) == signal.SIG_IGN))
            if self.sync_raises:
                raise RuntimeError("injected cleanup_sync_raises")
            return fake.synchronize_device(dev)
        SEQ.append(("sync",))
        if sys._getframe(1).f_code.co_name == "_decomposed_replay":
            self._fire("decomp_sync")
        if self.n_end == 2 and not fake.Stats.capturing:
            self._fire("after_end_2")
        fake.synchronize_device(dev)

    def mark_corruptible(self, t):
        fake.mark_corruptible(t)
        if self.n_end == 2:
            self._fire("mark_2")

    def to_torch(self, t, *args, **kw):
        SEQ.append(("read",))
        port = HookedPort.current
        tag = getattr(t, "tag", None)
        if t.buf in self.data:
            out = self.data[t.buf].clone()
        elif tag is not None:
            out = torch.full(tuple(t.shape), tag)
            if not _live():
                self.tag_reads += 1
                if self.event == "eager_read" and self.tag_reads == self.EAGER_READ_K:
                    out += 0.5
        else:
            out = fake.to_torch(t, *args, **kw)
        owned = {b for _, outs in self._trace_bufs().values() for b in outs}
        if t.buf in self.clobbered or (t.buf in owned and t.buf not in self.fresh):
            out = out + 0.25                                 # stale: another trace's replay ran since
        reader = getattr(port, "_reader", None)
        if self.replayed:
            self._fire("read")
            if t.buf not in self.data and (self.event == "ones" or (self.event == "call_ones" and reader == "__call__")
                                           or (self.event == "decomp_ones" and reader == "_decomposed_replay")):
                out = torch.ones_like(out)                   # the outputs only (not the trace input)
            if reader == "__call__" and ((self.event == "first_call_value" and port._n_e2e == 1)
                                         or (self.event == "cross_value" and port._caller == "_cross_s_round")):
                out = out + 0.5
            if (reader == "__call__" and self.event == "pair_value" and port._caller == "_cross_pair_round"
                    and port._n_pair == PAIR_AT + 1):
                out = out + 1e-3
        return out

    def begin_trace_capture(self, dev, cq_id=None):
        disk = self._disk()
        self.disk.append(("begin", len(disk["warm"]["steps"]), len(disk["eager"])) if disk else ("begin", None, None))
        tid = fake.begin_trace_capture(dev, cq_id=cq_id)
        self.n_begin += 1
        self._log("begin", tid)
        if self.n_begin == 2:
            self._fire("begin_2")
        return tid

    def end_trace_capture(self, dev, tid, cq_id=None):
        fake.end_trace_capture(dev, tid, cq_id=cq_id)
        self.ops[tid] = fake.Stats.trace_ops[tid]
        self.n_end += 1
        self._log("end", tid)
        if self.n_end == 2:
            self._fire("end_2")
        if self.n_end == 3:
            self._fire("end_raises_3")

    def execute_trace(self, dev, tid, cq_id=None, blocking=True):
        disk = self._disk()
        cases = disk["cases"]
        self.disk.append(("exec", len(cases), all(c["status"] != "running" for c in cases[:-1]),
                          cases[-1]["status"] if cases else None))
        self.pair_disk.append([s["status"] for s in (disk.get("cross_pairs") or {}).get("steps") or []])
        fake.execute_trace(dev, tid, cq_id=cq_id, blocking=blocking)
        self.trace.append(("execute", tid, len(fake.Stats.launches), len(fake.Stats.buffers)))
        SEQ.append(("exec", blocking))
        bufs = self._trace_bufs()
        in_buf, outs = bufs[tid]
        self.fresh = set() if in_buf in self.clobbered else set(outs)
        for other, (ib, _) in bufs.items():
            if other != tid:
                self.clobbered.add(ib)
        if self.event == "trace_input":
            self.data[in_buf] = self.data[in_buf] + 1.0
        self.replayed = True
        self._fire("replay")

    def release_trace(self, dev, tid):
        self.n_release += 1
        if self.n_release == 1 and self.event == "release_raises_1":
            self._fire("release_raises_1")
        fake.release_trace(dev, tid)
        self._log("release", tid)
        self.replayed = False
        self._fire("release")


class HookedPort(tvo.TtVggtOmega):
    """The port class main() builds here: the four aggregator concats and the four device outputs carry ``tag`` (what the
    stand-in's ``to_torch`` returns for them); SIGINT ``event`` (one shot) in the first ``_block`` of an eager run of the
    driver (``eager_phase``), of ``_eager_warm(2)`` (``eager_warm``), of the warm run inside ``_capture`` (``capture_warm_run``),
    of the captured run of S = 2 (``graph_2``), at the entry of the cross-S call (``cross_s``), or at the entry of
    pair-round call PAIR_AT + 1 (``cross_pair``; ``pair_raises`` raises RuntimeError there instead); ``warm_drop``
    releases the last trace inside ``warm``; ``pair_<output>`` moves that one finished output of pair-round call
    PAIR_AT + 1 by 1e-3 (after ``_finish``); ``pair_drop`` releases the trace of S = PAIR_SEQ[PAIR_AT] right after
    pair-round call PAIR_AT returned.  Graph entries, eager warms, captures, calls, finishes, ``host_embed``,
    ``release`` and the frees of ``e2e_driver._eager_run`` go to SEQ; ``__call__`` / ``_finish`` results to CALLS /
    FINISH."""

    event = None
    current = None

    def __init__(self, *args, **kw):
        type(self).current = self
        self._where, self._S, self._reader, self._caller = None, None, None, None
        self._in_capture, self._warm_done, self._n_e2e, self._n_pair = False, False, 0, 0
        super().__init__(*args, **kw)

    def _fire(self, name):
        if type(self).event == name:
            type(self).event = None
            signal.raise_signal(signal.SIGINT)

    def _block(self, *args, **kw):
        w = self._where
        if (w == "_eager_run") or (w == "_eager_warm" and self._S == 2):
            self._fire("eager_phase" if w == "_eager_run" else "eager_warm")
        if w == "_capture":
            self._fire("graph_2" if (self._capturing and self._S == 2) else
                       ("capture_warm_run" if not self._capturing else "-"))
        return super()._block(*args, **kw)

    def _aggregator(self, tokens, S):
        inters = super()._aggregator(tokens, S)
        for k, t in zip(CACHES, inters):
            t.tag = TAGS[k]
        return inters

    def _graph(self, x_in, S):
        caller = sys._getframe(1).f_code.co_name
        SEQ.append(("graph", caller, self._capturing, S))
        prev = (self._where, self._S)
        self._where, self._S = caller, S
        try:
            outs = super()._graph(x_in, S)
        finally:
            self._where, self._S = prev
        outs["cam_special"].tag = TAGS["cam_special"]
        outs["pose_raw"].tag = TAGS["pose_raw"]
        for s, t in enumerate(outs["dense_raw"]):
            t.tag = TAGS["dense_raw"] * (s + 1)
        SEQ.append(("graph_end",))
        return outs

    def _eager_warm(self, S):
        SEQ.append(("eager_warm", S, sorted(self._traces)))
        return super()._eager_warm(S)

    def _capture(self, S, *, graph="full"):
        SEQ.append(("capture", S, sorted(self._traces)))
        self._in_capture = True
        try:
            return super()._capture(S, graph=graph)
        finally:
            self._in_capture = False

    def warm(self, seqs):
        SEQ.append(("warm", tuple(seqs)))
        super().warm(seqs)
        if type(self).event == "warm_drop":
            type(self).event = None
            self._release_trace(max(self._traces))
        self._warm_done = True

    def host_embed(self, images):
        SEQ.append(("embed",))
        return super().host_embed(images)

    def _read(self, outs):
        prev, self._reader = self._reader, sys._getframe(1).f_code.co_name
        try:
            return super()._read(outs)
        finally:
            self._reader = prev

    def _finish(self, got, images, S):
        caller = sys._getframe(1).f_code.co_name
        SEQ.append(("finish", caller))
        fin = super()._finish(got, images, S)
        name = type(self).event[len("pair_"):] if type(self).event in [f"pair_{k}" for k in OUTPUTS] else None
        if name and caller == "__call__" and self._caller == "_cross_pair_round" and self._n_pair == PAIR_AT + 1:
            type(self).event = None
            fin = {**fin, name: fin[name] + 1e-3}             # this one output only; the raw reads stay right
        FINISH.append((caller, S, fin))
        return fin

    def __call__(self, images):
        caller = sys._getframe(1).f_code.co_name
        S = int(images.shape[1])
        SEQ.append(("call", S, caller))
        if caller == "_e2e_call":
            self._n_e2e += 1
        if caller == "_cross_s_round":
            self._fire("cross_s")
        if caller == "_cross_pair_round":
            self._n_pair += 1
            if self._n_pair == PAIR_AT + 1:
                self._fire("cross_pair")
                if type(self).event == "pair_raises":
                    type(self).event = None
                    raise RuntimeError("injected pair_raises")
        prev, self._caller = self._caller, caller
        try:
            fin = super().__call__(images)
        finally:
            self._caller = prev
        SEQ.append(("call_end",))
        CALLS.append((caller, S, fin))
        if caller == "_cross_pair_round" and self._n_pair == PAIR_AT and type(self).event == "pair_drop":
            type(self).event = None
            self._release_trace(PAIR_SEQ[PAIR_AT])           # gone before the next step's _require_trace
        return fin

    def _free(self, *ts):
        if sys._getframe(1).f_code.co_name == "_eager_run":
            SEQ.append(("free",))
        return super()._free(*ts)

    def release(self):
        SEQ.append(("release", signal.getsignal(signal.SIGINT) == signal.SIG_IGN))
        return super().release()

    def run_stage(self, *args, **kw):
        SEQ.append(("run_stage",))
        return super().run_stage(*args, **kw)


class _Clock:
    """``e2e.time`` for one test: the ``perf_counter`` calls of the driver's window functions go to SEQ as
    ("t", caller); everything else is the real time module."""

    WINDOWS = ("_eager_run", "_e2e_call", "_decomposed_replay")

    def __getattr__(self, name):
        return getattr(time, name)

    def perf_counter(self):
        caller = sys._getframe(1).f_code.co_name
        if caller in self.WINDOWS:
            SEQ.append(("t", caller))
        return time.perf_counter()


def _shapes(S):
    C, C2 = K.EMBED_DIM, 2 * K.EMBED_DIM
    return {"images": (1, S, 3, K.IMG_H, K.IMG_W), "bb_tokens_in": (S, K.BB_TOKENS, C),
            **{k: (S, K.AGG_TOKENS, C2) for k in CACHES}, "pose_enc": (1, S, K.POSE_DIM),
            "depth": (1, S, K.IMG_H, K.IMG_W, 1), "depth_conf": (1, S, K.IMG_H, K.IMG_W),
            "camera_and_register_tokens": (1, S, K.AGG_N_SPECIAL, C2)}


def _golden_tensor(kind, S, key):
    """Upstream-order golden ``key`` of (kind, S): row index + an offset per key, kind and S (every pairing and every row
    move shows in the values); images scaled into [0, 1)."""
    shape = _shapes(S)[key]
    base = 1000.0 * tuple(_shapes(1)).index(key) + 100.0 * KIND_IDS.index(kind) + 10.0 * S
    rows = shape[-2]
    t = (torch.arange(rows, dtype=torch.float32).view(rows, 1) + base).expand(*shape).contiguous()
    return t / 10000.0 if key == "images" else t


def _fake_case(kind, S, precision="fp32", keys=None, mmap=True):
    LOADS.append((kind, S))
    return {k: _golden_tensor(kind, S, k) for k in keys}


@pytest.fixture
def driver_env(monkeypatch, tmp_path):
    ppid = os.getppid()
    lock = tmp_path / "BOARD.lock"
    lock.write_text(f"owner=hosttest pid={ppid} start=2026-12-07T23:00:00+09:00 cmd=port/device/e2e_driver.py\n")
    monkeypatch.setattr(e2e.gd, "LOCK", str(lock))
    monkeypatch.setattr(e2e.gd, "gpu_compute_apps", lambda: ([], None))
    monkeypatch.setattr(e2e.gd, "allow_ptrace", lambda: None)
    monkeypatch.setattr(e2e, "time", _Clock())
    monkeypatch.setenv("BOARD_LOCK_PID", str(ppid))
    for k in [k for k in os.environ if k.startswith("VGGT_FUSED_") or k in e2e.gd.REFUSED_ENV or k in e2e.td.REFUSED_ENV]:
        monkeypatch.delenv(k)
    root = tmp_path / "golden"
    root.mkdir()
    (root / "MANIFEST.json").write_text(json.dumps({"scenes": {k: {"S_values": list(v)} for k, v in SCENES.items()}}))
    targets = {"min_over_cases_pcc64": TARGET_LINE, "min_over_all_cases_pcc64": TARGET_ALL,
               **{kind: {str(S): {n: {"pcc64": _case_target(kind, S, n)} for n in OUTPUTS} for S in K.S_VALUES}
                  for kind in gio.KINDS}}               # real_tabletop: no per-case entry (case_target_pcc64 None)
    (root / "targets.json").write_text(json.dumps(targets))
    case = tmp_path / "fake_case.pt"
    case.write_bytes(b"")

    def case_path(kind, S, precision="fp32"):
        if S not in gio.s_values(kind):
            raise ValueError(f"S={S} not offered by {kind}")
        return str(case)

    monkeypatch.setattr(gio, "GOLDEN_ROOT", str(root))
    monkeypatch.setattr(gio, "case_path", case_path)
    monkeypatch.setattr(gio, "load_case", _fake_case)
    ckpt = tmp_path / "ckpt.pt"
    ckpt.write_bytes(b"")
    model = dry._model()
    monkeypatch.setattr(omega_host, "ckpt_path", lambda: str(ckpt))
    monkeypatch.setattr(omega_host, "load_model", lambda *a, **k: model)
    monkeypatch.setattr(metrics, "pcc", lambda a, b: 1.0)
    monkeypatch.setattr(metrics, "pcc64", lambda a, b: 1.0)
    monkeypatch.setattr(tvo, "TtVggtOmega", HookedPort)
    HookedPort.event, HookedPort.current = None, None
    for log in (SEQ, CALLS, FINISH, LOADS):
        log.clear()
    fake.Stats.reset()
    saved = signal.getsignal(signal.SIGINT)
    signal.signal(signal.SIGINT, signal.default_int_handler)     # as board_run.sh starts the program
    yield tmp_path
    signal.signal(signal.SIGINT, saved)
    HookedPort.event, HookedPort.current = None, None
    for log in (SEQ, CALLS, FINISH, LOADS):
        log.clear()
    fake.Stats.reset()


def _main(env, monkeypatch, stand_in, argv, port_event=None):
    monkeypatch.setitem(sys.modules, "ttnn", stand_in)
    HookedPort.event = port_event
    out = env / "r.json"
    stand_in.out_path = str(out)
    rc = e2e.main(["--runs", "1", "--instr", "1", "--decomp", "1", *argv, "--impl-sha256", _user_sha()[:16],
                   "--out", str(out)])
    assert signal.getsignal(signal.SIGINT) == signal.SIG_IGN      # the clean-up ignores SIGINT
    return rc, (json.loads(out.read_text()) if out.exists() else None)


# ---------------------------------------------------------------------------- assertion helpers (counts first)

def _begun(t):
    return [c[1] for c in t.trace if c[0] == "begin"]


def _assert_traces_released_once(t, n_begun, kept=()):
    """Every begun trace ended exactly once and released exactly once (``kept``: tids whose release failed, not released);
    no capture open; nothing left captured but ``kept``."""
    begun = _begun(t)
    assert len(begun) == n_begun, t.trace
    for tid in begun:
        names = [c[0] for c in t.trace if c[1] == tid]
        assert names.count("end") == 1 and names.count("release") == (0 if tid in kept else 1), (tid, names)
    assert fake.Stats.capturing is False and sorted(fake.Stats.trace_ops) == sorted(kept), fake.Stats.trace_ops


def _assert_cleanup(t, port_built=True, no_live=True):
    """Clean-up order: SIGINT ignored, then synchronize_device (a replay still running ends), then port.release(), then
    the after_release memory view (four buffer types), then close_device (once, no trace live, no capture open)."""
    assert len(t.opened) == 1 and t.closed == t.opened, "the device was not closed exactly once"
    syncs = [i for i, e in enumerate(SEQ) if e[0] == "sync_main"]
    assert len(syncs) == 1, f"clean-up synchronize_device calls: {len(syncs)}"
    assert not [e for e in SEQ[:syncs[0]] if e[0] in ("release", "close")], "release / close before the clean-up sync"
    got = [e for e in SEQ[syncs[0]:] if e[0] in ("sync_main", "release", "mv_main", "close")]
    assert got == [("sync_main", True)] + ([("release", True)] if port_built else []) + [("mv_main",)] * 4 + \
        [("close", True, no_live)], got


def _assert_no_eager_after_first_capture(t, n_eager_warm, n_capture):
    """Design 6.3, over the whole run: ``_eager_warm`` / ``_capture`` called exactly ``n_eager_warm`` / ``n_capture`` times
    in total (``port.warm`` only; ``__call__``'s slow path never runs), never ``run_stage``; after the first begin: no
    ``_eager_warm``, ``_graph`` only while capturing, every launch outside a capture an ``execute_trace``, and the only
    device buffers created outside a capture are the persistent inputs ``to_device`` made inside ``_capture``."""
    ew = [e for e in SEQ if e[0] == "eager_warm"]
    cap = [e for e in SEQ if e[0] == "capture"]
    assert (len(ew), len(cap)) == (n_eager_warm, n_capture), (ew, cap)
    assert all(e[2] == [] for e in ew), f"_eager_warm with a live trace: {ew}"
    assert [e[1] for e in cap] == sorted(e[1] for e in cap) and all(e[2] == sorted(e[2]) for e in cap)
    assert not [e for e in SEQ if e[0] == "run_stage"]
    assert len([e for e in SEQ if e[0] == "warm"]) == (1 if ew else 0), "port.warm not called exactly once"
    begins = [i for i, e in enumerate(SEQ) if e[0] == "begin"]
    assert len(begins) == len(_begun(t))
    if not begins:
        assert [c for c in t.trace if c[0] == "execute"] == []
        return
    after = SEQ[begins[0]:]
    graphs = [e for e in after if e[0] == "graph"]
    assert len(graphs) <= len(begins) and all(e[2] is True and e[1] == "_capture" for e in graphs), graphs
    assert not [e for e in after if e[0] in ("eager_warm", "run_stage")]
    spans = []                                    # (launch_lo, launch_hi, buf_lo, buf_hi) of every capture
    for c in t.trace:
        if c[0] == "begin":
            spans.append([c[2], None, c[3], None])
        elif c[0] == "end":
            spans[-1][1], spans[-1][3] = c[2], c[3]
    assert all(s[1] is not None for s in spans), "a capture was left open"
    first = [c for c in t.trace if c[0] == "begin"][0]
    out_l = [fake.Stats.launches[i] for i in range(first[2], len(fake.Stats.launches))
             if not any(lo <= i < hi for lo, hi, _, _ in spans)]
    n_exec = len([c for c in t.trace if c[0] == "execute"])
    assert len(out_l) == n_exec and set(out_l) <= {"execute_trace"}, "graph ops outside a capture after the first begin"
    out_b = [i for i in range(first[3], len(fake.Stats.buffers)) if not any(lo <= i < hi for _, _, lo, hi in spans)]
    allowed = [idx for _, in_cap, idx in t.to_dev if in_cap and idx >= first[3]]
    assert out_b == allowed, "a device buffer was created outside a capture after the first begin"


def _assert_eager_windows(cases, runs=1, instr=1):
    """Design 3.3 eager window per case: run 0 (taps: four reads inside the window), ``runs`` timed, ``instr``
    instrumented runs, each sync, t0, _graph, t_ret, sync, t1, the read-back (2 + S reads) and the free."""
    E = ("t", "_eager_run")
    idx = [i for i, e in enumerate(SEQ) if e[:2] == ("graph", "_eager_run")]
    assert len(idx) == len(cases) * (1 + runs + instr), len(idx)
    for n, i in enumerate(idx):
        S = SEQ[i][3]
        assert SEQ[i][2] is False and S == cases[n // (1 + runs + instr)][1]
        j = SEQ.index(("graph_end",), i)
        assert SEQ[i - 2:i] == [("sync",), E], SEQ[i - 2:i]
        inner = SEQ[i + 1:j]
        k = n % (1 + runs + instr)
        if k == 0:
            assert inner == [("read",)] * 4, inner                                  # run 0: the four tap reads
        elif k <= runs:
            assert inner == [], inner
        else:
            assert inner and set(inner) <= {("sync",)}, inner                        # instr: the clock's syncs only
        assert SEQ[j + 1:j + 4 + 2 + S + 1] == [E, ("sync",), E] + [("read",)] * (2 + S) + [("free",)], SEQ[j + 1:j + 10]


def _call_window(S):
    return [("t", "_e2e_call"), ("call", S, "_e2e_call"), ("embed",), ("copy",), ("exec", False)] + \
        [("read",)] * (2 + S) + [("finish", "__call__"), ("call_end",), ("t", "_e2e_call")]


def _decomp_window(S):
    D = ("t", "_decomposed_replay")
    return [D, ("embed",), D, D, ("sync",), D, ("copy",), ("sync",), D, ("exec", False), D, ("sync",), D] + \
        [("read",)] * (2 + S) + [D, ("finish", "_decomposed_replay"), D]


def _pair_window(S):
    return [("call", S, "_cross_pair_round"), ("embed",), ("copy",), ("exec", False)] + [("read",)] * (2 + S) + \
        [("finish", "__call__"), ("call_end",)]


def _pair_events():
    """SEQ from the end of the last cross-S call to the clean-up's synchronize_device: the pair round, if it ran."""
    last = max(i for i, e in enumerate(SEQ) if e[0] == "call" and e[2] == "_cross_s_round")
    end = next(i for i, e in enumerate(SEQ) if e[0] == "sync_main")
    return SEQ[SEQ.index(("call_end",), last) + 1:end]


PAIR_KINDS = {     # the kind of every pair-round step, worked out by hand from the rotation rule (s, r, i, t: below)
    "one": "s s s s s s s s s s s s s s s s s",
    "two": "s r s r s s r r s r s s r s r r s",
    "three": "s r s r i s r s s r i i s i s s r",
    "matrix": "s r s r t s r s s r t s s s r r r",       # MATRIX: S = 1, 2 three kinds, S = 3, 4 two kinds
}


def _kinds(code):
    return [{"s": "synthetic", "r": "real", "i": "real_indoor", "t": "real_tabletop"}[c] for c in code.split()]


def _assert_pair_round(t, r, cases, kinds, identical):
    """A pair round that ran all 17 steps: right after the cross-S round, the port calls are the user's order, each the
    plain call window (no synchronize_device, no clock read), and nothing else until the clean-up; per step i, S, the
    previous S, the kind (``kinds``), ``identical``, status; the 16 pairs covered = all of 4 x 4; each step's copy
    carries its own case's tokens (= the traced phase's first copy of that case: 1 + runs + decomp = 3 per case); the
    running step's stub on disk at its execute_trace, every finished step before it."""
    p, n = r["cross_pairs"], len(PAIR_SEQ)
    assert _pair_events() == [x for S in PAIR_SEQ for x in _pair_window(S)], _pair_events()
    assert [(s["i"], s["S"], s["prev_S"], s["kind"]) for s in p["steps"]] == \
        [(i, S, PAIR_SEQ[i - 1] if i else None, k) for i, (S, k) in enumerate(zip(PAIR_SEQ, kinds))], p["steps"]
    status = ["pass" if x else "fail" for x in identical]
    assert [s["identical"] for s in p["steps"]] == identical and [s["status"] for s in p["steps"]] == status
    assert p["status"] == ("pass" if all(identical) else "fail") and p["all_identical"] is all(identical)
    assert [tuple(x) for x in p["pairs"]] == PAIR_PAIRS and p["pairs_cover_4x4"] is True
    assert sorted(PAIR_PAIRS) == [(a, b) for a in (1, 2, 3, 4) for b in (1, 2, 3, 4)]
    same = [(kinds[i - 1], kinds[i]) for i in range(1, n) if PAIR_SEQ[i - 1] == PAIR_SEQ[i]]
    assert p["same_s_pairs"] == len(same) == 4
    assert p["same_s_pairs_distinct_input"] == len([b for a, b in same if a != b])
    assert len(t.copies) == 3 * len(cases) + len(r["cross_s"]) + n
    first_copy = {c: t.copies[3 * k] for k, c in enumerate(cases)}
    assert all(torch.equal(cp, first_copy[(k, S)]) for cp, S, k in zip(t.copies[-n:], PAIR_SEQ, kinds))
    assert t.pair_disk[-n:] == [status[:i] + ["running"] for i in range(n)], t.pair_disk[-n:]
    assert all(d == [] for d in t.pair_disk[:-n])


def _assert_live_windows(cases, runs=1, decomp=1):
    """Per traced case, in this order: 1 + ``runs`` end-to-end windows (the first one the untimed warm-up), ``decomp``
    decomposed replays, then the trace-input read; nothing but these between them."""
    calls = [i for i, e in enumerate(SEQ) if e[:1] == ("call",) and e[2] == "_e2e_call"]
    assert len(calls) == len(cases) * (1 + runs), len(calls)
    pos = calls[0] - 1
    for kind, S in cases:
        for _ in range(1 + runs):
            w = _call_window(S)
            assert SEQ[pos:pos + len(w)] == w, (kind, S, SEQ[pos:pos + len(w)])
            pos += len(w)
        for _ in range(decomp):
            w = _decomp_window(S)
            assert SEQ[pos:pos + len(w)] == w, (kind, S, SEQ[pos:pos + len(w)])
            pos += len(w)
        assert SEQ[pos] == ("read",), SEQ[pos:pos + 3]                              # trace_input_intact
        pos += 1


TOP_FIELDS = ("schema", "argv", "start", "end", "exit_code", "interrupted", "all_ok", "git", "env", "host", "phases_s",
              "stage1", "order", "knobs", "device", "parts", "ckpt", "released", "targets", "scenes", "runs", "instr",
              "decomp", "mem", "eager", "warm", "cases", "cross_s", "cross_pairs")
EAGER_FIELDS = ("kind", "S", "golden", "status", "tokens_deterministic", "host_embed_vs_golden", "first_call_s",
                "loadavg", "timing_valid", "eager_ms_all", "dispatch_ms_all", "eager_ms", "breakdown_ms",
                "sync_overhead_ms", "repeat_identical", "repeat_identical_all", "input_intact", "taps", "eager_metrics",
                "checks", "fail_reasons", "integrity_ok", "fin0_sha256")
CASE_FIELDS = ("kind", "S", "status", "tid", "loadavg", "gpu_compute_apps", "timing_valid", "warmup_ms", "e2e_ms_all",
               "e2e_ms", "decomp", "decomp_min", "e2e_minus_decomp_sum_ms", "repeat_identical",
               "trace_eq_eager_finished", "trace_eq_eager_raw", "tokens_identical", "trace_input_intact", "metrics",
               "checks", "fail_reasons", "fin0_sha256", "first_timed_sha256")
MEM_FIELDS = ("after_open", "after_weights", "weights_mib_per_bank", "after_eager_phase", "after_warm", "after_replays",
              "after_release", "derived")
DERIVED = ("eager_residue", "trace_bytes", "trace_total", "trace_region_per_bank", "trace_fits", "in_out_dram",
           "dram_four_traces", "dram_total", "dram_headroom", "residual_after_release")
BREAKDOWN = {"backbone", "final_ln", "assemble", "frame", "global", "register", "camera", "dense", "glue",
             "instr_total_all"}
MATRIX = [("synthetic", 1), ("real", 1), ("real_tabletop", 1), ("synthetic", 2), ("real", 2), ("real_tabletop", 2),
          ("synthetic", 3), ("real", 3), ("synthetic", 4), ("real", 4)]


# ---------------------------------------------------------------------------- in-process runs

def test_happy_path_four_traces_absent_scene(driver_env, monkeypatch):
    t = TtnnStandIn()
    rc, r = _main(driver_env, monkeypatch, t, ["--kind", "all", "--S", "1,2,3,4"])
    assert rc == 0 and r["exit_code"] == 0 and r["all_ok"] is True and r["interrupted"] is False, r.get("error")
    assert t.open_kw == [{"device_id": 0, "l1_small_size": 64 << 10, "trace_region_size": 1536 << 20}]
    _assert_traces_released_once(t, 4)
    _assert_cleanup(t)
    _assert_no_eager_after_first_capture(t, 4, 4)
    assert len([i for _, in_cap, i in t.to_dev if in_cap]) == 4      # one persistent input per capture, 3 after begin 1
    for f in TOP_FIELDS:
        assert f in r, f
    assert r["schema"] == "p4-e2e/1" and r["parts"] == list(tvo.PARTS) and r["knobs"] == e2e.EXPECTED_KNOBS
    assert r["stage1"]["sha256"] == _user_sha() and (r["runs"], r["instr"], r["decomp"]) == (1, 1, 1)
    assert r["host"]["torch_threads"] == torch.get_num_threads()
    assert r["targets"] == {"line": TARGET_LINE, "line_all": TARGET_ALL}
    sc = r["scenes"]
    assert sc["absent_pending"] == ["real_indoor"] and sc["kinds_found"] == ["synthetic", "real", "real_tabletop"]
    assert sc["manifest_scenes"] == {"real_tabletop": [1, 2]} and sc["s_values"]["real_tabletop"] == [1, 2]
    assert [tuple(c) for c in sc["cases"]] == MATRIX and sorted(LOADS) == sorted(MATRIX) and len(LOADS) == 10
    assert [(c["kind"], c["S"]) for c in r["eager"]] == MATRIX == [(c["kind"], c["S"]) for c in r["cases"]]
    for c in r["eager"]:
        for f in EAGER_FIELDS:
            assert f in c, f
        assert c["status"] == "pass" and c["integrity_ok"] and c["tokens_deterministic"] and c["input_intact"], c
        assert len(c["repeat_identical_all"]) == 2 and set(c["breakdown_ms"]) == BREAKDOWN, c["breakdown_ms"]
        assert set(c["taps"]) == set(CACHES) and set(c["eager_metrics"]) == {*OUTPUTS, "_per_frame"}
    # the warm: eager warm of every S first, then one capture per S; S=1 with a warm run, the others on the no-warm
    # branch with every earlier trace live
    w = r["warm"]
    assert w["status"] == "pass" and w["captured"] == [1, 2, 3, 4] and w["warm_run_first_only"] is True
    assert [(s["step"], s["S"]) for s in w["steps"]] == [("eager_warm", S) for S in (1, 2, 3, 4)] + \
        [("capture", S) for S in (1, 2, 3, 4)]
    caps = [s for s in w["steps"] if s["step"] == "capture"]
    assert [s["live"] for s in caps] == [[1], [1, 2], [1, 2, 3], [1, 2, 3, 4]]
    assert [s["warm_run"] for s in caps] == [True, False, False, False] and "warm_s" in caps[0]["t"]
    assert all({"DRAM", "L1", "L1_SMALL", "TRACE"} <= set(s["mem"]) for s in w["steps"])
    assert [e[1:] for e in SEQ if e[0] == "capture"] == [(1, []), (2, [1]), (3, [1, 2]), (4, [1, 2, 3])]
    for c in r["cases"]:
        for f in CASE_FIELDS:
            assert f in c, f
        assert c["status"] == "pass" and c["fail_reasons"] == [], c
        assert len(c["e2e_ms_all"]) == 1 and len(c["decomp"]) == 1 and set(c["decomp_min"]) == set(e2e.DECOMP_FIELDS)
        assert set(c["metrics"]) == {*OUTPUTS, "_per_frame"}
        for name in OUTPUTS:
            m = c["metrics"][name]
            assert m["target_scope"] == "end-to-end (P-4)" and m["target_pcc64"] == TARGET_LINE[name]
            assert m["case_target_pcc64"] == (None if c["kind"] == "real_tabletop" else _case_target(c["kind"], c["S"], name))
        assert len(c["metrics"]["_per_frame"]["depth_pcc64"]) == c["S"]
        assert [x["S"] for x in caps if x["tid"] == c["tid"]] == [c["S"]]
    # output digests: fin0 in its eager record; the case record carries the same fin0 digest and the digest of the
    # case's first timed output (bit-equal to fin0 here); four outputs in OUTPUTS order, float32, the case's shapes
    eager_fins = [f for caller, _, f in FINISH if caller == "_eager_case"]
    timed = [f for caller, _, f in CALLS if caller == "_e2e_call"]          # per case: warm-up, then the timed call
    assert len(eager_fins) == len(MATRIX) and len(timed) == 2 * len(MATRIX)
    for n, (e, c) in enumerate(zip(r["eager"], r["cases"])):
        want = e2e._digest4(eager_fins[n])
        assert e["fin0_sha256"] == c["fin0_sha256"] == want == c["first_timed_sha256"]
        assert want == e2e._digest4(timed[2 * n + 1])
        assert list(e["fin0_sha256"]) == list(c["first_timed_sha256"]) == list(OUTPUTS)
        assert [(v["dtype"], v["shape"]) for v in want.values()] == \
            [("float32", list(_shapes(c["S"])[k])) for k in OUTPUTS]
    assert {k: v["identical"] for k, v in r["cross_s"].items()} == {"1": True, "2": True, "3": True, "4": True}
    assert [v["kind"] for v in r["cross_s"].values()] == ["synthetic"] * 4
    assert [e[1:] for e in SEQ if e[0] == "call" and e[2] == "_cross_s_round"] == [(S, "_cross_s_round") for S in (1, 2, 3, 4)]
    _assert_pair_round(t, r, MATRIX, _kinds(PAIR_KINDS["matrix"]), [True] * len(PAIR_SEQ))
    for f in MEM_FIELDS:
        assert f in r["mem"], f
    # memory views that grow with the captures (stand-in: TRACE = captured launches, DRAM = live buffers): every
    # capture adds its own trace bytes and only its persistent input + outputs (3 + S buffers) to DRAM
    d = r["mem"]["derived"]
    assert set(d) == set(DERIVED)
    tid_of = {s["S"]: s["tid"] for s in caps}
    ops = {S: t.ops[tid_of[S]] for S in (1, 2, 3, 4)}
    assert len(set(ops.values())) == 4 and all(n > 0 for n in ops.values()), ops
    assert d["trace_bytes"] == {str(S): ops[S] * t.TRACE_BYTES_PER_OP for S in (1, 2, 3, 4)}, d["trace_bytes"]
    assert d["trace_total"] == sum(ops.values()) * t.TRACE_BYTES_PER_OP and d["trace_fits"] is True
    assert d["trace_region_per_bank"] == r["mem"]["after_warm"]["TRACE"]["total_bytes_per_bank"] > 0
    assert d["in_out_dram"] == {str(S): (3 + S) * t.DRAM_BYTES_PER_BUFFER for S in (1, 2, 3, 4)}, d["in_out_dram"]
    assert d["eager_residue"] > 0 and d["dram_four_traces"] == r["mem"]["after_warm"]["DRAM"]["allocated_bytes_per_bank"]
    assert d["dram_headroom"] == d["dram_total"] - d["dram_four_traces"] > 0
    assert r["mem"]["after_release"]["TRACE"]["allocated_bytes_per_bank"] == 0
    assert r["released"] > 4
    # the JSON on disk: every eager case before the first capture, every warm step before the next capture, every
    # finished case before the next case, the running case's stub before its first replay, then the cross-S round (4)
    # and the pair round (17)
    assert [d for d in t.disk if d[0] == "begin"] == [("begin", 4 + k, 10) for k in range(4)], t.disk
    assert [d for d in t.disk if d[0] == "exec"] == [("exec", i + 1, True, "running") for i in range(10)
                                                     for _ in range(3)] + [("exec", 10, True, "pass")] * 21, t.disk


@pytest.mark.parametrize("present", (True, False))
def test_scenes_from_golden_io(driver_env, monkeypatch, present):
    """The case matrix comes from golden_io: ``s_values("real_tabletop")`` patched to (2,) gives only its S=2; a pending
    scene listed in the manifest is selected by ``--kind all`` and is no longer reported absent.  Stopped by a SIGINT in
    open_device (after the host work)."""
    orig = gio.s_values
    monkeypatch.setattr(gio, "s_values", lambda kind: (2,) if kind == "real_tabletop" else orig(kind))
    if present:
        scenes = {**SCENES, "real_indoor": (1, 2, 3, 4)}
        (driver_env / "golden" / "MANIFEST.json").write_text(
            json.dumps({"scenes": {k: {"S_values": list(v)} for k, v in scenes.items()}}))
    t = TtnnStandIn("open")
    rc, r = _main(driver_env, monkeypatch, t, ["--kind", "all", "--S", "1,2"])
    assert rc == 130 and r["interrupted"] is True and t.event is None
    expect = [("synthetic", 1), ("real", 1)] + ([("real_indoor", 1)] if present else []) + \
        [("synthetic", 2), ("real", 2), ("real_tabletop", 2)] + ([("real_indoor", 2)] if present else [])
    assert [tuple(c) for c in r["scenes"]["cases"]] == expect and sorted(LOADS) == sorted(expect)
    assert r["scenes"]["s_values"]["real_tabletop"] == [2]
    assert r["scenes"]["absent_pending"] == ([] if present else ["real_indoor"])
    _assert_cleanup(t, port_built=False)
    _assert_no_eager_after_first_capture(t, 0, 0)
    assert r["eager"] == [] and r["cases"] == [] and t.trace == []


WHERE = ("open", "eager_phase", "eager_warm", "capture_warm_run", "begin_2", "graph_2", "end_2", "after_end_2", "mark_2",
         "after_warm", "replay", "read", "decomp_sync", "cross_s")
PORT_EVENTS = {"eager_phase", "eager_warm", "capture_warm_run", "graph_2", "cross_s"}
COUNTS = {"open": (0, 0, 0), "eager_phase": (0, 0, 0), "eager_warm": (2, 0, 0), "capture_warm_run": (2, 1, 0)}


@pytest.mark.parametrize("where", WHERE)
def test_interrupt_paths(driver_env, monkeypatch, where):
    t = TtnnStandIn(None if where in PORT_EVENTS else where)
    rc, r = _main(driver_env, monkeypatch, t, ["--kind", "synthetic", "--S", "1,2", "--instr", "0"],
                  port_event=where if where in PORT_EVENTS else None)
    assert rc == 130 and r["interrupted"] is True and r["exit_code"] == 130 and r["all_ok"] is False
    assert t.event is None and HookedPort.event is None, "the injected SIGINT never fired"
    n_ew, n_cap, n_begun = COUNTS.get(where, (2, 2, 2))
    _assert_traces_released_once(t, n_begun)
    _assert_cleanup(t, port_built=where != "open")
    _assert_no_eager_after_first_capture(t, n_ew, n_cap)
    if where == "open":
        assert "device" not in r and r["eager"] == [] and "released" not in r and "after_open" not in r["mem"]
    elif where == "eager_phase":
        assert r["eager"][0]["status"] == "interrupted" and r["warm"]["status"] == "pending"
    elif where in ("eager_warm", "capture_warm_run", "begin_2", "graph_2", "end_2", "after_end_2", "mark_2"):
        assert [c["status"] for c in r["eager"]] == ["pass", "pass"] and r["warm"]["status"] == "interrupted"
        assert r["cases"] == []
    elif where == "after_warm":
        assert r["warm"]["status"] == "running" and r["cases"] == []
    elif where in ("replay", "read", "decomp_sync"):
        assert r["warm"]["status"] == "pass" and r["cases"][0]["status"] == "interrupted" and len(r["cases"]) == 1
    else:
        assert [c["status"] for c in r["cases"]] == ["pass", "pass"] and r["cross_s"]["1"]["status"] == "running"


def test_sigint_during_release_is_ignored(driver_env, monkeypatch):
    t = TtnnStandIn("release")
    rc, r = _main(driver_env, monkeypatch, t, ["--kind", "synthetic", "--S", "1,2", "--instr", "0"])
    assert t.event is None, "the injected SIGINT never fired"
    assert rc == 0 and r["all_ok"] is True and r["interrupted"] is False and "cleanup_errors" not in r
    _assert_traces_released_once(t, 2)
    _assert_cleanup(t)
    _assert_no_eager_after_first_capture(t, 2, 2)


def test_capture_error_releases_live_traces(driver_env, monkeypatch):
    """``end_trace_capture`` raises at capture 3 of 4 (3 is ended once and abandoned: released by ``_capture``); traces
    1 and 2 are released once by the clean-up; 4 never begins; rc 3."""
    t = TtnnStandIn("end_raises_3")
    rc, r = _main(driver_env, monkeypatch, t, ["--kind", "synthetic", "--S", "1,2,3,4", "--instr", "0"])
    assert rc == 3 and r["all_ok"] is False and "injected end_raises_3" in r["error"] and t.event is None
    _assert_traces_released_once(t, 3)
    tids = _begun(t)
    rel = [c[1] for c in t.trace if c[0] == "release"]
    assert rel == [tids[2], tids[0], tids[1]], t.trace                     # abandoned at once, then the clean-up
    assert SEQ.index(("release_trace", tids[2])) < SEQ.index(("release", True)) < SEQ.index(("release_trace", tids[0]))
    _assert_cleanup(t)
    _assert_no_eager_after_first_capture(t, 4, 3)
    assert r["warm"]["status"] == "error" and [s["S"] for s in r["warm"]["steps"] if s["step"] == "capture"] == [1, 2]
    assert r["cases"] == [] and not [c for c in t.trace if c[0] == "execute"]


def test_release_failure_does_not_skip_other_traces(driver_env, monkeypatch):
    t = TtnnStandIn("release_raises_1")
    rc, r = _main(driver_env, monkeypatch, t, ["--kind", "synthetic", "--S", "1,2,3,4", "--instr", "0"])
    assert t.event is None and rc == 3 and r["exit_code"] == 3 and r["all_ok"] is False
    assert r["cleanup_errors"] == ["port.release: RuntimeError: injected release_raises_1"], r.get("cleanup_errors")
    tids = _begun(t)
    _assert_traces_released_once(t, 4, kept=tids[:1])
    assert [c[1] for c in t.trace if c[0] == "release"] == tids[1:]
    _assert_cleanup(t, no_live=False)                    # closed once; the failed trace is still in the fake
    _assert_no_eager_after_first_capture(t, 4, 4)
    assert all(c["status"] == "pass" for c in r["eager"] + r["cases"]) and "released" not in r
    assert "after_release" in r["mem"] and "derived" in r["mem"]


@pytest.mark.parametrize("where", ("normal", "replay"))
def test_cleanup_sync_error_still_releases_and_closes(driver_env, monkeypatch, where):
    """The clean-up's synchronize_device raises (e.g. tt-metal refuses it): recorded in ``cleanup_errors``, and the
    release, the after_release memory view and close_device still run; rc 0 becomes 3, a worse rc (130) stays."""
    t = TtnnStandIn(None if where == "normal" else where, sync_raises=True)
    rc, r = _main(driver_env, monkeypatch, t, ["--kind", "synthetic", "--S", "1,2", "--instr", "0"])
    assert rc == r["exit_code"] == (3 if where == "normal" else 130) and r["all_ok"] is False and t.event is None
    assert r["cleanup_errors"] == ["synchronize_device: RuntimeError: injected cleanup_sync_raises"], r["cleanup_errors"]
    assert r["released"] > 2 and {"DRAM", "TRACE"} <= set(r["mem"]["after_release"])
    _assert_traces_released_once(t, 2)
    _assert_cleanup(t)
    _assert_no_eager_after_first_capture(t, 2, 2)


def test_host_phase_exception_is_recorded_apart_from_a_refusal(driver_env, monkeypatch):
    """An exception in the host phase (golden, model, tokens) ends with rc 2 like a refusal, but a refusal writes no
    JSON (``test_refusals``) while this writes one with ``error`` and ``traceback``; the device is never opened."""
    def broken(*args, **kw):
        raise ValueError("injected golden read error")
    monkeypatch.setattr(gio, "load_case", broken)
    t = TtnnStandIn()
    rc, r = _main(driver_env, monkeypatch, t, ["--kind", "synthetic", "--S", "1"])
    assert rc == 2 and r is not None and r["exit_code"] == 2 and r["interrupted"] is False
    assert r["error"] == "ValueError: injected golden read error" and "load_case_data" in r["traceback"]
    assert "device" not in r and t.opened == [] and not [e for e in SEQ if e[0] in ("sync_main", "release", "close")]


MiB = 1 << 20


def _mv(dram, trace, dram_total=3882 * MiB, trace_total=192 * MiB):
    def one(alloc, total):
        return {"num_banks": 8, "total_bytes_per_bank": total, "allocated_bytes_per_bank": alloc,
                "free_bytes_per_bank": total - alloc, "largest_free_block_bytes_per_bank": total - alloc}
    return {"DRAM": one(dram, dram_total), "L1": one(0, 1 << 20), "L1_SMALL": one(0, 64 << 10),
            "TRACE": one(trace, trace_total)}


def _mem_report(trace_region):
    """Hand-made allocator history (bytes per bank): DRAM and TRACE grow by a different amount at every capture."""
    base = 301 * MiB + 12288
    steps = [{"step": "eager_warm", "S": S, "mem": _mv(300 * MiB + 12288 + S * 256 * 1024, 0)} for S in (1, 2, 3, 4)]
    dram, trace = base, 0
    for S, (dd, dt) in zip((1, 2, 3, 4), ((MiB // 2 + 1024, 2 * MiB + 64), (MiB + 2048, 3 * MiB + 128),
                                          (3 * MiB // 2 + 3072, 4 * MiB + 192), (2 * MiB + 4096, 5 * MiB + 256))):
        dram, trace = dram + dd, trace + dt
        steps.append({"step": "capture", "S": S, "mem": _mv(dram, trace, trace_total=trace_region)})
    mem = {"after_open": _mv(10 * MiB + 4096, 0), "after_weights": _mv(286 * MiB + 4096, 0),
           "after_eager_phase": _mv(300 * MiB + 12288, 0), "after_warm": _mv(dram, trace, trace_total=trace_region),
           "after_replays": _mv(dram, trace, trace_total=trace_region), "after_release": _mv(11 * MiB + 4096, MiB)}
    return {"mem": mem, "warm": {"steps": steps}}


@pytest.mark.parametrize("region,fits", ((192 * MiB, True), (13 * MiB + 640, True), (13 * MiB, False)))
def test_derive_mem_values(region, fits):
    """Every derived memory value from a hand-made report: trace bytes from TRACE (not DRAM) per capture, the
    persistent input/output DRAM per capture, the totals, and ``trace_fits`` (13 MiB + 640 is exactly the total)."""
    d = e2e._derive_mem(_mem_report(region))
    assert set(d) == set(DERIVED)
    assert d["eager_residue"] == 14 * MiB + 8192
    assert d["trace_bytes"] == {"1": 2 * MiB + 64, "2": 3 * MiB + 128, "3": 4 * MiB + 192, "4": 5 * MiB + 256}
    assert d["in_out_dram"] == {"1": MiB // 2 + 1024, "2": MiB + 2048, "3": 3 * MiB // 2 + 3072, "4": 2 * MiB + 4096}
    assert d["trace_total"] == 13 * MiB + 640                      # 14 MiB + 640 live, 1 MiB still held after release
    assert d["trace_region_per_bank"] == region and d["trace_fits"] is fits
    four = 301 * MiB + 12288 + 5 * MiB + 10240
    assert d["dram_four_traces"] == four and d["dram_total"] == 3882 * MiB and d["dram_headroom"] == 3882 * MiB - four
    assert d["residual_after_release"] == MiB
    empty = e2e._derive_mem({"mem": {"after_open": _mv(MiB, 0)}, "warm": {"steps": []}})
    assert empty["trace_bytes"] == {} and empty["in_out_dram"] == {}
    assert all(empty[k] is None for k in DERIVED if k not in ("trace_bytes", "in_out_dram")), empty


class _ScriptedClock(_Clock):
    """``perf_counter`` in the three window functions returns a synthetic time (other callers: real time): per window
    the increments below, scaled per run so that every per-run time differs and the minimum is neither the first nor
    the last run (per case: eager runs 0..3, end-to-end calls 0..3 (0 = warm-up), decomposed replays 0..2)."""

    EAGER = (0.009, 0.005, 0.002, 0.003)
    E2E = (0.011, 0.006, 0.004, 0.008)
    DECOMP = (3.0, 1.0, 2.0)
    DECOMP_STEP = (1.0, 0.5, 0.25, 0.75, 0.125, 2.0, 0.375, 0.625)     # ms: tb-ta, tc-tb, td_-tc, ..., ti-th

    def __init__(self):
        self.now, self.n = 1000.0, {}

    def perf_counter(self):
        caller = sys._getframe(1).f_code.co_name
        if caller not in self.WINDOWS:
            return time.perf_counter()
        SEQ.append(("t", caller))
        i = self.n.get(caller, 0)
        self.n[caller] = i + 1
        if caller == "_eager_run":
            r, pos = divmod(i, 3)
            self.now += (1.0, self.EAGER[r % 4] / 2, self.EAGER[r % 4] / 2)[pos]
        elif caller == "_e2e_call":
            r, pos = divmod(i, 2)
            self.now += (1.0, self.E2E[r % 4])[pos]
        else:
            r, pos = divmod(i, 9)
            self.now += 1.0 if pos == 0 else self.DECOMP[r % 3] * self.DECOMP_STEP[pos - 1] / 1e3
        return self.now


def test_best_of_runs_is_the_minimum(driver_env, monkeypatch):
    clock = _ScriptedClock()
    monkeypatch.setattr(e2e, "time", clock)
    t = TtnnStandIn()
    rc, r = _main(driver_env, monkeypatch, t, ["--kind", "synthetic", "--S", "1,2", "--runs", "3", "--instr", "0",
                                               "--decomp", "3"])
    assert rc == 0 and r["all_ok"] is True, r.get("error")
    assert clock.n == {"_eager_run": 2 * 4 * 3, "_e2e_call": 2 * 4 * 2, "_decomposed_replay": 2 * 3 * 9}, clock.n
    unit = {"host_embed_ms": 1.0, "host_input_ms": 0.5, "upload_ms": 0.75, "execute_dispatch_ms": 0.125,
            "execute_ms": 2.125, "read_ms": 0.375, "finish_ms": 0.625}
    unit["sum_ms"] = 5.375
    for e in r["eager"]:
        assert e["eager_ms_all"] == pytest.approx([5.0, 2.0, 3.0]) and e["eager_ms"] == pytest.approx(2.0), e
        assert e["dispatch_ms_all"] == pytest.approx([2.5, 1.0, 1.5]) and e["first_call_s"] == 0.009
    for c in r["cases"]:
        assert c["warmup_ms"] == pytest.approx(11.0) and c["e2e_ms_all"] == pytest.approx([6.0, 4.0, 8.0])
        assert c["e2e_ms"] == pytest.approx(4.0)
        assert [d for d in c["decomp"]] == [pytest.approx({k: f * v for k, v in unit.items()}) for f in clock.DECOMP]
        assert c["decomp_min"] == pytest.approx(unit) and c["e2e_minus_decomp_sum_ms"] == pytest.approx(4.0 - 5.375)
    _assert_cleanup(t)
    _assert_no_eager_after_first_capture(t, 2, 2)


# ---------------------------------------------------------------------------- checks

def _pcc64_when(live_low):
    return lambda a, b: 0.5 if _live() == live_low else 1.0


CHECK_CASES = {
    # name: (stand-in event, port event, patches, rc, eager reasons (first case), case reasons (first case), captured)
    "traced_pcc64_low": (None, None, {"pcc64": _pcc64_when(True)}, 1, [], ["mandatory line: float64 PCC below 0.99"], True),
    "pcc32_low_only": (None, None, {"pcc": lambda a, b: 0.5}, 0, [], [], True),
    "eager_pcc64_low": (None, None, {"pcc64": _pcc64_when(False)}, 1, ["mandatory line: float64 PCC below 0.99"], [], True),
    "replay_ne_eager": ("ones", None, {}, 1, [], ["trace_eq_eager_finished failed", "trace_eq_eager_raw failed"], True),
    "finished_ne_eager": ("call_ones", None, {}, 1, [], ["trace_eq_eager_finished failed"], True),
    "raw_ne_eager": ("decomp_ones", None, {}, 1, [], ["trace_eq_eager_raw failed"], True),
    "traced_repeat": ("first_call_value", None, {}, 1, [], ["repeat_identical failed"], True),
    "trace_input": ("trace_input", None, {}, 1, [], ["trace_input_intact failed"], True),
    "cross_s": ("cross_value", None, {}, 1, [], [], True),
    "eager_repeat": ("eager_read", None, {}, 1, ["repeat_identical failed"], None, False),
    "eager_input": ("eager_input", None, {}, 1, ["input_intact failed"], None, False),
    "tokens_nondeterministic": (None, None, {"tokens": "alternate"}, 1, ["tokens_deterministic failed"], None, False),
    "tokens_not_identical": (None, None, {"tokens": "live"}, 1, [], ["tokens_identical failed"], True),
    "warm_drop": (None, "warm_drop", {}, 3, [], [], True),
}


@pytest.mark.parametrize("name", tuple(CHECK_CASES))
def test_check_failures(driver_env, monkeypatch, name):
    """Every check fails its run on its own (deleting any one of them makes one of these cases fail): the traced ones
    keep the phase going (rc 1), the eager integrity ones stop before ``warm`` (no begin, rc 1), an eager PCC miss still
    captures (rc 1), a float32-only miss is not a failure (float64 judges), a missing trace is an error with no call."""
    event, port_event, patches, want_rc, eager_reasons, case_reasons, captured = CHECK_CASES[name]
    if "pcc64" in patches:
        monkeypatch.setattr(metrics, "pcc64", patches["pcc64"])
    if "pcc" in patches:
        monkeypatch.setattr(metrics, "pcc", patches["pcc"])
    if "tokens" in patches:
        orig, n = omega_host.backbone_input_tokens, [0]

        def tokens(model, images, order=None):
            n[0] += 1
            out = orig(model, images, order)
            bump = (n[0] % 2 == 0) if patches["tokens"] == "alternate" else _live()
            return out + 1e-3 if bump else out
        monkeypatch.setattr(omega_host, "backbone_input_tokens", tokens)
    t = TtnnStandIn(event)
    rc, r = _main(driver_env, monkeypatch, t, ["--kind", "synthetic", "--S", "1,2", "--instr", "0"],
                  port_event=port_event)
    assert HookedPort.event is None, "the injected port event never fired"
    if event == "eager_input":                           # the one-shot data event (the others act on every read)
        assert t.event is None, "the injected event never fired"
    assert rc == want_rc and r["exit_code"] == want_rc and r["all_ok"] is (want_rc == 0), (rc, r.get("error"))
    # --S 1,2: the pair round is skipped when reached (the rc above is the one before it existed), never reached after
    # an eager integrity failure or a traced-phase error
    pairs = r["cross_pairs"]
    assert pairs["status"] == ("skipped" if captured and name != "warm_drop" else "pending"), pairs
    _assert_cleanup(t)
    e0 = r["eager"][0]
    assert e0["fail_reasons"] == eager_reasons, e0["fail_reasons"]
    if not captured:                                     # an eager integrity check failed: no warm, no capture
        assert t.trace == [] and e0["integrity_ok"] is False and r["warm"]["status"].startswith("skipped")
        assert [c["status"] for c in r["eager"]] == ["fail", "skipped"]
        assert [c["status"] for c in r["cases"]] == ["skipped", "skipped"]
        _assert_no_eager_after_first_capture(t, 0, 0)
        return
    _assert_traces_released_once(t, 2)
    assert e0["integrity_ok"] is True and len(r["eager"]) == 2
    if name == "warm_drop":
        assert r["warm"]["status"] == "fail" and r["warm"]["fail_reasons"] == ["traces_live failed"]
        assert [c["status"] for c in r["cases"]] == ["pass", "error"] and "no live full-graph trace" in r["cases"][1]["error"]
        assert not [e for e in SEQ if e[0] == "call" and e[1] == 2], "a call was made for the missing trace"
        _assert_no_eager_after_first_capture(t, 2, 2)
        return
    _assert_no_eager_after_first_capture(t, 2, 2)
    assert r["warm"]["status"] == "pass" and len(r["cases"]) == 2, "the traced phase stopped after a failed check"
    assert r["cases"][0]["fail_reasons"] == case_reasons, r["cases"][0]["fail_reasons"]
    if name in ("traced_pcc64_low", "eager_pcc64_low", "replay_ne_eager", "finished_ne_eager", "raw_ne_eager",
                "trace_input", "tokens_not_identical"):
        assert r["cases"][1]["fail_reasons"] == case_reasons
    if name == "eager_pcc64_low":
        assert all(c["fail_reasons"] == eager_reasons for c in r["eager"])
    if name == "pcc32_low_only":
        assert all(c["metrics"][n]["mandatory_ok_pcc32"] is False for c in r["cases"] for n in OUTPUTS)
    cross = {k: v.get("identical") for k, v in r["cross_s"].items()}
    assert cross == ({"1": False, "2": False} if name == "cross_s" else {"1": True, "2": True}), cross


# ---------------------------------------------------------------------------- the pair round (17 replays, 16 pairs)

@pytest.mark.parametrize("name", tuple(PAIR_KINDS))
def test_cross_pair_plan_rotation(name):
    """``_cross_pair_plan``: the S of every step is the user's order; the kind rotates over the kinds of that S in case
    order, per visit of S (``PAIR_KINDS``, worked out by hand); with two or three kinds the four back-to-back same-S
    replays get two different kinds, with one kind the same kind every time."""
    cases = {"one": [("synthetic", S) for S in (1, 2, 3, 4)],
             "two": [(k, S) for S in (1, 2, 3, 4) for k in ("synthetic", "real")],
             "three": [(k, S) for S in (1, 2, 3, 4) for k in ("synthetic", "real", "real_indoor")],
             "matrix": MATRIX}[name]
    plan = e2e._cross_pair_plan(cases)
    assert [S for S, _ in plan] == list(PAIR_SEQ)
    assert [k for _, k in plan] == _kinds(PAIR_KINDS[name]), plan
    same = [(plan[i - 1][1], plan[i][1]) for i in range(1, len(plan)) if plan[i - 1][0] == plan[i][0]]
    assert len(same) == 4 and all((a != b) is (name != "one") for a, b in same), same


def test_cross_pair_fault_at_one_step(driver_env, monkeypatch, capsys):
    """One kind, all four traces: the reads of pair-round step PAIR_AT (S 4 -> 2) come back off by 1e-3.  Exactly that
    step is ``identical: false``, every later step still runs and passes, the 16 pairs are still covered; rc 1,
    all_ok false, everything before the round passes; the same input at every visit of an S (one kind); the summary
    line names the step."""
    t = TtnnStandIn("pair_value")
    rc, r = _main(driver_env, monkeypatch, t, ["--kind", "synthetic", "--S", "1,2,3,4", "--instr", "0"])
    assert rc == 1 and r["exit_code"] == 1 and r["all_ok"] is False, r.get("error")
    assert [c["status"] for c in r["eager"] + r["cases"]] == ["pass"] * 8 and r["warm"]["status"] == "pass"
    assert {k: v["identical"] for k, v in r["cross_s"].items()} == {"1": True, "2": True, "3": True, "4": True}
    _assert_pair_round(t, r, [("synthetic", S) for S in (1, 2, 3, 4)], _kinds(PAIR_KINDS["one"]),
                       [i != PAIR_AT for i in range(len(PAIR_SEQ))])
    assert r["cross_pairs"]["same_s_pairs_distinct_input"] == 0
    _assert_traces_released_once(t, 4)
    _assert_cleanup(t)
    _assert_no_eager_after_first_capture(t, 4, 4)
    out = capsys.readouterr().out
    assert "summary cross_pairs: fail steps 17/17 pairs_cover_4x4 True same-S pairs with distinct inputs 0/4" in out
    assert f"status] [[{PAIR_AT}, 4, 2, 'synthetic', 'fail']]" in out


@pytest.mark.parametrize("moved", ("fin0", "first_timed"))
def test_cross_pair_reference_is_the_cases_eager_fin0(driver_env, monkeypatch, moved):
    """Two kinds.  ``fin0``: the eager reference of (real, 3) is moved by 1e-3 after its eager case (its replays are
    right): exactly the two pair steps of (real, 3) fail while those of (synthetic, 3) pass (each step's own case, not
    another kind's), the traced case (real, 3) fails trace_eq_eager_finished, the cross-S round (first timed output,
    synthetic) passes.  ``first_timed``: every case's first timed output is moved after its traced case: the cross-S
    round fails and the pair round passes (it never compares with the first timed output).  rc 1 in both."""
    target = ("real", 3)

    def move(fin):
        return {**fin, "pose_enc": fin["pose_enc"] + 1e-3}

    if moved == "fin0":
        eager_case = e2e._eager_case

        def patched(ctx, kind, S, data, res):
            eager_case(ctx, kind, S, data, res)
            if (kind, S) == target:
                data["fin0"] = move(data["fin0"])
        monkeypatch.setattr(e2e, "_eager_case", patched)
    else:
        traced_case = e2e._traced_case

        def patched(ctx, kind, S, data, res):
            traced_case(ctx, kind, S, data, res)
            data["first_timed"] = move(data["first_timed"])
        monkeypatch.setattr(e2e, "_traced_case", patched)
    t = TtnnStandIn()
    rc, r = _main(driver_env, monkeypatch, t, ["--kind", "synthetic,real", "--S", "1,2,3,4", "--instr", "0"])
    assert rc == 1 and r["exit_code"] == 1 and r["all_ok"] is False, r.get("error")
    kinds = _kinds(PAIR_KINDS["two"])
    if moved == "fin0":
        identical = [(k, S) != target for S, k in zip(PAIR_SEQ, kinds)]
        assert [i for i, x in enumerate(identical) if not x] == [6, 14]
        assert [(c["kind"], c["S"], c["fail_reasons"]) for c in r["cases"] if c["status"] != "pass"] == \
            [("real", 3, ["trace_eq_eager_finished failed"])]
    else:
        identical = [True] * len(PAIR_SEQ)
        assert all(c["status"] == "pass" for c in r["cases"])
    assert {k: v["identical"] for k, v in r["cross_s"].items()} == {str(S): moved == "fin0" for S in (1, 2, 3, 4)}
    _assert_pair_round(t, r, [(k, S) for S in (1, 2, 3, 4) for k in ("synthetic", "real")], kinds, identical)
    assert r["cross_pairs"]["same_s_pairs_distinct_input"] == 4
    _assert_cleanup(t)
    _assert_no_eager_after_first_capture(t, 4, 4)


@pytest.mark.parametrize("kind,S", (("synthetic", "1"), ("synthetic", "1,2,3"), ("real_tabletop", "1,2,3,4")))
def test_cross_pair_round_skipped_without_four_traces(driver_env, monkeypatch, capsys, kind, S):
    """Without all four traces live (``--S 1``, ``--S 1,2,3``, or a kind that offers only S = 1, 2 under
    ``--S 1,2,3,4``) the pair round is ``skipped`` with its reason and makes no call; the run passes as before (rc 0,
    all_ok) and logs no pair summary line."""
    t = TtnnStandIn()
    rc, r = _main(driver_env, monkeypatch, t, ["--kind", kind, "--S", S, "--instr", "0"])
    assert rc == 0 and r["exit_code"] == 0 and r["all_ok"] is True, r.get("error")
    S_list = sorted({c["S"] for c in r["cases"]})
    assert S_list == ([1, 2] if kind == "real_tabletop" else [int(s) for s in S.split(",")])
    assert r["cross_pairs"] == {"status": "skipped", "reason": f"S list {S_list} != [1, 2, 3, 4]: the pair round needs "
                                                               "all four traces live"}, r["cross_pairs"]
    assert not [e for e in SEQ if e[0] == "call" and e[2] == "_cross_pair_round"] and _pair_events() == []
    assert len(r["cross_s"]) == len(S_list) and "cross_pairs" in r["phases_s"]
    assert "summary cross_pairs" not in capsys.readouterr().out
    _assert_traces_released_once(t, len(S_list))
    _assert_cleanup(t)
    _assert_no_eager_after_first_capture(t, len(S_list), len(S_list))


@pytest.mark.parametrize("event", ("pair_raises", "cross_pair"))
def test_cross_pair_round_stops_at_an_exception(driver_env, monkeypatch, event):
    """An exception (``pair_raises``) or the watchdog's SIGINT (``cross_pair``) at the entry of pair-round call
    PAIR_AT + 1: the round stops there (no later call), that step is recorded (error and traceback / interrupted), the
    earlier steps passed; rc 3 (the error in the step, not a top-level error) / 130; every trace released once, the
    clean-up complete."""
    t = TtnnStandIn()
    rc, r = _main(driver_env, monkeypatch, t, ["--kind", "synthetic", "--S", "1,2,3,4", "--instr", "0"],
                  port_event=event)
    assert HookedPort.event is None, "the injected port event never fired"
    p = r["cross_pairs"]
    assert _pair_events() == [x for S in PAIR_SEQ[:PAIR_AT] for x in _pair_window(S)] + \
        [("call", PAIR_SEQ[PAIR_AT], "_cross_pair_round")], _pair_events()
    assert [(s["i"], s["S"], s["identical"], s["status"]) for s in p["steps"][:-1]] == \
        [(i, S, True, "pass") for i, S in enumerate(PAIR_SEQ[:PAIR_AT])], p["steps"]
    last = p["steps"][-1]
    assert (len(p["steps"]), last["i"], last["prev_S"], last["S"]) == (PAIR_AT + 1, PAIR_AT, 4, 2) and \
        "identical" not in last, last
    if event == "pair_raises":
        assert rc == r["exit_code"] == 3 and r["interrupted"] is False and "error" not in r
        assert last["status"] == "error" and last["error"] == "RuntimeError: injected pair_raises"
        assert "injected pair_raises" in last["traceback"]
        assert p["status"] == "error" and p["all_identical"] is False and p["pairs_cover_4x4"] is False
        assert [tuple(x) for x in p["pairs"]] == PAIR_PAIRS[:PAIR_AT - 1]
    else:
        assert rc == r["exit_code"] == 130 and r["interrupted"] is True
        assert last["status"] == "interrupted" and p["status"] == "interrupted" and "pairs" not in p
    assert r["all_ok"] is False and all(c["status"] == "pass" for c in r["eager"] + r["cases"])
    _assert_traces_released_once(t, 4)
    _assert_cleanup(t)
    _assert_no_eager_after_first_capture(t, 4, 4)


@pytest.mark.parametrize("name", OUTPUTS)
def test_cross_pair_compares_each_output(driver_env, monkeypatch, name):
    """Each of the four finished outputs alone is moved by 1e-3 at pair-round step PAIR_AT (after ``_finish``; the
    other three outputs and the raw reads stay right): exactly that step is ``identical: false`` and rc 1, so the
    round's comparison fails here if it leaves any one output out."""
    t = TtnnStandIn()
    rc, r = _main(driver_env, monkeypatch, t, ["--kind", "synthetic", "--S", "1,2,3,4", "--instr", "0"],
                  port_event=f"pair_{name}")
    assert HookedPort.event is None, "the injected port event never fired"
    assert rc == 1 and r["exit_code"] == 1 and r["all_ok"] is False, r.get("error")
    assert [c["status"] for c in r["eager"] + r["cases"]] == ["pass"] * 8
    assert all(v["identical"] is True for v in r["cross_s"].values())
    _assert_pair_round(t, r, [("synthetic", S) for S in (1, 2, 3, 4)], _kinds(PAIR_KINDS["one"]),
                       [i != PAIR_AT for i in range(len(PAIR_SEQ))])
    fins = [f for caller, _, f in CALLS if caller == "_cross_pair_round"]
    same_case = fins[PAIR_SEQ.index(PAIR_SEQ[PAIR_AT])]          # step 2: the same S and kind, not moved
    assert [k for k in OUTPUTS if not torch.equal(fins[PAIR_AT][k], same_case[k])] == [name]
    _assert_traces_released_once(t, 4)
    _assert_cleanup(t)
    _assert_no_eager_after_first_capture(t, 4, 4)


def test_cross_pair_round_missing_trace_makes_no_call(driver_env, monkeypatch):
    """The trace of S = 2 is released right after pair-round step PAIR_AT - 1 (S = 4) returned: at step PAIR_AT
    (4 -> 2) ``_require_trace`` refuses before any call, so the class's non-replay path (eager warm or capture with
    traces live) is never reached: no ``port(...)`` for that step or any later one, the error on that step (not a
    top-level error), rc 3; nothing captured again, every trace released once."""
    t = TtnnStandIn()
    rc, r = _main(driver_env, monkeypatch, t, ["--kind", "synthetic", "--S", "1,2,3,4", "--instr", "0"],
                  port_event="pair_drop")
    assert HookedPort.event is None, "the injected port event never fired"
    assert rc == r["exit_code"] == 3 and r["all_ok"] is False and r["interrupted"] is False and "error" not in r
    tid2 = next(s["tid"] for s in r["warm"]["steps"] if s["step"] == "capture" and s["S"] == 2)
    assert _pair_events() == [x for S in PAIR_SEQ[:PAIR_AT] for x in _pair_window(S)] + [("release_trace", tid2)], \
        _pair_events()
    assert [e[1] for e in SEQ if e[0] == "call" and e[2] == "_cross_pair_round"] == list(PAIR_SEQ[:PAIR_AT])
    p = r["cross_pairs"]
    last = p["steps"][-1]
    assert [s["status"] for s in p["steps"]] == ["pass"] * PAIR_AT + ["error"] and p["status"] == "error"
    assert (last["i"], last["prev_S"], last["S"]) == (PAIR_AT, 4, 2) and "identical" not in last, last
    assert last["error"] == "RuntimeError: S=2: no live full-graph trace (live [1, 3, 4]); no call made", last["error"]
    assert all(c["status"] == "pass" for c in r["eager"] + r["cases"])
    _assert_traces_released_once(t, 4)
    _assert_cleanup(t)
    _assert_no_eager_after_first_capture(t, 4, 4)


# ---------------------------------------------------------------------------- windows and pairing

def test_windows_pinned(driver_env, monkeypatch):
    """Eager windows (run 0 with taps, timed, instr); per traced case the untimed warm-up call, then ``--runs`` timed
    calls, each ``[t, call, embed, copy, exec(blocking=False), reads, finish, call_end, t]`` with no synchronize_device;
    the decomposed replays in the order of design 3.3; the trace-input read last."""
    t = TtnnStandIn()
    cases = [("synthetic", 1), ("real_tabletop", 1), ("synthetic", 2), ("real_tabletop", 2)]
    rc, r = _main(driver_env, monkeypatch, t, ["--kind", "real_tabletop,synthetic", "--S", "1,2", "--runs", "2",
                                               "--decomp", "2"])
    assert rc == 0 and r["all_ok"] is True, r.get("error")
    assert [(c["kind"], c["S"]) for c in r["cases"]] == cases
    _assert_cleanup(t)
    _assert_eager_windows(cases, runs=2, instr=1)
    _assert_live_windows(cases, runs=2, decomp=2)
    _assert_no_eager_after_first_capture(t, 2, 2)
    for c in r["cases"]:
        assert len(c["e2e_ms_all"]) == 2 and c["e2e_ms"] == min(c["e2e_ms_all"]) and "warmup_ms" in c
        assert len(c["decomp"]) == 2
        for k in e2e.DECOMP_FIELDS:
            assert c["decomp_min"][k] == min(d[k] for d in c["decomp"])
        d = c["decomp"][0]
        assert d["sum_ms"] == pytest.approx(sum(d[k] for k in ("host_embed_ms", "host_input_ms", "upload_ms", "execute_ms",
                                                               "read_ms", "finish_ms")), abs=1e-3)
        assert d["execute_dispatch_ms"] <= d["execute_ms"]


# ---------------------------------------------------------------------------- output digests

def test_digest4_bytes_dtype_shape_and_bits():
    """``_digest4``: per output in OUTPUTS order (other keys ignored) the sha256 of the C-order little-endian bytes in the
    tensor's own dtype (packed here with ``struct``; a transposed view hashes in C order; an empty tensor gives the
    sha256 of no bytes), its dtype and shape; equal tensors give equal digests, one flipped bit changes only that
    output's sha256; bitwise, unlike ``_same4``: -0.0 and 0.0 differ, the same NaN bits are equal."""
    vals = [1.0, -2.5, 3.25, 0.0, 7.0, -0.125]
    fin = {"pose_enc": torch.tensor(vals).reshape(1, 2, 3),
           "depth": torch.tensor(vals).reshape(3, 2).t(),                   # not contiguous: C order is 0 2 4 1 3 5
           "depth_conf": torch.tensor(vals, dtype=torch.float64),
           "camera_and_register_tokens": torch.zeros(1, 0, 17), "images": torch.ones(2)}

    def sha(b):
        return hashlib.sha256(b).hexdigest()

    d = e2e._digest4(fin)
    assert list(d) == list(OUTPUTS)
    assert d["pose_enc"] == {"sha256": sha(struct.pack("<6f", *vals)), "dtype": "float32", "shape": [1, 2, 3]}
    assert d["depth"] == {"sha256": sha(struct.pack("<6f", *(vals[i] for i in (0, 2, 4, 1, 3, 5)))),
                          "dtype": "float32", "shape": [2, 3]}
    assert d["depth_conf"] == {"sha256": sha(struct.pack("<6d", *vals)), "dtype": "float64", "shape": [6]}
    assert d["camera_and_register_tokens"] == {
        "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855", "dtype": "float32",
        "shape": [1, 0, 17]}
    assert e2e._digest4({k: v.clone() for k, v in fin.items()}) == d
    for name in OUTPUTS[:3]:                                             # the fourth is empty: no bit to flip
        bad = fin[name].contiguous().clone()
        bad.view(torch.uint8).view(-1)[0] ^= 1
        got = e2e._digest4({**fin, name: bad})
        assert not torch.equal(bad, fin[name])
        assert [k for k in OUTPUTS if got[k] != d[k]] == [name], name
        assert (got[name]["dtype"], got[name]["shape"]) == (d[name]["dtype"], d[name]["shape"])
    zero, neg = {**fin, "pose_enc": torch.zeros(3)}, {**fin, "pose_enc": -torch.zeros(3)}
    assert e2e._same4(zero, neg) and e2e._digest4(zero) != e2e._digest4(neg)
    nan = torch.full((3,), float("nan"))
    a, b = {**fin, "pose_enc": nan}, {**fin, "pose_enc": nan.clone()}
    assert not e2e._same4(a, b) and e2e._digest4(a) == e2e._digest4(b)


def test_digests_first_timed_vs_eager_reference(driver_env, monkeypatch):
    """``--runs 2``: the last timed call of every case returns pose_enc moved by 1e-3 (warm-up and first timed call
    right).  ``first_timed_sha256`` is the digest of the first timed output and equals ``fin0_sha256`` output by output,
    while the flags that look at the last one fail (repeat_identical, trace_eq_eager_finished; rc 1) and the moved
    output's digest differs from fin0's in pose_enc only.  The live windows are unchanged."""
    e2e_call, got = e2e._e2e_call, []

    def moved_last(ctx, images):
        ms, fin = e2e_call(ctx, images)
        if len(got) % 3 == 2:                               # per case: warm-up, timed 1, timed 2 (moved)
            fin = {**fin, "pose_enc": fin["pose_enc"] + 1e-3}
        got.append(fin)
        return ms, fin
    monkeypatch.setattr(e2e, "_e2e_call", moved_last)
    t = TtnnStandIn()
    cases = [("synthetic", 1), ("synthetic", 2)]
    rc, r = _main(driver_env, monkeypatch, t, ["--kind", "synthetic", "--S", "1,2", "--runs", "2", "--instr", "0"])
    assert rc == 1 and r["exit_code"] == 1 and r["all_ok"] is False, r.get("error")
    assert len(got) == 3 * len(cases) and [(c["kind"], c["S"]) for c in r["cases"]] == cases
    for k, (e, c) in enumerate(zip(r["eager"], r["cases"])):
        assert c["fail_reasons"] == ["repeat_identical failed", "trace_eq_eager_finished failed"], c["fail_reasons"]
        assert c["first_timed_sha256"] == e2e._digest4(got[3 * k + 1]) == c["fin0_sha256"] == e["fin0_sha256"]
        last = e2e._digest4(got[3 * k + 2])
        assert [n for n in OUTPUTS if last[n] != c["fin0_sha256"][n]] == ["pose_enc"]
    assert {k: v["identical"] for k, v in r["cross_s"].items()} == {"1": True, "2": True}
    _assert_live_windows(cases, runs=2, decomp=1)
    _assert_cleanup(t)
    _assert_no_eager_after_first_capture(t, 2, 2)


def test_reference_pairing(driver_env, monkeypatch):
    """``patch_first`` (port order != upstream order): every ``gd.compare`` pairs an output with its own golden key of
    the same (kind, S): host-embed tap vs ``to_port_order(bb_tokens_in, 5)``, cache taps vs ``to_port_order(cache, 17)``,
    the four outputs as finished by ``_finish`` (the eager ``fin0`` / the last timed call's) vs the golden unconverted;
    targets from ``min_over_cases_pcc64`` and ``[kind][S]``; every upload / copy carries the case's own tokens."""
    monkeypatch.setattr(K, "TOKEN_ORDER", K.PATCH_FIRST)
    order = K.PATCH_FIRST
    calls = []
    compare = e2e.gd.compare

    def spy(name, got, ref, **kw):
        calls.append((name, got, ref, kw))
        return compare(name, got, ref, **kw)

    monkeypatch.setattr(e2e.gd, "compare", spy)
    t = TtnnStandIn()
    cases = [("synthetic", 1), ("real_tabletop", 1), ("synthetic", 2), ("real_tabletop", 2)]
    rc, r = _main(driver_env, monkeypatch, t, ["--kind", "synthetic,real_tabletop", "--S", "1,2"])
    assert rc == 0 and r["all_ok"] is True and r["order"] == order, r.get("error")
    _assert_cleanup(t)
    _assert_no_eager_after_first_capture(t, 2, 2)
    tokens = {c: omega_host.backbone_input_tokens(dry._model(), _golden_tensor(*c, "images"), order) for c in cases}
    it = iter(calls)
    for c in cases:                                                  # host work: the host-embed diagnostic
        name, got, ref, kw = next(it)
        assert name == "host_embed" and torch.equal(got, tokens[c]) and "target_key" not in kw
        assert torch.equal(ref, T.to_port_order(_golden_tensor(*c, "bb_tokens_in"), K.BB_N_SPECIAL, order))
    eager_fins = [f for caller, _, f in FINISH if caller == "_eager_case"]
    timed = [f for caller, _, f in CALLS if caller == "_e2e_call"]
    assert len(eager_fins) == len(cases) and len(timed) == 2 * len(cases)
    for n, c in enumerate(cases):                                    # eager: 4 taps, then the 4 outputs
        S = c[1]
        for k in CACHES:
            name, got, ref, kw = next(it)
            assert name == k and torch.equal(got, torch.full(_shapes(S)[k], TAGS[k])), k
            assert torch.equal(ref, T.to_port_order(_golden_tensor(*c, k), K.AGG_N_SPECIAL, order)), (c, k)
        for k in OUTPUTS:
            name, got, ref, kw = next(it)
            assert name == k and kw["target_key"] == k and got is eager_fins[n][k], (c, k)
            assert torch.equal(ref, _golden_tensor(*c, k)), (c, k)     # unconverted (camera_and_register_tokens too)
    for n, c in enumerate(cases):                                    # traced: the 4 outputs of the last timed call
        for k in OUTPUTS:
            name, got, ref, kw = next(it)
            assert name == k and kw["target_key"] == k and got is timed[2 * n + 1][k], (c, k)
            assert torch.equal(ref, _golden_tensor(*c, k)), (c, k)
    assert next(it, None) is None
    for (kind, S), e, c in zip(cases, r["eager"], r["cases"]):
        for k in OUTPUTS:
            want = None if kind == "real_tabletop" else _case_target(kind, S, k)
            for m in (e["eager_metrics"][k], c["metrics"][k]):
                assert m["target_pcc64"] == TARGET_LINE[k] and m["case_target_pcc64"] == want
    # uploads: per case the eager input carries its tokens (and nothing else is uploaded but the zero trace inputs);
    # every copy into a trace input carries the case's own tokens (warm-up, timed, decomposed, cross-S)
    eager_up = [u for u in t.uploads if u is not None and u.abs().sum() > 0]
    assert len(eager_up) == len(cases) and all(torch.equal(u, tokens[c]) for u, c in zip(eager_up, cases))
    want = [tokens[c] for c in cases for _ in range(3)] + [tokens[("synthetic", 1)], tokens[("synthetic", 2)]]
    assert len(t.copies) == len(want) and all(torch.equal(a, b) for a, b in zip(t.copies, want))


# ---------------------------------------------------------------------------- --attn (the port's attention knob)

class _RecordingConfig(tvo.FusedConfig):
    """``tvo.FusedConfig`` for one test: records the ``env`` of every construction (None would mean os.environ)."""

    made = []

    def __init__(self, env=None):
        type(self).made.append(None if env is None else dict(env))
        super().__init__(env)


class _SdpaDrift(tvo.FusedConfig):
    """sdpa moves one more knob."""

    def __init__(self, env=None):
        super().__init__(env)
        if self.attn == "sdpa":
            self.softmax = "inplace"


class _SdpaIgnored(tvo.FusedConfig):
    """The dict's attn is not applied."""

    def __init__(self, env=None):
        super().__init__({})


def test_attn_argument_default_and_choices():
    base = ["--impl-sha256", "0" * 16]
    assert e2e.parse_args(base).attn == "matmul"
    assert e2e.parse_args([*base, "--attn", "matmul"]).attn == "matmul"
    assert e2e.parse_args([*base, "--attn", "sdpa"]).attn == "sdpa"
    with pytest.raises(SystemExit):
        e2e.parse_args([*base, "--attn", "flash"])
    assert e2e.ATTN_ARGS == tvo.FusedConfig.ATTN
    assert e2e.fused_env("matmul") == {} and e2e.fused_env("sdpa") == {"VGGT_FUSED_ATTN": "sdpa"}


def test_attn_knob_check_default_and_sdpa():
    """Default (no argument or matmul): the old check, FusedConfig({}) == the pin.  sdpa: FusedConfig({}) == the pin and
    the explicit sdpa config == the pin with only attn replaced."""
    assert tvo.FusedConfig(e2e.fused_env("matmul")).as_dict() == tvo.FusedConfig({}).as_dict() == e2e.EXPECTED_KNOBS
    assert tvo.FusedConfig(e2e.fused_env("sdpa")).as_dict() == {**e2e.EXPECTED_KNOBS, "attn": "sdpa"}
    for args in ((), ("matmul",), ("sdpa",)):
        assert e2e.knob_refusal(tvo.FusedConfig, T, *args) is None, args


@pytest.mark.parametrize("attn", ("matmul", "sdpa"))
@pytest.mark.parametrize("change", ("pin", "l1_small", "trace_region"))
def test_attn_other_difference_refused(monkeypatch, attn, change):
    """A changed pin (FusedConfig({}) differs), l1_small or trace region: refused on both paths, as before."""
    if change == "pin":
        monkeypatch.setitem(e2e.EXPECTED_KNOBS, "large_softmax_n", 4096)
        expect = "!= the pinned tt-vggt 51e97e7 defaults {"
    elif change == "l1_small":
        monkeypatch.setattr(e2e, "EXPECTED_L1_SMALL", 1)
        expect = "l1_small_bytes"
    else:
        monkeypatch.setattr(e2e, "EXPECTED_TRACE_REGION", 1)
        expect = "trace_region_bytes"
    why = e2e.knob_refusal(tvo.FusedConfig, T, attn)
    assert why and expect in why, why


@pytest.mark.parametrize("cls", (_SdpaDrift, _SdpaIgnored), ids=("drift", "ignored"))
def test_attn_sdpa_config_other_than_attn_refused(cls):
    """The sdpa config must differ from the pin in attn only: another knob moved or attn not applied is refused under
    sdpa; the default path does not build that config (unchanged)."""
    assert e2e.knob_refusal(cls, T) is None and e2e.knob_refusal(cls, T, "matmul") is None
    why = e2e.knob_refusal(cls, T, "sdpa")
    assert why and "with only attn='sdpa'" in why, why


@pytest.mark.parametrize("value", ("sdpa", "matmul"))
def test_attn_env_var_has_no_effect(monkeypatch, value):
    """VGGT_FUSED_ATTN (and another VGGT_FUSED_ knob) in os.environ changes neither path: the config is built from the
    explicit dict only.  (main refuses any VGGT_FUSED_* before, test_refusals 'fused'.)"""
    monkeypatch.setenv("VGGT_FUSED_ATTN", value)
    monkeypatch.setenv("VGGT_FUSED_SOFTMAX", "inplace")
    assert tvo.FusedConfig().attn == value              # a config built without a dict would read it
    for attn in e2e.ATTN_ARGS:
        assert tvo.FusedConfig(e2e.fused_env(attn)).as_dict() == {**e2e.EXPECTED_KNOBS, "attn": attn}
        assert e2e.knob_refusal(tvo.FusedConfig, T, attn) is None


@pytest.mark.parametrize("attn", (None, "matmul", "sdpa"), ids=("no_arg", "matmul", "sdpa"))
def test_attn_in_process_run(driver_env, monkeypatch, attn):
    """The board command's selection (--kind synthetic,real --S 1,4) on the fake.  No argument and --attn matmul build
    FusedConfig({}) exactly as before (the knob check's, then the port's); --attn sdpa adds the check's sdpa config and
    builds the port from the explicit dict; no construction reads os.environ; the JSON records the argument and the
    actual config; the flow and its exit code are the same (two traces, pair round skipped)."""
    monkeypatch.setattr(tvo, "FusedConfig", _RecordingConfig)
    monkeypatch.setattr(_RecordingConfig, "made", [])
    t = TtnnStandIn()
    rc, r = _main(driver_env, monkeypatch, t, ["--kind", "synthetic,real", "--S", "1,4",
                                               *(("--attn", attn) if attn else ())])
    want = attn or "matmul"
    assert rc == 0 and r["exit_code"] == 0 and r["all_ok"] is True, r.get("error")
    env = e2e.fused_env(want)
    assert _RecordingConfig.made == [{}] + ([env] if want == "sdpa" else []) + [env], _RecordingConfig.made
    assert type(HookedPort.current.cfg) is _RecordingConfig and HookedPort.current.cfg.attn == want
    assert r["schema"] == "p4-e2e/1" and r["attn_arg"] == want
    assert r["knobs"] == {**e2e.EXPECTED_KNOBS, "attn": want}
    launches = fake.Stats.launches
    assert (launches.count("sdpa") > 0, launches.count("softmax") > 0) == (want == "sdpa", want == "matmul")
    _assert_traces_released_once(t, 2)
    _assert_cleanup(t)
    _assert_no_eager_after_first_capture(t, 2, 2)
    assert [(c["kind"], c["S"], c["status"]) for c in r["cases"]] == \
        [("synthetic", 1, "pass"), ("real", 1, "pass"), ("synthetic", 4, "pass"), ("real", 4, "pass")]
    assert r["warm"]["captured"] == [1, 4] and r["cross_pairs"]["status"] == "skipped"


# ---------------------------------------------------------------------------- source contract

def _calls(node):
    return [n for n in ast.walk(node) if isinstance(n, ast.Call)]


def _attr_calls(node, receiver):
    return [n.func.attr for n in _calls(node) if isinstance(n.func, ast.Attribute)
            and isinstance(n.func.value, ast.Name) and n.func.value.id == receiver]


def _called_names(node):
    return {n.func.id if isinstance(n.func, ast.Name) else n.func.attr for n in _calls(node)
            if isinstance(n.func, (ast.Name, ast.Attribute))}


LIVE = ("_traced_phase", "_traced_case", "_require_trace", "_e2e_call", "_decomposed_replay", "_cross_s_round",
        "_cross_pair_round")
LIVE_HELPERS = ("_output_metrics", "_output_checks", "_compare", "_same4", "_mark", "_cross_pair_plan", "_digest4")


def test_driver_source_contract():
    src = open(DRIVER, encoding="utf-8").read()
    tree = ast.parse(src)
    funcs = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    classes = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}
    names = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | \
            {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    forbidden = {"begin_trace_capture", "end_trace_capture", "release_trace", "mark_corruptible", "from_torch",
                 "_release_trace", "run_stage", "_eager_warm", "_capture", "deallocate"}
    assert not names & forbidden, names & forbidden
    consts = [n for n in ast.walk(tree) if isinstance(n, ast.Constant) and n.value in ("_eager_warm", "_capture")]
    inside = [n for n in ast.walk(classes["WarmProbe"]) if isinstance(n, ast.Constant)
              and n.value in ("_eager_warm", "_capture")]
    assert consts and len(consts) == len(inside), "_eager_warm / _capture named outside WarmProbe"
    port_calls = _attr_calls(tree, "port")
    assert port_calls.count("warm") == 1 and "warm" in _attr_calls(funcs["_warm_phase"], "port")
    assert port_calls.count("_graph") == 1 and "_graph" in _attr_calls(funcs["_eager_run"], "port")
    assert port_calls.count("release") == 1
    tries = [n for n in ast.walk(funcs["main"]) if isinstance(n, ast.Try)
             and any("release" in _attr_calls(s, "port") for s in n.finalbody)]
    assert len(tries) == 1, "port.release() is not in main's finally"
    fin = tries[0].finalbody
    assert ast.unparse(fin[0]) == "signal.signal(signal.SIGINT, signal.SIG_IGN)", ast.unparse(fin[0])
    order = [ast.unparse(s) for s in fin]
    i_rel = next(i for i, s in enumerate(order) if "port.release()" in s)
    i_close = next(i for i, s in enumerate(order) if "close_device" in s)
    assert 0 < i_rel < i_close
    # the clean-up's synchronize_device: after SIG_IGN, before the release, only with an open device, in its own try
    # whose handler records and never re-raises; besides it only the eager and decomposed windows synchronize
    i_sync = [i for i, s in enumerate(order) if "synchronize_device" in s]
    assert len(i_sync) == 1 and 0 < i_sync[0] < i_rel, order
    guard = fin[i_sync[0]]
    assert isinstance(guard, ast.If) and ast.unparse(guard.test) == "dev is not None" and len(guard.body) == 1
    sync_try = guard.body[0]
    assert isinstance(sync_try, ast.Try) and [ast.unparse(s) for s in sync_try.body] == ["ttnn.synchronize_device(dev)"]
    assert len(sync_try.handlers) == 1 and ast.unparse(sync_try.handlers[0].type) == "Exception"
    assert "cleanup.append" in ast.unparse(sync_try.handlers[0]) and not sync_try.finalbody and not sync_try.orelse
    assert not [n for n in ast.walk(sync_try) if isinstance(n, (ast.Raise, ast.Return))]
    per_func = {name: _attr_calls(f, "ttnn").count("synchronize_device") for name, f in funcs.items()}
    assert {k: v for k, v in per_func.items() if v} == {"_eager_run": 2, "_decomposed_replay": 3, "main": 1}, per_func
    direct = [n for n in _calls(tree) if isinstance(n.func, ast.Name) and n.func.id == "port"]
    assert len(direct) == 3 and [len([n for n in _calls(funcs[f]) if n in direct]) for f in
                                 ("_e2e_call", "_cross_s_round", "_cross_pair_round")] == [1, 1, 1], \
        "port(...) outside the live window"
    # the pair round: _require_trace(port, S) directly before its port(...) in the same block (the guard that keeps a
    # missing trace from reaching the class's non-replay path; behaviour: test_cross_pair_round_missing_trace_...)
    blocks = [n.body for n in ast.walk(funcs["_cross_pair_round"]) if isinstance(getattr(n, "body", None), list)]
    at = [(b, i) for b in blocks for i, s in enumerate(b)
          if isinstance(s, (ast.Assign, ast.Expr)) and any(c in direct for c in _calls(s))]
    assert len(at) == 1 and at[0][1] > 0, [ast.unparse(b[i]) for b, i in at]
    b, i = at[0]
    assert [ast.unparse(s) for s in b[i - 1:i + 1]] == ["_require_trace(port, S)", "fin = port(d['images'])"], \
        [ast.unparse(s) for s in b[max(i - 1, 0):i + 1]]
    # the pair round: the user's order literally, no clock and no synchronize_device (no timing is taken from it)
    assert e2e.CROSS_PAIR_SEQ == PAIR_SEQ
    assert not {"perf_counter", "synchronize_device"} & _called_names(funcs["_cross_pair_round"])
    assert set(_attr_calls(tree, "ttnn")) <= {"open_device", "close_device", "to_device", "synchronize_device", "to_torch",
                                              "copy_host_to_device_tensor", "execute_trace"}, set(_attr_calls(tree, "ttnn"))
    # the live window: device calls only copy / execute / synchronize / to_torch (+ port's host_embed, host_input, _read,
    # _finish, __call__, and gd.memory_view); helpers it calls make no device call
    for fname in LIVE:
        f = funcs[fname]
        assert set(_attr_calls(f, "ttnn")) <= {"copy_host_to_device_tensor", "execute_trace", "synchronize_device",
                                                "to_torch"}, (fname, set(_attr_calls(f, "ttnn")))
        assert set(_attr_calls(f, "port")) <= {"host_embed", "host_input", "_read", "_finish"}, (fname, _attr_calls(f, "port"))
        assert set(_attr_calls(f, "gd")) <= {"memory_view", "_same", "write_json", "_check", "_finish_checks",
                                             "gpu_compute_apps"}, (fname, _attr_calls(f, "gd"))
        allowed = {"perf_counter", "round", "int", "bool", "all", "min", "max", "range", "append", "items", "float",
                   "log", "equal", "getloadavg", "format_exc", "type", "next", "str", "sorted", "get", "port",
                   "copy_host_to_device_tensor", "execute_trace", "synchronize_device", "to_torch", "host_embed",
                   "host_input", "_read", "_finish", "memory_view", "_same", "write_json", "_check", "_finish_checks",
                   "gpu_compute_apps", "RuntimeError", "len", "enumerate", "zip", "list", *LIVE, *LIVE_HELPERS}
        assert _called_names(f) <= allowed, (fname, _called_names(f) - allowed)
    for helper in LIVE_HELPERS:
        h = funcs[helper]
        assert not _attr_calls(h, "ttnn") and not _attr_calls(h, "port"), helper
        assert set(_attr_calls(h, "gd")) <= {"compare", "_same", "_check"}, (helper, _attr_calls(h, "gd"))
    # the output digests (host records) are taken in the two case functions only, never inside a window function
    digest_at = sorted(n for n, f in funcs.items() if n != "_digest4" and "_digest4" in _called_names(f))
    assert digest_at == ["_eager_case", "_traced_case"], digest_at
    # the windows statement for statement (design 3.3)
    e2e_body = [ast.unparse(s) for s in funcs["_e2e_call"].body[1:]]
    assert e2e_body[1:4] == ["t0 = time.perf_counter()", "fin = port(images)", "t1 = time.perf_counter()"], e2e_body
    dec = [ast.unparse(s) for s in funcs["_decomposed_replay"].body[2:19]]
    assert dec == ["ta = time.perf_counter()", "tok = port.host_embed(images)", "tb = time.perf_counter()",
                   "hin = port.host_input(tok)", "tc = time.perf_counter()", "ttnn.synchronize_device(dev)",
                   "td_ = time.perf_counter()", "ttnn.copy_host_to_device_tensor(hin, tr['in'], cq_id=0)",
                   "ttnn.synchronize_device(dev)", "te = time.perf_counter()",
                   "ttnn.execute_trace(dev, tr['tid'], cq_id=0, blocking=False)", "tf = time.perf_counter()",
                   "ttnn.synchronize_device(dev)", "tg = time.perf_counter()", "raw = port._read(tr['outs'])",
                   "th = time.perf_counter()", "fin = port._finish(raw, images, S)"], dec
    run = [ast.unparse(s) for s in funcs["_eager_run"].body[2:9]]
    assert run == ["ctx.log(f'run {i} {label} begin')", "ttnn.synchronize_device(dev)", "t0 = time.perf_counter()",
                   "outs = port._graph(x_dev, S)", "t_ret = time.perf_counter()", "ttnn.synchronize_device(dev)",
                   "t1 = time.perf_counter()"], run
    # every refusal before import ttnn
    imp = [n.lineno for n in ast.walk(funcs["main"]) if isinstance(n, ast.Import) and n.names[0].name == "ttnn"]
    refusals = [n.lineno for n in ast.walk(funcs["main"]) if isinstance(n, ast.Return)
                and isinstance(n.value, ast.Constant) and n.value.value == 2]
    assert len(imp) == 1 and len(refusals) == 2 and max(refusals) < imp[0]
    # _run_all: the eager phase, then warm, then the traced phase, the cross-S round and the pair round
    ra = [n.func.id for n in _calls(funcs["_run_all"]) if isinstance(n.func, ast.Name)]
    assert [x for x in ra if x.endswith(("_phase", "_round"))] == ["_eager_phase", "_warm_phase", "_traced_phase",
                                                                    "_cross_s_round", "_cross_pair_round"], ra


# ---------------------------------------------------------------------------- refusals in a subprocess

_SUBPROCESS = r"""
import importlib.abc, importlib.util, json, sys
class _NoTtnn(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name == "ttnn" or name.startswith("ttnn."):
            raise ImportError("test guard: import ttnn attempted")
        return None
sys.meta_path.insert(0, _NoTtnn())
spec = importlib.util.spec_from_file_location("e2e_driver", sys.argv[1])
e2e = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e2e)
opts = json.loads(sys.argv[2])
if opts.get("lock"):
    e2e.gd.LOCK = opts["lock"]
e2e.gd.gpu_compute_apps = (lambda: (["4242, python3"], None)) if opts.get("gpu_busy") else (lambda: ([], None))
e2e.gd.allow_ptrace = lambda: None
e2e.EXPECTED_KNOBS.update(opts.get("knobs", {}))
try:
    rc = e2e.main(sys.argv[3:])
except SystemExit as e:
    rc = e.code
print("TTNN_IMPORTED", "ttnn" in sys.modules)
print("MODEL_LOADED", "vggt_omega.models" in sys.modules)
sys.exit(rc)
"""


def _run_main(argv, opts=None, env_extra=None, drop=()):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("BOARD_", "VGGT_", "STAGE1_")) and k not in e2e.gd.REFUSED_ENV
           and k not in e2e.td.REFUSED_ENV and k not in drop}
    env.update(env_extra or {})
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    p = subprocess.run([sys.executable, "-c", _SUBPROCESS, DRIVER, json.dumps(opts or {}), *argv], capture_output=True,
                       text=True, env=env, timeout=180, cwd=_R)
    return p.returncode, p.stdout + p.stderr


REFUSALS = {
    "no_lock_env": "BOARD_LOCK_PID unset", "foreign_pid": "is not held by pid", "stalled": "STALLED mark",
    "fused": "VGGT_FUSED_* set", "alloc_tracking": "TT_METAL_TRACE_ALLOC_TRACKING", "gpu_busy": "GPU busy",
    "no_out": "no --out", "indoor_absent": "--kind real_indoor: no golden yet, see golden/incoming/real_indoor/README.txt",
    "unknown_kind": "--kind bogus: unknown kind", "kind_without_S": "kind real_tabletop offers S [1, 2]: none of --S [3]",
    "scene_file_missing": "golden case missing", "placeholder": "is the 자리 구현", "missing_impl": "stage-1 module missing",
    "sha_mismatch": "does not start with --impl-sha256", "knob_pin": "!= the pinned tt-vggt 51e97e7 defaults",
    "targets_missing": "targets.json missing", "checkpoint_missing": "checkpoint missing", "bad_S": "--S",
    "no_sha": "the following arguments are required: --impl-sha256",
}


@pytest.mark.parametrize("case", tuple(REFUSALS))
def test_refusals(tmp_path, case):
    me = str(os.getpid())                       # the subprocess's parent
    held = f"owner=agent-P4 pid={me} start=2026-12-07T23:00:00+09:00 cmd=port/device/e2e_driver.py\n"
    lock = tmp_path / "BOARD.lock"
    lock.write_text(held)
    golden = tmp_path / "golden"
    (golden / "synthetic" / "S1").mkdir(parents=True)
    (golden / "synthetic" / "S1" / "fp32.pt").write_bytes(b"")
    (golden / "MANIFEST.json").write_text(json.dumps({"scenes": {"real_tabletop": {"S_values": [1, 2]}}}))
    (golden / "targets.json").write_text(json.dumps({"min_over_cases_pcc64": TARGET_LINE}))
    out = tmp_path / "r.json"
    argv = ["--kind", "synthetic", "--S", "1", "--impl-sha256", _user_sha()[:16], "--out", str(out)]
    env = {"BOARD_LOCK_PID": me, "OMEGA_GOLDEN": str(golden), "OMEGA_CKPT": str(tmp_path / "absent_ckpt.pt")}
    opts = {"lock": str(lock)}
    if case == "no_lock_env":
        del env["BOARD_LOCK_PID"]
    elif case == "foreign_pid":
        lock.write_text("owner=user pid=4242 start=x cmd=y\n")
    elif case == "stalled":
        lock.write_text(held + "STALLED 2026-12-07T23:10:00+09:00 pid=1 reason=test\n")
    elif case == "fused":
        env["VGGT_FUSED_ATTN"] = "sdpa"
    elif case == "alloc_tracking":
        env["TT_METAL_TRACE_ALLOC_TRACKING"] = "1"
    elif case == "gpu_busy":
        opts["gpu_busy"] = True
    elif case == "no_out":
        argv = argv[:-2]
    elif case == "indoor_absent":
        argv[1] = "real_indoor"
    elif case == "unknown_kind":
        argv[1] = "bogus"
    elif case == "kind_without_S":
        argv[1], argv[3] = "real_tabletop", "3"
    elif case == "scene_file_missing":
        argv[1] = "real_tabletop"
    elif case == "placeholder":
        argv += ["--impl-path", os.path.join("models", "demos", "vggt_omega", "tt", "placeholder_stage1.py")]
    elif case == "missing_impl":
        argv += ["--impl-path", str(tmp_path / "absent_impl.py")]
    elif case == "sha_mismatch":
        argv += ["--impl-sha256", "00000000"]
    elif case == "knob_pin":
        opts["knobs"] = {"large_softmax_n": 4096}
    elif case == "targets_missing":
        (golden / "targets.json").unlink()
    elif case == "bad_S":
        argv[3] = "1,5"
    elif case == "no_sha":
        argv = argv[:4] + argv[6:]
    rc, text = _run_main(argv, opts, env)
    assert rc == 2, text
    assert REFUSALS[case] in text, text
    assert "TTNN_IMPORTED False" in text and "MODEL_LOADED False" in text, text
    assert not out.exists(), "a refused run wrote a report"


@pytest.mark.parametrize("case", ("passes_knob_check", "knob_pin"))
def test_attn_sdpa_refusals_before_ttnn(tmp_path, case):
    """--attn sdpa in the board's process shape: with only attn replaced the knob check passes (the run goes on to the
    next refusal, the absent checkpoint); a changed pin is refused as today; neither imports ttnn or loads the model."""
    me = str(os.getpid())
    lock = tmp_path / "BOARD.lock"
    lock.write_text(f"owner=agent-P4 pid={me} start=2026-12-07T23:00:00+09:00 cmd=port/device/e2e_driver.py\n")
    golden = tmp_path / "golden"
    (golden / "synthetic" / "S1").mkdir(parents=True)
    (golden / "synthetic" / "S1" / "fp32.pt").write_bytes(b"")
    (golden / "MANIFEST.json").write_text(json.dumps({"scenes": {"real_tabletop": {"S_values": [1, 2]}}}))
    (golden / "targets.json").write_text(json.dumps({"min_over_cases_pcc64": TARGET_LINE}))
    out = tmp_path / "r.json"
    argv = ["--kind", "synthetic", "--S", "1", "--attn", "sdpa", "--impl-sha256", _user_sha()[:16], "--out", str(out)]
    env = {"BOARD_LOCK_PID": me, "OMEGA_GOLDEN": str(golden), "OMEGA_CKPT": str(tmp_path / "absent_ckpt.pt")}
    opts = {"lock": str(lock), **({"knobs": {"large_softmax_n": 4096}} if case == "knob_pin" else {})}
    rc, text = _run_main(argv, opts, env)
    assert rc == 2, text
    if case == "knob_pin":
        assert REFUSALS["knob_pin"] in text, text
    else:
        assert REFUSALS["checkpoint_missing"] in text and "knobs" not in text, text
    assert "TTNN_IMPORTED False" in text and "MODEL_LOADED False" in text, text
    assert not out.exists(), "a refused run wrote a report"


def test_help_does_not_import_ttnn():
    rc, out = _run_main(["--help"])
    assert rc == 0 and "--kind" in out and "--impl-sha256" in out and "--decomp" in out, out
    assert "TTNN_IMPORTED False" in out, out


def test_no_real_ttnn_in_this_process():
    assert "ttnn" not in sys.modules, "the e2e driver host tests must not import the real ttnn"
