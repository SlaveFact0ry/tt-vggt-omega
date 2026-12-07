"""Host numeric check of the whole ``TtVggtOmega`` device graph on the exact-fp32 fake
``numeric_ttnn`` against the 3090 fp32 golden (P-0 follow-up; user decision 5, ``port/LOG.md`` 18:53).

Purpose: after changing the stage-1 form (your ``assemble`` / ``register_stage``) or
``TOKEN_ORDER``, check the formulas on the host before opening the board.  It is a FORMULA check
only: no bf16 rounding, no tile padding, no device kernels or their fidelity, no trace capture /
replay (``numeric_ttnn`` module docstring).  Passing here says nothing about device precision,
tile-padding behaviour or whether an op is accepted on the p150a; an op ``numeric_ttnn`` does not
implement raises ``NotImplementedOp`` naming it.

What runs.  ``ExactPort`` is ``TtVggtOmega`` with (1) its three upload helpers ``_bf16``,
``_host_conv_w``, ``_host_conv_b`` keeping fp32 values (dtype tag still ``bfloat16``, so the graph
takes its device branches) and (2) read-only taps on the results of ``host_embed``, ``_backbone``,
``_assemble`` and ``_aggregator``.  Built with ``VGGT_FUSED_TRACE=off`` (other knobs default),
``port(images)`` is the eager entry: ``host_embed`` -> ``host_input`` -> ``to_device`` -> ``_graph``
(tilize -> ``_backbone`` -> ``_assemble`` -> ``_aggregator`` -> ``_camera_tokens`` /
``_camera_head`` -> ``_dense_heads``) -> ``_read`` -> ``_finish``, the graph a trace would capture.

Compared with golden ``golden/{kind}/S{S}/fp32.pt`` (upstream token order; port tensors are
converted with ``omega_tables.from_port_order``): ``bb_tokens_in``, ``bb_out_norm``,
``agg_tokens_in``, ``cache_04/11/17/23`` and the four outputs.  Per stage, from golden inputs via
``run_stage`` (so a failure points at the stage-1 code, not at the whole graph):
  - assemble: ``run_stage("assemble")`` on golden ``bb_out_norm`` == golden ``agg_tokens_in``
    exactly (``torch.equal``; pure row movement on fp32);
  - register (block 2): ``run_stage("register")`` on golden ``reg2_stage_in``: patch rows
    bit-identical to the input's patch rows; special rows vs golden ``reg2_stage_out`` within the
    "register" limits below.

Stage-1 implementation: ``placeholder_stage1`` (자리 구현) by default; with
``OMEGA_STAGE1_IMPL=/path/to/user_impl.py`` that file (the functions of
``port/stage1/user_impl_template.py``: ``assemble``, ``register_stage``, optional ``prepare``) is
loaded and passed as ``stage1=``.  The file must use ``port.ttnn``; a module-level ``import ttnn``
fails here (the real ttnn is never imported by this test).

Token order: every case runs with an explicit ``order=`` constructor argument (both orders), and
one case with ``order=None`` (the constructor resolves ``omega_constants.TOKEN_ORDER``, so editing
that one line is exercised).

Cases (kind, S): default = both orders x synthetic S=1, 2, plus real S=4 under special_first,
plus synthetic S=1 with ``order=None``.  ``OMEGA_NUMERIC_ALL=1``: both orders x every kind golden
offers x its S values (``gio.kinds()``, ``gio.s_values``: synthetic and real S=1..4, real_tabletop
S=1, 2), plus the ``order=None`` case: 21 cases.

Limits: one pair per tensor group, the same for every case; rel = max|got - ref| / max|ref|.
Rule: limit = 10 x the worst value observed over the full matrix, rounded up to one significant
digit.  Evidence: ``port/results/P-0_numeric_all.out`` (``OMEGA_NUMERIC_ALL=1``, 17 cases -- the full
matrix before real_tabletop was added --, run 2026-12-06 19:05:07-19:07:23 with the placeholder stage 1,
torch 2.11 CPU, 12 threads):

  group       tensors                       worst rel (case)                    worst 1-pcc64 (case)
  host_embed  bb_tokens_in                  3.150e-06 (sf synth S2) -> 4e-05    3.152e-13 (sf real S1) -> 4e-12
  backbone    bb_out_norm, agg_tokens_in    2.803e-05 (agg, sf real S4) -> 3e-04  6.881e-11 (agg, pf real S1) -> 7e-10
  aggregator  cache_04, 11, 17, 23          1.286e-04 (c17, pf real S4) -> 2e-03  6.760e-10 (c17, pf real S4) -> 7e-09
  outputs     pose_enc, depth, depth_conf,  5.976e-05 (depth, pf real S3) -> 6e-04  9.442e-11 (depth, pf real S4) -> 1e-09
              camera_and_register_tokens
  register    reg2 special rows (block 2)   2.007e-07 (sf synth S2) -> 3e-06    4.041e-14 (sf real S1) -> 5e-13
  (sf = special_first, pf = patch_first)

Sensitivity (measured once on scratch copies of ``models/``, not part of any runner;
``port/results/P-0_numeric_sensitivity.out``, default cases): mutation D5 (``_resconv`` residual
``res = r``) fails all 6 graph cases on ``depth`` / ``depth_conf`` (rel >= 5.4e-02, 1-pcc64 >=
4.8e-02); D3 (qkv bias without its mask) fails all 6 register-stage cases (rel >= 1.4e-03,
1-pcc64 >= 1.7e-05) and all 6 graph cases on every cache and output (rel >= 1.1e-02,
1-pcc64 >= 1.3e-04).  Smallest signal / limit: D3 cache_11 rel 1.491e-02 vs 2e-03 (7.5x).

Run (tt-metal env):
    source ~/tt-vggt/env.sh
    PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -s -p no:cacheprovider models/tests/test_omega_graph_numeric.py
    OMEGA_STAGE1_IMPL=port/stage1/user_impl.py PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -s \
        -p no:cacheprovider models/tests/test_omega_graph_numeric.py
Skips when the checkpoint (``omega_model``) or a golden case file is absent.
"""
from __future__ import annotations

import importlib.util
import math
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

import numeric_ttnn as nt  # noqa: E402
from models.demos.vggt_omega.metrics import pcc64  # noqa: E402
from models.demos.vggt_omega.reference import golden_io as gio  # noqa: E402
from models.demos.vggt_omega.tt import omega_constants as K  # noqa: E402
from models.demos.vggt_omega.tt import omega_tables as T  # noqa: E402
from models.demos.vggt_omega.tt import placeholder_stage1  # noqa: E402
from models.demos.vggt_omega.tt.ttnn_vggt_omega import FusedConfig, TtVggtOmega  # noqa: E402

# ---------------------------------------------------------------------------- cases and limits

FULL = os.environ.get("OMEGA_NUMERIC_ALL") == "1"
if FULL:
    CASES = [(o, k, S) for o in K.TOKEN_ORDERS for k in gio.kinds() for S in gio.s_values(k)]
else:
    CASES = [(o, "synthetic", S) for o in K.TOKEN_ORDERS for S in (1, 2)] + [(K.SPECIAL_FIRST, "real", 4)]
CASES.append((None, "synthetic", 1))       # order=None -> TOKEN_ORDER (the one-line switch)


def _case_id(order, kind, S) -> str:
    return f"{order or 'TOKEN_ORDER'}-{kind}-S{S}"


CASE = pytest.mark.parametrize("order,kind,S", CASES, ids=[_case_id(*c) for c in CASES])

# group -> (max rel, max 1 - pcc64); evidence and headroom in the module docstring
LIMITS = {
    "host_embed": (4e-5, 4e-12),
    "backbone": (3e-4, 7e-10),
    "aggregator": (2e-3, 7e-9),
    "outputs": (6e-4, 1e-9),
    "register": (3e-6, 5e-13),
}
GROUP = {
    "bb_tokens_in": "host_embed",
    "bb_out_norm": "backbone", "agg_tokens_in": "backbone",
    **{f"cache_{i:02d}": "aggregator" for i in K.CACHE_LAYERS},
    **{k: "outputs" for k in gio.OUT_KEYS},
    "reg2_special_rows": "register",
}
GOLDEN_KEYS = ("images", "bb_tokens_in", "bb_out_norm", "agg_tokens_in", "reg2_stage_in", "reg2_stage_out",
               *(f"cache_{i:02d}" for i in K.CACHE_LAYERS), *gio.OUT_KEYS)


# ---------------------------------------------------------------------------- the port under test

class ExactPort(TtVggtOmega):
    """``TtVggtOmega`` whose weight uploads keep fp32 values, plus read-only taps (module docstring)."""

    taps = None    # dict while a tapped forward runs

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

    def _tap(self, name, t):
        if self.taps is not None:
            self.taps[name] = t if isinstance(t, torch.Tensor) else self.ttnn.to_torch(t)

    def host_embed(self, images):
        tok = super().host_embed(images)
        self._tap("bb_tokens_in", tok.clone())
        return tok

    def _backbone(self, x):
        y = super()._backbone(x)
        self._tap("bb_out_norm", y)
        return y

    def _assemble(self, x, S):
        y = super()._assemble(x, S)
        self._tap("agg_tokens_in", y)
        return y

    def _aggregator(self, tokens, S):
        inters = super()._aggregator(tokens, S)
        for i, t in zip(K.CACHE_LAYERS, inters):
            self._tap(f"cache_{i:02d}", t)
        return inters


def _load_stage1():
    """(module, label): the placeholder, or the file named by ``OMEGA_STAGE1_IMPL``."""
    path = os.environ.get("OMEGA_STAGE1_IMPL")
    if not path:
        return placeholder_stage1, "placeholder (자리 구현 기준)"
    path = os.path.abspath(path)
    if not os.path.isfile(path):
        pytest.fail(f"OMEGA_STAGE1_IMPL={path}: no such file")
    spec = importlib.util.spec_from_file_location("omega_stage1_numeric_impl", path)
    mod = importlib.util.module_from_spec(spec)
    saved = sys.modules.get("ttnn", None)
    had = "ttnn" in sys.modules
    sys.modules["ttnn"] = None       # a module-level `import ttnn` raises instead of loading the real ttnn
    try:
        spec.loader.exec_module(mod)
    except ImportError as e:
        pytest.fail(f"{path}: {e} -- use port.ttnn (this check injects numeric_ttnn; it never imports the real ttnn)")
    finally:
        if had:
            sys.modules["ttnn"] = saved
        else:
            del sys.modules["ttnn"]
    for name in ("assemble", "register_stage"):
        if not callable(getattr(mod, name, None)):
            pytest.fail(f"{path} has no callable {name}(port, ...) (see port/stage1/user_impl_template.py)")
    return mod, path


@pytest.fixture(scope="module")
def stage1_impl():
    mod, label = _load_stage1()
    print(f"[numeric] stage1 = {label}")
    return mod


@pytest.fixture(scope="module")
def ports(omega_model, stage1_impl):
    """``get(order)``: one ``ExactPort`` per constructor ``order`` argument (None included), built on
    first use and released at the end of the module."""
    built = {}

    def get(order):
        if order not in built:
            t0 = time.perf_counter()
            cfg = FusedConfig(env={"VGGT_FUSED_TRACE": "off", "VGGT_FUSED_LOG": "0"})
            built[order] = ExactPort(omega_model, nt.Device(), cfg, order=order, ttnn_module=nt, stage1=stage1_impl)
            print(f"[numeric] port order={order!r} -> {built[order].order} built in {time.perf_counter() - t0:.1f} s")
        return built[order]

    yield get
    for port in built.values():
        port.release()
    built.clear()


def _golden(kind, S):
    path = gio.case_path(kind, S, "fp32")
    if not os.path.isfile(path):
        pytest.skip(f"golden case not found: {path}")
    return gio.load_case(kind, S, "fp32", keys=GOLDEN_KEYS, mmap=True)


def _compare(tag, name, got, ref):
    """Print max|d|, max|ref|, rel, pcc64 for one tensor; return a failure string or None."""
    lim_rel, lim_pcc = LIMITS[GROUP[name]]
    if tuple(got.shape) != tuple(ref.shape):
        return f"{name}: shape {tuple(got.shape)} != golden {tuple(ref.shape)}"
    g, r = got.double(), ref.double()
    err = (g - r).abs().max().item()
    scale = r.abs().max().item()
    rel = err / scale if scale > 0 else (0.0 if err == 0 else math.inf)
    p = pcc64(got, ref)
    print(f"[numeric] {tag:30s} {name:28s} max|d|={err:.3e} max|ref|={scale:.3e} rel={rel:.3e} "
          f"pcc64={p:.10f} 1-pcc64={1 - p:.3e}")
    if rel <= lim_rel and 1 - p <= lim_pcc:      # nan fails
        return None
    return f"{name}: rel={rel:.3e} (max {lim_rel:.0e}), 1-pcc64={1 - p:.3e} (max {lim_pcc:.0e})"


# ---------------------------------------------------------------------------- the fake itself

def test_numeric_ttnn_refuses_what_it_does_not_model():
    """No checkpoint needed: an unimplemented op / namespace member / tensor method, a result-changing
    keyword and the batch-1-first matmul all raise, naming what was refused."""
    with pytest.raises(nt.NotImplementedOp, match=r"ttnn\.sum is not implemented"):
        nt.sum  # noqa: B018
    with pytest.raises(nt.NotImplementedOp, match=r"ttnn\.experimental\.minimal_matmul is not implemented"):
        nt.experimental.minimal_matmul  # noqa: B018
    assert not hasattr(nt, "sum")              # an AttributeError subclass: hasattr keeps its meaning
    x = nt.from_torch(torch.randn(2, 64, 32), dtype=nt.float32, layout=nt.TILE_LAYOUT, device=nt.Device())
    with pytest.raises(nt.NotImplementedOp, match=r"ttnn\.Tensor\.memory_config is not implemented"):
        x.memory_config()
    with pytest.raises(NotImplementedError, match="slice: keyword output_tensor"):
        nt.slice(x, [0, 0, 0], [2, 32, 32], output_tensor=x)
    g = nt.from_torch(torch.randn(1, 16, 64), dtype=nt.bfloat16, layout=nt.TILE_LAYOUT, device=nt.Device())
    with pytest.raises(ValueError, match="hangs the p150a"):
        nt.matmul(g, x)
    nt.deallocate(x)
    with pytest.raises(RuntimeError, match="deallocated"):
        nt.to_torch(x)


# ---------------------------------------------------------------------------- stage 1 from golden inputs

@CASE
def test_stage1_assemble_is_exact_row_movement(ports, order, kind, S):
    g = _golden(kind, S)
    port = ports(order)
    x = T.to_port_order(g["bb_out_norm"].float(), K.BB_N_SPECIAL, port.order)
    ref = T.to_port_order(g["agg_tokens_in"].float(), K.AGG_N_SPECIAL, port.order)
    got = port.run_stage("assemble", {"bb_norm": x}, S)["agg_tokens"]
    tag = _case_id(order, kind, S)
    assert tuple(got.shape) == tuple(ref.shape), f"stage1 assemble ({tag}): shape {tuple(got.shape)} != {tuple(ref.shape)}"
    diff = got != ref
    bad_rows = diff.any(dim=-1).any(dim=0).nonzero().flatten().tolist()
    print(f"[numeric] {tag:30s} stage1 assemble vs agg_tokens_in: {int(diff.sum())} elements differ "
          f"(rows in port order: {bad_rows[:8]}{' ...' if len(bad_rows) > 8 else ''})")
    assert torch.equal(got, ref), (f"stage1 assemble not exact ({tag}, order {port.order}): {int(diff.sum())} "
                                   f"elements differ, max|d|={(got - ref).abs().max().item():.3e}, "
                                   f"port rows {bad_rows[:8]}")


@CASE
def test_stage1_register_keeps_patch_rows(ports, order, kind, S):
    g = _golden(kind, S)
    port = ports(order)
    x = T.to_port_order(g["reg2_stage_in"].float(), K.AGG_N_SPECIAL, port.order)
    ref = T.to_port_order(g["reg2_stage_out"].float(), K.AGG_N_SPECIAL, port.order)
    got = port.run_stage("register", {"tokens": x}, S, block=2)["tokens"]
    tag = _case_id(order, kind, S)
    assert tuple(got.shape) == tuple(ref.shape), f"stage1 register ({tag}): shape {tuple(got.shape)} != {tuple(ref.shape)}"
    pr, sr = K.agg_patch_rows(port.order), K.agg_special_rows(port.order)
    patch_exact = torch.equal(got[:, pr.start:pr.stop], x[:, pr.start:pr.stop])
    print(f"[numeric] {tag:30s} stage1 register patch rows bit-identical to the input: {patch_exact}")
    failure = _compare(tag, "reg2_special_rows", got[:, sr.start:sr.stop], ref[:, sr.start:sr.stop])
    assert patch_exact and failure is None, (
        f"stage1 register mismatch ({tag}, order {port.order}): patch rows bit-identical {patch_exact}; "
        f"special rows {failure or 'ok'}")


# ---------------------------------------------------------------------------- the whole graph

@CASE
def test_graph_matches_golden(ports, order, kind, S):
    g = _golden(kind, S)
    port = ports(order)
    assert port.order == K.resolve_order(order)
    tag = _case_id(order, kind, S)
    port.taps = {}
    t0 = time.perf_counter()
    try:
        out = port(g["images"].float())
        taps = port.taps
    finally:
        port.taps = None
    print(f"[numeric] {tag:30s} graph forward {time.perf_counter() - t0:.1f} s (order {port.order})")
    o = port.order
    pairs = [("bb_tokens_in", T.from_port_order(taps["bb_tokens_in"], K.BB_N_SPECIAL, o)),
             ("bb_out_norm", T.from_port_order(taps["bb_out_norm"], K.BB_N_SPECIAL, o)),
             ("agg_tokens_in", T.from_port_order(taps["agg_tokens_in"], K.AGG_N_SPECIAL, o))]
    pairs += [(f"cache_{i:02d}", T.from_port_order(taps[f"cache_{i:02d}"], K.AGG_N_SPECIAL, o)) for i in K.CACHE_LAYERS]
    pairs += [(k, out[k]) for k in gio.OUT_KEYS]
    failures = [f for f in (_compare(tag, name, got, g[name].float()) for name, got in pairs) if f]
    assert not failures, f"numeric graph mismatch ({tag}): " + " || ".join(failures)


def test_numeric_check_never_imports_real_ttnn():
    assert "ttnn" not in sys.modules, "the numeric check must not import the real ttnn"
