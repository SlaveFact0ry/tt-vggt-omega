"""Host tests of ``port/device/golden_driver.py`` (P-2/P-3 golden-injection driver).  No device: the
real ttnn is never imported here (a subprocess guard enforces it for ``main()``).

What runs:
- the driver's per-stage case logic ``run_case`` (backbone, aggregator, camera, dense, block) on the
  exact-fp32 fake ``numeric_ttnn``, with the module injected through ``Ctx`` and ``TtVggtOmega(...,
  ttnn_module=numeric_ttnn)`` (the CLI has no injection path), synthetic S=1 and S=2, default token
  order: every check passes, ``pcc64 >= 0.999999``, ``repeat_identical``, ``input_intact`` (camera,
  dense), the instrumented breakdown sums to the instrumented total, the wrappers are gone afterwards,
  the JSON fields exist.  The fake does not round to bf16 (weights uploaded as fp32 values, as
  ``test_omega_graph_numeric.ExactPort``), so PCC ~ 1 is a FORMULA check of the driver's input/output
  conversions, not a precision forecast;
- the wrapper proof: with ``StageClock`` and ``TapRecorder`` (all taps, the ``port.ttnn`` proxy for
  dense) installed, the stage outputs are bit-identical to an unwrapped call, and the wrappers are
  removed even when the wrapped call raises (``run_case`` records ``status: error``);
- the block stage on hook dumps written to a temporary directory (inputs from the golden, outputs from
  the upstream CPU modules; register block 2 from golden ``reg2_block_in/out``);
- ``--tap-all`` (backbone, aggregator, camera, dense; synthetic S=1) on full-chain dumps recorded with
  hook_dump's ``Recorder`` while the upstream CPU modules run from the golden inputs: every tap compared,
  the chained curve complete and in execution order (dense: the ``port.ttnn`` proxy and ``_conv`` taps);
- ``main()`` refusals in a subprocess (no lock env, lock not ours, STALLED, ``VGGT_FUSED_*``, the
  board_run.sh test overrides, bad args): rc 2 and ``"ttnn" not in sys.modules``; an import hook makes
  any ``import ttnn`` in that subprocess fail, so no path in these tests can reach a device;
- ``first_divergence`` rules, ``run_smoke`` and ``memory_view`` on the fake, the atomic JSON writer.

Run counts: the CLI uses 3 timed + 3 instrumented runs; these tests use fewer (``Ctx(n_timed, n_instr)``,
not a CLI option) to keep the suite short.  ``numeric_ttnn.get_memory_view`` returns static values.
Skips when the checkpoint or a golden case file is absent.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import signal
import subprocess
import sys
import time

import pytest

_R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_UPSTREAM = os.environ.get("OMEGA_UPSTREAM") or os.path.join(_R, "vggt-omega")
for _p in (_TESTS_DIR, _UPSTREAM, _R):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import torch  # noqa: E402

import numeric_ttnn as nt  # noqa: E402
from models.demos.vggt_omega import metrics  # noqa: E402
from models.demos.vggt_omega.reference import golden_io as gio  # noqa: E402
from models.demos.vggt_omega.tt import omega_constants as K  # noqa: E402
from models.demos.vggt_omega.tt import omega_tables as T  # noqa: E402
from models.demos.vggt_omega.tt import placeholder_stage1  # noqa: E402
from models.demos.vggt_omega.tt.ttnn_vggt_omega import FusedConfig, TtVggtOmega  # noqa: E402

DRIVER = os.path.join(_R, "port", "device", "golden_driver.py")


def _load_driver():
    spec = importlib.util.spec_from_file_location("golden_driver_under_test", DRIVER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


gd = _load_driver()

SHADOWED = ("_block", "_ln32", "_register_stage", "_dense_head", "_conv")
PCC64_MIN = 0.999999


class ExactPort(TtVggtOmega):
    """``TtVggtOmega`` whose weight uploads keep fp32 values (as ``test_omega_graph_numeric.ExactPort``)."""

    def _bf16(self, t, shape=None):
        t = t.detach().to(torch.float32)
        if shape is not None:
            t = t.reshape(shape)
        return self.ttnn.from_torch(t.contiguous(), dtype=self.ttnn.bfloat16, layout=self.ttnn.TILE_LAYOUT,
                                    device=self.device)

    def _host_conv_w(self, w):
        return self.ttnn.from_torch(w.detach().to(torch.float32), dtype=self.ttnn.bfloat16)

    def _host_conv_b(self, b):
        if b is None:
            return None
        return self.ttnn.from_torch(b.detach().reshape(1, 1, 1, -1).to(torch.float32), dtype=self.ttnn.bfloat16)


def _need_golden(*cases):
    for kind, S in cases:
        p = gio.case_path(kind, S, "fp32")
        if not os.path.isfile(p):
            pytest.skip(f"golden case not found: {p}")


@pytest.fixture(scope="module")
def port(omega_model):
    torch.set_grad_enabled(False)
    p = ExactPort(omega_model, nt.Device(), FusedConfig({"VGGT_FUSED_LOG": "0"}), ttnn_module=nt,
                  stage1=placeholder_stage1)
    yield p
    p.release()


@pytest.fixture(scope="module")
def targets():
    path = os.path.join(gio.GOLDEN_ROOT, "targets.json")
    if not os.path.isfile(path):
        pytest.skip(f"{path} not found")
    with open(path) as f:
        return json.load(f)["min_over_cases_pcc64"]


def _ctx(port, targets, lines, **kw):
    return gd.Ctx(nt, port.device, port, K, T, metrics, lines.append, targets=targets, **kw)


def _assert_unwrapped(port):
    shadowed = [n for n in SHADOWED if n in vars(port)]
    assert not shadowed, f"wrappers left on the port: {shadowed}"
    assert port.ttnn is nt, "port.ttnn was not restored"


# ---------------------------------------------------------------------------- per-stage cases

STAGE_CASES = [(st, S) for st in ("backbone", "aggregator", "camera", "dense") for S in (1, 2)]
CASE_FIELDS = ("kind", "S", "golden", "status", "timing_valid", "loadavg", "first_call_s", "eager_ms", "eager_ms_all",
               "dispatch_ms_all", "breakdown_ms", "sync_overhead_ms", "repeat_identical", "metrics", "taps", "checks",
               "mem")
BREAKDOWN_KINDS = {"backbone": {"blocks", "final_ln", "glue"}, "aggregator": {"frame", "global", "register", "glue"},
                   "camera": {"trunk", "rest"}, "dense": {"per_frame_ms", "slices"}}
EXPECTED_METRICS = {"backbone": {"bb_norm_patch", "bb_norm_all"},
                    "aggregator": {"cache_04", "cache_11", "cache_17", "cache_23", "camera_and_register_tokens"},
                    "camera": {"pose_enc"}, "dense": {"depth", "depth_conf"}}
TARGETED = {"camera_and_register_tokens", "pose_enc", "depth", "depth_conf"}


@pytest.mark.parametrize("stage,S", STAGE_CASES, ids=[f"{st}-S{S}" for st, S in STAGE_CASES])
def test_run_case_on_numeric_fake(port, targets, stage, S):
    _need_golden(("synthetic", S))
    args = gd.parse_args(["--stage", stage, "--kind", "synthetic", "--S", str(S)])
    data = gd.load_case_inputs(stage, "synthetic", S, K, T, args)
    lines = []
    n_timed, n_instr = (2, 1) if S == 1 else (1, 1)
    t0 = time.perf_counter()
    res = gd.run_case(_ctx(port, targets, lines, n_timed=n_timed, n_instr=n_instr), stage, "synthetic", S, data)
    print(f"[driver] {stage} S={S}: {time.perf_counter() - t0:.1f} s, status {res['status']}")
    _assert_unwrapped(port)
    assert res["status"] == "pass", (res.get("error"), res.get("traceback"), [c for c in res.get("checks", []) if not c["ok"]])
    for f in CASE_FIELDS:
        assert f in res, f"case field {f} missing"
    assert all(c["ok"] for c in res["checks"])
    assert set(res["metrics"]) == EXPECTED_METRICS[stage]
    for name, m in res["metrics"].items():
        assert m["shape_ok"] and m["finite"], (name, m)
        assert m["pcc64"] >= PCC64_MIN, (name, m["pcc64"])
        assert m["pcc"] >= gd.MANDATORY_PCC and m["mandatory_ok"], (name, m["pcc"])
        assert m["mandatory_ok_pcc32"] and m["mandatory_ok_pcc64"] and m["mandatory_reason"] is None, (name, m)
        assert m["mandatory_note"] is None, (name, m)
        for k in ("pcc", "pcc64", "max_abs_diff", "max_abs_ref", "rel", "finite", "shape", "mandatory_ok",
                  "mandatory_note"):
            assert k in m, (name, k)
        if name in TARGETED:
            assert m["target_pcc64"] == targets[name] and m["target_scope"] == gd.TARGET_SCOPE
            assert m["target_ok"] is True          # the fp32-exact fake is above the bf16 target line
        else:
            assert "target_pcc64" not in m
    checked = {c["name"] for c in res["checks"]}
    assert res["fail_reasons"] == [] and all(c["reason"] is None for c in res["checks"])
    for c in res["checks"]:
        if c["name"].endswith(".pcc"):
            assert set(c["value"]) == {"pcc", "pcc64"} and c["threshold"] == gd.MANDATORY_PCC, c
    assert "repeat_identical" in checked
    assert res["repeat_identical"] is True and len(res["repeat_identical_all"]) == n_timed + n_instr + 1
    if stage in ("camera", "dense"):
        assert res["input_intact"] is True and "input_intact" in checked
    else:
        assert "input_intact" not in res
    # timing fields and the instrumented breakdown: kinds + glue == the instrumented total
    assert len(res["eager_ms_all"]) == n_timed and res["eager_ms"] == min(res["eager_ms_all"])
    bd = res["breakdown_ms"]
    assert set(bd) - {"instr_total_all"} == BREAKDOWN_KINDS[stage], bd
    total = min(bd["instr_total_all"])
    parts = sum(v for k, v in bd.items() if k not in ("instr_total_all", "per_frame_ms"))
    if stage == "dense":
        assert len(bd["per_frame_ms"]) == S and res["per_frame_ms"] == bd["per_frame_ms"]
        parts += sum(bd["per_frame_ms"])
        assert set(res["per_frame"]) == {"depth", "depth_pcc64", "depth_conf", "depth_conf_pcc64"}
        assert all(len(v) == S and min(v) >= gd.MANDATORY_PCC for v in res["per_frame"].values())
    assert math.isclose(parts, total, abs_tol=1e-2), (parts, total, bd)
    assert res["sync_overhead_ms"] == pytest.approx(total - res["eager_ms"], abs=1e-3)
    # tap run: the stage's diagnostic tap, compared with the golden
    expected_taps = {"backbone": {"bb_out_prenorm"}, "aggregator": {"reg2_stage_out"}, "camera": set(),
                     "dense": {f"dense_fused.f{s}" for s in range(S)}}[stage]
    assert set(res["taps"]) == expected_taps, res["taps"]
    for name, t in res["taps"].items():
        assert "error" not in t and t["pcc64"] >= PCC64_MIN, (name, t)
    # memory fields (numeric_ttnn.get_memory_view is static: allocated 0)
    mem = res["mem"]
    assert mem["after_warm"]["num_banks"] == 8 and mem["leak_bytes_per_bank"] == 0
    assert mem["sampled_peak_alloc_per_bank"] == 0 and mem["peak_samples"] >= 1
    assert set(mem["end"]) == set(gd.MV4)
    # progress lines the watchdog rule reads
    assert lines[0] == "run 0 warm begin" and lines[1].startswith("run 0 warm end ")
    assert any(ln.startswith(f"run {n_timed + n_instr + 1} tap end") for ln in lines)
    json.dumps(res, default=str)             # JSON-serialisable as written


# ---------------------------------------------------------------------------- wrappers do not change results

def _direct(port, stage, S, data):
    """One unwrapped call of the stage's internal method on fresh inputs -> raw host outputs."""
    rd = lambda t: nt.to_torch(t).float()  # noqa: E731
    if stage == "aggregator":
        port._prepare(S)
        outs = port._aggregator(port._f32(data.inputs["agg_tokens"]), S)
        return [rd(t) for t in outs]
    if stage == "backbone":
        return [rd(port._backbone(port._f32(data.inputs["bb_tokens"])))]
    if stage == "camera":
        return [rd(port._camera_head(port._f32(data.inputs["cam_special"]), S))]
    caches = [port._f32(data.inputs[f"cache_{i:02d}"]) for i in K.CACHE_LAYERS]
    return [rd(t) for t in port._dense_heads(caches, S)]


@pytest.mark.parametrize("stage,S", [("aggregator", 1), ("dense", 2), ("backbone", 1), ("camera", 2)])
def test_wrappers_do_not_change_results(port, targets, stage, S):
    """Unwrapped vs StageClock-wrapped vs TapRecorder-wrapped (every tap read back, the ttnn proxy for
    dense): bit-identical outputs; nothing left on the port afterwards."""
    _need_golden(("synthetic", S))
    args = gd.parse_args(["--stage", stage, "--kind", "synthetic", "--S", str(S)])
    data = gd.load_case_inputs(stage, "synthetic", S, K, T, args)
    ctx = _ctx(port, targets, [], tap_all=True)
    plain = _direct(port, stage, S, data)
    clock = gd.StageClock(nt, port.device)
    clock.install(port, stage)
    try:
        clocked = _direct(port, stage, S, data)
    finally:
        clock.remove()
    _assert_unwrapped(port)
    breakdown = clock.result(1e9)
    if stage == "dense":
        assert len(breakdown["per_frame_ms"]) == S
    else:
        assert sum(v for k, v in breakdown.items() if k not in ("total", "glue", "rest")) > 0, breakdown
    rec = gd.TapRecorder(ctx, stage, data, read_all=True)
    rec.install(port)
    try:
        if stage == "dense":
            assert isinstance(port.ttnn, gd.TapProxy)
        tapped = _direct(port, stage, S, data)
    finally:
        rec.remove()
    _assert_unwrapped(port)
    assert len(plain) == len(clocked) == len(tapped)
    for a, b, c in zip(plain, clocked, tapped):
        assert torch.equal(a, b) and torch.equal(a, c), f"{stage}: a wrapped run changed the result"
    # aggregator: 24 frame + 19 global + 5 register-stage outputs + reg2_stage_out; backbone: 24 + bb_out_prenorm
    n_taps = {"aggregator": 2 * K.DEPTH + 1, "dense": S * len(gd.DENSE_CHAIN), "backbone": K.DEPTH + 1,
              "camera": gd.CAMERA_TRUNK_DEPTH}[stage]
    assert len(rec.taps) == n_taps, sorted(rec.taps)
    assert all("error" not in t for t in rec.taps.values()), rec.taps


@pytest.mark.parametrize("fail_at,where", [(4, "instr"), (6, "tap")])
def test_wrappers_removed_when_the_wrapped_call_raises(port, targets, monkeypatch, fail_at, where):
    """Backbone S=1 with 2 timed + 2 instr runs: the class method ``_ln32`` raises on its ``fail_at``-th
    call (run 0 = call 1), i.e. inside the first instrumented run (run 3) or inside the tap run (run 5);
    run_case records the error and no wrapper stays on the port."""
    _need_golden(("synthetic", 1))
    args = gd.parse_args(["--stage", "backbone", "--kind", "synthetic", "--S", "1"])
    data = gd.load_case_inputs("backbone", "synthetic", 1, K, T, args)
    orig = TtVggtOmega._ln32
    calls = []

    def failing_ln32(self, *a, **kw):
        calls.append(1)
        if len(calls) == fail_at:
            raise RuntimeError("injected failure")
        return orig(self, *a, **kw)

    monkeypatch.setattr(ExactPort, "_ln32", failing_ln32)
    lines = []
    res = gd.run_case(_ctx(port, targets, lines, n_timed=2, n_instr=2), "backbone", "synthetic", 1, data)
    monkeypatch.undo()
    _assert_unwrapped(port)
    assert res["status"] == "error" and "injected failure" in res["error"], res.get("error")
    assert "Traceback" in res["traceback"]
    fail_run = {"instr": "run 3 instr begin", "tap": "run 5 tap begin"}[where]
    assert lines[-2] == fail_run and lines[-1].startswith("case synthetic S=1 ERROR"), lines[-3:]


def test_dense_tap_proxy_restored_on_error(port, targets, monkeypatch):
    _need_golden(("synthetic", 1))
    args = gd.parse_args(["--stage", "dense", "--kind", "synthetic", "--S", "1"])
    data = gd.load_case_inputs("dense", "synthetic", 1, K, T, args)
    orig = TtVggtOmega._dense_head
    calls = []

    def failing_head(self, *a, **kw):
        calls.append(1)
        if len(calls) == 4:          # run 0, 1 timed, 1 instr -> the 4th call is the tap run
            raise RuntimeError("injected dense failure")
        return orig(self, *a, **kw)

    monkeypatch.setattr(ExactPort, "_dense_head", failing_head)
    res = gd.run_case(_ctx(port, targets, [], n_timed=1, n_instr=1), "dense", "synthetic", 1, data)
    monkeypatch.undo()
    _assert_unwrapped(port)
    assert res["status"] == "error" and "injected dense failure" in res["error"]


# ---------------------------------------------------------------------------- block stage on temporary hook dumps

def _save_hook(root, tag, kind, S, module, x, y):
    d = os.path.join(root, tag, f"{kind}_S{S}_fp32")
    os.makedirs(d, exist_ok=True)
    torch.save({"calls": [{"args": [x.detach().float().contiguous()], "kwargs": {}, "out": y.detach().float().contiguous()}],
                "meta": {"module": module, "created_by": "test_golden_driver_host (upstream CPU fp32)"}},
               os.path.join(d, f"{module}.pt"))


@pytest.fixture(scope="module")
def hook_dumps(omega_model, tmp_path_factory):
    """Hook dumps in the hook_dump.py format: blocks.0 / frame_blocks.0 inputs are the golden tensors
    (the driver's sanity check needs bit equality), outputs from the upstream CPU modules."""
    root = str(tmp_path_factory.mktemp("hooks"))
    tag = "drvtest"
    m = omega_model
    agg, pe = m.aggregator, m.aggregator.patch_embed
    with torch.no_grad():
        for S in (1, 2):
            path = gio.case_path("synthetic", S, "fp32")
            if not os.path.isfile(path):
                continue
            g = gio.load_case("synthetic", S, "fp32", keys=("bb_tokens_in", "agg_tokens_in", "reg2_block_in",
                                                            "reg2_block_out", "camera_and_register_tokens"), mmap=False)
            x = g["bb_tokens_in"].float()
            _save_hook(root, tag, "synthetic", S, "aggregator.patch_embed.blocks.0", x,
                       pe.blocks[0](x, pe.rope_embed(H=K.GRID_H, W=K.GRID_W)))
            x = g["agg_tokens_in"].float()
            f0 = agg.frame_blocks[0](x, agg.rope_embed(H=K.GRID_H, W=K.GRID_W))
            _save_hook(root, tag, "synthetic", S, "aggregator.frame_blocks.0", x, f0)
            xg = f0.reshape(1, S * K.AGG_TOKENS, K.EMBED_DIM)
            _save_hook(root, tag, "synthetic", S, "aggregator.inter_frame_blocks.0", xg, agg.inter_frame_blocks[0](xg, None))
            _save_hook(root, tag, "synthetic", S, "aggregator.inter_frame_blocks.2", g["reg2_block_in"], g["reg2_block_out"])
            ch = m.camera_head
            xc = ch.token_norm(g["camera_and_register_tokens"].float()).reshape(1, S * K.AGG_N_SPECIAL, -1)
            _save_hook(root, tag, "synthetic", S, "camera_head.trunk.0", xc, ch.trunk[0](xc, None))
    return root, tag


@pytest.mark.parametrize("S", [1, 2])
def test_block_stage_on_hook_dumps(port, targets, hook_dumps, S):
    _need_golden(("synthetic", S))
    root, tag = hook_dumps
    rows = []
    for kinds, index in (("backbone,frame,inter,camera", "0"), ("inter", "2")):
        args = gd.parse_args(["--stage", "block", "--block-kind", kinds, "--index", index, "--hook-tag", tag,
                              "--kind", "synthetic", "--S", str(S)])
        args.hook_root = root
        data = gd.load_case_inputs("block", "synthetic", S, K, T, args)
        assert data.sanity.get("aggregator.frame_blocks.0", {}).get("max_abs_diff") == 0.0
        res = gd.run_case(_ctx(port, targets, []), "block", "synthetic", S, data)
        _assert_unwrapped(port)
        assert res["status"] == "pass", (res.get("error"), res.get("traceback"))
        assert all(c["ok"] for c in res["checks"])
        assert res["first_divergence"].get("none", "").startswith("no diverging block"), res["first_divergence"]
        rows += res["blocks"]
    assert [(r["kind"], r["index"], r["position"]) for r in rows] == [
        ("backbone", 0, 0), ("frame", 0, 0), ("inter", 0, 1), ("camera", 0, 0), ("inter", 2, 5)]
    for r in rows:
        assert r["repeat_identical"] and r["finite"] and r["shape_ok"], r
        assert r["pcc64"] >= PCC64_MIN and r["delta_pcc64"] >= PCC64_MIN, (r["module"], r["pcc64"], r["delta_pcc64"])
        assert r["e"] == pytest.approx(1 - r["delta_pcc64"])


def test_block_stage_refuses_inconsistent_hook_dump(port, hook_dumps, tmp_path):
    _need_golden(("synthetic", 1))
    root, tag = hook_dumps
    src = os.path.join(root, tag, "synthetic_S1_fp32")
    dst = tmp_path / "bad" / "synthetic_S1_fp32"
    dst.mkdir(parents=True)
    for name in os.listdir(src):
        c = torch.load(os.path.join(src, name), weights_only=True)
        if name == "aggregator.frame_blocks.0.pt":
            c["calls"][0]["args"][0] = c["calls"][0]["args"][0] + 1e-6      # not the golden's forward
        torch.save(c, str(dst / name))
    args = gd.parse_args(["--stage", "block", "--block-kind", "frame", "--index", "0", "--hook-tag", "bad",
                          "--kind", "synthetic", "--S", "1"])
    args.hook_root = str(tmp_path)
    with pytest.raises(gd.Refusal, match="not the golden's forward"):
        gd.load_case_inputs("block", "synthetic", 1, K, T, args)
    args = gd.parse_args(["--stage", "block", "--block-kind", "backbone", "--index", "5", "--hook-tag", tag,
                          "--kind", "synthetic", "--S", "1"])
    args.hook_root = root
    with pytest.raises(gd.Refusal, match="hook dump missing"):
        gd.load_case_inputs("block", "synthetic", 1, K, T, args)


@pytest.fixture(scope="module")
def chain_dumps(omega_model, tmp_path_factory):
    """--tap-all dumps for synthetic S=1 in the hook_dump.py format (its ``Recorder``), from the upstream
    CPU modules driven by golden inputs: the 24 backbone blocks from ``bb_tokens_in``, the 24 frame +
    inter-frame blocks through the upstream ``_run_frame_block`` / ``_run_inter_frame_attention_block`` from
    ``agg_tokens_in``, the 4 camera trunk blocks, and the dense head scratch modules
    (``DenseHead._forward_impl`` on the golden cache layers)."""
    from models.demos.vggt_omega.reference.hook_dump import Recorder

    _need_golden(("synthetic", 1))
    root = str(tmp_path_factory.mktemp("chain_hooks"))
    tag, S = "chain", 1
    m = omega_model
    agg, pe, ch, dh = m.aggregator, m.aggregator.patch_embed, m.camera_head, m.dense_head
    g = gio.load_case("synthetic", S, "fp32", mmap=False)
    named = dict(m.named_modules())
    modules = ([f"aggregator.patch_embed.blocks.{i}" for i in range(K.DEPTH)]
               + [f"aggregator.frame_blocks.{i}" for i in range(K.DEPTH)]
               + [f"aggregator.inter_frame_blocks.{i}" for i in range(K.DEPTH)]
               + [f"camera_head.trunk.{i}" for i in range(gd.CAMERA_TRUNK_DEPTH)]
               + [f"dense_head.scratch.{n}" for n in gd.DENSE_CHAIN[:-1]])
    recs = {name: Recorder(named[name], "both") for name in modules}
    try:
        with torch.no_grad():
            x = g["bb_tokens_in"].float()
            sincos = pe.rope_embed(H=K.GRID_H, W=K.GRID_W)
            for blk in pe.blocks:
                x = blk(x, sincos)
            P, C = K.AGG_TOKENS, K.EMBED_DIM
            tokens, rope = g["agg_tokens_in"].float(), agg.rope_embed(H=K.GRID_H, W=K.GRID_W)
            for i in range(K.DEPTH):
                tokens, _ = agg._run_frame_block(tokens, 1, S, P, C, i, rope)
                tokens = agg._run_inter_frame_attention_block(tokens, 1, S, P, C, i, agg.inter_frame_attention_types[i])
            xc = ch.token_norm(g["camera_and_register_tokens"].float()).reshape(1, S * K.AGG_N_SPECIAL, -1)
            for blk in ch.trunk:
                xc = blk(xc, None)
            caches = [None] * K.DEPTH
            for i in K.CACHE_LAYERS:
                caches[i] = g[f"cache_{i:02d}"].float().reshape(1, S, P, -1)
            dh._forward_impl(caches, g["images"].float(), K.AGG_N_SPECIAL)
    finally:
        for r in recs.values():
            r.remove()
    d = os.path.join(root, tag, f"synthetic_S{S}_fp32")
    os.makedirs(d)
    for name, r in recs.items():
        torch.save({"calls": r.calls, "meta": {"module": name, "created_by": "test_golden_driver_host chain"}},
                   os.path.join(d, f"{name}.pt"))
    return root, tag


@pytest.mark.parametrize("stage,n_chain", [("backbone", K.DEPTH), ("aggregator", 2 * K.DEPTH),
                                           ("camera", gd.CAMERA_TRUNK_DEPTH), ("dense", len(gd.DENSE_CHAIN))])
def test_tap_all_chain_on_hook_dumps(port, targets, chain_dumps, stage, n_chain):
    root, tag = chain_dumps
    args = gd.parse_args(["--stage", stage, "--kind", "synthetic", "--S", "1", "--tap-all", "--hook-tag", tag])
    args.hook_root = root
    data = gd.load_case_inputs(stage, "synthetic", 1, K, T, args)
    res = gd.run_case(_ctx(port, targets, [], tap_all=True, n_timed=1, n_instr=0), stage, "synthetic", 1, data)
    _assert_unwrapped(port)
    assert res["status"] == "pass", (res.get("error"), res.get("traceback"))
    chain = res["chained"]
    assert len(chain) == n_chain and [c["position"] for c in chain] == list(range(n_chain)), chain
    bad = {k: v for k, v in res["taps"].items() if "error" in v or not v["pcc64"] >= PCC64_MIN}
    assert not bad, bad
    fd = res["first_divergence"]
    assert ("none" in fd or "position" in fd) and fd["thresholds"]["factor"] == gd.DIVERGE_FACTOR
    if stage in ("backbone", "aggregator"):
        assert res["hook_sanity"][{"backbone": "aggregator.patch_embed.blocks.0",
                                   "aggregator": "aggregator.frame_blocks.0"}[stage]]["max_abs_diff"] == 0.0


# ---------------------------------------------------------------------------- smaller pieces

def test_run_smoke_and_memory_view_on_fake():
    r = gd.run_smoke(nt, nt.Device())
    assert r == {"fp32_add_exact": True, "fp32_add_max_abs": 0.0, "bf16_add_max_abs": 0.0, "ok": True}
    mv = gd.memory_view(nt, nt.Device(), gd.MV4)
    assert set(mv) == set(gd.MV4) and all("error" not in v for v in mv.values())
    assert mv["DRAM"] == {"num_banks": 8, "total_bytes_per_bank": 3882 << 20, "allocated_bytes_per_bank": 0,
                          "free_bytes_per_bank": 3882 << 20, "largest_free_block_bytes_per_bank": 3882 << 20}

    class NoView:
        BufferType = nt.BufferType

        def get_memory_view(self, dev, bt):
            raise RuntimeError("no view")
    assert gd.memory_view(NoView(), None) == {"DRAM": {"error": "RuntimeError: no view"}}


def test_compare_and_target_fields():
    a = torch.randn(2, 677, 8, generator=torch.Generator().manual_seed(1))
    m = gd.compare("x", a, a, rows=range(5, 677), target_key="pose_enc", targets={"pose_enc": 0.9999}, metrics=metrics)
    assert m["shape"] == [2, 672, 8] and m["pcc64"] == pytest.approx(1.0) and m["mandatory_ok"]
    assert m["mandatory_ok_pcc32"] and m["mandatory_ok_pcc64"] and m["mandatory_reason"] is None
    assert m["mandatory_note"] is None
    assert m["target_ok"] is True and m["target_pcc64"] == 0.9999 and m["max_abs_diff"] == 0.0
    bad = a.clone()
    bad[0, 0, 0] = float("nan")
    m = gd.compare("x", bad, a, metrics=metrics)
    assert not m["finite"] and not m["mandatory_ok"] and m["mandatory_reason"] == "non-finite output"
    assert not m["mandatory_ok_pcc32"] and not m["mandatory_ok_pcc64"]          # nan compares False
    assert m["mandatory_note"] is None
    m = gd.compare("x", a[:, :10], a, metrics=metrics)
    assert not m["shape_ok"] and m["pcc"] is None and not m["mandatory_ok"] and m["mandatory_reason"] == "shape mismatch"
    assert m["mandatory_note"] is None


class _Metrics:
    """metrics stand-in returning fixed pcc / pcc64 values (to force each mandatory-line outcome)."""

    def __init__(self, p32=None, p64=None):
        self.p32, self.p64 = p32, p64

    def pcc(self, a, b):
        return metrics.pcc(a, b) if self.p32 is None else self.p32

    def pcc64(self, a, b):
        return metrics.pcc64(a, b) if self.p64 is None else self.p64


def test_mandatory_line_is_judged_by_float64_only():
    """User decision 2026-12-06: ``pcc64 >= 0.99`` alone judges the mandatory line; the float32 ``pcc`` is
    recorded and a split across 0.99 is noted, never failed on.  Real split: 8.4M elements with an offset
    and sparse spikes, true (float64) PCC 0.98965 -- the float32 ``metrics.pcc`` reads 0.9918-0.9920 (1 and
    12 threads), i.e. above the line: the driver fails it (float64 below) and notes the split."""
    g = torch.Generator().manual_seed(1)
    n = 1 << 23
    ref = torch.randn(n, generator=g) * 0.5 + 3.0
    ref[::97] += 40.0
    got = ref + 0.145 * ref.std() * torch.randn(n, generator=g)
    m = gd.compare("big", got.reshape(1, n), ref.reshape(1, n), metrics=metrics)
    assert m["pcc"] >= gd.MANDATORY_PCC > m["pcc64"], (m["pcc"], m["pcc64"])        # the float32 bias
    assert m["mandatory_ok_pcc32"] and not m["mandatory_ok_pcc64"] and not m["mandatory_ok"]
    assert m["mandatory_reason"] == gd.MANDATORY_BELOW == "mandatory line: float64 PCC below 0.99"
    assert m["mandatory_note"] == gd.MANDATORY_SPLIT_NOTE
    assert not hasattr(gd, "MANDATORY_DISAGREE"), "a float32/float64 split is no longer a failure reason"
    x = torch.randn(4, 8, generator=g)
    m = gd.compare("x", x, x, metrics=_Metrics(0.98, 0.995))                            # only float64 above: passes
    assert m["mandatory_ok"] and m["mandatory_reason"] is None and m["mandatory_note"] == gd.MANDATORY_SPLIT_NOTE
    assert not m["mandatory_ok_pcc32"] and m["mandatory_ok_pcc64"]
    m = gd.compare("x", x, x, metrics=_Metrics(0.995, 0.989))                           # only float32 above: fails
    assert not m["mandatory_ok"] and m["mandatory_reason"] == gd.MANDATORY_BELOW
    assert m["mandatory_note"] == gd.MANDATORY_SPLIT_NOTE
    m = gd.compare("x", x, x, metrics=_Metrics(0.98, 0.97))                             # both below
    assert not m["mandatory_ok"] and m["mandatory_reason"] == gd.MANDATORY_BELOW and m["mandatory_note"] is None
    m = gd.compare("x", x, x, metrics=_Metrics(0.99, 0.99))                             # the line itself passes
    assert m["mandatory_ok"] and m["mandatory_reason"] is None and m["mandatory_note"] is None
    m = gd.compare("x", x, x, metrics=_Metrics(0.97, 0.99))                             # float64 on the line passes
    assert m["mandatory_ok"] and m["mandatory_note"] == gd.MANDATORY_SPLIT_NOTE


def test_case_judged_by_float64_and_split_noted(port, targets, tmp_path, capsys):
    """Camera cases on the numeric fake with one metric forced.  float64 forced to 0.985 (float32 real, ~1):
    the case fails with the float64 reason, rc 1, the next case is skipped, the JSON and the progress line
    carry the reason, the metric carries the split note.  float32 forced to 0.98 (float64 real, ~1): the case
    passes, rc 0, the split is only noted."""
    _need_golden(("synthetic", 1), ("synthetic", 2))
    args = gd.parse_args(["--stage", "camera", "--kind", "synthetic", "--S", "1,2"])
    cases = {("synthetic", S): gd.load_case_inputs("camera", "synthetic", S, K, T, args) for S in (1, 2)}
    prog = gd.Progress()
    ctx = gd.Ctx(nt, port.device, port, K, T, _Metrics(None, 0.985), prog.log, targets=targets, n_timed=1, n_instr=1)
    report = {"cases": []}
    out = tmp_path / "r.json"
    rc = gd._run_cases(ctx, args, cases, report, str(out), prog)
    _assert_unwrapped(port)
    assert rc == 1
    first, second = report["cases"]
    assert first["status"] == "fail" and first["fail_reasons"] == [gd.MANDATORY_BELOW], first["fail_reasons"]
    bad = [c for c in first["checks"] if not c["ok"]]
    assert [c["name"] for c in bad] == ["pose_enc.pcc"] and bad[0]["value"]["pcc64"] == 0.985
    pe = first["metrics"]["pose_enc"]
    assert pe["mandatory_ok_pcc32"] and not pe["mandatory_ok_pcc64"] and pe["mandatory_note"] == gd.MANDATORY_SPLIT_NOTE
    assert second == {"kind": "synthetic", "S": 2, "status": "skipped"}
    saved = json.loads(out.read_text())["cases"][0]
    assert saved["fail_reasons"] == [gd.MANDATORY_BELOW]
    assert saved["metrics"]["pose_enc"]["mandatory_note"] == gd.MANDATORY_SPLIT_NOTE
    assert f"case synthetic S=1 end status=fail reasons=['{gd.MANDATORY_BELOW}']" in capsys.readouterr().out

    args1 = gd.parse_args(["--stage", "camera", "--kind", "synthetic", "--S", "1"])
    cases1 = {("synthetic", 1): gd.load_case_inputs("camera", "synthetic", 1, K, T, args1)}   # _run_cases drops used inputs
    ctx = gd.Ctx(nt, port.device, port, K, T, _Metrics(0.98, None), prog.log, targets=targets, n_timed=1, n_instr=1)
    report = {"cases": []}
    rc = gd._run_cases(ctx, args1, cases1, report, str(tmp_path / "r1.json"), prog)
    _assert_unwrapped(port)
    assert rc == 0
    (only,) = report["cases"]
    assert only["status"] == "pass" and only["fail_reasons"] == [], only.get("fail_reasons")
    pe = only["metrics"]["pose_enc"]
    assert pe["mandatory_ok"] and not pe["mandatory_ok_pcc32"] and pe["mandatory_ok_pcc64"]
    assert pe["mandatory_note"] == gd.MANDATORY_SPLIT_NOTE and pe["mandatory_reason"] is None


def test_first_divergence_rules():
    rows = [{"position": p, "module": f"m{p}", "kind": "frame", "index": p, "pcc": 0.9999, "finite": True,
             "e": 1e-6} for p in range(6)]
    assert gd.first_divergence(rows)["none"].startswith("no diverging block")
    exact = [dict(r, kind=f"k{r['position']}", e=-2e-14) for r in rows]     # 1 - pcc64 < 0 by rounding
    assert gd.first_divergence(exact)["none"].startswith("no diverging block")
    rows[3]["e"] = 5e-5                                  # 50 x the median
    fd = gd.first_divergence(rows)
    assert (fd["position"], fd["module"]) == (3, "m3") and "median" in fd["rule"]
    rows[1]["pcc"] = 0.99                                # an earlier position wins
    assert gd.first_divergence(rows)["position"] == 1
    chained = [{"name": f"t{p}", "position": p, "frame": None, "pcc": 0.9999, "pcc64": 1 - c}
               for p, c in enumerate((1e-6, 2e-6, 3e-6, 1e-4, 1.1e-4))]
    fd = gd.first_divergence([], chained)
    assert fd["none"] == "glue at 3" and fd["position"] == 3
    smooth = [dict(c, pcc64=1 - 1e-6 * (p + 1)) for p, c in enumerate(chained)]
    assert gd.first_divergence([], smooth)["none"] == "accumulation"
    dense = [{"name": f"{n}.f{f}", "position": p, "frame": f, "pcc": 0.998 if (f, p) == (1, 6) else 0.99999,
              "pcc64": 0.99999} for f in (0, 1) for p, n in enumerate(gd.DENSE_CHAIN)]
    fd = gd.first_divergence([], dense, dense=True)
    assert (fd["frame"], fd["position"]) == (1, 6) and "pcc" in fd["rule"]


def test_write_json_is_atomic(tmp_path):
    p = tmp_path / "r.json"
    gd.write_json(str(p), {"a": 1, "x": float("inf")})
    gd.write_json(str(p), {"a": 2})
    assert json.loads(p.read_text()) == {"a": 2} and not (tmp_path / "r.json.tmp").exists()


def test_report_header_and_no_trace_code():
    """Every JSON is built from the one report dict that carries the stage-1 label; the driver touches no
    trace API and none of the port's capturing entry points (``warm``, ``_capture``, ``__call__``)."""
    import ast

    assert gd.STAGE1_LABEL == "placeholder (자리 구현 기준)"
    src = open(DRIVER, encoding="utf-8").read()
    assert src.count('"stage1": STAGE1_LABEL') == 1 and src.count("write_json(out_path, report)") >= 3
    tree = ast.parse(src)
    attrs = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    forbidden = {"begin_trace_capture", "end_trace_capture", "execute_trace", "release_trace", "capture_trace",
                 "_capture", "_eager_warm", "warm", "_capturing", "_graph", "_release_trace", "mark_corruptible"}
    assert not (attrs | names) & forbidden, (attrs | names) & forbidden
    called_ports = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                    and n.func.id == "port"]
    assert not called_ports, "port(...) would run the traced forward"
    # the ttnn calls the driver issues itself (uploads go through port._f32; from_torch / add: smoke only).
    # TapProxy is skipped: it only forwards the port's own add / linear calls unchanged.
    def ttnn_receiver(v):
        return (isinstance(v, ast.Name) and v.id == "ttnn") or (isinstance(v, ast.Attribute) and v.attr in ("ttnn", "_ttnn"))

    nodes = [n for top in tree.body if not (isinstance(top, ast.ClassDef) and top.name == "TapProxy")
             for n in ast.walk(top)]
    ttnn_calls = {n.func.attr for n in nodes if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                  and ttnn_receiver(n.func.value)}
    assert ttnn_calls == {"synchronize_device", "to_torch", "deallocate", "get_memory_view", "open_device",
                          "close_device", "from_torch", "add"}, ttnn_calls
    smoke = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run_smoke")
    in_smoke = {n.func.attr for n in ast.walk(smoke) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and ttnn_receiver(n.func.value)}
    others = {n.func.attr for top in tree.body if top is not smoke and not (isinstance(top, ast.ClassDef) and top.name == "TapProxy")
              for n in ast.walk(top) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and ttnn_receiver(n.func.value)}
    assert {"from_torch", "add"} <= in_smoke and not {"from_torch", "add"} & others, (in_smoke, others)


@pytest.mark.parametrize("argv", [
    ["--stage", "block", "--index", "0", "--hook-tag", "t"],                       # no --block-kind
    ["--stage", "block", "--block-kind", "frame", "--index", "0"],                  # no --hook-tag
    ["--stage", "block", "--block-kind", "frame", "--index", "0", "--hook-tag", "t"],   # two kinds (default)
    ["--stage", "backbone", "--tap-all"],                                           # --tap-all without --hook-tag
    ["--stage", "smoke", "--tap-all", "--hook-tag", "t"],
    ["--stage", "backbone", "--index", "1"],
    ["--stage", "backbone", "--hook-tag", "t"],
    ["--stage", "backbone", "--S", "5"],
    ["--stage", "backbone", "--S", "1,1"],
    ["--stage", "backbone", "--kind", "photo"],
    ["--stage", "bogus"],
])
def test_parse_args_rejects(argv, capsys):
    with pytest.raises(SystemExit) as e:
        gd.parse_args(argv)
    assert e.value.code == 2


def test_parse_args_defaults_and_order():
    a = gd.parse_args(["--stage", "aggregator", "--S", "4,1,3"])
    assert a.kinds == ["synthetic", "real"] and a.S_list == [1, 3, 4] and not a.keep_going and a.hook_root is None
    b = gd.parse_args(["--stage", "block", "--block-kind", "frame,inter", "--index", "3,1", "--hook-tag", "t",
                       "--kind", "real", "--S", "4"])
    assert b.block_kinds == ["frame", "inter"] and b.indices == [1, 3]


def test_refuse_reason_and_check_guarded(tmp_path, monkeypatch):
    assert gd.refuse_reason({"PATH": "/bin"}) is None
    assert "VGGT_FUSED_" in gd.refuse_reason({"VGGT_FUSED_ATTN": ""})
    for k in gd.REFUSED_ENV:
        assert k in gd.refuse_reason({k: "1"})
        assert gd.refuse_reason({k: ""}) is None
    lock = tmp_path / "BOARD.lock"
    monkeypatch.delenv("BOARD_LOCK_PID", raising=False)
    assert "BOARD_LOCK_PID unset" in gd.check_guarded(str(lock))
    monkeypatch.setenv("BOARD_LOCK_PID", str(os.getppid()))
    assert "missing" in gd.check_guarded(str(lock))
    lock.write_text(f"owner=user pid={os.getppid() + 1} start=x cmd=y\n")   # never our parent (which may be pid 1)
    assert "is not held by" in gd.check_guarded(str(lock))
    lock.write_text(f"owner=agent pid={os.getppid()} start=x cmd=y\nSTALLED 2026 pid=1 reason=limit\n")
    assert "STALLED" in gd.check_guarded(str(lock))
    lock.write_text(f"owner=agent pid={os.getppid()} start=x cmd=y\nORPHANED 2026 pid=7 runner=1 ...\n")
    assert "ORPHANED mark" in gd.check_guarded(str(lock))
    lock.write_text(f"owner=agent pid={os.getppid()} start=x cmd=y\n")
    assert gd.check_guarded(str(lock)) is None
    monkeypatch.setenv("BOARD_LOCK_PID", str(os.getpid()))           # held, but not our parent
    lock.write_text(f"owner=agent pid={os.getpid()} start=x cmd=y\n")
    assert "parent pid" in gd.check_guarded(str(lock))


class _TtnnStandIn:
    """``sys.modules["ttnn"]`` for one test: ``numeric_ttnn`` plus ``CONFIG`` and open/close bookkeeping; the
    watchdog's SIGINT arrives inside ``open_device`` after the device is open, before the call returns."""

    def __init__(self):
        self.CONFIG = type("Config", (), {})()
        self.opened, self.closed = [], []

    def __getattr__(self, name):
        return getattr(nt, name)

    def open_device(self, **kw):
        dev = nt.Device()
        self.opened.append(dev)
        signal.raise_signal(signal.SIGINT)
        return dev

    def close_device(self, dev):
        self.closed.append(dev)


def test_main_sigint_during_open_device_still_closes(tmp_path, monkeypatch, capsys):
    """2026-12-06: a SIGINT during the C++ ``open_device`` used to be raised before ``dev`` was bound, so
    ``finally`` skipped ``close_device``.  ``main(--stage smoke)`` in this process with the guard satisfied
    (lock in tmp, ``BOARD_LOCK_PID`` = our parent), the GPU check stubbed and a stand-in ``ttnn`` (never the
    real one): rc 130, ``interrupted``, the opened device closed, nothing run on it."""
    ppid = os.getppid()
    lock = tmp_path / "BOARD.lock"
    lock.write_text(f"owner=hosttest pid={ppid} start=2026-12-06T23:00:00+09:00 cmd=port/device/golden_driver.py\n")
    monkeypatch.setattr(gd, "LOCK", str(lock))
    monkeypatch.setattr(gd, "gpu_compute_apps", lambda: ([], None))
    monkeypatch.setattr(gd, "allow_ptrace", lambda: None)
    monkeypatch.setenv("BOARD_LOCK_PID", str(ppid))
    for k in [k for k in os.environ if k.startswith("VGGT_FUSED_") or k in gd.REFUSED_ENV]:
        monkeypatch.delenv(k)
    t = _TtnnStandIn()
    monkeypatch.setitem(sys.modules, "ttnn", t)
    out = tmp_path / "r.json"
    saved = signal.getsignal(signal.SIGINT)
    try:
        rc = gd.main(["--stage", "smoke", "--out", str(out)])
        assert signal.getsignal(signal.SIGINT) == signal.SIG_IGN      # the clean-up ignores SIGINT
    finally:
        signal.signal(signal.SIGINT, saved)
    log = capsys.readouterr().out
    assert rc == 130, log
    assert len(t.opened) == 1 and t.closed == t.opened, (t.opened, t.closed)
    assert "KeyboardInterrupt (watchdog SIGINT): closing the device" in log and "device closed" in log
    report = json.loads(out.read_text())
    assert report["interrupted"] is True and report["exit_code"] == 130 and "device" not in report
    assert "op" not in report and "cleanup_errors" not in report


# ---------------------------------------------------------------------------- main() refusals in a subprocess

_SUBPROCESS = r"""
import importlib.abc, importlib.util, sys
class _NoTtnn(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name == "ttnn" or name.startswith("ttnn."):
            raise ImportError("test guard: import ttnn attempted")
        return None
sys.meta_path.insert(0, _NoTtnn())
spec = importlib.util.spec_from_file_location("golden_driver", sys.argv[1])
gd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gd)
if sys.argv[2] != "-":
    gd.LOCK = sys.argv[2]
try:
    rc = gd.main(sys.argv[3:])
except SystemExit as e:
    rc = e.code
print("TTNN_IMPORTED", "ttnn" in sys.modules)
sys.exit(rc)
"""


def _run_main(argv, lock="-", env_extra=None):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("BOARD_", "VGGT_", "STAGE1_")) and k not in gd.REFUSED_ENV}
    env.update(env_extra or {})
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    p = subprocess.run([sys.executable, "-c", _SUBPROCESS, DRIVER, lock, *argv], capture_output=True, text=True,
                       env=env, timeout=120, cwd=_R)
    return p.returncode, p.stdout + p.stderr


def _lock(tmp_path, text):
    p = tmp_path / "BOARD.lock"
    p.write_text(text)
    return str(p)


@pytest.mark.parametrize("case", ["no_lock_env", "lock_missing", "lock_not_ours", "stalled", "orphaned", "not_parent",
                                  "fused", "board_tt_smi", "board_lock_file", "trace_region", "bad_args"])
def test_main_refuses_before_importing_ttnn(tmp_path, case):
    me = str(os.getpid())                       # the subprocess's parent
    held = f"owner=agent-P23 pid={me} start=2026-12-06T20:00:00+09:00 cmd=port/device/golden_driver.py\n"
    argv = ["--stage", "backbone", "--kind", "synthetic", "--S", "1"]
    lock, env, expect = "-", {}, None
    if case == "no_lock_env":
        expect = "BOARD_LOCK_PID unset"
    elif case == "lock_missing":
        lock, env, expect = str(tmp_path / "absent.lock"), {"BOARD_LOCK_PID": me}, "missing although"
    elif case == "lock_not_ours":
        lock = _lock(tmp_path, "owner=user pid=4242 start=x cmd=y\n")
        env, expect = {"BOARD_LOCK_PID": me}, "is not held by pid"
    elif case == "stalled":
        lock = _lock(tmp_path, held + f"STALLED 2026-12-06T20:10:00+09:00 pid=1 reason=limit\n")
        env, expect = {"BOARD_LOCK_PID": me}, "STALLED mark"
    elif case == "orphaned":
        lock = _lock(tmp_path, held + "ORPHANED 2026-12-06T20:10:00+09:00 pid=5 runner=4 the runner exited\n")
        env, expect = {"BOARD_LOCK_PID": me}, "ORPHANED mark"
    elif case == "not_parent":
        lock = _lock(tmp_path, "owner=agent pid=1 start=x cmd=y\n")
        env, expect = {"BOARD_LOCK_PID": "1"}, "parent pid"
    elif case == "fused":
        lock = _lock(tmp_path, held)
        env, expect = {"BOARD_LOCK_PID": me, "VGGT_FUSED_ATTN": "sdpa"}, "VGGT_FUSED_* set"
    elif case == "board_tt_smi":
        lock = _lock(tmp_path, held)
        env, expect = {"BOARD_LOCK_PID": me, "BOARD_TT_SMI": "/bin/true"}, "BOARD_TT_SMI"
    elif case == "board_lock_file":
        lock = _lock(tmp_path, held)
        env, expect = {"BOARD_LOCK_PID": me, "BOARD_LOCK_FILE": lock}, "BOARD_LOCK_FILE"
    elif case == "trace_region":
        lock = _lock(tmp_path, held)
        env, expect = {"BOARD_LOCK_PID": me, "VGGT_TRACE_REGION_MB": "512"}, "VGGT_TRACE_REGION_MB"
    else:
        argv, expect = ["--stage", "block", "--block-kind", "frame"], "--stage block needs"
    rc, out = _run_main(argv, lock, env)
    assert rc == 2, out
    assert expect in out, out
    assert "TTNN_IMPORTED False" in out, out


def test_help_does_not_import_ttnn():
    rc, out = _run_main(["--help"])
    assert rc == 0 and "--stage" in out and "TTNN_IMPORTED False" in out, out


def test_no_real_ttnn_in_this_process():
    assert "ttnn" not in sys.modules, "the driver host tests must not import the real ttnn"
