"""P-2 (items 1-2) / P-3 golden-injection device driver for the VGGT-Omega port on the p150a.

Start it ONLY through the watchdog (board lock, ``tt-smi -s`` check, separate session, SIGINT/SIGTERM
only); run any other way it refuses before ``import ttnn``:

    port/device/board_run.sh <name> <limit_s> --wait 30 --logs port/results/P-2_device --owner agent-P23 -- \\
      port/device/golden_driver.py --stage {smoke,backbone,aggregator,camera,dense,block}
         [--kind synthetic,real] [--S 1,2,3,4] [--keep-going]
         [--tap-all --hook-tag TAG]                                  # backbone/aggregator/camera/dense
         [--block-kind {backbone,frame,inter,camera}[,..] --index all|i[,j..] --hook-tag TAG]  # block
         [--out PATH]                                                # default $BOARD_LOGS/$BOARD_RUN_NAME.json

Design: the P-2/P-3 tooling design (sections 2-3, 6), with the coordinator's amendments: the stage-1
implementation is always ``placeholder_stage1`` (자리 구현 기준; every JSON carries
``"stage1": "placeholder (자리 구현 기준)"``), the mandatory line is judged by the float64 ``pcc64`` >= 0.99
alone (user decision 2, 2026-12-06, ``port/LOG.md`` 22:27: the float32 ``metrics.pcc`` reads high by up to
~1.5e-3 on large tensors, 15 % of the 1e-2 margin; ``port/results/P-2_tools_verify.md`` item 3).  The
float32 ``pcc`` is still recorded (``mandatory_ok_pcc32``, informational); when the two fall on different
sides of 0.99 ``mandatory_note`` says so, never a failure.  The target line
(``golden/targets.json["min_over_cases_pcc64"]``) is compared with ``pcc64`` and recorded, never a check.
Nothing here captures a trace.

Per case (kind, S), golden inputs in port order (``omega_tables.to_port_order``), fp32 TILE uploads:
  run 0      warm   ``port.run_stage(...)`` (the reviewed entry point); its outputs are the PCC source
  runs 1-3   timed  input on the device before t0; sync, t0, call, t_ret, sync, t1; min = ``eager_ms``
  runs 4-6   instr  as timed, with ``StageClock`` wrappers (per-kind breakdown, synchronised)
  run 7      tap    ``TapRecorder``: read-only taps + DRAM sampling after every top-level wrapped call
Every later run's raw output must be bit-identical to run 0 (``repeat_identical``); camera/dense
persistent inputs must survive (``input_intact``).  Checks (any false -> case ``fail``, its reasons in
``fail_reasons``): shape, finite, ``pcc64 >= 0.99`` per checked output,
``repeat_identical``, ``input_intact``.  Taps and target lines are recorded only.  The JSON (schema
``p23-device/1``) is rewritten atomically after every case.

Device ops issued by the driver itself: uploads (``port._f32`` = ``ttnn.from_torch``),
``ttnn.synchronize_device``, ``ttnn.to_torch``, ``ttnn.deallocate``, ``ttnn.get_memory_view`` (and the
smoke stage's two ``ttnn.add``).  Everything else is the port's own code, unchanged.

Exit codes: 0 every case passed; 1 a check failed (remaining cases skipped unless --keep-going);
2 refused before ``import ttnn`` (environment, lock guard, GPU busy, golden/hook files, bad args);
3 exception after ``import ttnn`` (case ``error`` + traceback; no further case; the device is closed in
``finally``); 130 KeyboardInterrupt (the watchdog's SIGINT; ``interrupted: true``).
"""
from __future__ import annotations

import argparse
import contextlib
import ctypes
import gc
import json
import math
import os
import signal
import statistics
import subprocess
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.abspath(os.path.join(HERE, "..", ".."))
LOCK = os.path.join(R, "port", "BOARD.lock")

SCHEMA = "p23-device/1"
STAGE1_LABEL = "placeholder (자리 구현 기준)"
STAGES = ("smoke", "backbone", "aggregator", "camera", "dense", "block")
KINDS = ("synthetic", "real")
S_ALL = (1, 2, 3, 4)
BLOCK_KINDS = ("backbone", "frame", "inter", "camera")
CAMERA_TRUNK_DEPTH = 4            # upstream CameraHead.trunk (checked against the model after it is loaded)
MANDATORY_PCC = 0.99              # 필수선 (CONTEX section 5), judged by the float64 pcc64 only (user decision 2026-12-06)
MANDATORY_BELOW = "mandatory line: float64 PCC below 0.99"
MANDATORY_SPLIT_NOTE = ("float32 and float64 PCC fall on different sides of 0.99 "
                        "(informational: the float64 pcc64 judges the mandatory line)")
DIVERGE_PCC = 0.999               # first-divergence thresholds (design section 6; inferred)
DIVERGE_FACTOR = 10.0
DIVERGE_FLOOR = 1e-12             # c_{p-1} floor for the "> 10x" jump rule (bit-exact predecessors)
LOADAVG_MAX = 4.0                 # timing_valid threshold (inferred; 24 cores)
MV4 = ("DRAM", "L1", "L1_SMALL", "TRACE")
REFUSED_ENV = ("VGGT_TRACE_REGION_MB", "VGGT_L1_SMALL_KB", "TT_METAL_DEVICE_PROFILER", "TT_METAL_WATCHER",
               "TT_METAL_SLOW_DISPATCH_MODE", "BOARD_TT_SMI", "BOARD_LOCK_FILE")
TARGET_SCOPE = "stage-isolated (golden-injected); CONTEX §5 judges end-to-end at P-4"
PARTS_ORDER = ("backbone", "aggregator", "camera", "dense")
PARTS_OF = {"backbone": ("backbone",), "aggregator": ("aggregator",), "camera": ("camera",), "dense": ("dense",)}
BLOCK_PART = {"backbone": "backbone", "frame": "aggregator", "inter": "aggregator", "camera": "camera"}
BLOCK_ATTR = {"backbone": ("dino_blocks", "rope_bb"), "frame": ("frame_blocks", "rope_agg"),
              "inter": ("inter_blocks", None), "camera": ("cam_blocks", None)}
BLOCK_MODULE = {"backbone": "aggregator.patch_embed.blocks.{i}", "frame": "aggregator.frame_blocks.{i}",
                "inter": "aggregator.inter_frame_blocks.{i}", "camera": "camera_head.trunk.{i}"}
DENSE_CHAIN = ("layer1_rn", "layer2_rn", "layer3_rn", "layer4_rn",
               "refinenet4", "refinenet3", "refinenet2", "refinenet1", "dense_fused")   # execution order
ENV_PREFIXES = ("TT_", "TTNN_", "OMEGA_", "BOARD_")


class Refusal(Exception):
    """A reason not to open the device (rc 2, raised before ``import ttnn``)."""


# ============================================================================ arguments and refusals

def _csv(text):
    return [t.strip() for t in str(text).split(",") if t.strip()]


def parse_args(argv):
    ap = argparse.ArgumentParser(
        prog="golden_driver.py",
        description="P-2/P-3 golden-injection device driver. Start it through port/device/board_run.sh.")
    ap.add_argument("--stage", required=True, choices=STAGES)
    ap.add_argument("--kind", default="synthetic,real", help="comma-separated golden kinds (synthetic, real)")
    ap.add_argument("--S", default="1,2,3,4", help="comma-separated frame counts (subset of 1,2,3,4; run ascending)")
    ap.add_argument("--keep-going", action="store_true", help="run the remaining cases after a failed check")
    ap.add_argument("--tap-all", action="store_true",
                    help="tap run: compare every block output with hook dumps (needs --hook-tag)")
    ap.add_argument("--hook-tag", default=None, help="golden/hooks/<tag> (models/demos/vggt_omega/reference/hook_dump.py)")
    ap.add_argument("--block-kind", default=None, help="block stage: backbone, frame, inter, camera (comma-separated)")
    ap.add_argument("--index", default=None, help="block stage: all | i[,j..]")
    ap.add_argument("--out", default=None, help="JSON path (default $BOARD_LOGS/$BOARD_RUN_NAME.json)")
    args = ap.parse_args(argv)

    args.kinds = _csv(args.kind)
    if not args.kinds or any(k not in KINDS for k in args.kinds) or len(set(args.kinds)) != len(args.kinds):
        ap.error(f"--kind {args.kind!r}: expected distinct values from {KINDS}")
    try:
        S_list = [int(s) for s in _csv(args.S)]
    except ValueError:
        ap.error(f"--S {args.S!r}: expected comma-separated integers")
    if not S_list or any(s not in S_ALL for s in S_list) or len(set(S_list)) != len(S_list):
        ap.error(f"--S {args.S!r}: expected distinct values from {S_ALL}")
    args.S_list = sorted(S_list)              # hang-risk order: S ascending, S=4 last
    args.block_kinds, args.indices = [], None
    if args.stage == "block":
        args.block_kinds = _csv(args.block_kind or "")
        if not args.block_kinds or any(k not in BLOCK_KINDS for k in args.block_kinds) \
                or len(set(args.block_kinds)) != len(args.block_kinds):
            ap.error(f"--stage block needs --block-kind with distinct values from {BLOCK_KINDS}")
        if args.index is None or args.hook_tag is None:
            ap.error("--stage block needs --index all|i[,j..] and --hook-tag")
        if len(args.kinds) != 1 or len(args.S_list) != 1:
            ap.error("--stage block runs one --kind and one --S")
        if args.tap_all:
            ap.error("--tap-all is for backbone/aggregator/camera/dense")
        if args.index.strip() != "all":
            try:
                args.indices = sorted({int(i) for i in _csv(args.index)})
            except ValueError:
                ap.error(f"--index {args.index!r}: expected all or comma-separated integers")
            if not args.indices:
                ap.error("--index is empty")
    elif args.block_kind is not None or args.index is not None:
        ap.error("--block-kind / --index are for --stage block")
    if args.tap_all and (args.stage not in ("backbone", "aggregator", "camera", "dense") or args.hook_tag is None):
        ap.error("--tap-all needs --stage backbone|aggregator|camera|dense and --hook-tag")
    if args.hook_tag is not None and not (args.tap_all or args.stage == "block"):
        ap.error("--hook-tag is used only with --tap-all or --stage block")
    args.hook_root = None      # hooks root override for the host tests only (no CLI option)
    return args


def refuse_reason(environ):
    """Environment that must not reach a board run (design 2.2 step 1), or None."""
    fused = sorted(k for k in environ if k.startswith("VGGT_FUSED_"))
    if fused:
        return f"VGGT_FUSED_* set ({fused}): the driver runs the default knobs only (FusedConfig({{}}))"
    bad = [k for k in REFUSED_ENV if environ.get(k)]
    if bad:
        return (f"{bad} set: the driver pins the device sizes, runs without profiler/watcher/slow dispatch, "
                "and never runs under board_run.sh's test-only overrides")
    return None


def check_guarded(lock_path=None):
    """Refuse unless started by board_run.sh: BOARD_LOCK_PID = our parent and the lock held by it, no STALLED /
    ORPHANED mark."""
    lock_path = LOCK if lock_path is None else lock_path
    pid = os.environ.get("BOARD_LOCK_PID", "")
    if not pid:
        return "not started by port/device/board_run.sh (BOARD_LOCK_PID unset): no board lock / tt-smi check / watchdog"
    if not pid.isdigit():
        return f"BOARD_LOCK_PID={pid!r} is not a pid"
    try:
        with open(lock_path) as f:
            text = f.read()
    except OSError:
        return f"{lock_path} missing although BOARD_LOCK_PID={pid}"
    if f"pid={pid} " not in text:
        return f"{lock_path} is not held by pid {pid}:\n{text}"
    for mark in ("STALLED", "ORPHANED"):
        if mark in text:
            return f"{lock_path} carries a {mark} mark:\n{text}"
    if os.getppid() != int(pid):
        return f"parent pid {os.getppid()} != BOARD_LOCK_PID {pid}: not the program board_run.sh started"
    return None


def gpu_compute_apps():
    """(list of 'pid, name' lines, error or None) from nvidia-smi."""
    try:
        p = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,process_name", "--format=csv,noheader"],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        return [], f"{type(e).__name__}: {e}"
    if p.returncode != 0:
        return [], f"nvidia-smi rc={p.returncode}: {p.stderr.strip()[:300]}"
    return [ln.strip() for ln in p.stdout.splitlines() if ln.strip()], None


def allow_ptrace() -> None:
    """Copy of port/stage1/harness.py allow_ptrace: prctl(PR_SET_PTRACER, PR_SET_PTRACER_ANY), so the
    watchdog can attach gdb to this process with kernel.yama.ptrace_scope = 1 (no sudo)."""
    libc = ctypes.CDLL(None, use_errno=True)
    libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
    PR_SET_PTRACER = 0x59616D61
    PR_SET_PTRACER_ANY = ctypes.c_ulong(-1).value
    r = libc.prctl(PR_SET_PTRACER, PR_SET_PTRACER_ANY, 0, 0, 0)
    print(f"[p23] pid {os.getpid()} prctl(PR_SET_PTRACER_ANY) -> {r}", flush=True)


def _add_paths() -> None:
    upstream = os.environ.get("OMEGA_UPSTREAM") or os.path.join(R, "vggt-omega")
    for p in (upstream, R):
        if p not in sys.path:
            sys.path.insert(0, p)


# ============================================================================ small helpers

class Progress:
    """``[p23 +<elapsed_s>] ...`` lines on stdout (the watchdog log); ``phase`` records ``phases_s``."""

    def __init__(self):
        self.t0 = time.perf_counter()
        self.phases = {}

    def log(self, msg: str) -> None:
        print(f"[p23 +{time.perf_counter() - self.t0:.1f}] {msg}", flush=True)

    @contextlib.contextmanager
    def phase(self, name: str):
        self.log(f"phase {name} begin")
        t = time.perf_counter()
        try:
            yield
        finally:
            dt = time.perf_counter() - t
            self.phases[name] = round(dt, 3)
            self.log(f"phase {name} end {dt:.2f}")


def write_json(path, report) -> None:
    """Atomic: tmp file + fsync + os.replace."""
    tmp = f"{path}.tmp"
    with open(tmp, "w") as f:
        json.dump(report, f, indent=1, default=str)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def memory_view(ttnn, dev, types=("DRAM",)) -> dict:
    """``ttnn.get_memory_view`` per buffer type (never reads ``block_table``); errors recorded, never raised."""
    out = {}
    for t in types:
        try:
            mv = ttnn.get_memory_view(dev, getattr(ttnn.BufferType, t))
            out[t] = {"num_banks": int(mv.num_banks), "total_bytes_per_bank": int(mv.total_bytes_per_bank),
                      "allocated_bytes_per_bank": int(mv.total_bytes_allocated_per_bank),
                      "free_bytes_per_bank": int(mv.total_bytes_free_per_bank),
                      "largest_free_block_bytes_per_bank": int(mv.largest_contiguous_bytes_free_per_bank)}
        except Exception as e:  # noqa: BLE001 -- memory numbers are records, never a reason to stop
            out[t] = {"error": f"{type(e).__name__}: {e}"[:500]}
    return out


def _alloc(mv):
    return mv.get("allocated_bytes_per_bank") if isinstance(mv, dict) else None


def compare(name, got, ref, *, target_key=None, rows=None, targets=None, metrics=None) -> dict:
    """pcc (float32), pcc64, max_abs_diff, max_abs_ref, rel, finite, shape; target line (float64) only for
    ``target_key``.  ``rows`` selects rows on dim -2 of both tensors.

    Mandatory line (0.99, user decision 2026-12-06): ``mandatory_ok`` = shape ok, finite and pcc64 >= 0.99
    (float64 only; the float32 ``pcc`` reads high by up to ~1.5e-3 on large tensors,
    ``port/results/P-2_tools_verify.md`` item 3).  ``mandatory_ok_pcc32`` = pcc >= 0.99 (informational) and
    ``mandatory_ok_pcc64`` are both recorded; ``mandatory_note`` = ``MANDATORY_SPLIT_NOTE`` when they differ
    (never a failure by itself), else None.  ``mandatory_reason`` names a miss."""
    import torch

    if metrics is None:
        from models.demos.vggt_omega import metrics
    if rows is not None:
        got, ref = got[..., rows.start:rows.stop, :], ref[..., rows.start:rows.stop, :]
    got, ref = got.float(), ref.float()
    shape_ok = tuple(got.shape) == tuple(ref.shape)
    d = {"shape": list(got.shape), "ref_shape": list(ref.shape), "shape_ok": shape_ok,
         "finite": bool(torch.isfinite(got).all()), "pcc": None, "pcc64": None,
         "max_abs_diff": None, "max_abs_ref": None, "rel": None}
    if shape_ok and got.numel():
        g, r = got.double(), ref.double()
        mad, mar = float((g - r).abs().max()), float(r.abs().max())
        d.update(pcc=float(metrics.pcc(got, ref)), pcc64=float(metrics.pcc64(got, ref)), max_abs_diff=mad,
                 max_abs_ref=mar, rel=(mad / mar) if mar > 0 else (0.0 if mad == 0 else math.inf))
    ok32 = bool(d["pcc"] is not None and d["pcc"] >= MANDATORY_PCC)       # nan -> False; recorded only
    ok64 = bool(d["pcc64"] is not None and d["pcc64"] >= MANDATORY_PCC)   # judges the mandatory line
    d["mandatory_ok_pcc32"], d["mandatory_ok_pcc64"] = ok32, ok64
    d["mandatory_ok"] = bool(shape_ok and d["finite"] and ok64)
    d["mandatory_note"] = MANDATORY_SPLIT_NOTE if ok32 != ok64 else None
    if d["mandatory_ok"]:
        d["mandatory_reason"] = None
    elif not shape_ok:
        d["mandatory_reason"] = "shape mismatch"
    elif not d["finite"]:
        d["mandatory_reason"] = "non-finite output"
    else:
        d["mandatory_reason"] = MANDATORY_BELOW
    if target_key is not None:
        tgt = None if targets is None else targets.get(target_key)
        d["target_pcc64"] = tgt
        d["target_ok"] = None if (tgt is None or d["pcc64"] is None) else bool(d["pcc64"] >= tgt)
        d["target_scope"] = TARGET_SCOPE
    return d


def _same(a, b) -> bool:
    """Bit equality of two raw-output dicts (tensors or lists of tensors)."""
    import torch

    if set(a) != set(b):
        return False
    for k in a:
        x, y = a[k], b[k]
        if isinstance(x, list):
            if not isinstance(y, list) or len(x) != len(y) or not all(torch.equal(u, v) for u, v in zip(x, y)):
                return False
        elif not torch.equal(x, y):
            return False
    return True


def _arg(args, kw, i, name):
    return args[i] if len(args) > i else kw.get(name)


# ============================================================================ host-side inputs

class CaseData:
    """Host tensors of one case: inputs and references in port order, tap references, block rows."""

    def __init__(self, kind, S, golden, order):
        self.kind, self.S, self.golden, self.order = kind, S, golden, order
        self.inputs = {}       # device-input name -> host fp32
        self.refs = {}         # golden key -> host fp32 reference
        self.tap_refs = {}     # tap name -> {"position", "frame", "ref"}
        self.blocks = []       # block stage: {"block_kind", "index", "module", "position", "x", "y_ref", "hook"}
        self.sanity = None     # hook-dump vs golden check (block stage, --tap-all)


def _hook_file(args, kind, S, module):
    if getattr(args, "hook_root", None) is None:
        from models.demos.vggt_omega.reference.hook_dump import hook_path

        return hook_path(args.hook_tag, kind, S, "fp32", module)
    return os.path.join(args.hook_root, args.hook_tag, f"{kind}_S{S}_fp32", f"{module}.pt")


def _load_hook(args, kind, S, module, *, need_args=False):
    """(calls[0], path) of one hook dump; Refusal when missing or ambiguous."""
    import torch

    path = _hook_file(args, kind, S, module)
    if not os.path.isfile(path):
        raise Refusal(f"hook dump missing: {path} (hook_dump --kind {kind} --S {S} --precision fp32 "
                      f"--module {module} --which both --tag {args.hook_tag})")
    calls = torch.load(path, map_location="cpu", weights_only=True)["calls"]
    if len(calls) != 1:
        raise Refusal(f"{path}: {len(calls)} recorded calls, expected exactly 1")
    c = calls[0]
    if not isinstance(c.get("out"), torch.Tensor) or (need_args and not (
            isinstance(c.get("args"), (list, tuple)) and c["args"] and isinstance(c["args"][0], torch.Tensor))):
        raise Refusal(f"{path}: needs {'args[0] and ' if need_args else ''}a tensor 'out' (dump with --which both)")
    return c, path


def _hook_sanity(args, kind, S, K, needs, gio):
    """Hook ``blocks.0`` / ``frame_blocks.0`` inputs must equal the golden's exactly (design 2.7)."""
    out = {}
    pairs = []
    if "backbone" in needs:
        pairs.append(("aggregator.patch_embed.blocks.0", "bb_tokens_in"))
    if "aggregator" in needs:
        pairs.append(("aggregator.frame_blocks.0", "agg_tokens_in"))
    for module, key in pairs:
        c, path = _load_hook(args, kind, S, module, need_args=True)
        g = gio.load_case(kind, S, "fp32", keys=(key,), mmap=False)[key].float()
        x = c["args"][0].float()
        if tuple(x.shape) != tuple(g.shape) or not bool((x - g).abs().max() == 0):
            d = float((x - g).abs().max()) if tuple(x.shape) == tuple(g.shape) else f"shape {tuple(x.shape)} != {tuple(g.shape)}"
            raise Refusal(f"{path} input differs from golden {key} (max|d| {d}): the hook dump is not the golden's forward")
        out[module] = {"vs": key, "max_abs_diff": 0.0}
    for k in needs:
        if k in ("camera", "dense"):
            out[k] = "no golden counterpart for the first hooked input (not checked)"
    return out


def _block_to_port(bk, i, t, S, K, tables, order, what):
    """Hook tensor of block kind ``bk`` (upstream order) -> the layout ``port._block`` sees (design 2.7)."""
    t = t.float()
    C = K.EMBED_DIM
    if bk == "backbone":
        want = (S, K.BB_TOKENS, C)
    elif bk == "frame":
        want = (S, K.AGG_TOKENS, C)
    elif bk == "inter" and i not in K.REGISTER_BLOCKS:
        want = (1, S * K.AGG_TOKENS, C)
    elif bk == "inter":
        want = (1, S * K.AGG_N_SPECIAL, C)
    else:
        want = (1, S * K.AGG_N_SPECIAL, K.CAM_DIM)
    if tuple(t.shape) != want:
        raise Refusal(f"hook {BLOCK_MODULE[bk].format(i=i)} {what}: shape {tuple(t.shape)}, expected {want}")
    if bk == "backbone":
        return tables.to_port_order(t, K.BB_N_SPECIAL, order).contiguous()
    if bk == "frame":
        return tables.to_port_order(t, K.AGG_N_SPECIAL, order).contiguous()
    if bk == "inter" and i not in K.REGISTER_BLOCKS:
        f = tables.to_port_order(t.reshape(S, K.AGG_TOKENS, C), K.AGG_N_SPECIAL, order)
        return f.reshape(1, S * K.AGG_TOKENS, C).contiguous()
    return t.contiguous()


def _position(bk, i):
    """Execution-order position: backbone / camera i; aggregator frame i -> 2i, inter i -> 2i+1."""
    if bk == "frame":
        return 2 * i
    if bk == "inter":
        return 2 * i + 1
    return i


def _nchw_frame(t, s):
    """Hook (S, C, H, W) output -> frame s as the port's flat (1, 1, H*W, C)."""
    x = t[s].float().permute(1, 2, 0)
    return x.reshape(1, 1, x.shape[0] * x.shape[1], x.shape[2]).contiguous()


def load_case_inputs(stage, kind, S, K, tables, args) -> CaseData:
    """Host tensors (port order) for one case; Refusal when a golden / hook file is missing or inconsistent."""
    from models.demos.vggt_omega.reference import golden_io as gio

    path = gio.case_path(kind, S, "fp32")
    if not os.path.isfile(path):
        raise Refusal(f"golden case missing: {path}")
    order = K.resolve_order(None)
    data = CaseData(kind, S, path, order)
    caches = [f"cache_{i:02d}" for i in K.CACHE_LAYERS]

    def bb(t):
        return tables.to_port_order(t.float(), K.BB_N_SPECIAL, order).contiguous()

    def agg(t):
        return tables.to_port_order(t.float(), K.AGG_N_SPECIAL, order).contiguous()

    def tap(name, position, ref, frame=None):
        data.tap_refs[name] = {"position": position, "frame": frame, "ref": ref}

    if stage == "block":
        needs = sorted({BLOCK_PART[b] for b in args.block_kinds}, key=PARTS_ORDER.index)
        data.sanity = _hook_sanity(args, kind, S, K, needs, gio)
        for bk in args.block_kinds:
            n = CAMERA_TRUNK_DEPTH if bk == "camera" else K.DEPTH
            idx = list(range(n)) if args.indices is None else args.indices
            bad = [i for i in idx if not 0 <= i < n]
            if bad:
                raise Refusal(f"--index {bad} out of range for block kind {bk} (0..{n - 1})")
            for i in idx:
                module = BLOCK_MODULE[bk].format(i=i)
                c, hp = _load_hook(args, kind, S, module, need_args=True)
                data.blocks.append({
                    "block_kind": bk, "index": i, "module": module, "position": _position(bk, i), "hook": hp,
                    "x": _block_to_port(bk, i, c["args"][0], S, K, tables, order, "input"),
                    "y_ref": _block_to_port(bk, i, c["out"], S, K, tables, order, "output")})
        return data

    if stage == "backbone":
        g = gio.load_case(kind, S, "fp32", keys=("bb_tokens_in", "bb_out_norm", "bb_out_prenorm"), mmap=False)
        data.inputs["bb_tokens"] = bb(g["bb_tokens_in"])
        data.refs["bb_out_norm"] = bb(g["bb_out_norm"])
        tap("bb_out_prenorm", None, bb(g["bb_out_prenorm"]))
    elif stage == "aggregator":
        g = gio.load_case(kind, S, "fp32", keys=("agg_tokens_in", "reg2_stage_out", "camera_and_register_tokens", *caches),
                          mmap=False)
        data.inputs["agg_tokens"] = agg(g["agg_tokens_in"])
        for k in caches:
            data.refs[k] = agg(g[k])
        data.refs["camera_and_register_tokens"] = g["camera_and_register_tokens"].float().contiguous()
        tap("reg2_stage_out", None, agg(g["reg2_stage_out"]))
    elif stage == "camera":
        g = gio.load_case(kind, S, "fp32", keys=("cache_23", "camera_and_register_tokens", "pose_enc"), mmap=False)
        c = g["cache_23"][:, :K.AGG_N_SPECIAL].float().contiguous()       # upstream [special | patch]: no reorder
        cart = g["camera_and_register_tokens"].float().reshape(S, K.AGG_N_SPECIAL, -1)
        if not torch_equal(c, cart):
            raise Refusal(f"{path}: cache_23[:, :{K.AGG_N_SPECIAL}] != camera_and_register_tokens (golden inconsistent)")
        data.inputs["cam_special"] = c
        data.refs["pose_enc"] = g["pose_enc"].float().contiguous()
    elif stage == "dense":
        g = gio.load_case(kind, S, "fp32", keys=(*caches, "depth", "depth_conf", "dense_fused"), mmap=False)
        for k in caches:
            data.inputs[k] = agg(g[k])
        data.refs["depth"] = g["depth"].float().contiguous()
        data.refs["depth_conf"] = g["depth_conf"].float().contiguous()
        for s in range(S):
            tap(f"dense_fused.f{s}", DENSE_CHAIN.index("dense_fused"), _nchw_frame(g["dense_fused"], s), s)
    else:
        raise ValueError(f"no case inputs for stage {stage!r}")

    if args.tap_all:
        if stage in ("backbone", "aggregator"):
            data.sanity = _hook_sanity(args, kind, S, K, [stage], gio)
        else:
            data.sanity = {stage: "no golden counterpart for the first hooked input (not checked)"}
        if stage == "backbone":
            for i in range(K.DEPTH):
                c, _ = _load_hook(args, kind, S, BLOCK_MODULE["backbone"].format(i=i))
                tap(f"backbone.{i}", i, _block_to_port("backbone", i, c["out"], S, K, tables, order, "output"))
        elif stage == "aggregator":
            for i in range(K.DEPTH):
                c, _ = _load_hook(args, kind, S, BLOCK_MODULE["frame"].format(i=i))
                tap(f"frame.{i}", 2 * i, _block_to_port("frame", i, c["out"], S, K, tables, order, "output"))
                if i in K.REGISTER_BLOCKS:      # the register stage's output = input of frame block i+1
                    c, _ = _load_hook(args, kind, S, BLOCK_MODULE["frame"].format(i=i + 1), need_args=True)
                    tap(f"register.{i}", 2 * i + 1,
                        _block_to_port("frame", i + 1, c["args"][0], S, K, tables, order, "input"))
                else:
                    c, _ = _load_hook(args, kind, S, BLOCK_MODULE["inter"].format(i=i))
                    tap(f"inter.{i}", 2 * i + 1, _block_to_port("inter", i, c["out"], S, K, tables, order, "output"))
        elif stage == "camera":
            for i in range(CAMERA_TRUNK_DEPTH):
                c, _ = _load_hook(args, kind, S, BLOCK_MODULE["camera"].format(i=i))
                tap(f"camera.trunk.{i}", i, _block_to_port("camera", i, c["out"], S, K, tables, order, "output"))
        else:
            for name in DENSE_CHAIN[:-1]:
                c, hp = _load_hook(args, kind, S, f"dense_head.scratch.{name}")
                if c["out"].dim() != 4 or c["out"].shape[0] != S:
                    raise Refusal(f"{hp}: output {tuple(c['out'].shape)} is not (S={S}, C, H, W)")
                for s in range(S):
                    tap(f"{name}.f{s}", DENSE_CHAIN.index(name), _nchw_frame(c["out"], s), s)
    return data


def torch_equal(a, b) -> bool:
    import torch

    return tuple(a.shape) == tuple(b.shape) and bool(torch.equal(a, b))


# ============================================================================ wrappers (instr / tap runs)

class _Shadow:
    """Instance attributes shadowing methods of one port (and an optional ``port.ttnn`` swap); ``remove()``
    restores the class methods and the module.  Always paired with try/finally."""

    def __init__(self, port):
        self.port = port
        self.names = []
        self.saved_ttnn = None

    def set(self, name, fn):
        if name in vars(self.port):
            raise RuntimeError(f"port.{name} is already shadowed (a wrapper was not removed)")
        setattr(self.port, name, fn)
        self.names.append(name)

    def swap_ttnn(self, proxy):
        self.saved_ttnn = self.port.ttnn
        self.port.ttnn = proxy

    def remove(self):
        while self.names:
            vars(self.port).pop(self.names.pop(), None)
        if self.saved_ttnn is not None:
            self.port.ttnn, self.saved_ttnn = self.saved_ttnn, None


class StageClock:
    """Per-kind breakdown of one instrumented run (design 2.4): every TOP-LEVEL call of the wrapped methods
    is synchronised before and after; nested calls (e.g. ``placeholder_stage1.register_stage`` calling
    ``port._block``) pass straight through.  Wrapped / reported per stage:
      backbone   _block, _ln32                -> blocks, final_ln (+ glue)
      aggregator _block (by id: frame/global), _register_stage -> frame, global, register (+ glue)
      camera     _block                       -> trunk (+ rest)
      dense      _dense_head                  -> per_frame_ms[s] (+ slices)"""

    WRAPPED = {"backbone": ("_block", "_ln32"), "aggregator": ("_block", "_register_stage"),
               "camera": ("_block",), "dense": ("_dense_head",)}

    def __init__(self, ttnn, dev):
        self.ttnn, self.dev = ttnn, dev
        self.stage = None
        self.acc = {}
        self.frames = []
        self.depth = 0
        self._shadow = None

    def install(self, port, stage) -> None:
        self.stage, self.acc, self.frames, self.depth = stage, {}, [], 0
        frame_ids = {id(p) for p in getattr(port, "frame_blocks", ())}
        inter_ids = {id(p) for p in getattr(port, "inter_blocks", ())}

        def kind_of(name, args, kw):
            if stage == "backbone":
                return "blocks" if name == "_block" else "final_ln"
            if stage == "aggregator":
                if name == "_register_stage":
                    return "register"
                p = _arg(args, kw, 1, "p")
                return "frame" if id(p) in frame_ids else ("global" if id(p) in inter_ids else "other_block")
            return "trunk"

        self._shadow = _Shadow(port)
        try:
            for name in self.WRAPPED[stage]:
                self._shadow.set(name, self._wrap(getattr(port, name), name, kind_of))
        except BaseException:
            self.remove()
            raise

    def _wrap(self, orig, name, kind_of):
        def wrapper(*args, **kw):
            if self.depth:
                return orig(*args, **kw)
            self.depth += 1
            try:
                self.ttnn.synchronize_device(self.dev)
                t0 = time.perf_counter()
                out = orig(*args, **kw)
                self.ttnn.synchronize_device(self.dev)
                ms = (time.perf_counter() - t0) * 1e3
            finally:
                self.depth -= 1
            if self.stage == "dense":
                self.frames.append(ms)
            else:
                k = kind_of(name, args, kw)
                self.acc[k] = self.acc.get(k, 0.0) + ms
            return out
        return wrapper

    def remove(self) -> None:
        if self._shadow is not None:
            self._shadow.remove()
            self._shadow = None

    def result(self, total_ms) -> dict:
        if self.stage == "dense":
            return {"per_frame_ms": [round(t, 4) for t in self.frames],
                    "slices": round(total_ms - sum(self.frames), 4), "total": round(total_ms, 4)}
        rest = "rest" if self.stage == "camera" else "glue"
        out = {k: round(v, 4) for k, v in self.acc.items()}
        out[rest] = round(total_ms - sum(self.acc.values()), 4)
        out["total"] = round(total_ms, 4)
        return out


class TapProxy:
    """Stand-in for ``port.ttnn`` during the dense tap run (T-5 ``OpTrace`` precedent,
    ``probe/device/t5_common.py``): every attribute is the real module's; only ``add`` and ``linear`` are
    intercepted, by operand identity in the callbacks, to read their output back.  Arguments and results
    pass through unchanged."""

    def __init__(self, ttnn, on_add=None, on_linear=None):
        self._ttnn = ttnn
        self._on_add = on_add
        self._on_linear = on_linear

    def __getattr__(self, name):
        return getattr(self._ttnn, name)

    def add(self, *args, **kw):
        out = self._ttnn.add(*args, **kw)
        if self._on_add is not None:
            self._on_add(args, kw, out)
        return out

    def linear(self, *args, **kw):
        out = self._ttnn.linear(*args, **kw)
        if self._on_linear is not None:
            self._on_linear(args, kw, out)
        return out


class TapRecorder:
    """Run 7 (tap): read-only taps (``ttnn.to_torch`` right after the producing call) compared with
    ``data.tap_refs``, plus ``get_memory_view(DRAM)`` after every top-level wrapped call ->
    ``sampled_peak_alloc_per_bank`` (block boundaries only: the peak inside a block is not seen).  A
    failing tap records its error and never fails the case.  ``read_all`` also reads back intercepted
    tensors that have no reference (shape only)."""

    def __init__(self, ctx, stage, data, *, read_all=False):
        self.ctx, self.stage, self.data, self.read_all = ctx, stage, data, read_all
        self.taps = {}
        self.peak = None
        self.samples = 0
        self.depth = 0
        self.frame = -1
        self._shadow = None

    def sample(self) -> None:
        a = _alloc(memory_view(self.ctx.ttnn, self.ctx.dev).get("DRAM"))
        if a is not None:
            self.peak = a if self.peak is None else max(self.peak, a)
            self.samples += 1

    def _tap(self, name, t) -> None:
        ref = self.data.tap_refs.get(name)
        if ref is None and not self.read_all:
            return
        try:
            got = self.ctx.ttnn.to_torch(t).float()
            if ref is None:
                self.taps[name] = {"shape": list(got.shape), "note": "no reference"}
            else:
                m = compare(name, got, ref["ref"], metrics=self.ctx.metrics)
                m.update(position=ref["position"], frame=ref["frame"])
                self.taps[name] = m
        except Exception as e:  # noqa: BLE001 -- taps are diagnostics
            self.taps[name] = {"error": f"{type(e).__name__}: {e}"[:2000]}

    def install(self, port) -> None:
        stage, tap_all = self.stage, self.ctx.tap_all
        idx = {}
        for attr, kind in (("dino_blocks", "backbone"), ("frame_blocks", "frame"), ("inter_blocks", "inter"),
                           ("cam_blocks", "camera")):
            for i, p in enumerate(getattr(port, attr, ())):
                idx[id(p)] = (kind, i)
        last_bb = len(getattr(port, "dino_blocks", ())) - 1

        def top(orig, after):
            def wrapper(*args, **kw):
                if self.depth:
                    return orig(*args, **kw)
                self.depth += 1
                try:
                    out = orig(*args, **kw)
                finally:
                    self.depth -= 1
                after(args, kw, out)
                self.sample()
                return out
            return wrapper

        def after_block(args, kw, out):
            kind, i = idx.get(id(_arg(args, kw, 1, "p")), (None, None))
            if kind == "backbone" and i == last_bb:
                self._tap("bb_out_prenorm", out)
            if tap_all or self.read_all:
                name = {"backbone": f"backbone.{i}", "frame": f"frame.{i}", "inter": f"inter.{i}",
                        "camera": f"camera.trunk.{i}"}.get(kind)
                if name is not None:
                    self._tap(name, out)

        def after_register(args, kw, out):
            kind, i = idx.get(id(_arg(args, kw, 1, "p")), (None, None))
            if i == 2:
                self._tap("reg2_stage_out", out)
            if tap_all or self.read_all:
                self._tap(f"register.{i}", out)

        def after_nothing(args, kw, out):
            return None

        self._shadow = _Shadow(port)
        try:
            if stage in ("backbone", "aggregator", "camera"):
                self._shadow.set("_block", top(port._block, after_block))
            if stage == "backbone":
                self._shadow.set("_ln32", top(port._ln32, after_nothing))
            if stage == "aggregator":
                self._shadow.set("_register_stage", top(port._register_stage, after_register))
            if stage == "dense":
                self._install_dense(port, tap_all or self.read_all)
        except BaseException:
            self.remove()
            raise

    def _install_dense(self, port, deep) -> None:
        d = port.dense
        pe_fused = d["pe_fused"]
        out_w = {id(rp["out_w"]): rp["idx"] for rp in d["refinenets"]}
        rn = {id(layer["rn"]): i + 1 for i, layer in enumerate(d["layers"])}
        orig_head, orig_conv = port._dense_head, port._conv

        def dense_head(*args, **kw):
            self.frame += 1
            out = orig_head(*args, **kw)
            self.sample()
            return out

        def on_add(args, kw, out):
            if _arg(args, kw, 1, "input_tensor_b") is pe_fused:
                self._tap(f"dense_fused.f{self.frame}", out)

        def on_linear(args, kw, out):
            r = out_w.get(id(_arg(args, kw, 1, "input_tensor_b")))
            if r is not None and deep:
                self._tap(f"refinenet{r}.f{self.frame}", out)

        self._shadow.set("_dense_head", dense_head)
        if deep:
            def conv(*args, **kw):
                out = orig_conv(*args, **kw)
                x = rn.get(id(_arg(args, kw, 1, "cw")))
                if x is not None:
                    self._tap(f"layer{x}_rn.f{self.frame}", out)
                return out
            self._shadow.set("_conv", conv)
        self._shadow.swap_ttnn(TapProxy(port.ttnn, on_add=on_add, on_linear=on_linear))

    def remove(self) -> None:
        if self._shadow is not None:
            self._shadow.remove()
            self._shadow = None

    def chained(self) -> list:
        """Tap metrics with a position, in execution order (per frame for dense)."""
        rows = [{"name": k, "position": v["position"], "frame": v.get("frame"), "pcc": v.get("pcc"),
                 "pcc64": v.get("pcc64")}
                for k, v in self.taps.items() if isinstance(v, dict) and v.get("position") is not None]
        return sorted(rows, key=lambda r: (r["frame"] if r["frame"] is not None else -1, r["position"]))


# ============================================================================ the per-stage runs

class Ctx:
    """What ``run_case`` needs; built by ``main`` on the real ttnn, by the host tests on ``numeric_ttnn``."""

    def __init__(self, ttnn, dev, port, K, tables, metrics, log, *, tap_all=False, hook_tag=None, targets=None,
                 n_timed=3, n_instr=3):
        self.ttnn, self.dev, self.port = ttnn, dev, port
        self.K, self.tables, self.metrics, self.log = K, tables, metrics, log
        self.tap_all, self.hook_tag, self.targets = tap_all, hook_tag, targets or {}
        self.n_timed, self.n_instr = n_timed, n_instr


class _Spec:
    """One stage's calls: ``run0`` (run_stage), ``make_input``, ``call``, ``read``, ``free``, persistent
    inputs (camera / dense), ``metrics(raw)`` and the names whose pcc is a check."""

    def __init__(self, **kw):
        self.persistent = []        # [(device tensor, host tensor)]
        self.upload_persistent = lambda: None
        self.__dict__.update(kw)


def _stage_spec(ctx, stage, S, data) -> _Spec:
    from models.demos.vggt_omega.tt import omega_host

    port, ttnn, K = ctx.port, ctx.ttnn, ctx.K
    caches = [f"cache_{i:02d}" for i in K.CACHE_LAYERS]

    def rd(t):
        return ttnn.to_torch(t).float()

    def cmp(name, got, ref_key, **kw):
        return compare(name, got, data.refs[ref_key], targets=ctx.targets, metrics=ctx.metrics, **kw)

    if stage == "backbone":
        x_host = data.inputs["bb_tokens"]
        return _Spec(
            run0=lambda: {"bb_norm": port.run_stage("backbone", {"bb_tokens": x_host}, S)["bb_norm"]},
            make_input=lambda: port._f32(x_host), call=lambda x: port._backbone(x),
            read=lambda y: {"bb_norm": rd(y)}, free=lambda y: port._free(y), checked=("bb_norm_patch",),
            metrics=lambda raw: {
                "bb_norm_patch": cmp("bb_norm_patch", raw["bb_norm"], "bb_out_norm", rows=K.bb_patch_rows(port.order)),
                "bb_norm_all": cmp("bb_norm_all", raw["bb_norm"], "bb_out_norm")})
    if stage == "aggregator":
        x_host = data.inputs["agg_tokens"]
        sr = K.agg_special_rows(port.order)

        def agg_metrics(raw):
            m = {k: cmp(k, raw[k], k) for k in caches}
            cart = raw["cache_23"][:, sr.start:sr.stop].reshape(1, S, len(sr), -1)
            m["camera_and_register_tokens"] = cmp("camera_and_register_tokens", cart, "camera_and_register_tokens",
                                                  target_key="camera_and_register_tokens")
            return m

        return _Spec(
            run0=lambda: {k: v for k, v in port.run_stage("aggregator", {"agg_tokens": x_host}, S).items() if k in caches},
            make_input=lambda: port._f32(x_host), call=lambda t: port._aggregator(t, S),
            read=lambda outs: {k: rd(t) for k, t in zip(caches, outs)}, free=lambda outs: port._free(*outs),
            checked=(*caches, "camera_and_register_tokens"), metrics=agg_metrics)
    if stage == "camera":
        c_host = data.inputs["cam_special"]
        spec = _Spec(
            run0=lambda: {"pose_raw": port.run_stage("camera", {"cam_special": c_host}, S)["pose_raw"]},
            make_input=lambda: spec.persistent[0][0], call=lambda c: port._camera_head(c, S),
            read=lambda pose: {"pose_raw": rd(pose)}, free=lambda pose: port._free(pose), checked=("pose_enc",),
            metrics=lambda raw: {"pose_enc": cmp("pose_enc", omega_host.finish_pose(raw["pose_raw"]), "pose_enc",
                                                 target_key="pose_enc")})
        spec.upload_persistent = lambda: spec.persistent.append((port._f32(c_host), c_host))
        return spec
    if stage == "dense":
        hosts = [data.inputs[k] for k in caches]

        def dense_metrics(raw):
            depth, conf = omega_host.finish_dense(raw["dense_raw"])
            m = {"depth": cmp("depth", depth, "depth", target_key="depth"),
                 "depth_conf": cmp("depth_conf", conf, "depth_conf", target_key="depth_conf")}
            pf = {}
            for key, got in (("depth", depth), ("depth_conf", conf)):
                ref = data.refs[key]
                pairs = [(got[:, s], ref[:, s]) for s in range(S)] if tuple(got.shape) == tuple(ref.shape) else []
                pf[key] = [float(ctx.metrics.pcc(a, b)) for a, b in pairs]
                pf[f"{key}_pcc64"] = [float(ctx.metrics.pcc64(a, b)) for a, b in pairs]
            m["_per_frame"] = pf
            return m

        spec = _Spec(
            run0=lambda: {"dense_raw": port.run_stage("dense", dict(zip(caches, hosts)), S)["dense_raw"]},
            make_input=lambda: [t for t, _ in spec.persistent], call=lambda inters: port._dense_heads(inters, S),
            read=lambda raws: {"dense_raw": [rd(r) for r in raws]}, free=lambda raws: port._free(*raws),
            checked=("depth", "depth_conf"), metrics=dense_metrics)

        def upload():
            for h in hosts:
                spec.persistent.append((port._f32(h), h))
        spec.upload_persistent = upload
        return spec
    raise ValueError(f"run_case: unknown stage {stage!r}")


def _one_run(ctx, spec, i, label, *, timed):
    """One run of the stage on a fresh (or persistent) input; returns (eager_ms, dispatch_ms, raw)."""
    ttnn, dev = ctx.ttnn, ctx.dev
    inp = spec.make_input()                   # upload (consumed stages) before t0
    ctx.log(f"run {i} {label} begin")
    if timed:
        ttnn.synchronize_device(dev)
    t0 = time.perf_counter()
    out = spec.call(inp)
    t_ret = time.perf_counter()
    ttnn.synchronize_device(dev)
    t1 = time.perf_counter()
    inp = None
    ms, dms = (t1 - t0) * 1e3, (t_ret - t0) * 1e3
    ctx.log(f"run {i} {label} end {ms:.3f}")
    try:
        raw = spec.read(out)
    finally:
        spec.free(out)
    return ms, dms, raw


def _check(name, value, threshold, ok, reason=None):
    """One case check; a failing check carries a reason (``reason`` or ``<name> failed``)."""
    return {"name": name, "value": value, "threshold": threshold, "ok": bool(ok),
            "reason": None if ok else (reason or f"{name} failed")}


def _finish_checks(res, checks) -> None:
    res["checks"] = checks
    res["fail_reasons"] = list(dict.fromkeys(c["reason"] for c in checks if not c["ok"]))
    res["status"] = "pass" if all(c["ok"] for c in checks) else "fail"


def run_case(ctx, stage, kind, S, data) -> dict:
    """One case on the open device (no open/close inside).  Never raises an Exception: an error is recorded
    as ``status: error`` + traceback (KeyboardInterrupt propagates).  Every device tensor it creates is
    freed before it returns."""
    res = {"kind": kind, "S": S, "golden": data.golden, "status": "running"}
    try:
        if ctx.port.order != data.order:
            raise RuntimeError(f"port order {ctx.port.order} != case order {data.order}")
        if stage == "block":
            _run_blocks(ctx, S, data, res)
        else:
            _run_stage_case(ctx, stage, S, data, res)
    except Exception as e:  # noqa: BLE001 -- recorded; main stops the case loop (rc 3)
        res["status"] = "error"
        res["error"] = f"{type(e).__name__}: {e}"[:4000]
        res["traceback"] = traceback.format_exc()[-4000:]
        ctx.log(f"case {kind} S={S} ERROR {res['error'][:800]}")
    return res


def _run_stage_case(ctx, stage, S, data, res) -> None:
    import torch

    port, ttnn, dev = ctx.port, ctx.ttnn, ctx.dev
    spec = _stage_spec(ctx, stage, S, data)
    try:
        if stage == "aggregator":
            port._prepare(S)                  # per-S constants before run 0 (run_stage repeats it, idempotent)
        ctx.log("run 0 warm begin")
        t0 = time.perf_counter()
        raw0 = spec.run0()
        first = time.perf_counter() - t0
        ctx.log(f"run 0 warm end {first * 1e3:.1f}")
        res["first_call_s"] = round(first, 3)
        mem_warm = memory_view(ttnn, dev)["DRAM"]
        spec.upload_persistent()

        res["loadavg"] = [round(v, 2) for v in os.getloadavg()]
        apps, err = gpu_compute_apps()
        res["gpu_compute_apps"] = apps if err is None else f"unknown: {err}"
        res["timing_valid"] = bool(res["loadavg"][0] <= LOADAVG_MAX and not apps and err is None)

        same = []
        eager, dispatch = [], []
        i = 0
        for _ in range(ctx.n_timed):
            i += 1
            ms, dms, raw = _one_run(ctx, spec, i, "timed", timed=True)
            eager.append(round(ms, 4))
            dispatch.append(round(dms, 4))
            same.append(_same(raw, raw0))
        instr = []
        for _ in range(ctx.n_instr):
            i += 1
            clock = StageClock(ttnn, dev)
            clock.install(port, stage)
            try:
                ms, _, raw = _one_run(ctx, spec, i, "instr", timed=True)
            finally:
                clock.remove()
            instr.append(clock.result(ms))
            same.append(_same(raw, raw0))
        i += 1
        rec = TapRecorder(ctx, stage, data)
        rec.sample()
        rec.install(port)
        try:
            _, _, raw = _one_run(ctx, spec, i, "tap", timed=False)
        finally:
            rec.remove()
        same.append(_same(raw, raw0))
        raw = None

        res["eager_ms_all"], res["dispatch_ms_all"] = eager, dispatch
        res["eager_ms"] = min(eager) if eager else None
        if instr:
            best = min(instr, key=lambda b: b["total"])
            res["breakdown_ms"] = {**{k: v for k, v in best.items() if k != "total"},
                                   "instr_total_all": [b["total"] for b in instr]}
            res["sync_overhead_ms"] = round(best["total"] - res["eager_ms"], 4) if eager else None
            if stage == "dense":
                res["per_frame_ms"] = best["per_frame_ms"]
        res["repeat_identical"] = bool(all(same))
        res["repeat_identical_all"] = same
        if spec.persistent:
            res["input_intact"] = bool(all(torch.equal(ttnn.to_torch(t).float(), h) for t, h in spec.persistent))
        res["taps"] = rec.taps
        if ctx.tap_all:
            res["hook_sanity"] = data.sanity
            res["chained"] = rec.chained()
            res["first_divergence"] = first_divergence([], res["chained"], dense=stage == "dense")
    finally:
        for t, _ in spec.persistent:
            port._free(t)
        spec.persistent = []
    mem_runs = memory_view(ttnn, dev)["DRAM"]
    leak = (_alloc(mem_runs) - _alloc(mem_warm)) if None not in (_alloc(mem_runs), _alloc(mem_warm)) else None
    res["mem"] = {"after_warm": mem_warm, "after_runs": mem_runs, "sampled_peak_alloc_per_bank": rec.peak,
                  "peak_samples": rec.samples, "leak_bytes_per_bank": leak, "end": memory_view(ttnn, dev, MV4)}

    m = spec.metrics(raw0)
    per_frame = m.pop("_per_frame", None)
    for name, v in m.items():
        v["checked"] = name in spec.checked
    res["metrics"] = m
    if per_frame is not None:
        res["per_frame"] = per_frame
    checks = []
    for name, v in m.items():
        checks.append(_check(f"{name}.shape", v["shape"], v["ref_shape"], v["shape_ok"]))
        checks.append(_check(f"{name}.finite", v["finite"], True, v["finite"]))
        if name in spec.checked:     # the mandatory line: float64 pcc64 >= 0.99 (float32 pcc shown next to it)
            checks.append(_check(f"{name}.pcc", {"pcc": v["pcc"], "pcc64": v["pcc64"]}, MANDATORY_PCC,
                                 v["mandatory_ok"], v["mandatory_reason"]))
    checks.append(_check("repeat_identical", res["repeat_identical"], True, res["repeat_identical"]))
    if "input_intact" in res:
        checks.append(_check("input_intact", res["input_intact"], True, res["input_intact"]))
    _finish_checks(res, checks)


def _run_blocks(ctx, S, data, res) -> None:
    """Block stage (design 2.7): per block, run 0 via run_stage("block"), run 1 via _block (bit-identity);
    pcc / pcc64 vs the hook output and the residual-free delta_pcc64 = pcc64(y - x, y_ref - x)."""
    port, ttnn = ctx.port, ctx.ttnn
    rows = []
    for b in data.blocks:
        bk, i = b["block_kind"], b["index"]
        attr, rope_attr = BLOCK_ATTR[bk]
        ctx.log(f"block {b['module']} begin")
        ctx.log("run 0 warm begin")
        t0 = time.perf_counter()
        y0 = port.run_stage("block", {"x": b["x"]}, S, kind=bk, index=i)["y"]
        ctx.log(f"run 0 warm end {(time.perf_counter() - t0) * 1e3:.1f}")
        ctx.log("run 1 repeat begin")
        y1 = port._block(port._f32(b["x"]), getattr(port, attr)[i],
                         rope=getattr(port, rope_attr) if rope_attr else None, free_input=True)
        try:
            r1 = ttnn.to_torch(y1).float()
        finally:
            port._free(y1)
        y1 = None
        ctx.log("run 1 repeat end")
        row = {"position": b["position"], "module": b["module"], "kind": bk, "index": i, "hook": b["hook"]}
        row.update(compare(b["module"], y0, b["y_ref"], metrics=ctx.metrics))
        if row["shape_ok"]:
            row["delta_pcc64"] = float(ctx.metrics.pcc64(y0 - b["x"], b["y_ref"] - b["x"]))
            row["e"] = 1.0 - row["delta_pcc64"]
        else:
            row["delta_pcc64"] = row["e"] = None
        row["repeat_identical"] = torch_equal(y0, r1)
        rows.append(row)
        ctx.log(f"block {b['module']} end pcc {row['pcc']} pcc64 {row['pcc64']} e {row['e']}")
    res["hook_sanity"] = data.sanity
    res["blocks"] = rows
    res["first_divergence"] = first_divergence(rows, None)
    checks = []
    for r in rows:
        checks.append(_check(f"{r['module']}.shape", r["shape"], r["ref_shape"], r["shape_ok"]))
        checks.append(_check(f"{r['module']}.finite", r["finite"], True, r["finite"]))
        checks.append(_check(f"{r['module']}.repeat_identical", r["repeat_identical"], True, r["repeat_identical"]))
    _finish_checks(res, checks)     # pcc is the diagnostic output of this stage, not a check


# ============================================================================ first divergence (design 6)

def _c(entry):
    p64 = entry.get("pcc64")
    return (1.0 - p64) if p64 is not None and math.isfinite(p64) else math.inf


def first_divergence(rows, chained=None, *, dense=False) -> dict:
    """``rows``: isolated block rows (block stage); ``chained``: tap rows in execution order (--tap-all).
    Rule 1: a block diverges if its output is non-finite, pcc < 0.999 or e > 10 x median(e of its kind);
    rule 2: the first such position; rule 3: none in isolation -> the first chained jump c_p > 10 c_{p-1}
    with a normal e_p = glue at p, else accumulation; rule 4 (``dense``): per frame, the first chain
    entry with pcc < 0.999 or c_p > 10 c_{p-1}.  Thresholds are inferred (design section 6)."""
    note = {"thresholds": {"pcc": DIVERGE_PCC, "factor": DIVERGE_FACTOR, "floor": DIVERGE_FLOOR},
            "basis": "thresholds inferred (P-2/P-3 design section 6)"}
    e_flag = {}
    if rows:
        med = {}
        for k in {r["kind"] for r in rows}:
            es = [r["e"] for r in rows if r["kind"] == k and r.get("e") is not None and math.isfinite(r["e"])]
            med[k] = statistics.median(es) if es else None
        div = []
        for r in rows:
            e, mk = r.get("e"), med.get(r["kind"])
            why = []
            if not r.get("finite"):
                why.append("non-finite output")
            if r.get("pcc") is None or not r["pcc"] >= DIVERGE_PCC:
                why.append(f"pcc {r.get('pcc')} < {DIVERGE_PCC}")
            if e is None or not math.isfinite(e):
                why.append("e not finite")
            elif mk is not None and e > DIVERGE_FACTOR * max(mk, DIVERGE_FLOOR):   # e < 0 by rounding: floor
                why.append(f"e {e:.3e} > {DIVERGE_FACTOR:g} x median {mk:.3e}")
            e_flag[r["position"]] = (e, bool(why))
            if why:
                div.append((r["position"], r, why))
        if div:
            p, r, why = min(div, key=lambda t: t[0])
            return {**note, "position": p, "module": r["module"], "kind": r["kind"], "index": r["index"],
                    "e": r.get("e"), "median_e": med.get(r["kind"]), "rule": "isolated: " + "; ".join(why)}
    if chained:
        return {**note, **_chained_divergence(chained, dense=dense, e_flag=e_flag)}
    if rows:
        return {**note, "none": "no diverging block in isolation; no chained curve in this run (--tap-all gives it)"}
    return {**note, "none": "no data"}


def _chained_divergence(chained, *, dense=False, e_flag=None) -> dict:
    """Chained curve c_p = 1 - pcc64 in execution order (per frame for dense, design 6 rule 4)."""
    e_flag = e_flag or {}
    frames = sorted({c.get("frame") for c in chained}, key=lambda f: -1 if f is None else f)
    found = []
    for f in frames:
        ch = sorted((c for c in chained if c.get("frame") == f), key=lambda c: c["position"])
        for j, c in enumerate(ch):
            if dense and (c.get("pcc") is None or not c["pcc"] >= DIVERGE_PCC):
                found.append({"position": c["position"], "name": c["name"], "frame": f,
                              "rule": f"chained (dense): pcc {c.get('pcc')} < {DIVERGE_PCC}"})
                break
            if j == 0:
                continue
            cp, cq = _c(c), _c(ch[j - 1])
            if cp > DIVERGE_FACTOR * max(cq, DIVERGE_FLOOR):
                # reached only when no block diverged in isolation, so a known e_p is normal
                e, known = e_flag.get(c["position"], (None, None))
                found.append({"position": c["position"], "name": c["name"], "frame": f, "c": cp, "c_prev": cq,
                              "isolated_e": e if known is not None else "unknown (no isolated rows in this run)",
                              "rule": f"chained: c_p > {DIVERGE_FACTOR:g} x c_(p-1)",
                              **({} if dense else {"none": f"glue at {c['position']}"})})
                break
    if not found:
        return {"none": "accumulation", "rule": "no chained jump above the factor", "curve_len": len(chained)}
    first = found[0]
    if len(frames) > 1:
        first = {**first, "per_frame": found}
    return first


# ============================================================================ smoke

def run_smoke(ttnn, dev) -> dict:
    """One fp32 TILE ``ttnn.add(t, t)`` (must equal 2a exactly) and one bf16 add (max|d| < 0.1, as
    probe/device/smoke.py) on a (1, 1, 64, 64) tensor; every device tensor freed; synchronize at the end."""
    import torch

    a = torch.randn(1, 1, 64, 64, generator=torch.Generator().manual_seed(0))
    out = {}
    for name, dtype in (("fp32", ttnn.float32), ("bf16", ttnn.bfloat16)):
        t = ttnn.from_torch(a, dtype=dtype, layout=ttnn.TILE_LAYOUT, device=dev)
        try:
            s = ttnn.add(t, t)
            try:
                out[name] = ttnn.to_torch(s).float()
            finally:
                ttnn.deallocate(s)
        finally:
            ttnn.deallocate(t)
    ttnn.synchronize_device(dev)
    fp32_exact = bool(torch.equal(out["fp32"], 2 * a))
    bf16_err = float((out["bf16"] - 2 * a).abs().max())
    return {"fp32_add_exact": fp32_exact, "fp32_add_max_abs": float((out["fp32"] - 2 * a).abs().max()),
            "bf16_add_max_abs": bf16_err, "ok": bool(fp32_exact and bf16_err < 0.1)}


# ============================================================================ main

def _git_info():
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")     # read-only: no index refresh / lock
    try:
        head = subprocess.run(["git", "-C", R, "rev-parse", "HEAD"], capture_output=True, text=True, timeout=20,
                              env=env).stdout.strip()
        st = subprocess.run(["git", "-C", R, "status", "--porcelain", "--untracked-files=no"], capture_output=True,
                            text=True, timeout=20, env=env).stdout
        return {"head": head, "dirty_tracked": [ln for ln in st.splitlines() if ln.strip()]}
    except (OSError, subprocess.SubprocessError) as e:
        return {"error": f"{type(e).__name__}: {e}"}


def _out_path(args):
    if args.out:
        return args.out if os.path.isabs(args.out) else os.path.join(R, args.out)
    logs, name = os.environ.get("BOARD_LOGS"), os.environ.get("BOARD_RUN_NAME")
    if not logs or not name:
        return None
    return os.path.join(logs, f"{name}.json")


def _run_cases(ctx, args, cases, report, out_path, prog) -> int:
    rc = 0
    stop = False
    for S in args.S_list:
        for kind in args.kinds:
            if stop:
                report["cases"].append({"kind": kind, "S": S, "status": "skipped"})
                continue
            prog.log(f"case {kind} S={S} begin")
            try:
                r = run_case(ctx, args.stage, kind, S, cases[(kind, S)])
            except KeyboardInterrupt:
                report["cases"].append({"kind": kind, "S": S, "status": "interrupted"})
                raise
            cases[(kind, S)] = None            # host tensors of a finished case are not needed again
            report["cases"].append(r)
            if r.get("first_divergence") is not None:
                report.setdefault("first_divergence", {})[f"{kind}_S{S}"] = r["first_divergence"]
            if args.stage == "block":
                report["blocks"] = r.get("blocks", [])
            write_json(out_path, report)
            prog.log(f"case {kind} S={S} end status={r['status']}"
                     + (f" reasons={r['fail_reasons']}" if r.get("fail_reasons") else ""))
            if r["status"] == "error":
                rc, stop = 3, True
            elif r["status"] != "pass":
                rc = max(rc, 1)
                stop = not args.keep_going
    return rc


def main(argv=None) -> int:
    args = parse_args(argv)
    why = refuse_reason(os.environ) or check_guarded()
    if why is None:
        apps, err = gpu_compute_apps()
        if err is not None:
            why = f"cannot check the GPU (nvidia-smi): {err}"
        elif apps:
            why = f"GPU busy, compute apps: {apps} (no GPU job while the board runs)"
    out_path = _out_path(args)
    if why is None and out_path is None:
        why = "no --out and BOARD_LOGS / BOARD_RUN_NAME unset"
    if why is not None:
        print(f"[p23] refusing (rc 2, device not opened): {why}", flush=True)
        return 2

    if signal.getsignal(signal.SIGINT) == signal.SIG_IGN:
        # an inherited SIG_IGN (bash async command, e.g. the old standalone run_stage1.sh's launch) would make
        # the watchdog's SIGINT ineffective: restore KeyboardInterrupt so a stop closes the device cleanly (rc 130)
        signal.signal(signal.SIGINT, signal.default_int_handler)
        print("[p23] SIGINT was ignored at start (inherited); default handler restored", flush=True)
    prog = Progress()
    report = {
        "schema": SCHEMA, "stage": args.stage, "stage1": STAGE1_LABEL, "argv": sys.argv if argv is None else argv,
        "start": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "end": None, "exit_code": None, "interrupted": False,
        "all_ok": False, "git": _git_info(),
        "env": {k: v for k, v in sorted(os.environ.items()) if k.startswith(ENV_PREFIXES)},
        "host": {"cpu_count": os.cpu_count(), "loadavg_start": list(os.getloadavg()), "gpu_compute_apps": apps},
        "phases_s": prog.phases, "mem": {}, "cases": [],
    }
    rc = 2
    ttnn = dev = port = ctx = None
    cases = {}
    model = None
    targets = {}
    try:
        _add_paths()
        allow_ptrace()
        import torch

        from models.demos.vggt_omega import metrics
        from models.demos.vggt_omega.tt import omega_constants as K
        from models.demos.vggt_omega.tt import omega_host
        from models.demos.vggt_omega.tt import omega_tables as tables
        from models.demos.vggt_omega.tt import placeholder_stage1

        torch.set_grad_enabled(False)
        report["order"] = K.resolve_order(None)
        l1_small, trace_region = tables.l1_small_bytes({}), tables.trace_region_bytes({})   # {} pins the defaults

        # ---- host work first (nothing touches the device before it is done)
        if args.stage != "smoke":
            try:
                with prog.phase("golden_load"):
                    for S in args.S_list:
                        for kind in args.kinds:
                            cases[(kind, S)] = load_case_inputs(args.stage, kind, S, K, tables, args)
                    from models.demos.vggt_omega.reference import golden_io as gio

                    tpath = os.path.join(gio.GOLDEN_ROOT, "targets.json")
                    if not os.path.isfile(tpath):
                        raise Refusal(f"{tpath} missing")
                    with open(tpath) as f:
                        targets = json.load(f)["min_over_cases_pcc64"]
                    report["targets_pcc64"] = targets
                ckpt = omega_host.ckpt_path()
                if not os.path.isfile(ckpt):
                    raise Refusal(f"checkpoint missing: {ckpt}")
                st = os.stat(ckpt)
                report["ckpt"] = {"path": ckpt, "size": st.st_size, "mtime": st.st_mtime}
                with prog.phase("model_load"):
                    model = omega_host.load_model(ckpt)
                if len(model.camera_head.trunk) != CAMERA_TRUNK_DEPTH:
                    raise Refusal(f"camera trunk has {len(model.camera_head.trunk)} blocks, expected {CAMERA_TRUNK_DEPTH}")
            except Refusal as e:
                print(f"[p23] refusing (rc 2, device not opened): {e}", flush=True)
                return 2

        # ---- the device
        rc = 3
        with prog.phase("import"):
            import ttnn

            from models.demos.vggt_omega.tt.ttnn_vggt_omega import FusedConfig, TtVggtOmega
        ttnn.CONFIG.throw_exception_on_fallback = True
        # a SIGINT (the watchdog's stop) during the C++ open_device is raised as soon as the call returns,
        # before `dev` is bound, and the finally below would skip close_device: hold it until `dev` is
        # bound, then raise it here (-> except KeyboardInterrupt, the device is closed; 2026-12-06)
        held = []
        prev_int = signal.signal(signal.SIGINT, lambda signum, frame: held.append(signum))
        try:
            with prog.phase("open_device"):
                dev = ttnn.open_device(device_id=0, l1_small_size=l1_small, trace_region_size=trace_region)
        finally:
            signal.signal(signal.SIGINT, prev_int)
        if held:
            raise KeyboardInterrupt
        g = dev.compute_with_storage_grid_size()
        report["device"] = {"arch": str(dev.arch()), "grid": [int(g.x), int(g.y)], "l1_small_size": l1_small,
                            "trace_region_size": trace_region}
        report["mem"]["after_open"] = memory_view(ttnn, dev, MV4)
        write_json(out_path, report)
        if args.stage == "smoke":
            report["op"] = run_smoke(ttnn, dev)
            prog.log(f"smoke {report['op']}")
            rc = 0 if report["op"]["ok"] else 1
        else:
            if args.stage == "block":
                parts = tuple(p for p in PARTS_ORDER if p in {BLOCK_PART[b] for b in args.block_kinds})
            else:
                parts = PARTS_OF[args.stage]
            with prog.phase("upload_weights"):
                port = TtVggtOmega(model, dev, FusedConfig({}), parts=parts, stage1=placeholder_stage1)
            report["parts"] = list(parts)
            report["knobs"] = port.cfg.as_dict()
            report["mem"]["after_weights"] = memory_view(ttnn, dev, ("DRAM",))
            a0, a1 = _alloc(report["mem"]["after_open"].get("DRAM")), _alloc(report["mem"]["after_weights"]["DRAM"])
            report["mem"]["weights_mib_per_bank"] = (a1 - a0) / 2 ** 20 if None not in (a0, a1) else None
            if args.stage == "dense":
                report["interp_keys"] = [list(k) for k in sorted(port.interp_g, key=str)]
            write_json(out_path, report)
            ctx = Ctx(ttnn, dev, port, K, tables, metrics, prog.log, tap_all=args.tap_all, hook_tag=args.hook_tag,
                      targets=targets)
            rc = _run_cases(ctx, args, cases, report, out_path, prog)
    except KeyboardInterrupt:
        rc = 130
        report["interrupted"] = True
        print("[p23] KeyboardInterrupt (watchdog SIGINT): closing the device", flush=True)
    except Exception as e:  # noqa: BLE001 -- recorded; the device is closed below
        rc = 3 if rc != 2 else 2
        report["error"] = f"{type(e).__name__}: {e}"[:4000]
        report["traceback"] = traceback.format_exc()[-4000:]
        print(f"[p23] ERROR {report['error'][:800]}", flush=True)
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)   # the clean-up below must reach close_device
        cleanup = []
        ctx = None
        cases = None
        if port is not None:
            try:
                report["released"] = port.release()
            except Exception as e:  # noqa: BLE001
                cleanup.append(f"port.release: {type(e).__name__}: {e}")
            port = None
        model = None
        gc.collect()
        if dev is not None:
            try:
                with prog.phase("close_device"):
                    ttnn.close_device(dev)
                prog.log("device closed")
            except Exception as e:  # noqa: BLE001
                cleanup.append(f"close_device: {type(e).__name__}: {e}")
            dev = None
        if cleanup:
            report["cleanup_errors"] = cleanup
        report["end"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        report["exit_code"] = rc
        n_expected = 1 if args.stage == "smoke" else len(args.S_list) * len(args.kinds)
        n_pass = sum(1 for c in report["cases"] if c.get("status") == "pass")
        report["all_ok"] = bool(rc == 0 and not cleanup and (args.stage == "smoke" or n_pass == n_expected))
        if out_path is not None and (dev is not None or "device" in report or report["interrupted"] or "error" in report):
            try:
                write_json(out_path, report)
                prog.log(f"wrote {out_path}")
            except Exception as e:  # noqa: BLE001
                print(f"[p23] could not write {out_path}: {type(e).__name__}: {e}", flush=True)
    for c in report["cases"]:
        mm = {k: (v.get("pcc"), v.get("pcc64")) for k, v in (c.get("metrics") or {}).items()}
        prog.log(f"summary {c.get('kind')} S={c.get('S')}: {c.get('status')} eager_ms {c.get('eager_ms')} "
                 f"repeat_identical {c.get('repeat_identical')} input_intact {c.get('input_intact')} pcc/pcc64 {mm}")
    prog.log(f"exit {rc}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
