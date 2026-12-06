# Derived from changh95/tt-vggt @51e97e7, models/tests/test_fused_host.py (Apache-2.0; see NOTICE, third_party/APACHE-2.0.txt).
# Modified (수정함) for VGGT-Omega in tt-vggt-omega.
"""Host-only proofs (torch, no device, no real ttnn) for the VGGT-Omega port (P-0 step 4).

Every reformulation the device graph relies on (folded block weights, RoPE tables from the
loaded modules, token order, dense-head tables, camera head glue, host pre/post) is recomputed
in fp32 torch (``omega_mirror``) and compared with upstream ``vggt_omega`` on the real
checkpoint (session fixture ``omega_model``; tests skip when the checkpoint is absent).

Block tests compare RESIDUAL-FREE deltas (``assert_block_close``): on frame block 5 a missing
bias mask leaves the full-output PCC at 0.99999834 but drops the delta PCC to 0.998671 (design
section 11.7).  PCC here is the float64 ``metrics.pcc64`` (host proofs only), not the gate ``pcc``.

Run (tt-metal env):
    PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider models/tests/test_omega_host.py
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
import torch
import torch.nn as nn
import torch.nn.functional as F

import omega_mirror as mirror
from models.demos.vggt_omega.metrics import pcc64
from models.demos.vggt_omega.tt import omega_constants as K
from models.demos.vggt_omega.tt import omega_host
from models.demos.vggt_omega.tt import omega_tables as T
from models.demos.vggt_omega.tt.omega_constants import TOKEN_ORDERS

ORDERS = pytest.mark.parametrize("order", TOKEN_ORDERS)


# =============================================================================== helpers

def assert_block_close(got, ref, x, *, pcc_min=0.999999, rel=1e-4, tag="block delta mismatch"):
    """Compare residual-free deltas ``got - x`` and ``ref - x``: ``pcc64 >= pcc_min`` and
    ``max|got - ref| <= rel * max|ref - x|``.  The AssertionError message starts with ``tag``.
    Returns the measured ``(pcc64, max|got-ref| / max|d_ref|)`` for the report."""
    d_got = got.double() - x.double()
    d_ref = ref.double() - x.double()
    p = pcc64(d_got, d_ref)
    err = (got.double() - ref.double()).abs().max().item()
    scale = d_ref.abs().max().item()
    ratio = err / scale if scale > 0 else float("inf")
    ok = p >= pcc_min and err <= rel * scale
    assert ok, (f"{tag}: delta pcc64={p:.9f} (min {pcc_min}), max|got-ref|={err:.3e}, "
                f"max|delta_ref|={scale:.3e}, ratio={ratio:.3e} (max {rel})")
    print(f"[host-proof] {tag.split(': ', 1)[-1]}: delta 1-pcc64={1 - p:.3e} max|got-ref|/max|delta|={ratio:.3e}")
    return p, ratio


def _check_blocks(cases):
    """``assert_block_close`` on every ``(got, ref, x, tag)`` case, then ONE failure listing every
    mismatching block (so a mutant reports all blocks it breaks, not only the first)."""
    failures = []
    for got, ref, x, tag in cases:
        try:
            assert_block_close(got, ref, x, tag=tag)
        except AssertionError as e:
            failures.append(str(e).splitlines()[0])
    assert not failures, " || ".join(failures)


def _per_frame_to_port(x, n_special, order):
    """``(1, S*n, C)`` upstream-ordered global tokens -> same, port order applied per frame."""
    n = n_special + K.N_PATCHES
    S = x.shape[1] // n
    return T.to_port_order(x.reshape(S, n, x.shape[-1]), n_special, order).reshape(1, S * n, x.shape[-1])


def _per_frame_from_port(x, n_special, order):
    n = n_special + K.N_PATCHES
    S = x.shape[1] // n
    return T.from_port_order(x.reshape(S, n, x.shape[-1]), n_special, order).reshape(1, S * n, x.shape[-1])


def _upstream_prefix_split(model):
    """Upstream's own prefix lengths (as upstream code computes them; upstream order)."""
    return model.aggregator.patch_embed.n_storage_tokens + 1, model.aggregator.patch_token_start


# =============================================================================== H1, H2 constants

def test_constants_consistency():
    assert K.GRID_H * K.GRID_W == K.N_PATCHES and K.N_PATCHES % T.TILE == 0
    assert (K.GRID_H * K.PATCH, K.GRID_W * K.PATCH) == (K.IMG_H, K.IMG_W)
    assert K.N_CLS + K.N_STORAGE == K.BB_N_SPECIAL and K.N_CAMERA + K.N_REGISTER == K.AGG_N_SPECIAL
    assert K.BB_TOKENS == K.BB_N_SPECIAL + K.N_PATCHES and K.AGG_TOKENS == K.AGG_N_SPECIAL + K.N_PATCHES
    assert K.MAX_GLOBAL_TOKENS == max(K.S_VALUES) * K.AGG_TOKENS < K.LARGE_SOFTMAX_N
    assert K.EMBED_DIM == K.NUM_HEADS * K.HEAD_DIM and K.CAM_DIM == K.CAM_HEADS * K.CAM_HEAD_DIM == 2 * K.EMBED_DIM
    assert K.S_VALUES == (1, 2, 3, 4)
    assert all(0 <= i < K.DEPTH for i in K.REGISTER_BLOCKS + K.CACHE_LAYERS) and K.CACHE_LAYERS[-1] == K.DEPTH - 1
    # resize-layer output sizes from the conv formulas, and via dense_resize_hw on the same layer types
    g = (K.GRID_H, K.GRID_W)
    convT = lambda n, k, s: (n - 1) * s + k                        # noqa: E731  (padding 0)
    conv = lambda n, k, s, p: (n + 2 * p - k) // s + 1              # noqa: E731
    want = (tuple(convT(n, 4, 4) for n in g), tuple(convT(n, 2, 2) for n in g), g,
            tuple(conv(n, 3, 2, 1) for n in g))
    assert K.RESIZE_HW == want, (K.RESIZE_HW, want)
    layers = (nn.ConvTranspose2d(1, 1, 4, 4), nn.ConvTranspose2d(1, 1, 2, 2), nn.Identity(), nn.Conv2d(1, 1, 3, 2, 1))
    assert tuple(T.dense_resize_hw(rl) for rl in layers) == K.RESIZE_HW
    assert K.FUSED_HW == K.RESIZE_HW[0] and (K.FUSED_HW[0] * K.SHUFFLE, K.FUSED_HW[1] * K.SHUFFLE) == (K.IMG_H, K.IMG_W)
    # the refinenet chain 4 -> 3 -> 2 -> 1 interpolates three times: 6 one-dimensional pairs
    assert K.DPT_UPSAMPLES == tuple((K.RESIZE_HW[i], K.RESIZE_HW[i - 1]) for i in (3, 2, 1))
    assert K.DPT_INTERP_W == ((11, 16, 32), (21, 32, 64), (42, 64, 128))
    assert K.DPT_INTERP_H == ((11, 21), (21, 42), (42, 84))
    assert K.DENSE_RAW_C == 2 * K.SHUFFLE ** 2 and K.POSE_PAD % T.TILE == 0 and K.POSE_PAD >= K.POSE_DIM
    # token order: one switch, resolved at call time
    assert K.TOKEN_ORDER in K.TOKEN_ORDERS and K.resolve_order(None) == K.TOKEN_ORDER
    with pytest.raises(ValueError):
        K.resolve_order("reversed")
    src = Path(K.__file__).read_text()
    assert len(re.findall(r"^TOKEN_ORDER\s*=", src, flags=re.M)) == 1, "TOKEN_ORDER must be defined on one line"
    for n_sp in (K.BB_N_SPECIAL, K.AGG_N_SPECIAL):
        n = n_sp + K.N_PATCHES
        for o in K.TOKEN_ORDERS:
            sr, pr = K.special_rows(n_sp, o), K.patch_rows(n_sp, o)
            assert len(sr) == n_sp and len(pr) == K.N_PATCHES
            assert sorted(list(sr) + list(pr)) == list(range(n))           # partition of [0, n)
            perm = K.token_perm(n_sp, o)
            assert sorted(perm) == list(range(n))                          # a permutation
            assert [perm[j] for j in sr] == list(range(n_sp))              # specials keep their inner order
            assert [perm[j] for j in pr] == list(range(n_sp, n))           # patches keep raster order
            x = torch.arange(n, dtype=torch.float32)[None, :, None]
            assert torch.equal(T.to_port_order(x, n_sp, o)[0, :, 0], torch.tensor(perm, dtype=torch.float32))
            assert torch.equal(T.from_port_order(T.to_port_order(x, n_sp, o), n_sp, o), x)
    assert K.bb_special_rows(K.SPECIAL_FIRST) == K.special_rows(K.BB_N_SPECIAL, K.SPECIAL_FIRST)
    for o in K.TOKEN_ORDERS:
        assert K.camera_row(o) == K.agg_special_rows(o)[K.CAMERA_INDEX_IN_SPECIAL]
        assert K.token_perm(K.AGG_N_SPECIAL, o)[K.camera_row(o)] == K.CAMERA_INDEX_IN_SPECIAL
    assert T.trace_region_bytes({}) == 1536 * 1024 * 1024 and T.l1_small_bytes({}) == 64 * 1024
    assert T.trace_region_bytes({"VGGT_TRACE_REGION_MB": "64"}) == 64 * 1024 * 1024


def test_constants_match_model(omega_model):
    m = omega_model
    agg, pe, ch, dh = m.aggregator, m.aggregator.patch_embed, m.camera_head, m.dense_head
    assert agg.patch_token_start == K.AGG_N_SPECIAL
    assert tuple(i for i, t in enumerate(agg.inter_frame_attention_types) if t == "register") == K.REGISTER_BLOCKS
    assert agg.cached_layer_indices == set(K.CACHE_LAYERS) and tuple(dh.intermediate_layer_idx) == K.CACHE_LAYERS
    assert pe.n_storage_tokens == K.N_STORAGE and pe.cls_token.shape[1] == K.N_CLS
    assert agg.patch_size == K.PATCH and pe.patch_size == K.PATCH and dh.patch_size == K.PATCH
    assert agg.depth == K.DEPTH == len(agg.frame_blocks) == len(agg.inter_frame_blocks) == len(pe.blocks)
    assert tuple(agg.camera_token.shape) == (1, 2, K.N_CAMERA, K.EMBED_DIM)
    assert tuple(agg.register_token.shape) == (1, 2, K.N_REGISTER, K.EMBED_DIM)
    for blk in (pe.blocks[0], agg.frame_blocks[0], agg.inter_frame_blocks[0]):
        assert blk.attn.num_heads == K.NUM_HEADS and blk.attn.qkv.in_features == K.EMBED_DIM
    assert pe.rope_embed.normalize_coords == "max" and agg.rope_embed.normalize_coords == "max"
    assert pe.rope_embed.D_head == agg.rope_embed.D_head == K.HEAD_DIM
    assert tuple(p.out_channels for p in dh.projects) == K.DENSE_OUT_CHANNELS
    assert all(getattr(dh.scratch, f"layer{i}_rn").out_channels == K.DENSE_FEATURES for i in (1, 2, 3, 4))
    assert tuple(T.dense_resize_hw(rl) for rl in dh.resize_layers) == K.RESIZE_HW
    assert dh.final_shuffle_factor == K.SHUFFLE
    assert dh.proj.out_channels == dh.proj_conf.out_channels == K.DENSE_RAW_C // 2
    assert len(ch.trunk) == 4 and ch.token_norm.weight.shape[0] == K.CAM_DIM
    a = ch.trunk[0].attn
    assert a.num_heads == K.CAM_HEADS and a.qkv.in_features // a.num_heads == K.CAM_HEAD_DIM
    assert ch.camera_branch[2].out_features == K.POSE_DIM


# =============================================================================== H3, H4 RoPE

def _rope_case(model, which):
    agg = model.aggregator
    if which == "bb":
        return agg.patch_embed.rope_embed, agg.patch_embed.blocks[0].attn, K.BB_N_SPECIAL, T.backbone_rope
    return agg.rope_embed, agg.frame_blocks[0].attn, K.AGG_N_SPECIAL, T.aggregator_rope


@ORDERS
@pytest.mark.parametrize("which", ["bb", "agg"])
def test_rope_table_from_module_matches_upstream_apply(omega_model, which, order):
    """D4 primary: the port's named (cos, sin) table, applied HF-style in port order, equals
    upstream ``SelfAttention.apply_rope(q, k, rope_embed(H=21, W=32))`` bit for bit."""
    rope_mod, attn, n_sp, table_fn = _rope_case(omega_model, which)
    torch.manual_seed(0)
    n = n_sp + K.N_PATCHES
    q = torch.randn(2, K.NUM_HEADS, n, K.HEAD_DIM)
    k = torch.randn(2, K.NUM_HEADS, n, K.HEAD_DIM)
    with torch.no_grad():
        q_ref, k_ref = attn.apply_rope(q, k, rope_mod(H=K.GRID_H, W=K.GRID_W))
    tab = table_fn(omega_model, order)
    assert tuple(tab.cos.shape) == tuple(tab.sin.shape) == (1, 1, n, K.HEAD_DIM)
    qp = T.to_port_order(q, n_sp, order)
    kp = T.to_port_order(k, n_sp, order)
    q_got = T.from_port_order(T.apply_rope_standard(qp, tab.cos, tab.sin), n_sp, order)
    k_got = T.from_port_order(T.apply_rope_standard(kp, tab.cos, tab.sin), n_sp, order)
    dq = (q_got - q_ref).abs().max().item()
    dk = (k_got - k_ref).abs().max().item()
    assert torch.equal(q_got, q_ref) and torch.equal(k_got, k_ref), \
        f"rope table mismatch ({which}, {order}): max|dq|={dq:.3e} max|dk|={dk:.3e}"
    sr = K.special_rows(n_sp, order)
    assert torch.equal(tab.cos[0, 0, sr.start:sr.stop], torch.ones(n_sp, K.HEAD_DIM)), "rope table mismatch: identity cos"
    assert torch.equal(tab.sin[0, 0, sr.start:sr.stop], torch.zeros(n_sp, K.HEAD_DIM)), "rope table mismatch: identity sin"


def test_rope_periods_come_from_checkpoint(omega_model):
    """Why the tables come from the loaded modules: the backbone ``periods`` buffer in the
    checkpoint is bf16-rounded, so the formula would give a different table."""
    agg = omega_model.aggregator
    d4 = K.HEAD_DIM // 4
    formula = 100.0 ** (2 * torch.arange(d4, dtype=torch.float32) / (K.HEAD_DIM // 2))
    bb = agg.patch_embed.rope_embed.periods.detach().float()
    ag = agg.rope_embed.periods.detach().float()
    assert not torch.allclose(bb, formula, rtol=1e-4, atol=0), "backbone periods unexpectedly equal the formula"
    assert torch.equal(bb, formula.to(torch.bfloat16).float()), "backbone periods are the bf16-rounded formula"
    assert torch.allclose(ag, formula, rtol=1e-6, atol=0), (ag, formula)


# =============================================================================== H5, H6 fold structure

def _all_block_kinds(model):
    agg = model.aggregator
    # kind -> (blocks, rope, qk_norm, scale_folded, head_dim)
    return {
        "backbone": (agg.patch_embed.blocks, True, False, True, K.HEAD_DIM),
        "frame": (agg.frame_blocks, True, True, True, K.HEAD_DIM),
        "inter": (agg.inter_frame_blocks, False, True, True, K.HEAD_DIM),
        "camera": (model.camera_head.trunk, False, False, False, K.CAM_HEAD_DIM),
    }


def test_fold_block_structure_all_blocks(omega_model):
    from vggt_omega.models.layers import LayerScale

    for kind, (blocks, rope, qk_norm, folded, dh) in _all_block_kinds(omega_model).items():
        for i, blk in enumerate(blocks):
            f = T.fold_block(blk, rope=rope)
            tag = f"{kind}[{i}]"
            assert isinstance(blk.ls1, LayerScale) and isinstance(blk.ls2, LayerScale), tag
            assert f.ls1 is not None and f.ls2 is not None, f"LayerScale missing: {tag}"
            assert torch.equal(f.ls1, blk.ls1.gamma.detach().float()), f"LayerScale missing: {tag} ls1 value"
            assert torch.equal(f.ls2, blk.ls2.gamma.detach().float()), f"LayerScale missing: {tag} ls2 value"
            assert (f.heads, f.head_dim) == (K.NUM_HEADS if kind != "camera" else K.CAM_HEADS, dh), tag
            assert (f.rope, f.qk_norm, f.scale_folded) == (rope, qk_norm, folded), tag
            assert f.scale == dh ** -0.5, tag
            C = f.heads * f.head_dim
            w_ref = blk.attn.qkv.weight.detach().t().float()
            assert torch.equal(f.qkv_w[:, C:2 * C], w_ref[:, C:2 * C]), f"K columns permuted or scaled: {tag}"
            assert torch.equal(f.qkv_w[:, 2 * C:], w_ref[:, 2 * C:]), f"V columns changed: {tag}"
            q_scale = f.scale if (folded and not qk_norm) else 1.0
            assert torch.equal(f.qkv_w[:, :C], w_ref[:, :C] * q_scale), f"Q columns: {tag}"
            if qk_norm:
                a = blk.attn
                assert torch.equal(f.qn_g, a.q_norm.weight.detach().float() * f.scale), f"q-norm fold: {tag}"
                assert torch.equal(f.qn_b, a.q_norm.bias.detach().float() * f.scale), f"q-norm fold: {tag}"
                assert torch.equal(f.kn_g, a.k_norm.weight.detach().float()), f"k-norm: {tag}"
                assert torch.equal(f.kn_b, a.k_norm.bias.detach().float()), f"k-norm: {tag}"
                assert f.qn_eps == float(a.q_norm.eps) == float(a.k_norm.eps), tag
            else:
                assert f.qn_g is None and f.kn_g is None and f.qn_eps is None, tag
            assert f.ln1_eps == float(blk.norm1.eps) and f.ln2_eps == float(blk.norm2.eps), tag


def test_fold_qkv_bias_values(omega_model):
    """D3 (camera part): the folded qkv bias is ``bias * bias_mask`` with both read from the
    checkpoint.  Camera trunk: K third zero, Q and V thirds non-zero.  Backbone, frame and inter
    blocks: the effective bias is zero in this checkpoint, so no bias is uploaded.  Every block is
    checked (camera trunk first) and all mismatches are reported together."""
    kinds = _all_block_kinds(omega_model)
    errors = []
    for kind in ("camera", "backbone", "frame", "inter"):
        blocks, rope, qk_norm, folded, dh = kinds[kind]
        for i, blk in enumerate(blocks):
            f = T.fold_block(blk, rope=rope)
            q = blk.attn.qkv
            eff = q.bias.detach().float() * q.bias_mask.detach().float()
            C = f.heads * f.head_dim
            tag = f"{kind}[{i}]"
            if kind == "camera":
                if f.qkv_b is None:
                    errors.append(f"camera trunk folded bias: {tag} is None")
                    continue
                if not torch.equal(f.qkv_b, eff):
                    errors.append(f"camera trunk folded bias: {tag} != bias * bias_mask")
                if bool(f.qkv_b[C:2 * C].abs().max() > 0):
                    errors.append(f"camera trunk folded bias: {tag} K third non-zero")
                if not (bool(f.qkv_b[:C].abs().max() > 0) and bool(f.qkv_b[2 * C:].abs().max() > 0)):
                    errors.append(f"camera trunk folded bias: {tag} Q/V thirds zero")
            else:
                assert not bool(eff.abs().max() > 0), f"{tag}: checkpoint effective bias is non-zero"
                if f.qkv_b is not None:
                    errors.append(f"folded bias: {tag} uploads a bias although bias * bias_mask == 0")
    assert not errors, " || ".join(errors[:6]) + (f" || ... {len(errors)} in total" if len(errors) > 6 else "")


# =============================================================================== H7-H10 blocks

BB_BLOCKS = (0, 12, 23)
FRAME_BLOCKS = (0, 5, 23)
INTER_BLOCKS = (0, 23)


@ORDERS
def test_block_backbone_matches_upstream(omega_model, order):
    pe = omega_model.aggregator.patch_embed
    tab = T.backbone_rope(omega_model, order)
    cases = []
    with torch.no_grad():
        sincos = pe.rope_embed(H=K.GRID_H, W=K.GRID_W)
        for i in BB_BLOCKS:
            torch.manual_seed(i)
            x = torch.randn(2, K.BB_TOKENS, K.EMBED_DIM)
            blk = pe.blocks[i]
            ref = blk(x, sincos)
            got = mirror.block_forward(T.fold_block(blk, rope=True), T.to_port_order(x, K.BB_N_SPECIAL, order), tab)
            got = T.from_port_order(got, K.BB_N_SPECIAL, order)
            cases.append((got, ref, x, f"block delta mismatch: backbone[{i}] {order}"))
    _check_blocks(cases)


@ORDERS
def test_block_frame_matches_upstream(omega_model, order):
    """D1, D2, D3 primary."""
    agg = omega_model.aggregator
    tab = T.aggregator_rope(omega_model, order)
    cases = []
    with torch.no_grad():
        sincos = agg.rope_embed(H=K.GRID_H, W=K.GRID_W)
        for i in FRAME_BLOCKS:
            torch.manual_seed(100 + i)
            x = torch.randn(2, K.AGG_TOKENS, K.EMBED_DIM)
            blk = agg.frame_blocks[i]
            ref = blk(x, sincos)
            got = mirror.block_forward(T.fold_block(blk, rope=True), T.to_port_order(x, K.AGG_N_SPECIAL, order), tab)
            got = T.from_port_order(got, K.AGG_N_SPECIAL, order)
            cases.append((got, ref, x, f"block delta mismatch: frame[{i}] {order}"))
    _check_blocks(cases)


@ORDERS
def test_block_inter_global_matches_upstream(omega_model, order):
    agg = omega_model.aggregator
    cases = []
    with torch.no_grad():
        for i in INTER_BLOCKS:
            torch.manual_seed(200 + i)
            x = torch.randn(1, 2 * K.AGG_TOKENS, K.EMBED_DIM)
            blk = agg.inter_frame_blocks[i]
            ref = blk(x, None)
            got = mirror.block_forward(T.fold_block(blk, rope=False), _per_frame_to_port(x, K.AGG_N_SPECIAL, order), None)
            got = _per_frame_from_port(got, K.AGG_N_SPECIAL, order)
            cases.append((got, ref, x, f"block delta mismatch: inter[{i}] {order}"))
    _check_blocks(cases)


def test_block_camera_trunk_matches_upstream(omega_model):
    trunk = omega_model.camera_head.trunk
    cases = []
    with torch.no_grad():
        for i, blk in enumerate(trunk):
            torch.manual_seed(300 + i)
            x = torch.randn(1, 4 * K.AGG_N_SPECIAL, K.CAM_DIM)
            ref = blk(x, None)
            got = mirror.block_forward(T.fold_block(blk, rope=False), x, None)
            cases.append((got, ref, x, f"block delta mismatch: camera trunk[{i}]"))
    _check_blocks(cases)


# =============================================================================== H11 token order

@pytest.mark.parametrize("S", [1, 3])
def test_token_order_equivalence(omega_model, S):
    """Both token orders give the same result up to a row permutation (fp32 reassociation only),
    and special_first equals upstream: (a) frame block 3, (b) global block 4, (c) the register
    stage at block 2, (d) the token assembly (bit-equal)."""
    from vggt_omega.models.aggregator import slice_expand_and_flatten

    agg = omega_model.aggregator
    nA = K.AGG_N_SPECIAL
    with torch.no_grad():
        # (a) frame block 3
        torch.manual_seed(400 + S)
        x = torch.randn(S, K.AGG_TOKENS, K.EMBED_DIM)
        blk = agg.frame_blocks[3]
        ref = blk(x, agg.rope_embed(H=K.GRID_H, W=K.GRID_W))
        f = T.fold_block(blk, rope=True)
        got = {o: T.from_port_order(mirror.block_forward(f, T.to_port_order(x, nA, o), T.aggregator_rope(omega_model, o)), nA, o)
               for o in TOKEN_ORDERS}
        assert_block_close(got[K.PATCH_FIRST], got[K.SPECIAL_FIRST], x, tag=f"block delta mismatch: order frame[3] S={S}")
        assert_block_close(got[K.SPECIAL_FIRST], ref, x, tag=f"block delta mismatch: frame[3] vs upstream S={S}")
        # (b) global block 4
        assert agg.inter_frame_attention_types[4] == "global"
        xg = torch.randn(1, S * K.AGG_TOKENS, K.EMBED_DIM)
        blk = agg.inter_frame_blocks[4]
        ref = blk(xg, None)
        f = T.fold_block(blk, rope=False)
        got = {o: _per_frame_from_port(mirror.block_forward(f, _per_frame_to_port(xg, nA, o), None), nA, o)
               for o in TOKEN_ORDERS}
        assert_block_close(got[K.PATCH_FIRST], got[K.SPECIAL_FIRST], xg, tag=f"block delta mismatch: order global[4] S={S}")
        assert_block_close(got[K.SPECIAL_FIRST], ref, xg, tag=f"block delta mismatch: global[4] vs upstream S={S}")
        # (c) register stage at block 2
        assert agg.inter_frame_attention_types[2] == "register"
        tok = torch.randn(S, K.AGG_TOKENS, K.EMBED_DIM)
        ref = agg._run_inter_frame_attention_block(tok.clone(), 1, S, K.AGG_TOKENS, K.EMBED_DIM, 2, "register")[0]
        f = T.fold_block(agg.inter_frame_blocks[2], rope=False)
        got = {}
        for o in TOKEN_ORDERS:
            out_port = mirror.register_stage(f, T.to_port_order(tok, nA, o), S, o)
            pr = K.agg_patch_rows(o)
            assert torch.equal(out_port[:, pr.start:pr.stop], T.to_port_order(tok, nA, o)[:, pr.start:pr.stop]), \
                "register stage changed patch rows"
            got[o] = T.from_port_order(out_port, nA, o)
        assert_block_close(got[K.PATCH_FIRST], got[K.SPECIAL_FIRST], tok, tag=f"block delta mismatch: order register[2] S={S}")
        assert_block_close(got[K.SPECIAL_FIRST], ref, tok, tag=f"block delta mismatch: register[2] vs upstream S={S}")
        # (d) assembly
        n_bb_prefix, _ = _upstream_prefix_split(omega_model)
        x_norm = torch.randn(S, K.BB_TOKENS, K.EMBED_DIM)
        ref = torch.cat([slice_expand_and_flatten(agg.camera_token, 1, S),
                         slice_expand_and_flatten(agg.register_token, 1, S),
                         x_norm[:, n_bb_prefix:]], dim=1)
        for o in TOKEN_ORDERS:
            a = T.assemble_tokens_torch(T.to_port_order(x_norm, K.BB_N_SPECIAL, o), agg.camera_token, agg.register_token, o)
            assert tuple(a.shape) == (S, K.AGG_TOKENS, K.EMBED_DIM)
            assert torch.equal(T.from_port_order(a, nA, o), ref), f"assembly mismatch ({o})"


# =============================================================================== H12 resconv (graph code)

@pytest.fixture(scope="module")
def resconv_port(omega_model):
    """The real ``TtVggtOmega`` runtime (``parts=()``) on the numeric fake ttnn."""
    import torch_ttnn
    from models.demos.vggt_omega.tt.ttnn_vggt_omega import TtVggtOmega

    return TtVggtOmega(omega_model, torch_ttnn.FakeDevice(), parts=(), ttnn_module=torch_ttnn)


@pytest.mark.parametrize("hw", [(11, 16), (84, 128)], ids=["11x16", "84x128"])
@pytest.mark.parametrize("r", [1, 2, 3, 4], ids=[f"refinenet{r}" for r in (1, 2, 3, 4)])
def test_resconv_graph_code_matches_upstream(omega_model, resconv_port, r, hw):
    """D5 primary: runs the device graph's own ``TtVggtOmega._resconv`` on ``torch_ttnn`` against
    upstream ``ResidualConvUnit`` (conv weights and biases rounded to bf16, as the port uploads them)."""
    import copy

    import torch_ttnn

    unit_mod = getattr(omega_model.dense_head.scratch, f"refinenet{r}").resConfUnit2
    port = resconv_port
    H, W = hw
    ch = unit_mod.conv1.in_channels
    unit = port._conv_unit(unit_mod)
    torch.manual_seed(800 + r)
    x = torch.randn(1, 1, H * W, ch)
    xt = torch_ttnn.from_torch(x, dtype=torch_ttnn.float32, layout=torch_ttnn.TILE_LAYOUT, device=port.device)
    out = port._resconv(xt, unit, 1, H, W, ch)
    assert not xt._freed, "_resconv consumed its input"
    got = torch_ttnn.to_torch(out).float().reshape(H, W, ch).permute(2, 0, 1)[None]
    ref_unit = copy.deepcopy(unit_mod)
    with torch.no_grad():
        for conv in (ref_unit.conv1, ref_unit.conv2):
            conv.weight.copy_(conv.weight.to(torch.bfloat16).float())
            conv.bias.copy_(conv.bias.to(torch.bfloat16).float())
        ref = ref_unit(x.reshape(H, W, ch).permute(2, 0, 1)[None])
    err = (got - ref).abs().max().item()
    scale = ref.abs().max().item()
    print(f"[host-proof] resconv refinenet{r} {H}x{W}: max|d|={err:.3e} max|ref|={scale:.3e}")
    assert err <= 1e-4 * scale, f"resconv mismatch (refinenet{r}, {H}x{W}): max|d|={err:.3e} max|ref|={scale:.3e}"


# =============================================================================== H13-H16 dense head

def test_interp_tables_six_pairs():
    from vggt_omega.models.heads.dense_head import custom_interpolate

    tabs = T.dense_interp_tables()
    assert len(tabs) == 6
    for key, t in tabs.items():
        for g in ("g0", "g1"):
            G = t[g]
            assert bool(((G == 0) | (G == 1)).all()) and torch.equal(G.sum(-1), torch.ones(G.shape[:-1])), key
            assert torch.equal(G.to(torch.bfloat16).float(), G), key
        n_in, n_out = (key[2], key[3]) if key[0] == "w" else (key[1], key[2])
        A = (t["g0"][0] * t["w0"][0] + t["g1"][0] * t["w1"][0]).double()
        assert torch.allclose(A, T.interp_matrix(n_in, n_out), atol=1e-7, rtol=0), key
        if key[0] == "w":
            assert tuple(t["g0"].shape) == (key[1], n_out, n_in), key        # batch = vertical size of the input
        else:
            assert tuple(t["g0"].shape) == (1, n_out, n_in), key
        assert tuple(t["w0"].shape) == tuple(t["w1"].shape) == (1, n_out, 1), key
    torch.manual_seed(0)
    C = 8
    for (hi, wi), (ho, wo) in K.DPT_UPSAMPLES:
        x = torch.randn(1, C, hi, wi)
        tw, th = tabs[("w", hi, wi, wo)], tabs[("h", hi, ho)]
        xh = x[0].permute(1, 2, 0)                                           # (hi, wi, C)
        y1 = (tw["g0"] @ xh) * tw["w0"] + (tw["g1"] @ xh) * tw["w1"]          # (hi, wo, C)
        y2 = y1.reshape(1, hi, wo * C)
        y3 = (th["g0"] @ y2) * th["w0"] + (th["g1"] @ y2) * th["w1"]          # (1, ho, wo*C)
        got = y3.reshape(ho, wo, C).permute(2, 0, 1)[None]
        ref = F.interpolate(x, size=(ho, wo), mode="bilinear", align_corners=True)
        ref_up = custom_interpolate(x, size=(ho, wo), mode="bilinear", align_corners=True)
        assert torch.allclose(got, ref, atol=1e-4, rtol=0), ((hi, wi), (got - ref).abs().max())
        assert torch.allclose(got, ref_up, atol=1e-4, rtol=0), ((hi, wi), (got - ref_up).abs().max())


def test_dense_pos_embed_tables_match_upstream():
    from vggt_omega.models.heads.dense_head import DenseHead

    for C in (256, 512, 1024):
        z = torch.zeros(1, C, K.GRID_H, K.GRID_W)
        ref = DenseHead._apply_pos_embed(None, z, K.IMG_W, K.IMG_H)[0].permute(1, 2, 0).reshape(1, K.N_PATCHES, C)
        got = T.dense_pos_embed_tokens(C)
        assert torch.equal(got, ref), C
        swapped = DenseHead._apply_pos_embed(None, z, K.IMG_H, K.IMG_W)[0].permute(1, 2, 0).reshape(1, K.N_PATCHES, C)
        assert not torch.equal(got, swapped), "the (width, height) order of _apply_pos_embed must matter"
    h, w = K.FUSED_HW
    z = torch.zeros(1, K.DENSE_FEATURES, h, w)
    ref = DenseHead._apply_pos_embed(None, z, K.IMG_W, K.IMG_H)[0].permute(1, 2, 0).reshape(1, 1, h * w, K.DENSE_FEATURES)
    assert torch.equal(T.dense_pos_embed_flat(K.DENSE_FEATURES), ref)


def test_dense_out_linear_and_host_shuffle(omega_model):
    dh = omega_model.dense_head
    torch.manual_seed(0)
    S = 2
    h, w = K.FUSED_HW
    # host shuffle == F.pixel_shuffle on each half
    raw_nchw = torch.randn(S, K.DENSE_RAW_C, h, w)
    sh = omega_host.shuffle_host(raw_nchw.permute(0, 2, 3, 1).contiguous())
    half = K.DENSE_RAW_C // 2
    assert torch.equal(sh[:, 0], F.pixel_shuffle(raw_nchw[:, :half], K.SHUFFLE)[:, 0])
    assert torch.equal(sh[:, 1], F.pixel_shuffle(raw_nchw[:, half:], K.SHUFFLE)[:, 0])
    # the two 1x1 heads as one linear + host shuffle + activations
    fused = torch.randn(S, K.DENSE_FEATURES, h, w)
    with torch.no_grad():
        dl = F.pixel_shuffle(dh.proj(fused), K.SHUFFLE).permute(0, 2, 3, 1)
        cl = F.pixel_shuffle(dh.proj_conf(fused), K.SHUFFLE).permute(0, 2, 3, 1).squeeze(-1)
        ref_depth = torch.exp(dl).view(1, S, K.IMG_H, K.IMG_W, 1)
        ref_conf = (1.0 + torch.exp(cl)).view(1, S, K.IMG_H, K.IMG_W)
        wt, b = T.dense_out_weight(dh)
        assert tuple(wt.shape) == (K.DENSE_FEATURES, K.DENSE_RAW_C) and tuple(b.shape) == (K.DENSE_RAW_C,)
        flat = fused.permute(0, 2, 3, 1).reshape(S, h * w, K.DENSE_FEATURES)
        raw = flat @ wt + b
        depth, conf = omega_host.finish_dense([raw[s].reshape(1, 1, h * w, K.DENSE_RAW_C) for s in range(S)])
        depth2, conf2 = omega_host.finish_dense(raw)
    assert torch.equal(depth, depth2) and torch.equal(conf, conf2)
    for got, ref, name in ((depth, ref_depth, "depth"), (conf, ref_conf, "depth_conf")):
        assert got.shape == ref.shape, name
        err = (got - ref).abs().max().item()
        lim = 1e-5 * ref.abs().max().item()
        print(f"[host-proof] dense out {name}: max|d|={err:.3e} max|ref|={ref.abs().max().item():.3e}")
        assert err <= lim, f"dense out {name}: max|d|={err:.3e} > {lim:.3e}"


def _logits(depth, conf):
    return torch.log(depth.double()), torch.log(conf.double() - 1.0)


@ORDERS
def test_dense_head_chain_matches_upstream(omega_model, order):
    dh = omega_model.dense_head
    _, start = _upstream_prefix_split(omega_model)
    torch.manual_seed(500)
    tokens = [None] * K.DEPTH
    for i in K.CACHE_LAYERS:
        tokens[i] = torch.randn(1, 1, K.AGG_TOKENS, 2 * K.EMBED_DIM)
    images = torch.zeros(1, 1, 3, K.IMG_H, K.IMG_W)
    with torch.no_grad():
        ref_d, ref_c = dh(tokens, images=images, patch_token_start=start)
        caches_port = [T.to_port_order(tokens[i][0], K.AGG_N_SPECIAL, order) for i in K.CACHE_LAYERS]
        got_d, got_c = mirror.dense_head(omega_model, caches_port, order)
    assert got_d.shape == ref_d.shape and got_c.shape == ref_c.shape
    for name, g, r in zip(("log depth", "log(conf-1)"), _logits(got_d, got_c), _logits(ref_d, ref_c)):
        assert bool(torch.isfinite(r).all()) and bool(torch.isfinite(g).all()), name
        p = pcc64(g, r)
        err = (g - r).abs().max().item()
        scale = r.abs().max().item()
        print(f"[host-proof] dense chain {order} {name}: pcc64={p:.9f} max|d|/max|ref|={err / scale:.3e}")
        assert p >= 0.99999 and err <= 1e-3 * scale, \
            f"dense chain mismatch ({order}, {name}): pcc64={p:.9f} max|d|={err:.3e} max|ref|={scale:.3e}"


# =============================================================================== H17 camera head

@ORDERS
@pytest.mark.parametrize("S", [1, 4])
def test_camera_head_matches_upstream(omega_model, S, order):
    ch = omega_model.camera_head
    _, start = _upstream_prefix_split(omega_model)
    torch.manual_seed(600 + S)
    cache_23 = torch.randn(1, S, K.AGG_TOKENS, 2 * K.EMBED_DIM)
    with torch.no_grad():
        ref = ch([None] * (K.DEPTH - 1) + [cache_23], patch_token_start=start)
        port = T.to_port_order(cache_23[0], K.AGG_N_SPECIAL, order)            # (S, 689, 2048)
        sr = K.agg_special_rows(order)
        got = mirror.camera_head(omega_model, port[:, sr.start:sr.stop], S)
    assert got.shape == ref.shape == (1, S, K.POSE_DIM)
    p = pcc64(got, ref)
    err = (got - ref).abs().max().item()
    scale = ref.abs().max().item()
    print(f"[host-proof] camera head S={S} {order}: pcc64={p:.9f} max|d|/max|ref|={err / scale:.3e}")
    assert p >= 0.999999 and err <= 1e-4 * scale, \
        f"camera head mismatch (S={S}, {order}): pcc64={p:.9f} max|d|={err:.3e} max|ref|={scale:.3e}"


# =============================================================================== H18 host embed

@ORDERS
def test_host_embed_matches_upstream(omega_model, order):
    agg = omega_model.aggregator
    torch.manual_seed(700)
    S = 2
    images = torch.rand(1, S, 3, K.IMG_H, K.IMG_W)
    with torch.no_grad():
        got = omega_host.backbone_input_tokens(omega_model, images, order)
        x = ((images - agg._resnet_mean) / agg._resnet_std).view(S, 3, K.IMG_H, K.IMG_W)
        ref, _ = agg.patch_embed.prepare_tokens_with_masks(x)
    assert tuple(got.shape) == (S, K.BB_TOKENS, K.EMBED_DIM)
    assert torch.equal(T.from_port_order(got, K.BB_N_SPECIAL, order), ref)
    assert omega_host.check_images(images) == S
    for bad in (torch.zeros(1, 1, 3, 416, 416), torch.zeros(1, 5, 3, K.IMG_H, K.IMG_W),
                torch.zeros(S, 3, K.IMG_H, K.IMG_W), torch.zeros(1, 0, 3, K.IMG_H, K.IMG_W)):
        with pytest.raises(ValueError):
            omega_host.check_images(bad)
