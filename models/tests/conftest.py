"""pytest setup for the VGGT-Omega port tests (host proofs and the fake-ttnn dry run).

- Puts the repo root ``R`` (computed from this file, so a temporary copy of ``models/`` resolves to
  itself) and ``OMEGA_UPSTREAM`` (default ``R/vggt-omega``) at the front of ``sys.path``.
- ``omega_model``: session fixture, ``omega_host.load_model($OMEGA_CKPT)`` (CPU fp32 eval, strict);
  skips when the checkpoint file is absent.

Run with ``PYTHONDONTWRITEBYTECODE=1`` and ``-p no:cacheprovider``.
"""
import os
import sys

import pytest

_R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_UPSTREAM = os.environ.get("OMEGA_UPSTREAM") or os.path.join(_R, "vggt-omega")
for _p in (_UPSTREAM, _R):
    if _p in sys.path:
        sys.path.remove(_p)
    sys.path.insert(0, _p)


@pytest.fixture(scope="session")
def omega_model():
    from models.demos.vggt_omega.tt import omega_host

    path = omega_host.ckpt_path()
    if not os.path.isfile(path):
        pytest.skip(f"checkpoint not found: {path}")
    return omega_host.load_model(path)
