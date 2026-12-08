#!/usr/bin/env python3
"""P-5 op report (items 3 and 4 of P-5): host-only tables and raw data from the pinned tt-metal tree's Tracy ops CSV
(``ops_perf_results_*.csv``) of one profile run, plus the graph-known shapes that check the CSV's shape columns.
No device, no ttnn, no network; writes only under ``--out``.  Tables and raw data only.

Sub-commands:

  graph --S N --out FILE.json [--impl-path port/stage1/user_impl.py]
      Runs the port's full device graph (``TtVggtOmega._graph``, default knobs, the user's stage-1 module) on the shape
      fake ``models/tests/fake_ttnn.py`` (random-initialised model, as ``test_omega_graph_dryrun.py``): one unrecorded
      warm forward, then one recorded forward.  The stage boundaries come from ``e2e_driver.FullStageClock`` itself
      (its ``install`` / classification; only ``_wrap`` is replaced by a begin/end marker), so they are the
      boundaries the profile driver's ``P5_STAGE_*`` signposts mark.  Writes, per stage instance in call order, every
      python-level ttnn call: name, tensor inputs (logical shape, tile-padded shape, dtype, layout, sharded flag),
      tensor outputs, small plain parameters and the device launches the fake models for the call.

  build --csv OPS.csv --run-json RUN.json --graph GRAPH.json --out DIR [--top 20]
      Selects the marked forward by the ``P5_FWD_*`` signposts (the last one if several), assigns every op row a stage
      by the ``P5_STAGE_*`` pairs (``glue`` outside every pair) and writes into DIR:
        ops_marked.csv        op rows of that forward (+ stage, stage_instance, op_kind, shape status, graph shapes of
                              the paired python call, shape_source, computed columns from corrected and CSV shapes)
        programs.csv          one row per (OP CODE, PROGRAM HASH): kernel stats, CORE COUNT, the CSV shape sets as
                              printed and the distinct graph-corrected input shape sets under that hash
        op_kind_map.csv       the op-kind mapping as implemented, with every OP CODE of the CSV
        table_stage_kind.md/.csv   table 1: stage x op kind (kernel ms, calls, share; status counts; computed values)
        table_top20.md/.csv        table 2: top groups by kernel time (op kind, OP CODE, corrected input shapes)
        shape_check.md/.json       CSV shapes against GRAPH.json (pairing per stage instance, statuses)
        report.json           every number above plus totals, forwards, signposts

Shape check: device-op rows are paired IN ORDER with the fake's launches of the same family (``FAMILIES``) per stage
instance wherever the counts are equal (python-call counts are reported, not paired); a pair is
``confirmed`` (CSV = graph for the compared tensors) or ``mismatch`` (both recorded; the graph's shapes are used).
Unpaired rows: ``not_modelled`` (``NOT_EMITTED`` codes: nothing in the graph to compare), ``unpaired`` (shapes occur in the stage's
graph), ``contradicted`` (shape not in the stage's graph AND the same PROGRAM HASH appears earlier in the CSV with this
exact shape set: the profiler's copied shape of a cached program), ``not_in_graph`` (anything else).

CSV columns read: OP CODE, OP TYPE, ATTRIBUTES, CORE COUNT, PROGRAM HASH, DEVICE KERNEL DURATION [ns],
DEVICE FW DURATION [ns], INPUT_n_{W,Z,Y,X}_PAD[LOGICAL] / _LAYOUT / _DATATYPE / _MEMORY and the OUTPUT_n_ ones.
A shape cell reads ``padded[logical]`` and holds dims -4..-1 only (``op_profiler.hpp`` ``get_tensor_json``).
The per-RISC columns ``DEVICE {BRISC,NCRISC,TRISC0,TRISC1,TRISC2,ERISC} KERNEL DURATION [ns]`` are the whole op span
on each RISC, not an unpack / math / pack split: they are neither summed nor written (dropped from ops_marked.csv).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import sys
from collections import Counter, OrderedDict, defaultdict

sys.dont_write_bytecode = True      # the graph sub-command imports repo modules; nothing is written outside --out

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.abspath(os.path.join(HERE, "..", ".."))

STAGES = ("backbone", "final_ln", "assemble", "frame", "global", "register", "camera", "dense")
STAGE_ROWS = STAGES + ("glue",)
KINDS = ("matmul_linear", "softmax", "layernorm", "elementwise", "rope", "data_movement", "conv", "other")
FWD_KINDS = ("warm", "plain", "marked")

RE_FWD = re.compile(r"^P5_FWD_(BEGIN|END)_(\d+)_(warm|plain|marked)$")
RE_STAGE = re.compile(r"^P5_STAGE_(BEGIN|END)_(%s)$" % "|".join(STAGES))
RE_IO = re.compile(r"^(INPUT|OUTPUT)_(\d+)_(W|Z|Y|X)_PAD\[LOGICAL\]$")
RE_DIM = re.compile(r"^(\d+)(?:\[(\d+)\])?$")
RE_RISC = re.compile(r"^DEVICE (BRISC|NCRISC|TRISC\d|ERISC) KERNEL DURATION \[ns\]$")

COL_OP, COL_TYPE, COL_ATTR = "OP CODE", "OP TYPE", "ATTRIBUTES"
COL_KERNEL, COL_FW = "DEVICE KERNEL DURATION [ns]", "DEVICE FW DURATION [ns]"
COL_CORES, COL_HASH = "CORE COUNT", "PROGRAM HASH"
REQUIRED_COLS = (COL_OP, COL_TYPE, COL_KERNEL, COL_FW, COL_CORES)

# ---------------------------------------------------------------------------- op kind mapping (explicit; re-bin here)
OP_KIND = OrderedDict([
    ("MatmulDeviceOperation", ("matmul_linear", "ttnn.matmul / ttnn.linear (a bias is input 2)")),
    ("MinimalMatmulDeviceOperation", ("matmul_linear", "ttnn.experimental.minimal_matmul (VGGT_FUSED_MATMUL knob)")),
    ("SoftmaxDeviceOperation", ("softmax", "ttnn.softmax / softmax_in_place / scale_mask_softmax_in_place")),
    ("LayerNormDeviceOperation", ("layernorm", "ttnn.layer_norm")),
    ("BinaryNgDeviceOperation", ("elementwise", "binary: add / subtract / multiply ...")),
    ("BinaryDeviceOperation", ("elementwise", "binary (legacy)")),
    ("BcastDeviceOperation", ("elementwise", "broadcast binary")),
    ("TernaryDeviceOperation", ("elementwise", "ternary (where)")),
    ("UnaryDeviceOperation", ("elementwise", "unary: exp / gelu / relu / silu / rsqrt / reciprocal ...")),
    ("TypecastDeviceOperation", ("elementwise", "typecast")),
    ("RotaryEmbeddingDeviceOperation", ("rope", "ttnn.experimental.rotary_embedding")),
    ("ReshapeViewDeviceOperation", ("data_movement", "reshape (non-view)")),
    ("ReshapeDeviceOperation", ("data_movement", "reshape")),
    ("TransposeDeviceOperation", ("data_movement", "transpose")),
    ("PermuteDeviceOperation", ("data_movement", "permute")),
    ("SliceDeviceOperation", ("data_movement", "slice")),
    ("PaddedSliceDeviceOperation", ("data_movement", "padded slice (conv DRAM slicing)")),
    ("SliceWriteDeviceOperation", ("data_movement", "slice write (conv DRAM slicing)")),
    ("ConcatDeviceOperation", ("data_movement", "concat")),
    ("TilizeDeviceOperation", ("data_movement", "tilize")),
    ("TilizeWithValPaddingDeviceOperation", ("data_movement", "tilize with padding")),
    ("UntilizeDeviceOperation", ("data_movement", "untilize")),
    ("UntilizeWithUnpaddingDeviceOperation", ("data_movement", "untilize with unpadding")),
    ("UntilizeCodegenDeviceOperation", ("data_movement", "untilize (codegen variant)")),
    ("PadDeviceOperation", ("data_movement", "pad")),
    ("FillPadDeviceOperation", ("data_movement", "fill implicit tile padding")),
    ("FillRMDeviceOperation", ("data_movement", "fill row-major")),
    ("NlpCreateHeadsDeviceOperation", ("data_movement", "ttnn.experimental.nlp_create_qkv_heads")),
    ("NLPConcatHeadsDeviceOperation", ("data_movement", "ttnn.experimental.nlp_concat_heads")),
    ("CloneOperation", ("data_movement", "clone")),
    ("CopyDeviceOperation", ("data_movement", "copy")),
    ("MoveDeviceOperation", ("data_movement", "move (emitted inside conv2d / conv_transpose2d)")),
    ("RepeatDeviceOperation", ("data_movement", "repeat")),
    ("InterleavedToShardedDeviceOperation", ("data_movement", "interleaved -> sharded")),
    ("ShardedToInterleavedDeviceOperation", ("data_movement", "sharded -> interleaved")),
    ("ReshardDeviceOperation", ("data_movement", "reshard")),
    ("HaloDeviceOperation", ("data_movement", "halo (emitted inside conv2d / conv_transpose2d)")),
    ("Conv2dDeviceOperation", ("conv", "ttnn.conv2d and ttnn.conv_transpose2d")),
    ("ReduceDeviceOperation", ("other", "reduction: ttnn.sum / ttnn.max")),
    ("SDPAOperation", ("other", "ttnn.transformer.scaled_dot_product_attention (VGGT_FUSED_ATTN knob)")),
])
UNKNOWN_NOTE = "UNKNOWN OP CODE (not in the mapping table)"


def op_kind(op_code: str) -> str:
    return OP_KIND.get(op_code, ("other", UNKNOWN_NOTE))[0]


# Pairing families: graph unit (fake launch, or python call) <-> device op.  Per family: CSV OP CODEs, fake launch names,
# python call names, compared input slots, compared output slots (ALL = every slot present on both sides).
# fill_pad: the graph tensor is the launching call's output (reshape / slice with pad_value); conv: outputs only (the
# device op's input is the halo output, not the python input).
ALL = None
FAMILIES = OrderedDict([
    ("matmul", ({"MatmulDeviceOperation", "MinimalMatmulDeviceOperation"}, {"linear", "matmul", "minimal_matmul"},
                {"linear", "matmul", "experimental.minimal_matmul"}, (0, 1), (0,))),
    ("softmax", ({"SoftmaxDeviceOperation"}, {"softmax", "softmax_in_place", "scale_mask_softmax_in_place"},
                 {"softmax", "softmax_in_place", "scale_mask_softmax_in_place"}, (0,), (0,))),
    ("layernorm", ({"LayerNormDeviceOperation"}, {"layer_norm"}, {"layer_norm"}, (0,), (0,))),
    ("rope", ({"RotaryEmbeddingDeviceOperation"}, {"rotary_embedding"}, {"experimental.rotary_embedding"},
              (0, 1, 2), (0,))),
    ("binary", ({"BinaryNgDeviceOperation", "BinaryDeviceOperation", "BcastDeviceOperation"},
                {"add", "subtract", "multiply"}, {"add", "subtract", "multiply"}, ALL, (0,))),
    ("unary", ({"UnaryDeviceOperation"}, {"exp", "reciprocal", "relu", "silu", "gelu", "rsqrt"},
               {"exp", "reciprocal", "relu", "silu", "gelu", "rsqrt"}, (0,), (0,))),
    ("typecast", ({"TypecastDeviceOperation"}, {"typecast"}, {"typecast"}, (0,), (0,))),
    ("transpose", ({"TransposeDeviceOperation", "PermuteDeviceOperation"}, {"transpose", "permute"},
                   {"transpose", "permute"}, (0,), (0,))),
    ("slice", ({"SliceDeviceOperation"}, {"slice"}, {"slice"}, (0,), (0,))),
    ("concat", ({"ConcatDeviceOperation"}, {"concat"}, {"concat"}, ALL, (0,))),
    ("create_heads", ({"NlpCreateHeadsDeviceOperation"}, {"nlp_create_qkv_heads"},
                      {"experimental.nlp_create_qkv_heads"}, (0,), ALL)),
    ("concat_heads", ({"NLPConcatHeadsDeviceOperation"}, {"nlp_concat_heads"}, {"experimental.nlp_concat_heads"},
                      (0,), (0,))),
    ("fill_pad", ({"FillPadDeviceOperation"}, {"fill_pad"}, set(), (0,), (0,))),
    ("reshape", ({"ReshapeViewDeviceOperation", "ReshapeDeviceOperation"}, {"reshape"}, {"reshape"}, (0,), (0,))),
    ("layout", ({"TilizeDeviceOperation", "TilizeWithValPaddingDeviceOperation", "UntilizeDeviceOperation",
                 "UntilizeWithUnpaddingDeviceOperation", "UntilizeCodegenDeviceOperation"}, {"tilize", "to_layout"},
                {"tilize_with_zero_padding", "to_layout"}, (0,), (0,))),
    ("conv", ({"Conv2dDeviceOperation"}, {"conv2d", "conv_transpose2d"}, {"conv2d", "conv_transpose2d"}, (), (0,))),
    ("reduce", ({"ReduceDeviceOperation"}, {"sum", "max"}, {"sum", "max"}, (0,), (0,))),
    ("clone", ({"CloneOperation", "CopyDeviceOperation"}, {"clone"}, {"clone"}, (0,), (0,))),
    ("sharded_to_interleaved", ({"ShardedToInterleavedDeviceOperation"}, {"sharded_to_interleaved"},
                                {"sharded_to_interleaved"}, (0,), (0,))),
    ("sdpa", ({"SDPAOperation"}, {"sdpa"}, {"transformer.scaled_dot_product_attention"}, (0, 1, 2), (0,))),
])
CODE_FAMILY = {code: fam for fam, f in FAMILIES.items() for code in f[0]}
LAUNCH_FAMILY = {n: fam for fam, f in FAMILIES.items() for n in f[1]}
CALL_FAMILY = {n: fam for fam, f in FAMILIES.items() for n in f[2]}
# OP CODEs whose UNPAIRED rows are `not_modelled` (nothing in the graph to compare with): conv internals and conv DRAM
# slicing, which the fake never emits, and the tilize / untilize codes, which pair with the fake's `tilize` /
# `to_layout` launches where the counts match (dense) but are otherwise ttnn-internal (unaligned slice, padded concat).
NOT_EMITTED = ("HaloDeviceOperation", "MoveDeviceOperation", "InterleavedToShardedDeviceOperation",
               "ShardedToInterleavedDeviceOperation", "ReshardDeviceOperation", "PaddedSliceDeviceOperation",
               "SliceWriteDeviceOperation", "TilizeDeviceOperation", "TilizeWithValPaddingDeviceOperation",
               "UntilizeDeviceOperation", "UntilizeWithUnpaddingDeviceOperation", "UntilizeCodegenDeviceOperation")
STATUSES = ("confirmed", "mismatch", "contradicted", "not_modelled", "not_in_graph", "unpaired")
SOURCES = ("csv=graph", "graph (csv differs)", "csv only (unpaired)")
SOURCE_OF = {"confirmed": SOURCES[0], "mismatch": SOURCES[1]}


def status_definitions() -> list:
    """One line per shape status: the single text used in shape_check.md and in both tables."""
    layout = [c for c in NOT_EMITTED if c in FAMILIES["layout"][0]]
    other = [c for c in NOT_EMITTED if c not in layout]
    short = lambda cs: ", ".join(c.replace("DeviceOperation", "") for c in cs)  # noqa: E731
    return [
        "`confirmed`: paired in order with a fake launch of the same family in the same stage instance (counts "
        "equal); the compared tensors of the CSV row equal the graph's (4D logical shape, dtype, layout).",
        "`mismatch`: paired as above, but the compared tensors differ; both shape sets are recorded and the graph's "
        "are used for the computed values.",
        "`contradicted`: unpaired; a shape of the row does not occur in its stage's graph AND the same OP CODE + "
        "PROGRAM HASH appears earlier in the CSV with exactly this printed shape set (copied shape of a cached "
        "program).",
        f"`not_modelled`: an UNPAIRED row of one of these OP CODEs: {short(other)} (conv internals / conv DRAM "
        f"slicing, never emitted by the fake), and {short(layout)} when no fake `tilize` / `to_layout` launch pairs "
        "with them; the graph has nothing to compare it with: unverifiable, not a mismatch.",
        "`not_in_graph`: unpaired, a shape of the row does not occur in its stage's graph, and no earlier row has "
        "the same OP CODE + PROGRAM HASH with this printed shape set.",
        "`unpaired`: unpaired, not one of the `not_modelled` codes, and every shape of the row occurs in its stage's "
        "graph.",
    ]

# ---------------------------------------------------------------------------- dtypes and formulas
BYTES_PER_ELEMENT = {"BFLOAT16": 2, "FLOAT32": 4, "INT32": 4, "UINT32": 4, "UINT16": 2, "UINT8": 1,
                     "BFLOAT8_B": 1088 / 1024, "BFLOAT4_B": 576 / 1024}

FORMULAS = [
    "Every computed value (계산값) comes from the tensor shapes and dtypes of the CSV row (`INPUT_n_{W,Z,Y,X}_PAD[LOGICAL]`,"
    " `OUTPUT_n_...`, `*_DATATYPE`). A shape cell reads `padded[logical]`: *logical* uses the bracketed value, *tile-padded*"
    " the value before the bracket. The CSV holds dims -4..-1 only (W = dim -4); a tensor of rank > 4 would lose its"
    " leading dims (the graph check lists any rank > 4 tensor).",
    "elements(t) = W * Z * Y * X.",
    "bytes per element: BFLOAT16 2, FLOAT32 4, INT32 / UINT32 4, UINT16 2, UINT8 1, BFLOAT8_B 1088/1024, BFLOAT4_B 576/1024"
    " (block float: mantissas plus one shared exponent byte per 16 values); any other dtype leaves the value empty.",
    "matmul_linear (MatmulDeviceOperation, MinimalMatmulDeviceOperation): A = input 0 = (W_a, Z_a, M, K), B = input 1 ="
    " (W_b, Z_b, K, N); when the ATTRIBUTES say `transpose_a` / `transpose_b` 'true', A's last two dims read (K, M) and B's"
    " (N, K). batch = bc(W_a, W_b) * bc(Z_a, Z_b) with bc(x, y) = x if x == y, else the one that is not 1 (broadcast)."
    " **multiply-adds = batch * M * K * N.** A bias (input 2: ttnn.linear with bias) is NOT included in the multiply-adds;"
    " its additions are a separate column, bias_adds = batch * M * N. If A's K and B's K differ the row is marked.",
    "matmul_linear input bytes = sum over all inputs (A, B and the bias if present) of elements * bytes per element;"
    " output bytes = the same over the outputs.",
    "data_movement: **bytes moved = sum over the outputs of elements * bytes per element** (the written side only;"
    " the bytes read are not added).",
    "Each value is given for logical shapes and for tile-padded shapes (`_padded`).",
    "Shape source: a row the shape check paired with a python call (`confirmed` or `mismatch`) uses the graph's logical"
    " shape, tile-padded shape, dtype and layout for the compared tensors (graph-corrected; the other tensors of the row"
    " keep the CSV values); every other row uses the CSV shapes. The value from the CSV shapes is kept in a parallel"
    " `_csv` column (shown in the markdown where it differs). Tile-padded sizes of graph tensors are the graph JSON's"
    " `padded` field (the fake rounds the last two dims of a TILE tensor up to 32); a missing one leaves the padded value"
    " empty.",
]


def _bpe(dtype):
    return BYTES_PER_ELEMENT.get((dtype or "").strip().upper())


def _prod(xs):
    return math.prod(int(x) for x in xs)


def _bc(x, y):
    if x == y or y == 1:
        return x, True
    if x == 1:
        return y, True
    return max(x, y), False


def _attr_flag(attrs, key) -> bool:
    m = re.search(r"'%s': '(\w+)'" % re.escape(key), attrs or "")
    return bool(m) and m.group(1).lower() == "true"


def _bytes(ts, variant):
    total = 0.0
    for t in ts:
        b = _bpe(t["dtype"])
        if b is None or t[variant] is None:
            return None
        total += _prod(t[variant]) * b
    return int(round(total))


COMPUTED_COLS = ("macs", "macs_padded", "bias_adds", "in_bytes", "in_bytes_padded", "out_bytes", "out_bytes_padded",
                 "bytes_moved", "bytes_moved_padded", "computed_note")


def computed(kind, attrs, ins, outs) -> dict:
    """The computed columns (계산값) of one op row; see FORMULAS."""
    c = dict.fromkeys(COMPUTED_COLS)
    notes = []
    if kind == "matmul_linear":
        by = {t["slot"]: t for t in ins}
        A, B = by.get(0), by.get(1)
        if A is None or B is None:
            notes.append("matmul without input 0 / 1")
        else:
            ta, tb = _attr_flag(attrs, "transpose_a"), _attr_flag(attrs, "transpose_b")
            for variant, key in (("logical", "macs"), ("padded", "macs_padded")):
                a, b = A[variant], B[variant]
                if a is None or b is None:
                    notes.append(f"{variant} shape missing")
                    continue
                M, K = (a[3], a[2]) if ta else (a[2], a[3])
                Kb, N = (b[3], b[2]) if tb else (b[2], b[3])
                (w, okw), (z, okz) = _bc(a[0], b[0]), _bc(a[1], b[1])
                if not (okw and okz):
                    notes.append(f"{variant}: leading dims do not broadcast")
                if K != Kb:
                    notes.append(f"{variant}: K of A {K} != K of B {Kb}")
                c[key] = w * z * M * K * N
                if variant == "logical" and 2 in by:
                    c["bias_adds"] = w * z * M * N
        c["in_bytes"], c["in_bytes_padded"] = _bytes(ins, "logical"), _bytes(ins, "padded")
        c["out_bytes"], c["out_bytes_padded"] = _bytes(outs, "logical"), _bytes(outs, "padded")
    elif kind == "data_movement":
        c["bytes_moved"], c["bytes_moved_padded"] = _bytes(outs, "logical"), _bytes(outs, "padded")
    if kind in ("matmul_linear", "data_movement") and any(_bpe(t["dtype"]) is None for t in ins + outs):
        notes.append("unknown dtype")
    c["computed_note"] = "; ".join(notes)
    return c


# ---------------------------------------------------------------------------- CSV reading
class ReportError(Exception):
    pass


def read_ops_csv(path):
    with open(path, newline="") as f:
        rd = csv.reader(f)
        try:
            header = next(rd)
        except StopIteration:
            raise ReportError(f"{_disp(path)}: empty CSV")
        rows = [dict(zip(header, r)) for r in rd]
    missing = [c for c in REQUIRED_COLS if c not in header]
    if missing:
        raise ReportError(f"{_disp(path)}: missing columns {missing}")
    return header, rows


def io_slots(header):
    slots = {"INPUT": set(), "OUTPUT": set()}
    for c in header:
        m = RE_IO.match(c)
        if m:
            slots[m.group(1)].add(int(m.group(2)))
    return {k: sorted(v) for k, v in slots.items()}


def _dim(cell):
    cell = (cell or "").strip()
    if not cell or cell.lower() == "nan":
        return None
    m = RE_DIM.match(cell)
    if not m:
        raise ReportError(f"shape cell {cell!r} is not 'padded[logical]'")
    p = int(m.group(1))
    return p, (int(m.group(2)) if m.group(2) is not None else p)


def row_tensors(row, io, slots):
    out = []
    for n in slots:
        dims = [_dim(row.get(f"{io}_{n}_{d}_PAD[LOGICAL]")) for d in "WZYX"]
        if all(d is None for d in dims):
            continue
        dims = [d if d is not None else (1, 1) for d in dims]
        out.append({"slot": n, "logical": tuple(d[1] for d in dims), "padded": tuple(d[0] for d in dims),
                    "dtype": (row.get(f"{io}_{n}_DATATYPE") or "").strip(),
                    "layout": (row.get(f"{io}_{n}_LAYOUT") or "").strip(),
                    "memory": (row.get(f"{io}_{n}_MEMORY") or "").strip()})
    return out


def _num(cell):
    cell = (cell or "").strip()
    if not cell or cell.lower() == "nan":
        return None
    try:
        v = float(cell)
    except ValueError:
        return None
    return int(v) if v.is_integer() else v


def tensor_str(t, memory=False) -> str:
    s = "x".join(str(d) for d in t["logical"])
    if t["padded"] is None:
        s += "(pad ?)"
    elif tuple(t["padded"]) != tuple(t["logical"]):
        s += "(pad " + "x".join(str(d) for d in t["padded"]) + ")"
    s += f" {t['dtype']} {t['layout']}"
    if memory:
        s += f" {t['memory']}"
    return s


def tensors_str(ts, memory=False) -> str:
    return " | ".join(f"{t['slot']}:{tensor_str(t, memory)}" for t in ts)


# ---------------------------------------------------------------------------- signposts
def segment(rows) -> dict:
    """Forwards and stage pairs from the signpost rows (``OP TYPE`` 'signpost', header in ``OP CODE``).  Raises
    ReportError on an unbalanced or nested pair, a stage pair outside a marked forward or an unclosed pair."""
    forwards, other, n_sp, outside = [], [], Counter(), 0
    cur = stage = None
    for idx, row in enumerate(rows):
        if (row.get(COL_TYPE) or "").strip() == "signpost":
            h = (row.get(COL_OP) or "").strip()
            m = RE_FWD.match(h)
            if m:
                n_sp["fwd"] += 1
                be, i, kind = m.group(1), int(m.group(2)), m.group(3)
                if be == "BEGIN":
                    if cur is not None:
                        raise ReportError(f"row {idx}: {h} while {cur['header']} is open (nested forwards)")
                    cur = {"header": h, "index": i, "kind": kind, "begin_row": idx, "end_row": None, "ops": [],
                           "stage_of": {}, "pairs": [], "counts": Counter(), "closed": 0}
                else:
                    if cur is None:
                        raise ReportError(f"row {idx}: {h} without a matching BEGIN")
                    if (cur["index"], cur["kind"]) != (i, kind):
                        raise ReportError(f"row {idx}: {h} closes {cur['header']}")
                    if stage is not None:
                        raise ReportError(f"row {idx}: {h} while stage {stage[0]}#{stage[1]} is open")
                    cur["end_row"] = idx
                    forwards.append(cur)
                    cur = None
                continue
            m = RE_STAGE.match(h)
            if m:
                n_sp["stage"] += 1
                be, name = m.group(1), m.group(2)
                if cur is None or cur["kind"] != "marked":
                    raise ReportError(f"row {idx}: {h} outside a marked forward")
                if be == "BEGIN":
                    if stage is not None:
                        raise ReportError(f"row {idx}: {h} while stage {stage[0]}#{stage[1]} is open (nested)")
                    stage = (name, cur["counts"][name])
                    cur["counts"][name] += 1
                    cur["pairs"].append({"stage": name, "instance": stage[1], "begin_row": idx})
                else:
                    if stage is None or stage[0] != name:
                        raise ReportError(f"row {idx}: {h} without a matching BEGIN"
                                          + (f" (open: {stage[0]})" if stage else ""))
                    cur["pairs"][-1]["end_row"] = idx
                    cur["closed"] += 1
                    stage = None
                continue
            n_sp["other"] += 1
            other.append({"row": idx, "header": h})
            continue
        if cur is None:
            outside += 1
            continue
        cur["ops"].append(idx)
        if cur["kind"] == "marked":
            cur["stage_of"][idx] = stage if stage is not None else ("glue", cur["closed"])
    if cur is not None:
        raise ReportError(f"{cur['header']} (row {cur['begin_row']}) is never closed")
    return {"forwards": forwards, "other_signposts": other, "signposts": dict(n_sp, total=sum(n_sp.values())),
            "rows_outside_forwards": outside}


# ---------------------------------------------------------------------------- graph JSON (graph side)
def _norm4(shape):
    s = tuple(int(x) for x in shape)
    return (1,) * (4 - len(s)) + s if len(s) <= 4 else s[-4:]


def _norm_dtype(d):
    return (d or "").strip().upper()


def _norm_layout(lay):
    lay = (lay or "").strip().upper()
    return lay[:-len("_LAYOUT")] if lay.endswith("_LAYOUT") else lay


def graph_index(graph) -> dict:
    """Per stage name: the set of 4D logical shapes of every tensor, the number of stage instances; per (stage,
    instance, family): the graph units (fake launches, python calls); every tensor of rank > 4."""
    shapes, inst, rank5 = defaultdict(set), Counter(), []
    units = defaultdict(lambda: ([], []))
    for seg in graph["segments"]:
        st = seg["stage"]
        if st != "glue":
            inst[st] += 1
        for c in seg["calls"]:
            for t in c.get("inputs", []) + c.get("outputs", []):
                shapes[st].add(_norm4(t["shape"]))
                if len(t["shape"]) > 4:
                    rank5.append({"stage": st, "op": c["op"], "shape": t["shape"]})
            for ln in c.get("launches", []):
                if ln in LAUNCH_FAMILY:
                    units[(st, seg["instance"], LAUNCH_FAMILY[ln])][0].append(c)
            if c["op"] in CALL_FAMILY:
                units[(st, seg["instance"], CALL_FAMILY[c["op"]])][1].append(c)
    return {"shapes": shapes, "instances": inst, "units": units, "rank_gt4": rank5}


def _gt(t, slot, memory=""):
    """A graph tensor in the row-tensor format (4D, CSV dtype / layout spelling)."""
    pad = t.get("padded")
    return {"slot": slot, "logical": _norm4(t["shape"]), "padded": _norm4(pad) if pad is not None else None,
            "dtype": _norm_dtype(t["dtype"]), "layout": _norm_layout(t["layout"]), "memory": memory}


def _tkey(t):
    return None if t is None else (tuple(t["logical"]), _norm_dtype(t["dtype"]), _norm_layout(t["layout"]))


def _tk(t):
    return "-" if t is None else f"{'x'.join(str(d) for d in t['logical'])} {t['dtype']} {t['layout']}"


def _pair(r, call, fam):
    """Compare one CSV row with its paired graph call; sets status, graph tensors and the corrected tensors."""
    if fam == "fill_pad":
        gins = gouts = call.get("outputs", [])[:1]
    else:
        gins, gouts = call.get("inputs", []), call.get("outputs", [])
    diffs, fields = [], set()
    for io, csv_ts, g_ts, slots in (("in", r["ins"], gins, FAMILIES[fam][3]), ("out", r["outs"], gouts,
                                                                              FAMILIES[fam][4])):
        cmap = {t["slot"]: t for t in csv_ts}
        if slots is ALL:
            slots = [s for s in range(len(g_ts)) if s in cmap] or [0]
        gmap = {}
        for s in slots:
            ct = cmap.get(s)
            g = _gt(g_ts[s], s, ct["memory"] if ct else "") if s < len(g_ts) else None
            if g is not None:
                gmap[s] = g
            if _tkey(ct) != _tkey(g):
                diffs.append(f"{io}{s}: csv {_tk(ct)} graph {_tk(g)}")
                if ct is None or g is None:
                    fields.add("missing")
                else:
                    fields |= {n for n, a, b in zip(("shape", "dtype", "layout"), _tkey(ct), _tkey(g)) if a != b}
        eff = [gmap.get(t["slot"], t) for t in csv_ts] + [g for s, g in sorted(gmap.items()) if s not in cmap]
        r["g_" + io], r["eff_" + io] = gmap, eff
    r["shape_status"] = "mismatch" if diffs else "confirmed"
    r["shape_note"] = "; ".join(diffs)
    r["diff_fields"] = sorted(fields)
    r["graph_call"] = f"{call['op']} #{call['i']}"


def _fam_shapes(units, st, fam) -> str:
    """Distinct input-0 (fill_pad: output-0) 4D logical shapes of a family's graph launches in one stage."""
    cnt = Counter()
    for (s, _, f), (lu, _) in units.items():
        if s == st and f == fam:
            for c in lu:
                ts = c.get("outputs" if fam == "fill_pad" else "inputs", [])
                if ts:
                    cnt["x".join(map(str, _norm4(ts[0]["shape"])))] += 1
    return "; ".join(f"{k} ({n})" for k, n in sorted(cnt.items())) or "-"


def shape_check(recs, graph, pairs=None) -> dict:
    """Pairs the rows with the fake's launches per (stage, instance, family) in order where the counts agree and sets
    on every record: shape_status, shape_note, graph_call, pair_basis, g_in / g_out (graph
    tensors of the compared slots), eff_in / eff_out (corrected tensors), source.  Returns the summary."""
    gi = graph_index(graph)
    rows_by = defaultdict(list)
    for r in recs:
        r.update(shape_status=None, shape_note="", graph_call="", pair_basis="", g_in={}, g_out={},
                 eff_in=r["ins"], eff_out=r["outs"], diff_fields=[])
        fam = CODE_FAMILY.get(r["op_code"])
        if fam:
            rows_by[(r["stage"], r["instance"], fam)].append(r)
    order = {s: k for k, s in enumerate(STAGE_ROWS)}
    pairing = OrderedDict()
    keys = set(rows_by) | {k for k, (lu, _) in gi["units"].items() if lu}
    for key in sorted(keys, key=lambda k: (order.get(k[0], 99), list(FAMILIES).index(k[2]), k[1])):
        st, inst, fam = key
        rows = rows_by.get(key, [])
        lu, cu = gi["units"].get(key, ([], []))
        p = pairing.setdefault((st, fam), {"stage": st, "family": fam, "csv_rows": 0, "graph_launches": 0,
                                           "graph_calls": 0, "instances": 0, "instances_paired": 0,
                                           "basis": Counter(), "confirmed": 0, "mismatch": 0, "unpaired_rows": 0,
                                           "count_differs": []})
        p["csv_rows"] += len(rows)
        p["graph_launches"] += len(lu)
        p["graph_calls"] += len(cu)
        p["instances"] += 1
        if len(lu) == len(rows):        # fake launches only: in the S = 1 data the python-call count of dense
            basis, gu = "launch", lu      # reshape equalled the CSV's 13 ReshapeView rows by coincidence (11 of 13
        else:                             # pairs disagreed even in layout), so calls are reported, never paired
            p["unpaired_rows"] += len(rows)
            p["count_differs"].append(f"{st}#{inst}: csv {len(rows)}, launches {len(lu)}, calls {len(cu)}")
            continue
        p["instances_paired"] += 1
        p["basis"][basis] += 1
        for r, c in zip(rows, gu):
            _pair(r, c, fam)
            r["pair_basis"] = basis
            p[r["shape_status"]] += 1
    for r in recs:
        if r["shape_status"] is not None:
            r["source"] = SOURCE_OF[r["shape_status"]]
            continue
        r["source"] = SOURCES[2]
        if r["op_code"] in NOT_EMITTED:
            r["shape_status"] = "not_modelled"
            r["shape_note"] = ("unpaired row of a not_modelled OP CODE (no fake launch of its family paired with it): "
                               "nothing in the graph to compare with; unverifiable, not a mismatch")
            continue
        miss = [t for t in r["ins"] + r["outs"] if tuple(t["logical"]) not in gi["shapes"][r["stage"]]]
        if not miss:
            r["shape_status"] = "unpaired"
            continue
        r["shape_status"] = "contradicted" if r.get("earlier_same") else "not_in_graph"
        r["shape_note"] = "not in the stage's graph shapes: " + ", ".join(
            sorted({"x".join(map(str, t["logical"])) for t in miss}))

    def summary(status, keyf, extra=None):
        acc = OrderedDict()
        for r in recs:
            if r["shape_status"] != status:
                continue
            k = keyf(r)
            a = acc.get(k)
            if a is None:
                a = acc[k] = {"rows": 0, "first_csv_row": r["row"], "hash_first": Counter()}
                if extra:
                    a.update(extra(r))
            a["rows"] += 1
            a["hash_first"][r.get("hash_first", "")] += 1
        out = []
        for k, a in acc.items():
            out.append({**dict(zip(("stage", "op_code", "csv", "graph", "diff"), k)), **a,
                        "hash_first": dict(a["hash_first"])})
        return out

    mism = summary("mismatch", lambda r: (r["stage"], r["op_code"], tensors_str(r["ins"]) + " -> " + tensors_str(
        r["outs"]), tensors_str(r["eff_in"]) + " -> " + tensors_str(r["eff_out"]), ",".join(r["diff_fields"])))
    contra = summary("contradicted", lambda r: (r["stage"], r["op_code"], tensors_str(r["ins"]) + " -> "
                                                + tensors_str(r["outs"])),
                     lambda r: {"graph_shapes_same_family_in_stage":
                                _fam_shapes(gi["units"], r["stage"], CODE_FAMILY.get(r["op_code"]))})
    nig = summary("not_in_graph", lambda r: (r["stage"], r["op_code"], tensors_str(r["ins"]) + " -> "
                                             + tensors_str(r["outs"])))
    notm = summary("not_modelled", lambda r: (r["stage"], r["op_code"]))
    unp = summary("unpaired", lambda r: (r["stage"], r["op_code"]))
    csv_inst = Counter()
    for r in recs:
        if r["stage"] != "glue":
            csv_inst[r["stage"]] = max(csv_inst[r["stage"]], r["instance"] + 1)
    status = Counter(r["shape_status"] for r in recs)
    fields = Counter(f for r in recs if r["shape_status"] == "mismatch" for f in r["diff_fields"])
    return {"graph_S": graph.get("S"),
            "families": {f: {"op_codes": sorted(v[0]), "launches": sorted(v[1]), "calls": sorted(v[2]),
                             "in_slots": "all" if v[3] is ALL else list(v[3]),
                             "out_slots": "all" if v[4] is ALL else list(v[4])} for f, v in FAMILIES.items()},
            "not_emitted": list(NOT_EMITTED),
            "pairing": [dict(p, basis=dict(p["basis"])) for p in pairing.values()],
            "status_counts": {s: status.get(s, 0) for s in STATUSES},
            "mismatch_fields": dict(fields), "mismatches": mism, "contradicted": contra, "not_in_graph": nig,
            "not_modelled": notm, "unpaired": unp,
            "stage_instances": {st: {"graph": gi["instances"].get(st, 0), "csv_pairs": (pairs or {}).get(st, 0),
                                     "csv_with_ops": csv_inst.get(st, 0),
                                     "ok": gi["instances"].get(st, 0) == (pairs or {}).get(st, 0)}
                                for st in STAGES},
            "graph_rank_gt4": gi["rank_gt4"]}


# ---------------------------------------------------------------------------- build
def _disp(path) -> str:
    """Repo-relative, ``~``-relative or bare file name: never an absolute home path."""
    p = os.path.abspath(path)
    if p == R or p.startswith(R + os.sep):
        return os.path.relpath(p, R)
    home = os.path.expanduser("~")
    if p.startswith(home + os.sep):
        return "~/" + os.path.relpath(p, home)
    return os.path.basename(p)


def _sha(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _ms(ns):
    return None if ns is None else ns / 1e6


def _write_csv(path, header, rows, computed_mark=False):
    """``computed_mark``: computed columns (COMPUTED_COLS and their _csv / _per_call variants) get the header mark
    ' (계산값)'; the row keys stay the plain names."""
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow([f"{h} (계산값)" if computed_mark and re.sub(r"(_csv)?(_per_call)?$", "", h) in COMPUTED_COLS[:-1]
                    else h for h in header])
        for r in rows:
            w.writerow(["" if r.get(h) is None else r.get(h) for h in header])


def _md_table(header, rows) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x).replace("|", "/") for x in r) + " |")
    return "\n".join(out)


def _add(acc, key, v):
    if v is not None:
        acc[key] = (acc.get(key) or 0) + v


def _forwards_summary(seg, rows, sel):
    out = []
    for pos, f in enumerate(seg["forwards"]):
        k = [_num(rows[i].get(COL_KERNEL)) for i in f["ops"]]
        w = [_num(rows[i].get(COL_FW)) for i in f["ops"]]
        out.append({"position": pos, "index": f["index"], "kind": f["kind"], "ops": len(f["ops"]),
                    "kernel_ns_sum": sum(x for x in k if x is not None), "fw_ns_sum": sum(x for x in w if x is not None),
                    "begin_row": f["begin_row"], "end_row": f["end_row"], "selected": f is sel})
    return out


def _run_json_check(run, seg):
    """Tolerant cross-check of the driver's run JSON (schema p5-profile/1) against the signposts."""
    out = {"schema": run.get("schema"), "S": run.get("S")}
    fl = run.get("forwards")
    if isinstance(fl, list):
        out["forwards_in_json"] = len(fl)
        out["forwards_in_csv"] = len(seg["forwards"])
        got = [(f.get("index", f.get("i")), f.get("kind")) for f in fl if isinstance(f, dict)]
        csvf = [(f["index"], f["kind"]) for f in seg["forwards"]]
        if got and all(k is not None for pair in got for k in pair):
            out["forwards_match"] = got == csvf
            if got != csvf:
                out["forwards_json"], out["forwards_csv"] = got, csvf
    return out


def _io_cols(header):
    return [c for c in header if RE_IO.match(c) or re.match(r"^(INPUT|OUTPUT)_\d+_(LAYOUT|DATATYPE)$", c)]


def _hash_info(rows, recs, header, seg):
    """Per record: ``earlier_same`` (the same OP CODE + PROGRAM HASH appears in an earlier CSV row, any forward, with
    exactly this printed shape / dtype / layout set) and ``hash_first`` (where that OP CODE + hash first appears: the
    stage instance in the marked forward, or 'before the marked forward (forward k)' when its first row in the marked
    forward is this row)."""
    io = _io_cols(header)
    fwd_of = {}
    for pos, f in enumerate(seg["forwards"]):
        for i in f["ops"]:
            fwd_of[i] = pos
    first_set, first_hash = {}, {}
    for idx, row in enumerate(rows):
        if (row.get(COL_TYPE) or "").strip() == "signpost":
            continue
        h = (row.get(COL_HASH) or "").strip()
        if not h:
            continue
        code = (row.get(COL_OP) or "").strip()
        first_set.setdefault((code, h, tuple(row.get(c, "") for c in io)), idx)
        first_hash.setdefault((code, h), idx)
    first_marked = {}
    for r in recs:
        if not r["hash"]:
            r["earlier_same"], r["hash_first"] = False, ""
            continue
        key = (r["op_code"], r["hash"])
        r["earlier_same"] = first_set[key + (tuple(rows[r["row"]].get(c, "") for c in io),)] < r["row"]
        f = first_marked.setdefault(key, r)
        if f is not r:
            r["hash_first"] = f"{f['stage']}#{f['instance']}"
        elif first_hash[key] < r["row"]:
            r["hash_first"] = f"before the marked forward (forward {fwd_of.get(first_hash[key], '-')})"
        else:
            r["hash_first"] = "this row"


def _gstr(gmap):
    return " | ".join(f"{s}:{tensor_str(t)}" for s, t in sorted(gmap.items()))


CC = COMPUTED_COLS[:-1]


def _agg_new():
    return {"calls": 0, "kernel_ns": 0, "status": Counter(), "source": Counter(), "c": {}, "c_csv": {}}


def _agg_add(a, r):
    a["calls"] += 1
    a["kernel_ns"] += r["kernel_ns"] or 0
    a["status"][r["shape_status"]] += 1
    a["source"][r["source"]] += 1
    for name in CC:
        _add(a["c"], name, r["c"][name])
        _add(a["c_csv"], name, r["c_csv"][name])


def _agg_cols(a, row):
    for s in STATUSES:
        row["n_" + s] = a["status"].get(s, 0)
    for s, col in zip(SOURCES, ("src_csv_eq_graph", "src_graph_csv_differs", "src_csv_only")):
        row[col] = a["source"].get(s, 0)
    for name in CC:
        row[name] = a["c"].get(name)
        row[name + "_csv"] = a["c_csv"].get(name)


AGG_COLS = ["n_" + s for s in STATUSES] + ["src_csv_eq_graph", "src_graph_csv_differs", "src_csv_only"] + \
    [x for name in CC for x in (name, name + "_csv")]


def build(args) -> dict:
    header, rows = read_ops_csv(args.csv)
    with open(args.run_json) as f:
        run = json.load(f)
    with open(args.graph) as f:
        graph = json.load(f)
    if graph.get("schema") != "p5-graph/1":
        raise ReportError(f"{_disp(args.graph)}: schema {graph.get('schema')!r}, expected 'p5-graph/1'")
    S = run.get("S")
    if S is not None and graph.get("S") is not None and int(S) != int(graph["S"]):
        raise ReportError(f"run JSON S={S} but graph JSON S={graph['S']}")
    seg = segment(rows)
    marked = [f for f in seg["forwards"] if f["kind"] == "marked"]
    if not marked:
        raise ReportError("no P5_FWD_BEGIN_<i>_marked / END pair in the CSV")
    sel = marked[-1]
    slots = io_slots(header)
    risc = [c for c in header if RE_RISC.match(c)]

    recs = []
    for idx in sel["ops"]:
        row = rows[idx]
        code = (row.get(COL_OP) or "").strip()
        st, inst = sel["stage_of"][idx]
        recs.append({"row": idx, "op_code": code, "kind": op_kind(code), "stage": st, "instance": inst,
                     "ins": row_tensors(row, "INPUT", slots["INPUT"]),
                     "outs": row_tensors(row, "OUTPUT", slots["OUTPUT"]),
                     "kernel_ns": _num(row.get(COL_KERNEL)), "fw_ns": _num(row.get(COL_FW)),
                     "cores": _num(row.get(COL_CORES)), "hash": (row.get(COL_HASH) or "").strip(),
                     "attrs": row.get(COL_ATTR) or ""})
    _hash_info(rows, recs, header, seg)
    sc = shape_check(recs, graph, dict(sel["counts"]))
    for r in recs:
        r["c"] = computed(r["kind"], r["attrs"], r["eff_in"], r["eff_out"])
        r["c_csv"] = computed(r["kind"], r["attrs"], r["ins"], r["outs"])

    os.makedirs(args.out, exist_ok=True)
    kernel_total = sum(r["kernel_ns"] or 0 for r in recs)
    fw_total = sum(r["fw_ns"] or 0 for r in recs)

    # programs: one row per (OP CODE, PROGRAM HASH) ------------------------------------------------------------------
    progs = OrderedDict()
    for r in recs:
        key = (r["op_code"], r["hash"]) if r["hash"] else (r["op_code"], "", tensors_str(r["ins"]), r["attrs"])
        p = progs.get(key)
        if p is None:
            p = progs[key] = {"program_id": len(progs), "op_kind": r["kind"], "op_code": r["op_code"],
                              "program_hash": r["hash"], "k": [], "cores": set(), "stages": Counter(),
                              "csv_in": Counter(), "csv_out": Counter(), "graph_in": OrderedDict(),
                              "attrs": Counter(), "agg": _agg_new()}
        r["program_id"] = p["program_id"]
        if r["kernel_ns"] is not None:
            p["k"].append(r["kernel_ns"])
        if r["cores"] is not None:
            p["cores"].add(r["cores"])
        p["stages"][r["stage"]] += 1
        p["csv_in"][tensors_str(r["ins"], True)] += 1
        p["csv_out"][tensors_str(r["outs"], True)] += 1
        p["attrs"][r["attrs"]] += 1
        if r["source"] != SOURCES[2]:
            g = p["graph_in"].setdefault(tensors_str(r["eff_in"]), Counter())
            g[r["stage"]] += 1
        _agg_add(p["agg"], r)
    prog_rows, multi = [], []
    for p in progs.values():
        k = p["k"]
        gsets = "; ".join(f"{s} [{sum(c.values())} calls: " + ",".join(f"{a}:{n}" for a, n in c.items()) + "]"
                          for s, c in p["graph_in"].items())
        row = {"program_id": p["program_id"], "op_kind": p["op_kind"], "op_code": p["op_code"],
               "program_hash": p["program_hash"], "calls": p["agg"]["calls"],
               "kernel_ns_sum": sum(k) if k else None, "kernel_ns_mean": (sum(k) / len(k)) if k else None,
               "kernel_ns_min": min(k) if k else None, "kernel_ns_max": max(k) if k else None,
               "core_count_min": min(p["cores"]) if p["cores"] else None,
               "core_count_max": max(p["cores"]) if p["cores"] else None, "core_count_varies": len(p["cores"]) > 1,
               "csv_input_sets": "; ".join(f"{s} ({n})" for s, n in p["csv_in"].items()),
               "n_csv_input_sets": len(p["csv_in"]),
               "csv_output_sets": "; ".join(f"{s} ({n})" for s, n in p["csv_out"].items()),
               "graph_input_sets": gsets, "n_graph_input_sets": len(p["graph_in"]),
               "stages": ";".join(f"{s}:{n}" for s, n in p["stages"].items()),
               "n_attributes": len(p["attrs"]), "attributes": next(iter(p["attrs"]))}
        _agg_cols(p["agg"], row)
        prog_rows.append(row)
        if len(p["graph_in"]) > 1:
            multi.append({"program_id": p["program_id"], "op_code": p["op_code"], "program_hash": p["program_hash"],
                          "csv_input_sets": len(p["csv_in"]), "graph_input_sets": len(p["graph_in"]),
                          "calls": p["agg"]["calls"]})
    prog_header = ["program_id", "op_kind", "op_code", "program_hash", "calls", "kernel_ns_sum", "kernel_ns_mean",
                   "kernel_ns_min", "kernel_ns_max", "core_count_min", "core_count_max", "core_count_varies",
                   "csv_input_sets", "n_csv_input_sets", "csv_output_sets", "graph_input_sets", "n_graph_input_sets",
                   "stages", *AGG_COLS, "n_attributes", "attributes"]
    _write_csv(os.path.join(args.out, "programs.csv"), prog_header, prog_rows)

    # ops_marked.csv -----------------------------------------------------------------------------------------------
    keep = [c for c in header if c not in risc]
    added = ["csv_row", "stage", "stage_instance", "op_kind", "program_id", "shape_status", "shape_source",
             "pair_basis", "graph_call", "graph_inputs", "graph_outputs", "shape_note", "same_hash_earlier",
             "hash_first", *CC, *[n + "_csv" for n in CC], "computed_note"]
    out_rows = []
    for r in recs:
        d = {c: rows[r["row"]].get(c) for c in keep}
        d.update({"csv_row": r["row"], "stage": r["stage"], "stage_instance": r["instance"], "op_kind": r["kind"],
                  "program_id": r["program_id"], "shape_status": r["shape_status"], "shape_source": r["source"],
                  "pair_basis": r["pair_basis"], "graph_call": r["graph_call"], "graph_inputs": _gstr(r["g_in"]),
                  "graph_outputs": _gstr(r["g_out"]), "shape_note": r["shape_note"],
                  "same_hash_earlier": r["earlier_same"], "hash_first": r["hash_first"], **r["c"],
                  **{n + "_csv": r["c_csv"][n] for n in CC}})
        out_rows.append(d)
    _write_csv(os.path.join(args.out, "ops_marked.csv"), added + keep, out_rows)

    # op kind map --------------------------------------------------------------------------------------------------
    codes_all = Counter((r.get(COL_OP) or "").strip() for r in rows if (r.get(COL_TYPE) or "").strip() != "signpost")
    codes_sel = Counter(r["op_code"] for r in recs)
    unknown = sorted(c for c in codes_all if c not in OP_KIND)
    kmap = [{"op_code": c, "op_kind": k, "note": n, "rows_in_csv": codes_all.get(c, 0),
             "rows_in_marked_forward": codes_sel.get(c, 0)} for c, (k, n) in OP_KIND.items()]
    kmap += [{"op_code": c, "op_kind": "other", "note": UNKNOWN_NOTE, "rows_in_csv": codes_all[c],
              "rows_in_marked_forward": codes_sel.get(c, 0)} for c in unknown]
    _write_csv(os.path.join(args.out, "op_kind_map.csv"),
               ["op_code", "op_kind", "note", "rows_in_csv", "rows_in_marked_forward"], kmap)

    # table 1: stage x kind ----------------------------------------------------------------------------------------
    cell = defaultdict(_agg_new)
    for r in recs:
        for key in ((r["stage"], r["kind"]), (r["stage"], "total"), ("total", r["kind"]), ("total", "total")):
            _agg_add(cell[key], r)
    t1_long = []
    for st in STAGE_ROWS + ("total",):
        for kind in KINDS + ("total",):
            a = cell.get((st, kind))
            if a is None:
                continue
            row = {"stage": st, "op_kind": kind, "calls": a["calls"], "kernel_ns": a["kernel_ns"],
                   "kernel_ms": _ms(a["kernel_ns"]),
                   "share_of_forward": (a["kernel_ns"] / kernel_total) if kernel_total else None}
            _agg_cols(a, row)    # computed values exist on matmul rows (macs, bytes) and data-movement rows (bytes
            t1_long.append(row)  # moved) only, so a 'total' column never mixes kinds
    t1_header = ["stage", "op_kind", "calls", "kernel_ns", "kernel_ms", "share_of_forward", *AGG_COLS]
    _write_csv(os.path.join(args.out, "table_stage_kind.csv"), t1_header, t1_long, computed_mark=True)

    # table 2: top groups (corrected input shapes) -----------------------------------------------------------------
    groups = OrderedDict()
    for r in recs:
        key = (r["kind"], r["op_code"], tuple((t["slot"], tuple(t["logical"]), t["padded"] and tuple(t["padded"]),
                                               t["dtype"], t["layout"]) for t in r["eff_in"]))
        g = groups.get(key)
        if g is None:
            g = groups[key] = {"op_kind": r["kind"], "op_code": r["op_code"], "inputs": tensors_str(r["eff_in"]),
                               "csv_in": Counter(), "outs": Counter(), "cores": set(), "stages": Counter(),
                               "agg": _agg_new()}
        g["csv_in"][tensors_str(r["ins"])] += 1
        g["outs"][tensors_str(r["eff_out"])] += 1
        if r["cores"] is not None:
            g["cores"].add(r["cores"])
        g["stages"][r["stage"]] += 1
        _agg_add(g["agg"], r)
    top = sorted(groups.values(), key=lambda g: -g["agg"]["kernel_ns"])[:args.top]
    t2 = []
    for rank, g in enumerate(top, 1):
        a = g["agg"]
        row = {"rank": rank, "op_kind": g["op_kind"], "op_code": g["op_code"], "inputs": g["inputs"],
               "csv_inputs_as_printed": "; ".join(f"{s} ({n})" for s, n in g["csv_in"].items()),
               "outputs": "; ".join(g["outs"]), "calls": a["calls"], "kernel_ns": a["kernel_ns"],
               "kernel_ms": _ms(a["kernel_ns"]), "mean_ms_per_call": _ms(a["kernel_ns"] / a["calls"]),
               "share_of_forward": (a["kernel_ns"] / kernel_total) if kernel_total else None,
               "core_count": "/".join(str(c) for c in sorted(g["cores"])),
               "stages": ";".join(f"{s}:{n}" for s, n in g["stages"].items())}
        _agg_cols(a, row)
        for name in CC:
            for suf in ("", "_csv"):
                v = row[name + suf]
                row[name + suf + "_per_call"] = None if v is None else v / a["calls"]
        t2.append(row)
    t2_header = ["rank", "op_kind", "op_code", "inputs", "csv_inputs_as_printed", "outputs", "calls", "kernel_ns",
                 "kernel_ms", "mean_ms_per_call", "share_of_forward", "core_count", "stages", *AGG_COLS,
                 *[x for name in CC for x in (name + "_per_call", name + "_csv_per_call")]]
    _write_csv(os.path.join(args.out, "table_top20.csv"), t2_header, t2, computed_mark=True)

    # report -------------------------------------------------------------------------------------------------------
    fwd = _forwards_summary(seg, rows, sel)
    report = OrderedDict([
        ("schema", "p5-report/2"),
        ("inputs", {"csv": {"path": _disp(args.csv), "sha256": _sha(args.csv), "rows": len(rows),
                            "columns": len(header)},
                    "run_json": {"path": _disp(args.run_json), "sha256": _sha(args.run_json)},
                    "graph": {"path": _disp(args.graph), "sha256": _sha(args.graph), "S": graph.get("S")}}),
        ("S", S if S is not None else graph.get("S")),
        ("run_json_check", _run_json_check(run, seg)),
        ("columns_used", [COL_OP, COL_TYPE, COL_ATTR, COL_CORES, COL_HASH, COL_KERNEL, COL_FW,
                          "INPUT_n_/OUTPUT_n_{W,Z,Y,X}_PAD[LOGICAL], _LAYOUT, _DATATYPE, _MEMORY"]),
        ("io_slots", slots),
        ("per_risc_columns_dropped", risc),
        ("signposts", seg["signposts"]),
        ("other_signposts", seg["other_signposts"]),
        ("rows_outside_forwards", seg["rows_outside_forwards"]),
        ("op_types", dict(Counter((r.get(COL_TYPE) or "").strip() for r in rows))),
        ("forwards", fwd),
        ("selected_forward", {"header": sel["header"], "index": sel["index"], "marked_forwards": len(marked),
                              "rule": "the last P5_FWD_*_marked pair in the CSV"}),
        ("marked", {"ops": len(recs), "kernel_ns_sum": kernel_total, "kernel_ms_sum": _ms(kernel_total),
                    "fw_ns_sum": fw_total, "fw_ms_sum": _ms(fw_total),
                    "rows_without_kernel_duration": sum(r["kernel_ns"] is None for r in recs),
                    "stage_pairs": dict(sel["counts"]), "programs": len(progs),
                    "core_count_denominator_note": "AVAILABLE WORKER CORE COUNT column: " + ";".join(
                        sorted({(rows[i].get("AVAILABLE WORKER CORE COUNT") or "").strip() for i in sel["ops"]}))}),
        ("status_counts", sc["status_counts"]),
        ("shape_source_counts", {s: sum(r["source"] == s for r in recs) for s in SOURCES}),
        ("programs_with_several_graph_shape_sets", {"count": len(multi), "programs": multi,
                                                    "rule": "distinct graph-corrected input shape sets among the "
                                                            "paired rows of one (OP CODE, PROGRAM HASH)"}),
        ("programs_with_several_csv_shape_sets", sum(p["n_csv_input_sets"] > 1 for p in prog_rows)),
        ("op_kind_map", kmap),
        ("unknown_op_codes", unknown),
        ("formulas", FORMULAS),
        ("table_stage_kind_notes", "Holds every (stage, op_kind) cell AND the total rows (stage == 'total': column "
                                   "totals; op_kind == 'total': row totals; both 'total': the forward total), so "
                                   "summing all entries counts each row four times."),
        ("table_stage_kind", t1_long),
        ("table_top", t2),
        ("shape_check", sc),
    ])
    with open(os.path.join(args.out, "report.json"), "w") as f:
        json.dump(report, f, indent=1)
    with open(os.path.join(args.out, "shape_check.json"), "w") as f:
        json.dump(sc, f, indent=1)
    _write_md(args, report, cell, t1_long, t2, sc, kmap)
    return report


def _cell_txt(a):
    return "" if a is None else f"{a['kernel_ns'] / 1e6:.3f} ({a['calls']})"


def _g(v, scale, nd=3):
    return "" if v is None else f"{v / scale:.{nd}f}"


def _gd(row, name, scale, nd=3):
    """The CSV-shape value only where it differs from the corrected one."""
    v, c = row.get(name), row.get(name + "_csv")
    return "" if v == c else _g(c, scale, nd)


def _head(rep, sc):
    m, sel = rep["marked"], rep["selected_forward"]
    return [f"Source: `{rep['inputs']['csv']['path']}` (sha256 {rep['inputs']['csv']['sha256'][:12]}), "
            f"forward `{sel['header']}` (the last of {sel['marked_forwards']} marked forwards), S = {rep['S']}.",
            f"Kernel time = sum of `{COL_KERNEL}` over the {m['ops']} op rows of that forward: "
            f"{m['kernel_ms_sum']:.3f} ms. Sum of `{COL_FW}` (reported separately, not used in the tables): "
            f"{m['fw_ms_sum']:.3f} ms. Rows without a kernel duration: {m['rows_without_kernel_duration']}.", "",
            "Forwards in the CSV:", "",
            _md_table(["position", "index", "kind", "ops", "kernel ms", "FW ms", "selected"],
                      [[f["position"], f["index"], f["kind"], f["ops"], f"{f['kernel_ns_sum'] / 1e6:.3f}",
                        f"{f['fw_ns_sum'] / 1e6:.3f}", "yes" if f["selected"] else ""] for f in rep["forwards"]]), "",
            "Rows of the marked forward by shape status (shape_check.md): "
            + ", ".join(f"{s} {n}" for s, n in sc["status_counts"].items())
            + ". Shape source of the computed values: "
            + ", ".join(f"{s} {n}" for s, n in rep["shape_source_counts"].items()) + ".", "",
            "Shape statuses:", "", *[f"- {x}" for x in status_definitions()]]


def _write_md(args, rep, cell, t1_long, t2, sc, kmap):
    tot = rep["marked"]["kernel_ns_sum"] or 0
    head = _head(rep, sc)
    # table 1
    L = ["# Table 1 - stage x op kind (marked forward)", "", *head, "",
         "Cell = kernel ms (calls). Share = row or column kernel total / forward kernel total.", ""]
    hdr = ["stage", *KINDS, "total ms (calls)", "share %"]
    body = []
    for st in STAGE_ROWS + ("total",):
        a = cell.get((st, "total"))
        if a is None:
            body.append([st, *[""] * len(KINDS), "0.000 (0)", "0.0"])
            continue
        body.append([st, *[_cell_txt(cell.get((st, k))) for k in KINDS], _cell_txt(a),
                     f"{100 * a['kernel_ns'] / tot:.1f}" if tot else ""])
    body.append(["share %", *[f"{100 * cell[('total', k)]['kernel_ns'] / tot:.1f}" if tot and ("total", k) in cell
                              else "" for k in KINDS], "100.0" if tot else "", ""])
    L += [_md_table(hdr, body), "", "## Rows by shape status per stage", "",
          _md_table(["stage", *STATUSES, "rows"],
                    [[st, *[cell[(st, "total")]["status"].get(s, 0) for s in STATUSES], cell[(st, "total")]["calls"]]
                     for st in STAGE_ROWS + ("total",) if (st, "total") in cell]), ""]
    L += ["## Computed values per (stage, kind) (계산값)", "",
          "GMAC = 10^9 multiply-adds; MB = 10^6 bytes. Values from the graph-corrected shapes of paired rows and the "
          "CSV shapes of the others (formulas below); `CSV:` columns = the same from the CSV shapes as printed, shown "
          "only where they differ. Source = calls csv=graph / graph (csv differs) / csv only.", ""]
    hdr2 = ["stage", "kind", "calls", "source", "GMAC (계산값)", "GMAC padded (계산값)", "CSV: GMAC (계산값)",
            "bias adds 10^6 (계산값)", "in MB (계산값)", "out MB (계산값)", "in MB padded (계산값)",
            "out MB padded (계산값)", "CSV: in MB (계산값)", "CSV: out MB (계산값)", "moved MB (계산값)",
            "moved MB padded (계산값)", "CSV: moved MB (계산값)"]
    body2 = []
    for r in t1_long:
        src = f"{r['src_csv_eq_graph']} / {r['src_graph_csv_differs']} / {r['src_csv_only']}"
        if r["op_kind"] == "matmul_linear":
            body2.append([r["stage"], r["op_kind"], r["calls"], src, _g(r["macs"], 1e9), _g(r["macs_padded"], 1e9),
                          _gd(r, "macs", 1e9), _g(r["bias_adds"], 1e6), _g(r["in_bytes"], 1e6),
                          _g(r["out_bytes"], 1e6), _g(r["in_bytes_padded"], 1e6), _g(r["out_bytes_padded"], 1e6),
                          _gd(r, "in_bytes", 1e6), _gd(r, "out_bytes", 1e6), "", "", ""])
        elif r["op_kind"] == "data_movement":
            body2.append([r["stage"], r["op_kind"], r["calls"], src, "", "", "", "", "", "", "", "", "", "",
                          _g(r["bytes_moved"], 1e6), _g(r["bytes_moved_padded"], 1e6), _gd(r, "bytes_moved", 1e6)])
    L += [_md_table(hdr2, body2), "", "## Formulas (계산값)", ""] + [f"- {x}" for x in FORMULAS]
    L += ["", "## Op kind mapping (as implemented; every OP CODE of the CSV is listed)", "",
          _md_table(["OP CODE", "op kind", "note", "rows in CSV", "rows in marked forward"],
                    [[k["op_code"], k["op_kind"], k["note"], k["rows_in_csv"], k["rows_in_marked_forward"]]
                     for k in kmap if k["rows_in_csv"] or k["note"] == UNKNOWN_NOTE]),
          "", "Mapping entries with no row in this CSV are in op_kind_map.csv.",
          f"Unknown OP CODEs (mapped to `other`): {rep['unknown_op_codes'] or 'none'}.", "",
          f"Signposts: {rep['signposts']}. Op rows outside every forward: {rep['rows_outside_forwards']}.",
          f"Stage pairs in the selected forward: {rep['marked']['stage_pairs']}.", ""]
    with open(os.path.join(args.out, "table_stage_kind.md"), "w") as f:
        f.write("\n".join(L))
    # table 2
    L = [f"# Table 2 - top {args.top} groups by kernel time (marked forward)", "", *head, "",
         "Group = (op kind, OP CODE, input shapes + dtypes + layouts), where the input shapes are the GRAPH-CORRECTED "
         "ones for rows the shape check paired with a python call and the CSV ones otherwise (so ops of different "
         "stages that the profiler printed with one cached shape are not merged). `CSV as printed` lists the "
         "profiler's shape sets of the group's rows (count). Shapes are logical (`(pad ...)` = tile-padded when "
         "different). Per-call computed values (계산값) = group total / calls; `CSV:` = from the printed shapes, shown "
         "only where different. Source = calls csv=graph / graph (csv differs) / csv only.", ""]
    hdr = ["#", "kind", "OP CODE", "inputs (corrected)", "CSV as printed", "outputs", "calls", "kernel ms",
           "mean ms/call", "share %", "CORE COUNT", "stages", "source", "GMAC/call (계산값)",
           "CSV: GMAC/call (계산값)", "in MB/call (계산값)", "out MB/call (계산값)", "CSV: in MB/call (계산값)",
           "moved MB/call (계산값)", "CSV: moved MB/call (계산값)"]

    def pc(r, name, scale, nd=3):
        v, c = r[name + "_per_call"], r[name + "_csv_per_call"]
        return _g(v, scale, nd), ("" if v == c else _g(c, scale, nd))
    body = []
    for r in t2:
        gm, gmc = pc(r, "macs", 1e9, 4)
        ib, ibc = pc(r, "in_bytes", 1e6)
        mv, mvc = pc(r, "bytes_moved", 1e6)
        body.append([r["rank"], r["op_kind"], r["op_code"], r["inputs"], r["csv_inputs_as_printed"], r["outputs"],
                     r["calls"], f"{r['kernel_ms']:.3f}", f"{r['mean_ms_per_call']:.4f}",
                     f"{100 * r['share_of_forward']:.1f}" if r["share_of_forward"] is not None else "",
                     r["core_count"], r["stages"],
                     f"{r['src_csv_eq_graph']} / {r['src_graph_csv_differs']} / {r['src_csv_only']}", gm, gmc, ib,
                     _g(r["out_bytes_per_call"], 1e6), ibc, mv, mvc])
    L += [_md_table(hdr, body), "", "## Formulas (계산값)", ""] + [f"- {x}" for x in FORMULAS] + [""]
    with open(os.path.join(args.out, "table_top20.md"), "w") as f:
        f.write("\n".join(L))
    # shape check
    L = ["# Shape check - CSV shapes against the graph (shape fake)", "", *head, "",
         f"Graph: `{rep['inputs']['graph']['path']}` (S = {sc['graph_S']}). Shapes are compared as 4D logical shapes "
         "(graph shapes left-padded with 1; the CSV keeps dims -4..-1), with dtype and layout.", "",
         "- Pairing: per stage instance and family (table below), the CSV rows are paired IN ORDER with the graph's "
         "launches of the fake when the counts are equal (the python-call count is shown for information only; it is "
         "not used for pairing). Paired rows are `confirmed` (compared tensors equal) or "
         "`mismatch` (both shape sets recorded; the graph's are used for the computed values).",
         "",
         "Status counts: " + ", ".join(f"{s} {n}" for s, n in sc["status_counts"].items())
         + f". Fields that differ in mismatches (rows): {sc['mismatch_fields'] or 'none'}.", "",
         "## Stage instances", "",
         _md_table(["stage", "graph instances", "CSV signpost pairs", "CSV pairs with ops", "equal"],
                   [[s, v["graph"], v["csv_pairs"], v["csv_with_ops"], v["ok"]]
                    for s, v in sc["stage_instances"].items()]), "",
         "## Pairing per stage and family", "",
         _md_table(["stage", "family", "CSV rows", "graph launches", "graph calls", "instances", "paired instances",
                    "basis", "confirmed", "mismatch", "unpaired rows", "count differs (first 3)"],
                   [[p["stage"], p["family"], p["csv_rows"], p["graph_launches"], p["graph_calls"], p["instances"],
                     p["instances_paired"], ",".join(f"{k}:{n}" for k, n in p["basis"].items()), p["confirmed"],
                     p["mismatch"], p["unpaired_rows"], "; ".join(p["count_differs"][:3])] for p in sc["pairing"]]),
         "", f"## Mismatches ({sum(x['rows'] for x in sc['mismatches'])} rows)", "",
         _md_table(["stage", "OP CODE", "CSV (as printed)", "graph (corrected)", "differs", "rows", "hash first in"],
                   [[x["stage"], x["op_code"], x["csv"], x["graph"], x["diff"], x["rows"],
                     ", ".join(f"{k} ({n})" for k, n in x["hash_first"].items())] for x in sc["mismatches"]]),
         "", f"## Contradicted ({sum(x['rows'] for x in sc['contradicted'])} rows)", "",
         _md_table(["stage", "OP CODE", "CSV (as printed)", "rows", "hash first in",
                    "graph shapes of the same family in the stage (input 0)"],
                   [[x["stage"], x["op_code"], x["csv"], x["rows"],
                     ", ".join(f"{k} ({n})" for k, n in x["hash_first"].items()),
                     x["graph_shapes_same_family_in_stage"]] for x in sc["contradicted"]]),
         "", f"## Not in graph ({sum(x['rows'] for x in sc['not_in_graph'])} rows)", "",
         _md_table(["stage", "OP CODE", "CSV (as printed)", "rows"],
                   [[x["stage"], x["op_code"], x["csv"], x["rows"]] for x in sc["not_in_graph"]]),
         "", f"## Not modelled ({sum(x['rows'] for x in sc['not_modelled'])} rows, unverifiable)", "",
         _md_table(["stage", "OP CODE", "rows"], [[x["stage"], x["op_code"], x["rows"]] for x in sc["not_modelled"]]),
         "", f"## Unpaired, shapes in the stage's graph ({sum(x['rows'] for x in sc['unpaired'])} rows)", "",
         _md_table(["stage", "OP CODE", "rows"], [[x["stage"], x["op_code"], x["rows"]] for x in sc["unpaired"]])]
    if sc["graph_rank_gt4"]:
        L += ["", f"Graph tensors of rank > 4 ({len(sc['graph_rank_gt4'])}): the CSV drops their leading dims."]
    with open(os.path.join(args.out, "shape_check.md"), "w") as f:
        f.write("\n".join(L) + "\n")


# ---------------------------------------------------------------------------- graph (shape fake)
GRAPH_SKIP = ("deallocate", "synchronize_device", "init_device_compute_kernel_config")
GRAPH_NOT_RECORDED = [
    "memory placement of a tensor (DRAM / L1, interleaved / sharded layout): the fake keeps only a sharded flag; plain "
    "memory_config arguments appear in params",
    "the device-op decomposition of a call: `launches` lists only the launches the fake models (e.g. one 'conv2d' where "
    "ttnn emits Halo / Conv2d / Move / sharding ops; reshape -> reshape + fill_pad; the untilize / tilize inside an "
    "unaligned slice or a tile-padded concat is only counted in bypass_counters)",
    "program hashes, op attributes, math fidelity, core counts",
    "deallocate / synchronize_device / init_device_compute_kernel_config calls (bookkeeping, not recorded)",
]


def _plain(v):
    if v is None or isinstance(v, (bool, int, float, str)):
        return v if not isinstance(v, str) or len(v) <= 80 else v[:80]
    if isinstance(v, (tuple, list)) and len(v) <= 8 and all(isinstance(x, (int, float)) for x in v):
        return list(v)
    name = getattr(v, "name", None)
    if isinstance(name, str) and type(v).__name__ in ("_DType", "_Layout"):
        return name
    return None


class _Recorder:
    def __init__(self, fake):
        self.fake, self.on, self.segments, self.counts, self.closed, self.n = fake, False, [], Counter(), 0, 0
        self.cur = None

    def _open(self, stage, inst):
        self.cur = {"stage": stage, "instance": inst, "calls": []}
        self.segments.append(self.cur)

    def start(self):
        self.on = True
        self._open("glue", 0)

    def stop(self):
        self.on = False
        self.segments = [s for s in self.segments if s["calls"] or s["stage"] != "glue"]

    def begin(self, stage):
        if self.cur["stage"] != "glue":
            raise RuntimeError(f"stage {stage} begins inside {self.cur['stage']} (nested)")
        self._open(stage, self.counts[stage])
        self.counts[stage] += 1

    def end(self, stage):
        if self.cur["stage"] != stage:
            raise RuntimeError(f"stage {stage} ends while {self.cur['stage']} is open")
        self.closed += 1
        self._open("glue", self.closed)

    def _tensors(self, v, arg, out):
        FT = self.fake.FakeTensor
        if isinstance(v, FT):
            out.append({"arg": arg, "shape": list(v.shape), "padded": list(v.padded()), "dtype": v.dtype.name,
                        "layout": v.layout.name, "sharded": bool(v.is_sharded()), "on_device": bool(v.on_device)})
        elif isinstance(v, (list, tuple)):
            for k, x in enumerate(v):
                if isinstance(x, (FT, list, tuple)):
                    self._tensors(x, f"{arg}[{k}]", out)
        return out

    def call(self, name, fn, args, kw):
        if not self.on or name.split(".")[-1] in GRAPH_SKIP:
            return fn(*args, **kw)
        ins, params = [], {}
        for k, a in [(str(k), a) for k, a in enumerate(args)] + list(kw.items()):
            n0 = len(ins)
            self._tensors(a, k, ins)
            if len(ins) == n0:
                p = _plain(a)
                if p is not None:
                    params[k] = p
        n0 = len(self.fake.Stats.launches)
        res = fn(*args, **kw)
        self.cur["calls"].append({"i": self.n, "op": name, "launches": list(self.fake.Stats.launches[n0:]),
                                  "inputs": ins, "outputs": self._tensors(res, "out", []), "params": params})
        self.n += 1
        return res


class _NS:
    """Stand-in for the ttnn module (and its ``experimental`` / ``transformer`` namespaces) that records every
    function call; classes, constants and other attributes pass through unchanged (identity kept)."""

    def __init__(self, target, rec, prefix=""):
        self._t, self._rec, self._prefix, self._cache = target, rec, prefix, {}

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        if name in self._cache:
            return self._cache[name]
        v = getattr(self._t, name)
        if not self._prefix and name in ("experimental", "transformer"):
            v = _NS(v, self._rec, name + ".")
        elif callable(v) and not isinstance(v, type):
            full, fn, rec = self._prefix + name, v, self._rec

            def wrapper(*args, **kw):
                return rec.call(full, fn, args, kw)
            wrapper.__name__ = name
            v = wrapper
        self._cache[name] = v
        return v


def _graph_imports():
    tests = os.path.join(R, "models", "tests")
    upstream = os.environ.get("OMEGA_UPSTREAM") or os.path.join(R, "vggt-omega")
    for p in (HERE, tests, upstream, R):
        if p not in sys.path:
            sys.path.insert(0, p)


def run_graph(S, impl_path=None) -> dict:
    """The recorded forward of the full graph at S on the shape fake (see the module docstring)."""
    _graph_imports()
    import types
    import warnings

    import torch

    import fake_ttnn as fake
    import golden_driver as gd
    import trace_driver as td
    import e2e_driver as e2e        # FullStageClock: the stage classification of the P-4 / P-5 drivers
    from models.demos.vggt_omega.tt import omega_constants as K
    from models.demos.vggt_omega.tt import ttnn_vggt_omega as tvo
    from vggt_omega.models import VGGTOmega

    impl_abs = impl_path or os.path.join(R, td.DEFAULT_IMPL)
    impl_abs = impl_abs if os.path.isabs(impl_abs) else os.path.join(R, impl_abs)
    impl, impl_rec = td.load_impl(types.SimpleNamespace(impl_abs=impl_abs, impl_sha256=None))

    rec = _Recorder(fake)

    class GraphMarks(e2e.FullStageClock):
        """FullStageClock's install / classification unchanged; each top-level wrapped call marks a stage instance
        in the recorder instead of synchronising and timing."""

        def _wrap(self, orig, name, kind_of):
            def wrapper(*args, **kw):
                if self.depth:
                    return orig(*args, **kw)
                stage = kind_of(name, args, kw)
                self.depth += 1
                rec.begin(stage)
                try:
                    return orig(*args, **kw)
                finally:
                    rec.end(stage)
                    self.depth -= 1
            return wrapper

    fake.Stats.reset()
    torch.manual_seed(0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = VGGTOmega().eval()
    dev = fake.FakeDevice()
    port = tvo.TtVggtOmega(model, dev, tvo.FusedConfig({}), parts=tvo.PARTS, ttnn_module=_NS(fake, rec),
                           stage1=impl)
    port._prepare(S)
    x_dev = port.ttnn.to_device(port.host_input(torch.zeros(S, K.BB_TOKENS, port.C)), dev)
    with torch.no_grad():
        outs = port._graph(x_dev, S)          # warm forward (not recorded): per-S constants exist afterwards
        port._read(outs)
        port._free(*port._flat_outs(outs))
        clock = GraphMarks(fake, dev)
        clock.install(port, "full")
        u0, p0 = fake.Stats.unaligned_slices, fake.Stats.padded_concats
        try:
            rec.start()
            outs = port._graph(x_dev, S)
            rec.stop()
        finally:
            clock.remove()
            rec.on = False
        port._free(*port._flat_outs(outs))
    calls = [c for s in rec.segments for c in s["calls"]]
    launches = Counter(n for c in calls for n in c["launches"])
    per_stage = defaultdict(lambda: {"instances": 0, "calls": 0, "launches": 0})
    for s in rec.segments:
        d = per_stage[s["stage"]]
        d["instances"] += s["stage"] != "glue"
        d["calls"] += len(s["calls"])
        d["launches"] += sum(len(c["launches"]) for c in s["calls"])
    return OrderedDict([
        ("schema", "p5-graph/1"), ("S", S), ("order", port.order), ("knobs", port.cfg.as_dict()),
        ("graph", "TtVggtOmega._graph (full), one recorded forward after one warm forward"),
        ("stage_classification", {"class": "port/device/e2e_driver.py FullStageClock",
                                  "wrapped": list(e2e.FullStageClock.WRAPPED["full"]),
                                  "named": dict(e2e.FullStageClock.NAMED)}),
        ("stage1", {"path": impl_rec["path"], "sha256": impl_rec["sha256"]}),
        ("fake", {"path": "models/tests/fake_ttnn.py", "sha256": _sha(os.path.join(R, "models", "tests",
                                                                                     "fake_ttnn.py"))}),
        ("recorded", ["op (python-level ttnn name; experimental./transformer. prefixed)", "inputs: arg, shape "
                      "(logical), padded (tile-padded as the fake computes it), dtype, layout, sharded, on_device",
                      "outputs: the same", "params: plain non-tensor arguments", "launches: the fake's launch names"]),
        ("not_recorded", GRAPH_NOT_RECORDED),
        ("bypass_counters", {"unaligned_slices": fake.Stats.unaligned_slices - u0,
                             "padded_concats": fake.Stats.padded_concats - p0}),
        ("summary", {"calls": len(calls), "launches": sum(launches.values()), "launches_by_name": dict(launches),
                     "stage_instances": dict(rec.counts), "per_stage": dict(per_stage)}),
        ("segments", rec.segments),
    ])


def cmd_graph(args):
    g = run_graph(args.S, args.impl_path)
    d = os.path.dirname(os.path.abspath(args.out))
    os.makedirs(d, exist_ok=True)
    with open(args.out, "w") as f:
        json.dump(g, f)
    s = g["summary"]
    print(f"graph S={args.S}: {s['calls']} calls, {s['launches']} fake launches, stage instances "
          f"{s['stage_instances']} -> {_disp(args.out)}")


def cmd_build(args):
    rep = build(args)
    m = rep["marked"]
    print(f"build: forward {rep['selected_forward']['header']}: {m['ops']} op rows, kernel {m['kernel_ms_sum']:.3f} ms, "
          f"FW {m['fw_ms_sum']:.3f} ms, {m['programs']} programs, status {rep['status_counts']}, programs with several "
          f"graph shape sets {rep['programs_with_several_graph_shape_sets']['count']}, unknown OP CODEs "
          f"{len(rep['unknown_op_codes'])} -> {_disp(args.out)}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("graph", help="record the port's graph on the shape fake")
    g.add_argument("--S", type=int, required=True)
    g.add_argument("--out", required=True)
    g.add_argument("--impl-path", default=None, help="stage-1 module (default port/stage1/user_impl.py)")
    b = sub.add_parser("build", help="tables from an ops CSV")
    b.add_argument("--csv", required=True)
    b.add_argument("--run-json", required=True)
    b.add_argument("--graph", required=True)
    b.add_argument("--out", required=True)
    b.add_argument("--top", type=int, default=20)
    args = ap.parse_args(argv)
    try:
        (cmd_graph if args.cmd == "graph" else cmd_build)(args)
    except ReportError as e:
        print(f"profile_report: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
