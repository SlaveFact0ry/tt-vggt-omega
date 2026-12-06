# Derived from changh95/tt-vggt @51e97e7, test_vggt.py (Apache-2.0; see NOTICE, third_party/APACHE-2.0.txt).
# Modified (수정함) for VGGT-Omega in tt-vggt-omega.
"""Comparison metrics for the VGGT-Omega port.

`pcc` is the gate metric (port/CONTEX.md section 5): a verbatim copy of `pcc()`
in tt-vggt `test_vggt.py` lines 46-53 (float32, mean-centred, 0.0 when the
denominator is 0). Every pass line and target line uses it.

`pcc64` is the float64 variant (as `probe/device/t5_common.pcc`). Use it only
for the tight host-proof thresholds (e.g. 0.999999 on residual-free block
deltas), where float32 accumulation noise would blur the comparison. It is
not the gate metric.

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
    """float64 PCC for host proofs only (not the gate metric; see the module docstring).

    Mean-centred in float64; returns nan when the denominator is 0 (as t5_common.pcc).
    """
    a = a.detach().double().flatten()
    b = b.detach().double().flatten()
    a = a - a.mean()
    b = b - b.mean()
    den = (a.norm() * b.norm()).item()
    return float((a @ b).item() / den) if den > 0 else float("nan")
