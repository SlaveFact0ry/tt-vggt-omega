# Derived from changh95/tt-vggt @51e97e7, models/tests/test_fused_graph_dryrun.py (Apache-2.0; see NOTICE, third_party/APACHE-2.0.txt).
# Modified (수정함) for VGGT-Omega in tt-vggt-omega.
"""Dry run of the whole ``TtVggtOmega`` device graph on the shape fake ``fake_ttnn`` (shape rules,
use-after-free and leak tracking, bypass counters).  No ttnn, no device, no numerics: it proves
the Python control flow, every op's shape/dtype plumbing at 336x512 for S = 1..4 in both token
orders, the per-S trace bookkeeping, the golden-injection entry points and the host tail.

Needs the upstream ``vggt_omega`` package (``conftest.py`` puts ``OMEGA_UPSTREAM`` on
``sys.path``); the model is a random-initialised ``VGGTOmega()`` (no checkpoint, ~4.6 GB host
RAM).  The device class receives ``fake_ttnn`` by injection; the real ``ttnn`` is never imported.
"""
from __future__ import annotations

import os
import sys
import time

_R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_UPSTREAM = os.environ.get("OMEGA_UPSTREAM") or os.path.join(_R, "vggt-omega")
for _p in (_TESTS_DIR, _UPSTREAM, _R):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest  # noqa: E402
import torch  # noqa: E402

import fake_ttnn as fake  # noqa: E402
from models.demos.vggt_omega.tt import omega_constants as K  # noqa: E402
from models.demos.vggt_omega.tt.ttnn_vggt_omega import PROGRAM_CONFIG_STAGES, FusedConfig, TtVggtOmega  # noqa: E402

S_ALL = K.S_VALUES
ORDERS = K.TOKEN_ORDERS
_MODEL = None
_EAGER = {}      # order -> cached TRACE=off wrapper


def _model():
    global _MODEL
    if _MODEL is None:
        import warnings

        from vggt_omega.models import VGGTOmega

        torch.manual_seed(0)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            _MODEL = VGGTOmega().eval()
    return _MODEL


def _build(env=None, order=None, **kw):
    fake.Stats.reset()
    cfg = FusedConfig(env=dict(env or {}, VGGT_FUSED_LOG="0"))
    t0 = time.perf_counter()
    w = TtVggtOmega(_model(), fake.FakeDevice(), cfg, order=order, ttnn_module=fake, **kw)
    print(f"[dryrun] wrapper built in {time.perf_counter() - t0:.1f}s (order {w.order}, env {env or {}})")
    return w


def _eager(order):
    """One TRACE=off wrapper per order, shared by the eager tests (they leave no state behind)."""
    w = _EAGER.get(order)
    if w is None:
        w = _EAGER[order] = _build({"VGGT_FUSED_TRACE": "off"}, order=order)
    return w


def _images(S):
    return torch.rand(1, S, 3, K.IMG_H, K.IMG_W)


def _check_outputs(out, S):
    assert set(out) == {"pose_enc", "depth", "depth_conf", "camera_and_register_tokens", "images"}, sorted(out)
    assert tuple(out["pose_enc"].shape) == (1, S, K.POSE_DIM)
    assert tuple(out["depth"].shape) == (1, S, K.IMG_H, K.IMG_W, 1)
    assert tuple(out["depth_conf"].shape) == (1, S, K.IMG_H, K.IMG_W)
    assert tuple(out["camera_and_register_tokens"].shape) == (1, S, K.AGG_N_SPECIAL, K.CAM_DIM)
    assert tuple(out["images"].shape) == (1, S, 3, K.IMG_H, K.IMG_W)
    for k in ("pose_enc", "depth", "depth_conf", "camera_and_register_tokens"):
        assert torch.isfinite(out[k]).all(), k


# ---------------------------------------------------------------------------- config

def test_fused_config_defaults():
    assert FusedConfig(env={}).as_dict() == {
        "trace": "multi", "attn": "matmul", "matmul": "linear", "softmax": "legacy", "camera": "device",
        "input": "rowmajor", "gather": "matmul", "interp": "exact", "ln32": "kernel", "prelude": "bf16",
        "reshape": "rm", "oc2_fp32": False, "mm_blocks": [8, 4, 4, 2, 2], "sdpa_chunks": [128, 256],
        "large_softmax_n": K.LARGE_SOFTMAX_N,
    }


@pytest.mark.parametrize("env", [
    {"VGGT_FUSED_CAMERA": "host"}, {"VGGT_FUSED_GATHER": "slice"}, {"VGGT_FUSED_INTERP": "rep"},
    {"VGGT_FUSED_INTERP": "flat"}, {"VGGT_FUSED_INTERP": "bcast"}, {"VGGT_FUSED_PRELUDE": "fp32"},
    {"VGGT_FUSED_OC2_FP32": "1"},
], ids=lambda e: "-".join(f"{k[11:]}={v}" for k, v in e.items()))
def test_unported_knob_raises(env):
    """Knobs whose non-default paths lived only in rewritten methods still parse, but the device
    class refuses them instead of ignoring them."""
    (name, _), = env.items()
    with pytest.raises(NotImplementedError, match=name):
        _build(env)


# ---------------------------------------------------------------------------- eager graph

@pytest.mark.parametrize("S", S_ALL)
@pytest.mark.parametrize("order", ORDERS)
def test_dryrun_eager_full_graph(order, S):
    w = _eager(order)
    out = w(_images(S))
    _check_outputs(out, S)
    live0 = fake.Stats.live()
    out = w(_images(S))
    _check_outputs(out, S)
    leaked = fake.Stats.live() - live0
    assert fake.Stats.live() == live0, f"{len(leaked)} device buffers leaked by one forward (order {order}, S {S})"
    print(f"[dryrun] leak check order={order} S={S}: live device buffers {len(live0)} before and after")


@pytest.mark.parametrize("S", S_ALL)
def test_dryrun_softmax_paths(S):
    w = _eager(K.TOKEN_ORDER)
    n_trunk = len(w.model.camera_head.trunk)
    n_global = K.DEPTH - len(K.REGISTER_BLOCKS)
    expect = K.DEPTH + K.DEPTH + n_global + len(K.REGISTER_BLOCKS) + n_trunk     # 24 + 24 + 19 + 5 + 4
    n0 = len(fake.Stats.launches)
    w(_images(S))
    seg = fake.Stats.launches[n0:]
    assert seg.count("softmax") == expect == 76, (seg.count("softmax"), expect)
    assert "exp" not in seg and "softmax_in_place" not in seg and "scale_mask_softmax_in_place" not in seg
    assert S * K.AGG_TOKENS <= K.MAX_GLOBAL_TOKENS < w.cfg.large_softmax_n
    print(f"[dryrun] S={S}: {len(seg)} launches per eager forward, softmax {seg.count('softmax')}, "
          f"matmul {seg.count('matmul')}, conv2d {seg.count('conv2d')}, conv_transpose2d {seg.count('conv_transpose2d')}")


@pytest.mark.parametrize("S", S_ALL)
@pytest.mark.parametrize("order", ORDERS)
def test_dryrun_bypass_counts(order, S):
    """Slices whose begin is not tile-aligned and concats that are tile-padded along the concat
    dim (ttnn's internal untilize / retilize paths; counters only, not refusals)."""
    w = _eager(order)
    fake.Stats.unaligned_slices = 0
    fake.Stats.padded_concats = 0
    w(_images(S))
    got = (fake.Stats.unaligned_slices, fake.Stats.padded_concats)
    sites = 1 + len(K.REGISTER_BLOCKS)          # assembly + 5 register stages
    expect = (sites, sites) if order == K.SPECIAL_FIRST else (0, sites)
    print(f"[dryrun] bypass order={order} S={S}: unaligned_slices {got[0]}, padded_concats {got[1]}")
    assert got == expect, (got, expect)


# ---------------------------------------------------------------------------- trace plumbing

def test_dryrun_trace_plumbing():
    w = _build({})
    w.warm(S_ALL)
    assert sorted(w._traces) == list(S_ALL)
    ops = {S: fake.Stats.trace_ops[w._traces[S]["tid"]] for S in S_ALL}
    assert all(ops[a] < ops[b] for a, b in zip(S_ALL, S_ALL[1:])), ops
    assert fake.Stats.launches.count("conv2d") > 0 and fake.Stats.launches.count("fill_pad") > 0
    for S in S_ALL:
        n0 = len(fake.Stats.launches)
        out = w(_images(S))
        _check_outputs(out, S)
        # a warmed S replays its trace: exactly one launch, no eager ops
        assert fake.Stats.launches[n0:] == ["execute_trace"], fake.Stats.launches[n0:]
    print(f"[dryrun] launches per traced forward: {ops}")
    assert w.release() > 0 and not w._traces


def test_placeholders_refuse_capture_on_real_ttnn(monkeypatch):
    w = _eager(K.TOKEN_ORDER)
    monkeypatch.setattr(fake, "IS_FAKE", False)
    with pytest.raises(RuntimeError, match="자리 구현"):
        w._capture(1)
    assert not fake.Stats.capturing and not w._capturing and not w._traces   # refused before begin_trace_capture
    # second line of defence: the stage-1 entry points themselves refuse while capturing
    x = fake._new((1, K.BB_TOKENS, K.EMBED_DIM), fake.float32)
    t = fake._new((1, K.AGG_TOKENS, K.EMBED_DIM), fake.float32)
    w._capturing = True
    try:
        with pytest.raises(RuntimeError, match="자리 구현"):
            w._assemble(x, 1)
        with pytest.raises(RuntimeError, match="자리 구현"):
            w._register_stage(t, w.inter_blocks[K.REGISTER_BLOCKS[0]], 1)
    finally:
        w._capturing = False
    fake.deallocate(x)
    fake.deallocate(t)


def test_dryrun_unwarmed_s_releases_and_recaptures():
    w = _build({})
    w.warm((1,))
    assert sorted(w._traces) == [1]
    out = w(_images(2))   # S=2 was never warmed: release, warm, re-capture both
    _check_outputs(out, 2)
    assert sorted(w._traces) == [1, 2]
    tid1 = w._traces[1]["tid"]
    n0 = len(fake.Stats.launches)
    w(_images(1))
    assert fake.Stats.launches[n0:] == ["execute_trace"] and w._traces[1]["tid"] == tid1
    w.release()


# ---------------------------------------------------------------------------- knobs of verbatim methods

def test_dryrun_ab_knobs_sdpa_minimal_ln32():
    w = _build({"VGGT_FUSED_ATTN": "sdpa", "VGGT_FUSED_MATMUL": "minimal", "VGGT_FUSED_LN32": "eltwise",
                "VGGT_FUSED_TRACE": "off"})
    n0 = len(fake.Stats.launches)
    w._eager_warm(2)
    seg = fake.Stats.launches[n0:]
    assert "sdpa" in seg and "minimal_matmul" in seg and "softmax" not in seg
    assert seg.count("rsqrt") == 1          # the one fp32 LayerNorm through _ln32: the backbone final norm
    out = w(_images(2))
    _check_outputs(out, 2)


def test_dryrun_sdpa_full_graph_s1_s4():
    """The config of ``e2e_driver.py --attn sdpa`` (only ATTN=sdpa; trace multi) at S = 1 and 4, in the driver's order:
    eager runs, then ``warm`` (two captures), then replays.  Every one of the 76 attention sites takes SDPA (no
    softmax), an eager forward leaks no device buffer, each replay is one execute_trace with the outputs' shapes."""
    S_list = (1, 4)
    w = _build({"VGGT_FUSED_ATTN": "sdpa"})
    assert w.cfg.as_dict() == {**FusedConfig(env={}).as_dict(), "attn": "sdpa"}
    for S in S_list:
        w._eager_warm(S)                     # first eager run at S: per-S constants, prepared weights
        live0 = fake.Stats.live()
        n0 = len(fake.Stats.launches)
        w._eager_warm(S)
        seg = fake.Stats.launches[n0:]
        leaked = fake.Stats.live() - live0
        assert fake.Stats.live() == live0, f"{len(leaked)} device buffers leaked by one sdpa forward (S {S})"
        assert seg.count("sdpa") == 76 and "softmax" not in seg, (S, seg.count("sdpa"), seg.count("softmax"))
    w.warm(S_list)
    assert sorted(w._traces) == list(S_list)
    for S in S_list:
        n0 = len(fake.Stats.launches)
        out = w(_images(S))
        _check_outputs(out, S)
        assert fake.Stats.launches[n0:] == ["execute_trace"], fake.Stats.launches[n0:]
    assert w.release() > 0 and not w._traces


@pytest.mark.parametrize("variant,expect", [("legacy", "exp"), ("inplace", "softmax_in_place"),
                                            ("scale_mask", "scale_mask_softmax_in_place")])
def test_dryrun_other_verbatim_knobs(variant, expect):
    """SOFTMAX variants (reached here by lowering LARGE_SOFTMAX_N: at 336x512 the largest N is 2756),
    INPUT=tile, RESHAPE=tiled and TRACE=ondemand switching, as in tt-vggt's dry run."""
    w = _build({"VGGT_FUSED_SOFTMAX": variant, "VGGT_FUSED_LARGE_SOFTMAX_N": "1000", "VGGT_FUSED_INPUT": "tile",
                "VGGT_FUSED_RESHAPE": "tiled", "VGGT_FUSED_TRACE": "ondemand"})
    w.warm((1, 2))
    assert not w._traces                       # ondemand captures on first use
    _check_outputs(w(_images(1)), 1)
    assert sorted(w._traces) == [1]
    n0 = len(fake.Stats.launches)
    _check_outputs(w(_images(2)), 2)
    assert sorted(w._traces) == [2]            # the S=1 trace was released before capturing S=2
    seg = fake.Stats.launches[n0:]
    n_global = K.DEPTH - len(K.REGISTER_BLOCKS)
    # S=2 capture = warm run on the persistent input + the captured run; only the 19 global blocks
    # (N = 2*689 >= 1000) take the variant, every other block keeps the fused softmax
    assert seg.count("softmax") == 2 * (76 - n_global), seg.count("softmax")
    assert seg.count(expect) >= 2 * n_global, (variant, seg.count(expect))
    assert "clone" in seg and "tilize" not in seg     # INPUT=tile: the persistent input is cloned, not tilized
    w.release()


# ---------------------------------------------------------------------------- golden-injection entry points

def _stage_cases(S):
    C, C2 = K.EMBED_DIM, K.CAM_DIM
    z = torch.zeros
    caches = {f"cache_{i:02d}": z(S, K.AGG_TOKENS, C2) for i in K.CACHE_LAYERS}
    return [
        ("backbone", {"bb_tokens": z(S, K.BB_TOKENS, C)}, {}, {"bb_norm": (S, K.BB_TOKENS, C)}),
        ("assemble", {"bb_norm": z(S, K.BB_TOKENS, C)}, {}, {"agg_tokens": (S, K.AGG_TOKENS, C)}),
        ("register", {"tokens": z(S, K.AGG_TOKENS, C)}, {}, {"tokens": (S, K.AGG_TOKENS, C)}),
        ("aggregator", {"agg_tokens": z(S, K.AGG_TOKENS, C)}, {}, {k: (S, K.AGG_TOKENS, C2) for k in caches}),
        ("block", {"x": z(S, K.BB_TOKENS, C)}, {"kind": "backbone", "index": 0}, {"y": (S, K.BB_TOKENS, C)}),
        ("block", {"x": z(S, K.AGG_TOKENS, C)}, {"kind": "frame", "index": 0}, {"y": (S, K.AGG_TOKENS, C)}),
        ("block", {"x": z(1, S * K.AGG_TOKENS, C)}, {"kind": "inter", "index": 0}, {"y": (1, S * K.AGG_TOKENS, C)}),
        ("block", {"x": z(1, S * K.AGG_N_SPECIAL, C)}, {"kind": "inter", "index": K.REGISTER_BLOCKS[0]},
         {"y": (1, S * K.AGG_N_SPECIAL, C)}),
        ("block", {"x": z(1, S * K.AGG_N_SPECIAL, C2)}, {"kind": "camera", "index": 0},
         {"y": (1, S * K.AGG_N_SPECIAL, C2)}),
        ("camera", {"cam_special": z(S, K.AGG_N_SPECIAL, C2)}, {},
         {"pose_raw": (1, S, K.POSE_PAD), "pose_enc": (1, S, K.POSE_DIM)}),
        ("dense", caches, {}, {"dense_raw": [(1, 1, K.FUSED_HW[0] * K.FUSED_HW[1], K.DENSE_RAW_C)] * S,
                              "depth": (1, S, K.IMG_H, K.IMG_W, 1), "depth_conf": (1, S, K.IMG_H, K.IMG_W)}),
    ]


def _check_shapes(out, expect, tag):
    assert set(out) == set(expect), (tag, sorted(out))
    for k, shp in expect.items():
        if isinstance(shp, list):
            assert [tuple(t.shape) for t in out[k]] == shp, (tag, k)
        else:
            assert tuple(out[k].shape) == shp, (tag, k, tuple(out[k].shape))


def _run_twice_leak_free(w, stage, inputs, kw, S, tag):
    w.run_stage(stage, inputs, S, **kw)            # first call may build per-S constants / prepared weights
    live0 = fake.Stats.live()
    out = w.run_stage(stage, inputs, S, **kw)
    assert fake.Stats.live() == live0, f"{tag}: {len(fake.Stats.live() - live0)} device buffers leaked"
    return out


@pytest.mark.parametrize("S", S_ALL)
@pytest.mark.parametrize("order", ORDERS)
def test_dryrun_stage_entry_points(order, S):
    w = _eager(order)
    for stage, inputs, kw, expect in _stage_cases(S):
        tag = f"{stage}{kw or ''} order={order} S={S}"
        out = _run_twice_leak_free(w, stage, inputs, kw, S, tag)
        _check_shapes(out, expect, tag)


def test_stage1_entry_points_with_parts_empty():
    """The stage-1 harness builds ``parts=()`` (runtime + host copies of the special tokens only):
    assemble and register must run there, the register block weights uploaded per call and freed."""
    w = _build({"VGGT_FUSED_TRACE": "off"}, parts=())
    for S in S_ALL:
        for stage, inputs, kw, expect in _stage_cases(S):
            if stage in ("assemble", "register"):
                tag = f"parts=() {stage} S={S}"
                _check_shapes(_run_twice_leak_free(w, stage, inputs, kw, S, tag), expect, tag)
    with pytest.raises(RuntimeError, match="needs parts"):
        w.run_stage("backbone", {"bb_tokens": torch.zeros(1, K.BB_TOKENS, K.EMBED_DIM)}, 1)


# ---------------------------------------------------------------------------- program_config channel (OPT-0)

class _CallLog:
    """``ttnn_module`` stand-in: forwards to ``fake_ttnn`` and appends every function call the port makes through it
    (the ``experimental`` / ``transformer`` namespaces included) to ``calls`` as (dotted name, positional args,
    sorted keyword items, result).  Fake tensors are described by first appearance, so the log also pins the
    dataflow and every ``deallocate``."""
    NAMESPACES = ("experimental", "transformer")

    def __init__(self, mod=fake, prefix="", root=None):
        self._mod, self._prefix, self._root = mod, prefix, root or self
        if root is None:
            self.calls, self._ids, self._keep = [], {}, []

    def _desc(self, v):
        root = self._root
        if isinstance(v, fake.FakeTensor):
            if id(v) not in root._ids:
                root._ids[id(v)] = len(root._ids)
                root._keep.append(v)          # ids stay unique while the log lives
            return ("T", root._ids[id(v)], tuple(v.shape), repr(v.dtype), v.layout.name)
        if isinstance(v, torch.Tensor):
            return ("torch", tuple(v.shape), str(v.dtype))
        if isinstance(v, (list, tuple)):
            return tuple(self._desc(e) for e in v)
        if isinstance(v, dict):
            return tuple(sorted((k, self._desc(e)) for k, e in v.items()))
        if v is None or isinstance(v, (bool, int, float, str)):
            return v
        return type(v).__name__

    def __getattr__(self, name):
        a = getattr(self._mod, name)
        if name in self.NAMESPACES:
            return _CallLog(a, self._prefix + name + ".", self._root)
        if not callable(a) or isinstance(a, type):
            return a

        def call(*args, **kw):
            out = a(*args, **kw)
            self._root.calls.append((self._prefix + name, self._desc(args),
                                     tuple(sorted((k, self._desc(v)) for k, v in kw.items())), self._desc(out)))
            return out
        return call


def _record_linear(monkeypatch):
    """Wrap ``fake.linear``: each call appends ``(x, w, kwargs, capturing)``."""
    calls = []
    orig = fake.linear

    def linear(x, w, **kw):
        calls.append((x, w, kw, fake.Stats.capturing))
        return orig(x, w, **kw)
    monkeypatch.setattr(fake, "linear", linear)
    return calls


def _fc2_weights(w):
    """fc2 weights of the channel's stages, in call order, and of the register blocks (stage-1 code, not covered)."""
    return ({"backbone": [p["fc2_w"] for p in w.dino_blocks], "frame": [p["fc2_w"] for p in w.frame_blocks],
             "global": [w.inter_blocks[i]["fc2_w"] for i in range(K.DEPTH) if i not in K.REGISTER_BLOCKS],
             "camera": [p["fc2_w"] for p in w.cam_blocks]},
            [w.inter_blocks[i]["fc2_w"] for i in K.REGISTER_BLOCKS])


def test_program_configs_default_adds_nothing():
    """T1: a default-constructed port (no ``program_configs``) and ``program_configs={}`` make the same ttnn calls
    with the same arguments (construction, eager forwards at S = 1 and 4, release), and no call carries a
    ``program_config`` keyword."""
    logs = []
    for kw in ({}, {"program_configs": {}}):
        fake.Stats.reset()
        log = _CallLog()
        cfg = FusedConfig(env={"VGGT_FUSED_TRACE": "off", "VGGT_FUSED_LOG": "0"})
        w = TtVggtOmega(_model(), fake.FakeDevice(), cfg, ttnn_module=log, **kw)
        assert dict(w.program_configs) == {}
        for S in (1, 4):
            _check_outputs(w(_images(S)), S)
        w.release()
        logs.append((log.calls, list(fake.Stats.launches)))
    (calls, launches), (calls_empty, launches_empty) = logs
    with_pc = [c[0] for c in calls if any(k == "program_config" for k, _ in c[2])]
    assert not with_pc, with_pc[:5]
    assert calls == calls_empty and launches == launches_empty
    n_linear = sum(c[0] == "linear" for c in calls)
    print(f"[dryrun] program_configs None == {{}}: {len(calls)} ttnn calls ({n_linear} linear), none with program_config")


@pytest.mark.parametrize("stage", PROGRAM_CONFIG_STAGES)
def test_program_config_reaches_only_its_site(stage, monkeypatch):
    """T2: the entry ``(stage, "fc2", 4)`` reaches exactly the fc2 linears of that stage at S = 4, none at S = 1,
    and never the fc2 of a register block."""
    pc = object()                 # stands for a ttnn program config (the fake accepts and ignores it)
    w = _build({"VGGT_FUSED_TRACE": "off"}, program_configs={(stage, "fc2", 4): pc})
    fc2, reg_fc2 = _fc2_weights(w)
    assert len(fc2[stage]) == {"backbone": 24, "frame": 24, "global": 19, "camera": 4}[stage]
    assert len(reg_fc2) == 5
    calls = _record_linear(monkeypatch)
    for S in (1, 4):
        del calls[:]
        _check_outputs(w(_images(S)), S)
        carried = [c for c in calls if "program_config" in c[2]]
        expect = fc2[stage] if S == 4 else []
        assert len(carried) == len(expect), (stage, S, len(carried))
        assert all(c[1] is e and c[2]["program_config"] is pc for c, e in zip(carried, expect))
        assert all(set(c[2]) == {"bias", "compute_kernel_config", "dtype", "program_config"} for c in carried)
        reg = [c for c in calls if any(c[1] is r for r in reg_fc2)]
        assert len(reg) == len(reg_fc2) and not any("program_config" in c[2] for c in reg)
    w.release()


def test_program_config_baked_into_s4_capture(monkeypatch):
    """T3: with ``("global", "fc2", 4)``, ``warm((1, 4))`` (trace multi): the S = 4 capture records the 19 global
    fc2 linears with the config, the S = 1 capture without it; the S = 4 replay is one execute_trace."""
    pc = object()
    w = _build({}, program_configs={("global", "fc2", 4): pc})
    gl = _fc2_weights(w)[0]["global"]
    calls = _record_linear(monkeypatch)
    w.warm((1, 4))
    assert sorted(w._traces) == [1, 4]

    def global_fc2(S, captured):
        return [c for c in calls if c[3] == captured and c[0].shape[1] == S * K.AGG_TOKENS and any(c[1] is g for g in gl)]

    assert len(global_fc2(4, True)) == len(gl) == 19
    assert all(c[2].get("program_config") is pc for c in global_fc2(4, True))
    assert len(global_fc2(1, True)) == len(gl) and not any("program_config" in c[2] for c in global_fc2(1, True))
    carried = [c for c in calls if "program_config" in c[2]]
    assert len(carried) == 2 * len(gl)     # eager warm at S = 4 + the S = 4 capture, nothing else
    assert all(c in global_fc2(4, c[3]) for c in carried)
    n0 = len(fake.Stats.launches)
    _check_outputs(w(_images(4)), 4)
    assert fake.Stats.launches[n0:] == ["execute_trace"]
    assert w.release() > 0 and not w._traces


@pytest.mark.parametrize("pcs", [
    {("global", "fc2"): 1}, {("global", "fc2", 4, 0): 1}, {"global": 1},
    {("register", "fc2", 4): 1}, {("inter", "fc2", 4): 1}, {("global", "fc1", 4): 1}, {("global", "qkv", 4): 1},
    {("global", "fc2", 0): 1}, {("global", "fc2", 5): 1}, {("global", "fc2", 4.0): 1},
    {("global", "fc2", True): 1}, {("global", "fc2", "4"): 1}, {("global", "fc2", 4): None},
], ids=repr)
def test_program_configs_refused(pcs):
    """T4: a bad key (not a (stage, op, S) tuple, unknown stage or op, S not an int in 1..4) or a None value is
    refused at construction."""
    with pytest.raises(ValueError, match="program_configs"):
        _build({"VGGT_FUSED_TRACE": "off"}, parts=(), program_configs=pcs)


def test_program_configs_minimal_and_read_only():
    """T4: an entry with MATMUL=minimal is refused (construction and ``_linear``); the mapping is a read-only copy;
    a ``_block`` site outside the channel's stages is an assertion, not "no entry"."""
    pc = object()
    with pytest.raises(ValueError, match="minimal"):
        _build({"VGGT_FUSED_MATMUL": "minimal"}, parts=(), program_configs={("global", "fc2", 4): pc})
    wm = _build({"VGGT_FUSED_MATMUL": "minimal"}, parts=(), program_configs={})       # {} = None: accepted
    with pytest.raises(ValueError, match="minimal"):
        wm._linear(None, None, None, fp32_out=True, program_config=pc)               # refused before any ttnn call
    src = {("global", "fc2", 4): pc}
    w = _build({"VGGT_FUSED_TRACE": "off"}, parts=(), program_configs=src)
    with pytest.raises(TypeError):
        w.program_configs[("frame", "fc2", 4)] = pc
    src[("frame", "fc2", 4)] = pc
    assert dict(w.program_configs) == {("global", "fc2", 4): pc}
    with pytest.raises(AssertionError):
        w._block(None, None, site=("register", 1))


# ---------------------------------------------------------------------------- fake rules

def test_fake_reshape_requires_pad_value_on_tiled_copy():
    """The fake mirrors the tree's default-off padding fill: a tiled reshape that is not a view
    must be told to fill its padding (``pad_value``), a view needs nothing, ROW_MAJOR is free."""
    fake.Stats.reset()
    x = fake._new((2, K.AGG_TOKENS, K.EMBED_DIM), fake.float32)        # (S, 689, C) TILE, 689 % 32 != 0
    with pytest.raises(RuntimeError, match="UNFILLED"):
        fake.reshape(x, (1, 2 * K.AGG_TOKENS, K.EMBED_DIM))
    n0 = len(fake.Stats.launches)
    fake.reshape(x, (1, 2 * K.AGG_TOKENS, K.EMBED_DIM), pad_value=0.0)
    assert fake.Stats.launches[n0:] == ["reshape", "fill_pad"]
    v = fake.reshape(x, (2, 1, K.AGG_TOKENS, K.EMBED_DIM), pad_value=0.0)   # same rows / last dim -> view
    assert v.buf is x.buf and len(fake.Stats.launches) == n0 + 2
    rm = fake._new((2, K.AGG_TOKENS, K.EMBED_DIM), fake.float32, fake.ROW_MAJOR_LAYOUT)
    fake.reshape(rm, (1, 2 * K.AGG_TOKENS, K.EMBED_DIM))                # ROW_MAJOR: always a view
    assert len(fake.Stats.launches) == n0 + 2


def test_real_ttnn_never_imported():
    assert "ttnn" not in sys.modules, "the dry run must not import the real ttnn"
