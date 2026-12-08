"""P-5 profile driver: the full VGGT-Omega graph of ONE S (336x512, default knobs, the synthetic golden input, the
user's stage-1 module), run eagerly under the tt-metal device profiler (Tracy, ``python -m tracy -r
--sync-host-device``) for the op report, with the P-4 eager window timed around every forward (profiler-on total).
No trace is captured or replayed in this process.

Three modes:

  board (default; ONLY through the watchdog, one S per process):
    port/device/board_run.sh <name> <limit_s> --logs port/profile/<run> --owner coordinator -- \\
      port/device/profile_driver.py --S 1 --impl-sha256 HEXPREFIX [--support-count N] [--plain 2] [--marked 1]
         [--flush-wait 30] [--capture-wait 900] [--impl-path port/stage1/user_impl.py] [--out PATH]
  check (no device, no guard): the host prerequisites and the exact environment / command lines of a board run
    python3 port/device/profile_driver.py --check port/profile/<run> --S 1 --impl-sha256 HEXPREFIX [...]
  post (no device, no guard; after ``source ~/tt-vggt/env.sh``, after the board lock is released)
    python3 port/device/profile_driver.py --post port/profile/<run>

Process structure of a board run (the watchdog rules: the board-opening process is board_run.sh's DIRECT child and
passes ``golden_driver.check_guarded``; nothing leaves the watchdog's session / process group; no SIGKILL):
  1. launcher = the program board_run.sh started (pid P, parent = the watchdog).  Refusals before ``import ttnn`` (rc 2):
     environment (golden_driver / trace_driver refusals; any profiler variable already set), lock guard, GPU busy, out
     path, the tracy prerequisites (``tracy_prereqs``), the stage-1 sha256 prefix, the pinned default knobs
     (``e2e_driver.knob_refusal``), golden_io.OUT_KEYS, the synthetic golden case of S, the checkpoint.
  2. P creates ``$BOARD_LOGS/tracy/.logs`` (refused if ``$BOARD_LOGS/tracy`` exists: one tracy folder per run, never
     wiped) and starts the capture tool as a PLAIN child (same session and group; ``setpriv --pdeathsig TERM`` only
     makes it receive SIGTERM if P dies first) exactly as tools/tracy ``run_report_setup`` does:
     ``tracy-capture -o $BOARD_LOGS/tracy/.logs/tracy_profile_log_host.tracy -f -p PORT``.
  3. P exec()s (same pid, same parent) into the stock test child of ``python -m tracy -r --sync-host-device``:
     ``python -m tracy --no-capture-tool -r --sync-host-device -o $BOARD_LOGS/tracy -n NAME profile_driver.py
     --child --capture-pid C --tracy-port PORT ...`` with the parent's environment (``PARENT_ENV``); that tracy main
     adds ``CHILD_ENV`` and runs this file under ``runctx`` (``sys.setprofile(tracy_marker_func)``, ttnn imported).
  4. child (still pid P): the same refusals again (rc 2 = refused before the device is opened; ttnn is already
     imported by tracy's runctx), plus the exact profiler environment and the capture tool being its own live child in
     its own group.  Host: synthetic images of S, the model, ``backbone_input_tokens``.  Device: ``open_device`` with
     e2e_driver's sizes (SIGINT held until bound), the port ``TtVggtOmega(model, dev, FusedConfig({}), parts=PARTS,
     stage1=impl)``, ``_prepare(S)``, the persistent input; forwards (below); clean-up as e2e_driver (SIGINT ignored,
     synchronize_device, ``port.release()``, ``close_device`` -- which reads and dumps the device profiler data).
  5. Only then the capture tool is stopped: ``--flush-wait`` s for the Tracy client's queue, SIGINT to its pid (it
     disconnects, writes the .tracy file and exits), up to ``--capture-wait`` s, then SIGTERM and 60 s.  The client
     disconnects only when the program exits, and board_run.sh marks the lock ORPHANED when any process of the group
     outlives the program, so the program must end the capture itself and wait for it.  Events still queued in the
     client at the SIGINT are dropped (TracyProfiler.cpp HandleDisconnect); ``--post`` reports whether the last
     forward's END signpost reached the report.

Forwards (eager only; the P-4 window of e2e_driver ``_eager_run``, statement for statement):
  ``signpost BEGIN | synchronize_device | t0 | port._graph(x, S) | t_ret | synchronize_device | t1 | signpost END |
  _read | _free`` -- upload and read outside the window; plan: 1 ``warm`` (first call, compiles), ``--plain`` plain,
  ``--marked`` marked.  Signposts ``P5_FWD_BEGIN_<i>_<kind>`` / ``P5_FWD_END_<i>_<kind>`` around every forward;
  in marked forwards also ``P5_STAGE_BEGIN_<name>`` / ``P5_STAGE_END_<name>`` around every TOP-LEVEL call of the methods
  ``e2e_driver.FullStageClock`` wraps, classified by its own ``install`` (``SignpostClock``: never synchronizes).
  The four finished outputs of every forward after the first plain one are compared bit-wise with the first plain's.

JSON ``p5-profile/1`` at ``$BOARD_LOGS/$BOARD_RUN_NAME.json`` (or ``--out``), rewritten after every forward.  Exit codes
(e2e_driver's): 0 every check passed; 1 a check failed (a forward not identical, no .tracy file, capture tool rc != 0);
2 refused before the device was opened; 3 exception after ``import ttnn`` or a failed clean-up (also a capture tool
still alive after SIGTERM: the lock is then left ORPHANED by the watchdog); 130 KeyboardInterrupt (``interrupted``).
"""
from __future__ import annotations

import argparse
import gc
import glob
import hashlib
import importlib.util
import json
import os
import re
import resource
import shutil
import signal
import socket
import subprocess
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import golden_driver as gd  # noqa: E402  (unchanged; helpers reused)
import trace_driver as td  # noqa: E402  (unchanged; load_impl, refuse_reason)
import e2e_driver as e2e  # noqa: E402  (unchanged; knob pin, device sizes, FullStageClock, _same4)

R = gd.R
THIS = os.path.abspath(__file__)
SCHEMA = "p5-profile/1"
KIND = "synthetic"
FWD_KINDS = ("warm", "plain", "marked")
SIGNPOST_RE = re.compile(r"[A-Za-z0-9_]+\Z")
DEFAULT_SUPPORT = {1: 12000, 2: 20000, 3: 20000, 4: 20000}   # tt-vggt PROFILING_REPORT: 12000 at S=1, 20000 at S=4
TRACY_SUBDIR = "tracy"
TRACY_FILE = "tracy_profile_log_host.tracy"                  # tools/tracy/common.py TRACY_FILE_NAME
PORT_RANGE = range(8086, 8500)                               # tools/tracy/__init__.py get_available_port
TERM_WAIT_S = 60
DROP_MARKS = ("markers were dropped", "buffers were full")   # tt_metal/impl/profiler/profiler.cpp
# third-party modules `python -m tracy --no-capture-tool -r` imports at start (pinned tools/tracy): __main__ -> tracy
# (__init__, common, perf_counter_analysis: loguru, pandas; process_ops_logs: yaml, click; process_device_log: numpy,
# seaborn), tracy.serve_wasm (websockets); runctx -> tracy.tracy_ttnn (seaborn, ttnn)
TRACY_CHILD_MODULES = ("loguru", "yaml", "pandas", "numpy", "click", "seaborn", "websockets", "ttnn")
# What the stock parent ``python -m tracy -r --sync-host-device -o DIR`` (tools/tracy/__main__.py, pinned 8b98410e730)
# hands its test child: os.environ it set itself (-o, --sync-host-device, the C++ post-processing default) plus envVars
# (TT_METAL_DEVICE_PROFILER, TRACY_PORT); TT_METAL_PROFILER_PROGRAM_SUPPORT_COUNT as tt-vggt's profile runs set it.
PARENT_ENV = ("TT_METAL_PROFILER_DIR", "TT_METAL_PROFILER_SYNC", "TT_METAL_PROFILER_CPP_POST_PROCESS",
              "TT_METAL_PROFILER_PROGRAM_SUPPORT_COUNT", "TT_METAL_DEVICE_PROFILER", "TRACY_PORT")
CHILD_ENV = ("TTNN_OP_PROFILER", "TT_METAL_PROFILER_TRACE_TRACKING")   # the child's own tracy main (-r, --no-capture-tool)
PROFILER_ENV = PARENT_ENV + CHILD_ENV
# set by other tracy options or by hand; none may be present (the default -r run leaves them unset / deletes the first)
FOREIGN_ENV = ("TT_METAL_PROFILER_NO_CACHE_OP_INFO", "TT_METAL_DEVICE_PROFILER_DISPATCH", "TT_METAL_PROFILER_SUM",
               "TT_METAL_PROFILER_ACCUMULATE", "TT_METAL_PROFILER_MID_RUN_DUMP",
               "TT_METAL_PROFILER_DISABLE_DUMP_TO_FILES", "TT_METAL_PROFILER_DISABLE_PUSH_TO_TRACY",
               "TT_METAL_TRACE_PROFILER", "TT_METAL_DEVICE_PROFILER_NOC_EVENTS",
               "TT_METAL_DEVICE_PROFILER_NOC_EVENTS_RPT_PATH", "TT_METAL_PROFILE_PERF_COUNTERS", "TT_METAL_MEM_PROFILER",
               "TRACY_NO_EXIT")


# ============================================================================ arguments

def parse_args(argv):
    ap = argparse.ArgumentParser(
        prog="profile_driver.py",
        description="P-5 profile driver (Tracy device profiler, eager full graph, one S). Board mode only through "
                    "port/device/board_run.sh; --check and --post never open the device.")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", metavar="RUN_DIR", default=None,
                      help="host prerequisites + the board run's environment and commands for logs dir RUN_DIR")
    mode.add_argument("--post", metavar="RUN_DIR", default=None, help="post-process RUN_DIR/tracy into the ops CSV")
    mode.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--S", type=int, default=None, help="frame count, one of 1, 2, 3, 4")
    ap.add_argument("--impl-path", default=td.DEFAULT_IMPL, help="the user's stage-1 module (repo-relative or absolute)")
    ap.add_argument("--impl-sha256", default=None, help="required prefix (>= 8 hex digits) of the module's sha256")
    ap.add_argument("--support-count", type=int, default=None,
                    help="TT_METAL_PROFILER_PROGRAM_SUPPORT_COUNT (default 12000 at S=1, 20000 otherwise)")
    ap.add_argument("--plain", type=int, default=2, help="timed plain forwards after the warm forward")
    ap.add_argument("--marked", type=int, default=1, help="timed forwards with stage signposts, after the plain ones")
    ap.add_argument("--flush-wait", type=float, default=30.0,
                    help="seconds between close_device and the SIGINT that ends the capture")
    ap.add_argument("--capture-wait", type=float, default=900.0,
                    help="seconds to wait for the capture tool to write the .tracy file after the SIGINT")
    ap.add_argument("--out", default=None, help="JSON path (default $BOARD_LOGS/$BOARD_RUN_NAME.json)")
    ap.add_argument("--capture-pid", type=int, default=None, help=argparse.SUPPRESS)
    ap.add_argument("--tracy-port", default=None, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if args.post is not None:
        return args
    if args.S not in gd.S_ALL:
        ap.error(f"--S {args.S!r}: expected one of {gd.S_ALL}")
    if args.impl_sha256 is None:
        ap.error("--impl-sha256 is required (board and --check modes)")
    h = args.impl_sha256.strip().lower()
    if len(h) < 8 or len(h) > 64 or any(c not in "0123456789abcdef" for c in h):
        ap.error(f"--impl-sha256 {args.impl_sha256!r}: expected 8 to 64 hex digits")
    args.impl_sha256 = h
    args.impl_abs = args.impl_path if os.path.isabs(args.impl_path) else os.path.join(R, args.impl_path)
    if args.support_count is None:
        args.support_count, args.support_count_source = DEFAULT_SUPPORT[args.S], "default"
    else:
        args.support_count_source = "--support-count"
    if args.support_count < 1 or args.plain < 1 or args.marked < 0:
        ap.error("--support-count and --plain must be >= 1, --marked >= 0")
    if args.flush_wait < 0 or args.capture_wait < 0:
        ap.error("--flush-wait and --capture-wait must be >= 0")
    if args.child and (args.capture_pid is None or args.capture_pid <= 1 or not args.tracy_port):
        ap.error("--child needs --capture-pid (> 1) and --tracy-port")
    return args


def forward_plan(n_plain, n_marked):
    """[(i, kind)]: one warm forward, then the plain, then the marked ones."""
    kinds = ["warm"] + ["plain"] * n_plain + ["marked"] * n_marked
    return list(enumerate(kinds))


def child_argv(args, tracy_dir, run_name, capture_pid, port):
    """The exec argv: the stock child command of ``python -m tracy -r --sync-host-device -o DIR -n NAME script ...``."""
    tail = ["--child", "--capture-pid", str(capture_pid), "--tracy-port", str(port), "--S", str(args.S),
            "--impl-path", args.impl_path, "--impl-sha256", args.impl_sha256, "--support-count", str(args.support_count),
            "--plain", str(args.plain), "--marked", str(args.marked), "--flush-wait", repr(args.flush_wait),
            "--capture-wait", repr(args.capture_wait)]
    if args.out:
        tail += ["--out", args.out]
    return [sys.executable, "-m", "tracy", "--no-capture-tool", "-r", "--sync-host-device", "-o", tracy_dir,
            "-n", run_name, THIS, *tail]


def parent_env(tracy_dir, support_count, port) -> dict:
    """``PARENT_ENV`` values (what the stock parent exports to its test child)."""
    return {"TT_METAL_PROFILER_DIR": tracy_dir, "TT_METAL_PROFILER_SYNC": "1", "TT_METAL_PROFILER_CPP_POST_PROCESS": "1",
            "TT_METAL_PROFILER_PROGRAM_SUPPORT_COUNT": str(support_count), "TT_METAL_DEVICE_PROFILER": "1",
            "TRACY_PORT": str(port)}


def expected_child_env(tracy_dir, support_count, port) -> dict:
    return {**parent_env(tracy_dir, support_count, port), "TTNN_OP_PROFILER": "1",
            "TT_METAL_PROFILER_TRACE_TRACKING": "1"}


def capture_cmd(paths, tracy_dir, port) -> list:
    """tools/tracy/__init__.py run_report_setup's capture command (no shell), behind ``setpriv --pdeathsig TERM``."""
    return [paths["setpriv"] or "setpriv", "--pdeathsig", "TERM", "--", paths["capture"],
            "-o", os.path.join(tracy_dir, ".logs", TRACY_FILE), "-f", "-p", str(port)]


# ============================================================================ small helpers

def _tilde(text):
    home = os.path.expanduser("~")
    return str(text).replace(home, "~") if home and home != "/" else str(text)


def _rel(path):
    return os.path.relpath(path, R) if path else None


def _sha256(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError as e:
        return f"unreadable: {type(e).__name__}"


def _inside(path, root) -> bool:
    p, r = os.path.realpath(path), os.path.realpath(root)
    return p == r or p.startswith(r + os.sep)


def _creatable(path):
    """None when ``path`` does not exist and its nearest existing ancestor is a writable directory, else a reason."""
    if os.path.lexists(path):
        return f"{_tilde(path)} exists (one tracy folder per run; never reused or wiped)"
    anc = os.path.dirname(os.path.abspath(path))
    while not os.path.exists(anc):
        anc = os.path.dirname(anc)
    if not os.path.isdir(anc) or not os.access(anc, os.W_OK | os.X_OK):
        return f"{_tilde(anc)} is not a writable directory"
    return None


def tracy_paths(environ) -> dict:
    home = environ.get("TT_METAL_HOME") or ""
    return {"metal_home": home,
            "capture": os.path.join(home, "build", "tools", "profiler", "bin", "tracy-capture"),
            "csvexport": os.path.join(home, "build", "tools", "profiler", "bin", "tracy-csvexport"),
            "traces": os.path.join(home, "build", "profiler", "build_wasm", "traces"),
            "package": os.path.join(home, "tools", "tracy", "__init__.py"),
            "setpriv": shutil.which("setpriv")}


def tracy_prereqs(environ, tracy_dir, *, fresh=True) -> list:
    """Host problems that stop a board run (empty list: none).  ``fresh``: ``tracy_dir`` must not exist yet."""
    p = tracy_paths(environ)
    probs = []
    home = p["metal_home"]
    if not home or not os.path.isdir(home):
        return [f"TT_METAL_HOME unset or not a directory ({_tilde(home)!r}); source ~/tt-vggt/env.sh"]
    for key in ("capture", "csvexport"):
        if not (os.path.isfile(p[key]) and os.access(p[key], os.X_OK)):
            probs.append(f"{_tilde(p[key])} missing or not executable")
    if not os.path.isdir(p["traces"]):   # tools/tracy/common.py would mkdir it inside TT_METAL_HOME on import
        probs.append(f"{_tilde(p['traces'])} missing: importing tracy would create it inside TT_METAL_HOME")
    spec = importlib.util.find_spec("tracy")
    origin = getattr(spec, "origin", None)
    if origin is None or os.path.realpath(origin) != os.path.realpath(p["package"]):
        probs.append(f"python package tracy resolves to {_tilde(origin)!r}, not {_tilde(p['package'])}")
    missing = [m for m in TRACY_CHILD_MODULES if importlib.util.find_spec(m) is None]
    if missing:
        probs.append(f"python modules the tracy child imports are missing: {missing}")
    if not p["setpriv"]:
        probs.append("setpriv not found (util-linux): needed for --pdeathsig on the capture tool")
    if _inside(tracy_dir, home):
        probs.append(f"tracy folder {_tilde(tracy_dir)} is inside TT_METAL_HOME")
    if fresh:
        why = _creatable(tracy_dir)
        if why:
            probs.append(why)
    return probs


def free_port():
    """First TCP port of ``PORT_RANGE`` that binds on all interfaces (the Tracy client listens on all of them)."""
    for port in PORT_RANGE:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.bind(("", port))
            return str(port)
        except OSError:
            continue
        finally:
            s.close()
    return None


def env_refusal(environ, *, child, expected=None):
    """Environment refusals.  Launcher: gd/td refusals and no profiler variable at all.  Child: the same refusals on the
    environment without ``PROFILER_ENV``, ``PROFILER_ENV`` exactly as expected, no ``FOREIGN_ENV``."""
    rest = {k: v for k, v in environ.items() if not (child and k in PROFILER_ENV)}
    why = td.refuse_reason(rest)
    if why is not None:
        return why
    foreign = [k for k in FOREIGN_ENV if k in environ]
    if foreign:
        return f"{foreign} set: the profile run uses the stock -r --sync-host-device environment only"
    if not child:
        preset = [k for k in PROFILER_ENV if k in environ]
        return f"{preset} already set: the launcher sets the profiler environment itself" if preset else None
    got = {k: environ.get(k) for k in PROFILER_ENV}
    if got != expected:
        return f"profiler environment {_tilde(got)} != expected {_tilde(expected)}"
    return None


class Progress(gd.Progress):
    """``[p5p +<elapsed_s>] ...`` lines on stdout (the watchdog log); ``phase`` records ``phases_s``."""

    def log(self, msg: str) -> None:
        print(f"[p5p +{time.perf_counter() - self.t0:.1f}] {msg}", flush=True)


# ============================================================================ the capture tool (a plain child)

class Capture:
    """The capture tool by pid (it survives the exec as this process's child).  ``stop`` never sends SIGKILL."""

    def __init__(self, pid):
        self.pid, self.rc, self.waitable = int(pid), None, True

    def poll(self):
        """None while alive; the exit code once reaped.  A pid that is not our child (``waitable`` False) counts as
        alive until ``kill(pid, 0)`` says ESRCH (EPERM: alive); then ``"gone (not a child)"``."""
        if self.rc is not None:
            return self.rc
        try:
            got, status = os.waitpid(self.pid, os.WNOHANG)
        except ChildProcessError:
            self.waitable = False
            try:
                os.kill(self.pid, 0)
            except ProcessLookupError:
                self.rc = "gone (not a child)"
                return self.rc
            except PermissionError:
                pass
            return None
        if got == 0:
            return None
        self.rc = os.waitstatus_to_exitcode(status)
        return self.rc

    def group_check(self):
        """None when the tool runs in this process's group and session, else a reason."""
        try:
            pg, sid = os.getpgid(self.pid), os.getsid(self.pid)
        except OSError as e:
            return f"capture tool pid {self.pid}: {type(e).__name__}: {e}"
        if (pg, sid) != (os.getpgid(0), os.getsid(0)):
            return f"capture tool pid {self.pid} in group {pg} session {sid}, this process {os.getpgid(0)} {os.getsid(0)}"
        return None

    def _wait(self, seconds, log, what):
        t0 = time.monotonic()
        last = t0
        while self.poll() is None and time.monotonic() - t0 < seconds:
            time.sleep(0.5)
            if time.monotonic() - last >= 30:
                last = time.monotonic()
                log(f"capture tool pid {self.pid} still writing after {what} ({last - t0:.0f} s)")
        return self.poll() is None

    def stop(self, flush_s, wait_s, log, term_wait_s=TERM_WAIT_S) -> dict:
        rec = {"pid": self.pid, "alive_before_stop": self.poll() is None, "flush_wait_s": None, "sigint_sent": False,
               "sigterm_sent": False, "stop_s": None, "rc": None, "left_alive": False}
        t0 = time.monotonic()
        if self.pid <= 1 or self.pid == os.getpid():      # never a signal to a group, to init or to this process
            rec.update(skipped=f"pid {self.pid} is not a capture tool", alive_before_stop=None, stop_s=0.0)
            return rec
        if rec["alive_before_stop"]:
            rec["flush_wait_s"] = flush_s
            log(f"capture: waiting {flush_s:.0f} s for the Tracy client to flush, then SIGINT to pid {self.pid}")
            time.sleep(flush_s)
        if self.poll() is None:
            try:
                os.kill(self.pid, signal.SIGINT)
                rec["sigint_sent"] = True
            except OSError as e:      # gone meanwhile (ESRCH) or not ours to signal (EPERM): recorded
                rec.setdefault("signal_errors", []).append(f"SIGINT: {type(e).__name__}")
            if self._wait(wait_s, log, "SIGINT"):
                log(f"capture tool pid {self.pid} alive {wait_s:.0f} s after SIGINT: SIGTERM")
                try:
                    os.kill(self.pid, signal.SIGTERM)
                    rec["sigterm_sent"] = True
                except OSError as e:
                    rec.setdefault("signal_errors", []).append(f"SIGTERM: {type(e).__name__}")
                self._wait(term_wait_s, log, "SIGTERM")
        rec["left_alive"] = self.poll() is None
        rec["rc"] = self.rc
        rec["stop_s"] = round(time.monotonic() - t0, 3)
        log(f"capture tool pid {self.pid}: rc {self.rc} left_alive {rec['left_alive']} after {rec['stop_s']} s")
        return rec


# ============================================================================ signposts and the eager window

def check_header(header):
    if not SIGNPOST_RE.match(header):
        raise ValueError(f"signpost header {header!r}: only [A-Za-z0-9_]")
    return header


class SignpostClock(e2e.FullStageClock):
    """``P5_STAGE_BEGIN_<kind>`` / ``P5_STAGE_END_<kind>`` around every TOP-LEVEL call of FullStageClock's wrapped
    methods, ``kind`` from FullStageClock's own ``install`` (inherited, so the boundaries are identical by
    construction).  Never synchronizes (``ttnn`` / ``dev`` are None)."""

    def __init__(self, signpost):
        super().__init__(None, None)
        self.signpost = signpost
        self.counts = {}

    def _wrap(self, orig, name, kind_of):
        def wrapper(*args, **kw):
            if self.depth:
                return orig(*args, **kw)
            kind = kind_of(name, args, kw)
            self.depth += 1
            try:
                self.signpost(check_header(f"P5_STAGE_BEGIN_{kind}"))
                out = orig(*args, **kw)
                self.signpost(check_header(f"P5_STAGE_END_{kind}"))
            finally:
                self.depth -= 1
            self.counts[kind] = self.counts.get(kind, 0) + 1
            return out
        return wrapper


def profiled_run(ctx, x_dev, S, i, kind):
    """One forward: BEGIN signpost, the P-4 eager window (e2e_driver ``_eager_run``: sync, t0, ``port._graph``, t_ret,
    sync, t1), END signpost, then read + free outside the window."""
    port, ttnn, dev = ctx.port, ctx.ttnn, ctx.dev
    ctx.log(f"forward {i} {kind} begin")
    ctx.signpost(check_header(f"P5_FWD_BEGIN_{i}_{kind}"))
    ttnn.synchronize_device(dev)
    t0 = time.perf_counter()
    outs = port._graph(x_dev, S)
    t_ret = time.perf_counter()
    ttnn.synchronize_device(dev)
    t1 = time.perf_counter()
    ctx.signpost(check_header(f"P5_FWD_END_{i}_{kind}"))
    ms, dms = (t1 - t0) * 1e3, (t_ret - t0) * 1e3
    ctx.log(f"forward {i} {kind} end {ms:.3f} ms (dispatch {dms:.3f} ms)")
    try:
        raw = port._read(outs)
    finally:
        port._free(*port._flat_outs(outs))
    return ms, dms, raw


def run_forwards(ctx, S, tokens, images, plan, report, out_path):
    """Every forward of ``plan`` on one persistent input; records ``report["forwards"]``; returns rc (0 or 1)."""
    port, ttnn = ctx.port, ctx.ttnn
    fwd = report["forwards"]
    port._prepare(S)
    x_dev = ttnn.to_device(port.host_input(tokens), ctx.dev)
    ref = None
    try:
        for i, kind in plan:
            if port._traces:
                raise RuntimeError(f"live trace(s) {sorted(port._traces)}: this driver never captures")
            left = [n for n in e2e.SHADOWED if n in vars(port)]
            if left:
                raise RuntimeError(f"wrappers left on the port: {left}")
            rec = {"i": i, "kind": kind, "eager_ms": None, "dispatch_ms": None,
                   "loadavg": [round(v, 2) for v in os.getloadavg()], "identical_to_first_plain": None}
            fwd.append(rec)
            clock = None
            if kind == "marked":
                clock = SignpostClock(ctx.signpost)
                clock.install(port, "full")
            try:
                ms, dms, raw = profiled_run(ctx, x_dev, S, i, kind)
            finally:
                if clock is not None:
                    clock.remove()
            rec["eager_ms"], rec["dispatch_ms"] = round(ms, 4), round(dms, 4)
            if clock is not None:
                rec["stage_signposts"] = dict(clock.counts)
            fin = port._finish(raw, images, S)
            raw = None
            if kind == "plain" and ref is None:
                ref = {k: fin[k] for k in e2e.OUTPUTS}
            elif ref is not None:
                rec["identical_to_first_plain"] = e2e._same4(fin, ref)
            if kind == "warm":
                report["first_call_s"] = round(ms / 1e3, 3)
            gd.write_json(out_path, report)
    finally:
        port._free(x_dev)
    same = [r["identical_to_first_plain"] for r in fwd if r["identical_to_first_plain"] is not None]
    report["repeat_identical"] = bool(all(same)) if same else None
    return 0 if all(same) else 1


# ============================================================================ host side (refusals and data)

def host_refusals(args, report):
    """Refusals that need the port modules but no ttnn (e2e_driver's): stage-1 module, knob pin, OUT_KEYS, the
    synthetic golden case of S, the checkpoint.  Returns (impl module, ckpt path) or raises gd.Refusal."""
    from models.demos.vggt_omega.reference import golden_io as gio
    from models.demos.vggt_omega.tt import omega_host
    from models.demos.vggt_omega.tt import omega_tables as tables
    from models.demos.vggt_omega.tt import ttnn_vggt_omega as tvo

    impl, report["stage1"] = td.load_impl(args)
    why = e2e.knob_refusal(tvo.FusedConfig, tables)
    if why is None and tuple(gio.OUT_KEYS) != e2e.OUTPUTS:
        why = f"golden_io.OUT_KEYS {gio.OUT_KEYS} != {e2e.OUTPUTS}"
    if why is not None:
        raise gd.Refusal(why)
    path = gio.case_path(KIND, args.S, "fp32")
    if not os.path.isfile(path):
        raise gd.Refusal(f"golden case missing: {path}")
    report["golden"] = _rel(path)
    ckpt = omega_host.ckpt_path()
    if not os.path.isfile(ckpt):
        raise gd.Refusal(f"checkpoint missing: {ckpt}")
    return impl, ckpt


def _base_report(args, argv):
    return {"schema": SCHEMA, "argv": sys.argv if argv is None else argv, "exec_argv": None,
            "start": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "end": None, "exit_code": None, "interrupted": False,
            "all_ok": False, "git": gd._git_info(), "S": args.S, "kind": KIND,
            "plan": {"plain": args.plain, "marked": args.marked},
            "support_count": args.support_count, "support_count_source": args.support_count_source,
            "sha256": {"profile_driver": _sha256(THIS), "e2e_driver": _sha256(e2e.__file__),
                       "port_class": _sha256(os.path.join(R, "models", "demos", "vggt_omega", "tt",
                                                          "ttnn_vggt_omega.py")),
                       "stage1_impl": _sha256(args.impl_abs)},
            "host": {"cpu_count": os.cpu_count(), "loadavg_start": list(os.getloadavg())},
            "process": {"pid": os.getpid(), "ppid": os.getppid(), "pgid": os.getpgid(0), "sid": os.getsid(0)},
            "forwards": [], "first_call_s": None, "repeat_identical": None}


# ============================================================================ board mode, stage 1: the launcher

def launch(args, argv) -> int:
    """Refusals, the capture tool as a plain child, exec into the stock tracy test child (same pid, same parent)."""
    why = env_refusal(os.environ, child=False) or gd.check_guarded()
    if why is None:
        apps, err = gd.gpu_compute_apps()
        if err is not None:
            why = f"cannot check the GPU (nvidia-smi): {err}"
        elif apps:
            why = f"GPU busy, compute apps: {apps} (no GPU job while the board runs)"
    logs, name = os.environ.get("BOARD_LOGS"), os.environ.get("BOARD_RUN_NAME")
    if why is None and (not logs or not name):
        why = "BOARD_LOGS / BOARD_RUN_NAME unset"
    tracy_dir = os.path.join(os.path.abspath(logs), TRACY_SUBDIR) if logs else None
    if why is None:
        probs = tracy_prereqs(os.environ, tracy_dir)
        if probs:
            why = "; ".join(probs)
    if why is None:
        gd._add_paths()
        try:
            host_refusals(args, {})
        except gd.Refusal as e:
            why = str(e)
    if why is not None:
        print(f"[p5p] refusing (rc 2, device not opened): {why}", flush=True)
        return 2

    port = free_port()
    if port is None:
        print(f"[p5p] refusing (rc 2, device not opened): no free TCP port in {PORT_RANGE}", flush=True)
        return 2
    os.makedirs(os.path.join(tracy_dir, ".logs"))
    paths = tracy_paths(os.environ)
    cmd = capture_cmd(paths, tracy_dir, port)
    env = dict(os.environ)
    env.update(parent_env(tracy_dir, args.support_count, port))
    exec_argv = child_argv(args, tracy_dir, name, "PENDING", port)
    with open(os.path.join(tracy_dir, "launch.json"), "w") as f:     # what this launcher did, before the exec
        json.dump({"capture_cmd": [_tilde(c) for c in cmd], "parent_env": {k: _tilde(env[k]) for k in PARENT_ENV},
                   "exec_argv_template": [_tilde(a) for a in exec_argv], "pid": os.getpid(),
                   "ppid": os.getppid()}, f, indent=1)
    log = open(os.path.join(tracy_dir, "capture.log"), "wb")
    try:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, close_fds=True)
    finally:
        log.close()
    cap = Capture(proc.pid)

    def give_up(rc, msg):
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        print(f"[p5p] {msg}", flush=True)
        cap.stop(0.0, 30.0, lambda m: print(f"[p5p] {m}", flush=True))
        return rc

    try:
        time.sleep(0.5)
        why = cap.group_check() if cap.poll() is None else f"capture tool exited at once (rc {cap.rc}); see capture.log"
        if why is not None:
            return give_up(3, f"ERROR (rc 3, device not opened): {why}")
        argv_x = child_argv(args, tracy_dir, name, cap.pid, port)
        print(f"[p5p] capture tool pid {cap.pid} (port {port}); exec: {_tilde(' '.join(argv_x))}", flush=True)
        sys.stdout.flush()
        sys.stderr.flush()
        os.execve(sys.executable, argv_x, env)
    except KeyboardInterrupt:
        return give_up(130, "KeyboardInterrupt before the exec (device not opened): stopping the capture tool")
    except OSError as e:
        return give_up(3, f"ERROR (rc 3, device not opened): exec failed: {type(e).__name__}: {e}")
    return 3     # not reached (execve does not return)


# ============================================================================ board mode, stage 2: the tracy child

def _signpost_fn():
    """``tracy.signpost`` of the pinned tree (the tracy module the stock child already imported)."""
    tracy = sys.modules.get("tracy")
    fn = getattr(tracy, "signpost", None)
    if not callable(fn):
        raise RuntimeError("tracy.signpost unavailable: not running under python -m tracy")
    return fn


def child_main(args, argv) -> int:
    prog = Progress()
    out_path = gd._out_path(args)
    logs = os.environ.get("BOARD_LOGS")
    tracy_dir = os.path.join(os.path.abspath(logs), TRACY_SUBDIR) if logs else None
    report = _base_report(args, argv)
    report["exec_argv"] = [_tilde(a) for a in getattr(sys, "orig_argv", [])]
    hook = sys.getprofile()
    report["python_profile_hook"] = getattr(hook, "__name__", None if hook is None else repr(hook))
    report["phases_s"] = prog.phases
    expected = expected_child_env(tracy_dir, args.support_count, args.tracy_port) if tracy_dir else None
    report["profiler_env"] = {k: _tilde(os.environ.get(k)) for k in PROFILER_ENV}
    report["tracy"] = {"dir": _rel(tracy_dir), "port": args.tracy_port, "capture_pid": args.capture_pid,
                       "capture_log": _rel(os.path.join(tracy_dir, "capture.log")) if tracy_dir else None,
                       "tracy_file": _rel(os.path.join(tracy_dir, ".logs", TRACY_FILE)) if tracy_dir else None}
    try:
        with open(os.path.join(tracy_dir, "launch.json")) as f:
            report["tracy"]["launch"] = json.load(f)       # the launcher's capture command, parent env, exec template
    except (OSError, TypeError, ValueError) as e:
        report["tracy"]["launch"] = f"unreadable: {type(e).__name__}"
    cap = Capture(args.capture_pid)
    rc = 2
    ttnn = dev = port = model = None
    opened = False
    try:
        why = None if tracy_dir else "BOARD_LOGS unset"
        why = why or env_refusal(os.environ, child=True, expected=expected) or gd.check_guarded()
        if why is None:
            st = cap.poll()
            why = (f"capture pid {args.capture_pid}: {st}" if st is not None else
                   (None if cap.waitable else f"capture pid {args.capture_pid} is not a child of this process")
                   or cap.group_check())
        if why is None and "tracy" not in sys.modules:
            why = "not running under python -m tracy (module tracy not imported)"
        if why is None:
            apps, err = gd.gpu_compute_apps()
            report["host"]["gpu_compute_apps"] = apps
            if err is not None:
                why = f"cannot check the GPU (nvidia-smi): {err}"
            elif apps:
                why = f"GPU busy, compute apps: {apps} (no GPU job while the board runs)"
        if why is None and out_path is None:
            why = "no --out and BOARD_LOGS / BOARD_RUN_NAME unset"
        if why is None and _inside(tracy_dir, tracy_paths(os.environ)["metal_home"] or "/nonexistent"):
            why = "tracy folder inside TT_METAL_HOME"
        if why is None:
            gd._add_paths()
            try:
                impl, ckpt = host_refusals(args, report)
            except gd.Refusal as e:
                why = str(e)
        if why is not None:
            report["refused"] = why
            print(f"[p5p] refusing (rc 2, device not opened): {why}", flush=True)
            return 2
        if signal.getsignal(signal.SIGINT) == signal.SIG_IGN:
            signal.signal(signal.SIGINT, signal.default_int_handler)
            print("[p5p] SIGINT was ignored at start (inherited); default handler restored", flush=True)
        gd.allow_ptrace()
        import torch

        from models.demos.vggt_omega.reference import golden_io as gio
        from models.demos.vggt_omega.tt import omega_constants as K
        from models.demos.vggt_omega.tt import omega_host
        from models.demos.vggt_omega.tt import ttnn_vggt_omega as tvo

        torch.set_grad_enabled(False)
        order = K.resolve_order(None)
        with prog.phase("golden_load"):
            images = gio.load_case(KIND, args.S, "fp32", keys=("images",), mmap=False)["images"].float().contiguous()
        with prog.phase("model_load"):
            model = omega_host.load_model(ckpt)
        with prog.phase("host_tokens"):
            tokens = omega_host.backbone_input_tokens(model, images, order).contiguous()
        gd.write_json(out_path, report)

        rc = 3
        with prog.phase("import"):
            import ttnn
        ttnn.CONFIG.throw_exception_on_fallback = True
        signpost = _signpost_fn()
        held = []
        prev_int = signal.signal(signal.SIGINT, lambda signum, frame: held.append(signum))
        try:
            with prog.phase("open_device"):
                dev = ttnn.open_device(device_id=0, l1_small_size=e2e.EXPECTED_L1_SMALL,
                                       trace_region_size=e2e.EXPECTED_TRACE_REGION)
        finally:
            signal.signal(signal.SIGINT, prev_int)
        opened = True
        if held:
            raise KeyboardInterrupt
        g = dev.compute_with_storage_grid_size()
        report["device"] = {"arch": str(dev.arch()), "grid": [int(g.x), int(g.y)],
                            "l1_small_size": e2e.EXPECTED_L1_SMALL, "trace_region_size": e2e.EXPECTED_TRACE_REGION}
        gd.write_json(out_path, report)
        with prog.phase("upload_weights"):
            port = tvo.TtVggtOmega(model, dev, tvo.FusedConfig({}), parts=tvo.PARTS, stage1=impl)
        report["parts"] = list(tvo.PARTS)
        report["knobs"] = port.cfg.as_dict()
        gd.write_json(out_path, report)
        ctx = gd.Ctx(ttnn, dev, port, K, None, None, prog.log)
        ctx.signpost = signpost
        with prog.phase("forwards"):
            rc = run_forwards(ctx, args.S, tokens, images, forward_plan(args.plain, args.marked), report, out_path)
    except KeyboardInterrupt:
        rc = 130
        report["interrupted"] = True
        print("[p5p] KeyboardInterrupt (watchdog SIGINT): closing the device, then the capture tool", flush=True)
    except Exception as e:  # noqa: BLE001 -- recorded; the device is closed below
        rc = 3 if rc != 2 else 2
        report["error"] = f"{type(e).__name__}: {e}"[:4000]
        report["traceback"] = traceback.format_exc()[-4000:]
        print(f"[p5p] ERROR {report['error'][:800]}", flush=True)
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)   # the clean-up below must reach close_device and the capture
        cleanup = []
        if dev is not None:
            try:
                ttnn.synchronize_device(dev)
            except Exception as e:  # noqa: BLE001
                cleanup.append(f"synchronize_device: {type(e).__name__}: {e}")
        if port is not None:
            try:
                report["released"] = port.release()
            except Exception as e:  # noqa: BLE001
                cleanup.append(f"port.release: {type(e).__name__}: {e}")
        port = model = None
        gc.collect()
        if dev is not None:
            try:
                with prog.phase("close_device"):
                    ttnn.close_device(dev)     # MeshDevice close: ReadMeshDeviceProfilerResults + profiler dump
                prog.log("device closed")
            except Exception as e:  # noqa: BLE001
                cleanup.append(f"close_device: {type(e).__name__}: {e}")
            dev = None
        with prog.phase("capture_stop"):
            capture = cap.stop(args.flush_wait if opened else min(args.flush_wait, 1.0), args.capture_wait, prog.log)
        report["tracy"]["capture"] = capture
        tf = os.path.join(tracy_dir, ".logs", TRACY_FILE) if tracy_dir else None
        report["tracy"]["tracy_file_bytes"] = os.path.getsize(tf) if tf and os.path.isfile(tf) else None
        if capture["left_alive"]:
            cleanup.append(f"capture tool pid {cap.pid} still alive after SIGINT and SIGTERM")
        if cleanup:
            report["cleanup_errors"] = cleanup
            if rc in (0, 1):
                rc = 3
        if rc == 0 and (capture["rc"] != 0 or report["tracy"]["tracy_file_bytes"] is None):
            rc = 1
        report["end"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        report["exit_code"] = rc
        n_fwd = 1 + args.plain + args.marked
        report["all_ok"] = bool(rc == 0 and len(report["forwards"]) == n_fwd
                                and all(r["eager_ms"] is not None for r in report["forwards"])
                                and report["repeat_identical"] is not False)
        if out_path is not None:
            try:
                gd.write_json(out_path, report)
                prog.log(f"wrote {_tilde(out_path)}")
            except Exception as e:  # noqa: BLE001
                print(f"[p5p] could not write {_tilde(out_path)}: {type(e).__name__}: {e}", flush=True)
    for r in report["forwards"]:
        prog.log(f"summary forward {r['i']} {r['kind']}: eager_ms {r['eager_ms']} dispatch_ms {r['dispatch_ms']} "
                 f"identical_to_first_plain {r['identical_to_first_plain']}")
    prog.log(f"exit {rc}")
    return rc


# ============================================================================ --check and --post (no device)

def check_main(args) -> int:
    logs = os.path.abspath(args.check if os.path.isabs(args.check) else os.path.join(os.getcwd(), args.check))
    tracy_dir = os.path.join(logs, TRACY_SUBDIR)
    probs = tracy_prereqs(os.environ, tracy_dir)
    pre = [k for k in PROFILER_ENV + FOREIGN_ENV if k in os.environ]
    if pre:
        probs.append(f"{pre} set in this shell: the launcher refuses a preset profiler environment")
    paths = tracy_paths(os.environ)
    if not probs:   # the tracy package imports (common.py's mkdir is a no-op: the traces folder exists)
        p = subprocess.run([sys.executable, "-c", "import tracy, sys; sys.stdout.write(tracy.__file__)"],
                           env=dict(os.environ, TT_METAL_PROFILER_DIR=tracy_dir, PYTHONDONTWRITEBYTECODE="1"),
                           capture_output=True, text=True,
                           timeout=300, cwd=R)
        if p.returncode != 0 or os.path.realpath(p.stdout.strip()) != os.path.realpath(paths["package"]):
            probs.append(f"import tracy failed or resolved elsewhere: rc {p.returncode} {_tilde(p.stdout.strip())!r} "
                         f"{_tilde(p.stderr.strip()[-600:])}")
    gd._add_paths()
    try:
        host_refusals(args, {})
    except gd.Refusal as e:
        probs.append(f"driver refusal: {e}")
    port = free_port() or "<none free>"
    name = os.path.basename(logs.rstrip(os.sep)) or "RUN"
    env = parent_env(tracy_dir, args.support_count, port)
    print(f"tracy folder (created by the board run): {_tilde(tracy_dir)}")
    print(f"capture command: {_tilde(' '.join(capture_cmd(paths, tracy_dir, port)))}")
    print("environment set by the launcher before the exec (PARENT_ENV):")
    for k in PARENT_ENV:
        print(f"  {k}={_tilde(env[k])}")
    print("set by the child's tracy main (-r, --no-capture-tool): " + ", ".join(f"{k}=1" for k in CHILD_ENV))
    print(f"exec (BOARD_RUN_NAME stands for the run name, C for the capture pid; port picked at run time, now free: "
          f"{port}):")
    print("  " + _tilde(" ".join(child_argv(args, tracy_dir, "BOARD_RUN_NAME", "C", port))))
    print(f"support count {args.support_count} ({args.support_count_source}); plan "
          f"{[k for _, k in forward_plan(args.plain, args.marked)]}")
    for p in probs:
        print(f"PROBLEM: {p}")
    print("check: " + ("ok" if not probs else f"{len(probs)} problem(s)"))
    return 0 if not probs else 2


def _scan_drops(files) -> dict:
    out = {}
    for f in files:
        hits = {m: 0 for m in DROP_MARKS}
        try:
            with open(f, errors="replace") as fh:
                for line in fh:
                    for m in DROP_MARKS:
                        if m in line:
                            hits[m] += 1
        except OSError as e:
            hits = {"error": f"{type(e).__name__}: {e}"}
        out[_rel(f)] = hits
    return out


def post_main(args) -> int:
    run = args.post if os.path.isabs(args.post) else os.path.join(os.getcwd(), args.post)
    run = os.path.abspath(run)
    tdir = os.path.join(run, TRACY_SUBDIR)
    probs = tracy_prereqs(os.environ, tdir, fresh=False)
    tf = os.path.join(tdir, ".logs", TRACY_FILE)
    if not os.path.isfile(tf):
        probs.append(f"{_rel(tf)} missing")
    if probs:
        for p in probs:
            print(f"PROBLEM: {p}")
        return 2
    cmd = [sys.executable, "-m", "tracy", "--process-logs-only", "-o", tdir]
    env = {k: v for k, v in os.environ.items() if k not in PROFILER_ENV + FOREIGN_ENV}
    env["TT_METAL_PROFILER_DIR"] = tdir
    env["PYTHONDONTWRITEBYTECODE"] = "1"       # no .pyc written into TT_METAL_HOME/tools/tracy
    log_path = os.path.join(tdir, "post_process.log")
    t0 = time.time()
    print(f"post-processing {_rel(tdir)} (log {_rel(log_path)}): {_tilde(' '.join(cmd))}", flush=True)
    with open(log_path, "w") as log:
        rc = subprocess.run(cmd, cwd=tdir, env=env, stdin=subprocess.DEVNULL, stdout=log,
                            stderr=subprocess.STDOUT).returncode
    peak_kib = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    csvs = [p for p in glob.glob(os.path.join(tdir, "reports", "*", "ops_perf_results*.csv"))
            if os.path.getmtime(p) >= t0 - 1]
    csv_path = max(csvs, key=os.path.getmtime) if csvs else None
    rows = signposts = 0
    fwd_marks = []
    if csv_path:
        import csv

        with open(csv_path, newline="") as f:
            for row in csv.DictReader(f):
                rows += 1
                if row.get("OP TYPE") == "signpost":
                    signposts += 1
                    name = (row.get("OP CODE") or "").strip().strip("`")
                    if name.startswith("P5_FWD_"):
                        fwd_marks.append(name)
    logs = sorted(glob.glob(os.path.join(run, "*.log"))) + [log_path]
    drops = _scan_drops(logs)
    dropped = any(isinstance(v, dict) and any(n for k, n in v.items() if k in DROP_MARKS) for v in drops.values())
    print(f"post-processing rc {rc}, peak RSS of the post-processing children {peak_kib / 1024:.0f} MiB")
    print(f"csv: {_rel(csv_path)}")
    print(f"rows: {rows}  signpost rows: {signposts}")
    print(f"forward signposts in order: {fwd_marks}")
    print(f"last forward signpost: {fwd_marks[-1] if fwd_marks else None}")
    for f, hits in drops.items():
        print(f"log {f}: {hits}")
    print(f"markers dropped / buffers full: {dropped}")
    ok = rc == 0 and csv_path is not None and not dropped
    print("post: " + ("ok" if ok else "FAILED"))
    return 0 if ok else 1


# ============================================================================ main

def main(argv=None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.post is not None:
        return post_main(args)
    if args.check is not None:
        return check_main(args)
    if args.child:
        return child_main(args, argv)
    return launch(args, argv)


if __name__ == "__main__":
    sys.exit(main())
