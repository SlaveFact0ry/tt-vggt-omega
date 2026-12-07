"""Host numeric check of the head-less sub-graphs ``agg`` / ``bbagg`` (P-2 item 3) on the exact-fp32 fake
``numeric_ttnn`` against the 3090 fp32 golden, eager (``numeric_ttnn`` has no trace capture).  A FORMULA check of what
``port/device/trace_driver.py`` captures, not a precision forecast (``test_omega_graph_numeric`` docstring):

  agg    golden ``agg_tokens_in`` (port order) -> ``_graph_agg`` (input tilize -> aggregator): the 4 caches within
         LIMITS["aggregator"], bit-equal to ``run_stage("aggregator")`` on the same input, the persistent input intact;
  bbagg  golden ``bb_tokens_in`` (port order) -> ``_graph_bbagg`` (input tilize -> backbone -> stage-1 ``assemble``
         -> aggregator): the 4 caches within LIMITS["aggregator"], the persistent input intact.

Cases, limits, the stage-1 module (``OMEGA_STAGE1_IMPL``, default the placeholder), ``ExactPort`` and the comparison
are those of ``test_omega_graph_numeric`` (imported); the ports here are built with parts backbone + aggregator.

    OMEGA_STAGE1_IMPL=port/stage1/user_impl.py PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -s -p no:cacheprovider \\
        models/tests/test_omega_subgraph_numeric.py
Skips when the checkpoint (``omega_model``) or a golden case file is absent.
"""
from __future__ import annotations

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
from models.demos.vggt_omega.tt import omega_constants as K  # noqa: E402
from models.demos.vggt_omega.tt import omega_tables as T  # noqa: E402
from models.demos.vggt_omega.tt.ttnn_vggt_omega import CACHE_KEYS, FusedConfig  # noqa: E402
from test_omega_graph_numeric import CASE, ExactPort, _compare, _golden, _load_stage1  # noqa: E402

PARTS = ("backbone", "aggregator")


@pytest.fixture(scope="module")
def sub_ports(omega_model):
    """``get(order)``: one ``ExactPort`` (parts backbone + aggregator) per constructor ``order`` argument, built on
    first use with the stage-1 module of ``OMEGA_STAGE1_IMPL`` and released at the end of the module."""
    impl, label = _load_stage1()
    print(f"[numeric-sub] stage1 = {label}")
    built = {}

    def get(order):
        if order not in built:
            t0 = time.perf_counter()
            cfg = FusedConfig(env={"VGGT_FUSED_TRACE": "off", "VGGT_FUSED_LOG": "0"})
            built[order] = ExactPort(omega_model, nt.Device(), cfg, parts=PARTS, order=order, ttnn_module=nt,
                                     stage1=impl)
            print(f"[numeric-sub] port order={order!r} -> {built[order].order} built in {time.perf_counter() - t0:.1f} s")
        return built[order]

    yield get
    for port in built.values():
        port.release()
    built.clear()


def _run(port, graph, x_host, S):
    """One eager run of ``graph`` on a persistent device copy of ``x_host``: (raw caches, input intact)."""
    port._prepare(S)
    fn, _ = port._graph_entry(graph)
    x = nt.to_device(port.host_input(x_host), port.device)
    try:
        outs = fn(x, S)
        try:
            raw = port._read(outs)
        finally:
            port._free(*port._flat_outs(outs))
        intact = torch.equal(nt.to_torch(x).float(), x_host)
    finally:
        port._free(x)
    return raw, intact


def _cache_failures(tag, port, raw, g):
    o = port.order
    return [f for f in (_compare(tag, k, T.from_port_order(raw[k], K.AGG_N_SPECIAL, o), g[k].float())
                        for k in CACHE_KEYS) if f]


@CASE
def test_subgraph_agg_matches_golden(sub_ports, order, kind, S):
    g = _golden(kind, S)
    port = sub_ports(order)
    tag = f"agg {order or 'TOKEN_ORDER'}-{kind}-S{S}"
    x_host = T.to_port_order(g["agg_tokens_in"].float(), K.AGG_N_SPECIAL, port.order).contiguous()
    t0 = time.perf_counter()
    raw, intact = _run(port, "agg", x_host, S)
    print(f"[numeric-sub] {tag:34s} forward {time.perf_counter() - t0:.1f} s (order {port.order})")
    assert tuple(raw) == CACHE_KEYS
    rs = port.run_stage("aggregator", {"agg_tokens": x_host}, S)
    same = set(rs) == set(CACHE_KEYS) and all(torch.equal(raw[k], rs[k]) for k in CACHE_KEYS)
    failures = _cache_failures(tag, port, raw, g)
    assert same and intact and not failures, (
        f"agg sub-graph ({tag}): bit-equal to run_stage('aggregator') {same}, input intact {intact}; "
        + (" || ".join(failures) or "caches ok"))


@CASE
def test_subgraph_bbagg_matches_golden(sub_ports, order, kind, S):
    g = _golden(kind, S)
    port = sub_ports(order)
    tag = f"bbagg {order or 'TOKEN_ORDER'}-{kind}-S{S}"
    x_host = T.to_port_order(g["bb_tokens_in"].float(), K.BB_N_SPECIAL, port.order).contiguous()
    t0 = time.perf_counter()
    raw, intact = _run(port, "bbagg", x_host, S)
    print(f"[numeric-sub] {tag:34s} forward {time.perf_counter() - t0:.1f} s (order {port.order})")
    assert tuple(raw) == CACHE_KEYS
    failures = _cache_failures(tag, port, raw, g)
    assert intact and not failures, f"bbagg sub-graph ({tag}): input intact {intact}; " + (" || ".join(failures) or "caches ok")


def test_subgraph_numeric_never_imports_real_ttnn():
    assert "ttnn" not in sys.modules, "the numeric sub-graph check must not import the real ttnn"
