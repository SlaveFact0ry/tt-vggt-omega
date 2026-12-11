"""SPIKE-G: is ``ttnn.generic_op`` a usable path on the p150a (Blackhole)?  A spike, not part of the port: it answers
"does this path work here", and "it does not work" is a valid answer.  No workarounds: no retries, no alternative
kernel paths or source types, no error swallowing.  A failing sub-step ends the run with the complete error text
(exception type, message, full traceback) in the JSON and in the log.  The port class is not used; G4 mirrors its
trace call pattern (``TtVggtOmega._capture`` / ``__call__`` / ``_release_trace``) and imports its SIGINT deferral
helper ``_call_sigint_deferred`` unchanged.

Start it ONLY through the watchdog (board lock, ``tt-smi -s`` check, separate session, SIGINT/SIGTERM only); run any
other way it refuses before ``import ttnn``.  One step per process, in this order, each only after the previous one
passed:

    port/device/board_run.sh spikeg_g1 600 --wait 30 --logs port/results/SPIKE-G_device --owner agent-SPIKEG -- \\
      port/spike/generic/spike_generic.py --step g1
    port/device/board_run.sh spikeg_g2 600 --wait 30 --logs port/results/SPIKE-G_device --owner agent-SPIKEG -- \\
      port/spike/generic/spike_generic.py --step g2
    port/device/board_run.sh spikeg_g3 300 --wait 30 --logs port/results/SPIKE-G_device --owner agent-SPIKEG -- \\
      port/spike/generic/spike_generic.py --step g3
    port/device/board_run.sh spikeg_g4 300 --wait 30 --logs port/results/SPIKE-G_device --owner agent-SPIKEG -- \\
      port/spike/generic/spike_generic.py --step g4

``--kernel tree|repo`` picks the compute kernel for g3 / g4 (default repo); g1 is always tree and g2 always repo.
``--out PATH`` overrides the JSON path ``$BOARD_LOGS/$BOARD_RUN_NAME.json``.

The program (every step) is tt-metal's ``test_eltwise_exp`` (``tests/ttnn/unit_tests/operations/debug/
test_generic_op.py`` at the pinned 8b98410e730), moved to the device's own grid: ``all_cores`` = the whole
``device.compute_with_storage_grid_size()`` (11 x 10 on this board), ``ttnn.split_work_to_cores(all_cores, n)``.  The
compute kernel takes its per-core tile count as compile-time argument 0, so a split into two core groups gets the
same compute kernel file twice, once per group with that group's count; reader and writer (tt-metal tree files,
always) span all used cores and get each core's own count and start tile as runtime args.  Input
``torch.rand([1, n, 32, 32])`` (``torch.Generator().manual_seed(seed)``) rounded to bf16, uploaded bf16 TILE DRAM
interleaved; output pre-allocated with ``ttnn.allocate_tensor_on_device`` as in the test.

Compute kernel sources (``--kernel``):
  tree  ``tests/tt_metal/tt_metal/test_kernels/compute/eltwise_sfpu.cpp`` (relative, as in the test; tt-metal resolves
        it against its root, ``TT_METAL_RUNTIME_ROOT``)
  repo  ``models/demos/vggt_omega/tt/kernels/eltwise_sfpu.cpp``, a byte-identical copy, passed as an absolute path built
        at run time from the repo root (recorded with the home directory as ``~``)
Before ``import ttnn`` the driver hashes both files; ``--kernel repo`` with a copy that is not byte-identical is
refused (rc 2).

Steps (PCC_MIN = 0.9999 is this driver's own threshold, not a project line):
  g1  tree kernel; num_tiles 1, 64, 704 in this order, stop at the first failure.  Per count: the split (cores and
      tiles per group), program-cache entries before / after, the call's wall time (``synchronize_device`` before
      and after), the output read back; pcc64 and max |err| in float64 against ``torch.exp`` of the bf16-rounded input
      (primary); then, only after that result is recorded, ``ttnn.exp`` of the same input as an extra device op:
      bit equality, differing elements, max |diff|, ``torch.allclose`` (what the original test asserted).
      Pass per count: the call returned, output shape [1, n, 32, 32] and dtype bf16, every value finite,
      pcc64 >= PCC_MIN.  The ``ttnn.exp`` comparison is recorded, never judged.
  g2  as g1 with the repo kernel (absolute path).  If tt-metal refuses the path the error is recorded and the run
      ends (no other source type is tried).
  g3  one shape, 64 tiles (one core group of 64 cores x 1 tile).  Call A: fresh input X1 (seed 0), output OA.
      Call B: the same input tensor, a new output OB (descriptor rebuilt for OB's address).  Call C: a new input
      tensor X2 (seed 1, new device buffer; X1 stays allocated so the address differs), a new output OC.  Per call:
      cache entries before / after, wall time, buffer addresses, ``ttnn.compute_program_descriptor_hash``, pcc64 /
      max |err| against ``torch.exp`` of its input.  Pass: A correct for X1 (pcc64 >= PCC_MIN, finite); B adds no
      cache entry; C correct for X2 (pcc64 >= PCC_MIN, finite) AND bit-different from A's output.  Recorded, not
      judged: B bit-equal to A, whether C added an entry, pcc64 of C against exp(X1).  A failing A ends the step.
  g4  one shape, 64 tiles; graph ``z = ttnn.add(generic_exp(x), x)``.  (1) eager once with data D (seed 0) on
      fresh tensors -> host ``z_eager``, eager tensors freed; (2) the persistent trace input (``ttnn.to_device`` of a
      host tensor holding D) and the generic op's persistent output (generic_op needs it pre-allocated) allocated,
      one warm run on them while no trace is live (as ``TtVggtOmega._capture``), its result read and freed;
      ``begin_trace_capture`` / graph / ``end_trace_capture`` (cq 0, SIGINT deferred around begin and end),
      ``synchronize_device``, ``ttnn.mark_corruptible`` on the trace tensors if present (as the port); (3) three
      replays, each: ``copy_host_to_device_tensor`` (D) -> ``synchronize_device`` -> ``execute_trace``
      (blocking=False) -> ``synchronize_device`` -> ``to_torch``; then one replay with D2 (seed 1), compared with
      ``exp(D2) + D2`` (float64) by pcc64 (shows whether a replay recomputes); (4) ``release_trace`` (SIGINT
      deferred), the trace tensors freed.  While the trace exists the only device calls are
      copy_host_to_device_tensor, execute_trace, synchronize_device, to_torch (host tensors D and D2 are made before
      the capture).  Pass: the three D replays bit-equal to each other and to ``z_eager``.  Every comparison is
      recorded (bit-equal, differing elements, max |diff|).

Every device call that could hang is preceded by a flushed ``[spg +<s>] -> ...`` line, so the watchdog log shows
where a stall happened.  No waits, retries or timeouts of its own: the watchdog's ``<limit_s>`` is the only limit.

JSON schema ``spike-g/1`` (``$BOARD_LOGS/$BOARD_RUN_NAME.json``; rewritten atomically after opening the device,
after every sub-step, and at the end, so a hang or crash leaves the last completed sub-step on disk):
  schema, argv, start, end, exit_code, interrupted, pass, failed_at, git {head, dirty_tracked},
  env {TT_/TTNN_/OMEGA_/BOARD_ variables}, step, pcc_min, pcc_min_note,
  kernel {choice, compute_source_passed, source_type, tree {path, sha256}, repo {path, sha256}, identical,
          reader, writer, root_env},
  device {arch, grid, l1_small_size, trace_region_size}, phases_s,
  substeps [{name, inputs, results, checks, fail_reasons, status, pass, error, traceback}],
  verdict {checks, fail_reasons, status, pass} (g3, g4), error, traceback, cleanup_errors.
Sub-step ``results`` hold the split ``{num_cores, core_grid, groups [{ranges, cores, tiles_per_core}],
tiles_assigned}``, ``descriptor_hash``, calls ``{cache_entries_before, cache_entries_after, cache_entries_added,
call_ms, host_return_ms, addresses}``, ``accuracy {pcc64, max_abs_err, finite, reference}`` and comparisons
``{bit_equal, n_diff, numel, max_abs_diff}``.

Exit codes (as the other drivers): 0 every judged sub-step passed; 1 a check failed (device ran, numbers recorded);
2 refused, device not opened (environment, lock guard, GPU busy, out path, kernel files) -- also an exception before
``import ttnn``; 3 any exception from ``import ttnn`` on (the generic_op call included; the device is closed in
``finally``, a live trace released first); 130 KeyboardInterrupt (the watchdog's SIGINT; ``interrupted: true``).
"""
from __future__ import annotations

import argparse
import hashlib
import os
import signal
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
DEVICE_DIR = os.path.normpath(os.path.join(HERE, "..", "..", "device"))
if DEVICE_DIR not in sys.path:
    sys.path.insert(0, DEVICE_DIR)
import golden_driver as gd  # noqa: E402  (unchanged; its helpers are reused, not copied)

R = gd.R
SCHEMA = "spike-g/1"
STEPS = ("g1", "g2", "g3", "g4")
FIXED_KERNEL = {"g1": "tree", "g2": "repo"}
DEFAULT_KERNEL = {"g1": "tree", "g2": "repo", "g3": "repo", "g4": "repo"}
G12_TILES = (1, 64, 704)
G34_TILES = 64                    # one core group (64 cores x 1 tile); the original test's size
SEED_1, SEED_2 = 0, 1             # first data (g1 / g2 / X1 / D) and second data (X2 / D2)
PCC_MIN = 0.9999
PCC_MIN_NOTE = "this driver's own pass threshold for the spike (not a project line)"
ROOT_ENV = "TT_METAL_RUNTIME_ROOT"    # tt-metal's kernel-path root (tt_metal/llrt/rtoptions.cpp at 8b98410e730)
REFUSED_ENV = ("TT_METAL_TRACE_ALLOC_TRACKING",)   # its execute_trace wrapper changes the replay path (trace_driver.py)

TREE_COMPUTE = "tests/tt_metal/tt_metal/test_kernels/compute/eltwise_sfpu.cpp"
REPO_COMPUTE = os.path.join("models", "demos", "vggt_omega", "tt", "kernels", "eltwise_sfpu.cpp")
READER = "ttnn/cpp/ttnn/operations/eltwise/unary/device/kernels/dataflow/reader_unary_interleaved_start_id.cpp"
WRITER = "ttnn/cpp/ttnn/operations/eltwise/unary/device/kernels/dataflow/writer_unary_interleaved_start_id.cpp"
IN_CB, OUT_CB = 0, 16
CB_PAGE = 2 * 1024                # one bf16 tile
CB_TOTAL = 2 * CB_PAGE            # two pages, as in the test
SFPU_DEFINES = [("SFPU_OP_EXP_INCLUDE", "1"), ("SFPU_OP_CHAIN_0", "exp_tile_init(); exp_tile(0);")]
DATA_NOTE = "torch.rand(shape, generator=torch.Generator().manual_seed(seed)).to(torch.bfloat16)"


# ============================================================================ host-side helpers (no ttnn)

def tilde(path: str) -> str:
    """``path`` with the home directory written as ``~`` (the JSON and the log never name it)."""
    home = os.path.expanduser("~")
    if path == home or path.startswith(home + os.sep):
        return "~" + path[len(home):]
    return path


def sha256_of(path: str):
    if not os.path.isfile(path):
        return None
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def parse_args(argv):
    ap = argparse.ArgumentParser(
        prog="spike_generic.py",
        description="SPIKE-G: does ttnn.generic_op work on the p150a? One step per process (g1 eager tree kernel, "
                    "g2 repo kernel by absolute path, g3 program cache, g4 trace). Start it through "
                    "port/device/board_run.sh; run any other way it refuses before importing ttnn.")
    ap.add_argument("--step", required=True, choices=STEPS,
                    help="g1: tree kernel, 1/64/704 tiles; g2: repo kernel copy by absolute path, 1/64/704 tiles; "
                         "g3: program cache (calls A, B, C at 64 tiles); g4: trace of add(generic_exp(x), x)")
    ap.add_argument("--kernel", default=None, choices=("tree", "repo"),
                    help="compute kernel source for g3/g4 (default repo); g1 is always tree, g2 always repo")
    ap.add_argument("--out", default=None, help="JSON path (default $BOARD_LOGS/$BOARD_RUN_NAME.json)")
    args = ap.parse_args(argv)
    fixed = FIXED_KERNEL.get(args.step)
    if fixed is not None and args.kernel not in (None, fixed):
        ap.error(f"--step {args.step} always uses the {fixed} kernel")
    args.kernel = args.kernel or DEFAULT_KERNEL[args.step]
    return args


def kernel_record(choice: str):
    """(record, refusal or None) of the compute kernel files; pure Python, before ``import ttnn``."""
    root = os.environ.get(ROOT_ENV)
    rec = {"choice": choice, "compute_source_passed": None, "source_type": "FILE_PATH", "root_env": ROOT_ENV,
           "tree": {"path": None, "sha256": None}, "repo": {"path": REPO_COMPUTE, "sha256": None},
           "identical": None, "reader": READER, "writer": WRITER}
    repo_abs = os.path.join(R, REPO_COMPUTE)
    rec["repo"]["sha256"] = sha256_of(repo_abs)
    if not root:
        return rec, f"{ROOT_ENV} unset: the tree kernel's location (tt-metal's kernel-path root) is unknown"
    tree_abs = os.path.join(root, TREE_COMPUTE)
    rec["tree"] = {"path": tilde(tree_abs), "sha256": sha256_of(tree_abs)}
    if rec["tree"]["sha256"] and rec["repo"]["sha256"]:
        rec["identical"] = rec["tree"]["sha256"] == rec["repo"]["sha256"]
    if rec["tree"]["sha256"] is None:
        return rec, f"tree kernel missing: {tilde(tree_abs)}"
    if choice == "tree":
        rec["compute_source_passed"] = TREE_COMPUTE
        return rec, None
    rec["compute_source_passed"] = tilde(repo_abs)
    if rec["repo"]["sha256"] is None:
        return rec, f"repo kernel copy missing: {REPO_COMPUTE}"
    if not rec["identical"]:
        return rec, (f"repo kernel copy {REPO_COMPUTE} (sha256 {rec['repo']['sha256']}) is not byte-identical to the "
                     f"tree file (sha256 {rec['tree']['sha256']})")
    return rec, None


def compute_source(choice: str) -> str:
    """The ``kernel_source`` string passed to ttnn: the test's relative path, or the repo copy's absolute path."""
    return TREE_COMPUTE if choice == "tree" else os.path.join(R, REPO_COMPUTE)


class Progress(gd.Progress):
    """``[spg +<elapsed_s>] ...`` lines on stdout (the watchdog log); ``phase`` records ``phases_s``."""

    def log(self, msg: str) -> None:
        print(f"[spg +{time.perf_counter() - self.t0:.1f}] {msg}", flush=True)


# ============================================================================ the run context

class Ctx:
    """Modules, device, report and the device objects the ``finally`` must clean up (``live``, ``trace``)."""

    def __init__(self, torch, ttnn, dev, metrics, report, out_path, prog, kernel_src):
        self.torch, self.ttnn, self.dev, self.metrics = torch, ttnn, dev, metrics
        self.report, self.out_path, self.prog, self.kernel_src = report, out_path, prog, kernel_src
        self.live = {}            # name -> device tensor, freed in the caller's finally
        self.trace = None         # {"tid", "release_attempted"} while a trace may exist (g4)
        self.current = None       # the sub-step being run (an exception is recorded there)

    def log(self, msg: str) -> None:
        self.prog.log(msg)

    def write(self) -> None:
        gd.write_json(self.out_path, self.report)

    def substep(self, name: str, inputs: dict) -> dict:
        sub = {"name": name, "inputs": inputs, "results": {}, "checks": [], "fail_reasons": [], "status": None,
               "pass": None, "error": None, "traceback": None}
        self.report["substeps"].append(sub)
        self.current = sub
        self.log(f"sub-step {name} begin")
        return sub

    def finish(self, sub: dict, checks) -> bool:
        """Judge ``sub`` by ``checks`` (an empty list: an observation, ``pass`` stays None); write the JSON."""
        if checks:
            gd._finish_checks(sub, checks)
            sub["pass"] = sub["status"] == "pass"
        else:
            sub["status"] = "observation"
        self.current = None
        self.write()
        self.log(f"sub-step {sub['name']} end: {sub['status']} {sub['fail_reasons'] or ''}")
        return sub["pass"] is not False


# ============================================================================ device helpers

def host_data(torch, shape, seed):
    g = torch.Generator().manual_seed(seed)
    return torch.rand(shape, generator=g).to(torch.bfloat16)


def upload(ctx, name, x):
    """Eager upload as in the test: bf16, TILE, DRAM interleaved."""
    ttnn = ctx.ttnn
    ctx.log(f"-> from_torch {name} {list(x.shape)} to the device")
    ctx.live[name] = ttnn.from_torch(x, dtype=ttnn.bfloat16, layout=ttnn.TILE_LAYOUT, device=ctx.dev,
                                     memory_config=ttnn.DRAM_MEMORY_CONFIG)
    return ctx.live[name]


def allocate(ctx, name, shape):
    """Pre-allocated output as in the test."""
    ttnn = ctx.ttnn
    ctx.log(f"-> allocate_tensor_on_device {name} {list(shape)}")
    ctx.live[name] = ttnn.allocate_tensor_on_device(ttnn.Shape(shape), ttnn.bfloat16, ttnn.TILE_LAYOUT, ctx.dev,
                                                    ttnn.DRAM_MEMORY_CONFIG)
    return ctx.live[name]


def free(ctx, *names):
    for name in names:
        t = ctx.live.pop(name, None)
        if t is not None:
            ctx.log(f"-> deallocate {name}")
            ctx.ttnn.deallocate(t)


def read(ctx, name, t):
    ctx.log(f"-> to_torch {name}")
    return ctx.ttnn.to_torch(t)


def _crs_list(crs):
    return [[int(r.start.x), int(r.start.y), int(r.end.x), int(r.end.y)] for r in crs.ranges()]


def _crs_cores(crs) -> int:
    return sum((int(r.end.x) - int(r.start.x) + 1) * (int(r.end.y) - int(r.start.y) + 1) for r in crs.ranges())


def exp_program(ctx, x, out, n_tiles):
    """(ProgramDescriptor, split record) of the test's exp program on the device grid (module docstring)."""
    ttnn = ctx.ttnn
    g = ctx.dev.compute_with_storage_grid_size()
    all_cores = ttnn.CoreRangeSet([ttnn.CoreRange(ttnn.CoreCoord(0, 0), ttnn.CoreCoord(g.x - 1, g.y - 1))])
    num_cores, core_grid, group_1, group_2, work_1, work_2 = ttnn.split_work_to_cores(all_cores, n_tiles)
    groups = [(group_1, work_1)]
    if len(group_2.ranges()) > 0:
        groups.append((group_2, work_2))

    in_cb = ttnn.CBDescriptor(
        total_size=CB_TOTAL, core_ranges=core_grid,
        format_descriptors=[ttnn.CBFormatDescriptor(buffer_index=IN_CB, data_format=ttnn.bfloat16,
                                                    page_size=CB_PAGE)])
    out_cb = ttnn.CBDescriptor(
        total_size=CB_TOTAL, core_ranges=core_grid,
        format_descriptors=[ttnn.CBFormatDescriptor(buffer_index=OUT_CB, data_format=ttnn.bfloat16,
                                                    page_size=CB_PAGE)])
    reader_ct = ttnn.TensorAccessorArgs(x).get_compile_time_args()
    writer_ct = [OUT_CB]
    writer_ct.extend(ttnn.TensorAccessorArgs(out).get_compile_time_args())

    reader_rt, writer_rt = ttnn.RuntimeArgs(), ttnn.RuntimeArgs()
    current_tile = 0
    for group, work in groups:
        for r in group.ranges():
            for cx in range(r.start.x, r.end.x + 1):
                for cy in range(r.start.y, r.end.y + 1):
                    reader_rt[cx][cy] = [x.buffer_address(), work, current_tile]
                    writer_rt[cx][cy] = [out.buffer_address(), work, current_tile]
                    current_tile += work
    if current_tile != n_tiles:
        raise RuntimeError(f"split bookkeeping: {current_tile} tiles assigned, {n_tiles} expected")

    file_path = ttnn.KernelDescriptor.SourceType.FILE_PATH
    kernels = [
        ttnn.KernelDescriptor(kernel_source=READER, source_type=file_path, core_ranges=core_grid,
                              compile_time_args=reader_ct, runtime_args=reader_rt,
                              config=ttnn.ReaderConfigDescriptor()),
        ttnn.KernelDescriptor(kernel_source=WRITER, source_type=file_path, core_ranges=core_grid,
                              compile_time_args=writer_ct, runtime_args=writer_rt,
                              config=ttnn.WriterConfigDescriptor()),
    ]
    for group, work in groups:     # one compute kernel per core group: the tile count is a compile-time argument
        kernels.append(ttnn.KernelDescriptor(kernel_source=ctx.kernel_src, source_type=file_path, core_ranges=group,
                                             compile_time_args=[work, 1], defines=SFPU_DEFINES, runtime_args=[],
                                             config=ttnn.ComputeConfigDescriptor()))
    pd = ttnn.ProgramDescriptor(kernels=kernels, semaphores=[], cbs=[in_cb, out_cb])
    split = {"num_cores": int(num_cores), "core_grid": _crs_list(core_grid),
             "groups": [{"ranges": _crs_list(gr), "cores": _crs_cores(gr), "tiles_per_core": int(w)}
                        for gr, w in groups],
             "tiles_assigned": current_tile}
    return pd, split


def descriptor_hash(ctx, pd):
    return str(ctx.ttnn.compute_program_descriptor_hash(pd))


def timed_generic(ctx, label, io, pd) -> tuple:
    """``synchronize_device; t0; generic_op; t_ret; synchronize_device; t1`` -> (output, call record)."""
    ttnn, dev = ctx.ttnn, ctx.dev
    rec = {"cache_entries_before": dev.num_program_cache_entries()}
    ctx.log(f"-> synchronize_device (before generic_op {label})")
    ttnn.synchronize_device(dev)
    ctx.log(f"-> generic_op {label}")
    t0 = time.perf_counter()
    y = ttnn.generic_op(io, pd)
    t_ret = time.perf_counter()
    ctx.log(f"-> synchronize_device (after generic_op {label})")
    ttnn.synchronize_device(dev)
    t1 = time.perf_counter()
    rec["cache_entries_after"] = dev.num_program_cache_entries()
    rec["cache_entries_added"] = rec["cache_entries_after"] - rec["cache_entries_before"]
    rec["call_ms"] = round((t1 - t0) * 1e3, 4)
    rec["host_return_ms"] = round((t_ret - t0) * 1e3, 4)
    rec["addresses"] = {"inputs": [int(t.buffer_address()) for t in io[:-1]], "output": int(io[-1].buffer_address()),
                        "returned": int(y.buffer_address())}
    ctx.log(f"generic_op {label}: {rec['call_ms']:.3f} ms, cache entries {rec['cache_entries_before']} -> "
            f"{rec['cache_entries_after']}")
    return y, rec


def accuracy(ctx, got, ref64, what) -> dict:
    o = got.double()
    return {"reference": what, "pcc64": ctx.metrics.pcc64(o, ref64),
            "max_abs_err": float((o - ref64).abs().max()), "finite": bool(ctx.torch.isfinite(o).all())}


def _bits(torch, t):
    ints = {1: torch.uint8, 2: torch.int16, 4: torch.int32, 8: torch.int64}
    return t.contiguous().view(ints[t.element_size()])


def compare(torch, a, b) -> dict:
    """Bit equality (dtype and every bit), differing elements, max |a - b| in float64."""
    if tuple(a.shape) != tuple(b.shape) or a.dtype != b.dtype:
        return {"bit_equal": False, "n_diff": None, "numel": int(a.numel()), "max_abs_diff": None,
                "mismatch": f"{a.dtype}{tuple(a.shape)} vs {b.dtype}{tuple(b.shape)}"}
    n_diff = int((_bits(torch, a) != _bits(torch, b)).sum())
    return {"bit_equal": n_diff == 0, "n_diff": n_diff, "numel": int(a.numel()),
            "max_abs_diff": float((a.double() - b.double()).abs().max())}


def output_checks(ctx, prefix, y, shape, acc):
    ttnn = ctx.ttnn
    return [
        gd._check(f"{prefix}.shape", [int(d) for d in y.shape], list(shape), [int(d) for d in y.shape] == list(shape)),
        gd._check(f"{prefix}.dtype", str(y.dtype), str(ttnn.bfloat16), y.dtype == ttnn.bfloat16),
        gd._check(f"{prefix}.finite", acc["finite"], True, acc["finite"]),
        gd._check(f"{prefix}.pcc64", acc["pcc64"], PCC_MIN, acc["pcc64"] >= PCC_MIN),
    ]


# ============================================================================ steps

def step_eager(ctx) -> int:
    """g1 / g2: num_tiles 1, 64, 704; stop at the first failing count."""
    torch = ctx.torch
    for n in G12_TILES:
        shape = [1, n, 32, 32]
        sub = ctx.substep(f"tiles_{n}", {"num_tiles": n, "shape": shape, "seed": SEED_1, "data": DATA_NOTE,
                                         "compute_source": ctx.report["kernel"]["compute_source_passed"]})
        res = sub["results"]
        x = host_data(torch, shape, SEED_1)
        xt = upload(ctx, "x", x)
        ot = allocate(ctx, "out", shape)
        pd, res["split"] = exp_program(ctx, xt, ot, n)
        res["descriptor_hash"] = descriptor_hash(ctx, pd)
        ctx.log(f"tiles {n}: split {res['split']['groups']}")
        y, res["call"] = timed_generic(ctx, f"tiles_{n}", [xt, ot], pd)
        got = read(ctx, "generic_op output", y)
        res["accuracy"] = accuracy(ctx, got, torch.exp(x.double()), "torch.exp of the bf16-rounded input, float64")
        ctx.log(f"tiles {n}: pcc64 {res['accuracy']['pcc64']:.8f} max_abs_err {res['accuracy']['max_abs_err']:.6g}")
        checks = output_checks(ctx, "output", y, shape, res["accuracy"])
        del y
        ctx.write()                                    # the generic_op result is on disk before ttnn.exp runs
        ctx.log("-> ttnn.exp (extra device op: the original test's comparison, recorded only)")
        ctx.live["ttnn_exp"] = ctx.ttnn.exp(xt)
        ref = read(ctx, "ttnn.exp output", ctx.live["ttnn_exp"])
        res["vs_ttnn_exp"] = {**compare(torch, got, ref), "allclose_default": bool(torch.allclose(ref, got)),
                              "note": "recorded only; allclose_default is what test_eltwise_exp asserted"}
        free(ctx, "ttnn_exp", "out", "x")
        if not ctx.finish(sub, checks):
            return 1
    return 0


def step_cache(ctx) -> int:
    """g3: calls A, B, C at G34_TILES (module docstring)."""
    torch = ctx.torch
    n = G34_TILES
    shape = [1, n, 32, 32]
    x1, x2 = host_data(torch, shape, SEED_1), host_data(torch, shape, SEED_2)
    ref1, ref2 = torch.exp(x1.double()), torch.exp(x2.double())
    what1 = "torch.exp(X1) of the bf16-rounded input, float64"
    what2 = "torch.exp(X2) of the bf16-rounded input, float64"
    common = {"num_tiles": n, "shape": shape, "data": DATA_NOTE,
              "compute_source": ctx.report["kernel"]["compute_source_passed"]}

    sub = ctx.substep("A", {**common, "input": f"X1 (seed {SEED_1}), new device buffer", "output": "new (OA)"})
    res = sub["results"]
    xt1 = upload(ctx, "X1", x1)
    oa = allocate(ctx, "OA", shape)
    pd, res["split"] = exp_program(ctx, xt1, oa, n)
    res["descriptor_hash"] = descriptor_hash(ctx, pd)
    y, res["call"] = timed_generic(ctx, "A", [xt1, oa], pd)
    got_a = read(ctx, "A output", y)
    res["accuracy"] = accuracy(ctx, got_a, ref1, what1)
    checks = output_checks(ctx, "A", y, shape, res["accuracy"])
    del y
    if not ctx.finish(sub, checks):
        return 1
    added_a = res["call"]["cache_entries_added"]

    sub = ctx.substep("B", {**common, "input": "the same X1 tensor as A", "output": "new (OB)",
                            "descriptor": "rebuilt for OB's address"})
    res = sub["results"]
    ob = allocate(ctx, "OB", shape)
    pd, res["split"] = exp_program(ctx, xt1, ob, n)
    res["descriptor_hash"] = descriptor_hash(ctx, pd)
    y, res["call"] = timed_generic(ctx, "B", [xt1, ob], pd)
    got_b = read(ctx, "B output", y)
    del y
    res["accuracy"] = accuracy(ctx, got_b, ref1, what1)
    res["vs_A"] = compare(torch, got_b, got_a)
    b_added = res["call"]["cache_entries_added"]
    ctx.finish(sub, [gd._check("B.cache_entries_added", b_added, 0, b_added == 0,
                               f"call B added {b_added} program-cache entries (expected a cache hit)")])

    sub = ctx.substep("C", {**common, "input": f"X2 (seed {SEED_2}), new device buffer (X1 still allocated)",
                            "output": "new (OC)"})
    res = sub["results"]
    xt2 = upload(ctx, "X2", x2)
    oc = allocate(ctx, "OC", shape)
    pd, res["split"] = exp_program(ctx, xt2, oc, n)
    res["descriptor_hash"] = descriptor_hash(ctx, pd)
    y, res["call"] = timed_generic(ctx, "C", [xt2, oc], pd)
    got_c = read(ctx, "C output", y)
    res["accuracy"] = accuracy(ctx, got_c, ref2, what2)
    res["accuracy_vs_exp_X1"] = accuracy(ctx, got_c, ref1, "torch.exp(X1) (would match if C reused A's input)")
    res["vs_A"] = compare(torch, got_c, got_a)
    res["added_cache_entry"] = res["call"]["cache_entries_added"] != 0      # observation, not a criterion
    checks = output_checks(ctx, "C", y, shape, res["accuracy"])
    del y
    checks.append(gd._check("C.differs_from_A", res["vs_A"]["bit_equal"], False, not res["vs_A"]["bit_equal"],
                            "C's output is bit-equal to A's (X1's result), not X2's"))
    ctx.finish(sub, checks)
    free(ctx, "OC", "X2", "OB", "OA", "X1")

    subs = {s["name"]: s for s in ctx.report["substeps"]}
    verdict = {"observations": {"A_added": added_a, "B_bit_equal_A": subs["B"]["results"]["vs_A"]["bit_equal"],
                                "C_added_cache_entry": subs["C"]["results"]["added_cache_entry"],
                                "descriptor_hash_equal_ABC": len({subs[k]["results"]["descriptor_hash"]
                                                                  for k in "ABC"}) == 1}}
    gd._finish_checks(verdict, [gd._check("B.pass", subs["B"]["pass"], True, subs["B"]["pass"]),
                                gd._check("C.pass", subs["C"]["pass"], True, subs["C"]["pass"])])
    verdict["pass"] = verdict["status"] == "pass"
    ctx.report["verdict"] = verdict
    ctx.write()
    return 0 if verdict["pass"] else 1


def step_trace(ctx, call_sigint_deferred) -> int:
    """g4: eager, warm on the trace tensors, capture, 3 replays (D) + 1 replay (D2), release (module docstring)."""
    torch, ttnn, dev = ctx.torch, ctx.ttnn, ctx.dev
    n = G34_TILES
    shape = [1, n, 32, 32]
    d1, d2 = host_data(torch, shape, SEED_1), host_data(torch, shape, SEED_2)
    graph = "z = ttnn.add(generic_exp(x), x)"
    common = {"num_tiles": n, "shape": shape, "graph": graph, "data": DATA_NOTE,
              "compute_source": ctx.report["kernel"]["compute_source_passed"]}
    ref1 = torch.exp(d1.double()) + d1.double()
    ref2 = torch.exp(d2.double()) + d2.double()

    def graph_call(label, x, mid, pd):
        ctx.log(f"-> generic_op ({label})")
        e = ttnn.generic_op([x, mid], pd)
        ctx.log(f"-> ttnn.add ({label})")
        return ttnn.add(e, x)

    # (1) eager once on fresh tensors
    sub = ctx.substep("eager", {**common, "input": f"D (seed {SEED_1}), fresh tensors"})
    res = sub["results"]
    xe = upload(ctx, "eager_x", d1)
    me = allocate(ctx, "eager_exp", shape)
    pd, res["split"] = exp_program(ctx, xe, me, n)
    res["descriptor_hash"] = descriptor_hash(ctx, pd)
    res["cache_entries_before"] = dev.num_program_cache_entries()
    ctx.live["eager_z"] = graph_call("eager", xe, me, pd)
    ctx.log("-> synchronize_device (eager)")
    ttnn.synchronize_device(dev)
    res["cache_entries_after"] = dev.num_program_cache_entries()
    z_eager = read(ctx, "eager z", ctx.live["eager_z"])
    res["accuracy"] = accuracy(ctx, z_eager, ref1, "exp(D) + D of the bf16-rounded input, float64")
    checks = [gd._check("eager.finite", res["accuracy"]["finite"], True, res["accuracy"]["finite"]),
              gd._check("eager.pcc64", res["accuracy"]["pcc64"], PCC_MIN, res["accuracy"]["pcc64"] >= PCC_MIN)]
    free(ctx, "eager_z", "eager_exp", "eager_x")
    ctx.log("-> synchronize_device (eager tensors freed)")
    ttnn.synchronize_device(dev)
    if not ctx.finish(sub, checks):
        return 1

    # (2) persistent trace tensors, warm run on them (no trace live), capture
    host_d1 = ttnn.from_torch(d1, dtype=ttnn.bfloat16, layout=ttnn.TILE_LAYOUT)       # host tensors, made before
    host_d2 = ttnn.from_torch(d2, dtype=ttnn.bfloat16, layout=ttnn.TILE_LAYOUT)       # the capture
    sub = ctx.substep("warm_on_trace_tensors", {**common, "input": "the persistent trace input holding D",
                                                "exp_output": "persistent, pre-allocated before the capture"})
    res = sub["results"]
    ctx.log("-> to_device (persistent trace input)")
    ctx.live["trace_in"] = ttnn.to_device(host_d1, dev, memory_config=ttnn.DRAM_MEMORY_CONFIG)
    tin = ctx.live["trace_in"]
    tmid = allocate(ctx, "trace_exp", shape)
    pd, res["split"] = exp_program(ctx, tin, tmid, n)
    res["descriptor_hash"] = descriptor_hash(ctx, pd)
    res["addresses"] = {"trace_in": int(tin.buffer_address()), "trace_exp": int(tmid.buffer_address())}
    res["cache_entries_before"] = dev.num_program_cache_entries()
    ctx.live["warm_z"] = graph_call("warm", tin, tmid, pd)
    ctx.log("-> synchronize_device (warm)")
    ttnn.synchronize_device(dev)
    res["cache_entries_after"] = dev.num_program_cache_entries()
    res["vs_eager"] = compare(torch, read(ctx, "warm z", ctx.live["warm_z"]), z_eager)
    free(ctx, "warm_z")
    ctx.finish(sub, [])                                 # observation

    sub = ctx.substep("capture", {**common, "cq_id": 0})
    res = sub["results"]
    trace = ctx.trace = {"tid": None, "release_attempted": False}
    res["cache_entries_before"] = dev.num_program_cache_entries()
    deliver = None
    try:
        def begin():
            trace["tid"] = ttnn.begin_trace_capture(dev, cq_id=0)    # bound while SIGINT is held

        ctx.log("-> begin_trace_capture")
        _, deliver = call_sigint_deferred(begin)
        if deliver:
            deliver()
        ctx.live["trace_z"] = graph_call("capture", tin, tmid, pd)
    finally:
        if trace["tid"] is not None:                    # a begun capture is ended exactly once
            ctx.log("-> end_trace_capture")
            _, deliver = call_sigint_deferred(lambda: ttnn.end_trace_capture(dev, trace["tid"], cq_id=0))
    if deliver:
        deliver()
    ctx.log("-> synchronize_device (after capture)")
    ttnn.synchronize_device(dev)
    res["cache_entries_after"] = dev.num_program_cache_entries()
    res["tid"] = str(trace["tid"])
    tz = ctx.live["trace_z"]
    res["addresses"] = {"trace_in": int(tin.buffer_address()), "trace_exp": int(tmid.buffer_address()),
                        "trace_z": int(tz.buffer_address())}
    res["mark_corruptible"] = hasattr(ttnn, "mark_corruptible")
    if res["mark_corruptible"]:                         # as TtVggtOmega._capture (host bookkeeping, no device call)
        for t in (tin, tmid, tz):
            ttnn.mark_corruptible(t)
    ctx.finish(sub, [])                                 # observation (an exception ends the run)

    # (3) replays: only copy_host_to_device_tensor, execute_trace, synchronize_device, to_torch from here on
    def replay(label, host_in):
        rec = {}
        ctx.log(f"-> copy_host_to_device_tensor ({label})")
        t0 = time.perf_counter()
        ttnn.copy_host_to_device_tensor(host_in, tin, cq_id=0)
        ttnn.synchronize_device(dev)
        rec["upload_ms"] = round((time.perf_counter() - t0) * 1e3, 4)
        ctx.log(f"-> synchronize_device + execute_trace ({label})")
        ttnn.synchronize_device(dev)
        t0 = time.perf_counter()
        ttnn.execute_trace(dev, trace["tid"], cq_id=0, blocking=False)
        t_ret = time.perf_counter()
        ctx.log(f"-> synchronize_device (after execute_trace {label})")
        ttnn.synchronize_device(dev)
        rec["replay_ms"] = round((time.perf_counter() - t0) * 1e3, 4)
        rec["dispatch_ms"] = round((t_ret - t0) * 1e3, 4)
        return read(ctx, f"replay {label} z", tz), rec

    z_first = None
    for i in range(3):
        sub = ctx.substep(f"replay_{i}", {**common, "input": "D copied to the trace input"})
        res = sub["results"]
        z, res["timing"] = replay(f"replay_{i}", host_d1)
        res["vs_eager"] = compare(torch, z, z_eager)
        checks = [gd._check(f"replay_{i}.bit_equal_eager", res["vs_eager"]["bit_equal"], True,
                            res["vs_eager"]["bit_equal"])]
        if z_first is None:
            z_first = z
        else:
            res["vs_replay_0"] = compare(torch, z, z_first)
            checks.append(gd._check(f"replay_{i}.bit_equal_replay_0", res["vs_replay_0"]["bit_equal"], True,
                                    res["vs_replay_0"]["bit_equal"]))
        ctx.finish(sub, checks)

    sub = ctx.substep("replay_d2", {**common, "input": f"D2 (seed {SEED_2}) copied to the trace input"})
    res = sub["results"]
    z2, res["timing"] = replay("replay_d2", host_d2)
    res["accuracy"] = accuracy(ctx, z2, ref2, "exp(D2) + D2 of the bf16-rounded input, float64")
    res["vs_eager"] = compare(torch, z2, z_eager)
    ctx.finish(sub, [])                                 # observation: does a replay recompute?

    # (4) release
    sub = ctx.substep("release", {"tid": str(trace["tid"])})

    def release():
        trace["release_attempted"] = True                # one attempt: the clean-up never retries it
        ttnn.release_trace(dev, trace["tid"])

    ctx.log("-> release_trace")
    _, deliver = call_sigint_deferred(release)
    free(ctx, "trace_z", "trace_exp", "trace_in")
    ctx.trace = None
    ctx.finish(sub, [])
    if deliver:
        deliver()

    subs = {s["name"]: s for s in ctx.report["substeps"]}
    d2 = subs["replay_d2"]["results"]
    verdict = {"observations": {"replay_d2_pcc64": d2["accuracy"]["pcc64"],
                                "replay_d2_bit_equal_eager": d2["vs_eager"]["bit_equal"]}}
    gd._finish_checks(verdict, [gd._check(f"replay_{i}.pass", subs[f"replay_{i}"]["pass"], True,
                                          subs[f"replay_{i}"]["pass"]) for i in range(3)])
    verdict["pass"] = verdict["status"] == "pass"
    ctx.report["verdict"] = verdict
    ctx.write()
    return 0 if verdict["pass"] else 1


# ============================================================================ main

def main(argv=None) -> int:
    args = parse_args(argv)
    apps = []
    why = gd.refuse_reason(os.environ)
    if why is None:
        bad = [k for k in REFUSED_ENV if os.environ.get(k)]
        if bad:
            why = f"{bad} set: its execute_trace wrapper changes the path under test"
    if why is None:
        why = gd.check_guarded()
    if why is None:
        apps, err = gd.gpu_compute_apps()
        if err is not None:
            why = f"cannot check the GPU (nvidia-smi): {err}"
        elif apps:
            why = f"GPU busy, compute apps: {apps} (no GPU job while the board runs)"
    out_path = gd._out_path(args)
    if why is None and out_path is None:
        why = "no --out and BOARD_LOGS / BOARD_RUN_NAME unset"
    kernel, kernel_why = kernel_record(args.kernel)
    if why is None:
        why = kernel_why
    if why is not None:
        print(f"[spg] refusing (rc 2, device not opened): {why}", flush=True)
        return 2

    if signal.getsignal(signal.SIGINT) == signal.SIG_IGN:
        # an inherited SIG_IGN would make the watchdog's SIGINT ineffective (golden_driver.py, 2026-12-06)
        signal.signal(signal.SIGINT, signal.default_int_handler)
        print("[spg] SIGINT was ignored at start (inherited); default handler restored", flush=True)
    prog = Progress()
    report = {
        "schema": SCHEMA, "argv": sys.argv if argv is None else argv,
        "start": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "end": None, "exit_code": None, "interrupted": False,
        "pass": False, "failed_at": None, "git": gd._git_info(),
        "env": {k: tilde(v) for k, v in sorted(os.environ.items()) if k.startswith(gd.ENV_PREFIXES)},
        "step": args.step, "pcc_min": PCC_MIN, "pcc_min_note": PCC_MIN_NOTE, "kernel": kernel,
        "phases_s": prog.phases, "substeps": [], "error": None, "traceback": None,
    }
    prog.log(f"step {args.step}, compute kernel {kernel['choice']}: {kernel['compute_source_passed']}")
    rc = 2
    ttnn = dev = ctx = None
    try:
        gd._add_paths()
        gd.allow_ptrace()
        import torch

        from models.demos.vggt_omega import metrics
        from models.demos.vggt_omega.tt import omega_tables as tables
        from models.demos.vggt_omega.tt.ttnn_vggt_omega import _call_sigint_deferred

        torch.set_grad_enabled(False)
        l1_small, trace_region = tables.l1_small_bytes({}), tables.trace_region_bytes({})   # {} pins the defaults

        rc = 3
        with prog.phase("import"):
            import ttnn
        ttnn.CONFIG.throw_exception_on_fallback = True
        # a SIGINT during the C++ open_device is held until `dev` is bound, then raised here (golden_driver.py)
        held = []
        prev_int = signal.signal(signal.SIGINT, lambda signum, frame: held.append(signum))
        try:
            with prog.phase("open_device"):
                prog.log("-> open_device")
                dev = ttnn.open_device(device_id=0, l1_small_size=l1_small, trace_region_size=trace_region)
        finally:
            signal.signal(signal.SIGINT, prev_int)
        if held:
            raise KeyboardInterrupt
        g = dev.compute_with_storage_grid_size()
        report["device"] = {"arch": str(dev.arch()), "grid": [int(g.x), int(g.y)], "l1_small_size": l1_small,
                            "trace_region_size": trace_region}
        prog.log(f"device {report['device']}")
        gd.write_json(out_path, report)
        ctx = Ctx(torch, ttnn, dev, metrics, report, out_path, prog, compute_source(args.kernel))
        with prog.phase(f"step_{args.step}"):
            if args.step in ("g1", "g2"):
                rc = step_eager(ctx)
            elif args.step == "g3":
                rc = step_cache(ctx)
            else:
                rc = step_trace(ctx, _call_sigint_deferred)
    except KeyboardInterrupt:
        rc = 130
        report["interrupted"] = True
        print("[spg] KeyboardInterrupt (watchdog SIGINT): cleaning up and closing the device", flush=True)
    except Exception as e:  # noqa: BLE001 -- recorded in full; the device is closed below
        rc = 3 if rc != 2 else 2
        report["error"] = f"{type(e).__name__}: {e}"
        report["traceback"] = traceback.format_exc()
        if ctx is not None and ctx.current is not None:
            ctx.current["error"], ctx.current["traceback"] = report["error"], report["traceback"]
            ctx.current["pass"], ctx.current["status"] = False, "error"
        print(f"[spg] ERROR {report['error']}\n{report['traceback']}", flush=True)
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)   # the clean-up below must reach close_device
        cleanup = []
        if ctx is not None:
            if ctx.current is not None and report["failed_at"] is None:
                report["failed_at"] = ctx.current["name"]
            trace = ctx.trace
            if trace is not None and trace["tid"] is not None and not trace["release_attempted"]:
                try:
                    prog.log("-> release_trace (clean-up)")
                    trace["release_attempted"] = True
                    ttnn.release_trace(dev, trace["tid"])
                except Exception as e:  # noqa: BLE001
                    cleanup.append(f"release_trace: {type(e).__name__}: {e}")
            for name, t in list(ctx.live.items()):
                try:
                    prog.log(f"-> deallocate {name} (clean-up)")
                    ttnn.deallocate(t)
                except Exception as e:  # noqa: BLE001
                    cleanup.append(f"deallocate {name}: {type(e).__name__}: {e}")
            ctx.live.clear()
        if dev is not None:
            try:
                with prog.phase("close_device"):
                    prog.log("-> close_device")
                    ttnn.close_device(dev)
                prog.log("device closed")
            except Exception as e:  # noqa: BLE001
                cleanup.append(f"close_device: {type(e).__name__}: {e}")
            dev = None
        if report["failed_at"] is None:
            failed = [s["name"] for s in report["substeps"] if s["pass"] is False]
            report["failed_at"] = failed[0] if failed else None
        if cleanup:
            report["cleanup_errors"] = cleanup
        report["end"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        report["exit_code"] = rc
        report["pass"] = bool(rc == 0 and not cleanup)
        if out_path is not None:
            try:
                gd.write_json(out_path, report)
                prog.log(f"wrote {tilde(out_path)}")
            except Exception as e:  # noqa: BLE001
                print(f"[spg] could not write {tilde(out_path)}: {type(e).__name__}: {e}", flush=True)
    for s in report["substeps"]:
        acc = s["results"].get("accuracy") or {}
        prog.log(f"summary {args.step} {s['name']}: {s['status']} pass={s['pass']} pcc64={acc.get('pcc64')} "
                 f"max_abs_err={acc.get('max_abs_err')} {s['fail_reasons'] or ''}")
    prog.log(f"exit {rc} (pass {report['pass']}, failed_at {report['failed_at']})")
    return rc


if __name__ == "__main__":
    sys.exit(main())
