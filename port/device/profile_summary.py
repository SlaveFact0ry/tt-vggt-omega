#!/usr/bin/env python3
"""P-5: markdown tables of port/results/P-5.md from the raw JSON files (python3 standard library only).

Every table of the sections written from JSON is printed by one sub-command, so the tables can be made again
when a run is repeated.  No path is built in: every input file is given on the command line.  Run from the
repository root (``files`` asks git whether a file is tracked).

    python3 port/device/profile_summary.py files PATH...
    python3 port/device/profile_summary.py session LABEL=JSON,EVENTS_LOG,RUN_NAME ...
    python3 port/device/profile_summary.py baseline LABEL=JSON ...            [--kind synthetic]
    python3 port/device/profile_summary.py stages LABEL=JSON                  [--kind synthetic]
    python3 port/device/profile_summary.py hostparts LABEL=JSON ...           [--kind synthetic]
    python3 port/device/profile_summary.py devstages LABEL=JSON ...           [--kind synthetic]
    python3 port/device/profile_summary.py spread LABEL=JSON ...              [--kind synthetic]
    python3 port/device/profile_summary.py instrall LABEL=JSON ...            [--kind synthetic]
    python3 port/device/profile_summary.py pcc LABEL=JSON ...                 [--kind KIND] [--ref LABEL=JSON]
    python3 port/device/profile_summary.py profiler --on LABEL=PROFILE_JSON ... --off LABEL=JSON ... [--kind synthetic]
    python3 port/device/profile_summary.py opcsv LABEL=OPS_PERF_CSV ...      [--forwards 4]
    python3 port/device/profile_summary.py sdpa LABEL=JSON REF_LABEL=JSON ... [--pcc-ref e5]
    python3 port/device/profile_summary.py mdtables MD_FILE [--idx 1,2]
    python3 port/device/profile_summary.py progtop PROGRAMS_CSV [--n 20]
    python3 port/device/profile_summary.py reportsum LABEL=REPORT_JSON ...
    python3 port/device/profile_summary.py consist REPORT_JSON --instr LABEL=JSON --on PROFILE_JSON [--off LABEL=JSON ...]
    python3 port/device/profile_summary.py gpu GPU_JSON
    python3 port/device/profile_summary.py gpuseq GPU_JSON
    python3 port/device/profile_summary.py ratio LABEL=JSON GPU_JSON          [--kind synthetic] [--compact]

Board JSON: schema ``p4-e2e/1`` of port/device/e2e_driver.py (``eager[*]``, ``cases[*]``).  GPU JSON: the output
of models/demos/vggt_omega/reference/bench_3090_stages.py (``meta``, ``results[mode][S]``).  Numbers are printed
with Python's format (2 decimals for ms, 4 for ratios); every sum, difference and ratio is computed here.
"""

import argparse
import hashlib
import json
import os
import re
import statistics
import subprocess
import sys
from collections import defaultdict

MINUS = "−"

# the user's 11 stages (port/LOG.md 2026-12-08 23:01) -> (source, fields); "dec" = cases[*].decomp_min (trace
# replay), "ins" = eager[*].breakdown_ms (instrumented eager run with the smallest total)
STAGES = [
    ("호스트 전처리", "dec", ("host_embed_ms", "host_input_ms")),
    ("업로드", "dec", ("upload_ms",)),
    ("백본 24블록", "ins", ("backbone",)),
    ("토큰 조립", "ins", ("assemble",)),
    ("프레임 블록 24개", "ins", ("frame",)),
    ("전역 블록 19개", "ins", ("global",)),
    ("레지스터 단계 5개", "ins", ("register",)),
    ("카메라 헤드", "ins", ("camera",)),
    ("조밀 헤드", "ins", ("dense",)),
    ("읽어오기", "dec", ("read_ms",)),
    ("호스트 후처리", "dec", ("finish_ms",)),
]
OUTSIDE = [("(11단계 밖) 백본 끝 LayerNorm", "ins", ("final_ln",)),
           ("(11단계 밖) 감싸지 않은 나머지", "ins", ("glue",))]
DEVICE_KEYS = ("backbone", "final_ln", "assemble", "frame", "global", "register", "camera", "dense", "glue")
DECOMP_KEYS = ("host_embed_ms", "host_input_ms", "upload_ms", "execute_dispatch_ms", "execute_ms", "read_ms",
               "finish_ms", "sum_ms")
# 3090 category -> board value: (source, fields); "patch_embed" is compared with the host-side host_embed
GPU_TO_BOARD = [
    ("patch_embed", "dec", ("host_embed_ms",)),
    ("backbone", "ins", ("backbone",)),
    ("final_ln", "ins", ("final_ln",)),
    ("frame", "ins", ("frame",)),
    ("global", "ins", ("global",)),
    ("register", "ins", ("register",)),
    ("camera", "ins", ("camera",)),
    ("dense", "ins", ("dense",)),
]
CORR_KO = {"exactly": "같음", "approximately": "근사", "not at all": "다름"}


# ---------------------------------------------------------------------------- helpers

def f2(v):
    return "" if v is None else f"{v:.2f}".replace("-", MINUS)


def f4(v):
    return "" if v is None else f"{v:.4f}".replace("-", MINUS)


def sgn2(v):
    s = f"{v:+.2f}"
    return s.replace("-", MINUS)


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def labelled(specs):
    out = []
    for s in specs:
        if "=" not in s:
            raise SystemExit(f"expected LABEL=PATH, got {s!r}")
        label, path = s.split("=", 1)
        out.append((label, path))
    return out


def table(head, rows):
    lines = ["| " + " | ".join(head) + " |", "| " + " | ".join("---" for _ in head) + " |"]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    print("\n".join(lines))


def by_s(doc, part, kind):
    return {int(r["S"]): r for r in doc[part] if r.get("kind") == kind}


def stage_value(eager, case, src, fields):
    if src == "ins":
        return sum(eager["breakdown_ms"][k] for k in fields)
    return sum(case["decomp_min"][k] for k in fields)


def instr_min(eager):
    return min(eager["breakdown_ms"]["instr_total_all"])


# ---------------------------------------------------------------------------- sub-commands

def cmd_files(a):
    rows = []
    for p in a.paths:
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        tracked = subprocess.run(["git", "ls-files", "--error-unmatch", p], capture_output=True).returncode == 0
        ignored = subprocess.run(["git", "check-ignore", "-q", p], capture_output=True).returncode == 0
        state = "커밋됨" if tracked else ("커밋하지 않음(git-ignored)" if ignored else "커밋하지 않음")
        size = os.path.getsize(p)
        rows.append([f"`{p}`", f"`{h.hexdigest()[:16]}`", f"{size:,}", state])
    table(["파일", "sha256 앞 16자", "바이트", "상태"], rows)


EV = re.compile(r"^(\S+ \S+) \[([^\]]+)\] (.*)$")


def parse_events(path, name):
    ev = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = EV.match(line.rstrip("\n"))
            if not m or m.group(2) != name:
                continue
            t, msg = m.group(1)[11:], m.group(3)
            if msg.startswith("lock taken"):
                ev["lock"] = t
            elif msg.startswith("tt-smi -s ok"):
                kv = dict(re.findall(r"(\w+)= ?([^ ]+)", msg))
                ev["temp"], ev["power"], ev["aiclk"] = kv.get("asic_temperature"), kv.get("power"), kv.get("aiclk")
                ev["board"], ev["dram"], ev["fw"] = kv.get("board_type"), kv.get("dram_status"), kv.get("cm_fw")
            elif msg.startswith("program pid"):
                ev["pstart"] = t
                ev["limit"] = re.search(r"limit (\d+)s", msg).group(1)
            elif msg.startswith("program exit"):
                ev["pend"] = t
                ev["rc"] = re.search(r"rc=(-?\d+)", msg).group(1)
                ev["dur"] = re.search(r"after (\d+)s", msg).group(1)
            elif "STALLED" in msg or "ORPHANED" in msg:
                ev.setdefault("alarms", []).append(msg)
    return ev


def cmd_session(a):
    rows, rows2 = [], []
    for spec in a.runs:
        label, rest = spec.split("=", 1)
        jpath, epath, name = rest.split(",")
        d, ev = load(jpath), parse_events(epath, name)
        args = " ".join([d["argv"][0].rsplit("/", 1)[-1]] + d["argv"][1:])
        rows.append([label, f"`{args}`", ev.get("lock", ""), f"{ev.get('pstart', '')} → {ev.get('pend', '')}",
                     f"{ev.get('dur', '')} s", f"{ev.get('limit', '')} s", ev.get("rc", ""),
                     ev.get("temp", ""), ev.get("power", ""), ev.get("aiclk", ""),
                     f"{d['host']['loadavg_start'][0]:.2f}", len(ev.get("alarms", [])) or 0])
        dirty = ", ".join(f"`{x}`" for x in d["git"]["dirty_tracked"]) or "(없음)"
        if "forwards" in d:                       # p5-profile/1 (port/device/profile_driver.py)
            lf = [f["loadavg"][0] for f in d["forwards"]]
            rows2.append([label, f"{d['start'][11:19]} → {d['end'][11:19]}", d["exit_code"], d["all_ok"],
                          d["interrupted"], f"`{d['git']['head'][:7]}`", dirty,
                          f"순전파 {len(d['forwards'])}(예열 1, " + ", ".join(f"`{k}` {v}" for k, v in d["plan"].items()) + ")", f"{min(lf):.2f}~{max(lf):.2f}(순전파)", "",
                          "(필드 없음)", "빈 목록" if not d["host"]["gpu_compute_apps"] else "있음"])
            continue
        le = [e["loadavg"][0] for e in d["eager"]]
        lc = [c["loadavg"][0] for c in d["cases"]]
        rows2.append([label, f"{d['start'][11:19]} → {d['end'][11:19]}", d["exit_code"], d["all_ok"],
                      d["interrupted"], f"`{d['git']['head'][:7]}`", dirty, f"{d['runs']} / {d['instr']} / {d['decomp']}",
                      f"{min(le):.2f}~{max(le):.2f}", f"{min(lc):.2f}~{max(lc):.2f}",
                      all(x["timing_valid"] for x in d["eager"] + d["cases"]),
                      "빈 목록" if not d["host"]["gpu_compute_apps"] and all(
                          not x["gpu_compute_apps"] for x in d["eager"] + d["cases"]) else "있음"])
    table(["실행", "인자(도구 뒤)", "잠금", "프로그램 시작 → 끝", "걸린 시간", "한도", "종료 코드",
           "실행 전 ASIC °C", "실행 전 전력 W", "AICLK", "프로그램 시작 때 1분 부하", "STALLED·ORPHANED 줄"], rows)
    print()
    table(["실행", "JSON `start` → `end`", "`exit_code`", "`all_ok`", "`interrupted`", "`git.head`",
           "`git.dirty_tracked`", "`runs` / `instr` / `decomp`", "측정 때 1분 부하(eager)", "측정 때 1분 부하(트레이스)",
           "`timing_valid` 모두 참", "`gpu_compute_apps`"], rows2)


def cmd_baseline(a):
    runs = [(lab, load(p)) for lab, p in labelled(a.runs)]
    rows, rng = [], []
    for S in (1, 2, 3, 4):
        e2e, exe, eag = [], [], []
        for lab, d in runs:
            c, e = by_s(d, "cases", a.kind).get(S), by_s(d, "eager", a.kind).get(S)
            if c is None or e is None:
                continue
            ex = c["decomp_min"]["execute_ms"]
            rows.append([lab, S, f2(c["e2e_ms"]), " / ".join(f2(x) for x in c["e2e_ms_all"]), f2(c["warmup_ms"]),
                         f2(ex), f2(e["eager_ms"]), " / ".join(f2(x) for x in e["eager_ms_all"]),
                         f4(c["e2e_ms"] / ex), f"{e['loadavg'][0]:.2f} / {c['loadavg'][0]:.2f}"])
            e2e.append(c["e2e_ms"])
            exe.append(ex)
            eag.append(e["eager_ms"])
        if e2e:
            rng.append([S, len(e2e), f"{f2(min(e2e))}~{f2(max(e2e))} ({f2(max(e2e) - min(e2e))})",
                        f"{f2(min(exe))}~{f2(max(exe))} ({f2(max(exe) - min(exe))})",
                        f"{f2(min(eag))}~{f2(max(eag))} ({f2(max(eag) - min(eag))})"])
    table(["실행", "S", "`e2e_ms`(3회 최솟값)", "`e2e_ms_all`", "`warmup_ms`", "재생 `execute` 최솟값",
           "`eager_ms`(3회 최솟값)", "`eager_ms_all`", "`e2e_ms` ÷ `execute`(계산)", "1분 부하 eager / 트레이스"], rows)
    print()
    table(["S", "실행 수", "`e2e_ms` 최소~최대 (차이, 계산)", "`execute` 최소~최대 (차이, 계산)",
           "`eager_ms` 최소~최대 (차이, 계산)"], rng)


def cmd_stages(a):
    (lab, path), = labelled([a.run])
    d = load(path)
    E, C = by_s(d, "eager", a.kind), by_s(d, "cases", a.kind)
    Ss = sorted(set(E) & set(C))
    rows = []
    vals = {S: {} for S in Ss}
    for i, (name, src, fields) in enumerate(STAGES + OUTSIDE, 1):
        fld = " + ".join(f"`{x}`" for x in fields)
        where = "트레이스 분해 재생 `decomp_min`" if src == "dec" else "eager 계측 `breakdown_ms`"
        no = str(i) if i <= len(STAGES) else ""
        cells = []
        for S in Ss:
            v = stage_value(E[S], C[S], src, fields)
            vals[S][name] = v
            cells.append(f2(v))
        rows.append([no, name, fld, where] + cells)
    head = ["#", "단계", "필드", "창"] + [f"S = {S}" for S in Ss]
    sums = []
    for S in Ss:
        s11 = sum(vals[S][n] for n, _, _ in STAGES)
        s13 = s11 + sum(vals[S][n] for n, _, _ in OUTSIDE)
        dev9 = sum(E[S]["breakdown_ms"][k] for k in DEVICE_KEYS)
        host4 = sum(vals[S][n] for n, src, _ in STAGES if src == "dec")
        sums.append(dict(s11=s11, s13=s13, dev9=dev9, imin=instr_min(E[S]), host4=host4, e2e=C[S]["e2e_ms"],
                         eager=E[S]["eager_ms"], exe=C[S]["decomp_min"]["execute_ms"],
                         sync=E[S]["sync_overhead_ms"]))
    extra = [
        ("11단계 합(1~11, 계산)", "s11", f2), ("13줄 합(11단계 + 밖의 두 줄, 계산)", "s13", f2),
        ("호스트 쪽 4단계 합(1, 2, 10, 11, 계산)", "host4", f2),
        ("장치 쪽 9줄 합(3~9 + 밖의 두 줄, 계산)", "dev9", f2),
        ("계측 실행 합 `min(instr_total_all)`", "imin", f2),
        ("`e2e_ms`(트레이스, 동기화 없음)", "e2e", f2), ("`eager_ms`(eager, 단계 동기화 없음)", "eager", f2),
        ("재생 `execute` 최솟값", "exe", f2),
    ]
    for name, k, fmt in extra:
        rows.append(["", f"**{name}**", "", ""] + [fmt(s[k]) for s in sums])
    diffs = [
        ("13줄 합 − `e2e_ms`(계산)", lambda s: s["s13"] - s["e2e"]),
        ("11단계 합 − `e2e_ms`(계산)", lambda s: s["s11"] - s["e2e"]),
        ("장치 쪽 9줄 합 − `eager_ms`(계산)", lambda s: s["dev9"] - s["eager"]),
        ("`sync_overhead_ms`(JSON)", lambda s: s["sync"]),
        ("장치 쪽 9줄 합 − `execute`(계산)", lambda s: s["dev9"] - s["exe"]),
    ]
    for name, fn in diffs:
        rows.append(["", f"**{name}**", "", ""] + [sgn2(fn(s)) for s in sums])
    print(f"실행: {lab} (`{path}`), 장면 {a.kind}")
    print()
    table(head, rows)


def cmd_hostparts(a):
    rows = []
    for lab, path in labelled(a.runs):
        C = by_s(load(path), "cases", a.kind)
        for S in sorted(C):
            dm = C[S]["decomp_min"]
            per_run = [r["sum_ms"] - r["execute_ms"] for r in C[S]["decomp"]]
            rows.append([lab, S] + [f4(dm[k]) if k == "execute_dispatch_ms" else f2(dm[k]) for k in DECOMP_KEYS]
                        + [sgn2(C[S]["e2e_minus_decomp_sum_ms"]),
                           " / ".join(f2(x) for x in per_run)])
    table(["실행", "S", "`host_embed`", "`host_input`", "`upload`", "`execute_dispatch`", "`execute`", "`read`",
           "`finish`", "`sum`(최솟값)", "`e2e_ms` − `sum`", "재생마다 `sum` − `execute`(계산)"], rows)


def cmd_devstages(a):
    rows = []
    for lab, path in labelled(a.runs):
        E = by_s(load(path), "eager", a.kind)
        for S in sorted(E):
            if a.S and str(S) not in a.S.split(","):
                continue
            b = E[S]["breakdown_ms"]
            rows.append([lab, S] + [f2(b[k]) for k in DEVICE_KEYS]
                        + [f2(sum(b[k] for k in DEVICE_KEYS)), f2(instr_min(E[S])), f2(E[S]["eager_ms"]),
                           f2(E[S]["sync_overhead_ms"])])
    table(["실행", "S"] + [f"`{k}`" for k in DEVICE_KEYS]
          + ["9줄 합(계산)", "`min(instr_total_all)`", "`eager_ms`", "`sync_overhead_ms`"], rows)


def cmd_spread(a):
    rows = []
    for S in (1, 2, 3, 4):
        for lab, path in labelled(a.runs):
            E = by_s(load(path), "eager", a.kind)
            if S not in E:
                continue
            al = E[S]["breakdown_ms"]["instr_total_all"]
            rows.append([lab, S, len(al), " / ".join(f2(x) for x in al), f2(min(al)), f2(max(al)),
                         f2(max(al) - min(al)), f2(E[S]["eager_ms"]), f2(min(al) - E[S]["eager_ms"]),
                         f2(max(al) - E[S]["eager_ms"])])
    table(["실행", "S", "계측 횟수", "`instr_total_all`", "최소", "최대", "최대 − 최소(계산)", "`eager_ms`",
           "최소 − `eager_ms`(계산, = `sync_overhead_ms`)", "최대 − `eager_ms`(계산)"], rows)


def cmd_instrall(a):
    rows = []
    for lab, path in labelled(a.runs):
        E = by_s(load(path), "eager", a.kind)
        for S in sorted(E):
            al = E[S]["breakdown_ms"]["instr_total_all"]
            rows.append([lab, S, len(al), " / ".join(f2(x) for x in al), f2(min(al)), f2(statistics.median(al)),
                         f2(max(al)), f2(max(al) - min(al)), al.index(min(al)) + 1])
    table(["실행", "S", "계측 횟수", "`instr_total_all`(실행 순서)", "최소", "중앙값(계산)", "최대",
           "최대 − 최소(계산)", "최소인 실행(1부터)"], rows)


def cmd_profiler(a):
    on = [(lab, load(p)) for lab, p in labelled(a.on)]
    off = [(lab, load(p)) for lab, p in labelled(a.off)]
    rows = []
    for lab, d in on:
        for f in d["forwards"]:
            sp = f.get("stage_signposts")
            rows.append([lab, d["S"], f["i"], f"`{f['kind']}`", f2(f["eager_ms"]), f2(f["dispatch_ms"]),
                         f"{f['loadavg'][0]:.2f}", "" if f["identical_to_first_plain"] is None else
                         f["identical_to_first_plain"], "" if sp is None else sum(sp.values())])
    print("프로파일러 켬(ms)")
    print()
    table(["실행", "S", "`i`", "`kind`", "`eager_ms`", "`dispatch_ms`", "1분 부하", "`identical_to_first_plain`",
           "단계 signpost 쌍(합, 계산)"], rows)
    rows = []
    Ss = sorted({d["S"] for _, d in on})
    for S in Ss:
        for lab, d in off:
            e, c = by_s(d, "eager", a.kind).get(S), by_s(d, "cases", a.kind).get(S)
            if e is None:
                continue
            rows.append([lab, S, f2(e["eager_ms"]), " / ".join(f2(x) for x in e["eager_ms_all"]),
                         " / ".join(f2(x) for x in e["dispatch_ms_all"]), f"{e['loadavg'][0]:.2f}",
                         "" if c is None else f2(c["e2e_ms"]), "" if c is None else f2(c["decomp_min"]["execute_ms"])])
    print()
    print("프로파일러 끔(ms, 합성)")
    print()
    table(["실행", "S", "`eager_ms`(최솟값)", "`eager_ms_all`", "`dispatch_ms_all`", "1분 부하(eager)",
           "(참고) `e2e_ms`", "(참고) 재생 `execute` 최솟값"], rows)
    for kinds, title in ((("plain",), "켬 = `plain` 순전파 둘의 최솟값"), (("marked",), "켬 = `marked` 순전파")):
        rows = []
        for S in Ss:
            for lon, d in on:
                if d["S"] != S:
                    continue
                fw = [f for f in d["forwards"] if f["kind"] in kinds]
                ce, cd = min(f["eager_ms"] for f in fw), min(f["dispatch_ms"] for f in fw)
                for loff, o in off:
                    e = by_s(o, "eager", a.kind).get(S)
                    if e is None:
                        continue
                    oe, od = e["eager_ms"], min(e["dispatch_ms_all"])
                    rows.append([S, f"{lon} ÷ {loff}", f2(ce), f2(oe), f4(ce / oe), sgn2(ce - oe),
                                 f2(cd), f2(od), f4(cd / od), sgn2(cd - od)])
        print()
        print(f"켬 ÷ 끔({title}, 계산)")
        print()
        table(["S", "켬 ÷ 끔", "켬 `eager_ms`", "끔 `eager_ms`", "비", "켬 − 끔", "켬 `dispatch_ms`",
               "끔 `min(dispatch_ms_all)`", "비", "켬 − 끔"], rows)
    rows = []
    for lab, d in on:
        t, ph = d["tracy"], d["phases_s"]
        cap = t.get("capture", {})
        logs = os.path.join(t["dir"], ".logs")
        def size(name):
            q = os.path.join(logs, name)
            return f"{os.path.getsize(q):,}" if os.path.exists(q) else "(없음)"
        rows.append([lab, d["S"], f"{d['first_call_s']}", ph.get("forwards"), ph.get("close_device"),
                     ph.get("capture_stop"), cap.get("stop_s"), cap.get("sigint_sent"), cap.get("sigterm_sent"),
                     cap.get("rc"), cap.get("left_alive"), f"{t['tracy_file_bytes']:,}", size("profile_log_device.csv"),
                     size("tracy_ops_times.csv")])
    print()
    print("프로파일한 실행의 비용(초, 바이트)")
    print()
    table(["실행", "S", "`first_call_s`", "`phases_s.forwards`", "`phases_s.close_device`", "`phases_s.capture_stop`",
           "`capture.stop_s`", "SIGINT", "SIGTERM", "캡처 도구 `rc`", "`left_alive`", "`tracy_file_bytes`",
           "`.logs/profile_log_device.csv`(파일 크기)", "`.logs/tracy_ops_times.csv`(파일 크기)"], rows)


def cmd_opcsv(a):
    import csv
    rows = []
    for lab, path in labelled(a.csvs):
        with open(path, newline="") as f:
            r = list(csv.DictReader(f))
        sig = [x for x in r if x.get("OP TYPE") == "signpost"]
        rows.append([lab, f"{len(r):,}", len(sig), f"{len(r) - len(sig):,}",
                     f"{(len(r) - len(sig)) / a.forwards:,.1f}", f"`{sig[-1].get('OP CODE')}`" if sig else ""])
    table(["실행", "CSV 행", "signpost 행(`OP TYPE` signpost)", "op 행(계산)", f"op 행 ÷ 순전파 {a.forwards}(계산)",
           "마지막 signpost"], rows)


def cmd_sdpa(a):
    (ls, ps), = labelled([a.run])
    d = load(ps)
    refs = [(lab, load(p)) for lab, p in labelled(a.refs)]
    rows, drows, prow, crow = [], [], [], []
    for c in d["cases"]:
        k, S = c["kind"], int(c["S"])
        e = {(x["kind"], int(x["S"])): x for x in d["eager"]}[(k, S)]
        rows.append([ls, k, S, f2(c["e2e_ms"]), " / ".join(f2(x) for x in c["e2e_ms_all"]), f2(c["warmup_ms"]),
                     f2(c["decomp_min"]["execute_ms"]), f2(e["eager_ms"]), f"{c['loadavg'][0]:.2f}"])
        for lab, r in refs:
            rc = {(x["kind"], int(x["S"])): x for x in r["cases"]}.get((k, S))
            re_ = {(x["kind"], int(x["S"])): x for x in r["eager"]}.get((k, S))
            if rc is None:
                continue
            rows.append([lab, k, S, f2(rc["e2e_ms"]), " / ".join(f2(x) for x in rc["e2e_ms_all"]), f2(rc["warmup_ms"]),
                         f2(rc["decomp_min"]["execute_ms"]), f2(re_["eager_ms"]), f"{rc['loadavg'][0]:.2f}"])
            trip = [(c["e2e_ms"], rc["e2e_ms"]), (c["decomp_min"]["execute_ms"], rc["decomp_min"]["execute_ms"]),
                    (e["eager_ms"], re_["eager_ms"])]
            drows.append([k, S, f"{ls} vs {lab}"] + sum(([sgn2(x - y), f4(x / y)] for x, y in trip), []))
            if lab == a.pcc_ref:
                for o in OUTPUTS:
                    m, n = c["metrics"][o], rc["metrics"][o]
                    prow.append([k, S, f"`{o}`", f"{m['pcc64']:.8f}", f"{m['pcc']:.8f}", f"{n['pcc64']:.8f}",
                                 f"{m['pcc64'] - n['pcc64']:+.8f}".replace("-", MINUS), m["mandatory_ok"],
                                 f"{m['target_pcc64']:.8f}", m["target_ok"], f"{m['case_target_pcc64']:.8f}"])
                v, w = [c["metrics"][o]["pcc64"] for o in OUTPUTS], [rc["metrics"][o]["pcc64"] for o in OUTPUTS]
                prow.append([k, S, "**4종 최솟값(계산)**", f"{min(v):.8f}", "", f"{min(w):.8f}",
                             f"{min(v) - min(w):+.8f}".replace("-", MINUS), "", "", "", ""])
        crow.append([k, S, c["status"], c["repeat_identical"], c["trace_eq_eager_finished"], c["trace_eq_eager_raw"],
                     c["tokens_identical"], c["trace_input_intact"], e["status"], e["repeat_identical"],
                     e["input_intact"], e["tokens_deterministic"], len(c["fail_reasons"]) + len(e["fail_reasons"])])
    table(["실행", "장면", "S", "`e2e_ms`", "`e2e_ms_all`", "`warmup_ms`", "재생 `execute` 최솟값", "`eager_ms`",
           "1분 부하(트레이스)"], rows)
    print()
    table(["장면", "S", "비교"] + sum(([f"{n} 차이(계산)", f"{n} 비(계산)"] for n in
                                       ("`e2e_ms`", "`execute`", "`eager_ms`")), []), drows)
    print()
    table(["장면", "S", "출력", f"{ls} `pcc64`", f"{ls} `pcc`", f"{a.pcc_ref} `pcc64`", "차이(계산)",
           "`mandatory_ok`(0.99)", "`target_pcc64`", "`target_ok`", "`case_target_pcc64`"], prow)
    print()
    table(["장면", "S", "트레이스 `status`", "`repeat_identical`", "`trace_eq_eager_finished`", "`trace_eq_eager_raw`",
           "`tokens_identical`", "`trace_input_intact`", "eager `status`", "eager `repeat_identical`",
           "`input_intact`", "`tokens_deterministic`", "`fail_reasons` 수"], crow)
    print()
    print("`cross_s`: " + ", ".join(f"S = {k} {v['kind']} `identical` {v['identical']}" for k, v in d["cross_s"].items())
          + f". `cross_pairs.status` `{d['cross_pairs']['status']}`: {d['cross_pairs'].get('reason', '')}")


def md_tables(path):
    """The markdown tables of a file (each a list of lines), in order."""
    out, cur = [], []
    with open(path, encoding="utf-8") as f:
        for line in f.read().split("\n"):
            if line.startswith("|"):
                cur.append(line)
            elif cur:
                out.append(cur)
                cur = []
    if cur:
        out.append(cur)
    return out


def cmd_mdtables(a):
    t = md_tables(a.md)
    idx = [int(i) for i in a.idx.split(",")] if a.idx else range(len(t))
    out = []
    for i in idx:
        tab = list(t[i])
        if a.mark_from:            # tag every header cell from the named column on as a computed value
            cells = tab[0].split("|")[1:-1]
            names = [c.strip() for c in cells]
            if a.mark_from in names:
                j0 = names.index(a.mark_from)
                cells = [c if j < j0 or "계산값" in c else f" {c.strip()} (계산값) " for j, c in enumerate(cells)]
                tab[0] = "|" + "|".join(cells) + "|"
        out.append("\n".join(tab))
    print("\n\n".join(out))


def cmd_progtop(a):
    import csv
    with open(a.programs, newline="") as f:
        rows = list(csv.DictReader(f))
    total = len(rows)
    rows.sort(key=lambda r: -int(r["kernel_ns_sum"]))
    out = []
    for i, r in enumerate(rows[:a.n], 1):
        cc = r["core_count_min"] if r["core_count_min"] == r["core_count_max"] else \
            f"{r['core_count_min']}~{r['core_count_max']}"
        out.append([i, r["program_id"], f"`{r['op_code']}`", r["op_kind"], r["calls"],
                    f"{int(r['kernel_ns_sum']) / 1e6:.3f}", f"{float(r['kernel_ns_mean']) / 1e3:.1f}", cc,
                    r["n_csv_input_sets"], r["csv_input_sets"].replace("|", "/"), r["stages"].replace("|", "/")])
    print(f"programs.csv 행 수(프로그램 = OP CODE + PROGRAM HASH): {total}")
    print()
    table(["#", "`program_id`", "OP CODE", "op 종류", "호출 수", "kernel 합 ms", "평균 us", "CORE COUNT",
           "인쇄된 입력 모양 집합 수", "인쇄된 입력(모양 dtype 배치 메모리 (호출 수))", "단계(호출 수)"], out)


def cmd_reportsum(a):
    rows, pair_rows = [], []
    for lab, path in labelled(a.reports):
        r = load(path)
        m, sc = r["marked"], r["shape_check"]
        pr = sc["pairing"]
        eq = sum(1 for p in pr if p["csv_rows"] == p["graph_launches"])
        rows.append([lab, r["S"], m["ops"], f"{m['kernel_ms_sum']:.3f}", f"{m['fw_ms_sum']:.3f}", m["programs"],
                     " / ".join(f"{k} {v}" for k, v in r["status_counts"].items()),
                     ", ".join(f"{k} {v}" for k, v in sc["mismatch_fields"].items()),
                     r["programs_with_several_graph_shape_sets"]["count"], r["programs_with_several_csv_shape_sets"],
                     len(r["unknown_op_codes"]), f"{len(pr)} / {eq}",
                     " / ".join(f"{f['kind']} {f['ops']}" for f in r["forwards"])])
        for p in pr:
            if p["csv_rows"] != p["graph_launches"]:
                pair_rows.append([lab, p["stage"], p["family"], p["csv_rows"], p["graph_launches"], p["graph_calls"],
                                  p["unpaired_rows"]])
    table(["보고서", "S", "op 행(표시한 순전파)", "kernel 합 ms", "FW 합 ms", "프로그램 수", "모양 상태별 행",
           "mismatch에서 다른 필드(행)", "그래프 보정 모양 집합이 둘 이상인 프로그램", "인쇄 모양 집합이 둘 이상인 프로그램",
           "모르는 OP CODE", "(단계, 계열) 쌍 / CSV 행 = 그래프 launch인 쌍", "순전파별 op 행"], rows)
    print()
    table(["보고서", "단계", "계열", "CSV 행", "그래프 launch", "그래프 호출", "짝짓지 못한 행"], pair_rows)


def cmd_consist(a):
    r = load(a.report)
    S = int(r["S"])
    (li, pi), = labelled([a.instr])
    E = by_s(load(pi), "eager", "synthetic")[S]
    k = defaultdict(float)
    c = defaultdict(int)
    for x in r["table_stage_kind"]:
        if x["stage"] == "total" or x["op_kind"] == "total":      # the table's own total rows / columns
            continue
        k[x["stage"]] += x["kernel_ns"] / 1e6
        c[x["stage"]] += x["calls"]
    rows = []
    for st in ("backbone", "final_ln", "assemble", "frame", "global", "register", "camera", "dense", "glue"):
        b = E["breakdown_ms"][st]
        rows.append([st, c[st], f"{k[st]:.3f}", f2(b), f4(k[st] / b), sgn2(b - k[st])])
    tk, tb = sum(k.values()), sum(E["breakdown_ms"][x] for x in DEVICE_KEYS)
    rows.append(["**합**", sum(c.values()), f"{tk:.3f}", f2(tb), f4(tk / tb), sgn2(tb - tk)])
    print(f"S = {S}: 표시한 순전파의 kernel 합(표 1의 행 합) 대 {li}의 계측 분해")
    print()
    table(["단계", "op 행", "kernel 합 ms(표 1)", f"{li} `breakdown_ms`", "kernel ÷ 계측(계산)",
           "계측 − kernel(계산)"], rows)
    on = load(a.on)
    rows = []
    for f in r["forwards"]:
        fo = [x for x in on["forwards"] if x["i"] == f["index"]]
        ke = f["kernel_ns_sum"] / 1e6
        row = [f["index"], f"`{f['kind']}`", f["ops"], f"{ke:.3f}", f"{f['fw_ns_sum'] / 1e6:.3f}"]
        if fo:
            row += [f2(fo[0]["eager_ms"]), f4(ke / fo[0]["eager_ms"])]
        else:
            row += ["", ""]
        rows.append(row)
    print()
    print(f"S = {S}: 순전파별 kernel 합 대 같은 순전파의 `eager_ms`(프로파일러 켬)")
    print()
    table(["순전파 `i`", "`kind`", "op 행", "kernel 합 ms", "FW 합 ms", "켬 `eager_ms`", "kernel ÷ `eager_ms`(계산)"], rows)
    rows = []
    for lab, p in labelled(a.off):
        e = by_s(load(p), "eager", "synthetic").get(S)
        if e is None:
            continue
        rows.append([lab, f"{r['marked']['kernel_ms_sum']:.3f}", f2(e["eager_ms"]),
                     f4(r["marked"]["kernel_ms_sum"] / e["eager_ms"])])
    print()
    table(["끈 쪽 실행", "표시한 순전파 kernel 합 ms", "끔 `eager_ms`", "kernel ÷ `eager_ms`(계산)"], rows)


def cmd_gpu(a):
    g = load(a.gpu)
    m = g["meta"]
    cats = m["categories"]
    print(f"`meta.started` {m.get('started')} → `meta.finished` {m.get('finished')}, `meta.git_head` "
          f"`{str(m.get('git_head'))[:7]}`, `meta.script.sha256` `{m['script']['sha256'][:16]}`, "
          f"`meta.upstream_commit` `{str(m.get('upstream_commit'))[:7]}`, `meta.warmup` {m.get('warmup')}, "
          f"`meta.runs` {m.get('runs')}, `meta.calls_ok` {m.get('calls_ok')}, "
          f"`meta.board_lock_at_start` {m.get('board_lock_at_start')}, `meta.board_lock_at_end` "
          f"{m.get('board_lock_at_end')}, `meta.force` {m.get('force')}")
    for mode, res in g["results"].items():
        Ss = sorted(res, key=int)
        print()
        print(f"모드 `{mode}` (ms, 훅 넣은 실행 가운데 합이 가장 작은 실행의 `min_run_breakdown_ms`)")
        print()
        rows = []
        keys = list(res[Ss[0]]["min_run_breakdown_ms"])
        for k in keys:
            if k == "total":
                continue
            c = cats.get(k, {})
            calls = " / ".join(str(res[S]["calls_per_forward"].get(k, "")) for S in Ss) if k != "other" else ""
            rows.append([f"`{k}`", c.get("board_stage", ""), CORR_KO.get(c.get("correspondence"), ""), calls]
                        + [f2(res[S]["min_run_breakdown_ms"][k]) for S in Ss])
        rows.append(["**훅 넣은 합 `hooked_total_ms.min`**", "", "", ""] + [f2(res[S]["hooked_total_ms"]["min"]) for S in Ss])
        rows.append(["훅 넣은 합 최대(계산)", "", "", ""] + [f2(max(res[S]["hooked_total_ms"]["all"])) for S in Ss])
        rows.append(["**훅 없는 전체 `unhooked_total_ms.min`**", "", "", ""]
                    + [f2(res[S]["unhooked_total_ms"]["min"]) for S in Ss])
        rows.append(["훅 없는 전체 `median`", "", "", ""] + [f2(res[S]["unhooked_total_ms"]["median"]) for S in Ss])
        rows.append(["훅 없는 전체 최대(계산)", "", "", ""] + [f2(max(res[S]["unhooked_total_ms"]["all"])) for S in Ss])
        rows.append(["`hook_overhead_ms`", "", "", ""] + [f2(res[S]["hook_overhead_ms"]) for S in Ss])
        rows.append(["`hook_overhead_ms` ÷ 훅 없는 전체 최솟값(계산, %)", "", "", ""]
                    + [f"{100 * res[S]['hook_overhead_ms'] / res[S]['unhooked_total_ms']['min']:.1f}" for S in Ss])
        rows.append(["`calls_ok`", "", "", ""] + [str(res[S]["calls_ok"]) for S in Ss])
        rows.append(["1분 부하 시작 → 끝", "", "", ""]
                    + [f"{res[S]['load_at_start'].get('loadavg_1m')} → {res[S]['load_at_end'].get('loadavg_1m')}"
                       for S in Ss])
        table(["범주", "보드 단계(`meta.categories.*.board_stage`)", "대응", "순전파당 호출 수 S = 1 / 2 / 3 / 4"]
              + [f"S = {S}" for S in Ss], rows)


def cmd_gpuseq(a):
    g = load(a.gpu)
    rows = []
    for mode, res in g["results"].items():
        for S in sorted(res, key=int):
            r = res[S]
            un, ho = r["unhooked_total_ms"]["all"], r["hooked_total_ms"]["all"]
            rows.append([f"`{mode}`", S, " / ".join(f2(x) for x in un), sgn2(un[-1] - un[0]),
                         " / ".join(f2(x) for x in ho), sgn2(ho[-1] - ho[0]), r["min_run_index"]])
    table(["모드", "S", "훅 없는 실행 순서대로 `unhooked_total_ms.all`", "마지막 − 첫째(계산)",
           "훅 넣은 실행 순서대로 `hooked_total_ms.all`", "마지막 − 첫째(계산)", "`min_run_index`(0부터)"], rows)


def cmd_ratio(a):
    (lab, path), = labelled([a.run])
    d, g = load(path), load(a.gpu)
    E, C = by_s(d, "eager", a.kind), by_s(d, "cases", a.kind)
    cats = g["meta"]["categories"]
    allrows = []
    for mode, res in g["results"].items():
        Ss = [S for S in sorted(res, key=int) if int(S) in E and int(S) in C]
        rows = []
        for cat, src, fields in GPU_TO_BOARD:
            corr = cats.get(cat, {}).get("correspondence")
            mark = "" if corr == "exactly" else " †"
            board = "+".join(f"`{x}`" for x in fields)
            rows.append([f"`{cat}` ↔ {board}", CORR_KO.get(corr, "?")]
                        + [f4(stage_value(E[int(S)], C[int(S)], src, fields)
                              / res[S]["min_run_breakdown_ms"][cat]) + mark for S in Ss])
        rows.append(["`e2e_ms` ÷ 훅 없는 전체 최솟값", "다름", ] + [
            f4(C[int(S)]["e2e_ms"] / res[S]["unhooked_total_ms"]["min"]) + " †" for S in Ss])
        rows.append(["재생 `execute` 최솟값 ÷ 훅 없는 전체 최솟값", "다름"] + [
            f4(C[int(S)]["decomp_min"]["execute_ms"] / res[S]["unhooked_total_ms"]["min"]) + " †" for S in Ss])
        rows.append(["`eager_ms` ÷ 훅 없는 전체 최솟값", "다름"] + [
            f4(E[int(S)]["eager_ms"] / res[S]["unhooked_total_ms"]["min"]) + " †" for S in Ss])
        rows.append(["(참고) p150a `sync_overhead_ms`", ""] + [f2(E[int(S)]["sync_overhead_ms"]) for S in Ss])
        rows.append(["(참고) 3090 `hook_overhead_ms`", ""] + [f2(res[S]["hook_overhead_ms"]) for S in Ss])
        head = ["3090 범주 ↔ p150a 값", "대응"] + [f"S = {S}" for S in Ss]
        if a.compact:
            allrows += [[f"`{mode}`"] + r for r in rows]
            continue
        print()
        print(f"p150a({lab}) ÷ 3090 모드 `{mode}` (계산, 비 4자리)")
        print()
        table(head, rows)
    if a.compact:
        table(["모드"] + head, allrows)


OUTPUTS = ("pose_enc", "depth", "depth_conf", "camera_and_register_tokens")


def cmd_pcc(a):
    ref = {}
    if a.ref:
        (rl, rp), = labelled([a.ref])
        ref = {(c["kind"], int(c["S"])): c for c in load(rp)["cases"]}
    rows = []
    for lab, path in labelled(a.runs):
        for c in load(path)["cases"]:
            if a.kind and c["kind"] != a.kind:
                continue
            m = c["metrics"]
            v = [m[o]["pcc64"] for o in OUTPUTS]
            row = [lab, c["kind"], c["S"]] + [f"{x:.8f}" for x in v] + [f"{min(v):.8f}",
                                                                       all(m[o]["mandatory_ok"] for o in OUTPUTS)]
            r = ref.get((c["kind"], int(c["S"])))
            if a.ref:
                row.append("" if r is None else sum(r["metrics"][o]["pcc64"] == m[o]["pcc64"] for o in OUTPUTS))
            rows.append(row)
    head = ["실행", "장면", "S"] + [f"`{o}` `pcc64`" for o in OUTPUTS] + ["4종 최솟값(계산)", "`mandatory_ok` 모두"]
    if a.ref:
        head.append(f"{a.ref.split('=')[0]}와 float 값까지 같은 칸(/4, 계산)")
    table(head, rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("files")
    p.add_argument("paths", nargs="+")
    p = sub.add_parser("session")
    p.add_argument("runs", nargs="+", metavar="LABEL=JSON,EVENTS_LOG,RUN_NAME")
    for name in ("baseline", "hostparts", "devstages", "spread", "instrall"):
        p = sub.add_parser(name)
        p.add_argument("runs", nargs="+", metavar="LABEL=JSON")
        p.add_argument("--kind", default="synthetic")
        p.add_argument("--S", default="", help="only these S (comma list); devstages only")
    p = sub.add_parser("stages")
    p.add_argument("run", metavar="LABEL=JSON")
    p.add_argument("--kind", default="synthetic")
    p = sub.add_parser("pcc")
    p.add_argument("runs", nargs="+", metavar="LABEL=JSON")
    p.add_argument("--kind", default="")
    p.add_argument("--ref", default="", metavar="LABEL=JSON")
    p = sub.add_parser("gpu")
    p.add_argument("gpu", metavar="GPU_JSON")
    p = sub.add_parser("profiler")
    p.add_argument("--on", nargs="+", required=True, metavar="LABEL=PROFILE_JSON")
    p.add_argument("--off", nargs="+", required=True, metavar="LABEL=JSON")
    p.add_argument("--kind", default="synthetic")
    p = sub.add_parser("opcsv")
    p.add_argument("csvs", nargs="+", metavar="LABEL=OPS_PERF_CSV")
    p.add_argument("--forwards", type=int, default=4)
    p = sub.add_parser("sdpa")
    p.add_argument("run", metavar="LABEL=JSON")
    p.add_argument("refs", nargs="+", metavar="LABEL=JSON")
    p.add_argument("--pcc-ref", default="e5")
    p = sub.add_parser("mdtables")
    p.add_argument("md")
    p.add_argument("--idx", default="", help="comma list of table indices (0-based); default all")
    p.add_argument("--mark-from", default="", help="header name from which every header cell gets ' (계산값)'")
    p = sub.add_parser("progtop")
    p.add_argument("programs")
    p.add_argument("--n", type=int, default=20)
    p = sub.add_parser("reportsum")
    p.add_argument("reports", nargs="+", metavar="LABEL=REPORT_JSON")
    p = sub.add_parser("consist")
    p.add_argument("report")
    p.add_argument("--instr", required=True, metavar="LABEL=JSON")
    p.add_argument("--on", required=True, metavar="PROFILE_JSON")
    p.add_argument("--off", nargs="+", default=[], metavar="LABEL=JSON")
    p = sub.add_parser("gpuseq")
    p.add_argument("gpu", metavar="GPU_JSON")
    p = sub.add_parser("ratio")
    p.add_argument("run", metavar="LABEL=JSON")
    p.add_argument("gpu", metavar="GPU_JSON")
    p.add_argument("--kind", default="synthetic")
    p.add_argument("--compact", action="store_true", help="one table with a mode column")
    a = ap.parse_args(argv)
    globals()["cmd_" + a.cmd](a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
