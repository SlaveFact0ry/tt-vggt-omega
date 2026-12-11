"""P-4 end-to-end driver for the VGGT-Omega port on the p150a: one ``TtVggtOmega`` with every part and the user's stage-1
module, every case run eagerly BEFORE any capture, ``port.warm(S_list)`` exactly once (S = 1 captured with a warm run,
the larger S on the no-warm branch with the earlier traces live), then only replays: tt-vggt's end-to-end latency window,
a decomposed replay, the four outputs against the 3090 fp32 golden (pcc64), allocator state.

Start it ONLY through the watchdog (board lock, ``tt-smi -s`` check, separate session, SIGINT/SIGTERM only); run any other
way it refuses before ``import ttnn``:

    port/device/board_run.sh <name> <limit_s> --wait 30 --logs port/results/P-4_device --owner agent-P4 -- \\
      port/device/e2e_driver.py [--kind all|k1,k2] [--S 1,2,3,4] [--impl-path port/stage1/user_impl.py]
         --impl-sha256 HEXPREFIX [--runs 3] [--instr 3] [--decomp 3] [--attn matmul|sdpa] [--out PATH]

``--attn`` (default ``matmul``): the port's attention knob, passed as an explicit dict (never os.environ):
``matmul`` builds ``FusedConfig({})`` as every earlier run; ``sdpa`` builds ``FusedConfig({"VGGT_FUSED_ATTN": "sdpa"})``
and the knob pin then requires the pinned defaults with only ``attn`` replaced.  The rest of the flow is the same.

Cases = ``{(kind, S): S in golden_io.s_values(kind) and S in --S}`` over ``golden_io.kinds()`` (``--kind all``) or the
named kinds; a named kind golden does not offer is refused (``real_indoor``: no golden yet), so is a kind with no S left.
A pending scene that is absent (``PENDING_SCENES``) is reported in ``scenes.absent_pending``, never an error.

Steps, one process (P-4 design section 3.2):
  1. refusals (rc 2, before ``import ttnn``): environment, lock guard, GPU, out path, case selection, stage-1 module, the
     knob pin (``EXPECTED_KNOBS``, l1_small, trace region), targets.json, golden case files, checkpoint;
  2. host: golden per case, the model, ``backbone_input_tokens`` twice per case (``tokens_deterministic``) and against the
     golden ``bb_tokens_in`` (``host_embed_vs_golden``, diagnostic);
  3. ``open_device`` (SIGINT held until ``dev`` is bound);  4. the port (weights);
  5. eager phase, no trace exists: per S ascending ``_prepare(S)``, per case run 0 (taps of the four aggregator concats),
     ``--runs`` timed, ``--instr`` instrumented runs; an integrity failure (shape, finite, repeat, input, tokens) or an
     error stops here (no ``warm``);
  6. ``port.warm(S_list)`` once, observed by ``WarmProbe`` (memory and trace state after every eager warm and capture);
  7. traced phase (live window): per case one untimed warm-up ``port(images)``, ``--runs`` timed calls, ``--decomp``
     decomposed replays; checks per case, the phase goes on after a failed check and stops at an exception;
  8. cross-S round: one more ``port(images)`` per S (S = 1 after S = 4 ran) bit-equal to that case's first timed output;
  8b. pair round (the user's instruction, port/LOG.md 2026-12-08 15:28), only with S list 1, 2, 3, 4 (otherwise
     ``skipped``, not a failure): the 17 ``port(images)`` of ``CROSS_PAIR_SEQ`` back to back, whose consecutive pairs
     are all 16 ordered pairs "previous replayed S -> this S", each output bit-equal to the eager ``fin0`` of its own
     case; the kinds of an S rotate per visit (``_cross_pair_plan``); a differing step fails (rc 1) and the round goes
     on, an exception stops it (rc 3); no timing is taken;
  9. memory after the replays;  10. ``finally``: SIGINT ignored, ``synchronize_device`` (its error recorded, never
     skipping what follows), ``port.release()``, memory, ``close_device``.
While any trace is live the driver issues only ``port(images)``, ``host_embed``, ``host_input``, ``_read``, ``_finish``,
copy_host_to_device_tensor, execute_trace, synchronize_device, to_torch and get_memory_view (CONTEX section 10);
``models/tests/test_e2e_driver_host.py`` pins it.

Windows (design 3.3):
  eager       sync, t0, ``port._graph``, t_ret, sync, t1 (``_eager_run``, as trace_driver.py)
  end-to-end  ``t0 = perf_counter(); fin = port(images); t1 = perf_counter()`` (tt-vggt test_vggt.py:133-135), after one
              untimed warm-up call; ``e2e_ms`` = best of ``--runs``; no synchronize_device in or around it
  decomposed  host_embed | host_input | sync | copy + sync | execute_trace(blocking=False) | sync | _read | _finish

Mandatory line: float64 ``pcc64 >= 0.99`` per output and case (golden_driver.compare); the target line
(``targets.json`` ``min_over_cases_pcc64``) and the case's shipped-vs-fp32 ``pcc64`` are recorded, never a check.

JSON schema ``p4-e2e/1``, rewritten atomically after every case and every warm step.  Exit codes: 0 every check passed;
1 a check failed; 2 refused before ``import ttnn``; 3 exception after ``import ttnn`` (also an otherwise clean run whose
clean-up failed); 130 KeyboardInterrupt (the watchdog's SIGINT; ``interrupted: true``).

Output digests (records, never a check; ``_digest4``, host only, outside every window, no device call):
``eager[*].fin0_sha256`` of the eager reference ``fin0``; ``cases[*].first_timed_sha256`` of the case's first timed
end-to-end output, next to a copy of that case's ``fin0_sha256``.  Each is ``{output: {"sha256", "dtype", "shape"}}``
in ``OUTPUTS`` order, sha256 over the tensor's raw bytes as C-contiguous little-endian data in its own dtype: equal
digests in two runs mean bit-equal outputs.
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import os
import signal
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import golden_driver as gd  # noqa: E402  (unchanged; its helpers are reused, not copied)
import trace_driver as td  # noqa: E402  (unchanged; load_impl, refuse_reason, TraceStageClock)

R = gd.R
SCHEMA = "p4-e2e/1"
PENDING_SCENES = ("real_indoor",)        # scene C, not extracted yet (port/LOG.md 2026-12-06 22:27 #3): reported only
OUTPUTS = ("pose_enc", "depth", "depth_conf", "camera_and_register_tokens")   # = golden_io.OUT_KEYS (checked)
TARGET_SCOPE = "end-to-end (P-4)"
# FusedConfig({}).as_dict() = tt-vggt 51e97e7's defaults (CONTEX section 2); refused before import ttnn if it changes
EXPECTED_KNOBS = {
    "trace": "multi", "attn": "matmul", "matmul": "linear", "softmax": "legacy", "camera": "device",
    "input": "rowmajor", "gather": "matmul", "interp": "exact", "ln32": "kernel", "prelude": "bf16",
    "reshape": "rm", "oc2_fp32": False, "mm_blocks": [8, 4, 4, 2, 2], "sdpa_chunks": [128, 256],
    "large_softmax_n": 4000,
}
ATTN_ARGS = ("matmul", "sdpa")           # --attn = FusedConfig.ATTN; matmul = the pinned default above
EXPECTED_L1_SMALL = 65536                # omega_tables.l1_small_bytes({})
EXPECTED_TRACE_REGION = 1610612736       # omega_tables.trace_region_bytes({}): 1536 MiB = 192 MiB per DRAM bank
DECOMP_FIELDS = ("host_embed_ms", "host_input_ms", "upload_ms", "execute_dispatch_ms", "execute_ms", "read_ms",
                 "finish_ms", "sum_ms")
# the user's order (port/LOG.md 2026-12-08 15:28): 17 replays whose 16 consecutive pairs are every ordered pair of 4 x 4
CROSS_PAIR_SEQ = (1, 1, 2, 2, 1, 3, 3, 1, 4, 4, 2, 3, 2, 4, 3, 4, 1)


# ============================================================================ arguments and refusals

def parse_args(argv):
    ap = argparse.ArgumentParser(
        prog="e2e_driver.py",
        description="P-4 end-to-end driver (full-graph traces of VGGT-Omega, all S live). "
                    "Start it through port/device/board_run.sh.")
    ap.add_argument("--kind", default="all",
                    help="all (every kind golden offers, golden_io.kinds()) or comma-separated kinds")
    ap.add_argument("--S", default="1,2,3,4", help="comma-separated frame counts (subset of 1,2,3,4; run ascending)")
    ap.add_argument("--impl-path", default=td.DEFAULT_IMPL, help="the user's stage-1 module (repo-relative or absolute)")
    ap.add_argument("--impl-sha256", required=True, help="required prefix (>= 8 hex digits) of the module's sha256")
    ap.add_argument("--runs", type=int, default=3, help="timed eager runs and timed end-to-end calls per case (best-of)")
    ap.add_argument("--instr", type=int, default=3, help="instrumented eager runs per case (stage breakdown)")
    ap.add_argument("--decomp", type=int, default=3, help="decomposed replays per traced case")
    ap.add_argument("--attn", choices=ATTN_ARGS, default="matmul",
                    help="the port's attention knob (default matmul = FusedConfig({}); sdpa = only VGGT_FUSED_ATTN)")
    ap.add_argument("--out", default=None, help="JSON path (default $BOARD_LOGS/$BOARD_RUN_NAME.json)")
    args = ap.parse_args(argv)

    try:
        S_list = [int(s) for s in gd._csv(args.S)]
    except ValueError:
        ap.error(f"--S {args.S!r}: expected comma-separated integers")
    if not S_list or any(s not in gd.S_ALL for s in S_list) or len(set(S_list)) != len(S_list):
        ap.error(f"--S {args.S!r}: expected distinct values from {gd.S_ALL}")
    args.S_list = sorted(S_list)              # hang-risk order: S ascending, S=4 last
    if args.runs < 1 or args.decomp < 1 or args.instr < 0:
        ap.error("--runs and --decomp must be >= 1, --instr >= 0")
    h = args.impl_sha256.strip().lower()
    if len(h) < 8 or len(h) > 64 or any(c not in "0123456789abcdef" for c in h):
        ap.error(f"--impl-sha256 {args.impl_sha256!r}: expected 8 to 64 hex digits")
    args.impl_sha256 = h
    args.impl_abs = args.impl_path if os.path.isabs(args.impl_path) else os.path.join(R, args.impl_path)
    return args


def select_cases(args, gio) -> dict:
    """The case matrix from golden_io (never from literals): kinds in ``gio.kinds()`` order, S ascending.  Refusal for
    a named kind golden does not offer and for a kind with no S left."""
    found = tuple(gio.kinds())
    if args.kind.strip() == "all":
        kinds = list(found)
    else:
        named = gd._csv(args.kind)
        if not named or len(set(named)) != len(named):
            raise gd.Refusal(f"--kind {args.kind!r}: expected all or distinct kinds")
        for k in named:
            if k not in found:
                if k in PENDING_SCENES:
                    raise gd.Refusal(f"--kind {k}: no golden yet, see "
                                     f"{os.path.join('golden', 'incoming', k, 'README.txt')}")
                raise gd.Refusal(f"--kind {k}: unknown kind; golden offers {list(found)}")
        kinds = [k for k in found if k in named]
    for k in kinds:
        if not any(S in gio.s_values(k) for S in args.S_list):
            raise gd.Refusal(f"kind {k} offers S {list(gio.s_values(k))}: none of --S {args.S_list}")
    cases = [(k, S) for S in args.S_list for k in kinds if S in gio.s_values(k)]
    return {"kinds": kinds, "cases": cases, "S_list": sorted({S for _, S in cases})}


def fused_env(attn: str) -> dict:
    """The explicit dict ``FusedConfig`` is built from for ``--attn`` (never os.environ): ``{}`` for the default
    ``matmul`` (the construction of every earlier run), else only ``VGGT_FUSED_ATTN``."""
    return {} if attn == "matmul" else {"VGGT_FUSED_ATTN": attn}


def knob_refusal(FusedConfig, tables, attn="matmul"):
    """Reason to refuse when the defaults this driver pins changed, else None.  With ``attn`` other than matmul the
    config of ``fused_env(attn)`` must also equal the pinned defaults with only ``attn`` replaced."""
    got = FusedConfig({}).as_dict()
    if got != EXPECTED_KNOBS:
        return f"FusedConfig({{}}) knobs {got} != the pinned tt-vggt 51e97e7 defaults {EXPECTED_KNOBS}"
    if attn != "matmul":
        env, want = fused_env(attn), {**EXPECTED_KNOBS, "attn": attn}
        got = FusedConfig(env).as_dict()
        if got != want:
            return (f"FusedConfig({env}) knobs {got} != the pinned tt-vggt 51e97e7 defaults with only attn={attn!r} "
                    f"{want}")
    if tables.l1_small_bytes({}) != EXPECTED_L1_SMALL:
        return f"l1_small_bytes({{}}) {tables.l1_small_bytes({})} != {EXPECTED_L1_SMALL}"
    if tables.trace_region_bytes({}) != EXPECTED_TRACE_REGION:
        return f"trace_region_bytes({{}}) {tables.trace_region_bytes({})} != {EXPECTED_TRACE_REGION}"
    return None


def load_case_data(kind, S, K, tables, gio, order, targets_json) -> dict:
    """Host tensors of one case: images, the outputs' golden (as is: camera_and_register_tokens keeps the upstream order
    inside the special block), the tap references in port order, the case's shipped-vs-fp32 targets (or None)."""
    caches = [f"cache_{i:02d}" for i in K.CACHE_LAYERS]
    path = gio.case_path(kind, S, "fp32")
    g = gio.load_case(kind, S, "fp32", keys=("images", "bb_tokens_in", *caches, *OUTPUTS), mmap=False)
    return {
        "golden": path, "images": g["images"].float().contiguous(),
        "refs": {k: g[k].float().contiguous() for k in OUTPUTS},
        "tap_refs": {k: tables.to_port_order(g[k].float(), K.AGG_N_SPECIAL, order).contiguous() for k in caches},
        "bb_ref": tables.to_port_order(g["bb_tokens_in"].float(), K.BB_N_SPECIAL, order).contiguous(),
        "case_targets": (targets_json.get(kind) or {}).get(str(S)),
    }


# ============================================================================ helpers

class Progress(gd.Progress):
    """``[p4e +<elapsed_s>] ...`` lines on stdout (the watchdog log); ``phase`` records ``phases_s``."""

    def log(self, msg: str) -> None:
        print(f"[p4e +{time.perf_counter() - self.t0:.1f}] {msg}", flush=True)


class FullStageClock(td.TraceStageClock):
    """Breakdown of one instrumented eager run of the full graph: backbone, final_ln, assemble, frame, global, register,
    camera, dense, glue, total (top-level calls synchronised; the camera trunk's blocks are inside ``_camera_head``)."""

    WRAPPED = {"full": ("_block", "_ln32", "_assemble", "_register_stage", "_camera_head", "_dense_head")}
    NAMED = {**td.TraceStageClock.NAMED, "_camera_head": "camera", "_dense_head": "dense"}


SHADOWED = (*FullStageClock.WRAPPED["full"], "_dense_heads")     # every name the eager phase may shadow


class WarmProbe:
    """Observer of ``port.warm``: the class's ``_eager_warm`` and ``_capture`` shadowed on the instance (``gd._Shadow``);
    each calls the original, then records ``{step, S, s, mem}`` (+ ``tid``, ``t``, ``warm_run``, ``live`` for a capture)
    and rewrites the JSON.  Never a device call of its own besides ``get_memory_view``."""

    NAMES = ("_eager_warm", "_capture")
    STEP = {"_eager_warm": "eager_warm", "_capture": "capture"}

    def __init__(self, ctx, report, out_path):
        self.ctx, self.report, self.out_path = ctx, report, out_path
        self.steps = report["warm"]["steps"]
        self._shadow = None

    def install(self, port) -> None:
        self._shadow = gd._Shadow(port)
        try:
            for name in self.NAMES:
                self._shadow.set(name, self._wrap(port, getattr(port, name), name))
        except BaseException:
            self.remove()
            raise

    def _wrap(self, port, orig, name):
        def wrapper(S, *args, **kw):
            t0 = time.perf_counter()
            orig(S, *args, **kw)
            rec = {"step": self.STEP[name], "S": S, "s": round(time.perf_counter() - t0, 4),
                   "mem": gd.memory_view(self.ctx.ttnn, self.ctx.dev, gd.MV4)}
            if name == "_capture":
                tr = port._traces[S]
                rec.update(tid=int(tr["tid"]), t={k: round(v, 4) for k, v in tr["t"].items()},
                           warm_run="warm_s" in tr["t"], live=sorted(port._traces))
            self.steps.append(rec)
            self.ctx.log(f"warm {rec['step']} S={S} {rec['s']:.2f} s" + (f" tid {rec['tid']} warm_run {rec['warm_run']} "
                                                                         f"live {rec['live']}" if "tid" in rec else ""))
            gd.write_json(self.out_path, self.report)
        return wrapper

    def remove(self) -> None:
        if self._shadow is not None:
            self._shadow.remove()
            self._shadow = None


def _compare(ctx, name, got, ref, **kw):
    return gd.compare(name, got, ref, targets=ctx.targets, metrics=ctx.metrics, **kw)


def _same4(a, b) -> bool:
    """Bit equality of the four outputs of two finished dicts."""
    return gd._same({k: a[k] for k in OUTPUTS}, {k: b[k] for k in OUTPUTS})


def _digest4(fin) -> dict:
    """Digest of the four outputs of a finished dict, for bit comparison across runs: per name in ``OUTPUTS`` order
    ``{"sha256", "dtype", "shape"}``, sha256 over the tensor's raw bytes as C-contiguous little-endian data in its own
    dtype.  Bitwise, unlike ``_same4`` (``torch.equal``): -0.0 and 0.0 differ, the same NaN bits are equal.  Host only:
    reads tensors the driver already holds, no device call."""
    out = {}
    for name in OUTPUTS:
        t = fin[name].detach().cpu().contiguous()
        a = t.numpy()
        a = a.astype(a.dtype.newbyteorder("<"), copy=False)      # little-endian on any host (no copy on x86-64)
        out[name] = {"sha256": hashlib.sha256(a.tobytes(order="C")).hexdigest(),
                     "dtype": str(t.dtype).removeprefix("torch."), "shape": list(t.shape)}
    return out


def _mark(check, blocks_capture):
    check["blocks_capture"] = bool(blocks_capture)
    return check


def _output_metrics(ctx, fin, data, S) -> dict:
    """``gd.compare`` of the four finished outputs with the golden of the same case (design 3.3 Metrics): pose_enc,
    depth, depth_conf as finished by ``_finish``; camera_and_register_tokens unconverted; per-frame depth PCCs."""
    case_targets = data["case_targets"] or {}
    m = {}
    for name in OUTPUTS:
        v = _compare(ctx, name, fin[name], data["refs"][name], target_key=name)
        v["case_target_pcc64"] = (case_targets.get(name) or {}).get("pcc64")
        v["target_scope"] = TARGET_SCOPE
        m[name] = v
    pf = {}
    for key in ("depth", "depth_conf"):
        got, ref = fin[key], data["refs"][key]
        pairs = [(got[:, s], ref[:, s]) for s in range(S)] if tuple(got.shape) == tuple(ref.shape) else []
        pf[key] = [float(ctx.metrics.pcc(a, b)) for a, b in pairs]
        pf[f"{key}_pcc64"] = [float(ctx.metrics.pcc64(a, b)) for a, b in pairs]
    m["_per_frame"] = pf
    return m


def _output_checks(m, *, blocking_shape) -> list:
    checks = []
    for name in OUTPUTS:
        v = m[name]
        checks.append(_mark(gd._check(f"{name}.shape", v["shape"], v["ref_shape"], v["shape_ok"]), blocking_shape))
        checks.append(_mark(gd._check(f"{name}.finite", v["finite"], True, v["finite"]), blocking_shape))
    for name in OUTPUTS:      # the mandatory line: float64 pcc64 >= 0.99 (float32 pcc recorded next to it)
        v = m[name]
        checks.append(_mark(gd._check(f"{name}.pcc", {"pcc": v["pcc"], "pcc64": v["pcc64"]}, gd.MANDATORY_PCC,
                                      v["mandatory_ok"], v["mandatory_reason"]), False))
    return checks


def _diff(a, b):
    return (a - b) if a is not None and b is not None else None


def _alloc(mv, kind):
    return gd._alloc(mv.get(kind)) if isinstance(mv, dict) else None


# ============================================================================ eager phase (no trace exists)

def _eager_run(ctx, x_dev, S, i, label):
    """One full-graph run on the persistent input: sync, t0, ``port._graph``, t_ret, sync, t1; then read + free."""
    port, ttnn, dev = ctx.port, ctx.ttnn, ctx.dev
    ctx.log(f"run {i} {label} begin")
    ttnn.synchronize_device(dev)
    t0 = time.perf_counter()
    outs = port._graph(x_dev, S)
    t_ret = time.perf_counter()
    ttnn.synchronize_device(dev)
    t1 = time.perf_counter()
    ms, dms = (t1 - t0) * 1e3, (t_ret - t0) * 1e3
    ctx.log(f"run {i} {label} end {ms:.3f}")
    try:
        raw = port._read(outs)
    finally:
        port._free(*port._flat_outs(outs))
    return ms, dms, raw


def _eager_case(ctx, kind, S, data, res) -> None:
    import torch

    port, ttnn, dev = ctx.port, ctx.ttnn, ctx.dev
    tokens = data["tokens"]
    res["tokens_deterministic"] = data["tokens_deterministic"]
    res["host_embed_vs_golden"] = data["host_embed_vs_golden"]
    x_dev = ttnn.to_device(port.host_input(tokens), dev)       # persistent eager input: the spec of the trace input
    taps = {}
    try:
        shadow = gd._Shadow(port)
        try:
            orig = port._dense_heads

            def dense_heads(inters, S_):
                for k, t in zip(ctx.caches, inters):              # the 4 aggregator concats, read before the heads
                    taps[k] = ttnn.to_torch(t).float()
                return orig(inters, S_)
            shadow.set("_dense_heads", dense_heads)
            first, _, raw0 = _eager_run(ctx, x_dev, S, 0, "warm")
        finally:
            shadow.remove()
        res["first_call_s"] = round(first / 1e3, 3)
        res["loadavg"] = [round(v, 2) for v in os.getloadavg()]
        apps, err = gd.gpu_compute_apps()
        res["gpu_compute_apps"] = apps if err is None else f"unknown: {err}"
        res["timing_valid"] = bool(res["loadavg"][0] <= gd.LOADAVG_MAX and not apps and err is None)
        same, eager, dispatch, instr = [], [], [], []
        i = 0
        for _ in range(ctx.n_timed):
            i += 1
            ms, dms, raw = _eager_run(ctx, x_dev, S, i, "timed")
            eager.append(round(ms, 4))
            dispatch.append(round(dms, 4))
            same.append(gd._same(raw, raw0))
        for _ in range(ctx.n_instr):
            i += 1
            clock = FullStageClock(ttnn, dev)
            clock.install(port, "full")
            try:
                ms, _, raw = _eager_run(ctx, x_dev, S, i, "instr")
            finally:
                clock.remove()
            instr.append(clock.result(ms))
            same.append(gd._same(raw, raw0))
        raw = None
        res["eager_ms_all"], res["dispatch_ms_all"] = eager, dispatch
        res["eager_ms"] = min(eager)
        if instr:
            best = min(instr, key=lambda b: b["total"])
            res["breakdown_ms"] = {**{k: v for k, v in best.items() if k != "total"},
                                   "instr_total_all": [b["total"] for b in instr]}
            res["sync_overhead_ms"] = round(best["total"] - res["eager_ms"], 4)
        res["repeat_identical"] = bool(all(same))
        res["repeat_identical_all"] = same
        res["input_intact"] = bool(torch.equal(ttnn.to_torch(x_dev).float(), tokens))
    finally:
        port._free(x_dev)

    fin0 = port._finish(raw0, data["images"], S)
    res["fin0_sha256"] = _digest4(fin0)                     # host only, after every eager window
    tap_refs = data.pop("tap_refs")                          # host memory: the caches are not needed again
    if taps:
        res["taps"] = {k: _compare(ctx, k, taps[k], tap_refs[k]) for k in ctx.caches}
    else:
        res["taps"] = {"error": "_dense_heads was not called in run 0"}
    m = _output_metrics(ctx, fin0, data, S)
    res["eager_metrics"] = m
    checks = _output_checks(m, blocking_shape=True)
    for name in ("repeat_identical", "input_intact", "tokens_deterministic"):
        checks.append(_mark(gd._check(name, res[name], True, res[name]), True))
    gd._finish_checks(res, checks)
    res["integrity_ok"] = all(c["ok"] for c in checks if c["blocks_capture"])
    data["raw0"], data["fin0"], data["fin0_sha256"] = raw0, fin0, res["fin0_sha256"]


def _eager_phase(ctx, sel, data, report, out_path):
    """Design 3.2 step 5.  Returns (rc, blocked): blocked = an error or an integrity failure (no ``warm``)."""
    port = ctx.port
    if port._traces:
        raise RuntimeError(f"live trace(s) {sorted(port._traces)} before the eager phase")
    rc, blocked = 0, False
    for S in ctx.S_list:
        if not blocked:
            port._prepare(S)
        for kind in [k for k, s in sel["cases"] if s == S]:
            if blocked:
                report["eager"].append({"kind": kind, "S": S, "status": "skipped"})
                continue
            res = {"kind": kind, "S": S, "golden": data[(kind, S)]["golden"], "status": "running"}
            report["eager"].append(res)
            ctx.log(f"eager {kind} S={S} begin")
            try:
                _eager_case(ctx, kind, S, data[(kind, S)], res)
            except KeyboardInterrupt:
                res["status"] = "interrupted"
                raise
            except Exception as e:  # noqa: BLE001 -- recorded; no warm (rc 3)
                res["status"] = "error"
                res["error"] = f"{type(e).__name__}: {e}"[:4000]
                res["traceback"] = traceback.format_exc()[-4000:]
            finally:
                gd.write_json(out_path, report)
            ctx.log(f"eager {kind} S={S} end status={res['status']}"
                    + (f" reasons={res['fail_reasons']}" if res.get("fail_reasons") else "")
                    + (f" error={res['error'][:800]}" if "error" in res else ""))
            if res["status"] == "error":
                rc, blocked = 3, True
            elif not res["integrity_ok"]:
                rc, blocked = max(rc, 1), True
            elif res["status"] != "pass":
                rc = max(rc, 1)                       # eager PCC: recorded, not blocking (the traced phase re-judges)
    return rc, blocked


# ============================================================================ warm (the only captures)

def _warm_phase(ctx, report, out_path) -> None:
    """Design 3.2 step 6: ``port.warm(S_list)`` once (eager warm of every S, then one capture per S)."""
    port, w = ctx.port, report["warm"]
    left = [n for n in SHADOWED if n in vars(port)]
    if left:
        raise RuntimeError(f"wrappers left on the port before warm: {left}")
    w["status"] = "running"
    probe = WarmProbe(ctx, report, out_path)
    probe.install(port)
    t0 = time.perf_counter()
    try:
        port.warm(tuple(ctx.S_list))
    except KeyboardInterrupt:
        w["status"] = "interrupted"
        raise
    except Exception as e:  # noqa: BLE001 -- re-raised: main goes straight to the clean-up (rc 3)
        w["status"] = "error"
        w["error"] = f"{type(e).__name__}: {e}"[:4000]
        raise
    finally:
        probe.remove()
        w["s_total"] = round(time.perf_counter() - t0, 3)
    report["mem"]["after_warm"] = gd.memory_view(ctx.ttnn, ctx.dev, gd.MV4)
    captured = sorted(port._traces)
    graphs = {str(S): tr["graph"] for S, tr in port._traces.items()}
    w["captured"] = captured
    w["warm_run"] = {str(st["S"]): st["warm_run"] for st in w["steps"] if st["step"] == "capture"}
    w["warm_run_first_only"] = [w["warm_run"].get(str(S)) for S in ctx.S_list] == \
        [True] + [False] * (len(ctx.S_list) - 1)                                    # recorded, not a check
    checks = [gd._check("traces_live", captured, list(ctx.S_list), captured == list(ctx.S_list)),
              gd._check("traces_full_graph", graphs, "full", all(g == "full" for g in graphs.values()))]
    gd._finish_checks(w, checks)
    gd.write_json(out_path, report)
    ctx.log(f"warm end {w['s_total']:.2f} s: status {w['status']} captured {captured} warm_run {w['warm_run']}")


# ============================================================================ traced phase (the live window)

def _require_trace(port, S):
    """The live full-graph trace of S, or RuntimeError (no call made): ``__call__`` never reaches its slow path."""
    tr = port._traces.get(S)
    if tr is None or tr["graph"] != "full":
        raise RuntimeError(f"S={S}: no live full-graph trace (live {sorted(port._traces)}); no call made")
    return tr


def _e2e_call(ctx, images):
    """The main end-to-end window, statement for statement tt-vggt test_vggt.py:133-135."""
    port = ctx.port
    t0 = time.perf_counter()
    fin = port(images)
    t1 = time.perf_counter()
    return (t1 - t0) * 1e3, fin


def _decomposed_replay(ctx, images, S, tr):
    """One replay split into its parts (design 3.3); synchronize_device only between the parts."""
    port, ttnn, dev = ctx.port, ctx.ttnn, ctx.dev
    ta = time.perf_counter()
    tok = port.host_embed(images)
    tb = time.perf_counter()
    hin = port.host_input(tok)
    tc = time.perf_counter()
    ttnn.synchronize_device(dev)
    td_ = time.perf_counter()
    ttnn.copy_host_to_device_tensor(hin, tr["in"], cq_id=0)
    ttnn.synchronize_device(dev)
    te = time.perf_counter()
    ttnn.execute_trace(dev, tr["tid"], cq_id=0, blocking=False)
    tf = time.perf_counter()
    ttnn.synchronize_device(dev)
    tg = time.perf_counter()
    raw = port._read(tr["outs"])
    th = time.perf_counter()
    fin = port._finish(raw, images, S)
    ti = time.perf_counter()
    d = {"host_embed_ms": (tb - ta) * 1e3, "host_input_ms": (tc - tb) * 1e3, "upload_ms": (te - td_) * 1e3,
         "execute_dispatch_ms": (tf - te) * 1e3, "execute_ms": (tg - te) * 1e3, "read_ms": (th - tg) * 1e3,
         "finish_ms": (ti - th) * 1e3}
    d["sum_ms"] = (d["host_embed_ms"] + d["host_input_ms"] + d["upload_ms"] + d["execute_ms"] + d["read_ms"]
                   + d["finish_ms"])
    return {k: round(v, 4) for k, v in d.items()}, raw, tok, fin


def _traced_case(ctx, kind, S, data, res) -> None:
    import torch

    port, ttnn = ctx.port, ctx.ttnn
    images = data["images"]
    res["loadavg"] = [round(v, 2) for v in os.getloadavg()]
    apps, err = gd.gpu_compute_apps()
    res["gpu_compute_apps"] = apps if err is None else f"unknown: {err}"
    res["timing_valid"] = bool(res["loadavg"][0] <= gd.LOADAVG_MAX and not apps and err is None)
    res["tid"] = int(_require_trace(port, S)["tid"])
    ms, fin = _e2e_call(ctx, images)              # untimed warm-up call (test_vggt.py:129)
    res["warmup_ms"] = round(ms, 4)
    fins, e2e = [fin], []
    res["e2e_ms_all"] = e2e
    for i in range(ctx.runs):
        _require_trace(port, S)
        ms, fin = _e2e_call(ctx, images)
        e2e.append(round(ms, 4))
        fins.append(fin)
        ctx.log(f"case {kind} S={S} e2e {i + 1} {ms:.3f} ms")
    res["e2e_ms"] = min(e2e)
    data["first_timed"] = fins[1]
    res["repeat_identical"] = bool(all(_same4(f, fins[0]) for f in fins[1:]))
    res["trace_eq_eager_finished"] = _same4(fins[-1], data["fin0"])
    res["fin0_sha256"], res["first_timed_sha256"] = data["fin0_sha256"], _digest4(fins[1])   # host only, no window
    decomp, raw_eq, tok_eq = [], [], []
    res["decomp"] = decomp
    for i in range(ctx.decomp):
        tr = _require_trace(port, S)
        d, raw, tok, _ = _decomposed_replay(ctx, images, S, tr)
        decomp.append(d)
        raw_eq.append(gd._same(raw, data["raw0"]))
        tok_eq.append(bool(torch.equal(tok, data["tokens"])))
        ctx.log(f"case {kind} S={S} decomp {i + 1} {d}")
    res["trace_input_intact"] = bool(torch.equal(ttnn.to_torch(tr["in"]).float(), tok))   # no other trace ran since
    res["decomp_min"] = {k: min(d[k] for d in decomp) for k in DECOMP_FIELDS}
    res["e2e_minus_decomp_sum_ms"] = round(res["e2e_ms"] - res["decomp_min"]["sum_ms"], 4)
    res["trace_eq_eager_raw"] = bool(all(raw_eq))
    res["tokens_identical"] = bool(all(tok_eq))
    m = _output_metrics(ctx, fins[-1], data, S)
    res["metrics"] = m
    checks = _output_checks(m, blocking_shape=False)
    for name in ("repeat_identical", "trace_eq_eager_finished", "trace_eq_eager_raw", "tokens_identical",
                 "trace_input_intact"):
        checks.append(gd._check(name, res[name], True, res[name]))
    gd._finish_checks(res, checks)


def _traced_phase(ctx, sel, data, report, out_path) -> int:
    """Design 3.2 step 7: every case, S ascending; a failed check goes on, an exception stops the phase (rc 3)."""
    rc, stop = 0, False
    for kind, S in sel["cases"]:
        if stop:
            report["cases"].append({"kind": kind, "S": S, "status": "skipped"})
            continue
        res = {"kind": kind, "S": S, "status": "running"}
        report["cases"].append(res)
        gd.write_json(out_path, report)              # the running case's name on disk before its first replay
        ctx.log(f"case {kind} S={S} begin")
        try:
            _traced_case(ctx, kind, S, data[(kind, S)], res)
        except KeyboardInterrupt:
            res["status"] = "interrupted"
            raise
        except Exception as e:  # noqa: BLE001 -- recorded; the phase stops (rc 3)
            res["status"] = "error"
            res["error"] = f"{type(e).__name__}: {e}"[:4000]
            res["traceback"] = traceback.format_exc()[-4000:]
            rc, stop = 3, True
        finally:
            gd.write_json(out_path, report)
        ctx.log(f"case {kind} S={S} end status={res['status']} e2e_ms {res.get('e2e_ms')}"
                + (f" reasons={res['fail_reasons']}" if res.get("fail_reasons") else "")
                + (f" error={res['error'][:800]}" if "error" in res else ""))
        if res["status"] == "fail":
            rc = max(rc, 1)
    return rc


def _cross_s_round(ctx, sel, data, report, out_path) -> int:
    """Design 3.2 step 8: per S ascending, the first kind with S: one more ``port(images)`` (S = 1 runs after S = 4
    ran), bit-equal to that case's first timed output."""
    port, cross, rc = ctx.port, report["cross_s"], 0
    for S in ctx.S_list:
        kind = next(k for k, s in sel["cases"] if s == S)
        d = data[(kind, S)]
        e = {"kind": kind, "status": "running"}
        cross[str(S)] = e
        if "first_timed" not in d:
            e["status"] = "skipped"
            rc = max(rc, 1)
            continue
        _require_trace(port, S)
        fin = port(d["images"])
        e["identical"] = _same4(fin, d["first_timed"])
        e["status"] = "pass" if e["identical"] else "fail"
        rc = max(rc, 0 if e["identical"] else 1)
        gd.write_json(out_path, report)
        ctx.log(f"cross-S {kind} S={S}: identical {e['identical']}")
    return rc


def _cross_pair_plan(cases) -> list:
    """``(S, kind)`` of every step of ``CROSS_PAIR_SEQ``: the kinds that have S in this run, in case order, rotated per
    visit of S (the n-th visit takes kind n modulo their number), so the two back-to-back replays of one S get
    different inputs whenever S has two or more kinds."""
    kinds, visits, plan = {}, {}, []
    for k, S in cases:
        kinds.setdefault(S, []).append(k)
    for S in CROSS_PAIR_SEQ:
        n = visits.get(S, 0)
        visits[S] = n + 1
        plan.append((S, kinds[S][n % len(kinds[S])]))
    return plan


def _cross_pair_round(ctx, sel, data, report, out_path) -> int:
    """Step 8b, the pair round: the 17 ``port(images)`` of ``_cross_pair_plan`` back to back, each output bit-equal to
    the eager reference ``fin0`` of its own case.  Only with all four traces live (S list 1, 2, 3, 4), otherwise
    ``skipped`` (rc 0).  A differing output fails its step (rc 1) and the round goes on; an exception stops it (rc 3).
    The pairs covered are counted from the steps that replayed, not from the constant."""
    import torch

    port, pr = ctx.port, report["cross_pairs"]
    if ctx.S_list != list(gd.S_ALL):
        pr["status"] = "skipped"
        pr["reason"] = f"S list {ctx.S_list} != {list(gd.S_ALL)}: the pair round needs all four traces live"
        gd.write_json(out_path, report)
        ctx.log(f"cross pairs skipped: {pr['reason']}")
        return 0
    steps = []
    pr["status"], pr["steps"] = "running", steps
    rc, prev = 0, None
    for i, (S, kind) in enumerate(_cross_pair_plan(sel["cases"])):
        d = data[(kind, S)]
        res = {"i": i, "S": S, "prev_S": prev, "kind": kind, "status": "running"}
        steps.append(res)
        gd.write_json(out_path, report)              # the running step on disk before its replay
        try:
            _require_trace(port, S)
            fin = port(d["images"])
            res["identical"] = _same4(fin, d["fin0"])
            res["status"] = "pass" if res["identical"] else "fail"
        except KeyboardInterrupt:
            res["status"] = pr["status"] = "interrupted"
            raise
        except Exception as e:  # noqa: BLE001 -- recorded; the round stops (rc 3)
            res["status"] = "error"
            res["error"] = f"{type(e).__name__}: {e}"[:4000]
            res["traceback"] = traceback.format_exc()[-4000:]
        finally:
            gd.write_json(out_path, report)
        ctx.log(f"cross pair {i + 1}/{len(CROSS_PAIR_SEQ)} S {prev} -> {S} {kind}: {res['status']}"
                + (f" error={res['error'][:800]}" if "error" in res else ""))
        if res["status"] == "error":
            rc = 3
            break
        rc = max(rc, 0 if res["identical"] else 1)
        prev = S
    done = [s for s in steps if "identical" in s]
    pr["pairs"] = [[s["prev_S"], s["S"]] for s in done if s["prev_S"] is not None]
    pr["pairs_cover_4x4"] = sorted((a, b) for a, b in pr["pairs"]) == [(a, b) for a in ctx.S_list for b in ctx.S_list]
    same = [(a, b) for a, b in zip(done, done[1:]) if a["S"] == b["S"]]
    pr["same_s_pairs"] = len(same)
    pr["same_s_pairs_distinct_input"] = len([b for a, b in same if not torch.equal(
        data[(a["kind"], a["S"])]["images"], data[(b["kind"], b["S"])]["images"])])
    pr["all_identical"] = len(done) == len(CROSS_PAIR_SEQ) and all(s["identical"] for s in done)
    pr["status"] = "error" if rc == 3 else ("pass" if pr["all_identical"] and pr["pairs_cover_4x4"] else "fail")
    if pr["status"] == "fail":
        rc = max(rc, 1)
    gd.write_json(out_path, report)
    ctx.log(f"cross pairs end: {pr['status']} steps {len(steps)} pairs_cover_4x4 {pr['pairs_cover_4x4']} "
            f"same-S pairs with distinct inputs {pr['same_s_pairs_distinct_input']}/{pr['same_s_pairs']}")
    return rc


# ============================================================================ memory summary

def _derive_mem(report) -> dict:
    """Per-bank byte differences of the memory views (design 3.4 ``mem.derived``); None where a view is missing."""
    mem = report["mem"]
    out = {"eager_residue": _diff(_alloc(mem.get("after_eager_phase"), "DRAM"), _alloc(mem.get("after_weights"), "DRAM"))}
    trace_bytes, in_out = {}, {}
    prev = mem.get("after_eager_phase")
    for st in report["warm"].get("steps", []):
        if st["step"] == "capture":
            trace_bytes[str(st["S"])] = _diff(_alloc(st["mem"], "TRACE"), _alloc(prev, "TRACE"))
            in_out[str(st["S"])] = _diff(_alloc(st["mem"], "DRAM"), _alloc(prev, "DRAM"))
        prev = st["mem"]
    out["trace_bytes"], out["in_out_dram"] = trace_bytes, in_out
    warm, rel = mem.get("after_warm"), mem.get("after_release")
    out["trace_total"] = _diff(_alloc(warm, "TRACE"), _alloc(rel, "TRACE"))
    region = (warm or {}).get("TRACE") if isinstance(warm, dict) else None
    out["trace_region_per_bank"] = region.get("total_bytes_per_bank") if isinstance(region, dict) else None
    out["trace_fits"] = (None if None in (out["trace_total"], out["trace_region_per_bank"])
                         else bool(out["trace_total"] <= out["trace_region_per_bank"]))
    out["dram_four_traces"] = _alloc(warm, "DRAM")
    dram = (warm or {}).get("DRAM") if isinstance(warm, dict) else None
    out["dram_total"] = dram.get("total_bytes_per_bank") if isinstance(dram, dict) else None
    out["dram_headroom"] = _diff(out["dram_total"], out["dram_four_traces"])
    out["residual_after_release"] = _diff(_alloc(rel, "DRAM"), _alloc(mem.get("after_open"), "DRAM"))
    return out


# ============================================================================ main

def _run_all(ctx, sel, data, report, out_path) -> int:
    ttnn, dev = ctx.ttnn, ctx.dev
    with ctx.prog.phase("eager_phase"):
        rc, blocked = _eager_phase(ctx, sel, data, report, out_path)
    report["mem"]["after_eager_phase"] = gd.memory_view(ttnn, dev, gd.MV4)
    if blocked:
        report["warm"]["status"] = "skipped: eager phase " + ("error" if rc == 3 else "integrity check failed")
        report["cases"] += [{"kind": k, "S": S, "status": "skipped"} for k, S in sel["cases"]]
        gd.write_json(out_path, report)
        return rc
    with ctx.prog.phase("warm"):
        _warm_phase(ctx, report, out_path)
    if report["warm"]["status"] != "pass":
        rc = max(rc, 1)
    with ctx.prog.phase("traced_phase"):
        rc_t = _traced_phase(ctx, sel, data, report, out_path)
    if rc_t != 3:
        with ctx.prog.phase("cross_s"):
            rc_t = max(rc_t, _cross_s_round(ctx, sel, data, report, out_path))
        with ctx.prog.phase("cross_pairs"):
            rc_t = max(rc_t, _cross_pair_round(ctx, sel, data, report, out_path))
    report["mem"]["after_replays"] = gd.memory_view(ttnn, dev, gd.MV4)
    gd.write_json(out_path, report)
    return 3 if rc_t == 3 else max(rc, rc_t)


def main(argv=None) -> int:
    args = parse_args(argv)
    apps = []
    why = td.refuse_reason(os.environ) or gd.check_guarded()
    if why is None:
        apps, err = gd.gpu_compute_apps()
        if err is not None:
            why = f"cannot check the GPU (nvidia-smi): {err}"
        elif apps:
            why = f"GPU busy, compute apps: {apps} (no GPU job while the board runs)"
    out_path = gd._out_path(args)
    if why is None and out_path is None:
        why = "no --out and BOARD_LOGS / BOARD_RUN_NAME unset"
    if why is not None:
        print(f"[p4e] refusing (rc 2, device not opened): {why}", flush=True)
        return 2

    if signal.getsignal(signal.SIGINT) == signal.SIG_IGN:
        # an inherited SIG_IGN would make the watchdog's SIGINT ineffective (golden_driver.py, 2026-12-06)
        signal.signal(signal.SIGINT, signal.default_int_handler)
        print("[p4e] SIGINT was ignored at start (inherited); default handler restored", flush=True)
    prog = Progress()
    report = {
        "schema": SCHEMA, "argv": sys.argv if argv is None else argv,
        "start": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "end": None, "exit_code": None, "interrupted": False,
        "all_ok": False, "git": gd._git_info(),
        "env": {k: v for k, v in sorted(os.environ.items()) if k.startswith(gd.ENV_PREFIXES)},
        "host": {"cpu_count": os.cpu_count(), "loadavg_start": list(os.getloadavg()), "gpu_compute_apps": apps},
        "phases_s": prog.phases, "runs": args.runs, "instr": args.instr, "decomp": args.decomp, "attn_arg": args.attn,
        "mem": {},
        "eager": [], "warm": {"status": "pending", "steps": []}, "cases": [], "cross_s": {},
        "cross_pairs": {"status": "pending"},
    }
    rc = 2
    ttnn = dev = port = ctx = None
    data = {}
    model = None
    n_cases, n_S = None, None
    try:
        gd._add_paths()
        gd.allow_ptrace()
        import torch

        from models.demos.vggt_omega import metrics
        from models.demos.vggt_omega.reference import golden_io as gio
        from models.demos.vggt_omega.tt import omega_constants as K
        from models.demos.vggt_omega.tt import omega_host
        from models.demos.vggt_omega.tt import omega_tables as tables
        from models.demos.vggt_omega.tt import ttnn_vggt_omega as tvo   # no module-level import ttnn (its docstring)

        torch.set_grad_enabled(False)
        report["host"]["torch_threads"] = torch.get_num_threads()
        order = K.resolve_order(None)
        report["order"] = order

        # ---- refusals and host work first (nothing touches the device before it is done)
        try:
            sel = select_cases(args, gio)
            n_cases, n_S = len(sel["cases"]), len(sel["S_list"])
            impl, report["stage1"] = td.load_impl(args)
            why = knob_refusal(tvo.FusedConfig, tables, args.attn)
            if why is None and tuple(gio.OUT_KEYS) != OUTPUTS:
                why = f"golden_io.OUT_KEYS {gio.OUT_KEYS} != {OUTPUTS}"
            if why is not None:
                raise gd.Refusal(why)
            tpath = os.path.join(gio.GOLDEN_ROOT, "targets.json")
            if not os.path.isfile(tpath):
                raise gd.Refusal(f"{tpath} missing")
            for kind, S in sel["cases"]:
                path = gio.case_path(kind, S, "fp32")
                if not os.path.isfile(path):
                    raise gd.Refusal(f"golden case missing: {path}")
            ckpt = omega_host.ckpt_path()
            if not os.path.isfile(ckpt):
                raise gd.Refusal(f"checkpoint missing: {ckpt}")
        except gd.Refusal as e:
            print(f"[p4e] refusing (rc 2, device not opened): {e}", flush=True)
            return 2
        with open(tpath) as f:
            targets_json = json.load(f)
        targets = targets_json["min_over_cases_pcc64"]
        report["targets"] = {"line": targets, "line_all": targets_json.get("min_over_all_cases_pcc64")}
        found = tuple(gio.kinds())
        report["scenes"] = {"kinds_found": list(found), "s_values": {k: list(gio.s_values(k)) for k in found},
                            "manifest_scenes": {k: list(v) for k, v in gio.scenes().items()},
                            "cases": [[k, S] for k, S in sel["cases"]],
                            "absent_pending": [s for s in PENDING_SCENES if s not in found]}
        prog.log(f"scenes: kinds found {list(found)}, cases {report['scenes']['cases']}, "
                 f"absent (pending, not an error) {report['scenes']['absent_pending']}")
        st = os.stat(ckpt)
        report["ckpt"] = {"path": ckpt, "size": st.st_size, "mtime": st.st_mtime}
        with prog.phase("golden_load"):
            for kind, S in sel["cases"]:
                data[(kind, S)] = load_case_data(kind, S, K, tables, gio, order, targets_json)
        with prog.phase("model_load"):
            model = omega_host.load_model(ckpt)
        with prog.phase("host_tokens"):
            for (kind, S), d in data.items():
                t1 = omega_host.backbone_input_tokens(model, d["images"], order).contiguous()
                t2 = omega_host.backbone_input_tokens(model, d["images"], order)
                d["tokens"], d["tokens_deterministic"] = t1, bool(torch.equal(t1, t2))
                d["host_embed_vs_golden"] = gd.compare("host_embed", t1, d.pop("bb_ref"), metrics=metrics)
        gd.write_json(out_path, report)

        # ---- the device
        rc = 3
        with prog.phase("import"):
            import ttnn
        ttnn.CONFIG.throw_exception_on_fallback = True
        # a SIGINT during the C++ open_device is held until `dev` is bound, then raised here (golden_driver.py)
        held = []
        prev_int = signal.signal(signal.SIGINT, lambda signum, frame: held.append(signum))
        try:
            with prog.phase("open_device"):
                dev = ttnn.open_device(device_id=0, l1_small_size=EXPECTED_L1_SMALL,
                                       trace_region_size=EXPECTED_TRACE_REGION)
        finally:
            signal.signal(signal.SIGINT, prev_int)
        if held:
            raise KeyboardInterrupt
        g = dev.compute_with_storage_grid_size()
        report["device"] = {"arch": str(dev.arch()), "grid": [int(g.x), int(g.y)], "l1_small_size": EXPECTED_L1_SMALL,
                            "trace_region_size": EXPECTED_TRACE_REGION}
        report["mem"]["after_open"] = gd.memory_view(ttnn, dev, gd.MV4)
        gd.write_json(out_path, report)
        with prog.phase("upload_weights"):
            port = tvo.TtVggtOmega(model, dev, tvo.FusedConfig(fused_env(args.attn)), parts=tvo.PARTS, stage1=impl)
        report["parts"] = list(tvo.PARTS)
        report["knobs"] = port.cfg.as_dict()
        report["mem"]["after_weights"] = gd.memory_view(ttnn, dev, gd.MV4)
        a0, a1 = _alloc(report["mem"]["after_open"], "DRAM"), _alloc(report["mem"]["after_weights"], "DRAM")
        report["mem"]["weights_mib_per_bank"] = (a1 - a0) / 2 ** 20 if None not in (a0, a1) else None
        gd.write_json(out_path, report)
        ctx = gd.Ctx(ttnn, dev, port, K, tables, metrics, prog.log, targets=targets, n_timed=args.runs,
                     n_instr=args.instr)
        ctx.prog, ctx.runs, ctx.decomp = prog, args.runs, args.decomp
        ctx.caches, ctx.S_list = tvo.CACHE_KEYS, list(sel["S_list"])
        rc = _run_all(ctx, sel, data, report, out_path)
    except KeyboardInterrupt:
        rc = 130
        report["interrupted"] = True
        print("[p4e] KeyboardInterrupt (watchdog SIGINT): releasing the traces, closing the device", flush=True)
    except Exception as e:  # noqa: BLE001 -- recorded; the device is closed below
        rc = 3 if rc != 2 else 2
        report["error"] = f"{type(e).__name__}: {e}"[:4000]
        report["traceback"] = traceback.format_exc()[-4000:]
        print(f"[p4e] ERROR {report['error'][:800]}", flush=True)
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)   # the clean-up below must reach close_device
        cleanup = []
        ctx = None
        if dev is not None:
            try:
                ttnn.synchronize_device(dev)            # a replay still running (SIGINT after execute_trace) ends first
            except Exception as e:  # noqa: BLE001 -- recorded; the release, memory view and close still run
                cleanup.append(f"synchronize_device: {type(e).__name__}: {e}")
        if port is not None:
            try:
                report["released"] = port.release()     # every live trace, then every device tensor
            except Exception as e:  # noqa: BLE001
                cleanup.append(f"port.release: {type(e).__name__}: {e}")
        if dev is not None:
            report["mem"]["after_release"] = gd.memory_view(ttnn, dev, gd.MV4)   # device still open
        port = model = None
        data = None
        gc.collect()
        if dev is not None:
            try:
                with prog.phase("close_device"):
                    ttnn.close_device(dev)
                prog.log("device closed")
            except Exception as e:  # noqa: BLE001
                cleanup.append(f"close_device: {type(e).__name__}: {e}")
            dev = None
        if "after_open" in report["mem"]:
            try:
                report["mem"]["derived"] = _derive_mem(report)
            except Exception as e:  # noqa: BLE001 -- a record only; the clean-up must finish
                report["mem"]["derived"] = {"error": f"{type(e).__name__}: {e}"[:500]}
        if cleanup:
            report["cleanup_errors"] = cleanup
            if rc == 0:
                rc = 3
        report["end"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        report["exit_code"] = rc
        eager_ok = len(report["eager"]) == n_cases and all(c.get("status") == "pass" for c in report["eager"])
        cases_ok = len(report["cases"]) == n_cases and all(c.get("status") == "pass" for c in report["cases"])
        cross_ok = len(report["cross_s"]) == n_S and all(v.get("identical") is True for v in report["cross_s"].values())
        cp = report["cross_pairs"]
        pairs_ok = cp.get("status") == "skipped" or (
            len(cp.get("steps", [])) == len(CROSS_PAIR_SEQ) and all(s.get("identical") is True for s in cp["steps"])
            and cp.get("pairs_cover_4x4") is True)
        report["all_ok"] = bool(rc == 0 and not cleanup and eager_ok and report["warm"].get("status") == "pass"
                                and cases_ok and cross_ok and pairs_ok)
        if out_path is not None and ("device" in report or report["interrupted"] or "error" in report):
            try:
                gd.write_json(out_path, report)
                prog.log(f"wrote {out_path}")
            except Exception as e:  # noqa: BLE001
                print(f"[p4e] could not write {out_path}: {type(e).__name__}: {e}", flush=True)
    for c in report["eager"]:
        prog.log(f"summary eager {c.get('kind')} S={c.get('S')}: {c.get('status')} eager_ms {c.get('eager_ms')} "
                 f"repeat_identical {c.get('repeat_identical')} input_intact {c.get('input_intact')} "
                 f"reasons {c.get('fail_reasons')}")
    prog.log(f"summary warm: {report['warm'].get('status')} captured {report['warm'].get('captured')}")
    for c in report["cases"]:
        mm = {k: v.get("pcc64") for k, v in (c.get("metrics") or {}).items() if k != "_per_frame"}
        prog.log(f"summary case {c.get('kind')} S={c.get('S')}: {c.get('status')} e2e_ms {c.get('e2e_ms')} pcc64 {mm} "
                 f"checks failed {c.get('fail_reasons')}")
    prog.log(f"summary cross_s {report['cross_s']}")
    cp = report["cross_pairs"]
    if cp.get("status") not in ("pending", "skipped"):        # the round ran (a skipped one leaves the log as before)
        bad = [[s["i"], s["prev_S"], s["S"], s["kind"], s["status"]] for s in cp.get("steps", [])
               if s.get("identical") is not True]
        prog.log(f"summary cross_pairs: {cp['status']} steps {len(cp.get('steps', []))}/{len(CROSS_PAIR_SEQ)} "
                 f"pairs_cover_4x4 {cp.get('pairs_cover_4x4')} same-S pairs with distinct inputs "
                 f"{cp.get('same_s_pairs_distinct_input')}/{cp.get('same_s_pairs')} not identical [i, prev_S, S, kind, "
                 f"status] {bad}")
    prog.log(f"exit {rc}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
