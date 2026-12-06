# Derived from changh95/tt-vggt @51e97e7, test_vggt.py (Apache-2.0; see NOTICE, third_party/APACHE-2.0.txt).
# Modified (수정함) for VGGT-Omega in tt-vggt-omega.
"""Comparison metrics for the VGGT-Omega port.

Which metric judges what (user decisions of 2026-12-06: port/LOG.md 18:53
item 6, and 22:27 item 2 for the mandatory line):

`pcc64` (float64) judges every line: the mandatory line (필수선, PCC >= 0.99,
port/CONTEX.md section 5; since the 22:27 decision, float64 only), the target
line (목표선), the stage-1 harness register check and the tight host-proof
thresholds.

`pcc` is a verbatim copy of `pcc()` in tt-vggt `test_vggt.py` lines 46-53
(float32, mean-centred, 0.0 when the denominator is 0). It judges nothing
any more and is recorded next to `pcc64` for comparison with tt-vggt.  Its
own error reads HIGH (the float32 value is larger than the true PCC) and
grows with the number of elements: `pcc(x, x) - 1` on the golden tensors
(port/results/P-2_tools_verify.md, finding 3) is

    tensor        elements      S=1      S=2      S=4
    cache_04      S x 1.41M     1.8e-4   3.8e-4   9.6e-4
    cache_23      S x 1.41M     2.1e-4   5.5e-4   1.43e-3
    bb_out_norm   S x 0.69M     2.0e-5   4.6e-5   1.35e-4
    depth         S x 0.17M     8e-7     3.8e-6   6e-6

and noisy copies show the same offset (on the device, `cache_23`, real input,
S=4: `pcc - pcc64` up to 1.51e-3, port/results/P-2.md section 6), i.e. up to
~15 % of the 1e-2 margin of the mandatory line: a tensor whose true PCC is up
to ~1.5e-3 below 0.99 can read >= 0.99 in float32.  The device driver
(port/device/golden_driver.py) therefore judges the mandatory line with
`pcc64` alone and only notes a float32 / float64 split across 0.99
(`mandatory_note`).

Comparing with tt-vggt: the PCC values in the tt-vggt README were measured
with this float32 `pcc()` (port/LOG.md 22:27 item 2).  They carry the same
size-dependent upward error and must not be compared directly with the
float64 `pcc64` values of this port; when the two ports are listed side by
side, put float32 next to float32 (`pcc`, recorded in every result).

`pcc64` is the float64 variant (as `probe/device/t5_common.pcc`); it also
resolves comparisons closer to 1 than float32 `pcc` can (the
`camera_and_register_tokens` and `pose_enc` target lines are 2.2e-6 and
3.9e-6 from 1, the register check >= 0.99999 is 1e-5 from 1, below the
float32 error).  Result tables give the float32 value next to the float64 one.

Pure torch; imports under both the .venv-gpu and the tt-metal interpreters.
"""

import torch


def pcc(a: torch.Tensor, b: torch.Tensor) -> float:
    a = a.float().flatten()
    b = b.float().flatten()
    a = a - a.mean()
    b = b - b.mean()
    denom = (a.norm() * b.norm()).item()
    if denom == 0:
        return 0.0
    return float((a @ b).item() / denom)


def pcc64(a: torch.Tensor, b: torch.Tensor) -> float:
    """float64 PCC: the metric for the mandatory line (필수선, >= 0.99; float64 only since the user
    decision of 2026-12-06, port/LOG.md 22:27 item 2), the target line (목표선), the stage-1 harness
    register check and the tight host-proof thresholds (see the module docstring).

    Mean-centred in float64; returns nan when the denominator is 0 (as t5_common.pcc).
    """
    a = a.detach().double().flatten()
    b = b.detach().double().flatten()
    a = a - a.mean()
    b = b - b.mean()
    den = (a.norm() * b.norm()).item()
    return float((a @ b).item() / den) if den > 0 else float("nan")
