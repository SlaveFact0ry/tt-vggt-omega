"""P-2 item 3 trace driver for the VGGT-Omega port on the p150a: per S, eager runs of a head-less sub-graph, then
one trace of it (captured with the user's stage-1 module), replayed and released.

Start it ONLY through the watchdog (board lock, ``tt-smi -s`` check, separate session, SIGINT/SIGTERM only); run
any other way it refuses before ``import ttnn``:

    port/device/board_run.sh <name> <limit_s> --wait 30 --logs port/results/P-2_device --owner agent-P2 -- \\
      port/device/trace_driver.py --graph {agg,bbagg} [--kind synthetic,real] [--S 1,2,3,4]
         [--impl-path port/stage1/user_impl.py] [--impl-sha256 HEXPREFIX] [--replays 5] [--out PATH]

Graphs (``TtVggtOmega.GRAPHS``): the persistent input is fp32 ROW_MAJOR in port order, the outputs are
``cache_04/11/17/23`` (S, 689, 2048) fp32.
  agg    golden ``agg_tokens_in`` -> input tilize -> ``_aggregator`` (24 frame + 19 global + 5 user register_stage)
  bbagg  golden ``bb_tokens_in``  -> input tilize -> ``_backbone`` -> user ``assemble`` -> ``_aggregator``

Per S, ascending, in one process (at most one trace is live at any time):
  1. eager, per kind: run 0 warm (bbagg: assemble taps; agg: compared with ``run_stage("aggregator")``), runs 1-3
     timed, runs 4-6 instr (``TraceStageClock``); every output bit-equal to run 0, the input intact, pcc64 >= 0.99
     for the 4 caches and camera_and_register_tokens against the golden (port order);
  2. an eager case that is not ``pass``: no capture, the remaining S are skipped;
  3. ``port._capture(S, graph=...)``: the class owns begin / end, the SIGINT deferral and the clean-up of a failed
     capture;
  4. ``--replays`` rounds over the kinds (interleaved): copy_host_to_device_tensor -> execute_trace (timed) -> read;
     every replay bit-equal to the eager output and to the first replay of its kind; the trace input intact;
  5. ``port._release_trace(S)`` in a ``finally``; DRAM / TRACE memory views around the trace.
While a trace is live the driver issues only copy_host_to_device_tensor, execute_trace, synchronize_device, to_torch
and get_memory_view (``_live_window``): no graph code, no device allocation.

JSON schema ``p2-trace/1``, rewritten atomically after every case and every trace entry.  Exit codes as
golden_driver.py: 0 every case and trace passed; 1 a check failed (the remaining S skipped); 2 refused before
``import ttnn``; 3 exception after ``import ttnn`` (the device is closed in ``finally``); 130 KeyboardInterrupt (the
watchdog's SIGINT; ``interrupted: true``).
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import importlib.util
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

R = gd.R
SCHEMA = "p2-trace/1"
GRAPHS = ("agg", "bbagg")
PARTS = {"agg": ("aggregator",), "bbagg": ("backbone", "aggregator")}
STAGE1_LABEL = "user (port/stage1/RESULT.md)"
DEFAULT_IMPL = os.path.join("port", "stage1", "user_impl.py")
PLACEHOLDER = os.path.join(R, "models", "demos", "vggt_omega", "tt", "placeholder_stage1.py")
REFUSED_ENV = ("TT_METAL_TRACE_ALLOC_TRACKING",)
TARGET_SCOPE = {"agg": "agg: golden aggregator input", "bbagg": "bbagg: golden backbone input"}
SHADOWED = ("_block", "_ln32", "_register_stage", "_assemble")


# ============================================================================ arguments and refusals

def parse_args(argv):
    ap = argparse.ArgumentParser(
        prog="trace_driver.py",
        description="P-2 item 3 trace driver (agg / bbagg sub-graph traces). Start it through port/device/board_run.sh.")
    ap.add_argument("--graph", required=True, choices=GRAPHS,
                    help="agg: golden aggregator input -> aggregator; bbagg: golden backbone input -> backbone -> "
                         "assemble -> aggregator")
    ap.add_argument("--kind", default="synthetic,real", help="comma-separated golden kinds (synthetic, real)")
    ap.add_argument("--S", default="1,2,3,4", help="comma-separated frame counts (subset of 1,2,3,4; run ascending)")
    ap.add_argument("--impl-path", default=DEFAULT_IMPL, help="the user's stage-1 module (repo-relative or absolute)")
    ap.add_argument("--impl-sha256", default=None, help="required prefix (>= 8 hex digits) of the module's sha256")
    ap.add_argument("--replays", type=int, default=5, help="execute_trace rounds per S (each round: every kind)")
    ap.add_argument("--out", default=None, help="JSON path (default $BOARD_LOGS/$BOARD_RUN_NAME.json)")
    args = ap.parse_args(argv)

    args.kinds = gd._csv(args.kind)
    if not args.kinds or any(k not in gd.KINDS for k in args.kinds) or len(set(args.kinds)) != len(args.kinds):
        ap.error(f"--kind {args.kind!r}: expected distinct values from {gd.KINDS}")
    try:
        S_list = [int(s) for s in gd._csv(args.S)]
    except ValueError:
        ap.error(f"--S {args.S!r}: expected comma-separated integers")
    if not S_list or any(s not in gd.S_ALL for s in S_list) or len(set(S_list)) != len(S_list):
        ap.error(f"--S {args.S!r}: expected distinct values from {gd.S_ALL}")
    args.S_list = sorted(S_list)              # hang-risk order: S ascending, S=4 last
    if args.replays < 1:
        ap.error("--replays must be >= 1")
    if args.impl_sha256 is not None:
        h = args.impl_sha256.strip().lower()
        if len(h) < 8 or len(h) > 64 or any(c not in "0123456789abcdef" for c in h):
            ap.error(f"--impl-sha256 {args.impl_sha256!r}: expected 8 to 64 hex digits")
        args.impl_sha256 = h
    args.impl_abs = args.impl_path if os.path.isabs(args.impl_path) else os.path.join(R, args.impl_path)
    return args


def refuse_reason(environ):
    """golden_driver's environment refusals, plus TT_METAL_TRACE_ALLOC_TRACKING (its ``execute_trace`` wrapper runs
    ``gc.collect()`` before every replay, inside the timing window)."""
    why = gd.refuse_reason(environ)
    if why is None:
        bad = [k for k in REFUSED_ENV if environ.get(k)]
        if bad:
            why = f"{bad} set: its execute_trace wrapper runs gc.collect() inside the replay timing window"
    return why


def load_impl(args):
    """(module, JSON record) of the user's stage-1 file, loaded as ``stage1_user_impl`` (the harness pattern) only
    after the checks; Refusal when it is missing, is the placeholder, does not match ``--impl-sha256`` or lacks a
    callable ``assemble`` / ``register_stage``."""
    path = os.path.abspath(args.impl_abs)
    if not os.path.isfile(path):
        raise gd.Refusal(f"stage-1 module missing: {path}")
    if os.path.samefile(path, PLACEHOLDER):
        raise gd.Refusal(f"{path} is the 자리 구현 (placeholder): this driver traces the user's stage-1 module only")
    with open(path, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    if args.impl_sha256 is not None and not sha.startswith(args.impl_sha256):
        raise gd.Refusal(f"{path}: sha256 {sha} does not start with --impl-sha256 {args.impl_sha256}")
    spec = importlib.util.spec_from_file_location("stage1_user_impl", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for name in ("assemble", "register_stage"):
        if not callable(getattr(mod, name, None)):
            raise gd.Refusal(f"{path} has no callable {name}(...) (see port/stage1/user_impl_template.py)")
    return mod, {"label": STAGE1_LABEL, "path": os.path.relpath(path, R), "sha256": sha,
                 "mtime": os.stat(path).st_mtime}


def load_golden(graph, kind, S, K, tables) -> dict:
    """Host tensors of one case: the graph's input and the references, in port order (camera_and_register_tokens as
    the golden: upstream order inside the special block).  Refusal when the golden case file is missing."""
    from models.demos.vggt_omega.reference import golden_io as gio

    path = gio.case_path(kind, S, "fp32")
    if not os.path.isfile(path):
        raise gd.Refusal(f"golden case missing: {path}")
    order = K.resolve_order(None)
    caches = [f"cache_{i:02d}" for i in K.CACHE_LAYERS]
    keys = (*caches, "camera_and_register_tokens", "agg_tokens_in") + (
        ("bb_tokens_in", "bb_out_norm") if graph == "bbagg" else ())
    g = gio.load_case(kind, S, "fp32", keys=keys, mmap=False)

    def bb(t):
        return tables.to_port_order(t.float(), K.BB_N_SPECIAL, order).contiguous()

    def agg(t):
        return tables.to_port_order(t.float(), K.AGG_N_SPECIAL, order).contiguous()

    refs = {k: agg(g[k]) for k in caches}
    refs["camera_and_register_tokens"] = g["camera_and_register_tokens"].float().contiguous()
    if graph == "agg":
        x = agg(g["agg_tokens_in"])
    else:
        x = bb(g["bb_tokens_in"])
        refs["bb_out_norm"] = bb(g["bb_out_norm"])
        refs["agg_tokens_in"] = agg(g["agg_tokens_in"])
    return {"golden": path, "order": order, "x": x, "refs": refs}


# ============================================================================ helpers

class Progress(gd.Progress):
    """``[p2t +<elapsed_s>] ...`` lines on stdout (the watchdog log); ``phase`` records ``phases_s``."""

    def log(self, msg: str) -> None:
        print(f"[p2t +{time.perf_counter() - self.t0:.1f}] {msg}", flush=True)


class TraceStageClock(gd.StageClock):
    """Per-kind breakdown of one instr run (``gd.StageClock`` with the sub-graph's wrapped methods; ``result`` is
    inherited: ``{kinds..., glue, total}``).  ``_block`` is classified by ``id(p)``."""

    WRAPPED = {"agg": ("_block", "_register_stage"), "bbagg": ("_block", "_ln32", "_assemble", "_register_stage")}
    NAMED = {"_ln32": "final_ln", "_assemble": "assemble", "_register_stage": "register"}

    def install(self, port, stage) -> None:
        self.stage, self.acc, self.frames, self.depth = stage, {}, [], 0
        block_kind = {}
        for attr, kind in (("dino_blocks", "backbone"), ("frame_blocks", "frame"), ("inter_blocks", "global")):
            for p in getattr(port, attr, ()):
                block_kind[id(p)] = kind

        def kind_of(name, args, kw):
            if name == "_block":
                return block_kind.get(id(gd._arg(args, kw, 1, "p")), "other_block")
            return self.NAMED[name]

        self._shadow = gd._Shadow(port)
        try:
            for name in self.WRAPPED[stage]:
                self._shadow.set(name, self._wrap(getattr(port, name), name, kind_of))
        except BaseException:
            self.remove()
            raise


def _compare(ctx, name, got, ref, **kw):
    return gd.compare(name, got, ref, targets=ctx.targets, metrics=ctx.metrics, **kw)


def _cache_metrics(ctx, S, raw, refs) -> dict:
    """gd.compare of the 4 caches and of camera_and_register_tokens (cache_23's special rows) with the golden."""
    m = {k: _compare(ctx, k, raw[k], refs[k]) for k in ctx.caches}
    sr = ctx.K.agg_special_rows(ctx.port.order)
    cart = raw[ctx.caches[-1]][:, sr.start:sr.stop].reshape(1, S, len(sr), -1)
    m["camera_and_register_tokens"] = _compare(ctx, "camera_and_register_tokens", cart,
                                               refs["camera_and_register_tokens"],
                                               target_key="camera_and_register_tokens")
    m["camera_and_register_tokens"]["target_scope"] = TARGET_SCOPE[ctx.graph]
    return m


def _diff(a, b):
    return (a - b) if a is not None and b is not None else None


# ============================================================================ one eager case

def _eager_run(ctx, fn, x_dev, S, i, label):
    """One run on the persistent input (already on the device): sync, t0, call, t_ret, sync, t1; then read + free."""
    port, ttnn, dev = ctx.port, ctx.ttnn, ctx.dev
    ctx.log(f"run {i} {label} begin")
    ttnn.synchronize_device(dev)
    t0 = time.perf_counter()
    outs = fn(x_dev, S)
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


def _eager_case(ctx, kind, S, data, res, keep) -> None:
    import torch

    port, ttnn, dev, g = ctx.port, ctx.ttnn, ctx.dev, ctx.graph
    fn, _ = port._graph_entry(g)
    x_host = data["x"]
    host_in = port.host_input(x_host)
    x_dev = ttnn.to_device(host_in, dev)          # persistent eager input: the spec of the trace input
    taps = {}
    try:
        ctx.log("run 0 warm begin")
        shadow = gd._Shadow(port)
        try:
            if g == "bbagg":
                orig = port._assemble

                def assemble(x, S_):
                    out = orig(x, S_)
                    taps["bb_norm"] = ttnn.to_torch(x).float()
                    taps["agg_tokens"] = ttnn.to_torch(out).float()
                    return out
                shadow.set("_assemble", assemble)
            t0 = time.perf_counter()
            outs = fn(x_dev, S)
            ttnn.synchronize_device(dev)
            try:
                raw0 = port._read(outs)
            finally:
                port._free(*port._flat_outs(outs))
            outs = None
            first = time.perf_counter() - t0
        finally:
            shadow.remove()
        ctx.log(f"run 0 warm end {first * 1e3:.1f}")
        res["first_call_s"] = round(first, 3)
        if g == "agg":
            res["same_as_run_stage"] = gd._same(raw0, port.run_stage("aggregator", {"agg_tokens": x_host}, S))

        res["loadavg"] = [round(v, 2) for v in os.getloadavg()]
        apps, err = gd.gpu_compute_apps()
        res["gpu_compute_apps"] = apps if err is None else f"unknown: {err}"
        res["timing_valid"] = bool(res["loadavg"][0] <= gd.LOADAVG_MAX and not apps and err is None)
        same, eager, dispatch, instr = [], [], [], []
        i = 0
        for _ in range(ctx.n_timed):
            i += 1
            ms, dms, raw = _eager_run(ctx, fn, x_dev, S, i, "timed")
            eager.append(round(ms, 4))
            dispatch.append(round(dms, 4))
            same.append(gd._same(raw, raw0))
        for _ in range(ctx.n_instr):
            i += 1
            clock = TraceStageClock(ttnn, dev)
            clock.install(port, g)
            try:
                ms, _, raw = _eager_run(ctx, fn, x_dev, S, i, "instr")
            finally:
                clock.remove()
            instr.append(clock.result(ms))
            same.append(gd._same(raw, raw0))
        raw = None
        res["eager_ms_all"], res["dispatch_ms_all"] = eager, dispatch
        res["eager_ms"] = min(eager) if eager else None
        if instr:
            best = min(instr, key=lambda b: b["total"])
            res["breakdown_ms"] = {**{k: v for k, v in best.items() if k != "total"},
                                   "instr_total_all": [b["total"] for b in instr]}
            res["sync_overhead_ms"] = round(best["total"] - res["eager_ms"], 4) if eager else None
        res["repeat_identical"] = bool(all(same))
        res["repeat_identical_all"] = same
        res["input_intact"] = bool(torch.equal(ttnn.to_torch(x_dev).float(), x_host))
    finally:
        port._free(x_dev)

    refs = data["refs"]
    m = _cache_metrics(ctx, S, raw0, refs)
    for v in m.values():
        v["checked"] = True
    res["metrics"] = m
    if g == "bbagg":
        bp, ap = ctx.K.bb_patch_rows(port.order), ctx.K.agg_patch_rows(port.order)
        if taps:
            res["taps"] = {
                "bb_norm_patch": _compare(ctx, "bb_norm_patch", taps["bb_norm"], refs["bb_out_norm"], rows=bp),
                "agg_tokens": _compare(ctx, "agg_tokens", taps["agg_tokens"], refs["agg_tokens_in"]),
                "assemble_patch_rows_exact": gd.torch_equal(taps["agg_tokens"][:, ap.start:ap.stop],
                                                            taps["bb_norm"][:, bp.start:bp.stop])}
        else:
            res["taps"] = {"error": "assemble was not called in run 0"}
    checks = []
    for name, v in m.items():
        checks.append(gd._check(f"{name}.shape", v["shape"], v["ref_shape"], v["shape_ok"]))
        checks.append(gd._check(f"{name}.finite", v["finite"], True, v["finite"]))
        checks.append(gd._check(f"{name}.pcc", {"pcc": v["pcc"], "pcc64": v["pcc64"]}, gd.MANDATORY_PCC,
                                v["mandatory_ok"], v["mandatory_reason"]))
    checks.append(gd._check("repeat_identical", res["repeat_identical"], True, res["repeat_identical"]))
    checks.append(gd._check("input_intact", res["input_intact"], True, res["input_intact"]))
    gd._finish_checks(res, checks)
    keep[kind] = {"raw0": raw0, "host_in": host_in, "x": x_host, "refs": refs}


def run_case(ctx, kind, S, data, keep) -> dict:
    """One eager case (design 3.4 step 3).  Never raises an Exception (``status: error`` + traceback);
    KeyboardInterrupt propagates.  Every device tensor it creates is freed before it returns."""
    res = {"kind": kind, "S": S, "golden": data["golden"], "status": "running"}
    try:
        _eager_case(ctx, kind, S, data, res, keep)
    except Exception as e:  # noqa: BLE001 -- recorded; run_S stops this S (rc 3)
        res["status"] = "error"
        res["error"] = f"{type(e).__name__}: {e}"[:4000]
        res["traceback"] = traceback.format_exc()[-4000:]
        ctx.log(f"case {kind} S={S} ERROR {res['error'][:800]}")
    return res


# ============================================================================ one S: eager cases, then the trace

def _live_window(ctx, S, entry, keep, call_s, report, out_path) -> None:
    """Everything that runs while the trace of S is live (design 3.4 step 6).  Device calls: copy_host_to_device_tensor,
    execute_trace, synchronize_device, to_torch (``port._read``) and get_memory_view (``gd.memory_view``) only -- no
    graph code, no device allocation (CONTEX §10).  ``test_trace_driver_host.test_driver_source_contract`` pins it.
    The JSON is rewritten before the first replay and after every round, so a run stopped by SIGTERM keeps them."""
    import torch

    port, ttnn, dev, kinds = ctx.port, ctx.ttnn, ctx.dev, ctx.kinds
    tr = port._traces[S]
    entry["capture"] = {k: round(v, 4) for k, v in tr["t"].items()}
    entry["capture"]["call_s"] = round(call_s, 4)
    entry["tid"] = int(tr["tid"])
    entry["mem"]["trace_live"] = gd.memory_view(ttnn, dev, gd.MV4)
    ctx.log(f"capture S={S} {ctx.graph} end: tid {entry['tid']} {entry['capture']}")
    up, rep, disp = {k: [] for k in kinds}, {k: [] for k in kinds}, {k: [] for k in kinds}
    same_eager, same_first, first, metrics = {k: [] for k in kinds}, {k: [] for k in kinds}, {}, {}
    entry["upload_ms_all"], entry["replay_ms_all"], entry["replay_dispatch_ms_all"] = up, rep, disp   # filled in place
    entry["replay_identical_all"] = same_eager
    gd.write_json(out_path, report)
    for r in range(ctx.replays):
        for kind in kinds:
            t0 = time.perf_counter()
            ttnn.copy_host_to_device_tensor(keep[kind]["host_in"], tr["in"], cq_id=0)
            ttnn.synchronize_device(dev)
            up[kind].append(round((time.perf_counter() - t0) * 1e3, 4))
            ctx.log(f"replay {r} {kind} begin")
            ttnn.synchronize_device(dev)
            t0 = time.perf_counter()
            ttnn.execute_trace(dev, tr["tid"], cq_id=0, blocking=False)
            t_ret = time.perf_counter()
            ttnn.synchronize_device(dev)
            t1 = time.perf_counter()
            rep[kind].append(round((t1 - t0) * 1e3, 4))
            disp[kind].append(round((t_ret - t0) * 1e3, 4))
            ctx.log(f"replay {r} {kind} end {rep[kind][-1]:.3f}")
            raw = port._read(tr["outs"])
            same_eager[kind].append(gd._same(raw, keep[kind]["raw0"]))
            if kind not in first:
                first[kind] = raw
                if not same_eager[kind][-1]:       # host-only diagnosis of the first mismatching replay
                    metrics[kind] = _cache_metrics(ctx, S, raw, keep[kind]["refs"])
            same_first[kind].append(gd._same(raw, first[kind]))
            raw = None
        gd.write_json(out_path, report)
    entry["replay_ms"] = {k: min(v) for k, v in rep.items()}
    entry["replay_identical"] = {k: bool(all(v)) for k, v in same_eager.items()}
    entry["replay_repeat_identical"] = {k: bool(all(v)) for k, v in same_first.items()}
    if metrics:
        entry["replay_metrics"] = metrics
    entry["trace_input_intact"] = bool(torch.equal(ttnn.to_torch(tr["in"]).float(), keep[kinds[-1]]["x"]))
    entry["mem"]["after_replays"] = gd.memory_view(ttnn, dev)["DRAM"]


def run_S(ctx, S, cases, report, out_path) -> dict:
    """One S (design 3.4): the eager cases of every kind, then capture -> replays -> release.  An Exception is
    recorded (``status: error``); a KeyboardInterrupt marks the entry ``interrupted`` and propagates."""
    port, ttnn, dev = ctx.port, ctx.ttnn, ctx.dev
    entry = {"S": S, "graph": ctx.graph, "status": "running", "kinds": list(ctx.kinds), "mem": {}}
    report["traces"].append(entry)
    keep = {}
    try:
        if port._traces:
            raise RuntimeError(f"live trace(s) {sorted(port._traces)} before S={S}: every trace is released first")
        entry["mem"]["before"] = gd.memory_view(ttnn, dev)["DRAM"]
        port._prepare(S)
        done = []
        for kind in ctx.kinds:
            if any(c["status"] != "pass" for c in done):
                report["cases"].append({"kind": kind, "S": S, "status": "skipped"})
                continue
            ctx.log(f"case {kind} S={S} begin")
            try:
                res = run_case(ctx, kind, S, cases[(kind, S)], keep)
            except KeyboardInterrupt:
                report["cases"].append({"kind": kind, "S": S, "status": "interrupted"})
                raise
            cases[(kind, S)] = None            # host tensors of a finished case: what the replays need is in keep
            report["cases"].append(res)
            done.append(res)
            gd.write_json(out_path, report)
            ctx.log(f"case {kind} S={S} end status={res['status']}"
                    + (f" reasons={res['fail_reasons']}" if res.get("fail_reasons") else ""))
        if any(c["status"] != "pass" for c in done):
            entry["status"] = ("error" if any(c["status"] == "error" for c in done)
                               else "skipped: eager checks failed")
            return entry
        entry["mem"]["after_eager"] = gd.memory_view(ttnn, dev)["DRAM"]
        left = [n for n in SHADOWED if n in vars(port)]
        if left:
            raise RuntimeError(f"wrappers left on the port before the capture: {left}")
        ctx.log(f"capture S={S} {ctx.graph} begin")
        t_call = time.perf_counter()
        try:
            port._capture(S, graph=ctx.graph)
            _live_window(ctx, S, entry, keep, time.perf_counter() - t_call, report, out_path)
        finally:
            try:
                port._release_trace(S)
            except Exception as e:  # noqa: BLE001 -- recorded; the entry becomes an error (rc 3)
                entry["release_error"] = f"{type(e).__name__}: {e}"[:4000]
                ctx.log(f"S={S} release ERROR {entry['release_error'][:800]}")
            entry["mem"]["after_release"] = gd.memory_view(ttnn, dev, gd.MV4)   # also after a failed capture
        mem = entry["mem"]
        mem["trace_bytes_per_bank"] = _diff(gd._alloc(mem["trace_live"].get("TRACE")),
                                            gd._alloc(mem["after_release"].get("TRACE")))
        mem["trace_live_extra_dram_per_bank"] = _diff(gd._alloc(mem["trace_live"].get("DRAM")),
                                                      gd._alloc(mem["after_eager"]))
        mem["leak_bytes_per_bank"] = _diff(gd._alloc(mem["after_release"].get("DRAM")), gd._alloc(mem["after_eager"]))
        checks = [gd._check("trace.captured", entry.get("tid") is not None, True, entry.get("tid") is not None)]
        for kind in ctx.kinds:
            for name in ("replay_identical", "replay_repeat_identical"):
                v = entry[name][kind]
                checks.append(gd._check(f"{name}.{kind}", v, True, v))
        checks.append(gd._check("trace_input_intact", entry["trace_input_intact"], True, entry["trace_input_intact"]))
        gd._finish_checks(entry, checks)
        if "release_error" in entry:
            entry["status"] = "error"
    except KeyboardInterrupt:
        entry["status"] = "interrupted"
        raise
    except Exception as e:  # noqa: BLE001 -- recorded; main stops the S loop (rc 3)
        entry["status"] = "error"
        entry["error"] = f"{type(e).__name__}: {e}"[:4000]
        entry["traceback"] = traceback.format_exc()[-4000:]
        ctx.log(f"S={S} ERROR {entry['error'][:800]}")
    finally:
        gd.write_json(out_path, report)
    return entry


def _run_all(ctx, args, cases, report, out_path) -> int:
    rc, stop = 0, False
    for S in args.S_list:
        if stop:
            report["cases"] += [{"kind": k, "S": S, "status": "skipped"} for k in args.kinds]
            report["traces"].append({"S": S, "graph": args.graph, "status": "skipped"})
            continue
        ctx.log(f"S={S} begin")
        entry = run_S(ctx, S, cases, report, out_path)
        ctx.log(f"S={S} end status={entry['status']}"
                + (f" reasons={entry['fail_reasons']}" if entry.get("fail_reasons") else ""))
        if entry["status"] != "pass":
            stop = True
            rc = 3 if entry["status"] == "error" else max(rc, 1)
    gd.write_json(out_path, report)
    return rc


# ============================================================================ main

def main(argv=None) -> int:
    args = parse_args(argv)
    apps = []
    why = refuse_reason(os.environ) or gd.check_guarded()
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
        print(f"[p2t] refusing (rc 2, device not opened): {why}", flush=True)
        return 2

    if signal.getsignal(signal.SIGINT) == signal.SIG_IGN:
        # an inherited SIG_IGN would make the watchdog's SIGINT ineffective (golden_driver.py, 2026-12-06)
        signal.signal(signal.SIGINT, signal.default_int_handler)
        print("[p2t] SIGINT was ignored at start (inherited); default handler restored", flush=True)
    prog = Progress()
    report = {
        "schema": SCHEMA, "graph": args.graph, "argv": sys.argv if argv is None else argv,
        "start": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "end": None, "exit_code": None, "interrupted": False,
        "all_ok": False, "git": gd._git_info(),
        "env": {k: v for k, v in sorted(os.environ.items()) if k.startswith(gd.ENV_PREFIXES)},
        "host": {"cpu_count": os.cpu_count(), "loadavg_start": list(os.getloadavg()), "gpu_compute_apps": apps},
        "phases_s": prog.phases, "replays": args.replays, "mem": {}, "cases": [], "traces": [],
    }
    rc = 2
    ttnn = dev = port = ctx = None
    cases = {}
    model = None
    targets = {}
    try:
        gd._add_paths()
        gd.allow_ptrace()
        import torch

        from models.demos.vggt_omega import metrics
        from models.demos.vggt_omega.tt import omega_constants as K
        from models.demos.vggt_omega.tt import omega_host
        from models.demos.vggt_omega.tt import omega_tables as tables

        torch.set_grad_enabled(False)
        report["order"] = K.resolve_order(None)
        l1_small, trace_region = tables.l1_small_bytes({}), tables.trace_region_bytes({})   # {} pins the defaults

        # ---- host work first (nothing touches the device before it is done)
        try:
            impl, report["stage1"] = load_impl(args)
            with prog.phase("golden_load"):
                for S in args.S_list:
                    for kind in args.kinds:
                        cases[(kind, S)] = load_golden(args.graph, kind, S, K, tables)
                from models.demos.vggt_omega.reference import golden_io as gio

                tpath = os.path.join(gio.GOLDEN_ROOT, "targets.json")
                if not os.path.isfile(tpath):
                    raise gd.Refusal(f"{tpath} missing")
                with open(tpath) as f:
                    targets = json.load(f)["min_over_cases_pcc64"]
                report["targets_pcc64"] = targets
            ckpt = omega_host.ckpt_path()
            if not os.path.isfile(ckpt):
                raise gd.Refusal(f"checkpoint missing: {ckpt}")
            st = os.stat(ckpt)
            report["ckpt"] = {"path": ckpt, "size": st.st_size, "mtime": st.st_mtime}
            with prog.phase("model_load"):
                model = omega_host.load_model(ckpt)
        except gd.Refusal as e:
            print(f"[p2t] refusing (rc 2, device not opened): {e}", flush=True)
            return 2

        # ---- the device
        rc = 3
        with prog.phase("import"):
            import ttnn

            from models.demos.vggt_omega.tt.ttnn_vggt_omega import FusedConfig, TtVggtOmega
        ttnn.CONFIG.throw_exception_on_fallback = True
        # a SIGINT during the C++ open_device is held until `dev` is bound, then raised here (golden_driver.py)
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
        report["mem"]["after_open"] = gd.memory_view(ttnn, dev, gd.MV4)
        gd.write_json(out_path, report)
        parts = PARTS[args.graph]
        with prog.phase("upload_weights"):
            port = TtVggtOmega(model, dev, FusedConfig({}), parts=parts, stage1=impl)
        report["parts"] = list(parts)
        report["knobs"] = port.cfg.as_dict()
        report["mem"]["after_weights"] = gd.memory_view(ttnn, dev, ("DRAM",))
        a0, a1 = gd._alloc(report["mem"]["after_open"].get("DRAM")), gd._alloc(report["mem"]["after_weights"]["DRAM"])
        report["mem"]["weights_mib_per_bank"] = (a1 - a0) / 2 ** 20 if None not in (a0, a1) else None
        gd.write_json(out_path, report)
        ctx = gd.Ctx(ttnn, dev, port, K, tables, metrics, prog.log, targets=targets)
        ctx.graph, ctx.kinds, ctx.replays = args.graph, list(args.kinds), args.replays
        ctx.caches = tuple(f"cache_{i:02d}" for i in K.CACHE_LAYERS)
        rc = _run_all(ctx, args, cases, report, out_path)
    except KeyboardInterrupt:
        rc = 130
        report["interrupted"] = True
        print("[p2t] KeyboardInterrupt (watchdog SIGINT): closing the device", flush=True)
    except Exception as e:  # noqa: BLE001 -- recorded; the device is closed below
        rc = 3 if rc != 2 else 2
        report["error"] = f"{type(e).__name__}: {e}"[:4000]
        report["traceback"] = traceback.format_exc()[-4000:]
        print(f"[p2t] ERROR {report['error'][:800]}", flush=True)
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)   # the clean-up below must reach close_device
        cleanup = []
        ctx = None
        cases = None
        if port is not None:
            try:
                report["released"] = port.release()     # releases a live trace first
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
        n_pass = sum(1 for c in report["cases"] if c.get("status") == "pass")
        t_pass = sum(1 for t in report["traces"] if t.get("status") == "pass")
        report["all_ok"] = bool(rc == 0 and not cleanup and n_pass == len(report["cases"]) == len(args.S_list) * len(args.kinds)
                                and t_pass == len(report["traces"]) == len(args.S_list))
        if out_path is not None and ("device" in report or report["interrupted"] or "error" in report):
            try:
                gd.write_json(out_path, report)
                prog.log(f"wrote {out_path}")
            except Exception as e:  # noqa: BLE001
                print(f"[p2t] could not write {out_path}: {type(e).__name__}: {e}", flush=True)
    for c in report["cases"]:
        mm = {k: v.get("pcc64") for k, v in (c.get("metrics") or {}).items()}
        prog.log(f"summary case {c.get('kind')} S={c.get('S')}: {c.get('status')} eager_ms {c.get('eager_ms')} "
                 f"repeat_identical {c.get('repeat_identical')} input_intact {c.get('input_intact')} pcc64 {mm}")
    for t in report["traces"]:
        prog.log(f"summary trace S={t.get('S')}: {t.get('status')} replay_ms {t.get('replay_ms')} "
                 f"replay_identical {t.get('replay_identical')} trace_input_intact {t.get('trace_input_intact')}")
    prog.log(f"exit {rc}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
