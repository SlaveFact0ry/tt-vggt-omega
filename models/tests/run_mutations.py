"""Mutation checks for the five silent defects of port/CONTEX.md section 7 (P-0 step 5).

Each defect is put back, one at a time, into a TEMPORARY copy of ``models/`` (the working tree is
never edited), and only the designated host-proof tests are run against that copy:

    D1 LayerScale class   omega_tables.fold_block            -> H8 "block delta mismatch"
    D2 RoPE permutation   omega_tables.fold_block            -> H8 "block delta mismatch"
    D3 qkv bias mask      omega_tables.fold_block            -> H8 "block delta mismatch"
    D4 sin/cos order      omega_tables.rope_table_from_module -> H3 "rope table mismatch"
    D5 ReLU residual      ttnn_vggt_omega.TtVggtOmega._resconv -> H12 "resconv mismatch"

Mechanism (design section 7): ``git status --porcelain`` before; control run of every designated
test on an unmutated copy (must pass); per defect a fresh copy, a unique-anchor assertion (a
drifted anchor is a runner error, not a pass), one line replaced, the primary node ids run with
``cwd`` = the copy and ``PYTHONPATH=<copy>:$OMEGA_UPSTREAM``.  Detected = rc 1 AND the expected
signal in stdout as the start of an AssertionError message (a traceback also echoes the test's
source, which contains the signal strings as literals; that does not count).  rc 2-5
(collection / internal / usage error / no tests) or a timeout is a runner error.
Secondary tests run in a separate invocation and are informational only.  The copy is removed in
``finally``; ``git status --porcelain`` must be unchanged.  Results go to
``port/results/P-0_mutations.json``; exit 1 if any defect is undetected or any runner error occurred.

Run (tt-metal env):  PYTHONDONTWRITEBYTECODE=1 python models/tests/run_mutations.py
"""
from __future__ import annotations

import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

R = Path(__file__).resolve().parents[2]
TABLES = "models/demos/vggt_omega/tt/omega_tables.py"
GRAPH = "models/demos/vggt_omega/tt/ttnn_vggt_omega.py"
TESTS = "models/tests/test_omega_host.py"

H3 = f"{TESTS}::test_rope_table_from_module_matches_upstream_apply"
H5 = f"{TESTS}::test_fold_block_structure_all_blocks"
H6 = f"{TESTS}::test_fold_qkv_bias_values"
H7 = f"{TESTS}::test_block_backbone_matches_upstream"
H8 = f"{TESTS}::test_block_frame_matches_upstream"
H12 = f"{TESTS}::test_resconv_graph_code_matches_upstream"

MUTATIONS = [
    {
        "defect": "D1 LayerScale",
        "file": TABLES,
        "anchor": "from vggt_omega.models.layers import LayerScale  # D1: the vggt_omega LayerScale class",
        "mutant": 'LayerScale = type("VGGT1BLayerScale", (), {})  # D1 mutant',
        "primary": [H8], "signal": "block delta mismatch",
        "secondary": [H5], "secondary_signal": "LayerScale missing",
    },
    {
        "defect": "D2 RoPE perm",
        "file": TABLES,
        "anchor": "perm = None  # D2: Omega RoPE is already rotate-half (HF) layout; never tied to rope",
        "mutant": "perm = rope_perm(Dh) if rope else None  # D2 mutant",
        "primary": [H8], "signal": "block delta mismatch",
        "secondary": [H7, H5], "secondary_signal": None,
    },
    {
        "defect": "D3 bias mask",
        "file": TABLES,
        "anchor": "b = bias * bias_mask.detach().float()  # D3: LinearKMaskedBias effective bias",
        "mutant": "b = bias  # D3 mutant",
        "primary": [H8], "signal": "block delta mismatch",
        "secondary": [H6], "secondary_signal": "camera trunk folded bias",
    },
    {
        "defect": "D4 sin/cos",
        "file": TABLES,
        "anchor": "sin, cos = rope_module(H=GRID_H, W=GRID_W)  # D4: upstream RopePositionEmbedding.forward returns (sin, cos)",
        "mutant": "cos, sin = rope_module(H=GRID_H, W=GRID_W)  # D4 mutant",
        "primary": [H3], "signal": "rope table mismatch",
        "secondary": [H7, H8], "secondary_signal": "block delta mismatch",
    },
    {
        "defect": "D5 ReLU residual",
        "file": GRAPH,
        "anchor": "res = x  # D5: Omega ResidualConvUnit uses ReLU(inplace=False): the residual is the unit's input x",
        "mutant": "res = r  # D5 mutant",
        "primary": [H12], "signal": "resconv mismatch",
        "secondary": [], "secondary_signal": None,
    },
]

RUNNER_ERROR_RCS = (2, 3, 4, 5)
TIMEOUT_S = 1800


def _now() -> str:
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def _env_paths() -> dict:
    return {
        "OMEGA_CKPT": os.environ.get("OMEGA_CKPT") or str(R / "weights" / "vggt_omega_1b_416_reproduce.pt"),
        "OMEGA_UPSTREAM": os.environ.get("OMEGA_UPSTREAM") or str(R / "vggt-omega"),
        "OMEGA_GOLDEN": os.environ.get("OMEGA_GOLDEN") or str(R / "golden"),
    }


def _git_status() -> str:
    out = subprocess.run(["git", "status", "--porcelain"], cwd=R, capture_output=True, text=True, check=True)
    return out.stdout


def _copy_models() -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="omega_mut_"))
    shutil.copytree(R / "models", tmp / "models", ignore=shutil.ignore_patterns("__pycache__"))
    return tmp


def _run_pytest(tmp: Path, nodeids, paths: dict) -> dict:
    env = dict(os.environ)
    env.update(paths)
    env["PYTHONPATH"] = f"{tmp}{os.pathsep}{paths['OMEGA_UPSTREAM']}"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-rfE"] + [str(tmp / n) for n in nodeids]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=tmp, env=env, capture_output=True, text=True, timeout=TIMEOUT_S)
        rc, stdout, stderr = p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        out = e.stdout
        rc, stderr = None, f"timeout after {TIMEOUT_S} s"
        stdout = out.decode(errors="replace") if isinstance(out, bytes) else (out or "")
    stdout = stdout.replace(str(tmp) + os.sep, "")
    lines = stdout.splitlines()
    failed = [ln[len("FAILED "):].split(" - ")[0] for ln in lines if ln.startswith("FAILED ")]
    errored = [ln[len("ERROR "):].split(" - ")[0] for ln in lines if ln.startswith("ERROR ")]
    e_lines = [ln[1:].strip() for ln in lines if ln.startswith("E ")]
    # failure messages only (pytest "E" lines and the short summary), NOT the echoed test source:
    # a traceback prints the test's own lines, which contain the signal strings as literals
    messages = e_lines + [ln for ln in lines if ln.startswith("FAILED ")]
    excerpt = " | ".join(e_lines)[:300]
    tail = [ln for ln in lines if ln.strip()][-1:] or [""]
    return {"cmd_nodeids": list(nodeids), "rc": rc, "seconds": round(time.time() - t0, 1),
            "failing_tests": failed, "error_tests": errored, "failure_excerpt": excerpt, "messages": messages,
            "summary": tail[0], "stdout": stdout, "stderr_tail": (stderr or "")[-2000:]}


def _signal_seen(res: dict, signal: str) -> bool:
    """The expected signal is the start of an AssertionError message in the pytest output."""
    return any(f"AssertionError: {signal}" in ln for ln in res["messages"])


def _mutate(tmp: Path, m: dict) -> bool:
    target = tmp / m["file"]
    text = target.read_text()
    n = text.count(m["anchor"])
    if n != 1:
        return False
    target.write_text(text.replace(m["anchor"], m["mutant"]))
    return True


def main() -> int:
    paths = _env_paths()
    started = _now()
    before = _git_status()
    report = {"started": started, "python": sys.executable, "repo": str(R), "env": paths, "control": None,
              "mutations": [], "runner_errors": []}
    tmp = None
    try:
        # ---- control: every designated test passes on an unmutated copy
        designated = []
        for m in MUTATIONS:
            for n in m["primary"] + m["secondary"]:
                if n not in designated:
                    designated.append(n)
        tmp = _copy_models()
        res = _run_pytest(tmp, designated, paths)
        report["control"] = {k: v for k, v in res.items() if k not in ("stdout", "messages")}
        report["control"]["passed"] = res["rc"] == 0
        print(f"control: rc={res['rc']} {res['summary']} ({res['seconds']} s)", flush=True)
        if res["rc"] != 0:
            report["runner_errors"].append(f"control run failed (rc={res['rc']}): {res['failure_excerpt'] or res['summary']}")
            print(res["stdout"][-4000:], flush=True)
        shutil.rmtree(tmp)
        tmp = None

        # ---- one defect at a time, each in a fresh copy
        for m in MUTATIONS:
            entry = {"defect": m["defect"], "file": m["file"], "anchor": m["anchor"], "mutant": m["mutant"],
                     "primary_tests": m["primary"], "signal": m["signal"]}
            tmp = _copy_models()
            found = _mutate(tmp, m)
            entry["anchor_found"] = found
            if not found:
                entry.update(rc=None, detected=False, runner_error="anchor not found exactly once")
                report["runner_errors"].append(f"{m['defect']}: anchor not found exactly once in {m['file']}")
            else:
                res = _run_pytest(tmp, m["primary"], paths)
                signal_seen = _signal_seen(res, m["signal"])
                runner_error = res["rc"] is None or res["rc"] in RUNNER_ERROR_RCS
                entry.update(rc=res["rc"], detected=(res["rc"] == 1 and signal_seen), signal_seen=signal_seen,
                             failing_tests=res["failing_tests"], failure_excerpt=res["failure_excerpt"],
                             summary=res["summary"], seconds=res["seconds"])
                if runner_error:
                    entry["runner_error"] = f"rc={res['rc']}"
                    report["runner_errors"].append(f"{m['defect']}: pytest rc={res['rc']} ({res['summary']})")
                    print(res["stdout"][-4000:], res["stderr_tail"], flush=True)
                if m["secondary"]:
                    sec = _run_pytest(tmp, m["secondary"], paths)
                    entry["secondary"] = {
                        "tests": m["secondary"], "rc": sec["rc"], "failing_tests": sec["failing_tests"],
                        "failure_excerpt": sec["failure_excerpt"], "summary": sec["summary"],
                        "signal": m["secondary_signal"],
                        "signal_seen": _signal_seen(sec, m["secondary_signal"]) if m["secondary_signal"] else None,
                        "seconds": sec["seconds"],
                    }
            print(f"{m['defect']}: anchor_found={entry['anchor_found']} rc={entry.get('rc')} "
                  f"detected={entry['detected']} failing={entry.get('failing_tests')} "
                  f"secondary_failing={entry.get('secondary', {}).get('failing_tests')}", flush=True)
            report["mutations"].append(entry)
            shutil.rmtree(tmp)
            tmp = None
    finally:
        if tmp is not None and tmp.exists():
            shutil.rmtree(tmp)
        after = _git_status()
        report["tree_unchanged"] = before == after
        if before != after:
            report["git_status_before"] = before
            report["git_status_after"] = after
        report["finished"] = _now()

    n_det = sum(1 for e in report["mutations"] if e.get("detected"))
    report["detected"] = f"{n_det}/{len(MUTATIONS)}"
    ok = (report["control"] is not None and report["control"]["passed"] and n_det == len(MUTATIONS)
          and not report["runner_errors"] and report["tree_unchanged"])
    report["ok"] = ok
    out = R / "port" / "results" / "P-0_mutations.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(f"control passed: {report['control']['passed'] if report['control'] else None}; detected {report['detected']}; "
          f"runner errors: {len(report['runner_errors'])}; working tree unchanged: {report['tree_unchanged']}")
    print(f"wrote {out}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
