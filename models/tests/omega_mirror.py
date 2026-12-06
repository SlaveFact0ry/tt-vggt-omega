# Derived from changh95/tt-vggt @51e97e7, models/tests/test_fused_host.py (Apache-2.0; see NOTICE, third_party/APACHE-2.0.txt).
# Modified (수정함) for VGGT-Omega in tt-vggt-omega.
"""fp32 torch mirrors of the VGGT-Omega device graph (``ttnn_vggt_omega.TtVggtOmega``).

Each function follows the device method op for op, in fp32, on host tensors in PORT order, using
only the port's own folded weights and tables (``omega_tables``) plus upstream conv modules
for the convolutions the port reuses unchanged.  The host proofs (``test_omega_host.py``) compare
these mirrors with upstream ``vggt_omega``.  The mirrors are never mutated by the mutation runner.

- ``block_forward``  <- ``_block`` / ``_attention`` (tt-vggt ``ttnn_vggt_fused.py`` 625-707)
- ``register_stage`` <- ``placeholder_stage1.register_stage``
- ``camera_head``    <- ``_camera_head`` + ``omega_host.finish_pose``
- ``dense_head``     <- ``_dense_head`` chain (``_dense_prelude``, ``_resconv``, ``_upsample_exact``)
                        + ``omega_host.finish_dense``
"""
from __future__ import annotations

from typing import List, Optional, Tuple

import torch
import torch.nn.functional as F

from models.demos.vggt_omega.tt import omega_host
from models.demos.vggt_omega.tt.omega_constants import (
    AGG_TOKENS,
    CAMERA_INDEX_IN_SPECIAL,
    GRID_H,
    GRID_W,
    SPECIAL_FIRST,
    agg_patch_rows,
    agg_special_rows,
    resolve_order,
)
from models.demos.vggt_omega.tt.omega_tables import (
    BlockFold,
    RopeTable,
    apply_rope_standard,
    camera_branch_weights,
    dense_interp_tables,
    dense_out_weight,
    dense_pos_embed_flat,
    dense_pos_embed_tokens,
    dense_resize_hw,
    fold_block,
    patch_gather_matrix,
)


# ----------------------------------------------------------------------------- transformer block

def block_forward(f: BlockFold, x: torch.Tensor, rope: Optional[RopeTable]) -> torch.Tensor:
    """Mirror of ``_block``: LN1 -> x@qkv_w (+qkv_b) -> heads -> [LN q/k with folded affine]
    -> [apply_rope_standard(q|k, rope.cos, rope.sin)] -> q@k^T [* scale if not scale_folded]
    -> softmax -> @v -> merge -> @proj_w + proj_b -> [* ls1] -> +x -> LN2 -> fc1 -> gelu (erf)
    -> fc2 -> [* ls2] -> +x1.  ``x (B, N, C)`` fp32 in port order."""
    B, N, C = x.shape
    H, Dh = f.heads, f.head_dim
    n = F.layer_norm(x, (C,), f.ln1_g, f.ln1_b, f.ln1_eps)
    qkv = n @ f.qkv_w
    if f.qkv_b is not None:
        qkv = qkv + f.qkv_b
    q, k, v = qkv.reshape(B, N, 3, H, Dh).permute(2, 0, 3, 1, 4)        # (B, H, N, Dh) each
    if f.qk_norm:
        q = F.layer_norm(q, (Dh,), f.qn_g, f.qn_b, f.qn_eps)
        k = F.layer_norm(k, (Dh,), f.kn_g, f.kn_b, f.qn_eps)              # device uses qn_eps for both
    if f.rope:
        if rope is None:
            raise ValueError("block folded with rope=True needs a RopeTable")
        q = apply_rope_standard(q, rope.cos, rope.sin)
        k = apply_rope_standard(k, rope.cos, rope.sin)
    scores = q @ k.transpose(-1, -2)
    if not f.scale_folded:
        scores = scores * f.scale
    probs = torch.softmax(scores, dim=-1)
    ctx = probs @ v
    merged = ctx.transpose(1, 2).reshape(B, N, C)
    y = merged @ f.proj_w
    if f.proj_b is not None:
        y = y + f.proj_b
    if f.ls1 is not None:
        y = y * f.ls1
    x1 = x + y
    n = F.layer_norm(x1, (C,), f.ln2_g, f.ln2_b, f.ln2_eps)
    h = F.gelu(n @ f.fc1_w + f.fc1_b)
    y = h @ f.fc2_w + f.fc2_b
    if f.ls2 is not None:
        y = y * f.ls2
    return x1 + y


def register_stage(f: BlockFold, tokens: torch.Tensor, S: int, order) -> torch.Tensor:
    """Mirror of ``placeholder_stage1.register_stage``: the 17 special rows of every frame of
    ``tokens (S, 689, C)`` (port order) through one inter-frame block as ``(1, S*17, C)``, put back
    in place; patch rows untouched."""
    o = resolve_order(order)
    C = tokens.shape[-1]
    sr, pr = agg_special_rows(o), agg_patch_rows(o)
    reg = tokens[:, sr.start:sr.stop]                                   # (S, 17, C)
    y = block_forward(f, reg.reshape(1, S * len(sr), C), None)
    back = y.reshape(S, len(sr), C)
    patch = tokens[:, pr.start:pr.stop]
    parts = [back, patch] if o == SPECIAL_FIRST else [patch, back]
    return torch.cat(parts, dim=1)


# ----------------------------------------------------------------------------- camera head

def camera_head(model, cam_special: torch.Tensor, S: int) -> torch.Tensor:
    """Mirror of ``_camera_head`` + ``omega_host.finish_pose``.  ``cam_special (S, 17, 2048)`` is
    the special slice of cache 23 (port order inside the block never changes) -> ``pose_enc (1, S, 9)``."""
    ch = model.camera_head
    D = cam_special.shape[-1]
    n_sp = cam_special.shape[-2]
    x = F.layer_norm(cam_special.reshape(S, n_sp, D).float(), (D,), ch.token_norm.weight, ch.token_norm.bias,
                     ch.token_norm.eps)
    x = x.reshape(1, S * n_sp, D)
    for blk in ch.trunk:
        x = block_forward(fold_block(blk, rope=False), x, None)
    x = x.reshape(S, n_sp, D)
    cam = x[:, CAMERA_INDEX_IN_SPECIAL:CAMERA_INDEX_IN_SPECIAL + 1].reshape(1, S, D)
    cam = F.layer_norm(cam, (D,), ch.trunk_norm.weight, ch.trunk_norm.bias, ch.trunk_norm.eps)
    cb = camera_branch_weights(ch)
    h = F.gelu(cam @ cb["w1"] + cb["b1"])
    pose_raw = h @ cb["w2"] + cb["b2"]                                   # (1, S, 32), columns 9.. zero
    return omega_host.finish_pose(pose_raw)


# ----------------------------------------------------------------------------- dense head

def _conv_hwc(conv, x_hwc: torch.Tensor) -> torch.Tensor:
    """Upstream conv module on a channels-last ``(h, w, C)`` map -> ``(h', w', C')``."""
    y = conv(x_hwc.permute(2, 0, 1)[None])
    return y[0].permute(1, 2, 0).contiguous()


def _resconv(unit, x_hwc: torch.Tensor) -> torch.Tensor:
    """Mirror of ``_resconv``: ``conv2(relu(conv1(relu(x)))) + x`` (Omega ``ReLU(inplace=False)``)."""
    r = F.relu(x_hwc)
    c1 = F.relu(_conv_hwc(unit.conv1, r))
    c2 = _conv_hwc(unit.conv2, c1)
    return x_hwc + c2


def _interp_pass(X: torch.Tensor, t) -> torch.Tensor:
    """``(G0 @ X) * w0 + (G1 @ X) * w1`` (exact gathers, fp32 weights)."""
    return (t["g0"] @ X) * t["w0"] + (t["g1"] @ X) * t["w1"]


def _upsample_exact(x_hwc: torch.Tensor, tables, Ho: int, Wo: int) -> torch.Tensor:
    """Mirror of ``_upsample_exact``: view ``(H, W, C)``, W-pass with the ``("w", H, W, Wo)`` table
    (batch = H), relayout to ``(1, H, Wo*C)``, H-pass with the ``("h", H, Ho)`` table."""
    H, W, C = x_hwc.shape
    y1 = _interp_pass(x_hwc, tables[("w", H, W, Wo)])                  # (H, Wo, C)
    y2 = y1.reshape(1, H, Wo * C)
    y3 = _interp_pass(y2, tables[("h", H, Ho)])                        # (1, Ho, Wo*C)
    return y3.reshape(Ho, Wo, C)


def dense_head(model, caches_port: List[torch.Tensor], order) -> Tuple[torch.Tensor, torch.Tensor]:
    """Mirror of the ``_dense_head`` chain for one frame + ``omega_host.finish_dense``.
    ``caches_port``: the 4 cache layers (4, 11, 17, 23) of one frame, each ``(1, 689, 2048)`` (or
    ``(1, 1, 689, 2048)``) in port order -> ``depth (1, 1, 336, 512, 1)``, ``depth_conf (1, 1, 336, 512)``."""
    dh = model.dense_head
    o = resolve_order(order)
    G = patch_gather_matrix(o)                                          # (672, 689)
    tables = dense_interp_tables()
    feats = []
    for i, cache in enumerate(caches_port):
        D = cache.shape[-1]
        t = cache.reshape(1, AGG_TOKENS, D).float()
        n = F.layer_norm(t, (D,), dh.norm.weight, dh.norm.bias, dh.norm.eps)
        proj = dh.projects[i]
        oc = proj.out_channels
        y = n @ proj.weight.reshape(oc, -1).t() + proj.bias              # 1x1 conv as linear, (1, 689, oc)
        y = G @ y                                                        # (1, 672, oc) patch rows
        y = y + dense_pos_embed_tokens(oc)
        fmap = y.reshape(GRID_H, GRID_W, oc)
        rl = dh.resize_layers[i]
        fmap = _conv_hwc(rl, fmap)                                       # convT / conv / identity
        assert tuple(fmap.shape[:2]) == dense_resize_hw(rl), (tuple(fmap.shape), dense_resize_hw(rl))
        rn = _conv_hwc(getattr(dh.scratch, f"layer{i + 1}_rn"), fmap)    # -> 256 channels
        feats.append(rn)
    l1, l2, l3, l4 = feats
    hw = {k: tuple(f.shape[:2]) for k, f in zip((1, 2, 3, 4), feats)}
    sizes = {4: (hw[4], hw[3]), 3: (hw[3], hw[2]), 2: (hw[2], hw[1]), 1: (hw[1], hw[1])}
    skips = {3: l3, 2: l2, 1: l1}
    prev = l4
    for r in (4, 3, 2, 1):
        ref = getattr(dh.scratch, f"refinenet{r}")
        (Hi, Wi), (Ho, Wo) = sizes[r]
        if ref.has_residual:
            prev = prev + _resconv(ref.resConfUnit1, skips[r])
        out = _resconv(ref.resConfUnit2, prev)
        up = _upsample_exact(out, tables, Ho, Wo) if (Ho, Wo) != (Hi, Wi) else out
        oc = ref.out_conv
        prev = up @ oc.weight.reshape(oc.out_channels, oc.in_channels).t() + oc.bias   # 1x1 conv as linear
    Hf, Wf, Cf = prev.shape
    fused = prev.reshape(1, 1, Hf * Wf, Cf) + dense_pos_embed_flat(Cf)
    w, b = dense_out_weight(dh)
    raw = fused @ w + b                                                  # (1, 1, 10752, 32)
    return omega_host.finish_dense([raw])
