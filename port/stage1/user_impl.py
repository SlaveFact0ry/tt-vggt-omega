"""Template for the user's P-1 stage-1 module (token assembly R8, register stage R16).

Copy to ``port/stage1/user_impl.py`` and fill in the bodies; run it with
``port/stage1/run_stage1.sh <name> <limit_s> -- --stage {assemble,register} --impl user ...``.
The placeholder (자리 구현, ``models/demos/vggt_omega/tt/placeholder_stage1.py``) has the same
signatures and is a working eager-only reference of the contract below.

The device class calls these as ``stage1.assemble(port, x, S)`` and
``stage1.register_stage(port, tokens, p, S)`` (``TtVggtOmega._assemble`` / ``_register_stage``),
inside the per-S trace capture once the placeholder is replaced (one constructor argument:
``TtVggtOmega(..., stage1=<this module>)``).

What ``port`` (a ``TtVggtOmega``) offers:
  port.ttnn                       the ttnn module (real ttnn on the device, a fake in tests)
  port.device, port.order         device; token order ("special_first" | "patch_first")
  port.bb_patch                   backbone patch rows in port.order (range)
  port.agg_special, port.agg_patch  aggregator special (camera + 16 register) / patch rows (range)
  port._consts(S)["special"]      (S, 17, 1024) fp32 TILE camera + register table (built on first use)
  port._block(x, p, rope=None, free_input=True)   one transformer block on a fp32 (B, N, C) stream
  port._reshape(x, shape)         reshape with zero-filled tile padding (pad_value=0.0)
  port._reshape_owned(x, shape)   the same, freeing x when the result is a new buffer
  port._free(*tensors)            ttnn.deallocate on each non-None tensor
  port.kcfg_hifi4, port.kcfg_gather   compute kernel configs (HiFi4 fp32-acc / HiFi4 for 0/1 gathers)
Row ranges and sizes come from ``models.demos.vggt_omega.tt.omega_constants`` (no literal 5 / 17 /
672 / 677 / 689 as a row index).
"""
from models.demos.vggt_omega.tt import omega_constants as K  # noqa: F401  (row helpers, sizes)


def prepare(port, S) -> None:
    """Optional.  Create every constant this module needs for ``S`` (host -> device uploads, e.g.
    ``port._f32(...)`` / ``ttnn.from_torch(..., device=...)``) BEFORE any capture: the harness and
    ``TtVggtOmega`` call it before the eager warm-up of ``S``.  A host -> device upload inside a
    trace capture is not replayed.  Keep the tensors on ``port`` or in a module-level dict keyed by S;
    never free them in ``assemble`` / ``register_stage``."""
    return None
def assemble(port, x, S):
    """Backbone final-LN output ``x (S, 677, C)`` fp32 TILE, port order (NOT consumed) ->
    aggregator tokens ``(S, 689, C)`` fp32 TILE, port order."""
    ttnn = port.ttnn
    C = x.shape[-1]
    pr = K.bb_patch_rows(port.order)
    patch = ttnn.slice(x, [0, pr.start, 0], [S, pr.stop, C], pad_value=0.0)       # (S, 672, C)
    spec = port._consts(S)["special"]                                              # (S, 17, C) constant, never freed here
    parts = [spec, patch] if port.order == K.SPECIAL_FIRST else [patch, spec]
    out = ttnn.concat(parts, dim=1)                                                # (S, 689, C)
    port._free(patch)
    return out


def register_stage(port, tokens, p, S):
    """Frame-block output ``tokens (S, 689, C)`` fp32 TILE, port order (NOT consumed) -> the same
    tokens with the special rows of all frames replaced by ``block(gathered special rows)``."""
    ttnn = port.ttnn
    C = tokens.shape[-1]
    sr = K.agg_special_rows(port.order)
    pr = K.agg_patch_rows(port.order)
    n_sp = len(sr)
    reg = ttnn.slice(tokens, [0, sr.start, 0], [S, sr.stop, C], pad_value=0.0)     # (S, 17, C)
    g = port._reshape_owned(reg, (1, S * n_sp, C))                                 # (1, S*17, C); frees reg if copied
    y = port._block(g, p, rope=None, free_input=True)                              # (1, S*17, C) fp32
    back = port._reshape_owned(y, (S, n_sp, C))                                    # (S, 17, C); frees y if copied
    patch = ttnn.slice(tokens, [0, pr.start, 0], [S, pr.stop, C], pad_value=0.0)   # (S, 672, C)
    parts = [back, patch] if port.order == K.SPECIAL_FIRST else [patch, back]
    out = ttnn.concat(parts, dim=1)                                                # (S, 689, C)
    port._free(back, patch)
    return out


# def assemble(port, x, S):
#     """R8 token assembly.

#     x: (S, 677, 1024) fp32 TILE = backbone final-LayerNorm output, rows in ``port.order``
#        (backbone [cls 1 + storage 4] special block and 672 patch rows, ``K.bb_patch_rows(port.order)``).
#        Must NOT be freed or modified (the caller frees it).
#     return: (S, 689, 1024) fp32 TILE in ``port.order``: the camera + register table
#        (``port._consts(S)["special"]``) in the rows ``port.agg_special`` and the 672 backbone patch rows
#        in the rows ``port.agg_patch``; tile-padding lanes zero; no host reads (no ``to_torch``).
#     Golden: ``agg_tokens_in`` (bit-exact on fp32: pure data movement).
#     """
#     raise NotImplementedError("P-1 (user): token assembly R8")


# def register_stage(port, tokens, p, S):
#     """R16 register stage of one inter-frame block (indices ``K.REGISTER_BLOCKS``).

#     tokens: (S, 689, 1024) fp32 TILE = frame-block output, rows in ``port.order``.  Must NOT be freed
#        or modified.
#     p: ``port._block_params(model.aggregator.inter_frame_blocks[i], rope=False)`` (device weights).
#     Do: gather the 17 special rows of every frame (``port.agg_special``) into one (1, S*17, 1024)
#        stream, run ``port._block(..., p, rope=None)`` on it, and put the result back in the special
#        rows of each frame; the patch rows pass through unchanged (bit-identical).
#     return: (S, 689, 1024) fp32 TILE in ``port.order``.
#     Golden: ``reg2_stage_out`` for block 2 (float64 PCC ``metrics.pcc64`` >= 0.99999, as the harness
#        checks; patch rows bit-identical to the input).
#     """
#     raise NotImplementedError("P-1 (user): register stage R16")
