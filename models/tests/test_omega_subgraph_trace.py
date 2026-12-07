"""Host tests of the head-less sub-graph traces (P-2 item 3) and of the rewritten trace plumbing of
``TtVggtOmega`` (``_capture``, ``_abandon_capture``, ``_release_trace``, ``_call_sigint_deferred``, the
live-trace guard of ``_trunk``) on the shape fake ``fake_ttnn``.  Class level; no ttnn, no device, no numerics.

- pins: the full graph's eager launch sequence (sha256 per token order x S) and its ``trace_ops`` per S after
  ``warm(S_ALL)``, recorded BEFORE the class was edited: the rewrite keeps the full graph's op sequence;
- ``agg`` / ``bbagg`` eager runs (keys, shapes, the persistent input survives, no leak) and trace plumbing
  (capture -> one ``execute_trace`` launch per replay -> read -> release, S ascending);
- no eager graph while a trace is live (CONTEX section 10), one trace per S, ``__call__`` replays full-graph traces
  only, ``_capture`` prepares the per-S constants before it captures;
- ``_capture`` failure paths: an exception or the watchdog's SIGINT at every point leaves no capture open, every
  begun trace ended once and released once, the persistent input (and the outputs, once produced) freed, the SIGINT
  handler restored; ``_release_trace`` under SIGINT or an error; ``_call_sigint_deferred``.

The watchdog's SIGINT is ``signal.raise_signal(SIGINT)`` inside the hooked call, after its effect (the C++ window);
each such test runs with Python's default SIGINT handler and restores the inherited one.  The model is the dry run's
random-initialised ``VGGTOmega()`` (``test_omega_graph_dryrun._model``, shared).
"""
from __future__ import annotations

import hashlib
import os
import signal
import sys
import threading

_R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_UPSTREAM = os.environ.get("OMEGA_UPSTREAM") or os.path.join(_R, "vggt-omega")
for _p in (_TESTS_DIR, _UPSTREAM, _R):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest  # noqa: E402
import torch  # noqa: E402

import fake_ttnn as fake  # noqa: E402
import test_omega_graph_dryrun as dry  # noqa: E402  (the shared random model and wrapper builders)
from models.demos.vggt_omega.tt import omega_constants as K  # noqa: E402
from models.demos.vggt_omega.tt import ttnn_vggt_omega as tvo  # noqa: E402

S_ALL = K.S_VALUES
SUBGRAPHS = ("agg", "bbagg")

# Step 0 of the P-2 item 3 implementation: recorded at 9fd0d74 with the class as it was BEFORE it was edited
# (ttnn_vggt_omega.py sha256 7f48f5e8a5b135ee2ee2e1d87d74e9371fea5e8f63e07f9135c707b3adf71448), by a one-off script
# running exactly the procedures of the two pin tests below.  Update only with a reason recorded in port/LOG.md.
LAUNCH_PINS = {   # (order, S) -> (sha256 of "\n".join(launches of one eager forward), number of launches)
    ("special_first", 1): ("390c2c1c3d29816fb6b685748d6f02ca4e1deaece0c3a0fae99bdd9c545cf033", 1924),
    ("special_first", 2): ("5a2336801971215682179f49a232b8c8731e4afc6887578545340f178fca54cb", 2208),
    ("special_first", 3): ("eb05548c02d23874fcf362db5aaf3b5115d1a54ff136a32fa1c57c02322b427f", 2386),
    ("special_first", 4): ("93866e7d52cf0dab7024f86f50736be7ef57ed43101a809a7b04251cc9d3b5be", 2564),
    ("patch_first", 1): ("390c2c1c3d29816fb6b685748d6f02ca4e1deaece0c3a0fae99bdd9c545cf033", 1924),
    ("patch_first", 2): ("5a2336801971215682179f49a232b8c8731e4afc6887578545340f178fca54cb", 2208),
    ("patch_first", 3): ("eb05548c02d23874fcf362db5aaf3b5115d1a54ff136a32fa1c57c02322b427f", 2386),
    ("patch_first", 4): ("93866e7d52cf0dab7024f86f50736be7ef57ed43101a809a7b04251cc9d3b5be", 2564),
}
TRACE_OPS_PINS = {1: 1924, 2: 2208, 3: 2386, 4: 2564}   # launches captured per S after warm(S_ALL)

_PORT = None


def _port():
    """One TRACE=multi wrapper with every part, shared by the tests that leave no trace and no hook behind."""
    global _PORT
    if _PORT is None:
        _PORT = dry._build({})
    return _PORT


@pytest.fixture
def fresh_port():
    """``make(**kw)``: a new wrapper per test (the tests that end with ``port.release()`` or may leave state); the
    fake's bookkeeping is reset afterwards."""
    built = []

    def make(**kw):
        w = dry._build({}, **kw)
        built.append(w)
        return w

    yield make
    for w in built:
        w.ttnn = fake
        vars(w).pop("_block", None)
    built.clear()
    fake.Stats.reset()


@pytest.fixture
def sigint_default():
    """Python's default SIGINT handler (as board_run.sh starts the program), whatever this process inherited."""
    saved = signal.getsignal(signal.SIGINT)
    signal.signal(signal.SIGINT, signal.default_int_handler)
    yield
    signal.signal(signal.SIGINT, saved)


def _sha(launches):
    return hashlib.sha256("\n".join(launches).encode()).hexdigest()


def _input(port, graph, S):
    """The persistent device input of ``graph`` at S (zeros, the spec ``host_input`` gives)."""
    _, n_tok = port._graph_entry(graph)
    return fake.to_device(port.host_input(port._zero_tokens(S, n_tok)), port.device)


class Hooked:
    """``port.ttnn`` for one test (a context manager that installs and removes itself): ``fake_ttnn`` plus a log of
    the trace calls, the tensors ``to_device`` made (the persistent inputs), the buffers a capture left live at its
    end (its outputs), tt-metal's refusal of a host -> device write while capturing, and ONE injected event ``at``:
      begin / end / release   the watchdog's SIGINT inside the call, after its effect
      end_raises              RuntimeError after the fake ended the capture (e.g. a trace region overflow)
      release_raises          RuntimeError before the fake released the trace
      after_end               SIGINT inside the first synchronize_device after an end
      mark                    SIGINT inside the first mark_corruptible"""

    def __init__(self, port, at=None):
        self.port, self.at = port, at
        self.calls = []
        self.inputs = []
        self.out_bufs = []
        self._n_buf = 0

    def __getattr__(self, name):
        return getattr(fake, name)

    def __enter__(self):
        self.port.ttnn = self
        return self

    def __exit__(self, *exc):
        self.port.ttnn = fake
        return False

    def tids(self, kind):
        return [t for k, t in self.calls if k == kind]

    def _event(self, name):
        if self.at != name:
            return
        self.at = None                                  # one shot
        if name.endswith("_raises"):
            raise RuntimeError(f"injected {name}")
        signal.raise_signal(signal.SIGINT)

    def from_torch(self, t, *args, **kw):
        if kw.get("device") is not None and fake.Stats.capturing:
            raise RuntimeError("Writes are not supported during trace capture (host -> device upload while capturing)")
        return fake.from_torch(t, *args, **kw)

    def to_device(self, t, device, **kw):
        out = fake.to_device(t, device, **kw)
        self.inputs.append(out)
        return out

    def begin_trace_capture(self, device, cq_id=None):
        self._n_buf = len(fake.Stats.buffers)
        tid = fake.begin_trace_capture(device, cq_id=cq_id)
        self.calls.append(("begin", tid))
        self._event("begin")
        return tid

    def end_trace_capture(self, device, tid, cq_id=None):
        self.out_bufs = [b for b in fake.Stats.buffers[self._n_buf:] if not b.freed]
        fake.end_trace_capture(device, tid, cq_id=cq_id)
        self.calls.append(("end", tid))
        self._event("end")
        self._event("end_raises")

    def release_trace(self, device, tid):
        if self.at == "release_raises":
            self.calls.append(("release_failed", tid))
            self._event("release_raises")
        fake.release_trace(device, tid)
        self.calls.append(("release", tid))
        self._event("release")

    def synchronize_device(self, device):
        fake.synchronize_device(device)
        if self.tids("end"):
            self._event("after_end")

    def mark_corruptible(self, t):
        fake.mark_corruptible(t)
        self._event("mark")


def _inject_block(port, point):
    """``_block`` shadowed on the instance: the first block of ``_capture``'s warm run raises (``warm``), or the
    watchdog's SIGINT arrives in the first block of the captured run (``graph``)."""
    orig = port._block

    def block(*args, **kw):
        if point == "warm" and not port._capturing:
            raise RuntimeError("injected failure in the warm run")
        if point == "graph" and port._capturing:
            signal.raise_signal(signal.SIGINT)
        return orig(*args, **kw)
    port._block = block


# ---------------------------------------------------------------------------- pins (full graph unchanged)

@pytest.mark.parametrize("S", S_ALL)
@pytest.mark.parametrize("order", K.TOKEN_ORDERS)
def test_full_graph_launch_sequence_pinned(order, S):
    w = dry._eager(order)
    n0 = len(fake.Stats.launches)
    w(dry._images(S))
    seg = fake.Stats.launches[n0:]
    assert (_sha(seg), len(seg)) == LAUNCH_PINS[(order, S)], "the full graph's eager op sequence changed"


def test_full_graph_trace_ops_pinned(fresh_port):
    w = fresh_port()
    w.warm(S_ALL)
    ops = {S: fake.Stats.trace_ops[w._traces[S]["tid"]] for S in S_ALL}
    assert all(tr["graph"] == "full" for tr in w._traces.values())
    w.release()
    assert ops == TRACE_OPS_PINS, "the full graph's captured op count changed"
    assert fake.Stats.trace_ops == {}


# ---------------------------------------------------------------------------- sub-graphs: eager and traced

@pytest.mark.parametrize("S", S_ALL)
@pytest.mark.parametrize("graph", SUBGRAPHS)
def test_subgraph_eager_shapes_and_leaks(graph, S):
    port = _port()
    port._prepare(S)
    fn, n_tok = port._graph_entry(graph)
    assert n_tok == {"agg": K.AGG_TOKENS, "bbagg": K.BB_TOKENS}[graph]
    x = _input(port, graph, S)
    outs = fn(x, S)
    assert tuple(outs) == tvo.CACHE_KEYS == tuple(f"cache_{i:02d}" for i in K.CACHE_LAYERS)
    for k, t in outs.items():
        assert (tuple(t.shape), t.dtype, t.layout) == ((S, K.AGG_TOKENS, 2 * K.EMBED_DIM), fake.float32,
                                                       fake.TILE_LAYOUT), k
        assert t.on_device and not t.buf.freed, k
    port._free(*port._flat_outs(outs))
    assert not x.buf.freed, "a graph entry freed its persistent input"
    live0 = fake.Stats.live()
    outs = fn(x, S)
    port._free(*port._flat_outs(outs))
    assert fake.Stats.live() == live0, f"{len(fake.Stats.live() - live0)} device buffers leaked by one {graph} run"
    assert not x.buf.freed
    port._free(x)


@pytest.mark.parametrize("graph", SUBGRAPHS)
def test_subgraph_trace_plumbing(graph):
    port = _port()
    fn, n_tok = port._graph_entry(graph)
    for S in S_ALL:
        port._prepare(S)
        x = _input(port, graph, S)
        n0 = len(fake.Stats.launches)
        outs = fn(x, S)
        eager = fake.Stats.launches[n0:]
        port._free(*port._flat_outs(outs))
        live0 = fake.Stats.live()
        port._capture(S, graph=graph)
        tr = port._traces[S]
        n = fake.Stats.trace_ops[tr["tid"]]
        assert n == len(eager) and fake.Stats.launches[-n:] == eager, "the capture is not one eager run"
        assert fake.Stats.launches[-2 * n:-n] == eager, "no warm run on the trace's own input before the capture"
        assert tr["graph"] == graph and tuple(tr["outs"]) == tvo.CACHE_KEYS and not tr["in"].buf.freed
        assert set(tr["t"]) == {"warm_s", "begin_end_s", "sync_s", "total_s"}
        n1 = len(fake.Stats.launches)
        fake.copy_host_to_device_tensor(port.host_input(port._zero_tokens(S, n_tok)), tr["in"], cq_id=0)
        fake.execute_trace(port.device, tr["tid"], cq_id=0, blocking=False)
        assert fake.Stats.launches[n1:] == ["execute_trace"]
        got = port._read(tr["outs"])
        assert tuple(got) == tvo.CACHE_KEYS
        assert all(tuple(v.shape) == (S, K.AGG_TOKENS, 2 * K.EMBED_DIM) for v in got.values())
        port._release_trace(S)
        assert not port._traces and tr["tid"] not in fake.Stats.trace_ops
        assert fake.Stats.live() == live0, "the trace's input or outputs were not freed by _release_trace"
        port._free(x)


# ---------------------------------------------------------------------------- refusals

@pytest.mark.parametrize("graph", ("full",) + SUBGRAPHS)
def test_no_eager_graph_while_trace_live(fresh_port, graph):
    port = fresh_port()
    fn, n_tok = port._graph_entry(graph)
    x = _input(port, graph, 1)
    xb = _input(port, "full", 1)
    agg_in = {"agg_tokens": torch.zeros(1, K.AGG_TOKENS, K.EMBED_DIM)}

    def refused(name, call):
        """``call`` raises "live" before it launches, allocates (device buffers, per-S constants) or frees."""
        state = (len(fake.Stats.launches), len(fake.Stats.buffers), fake.Stats.live(),
                 {S: c["special"] for S, c in port._per_s.items()}, sorted(port._traces))
        with pytest.raises(RuntimeError, match="live"):
            call()
        after = (len(fake.Stats.launches), len(fake.Stats.buffers), fake.Stats.live(),
                 {S: c["special"] for S, c in port._per_s.items()}, sorted(port._traces))
        assert after == state, f"{name} launched, allocated or freed device state while a trace was live"

    port._capture(1, graph=graph)
    assert 2 not in port._per_s
    refused("graph entry", lambda: fn(x, 1))
    refused("_graph", lambda: port._graph(xb, 1))
    refused("_eager_warm", lambda: port._eager_warm(2))          # S=2 never prepared: no constants upload either
    refused("run_stage", lambda: port.run_stage("aggregator", agg_in, 1))
    port._release_trace(1)
    port._free(*port._flat_outs(fn(x, 1)))
    port._free(*port._flat_outs(port._graph(xb, 1)))
    port._eager_warm(1)
    port.run_stage("aggregator", agg_in, 1)
    if graph == "full":
        port.warm((1,))
        assert sorted(port._traces) == [1] and 2 not in port._per_s
        refused("a second warm()", lambda: port.warm((2,)))        # refuses instead of warming S=2 eagerly
    port.release()
    assert fake.Stats.trace_ops == {}


def test_capture_refuses_duplicate_S_and_call_refuses_subgraph(fresh_port):
    port = fresh_port()
    port._capture(1)
    tid = port._traces[1]["tid"]
    n0, b0 = len(fake.Stats.launches), len(fake.Stats.buffers)
    with pytest.raises(RuntimeError, match="already has a live trace"):
        port._capture(1)                          # no second, orphaned trace for S=1
    assert (len(fake.Stats.launches), len(fake.Stats.buffers)) == (n0, b0), "refused after allocating or launching"
    assert port._traces[1]["tid"] == tid and sorted(fake.Stats.trace_ops) == [tid]
    port._release_trace(1)
    port._capture(1, graph="agg")
    n0, b0 = len(fake.Stats.launches), len(fake.Stats.buffers)
    with pytest.raises(RuntimeError, match="already has a live trace"):
        port._capture(1, graph="bbagg")
    with pytest.raises(RuntimeError, match="sub-graph trace"):
        port(dry._images(1))                      # __call__ replays full-graph traces only
    with pytest.raises(ValueError, match="unknown graph"):
        port._capture(2, graph="heads")
    assert (len(fake.Stats.launches), len(fake.Stats.buffers)) == (n0, b0), "refused after allocating or launching"
    port.release()
    assert fake.Stats.trace_ops == {}


@pytest.mark.parametrize("graph", ("full", "bbagg"))
def test_capture_prepares_constants(fresh_port, graph):
    """S=1 live, then S=2 (never prepared) is captured without a warm run: ``_capture`` must build ``_consts(2)``
    BEFORE begin -- tt-metal refuses a host -> device write inside a capture (the stand-in raises like it)."""
    port = fresh_port()
    port._capture(1, graph=graph)
    assert 2 not in port._per_s
    with Hooked(port):
        port._capture(2, graph=graph)
    assert "special" in port._per_s[2] and sorted(port._traces) == [1, 2]
    port.release()
    assert fake.Stats.trace_ops == {}


# ---------------------------------------------------------------------------- failure paths

POINTS = ("warm", "guard", "begin", "graph", "end", "end_raises", "after_end", "mark")
PRODUCED = {"end", "end_raises", "after_end", "mark"}      # the captured run completed: its outputs exist
EXPECT = {"warm": (RuntimeError, "injected failure in the warm run"), "guard": (RuntimeError, "자리 구현"),
          "begin": (KeyboardInterrupt, None), "graph": (KeyboardInterrupt, None), "end": (KeyboardInterrupt, None),
          "end_raises": (RuntimeError, "injected end_raises"), "after_end": (KeyboardInterrupt, None),
          "mark": (KeyboardInterrupt, None)}


@pytest.mark.parametrize("point", POINTS)
def test_capture_failure_paths(fresh_port, sigint_default, point):
    """The full graph (P-4's path; the sub-graphs share every line of ``_capture``, and the driver tests interrupt
    them): whatever stops a capture, no capture stays open, a begun trace is ended once and released once (by
    ``_capture`` itself or by ``port.release()``), and the persistent input and produced outputs are freed."""
    port = fresh_port()
    hooked = Hooked(port, at=point)
    if point == "guard":
        hooked.IS_FAKE = False                    # the placeholder stage 1 refuses a capture on the real ttnn
    if point in ("warm", "graph"):
        _inject_block(port, point)
    exc, match = EXPECT[point]
    with hooked:
        with pytest.raises(exc, match=match):
            port._capture(1, graph="full")
        assert signal.getsignal(signal.SIGINT) is signal.default_int_handler, "the SIGINT handler was not restored"
        assert not port._capturing
        begins = hooked.tids("begin")
        assert len(begins) == (0 if point in ("warm", "guard") else 1), hooked.calls
        assert hooked.tids("end") == begins, f"a begun capture was not ended exactly once: {hooked.calls}"
        port.release()
        assert hooked.tids("release") == begins, f"a begun trace was not released exactly once: {hooked.calls}"
    assert fake.Stats.capturing is False and fake.Stats.trace_ops == {}
    assert len(hooked.inputs) == 1 and hooked.inputs[0].buf.freed, "the persistent trace input was not freed"
    if point in PRODUCED:
        assert hooked.out_bufs and all(b.freed for b in hooked.out_bufs), "the captured outputs were not freed"


def test_release_trace_sigint_is_idempotent(fresh_port, sigint_default):
    port = fresh_port()
    with Hooked(port, at="release") as hooked:
        port._capture(1)
        outs = list(hooked.out_bufs)
        with pytest.raises(KeyboardInterrupt):
            port.release()                        # SIGINT inside release_trace: delivered after the bookkeeping
        assert not port._traces and hooked.inputs[0].buf.freed and outs and all(b.freed for b in outs)
        port.release()
        assert hooked.tids("release") == hooked.tids("begin"), hooked.calls     # no second release_trace call
    assert fake.Stats.trace_ops == {}


def test_release_trace_error_keeps_the_trace_for_a_retry(fresh_port):
    port = fresh_port()
    with Hooked(port, at="release_raises") as hooked:
        port._capture(1)
        with pytest.raises(RuntimeError, match="injected release_raises"):
            port.release()
        assert sorted(port._traces) == [1] and not hooked.inputs[0].buf.freed     # kept: nothing freed, not forgotten
        port.release()
        assert hooked.tids("release_failed") == hooked.tids("release") == hooked.tids("begin"), hooked.calls
    assert not port._traces and hooked.inputs[0].buf.freed and fake.Stats.trace_ops == {}


def test_call_sigint_deferred(sigint_default):
    defer = tvo._call_sigint_deferred
    seen = []

    def call():
        signal.raise_signal(signal.SIGINT)       # held: no KeyboardInterrupt inside the call
        seen.append("after the signal")
        return 42

    result, deliver = defer(call)
    assert result == 42 and seen == ["after the signal"] and deliver is not None
    assert signal.getsignal(signal.SIGINT) is signal.default_int_handler
    with pytest.raises(KeyboardInterrupt):
        deliver()                                 # the installed handler gets the held SIGINT, after the call
    assert defer(lambda: 7) == (7, None)          # nothing held, nothing to deliver

    def boom():
        signal.raise_signal(signal.SIGINT)
        raise ValueError("boom")

    with pytest.raises(ValueError, match="boom"):
        defer(boom)                               # the call's own exception wins; the held SIGINT is dropped
    assert signal.getsignal(signal.SIGINT) is signal.default_int_handler
    got = []
    handler = lambda signum, frame: got.append(signum)   # noqa: E731
    signal.signal(signal.SIGINT, handler)
    _, deliver = defer(lambda: signal.raise_signal(signal.SIGINT))
    assert got == [] and signal.getsignal(signal.SIGINT) is handler
    deliver()
    assert got == [signal.SIGINT]
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    assert defer(lambda: signal.getsignal(signal.SIGINT)) == (signal.SIG_IGN, None)     # no swap under SIG_IGN
    signal.signal(signal.SIGINT, signal.default_int_handler)
    out = {}
    th = threading.Thread(target=lambda: out.update(r=defer(lambda: signal.getsignal(signal.SIGINT))))
    th.start()
    th.join()
    assert out["r"] == (signal.default_int_handler, None)                               # no swap off the main thread


# ---------------------------------------------------------------------------- __call__ and release (P-4, design 2)
# D6: ``__call__`` decides "pre-warmed" from ``_warmed`` (filled only by a successful ``_eager_warm``), not from
# ``_per_s`` (which ``_prepare`` fills without compiling anything); ``release()`` tries every trace, drops the device
# tensors even after a failure and re-raises the first error.

RELEASED_ATTRS = ("dino_blocks", "frame_blocks", "inter_blocks", "cam_blocks", "cam", "dense", "dino_norm", "_per_s",
                  "rope_bb", "rope_agg", "gather_m", "interp_g")


class _Spy:
    """Ordered log ``(method, S, live traces at entry)`` of ``_eager_warm`` / ``_capture`` / ``_release_trace`` on one
    port (instance attributes shadowing the methods; ``remove`` restores them)."""

    NAMES = ("_eager_warm", "_capture", "_release_trace")

    def __init__(self, port):
        self.port, self.log = port, []
        for name in self.NAMES:
            def wrapper(S, *a, _orig=getattr(port, name), _name=name, **kw):
                self.log.append((_name, S, tuple(sorted(port._traces))))
                return _orig(S, *a, **kw)
            setattr(port, name, wrapper)

    def remove(self):
        for name in self.NAMES:
            vars(self.port).pop(name, None)


def test_call_warms_an_unwarmed_S_before_capturing(fresh_port):
    """``_prepare(2)`` puts S=2 in ``_per_s`` without compiling it; ``port(images S=2)`` with the S=1 trace live must
    take the slow path: release S=1, ``_eager_warm(2)`` with no trace live, re-capture S=1 (warm run, nothing live),
    capture S=2 (no-warm branch, S=1 live).  Before D6 ``__call__`` captured S=2 at once, its programs never compiled."""
    port = fresh_port()
    port._prepare(2)
    port.warm((1,))
    assert 2 in port._per_s and sorted(port._traces) == [1]
    spy = _Spy(port)
    try:
        out = port(dry._images(2))
    finally:
        spy.remove()
    dry._check_outputs(out, 2)
    assert spy.log == [("_release_trace", 1, (1,)), ("_eager_warm", 2, ()), ("_capture", 1, ()),
                       ("_capture", 2, (1,))], spy.log
    assert "warm_s" in port._traces[1]["t"] and "warm_s" not in port._traces[2]["t"]
    assert port._warmed == {1, 2} and sorted(port._traces) == [1, 2]
    port.release()
    assert fake.Stats.trace_ops == {}


def test_call_replays_warmed_S_without_eager_or_capture(fresh_port):
    port = fresh_port()
    port.warm((1, 2))
    assert port._warmed == {1, 2}
    tids = {S: port._traces[S]["tid"] for S in (1, 2)}
    spy = _Spy(port)
    try:
        for S in (2, 1):
            n0, b0 = len(fake.Stats.launches), len(fake.Stats.buffers)
            dry._check_outputs(port(dry._images(S)), S)
            assert fake.Stats.launches[n0:] == ["execute_trace"], fake.Stats.launches[n0:][:8]
            assert len(fake.Stats.buffers) == b0, "a replay created a device buffer"
    finally:
        spy.remove()
    assert spy.log == [], spy.log
    assert {S: port._traces[S]["tid"] for S in (1, 2)} == tids
    port.release()
    assert fake.Stats.trace_ops == {}


def test_eager_warm_marks_warmed_only_on_success(fresh_port):
    port = fresh_port()
    port._prepare(3)                              # per-S constants only: not warmed
    assert 3 in port._per_s and port._warmed == set()
    port._eager_warm(1)
    assert port._warmed == {1}

    def graph_fails(x_in, S):
        raise RuntimeError("injected graph failure")
    port._graph = graph_fails
    try:
        with pytest.raises(RuntimeError, match="injected graph failure"):
            port._eager_warm(2)
    finally:
        vars(port).pop("_graph")
    with Hooked(port) as hooked:
        def sync_fails(device):
            raise RuntimeError("injected synchronize failure")
        hooked.synchronize_device = sync_fails    # the graph ran; the closing synchronize fails
        with pytest.raises(RuntimeError, match="injected synchronize failure"):
            port._eager_warm(2)
    assert port._warmed == {1}
    port._capture(1)
    with pytest.raises(RuntimeError, match="live"):
        port._eager_warm(2)                       # refused with a trace live
    assert port._warmed == {1}
    port.release()
    assert fake.Stats.trace_ops == {}


@pytest.mark.parametrize("at", ("release_raises", "release"))
def test_release_continues_after_a_failing_trace(fresh_port, sigint_default, at):
    """Four live traces; ``release_trace`` of S=1 raises (kept for a retry) or is interrupted by the watchdog's
    SIGINT (released, the SIGINT delivered after the bookkeeping): S=2..4 are still released, every device tensor is
    dropped, and the first error is re-raised.  Before the change the loop stopped at S=1."""
    port = fresh_port()
    port.warm(S_ALL)
    tids = [port._traces[S]["tid"] for S in S_ALL]
    with Hooked(port, at=at) as hooked:
        with pytest.raises(RuntimeError if at == "release_raises" else KeyboardInterrupt):
            port.release()
        assert hooked.tids("release") == (tids[1:] if at == "release_raises" else tids), hooked.calls
        left = [a for a in RELEASED_ATTRS if hasattr(port, a)]
        assert not left, f"device tensors not dropped after a failing release: {left}"
        if at == "release_raises":
            assert hooked.tids("release_failed") == tids[:1]
            assert sorted(port._traces) == [1] and sorted(fake.Stats.trace_ops) == tids[:1]
            assert port.release() == 1            # the retry releases the kept trace
        assert not port._traces
    assert fake.Stats.trace_ops == {}


def test_real_ttnn_never_imported():
    assert "ttnn" not in sys.modules, "the sub-graph trace tests must not import the real ttnn"
