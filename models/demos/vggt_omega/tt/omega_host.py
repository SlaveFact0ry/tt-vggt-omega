"""Host-side pre/post-processing of the VGGT-Omega port (torch + vggt_omega; no ttnn).

Used by the device graph ``TtVggtOmega`` (``host_embed``, ``_finish``) and by the host proofs.

Environment contract (port/P-0 design section 1): paths come from ``OMEGA_CKPT``,
``OMEGA_UPSTREAM`` and ``OMEGA_GOLDEN``, each with a default computed from this file's location.
"""
from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path
from typing import Sequence, Tuple, Union

import torch

from models.demos.vggt_omega.tt.omega_constants import (
    BB_N_SPECIAL,
    DENSE_RAW_C,
    FUSED_HW,
    IMG_H,
    IMG_W,
    POSE_DIM,
    S_VALUES,
    SHUFFLE,
)
from models.demos.vggt_omega.tt.omega_tables import to_port_order

REPO_ROOT = Path(__file__).resolve().parents[4]
CKPT_SHA256 = "e900833330eb0e570e10543e6108d0dd704fa7c8dbc32738a645987875298896"


def ckpt_path() -> str:
    return os.environ.get("OMEGA_CKPT") or str(REPO_ROOT / "weights" / "vggt_omega_1b_416_reproduce.pt")


def upstream_path() -> str:
    return os.environ.get("OMEGA_UPSTREAM") or str(REPO_ROOT / "vggt-omega")


def golden_path() -> str:
    return os.environ.get("OMEGA_GOLDEN") or str(REPO_ROOT / "golden")


def ensure_upstream_on_path() -> None:
    """Put ``R`` and ``OMEGA_UPSTREAM`` on ``sys.path`` (idempotent)."""
    for p in (str(REPO_ROOT), upstream_path()):
        if p not in sys.path:
            sys.path.insert(0, p)


def file_sha256(path: str, chunk: int = 1 << 24) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def load_model(ckpt=None, *, verify_sha256: bool = False):
    """``VGGTOmega()`` with a strict load of the checkpoint: CPU, fp32, eval.

    ``torch.load(..., mmap=True, weights_only=True)``; ``load_state_dict(strict=True)`` copies the
    values into the freshly built fp32 parameters.  ``model.autocast`` is set to False so a CPU
    ``model(images)`` call is the fp32 reference (the device port reads only the weights)."""
    ensure_upstream_on_path()
    import warnings

    from vggt_omega.models import VGGTOmega

    path = str(ckpt) if ckpt is not None else ckpt_path()
    if not os.path.isfile(path):
        raise FileNotFoundError(f"checkpoint not found: {path}")
    if verify_sha256:
        got = file_sha256(path)
        if got != CKPT_SHA256:
            raise RuntimeError(f"checkpoint sha256 mismatch: {got} != {CKPT_SHA256}")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = VGGTOmega()
    state = torch.load(path, map_location="cpu", mmap=True, weights_only=True)
    result = model.load_state_dict(state, strict=True)
    assert not result.missing_keys and not result.unexpected_keys, result
    del state
    model.autocast = False
    return model.float().eval()


def check_images(images) -> int:
    """Return S; ``ValueError`` unless ``images`` is a ``(1, S, 3, 336, 512)`` tensor with S in 1..4."""
    if not isinstance(images, torch.Tensor):
        raise ValueError(f"images must be a torch.Tensor, got {type(images)}")
    shape = tuple(images.shape)
    if len(shape) != 5 or shape[0] != 1 or shape[2] != 3 or shape[3:] != (IMG_H, IMG_W):
        raise ValueError(f"images must be (1, S, 3, {IMG_H}, {IMG_W}) with S in {S_VALUES}; got {shape}")
    S = shape[1]
    if S not in S_VALUES:
        raise ValueError(f"S must be one of {S_VALUES}; got images of shape {shape}")
    return S


def backbone_input_tokens(model, images, order=None) -> torch.Tensor:
    """``(S, 677, 1024)`` fp32 backbone input tokens in port order:
    ``((images - mean) / std).reshape(S, 3, 336, 512)`` -> ``patch_embed.prepare_tokens_with_masks``
    (upstream ``[cls | storage 4 | patches]``) -> ``to_port_order(., 5, order)``."""
    S = check_images(images)
    agg = model.aggregator
    with torch.no_grad():
        x = (images.to(torch.float32) - agg._resnet_mean) / agg._resnet_std
        x = x.reshape(S, 3, IMG_H, IMG_W)
        tokens, _ = agg.patch_embed.prepare_tokens_with_masks(x)
    return to_port_order(tokens.to(torch.float32), BB_N_SPECIAL, order)


def finish_pose(pose_raw) -> torch.Tensor:
    """``pose_raw (1, S, POSE_PAD)`` (the zero-padded camera branch output) -> ``pose_enc (1, S, 9)``
    via upstream ``_apply_camera_activation``."""
    from vggt_omega.models.heads.camera_head import _apply_camera_activation

    return _apply_camera_activation(pose_raw[..., :POSE_DIM].to(torch.float32))


def shuffle_host(raw) -> torch.Tensor:
    """``(S, 84, 128, 32)`` channels-last raw head output -> ``(S, 2, 336, 512)``: channel half k
    (0 = depth, 1 = conf), sub-pixel (i, j) = channel ``k*16 + i*4 + j`` (``F.pixel_shuffle(4)``)."""
    S = raw.shape[0]
    h, w = FUSED_HW
    r = SHUFFLE
    return raw.reshape(S, h, w, 2, r, r).permute(0, 3, 1, 4, 2, 5).reshape(S, 2, h * r, w * r)


def finish_dense(raws: Union[Sequence[torch.Tensor], torch.Tensor]) -> Tuple[torch.Tensor, torch.Tensor]:
    """List of S x ``(1, 1, 10752, 32)`` (or one ``(S, 10752, 32)``) raw logits ->
    ``depth = exp(.)`` ``(1, S, 336, 512, 1)`` and ``depth_conf = 1 + exp(.)`` ``(1, S, 336, 512)``."""
    h, w = FUSED_HW
    if isinstance(raws, torch.Tensor):
        parts = [raws.reshape(-1, h * w, DENSE_RAW_C)]
    else:
        parts = [r.reshape(-1, h * w, DENSE_RAW_C) for r in raws]
    flat = torch.cat(parts, dim=0).to(torch.float32)
    S = flat.shape[0]
    sh = shuffle_host(flat.reshape(S, h, w, DENSE_RAW_C))          # (S, 2, 336, 512)
    depth = torch.exp(sh[:, 0]).reshape(1, S, IMG_H, IMG_W, 1)
    depth_conf = (1.0 + torch.exp(sh[:, 1])).reshape(1, S, IMG_H, IMG_W)
    return depth, depth_conf
