# Derived from changh95/tt-vggt @51e97e7, models/demos/vggt/tt/ttnn_vggt_fused.py (Apache-2.0; see NOTICE, third_party/APACHE-2.0.txt).
# Modified (수정함) for VGGT-Omega in tt-vggt-omega.
"""Device-resident VGGT-Omega for one Blackhole p150a (port of tt-vggt's fused path).

Pipeline (per forward, B = 1, S = 1..4 views of 336x512; 677 backbone / 689 aggregator tokens
per frame, rows in ``self.order`` = ``omega_constants.TOKEN_ORDER`` unless overridden):

  host   ImageNet-normalise -> backbone patch conv + cls + 4 storage tokens (fp32 torch, the
         upstream ``prepare_tokens_with_masks``) -> port token order -> ``(S, 677, 1024)`` fp32
         upload into the persistent trace input (``copy_host_to_device_tensor``)
  device tilize -> 24 backbone blocks (RoPE) -> final LN (fp32) -> token assembly (R8, the
         user's P-1 code; ``placeholder_stage1`` until then) -> 24 x (frame block (S, 689, C) |
         global block (1, S*689, C) or register stage (R16)) with the 4 consumed
         (frame_i || inter_i) concats {4, 11, 17, 23} -> camera head (token LN, 4-block trunk,
         trunk LN, camera branch) -> dense head, one frame at a time (LN -> 1x1 proj -> patch
         gather -> +pos_embed -> resize -> layer_rn -> refinenets with exact bilinear gathers
         -> +pos_embed -> one 1x1 256->32 linear for proj | proj_conf)
  host   pixel shuffle, ``exp`` / ``1 + exp``, camera activation (``omega_host``).

Precision profile is tt-vggt's: bf16 weights and matmul inputs, fp32 residual stream, fp32
scores + softmax + context, HiFi4 + fp32 accumulation on proj / fc2 / dense convs.

No module-level ``import ttnn``: ``__init__`` imports the real one unless ``ttnn_module`` injects a host fake:
  ``models/tests/fake_ttnn.py``     shape fake: shapes, layout rules, buffers, leaks (the dry run)
  ``models/tests/torch_ttnn.py``    numeric fake bounded to ``_resconv`` (its host proof and mutation D5)
  ``models/tests/numeric_ttnn.py``  exact-fp32 numeric fake: the full-graph formula check against golden

Tile-padding rule (kept from tt-vggt): every reshape goes through ``_reshape`` (``pad_value=0.0``) and every slice
that creates fresh padded rows passes ``pad_value=0.0``, so padding lanes are deterministic zeros across all blocks.
"""
from __future__ import annotations

import gc
import os
import signal
import threading
import time
from types import MappingProxyType
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import torch

from models.demos.vggt_omega.tt import omega_constants as consts
from models.demos.vggt_omega.tt import omega_tables as tables
from models.demos.vggt_omega.tt import placeholder_stage1


def _log(msg: str) -> None:
    print(f"[vggt-omega] {msg}", flush=True)


# ============================================================================ configuration

class FusedConfig:
    """All ``TT_FUSED`` sub-knobs, read ONCE when the wrapper is built (never per forward)."""

    TRACE_MODES = ("multi", "ondemand", "off")
    ATTN = ("matmul", "sdpa")
    MATMUL = ("linear", "minimal")
    SOFTMAX = ("legacy", "inplace", "scale_mask")
    CAMERA = ("device", "host")
    INPUT = ("rowmajor", "tile")
    GATHER = ("matmul", "slice")
    INTERP = ("exact", "rep", "flat", "bcast")
    LN32 = ("kernel", "eltwise")
    RESHAPE = ("rm", "tiled")
    PRELUDE = ("bf16", "fp32")

    def __init__(self, env=None):
        env = os.environ if env is None else env
        self.trace_mode = tables.fused_option("TRACE", "multi", self.TRACE_MODES, env)
        self.attn = tables.fused_option("ATTN", "matmul", self.ATTN, env)
        self.matmul = tables.fused_option("MATMUL", "linear", self.MATMUL, env)
        self.softmax = tables.fused_option("SOFTMAX", "legacy", self.SOFTMAX, env)
        self.camera = tables.fused_option("CAMERA", "device", self.CAMERA, env)
        self.input = tables.fused_option("INPUT", "rowmajor", self.INPUT, env)
        self.gather = tables.fused_option("GATHER", "matmul", self.GATHER, env)
        # B6 bilinear upsampling.  `exact` (default) = the two source rows of every output row
        # gathered with 0/1 bf16 matmuls of a bf16 hi/lo split of the fp32 map, then fp32 eltwise
        # `y0*w0 + y1*w1` -- reproduces the host fp32 F.interpolate; it is the only device
        # formulation that keeps the synthetic test_vggt.py PCC within 0.001 of legacy at every S
        # (0.9952 / 0.9981 / 0.9984 / 0.9979 vs legacy 0.9950 / 0.9991 / 0.9978 / 0.9975).
        # `rep` = the interpolation matrix as ONE fp32 x fp32 matmul per pass with A replicated over
        # the bmm batch: the FPU rounds fp32 inputs tf32-class (rel 1e-3) -> synthetic PCC 0.0015-0.0027
        # below legacy, but on the 7-scene real-image set within 0.0002 of exact and legacy, and 21 %
        # faster (372 vs 448 ms at S=1) -- opt-in.  `flat` = transposed 2-D matmuls (4 transposes,
        # 2.4x slower than rep).  `bcast` = A (1, Ho, H) broadcast over X's batch as first written --
        # HANGS the p150a on this tree (matmul in0_reuse path, 2026-09-13; `tt-smi -r 0`).
        self.interp = tables.fused_option("INTERP", "exact", self.INTERP, env)
        # fp32 LayerNorm of the DINOv2 output (feeds all 48 aggregator blocks): `kernel` =
        # ttnn.layer_norm on fp32 (measured bf16-class output: maxabs 2.9e-2 = one bf16 rounding,
        # probe_ln.log), `eltwise` = fp32 eltwise decomposition with hi/lo split sums (maxabs
        # 1.6e-3 with plain sums; the reduce rounds its inputs tf32-class, probe_ln2.log).
        self.ln32 = tables.fused_option("LN32", "kernel", self.LN32, env)
        # The two layout-switching reshapes of every upsample ((H,Wo,C) <-> (1,H,Wo*C) and
        # (1,Ho,Wo*C) -> (1,1,Ho*Wo,C)): `rm` = untilize -> free ROW_MAJOR view -> tilize (the
        # tilize zero-pads), `tiled` = `reshape_tiled` + `fill_pad` (6-7 ms each at 518^2).
        self.reshape = tables.fused_option("RESHAPE", "rm", self.RESHAPE, env)
        # DPT prelude (LN -> 1x1 proj -> +pos_embed -> resize conv): `bf16` = device bf16 as the
        # port's VGGT_TT_PRELUDE=1 path, `fp32` = fp32 LN (per LN32) + fp32 x fp32 1x1 matmul +
        # fp32 pos-embed, cast to bf16 only at the resize conv (legacy default ran it on the host in fp32).
        self.prelude = tables.fused_option("PRELUDE", "bf16", self.PRELUDE, env)
        self.oc2_fp32 = tables.fused_int("OC2_FP32", 0, env) != 0
        self.log_level = tables.fused_int("LOG", 1, env)     # 0 quiet, 1 warm-up/capture lines, 2 + per-stage sync'd timing (eager only)
        self.verbose = self.log_level != 0
        # fp32 ttnn.softmax hangs on Blackhole at N >= ~4100 (port's BF0); the decomposed path
        # (or the B11 knob variants) is used at and above this row count.
        self.large_softmax_n = tables.fused_int("LARGE_SOFTMAX_N", 4000, env)
        blocks = str(env.get("VGGT_FUSED_MM_BLOCKS", "8,4,4,2,2")).split(",")
        if len(blocks) != 5:
            raise RuntimeError("VGGT_FUSED_MM_BLOCKS must be 'M,K,N,sub_h,sub_w' in tiles")
        self.mm_blocks = tuple(int(b) for b in blocks)
        chunks = str(env.get("VGGT_FUSED_SDPA_CHUNKS", "128,256")).split(",")
        if len(chunks) != 2:
            raise RuntimeError("VGGT_FUSED_SDPA_CHUNKS must be 'q_chunk,k_chunk'")
        self.sdpa_chunks = (int(chunks[0]), int(chunks[1]))

    def as_dict(self) -> Dict[str, Any]:
        return {
            "trace": self.trace_mode, "attn": self.attn, "matmul": self.matmul, "softmax": self.softmax,
            "camera": self.camera, "input": self.input, "gather": self.gather, "interp": self.interp,
            "ln32": self.ln32, "prelude": self.prelude, "reshape": self.reshape, "oc2_fp32": self.oc2_fp32,
            "mm_blocks": list(self.mm_blocks), "sdpa_chunks": list(self.sdpa_chunks),
            "large_softmax_n": self.large_softmax_n,
        }


# Knobs whose non-default code paths lived only in tt-vggt methods that this port rewrites
# (camera head, dense prelude / upsample / output convs).  They still parse (FusedConfig is
# verbatim) but a non-default value is refused here instead of being silently ignored.
UNPORTED_KNOB_DEFAULTS = (
    ("VGGT_FUSED_CAMERA", "camera", "device"),
    ("VGGT_FUSED_GATHER", "gather", "matmul"),
    ("VGGT_FUSED_INTERP", "interp", "exact"),
    ("VGGT_FUSED_PRELUDE", "prelude", "bf16"),
    ("VGGT_FUSED_OC2_FP32", "oc2_fp32", False),
)

PARTS = ("backbone", "aggregator", "camera", "dense")
CACHE_KEYS = tuple(f"cache_{i:02d}" for i in consts.CACHE_LAYERS)   # the 4 aggregator concats (= run_stage("aggregator") keys)

# Per-call-site program_config channel (``TtVggtOmega(..., program_configs=...)``, see the class docstring):
# keys ``(stage, op, S)`` with stage in PROGRAM_CONFIG_STAGES (the ``_block`` calls this class owns), op in
# PROGRAM_CONFIG_OPS (the ``ttnn.linear`` of ``_block`` that the channel serves) and S in ``consts.S_VALUES``.
PROGRAM_CONFIG_STAGES = ("backbone", "frame", "global", "camera")
PROGRAM_CONFIG_OPS = ("fc2",)


def _check_program_configs(program_configs, matmul: str) -> Dict[Tuple[str, str, int], Any]:
    """The ``program_configs`` argument of ``TtVggtOmega`` -> a plain dict copy (None = ``{}``).  ``ValueError`` on
    a key that is not a ``(stage, op, S)`` tuple, an unknown stage or op, S that is not an int in
    ``consts.S_VALUES``, a None value (leaving the key out is how to keep ttnn's own selection), or any entry
    with ``matmul == "minimal"`` (``minimal_matmul`` takes its own ``MinimalMatmulConfig``; refused, not ignored)."""
    pcs = dict(program_configs or {})
    for key, value in pcs.items():
        if not (isinstance(key, tuple) and len(key) == 3):
            raise ValueError(f"program_configs key {key!r}: expected a (stage, op, S) tuple")
        stage, op, S = key
        if stage not in PROGRAM_CONFIG_STAGES:
            raise ValueError(f"program_configs key {key!r}: stage {stage!r} not in {PROGRAM_CONFIG_STAGES}")
        if op not in PROGRAM_CONFIG_OPS:
            raise ValueError(f"program_configs key {key!r}: op {op!r} not in {PROGRAM_CONFIG_OPS}")
        if type(S) is not int or S not in consts.S_VALUES:
            raise ValueError(f"program_configs key {key!r}: S {S!r} is not an int in {consts.S_VALUES}")
        if value is None:
            raise ValueError(f"program_configs[{key!r}] is None: leave the key out to keep ttnn's own selection")
    if pcs and matmul == "minimal":
        raise ValueError("program_configs with VGGT_FUSED_MATMUL=minimal: minimal_matmul takes its own "
                         "MinimalMatmulConfig (VGGT_FUSED_MM_BLOCKS); the channel serves ttnn.linear only")
    return pcs


def _call_sigint_deferred(call) -> Tuple[Any, Optional[Callable[[], None]]]:
    """Run ``call()`` with SIGINT held, so that the watchdog's stop cannot land between a C++ trace call
    and the recording of its effect.  Only in the main thread and only when a Python-level handler is
    installed (SIG_IGN / SIG_DFL / None: nothing to defer).  Returns ``(result, deliver)``: ``deliver`` is
    None, or a callable that hands the held SIGINT to the handler that was installed (Python's default
    handler raises KeyboardInterrupt).  If ``call()`` raises, that exception propagates and a held SIGINT
    is dropped, because the caller is already unwinding."""
    if threading.current_thread() is not threading.main_thread():
        return call(), None
    prev = signal.getsignal(signal.SIGINT)
    if not callable(prev):
        return call(), None
    held: List[int] = []
    signal.signal(signal.SIGINT, lambda signum, frame: held.append(signum))
    try:
        result = call()
    finally:
        signal.signal(signal.SIGINT, prev)
    return result, ((lambda: prev(signal.SIGINT, None)) if held else None)


# ============================================================================ the wrapper

class TtVggtOmega:
    """Owns the device weights / constant tables / per-S traces of one VGGT-Omega.

    ``program_configs`` (keyword, default None, the same as ``{}``): a ``program_config`` per call site for the
    ``ttnn.linear`` of ``_block``, keyed ``(stage, op, S)``, e.g. ``{("global", "fc2", 4): cfg}``.  Stages
    (``PROGRAM_CONFIG_STAGES``) are the ``_block`` calls this class owns: ``backbone`` (24 blocks), ``frame`` (24),
    ``global`` (the 19 non-register inter-frame blocks), ``camera`` (4 trunk blocks); all blocks of a stage share
    the entry.  Ops (``PROGRAM_CONFIG_OPS``): ``fc2`` only.  S is the view count; an entry for one S is never used
    at another.  A site without an entry calls ``ttnn.linear`` exactly as without the channel (no
    ``program_config`` keyword, ttnn's own selection), so the default changes nothing.  Checked once at
    construction (``ValueError``) and read-only afterwards (``self.program_configs``, a ``MappingProxyType``).
    Eager runs and every trace of S use the entries for S; a trace bakes in the configs it was captured with, so
    trying another config means ``release()`` and a new instance (there is no mutation or re-capture API).
    Not covered: the register stage (its ``_block`` call is in the stage-1 code, ``port/stage1``),
    ``run_stage("block")`` (no site), qkv / proj / fc1, the attention matmuls, the camera-branch and dense-head
    linears.  Whether a config fits its shape is checked by ttnn at the first call, not here."""

    def __init__(self, model, device, cfg: Optional[FusedConfig] = None, *,
                 parts: Tuple[str, ...] = PARTS, order: Optional[str] = None,
                 ttnn_module=None, stage1=None,
                 program_configs: Optional[Mapping[Tuple[str, str, int], Any]] = None):
        if ttnn_module is None:
            import ttnn as ttnn_module  # the real ttnn, only when nothing was injected

        ttnn = ttnn_module
        self.ttnn = ttnn
        self.model = model.eval()
        self.device = device
        self.cfg = cfg or FusedConfig()
        for env_name, attr, default in UNPORTED_KNOB_DEFAULTS:
            if getattr(self.cfg, attr) != default:
                raise NotImplementedError(
                    f"{env_name}={getattr(self.cfg, attr)!r}: this knob's non-default path is not ported "
                    f"to VGGT-Omega (only the default {default!r} is implemented)")
        self.program_configs = MappingProxyType(_check_program_configs(program_configs, self.cfg.matmul))
        self.parts = tuple(parts)
        bad = [p for p in self.parts if p not in PARTS]
        if bad:
            raise ValueError(f"unknown parts {bad}; expected a subset of {PARTS}")
        self.order = consts.resolve_order(order)
        self.stage1 = stage1 if stage1 is not None else placeholder_stage1
        self.grid = device.compute_with_storage_grid_size()
        arch = device.arch()
        # HiFi4 + fp32 dest: proj / fc2 / attention matmuls / DPT convs / fp32 glue (the port's recipe).
        self.kcfg_hifi4 = ttnn.init_device_compute_kernel_config(
            arch, math_fidelity=ttnn.MathFidelity.HiFi4, math_approx_mode=False,
            fp32_dest_acc_en=True, packer_l1_acc=True)
        # ttnn.linear's default for bf16 inputs is HiFi2 without fp32 accumulation; the
        # minimal_matmul A/B pins the same fidelity explicitly so the A/B is kernel-only.
        self.kcfg_hifi2 = ttnn.init_device_compute_kernel_config(
            arch, math_fidelity=ttnn.MathFidelity.HiFi2, math_approx_mode=False,
            fp32_dest_acc_en=False, packer_l1_acc=True)
        # 0/1 bf16 gather matmuls (patch rows; exact upsampling): HiFi4, one 1.0 term per output.
        # (tt-vggt builds it in _build_dpt; here it is runtime so parts=() -- the stage-1 harness -- has it)
        self.kcfg_gather = ttnn.init_device_compute_kernel_config(
            arch, math_fidelity=ttnn.MathFidelity.HiFi4, math_approx_mode=False,
            fp32_dest_acc_en=False, packer_l1_acc=False)
        if self.cfg.matmul == "minimal":
            M, K, N, sh, sw = self.cfg.mm_blocks
            self.mm_cfg = ttnn.MinimalMatmulConfig(
                M_block_size=M, K_block_size=K, N_block_size=N, subblock_h=sh, subblock_w=sw,
                compute_with_storage_grid_size=self.grid)
        if self.cfg.attn == "sdpa":
            qc, kc = self.cfg.sdpa_chunks
            self.sdpa_cfg = ttnn.SDPAProgramConfig(
                compute_with_storage_grid_size=self.grid, q_chunk_size=qc, k_chunk_size=kc,
                exp_approx_mode=False)
        self.relu_cfg = ttnn.Conv2dConfig(activation=ttnn.UnaryWithParam(ttnn.UnaryOpType.RELU))

        # ---- model structure the port is built for (host-only checks)
        m = self.model
        agg = m.aggregator
        pe = agg.patch_embed
        assert agg.patch_token_start == consts.AGG_N_SPECIAL, agg.patch_token_start
        reg_idx = tuple(i for i, t in enumerate(agg.inter_frame_attention_types) if t == "register")
        assert reg_idx == consts.REGISTER_BLOCKS, reg_idx
        assert all(t in ("global", "register") for t in agg.inter_frame_attention_types)
        assert len(agg.inter_frame_attention_types) == consts.DEPTH
        assert agg.cached_layer_indices == set(consts.CACHE_LAYERS), agg.cached_layer_indices
        assert agg.patch_size == consts.PATCH, agg.patch_size
        assert agg.rope_embed.normalize_coords == "max" and pe.rope_embed.normalize_coords == "max"
        assert pe.n_storage_tokens == consts.N_STORAGE, pe.n_storage_tokens
        if m.dense_head is not None:
            assert m.dense_head.final_shuffle_factor == consts.SHUFFLE, m.dense_head.final_shuffle_factor
            assert tuple(m.dense_head.intermediate_layer_idx) == consts.CACHE_LAYERS
        self.C = agg.frame_blocks[0].norm1.weight.shape[0]
        assert self.C == consts.EMBED_DIM, self.C

        # ---- row ranges (the ONLY place the token order is resolved for this instance)
        self.bb_patch = consts.bb_patch_rows(self.order)        # backbone patch rows (S, 677, C)
        self.agg_special = consts.agg_special_rows(self.order)  # camera + register rows (S, 689, C)
        self.agg_patch = consts.agg_patch_rows(self.order)      # patch rows (S, 689, C)

        # fp32 host copies; set unconditionally so `_consts(S)` and the stage-1 harness work with parts=()
        self.camera_token = agg.camera_token.detach().float()
        self.register_token = agg.register_token.detach().float()

        self._per_s: Dict[int, Dict[str, Any]] = {}
        self._warmed: set = set()        # S whose full graph ran in _eager_warm (programs, reshape tables, prepared convs)
        self._traces: Dict[int, Dict[str, Any]] = {}
        self._capturing = False
        self._stage_t0 = 0.0

        t0 = time.perf_counter()
        if "backbone" in self.parts:
            self._build_backbone()
        if "aggregator" in self.parts:
            self._build_aggregator()
        if "camera" in self.parts:
            self._build_camera()
        if "dense" in self.parts:
            self._build_dense()
        if self.cfg.verbose and self.parts:
            _log(f"device weights + tables uploaded in {time.perf_counter() - t0:.1f}s; parts {self.parts}; "
                 f"order {self.order}; knobs {self.cfg.as_dict()}")

    # ------------------------------------------------------------------ upload helpers
    def _bf16(self, t: torch.Tensor, shape=None):
        t = t.detach().to(torch.bfloat16)
        if shape is not None:
            t = t.reshape(shape)
        return self.ttnn.from_torch(t.contiguous(), dtype=self.ttnn.bfloat16, layout=self.ttnn.TILE_LAYOUT,
                                    device=self.device)

    def _f32(self, t: torch.Tensor, shape=None):
        t = t.detach().to(torch.float32)
        if shape is not None:
            t = t.reshape(shape)
        return self.ttnn.from_torch(t.contiguous(), dtype=self.ttnn.float32, layout=self.ttnn.TILE_LAYOUT,
                                    device=self.device)

    def _host_conv_w(self, w: torch.Tensor):
        # conv2d / conv_transpose2d weights stay on host in PyTorch layout; the op prepares them on
        # the first (eager, per-S) call and we keep the prepared device tensors (return_weights_and_bias).
        return self.ttnn.from_torch(w.detach().to(torch.bfloat16), dtype=self.ttnn.bfloat16)

    def _host_conv_b(self, b: Optional[torch.Tensor]):
        if b is None:
            return None
        return self.ttnn.from_torch(b.detach().reshape(1, 1, 1, -1).to(torch.bfloat16), dtype=self.ttnn.bfloat16)

    def _free(self, *ts):
        for t in ts:
            if t is not None:
                self.ttnn.deallocate(t)

    def _stage(self, name: str) -> None:
        """``VGGT_FUSED_LOG=2`` debugging aid: synchronize and print the elapsed time of the graph
        stage that just ended (eager runs only -- never inside a trace capture)."""
        if self.cfg.log_level < 2 or self._capturing:
            return
        self.ttnn.synchronize_device(self.device)
        now = time.perf_counter()
        _log(f"  stage {name}: {(now - self._stage_t0) * 1000:.1f} ms")
        self._stage_t0 = now

    def _reshape(self, x, shape):
        """``ttnn.reshape`` with the implicit tile padding of the result filled with zeros.

        ``reshape_tiled`` (taken whenever the second-last dim changes to a non-tile-multiple or
        the last dim changes) does NOT fill its padding lanes in this tree unless ``pad_value``
        is explicit; a view (same last dim, tile-aligned or unchanged rows, ROW_MAJOR) keeps the
        input buffer and ignores the argument, so this is safe -- and free -- on every site."""
        return self.ttnn.reshape(x, shape, pad_value=0.0)

    def _relayout(self, x, shape):
        """A reshape that changes the tile structure (last dim changes): with ``VGGT_FUSED_RESHAPE=rm``
        an untilize, a ROW_MAJOR reshape and a tilize (zero padding) -- measured 0.4 ms per
        layout switch at 518^2 vs 6-7 ms for ``reshape_tiled`` + ``fill_pad``; ``tiled`` = ``_reshape``.
        Consumes nothing (the caller frees ``x``)."""
        if self.cfg.reshape == "tiled":
            return self._reshape(x, shape)
        ttnn = self.ttnn
        rm = ttnn.to_layout(x, ttnn.ROW_MAJOR_LAYOUT)
        v = ttnn.reshape(rm, shape)                       # ROW_MAJOR: a view only if the last dim is unchanged
        out = ttnn.to_layout(v, ttnn.TILE_LAYOUT)         # tilize with zero padding
        # Omega fix: in this tree a ROW_MAJOR reshape that changes the last dim is NOT a view
        # (reshape.cpp `this_is_view` needs an equal last dim; otherwise reshape_rm ->
        # prim::reshape_view allocates), so its output is freed explicitly as well.
        if v.buffer_address() != rm.buffer_address():
            self._free(v)
        self._free(rm)
        return out

    def _reshape_owned(self, x, shape):
        """``_reshape`` that consumes ``x``: the source is released only when the op produced a
        new buffer (a view -- same shape, or a tile-aligned/RM view -- shares it)."""
        out = self._reshape(x, shape)
        if out.buffer_address() != x.buffer_address():
            self._free(x)
        return out

    def _unpad_rows(self, x, shape):
        """Restore the logical shape of an op whose output reports its tile-padded rows as
        logical.  ``rotary_embedding``'s ``compute_output_specs`` returns ``padded_shape`` with
        ``seq_len`` rounded up to 32 (``rotary_embedding_device_operation.cpp:99-105``), so a
        ``(B, H, 1374, 64)`` input comes back as ``(B, H, 1376, 64)`` and the ``probs @ v``
        matmul then rejects ``1376 != 1374`` (first device run, ``s3_eager_s1.log``).  The
        two-shape ``ttnn.reshape(x, logical, padded)`` with the tensor's own padded shape is a
        metadata-only view (same buffer address, no launch; ``probe_ops.log``)."""
        shape = tuple(int(s) for s in shape)
        if tuple(x.shape) == shape:
            return x
        return self.ttnn.reshape(x, self.ttnn.Shape(shape), self.ttnn.Shape(tuple(x.padded_shape)))

    def _ln32(self, x, g, b, eps: float):
        """fp32 LayerNorm over the last dim with fp32 affine.  ``kernel``: ``ttnn.layer_norm``
        (HiFi4, fp32 acc) -- its output is bf16-class on this device.  ``eltwise``: mean and
        variance from ``ttnn.sum`` of a bf16 hi / fp32 lo split (the reduce rounds its inputs
        tf32-class; the split keeps ~2^-18 relative), everything else fp32 eltwise (exact).
        Consumes nothing; the caller frees ``x``."""
        ttnn = self.ttnn
        if self.cfg.ln32 == "kernel":
            return ttnn.layer_norm(x, weight=g, bias=b, epsilon=eps, compute_kernel_config=self.kcfg_hifi4)
        shape = tuple(x.shape)
        C = shape[-1]
        col = shape[:-1] + (1,)

        def rowsum(t):
            hi = ttnn.typecast(t, ttnn.bfloat16)
            hi32 = ttnn.typecast(hi, ttnn.float32)
            lo = ttnn.subtract(t, hi32)
            self._free(hi32)
            s_hi = ttnn.sum(hi, dim=-1, compute_kernel_config=self.kcfg_hifi4)
            s_lo = ttnn.sum(lo, dim=-1, compute_kernel_config=self.kcfg_hifi4)
            self._free(hi, lo)
            s_hi32 = ttnn.typecast(s_hi, ttnn.float32)
            self._free(s_hi)
            tot = ttnn.add(s_hi32, s_lo)
            self._free(s_hi32, s_lo)
            return self._reshape_owned(tot, col)   # keepdim reduce -> usually already (.., N, 1)

        s1 = rowsum(x)
        mean = ttnn.multiply(s1, 1.0 / C)
        self._free(s1)
        xc = ttnn.subtract(x, mean)
        self._free(mean)
        sq = ttnn.multiply(xc, xc)
        s2 = rowsum(sq)
        self._free(sq)
        var = ttnn.multiply(s2, 1.0 / C)
        self._free(s2)
        ve = ttnn.add(var, eps)
        self._free(var)
        rstd = ttnn.rsqrt(ve)
        self._free(ve)
        xn = ttnn.multiply(xc, rstd)
        self._free(xc, rstd)
        y = ttnn.multiply(xn, g)
        self._free(xn)
        out = ttnn.add(y, b)
        self._free(y)
        return out

    # ------------------------------------------------------------------ weights: blocks
    def _upload_fold(self, f) -> Dict[str, Any]:
        """Device weights of one ``omega_tables.BlockFold`` (host fp32 fold, D1-D3 already applied
        there).  Same dict keys and shapes as tt-vggt's ``_block_params``."""
        p: Dict[str, Any] = {
            "heads": f.heads, "head_dim": f.head_dim, "qk_norm": f.qk_norm, "rope": f.rope,
            "scale_folded": f.scale_folded, "scale": f.scale,
            "ln1_g": self._bf16(f.ln1_g, (1, 1, -1)), "ln1_b": self._bf16(f.ln1_b, (1, 1, -1)),
            "ln1_eps": float(f.ln1_eps),
            "ln2_g": self._bf16(f.ln2_g, (1, 1, -1)), "ln2_b": self._bf16(f.ln2_b, (1, 1, -1)),
            "ln2_eps": float(f.ln2_eps),
            "qkv_w": self._bf16(f.qkv_w), "qkv_b": self._bf16(f.qkv_b, (1, 1, -1)) if f.qkv_b is not None else None,
            "proj_w": self._bf16(f.proj_w),
            "proj_b": self._bf16(f.proj_b, (1, 1, -1)) if f.proj_b is not None else None,
            "fc1_w": self._bf16(f.fc1_w), "fc1_b": self._bf16(f.fc1_b, (1, 1, -1)),
            "fc2_w": self._bf16(f.fc2_w), "fc2_b": self._bf16(f.fc2_b, (1, 1, -1)),
            "ls1": self._bf16(f.ls1, (1, 1, -1)) if f.ls1 is not None else None,
            "ls2": self._bf16(f.ls2, (1, 1, -1)) if f.ls2 is not None else None,
        }
        if f.qk_norm:
            p.update({
                "qn_g": self._bf16(f.qn_g, (1, 1, 1, -1)), "qn_b": self._bf16(f.qn_b, (1, 1, 1, -1)),
                "kn_g": self._bf16(f.kn_g, (1, 1, 1, -1)), "kn_b": self._bf16(f.kn_b, (1, 1, 1, -1)),
                "qn_eps": float(f.qn_eps),
            })
        return p

    def _block_params(self, blk, *, rope: bool) -> Dict[str, Any]:
        """Device weights of one upstream ``SelfAttentionBlock`` (fold in ``omega_tables.fold_block``)."""
        return self._upload_fold(tables.fold_block(blk, rope=rope))

    def _upload_rope(self, t) -> Tuple[Any, Any]:
        """``omega_tables.RopeTable`` -> device ``(cos, sin)`` bf16, uploaded by field name (the
        order ``_attention`` unpacks)."""
        return (self._bf16(t.cos), self._bf16(t.sin))

    def _build_backbone(self):
        pe = self.model.aggregator.patch_embed  # DinoVisionTransformer (RoPE, 4 storage tokens)
        self.rope_bb = self._upload_rope(tables.backbone_rope(self.model, self.order))     # (1, 1, 677, 64)
        self.dino_blocks = [self._block_params(b, rope=True) for b in pe.blocks]
        self.dino_norm = {"g": self._f32(pe.norm.weight, (1, 1, -1)), "b": self._f32(pe.norm.bias, (1, 1, -1)),
                          "eps": float(pe.norm.eps)}

    def _build_aggregator(self):
        agg = self.model.aggregator
        self.rope_agg = self._upload_rope(tables.aggregator_rope(self.model, self.order))  # (1, 1, 689, 64)
        self.frame_blocks = [self._block_params(b, rope=True) for b in agg.frame_blocks]
        self.inter_blocks = [self._block_params(b, rope=False) for b in agg.inter_frame_blocks]

    def _build_camera(self):
        ch = self.model.camera_head
        Cc = ch.token_norm.weight.shape[0]
        assert Cc == consts.CAM_DIM, Cc
        self.cam_dim = Cc
        self.cam_blocks = [self._block_params(b, rope=False) for b in ch.trunk]
        cb = tables.camera_branch_weights(ch)
        self.cam = {
            "token_norm_g": self._f32(ch.token_norm.weight, (1, 1, -1)),
            "token_norm_b": self._f32(ch.token_norm.bias, (1, 1, -1)), "token_norm_eps": float(ch.token_norm.eps),
            "trunk_norm_g": self._f32(ch.trunk_norm.weight, (1, 1, -1)),
            "trunk_norm_b": self._f32(ch.trunk_norm.bias, (1, 1, -1)), "trunk_norm_eps": float(ch.trunk_norm.eps),
            "cb1_w": self._bf16(cb["w1"]), "cb1_b": self._bf16(cb["b1"], (1, 1, -1)),       # (2048, 1024)
            "cb2_w": self._bf16(cb["w2"]), "cb2_b": self._bf16(cb["b2"], (1, 1, -1)),       # (1024, 32), 9 -> 32 zero cols
        }

    def _build_dense(self):
        import torch.nn as nn

        dh = self.model.dense_head
        d: Dict[str, Any] = {
            "norm_g": self._bf16(dh.norm.weight, (1, 1, -1)), "norm_b": self._bf16(dh.norm.bias, (1, 1, -1)),
            "norm_eps": float(dh.norm.eps), "layers": [], "refinenets": [],
        }
        for i, (proj, rl) in enumerate(zip(dh.projects, dh.resize_layers)):
            out_c = proj.weight.shape[0]
            layer = {
                "out_c": out_c,
                "proj_w": self._bf16(proj.weight.detach().reshape(out_c, -1).t().contiguous()),
                "proj_b": self._bf16(proj.bias, (1, 1, -1)) if proj.bias is not None else None,
                "pe": self._bf16(tables.dense_pos_embed_tokens(out_c)),                     # (1, 672, out_c)
                "hw": tuple(tables.dense_resize_hw(rl)),
            }
            assert layer["hw"] == tuple(consts.RESIZE_HW[i]), (i, layer["hw"])
            if isinstance(rl, nn.ConvTranspose2d):
                layer.update(kind="convT", w=self._host_conv_w(rl.weight), b=self._host_conv_b(rl.bias),
                             k=tuple(rl.kernel_size), s=tuple(rl.stride), pad=tuple(rl.padding), prepared={})
            elif isinstance(rl, nn.Conv2d):
                layer.update(kind="conv", w=self._host_conv_w(rl.weight), b=self._host_conv_b(rl.bias),
                             k=tuple(rl.kernel_size), s=tuple(rl.stride), pad=tuple(rl.padding), prepared={})
            else:
                layer.update(kind="identity")
            conv = getattr(dh.scratch, f"layer{i + 1}_rn")
            assert conv.bias is None
            layer["rn"] = {"w": self._host_conv_w(conv.weight), "b": None, "in_c": conv.in_channels,
                           "out_c": conv.out_channels, "prepared": {}}
            d["layers"].append(layer)
        for r in (4, 3, 2, 1):
            ref = getattr(dh.scratch, f"refinenet{r}")
            rp = {"idx": r, "has_res": bool(ref.has_residual), "ch": ref.out_conv.in_channels}
            for uname, unit in (("u1", getattr(ref, "resConfUnit1", None)), ("u2", ref.resConfUnit2)):
                if unit is None:
                    continue
                rp[uname] = self._conv_unit(unit)
            oc = ref.out_conv
            rp["out_w"] = self._bf16(oc.weight.detach().reshape(oc.out_channels, oc.in_channels).t().contiguous())
            rp["out_b"] = self._bf16(oc.bias, (1, 1, -1))
            d["refinenets"].append(rp)
        # proj | proj_conf as ONE 1x1 256 -> 32 linear (pixel shuffle + activations on the host)
        ow, ob = tables.dense_out_weight(dh)
        d["out_w"] = self._bf16(ow)                                                            # (256, 32)
        d["out_b"] = self._bf16(ob, (1, 1, -1))                                                # (1, 1, 32)
        d["pe_fused"] = self._f32(tables.dense_pos_embed_flat(consts.DENSE_FEATURES))          # (1, 1, 84*128, 256)
        self.dense = d
        # Exact bilinear (align_corners=True) gathers: W-pass keyed ("w", H_in, W_in, W_out) with the
        # gathers replicated over the H_in bmm batch; H-pass keyed ("h", H_in, H_out).
        self.interp_g: Dict[Tuple, Dict[str, Any]] = {}
        for key, t in tables.dense_interp_tables().items():
            self.interp_g[key] = {"g0": self._bf16(t["g0"]), "g1": self._bf16(t["g1"]),
                                  "w0": self._f32(t["w0"]), "w1": self._f32(t["w1"])}
        # (1, 672, 689) bf16 0/1 row-selection matrix of the patch rows in self.order (plain matmul,
        # batch 1 x batch 1 -- never a batch-1 first operand broadcast over a batch).
        G = tables.patch_gather_matrix(self.order)
        self.gather_m = self._bf16(G.reshape(1, *G.shape))

    # ------------------------------------------------------------------ per-S constants
    def _consts(self, S: int) -> Dict[str, Any]:
        """Constant tables that depend on S (built on first use, before any capture of that S):
        the ``(S, 17, C)`` fp32 camera + register table (frame 0 vs frames 1..S-1)."""
        c = self._per_s.get(S)
        if c is None:
            c = {"special": self._f32(tables.special_token_table(self.camera_token, self.register_token, S))}
            self._per_s[S] = c
        return c

    def _prepare(self, S: int) -> None:
        """Every per-S allocation that must exist BEFORE a capture: ``_consts(S)`` and the stage-1
        module's optional ``prepare(port, S)`` (contract in ``port/stage1/user_impl_template.py``)."""
        self._consts(S)
        prep = getattr(self.stage1, "prepare", None)
        if prep is not None:
            prep(self, S)

    # ------------------------------------------------------------------ matmul helpers
    def _linear(self, h, w, b, *, fp32_out: bool = False, hifi4: Optional[bool] = None, program_config=None):
        """``h @ w + b``.  ``fp32_out`` = the port's proj/fc2 recipe (HiFi4 + fp32 dest, fp32 output);
        otherwise ttnn.linear's bf16 default (HiFi2, no fp32 acc) or the same fidelity pinned on
        ``minimal_matmul`` for the B8 A/B.  ``program_config`` is passed to ``ttnn.linear`` only when it is
        not None (None: the call carries no such keyword); the ``minimal_matmul`` path refuses it."""
        ttnn = self.ttnn
        if hifi4 is None:
            hifi4 = fp32_out
        if self.cfg.matmul == "minimal":
            if program_config is not None:
                raise ValueError("program_config is for ttnn.linear; VGGT_FUSED_MATMUL=minimal uses MinimalMatmulConfig")
            kw: Dict[str, Any] = {"bias_tensor": b, "config": self.mm_cfg,
                                  "compute_kernel_config": self.kcfg_hifi4 if hifi4 else self.kcfg_hifi2}
            if fp32_out:
                kw["dtype"] = ttnn.float32
            return ttnn.experimental.minimal_matmul(h, w, **kw)
        kw = {"bias": b}
        if hifi4:
            kw["compute_kernel_config"] = self.kcfg_hifi4
        if fp32_out:
            kw["dtype"] = ttnn.float32
        if program_config is not None:
            kw["program_config"] = program_config
        return ttnn.linear(h, w, **kw)

    # ------------------------------------------------------------------ attention
    def _softmax_rows(self, scores, B: int, H: int, N: int):
        """fp32 softmax over the last dim of ``(B, H, N, N)``; the fused kernel below the hang
        threshold, the port's 7-op decomposition (or a B11 variant) at and above it."""
        ttnn = self.ttnn
        if N < self.cfg.large_softmax_n:
            probs = ttnn.softmax(scores, dim=-1, compute_kernel_config=self.kcfg_hifi4)
            self._free(scores)
            return probs
        if self.cfg.softmax == "inplace":
            return ttnn.softmax_in_place(scores, compute_kernel_config=self.kcfg_hifi4, numeric_stable=True)
        if self.cfg.softmax == "scale_mask":
            return ttnn.scale_mask_softmax_in_place(scores, None, None, compute_kernel_config=self.kcfg_hifi4,
                                                    numeric_stable=True)
        # padded rows of m / s must be finite: they become padded rows of probs -> ctx -> the
        # residual stream -> next block's k -> k^T's padded COLUMNS -> probs @ v of every row
        # (the legacy path re-zeroed its padding every block with a host from_torch; we do not).
        m = self._reshape(ttnn.max(scores, dim=-1), (B, H, N, 1))
        shifted = ttnn.subtract(scores, m)
        self._free(m, scores)
        e = ttnn.exp(shifted)
        self._free(shifted)
        s = self._reshape(ttnn.sum(e, dim=-1), (B, H, N, 1))
        r = ttnn.reciprocal(s)
        self._free(s)
        probs = ttnn.multiply(e, r)
        self._free(e, r)
        return probs

    def _attention(self, n, p, B: int, N: int, rope):
        """LN1 output ``n (B, N, C)`` bf16 -> attention context ``(B, N, C)`` bf16 (heads merged)."""
        ttnn = self.ttnn
        H, Dh = p["heads"], p["head_dim"]
        qkv = self._linear(n, p["qkv_w"], p["qkv_b"])
        qkv4 = self._reshape(qkv, (B, 1, N, H * Dh * 3))    # view (same rows / last dim)
        need_k = p["qk_norm"] or p["rope"]
        q, k, v = ttnn.experimental.nlp_create_qkv_heads(
            qkv4, num_heads=H, num_kv_heads=H, transpose_k_heads=not need_k and self.cfg.attn == "matmul")
        self._free(qkv4)
        if p["qk_norm"]:
            q2 = ttnn.layer_norm(q, weight=p["qn_g"], bias=p["qn_b"], epsilon=p["qn_eps"])
            k2 = ttnn.layer_norm(k, weight=p["kn_g"], bias=p["kn_b"], epsilon=p["qn_eps"])
            self._free(q, k)
            q, k = q2, k2
        if p["rope"]:
            cos, sin = rope
            q2 = self._unpad_rows(ttnn.experimental.rotary_embedding(q, cos, sin), q.shape)
            k2 = self._unpad_rows(ttnn.experimental.rotary_embedding(k, cos, sin), k.shape)
            self._free(q, k)
            q, k = q2, k2
        if self.cfg.attn == "sdpa":
            ctx = ttnn.transformer.scaled_dot_product_attention(
                q, k, v, is_causal=False, scale=1.0 if p["scale_folded"] else p["scale"],
                program_config=self.sdpa_cfg, compute_kernel_config=self.kcfg_hifi4)
            self._free(q, k, v)
            merged = ttnn.experimental.nlp_concat_heads(ctx)  # (B, 1, N, C) bf16
            self._free(ctx)
            return self._reshape(merged, (B, N, H * Dh))      # view
        kt = ttnn.permute(k, (0, 1, 3, 2)) if need_k else k   # (B, H, Dh, N)
        if need_k:
            self._free(k)
        scores = ttnn.matmul(q, kt, compute_kernel_config=self.kcfg_hifi4, dtype=ttnn.float32)
        self._free(q, kt)
        if not p["scale_folded"]:
            scores2 = ttnn.multiply(scores, p["scale"])
            self._free(scores)
            scores = scores2
        probs = self._softmax_rows(scores, B, H, N)   # frees `scores` on the decomposed path
        ctx = ttnn.matmul(probs, v, compute_kernel_config=self.kcfg_hifi4, dtype=ttnn.float32)
        self._free(probs, v)
        merged = ttnn.experimental.nlp_concat_heads(ctx)     # (B, 1, N, C) fp32
        self._free(ctx)
        merged = self._reshape(merged, (B, N, H * Dh))       # view
        out = ttnn.typecast(merged, ttnn.bfloat16)
        self._free(merged)
        return out

    def _block(self, x, p, *, rope=None, free_input: bool = True, site: Optional[Tuple[str, int]] = None):
        """One transformer block on the fp32 residual ``x (B, N, C)`` (device resident).  ``site`` = ``(stage, S)``
        of a call site this class owns (stage in ``PROGRAM_CONFIG_STAGES``): the fc2 linear takes the
        ``program_configs`` entry ``(stage, "fc2", S)`` if there is one.  None (the stage-1 code,
        ``run_stage("block")``): no entry."""
        assert site is None or site[0] in PROGRAM_CONFIG_STAGES, site
        fc2_pc = None if site is None else self.program_configs.get((site[0], "fc2", site[1]))
        ttnn = self.ttnn
        B, N = x.shape[0], x.shape[1]
        n = ttnn.typecast(x, ttnn.bfloat16)
        n2 = ttnn.layer_norm(n, weight=p["ln1_g"], bias=p["ln1_b"], epsilon=p["ln1_eps"])
        self._free(n)
        ctx = self._attention(n2, p, B, N, rope)
        self._free(n2)
        y = self._linear(ctx, p["proj_w"], p["proj_b"], fp32_out=True)
        self._free(ctx)
        if p["ls1"] is not None:
            y2 = ttnn.multiply(y, p["ls1"])
            self._free(y)
            y = y2
        x1 = ttnn.add(x, y)
        self._free(y)
        if free_input:
            self._free(x)
        n = ttnn.typecast(x1, ttnn.bfloat16)
        n2 = ttnn.layer_norm(n, weight=p["ln2_g"], bias=p["ln2_b"], epsilon=p["ln2_eps"])
        self._free(n)
        h = self._linear(n2, p["fc1_w"], p["fc1_b"])
        self._free(n2)
        h2 = ttnn.gelu(h)
        self._free(h)
        y = self._linear(h2, p["fc2_w"], p["fc2_b"], fp32_out=True, program_config=fc2_pc)
        self._free(h2)
        if p["ls2"] is not None:
            y2 = ttnn.multiply(y, p["ls2"])
            self._free(y)
            y = y2
        x2 = ttnn.add(x1, y)
        self._free(y, x1)
        return x2

    # ------------------------------------------------------------------ graph: backbone + aggregator
    def _backbone(self, x):
        """Backbone input tokens ``(S, 677, C)`` fp32 (consumed) -> 24 RoPE blocks -> final LN
        ``(S, 677, C)`` fp32, port order."""
        S = x.shape[0]
        for p in self.dino_blocks:
            x = self._block(x, p, rope=self.rope_bb, site=("backbone", S))
        # _assemble boundary, decided by the user (2026-12-06): the fp32 final LayerNorm of all 677 rows
        # stays here in `_backbone` and `_assemble` receives the LN output and only moves rows, so the
        # stage-1 check "patch rows bit-identical to the input" is clean (P-2.1 compares this output
        # with golden `bb_out_norm`).
        xn = self._ln32(x, self.dino_norm["g"], self.dino_norm["b"], self.dino_norm["eps"])
        self._free(x)
        return xn

    def _guard_placeholder(self, name: str) -> None:
        """The 자리 구현 (placeholder) is eager-only: refuse it inside a trace capture on the real
        ttnn.  The shape fake (``IS_FAKE``) allows it so the trace plumbing is exercised."""
        if self.stage1 is placeholder_stage1 and self._capturing and not getattr(self.ttnn, "IS_FAKE", False):
            raise RuntimeError(f"자리 구현 (placeholder) {name} is eager-only; replace per port/stage1/RESULT.md")

    def _assemble(self, x, S: int):
        """R8 (the user's P-1 code): backbone final-LN output ``(S, 677, C)`` fp32 TILE, port order,
        NOT consumed -> aggregator tokens ``(S, 689, C)`` fp32 TILE, port order."""
        self._guard_placeholder("assemble")
        return self.stage1.assemble(self, x, S)

    def _register_stage(self, tokens, p, S: int):
        """R16 (the user's P-1 code): frame-block output ``(S, 689, C)`` fp32 TILE, NOT consumed ->
        the same tokens with the special rows of all frames run through inter-frame block ``p``."""
        self._guard_placeholder("register_stage")
        return self.stage1.register_stage(self, tokens, p, S)

    def _aggregator(self, tokens, S: int) -> List[Any]:
        """24 x (frame block, inter-frame block: global or register stage); consumes ``tokens`` and
        returns the 4 consumed ``(S, 689, 2C)`` fp32 concats (CACHE_LAYERS order)."""
        ttnn = self.ttnn
        C, N = self.C, consts.AGG_TOKENS
        merged_is_view = S == 1
        inters: List[Any] = []
        x = tokens  # (S, 689, C)
        for i in range(consts.DEPTH):
            f = self._block(x, self.frame_blocks[i], rope=self.rope_agg, free_input=True, site=("frame", S))  # (S, 689, C)
            if i in consts.REGISTER_BLOCKS:
                g = self._register_stage(f, self.inter_blocks[i], S)                           # (S, 689, C); f kept
            else:
                fm = self._reshape(f, (1, S * N, C)) if S > 1 else f                           # (1, S*689, C), zero-padded rows
                gm = self._block(fm, self.inter_blocks[i], rope=None, free_input=not merged_is_view,
                                 site=("global", S))
                g = self._reshape(gm, (S, N, C)) if S > 1 else gm                              # (S, 689, C), zero-padded rows
                if S > 1:
                    self._free(gm)
            if i in consts.CACHE_LAYERS:
                inters.append(ttnn.concat([f, g], dim=-1))                                     # (S, 689, 2C) fp32
            self._free(f)
            x = g
        self._free(x)
        assert len(inters) == len(consts.CACHE_LAYERS)
        return inters

    # ------------------------------------------------------------------ graph: camera head
    def _camera_tokens(self, x_last, S: int):
        """Camera + register rows of every frame of the last ``(S, 689, 2C)`` concat -> ``(S, 17, 2C)``
        fp32 (fresh tile padding filled with zeros).  This tensor IS output
        ``camera_and_register_tokens`` (rows in upstream order inside the special block)."""
        sr = self.agg_special
        return self.ttnn.slice(x_last, [0, sr.start, 0], [S, sr.stop, x_last.shape[-1]], pad_value=0.0)

    def _camera_head(self, cam_special, S: int):
        """``CameraHead.forward`` on device (``camera_head.py:63-73``): token LN -> (1, S*17, 2C) ->
        4 trunk blocks -> camera row of each frame -> trunk LN -> Linear -> GELU -> Linear.  Does not
        consume ``cam_special``; returns the un-activated ``(1, S, 32)`` fp32 (9 real columns)."""
        ttnn = self.ttnn
        cam = self.cam
        kc = self.kcfg_hifi4
        Cc = self.cam_dim
        n_sp = len(self.agg_special)
        t = ttnn.layer_norm(cam_special, weight=cam["token_norm_g"], bias=cam["token_norm_b"],
                            epsilon=cam["token_norm_eps"], compute_kernel_config=kc)             # (S, 17, 2C) fp32
        x = self._reshape_owned(t, (1, S * n_sp, Cc))                                          # (1, S*17, 2C)
        for p in self.cam_blocks:
            x = self._block(x, p, site=("camera", S))                                          # Dh 128: score multiply kept
        x = self._reshape_owned(x, (S, n_sp, Cc))                                              # (S, 17, 2C)
        ci = consts.CAMERA_INDEX_IN_SPECIAL
        c = ttnn.slice(x, [0, ci, 0], [S, ci + 1, Cc], pad_value=0.0)                          # (S, 1, 2C)
        self._free(x)
        toks = self._reshape_owned(c, (1, S, Cc))                                              # (1, S, 2C)
        tn = ttnn.layer_norm(toks, weight=cam["trunk_norm_g"], bias=cam["trunk_norm_b"],
                             epsilon=cam["trunk_norm_eps"], compute_kernel_config=kc)
        self._free(toks)
        tnb = ttnn.typecast(tn, ttnn.bfloat16)
        self._free(tn)
        h = ttnn.linear(tnb, cam["cb1_w"], bias=cam["cb1_b"])
        self._free(tnb)
        h2 = ttnn.gelu(h)
        self._free(h)
        pose = ttnn.linear(h2, cam["cb2_w"], bias=cam["cb2_b"], dtype=ttnn.float32)            # (1, S, 32) fp32
        self._free(h2)
        return pose

    # ------------------------------------------------------------------ weights: dense conv units
    def _conv_unit(self, unit) -> Dict[str, Any]:
        """Host conv weights of one upstream ``ResidualConvUnit`` (``conv1``, ``conv2``, both 3x3 with bias)."""
        return {
            "c1": {"w": self._host_conv_w(unit.conv1.weight), "b": self._host_conv_b(unit.conv1.bias), "prepared": {}},
            "c2": {"w": self._host_conv_w(unit.conv2.weight), "b": self._host_conv_b(unit.conv2.bias), "prepared": {}},
        }

    # ------------------------------------------------------------------ graph: dense head primitives
    def _conv(self, x, cw: Dict[str, Any], S: int, H: int, W: int, in_c: int, out_c: int, *, k=(3, 3),
              stride=(1, 1), pad=(1, 1), dtype=None, relu: bool = False, transpose: bool = False):
        """conv2d / conv_transpose2d with per-S cached prepared weights.  The first (eager) call
        at a given S hands the op host weights and keeps the prepared device tensors it returns,
        so the captured trace never uploads weights (a host->device copy cannot be replayed)."""
        ttnn = self.ttnn
        prep = cw["prepared"].get(S)
        w, b = (prep if prep is not None else (cw["w"], cw["b"]))
        kw: Dict[str, Any] = dict(
            input_tensor=x, weight_tensor=w, bias_tensor=b, device=self.device, in_channels=in_c,
            out_channels=out_c, batch_size=S, input_height=H, input_width=W, kernel_size=tuple(k),
            stride=tuple(stride), padding=tuple(pad), return_weights_and_bias=True,
        )
        if dtype is not None:
            kw["dtype"] = dtype
        if transpose:
            out, (pw, pb) = ttnn.conv_transpose2d(**kw)
        else:
            kw["compute_config"] = self.kcfg_hifi4
            if relu:
                kw["conv_config"] = self.relu_cfg
            out, (pw, pb) = ttnn.conv2d(**kw)
        if prep is None:
            cw["prepared"][S] = (pw, pb)
        return out

    def _interleaved(self, x, *, free_input: bool = False):
        """DRAM-interleaved copy of a sharded conv output (identity otherwise).  With
        ``free_input`` the sharded original is released once the copy exists, so the relayout
        does not leak one buffer per call (eager mode) or per trace."""
        if x.is_sharded():
            y = self.ttnn.sharded_to_interleaved(x, self.ttnn.DRAM_MEMORY_CONFIG)
            if free_input:
                self._free(x)
            return y
        return x

    def _upsample(self, x, S: int, H: int, W: int, C: int, Ho: int, Wo: int, *, out_bf16: bool = True):
        """Bilinear ``align_corners=True`` ``(H, W) -> (Ho, Wo)`` on the flat ``(1, 1, S*H*W, C)`` fp32
        map (``exact`` gathers only, the other ``VGGT_FUSED_INTERP`` paths are not ported).  Consumes ``x``."""
        x = self._interleaved(x, free_input=True)
        return self._upsample_exact(x, S, H, W, C, Ho, Wo, out_bf16=out_bf16)

    def _interp_pass_exact(self, X, t: Dict[str, Any]):
        """Exact 1-D linear interpolation along the ROW dim of the fp32 ``X (B, n_in, N)``:
        ``Y = (G0 @ X) * w0 + (G1 @ X) * w1`` with 0/1 bf16 ``G0/G1`` applied to a bf16 hi/lo split
        of ``X`` (``hi = bf16(X)``, ``lo = bf16(X - hi)``: every gather is a single exact bf16
        product, the fp32 sum ``hi + lo`` restores ``X`` to ~2^-16) and fp32 eltwise weights.
        Consumes ``X``."""
        ttnn = self.ttnn
        hi = ttnn.typecast(X, ttnn.bfloat16)
        hi32 = ttnn.typecast(hi, ttnn.float32)
        lo32 = ttnn.subtract(X, hi32)
        self._free(X, hi32)
        lo = ttnn.typecast(lo32, ttnn.bfloat16)
        self._free(lo32)
        outs = []
        for g, w in ((t["g0"], t["w0"]), (t["g1"], t["w1"])):
            a = ttnn.matmul(g, hi, compute_kernel_config=self.kcfg_gather, dtype=ttnn.float32)
            b = ttnn.matmul(g, lo, compute_kernel_config=self.kcfg_gather, dtype=ttnn.float32)
            y = ttnn.add(a, b)
            self._free(a, b)
            yw = ttnn.multiply(y, w)
            self._free(y)
            outs.append(yw)
        self._free(hi, lo)
        out = ttnn.add(outs[0], outs[1])
        self._free(*outs)
        return out

    def _upsample_exact(self, x, S: int, H: int, W: int, C: int, Ho: int, Wo: int, *, out_bf16: bool):
        """W-pass then H-pass with `_interp_pass_exact` (per frame, S = 1).  The W-pass table is
        keyed with the vertical size ``H`` (its gathers are replicated over the H bmm batch)."""
        assert S == 1, "the exact tables are the per-frame (S = 1) ones; the dense head runs per frame"
        # `_reshape_owned`, not `_reshape` + free: at W = 32 / 64 the (1, 1, H*W, C) -> (H, W, C)
        # reshape keeps whole tiles and is a VIEW of x (tt-vggt's W = 19..296 never were).
        x1 = self._reshape_owned(x, (H, W, C))                                                    # R1 (zero-filled pad rows)
        y1 = self._interp_pass_exact(x1, self.interp_g[("w", H, W, Wo)])                          # (H, Wo, C) fp32
        y2 = self._relayout(y1, (1, H, Wo * C))                                                   # R2
        self._free(y1)
        y3 = self._interp_pass_exact(y2, self.interp_g[("h", H, Ho)])                             # (1, Ho, Wo*C) fp32
        if out_bf16:
            y4 = self.ttnn.typecast(y3, self.ttnn.bfloat16)
            self._free(y3)
            y3 = y4
        return self._upsample_tail(y3, S, C, Ho, Wo)

    def _upsample_tail(self, y3, S: int, C: int, Ho: int, Wo: int):
        """``(S, Ho, Wo*C)`` -> flat ``(1, 1, S*Ho*Wo, C)``.  Consumes ``y3``."""
        out = self._relayout(y3, (1, 1, S * Ho * Wo, C))                                           # R3
        self._free(y3)
        return out

    def _resconv(self, x, unit: Dict[str, Any], S: int, H: int, W: int, ch: int):
        """Omega ``ResidualConvUnit``: ``conv2(relu(conv1(relu(x)))) + x`` (``nn.ReLU(inplace=False)``,
        ``dense_head.py:225,246-251``); both convs emit fp32, the first has its ReLU fused (B5).
        Does not consume ``x``."""
        ttnn = self.ttnn
        r = ttnn.relu(x)
        c1 = self._conv(r, unit["c1"], S, H, W, ch, ch, dtype=ttnn.float32, relu=True)
        c2 = self._conv(c1, unit["c2"], S, H, W, ch, ch, dtype=ttnn.float32)
        self._free(c1)
        res = x  # D5: Omega ResidualConvUnit uses ReLU(inplace=False): the residual is the unit's input x
        res32 = res if res.dtype == ttnn.float32 else ttnn.typecast(res, ttnn.float32)
        out = ttnn.add(res32, c2)
        if res32 is not res:
            self._free(res32)
        self._free(r, c2)
        return out

    def _dense_prelude(self, layer: Dict[str, Any], tokens):
        """One frame's ``(1, 689, 2C)`` fp32 tokens (port order) -> LN -> 1x1 proj -> patch-row
        gather -> +pos_embed -> resize; returns the ``(1, 1, h*w, out_c)`` bf16 feature map and its
        ``(h, w)``.  bf16 prelude (tt-vggt default), per frame (S = 1)."""
        ttnn = self.ttnn
        d = self.dense
        out_c = layer["out_c"]
        gh, gw = consts.GRID_H, consts.GRID_W
        tb = ttnn.typecast(tokens, ttnn.bfloat16)
        n = ttnn.layer_norm(tb, weight=d["norm_g"], bias=d["norm_b"], epsilon=d["norm_eps"])
        self._free(tb)
        y = ttnn.linear(n, layer["proj_w"], bias=layer["proj_b"], compute_kernel_config=self.kcfg_hifi4)  # (1, 689, out_c)
        self._free(n)
        # exact bf16 row gather of the patch rows: G (1, 672, 689) @ y (1, 689, out_c), HiFi4, one 1.0 per row
        yp = ttnn.matmul(self.gather_m, y, compute_kernel_config=self.kcfg_gather)
        self._free(y)
        yp2 = ttnn.add(yp, layer["pe"])                                                          # (1, 672, out_c)
        self._free(yp)
        yp = yp2
        if layer["kind"] == "identity":
            return self._reshape(yp, (1, 1, gh * gw, out_c)), (gh, gw)                          # view (S = 1)
        rm = ttnn.to_layout(yp, ttnn.ROW_MAJOR_LAYOUT)
        self._free(yp)
        flat = self._reshape(rm, (1, 1, gh * gw, out_c))                                       # ROW_MAJOR: always a view
        out = self._conv(flat, layer, 1, gh, gw, out_c, out_c, k=layer["k"], stride=layer["s"],
                         pad=layer["pad"], transpose=layer["kind"] == "convT")
        self._free(flat)
        return out, layer["hw"]

    def _dense_head(self, ins: List[Any]):
        """``DenseHead._forward_impl`` for ONE frame: the 4 ``(1, 689, 2C)`` fp32 cache layers ->
        raw ``(1, 1, 84*128, 32)`` fp32 logits ``[proj 16 | proj_conf 16]`` (pixel shuffle and
        activations on the host, ``omega_host.finish_dense``)."""
        ttnn = self.ttnn
        d = self.dense
        feats = []
        for layer, tokens in zip(d["layers"], ins):
            fmap, (h, w) = self._dense_prelude(layer, tokens)
            rn = self._conv(fmap, layer["rn"], 1, h, w, layer["rn"]["in_c"], layer["rn"]["out_c"])
            self._free(fmap)
            feats.append((rn, (h, w)))
        (l1, hw1), (l2, hw2), (l3, hw3), (l4, hw4) = feats                    # 84x128, 42x64, 21x32, 11x16
        # refinenet1 has no interpolation: its target size equals its input (dense_head.py:180, 290-291)
        sizes = {4: (hw4, hw3), 3: (hw3, hw2), 2: (hw2, hw1), 1: (hw1, hw1)}
        skips = {4: None, 3: l3, 2: l2, 1: l1}
        prev = l4
        for rp in d["refinenets"]:
            r = rp["idx"]
            (Hi, Wi), (Ho, Wo) = sizes[r]
            ch = rp["ch"]
            if rp["has_res"]:
                sk = self._resconv(skips[r], rp["u1"], 1, Hi, Wi, ch)
                self._free(skips[r])
                if prev.dtype != ttnn.float32:
                    p2 = ttnn.typecast(prev, ttnn.float32)
                    self._free(prev)
                    prev = p2
                s2 = ttnn.add(prev, sk)
                self._free(prev, sk)
                prev = s2
            out = self._resconv(prev, rp["u2"], 1, Hi, Wi, ch)
            self._free(prev)
            if (Ho, Wo) != (Hi, Wi):
                up = self._upsample(out, 1, Hi, Wi, ch, Ho, Wo, out_bf16=True)     # bf16 flat (1, 1, Ho*Wo, ch)
            else:
                o = self._interleaved(out, free_input=True)
                up = ttnn.typecast(o, ttnn.bfloat16)
                self._free(o)
            prev = ttnn.linear(up, rp["out_w"], bias=rp["out_b"], compute_kernel_config=self.kcfg_hifi4,
                               dtype=ttnn.float32)                                  # out_conv 1x1: (1, 1, Ho*Wo, ch) fp32
            self._free(up)
        fused = ttnn.add(prev, d["pe_fused"])                                       # + pos_embed (84x128, ratio 0.1)
        self._free(prev)
        fb = ttnn.typecast(fused, ttnn.bfloat16)
        self._free(fused)
        raw = ttnn.linear(fb, d["out_w"], bias=d["out_b"], compute_kernel_config=self.kcfg_hifi4,
                          dtype=ttnn.float32)                                       # (1, 1, 10752, 32) fp32
        self._free(fb)
        return self._interleaved(raw, free_input=True)

    def _dense_heads(self, inters: List[Any], S: int) -> List[Any]:
        """The dense head ONE FRAME AT A TIME (tt-vggt: the batched conv chain needs DRAM
        op-slicing at S >= 2, which is not trace-capturable): the 4 ``(S, 689, 2C)`` concats are
        sliced per frame (batch-dim slices: whole tiles, exact, padding inherited).  Returns
        ``[raw_0 .. raw_{S-1}]``, each ``(1, 1, 84*128, 32)``."""
        ttnn = self.ttnn
        outs: List[Any] = []
        for s in range(S):
            if S == 1:
                ins = inters
            else:
                ins = [ttnn.slice(x, [s, 0, 0], [s + 1, x.shape[1], x.shape[-1]]) for x in inters]   # (1, 689, 2C) fp32 each
            outs.append(self._dense_head(ins))
            if S > 1:
                self._free(*ins)
        return outs

    # ------------------------------------------------------------------ the whole device graph
    # Device graphs a trace can capture (``_capture(S, graph=...)``): name -> (method, input rows per frame).
    # ``bbagg`` / ``agg`` are the head-less prefixes (backbone + aggregator / aggregator only); they return
    # ``{CACHE_KEYS: (S, 689, 2C) fp32}`` and, like ``run_stage``, leave freeing the outputs to the caller.
    GRAPHS = {"full": ("_graph", consts.BB_TOKENS), "bbagg": ("_graph_bbagg", consts.BB_TOKENS),
              "agg": ("_graph_agg", consts.AGG_TOKENS)}

    def _graph_entry(self, graph: str) -> Tuple[Callable, int]:
        """(bound graph method, input rows per frame) of ``GRAPHS[graph]``."""
        if graph not in self.GRAPHS:
            raise ValueError(f"unknown graph {graph!r}; expected one of {tuple(self.GRAPHS)}")
        name, n_tok = self.GRAPHS[graph]
        return getattr(self, name), n_tok

    def _input_tiles(self, x_in):
        """Persistent device input (ROW_MAJOR or TILE) -> a new fp32 TILE tensor; ``x_in`` is never freed."""
        ttnn = self.ttnn
        if x_in.layout == ttnn.ROW_MAJOR_LAYOUT:
            x = ttnn.tilize_with_zero_padding(x_in, use_multicore=True)
        else:
            x = ttnn.clone(x_in)  # the trace must not free its persistent input
        return x

    def _refuse_eager_while_live(self) -> None:
        """No eager graph run -- and none of its allocations -- while any trace is live; only a capture may run
        the graph then (CONTEX §10)."""
        if self._traces and not self._capturing:
            raise RuntimeError(f"eager graph run while trace(s) {sorted(self._traces)} are live: "
                               "release them first (CONTEX §10)")

    def _trunk(self, x_in, S: int, *, start: str) -> List[Any]:
        """Persistent device input -> the 4 ``(S, 689, 2C)`` fp32 aggregator concats (CACHE_LAYERS order).
        ``start="backbone"``: backbone tokens ``(S, 677, C)`` -> tilize -> backbone -> assemble -> aggregator;
        ``start="aggregator"``: aggregator tokens ``(S, 689, C)`` -> tilize -> aggregator.  Refuses to run
        eagerly while any trace is live (only a capture may run it then)."""
        self._refuse_eager_while_live()
        if start not in ("backbone", "aggregator"):
            raise ValueError(f"_trunk start {start!r}; expected 'backbone' or 'aggregator'")
        self._stage_t0 = time.perf_counter()
        x = self._input_tiles(x_in)
        self._stage("input tilize")
        if start == "backbone":
            x = self._backbone(x)
            self._stage("backbone 24 blocks + final LN")
            tokens = self._assemble(x, S)
            self._free(x)
            self._stage("assemble")
        else:
            tokens = x
        inters = self._aggregator(tokens, S)
        self._stage("aggregator 48 blocks")
        return inters

    def _graph(self, x_in, S: int) -> Dict[str, Any]:
        """Persistent device input (``(S, 677, C)`` fp32 ROW_MAJOR or TILE) -> dict of device outputs.
        Everything here is captured into the trace for this S."""
        missing = [p for p in PARTS if p not in self.parts]
        if missing:
            raise RuntimeError(f"the full graph needs every part; this instance was built without {missing}")
        inters = self._trunk(x_in, S, start="backbone")
        cam = self._camera_tokens(inters[-1], S)
        outs: Dict[str, Any] = {"cam_special": cam, "pose_raw": self._camera_head(cam, S)}
        self._stage("camera head")
        outs["dense_raw"] = self._dense_heads(inters, S)      # per-frame list of (1, 1, 84*128, 32)
        self._stage("dense head (per frame)")
        self._free(*inters)
        return outs

    def _graph_bbagg(self, x_in, S: int) -> Dict[str, Any]:
        """Backbone tokens ``(S, 677, C)`` -> backbone -> assemble -> aggregator -> ``{CACHE_KEYS: tensors}``
        (the upstream ``Aggregator``; the caller frees the outputs)."""
        missing = [p for p in ("backbone", "aggregator") if p not in self.parts]
        if missing:
            raise RuntimeError(f"graph 'bbagg' needs parts backbone and aggregator; this instance was built without {missing}")
        return dict(zip(CACHE_KEYS, self._trunk(x_in, S, start="backbone")))

    def _graph_agg(self, x_in, S: int) -> Dict[str, Any]:
        """Aggregator tokens ``(S, 689, C)`` -> aggregator -> ``{CACHE_KEYS: tensors}`` (the caller frees the
        outputs)."""
        if "aggregator" not in self.parts:
            raise RuntimeError("graph 'agg' needs part aggregator; this instance was built without it")
        return dict(zip(CACHE_KEYS, self._trunk(x_in, S, start="aggregator")))

    @staticmethod
    def _flat_outs(outs: Dict[str, Any]) -> List[Any]:
        flat = []
        for v in outs.values():
            flat.extend(v if isinstance(v, list) else [v])
        return flat

    # ------------------------------------------------------------------ host side
    def host_embed(self, images: torch.Tensor) -> torch.Tensor:
        """``(1, S, 3, 336, 512)`` in [0, 1] -> backbone input tokens ``(S, 677, C)`` fp32 in port
        order (upstream normalisation + ``prepare_tokens_with_masks``, ``omega_host``)."""
        from models.demos.vggt_omega.tt import omega_host

        S = omega_host.check_images(images)
        tok = omega_host.backbone_input_tokens(self.model, images, self.order)
        assert tuple(tok.shape) == (S, consts.BB_TOKENS, self.C), tok.shape
        return tok.contiguous()

    def host_input(self, tokens: torch.Tensor):
        """Host ttnn tensor with the spec of the persistent trace input."""
        ttnn = self.ttnn
        if self.cfg.input == "tile":
            return ttnn.from_torch(tokens, dtype=ttnn.float32, layout=ttnn.TILE_LAYOUT)
        return ttnn.from_torch(tokens, dtype=ttnn.float32, layout=ttnn.ROW_MAJOR_LAYOUT)

    def _read(self, outs: Dict[str, Any]) -> Dict[str, Any]:
        ttnn = self.ttnn
        got: Dict[str, Any] = {}
        for k, v in outs.items():
            if isinstance(v, list):
                got[k] = [ttnn.to_torch(t).float() for t in v]
            else:
                got[k] = ttnn.to_torch(v).float()
        return got

    def _finish(self, got: Dict[str, Any], images: torch.Tensor, S: int) -> Dict[str, torch.Tensor]:
        """Raw readbacks -> the dict ``VGGTOmega.forward`` returns in eval mode (same keys / shapes)."""
        from models.demos.vggt_omega.tt import omega_host

        with torch.no_grad():
            pose_enc = omega_host.finish_pose(got["pose_raw"])                       # (1, S, 9)
            depth, depth_conf = omega_host.finish_dense(got["dense_raw"])             # (1, S, 336, 512, 1), (1, S, 336, 512)
            cart = got["cam_special"].reshape(1, S, len(self.agg_special), -1)        # (1, S, 17, 2048)
        return {"pose_enc": pose_enc, "depth": depth, "depth_conf": depth_conf,
                "camera_and_register_tokens": cart, "images": images}

    # ------------------------------------------------------------------ eager / trace plumbing
    def _zero_tokens(self, S: int, n: int = consts.BB_TOKENS) -> torch.Tensor:
        return torch.zeros(S, n, self.C, dtype=torch.float32)

    def _eager_warm(self, S: int) -> None:
        """Run the device graph eagerly once at S: compiles every program, builds ttnn's reshape
        lookup tables and the per-S prepared conv weights -- all allocations that must exist
        BEFORE any trace is captured (tt-metal TraceCorrectness: later allocations are unsafe)."""
        self._refuse_eager_while_live()        # before _prepare / to_device allocate anything
        ttnn = self.ttnn
        t0 = time.perf_counter()
        self._prepare(S)
        x_in = ttnn.to_device(self.host_input(self._zero_tokens(S)), self.device)
        outs = self._graph(x_in, S)
        got = self._read(outs)
        self._finish(got, torch.zeros(1, S, 3, consts.IMG_H, consts.IMG_W), S)  # exercises the host tail too
        self._free(*self._flat_outs(outs), x_in)
        ttnn.synchronize_device(self.device)
        self._warmed.add(S)              # only on success
        if self.cfg.verbose:
            _log(f"eager warm S={S}: {time.perf_counter() - t0:.1f}s")

    def _capture(self, S: int, *, graph: str = "full") -> None:
        """Capture one trace of ``GRAPHS[graph]`` at S on a persistent input of zeros.  The trace is
        registered in ``self._traces[S]`` (tid, input, outputs) only after ``end_trace_capture`` returned;
        from then on its owner releases it (``_release_trace`` / ``release``).  A failure or interrupt
        before that is undone here: a begun capture is ended exactly once, then ``_abandon_capture``
        releases it and frees its input and outputs.  SIGINT is held only inside the C++ begin / end
        calls and delivered once the trace state is recorded."""
        ttnn = self.ttnn
        fn, n_tok = self._graph_entry(graph)
        if S in self._traces:
            raise RuntimeError(f"S={S} already has a live trace ({self._traces[S]['graph']}): release it first")
        t0 = time.perf_counter()
        self._prepare(S)          # every per-S constant exists before the capture (never uploaded inside it)
        dev_in = ttnn.to_device(self.host_input(self._zero_tokens(S, n_tok)), self.device)  # persistent trace input
        tr: Dict[str, Any] = {"tid": None, "in": dev_in, "outs": None, "graph": graph, "released": False, "t": {}}
        deliver = None
        try:
            if not self._traces:
                # Warm run on the very buffer the trace reads from (program cache hits, prepared
                # weights).  Only while no trace is live: `warm` has already run every S eagerly,
                # and eager execution of the graph with a live trace hung the p150a twice
                # (2026-09-13, batched DPT conv; kept conservative -- a capture records without executing).
                if self.cfg.verbose:
                    _log(f"capture S={S} {graph}: warm run on the persistent input (no live trace)")
                tw = time.perf_counter()
                w = fn(dev_in, S)
                ttnn.synchronize_device(self.device)
                self._free(*self._flat_outs(w))
                w = None
                tr["t"]["warm_s"] = time.perf_counter() - tw
            elif self.cfg.verbose:
                _log(f"capture S={S} {graph}: {len(self._traces)} live trace(s), capturing without a warm run")
            if self.cfg.verbose:
                _log(f"capture S={S} {graph}: begin_trace_capture")
            self._capturing = True
            try:
                # refuse the eager-only 자리 구현 BEFORE the device enters capture mode (the guards in
                # `_assemble` / `_register_stage` would only fire after the backbone was recorded)
                self._guard_placeholder("graph")
                tb = time.perf_counter()

                def begin():
                    tr["tid"] = ttnn.begin_trace_capture(self.device, cq_id=0)   # bound while SIGINT is held

                _, deliver = _call_sigint_deferred(begin)
                if deliver:
                    deliver()     # KeyboardInterrupt with the tid bound: the finally below ends the capture
                tr["outs"] = fn(dev_in, S)
            finally:
                try:
                    if tr["tid"] is not None:     # a begun capture is ended exactly once, whatever happened above
                        _, deliver = _call_sigint_deferred(
                            lambda: ttnn.end_trace_capture(self.device, tr["tid"], cq_id=0))
                        tr["t"]["begin_end_s"] = time.perf_counter() - tb
                finally:
                    self._capturing = False
            self._traces[S] = tr          # registered: its owner releases it from here on
            if deliver:
                deliver()
            if self.cfg.verbose:
                _log(f"capture S={S} {graph}: end_trace_capture done, synchronizing")
            ts = time.perf_counter()
            ttnn.synchronize_device(self.device)
            tr["t"]["sync_s"] = time.perf_counter() - ts
            if hasattr(ttnn, "mark_corruptible"):
                # Other traces may overwrite these; we always write the input before use and read
                # the outputs right after execute_trace (tt-metal TraceCorrectness pattern).
                for t in [dev_in] + self._flat_outs(tr["outs"]):
                    ttnn.mark_corruptible(t)
        except BaseException:
            if self._traces.get(S) is not tr:
                self._abandon_capture(tr)
            raise
        tr["t"]["total_s"] = time.perf_counter() - t0
        if self.cfg.verbose:
            _log(f"trace captured S={S} {graph}: {tr['t']['total_s']:.1f}s ({len(self._traces)} live trace(s))")

    def _abandon_capture(self, tr: Dict[str, Any]) -> None:
        """Undo a capture that failed before it was registered: release its trace (if one was begun), free
        its outputs (if produced) and its input.  Never raises an Exception (a failing step is logged): the
        caller re-raises the original error, so a SIGINT held during the release is dropped."""
        if tr["tid"] is not None and not tr["released"]:
            def release():
                self.ttnn.release_trace(self.device, tr["tid"])
                tr["released"] = True       # recorded while SIGINT is held

            try:
                _call_sigint_deferred(release)
            except Exception as e:  # noqa: BLE001
                _log(f"abandoned capture: release_trace failed: {type(e).__name__}: {e}")
        if tr["outs"] is not None:
            try:
                self._free(*self._flat_outs(tr["outs"]))
            except Exception as e:  # noqa: BLE001
                _log(f"abandoned capture: freeing the outputs failed: {type(e).__name__}: {e}")
        try:
            self._free(tr["in"])
        except Exception as e:  # noqa: BLE001
            _log(f"abandoned capture: freeing the input failed: {type(e).__name__}: {e}")

    def _release_trace(self, S: int) -> None:
        """Release the trace of S, then free its input and outputs and forget it.  If ``release_trace``
        raises, the entry stays (nothing freed; a later call retries).  A SIGINT inside it is held and
        delivered once the trace is released, freed and forgotten."""
        tr = self._traces.get(S)
        if tr is None:
            return
        deliver = None
        if not tr["released"]:
            def release():
                self.ttnn.release_trace(self.device, tr["tid"])
                tr["released"] = True       # recorded while SIGINT is held

            _, deliver = _call_sigint_deferred(release)
        self._free(*self._flat_outs(tr["outs"]), tr["in"])     # deallocate is idempotent
        del self._traces[S]
        if deliver:
            deliver()

    def warm(self, seqs: Sequence[int]) -> None:
        """Warm-up contract: eager run at EVERY S first (compilation + implicit allocations), then
        capture one trace per S (``multi``) or none (``ondemand`` captures on first use, ``off``
        never)."""
        seqs = tuple(sorted(set(int(s) for s in seqs)))
        for S in seqs:
            self._eager_warm(S)
        if self.cfg.trace_mode == "multi":
            for S in seqs:
                self._capture(S)

    def __call__(self, images: torch.Tensor) -> Dict[str, torch.Tensor]:
        ttnn = self.ttnn
        S = int(images.shape[1])
        host_in = self.host_input(self.host_embed(images))
        if self.cfg.trace_mode == "off":
            self._prepare(S)
            x_in = ttnn.to_device(host_in, self.device)
            outs = self._graph(x_in, S)
            got = self._read(outs)
            self._free(*self._flat_outs(outs), x_in)
            return self._finish(got, images, S)
        if S not in self._traces:
            if self.cfg.trace_mode == "ondemand":
                for other in list(self._traces):
                    self._release_trace(other)
            if S not in self._warmed:
                # Only a successful `_eager_warm(S)` compiles S's programs and makes the reshape tables and
                # prepared conv weights; `_per_s` says only that the per-S constants exist.  Allocating those
                # while other traces are live is unsafe (their replay could overwrite them), so every live
                # trace is released and re-captured afterwards.  Cheap to avoid: warm every S first.
                live = sorted(self._traces)
                _log(f"WARNING: S={S} was not pre-warmed; releasing {live}, compiling S={S}, re-capturing")
                for other in live:
                    self._release_trace(other)
                self._eager_warm(S)
                for other in live:
                    self._capture(other)
            self._capture(S)
        tr = self._traces[S]
        if tr["graph"] != "full":
            raise RuntimeError(f"S={S} holds a {tr['graph']!r} sub-graph trace; __call__ replays full-graph traces only")
        ttnn.copy_host_to_device_tensor(host_in, tr["in"], cq_id=0)
        ttnn.execute_trace(self.device, tr["tid"], cq_id=0, blocking=False)
        got = self._read(tr["outs"])  # blocking readbacks; outputs copied to host before any other trace runs
        return self._finish(got, images, S)

    def release(self) -> int:
        """Release traces and drop every device tensor (call before ``ttnn.close_device``).  Every trace is tried
        and the device tensors are dropped even after a failure (a failed trace stays for a retry); then the
        first error is re-raised."""
        n, first = 0, None
        for S in list(self._traces):
            try:
                self._release_trace(S)
                n += 1
            except BaseException as e:       # also a SIGINT delivered after the bookkeeping (_release_trace)
                first = e if first is None else first
                _log(f"release: S={S} failed: {type(e).__name__}: {e}")
        for attr in ("dino_blocks", "frame_blocks", "inter_blocks", "cam_blocks", "cam", "dense", "dino_norm",
                     "_per_s", "rope_bb", "rope_agg", "gather_m", "interp_g"):
            if hasattr(self, attr):
                delattr(self, attr)
                n += 1
        gc.collect()
        if first is not None:
            raise first                      # the first error, its own traceback
        return n

    # ------------------------------------------------------------------ golden-injection entry points (P-1 .. P-3)
    STAGES = ("backbone", "assemble", "register", "aggregator", "block", "camera", "dense")

    def _need(self, stage: str, *parts: str) -> None:
        missing = [p for p in parts if p not in self.parts]
        if missing:
            raise RuntimeError(f"run_stage({stage!r}) needs parts {missing}; build with parts=(..., {', '.join(missing)})")

    def run_stage(self, stage: str, inputs: Dict[str, torch.Tensor], S: int, **kw) -> Dict[str, Any]:
        """Eager, single stage, for golden injection.  Host fp32 tensors go in and come out in
        PORT order (convert golden with ``omega_tables.to_port_order``); inputs are uploaded as
        fp32 TILE and every device tensor this call creates is freed before it returns.

        stage        inputs                         outputs
        backbone     bb_tokens (S,677,1024)         bb_norm (S,677,1024)
        assemble     bb_norm (S,677,1024)           agg_tokens (S,689,1024)
        register     tokens (S,689,1024)            tokens (S,689,1024)           kw: block (default 2)
        aggregator   agg_tokens (S,689,1024)        cache_04, cache_11, cache_17, cache_23 (S,689,2048)
        block        x                              y                             kw: kind in {backbone, frame,
                                                                                  inter, camera}, index
        camera       cam_special (S,17,2048)        pose_raw (1,S,32), pose_enc (1,S,9)
        dense        cache_04 .. cache_23           dense_raw [S x (1,1,10752,32)], depth, depth_conf
        """
        if stage not in self.STAGES:
            raise ValueError(f"unknown stage {stage!r}; expected one of {self.STAGES}")
        if self._traces:
            raise RuntimeError(f"run_stage is eager and {len(self._traces)} trace(s) are live: release them first "
                               "(never run eager while a trace is live, CONTEX §10)")
        ttnn = self.ttnn
        read = lambda t: ttnn.to_torch(t).float()  # noqa: E731
        up = lambda key: self._f32(inputs[key])     # noqa: E731
        if stage == "backbone":
            self._need(stage, "backbone")
            xn = self._backbone(up("bb_tokens"))                     # consumes its input
            out = {"bb_norm": read(xn)}
            self._free(xn)
            return out
        if stage == "assemble":
            self._prepare(S)
            x = up("bb_norm")
            tokens = self._assemble(x, S)
            out = {"agg_tokens": read(tokens)}
            self._free(x, tokens)
            return out
        if stage == "register":
            block = int(kw.get("block", 2))
            self._prepare(S)
            if "aggregator" in self.parts:
                p, owned = self.inter_blocks[block], False
            else:
                p, owned = self._block_params(self.model.aggregator.inter_frame_blocks[block], rope=False), True
            t = up("tokens")
            y = self._register_stage(t, p, S)
            out = {"tokens": read(y)}
            self._free(t, y)
            if owned:
                self._free(*[v for v in p.values() if hasattr(v, "shape")])
            return out
        if stage == "aggregator":
            self._need(stage, "aggregator")
            self._prepare(S)
            inters = self._aggregator(up("agg_tokens"), S)           # consumes its input
            out = {f"cache_{i:02d}": read(t) for i, t in zip(consts.CACHE_LAYERS, inters)}
            self._free(*inters)
            return out
        if stage == "block":
            kind, idx = kw["kind"], int(kw["index"])
            table = {"backbone": ("backbone", "dino_blocks", "rope_bb"), "frame": ("aggregator", "frame_blocks", "rope_agg"),
                     "inter": ("aggregator", "inter_blocks", None), "camera": ("camera", "cam_blocks", None)}
            if kind not in table:
                raise ValueError(f"block kind {kind!r}; expected one of {tuple(table)}")
            part, attr, rope_attr = table[kind]
            self._need(stage, part)
            y = self._block(up("x"), getattr(self, attr)[idx], rope=getattr(self, rope_attr) if rope_attr else None,
                            free_input=True)
            out = {"y": read(y)}
            self._free(y)
            return out
        if stage == "camera":
            from models.demos.vggt_omega.tt import omega_host

            self._need(stage, "camera")
            c = up("cam_special")
            pose = self._camera_head(c, S)
            raw = read(pose)
            self._free(c, pose)
            return {"pose_raw": raw, "pose_enc": omega_host.finish_pose(raw)}
        # stage == "dense"
        from models.demos.vggt_omega.tt import omega_host

        self._need(stage, "dense")
        inters = [up(f"cache_{i:02d}") for i in consts.CACHE_LAYERS]
        raws = self._dense_heads(inters, S)
        got = [read(r) for r in raws]
        self._free(*raws, *inters)
        depth, depth_conf = omega_host.finish_dense(got)
        return {"dense_raw": got, "depth": depth, "depth_conf": depth_conf}
