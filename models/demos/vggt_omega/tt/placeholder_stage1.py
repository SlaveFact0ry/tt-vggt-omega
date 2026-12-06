"""자리 구현 기준 (placeholder implementation): eager-only stand-ins for the user's P-1 R8/R16
(CONTEX §4); never inside trace capture; replaced by the form in `port/stage1/RESULT.md`.

The user writes token assembly (R8, 677 -> 689 rows) and the register stage (R16, gather the
special rows of every frame, run the inter-frame block, put them back) in P-1.  Until
`port/stage1/RESULT.md` exists, `TtVggtOmega` uses these two functions so that P-2 can run
eagerly:

- `register_stage` is the form T-5 item 1b verified on the device (eager): slice the special
  rows -> reshape (1, S*17, C) -> block -> reshape back -> concat with the patch-row slice
  (`probe/device/t5_item1b.py` `register_step`), generalised to both token orders.
- `assemble` uses the same kind of ops: slice the backbone patch rows + concat with the
  per-S camera/register constant table.

`TtVggtOmega._guard_placeholder` refuses to call them while a trace is being captured on the
real ttnn (on the shape fake they are allowed so the trace plumbing is exercised).

Contract (same as `port/stage1/user_impl_template.py`): inputs are NOT consumed; outputs are
fp32 TILE in `port.order`.  No row index is written as a literal here: every range comes
from `omega_constants`.
"""
from models.demos.vggt_omega.tt import omega_constants as consts


def assemble(port, x, S):
    """Backbone final-LN output ``x (S, 677, C)`` fp32 TILE, port order (NOT consumed) ->
    aggregator tokens ``(S, 689, C)`` fp32 TILE, port order."""
    ttnn = port.ttnn
    C = x.shape[-1]
    pr = consts.bb_patch_rows(port.order)
    patch = ttnn.slice(x, [0, pr.start, 0], [S, pr.stop, C], pad_value=0.0)       # (S, 672, C)
    spec = port._consts(S)["special"]                                              # (S, 17, C) constant, never freed here
    parts = [spec, patch] if port.order == consts.SPECIAL_FIRST else [patch, spec]
    out = ttnn.concat(parts, dim=1)                                                # (S, 689, C)
    port._free(patch)
    return out


def register_stage(port, tokens, p, S):
    """Frame-block output ``tokens (S, 689, C)`` fp32 TILE, port order (NOT consumed) -> the same
    tokens with the special rows of all frames replaced by ``block(gathered special rows)``."""
    ttnn = port.ttnn
    C = tokens.shape[-1]
    sr = consts.agg_special_rows(port.order)
    pr = consts.agg_patch_rows(port.order)
    n_sp = len(sr)
    reg = ttnn.slice(tokens, [0, sr.start, 0], [S, sr.stop, C], pad_value=0.0)     # (S, 17, C)
    g = port._reshape_owned(reg, (1, S * n_sp, C))                                 # (1, S*17, C); frees reg if copied
    y = port._block(g, p, rope=None, free_input=True)                              # (1, S*17, C) fp32
    back = port._reshape_owned(y, (S, n_sp, C))                                    # (S, 17, C); frees y if copied
    patch = ttnn.slice(tokens, [0, pr.start, 0], [S, pr.stop, C], pad_value=0.0)   # (S, 672, C)
    parts = [back, patch] if port.order == consts.SPECIAL_FIRST else [patch, back]
    out = ttnn.concat(parts, dim=1)                                                # (S, 689, C)
    port._free(back, patch)
    return out
