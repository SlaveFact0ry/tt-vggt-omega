"""OPT-0 item 3: the VGGT-Omega port's ``fc2`` alone on the p150a -- time per call, the program_config it ran with, and
its accuracy against torch.  The tool gives data only: it proposes no program_config and tunes nothing.

Start it ONLY through the watchdog (board lock, ``tt-smi -s`` check, separate session, SIGINT/SIGTERM only); run any
other way it refuses before ``import ttnn``.  One shape and one mode per process:

    port/device/board_run.sh <name> 300 --wait 30 --logs port/results/OPT-0_device --owner agent-OPT0 -- \\
      port/device/op_bench.py --shape {1x4x689,1x1x2756,1x1x689} [--config FILE] [--repeat 200] [--out PATH]

e.g. ``... -- port/device/op_bench.py --shape 1x4x689`` (auto mode) or ``... -- port/device/op_bench.py --shape 1x4x689
--config port/device/op_bench_configs/p5_auto_1x4x689.json`` (config mode).

The call is the port's fc2 (``TtVggtOmega._block`` -> ``_linear(h2, fc2_w, fc2_b, fp32_out=True)``)::

    ttnn.linear(h, w, bias=b, compute_kernel_config=kcfg, dtype=ttnn.float32[, program_config=...])

with the port's ``kcfg_hifi4`` (HiFi4, math_approx_mode off, fp32 dest accumulation, packer L1 accumulation).
``--shape`` takes P-5's 4-D names for the port's rank-3 input:
  1x4x689    (4, 689, 4096)    frame fc2 at S = 4 (P-5: t4 program 38; backbone's (4, 677, 4096) ran the same config)
  1x1x2756   (1, 2756, 4096)   global fc2 at S = 4 (P-5: t4 program 53)
  1x1x689    (1, 689, 4096)    frame and global fc2 at S = 1 (P-5: t1 program 38)
weight (4096, 1024), bias (1, 1, 1024): input, weight and bias bf16, TILE, DRAM interleaved, uploaded as
``TtVggtOmega._bf16`` does; output (B, M, 1024) fp32.  ``models/tests/test_op_bench_host.py`` pins the call, the kernel
config and the uploads against the port's own code.

Modes:
  auto     no ``--config``: the measured call has no program_config keyword (ttnn selects one).
  config   ``--config FILE``: the measured call passes FILE's program_config.

Flow (one process):
  1. refusals, rc 2, before ``import ttnn``: environment, lock guard, GPU, out path (golden_driver's checks), the config
     document (``--config FILE``, or in auto mode the shape's reference file ``op_bench_configs/p5_auto_<shape>.json``);
  2. host data: one ``torch.Generator`` seeded 0, drawn in the order input N(0, 1), weight N(0, 1) / 64, bias
     0.1 * N(0, 1) (fp32), then ``.to(torch.bfloat16)``;
  3. ``import ttnn``, the config object (an error here is a refusal too: rc 2, device not opened);
  4. ``open_device`` with the port's sizes (l1_small 64 KiB, trace region 1536 MiB; ttnn's automatic choice depends on
     the free L1, so the device is opened as the port opens it), SIGINT held until the device is bound;
  5. uploads of input, weight, bias; the kernel config;
  6. untimed calls: A (measured mode), B (the other mode: auto mode -> the reference file's config, config mode ->
     auto), then WARM_CALLS - 1 more measured-mode calls; the program-cache entry count before A, after A, after B;
  7. ``--repeat`` timed calls (measured mode), the entry count after them;
  8. the last timed output read back (``to_torch``); the device closed (``finally``);
  9. accuracy on the host, after the device is closed.

Timing window, the same for every call (``_call_window``)::

    synchronize_device; t0; out = fc2_call(...); t_ret; synchronize_device; t1

nothing else is between the two ``synchronize_device``; an output is freed after t1 (the last timed one is kept for
the accuracy).  ``times_ms`` = t1 - t0 (host enqueue + device + completion), ``host_return_ms`` = t_ret - t0;
``min_ms`` / ``median_ms`` over the ``--repeat`` timed calls.  P-5's 0.516 / 0.310 / 0.1275 ms are device kernel
durations only (Tracy), so the two are not the same quantity.

"program_config used" (``program_config.used``, ``how_obtained``, ``how_obtained_note``): ttnn's Python API does not
return the config it selects and this tool does not extract it (no graph capture, no Tracy).  It identifies it by
program-cache identity: ttnn's program-cache key is an exact encoding of the operation attributes, which hold the
normalised program_config; after call A (auto) added its entry, call B with an explicit config adds no entry if and
only if that config, normalised, and every other attribute equal the auto call's, i.e. both run one program.
Call A must add exactly one entry (check ``program_cache.call_A_added_one_entry``): the bias is fused into the
matmul, so the fc2 call is one program; two entries would mean a separate bias add, and the measured call would no
longer be the single fc2 program.  Any other count: ``auto_equals_config`` null, rc 1 (the raw counts stay in
``cache_entries``).
``how_obtained`` is one of:
  "passed with --config"                  config mode: ``used`` = FILE's config as given (``constructed`` holds what
                                          ttnn's object reads back)
  "identified by program-cache identity"  auto mode, call B added no entry: ``used`` = the reference file's config
                                          (P-5's dump for the shape), confirmed equal -- not read from the device
  "unknown"                               auto mode, call B added an entry (or call A did not add exactly one):
                                          ``used`` = null, rc 1
Limitation: the check can only confirm or reject the one stored candidate.  A different auto choice (it depends on the
L1 state) gives "unknown", never values; extracting values would need Tracy (P-5's route) or a tt-metal change.  In
config mode ``auto_equals_config`` says whether the auto choice runs the same program as FILE's config.

Config FILE, format ``op_bench-program-config/1`` (checked before ``import ttnn``; any problem -> rc 2)::

    {"format": "op_bench-program-config/1", "class": "<CONFIG_CLASSES key>",
     "fields": {"<every constructor keyword of the class>": <value>, ...}, "source": "<optional text>"}

Every keyword is required (no constructor defaults), unknown ones are refused.  Value types (``CONFIG_CLASSES``):
int (>= 0, not a bool), bool, coord ``{"x": int, "y": int}``, crs ``[{"start": coord, "end": coord}, ...]``,
act ``{"op_type": "<ttnn.UnaryOpType name>", "params": [0 to 2 numbers]}``; ``null`` only where the type ends in "?".
``MatmulMultiCoreProgramConfig`` is not constructible from Python and is refused.  This validation checks the
document's form and value types only; whether a config is valid for the shape is checked only by ttnn, at call A (an
error there: rc 3).  The tool cannot prove that a user-written config will not hang the device: on a hang the
watchdog (``port/device/board_run.sh``) stops the run, and the work stops and is reported (``port/CONTEX.md``
section 10).  The shipped files ``op_bench_configs/p5_auto_<shape>.json`` are P-5's auto-selected configs copied
from the profile data, not proposals.

JSON schema ``opt0-op-bench/1`` (atomic writes after open, after the timed loop and at the end):
  schema, argv, start, end, exit_code, interrupted, all_ok, status, fail_reasons, git {head, dirty_tracked},
  env {TT_/TTNN_/OMEGA_/BOARD_ variables}, host {cpu_count, loadavg_start, gpu_compute_apps}, phases_s,
  device {arch, grid, l1_small_size, trace_region_size},
  shape, repeat, data {seed, generator, input, weight, bias, rounding},
  call {op, kwargs (names, measured call), dtype}, compute_kernel_config {requested, repr},
  tensors {input, weight, bias, output: {shape, padded_shape, dtype, layout, memory_config}},
  program_config {mode, config_file | null, reference_file | null (each {path, sha256, given}),
                  constructed {class, fields_readback, repr, to_json}, used {class, fields} | null, how_obtained,
                  how_obtained_note, cache_entries {before, after_call_A, after_call_B, after_timed_loop},
                  auto_equals_config (true / false / null)},
  warm {calls ["A:auto", "B:explicit", ...], untimed_ms, first_call_s},
  loadavg_before_timing, gpu_compute_apps_before_timing, timing_valid,
  times_ms, host_return_ms, min_ms, median_ms, host_return_median_ms,
  accuracy {output_from, primary, ref_bf16_operands {what, pcc64, max_abs_err},
            ref_fp32_originals {what, pcc64, max_abs_err}},
  checks [{name, value, threshold, ok, reason}], error, traceback, cleanup_errors.
Accuracy: ``pcc64`` = ``models.demos.vggt_omega.metrics.pcc64`` (float64), ``max_abs_err`` = max |out - ref| in
float64; ``ref_bf16_operands`` (primary) = torch fp32 matmul of the bf16-rounded operands, ``ref_fp32_originals`` =
torch fp32 matmul of the fp32 originals (bf16 input rounding included).  Records only, no threshold.

Exit codes (as the other drivers): 0 every check passed; 1 a check failed (a tensor spec, call A did not add exactly
one program-cache entry, a program compiled inside the timed loop, auto mode not identified); 2 refused, device not
opened (no report); 2 also for an exception before ``import ttnn`` (the paths, ``allow_ptrace``, the torch and
model-code imports, the host data of step 2): ``import ttnn`` is not reached, the device is not opened, and the
report is written with ``error`` / ``traceback``; 3 any other exception from ``import ttnn`` on, the import itself
included (the device, if open, is closed in ``finally``; an error in the accuracy of step 9 is recorded as
``accuracy.error``, after the device is closed); 130 KeyboardInterrupt (the watchdog's SIGINT; ``interrupted:
true``).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import signal
import statistics
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import golden_driver as gd  # noqa: E402  (unchanged; its helpers are reused, not copied)

R = gd.R
SCHEMA = "opt0-op-bench/1"
CONFIG_FORMAT = "op_bench-program-config/1"
CONFIG_DIR = os.path.join("port", "device", "op_bench_configs")      # repo-relative; p5_auto_<shape>.json
SHAPES = {"1x4x689": (4, 689), "1x1x2756": (1, 2756), "1x1x689": (1, 689)}   # --shape -> (B, M) of the input
K_IN, N_OUT = 4096, 1024          # fc2: (4C -> C), C = 1024
SEED = 0
WARM_CALLS = 3                    # measured-mode calls before the timed loop: call A (compiles) + 2
DEFAULT_REPEAT = 200
KERNEL_CONFIG = {"math_fidelity": "HiFi4", "math_approx_mode": False, "fp32_dest_acc_en": True,
                 "packer_l1_acc": True}                                 # = kernel_config(); the port's kcfg_hifi4
DATA = {"seed": SEED, "generator": "torch.Generator().manual_seed(seed), drawn in the order input, weight, bias",
        "input": "N(0, 1), fp32, (B, M, 4096)", "weight": "N(0, 1) / 64, fp32, (4096, 1024)",
        "bias": "0.1 * N(0, 1), fp32, (1024,), uploaded as (1, 1, 1024)",
        "rounding": "torch .to(torch.bfloat16) (round to nearest even) before the upload"}
HOW_GIVEN = "passed with --config"
HOW_IDENTIFIED = "identified by program-cache identity"
HOW_UNKNOWN = "unknown"

# Constructor keywords of the program-config classes ttnn exports (tt-metal 8b98410e730,
# ttnn/cpp/ttnn/operations/matmul/matmul_nanobind.cpp; all keyword-only) and their JSON type (module docstring).
_REUSE_MCAST_2D = {
    "compute_with_storage_grid_size": "coord", "in0_block_w": "int", "out_subblock_h": "int",
    "out_subblock_w": "int", "out_block_h": "int?", "out_block_w": "int?", "per_core_M": "int", "per_core_N": "int",
    "transpose_mcast": "bool", "fused_activation": "act?", "fuse_batch": "bool", "allowed_worker_cores": "crs?"}
_REUSE_MCAST_1D = {
    "compute_with_storage_grid_size": "coord", "in0_block_w": "int", "out_subblock_h": "int",
    "out_subblock_w": "int", "out_block_h": "int?", "out_block_w": "int?", "per_core_M": "int", "per_core_N": "int",
    "fuse_batch": "bool", "fused_activation": "act?", "mcast_in0": "bool", "gather_in0": "bool", "hop_cores": "crs",
    "num_global_cb_receivers": "int", "untilize_out": "bool", "allowed_worker_cores": "crs?", "stream_in1": "bool"}
_DRAM_SHARDED = {"in0_block_w": "int", "per_core_M": "int", "per_core_N": "int", "fused_activation": "act?"}
CONFIG_CLASSES = {
    "MatmulMultiCoreReuseProgramConfig": {
        "compute_with_storage_grid_size": "coord", "in0_block_w": "int", "out_subblock_h": "int",
        "out_subblock_w": "int", "per_core_M": "int", "per_core_N": "int", "allowed_worker_cores": "crs?"},
    "MatmulMultiCoreReuseMultiCastProgramConfig": _REUSE_MCAST_2D,
    "MatmulMultiCoreReuseMultiCast1DProgramConfig": _REUSE_MCAST_1D,
    "MatmulMultiCoreReuseMultiCastDRAMShardedProgramConfig": _DRAM_SHARDED,
    "MatmulMultiCoreReuseMultiCastBatchedDRAMShardedProgramConfig": _DRAM_SHARDED,
}
NOT_CONSTRUCTIBLE = {"MatmulMultiCoreProgramConfig": "a member of ttnn's C++ program-config variant that is not "
                                                     "bound to Python (no constructor to call)"}


# ============================================================================ arguments and refusals

def parse_args(argv):
    ap = argparse.ArgumentParser(
        prog="op_bench.py",
        description="OPT-0: the port's fc2 alone on the device -- time per call, the program_config used, accuracy "
                    "vs torch (data only). Start it through port/device/board_run.sh.")
    ap.add_argument("--shape", required=True, choices=tuple(SHAPES),
                    help="P-5's name of the fc2 input: 1x4x689 = (4, 689, 4096), 1x1x2756 = (1, 2756, 4096), "
                         "1x1x689 = (1, 689, 4096)")
    ap.add_argument("--config", default=None,
                    help=f"program_config file ({CONFIG_FORMAT}; repo-relative or absolute); absent: auto (ttnn "
                         "selects it)")
    ap.add_argument("--repeat", type=int, default=DEFAULT_REPEAT, help="timed calls (min and median reported)")
    ap.add_argument("--out", default=None, help="JSON path (default $BOARD_LOGS/$BOARD_RUN_NAME.json)")
    args = ap.parse_args(argv)
    if args.repeat < 1:
        ap.error("--repeat must be >= 1")
    return args


def _value_problem(tag, v):
    """None if ``v`` is a JSON value of type ``tag`` (a trailing "?" allows null), else what is wrong with it."""
    if v is None:
        return None if tag.endswith("?") else "null is not allowed here"
    tag = tag.rstrip("?")
    if tag == "int":
        return None if type(v) is int and v >= 0 else f"expected an integer >= 0 (not a bool), got {v!r}"
    if tag == "bool":
        return None if type(v) is bool else f"expected true or false, got {v!r}"
    if tag == "coord":
        ok = isinstance(v, dict) and set(v) == {"x", "y"} and all(type(c) is int and c >= 0 for c in v.values())
        return None if ok else f'expected {{"x": int >= 0, "y": int >= 0}}, got {v!r}'
    if tag == "crs":
        ok = isinstance(v, list) and all(isinstance(r, dict) and set(r) == {"start", "end"}
                                         and _value_problem("coord", r["start"]) is None
                                         and _value_problem("coord", r["end"]) is None for r in v)
        return None if ok else f'expected a list of {{"start": coord, "end": coord}}, got {v!r}'
    if tag == "act":
        ok = (isinstance(v, dict) and set(v) == {"op_type", "params"} and isinstance(v["op_type"], str)
              and isinstance(v["params"], list) and len(v["params"]) <= 2
              and all(type(p) in (int, float) for p in v["params"]))
        return None if ok else ('expected {"op_type": "<ttnn.UnaryOpType name>", "params": [0 to 2 numbers]}, '
                                f"got {v!r}")
    raise ValueError(f"unknown type tag {tag!r}")


def load_config(path) -> dict:
    """``{"path", "sha256", "given"}`` of the config document at ``path`` (repo-relative or absolute), validated as
    ``op_bench-program-config/1``; ``gd.Refusal`` names the first problem.  Pure Python: runs before ``import ttnn``."""
    abs_path = path if os.path.isabs(path) else os.path.join(R, path)
    if not os.path.isfile(abs_path):
        raise gd.Refusal(f"config file missing: {abs_path}")
    with open(abs_path, "rb") as f:
        raw = f.read()
    try:
        doc = json.loads(raw)
    except ValueError as e:
        raise gd.Refusal(f"config {abs_path}: not JSON: {e}") from None
    problem = None
    if not isinstance(doc, dict):
        problem = "expected a JSON object"
    elif set(doc) - {"format", "class", "fields", "source"}:
        problem = f"unknown top-level keys {sorted(set(doc) - {'format', 'class', 'fields', 'source'})}"
    elif not {"format", "class", "fields"} <= set(doc):
        problem = f"missing top-level keys {sorted({'format', 'class', 'fields'} - set(doc))}"
    elif doc["format"] != CONFIG_FORMAT:
        problem = f"format {doc['format']!r}, expected {CONFIG_FORMAT!r}"
    elif "source" in doc and not isinstance(doc["source"], str):
        problem = "source must be a string"
    elif not isinstance(doc["class"], str):
        problem = f"class must be a string, got {doc['class']!r}"
    elif doc["class"] in NOT_CONSTRUCTIBLE:
        problem = f"class {doc['class']} is not supported: {NOT_CONSTRUCTIBLE[doc['class']]}"
    elif doc["class"] not in CONFIG_CLASSES:
        problem = f"unknown class {doc['class']!r}, expected one of {sorted(CONFIG_CLASSES)}"
    elif not isinstance(doc["fields"], dict):
        problem = "fields must be a JSON object"
    else:
        types = CONFIG_CLASSES[doc["class"]]
        unknown, missing = sorted(set(doc["fields"]) - set(types)), sorted(set(types) - set(doc["fields"]))
        if unknown or missing:
            problem = f"fields of {doc['class']}: unknown {unknown}, missing {missing} (every keyword is required)"
        else:
            for name, tag in types.items():
                why = _value_problem(tag, doc["fields"][name])
                if why is not None:
                    problem = f"fields.{name}: {why}"
                    break
    if problem is not None:
        raise gd.Refusal(f"config {abs_path}: {problem}")
    rel = os.path.relpath(abs_path, R)
    return {"path": abs_path if rel.startswith("..") else rel, "sha256": hashlib.sha256(raw).hexdigest(), "given": doc}


# ============================================================================ the program-config object

def _to_ttnn(ttnn, tag, v):
    if v is None:
        return None
    tag = tag.rstrip("?")
    if tag == "coord":
        return ttnn.CoreCoord(v["x"], v["y"])
    if tag == "crs":
        return ttnn.CoreRangeSet([ttnn.CoreRange(_to_ttnn(ttnn, "coord", r["start"]), _to_ttnn(ttnn, "coord", r["end"]))
                                  for r in v])
    if tag == "act":
        return ttnn.UnaryWithParam(getattr(ttnn.UnaryOpType, v["op_type"]), *(float(p) for p in v["params"]))
    return v


def build_program_config(ttnn, doc):
    """``ttnn.<class>(**fields)`` of a validated config document (keyword-only constructors)."""
    types = CONFIG_CLASSES[doc["class"]]
    return getattr(ttnn, doc["class"])(**{name: _to_ttnn(ttnn, types[name], v) for name, v in doc["fields"].items()})


def _from_ttnn(tag, v):
    if v is None:
        return None
    tag = tag.rstrip("?")
    if tag == "coord":
        return {"x": int(v.x), "y": int(v.y)}
    if tag == "crs":
        return [{"start": _from_ttnn("coord", r.start), "end": _from_ttnn("coord", r.end)} for r in v.ranges()]
    if tag == "act":
        return repr(v)                 # UnaryWithParam exposes op_type only; its repr shows the params too
    return int(v) if tag == "int" else bool(v)


def _attempt(fn):
    try:
        return fn()
    except Exception as e:  # noqa: BLE001 -- a record, never a reason to stop
        return f"error: {type(e).__name__}: {e}"[:500]


def describe_config(obj, doc) -> dict:
    """What the constructed object holds: every field read back, ``repr`` and ``to_json()`` (an error is recorded)."""
    types = CONFIG_CLASSES[doc["class"]]
    return {"class": doc["class"],
            "fields_readback": {name: _attempt(lambda: _from_ttnn(tag, getattr(obj, name)))
                                for name, tag in types.items()},
            "repr": _attempt(lambda: repr(obj)), "to_json": _attempt(lambda: obj.to_json())}


# ============================================================================ data, the call, accuracy

def host_data(torch, B, M) -> dict:
    """fp32 originals (``h``, ``w``, ``b``) and their bf16 copies (``*_bf``), ``DATA``."""
    g = torch.Generator().manual_seed(SEED)
    h = torch.randn(B, M, K_IN, generator=g)
    w = torch.randn(K_IN, N_OUT, generator=g) / 64
    b = 0.1 * torch.randn(N_OUT, generator=g)
    return {"h": h, "w": w, "b": b,
            "h_bf": h.to(torch.bfloat16), "w_bf": w.to(torch.bfloat16), "b_bf": b.to(torch.bfloat16)}


def upload_bf16(ttnn, dev, t):
    """``TtVggtOmega._bf16``'s upload of a bf16 host tensor: bf16, TILE, default memory config (DRAM interleaved)."""
    return ttnn.from_torch(t.contiguous(), dtype=ttnn.bfloat16, layout=ttnn.TILE_LAYOUT, device=dev)


def kernel_config(ttnn, dev):
    """The port's ``kcfg_hifi4`` (proj / fc2), ``KERNEL_CONFIG``."""
    return ttnn.init_device_compute_kernel_config(
        dev.arch(), math_fidelity=ttnn.MathFidelity.HiFi4, math_approx_mode=False,
        fp32_dest_acc_en=True, packer_l1_acc=True)


def fc2_call(ttnn, h, w, b, kcfg, program_config):
    """The port's fc2: ``TtVggtOmega._linear(h, w, b, fp32_out=True, program_config=program_config)``."""
    kw = {"bias": b, "compute_kernel_config": kcfg, "dtype": ttnn.float32}
    if program_config is not None:
        kw["program_config"] = program_config
    return ttnn.linear(h, w, **kw)


def _call_window(ttnn, dev, h, w, b, kcfg, program_config):
    """One call in the timing window -> (output, (t1 - t0) ms, (t_ret - t0) ms)."""
    ttnn.synchronize_device(dev)
    t0 = time.perf_counter()
    out = fc2_call(ttnn, h, w, b, kcfg, program_config)
    t_ret = time.perf_counter()
    ttnn.synchronize_device(dev)
    t1 = time.perf_counter()
    return out, (t1 - t0) * 1e3, (t_ret - t0) * 1e3


def tensor_spec(t) -> dict:
    return {"shape": [int(d) for d in t.shape], "padded_shape": [int(d) for d in t.padded_shape],
            "dtype": str(t.dtype), "layout": str(t.layout), "memory_config": str(t.memory_config())}


def _spec_check(ttnn, name, t, shape, dtype, pad):
    """(spec, gd._check) of one tensor against its logical and tile-padded shape, dtype, TILE, DRAM interleaved."""
    shape = list(shape)
    padded = shape[:-2] + [pad(shape[-2]), pad(shape[-1])]
    spec = tensor_spec(t)
    expected = {"shape": shape, "padded_shape": padded, "dtype": str(dtype), "layout": str(ttnn.TILE_LAYOUT),
                "memory_config": str(ttnn.DRAM_MEMORY_CONFIG)}
    ok = (spec["shape"] == shape and spec["padded_shape"] == padded and t.dtype == dtype
          and t.layout == ttnn.TILE_LAYOUT and t.memory_config() == ttnn.DRAM_MEMORY_CONFIG)
    return spec, gd._check(f"tensor.{name}", spec, expected, ok)


def identify(pc, auto) -> None:
    """Fill ``used``, ``how_obtained``, ``how_obtained_note`` and ``auto_equals_config`` of ``report["program_config"]``
    from the mode and the program-cache counts (module docstring)."""
    n = pc["cache_entries"]
    a_added = n["after_call_A"] - n["before"]
    a_one = a_added == 1                     # exactly the one fc2 program, bias fused (module docstring)
    pc["auto_equals_config"] = (n["after_call_B"] == n["after_call_A"]) if a_one else None
    f = pc["reference_file"] if auto else pc["config_file"]
    named = f"{f['path']} (sha256 {f['sha256']})"
    if not auto:
        pc["used"] = {"class": f["given"]["class"], "fields": f["given"]["fields"]}
        pc["how_obtained"] = HOW_GIVEN
        pc["how_obtained_note"] = f"the config of {named} as given, passed to ttnn.linear as program_config"
    elif pc["auto_equals_config"]:
        pc["used"] = {"class": f["given"]["class"], "fields": f["given"]["fields"]}
        pc["how_obtained"] = HOW_IDENTIFIED
        pc["how_obtained_note"] = (f"identified, not extracted: after the auto call, a call with the config of {named} "
                                   "added no program-cache entry, so both ran one cached program; the values are that "
                                   "file's (P-5's dump), not read from the device")
    else:
        pc["used"] = None
        pc["how_obtained"] = HOW_UNKNOWN
        if a_one:
            pc["how_obtained_note"] = (f"the auto-selected config is not the config of {named}: after the auto call, "
                                       "a call with it added a program-cache entry")
        else:
            pc["how_obtained_note"] = (f"the auto call added {a_added} program-cache entries, not exactly one (the "
                                       "fc2 program with the bias fused), so identity cannot be judged")


def accuracy(metrics, out, data) -> dict:
    """pcc64 and max |out - ref| (float64) of the device output against the two torch fp32 references."""
    refs = {
        "ref_bf16_operands": (data["h_bf"].float() @ data["w_bf"].float() + data["b_bf"].float(),
                              "torch fp32 matmul of the bf16-rounded operands (the values on the device)"),
        "ref_fp32_originals": (data["h"] @ data["w"] + data["b"],
                               "torch fp32 matmul of the fp32 originals (bf16 input rounding included)"),
    }
    res = {"output_from": "last timed call", "primary": "ref_bf16_operands"}
    for name, (ref, what) in refs.items():
        if tuple(out.shape) != tuple(ref.shape):
            raise ValueError(f"output shape {tuple(out.shape)} != reference shape {tuple(ref.shape)}")
        res[name] = {"what": what, "pcc64": metrics.pcc64(out, ref),
                     "max_abs_err": float((out.double() - ref.double()).abs().max())}
    return res


# ============================================================================ the device phase

class Progress(gd.Progress):
    """``[opb +<elapsed_s>] ...`` lines on stdout (the watchdog log); ``phase`` records ``phases_s``."""

    def log(self, msg: str) -> None:
        print(f"[opb +{time.perf_counter() - self.t0:.1f}] {msg}", flush=True)


def measure(ttnn, dev, live, args, data, pc_obj, tables, report, out_path, prog):
    """Steps 5-8 of the module docstring on the open device.  Device tensors are kept in ``live`` (name -> tensor)
    while allocated, so the caller's ``finally`` frees what an exception left.  Returns (rc 0 / 1, the output read
    back to the host)."""
    auto = args.config is None
    measured, other = (None, pc_obj) if auto else (pc_obj, None)
    pc = report["program_config"]
    B, M = SHAPES[args.shape]
    with prog.phase("upload"):
        live["input"] = upload_bf16(ttnn, dev, data["h_bf"])
        live["weight"] = upload_bf16(ttnn, dev, data["w_bf"])
        live["bias"] = upload_bf16(ttnn, dev, data["b_bf"].reshape(1, 1, -1))
    h, w, b = live["input"], live["weight"], live["bias"]
    expected = {"input": ((B, M, K_IN), ttnn.bfloat16), "weight": ((K_IN, N_OUT), ttnn.bfloat16),
                "bias": ((1, 1, N_OUT), ttnn.bfloat16), "output": ((B, M, N_OUT), ttnn.float32)}
    checks = []
    for name, t in (("input", h), ("weight", w), ("bias", b)):
        report["tensors"][name], c = _spec_check(ttnn, name, t, *expected[name], tables.pad_to_tile)
        checks.append(c)
    kcfg = kernel_config(ttnn, dev)
    report["compute_kernel_config"]["repr"] = repr(kcfg)

    warm, n = report["warm"], pc["cache_entries"]

    def untimed(label, program_config):
        out, ms, _ = _call_window(ttnn, dev, h, w, b, kcfg, program_config)
        live["output"] = out
        ttnn.deallocate(live.pop("output"))
        warm["calls"].append(f"{label}:{'auto' if program_config is None else 'explicit'}")
        warm["untimed_ms"].append(round(ms, 4))
        prog.log(f"untimed call {warm['calls'][-1]} {ms:.3f} ms")

    with prog.phase("untimed_calls"):
        n["before"] = dev.num_program_cache_entries()
        untimed("A", measured)
        n["after_call_A"] = dev.num_program_cache_entries()
        untimed("B", other)
        n["after_call_B"] = dev.num_program_cache_entries()
        for _ in range(WARM_CALLS - 1):
            untimed("warm", measured)
    warm["first_call_s"] = round(warm["untimed_ms"][0] / 1e3, 3)
    identify(pc, auto)
    prog.log(f"program-cache entries {n}; how_obtained {pc['how_obtained']!r}")

    report["loadavg_before_timing"] = [round(v, 2) for v in os.getloadavg()]
    apps, err = gd.gpu_compute_apps()
    report["gpu_compute_apps_before_timing"] = apps if err is None else f"unknown: {err}"
    report["timing_valid"] = bool(report["loadavg_before_timing"][0] <= gd.LOADAVG_MAX and not apps and err is None)
    times, host_return = report["times_ms"], report["host_return_ms"]       # filled in place
    with prog.phase("timed_loop"):
        for i in range(args.repeat):
            out, ms, rms = _call_window(ttnn, dev, h, w, b, kcfg, measured)
            live["output"] = out
            times.append(round(ms, 4))
            host_return.append(round(rms, 4))
            if i < args.repeat - 1:
                ttnn.deallocate(live.pop("output"))
    n["after_timed_loop"] = dev.num_program_cache_entries()
    report["min_ms"] = min(times)
    report["median_ms"] = statistics.median(times)
    report["host_return_median_ms"] = statistics.median(host_return)
    prog.log(f"timed {args.repeat}: min {report['min_ms']:.4f} ms, median {report['median_ms']:.4f} ms, "
             f"host_return median {report['host_return_median_ms']:.4f} ms; program-cache entries {n}")
    gd.write_json(out_path, report)

    report["tensors"]["output"], c = _spec_check(ttnn, "output", live["output"], *expected["output"],
                                                 tables.pad_to_tile)
    checks.append(c)
    with prog.phase("read_output"):
        out_host = ttnn.to_torch(live["output"])
    ttnn.deallocate(live.pop("output"))

    checks.append(gd._check("program_cache.call_A_added_one_entry", n["after_call_A"] - n["before"], 1,
                            n["after_call_A"] - n["before"] == 1))
    checks.append(gd._check("program_cache.no_compile_in_timed_loop", n["after_timed_loop"] - n["after_call_B"], 0,
                            n["after_timed_loop"] == n["after_call_B"]))
    if auto:
        checks.append(gd._check("program_config.identified", pc["auto_equals_config"], True,
                                pc["auto_equals_config"] is True, pc["how_obtained_note"]))
    gd._finish_checks(report, checks)
    return (0 if report["status"] == "pass" else 1), out_host


# ============================================================================ main

def main(argv=None) -> int:
    args = parse_args(argv)
    apps = []
    why = gd.refuse_reason(os.environ) or gd.check_guarded()
    if why is None:
        apps, err = gd.gpu_compute_apps()
        if err is not None:
            why = f"cannot check the GPU (nvidia-smi): {err}"
        elif apps:
            why = f"GPU busy, compute apps: {apps} (no GPU job while the board runs)"
    out_path = gd._out_path(args)
    if why is None and out_path is None:
        why = "no --out and BOARD_LOGS / BOARD_RUN_NAME unset"
    auto = args.config is None
    if why is None:
        try:
            cfg = load_config(os.path.join(CONFIG_DIR, f"p5_auto_{args.shape}.json") if auto else args.config)
        except gd.Refusal as e:
            why = str(e)
    if why is not None:
        print(f"[opb] refusing (rc 2, device not opened): {why}", flush=True)
        return 2

    if signal.getsignal(signal.SIGINT) == signal.SIG_IGN:
        # an inherited SIG_IGN would make the watchdog's SIGINT ineffective (golden_driver.py, 2026-12-06)
        signal.signal(signal.SIGINT, signal.default_int_handler)
        print("[opb] SIGINT was ignored at start (inherited); default handler restored", flush=True)
    prog = Progress()
    call_kwargs = ["bias", "compute_kernel_config", "dtype"] + ([] if auto else ["program_config"])   # = fc2_call's
    report = {
        "schema": SCHEMA, "argv": sys.argv if argv is None else argv,
        "start": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "end": None, "exit_code": None, "interrupted": False,
        "all_ok": False, "git": gd._git_info(),
        "env": {k: v for k, v in sorted(os.environ.items()) if k.startswith(gd.ENV_PREFIXES)},
        "host": {"cpu_count": os.cpu_count(), "loadavg_start": list(os.getloadavg()), "gpu_compute_apps": apps},
        "phases_s": prog.phases, "shape": args.shape, "repeat": args.repeat, "data": DATA,
        "call": {"op": "ttnn.linear", "kwargs": call_kwargs, "dtype": "float32"},
        "compute_kernel_config": {"requested": KERNEL_CONFIG},
        "program_config": {"mode": "auto" if auto else "config", "config_file": None if auto else cfg,
                           "reference_file": cfg if auto else None, "constructed": None, "used": None,
                           "how_obtained": None, "how_obtained_note": None, "cache_entries": {},
                           "auto_equals_config": None},
        "tensors": {}, "warm": {"calls": [], "untimed_ms": []}, "times_ms": [], "host_return_ms": [],
    }
    rc = 2
    ttnn = dev = metrics = data = out_host = None
    live = {}
    try:
        gd._add_paths()
        gd.allow_ptrace()
        import torch

        from models.demos.vggt_omega import metrics
        from models.demos.vggt_omega.tt import omega_tables as tables

        torch.set_grad_enabled(False)
        l1_small, trace_region = tables.l1_small_bytes({}), tables.trace_region_bytes({})   # {} pins the defaults
        with prog.phase("host_data"):
            data = host_data(torch, *SHAPES[args.shape])

        rc = 3
        with prog.phase("import"):
            import ttnn
        ttnn.CONFIG.throw_exception_on_fallback = True
        try:
            pc_obj = build_program_config(ttnn, cfg["given"])
        except Exception as e:  # noqa: BLE001 -- e.g. an unknown UnaryOpType name: a refusal, the device stays closed
            rc = 2
            print(f"[opb] refusing (rc 2, device not opened): {cfg['path']}: ttnn.{cfg['given']['class']}(...) "
                  f"failed: {type(e).__name__}: {e}", flush=True)
            return 2
        report["program_config"]["constructed"] = describe_config(pc_obj, cfg["given"])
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
        gd.write_json(out_path, report)
        rc, out_host = measure(ttnn, dev, live, args, data, pc_obj, tables, report, out_path, prog)
    except KeyboardInterrupt:
        rc = 130
        report["interrupted"] = True
        print("[opb] KeyboardInterrupt (watchdog SIGINT): closing the device", flush=True)
    except Exception as e:  # noqa: BLE001 -- recorded; the device is closed below
        rc = 3 if rc != 2 else 2
        report["error"] = f"{type(e).__name__}: {e}"[:4000]
        report["traceback"] = traceback.format_exc()[-4000:]
        print(f"[opb] ERROR {report['error'][:800]}", flush=True)
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)   # the clean-up below must reach close_device
        cleanup = []
        for name, t in list(live.items()):
            try:
                ttnn.deallocate(t)
            except Exception as e:  # noqa: BLE001
                cleanup.append(f"deallocate {name}: {type(e).__name__}: {e}")
        live.clear()
        if dev is not None:
            try:
                with prog.phase("close_device"):
                    ttnn.close_device(dev)
                prog.log("device closed")
            except Exception as e:  # noqa: BLE001
                cleanup.append(f"close_device: {type(e).__name__}: {e}")
            dev = None
        if out_host is not None:              # on the host, after the device is closed
            try:
                with prog.phase("accuracy"):
                    report["accuracy"] = accuracy(metrics, out_host, data)
            except Exception as e:  # noqa: BLE001 -- recorded (rc 3)
                report["accuracy"] = {"error": f"{type(e).__name__}: {e}"[:4000]}
                rc = 3 if rc in (0, 1) else rc
        if cleanup:
            report["cleanup_errors"] = cleanup
        report["end"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        report["exit_code"] = rc
        report["all_ok"] = bool(rc == 0 and not cleanup)
        if out_path is not None and ("device" in report or report["interrupted"] or "error" in report):
            try:
                gd.write_json(out_path, report)
                prog.log(f"wrote {out_path}")
            except Exception as e:  # noqa: BLE001
                print(f"[opb] could not write {out_path}: {type(e).__name__}: {e}", flush=True)
    pc = report["program_config"]
    acc = report.get("accuracy") or {}
    pcc64 = [(acc.get(k) or {}).get("pcc64") for k in ("ref_bf16_operands", "ref_fp32_originals")]
    prog.log(f"summary {args.shape} {pc['mode']}: min_ms {report.get('min_ms')} median_ms {report.get('median_ms')} "
             f"how_obtained {pc['how_obtained']!r} auto_equals_config {pc['auto_equals_config']} "
             f"pcc64 (bf16 operands, fp32 originals) {pcc64}")
    prog.log(f"exit {rc}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
