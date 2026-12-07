"""P-4 tt-vggt runner: the reference port tt-vggt (commit 51e97e7, a read-only export) measured at S = 1, 2 on the
p150a in the same session as the VGGT-Omega end-to-end driver, with tt-vggt's own code (P-4 design section 4).

Start it ONLY through the watchdog; run any other way it refuses before the export or ``ttnn`` is imported:

    port/device/board_run.sh <name> <limit_s> --wait 30 --logs port/results/P-4_device --owner agent-P4 -- \\
      port/device/ttvggt_runner.py --export DIR [--S 1,2] [--prewarm 1,2,3,4] [--runs 3] [--decomp 3]
         [--host-check] [--out PATH]

``--export`` (required): a pristine ``git archive 51e97e7`` of ``~/tt-vggt``, outside ``~/tt-vggt`` and this repo.
``--S`` (measured) is a subset of ``--prewarm`` (captured at install), both of {1, 2, 3, 4}; images are 518 x 518.

  1. refusals (rc 2): environment pins, lock guard, GPU, out path, working directory, ``VGGT_REF`` clean, the export's
     location, ``51e97e7`` resolving to the pinned commit, the export's file set and every git blob SHA-1; then the
     export's ``test_vggt.py`` is imported (its sys.path setup), every module must come from the export (upstream
     ``vggt`` from ``VGGT_REF``) and the weights must resolve offline.  ``--host-check`` stops here (rc 0).
  2. host: per S ``images = test_vggt._make_inputs(1, S, 518)`` and the fp32 CPU reference ``load_vggt`` outputs.
  3. ``import ttnn``; ``open_device`` as test_vggt.py:165-171, SIGINT held until the device is bound.
  4. ``_ensure_installed(dev, prewarm_seqs=--prewarm)`` with SIGINT held for the whole call (its ``_capture`` leaves
     a capture open when interrupted between begin and end); every prewarmed S must have a trace.
  5. per S: one warm-up ``vggt_forward``, ``--runs`` timed calls in test_vggt's window ``t0; vggt_forward; t1`` (no
     synchronize_device in or around it), float32 PCC with the export's ``multi_pcc`` and float64 ``pcc64`` with this
     repo's ``metrics.py``, then ``--decomp`` decomposed replays.  ``S in fused_model()._traces`` is checked before
     every call: tt-vggt's on-demand path (eager warm-up / recapture with traces live) is never reached.
  6. memory views (MV4) after open / install / replays / release; test_vggt's ``device_peak_dram_mb`` (its 0.0 =
     "not accessible" is recorded as null).
  7. clean-up: SIGINT ignored, ``synchronize_device`` (errors recorded, never skipping the rest),
     ``release_device_state()``, memory view, ``close_device``.
  8. ``~/tt-vggt`` untouched: ``git --no-optional-locks status --porcelain`` unchanged and no entry newer than the
     start (``.git`` entries checked, never entered).  Nothing is written there or into the export (bytecode off).

JSON ``p4-ttvggt/1``, rewritten atomically after every step and case.  Exit codes: 0 every check passed
(repeat_identical and pcc_keys_complete per S, install, untouched; ``test_vggt_status`` is recorded only); 1 a check
failed; 2 refused before ``import ttnn``; 3 exception after it (also rc 0 turned 3 by a clean-up error); 130
KeyboardInterrupt (``interrupted: true``).
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import importlib
import importlib.util
import os
import signal
import subprocess
import sys
import threading
import time
import traceback
from types import SimpleNamespace

sys.dont_write_bytecode = True   # imports from the export and from VGGT_REF (inside ~/tt-vggt) must write nothing

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import golden_driver as gd  # noqa: E402  (unchanged; helpers reused, not copied)
import trace_driver as td  # noqa: E402  (unchanged)

R = gd.R
SCHEMA = "p4-ttvggt/1"
TTVGGT = os.path.join(os.path.expanduser("~"), "tt-vggt")
COMMIT_SHORT = "51e97e7"
COMMIT = "51e97e7d57229a41a02e56ae2958507ed822c3a2"
WEIGHTS_REVISION = "860abec7937da0a4c03c41d3c269c366e82abdf9"
IMG_SIZE = 518
S_ALL = (1, 2, 3, 4)
DEVICE_ID = 0
MUST_BE_UNSET = ("VGGT_S_CANON", "VGGT_PREWARM_SEQS", "VGGT_NO_PROGRAM_CACHE", "VGGT_WEIGHTS_DIR", "HF_MODEL",
                 "VGGT_ENABLE_TRACK", "VGGT_TT_SCRATCH", "VGGT_TT_PRELUDE")
TORCH_VGGT = "models.demos.vggt.reference.torch_vggt"
TTNN_VGGT = "models.demos.vggt.tt.ttnn_vggt"
FUSED = "models.demos.vggt.tt.ttnn_vggt_fused"
EXPORT_MODULES = (TORCH_VGGT, TTNN_VGGT, FUSED, "models.demos.vggt.tt.fused_tables")
UPSTREAM_MODULES = ("vggt.models.vggt", "vggt.heads.head_act")      # load_vggt / TtVggt._finish
OMEGA_METRICS = os.path.join(R, "models", "demos", "vggt_omega", "metrics.py")
ENV_PREFIXES = gd.ENV_PREFIXES + ("VGGT_",)
ENV_KEYS = ("HF_HUB_OFFLINE", "HF_HOME", "HF_HUB_CACHE", "PYTHONDONTWRITEBYTECODE")
DECOMP_FIELDS = ("host_embed_ms", "host_input_ms", "upload_ms", "execute_dispatch_ms", "execute_ms", "read_ms",
                 "finish_ms", "sum_ms")
CHANGED_MAX = 200


# ============================================================================ arguments and refusals

def _s_values(ap, opt, text):
    try:
        vals = [int(s) for s in gd._csv(text)]
    except ValueError:
        ap.error(f"{opt} {text!r}: expected comma-separated integers")
    if not vals or any(s not in S_ALL for s in vals) or len(set(vals)) != len(vals):
        ap.error(f"{opt} {text!r}: expected distinct values from {S_ALL}")
    return sorted(vals)


def parse_args(argv):
    ap = argparse.ArgumentParser(
        prog="ttvggt_runner.py",
        description="P-4 tt-vggt (51e97e7) runner. Start it through port/device/board_run.sh.")
    ap.add_argument("--export", required=True,
                    help="pristine `git archive 51e97e7` of ~/tt-vggt (outside ~/tt-vggt and this repo)")
    ap.add_argument("--S", default="1,2", help="comma-separated frame counts to measure (subset of --prewarm)")
    ap.add_argument("--prewarm", default="1,2,3,4",
                    help="comma-separated S warmed and captured at install (_ensure_installed prewarm_seqs)")
    ap.add_argument("--runs", type=int, default=3, help="timed vggt_forward calls per S after one warm-up (best-of-N)")
    ap.add_argument("--decomp", type=int, default=3, help="decomposed replays per S")
    ap.add_argument("--host-check", action="store_true", help="stop after the refusals and source checks (rc 0)")
    ap.add_argument("--out", default=None, help="JSON path (default $BOARD_LOGS/$BOARD_RUN_NAME.json)")
    args = ap.parse_args(argv)
    args.S_list = _s_values(ap, "--S", args.S)
    args.prewarm_list = _s_values(ap, "--prewarm", args.prewarm)
    if not set(args.S_list) <= set(args.prewarm_list):
        ap.error(f"--S {args.S!r} is not a subset of --prewarm {args.prewarm!r}: vggt_forward at an S without a trace "
                 "runs tt-vggt's on-demand path (eager warm-up and recapture while traces are live)")
    if args.runs < 1:
        ap.error("--runs must be >= 1")
    if args.decomp < 0:
        ap.error("--decomp must be >= 0")
    args.export_abs = os.path.abspath(os.path.expanduser(args.export))
    return args


def refuse_reason(environ):
    """trace_driver's refusals (golden_driver's list + TT_METAL_TRACE_ALLOC_TRACKING), then tt-vggt's own knobs."""
    why = td.refuse_reason(environ)
    if why is not None:
        return why
    bad = [k for k in MUST_BE_UNSET if k in environ]
    if bad:
        return f"{bad} set: tt-vggt is measured with its defaults (prewarm from --prewarm, offline pinned weights)"
    if environ.get("TT_FUSED", "") not in ("", "1"):
        return f"TT_FUSED={environ['TT_FUSED']!r}: tt-vggt is measured on its fused default (unset or 1)"
    if environ.get("TT_DEVICE_ID", "0") != "0":
        return f"TT_DEVICE_ID={environ['TT_DEVICE_ID']!r}: this runner opens device 0 (test_vggt's default)"
    if environ.get("TT_WEIGHTS_REVISION") != WEIGHTS_REVISION:
        return f"TT_WEIGHTS_REVISION={environ.get('TT_WEIGHTS_REVISION')!r}, expected {WEIGHTS_REVISION} (env.sh)"
    if environ.get("HF_HUB_OFFLINE") != "1":
        return f"HF_HUB_OFFLINE={environ.get('HF_HUB_OFFLINE')!r}, expected '1' (nothing is downloaded)"
    return None


def _under(path, root) -> bool:
    p, r = os.path.realpath(path), os.path.realpath(root)
    return p == r or p.startswith(r + os.sep)


def _git(repo, *args) -> bytes:
    """Read-only git (``--no-optional-locks``: no index refresh, no lock file)."""
    p = subprocess.run(["git", "--no-optional-locks", "-C", repo, *args], capture_output=True, timeout=120,
                       env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"))
    if p.returncode != 0:
        raise gd.Refusal(f"git -C {repo} {' '.join(args)}: rc {p.returncode}: "
                         f"{p.stderr.decode(errors='replace').strip()[:400]}")
    return p.stdout


def tree_status_sha() -> str:
    return hashlib.sha256(_git(TTVGGT, "status", "--porcelain")).hexdigest()


def changed_since(root, start) -> list:
    """``find root -newermt @start -not -path '*/.git/*'``: entries (relative) whose mtime is after ``start``; a
    ``.git`` entry is checked but never entered, links are not followed."""
    out = []

    def check(p):
        try:
            if os.lstat(p).st_mtime > start:
                out.append(os.path.relpath(p, root))
        except FileNotFoundError:
            pass
    check(root)
    for dirpath, dirnames, filenames in os.walk(root):
        for name in dirnames + filenames:
            check(os.path.join(dirpath, name))
        dirnames[:] = [d for d in dirnames if d != ".git"]
    return sorted(out)


def verify_export(export, commit) -> int:
    """The export's file set equals ``git ls-tree -r <commit>`` and every file's git blob SHA-1 matches."""
    entries = {}
    for rec in _git(TTVGGT, "ls-tree", "-r", "-z", commit).split(b"\0"):
        if rec:
            meta, path = rec.split(b"\t", 1)
            mode, kind, sha = meta.decode().split(" ")
            entries[path.decode()] = (mode, kind, sha)
    odd = sorted(p for p, (mode, kind, _) in entries.items() if kind != "blob" or mode not in ("100644", "100755"))
    if odd:
        raise gd.Refusal(f"{commit} has entries that are not regular files: {odd}")
    found, links = set(), []
    for dirpath, dirnames, filenames in os.walk(export):
        for name in dirnames + filenames:
            if os.path.islink(os.path.join(dirpath, name)):
                links.append(os.path.relpath(os.path.join(dirpath, name), export))
        found.update(os.path.relpath(os.path.join(dirpath, n), export) for n in filenames)
    if links:
        raise gd.Refusal(f"export {export} contains symbolic links: {sorted(links)}")
    missing, extra = sorted(set(entries) - found), sorted(found - set(entries))
    if missing or extra:
        raise gd.Refusal(f"export {export} != git ls-tree -r {commit}: missing {missing}, extra {extra}")
    bad = []
    for rel, (_, _, sha) in sorted(entries.items()):
        with open(os.path.join(export, rel), "rb") as f:
            data = f.read()
        if hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() != sha:
            bad.append(rel)
    if bad:
        raise gd.Refusal(f"export files differ from the git blobs of {commit}: {bad}")
    return len(entries)


def import_export(export, vggt_ref):
    """The export's ``test_vggt.py`` (its sys.path setup, test_vggt.py:29-39) and the modules the run uses; each
    must come from the export, upstream ``vggt`` from ``VGGT_REF``.  None of them imports ttnn at module level."""
    try:
        spec = importlib.util.spec_from_file_location("ttvggt_test_vggt", os.path.join(export, "test_vggt.py"))
        tv = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tv)
        mods = {name: importlib.import_module(name) for name in EXPORT_MODULES}
        upstream = {name: importlib.import_module(name) for name in UPSTREAM_MODULES}
    except Exception as e:  # noqa: BLE001 -- a refusal: nothing was opened
        raise gd.Refusal(f"importing the export failed: {type(e).__name__}: {e}") from None
    wrong = [f"{n}: {getattr(m, '__file__', None)}" for n, m in [("test_vggt", tv), *mods.items()]
             if not _under(getattr(m, "__file__", None) or "/", export)]
    wrong += [f"{n}: {getattr(m, '__file__', None)}" for n, m in upstream.items()
              if not _under(getattr(m, "__file__", None) or "/", vggt_ref)]
    if wrong:
        raise gd.Refusal(f"modules not from the export / VGGT_REF: {wrong}")
    return tv, mods


def verify_sources(args, report):
    """Design 4 step 1 after the environment / lock / GPU / out-path refusals (gd.Refusal); returns (test_vggt,
    {module name: module}).  Records ~/tt-vggt's state first: nothing below may change it."""
    tree = report["ttvggt_tree"]
    tree["start_epoch"] = time.time()
    if not os.path.isdir(TTVGGT):
        raise gd.Refusal(f"{TTVGGT} is not a directory")
    tree["status_sha256_start"] = tree_status_sha()
    ref = os.environ.get("VGGT_REF", "")
    if not ref or not os.path.isdir(ref):
        raise gd.Refusal(f"VGGT_REF={ref!r} is not a directory (the upstream vggt clone env.sh sets)")
    dirty = _git(ref, "status", "--porcelain").decode(errors="replace")
    if dirty.strip():
        raise gd.Refusal(f"VGGT_REF {ref} is not clean:\n{dirty[:800]}")
    report["vggt_ref"] = {"path": ref, "head": _git(ref, "rev-parse", "HEAD").decode().strip(), "clean": True}
    export = os.path.realpath(args.export_abs)
    if not os.path.isdir(export):
        raise gd.Refusal(f"--export {export} is not a directory")
    for root, label in ((TTVGGT, "~/tt-vggt"), (R, "this repo")):
        if _under(export, root):
            raise gd.Refusal(f"--export {export} is under {label}: the measured tree must be a separate export")
    got = _git(TTVGGT, "rev-parse", f"{COMMIT_SHORT}^{{commit}}").decode().strip()
    if got != COMMIT:
        raise gd.Refusal(f"{COMMIT_SHORT} resolves to {got!r} in {TTVGGT}, expected {COMMIT}")
    n = verify_export(export, COMMIT)
    report["export"] = {"dir": export, "commit": COMMIT, "files_checked": n, "ok": True}
    tv, mods = import_export(export, ref)
    tsv = mods[TORCH_VGGT]
    try:
        wp = str(tsv.resolve_weights_path())
    except Exception as e:  # noqa: BLE001 -- offline resolution failed: refuse
        raise gd.Refusal(f"weights do not resolve offline: {type(e).__name__}: {e}") from None
    if not os.path.isfile(wp):
        raise gd.Refusal(f"weights path {wp} is not a file")
    report["weights"] = {"path": wp, "size": os.stat(wp).st_size, "revision": tsv.weights_revision()}
    return tv, mods


def untouched_check(tree) -> bool:
    """Design 4 step 8 (host): ~/tt-vggt's status hash unchanged and no entry newer than the start."""
    try:
        tree["status_sha256_end"] = tree_status_sha()
        changed = changed_since(TTVGGT, tree["start_epoch"])
        tree["changed_since_start"] = changed[:CHANGED_MAX]
        tree["status_unchanged"] = tree["status_sha256_end"] == tree["status_sha256_start"]
        tree["untouched"] = bool(tree["status_unchanged"] and not changed)
    except Exception as e:  # noqa: BLE001 -- an unreadable tree is not "untouched"
        tree["error"] = f"{type(e).__name__}: {e}"[:800]
        tree["untouched"] = False
    return tree["untouched"]


# ============================================================================ helpers

class Progress(gd.Progress):
    """``[p4v +<elapsed_s>] ...`` lines on stdout (the watchdog log); ``phase`` records ``phases_s``."""

    def log(self, msg: str) -> None:
        print(f"[p4v +{time.perf_counter() - self.t0:.1f}] {msg}", flush=True)


def _deferred(call):
    """``call()`` with SIGINT held (the pattern of ``ttnn_vggt_omega._call_sigint_deferred``): ``(result, deliver)``,
    ``deliver`` None or a callable handing the held SIGINT to the previous handler (KeyboardInterrupt).  If ``call()``
    raises, that exception propagates and a held SIGINT is dropped."""
    if threading.current_thread() is not threading.main_thread():
        return call(), None
    prev = signal.getsignal(signal.SIGINT)
    if not callable(prev):
        return call(), None
    held = []
    signal.signal(signal.SIGINT, lambda signum, frame: held.append(signum))
    try:
        result = call()
    finally:
        signal.signal(signal.SIGINT, prev)
    return result, ((lambda: prev(signal.SIGINT, None)) if held else None)


def _self_record() -> dict:
    """This file's path (relative to the repo) and sha256: the runner is part of what a result depends on."""
    with open(os.path.abspath(__file__), "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    return {"path": os.path.relpath(os.path.abspath(__file__), R), "sha256": sha}


def _load_omega_metrics():
    """This repo's ``metrics.py`` by file path (the repo is never put on sys.path: its ``models`` package)."""
    spec = importlib.util.spec_from_file_location("omega_metrics", OMEGA_METRICS)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _same(keys, a, b) -> bool:
    """Bitwise equality of two outputs over ``keys`` (a key absent from both is equal; ``pcc_keys_complete`` judges
    absence)."""
    import torch

    return all((k in a) == (k in b) and (k not in a or torch.equal(a[k], b[k])) for k in keys)


def _require_trace(ctx, S) -> None:
    """Before every call: the live wrapper is the one installed and S has a trace (else tt-vggt's ``__call__`` would
    run its on-demand path: eager warm-up and recapture while traces are live)."""
    fm = ctx.tvm.fused_model()
    if fm is None or fm is not ctx.fm or S not in fm._traces:
        raise RuntimeError(f"S={S}: no live trace in fused_model() -- vggt_forward not called")


# ============================================================================ the windows

def _e2e_call(ctx, S, images):
    """test_vggt.py:133-135: ``t0; vggt_forward(images, device); t1`` -- nothing else inside, no synchronize_device
    in or around it.  The trace check runs before t0."""
    _require_trace(ctx, S)
    t0 = time.perf_counter()
    out = ctx.tvm.vggt_forward(images, device=ctx.dev)
    t1 = time.perf_counter()
    return (t1 - t0) * 1e3, out


def _decomposed_replay(ctx, S, images):
    """``TtVggt.__call__`` (fused 1299-1331, traced branch) split with syncs (design 3.3): host_embed, host_input,
    upload, execute (dispatch and complete), read-back (device idle), finish."""
    ttnn, dev, fm = ctx.ttnn, ctx.dev, ctx.fm
    _require_trace(ctx, S)
    tr = fm._traces[S]
    ta = time.perf_counter()
    tok = fm.host_embed(images)
    tb = time.perf_counter()
    hin = fm.host_input(tok)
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
    raw = fm._read(tr["outs"])
    th = time.perf_counter()
    fin = fm._finish(raw, images, S)
    ti = time.perf_counter()
    d = {k: round((b - a) * 1e3, 4) for k, a, b in (
        ("host_embed_ms", ta, tb), ("host_input_ms", tb, tc), ("upload_ms", td_, te), ("execute_dispatch_ms", te, tf),
        ("execute_ms", te, tg), ("read_ms", tg, th), ("finish_ms", th, ti))}
    d["sum_ms"] = round(sum(d[k] for k in ("host_embed_ms", "host_input_ms", "upload_ms", "execute_ms", "read_ms",
                                           "finish_ms")), 4)
    return d, fin


def _case(ctx, args, S, res) -> None:
    import torch

    tv, keys = ctx.tv, ctx.tv._PCC_KEYS
    images = ctx.images[S]
    res["loadavg"] = [round(v, 2) for v in os.getloadavg()]
    apps, err = gd.gpu_compute_apps()
    res["gpu_compute_apps"] = apps if err is None else f"unknown: {err}"
    res["timing_valid"] = bool(res["loadavg"][0] <= gd.LOADAVG_MAX and not apps and err is None)
    res["timing_valid_sample"] = "loadavg[0]: 1-min load average read right before this case's warm-up call"
    ms, first = _e2e_call(ctx, S, images)                 # test_vggt.py:129, untimed there
    res["warmup_ms"] = round(ms, 4)
    first = {k: first[k] for k in keys if k in first}
    lat, same, out = [], [], None
    for _ in range(args.runs):
        ms, out = _e2e_call(ctx, S, images)
        lat.append(round(ms, 4))
        same.append(_same(keys, out, first))
    res["latency_ms_all"], res["latency_ms"] = lat, min(lat)
    res["repeat_identical_all"], res["repeat_identical"] = same, bool(all(same))
    ref = ctx.ref_out[S]
    pcc_min, per_key = tv.multi_pcc(ref, out, keys)        # the LAST timed output, as test_vggt.py:137
    res["pcc_min"], res["pcc_per_key"] = float(pcc_min), {k: float(v) for k, v in per_key.items()}
    res["pcc64_per_key"] = {k: float(ctx.m64.pcc64(ref[k], out[k])) for k in keys
                            if isinstance(ref.get(k), torch.Tensor) and isinstance(out.get(k), torch.Tensor)}
    res["pcc64_min"] = min(res["pcc64_per_key"].values()) if res["pcc64_per_key"] else None
    scored = {"pcc": sorted(per_key), "pcc64": sorted(res["pcc64_per_key"])}
    res["pcc_keys_complete"] = bool(scored["pcc"] == scored["pcc64"] == sorted(keys))
    res["test_vggt_status"] = "PASS" if pcc_min >= 0.99 else "FAIL"     # test_vggt.py:208; recorded, not a check
    last, out = {k: out[k] for k in keys if k in out}, None
    res["decomp"] = []
    for _ in range(args.decomp):
        d, fin = _decomposed_replay(ctx, S, images)
        d["identical_to_timed"] = _same(keys, fin, last)
        res["decomp"].append(d)
    res["decomp_min"] = {k: min(d[k] for d in res["decomp"]) for k in DECOMP_FIELDS} if res["decomp"] else None
    gd._finish_checks(res, [
        gd._check("repeat_identical", res["repeat_identical"], True, res["repeat_identical"]),
        gd._check("pcc_keys_complete", scored, sorted(keys), res["pcc_keys_complete"])])


def _run_cases(ctx, args, report, prog, out_path) -> int:
    rc, stop = 0, False
    for S in args.S_list:
        if stop:
            report["cases"].append({"S": S, "status": "skipped"})
            continue
        res = {"S": S, "status": "running"}
        report["cases"].append(res)
        try:
            with prog.phase(f"S={S}"):
                _case(ctx, args, S, res)
        except KeyboardInterrupt:
            res["status"] = "interrupted"
            raise
        except Exception as e:  # noqa: BLE001 -- recorded; the remaining S are skipped (rc 3)
            res["status"] = "error"
            res["error"] = f"{type(e).__name__}: {e}"[:4000]
            res["traceback"] = traceback.format_exc()[-4000:]
        finally:
            gd.write_json(out_path, report)
        prog.log(f"S={S} {res['status']} latency_ms {res.get('latency_ms')} pcc {res.get('pcc_min')} "
                 f"pcc64 {res.get('pcc64_min')} {res.get('error', '')[:800]}")
        if res["status"] == "error":
            rc, stop = 3, True
        elif res["status"] != "pass":
            rc = max(rc, 1)
    return rc


def _measure(ctx, args, report, prog, out_path) -> int:
    """Design 4 steps 2-6.  ``ctx.imported`` is set right before ``import ttnn`` (an exception before it is rc 2)."""
    import torch

    tv = ctx.tv
    gd.allow_ptrace()
    report["host"]["torch_threads"] = torch.get_num_threads()
    ctx.m64 = _load_omega_metrics()
    with prog.phase("reference"):                        # fp32 CPU reference, test_vggt.py:123-127
        ref = tv.load_vggt(eval_mode=True)
        with torch.no_grad():
            for S in args.S_list:
                ctx.images[S] = tv._make_inputs(1, S, IMG_SIZE)
                o = ref(ctx.images[S])
                ctx.ref_out[S] = {k: o[k] for k in tv._PCC_KEYS if isinstance(o.get(k), torch.Tensor)}
                lack = sorted(set(tv._PCC_KEYS) - set(ctx.ref_out[S]))
                if lack:                                       # before the device is opened (rc 2)
                    raise gd.Refusal(f"reference outputs at S={S} lack {lack} of _PCC_KEYS {list(tv._PCC_KEYS)}")
        ref = o = None
        gc.collect()

    # ---- the device
    report["host"]["loadavg_at_device_phase_start"] = [round(v, 2) for v in os.getloadavg()]   # after the reference
    ctx.imported = True
    with prog.phase("import"):
        import ttnn
    ctx.ttnn = ttnn
    l1_small, trace_region = ctx.tvm.l1_small_bytes(), ctx.tvm.trace_region_bytes()
    trace_kw = {"trace_region_size": trace_region} if trace_region else {}      # test_vggt.py:165-167
    held = []                       # a SIGINT during the C++ open_device is raised once `dev` is bound
    prev_int = signal.signal(signal.SIGINT, lambda signum, frame: held.append(signum))
    try:
        with prog.phase("open_device"):
            ctx.dev = ttnn.open_device(device_id=DEVICE_ID, l1_small_size=l1_small, **trace_kw)
    finally:
        signal.signal(signal.SIGINT, prev_int)
    if held:
        raise KeyboardInterrupt
    dev = ctx.dev
    program_cache = hasattr(dev, "enable_program_cache")      # test_vggt.py:168-171 (VGGT_NO_PROGRAM_CACHE refused)
    if program_cache:
        dev.enable_program_cache()
    g = dev.compute_with_storage_grid_size()
    report["device"] = {"arch": str(dev.arch()), "grid": [int(g.x), int(g.y)], "device_id": DEVICE_ID,
                        "l1_small_size": l1_small, "trace_region_size": trace_region,
                        "enable_program_cache_called": program_cache}
    report["mem"]["after_open"] = gd.memory_view(ttnn, dev, gd.MV4)
    gd.write_json(out_path, report)

    prewarm = tuple(args.prewarm_list)
    t0 = time.perf_counter()
    with prog.phase("install"):
        _, deliver = _deferred(lambda: ctx.tvm._ensure_installed(dev, prewarm_seqs=prewarm))
    report["install_s"] = round(time.perf_counter() - t0, 3)
    if deliver is not None:
        deliver()                   # the held SIGINT: KeyboardInterrupt, every trace released in clean-up
    ctx.fm = fm = ctx.tvm.fused_model()
    traces = sorted(fm._traces) if fm is not None else None
    report["knobs"] = fm.cfg.as_dict() if fm is not None else None
    default = ctx.fused.FusedConfig({}).as_dict()
    report["install_checks"] = [
        gd._check("install.traces", traces, list(prewarm), traces == list(prewarm)),
        gd._check("install.knobs_default", report["knobs"], default, report["knobs"] == default)]
    report["mem"]["after_install"] = gd.memory_view(ttnn, dev, gd.MV4)
    gd.write_json(out_path, report)
    if all(c["ok"] for c in report["install_checks"]):
        rc = _run_cases(ctx, args, report, prog, out_path)
    else:
        prog.log(f"install checks failed: {report['install_checks']} -- no vggt_forward call")
        report["cases"] = [{"S": S, "status": "skipped"} for S in args.S_list]
        rc = 1
    report["mem"]["after_replays"] = gd.memory_view(ttnn, dev, gd.MV4)
    peak = report["mem"]["peak_dram_mb_test_vggt_raw"] = float(tv.device_peak_dram_mb(dev))
    report["mem"]["peak_dram_available"] = peak != 0.0          # 0.0 = test_vggt.py:84 "not accessible"
    report["mem"]["peak_dram_mb_test_vggt"] = peak if peak != 0.0 else None
    if peak == 0.0:
        prog.log("test_vggt's device_peak_dram_mb returned 0.0 (not accessible on this tt-metal): recorded as null; "
                 "the print_result lines below keep tt-vggt's format")
    for c in report["cases"]:
        if "pcc_min" in c:
            tv.print_result("end_to_end", c["pcc_min"], c["latency_ms"], c["test_vggt_status"], peak,
                            c["pcc_per_key"], seq=c["S"])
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
    if why is None and (_under(os.getcwd(), TTVGGT) or _under(os.getcwd(), args.export_abs)):
        why = f"working directory {os.getcwd()} is in ~/tt-vggt or the export (tt-metal writes generated/ there)"
    if why is not None:
        print(f"[p4v] refusing (rc 2, device not opened): {why}", flush=True)
        return 2

    if signal.getsignal(signal.SIGINT) == signal.SIG_IGN:
        signal.signal(signal.SIGINT, signal.default_int_handler)      # inherited SIG_IGN (golden_driver.py)
        print("[p4v] SIGINT was ignored at start (inherited); default handler restored", flush=True)
    prog = Progress()
    report = {
        "schema": SCHEMA, "argv": sys.argv if argv is None else argv, "start": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "end": None, "exit_code": None, "interrupted": False, "all_ok": False, "host_check": args.host_check,
        "git": gd._git_info(),
        "env": {k: v for k, v in sorted(os.environ.items()) if k.startswith(ENV_PREFIXES) or k in ENV_KEYS},
        "host": {"cpu_count": os.cpu_count(), "loadavg_start": list(os.getloadavg()), "gpu_compute_apps": apps},
        "phases_s": prog.phases, "runner": _self_record(), "ttvggt_tree": {"path": TTVGGT},
        "prewarm": args.prewarm_list, "S": args.S_list,
        "runs": args.runs, "decomp": args.decomp, "mem": {}, "cases": [],
    }
    rc, verified, untouched = 2, False, None
    ctx = SimpleNamespace(ttnn=None, dev=None, tvm=None, fm=None, imported=False, images={}, ref_out={})
    try:
        try:
            with prog.phase("verify"):
                tv, mods = verify_sources(args, report)
        except gd.Refusal as e:
            print(f"[p4v] refusing (rc 2, device not opened): {e}", flush=True)
            return 2
        verified = True
        ctx.tv, ctx.tvm, ctx.fused = tv, mods[TTNN_VGGT], mods[FUSED]
        prog.log(f"sources ok: export {report['export']['files_checked']} files = {COMMIT}, vggt_ref "
                 f"{report['vggt_ref']['head']}, weights {report['weights']['size']} B")
        rc = 0 if args.host_check else _measure(ctx, args, report, prog, out_path)
    except KeyboardInterrupt:
        rc = 130
        report["interrupted"] = True
        print("[p4v] KeyboardInterrupt (watchdog SIGINT): releasing and closing the device", flush=True)
    except Exception as e:  # noqa: BLE001 -- recorded; the device is closed below
        rc = 3 if ctx.imported else 2
        report["error"] = f"{type(e).__name__}: {e}"[:4000]
        report["traceback"] = traceback.format_exc()[-4000:]
        print(f"[p4v] ERROR {report['error'][:800]}", flush=True)
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)   # the clean-up below must reach close_device
        cleanup = []
        if ctx.dev is not None:
            ctx.fm = None
            try:            # a trace launched by a non-blocking execute_trace completes before any release_trace
                ctx.ttnn.synchronize_device(ctx.dev)
            except Exception as e:  # noqa: BLE001 -- e.g. a capture left open by a failed install; release anyway
                cleanup.append(f"synchronize_device before release: {type(e).__name__}: {e}"[:800])
            try:
                with prog.phase("release"):
                    report["released"] = ctx.tvm.release_device_state()    # traces first, then device tensors
            except Exception as e:  # noqa: BLE001
                cleanup.append(f"release_device_state: {type(e).__name__}: {e}")
            report["mem"]["after_release"] = gd.memory_view(ctx.ttnn, ctx.dev, gd.MV4)
            gc.collect()
            try:
                with prog.phase("close_device"):
                    ctx.ttnn.close_device(ctx.dev)
                prog.log("device closed")
            except Exception as e:  # noqa: BLE001
                cleanup.append(f"close_device: {type(e).__name__}: {e}")
            ctx.dev = None
        if cleanup:
            report["cleanup_errors"] = cleanup
            rc = 3 if rc == 0 else rc
        mem = report["mem"]
        if "after_release" in mem:
            a = {k: (mem.get(k) or {}) for k in ("after_open", "after_install", "after_release")}
            mem["derived"] = {
                "trace_total": td._diff(gd._alloc(a["after_install"].get("TRACE")),
                                        gd._alloc(a["after_release"].get("TRACE"))),
                "dram_install": td._diff(gd._alloc(a["after_install"].get("DRAM")),
                                         gd._alloc(a["after_open"].get("DRAM")))}
        if verified:
            untouched = untouched_check(report["ttvggt_tree"])
            prog.log(f"~/tt-vggt untouched: {untouched} {report['ttvggt_tree'].get('changed_since_start', '')}")
            if not untouched and rc == 0:
                rc = 1
        report["end"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        report["exit_code"] = rc
        cases_ok = args.host_check or (len(report["cases"]) == len(args.S_list)
                                       and all(c.get("status") == "pass" for c in report["cases"]))
        report["all_ok"] = bool(rc == 0 and not cleanup and untouched and cases_ok)
        if out_path is not None and (verified or report["interrupted"] or "error" in report):
            try:
                gd.write_json(out_path, report)
                prog.log(f"wrote {out_path}")
            except Exception as e:  # noqa: BLE001
                print(f"[p4v] could not write {out_path}: {type(e).__name__}: {e}", flush=True)
    for c in report["cases"]:
        prog.log(f"summary S={c.get('S')}: {c.get('status')} latency_ms {c.get('latency_ms')} pcc {c.get('pcc_min')} "
                 f"pcc64 {c.get('pcc64_min')} test_vggt {c.get('test_vggt_status')} "
                 f"repeat_identical {c.get('repeat_identical')}")
    prog.log(f"exit {rc}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
