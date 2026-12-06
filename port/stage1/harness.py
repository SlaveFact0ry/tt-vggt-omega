"""P-1 stage-1 harness: the user's token assembly (R8) / register stage (R16) on the p150a.

Not run in P-0 (written and checked with ``--help`` / ``py_compile`` only).  Start it ONLY through
``port/stage1/run_stage1.sh`` (since 2026-12-06 a wrapper over ``port/device/board_run.sh``: board lock,
``tt-smi -s`` pre-check, watchdog); run directly, it refuses to open the device.

    port/stage1/run_stage1.sh <name> <limit_s> -- --stage {assemble,register} --S 1,2,3,4 \
        --kind {real,synthetic} --impl {placeholder,user} [--impl-path port/stage1/user_impl.py] \
        [--block 2] [--hook-tag NAME] [--order ORDER] [--trace] [--replays 5] [--tag NAME]

Per S: golden input (upstream order -> ``to_port_order``) uploaded once as a persistent fp32 TILE
tensor; eager 1 warm + 3 timed runs (synchronize before and after, min reported), every output
read back and required bit-identical to the first; checks against golden (assemble: ``torch.equal``;
register: ``metrics.pcc64`` >= 0.99999 and patch rows bit-identical to the input's -- float64 because the
threshold is 1e-5 from 1, the order of the float32 ``pcc`` error (user decision 2026-12-06); the float32
``pcc`` is recorded next to it); the input must
survive (not consumed).  With ``--trace`` (never for the placeholder, which is eager-only): capture
-> ``--replays`` x ``execute_trace`` each read back and required bit-identical to the eager output
-> ``release_trace`` before anything else runs eagerly.  Result:
``port/stage1/logs/<tag>_<stage>_<impl>.json``.  Exit 0 = every check passed, 1 = a check failed
or an error occurred (after an error no further S is run on the device; the ``finally`` clean-up
still frees the block weights, calls ``port.release()`` and ``ttnn.close_device``), 2 = refused
before the device.  The watchdog's SIGINT raises KeyboardInterrupt: no further S, the same ``finally``
clean-up (a SIGINT during ``open_device`` is held until it is inside it; one during a trace capture
first ends and releases the capture; SIGINT is ignored once the clean-up has begun), then the process
ends by SIGINT (the watchdog records rc 130).
"""
from __future__ import annotations

import argparse
import ctypes
import importlib.util
import json
import os
import signal
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.abspath(os.path.join(HERE, "..", ".."))
LOCK = os.path.join(R, "port", "BOARD.lock")
LOGS = os.path.join(HERE, "logs")
DEFAULT_IMPL = os.path.join(HERE, "user_impl.py")
REGISTER_PCC_MIN = 0.99999


def parse_args(argv=None):
    ap = argparse.ArgumentParser(
        description="P-1 stage-1 harness (assemble / register) on the p150a. Start it through run_stage1.sh.")
    ap.add_argument("--stage", required=True, choices=("assemble", "register"))
    ap.add_argument("--S", default="1,2,3,4", help="comma-separated frame counts (subset of 1,2,3,4)")
    ap.add_argument("--kind", required=True, choices=("real", "synthetic"), help="golden input kind")
    ap.add_argument("--impl", required=True, choices=("placeholder", "user"),
                    help="placeholder = 자리 구현 (eager only); user = the module at --impl-path")
    ap.add_argument("--impl-path", default=DEFAULT_IMPL, help="the user's stage-1 module (see user_impl_template.py)")
    ap.add_argument("--block", type=int, default=2,
                    help="register block index (golden for 2; other register blocks need --hook-tag dumps)")
    ap.add_argument("--hook-tag", default="default",
                    help="hook_dump tag holding aggregator.frame_blocks.<b> (out) and .<b+1> (in) for --block != 2")
    ap.add_argument("--order", default=None, choices=("special_first", "patch_first"),
                    help="token order override (default: omega_constants.TOKEN_ORDER)")
    ap.add_argument("--trace", action="store_true", help="also capture and replay a trace (user impl only)")
    ap.add_argument("--replays", type=int, default=5)
    ap.add_argument("--tag", default="stage1", help="log name prefix")
    args = ap.parse_args(argv)
    try:
        args.S_list = [int(s) for s in args.S.split(",") if s.strip()]
    except ValueError:
        ap.error(f"--S {args.S!r}: expected comma-separated integers")
    if not args.S_list or any(s not in (1, 2, 3, 4) for s in args.S_list):
        ap.error(f"--S {args.S!r}: values must be in 1..4")
    if args.replays < 1:
        ap.error("--replays must be >= 1")
    return args


def allow_ptrace():
    """Copied from probe/device/t5_common.py (not imported): prctl(PR_SET_PTRACER, PR_SET_PTRACER_ANY).
    With kernel.yama.ptrace_scope = 1 this lets the watchdog attach gdb to this process (no sudo)."""
    libc = ctypes.CDLL(None, use_errno=True)
    libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
    PR_SET_PTRACER = 0x59616D61
    PR_SET_PTRACER_ANY = ctypes.c_ulong(-1).value
    r = libc.prctl(PR_SET_PTRACER, PR_SET_PTRACER_ANY, 0, 0, 0)
    print(f"[stage1] pid {os.getpid()} prctl(PR_SET_PTRACER_ANY) -> {r}", flush=True)


def check_guarded():
    """Refuse unless started by run_stage1.sh: STAGE1_LOCK_PID set and port/BOARD.lock held by that pid,
    no STALLED / ORPHANED mark (ORPHANED: the watchdog died after starting this process, 2026-12-06)."""
    pid = os.environ.get("STAGE1_LOCK_PID", "")
    if not pid:
        return "not started by run_stage1.sh (STAGE1_LOCK_PID unset): no board lock / tt-smi check / watchdog"
    try:
        with open(LOCK) as f:
            text = f.read()
    except OSError:
        return f"{LOCK} missing although STAGE1_LOCK_PID={pid}"
    if f"pid={pid} " not in text:
        return f"{LOCK} is not held by pid {pid}:\n{text}"
    for mark in ("STALLED", "ORPHANED"):
        if mark in text:
            return f"{LOCK} carries a {mark} mark:\n{text}"
    return None


def load_impl(args):
    from models.demos.vggt_omega.tt import placeholder_stage1

    if args.impl == "placeholder":
        return placeholder_stage1, "placeholder (자리 구현 기준)"
    path = os.path.abspath(args.impl_path)
    if not os.path.isfile(path):
        raise SystemExit(f"[stage1] --impl user: {path} does not exist (copy user_impl_template.py)")
    spec = importlib.util.spec_from_file_location("stage1_user_impl", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for name in ("assemble", "register_stage"):
        if not callable(getattr(mod, name, None)):
            raise SystemExit(f"[stage1] {path} has no callable {name}(...)")
    return mod, path


def load_golden(args, S, K, tables):
    """(input, expected) host fp32 tensors in PORT order for one S (golden is in upstream order)."""
    import torch

    from models.demos.vggt_omega.reference import golden_io as gio

    if args.stage == "assemble":
        d = gio.load_case(args.kind, S, "fp32", keys=("bb_out_norm", "agg_tokens_in"), mmap=False)
        x = tables.to_port_order(d["bb_out_norm"].float(), K.BB_N_SPECIAL, args.order)
        y = tables.to_port_order(d["agg_tokens_in"].float(), K.AGG_N_SPECIAL, args.order)
        return x.contiguous(), y.contiguous(), "golden " + gio.case_path(args.kind, S)
    if args.block == 2:
        d = gio.load_case(args.kind, S, "fp32", keys=("reg2_stage_in", "reg2_stage_out"), mmap=False)
        x, y, src = d["reg2_stage_in"], d["reg2_stage_out"], "golden " + gio.case_path(args.kind, S)
    else:
        from models.demos.vggt_omega.reference.hook_dump import hook_path

        p_in = hook_path(args.hook_tag, args.kind, S, "fp32", f"aggregator.frame_blocks.{args.block}")
        p_out = hook_path(args.hook_tag, args.kind, S, "fp32", f"aggregator.frame_blocks.{args.block + 1}")
        for p in (p_in, p_out):
            if not os.path.isfile(p):
                raise SystemExit(f"[stage1] {p} missing: run hook_dump --kind {args.kind} --S {S} --precision fp32 "
                                 f"--module aggregator.frame_blocks.{args.block} --module "
                                 f"aggregator.frame_blocks.{args.block + 1} --which both --tag {args.hook_tag}")
        x = torch.load(p_in, map_location="cpu", weights_only=True)["calls"][0]["out"]
        y = torch.load(p_out, map_location="cpu", weights_only=True)["calls"][0]["args"][0]
        src = f"hook_dump {p_in} (out) / {p_out} (in)"
    shape = (S, K.AGG_TOKENS, K.EMBED_DIM)
    x, y = x.float().reshape(shape), y.float().reshape(shape)
    return (tables.to_port_order(x, K.AGG_N_SPECIAL, args.order).contiguous(),
            tables.to_port_order(y, K.AGG_N_SPECIAL, args.order).contiguous(), src)


def run_one(args, S, port, p, impl_is_placeholder, x_host, y_ref, ttnn, K, pcc, pcc64):
    import torch

    dev = port.device
    res = {"S": S}
    port._prepare(S)          # _consts(S) + impl.prepare(port, S): every per-S allocation before any capture
    x = ttnn.from_torch(x_host, dtype=ttnn.float32, layout=ttnn.TILE_LAYOUT, device=dev)   # persistent input
    if args.stage == "assemble":
        fn = lambda: port._assemble(x, S)              # noqa: E731
    else:
        fn = lambda: port._register_stage(x, p, S)     # noqa: E731
    try:
        # ---- eager: 1 warm + 3 timed
        outs, times = [], []
        for i in range(4):
            ttnn.synchronize_device(dev)
            t0 = time.perf_counter()
            y = fn()
            ttnn.synchronize_device(dev)
            dt = (time.perf_counter() - t0) * 1e3
            if i == 0:
                res["out_spec"] = {"shape": list(y.shape), "dtype": str(y.dtype), "layout": str(y.layout)}
            outs.append(ttnn.to_torch(y).float())
            ttnn.deallocate(y)
            if i > 0:
                times.append(dt)
        first = outs[0]
        res["eager_ms_all"] = [round(t, 4) for t in times]
        res["eager_ms"] = min(times)
        res["eager_repeat_identical"] = all(torch.equal(first, o) for o in outs[1:])
        res["shape_ok"] = tuple(first.shape) == tuple(y_ref.shape)
        res["input_intact"] = bool(torch.equal(ttnn.to_torch(x).float(), x_host))     # inputs must NOT be consumed
        res["pcc"] = pcc(first, y_ref) if res["shape_ok"] else None          # float32, recorded
        res["pcc64"] = pcc64(first, y_ref) if res["shape_ok"] else None      # float64, judges the register check
        res["max_abs"] = float((first - y_ref).abs().max()) if res["shape_ok"] else None
        res["bit_exact"] = bool(res["shape_ok"] and torch.equal(first, y_ref))
        if args.stage == "register" and res["shape_ok"]:
            pr = K.agg_patch_rows(port.order)
            res["patch_rows_exact"] = bool(torch.equal(first[:, pr.start:pr.stop], x_host[:, pr.start:pr.stop]))
        else:
            res["patch_rows_exact"] = None
        if args.stage == "assemble":
            res["ok"] = res["bit_exact"]
        else:
            res["ok"] = bool(res["pcc64"] is not None and res["pcc64"] >= REGISTER_PCC_MIN and res["patch_rows_exact"])
        res["ok"] = bool(res["ok"] and res["eager_repeat_identical"] and res["input_intact"])
        print(f"[stage1] S={S} eager: min {res['eager_ms']:.3f} ms {res['eager_ms_all']} | pcc {res['pcc']} "
              f"pcc64 {res['pcc64']} max_abs {res['max_abs']} bit_exact {res['bit_exact']} patch_rows_exact {res['patch_rows_exact']} "
              f"repeat_identical {res['eager_repeat_identical']} input_intact {res['input_intact']}", flush=True)

        # ---- trace: capture -> replays -> release (before any further eager work)
        res.update(trace_captured=False, replay_ms=None, replay_ms_all=None, replay_identical=None)
        if not args.trace:
            res["trace"] = "not requested"
        elif impl_is_placeholder:
            res["trace"] = "skipped: 자리 구현 eager-only"
        else:
            port._capturing = True
            tid = y_tr = None
            done = False
            try:
                try:
                    # a SIGINT during begin_trace_capture would be raised before `tid` is bound (as for open_device
                    # in main): hold it until `tid` is bound, then raise it here, inside the clean-up below
                    held = []
                    prev_int = signal.signal(signal.SIGINT, lambda signum, frame: held.append(signum))
                    try:
                        tid = ttnn.begin_trace_capture(dev, cq_id=0)
                    finally:
                        signal.signal(signal.SIGINT, prev_int)
                    if held:
                        raise KeyboardInterrupt
                    y_tr = fn()
                    ttnn.end_trace_capture(dev, tid, cq_id=0)
                except BaseException:     # also KeyboardInterrupt (the watchdog's SIGINT): never leave a capture open
                    if tid is not None:
                        try:
                            ttnn.end_trace_capture(dev, tid, cq_id=0)
                        except Exception as e:  # noqa: BLE001
                            print(f"[stage1] cleanup end_trace_capture failed: {type(e).__name__}: {e}", flush=True)
                    raise
                finally:
                    port._capturing = False
                res["trace_captured"] = True
                rts, same = [], True
                for _ in range(args.replays):
                    ttnn.synchronize_device(dev)
                    t0 = time.perf_counter()
                    ttnn.execute_trace(dev, tid, cq_id=0, blocking=False)
                    ttnn.synchronize_device(dev)
                    rts.append((time.perf_counter() - t0) * 1e3)
                    same = same and torch.equal(ttnn.to_torch(y_tr).float(), first)
                res["replay_ms_all"] = [round(t, 4) for t in rts]
                res["replay_ms"] = min(rts)
                res["replay_identical"] = bool(same)
                res["trace"] = "captured"
                res["ok"] = bool(res["ok"] and same)
                done = True
            finally:
                # a trace that exists is released (its output freed) before anything else, whatever ended this
                # section -- the normal end, an error, or the watchdog's SIGINT at any point after
                # begin_trace_capture (2026-12-06); a failure here is raised only when nothing else is
                for name, held_obj, call in (("release_trace", tid, lambda: ttnn.release_trace(dev, tid)),
                                             ("deallocate", y_tr, lambda: ttnn.deallocate(y_tr))):
                    if held_obj is None:
                        continue
                    try:
                        call()
                    except Exception as e:  # noqa: BLE001
                        if done:
                            raise
                        print(f"[stage1] cleanup {name} failed: {type(e).__name__}: {e}", flush=True)
            print(f"[stage1] S={S} trace: replay min {res['replay_ms']:.3f} ms {res['replay_ms_all']} "
                  f"identical to eager {res['replay_identical']}", flush=True)
    finally:
        ttnn.deallocate(x)
    return res


def main(argv=None) -> int:
    args = parse_args(argv)
    fused = sorted(k for k in os.environ if k.startswith("VGGT_FUSED_"))
    if fused:
        print(f"[stage1] refusing: VGGT_FUSED_* set ({fused}); the harness runs the default knobs only", flush=True)
        return 2
    why = check_guarded()
    if why:
        print(f"[stage1] refusing to open the device: {why}", flush=True)
        return 2
    upstream = os.environ.get("OMEGA_UPSTREAM") or os.path.join(R, "vggt-omega")
    for pth in (upstream, R):
        if pth not in sys.path:
            sys.path.insert(0, pth)
    allow_ptrace()

    import torch

    from models.demos.vggt_omega.metrics import pcc, pcc64
    from models.demos.vggt_omega.tt import omega_constants as K
    from models.demos.vggt_omega.tt import omega_host
    from models.demos.vggt_omega.tt import omega_tables as tables

    torch.set_grad_enabled(False)
    args.order = K.resolve_order(args.order)
    if args.stage == "register" and args.block not in K.REGISTER_BLOCKS:
        print(f"[stage1] --block {args.block} is not a register block {K.REGISTER_BLOCKS}", flush=True)
        return 2
    impl, impl_name = load_impl(args)
    impl_is_placeholder = args.impl == "placeholder"

    # host work first: golden for every S, then the model (nothing touches the device before this is done)
    golden = {S: load_golden(args, S, K, tables) for S in args.S_list}
    model = omega_host.load_model()

    os.makedirs(LOGS, exist_ok=True)
    out_path = os.path.join(LOGS, f"{args.tag}_{args.stage}_{args.impl}.json")
    report = {
        "impl": impl_name, "stage": args.stage, "kind": args.kind, "order": args.order,
        "block": args.block if args.stage == "register" else None, "S": args.S_list,
        "trace_requested": args.trace, "replays": args.replays, "argv": sys.argv,
        "start": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "golden": {str(S): g[2] for S, g in golden.items()},
        "register_pcc_min": REGISTER_PCC_MIN, "register_pcc_metric": "pcc64 (float64)", "stalls": 0, "per_S": {},
    }

    import ttnn

    from models.demos.vggt_omega.tt.ttnn_vggt_omega import TtVggtOmega

    ttnn.CONFIG.throw_exception_on_fallback = True
    rc = 0
    p = None
    port = None
    # The watchdog's SIGINT (KeyboardInterrupt) must not land between open_device and the try below: a
    # SIGINT during the C++ call is raised as soon as it returns, before `dev` is bound, and close_device
    # would be skipped.  Hold it until the try is entered and raise it there (2026-12-06).
    held = []
    prev_int = signal.signal(signal.SIGINT, lambda signum, frame: held.append(signum))
    try:
        dev = ttnn.open_device(device_id=0, l1_small_size=tables.l1_small_bytes(),
                               trace_region_size=tables.trace_region_bytes())
    except BaseException:
        signal.signal(signal.SIGINT, prev_int)
        raise
    try:
        signal.signal(signal.SIGINT, prev_int)
        if held:
            raise KeyboardInterrupt
        print(f"[stage1] device open: arch {dev.arch()}", flush=True)
        port = TtVggtOmega(model, dev, parts=(), order=args.order, stage1=impl)
        report["knobs"] = port.cfg.as_dict()
        if args.stage == "register":
            p = port._block_params(model.aggregator.inter_frame_blocks[args.block], rope=False)
        for S in args.S_list:
            x_host, y_ref, _ = golden[S]
            try:
                r = run_one(args, S, port, p, impl_is_placeholder, x_host, y_ref, ttnn, K, pcc, pcc64)
            except Exception as e:  # noqa: BLE001 -- recorded; no further S runs (clean-up in finally)
                report["per_S"][str(S)] = {"S": S, "ok": False, "error": f"{type(e).__name__}: {e}",
                                           "traceback": traceback.format_exc()[-4000:]}
                print(f"[stage1] S={S} ERROR {type(e).__name__}: {str(e)[:800]}", flush=True)
                rc = 1
                break
            report["per_S"][str(S)] = r
            if not r["ok"]:
                rc = 1
    finally:
        # from here a SIGINT (e.g. the limit reached during the clean-up) is ignored, as in golden_driver.py:
        # its KeyboardInterrupt inside ttnn.close_device (which catches only Exception around its
        # synchronize_device) would skip the close itself (2026-12-06)
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        try:
            if p is not None:
                port._free(*[v for v in p.values() if hasattr(v, "shape")])
            if port is not None:
                port.release()        # per-S constants (tt-vggt: release() before close_device)
        finally:
            ttnn.close_device(dev)
            print("[stage1] device closed", flush=True)
            report["end"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
            report["all_ok"] = rc == 0 and len(report["per_S"]) == len(args.S_list)
            with open(out_path, "w") as f:
                json.dump(report, f, indent=1, default=str)
            print(f"[stage1] wrote {out_path}", flush=True)
    for S, r in report["per_S"].items():
        print(f"[stage1] summary S={S}: ok {r.get('ok')} pcc {r.get('pcc')} pcc64 {r.get('pcc64')} bit_exact {r.get('bit_exact')} "
              f"eager_ms {r.get('eager_ms')} trace {r.get('trace')} replay_ms {r.get('replay_ms')}", flush=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
