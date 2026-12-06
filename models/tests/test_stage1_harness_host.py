"""Host tests of the SIGINT paths of ``port/stage1/harness.py`` ``main()`` (2026-12-06): a stop by the
watchdog must still reach ``ttnn.close_device`` and must never leave a trace capture open.

``main()`` runs in this process on the shape fake ``fake_ttnn`` behind a stand-in installed as
``sys.modules["ttnn"]`` for the test only (it adds ``CONFIG``, ``open_device`` / ``close_device``
bookkeeping and records the trace calls; the real ttnn is never imported).  The lock guard reads a lock
file in a temporary directory (``harness.LOCK`` patched), the result JSON goes to a temporary ``LOGS``,
``omega_host.load_model`` returns the session model, ``allow_ptrace`` is a no-op.  The watchdog's SIGINT
is ``signal.raise_signal(SIGINT)`` in this process:
  - inside ``open_device`` (after the "device" is opened, before the call returns): the C++ window in
    which an unprotected ``dev = ttnn.open_device(...)`` would never bind ``dev``;
  - inside ``begin_trace_capture`` (same window for ``tid``);
  - inside the user implementation while it is being captured;
  - right after the capture was ended, before the replays (a ``TtVggtOmega`` subclass raises it when the harness
    sets ``_capturing`` back to False).
Each case: ``KeyboardInterrupt`` leaves ``main()``, every opened device was closed, the capture (if any)
was ended and released before the clean-up, the JSON was written.  Each test starts ``main()`` with the default
SIGINT handler, as ``board_run.sh`` starts the program, whatever this process inherited, and restores the
inherited disposition afterwards (``main()`` ignores SIGINT once its clean-up has begun).  Skips without the checkpoint or golden synthetic S=1.
"""
from __future__ import annotations

import importlib.util
import json
import os
import signal
import sys

import pytest

_R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_UPSTREAM = os.environ.get("OMEGA_UPSTREAM") or os.path.join(_R, "vggt-omega")
for _p in (_TESTS_DIR, _UPSTREAM, _R):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import fake_ttnn as fake  # noqa: E402
from models.demos.vggt_omega.reference import golden_io as gio  # noqa: E402

HARNESS = os.path.join(_R, "port", "stage1", "harness.py")
USER_IMPL = '''"""Test stage-1 module: the placeholder, plus the watchdog's SIGINT while it is being captured."""
import signal

from models.demos.vggt_omega.tt import placeholder_stage1 as _ph


def assemble(port, x, S):
    if port._capturing and SIGINT_IN_CAPTURE:
        signal.raise_signal(signal.SIGINT)
    return _ph.assemble(port, x, S)


def register_stage(port, tokens, p, S):
    return _ph.register_stage(port, tokens, p, S)


SIGINT_IN_CAPTURE = {flag}
'''


def _load_harness():
    spec = importlib.util.spec_from_file_location("stage1_harness_under_test", HARNESS)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


h = _load_harness()


class TtnnStandIn:
    """``sys.modules["ttnn"]`` for one test: ``fake_ttnn`` plus device open/close and trace bookkeeping;
    ``sigint_in`` names the call during which the watchdog's SIGINT arrives (``open`` or ``begin``)."""

    def __init__(self, sigint_in=None):
        self._sigint_in = sigint_in
        self.CONFIG = type("Config", (), {})()
        self.opened, self.closed, self.trace_calls = [], [], []

    def __getattr__(self, name):
        return getattr(fake, name)

    def open_device(self, **kw):
        dev = fake.FakeDevice()
        self.opened.append(dev)                       # the device is open from here on
        if self._sigint_in == "open":
            signal.raise_signal(signal.SIGINT)        # arrives before the call has returned
        return dev

    def close_device(self, dev):
        self.closed.append(dev)

    def begin_trace_capture(self, dev, cq_id=None):
        tid = fake.begin_trace_capture(dev, cq_id=cq_id)
        self.trace_calls.append(("begin", tid))
        if self._sigint_in == "begin":
            signal.raise_signal(signal.SIGINT)
        return tid

    def end_trace_capture(self, dev, tid, cq_id=None):
        self.trace_calls.append(("end", tid))
        return fake.end_trace_capture(dev, tid, cq_id=cq_id)

    def release_trace(self, dev, tid):
        self.trace_calls.append(("release", tid))
        return fake.release_trace(dev, tid)


@pytest.fixture
def harness_env(monkeypatch, tmp_path, omega_model):
    if not os.path.isfile(gio.case_path("synthetic", 1, "fp32")):
        pytest.skip("golden synthetic S=1 not found")
    lock = tmp_path / "BOARD.lock"
    lock.write_text("owner=hosttest pid=4242 start=2026-12-06T23:00:00+09:00 cmd=port/stage1/harness.py\n")
    monkeypatch.setattr(h, "LOCK", str(lock))
    monkeypatch.setattr(h, "LOGS", str(tmp_path / "logs"))
    monkeypatch.setattr(h, "allow_ptrace", lambda: None)
    monkeypatch.setenv("STAGE1_LOCK_PID", "4242")
    for k in [k for k in os.environ if k.startswith("VGGT_FUSED_")]:
        monkeypatch.delenv(k)
    from models.demos.vggt_omega.tt import omega_host

    monkeypatch.setattr(omega_host, "load_model", lambda *a, **k: omega_model)
    fake.Stats.reset()
    saved = signal.getsignal(signal.SIGINT)
    # the program's SIGINT disposition as board_run.sh starts it (env --default-signal=INT), whatever this
    # process inherited (a detached run starts with SIGINT ignored)
    signal.signal(signal.SIGINT, signal.default_int_handler)
    yield tmp_path
    signal.signal(signal.SIGINT, saved)
    fake.Stats.reset()


def _run_main(monkeypatch, stand_in, argv):
    monkeypatch.setitem(sys.modules, "ttnn", stand_in)
    with pytest.raises(KeyboardInterrupt):
        h.main(argv)
    assert signal.getsignal(signal.SIGINT) == signal.SIG_IGN      # main ignores SIGINT once clean-up began


def test_sigint_during_open_device_still_closes(harness_env, monkeypatch, capsys):
    t = TtnnStandIn(sigint_in="open")
    _run_main(monkeypatch, t, ["--stage", "assemble", "--kind", "synthetic", "--impl", "placeholder", "--S", "1"])
    out = capsys.readouterr().out
    assert len(t.opened) == 1 and t.closed == t.opened, (t.opened, t.closed)
    assert "[stage1] device closed" in out and "device open: arch" not in out     # raised before any device work
    report = json.loads((harness_env / "logs" / "stage1_assemble_placeholder.json").read_text())
    assert report["all_ok"] is False and report["per_S"] == {}


def _interrupt_after_capture_class():
    """A ``TtVggtOmega`` whose ``_capturing`` setter raises the watchdog's SIGINT when the harness sets it back to
    False after the capture was ended: an interrupt between ``end_trace_capture`` and the replays."""
    from models.demos.vggt_omega.tt.ttnn_vggt_omega import TtVggtOmega

    class InterruptAfterCapture(TtVggtOmega):
        @property
        def _capturing(self):
            return self.__dict__.get("_capturing_flag", False)

        @_capturing.setter
        def _capturing(self, value):
            was = self.__dict__.get("_capturing_flag", False)
            self.__dict__["_capturing_flag"] = value
            if was and not value:
                signal.raise_signal(signal.SIGINT)
    return InterruptAfterCapture


@pytest.mark.parametrize("where", ["begin", "capture", "after_capture"])
def test_sigint_during_capture_ends_and_releases_it_then_closes(harness_env, monkeypatch, capsys, where):
    impl = harness_env / "user_impl.py"
    impl.write_text(USER_IMPL.format(flag=where == "capture"))
    t = TtnnStandIn(sigint_in="begin" if where == "begin" else None)
    if where == "after_capture":
        from models.demos.vggt_omega.tt import ttnn_vggt_omega

        monkeypatch.setattr(ttnn_vggt_omega, "TtVggtOmega", _interrupt_after_capture_class())
    _run_main(monkeypatch, t, ["--stage", "assemble", "--kind", "synthetic", "--impl", "user",
                               "--impl-path", str(impl), "--S", "1", "--trace", "--tag", f"cap_{where}"])
    out = capsys.readouterr().out
    assert "[stage1] S=1 eager:" in out and "[stage1] device closed" in out and "trace: replay" not in out
    tid = t.trace_calls[0][1]
    assert t.trace_calls == [("begin", tid), ("end", tid), ("release", tid)], t.trace_calls
    assert fake.Stats.capturing is False and fake.Stats.trace_ops == {}       # ended, then released
    assert len(t.opened) == 1 and t.closed == t.opened
    report = json.loads((harness_env / "logs" / f"cap_{where}_assemble_user.json").read_text())
    assert report["all_ok"] is False and report["trace_requested"] is True
