"""Host tests of ``port/device/profile_report.py`` (P-5 op report).  No device, no ttnn.

Synthetic ops CSVs are built from the real column set of the pinned tt-metal tree's Tracy post-processing (``HEADER``
below = the header of the tt-vggt reference CSVs, checked against them when they exist): signpost selection, stage
assignment incl. ``glue``, unbalanced / nested signpost errors, program grouping, the multiply-add and byte formulas on
hand-computed examples, unknown OP CODE handling, the shape check (cached-shape mismatch, count excess, shapes not in
the graph), the written outputs.  The graph recorder is exercised on the shape fake with a hand-made call sequence.

Smoke runs (skipped when ``~/tt-vggt`` is absent): ``build`` on a signpost-augmented copy of the tt-vggt reference CSV
(S = 1 and S = 4, 3 forwards each, made under ``tmp_path``; the reference file is only read) must reproduce the op
counts per forward and the last forward's kernel sum of ``~/tt-vggt/runs/PROFILING_REPORT.md`` (2961 / 392.8 ms,
6243 / 2695.9 ms).
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys

import pytest

_R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_TESTS = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(_R, "port", "device"), _TESTS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import profile_report as pr  # noqa: E402

REF_DIR = os.path.expanduser(os.path.join("~", "tt-vggt", "runs", "stage1", "layer2"))
HEADER = (
    "OP CODE,OP TYPE,GLOBAL CALL COUNT,DEVICE ID,DEVICE ARCH,ATTRIBUTES,MATH FIDELITY,CORE COUNT,"
    "AVAILABLE WORKER CORE COUNT,SUB DEVICE ID,PARALLELIZATION STRATEGY,HOST START TS,HOST END TS,HOST DURATION [ns],"
    "DEVICE FW START CYCLE,DEVICE FW END CYCLE,OP TO OP LATENCY [ns],OP TO OP LATENCY BR/NRISC START [ns],"
    "DEVICE FW DURATION [ns],DEVICE KERNEL DURATION [ns],DEVICE KERNEL DURATION DM START [ns],"
    "DEVICE KERNEL DURATION PER CORE MIN [ns],DEVICE KERNEL DURATION PER CORE MAX [ns],"
    "DEVICE KERNEL DURATION PER CORE AVG [ns],DEVICE KERNEL FIRST TO LAST START [ns],DEVICE BRISC KERNEL DURATION [ns],"
    "DEVICE NCRISC KERNEL DURATION [ns],DEVICE TRISC0 KERNEL DURATION [ns],DEVICE TRISC1 KERNEL DURATION [ns],"
    "DEVICE TRISC2 KERNEL DURATION [ns],DEVICE ERISC KERNEL DURATION [ns],DEVICE COMPUTE CB WAIT FRONT [ns],"
    "DEVICE COMPUTE CB RESERVE BACK [ns],DISPATCH TOTAL CQ CMD OP TIME [ns],DISPATCH GO SEND WAIT TIME [ns],"
    + ",".join(f"{io}_{n}_{f}" for io in ("INPUT", "OUTPUT") for n in range(3)
               for f in ("W_PAD[LOGICAL]", "Z_PAD[LOGICAL]", "Y_PAD[LOGICAL]", "X_PAD[LOGICAL]", "LAYOUT", "DATATYPE",
                         "MEMORY"))
    + ",METAL TRACE ID,METAL TRACE REPLAY SESSION ID,COMPUTE KERNEL SOURCE,COMPUTE KERNEL HASH,"
    "DATA MOVEMENT KERNEL SOURCE,DATA MOVEMENT KERNEL HASH,PROGRAM HASH,PROGRAM CACHE HIT,"
    "TENSIX DM 0 MAX KERNEL SIZE [B],TENSIX DM 1 MAX KERNEL SIZE [B],TENSIX COMPUTE 0 MAX KERNEL SIZE [B],"
    "TENSIX COMPUTE 1 MAX KERNEL SIZE [B],TENSIX COMPUTE 2 MAX KERNEL SIZE [B],ACTIVE ETH DM 0 MAX KERNEL SIZE [B],"
    "ACTIVE ETH DM 1 MAX KERNEL SIZE [B],IDLE ETH DM 0 MAX KERNEL SIZE [B],IDLE ETH DM 1 MAX KERNEL SIZE [B],"
    "PM IDEAL [ns],PM COMPUTE [ns],PM BANDWIDTH [ns],PM REQ I BW,PM REQ O BW,PM FPU UTIL (%),NOC UTIL (%),"
    "MULTICAST NOC UTIL (%),DRAM BW UTIL (%),DRAM BW UTIL PER CTRL (%),ETH BW UTIL (%),NPE CONG IMPACT (%),"
    "TT_DNN_DEVICE_OP_TT_HOST_FUNC [ns]").split(",")
MEM = "DEV_1_DRAM_INTERLEAVED"


# ---------------------------------------------------------------------------- synthetic CSV helpers
def _pad(shape, layout):
    s = list(shape)
    if layout == "TILE":
        s[-1], s[-2] = -(-s[-1] // 32) * 32, -(-s[-2] // 32) * 32
    return s


def T(shape, dtype="BFLOAT16", layout="TILE"):
    shape = (1,) * (4 - len(shape)) + tuple(shape)
    return {"shape": shape, "dtype": dtype, "layout": layout}


def op(code, ins=(), outs=(), kernel=1000, fw=1500, cores=110, attrs="", phash="7"):
    r = dict.fromkeys(HEADER, "")
    r.update({"OP CODE": code, "OP TYPE": "tt_dnn_device", "DEVICE KERNEL DURATION [ns]": str(kernel),
              "DEVICE FW DURATION [ns]": str(fw), "CORE COUNT": str(cores), "AVAILABLE WORKER CORE COUNT": "110",
              "ATTRIBUTES": attrs, "PROGRAM HASH": phash, "DEVICE BRISC KERNEL DURATION [ns]": "999",
              "DEVICE TRISC1 KERNEL DURATION [ns]": "998"})
    for io, ts in (("INPUT", ins), ("OUTPUT", outs)):
        for n, t in enumerate(ts):
            p = _pad(t["shape"], t["layout"])
            for d, f in enumerate("WZYX"):
                r[f"{io}_{n}_{f}_PAD[LOGICAL]"] = f"{p[d]}[{t['shape'][d]}]"
            r[f"{io}_{n}_LAYOUT"], r[f"{io}_{n}_DATATYPE"], r[f"{io}_{n}_MEMORY"] = t["layout"], t["dtype"], MEM
    return r


def sp(header):
    r = dict.fromkeys(HEADER, "")
    r.update({"OP CODE": header, "OP TYPE": "signpost", "HOST START TS": "1"})
    return r


def write_csv(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=HEADER)
        w.writeheader()
        w.writerows(rows)
    return str(path)


def fwd(i, kind, body):
    return [sp(f"P5_FWD_BEGIN_{i}_{kind}"), *body, sp(f"P5_FWD_END_{i}_{kind}")]


def stage(name, body):
    return [sp(f"P5_STAGE_BEGIN_{name}"), *body, sp(f"P5_STAGE_END_{name}")]


def gcall(i, name, ins, outs, launches=None, padded=True):
    def t(s, arg):
        d = {"arg": arg, "shape": list(s[0]), "dtype": s[1], "layout": s[2]}
        if padded:
            d["padded"] = _pad(list(s[0]), "TILE" if s[2] == "TILE_LAYOUT" else "")
        return d
    return {"i": i, "op": name, "launches": [name] if launches is None else launches,
            "inputs": [t(s, str(k)) for k, s in enumerate(ins)], "outputs": [t(s, "out") for s in outs], "params": {}}


def graph_json(path, segments, S=1):
    with open(path, "w") as f:
        json.dump({"schema": "p5-graph/1", "S": S, "segments": segments}, f)
    return str(path)


def run_json(path, S=1, forwards=None):
    with open(path, "w") as f:
        json.dump({"schema": "p5-profile/1", "S": S, "forwards": forwards or []}, f)
    return str(path)


def build(tmp_path, rows, segments=(), S=1, forwards=None, top=20):
    import argparse
    args = argparse.Namespace(csv=write_csv(tmp_path / "ops.csv", rows),
                              run_json=run_json(tmp_path / "run.json", S, forwards),
                              graph=graph_json(tmp_path / "graph.json", list(segments), S),
                              out=str(tmp_path / "out"), top=top)
    return pr.build(args), tmp_path / "out"


def read_out(out, name):
    with open(out / name, newline="") as f:
        return list(csv.DictReader(f))


BB = ("BFLOAT16", "TILE")
X677 = T((1, 677, 1024))
W_QKV = T((1024, 3072))
LIN = lambda k=1000, x=X677: op("MatmulDeviceOperation", [x, W_QKV], [T((1, 677, 3072))], kernel=k)  # noqa: E731
ADD = lambda k=100: op("BinaryNgDeviceOperation", [X677, X677], [X677], kernel=k)  # noqa: E731


# ---------------------------------------------------------------------------- header
def test_header_matches_reference_csvs():
    paths = [os.path.join(REF_DIR, f"default_S{s}_ops_perf.csv") for s in (1, 4)]
    if not all(os.path.isfile(p) for p in paths):
        pytest.skip("tt-vggt reference CSVs absent")
    for p in paths:
        with open(p, newline="") as f:
            assert next(csv.reader(f)) == HEADER, p


# ---------------------------------------------------------------------------- signposts
def test_selects_last_marked_forward_and_counts_every_forward(tmp_path):
    rows = (fwd(0, "warm", [ADD(), ADD()]) + fwd(1, "plain", [ADD()]) + [ADD()]
            + fwd(2, "marked", [ADD(5)]) + fwd(3, "marked", [ADD(7), ADD(11)]))
    rep, _ = build(tmp_path, rows, forwards=[{"index": i, "kind": k} for i, k in
                                             enumerate(("warm", "plain", "marked", "marked"))])
    assert rep["selected_forward"]["header"] == "P5_FWD_BEGIN_3_marked"
    assert rep["selected_forward"]["marked_forwards"] == 2
    assert [(f["index"], f["kind"], f["ops"], f["selected"]) for f in rep["forwards"]] == [
        (0, "warm", 2, False), (1, "plain", 1, False), (2, "marked", 1, False), (3, "marked", 2, True)]
    assert rep["marked"]["ops"] == 2 and rep["marked"]["kernel_ns_sum"] == 18 and rep["marked"]["fw_ns_sum"] == 3000
    assert rep["rows_outside_forwards"] == 1
    assert rep["signposts"] == {"fwd": 8, "total": 8}
    assert rep["run_json_check"]["forwards_match"] is True


def test_stage_assignment_with_glue(tmp_path):
    body = ([ADD(1)] + stage("backbone", [ADD(2), ADD(3)]) + [ADD(4)] + stage("backbone", [ADD(5)])
            + stage("frame", [ADD(6)]) + [ADD(7), ADD(8)] + stage("dense", []) + [ADD(9)])
    rep, out = build(tmp_path, fwd(0, "marked", body))
    got = [(r["stage"], r["stage_instance"], r["DEVICE KERNEL DURATION [ns]"]) for r in read_out(out, "ops_marked.csv")]
    assert got == [("glue", "0", "1"), ("backbone", "0", "2"), ("backbone", "0", "3"), ("glue", "1", "4"),
                   ("backbone", "1", "5"), ("frame", "0", "6"), ("glue", "3", "7"), ("glue", "3", "8"),
                   ("glue", "4", "9")]
    assert rep["marked"]["stage_pairs"] == {"backbone": 2, "frame": 1, "dense": 1}
    t1 = {(r["stage"], r["op_kind"]): r for r in rep["table_stage_kind"]}
    assert t1[("glue", "elementwise")]["kernel_ns"] == 1 + 4 + 7 + 8 + 9
    assert t1[("backbone", "total")]["calls"] == 3
    assert t1[("total", "total")]["kernel_ns"] == sum(range(1, 10))
    assert abs(t1[("glue", "total")]["share_of_forward"] - 29 / 45) < 1e-12


@pytest.mark.parametrize("rows, msg", [
    (fwd(0, "warm", [sp("P5_FWD_BEGIN_1_marked")]), "nested forwards"),
    ([sp("P5_FWD_END_0_marked")], "without a matching BEGIN"),
    ([sp("P5_FWD_BEGIN_0_marked"), sp("P5_FWD_END_1_marked")], "closes P5_FWD_BEGIN_0_marked"),
    ([sp("P5_FWD_BEGIN_0_marked"), sp("P5_FWD_END_0_plain")], "closes"),
    (fwd(0, "marked", [sp("P5_STAGE_BEGIN_frame"), sp("P5_STAGE_BEGIN_global")]), "nested"),
    (fwd(0, "marked", [sp("P5_STAGE_BEGIN_frame"), sp("P5_STAGE_END_global")]), "without a matching BEGIN"),
    (fwd(0, "marked", [sp("P5_STAGE_END_frame")]), "without a matching BEGIN"),
    (fwd(0, "marked", [sp("P5_STAGE_BEGIN_frame")]), "while stage frame#0 is open"),
    (fwd(0, "warm", stage("frame", [])), "outside a marked forward"),
    (stage("frame", []), "outside a marked forward"),
    ([sp("P5_FWD_BEGIN_0_marked"), ADD()], "never closed"),
])
def test_unbalanced_or_nested_signposts_raise(rows, msg):
    with pytest.raises(pr.ReportError, match=msg):
        pr.segment(rows)


def test_no_marked_forward_is_an_error(tmp_path):
    with pytest.raises(pr.ReportError, match="no P5_FWD_BEGIN"):
        build(tmp_path, fwd(0, "warm", [ADD()]))


def test_other_signposts_are_counted_not_fatal():
    seg = pr.segment(fwd(0, "marked", [sp("something_else"), ADD()]))
    assert seg["signposts"] == {"fwd": 2, "other": 1, "total": 3}
    assert seg["other_signposts"] == [{"row": 1, "header": "something_else"}]


def test_signpost_header_charset_and_kinds():
    assert pr.RE_FWD.match("P5_FWD_BEGIN_12_plain") and not pr.RE_FWD.match("P5_FWD_BEGIN_1_cold")
    assert all(pr.RE_STAGE.match(f"P5_STAGE_END_{s}") for s in pr.STAGES)
    assert not pr.RE_STAGE.match("P5_STAGE_BEGIN_glue")


# ---------------------------------------------------------------------------- formulas
def _rec(code, ins, outs, attrs=""):
    row = op(code, ins, outs, attrs=attrs)
    slots = pr.io_slots(HEADER)
    ti, to = pr.row_tensors(row, "INPUT", slots["INPUT"]), pr.row_tensors(row, "OUTPUT", slots["OUTPUT"])
    return pr.computed(pr.op_kind(code), attrs, ti, to)


def test_linear_with_bias_formula():
    c = _rec("MatmulDeviceOperation", [X677, W_QKV, T((1, 3072))], [T((1, 677, 3072))])
    assert c["macs"] == 677 * 1024 * 3072
    assert c["macs_padded"] == 704 * 1024 * 3072
    assert c["bias_adds"] == 677 * 3072                          # bias not inside macs
    assert c["in_bytes"] == (677 * 1024 + 1024 * 3072 + 3072) * 2
    assert c["in_bytes_padded"] == (704 * 1024 + 1024 * 3072 + 32 * 3072) * 2
    assert c["out_bytes"] == 677 * 3072 * 2 and c["out_bytes_padded"] == 704 * 3072 * 2
    assert c["bytes_moved"] is None and c["computed_note"] == ""


def test_batched_matmul_broadcast_and_transpose_formula():
    a, b = T((1, 16, 677, 64)), T((1, 16, 64, 677), "FLOAT32")
    c = _rec("MatmulDeviceOperation", [a, b], [T((1, 16, 677, 677), "FLOAT32")])
    assert c["macs"] == 16 * 677 * 64 * 677 and c["bias_adds"] is None
    assert c["in_bytes"] == 16 * 677 * 64 * 2 + 16 * 64 * 677 * 4
    attrs = "{'transpose_a': 'false'; 'transpose_b': 'true'}"
    c = _rec("MatmulDeviceOperation", [a, T((1, 16, 677, 64))], [T((1, 16, 677, 677))], attrs)
    assert c["macs"] == 16 * 677 * 64 * 677 and c["computed_note"] == ""
    c = _rec("MatmulDeviceOperation", [T((4, 1, 32, 64)), T((1, 1, 64, 96))], [T((4, 1, 32, 96))])
    assert c["macs"] == 4 * 32 * 64 * 96
    c = _rec("MatmulDeviceOperation", [T((1, 1, 32, 64)), T((1, 1, 32, 96))], [T((1, 1, 32, 96))])
    assert "K of A 64 != K of B 32" in c["computed_note"]


def test_data_movement_bytes_formula():
    c = _rec("ReshapeViewDeviceOperation", [T((1, 1, 677, 3072))], [T((1, 677, 3072))])
    assert c["bytes_moved"] == 677 * 3072 * 2 and c["bytes_moved_padded"] == 704 * 3072 * 2
    assert c["macs"] is None and c["in_bytes"] is None
    heads = [T((1, 16, 677, 64))] * 3
    c = _rec("NlpCreateHeadsDeviceOperation", [T((1, 1, 677, 3072))], heads)
    assert c["bytes_moved"] == 3 * 16 * 677 * 64 * 2
    c = _rec("TilizeWithValPaddingDeviceOperation", [T((1, 677, 1024), "FLOAT32", "ROW_MAJOR")],
             [T((1, 677, 1024), "BFLOAT8_B")])
    assert c["bytes_moved"] == round(677 * 1024 * 1088 / 1024)
    c = _rec("SliceDeviceOperation", [X677], [T((1, 17, 1024), "WEIRD")])
    assert c["bytes_moved"] is None and c["computed_note"] == "unknown dtype"
    assert _rec("BinaryNgDeviceOperation", [X677, X677], [X677]) == dict.fromkeys(pr.COMPUTED_COLS[:-1], None) | {
        "computed_note": ""}


def test_shape_cell_parsing():
    assert pr._dim("1376[1374]") == (1376, 1374) and pr._dim("64") == (64, 64) and pr._dim("") is None
    with pytest.raises(pr.ReportError):
        pr._dim("1x2")


# ---------------------------------------------------------------------------- kinds, programs
def test_every_kind_is_a_table_column_and_unknown_op_code_goes_to_other(tmp_path):
    assert {k for k, _ in pr.OP_KIND.values()} <= set(pr.KINDS)
    rows = fwd(0, "marked", [ADD(), op("FooBarDeviceOperation", [X677], [X677], kernel=50)])
    rep, out = build(tmp_path, rows)
    assert rep["unknown_op_codes"] == ["FooBarDeviceOperation"]
    km = {r["op_code"]: r for r in read_out(out, "op_kind_map.csv")}
    assert km["FooBarDeviceOperation"]["op_kind"] == "other" and km["FooBarDeviceOperation"]["note"] == pr.UNKNOWN_NOTE
    assert km["BinaryNgDeviceOperation"]["rows_in_marked_forward"] == "1"
    assert set(km) >= set(pr.OP_KIND)
    t1 = {(r["stage"], r["op_kind"]): r for r in rep["table_stage_kind"]}
    assert t1[("glue", "other")]["kernel_ns"] == 50
    assert "FooBarDeviceOperation" in (out / "table_stage_kind.md").read_text()


def test_program_one_row_per_hash(tmp_path):
    body = [LIN(100), LIN(300), op("MatmulDeviceOperation", [X677, W_QKV], [T((1, 677, 3072))], kernel=50, cores=99),
            LIN(200, x=T((1, 689, 1024))), op("MatmulDeviceOperation", [X677, W_QKV], [T((1, 677, 3072))], phash="8")]
    rep, out = build(tmp_path, fwd(0, "marked", stage("frame", body[:3]) + body[3:]))
    progs = read_out(out, "programs.csv")
    assert len(progs) == 2 and rep["marked"]["programs"] == 2
    p0 = progs[0]
    assert (p0["program_hash"], p0["calls"], p0["kernel_ns_sum"], p0["kernel_ns_min"], p0["kernel_ns_max"]) == (
        "7", "4", "650", "50", "300")
    assert p0["kernel_ns_mean"] == "162.5" and (p0["core_count_min"], p0["core_count_max"]) == ("99", "110")
    assert p0["core_count_varies"] == "True" and p0["stages"] == "frame:3;glue:1" and p0["op_kind"] == "matmul_linear"
    assert p0["n_csv_input_sets"] == "2" and "1x1x689x1024(pad 1x1x704x1024) BFLOAT16 TILE" in p0["csv_input_sets"]
    assert p0["n_graph_input_sets"] == "0" and p0["src_csv_only"] == "4"      # empty graph: nothing paired
    assert progs[1]["program_hash"] == "8"
    assert [r["program_id"] for r in read_out(out, "ops_marked.csv")] == ["0", "0", "0", "0", "1"]
    assert rep["programs_with_several_csv_shape_sets"] == 1


def test_per_risc_columns_are_not_written(tmp_path):
    rep, out = build(tmp_path, fwd(0, "marked", [ADD()]))
    with open(out / "ops_marked.csv", newline="") as f:
        cols = next(csv.reader(f))
    assert not [c for c in cols if pr.RE_RISC.match(c)]
    assert len(rep["per_risc_columns_dropped"]) == 6
    for name in os.listdir(out):
        assert "BRISC" not in (out / name).read_text() or name == "report.json"


# ---------------------------------------------------------------------------- shape check
def _seg(stage_name, inst, calls):
    return {"stage": stage_name, "instance": inst, "calls": calls}


def _segments_bb_frame():
    x677, x689 = ((1, 677, 1024), "bfloat16", "TILE_LAYOUT"), ((1, 689, 1024), "bfloat16", "TILE_LAYOUT")
    w = ((1024, 3072), "bfloat16", "TILE_LAYOUT")
    o677, o689 = ((1, 677, 3072), "bfloat16", "TILE_LAYOUT"), ((1, 689, 3072), "bfloat16", "TILE_LAYOUT")
    return [_seg("backbone", 0, [gcall(0, "linear", [x677, w], [o677]), gcall(1, "add", [x677, x677], [x677])]),
            _seg("frame", 0, [gcall(2, "linear", [x689, w], [o689]), gcall(3, "add", [x689, x689], [x689])])]


def test_pairing_corrects_copied_shapes_in_ops_programs_and_tables(tmp_path):
    body = (stage("backbone", [LIN(1000), ADD(100)])
            + stage("frame", [LIN(2000), ADD(200)]))      # frame rows print the backbone's 677 rows (cached programs)
    rep, out = build(tmp_path, fwd(0, "warm", [LIN(), ADD()]) + fwd(1, "marked", body), _segments_bb_frame())
    assert rep["status_counts"] == {"confirmed": 2, "mismatch": 2, "contradicted": 0, "not_modelled": 0,
                                    "not_in_graph": 0, "unpaired": 0}
    assert rep["shape_source_counts"] == {"csv=graph": 2, "graph (csv differs)": 2, "csv only (unpaired)": 0}
    ops = {(r["stage"], r["op_kind"]): r for r in read_out(out, "ops_marked.csv")}
    lin = ops[("frame", "matmul_linear")]
    assert lin["shape_status"] == "mismatch" and lin["shape_source"] == "graph (csv differs)"
    assert lin["pair_basis"] == "launch" and lin["graph_call"] == "linear #2" and lin["hash_first"] == "backbone#0"
    assert lin["same_hash_earlier"] == "True"
    assert lin["graph_inputs"] == ("0:1x1x689x1024(pad 1x1x704x1024) BFLOAT16 TILE | "
                                   "1:1x1x1024x3072 BFLOAT16 TILE")
    assert lin["shape_note"] == "in0: csv 1x1x677x1024 BFLOAT16 TILE graph 1x1x689x1024 BFLOAT16 TILE; " \
                                "out0: csv 1x1x677x3072 BFLOAT16 TILE graph 1x1x689x3072 BFLOAT16 TILE"
    assert int(lin["macs"]) == 689 * 1024 * 3072 and int(lin["macs_csv"]) == 677 * 1024 * 3072
    assert int(lin["out_bytes"]) == 689 * 3072 * 2 and int(lin["out_bytes_padded"]) == 704 * 3072 * 2
    bb = ops[("backbone", "matmul_linear")]
    assert bb["shape_status"] == "confirmed" and bb["shape_source"] == "csv=graph" and bb["macs"] == bb["macs_csv"]
    assert ops[("frame", "elementwise")]["shape_status"] == "mismatch"
    t1 = {(r["stage"], r["op_kind"]): r for r in rep["table_stage_kind"]}
    f = t1[("frame", "matmul_linear")]
    assert (f["macs"], f["macs_csv"], f["src_graph_csv_differs"], f["n_mismatch"]) == (
        689 * 1024 * 3072, 677 * 1024 * 3072, 1, 1)
    md = (out / "table_stage_kind.md").read_text()
    assert f"| frame | matmul_linear | 1 | 0 / 1 / 0 | {689 * 1024 * 3072 / 1e9:.3f} |" in md
    assert "Rows of the marked forward by shape status" in md and "| 1 | 1 | marked | 4 |" in md
    top = {(r["op_code"], r["inputs"].split(" | ")[0]): r for r in rep["table_top"]}
    g689 = top[("MatmulDeviceOperation", "0:1x1x689x1024(pad 1x1x704x1024) BFLOAT16 TILE")]
    g677 = top[("MatmulDeviceOperation", "0:1x1x677x1024(pad 1x1x704x1024) BFLOAT16 TILE")]
    assert (g689["calls"], g689["stages"], g677["calls"], g677["stages"]) == (1, "frame:1", 1, "backbone:1")
    assert g689["csv_inputs_as_printed"].startswith("0:1x1x677x1024")
    assert g689["macs_per_call"] == 689 * 1024 * 3072 and g689["macs_csv_per_call"] == 677 * 1024 * 3072
    assert "GRAPH-CORRECTED" in (out / "table_top20.md").read_text()
    progs = {r["op_code"]: r for r in read_out(out, "programs.csv")}
    pm = progs["MatmulDeviceOperation"]
    assert (pm["calls"], pm["n_csv_input_sets"], pm["n_graph_input_sets"]) == ("2", "1", "2")
    assert "[1 calls: frame:1]" in pm["graph_input_sets"] and "[1 calls: backbone:1]" in pm["graph_input_sets"]
    assert rep["programs_with_several_graph_shape_sets"]["count"] == 2
    mm = {x["op_code"]: x for x in rep["shape_check"]["mismatches"]}
    assert mm["MatmulDeviceOperation"]["hash_first"] == {"backbone#0": 1}
    assert rep["shape_check"]["mismatch_fields"] == {"shape": 2}


def test_unpaired_statuses_contradicted_not_modelled_not_in_graph(tmp_path):
    x689 = ((1, 689, 1024), "bfloat16", "TILE_LAYOUT")
    segments = [_seg("frame", 0, [gcall(0, "add", [x689, x689], [x689])])]
    x689c = T((1, 689, 1024))
    body = (stage("backbone", [ADD(1)])
            + stage("frame", [ADD(2), ADD(3), op("HaloDeviceOperation", [x689c], [T((1, 1, 999, 7))]),
                              op("TypecastDeviceOperation", [x689c], [x689c])]))
    rep, out = build(tmp_path, fwd(0, "marked", body), segments)
    st = [(r["stage"], r["OP CODE"], r["shape_status"], r["shape_source"]) for r in read_out(out, "ops_marked.csv")]
    notes = {r["OP CODE"]: r["shape_note"] for r in read_out(out, "ops_marked.csv")}
    assert notes["HaloDeviceOperation"].startswith("unpaired row of a not_modelled OP CODE")
    assert "nothing in the graph to compare with" in notes["HaloDeviceOperation"]
    assert st == [("backbone", "BinaryNgDeviceOperation", "not_in_graph", "csv only (unpaired)"),
                  ("frame", "BinaryNgDeviceOperation", "contradicted", "csv only (unpaired)"),
                  ("frame", "BinaryNgDeviceOperation", "contradicted", "csv only (unpaired)"),
                  ("frame", "HaloDeviceOperation", "not_modelled", "csv only (unpaired)"),
                  ("frame", "TypecastDeviceOperation", "unpaired", "csv only (unpaired)")]
    sc = rep["shape_check"]
    c, = sc["contradicted"]
    assert (c["stage"], c["op_code"], c["rows"], c["hash_first"]) == ("frame", "BinaryNgDeviceOperation", 2,
                                                                      {"backbone#0": 2})
    assert c["graph_shapes_same_family_in_stage"] == "1x1x689x1024 (1)"
    p = {(x["stage"], x["family"]): x for x in sc["pairing"]}[("frame", "binary")]
    assert (p["csv_rows"], p["graph_launches"], p["unpaired_rows"]) == (2, 1, 2)
    assert p["count_differs"] == ["frame#0: csv 2, launches 1, calls 1"]
    assert rep["status_counts"]["contradicted"] == 2 and rep["status_counts"]["not_modelled"] == 1
    text = (out / "shape_check.md").read_text()
    assert "## Contradicted (2 rows)" in text and "## Not modelled (1 rows, unverifiable)" in text
    t1 = {(r["stage"], r["op_kind"]): r for r in rep["table_stage_kind"]}
    assert t1[("frame", "total")]["n_contradicted"] == 2 and t1[("frame", "total")]["src_csv_only"] == 4


def test_fill_pad_pairs_with_the_launching_call_and_calls_are_never_paired(tmp_path):
    x689, x17 = ((1, 689, 1024), "float32", "TILE_LAYOUT"), ((1, 17, 1024), "float32", "TILE_LAYOUT")
    segments = [_seg("register", 0, [gcall(0, "slice", [x689], [x17], launches=["slice", "fill_pad"]),
                                     gcall(1, "reshape", [x17], [((17, 1024), "float32", "TILE_LAYOUT")],
                                           launches=[])])]
    a, b = T((1, 689, 1024), "FLOAT32"), T((1, 17, 1024), "FLOAT32")
    body = stage("register", [op("SliceDeviceOperation", [a], [b]), op("FillPadDeviceOperation", [b], [b]),
                              op("ReshapeViewDeviceOperation", [b], [T((17, 1024), "FLOAT32")])])
    rep, out = build(tmp_path, fwd(0, "marked", body), segments)
    st = {r["OP CODE"]: r for r in read_out(out, "ops_marked.csv")}
    assert st["SliceDeviceOperation"]["shape_status"] == "confirmed"
    assert st["FillPadDeviceOperation"]["shape_status"] == "confirmed"
    assert st["FillPadDeviceOperation"]["graph_call"] == "slice #0"
    assert st["ReshapeViewDeviceOperation"]["shape_status"] == "unpaired"
    p = {(x["stage"], x["family"]): x for x in rep["shape_check"]["pairing"]}[("register", "reshape")]
    assert (p["csv_rows"], p["graph_launches"], p["graph_calls"], p["unpaired_rows"]) == (1, 0, 1, 1)


def test_conv_compares_outputs_dtype_mismatch_and_missing_graph_padded(tmp_path):
    x = ((1, 16, 677, 677), "float32", "TILE_LAYOUT")
    segments = [_seg("global", 0, [gcall(0, "softmax", [x], [x])]),
                _seg("dense", 0, [gcall(1, "conv2d", [((1, 1, 100, 32), "bfloat16", "ROW_MAJOR_LAYOUT")],
                                        [((1, 1, 100, 64), "bfloat16", "TILE_LAYOUT")]),
                                  gcall(2, "linear", [((1, 64, 32), "bfloat16", "TILE_LAYOUT"),
                                                      ((32, 96), "bfloat16", "TILE_LAYOUT")],
                                        [((1, 64, 96), "bfloat16", "TILE_LAYOUT")], padded=False)])]
    body = (stage("global", [op("SoftmaxDeviceOperation", [T((1, 16, 677, 677))], [T((1, 16, 677, 677))])])
            + stage("dense", [op("Conv2dDeviceOperation", [T((1, 1, 128, 32))], [T((1, 1, 100, 64))]),
                              op("MatmulDeviceOperation", [T((1, 64, 32)), T((32, 96))], [T((1, 64, 96))])]))
    rep, out = build(tmp_path, fwd(0, "marked", body), segments)
    st = {r["OP CODE"]: r for r in read_out(out, "ops_marked.csv")}
    assert st["Conv2dDeviceOperation"]["shape_status"] == "confirmed"        # the halo-ed input is not compared
    sm = st["SoftmaxDeviceOperation"]
    assert sm["shape_status"] == "mismatch" and sm["shape_note"].startswith(
        "in0: csv 1x16x677x677 BFLOAT16 TILE graph 1x16x677x677 FLOAT32 TILE")
    assert rep["shape_check"]["mismatch_fields"] == {"dtype": 1}
    mm = st["MatmulDeviceOperation"]
    assert mm["shape_status"] == "confirmed" and int(mm["macs"]) == 64 * 32 * 96 and mm["macs_padded"] == ""
    assert "padded shape missing" in mm["computed_note"] and "(pad ?)" in mm["graph_inputs"]


def test_graph_shapes_normalise_to_csv_4d():
    assert pr._norm4([677, 1024]) == (1, 1, 677, 1024) and pr._norm4([2, 3, 4, 5, 6]) == (3, 4, 5, 6)
    assert pr._norm_layout("TILE_LAYOUT") == "TILE" and pr._norm_dtype("bfloat16") == "BFLOAT16"


# ---------------------------------------------------------------------------- outputs
def test_tables_and_report_numbers(tmp_path):
    body = (stage("backbone", [LIN(3_000_000), ADD(1_000_000)])
            + [op("ReshapeViewDeviceOperation", [X677], [T((1, 1, 677, 1024))], kernel=500_000)]
            + stage("dense", [op("Conv2dDeviceOperation", [X677], [X677], kernel=500_000)]))
    rep, out = build(tmp_path, fwd(0, "warm", [ADD()]) + fwd(1, "marked", body), top=2)
    assert rep["marked"]["kernel_ms_sum"] == 5.0
    assert [r["op_code"] for r in rep["table_top"]] == ["MatmulDeviceOperation", "BinaryNgDeviceOperation"]
    top0 = rep["table_top"][0]
    assert top0["share_of_forward"] == 0.6 and top0["macs_per_call"] == 677 * 1024 * 3072
    t1 = {(r["stage"], r["op_kind"]): r for r in rep["table_stage_kind"]}
    assert t1[("glue", "data_movement")]["bytes_moved"] == 677 * 1024 * 2
    assert t1[("total", "total")]["bytes_moved"] == 677 * 1024 * 2 and t1[("total", "conv")]["kernel_ms"] == 0.5
    md = (out / "table_stage_kind.md").read_text()
    assert "| backbone | 3.000 (1) |  |  | 1.000 (1) |" in md and "계산값" in md and "multiply-adds" in md
    assert "| share % | 60.0 |" in md
    t2 = (out / "table_top20.md").read_text()
    assert "Table 2 - top 2 groups" in t2 and "| 1 | matmul_linear | MatmulDeviceOperation |" in t2
    assert {p.name for p in out.iterdir()} == {
        "ops_marked.csv", "programs.csv", "op_kind_map.csv", "table_stage_kind.md", "table_stage_kind.csv",
        "table_top20.md", "table_top20.csv", "shape_check.md", "shape_check.json", "report.json"}
    home = os.path.expanduser("~")
    for p in out.iterdir():
        assert home not in p.read_text(), p.name
    with open(out / "table_stage_kind.csv", newline="") as f:
        assert len(list(csv.DictReader(f))) == len(rep["table_stage_kind"])


def test_status_definitions_share_row_computed_marks_and_notes(tmp_path):
    rep, out = build(tmp_path, fwd(0, "marked", stage("backbone", [LIN(3_000_000), ADD(1_000_000)])))
    defs = pr.status_definitions()
    assert [d.split("`")[1] for d in defs] == list(pr.STATUSES)
    nm = defs[3]
    assert "UNPAIRED" in nm and "Halo" in nm and "UntilizeCodegen" in nm and "never emits" not in nm
    for name in ("table_stage_kind.md", "table_top20.md", "shape_check.md"):
        text = (out / name).read_text()
        assert all(f"- {d}" in text for d in defs), name
    md = (out / "table_stage_kind.md").read_text().splitlines()
    head = next(x for x in md if x.startswith("| stage | matmul_linear"))
    share = next(x for x in md if x.startswith("| share % |"))
    assert head.count("|") == share.count("|")
    for name in ("table_stage_kind.csv", "table_top20.csv"):
        with open(out / name, newline="") as f:
            cols = next(csv.reader(f))
        marked = [c for c in cols if c.endswith(" (계산값)")]
        assert "macs (계산값)" in marked and "bytes_moved_padded_csv (계산값)" in marked, name
        assert all(re.sub(r"(_csv)?(_per_call)?$", "", c[:-len(" (계산값)")]) in pr.COMPUTED_COLS for c in marked)
        assert not [c for c in cols if c.startswith(("macs", "bias_adds", "in_bytes", "out_bytes", "bytes_moved"))
                    and c not in marked]
    for md_name in ("table_stage_kind.md", "table_top20.md"):
        hdrs = [x for x in (out / md_name).read_text().splitlines() if "GMAC" in x and x.startswith("| ")]
        for h in hdrs:
            cells = [c.strip() for c in h.strip("|").split("|")]
            assert all(c.endswith("(계산값)") for c in cells if any(k in c for k in ("GMAC", "MB", "bias adds"))), h
    with open(out / "ops_marked.csv", newline="") as f:
        assert "macs" in next(csv.reader(f))                     # raw data columns keep their plain names
    assert "four times" in rep["table_stage_kind_notes"]


def test_disp_never_returns_an_absolute_home_path(tmp_path):
    assert pr._disp(os.path.join(pr.R, "port", "x.csv")) == os.path.join("port", "x.csv")
    assert pr._disp(os.path.expanduser("~/a/b.csv")) == "~/a/b.csv"
    assert pr._disp("/opt/x/y.csv") == "y.csv"


def test_graph_and_run_json_S_must_agree(tmp_path):
    import argparse
    args = argparse.Namespace(csv=write_csv(tmp_path / "o.csv", fwd(0, "marked", [ADD()])),
                              run_json=run_json(tmp_path / "r.json", 4), graph=graph_json(tmp_path / "g.json", [], 1),
                              out=str(tmp_path / "out"), top=20)
    with pytest.raises(pr.ReportError, match="S=4 but graph JSON S=1"):
        pr.build(args)
    assert not os.path.exists(tmp_path / "out")
    assert pr.main(["build", "--csv", args.csv, "--run-json", args.run_json, "--graph", args.graph,
                    "--out", args.out]) == 2


# ---------------------------------------------------------------------------- graph recorder (shape fake)
def test_recorder_records_python_calls_and_stage_marks():
    import fake_ttnn as fake

    fake.Stats.reset()
    rec = pr._Recorder(fake)
    tt = pr._NS(fake, rec)
    assert tt.TILE_LAYOUT is fake.TILE_LAYOUT and tt.bfloat16 is fake.bfloat16 and tt.MathFidelity is fake.MathFidelity
    x = fake._new((1, 677, 1024), fake.bfloat16)
    w = fake._new((1024, 3072), fake.bfloat16)
    tt.add(x, x)                                     # recorder off: passes through, not recorded
    rec.start()
    y = tt.linear(x, w, dtype=fake.float32)
    rec.begin("frame")
    with pytest.raises(RuntimeError, match="nested"):
        rec.begin("global")
    z = tt.reshape(y, (1, 1, 677, 3072))             # view: no launch
    q, k, v = tt.experimental.nlp_create_qkv_heads(z, num_heads=16, transpose_k_heads=False)
    tt.deallocate(q)                                 # bookkeeping: not recorded
    rec.end("frame")
    tt.concat([v, v], dim=2)
    rec.stop()
    segs = [(s["stage"], s["instance"], [c["op"] for c in s["calls"]]) for s in rec.segments]
    assert segs == [("glue", 0, ["linear"]), ("frame", 0, ["reshape", "experimental.nlp_create_qkv_heads"]),
                    ("glue", 1, ["concat"])]
    lin = rec.segments[0]["calls"][0]
    assert lin["launches"] == ["linear"] and lin["params"] == {"dtype": "float32"}
    assert [(t["arg"], t["shape"], t["padded"], t["dtype"], t["layout"]) for t in lin["inputs"]] == [
        ("0", [1, 677, 1024], [1, 704, 1024], "bfloat16", "TILE_LAYOUT"),
        ("1", [1024, 3072], [1024, 3072], "bfloat16", "TILE_LAYOUT")]
    assert lin["outputs"][0]["shape"] == [1, 677, 3072] and lin["outputs"][0]["dtype"] == "float32"
    assert rec.segments[1]["calls"][0]["launches"] == []
    assert [t["shape"] for t in rec.segments[1]["calls"][1]["outputs"]] == [[1, 16, 677, 64]] * 3
    assert [t["arg"] for t in rec.segments[2]["calls"][0]["inputs"]] == ["0[0]", "0[1]"]


# ---------------------------------------------------------------------------- smoke: real reference CSVs
def _augment(src, dst, n_ops, n_fwd=3):
    """Copy of the reference CSV with P5 signposts: forwards warm / plain / marked of ``n_ops`` rows each; inside the
    marked one a few stage pairs at fixed offsets (format proof only; not tt-vggt's real stage boundaries)."""
    kinds = ("warm", "plain", "marked")
    pairs = [("backbone", 0, 40), ("backbone", 40, 80), ("frame", 100, 400), ("global", 400, 900),
             ("dense", n_ops - 600, n_ops - 10)]
    with open(src, newline="") as f:
        rd = csv.reader(f)
        header = next(rd)
        rows = list(rd)
    assert len(rows) == n_fwd * n_ops
    sp_row = lambda h: [h if c == "OP CODE" else ("signpost" if c == "OP TYPE" else "") for c in header]  # noqa: E731
    out = []
    for i in range(n_fwd):
        out.append(sp_row(f"P5_FWD_BEGIN_{i}_{kinds[i]}"))
        for k, r in enumerate(rows[i * n_ops:(i + 1) * n_ops]):
            if kinds[i] == "marked":
                out += [sp_row(f"P5_STAGE_END_{s}") for s, b, e in pairs if e == k]
                out += [sp_row(f"P5_STAGE_BEGIN_{s}") for s, b, e in pairs if b == k]
            out.append(r)
        out.append(sp_row(f"P5_FWD_END_{i}_{kinds[i]}"))
    with open(dst, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(out)
    return str(dst)


@pytest.mark.parametrize("S, n_ops, kernel_ms", [(1, 2961, 392.8), (4, 6243, 2695.9)])
def test_smoke_build_on_reference_csv(tmp_path, S, n_ops, kernel_ms):
    src = os.path.join(REF_DIR, f"default_S{S}_ops_perf.csv")
    if not os.path.isfile(src):
        pytest.skip("tt-vggt reference CSV absent")
    import argparse
    args = argparse.Namespace(csv=_augment(src, tmp_path / f"ref_S{S}_signposts.csv", n_ops),
                              run_json=run_json(tmp_path / "run.json", S), graph=graph_json(tmp_path / "g.json", [], S),
                              out=str(tmp_path / "out"), top=20)
    rep = pr.build(args)
    assert [(f["kind"], f["ops"]) for f in rep["forwards"]] == [("warm", n_ops), ("plain", n_ops), ("marked", n_ops)]
    assert round(rep["marked"]["kernel_ms_sum"], 1) == kernel_ms
    assert rep["marked"]["fw_ms_sum"] > rep["marked"]["kernel_ms_sum"]
    assert rep["marked"]["rows_without_kernel_duration"] == 0
    assert rep["signposts"]["total"] == 6 + 10 and rep["marked"]["stage_pairs"] == {
        "backbone": 2, "frame": 1, "global": 1, "dense": 1}
    assert rep["unknown_op_codes"] == []
    assert len(rep["table_top"]) == 20
    mm = [r for r in rep["table_stage_kind"] if r["op_kind"] == "matmul_linear" and r["stage"] == "total"][0]
    assert mm["macs"] > 0 and mm["in_bytes"] > 0
