# Derived from changh95/tt-vggt @51e97e7, models/demos/vggt/tt/fused_tables.py (Apache-2.0; see NOTICE, third_party/APACHE-2.0.txt).
# Modified (수정함) for VGGT-Omega in tt-vggt-omega.
"""Torch-only constant tables and exact reformulations for the VGGT-Omega port (336x512).

Everything here is plain ``torch`` (no ``ttnn``; ``vggt_omega`` is imported lazily inside
functions) so the reformulations the device graph (``ttnn_vggt_omega.py``) relies on can be
proven against upstream on any host (``models/tests/test_omega_host.py``).

Kept verbatim from tt-vggt ``fused_tables.py``: knob parsing (``fused_option``, ``fused_int``),
``pad_to_tile``, the B2 scale fold (``attention_scale``, ``scale_fold_is_exact``, ``fold_qkv``,
``fold_qk_norm``, ``permute_head_columns``), ``rope_perm`` (used only by the D2 mutant and docs),
``rotate_half``/``apply_rope_standard``, ``special_token_table``, the B6 interpolation tables and
the B7 DPT pos-embed helpers (``dpt_pos_embed_hwc`` defaults now 512 x 336).

New for Omega: token-order mapping (``to_port_order``/``from_port_order``), RoPE tables taken
from the loaded ``rope_embed`` modules (``RopeTable``; D4 site), the block fold (``BlockFold``,
``fold_block``; D1/D2/D3 sites), assembly reference, patch gather matrix, camera branch weights
and the (H, W)-pair dense-head tables.  Every row index comes from ``omega_constants``.
"""
from __future__ import annotations

import math
import os
from dataclasses import dataclass
from typing import Dict, Mapping, Optional, Sequence, Tuple

import torch
import torch.nn as nn

from models.demos.vggt_omega.tt.omega_constants import (
    AGG_N_SPECIAL,
    AGG_TOKENS,
    BB_N_SPECIAL,
    DPT_INTERP_H,
    DPT_INTERP_W,
    FUSED_HW,
    GRID_H,
    GRID_W,
    HEAD_DIM,
    IMG_H,
    IMG_W,
    N_PATCHES,
    POS_EMBED_RATIO,
    POSE_DIM,
    POSE_PAD,
    SHUFFLE,
    SPECIAL_FIRST,
    agg_patch_rows,
    bb_patch_rows,
    patch_rows,
    resolve_order,
    token_perm,
)

TILE = 32


# ----------------------------------------------------------------------------- knobs

def fused_option(name: str, default: str, choices: Sequence[str],
                 env: Optional[Mapping[str, str]] = None) -> str:
    """Read sub-knob ``VGGT_FUSED_<name>`` (lower-cased) and validate it against ``choices``."""
    env = os.environ if env is None else env
    raw = str(env.get(f"VGGT_FUSED_{name}", default)).strip().lower() or default
    if raw not in choices:
        raise RuntimeError(f"VGGT_FUSED_{name}={raw!r}: expected one of {list(choices)}")
    return raw


def fused_int(name: str, default: int, env: Optional[Mapping[str, str]] = None) -> int:
    env = os.environ if env is None else env
    raw = str(env.get(f"VGGT_FUSED_{name}", "")).strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        raise RuntimeError(f"VGGT_FUSED_{name}={raw!r} is not an integer") from None


def trace_region_bytes(env: Optional[Mapping[str, str]] = None) -> int:
    """Trace region to reserve when opening the device: ``VGGT_TRACE_REGION_MB`` (default 1536) MiB.
    Multiple coexisting traces need a pre-allocated region (tt-metal issue 48869)."""
    env = os.environ if env is None else env
    raw = str(env.get("VGGT_TRACE_REGION_MB", "1536")).strip() or "1536"
    return int(raw) * 1024 * 1024


def l1_small_bytes(env: Optional[Mapping[str, str]] = None) -> int:
    """``l1_small_size`` for ``ttnn.open_device``: ``VGGT_L1_SMALL_KB`` KiB (default 64).  conv2d
    keeps its sliding-window config tensors in the L1_SMALL region per distinct conv shape."""
    env = os.environ if env is None else env
    raw = str(env.get("VGGT_L1_SMALL_KB", "64")).strip() or "64"
    return int(raw) * 1024


def pad_to_tile(n: int, tile: int = TILE) -> int:
    return -(-n // tile) * tile


# ----------------------------------------------------------------------------- token order

def _perm_index(n_special: int, order, inverse: bool) -> torch.Tensor:
    perm = torch.tensor(token_perm(n_special, order), dtype=torch.long)
    if not inverse:
        return perm
    inv = torch.empty_like(perm)
    inv[perm] = torch.arange(perm.numel())
    return inv


def _check_rows(t: torch.Tensor, n_special: int, dim: int) -> None:
    n = n_special + N_PATCHES
    if t.shape[dim] != n:
        raise ValueError(f"expected {n} rows on dim {dim} (n_special={n_special}), got shape {tuple(t.shape)}")


def to_port_order(t: torch.Tensor, n_special: int, order=None, dim: int = -2) -> torch.Tensor:
    """Upstream ``[special | patch]`` rows -> port order (``TOKEN_ORDER`` when ``order`` is None).
    Port row j holds upstream row ``token_perm(n_special, order)[j]``.  Returns a new tensor."""
    _check_rows(t, n_special, dim)
    return t.index_select(dim, _perm_index(n_special, order, inverse=False).to(t.device))


def from_port_order(t: torch.Tensor, n_special: int, order=None, dim: int = -2) -> torch.Tensor:
    """Inverse of ``to_port_order``: port order -> upstream ``[special | patch]``."""
    _check_rows(t, n_special, dim)
    return t.index_select(dim, _perm_index(n_special, order, inverse=True).to(t.device))


# ----------------------------------------------------------------------------- B2 scale fold

def attention_scale(head_dim: int) -> float:
    return head_dim ** -0.5


def scale_fold_is_exact(head_dim: int) -> bool:
    """True iff ``1/sqrt(head_dim)`` is a power of two, i.e. multiplying bf16/fp32 weights by
    it is an exponent shift (bit-exact, denormals aside).  ``Dh = 64 -> 1/8`` yes,
    ``Dh = 128`` (camera trunk) no."""
    if head_dim <= 0:
        return False
    log2 = math.log2(head_dim)
    return abs(log2 - round(log2)) < 1e-9 and int(round(log2)) % 2 == 0


# ----------------------------------------------------------------------------- RoPE
# ``rope_perm`` is NOT used by the port: Omega's RoPE is already rotate-half (HF) layout and
# ``fold_block`` keeps ``perm = None``.  It is kept for the D2 mutation check and the docs.

def rope_perm(head_dim: int = HEAD_DIM) -> torch.Tensor:
    """Column permutation ``[v0..q-1, h0..q-1, vq..2q-1, hq..2q-1]`` with ``q = head_dim/4``;
    ``x[..., perm]`` puts the two rotate-half pairs of VGGT's 2-D RoPE at HF midpoint distance.
    perm[j] is the ORIGINAL column that lands at permuted position j."""
    assert head_dim % 4 == 0, head_dim
    q = head_dim // 4
    v_lo = list(range(0, q))                 # vertical half, first quarter
    v_hi = list(range(q, 2 * q))             # vertical half, second quarter
    h_lo = list(range(2 * q, 3 * q))         # horizontal half, first quarter
    h_hi = list(range(3 * q, 4 * q))         # horizontal half, second quarter
    return torch.tensor(v_lo + h_lo + v_hi + h_hi, dtype=torch.long)


def rotate_half(x: torch.Tensor) -> torch.Tensor:
    d = x.shape[-1] // 2
    return torch.cat((-x[..., d:], x[..., :d]), dim=-1)


def apply_rope_standard(x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
    """HF-style RoPE on the full last dim (what ``ttnn.experimental.rotary_embedding`` computes).
    ``x (B, H, N, D)``, ``cos/sin (1, 1, N, D)``."""
    return x * cos + rotate_half(x) * sin


@dataclass(frozen=True)
class RopeTable:
    """PORT convention: cos first, named fields; downstream code never unpacks it positionally."""
    cos: torch.Tensor   # (1, 1, n_special + 672, 64) fp32
    sin: torch.Tensor   # same


def rope_table_from_module(rope_module, n_special: int, order=None) -> RopeTable:
    """RoPE table of one frame in port order from the loaded ``RopePositionEmbedding`` module
    (its ``periods`` buffer comes from the checkpoint; coordinates are normalised by the long side).
    Special rows are identity rows (cos 1, sin 0), so upstream's "no RoPE on the prefix" holds in
    either token order.  This is the ONLY place that unpacks upstream's ``(sin, cos)`` tuple."""
    assert not rope_module.training, "rope_embed must be in eval mode (training jitters the coordinates)"
    with torch.no_grad():
        sin, cos = rope_module(H=GRID_H, W=GRID_W)  # D4: upstream RopePositionEmbedding.forward returns (sin, cos)
    assert cos.shape == sin.shape and cos.shape[0] == N_PATCHES, (tuple(cos.shape), tuple(sin.shape))
    n = n_special + N_PATCHES
    d = cos.shape[-1]
    cos_t = torch.ones(n, d, dtype=torch.float32)
    sin_t = torch.zeros(n, d, dtype=torch.float32)
    rows = patch_rows(n_special, order)
    cos_t[rows.start:rows.stop] = cos.detach().to(torch.float32)
    sin_t[rows.start:rows.stop] = sin.detach().to(torch.float32)
    return RopeTable(cos=cos_t[None, None].contiguous(), sin=sin_t[None, None].contiguous())


def backbone_rope(model, order=None) -> RopeTable:
    """(1, 1, 677, 64) table from ``model.aggregator.patch_embed.rope_embed``."""
    return rope_table_from_module(model.aggregator.patch_embed.rope_embed, BB_N_SPECIAL, order)


def aggregator_rope(model, order=None) -> RopeTable:
    """(1, 1, 689, 64) table from ``model.aggregator.rope_embed``.  Global, register and camera
    blocks have no RoPE (``rope=None``)."""
    return rope_table_from_module(model.aggregator.rope_embed, AGG_N_SPECIAL, order)


# ----------------------------------------------------------------------------- block fold

def permute_head_columns(w_t: torch.Tensor, num_heads: int, head_dim: int, perm: torch.Tensor,
                         sections: Sequence[int] = (0, 1)) -> torch.Tensor:
    """Permute the per-head columns of a transposed fused-qkv weight ``w_t (in, 3*H*Dh)`` (or a
    bias ``(3*H*Dh,)``) for the sections listed (0 = Q, 1 = K, 2 = V).  Column
    ``sec*H*Dh + h*Dh + j`` of the result is column ``sec*H*Dh + h*Dh + perm[j]`` of the input."""
    C = num_heads * head_dim
    idx = torch.arange(3 * C)
    for sec in sections:
        for h in range(num_heads):
            base = sec * C + h * head_dim
            idx[base:base + head_dim] = base + perm
    return w_t[..., idx].clone()


def fold_qkv(weight_t: torch.Tensor, bias: Optional[torch.Tensor], num_heads: int, head_dim: int,
             *, fold_scale: bool, perm: Optional[torch.Tensor]) -> Tuple[torch.Tensor, Optional[torch.Tensor]]:
    """Fold B2/B3 into a transposed qkv weight ``(in, 3*C)`` and bias ``(3*C,)``:
    ``fold_scale`` multiplies the Q columns by ``1/sqrt(head_dim)`` (only call with
    ``scale_fold_is_exact(head_dim)``), ``perm`` permutes the Q and K head columns.
    Returns new tensors (inputs untouched)."""
    C = num_heads * head_dim
    w = weight_t.clone()
    b = bias.clone() if bias is not None else None
    if fold_scale:
        s = attention_scale(head_dim)
        w[..., :C] = w[..., :C] * s
        if b is not None:
            b[..., :C] = b[..., :C] * s
    if perm is not None:
        w = permute_head_columns(w, num_heads, head_dim, perm, sections=(0, 1))
        if b is not None:
            b = permute_head_columns(b, num_heads, head_dim, perm, sections=(0, 1))
    return w, b


def fold_qk_norm(gamma: torch.Tensor, beta: torch.Tensor, perm: Optional[torch.Tensor],
                 scale: float = 1.0) -> Tuple[torch.Tensor, torch.Tensor]:
    """q/k-norm affine ``(Dh,)`` after the column permutation and (for q) the scale fold.
    LayerNorm over the head dim is permutation-equivariant, so ``LN(x[perm]) * g[perm] + b[perm]
    == (LN(x) * g + b)[perm]``; multiplying g and b by a power of two commutes with every
    rounding step of the kernel."""
    g = gamma.clone()
    b = beta.clone()
    if perm is not None:
        g = g[perm]
        b = b[perm]
    if scale != 1.0:
        g = g * scale
        b = b * scale
    return g, b


@dataclass
class BlockFold:
    """Host fp32 fold of one upstream ``SelfAttentionBlock`` (what ``_upload_fold`` uploads)."""
    heads: int
    head_dim: int
    qk_norm: bool
    rope: bool
    scale_folded: bool
    scale: float
    ln1_g: torch.Tensor
    ln1_b: torch.Tensor
    ln1_eps: float
    ln2_g: torch.Tensor
    ln2_b: torch.Tensor
    ln2_eps: float
    qkv_w: torch.Tensor                 # (C, 3C) transposed, B2-folded, NO permutation
    qkv_b: Optional[torch.Tensor]       # (3C,) = bias * bias_mask (B2-folded); None when all zero
    proj_w: torch.Tensor                # (C, C) transposed
    proj_b: Optional[torch.Tensor]      # (C,)
    fc1_w: torch.Tensor                 # (C, 4C)
    fc1_b: torch.Tensor                 # (4C,)
    fc2_w: torch.Tensor                 # (4C, C)
    fc2_b: torch.Tensor                 # (C,)
    ls1: Optional[torch.Tensor]         # (C,) gamma or None
    ls2: Optional[torch.Tensor]
    qn_g: Optional[torch.Tensor]        # (Dh,)
    qn_b: Optional[torch.Tensor]
    kn_g: Optional[torch.Tensor]
    kn_b: Optional[torch.Tensor]
    qn_eps: Optional[float]


def _t(w: torch.Tensor) -> torch.Tensor:
    return w.detach().t().contiguous().float()


def _f(t: Optional[torch.Tensor]) -> Optional[torch.Tensor]:
    return t.detach().float().clone() if t is not None else None


def fold_block(blk, *, rope: bool) -> BlockFold:
    """Fold one upstream ``SelfAttentionBlock`` (backbone, frame, inter-frame or camera trunk).

    Follows tt-vggt ``_block_params`` (``ttnn_vggt_fused.py`` 352-396) with T-5's three Omega
    changes and the D2 decoupling: the vggt_omega ``LayerScale`` class, no RoPE column permutation
    (independent of ``rope``), and the ``LinearKMaskedBias`` mask folded into the qkv bias.
    The device kernel applies the K norm with ``qn_eps``; both upstream norms use the same eps."""
    from vggt_omega.models.layers import LayerScale  # D1: the vggt_omega LayerScale class
    attn = blk.attn
    H = attn.num_heads
    Dh = attn.qkv.in_features // H                    # vggt_omega SelfAttention has no head_dim attribute
    qk_norm = isinstance(attn.q_norm, nn.LayerNorm)
    exact = scale_fold_is_exact(Dh)
    perm = None  # D2: Omega RoPE is already rotate-half (HF) layout; never tied to rope
    w_t = attn.qkv.weight.detach().t().contiguous().float()
    bias = attn.qkv.bias.detach().float() if attn.qkv.bias is not None else None
    bias_mask = getattr(attn.qkv, "bias_mask", None)
    b = bias
    if bias is not None and bias_mask is not None:
        b = bias * bias_mask.detach().float()  # D3: LinearKMaskedBias effective bias
    if b is not None and not bool(b.abs().max() > 0):
        b = None
    w_t, b = fold_qkv(w_t, b, H, Dh, fold_scale=exact and not qk_norm, perm=perm)
    ls1 = blk.ls1.gamma.detach().float() if isinstance(blk.ls1, LayerScale) else None
    ls2 = blk.ls2.gamma.detach().float() if isinstance(blk.ls2, LayerScale) else None
    qn_g = qn_b = kn_g = kn_b = None
    qn_eps = None
    if qk_norm:
        assert float(attn.q_norm.eps) == float(attn.k_norm.eps), (attn.q_norm.eps, attn.k_norm.eps)
        qn_g, qn_b = fold_qk_norm(attn.q_norm.weight.detach().float(), attn.q_norm.bias.detach().float(),
                                  perm, scale=attention_scale(Dh) if exact else 1.0)
        kn_g, kn_b = fold_qk_norm(attn.k_norm.weight.detach().float(), attn.k_norm.bias.detach().float(), perm)
        qn_eps = float(attn.q_norm.eps)
    mlp = blk.mlp
    return BlockFold(
        heads=H, head_dim=Dh, qk_norm=qk_norm, rope=rope, scale_folded=exact, scale=attention_scale(Dh),
        ln1_g=_f(blk.norm1.weight), ln1_b=_f(blk.norm1.bias), ln1_eps=float(blk.norm1.eps),
        ln2_g=_f(blk.norm2.weight), ln2_b=_f(blk.norm2.bias), ln2_eps=float(blk.norm2.eps),
        qkv_w=w_t, qkv_b=b,
        proj_w=_t(attn.proj.weight), proj_b=_f(attn.proj.bias),
        fc1_w=_t(mlp.fc1.weight), fc1_b=_f(mlp.fc1.bias),
        fc2_w=_t(mlp.fc2.weight), fc2_b=_f(mlp.fc2.bias),
        ls1=ls1, ls2=ls2,
        qn_g=qn_g, qn_b=qn_b, kn_g=kn_g, kn_b=kn_b, qn_eps=qn_eps,
    )


# ----------------------------------------------------------------------------- token assembly

def special_token_table(camera_token: torch.Tensor, register_token: torch.Tensor, S: int) -> torch.Tensor:
    """``(S, 5, C)`` = ``cat([slice_expand_and_flatten(camera_token, 1, S),
    slice_expand_and_flatten(register_token, 1, S)], dim=1)`` for B = 1: frame 0 takes index 0 of
    the ``(1, 2, X, C)`` parameters, frames 1..S-1 take index 1."""
    cam = camera_token.detach()
    reg = register_token.detach()
    assert cam.shape[:2] == (1, 2) and reg.shape[:2] == (1, 2), (cam.shape, reg.shape)
    cams = torch.cat([cam[:, 0:1].expand(1, 1, *cam.shape[2:]), cam[:, 1:].expand(1, S - 1, *cam.shape[2:])], dim=1)
    regs = torch.cat([reg[:, 0:1].expand(1, 1, *reg.shape[2:]), reg[:, 1:].expand(1, S - 1, *reg.shape[2:])], dim=1)
    cams = cams.reshape(S, *cam.shape[2:])
    regs = regs.reshape(S, *reg.shape[2:])
    return torch.cat([cams, regs], dim=1).contiguous()


def assemble_tokens_torch(x_norm: torch.Tensor, camera_token, register_token, order=None) -> torch.Tensor:
    """Reference form of the user's R8: ``x_norm (S, 677, C)`` port order (backbone final-LN
    output) -> ``(S, 689, C)`` port order = the ``(S, 17, C)`` special table and the patch rows of
    ``x_norm``, concatenated per ``order``."""
    o = resolve_order(order)
    S = x_norm.shape[0]
    spec = special_token_table(camera_token, register_token, S).to(x_norm.dtype)
    pr = bb_patch_rows(o)
    patch = x_norm[:, pr.start:pr.stop]
    parts = [spec, patch] if o == SPECIAL_FIRST else [patch, spec]
    return torch.cat(parts, dim=1).contiguous()


def patch_gather_matrix(order=None) -> torch.Tensor:
    """``(672, 689)`` 0/1 row-selection matrix: ``G @ X == X[agg_patch_rows(order)]`` for one
    frame ``X (689, C)``.  Exact as a bf16 HiFi4 matmul (one 1.0 term per output row)."""
    rows = agg_patch_rows(order)
    G = torch.zeros(N_PATCHES, AGG_TOKENS, dtype=torch.float32)
    G[torch.arange(N_PATCHES), torch.arange(rows.start, rows.stop)] = 1.0
    return G


def camera_branch_weights(camera_head) -> Dict[str, torch.Tensor]:
    """``camera_head.camera_branch`` (Linear 2048->1024, GELU, Linear 1024->9) as transposed fp32
    weights; the second layer is zero-padded from 9 to ``POSE_PAD`` output columns."""
    l1, l2 = camera_head.camera_branch[0], camera_head.camera_branch[2]
    assert isinstance(l1, nn.Linear) and isinstance(l2, nn.Linear), camera_head.camera_branch
    assert l2.out_features == POSE_DIM, l2.out_features
    w2 = torch.zeros(l2.in_features, POSE_PAD, dtype=torch.float32)
    w2[:, :POSE_DIM] = _t(l2.weight)
    b2 = torch.zeros(POSE_PAD, dtype=torch.float32)
    b2[:POSE_DIM] = l2.bias.detach().float()
    return {"w1": _t(l1.weight), "b1": _f(l1.bias), "w2": w2, "b2": b2}


# ----------------------------------------------------------------------------- B6 bilinear

def interp_matrix(n_in: int, n_out: int, dtype: torch.dtype = torch.float64) -> torch.Tensor:
    """``(n_out, n_in)`` weights of 1-D linear interpolation with ``align_corners=True``
    (``src = i * (n_in - 1) / (n_out - 1)``), i.e. ``F.interpolate(mode="bilinear",
    align_corners=True)`` separates into ``A_h @ X @ A_w^T``.  Rows sum to 1."""
    A = torch.zeros(n_out, n_in, dtype=dtype)
    if n_out == 1 or n_in == 1:
        A[:, 0] = 1.0
        return A
    scale = (n_in - 1) / (n_out - 1)
    for i in range(n_out):
        src = i * scale
        i0 = min(int(math.floor(src)), n_in - 1)
        i1 = min(i0 + 1, n_in - 1)
        w1 = src - i0
        A[i, i0] += 1.0 - w1
        A[i, i1] += w1
    return A


def interp_gather_tables(n_in: int, n_out: int) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
    """``A = G0 * w0 + G1 * w1`` (rows): the ``align_corners=True`` interpolation matrix as two 0/1
    row-selection matrices ``G0, G1 (n_out, n_in)`` (the lower / upper source index of every output
    row, ``G1 == G0`` where the source hits the last row) and the fp32 weight columns ``w0, w1
    (n_out, 1)``.  ``G0/G1`` are bf16-exact, so ``Y = (G0 @ X) * w0 + (G1 @ X) * w1`` reproduces
    ``F.interpolate`` to fp32 rounding when the gathers are exact and the eltwise math is fp32
    (the device fp32 x fp32 matmul rounds its inputs tf32-class -- measured wp_conf cost 0.0017)."""
    G0 = torch.zeros(n_out, n_in, dtype=torch.float32)
    G1 = torch.zeros(n_out, n_in, dtype=torch.float32)
    w0 = torch.zeros(n_out, 1, dtype=torch.float32)
    w1 = torch.zeros(n_out, 1, dtype=torch.float32)
    if n_out == 1 or n_in == 1:
        G0[:, 0] = 1.0
        G1[:, 0] = 1.0
        w0[:] = 1.0
        return G0, G1, w0, w1
    scale = (n_in - 1) / (n_out - 1)
    for i in range(n_out):
        src = i * scale
        i0 = min(int(math.floor(src)), n_in - 1)
        i1 = min(i0 + 1, n_in - 1)
        lam = src - i0
        G0[i, i0] = 1.0
        G1[i, i1] = 1.0
        w0[i, 0] = 1.0 - lam
        w1[i, 0] = lam
    return G0, G1, w0, w1


def bilinear_via_matmul(x_nchw: torch.Tensor, out_hw: Tuple[int, int]) -> torch.Tensor:
    """Torch reference of the device formulation: ``Y = A_h @ X @ A_w^T`` per (n, c) plane."""
    H, W = x_nchw.shape[-2:]
    A_h = interp_matrix(H, out_hw[0], dtype=x_nchw.dtype)
    A_w = interp_matrix(W, out_hw[1], dtype=x_nchw.dtype)
    return torch.matmul(torch.matmul(A_h, x_nchw), A_w.t())


# ----------------------------------------------------------------------------- dense head

def dense_resize_hw(resize_layer, grid_hw: Tuple[int, int] = (GRID_H, GRID_W)) -> Tuple[int, int]:
    """Output (h, w) of one ``DenseHead.resize_layers`` entry on the ``grid_hw`` patch grid
    (ConvTranspose2d / Conv2d / Identity), from the module's own kernel, stride and padding."""
    h, w = grid_hw
    if isinstance(resize_layer, nn.ConvTranspose2d):
        k, s, p = resize_layer.kernel_size, resize_layer.stride, resize_layer.padding
        op, d = resize_layer.output_padding, resize_layer.dilation
        return tuple((n - 1) * s[i] - 2 * p[i] + d[i] * (k[i] - 1) + op[i] + 1 for i, n in enumerate((h, w)))
    if isinstance(resize_layer, nn.Conv2d):
        k, s, p, d = resize_layer.kernel_size, resize_layer.stride, resize_layer.padding, resize_layer.dilation
        return tuple((n + 2 * p[i] - d[i] * (k[i] - 1) - 1) // s[i] + 1 for i, n in enumerate((h, w)))
    if isinstance(resize_layer, nn.Identity):
        return (h, w)
    raise TypeError(f"unsupported resize layer {type(resize_layer)}")


def interp_tables_w(h_in: int, w_in: int, w_out: int) -> Dict[str, torch.Tensor]:
    """W-pass gather tables on ``X`` viewed ``(h_in, w_in, C)``: ``g0, g1 (h_in, w_out, w_in)``
    (the 0/1 gathers replicated over the bmm batch = the VERTICAL size of the stage input) and
    fp32 weights ``w0, w1 (1, w_out, 1)``."""
    G0, G1, w0, w1 = interp_gather_tables(w_in, w_out)
    return {
        "g0": G0.reshape(1, w_out, w_in).expand(h_in, w_out, w_in).contiguous(),
        "g1": G1.reshape(1, w_out, w_in).expand(h_in, w_out, w_in).contiguous(),
        "w0": w0.reshape(1, w_out, 1).contiguous(),
        "w1": w1.reshape(1, w_out, 1).contiguous(),
    }


def interp_tables_h(h_in: int, h_out: int) -> Dict[str, torch.Tensor]:
    """H-pass gather tables on ``Y`` viewed ``(1, h_in, Wo*C)``: ``g0, g1 (1, h_out, h_in)`` and
    fp32 weights ``w0, w1 (1, h_out, 1)``."""
    G0, G1, w0, w1 = interp_gather_tables(h_in, h_out)
    return {
        "g0": G0.reshape(1, h_out, h_in).contiguous(),
        "g1": G1.reshape(1, h_out, h_in).contiguous(),
        "w0": w0.reshape(1, h_out, 1).contiguous(),
        "w1": w1.reshape(1, h_out, 1).contiguous(),
    }


def dense_interp_tables() -> Dict[tuple, Dict[str, torch.Tensor]]:
    """The 6 exact-interpolation tables of the dense head, keyed ``("w", h_in, w_in, w_out)`` and
    ``("h", h_in, h_out)`` (``DPT_INTERP_W`` / ``DPT_INTERP_H``)."""
    out: Dict[tuple, Dict[str, torch.Tensor]] = {}
    for hi, wi, wo in DPT_INTERP_W:
        out[("w", hi, wi, wo)] = interp_tables_w(hi, wi, wo)
    for hi, ho in DPT_INTERP_H:
        out[("h", hi, ho)] = interp_tables_h(hi, ho)
    return out


def _make_sincos_pos_embed(embed_dim: int, pos: torch.Tensor, omega_0: float = 100) -> torch.Tensor:
    # == vggt.heads.utils.make_sincos_pos_embed (CPU: float64 omega, einsum, .float())
    assert embed_dim % 2 == 0
    omega = torch.arange(embed_dim // 2, dtype=torch.double)
    omega /= embed_dim / 2.0
    omega = 1.0 / omega_0 ** omega
    pos = pos.reshape(-1)
    out = torch.einsum("m,d->md", pos, omega)
    return torch.cat([torch.sin(out), torch.cos(out)], dim=1).float()


def _position_grid_to_embed(pos_grid: torch.Tensor, embed_dim: int, omega_0: float = 100) -> torch.Tensor:
    # == vggt.heads.utils.position_grid_to_embed
    H, W, grid_dim = pos_grid.shape
    assert grid_dim == 2
    pos_flat = pos_grid.reshape(-1, grid_dim)
    emb_x = _make_sincos_pos_embed(embed_dim // 2, pos_flat[:, 0], omega_0=omega_0)
    emb_y = _make_sincos_pos_embed(embed_dim // 2, pos_flat[:, 1], omega_0=omega_0)
    return torch.cat([emb_x, emb_y], dim=-1).view(H, W, embed_dim)


def _create_uv_grid(width: int, height: int, aspect_ratio: Optional[float] = None,
                    dtype: Optional[torch.dtype] = None) -> torch.Tensor:
    # == vggt.heads.utils.create_uv_grid (returns (height, width, 2) despite its docstring)
    if aspect_ratio is None:
        aspect_ratio = float(width) / float(height)
    diag_factor = (aspect_ratio ** 2 + 1.0) ** 0.5
    span_x = aspect_ratio / diag_factor
    span_y = 1.0 / diag_factor
    left_x = -span_x * (width - 1) / width
    right_x = span_x * (width - 1) / width
    top_y = -span_y * (height - 1) / height
    bottom_y = span_y * (height - 1) / height
    x_coords = torch.linspace(left_x, right_x, steps=width, dtype=dtype)
    y_coords = torch.linspace(top_y, bottom_y, steps=height, dtype=dtype)
    uu, vv = torch.meshgrid(x_coords, y_coords, indexing="xy")
    return torch.stack((uu, vv), dim=-1)


def dpt_pos_embed_hwc(H: int, W: int, C: int, img_w: int = IMG_W, img_h: int = IMG_H,
                      ratio: float = 0.1) -> torch.Tensor:
    """``DPTHead._apply_pos_embed(x, W=img_w, H=img_h, ratio)`` for a feature map ``(_, C, H, W)``
    fp32, returned channels-last as ``(H, W, C)`` (row = y, col = x)."""
    grid = _create_uv_grid(W, H, aspect_ratio=img_w / img_h, dtype=torch.float32)  # (H, W, 2)
    return (_position_grid_to_embed(grid, C) * ratio).contiguous()


def dense_pos_embed_tokens(C: int) -> torch.Tensor:
    """``(1, 672, C)`` pos-embed of the 21x32 projected features in token layout (row = y*32 + x),
    as ``DenseHead._apply_pos_embed(x, width=512, height=336)`` adds it."""
    return dpt_pos_embed_hwc(GRID_H, GRID_W, C, img_w=IMG_W, img_h=IMG_H,
                             ratio=POS_EMBED_RATIO).reshape(1, N_PATCHES, C)


def dense_pos_embed_flat(C: int = 256) -> torch.Tensor:
    """``(1, 1, 84*128, C)`` pos-embed of the fused 84x128 map in the flat conv layout."""
    h, w = FUSED_HW
    return dpt_pos_embed_hwc(h, w, C, img_w=IMG_W, img_h=IMG_H, ratio=POS_EMBED_RATIO).reshape(1, 1, h * w, C)


def dense_out_weight(dense_head) -> Tuple[torch.Tensor, torch.Tensor]:
    """The two 1x1 prediction heads as one ``(256, 32)`` linear: columns ``[proj 16 | proj_conf 16]``,
    bias ``(32,)``.  Column ``c`` of each half is pixel-shuffle sub-pixel ``(c // 4, c % 4)``."""
    ws, bs = [], []
    for conv in (dense_head.proj, dense_head.proj_conf):
        oc, ic = conv.out_channels, conv.in_channels
        assert oc == SHUFFLE ** 2 and tuple(conv.kernel_size) == (1, 1), (oc, conv.kernel_size)
        ws.append(conv.weight.detach().float().reshape(oc, ic).t())
        bs.append(conv.bias.detach().float())
    return torch.cat(ws, dim=1).contiguous(), torch.cat(bs).contiguous()
