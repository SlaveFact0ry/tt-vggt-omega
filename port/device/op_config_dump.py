#!/usr/bin/env python3
"""OPT-0 item 1: configuration dump of the transformer-block linear programs (fc2, fc1, qkv, proj) of one P-5 op
report folder.  Host only, standard library only, reads files and prints Markdown to stdout (writes nothing).

Usage, from the repository root:

    python3 port/device/op_config_dump.py REPORT_DIR [--compare ID ID]

    REPORT_DIR   a folder written by ``port/device/profile_report.py build`` (port/profile/t4/report_S4, ...)
    --compare    two ``program_id`` values of that folder: one more table, every field one row, ``≠`` where the
                 two values differ

Rows counted: every row of REPORT_DIR/ops_marked.csv, i.e. the op rows of the marked forward profile_report.py
selected (the last ``P5_FWD_BEGIN_<i>_marked`` .. ``END`` signpost pair of the Tracy ops CSV, report.json
``selected_forward``): the rows P-5 used for its per-call means.  profile_report.py drops the per-RISC columns
(``DEVICE {BRISC,NCRISC,TRISC0,TRISC1,TRISC2,ERISC} KERNEL DURATION [ns]``) from ops_marked.csv; they are read from
the raw Tracy ops CSV named in report.json ``inputs.csv`` (sha256 checked), data row ``csv_row`` (the join is
checked on OP CODE, GLOBAL CALL COUNT, PROGRAM HASH and DEVICE KERNEL DURATION).

Role rule (ROLES below; logical 4D shapes as the CSV prints them): OP CODE MatmulDeviceOperation or
MinimalMatmulDeviceOperation, input 1 (the weight) = 1x1xKxN, input 2 (the bias) = 1x1x1xN or absent as listed, and
output 0 dtype as listed.  The stage is NOT part of the rule; the output shows where the matches are, whether each
stage instance reads qkv, proj, fc1, fc2 repeating in CSV row order, and the unmatched matmul rows whose weight has
a 1024, 3072 or 4096 dim.

ATTRIBUTES are split into ``'key': 'value'`` pairs and each ``Name(k=v;...)`` value into its fields (``;`` inside
brackets does not split); the script stops if the pairs do not rebuild the text exactly.  Times: min / median /
max over the rows with a value (``statistics.median``).  Data only: no interpretation, no suggested values.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import statistics
import sys
from collections import Counter, OrderedDict

R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
MATMUL_CODES = ("MatmulDeviceOperation", "MinimalMatmulDeviceOperation")
# role: (input 1 logical, input 2 logical or None = no bias input, output 0 dtype)
ROLES = OrderedDict([
    ("fc2", ((1, 1, 4096, 1024), (1, 1, 1, 1024), "FLOAT32")),
    ("fc1", ((1, 1, 1024, 4096), (1, 1, 1, 4096), "BFLOAT16")),
    ("qkv", ((1, 1, 1024, 3072), None, "BFLOAT16")),
    ("proj", ((1, 1, 1024, 1024), (1, 1, 1, 1024), "FLOAT32")),
])
BLOCK_ORDER = ("qkv", "proj", "fc1", "fc2")
RE_IO = re.compile(r"^(INPUT|OUTPUT)_(\d+)_W_PAD\[LOGICAL\]$")
RE_DIM = re.compile(r"^(\d+)\[(\d+)\]$")
RE_TIME = re.compile(r"\[ns\]$|\(%\)$")              # summarised: durations and percentages
RE_STAMP = re.compile(r"\bTS$|CYCLE$")               # absolute host time stamps / device cycles: listed only
COMPUTED = ("macs", "macs_padded", "bias_adds", "in_bytes", "in_bytes_padded", "out_bytes", "out_bytes_padded")
JOIN = ("OP CODE", "GLOBAL CALL COUNT", "PROGRAM HASH", "DEVICE KERNEL DURATION [ns]")
KERNEL = "DEVICE KERNEL DURATION [ns]"


def disp(path):
    p = os.path.abspath(path)
    return os.path.relpath(p, R) if p.startswith(R + os.sep) else os.path.basename(p)


def read_csv(path):
    with open(path, newline="") as f:
        rd = csv.reader(f)
        header = next(rd)
        return header, [dict(zip(header, r)) for r in rd]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ------------------------------------------------------------------------------------------ parsing
def split_top(text, sep=";"):
    """Split at ``sep`` outside (), [] and {}."""
    parts, depth, cur = [], 0, ""
    for ch in text:
        depth += ch in "([{"
        depth -= ch in ")]}"
        if ch == sep and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    return parts + [cur]


def parse_attributes(text):
    """``{'k': 'v'; ...}`` -> [(field, value)], with ``Name(a=1;b=2)`` values expanded to ``k`` = Name, ``k.a``,
    ``k.b``.  Raises ValueError unless the pairs rebuild ``text`` exactly."""
    pairs = re.findall(r"'([^']*)': '([^']*)'", text)
    if "{" + "; ".join(f"'{k}': '{v}'" for k, v in pairs) + "}" != text:
        raise ValueError("ATTRIBUTES do not rebuild from their 'key': 'value' pairs: " + text[:200])
    out = []
    for k, v in pairs:
        m = re.match(r"^(\w+)\((.*)\)$", v, re.S)
        if not m:
            out.append((k, v))
            continue
        out.append((k, m.group(1) + " (kind)"))
        for i, part in enumerate(split_top(m.group(2))):
            name, eq, val = part.partition("=")
            out.append((f"{k}.{name}", val) if eq else (f"{k}.#{i}", part))
    return out


def tensors(row, header):
    """[(name, logical, padded, layout, dtype, memory)] for every INPUT_n / OUTPUT_n slot with a shape."""
    out = []
    for c in header:
        m = RE_IO.match(c)
        if not m or not row.get(c):
            continue
        io, n = m.group(1), m.group(2)
        dims = [RE_DIM.match(row[f"{io}_{n}_{d}_PAD[LOGICAL]"]) for d in "WZYX"]
        logical = tuple(int(d.group(2)) for d in dims)
        padded = tuple(int(d.group(1)) for d in dims)
        out.append((("in" if io == "INPUT" else "out") + n, logical, padded, row[f"{io}_{n}_LAYOUT"],
                    row[f"{io}_{n}_DATATYPE"], row[f"{io}_{n}_MEMORY"]))
    return out


def role_of(row, header):
    if row["OP CODE"] not in MATMUL_CODES:
        return None
    t = {x[0]: x for x in tensors(row, header)}
    for role, (w, b, dtype) in ROLES.items():
        if ("in1" in t and t["in1"][1] == w and (t["in2"][1] if "in2" in t else None) == b
                and "out0" in t and t["out0"][4] == dtype):
            return role
    return None


# ------------------------------------------------------------------------------------------ formatting
def num(cell):
    try:
        return float(cell)
    except (TypeError, ValueError):
        return None


def fmt(v):
    return str(int(v)) if float(v).is_integer() else f"{v:.3f}".rstrip("0").rstrip(".")


def shp(t):
    return "x".join(str(d) for d in t)


def md(header, rows):
    esc = lambda x: str(x).replace("|", "\\|")  # noqa: E731
    return "\n".join(["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
                     + ["| " + " | ".join(esc(x) for x in r) + " |" for r in rows])


def counts(values):
    return ", ".join(f"{k}:{n}" for k, n in Counter(values).items())


def stats(rows, col):
    vs = [v for v in (num(r.get(col)) for r in rows) if v is not None]
    if not vs:
        return None
    return min(vs), statistics.median(vs), max(vs), len(vs)


def stat_txt(s):
    return "-" if s is None else f"{fmt(s[0])} / {fmt(s[1])} / {fmt(s[2])} ({s[3]})"


# ------------------------------------------------------------------------------------------ tables
class Folder:
    def __init__(self, path):
        self.path = path
        self.rep = json.load(open(os.path.join(path, "report.json")))
        self.header, self.rows = read_csv(os.path.join(path, "ops_marked.csv"))
        raw = os.path.join(R, self.rep["inputs"]["csv"]["path"])
        self.raw_sha = sha256(raw)
        if self.raw_sha != self.rep["inputs"]["csv"]["sha256"]:
            raise SystemExit(f"{disp(raw)}: sha256 differs from report.json inputs.csv.sha256")
        self.raw_path = raw
        self.raw_header, raw_rows = read_csv(raw)
        self.risc = [c for c in self.raw_header if c not in self.header]
        for r in self.rows:
            rr = raw_rows[int(r["csv_row"])]
            if any(rr[c] != r[c] for c in JOIN):
                raise SystemExit(f"csv_row {r['csv_row']}: raw row differs from ops_marked.csv in {JOIN}")
            r.update({c: rr[c] for c in self.risc})
            r["role"] = role_of(r, self.header)
        self.by_pid = OrderedDict()
        for r in self.rows:
            self.by_pid.setdefault(r["program_id"], []).append(r)

    def programs(self, role):
        return [pid for pid, rs in self.by_pid.items() if any(r["role"] == role for r in rs)]

    def fields(self, pid):
        """OrderedDict field -> value of one program (values that vary between its rows say so)."""
        rs = self.by_pid[pid]
        f = OrderedDict()

        def one(col):
            vals = Counter(r.get(col, "") for r in rs)
            return next(iter(vals)) if len(vals) == 1 else f"(varies: {len(vals)} values)"
        f["program_id"] = pid
        f["PROGRAM HASH"] = one("PROGRAM HASH")
        f["stage (rows)"] = counts(r["stage"] for r in rs)
        f["calls (rows)"] = str(len(rs))
        f["shape_status (rows)"] = counts(r["shape_status"] for r in rs)
        f["graph_call op (rows)"] = counts(r["graph_call"].split(" #")[0] for r in rs)
        attrs = Counter(r["ATTRIBUTES"] for r in rs)
        f["ATTRIBUTES distinct texts"] = str(len(attrs))
        for k, v in parse_attributes(rs[0]["ATTRIBUTES"]):
            f["ATTR " + k] = v
        tsets = Counter(tuple(tensors(r, self.header)) for r in rs)
        f["tensor sets distinct"] = str(len(tsets))
        for name, lg, pd, lay, dt, mem in tensors(rs[0], self.header):
            f[f"{name} logical"], f[f"{name} padded"] = shp(lg), shp(pd)
            f[f"{name} layout"], f[f"{name} dtype"], f[f"{name} memory"] = lay, dt, mem
        for c in self.header[self.header.index("OP CODE"):]:
            if c == "ATTRIBUTES" or c.startswith(("INPUT_", "OUTPUT_")) or RE_TIME.search(c) or RE_STAMP.search(c):
                continue
            f[c] = one(c)
        for c in COMPUTED:
            f[f"computed: {c}"] = one(c)
        return f

    def field_table(self, pids, timing=True):
        fs = [self.fields(p) for p in pids]
        keys = []
        for f in fs:                        # union of the field names; a new name goes after its predecessor
            prev = None
            for k in f:
                if k not in keys:
                    keys.insert(keys.index(prev) + 1 if prev is not None else 0, k)
                prev = k
        rows, empty, varying = [], [], []
        for k in keys:
            vals = [f.get(k, "(absent)") for f in fs]
            if all(v == "" for v in vals):
                empty.append(k)
                continue
            if all(v.startswith("(varies") for v in vals):
                varying.append(k)
                continue
            rows.append([k, *vals, "≠" if len(set(vals)) > 1 else ""])
        if timing:
            cols = [c for c in self.raw_header if RE_TIME.search(c)]
            for c in cols:
                ss = [stats(self.by_pid[p], c) for p in pids]
                if all(s is None for s in ss):
                    continue
                same = len({s[:3] if s else None for s in ss}) == 1          # the row counts are not compared
                rows.append([c + " min / median / max (rows)", *[stat_txt(s) for s in ss], "" if same else "≠"])
        out = [md(["field", *[f"program {p}" for p in pids], "differs"], rows)]
        if empty:
            out.append("\nEmpty in every row: " + ", ".join(f"`{k}`" for k in empty) + ".")
        if varying:
            out.append("\nNot constant within any of these programs (not shown): "
                       + ", ".join(f"`{k}`" for k in varying) + ".")
        return "\n".join(out)

    def timing_table(self, pids):
        cols = [c for c in self.raw_header if RE_TIME.search(c)]
        rows, empty = [], []
        for c in cols:
            ss = [stats(self.by_pid[p], c) for p in pids]
            if all(s is None for s in ss):
                empty.append(c)
            else:
                rows.append([c, *[stat_txt(s) for s in ss]])
        return (md(["column: min / median / max (rows with a value)", *[f"program {p}" for p in pids]], rows)
                + "\n\nEmpty in every row of these programs: " + ", ".join(f"`{c}`" for c in empty) + ".")


def report(fo, compare):
    rep, P = fo.rep, []
    role_rows = [r for r in fo.rows if r["role"]]
    P += [f"# op_config_dump: `{disp(fo.path)}` (S = {rep['S']})", "",
          f"- Rows: `{disp(fo.path)}/ops_marked.csv`, {len(fo.rows)} op rows = forward "
          f"`{rep['selected_forward']['header']}` (report.json `selected_forward.rule`: "
          f"{rep['selected_forward']['rule']}).",
          f"- Raw CSV: `{disp(fo.raw_path)}`, sha256 `{fo.raw_sha[:16]}` = report.json `inputs.csv.sha256`, "
          f"{len(fo.raw_header)} columns; ops_marked.csv has {len(fo.header)}. Joined on `csv_row`: "
          f"{', '.join(JOIN)} equal in all {len(fo.rows)} rows.",
          f"- Raw-CSV columns not in ops_marked.csv (taken from the raw CSV): "
          + ", ".join(f"`{c}`" for c in fo.risc) + ".", ""]
    # timing-related header names
    names = [c for c in fo.raw_header if RE_TIME.search(c) or RE_STAMP.search(c)]
    P += ["## Timing-related columns of the raw CSV", "",
          "Columns whose name ends in `[ns]` or `(%)` (summarised below) or `TS` / `CYCLE` (absolute stamps, listed "
          "only). Rows with a value: among the rows matched by a role.", "",
          md(["raw column # (0-based)", "column", "in ops_marked.csv", "rows with a value"],
             [[fo.raw_header.index(c), f"`{c}`", "yes" if c in fo.header else "no",
               f"{sum(bool(r.get(c)) for r in role_rows)} / {len(role_rows)}"] for c in names]), ""]
    # rule and checks
    P += ["## Role rule and checks", "",
          md(["role", "OP CODE", "input 1 (logical)", "input 2 (logical)", "output 0 dtype"],
             [[k, " or ".join(MATMUL_CODES), shp(w), shp(b) if b else "absent", d] for k, (w, b, d) in ROLES.items()]),
          "", md(["role", "matched rows by stage"],
                 [[k, counts(r["stage"] for r in role_rows if r["role"] == k) or "-"] for k in ROLES]), ""]
    inst = OrderedDict()
    for r in role_rows:
        inst.setdefault((r["stage"], r["stage_instance"]), []).append(r["role"])
    ok = Counter()
    for (st, _), seq in inst.items():
        n = len(seq) // 4
        ok[(st, len(seq) % 4 == 0 and seq == list(BLOCK_ORDER) * n)] += 1
    P += ["Block order (matched rows of one stage instance, CSV row order, read as qkv, proj, fc1, fc2 repeating):",
          "", md(["stage", "stage instances", "instances in that order", "matched rows"],
                 [[st, ok[(st, True)] + ok[(st, False)], ok[(st, True)],
                   sum(len(s) for (s2, _), s in inst.items() if s2 == st)]
                  for st in OrderedDict.fromkeys(k[0] for k in inst)]), ""]
    miss = OrderedDict()
    for r in fo.rows:
        if r["OP CODE"] in MATMUL_CODES and not r["role"]:
            t = {x[0]: x for x in tensors(r, fo.header)}
            if "in1" in t and set(t["in1"][1][2:]) & {1024, 3072, 4096}:
                key = (r["program_id"], r["stage"], shp(t["in0"][1]), shp(t["in1"][1]),
                       shp(t["in2"][1]) if "in2" in t else "absent", t["out0"][4])
                miss[key] = miss.get(key, 0) + 1
    P += ["Matmul rows matched by no role whose input 1 has a 1024, 3072 or 4096 dim (last two dims):", "",
          md(["program_id", "stage", "input 0", "input 1", "input 2", "output 0 dtype", "rows"],
             [[*k, n] for k, n in miss.items()]) if miss else "none", ""]
    # summary
    srows = []
    for role in ROLES:
        for pid in fo.programs(role):
            rs = fo.by_pid[pid]
            stages = list(OrderedDict.fromkeys(r["stage"] for r in rs))
            for st in stages + (["(all)"] if len(stages) > 1 else []):
                sub = [r for r in rs if st in ("(all)", r["stage"])]
                s = stats(sub, KERNEL)
                ks = [num(r[KERNEL]) for r in sub]
                srows.append([role, pid, rs[0]["PROGRAM HASH"], st, len(sub), counts(r["CORE COUNT"] for r in sub),
                              shp(tensors(sub[0], fo.header)[0][1]), fmt(s[0]), fmt(s[1]), fmt(s[2]),
                              fmt(sum(ks) / len(ks))])
    P += ["## Programs", "", "Kernel = `DEVICE KERNEL DURATION [ns]`.", "",
          md(["role", "program_id", "PROGRAM HASH", "stage", "calls", "CORE COUNT (rows)", "input 0 logical",
              "kernel min ns", "kernel median ns", "kernel max ns", "kernel mean ns"], srows), ""]
    for role in ROLES:
        pids = fo.programs(role)
        P += [f"## {role}", "", f"### {role}: fields", "",
              "`ATTR k` = an ATTRIBUTES key, `ATTR k.f` = field f of its `Name(...)` value; `inN` / `outN` = tensor "
              "slot N of the CSV; `computed:` = profile_report.py's computed columns (계산값); `differs` = `≠` "
              "when the programs' values are not all equal.", "",
              fo.field_table(pids, timing=False), "", f"### {role}: timing columns", "", fo.timing_table(pids), "",
              f"### {role}: ATTRIBUTES as printed", ""]
        for pid in pids:
            for text, n in Counter(r["ATTRIBUTES"] for r in fo.by_pid[pid]).items():
                P += [f"program {pid} ({n} rows):", "", "```text", text, "```", ""]
    if compare:
        for pid in compare:
            if pid not in fo.by_pid:
                raise SystemExit(f"--compare: program_id {pid} not in {disp(fo.path)}/ops_marked.csv")
        P += [f"## Side by side: program {compare[0]} and program {compare[1]}", "",
              "Every field one row (fields as above, then the timing columns as min / median / max (rows)); "
              "`≠` = the two values differ (timing rows: min, median or max; the row counts are not compared).", "",
              fo.field_table(list(compare)), ""]
    return "\n".join(P)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("report_dir")
    ap.add_argument("--compare", nargs=2, metavar="ID")
    a = ap.parse_args(argv)
    csv.field_size_limit(sys.maxsize)
    print(report(Folder(a.report_dir), a.compare))
    return 0


if __name__ == "__main__":
    sys.exit(main())
