"""Exact-fp32 numeric fake ``ttnn`` for the host numeric check of the whole ``TtVggtOmega`` graph
(``test_omega_graph_numeric.py``).  ``TtVggtOmega`` receives this module by injection
(``ttnn_module=``); it is never installed as ``ttnn``.

What it computes: every op that the device graph (default knobs) and the stage-1 placeholder
(``placeholder_stage1.py``) call, in fp32 torch on the CPU, on the LOGICAL shape.  It is a
FORMULA check, not a precision forecast:

- exact fp32 numerics, no bf16 rounding: a tensor tagged ``bfloat16`` holds fp32 values
  (``from_torch``, ``typecast`` and every op output keep fp32; the dtype is only a tag the graph
  code may branch on);
- no tile padding: ``padded_shape == shape`` and every ``pad_value`` argument is accepted and has
  no effect, so tile-padding behaviour (zero fill, ``rotary_embedding``'s padded rows, the
  untilize/tilize bypasses of unaligned slice / padded concat) is NOT seen;
- no kernel fidelity: matmul, softmax, layer_norm and gelu are torch fp32 (exact erf GELU); no
  HiFi2 / HiFi4 rounding, no tf32-class FPU inputs, no approximate modes;
- no device behaviour: no buffer sharing between views (every op returns a new tensor), no
  sharding, no trace capture, no program cache, no timing.

Unsupported ops fail loudly.  Any ``ttnn.<name>``, ``ttnn.experimental.<name>`` or
``Tensor.<name>`` that is not implemented here raises ``NotImplementedOp`` naming it (a subclass of
``AttributeError``, so ``hasattr`` / ``getattr(ttnn, name, default)`` keep their usual meaning).
A keyword argument that would change the result and is not modelled (e.g. ``output_tensor``,
``activation``, ``residual_input_tensor``, ``groups != 1``) raises ``NotImplementedError`` naming the
op and the argument.  Keyword arguments that only place or schedule data (``memory_config``,
``compute_kernel_config``, ``program_config``, ``core_grid``, ``queue_id``, ``sub_core_grids``,
``use_multicore``) and any keyword given as ``None`` are accepted and ignored.  ``matmul`` /
``linear`` refuse a first operand of batch 1 against a batched second operand (the pattern that
hangs the p150a, ``port/CONTEX.md`` section 10).

Assumed op semantics (the ones the port relies on; not checked against a device here):
``nlp_create_qkv_heads`` splits the last dim as [Q heads | K heads | V heads];
``rotary_embedding`` is ``x * cos + rotate_half(x) * sin`` with ``rotate_half(x) = [-x2, x1]``.

The three fakes in ``models/tests/``:
- ``fake_ttnn.py`` (shape fake, derived from tt-vggt): shapes, dtype / layout rules, tile
  alignment, view buffer sharing, use-after-free, leaks and bypass counts for the whole graph; no
  numerics (``to_torch`` returns zeros).
- ``torch_ttnn.py``: numeric, deliberately bounded to the ops of ``_resconv`` (its host proof and
  mutation D5); it rounds bf16-tagged values to bf16.
- this module: numeric for the whole graph, no bf16 rounding.

Independent code (not derived from tt-vggt).  Signatures follow the nanobind argument names of
tt-metal 8b98410e730.  Pure torch; no ttnn import.
"""
from __future__ import annotations

import builtins
import itertools
import math
from types import SimpleNamespace

import torch
import torch.nn.functional as F

# Read by TtVggtOmega._guard_placeholder.  There is no trace capture in this module, so the port
# takes its real-ttnn branches everywhere.
IS_FAKE = False


class NotImplementedOp(AttributeError):
    """An attribute (op, namespace member or tensor method) this fake does not implement."""


def _missing(qualname: str) -> NotImplementedOp:
    return NotImplementedOp(
        f"numeric_ttnn: ttnn.{qualname} is not implemented (exact-fp32 formula check, "
        "models/tests/numeric_ttnn.py); add it there only with its exact semantics")


# ============================================================================ types and configs

class DataType:
    def __init__(self, name: str):
        self.name = name

    def __repr__(self) -> str:
        return f"ttnn.{self.name}"


float32 = DataType("float32")
bfloat16 = DataType("bfloat16")


class Layout:
    def __init__(self, name: str):
        self.name = name

    def __repr__(self) -> str:
        return f"ttnn.{self.name}"


TILE_LAYOUT = Layout("TILE_LAYOUT")
ROW_MAJOR_LAYOUT = Layout("ROW_MAJOR_LAYOUT")
DRAM_MEMORY_CONFIG = "DRAM_MEMORY_CONFIG"     # accepted and ignored (placement only)
L1_MEMORY_CONFIG = "L1_MEMORY_CONFIG"


class MathFidelity:
    LoFi = "LoFi"
    HiFi2 = "HiFi2"
    HiFi3 = "HiFi3"
    HiFi4 = "HiFi4"


class UnaryOpType:
    RELU = "RELU"


class UnaryWithParam:
    def __init__(self, op_type, *params):
        self.op_type = op_type
        self.params = params


class Conv2dConfig:
    """Only ``activation`` is modelled; every other field is stored and ignored."""

    def __init__(self, activation=None, **fields):
        self.activation = activation
        for name, value in fields.items():
            setattr(self, name, value)


def init_device_compute_kernel_config(arch, **fields):
    return SimpleNamespace(arch=arch, **fields)


class Shape(tuple):
    def __new__(cls, dims):
        return super().__new__(cls, (int(d) for d in dims))


class Device:
    """Stand-in for an opened p150a: what ``TtVggtOmega.__init__`` reads.  The grid is only used
    by non-default knobs (minimal_matmul, SDPA)."""

    def arch(self):
        return "numeric_ttnn"

    def compute_with_storage_grid_size(self):
        return SimpleNamespace(x=13, y=10)


# ============================================================================ tensor

_next_address = itertools.count(1)


class Tensor:
    """fp32 torch data plus a ttnn dtype / layout tag.  Every op returns a new Tensor (no views)."""

    __slots__ = ("_data", "dtype", "layout", "on_device", "_freed", "_address")

    def __init__(self, data: torch.Tensor, dtype: DataType, layout: Layout, on_device: bool = True):
        if not isinstance(dtype, DataType):
            raise TypeError(f"numeric_ttnn: unknown dtype {dtype!r}")
        if not isinstance(layout, Layout):
            raise TypeError(f"numeric_ttnn: unknown layout {layout!r}")
        self._data = data.to(torch.float32).contiguous()
        self.dtype = dtype
        self.layout = layout
        self.on_device = on_device
        self._freed = False
        self._address = next(_next_address)

    def _live(self) -> torch.Tensor:
        if self._freed:
            raise RuntimeError("numeric_ttnn: use of a deallocated tensor")
        return self._data

    @property
    def shape(self) -> Shape:
        return Shape(self._live().shape)

    @property
    def padded_shape(self) -> Shape:
        return self.shape                  # no tile padding is modelled

    def is_sharded(self) -> bool:
        return False

    def buffer_address(self) -> int:
        self._live()
        return self._address

    def __getattr__(self, name: str):
        raise _missing(f"Tensor.{name}")


def _data(x, op: str) -> torch.Tensor:
    if not isinstance(x, Tensor):
        raise TypeError(f"numeric_ttnn.{op}: expected a ttnn tensor, got {type(x).__name__}")
    return x._live()


def _new(data: torch.Tensor, dtype: DataType, layout: Layout = TILE_LAYOUT) -> Tensor:
    return Tensor(data, dtype, layout, True)


_PLACEMENT_KW = frozenset({"memory_config", "compute_kernel_config", "program_config", "core_grid",
                           "queue_id", "sub_core_grids", "use_multicore"})


def _check_kw(op: str, kw: dict, ignored=()) -> None:
    """Accept placement-only keywords, the op's own ``ignored`` ones and ``None`` values; refuse
    anything else (it would change the result and is not modelled)."""
    for name, value in kw.items():
        if name in _PLACEMENT_KW or name in ignored or value is None:
            continue
        raise NotImplementedError(f"numeric_ttnn.{op}: keyword {name}={value!r} is not modelled")


def _out_dtype(dtype, default: DataType) -> DataType:
    if dtype is None:
        return default
    if not isinstance(dtype, DataType):
        raise TypeError(f"numeric_ttnn: unknown dtype {dtype!r}")
    return dtype


# ============================================================================ host <-> device

def from_torch(tensor: torch.Tensor, dtype=None, *, layout=None, device=None, **kw) -> Tensor:
    """Copy of ``tensor`` as fp32 values (a ``bfloat16`` dtype is a tag, not a rounding)."""
    _check_kw("from_torch", kw)
    if not tensor.is_floating_point():
        raise NotImplementedError(f"numeric_ttnn.from_torch: only floating-point tensors are modelled, got {tensor.dtype}")
    default = bfloat16 if tensor.dtype == torch.bfloat16 else float32
    data = tensor.detach().to(torch.float32, copy=True)
    return Tensor(data, _out_dtype(dtype, default), layout or ROW_MAJOR_LAYOUT, device is not None)


def to_torch(tensor: Tensor, dtype=None, **kw) -> torch.Tensor:
    _check_kw("to_torch", kw)
    out = _data(tensor, "to_torch").clone()
    return out if dtype is None else out.to(dtype)


def to_device(tensor: Tensor, device, **kw) -> Tensor:
    _check_kw("to_device", kw)
    return Tensor(_data(tensor, "to_device"), tensor.dtype, tensor.layout, True)


def deallocate(tensor: Tensor, force: bool = True) -> None:
    _data(tensor, "deallocate")
    tensor._freed = True
    tensor._data = None                    # release the host memory now


def synchronize_device(device, **kw) -> None:
    _check_kw("synchronize_device", kw)


class BufferType:
    """Names of ``ttnn.BufferType`` (``buffer_types.hpp``); used only by ``get_memory_view``."""
    DRAM = "DRAM"
    L1 = "L1"
    SYSTEM_MEMORY = "SYSTEM_MEMORY"
    L1_SMALL = "L1_SMALL"
    TRACE = "TRACE"


def get_memory_view(device, buffer_type):
    """Static stand-in for ``ttnn.get_memory_view`` (``port/device/golden_driver.py`` records it): the
    fields of ``MemoryView`` with plausible fixed values; nothing is allocated or tracked here, so every
    reading is the same (allocated 0)."""
    banks, per_bank = {"DRAM": (8, 3882 << 20), "L1": (110, 1 << 20), "L1_SMALL": (110, 64 << 10),
                       "TRACE": (8, 1536 << 20)}.get(buffer_type, (1, 0))
    return SimpleNamespace(num_banks=banks, total_bytes_per_bank=per_bank, total_bytes_allocated_per_bank=0,
                           total_bytes_free_per_bank=per_bank, largest_contiguous_bytes_free_per_bank=per_bank,
                           block_table=[])


# ============================================================================ layout and dtype

def typecast(x: Tensor, dtype, **kw) -> Tensor:
    _check_kw("typecast", kw)
    return _new(_data(x, "typecast"), _out_dtype(dtype, x.dtype), x.layout)


def clone(x: Tensor, *, dtype=None, **kw) -> Tensor:
    _check_kw("clone", kw)
    return _new(_data(x, "clone"), _out_dtype(dtype, x.dtype), x.layout)


def to_layout(x: Tensor, layout: Layout, *, dtype=None, **kw) -> Tensor:
    _check_kw("to_layout", kw)
    return _new(_data(x, "to_layout"), _out_dtype(dtype, x.dtype), layout)


def tilize_with_zero_padding(x: Tensor, *, output_dtype=None, **kw) -> Tensor:
    _check_kw("tilize_with_zero_padding", kw)
    return _new(_data(x, "tilize_with_zero_padding"), _out_dtype(output_dtype, x.dtype), TILE_LAYOUT)


# ============================================================================ data movement

def reshape(x: Tensor, shape, padded_shape=None, **kw) -> Tensor:
    """``reshape(x, shape)`` and ``reshape(x, logical_shape, padded_shape)``: the logical shape is
    used (padding is not modelled)."""
    _check_kw("reshape", kw, ignored=("pad_value", "reshape_tile_mode", "skip_padding_fill"))
    return _new(_data(x, "reshape").reshape(tuple(int(s) for s in shape)), x.dtype, x.layout)


def slice(x: Tensor, starts, ends, slice_step=None, **kw) -> Tensor:  # noqa: A001 (ttnn name)
    _check_kw("slice", kw, ignored=("pad_value",))
    d = _data(x, "slice")
    rank = d.dim()
    steps = [1] * rank if slice_step is None else [int(s) for s in slice_step]
    if not len(starts) == len(ends) == len(steps) == rank:
        raise ValueError(f"numeric_ttnn.slice: starts/ends/steps {list(starts)}/{list(ends)}/{steps} "
                         f"do not match rank {rank}")
    index = []
    for dim, (s, e, step) in enumerate(zip(starts, ends, steps)):
        n = d.shape[dim]
        s, e = int(s), int(e)
        s, e = (s + n if s < 0 else s), (e + n if e < 0 else e)
        if not (0 <= s <= e <= n) or step < 1:
            raise ValueError(f"numeric_ttnn.slice: dim {dim}: [{s}:{e}:{step}] is out of range for size {n}")
        index.append(builtins.slice(s, e, step))
    return _new(d[tuple(index)], x.dtype, x.layout)


def concat(tensors, dim: int = 0, *, groups: int = 1, **kw) -> Tensor:
    _check_kw("concat", kw)
    if groups != 1:
        raise NotImplementedError(f"numeric_ttnn.concat: keyword groups={groups!r} is not modelled")
    if not tensors:
        raise ValueError("numeric_ttnn.concat: no tensors")
    data = [_data(t, "concat") for t in tensors]
    return _new(torch.cat(data, dim=dim), tensors[0].dtype, tensors[0].layout)


def permute(x: Tensor, dims, **kw) -> Tensor:
    _check_kw("permute", kw, ignored=("pad_value",))
    return _new(_data(x, "permute").permute(*dims), x.dtype, x.layout)


# ============================================================================ eltwise

def _operand(v, op: str):
    if isinstance(v, Tensor):
        return v._live()
    if isinstance(v, (int, float)):
        return v
    raise TypeError(f"numeric_ttnn.{op}: unsupported operand {type(v).__name__}")


def _binary(op: str, fn, a, b, dtype, kw) -> Tensor:
    _check_kw(op, kw)
    first = a if isinstance(a, Tensor) else b
    if not isinstance(first, Tensor):
        raise TypeError(f"numeric_ttnn.{op}: needs at least one tensor operand")
    tagged = [t.dtype for t in (a, b) if isinstance(t, Tensor)]
    default = float32 if float32 in tagged else bfloat16
    return _new(fn(_operand(a, op), _operand(b, op)), _out_dtype(dtype, default), first.layout)


def add(a, b, *, dtype=None, **kw) -> Tensor:
    return _binary("add", torch.add, a, b, dtype, kw)


def subtract(a, b, *, dtype=None, **kw) -> Tensor:
    return _binary("subtract", torch.sub, a, b, dtype, kw)


def multiply(a, b, *, dtype=None, **kw) -> Tensor:
    return _binary("multiply", torch.mul, a, b, dtype, kw)


def relu(x: Tensor, **kw) -> Tensor:
    _check_kw("relu", kw)
    return _new(torch.relu(_data(x, "relu")), x.dtype, x.layout)


def gelu(x: Tensor, *, fast_and_approximate_mode: bool = False, **kw) -> Tensor:
    _check_kw("gelu", kw)
    if fast_and_approximate_mode:
        raise NotImplementedError("numeric_ttnn.gelu: keyword fast_and_approximate_mode=True is not modelled")
    return _new(F.gelu(_data(x, "gelu")), x.dtype, x.layout)          # exact (erf) GELU


# ============================================================================ normalisation

def softmax(x: Tensor, dim: int = -1, *, numeric_stable: bool = True, **kw) -> Tensor:
    _check_kw("softmax", kw)
    return _new(torch.softmax(_data(x, "softmax"), dim), x.dtype, x.layout)


def layer_norm(x: Tensor, *, epsilon: float = 1e-12, weight=None, bias=None, **kw) -> Tensor:
    """LayerNorm over the last dim; ``weight`` / ``bias`` hold C values in any (1, .., C) shape.
    The default ``epsilon`` is ttnn's (1e-12); the port always passes the module's eps."""
    _check_kw("layer_norm", kw)
    d = _data(x, "layer_norm")
    C = d.shape[-1]
    affine = []
    for name, t in (("weight", weight), ("bias", bias)):
        if t is None:
            affine.append(None)
            continue
        v = _data(t, "layer_norm").reshape(-1)
        if v.numel() != C:
            raise ValueError(f"numeric_ttnn.layer_norm: {name} has {v.numel()} values, expected {C}")
        affine.append(v)
    return _new(F.layer_norm(d, (C,), affine[0], affine[1], float(epsilon)), x.dtype, x.layout)


# ============================================================================ matmul

def _check_batch(op: str, A: torch.Tensor, B: torch.Tensor) -> None:
    if A.dim() < 2 or B.dim() < 2:
        raise ValueError(f"numeric_ttnn.{op}: operands must be at least 2-D, got {tuple(A.shape)} @ {tuple(B.shape)}")
    batch_a, batch_b = tuple(A.shape[:-2]), tuple(B.shape[:-2])
    n_a, n_b = math.prod(batch_a), math.prod(batch_b)
    if batch_a == batch_b or (n_b == 1 and len(batch_b) <= len(batch_a)):
        return                                           # same batch, or the second operand broadcast
    if n_a == 1 and n_b > 1:
        raise ValueError(f"numeric_ttnn.{op}: first operand batch {batch_a} broadcast over the second's batch "
                         f"{batch_b} -- hangs the p150a (port/CONTEX.md section 10); replicate it over the batch")
    raise ValueError(f"numeric_ttnn.{op}: batch dims {batch_a} and {batch_b} do not match")


def matmul(a: Tensor, b: Tensor, *, transpose_a: bool = False, transpose_b: bool = False, dtype=None,
           activation=None, **kw) -> Tensor:
    _check_kw("matmul", kw)
    if activation is not None:
        raise NotImplementedError(f"numeric_ttnn.matmul: keyword activation={activation!r} is not modelled")
    A, B = _data(a, "matmul"), _data(b, "matmul")
    A = A.transpose(-1, -2) if transpose_a else A
    B = B.transpose(-1, -2) if transpose_b else B
    _check_batch("matmul", A, B)
    return _new(A @ B, _out_dtype(dtype, a.dtype), a.layout)


def linear(a: Tensor, b: Tensor, *, bias=None, transpose_a: bool = False, transpose_b: bool = False, dtype=None,
           activation=None, **kw) -> Tensor:
    _check_kw("linear", kw)
    if activation is not None:
        raise NotImplementedError(f"numeric_ttnn.linear: keyword activation={activation!r} is not modelled")
    A, B = _data(a, "linear"), _data(b, "linear")
    A = A.transpose(-1, -2) if transpose_a else A
    B = B.transpose(-1, -2) if transpose_b else B
    _check_batch("linear", A, B)
    y = A @ B
    if bias is not None:
        v = _data(bias, "linear")
        if v.numel() != y.shape[-1]:
            raise ValueError(f"numeric_ttnn.linear: bias {tuple(v.shape)} does not hold {y.shape[-1]} values")
        y = y + v.reshape(-1)
    return _new(y, _out_dtype(dtype, a.dtype), a.layout)


# ============================================================================ attention helpers

def _nlp_create_qkv_heads(input, input_kv=None, *, num_heads: int, num_kv_heads=None,  # noqa: A002 (ttnn name)
                          transpose_k_heads: bool = True, **kw):
    """``(B, 1, N, 3*H*Dh)`` -> q, v ``(B, H, N, Dh)`` and k ``(B, H, N, Dh)`` or, transposed,
    ``(B, H, Dh, N)``; the last dim is [Q heads | K heads | V heads]."""
    _check_kw("experimental.nlp_create_qkv_heads", kw)
    if input_kv is not None:
        raise NotImplementedError("numeric_ttnn.experimental.nlp_create_qkv_heads: input_kv is not modelled")
    H = int(num_heads)
    if num_kv_heads is not None and int(num_kv_heads) != H:
        raise NotImplementedError("numeric_ttnn.experimental.nlp_create_qkv_heads: num_kv_heads != num_heads "
                                  "is not modelled")
    d = _data(input, "experimental.nlp_create_qkv_heads")
    if d.dim() != 4 or d.shape[1] != 1 or d.shape[-1] % (3 * H):
        raise ValueError(f"numeric_ttnn.experimental.nlp_create_qkv_heads: input {tuple(d.shape)} is not "
                         f"(B, 1, N, 3*{H}*Dh)")
    B, _, N, W = d.shape
    q, k, v = d.reshape(B, N, 3, H, W // (3 * H)).permute(2, 0, 3, 1, 4)
    if transpose_k_heads:
        k = k.transpose(-1, -2)
    return _new(q, input.dtype), _new(k, input.dtype), _new(v, input.dtype)


def _nlp_concat_heads(input_tensor, **kw):
    """``(B, H, N, Dh)`` -> ``(B, 1, N, H*Dh)``."""
    _check_kw("experimental.nlp_concat_heads", kw)
    d = _data(input_tensor, "experimental.nlp_concat_heads")
    B, H, N, Dh = d.shape
    return _new(d.transpose(1, 2).reshape(B, 1, N, H * Dh), input_tensor.dtype)


def _rotary_embedding(input_tensor, cos_cache, sin_cache, token_index=None, **kw):
    """``x * cos + rotate_half(x) * sin``, ``rotate_half(x) = [-x2, x1]``; cos / sin hold exactly the
    input's N rows (``(1, 1, N, Dh)``).  The real op's padded output rows are not modelled."""
    _check_kw("experimental.rotary_embedding", kw)
    if token_index is not None:
        raise NotImplementedError("numeric_ttnn.experimental.rotary_embedding: token_index (decode) is not modelled")
    x = _data(input_tensor, "experimental.rotary_embedding")
    cos = _data(cos_cache, "experimental.rotary_embedding")
    sin = _data(sin_cache, "experimental.rotary_embedding")
    if cos.shape != sin.shape or cos.shape[-2:] != x.shape[-2:]:
        raise ValueError(f"numeric_ttnn.experimental.rotary_embedding: cos/sin {tuple(cos.shape)} do not match "
                         f"input rows x head dim {tuple(x.shape[-2:])}")
    half = x.shape[-1] // 2
    rotated = torch.cat([-x[..., half:], x[..., :half]], dim=-1)
    return _new(x * cos + rotated * sin, input_tensor.dtype)


class _Namespace:
    """A ttnn sub-namespace: the listed ops, anything else raises ``NotImplementedOp``."""

    def __init__(self, name: str, **ops):
        self._name = name
        self.__dict__.update(ops)

    def __getattr__(self, attr: str):
        raise _missing(f"{self._name}.{attr}")


experimental = _Namespace(
    "experimental",
    nlp_create_qkv_heads=_nlp_create_qkv_heads,
    nlp_concat_heads=_nlp_concat_heads,
    rotary_embedding=_rotary_embedding,
)


# ============================================================================ convolutions

def _conv_input(op: str, x: Tensor, N: int, H: int, W: int, cin: int) -> torch.Tensor:
    d = _data(x, op)
    if tuple(d.shape) != (1, 1, N * H * W, cin):
        raise ValueError(f"numeric_ttnn.{op}: input {tuple(d.shape)} is not the flat (1, 1, {N}*{H}*{W}, {cin})")
    return d.reshape(N, H, W, cin).permute(0, 3, 1, 2)


def _conv_bias(op: str, b) -> torch.Tensor | None:
    return None if b is None else _data(b, op).reshape(-1)


def _conv_output(y: torch.Tensor, cout: int, dtype, x: Tensor, w, b, return_weights_and_bias: bool):
    N, _, Ho, Wo = y.shape
    out = _new(y.permute(0, 2, 3, 1).reshape(1, 1, N * Ho * Wo, cout), _out_dtype(dtype, x.dtype), x.layout)
    return (out, (w, b)) if return_weights_and_bias else out


def _two(op: str, name: str, v) -> tuple:
    v = tuple(int(i) for i in v)
    if len(v) != 2:
        raise NotImplementedError(f"numeric_ttnn.{op}: {name}={v} (only 2 values are modelled)")
    return v


def conv2d(*, input_tensor, weight_tensor, device, in_channels, out_channels, batch_size, input_height,
           input_width, kernel_size, stride=(1, 1), padding=(0, 0), dilation=(1, 1), groups=1, bias_tensor=None,
           dtype=None, conv_config=None, return_weights_and_bias=False, return_output_dim=False, **kw):
    """Flat ``(1, 1, N*H*W, C)`` in and out; ReLU of ``conv_config.activation`` fused; returns
    ``(out, (weight, bias))`` with ``return_weights_and_bias`` (the host weights stand for the prepared ones)."""
    _check_kw("conv2d", kw, ignored=("compute_config", "slice_config"))
    if return_output_dim:
        raise NotImplementedError("numeric_ttnn.conv2d: return_output_dim=True is not modelled")
    x = _conv_input("conv2d", input_tensor, batch_size, input_height, input_width, in_channels)
    w = _data(weight_tensor, "conv2d")
    k = _two("conv2d", "kernel_size", kernel_size)
    if tuple(w.shape) != (out_channels, in_channels // groups) + k:
        raise ValueError(f"numeric_ttnn.conv2d: weight {tuple(w.shape)} is not ({out_channels}, "
                         f"{in_channels // groups}, {k[0]}, {k[1]})")
    y = F.conv2d(x, w, _conv_bias("conv2d", bias_tensor), stride=_two("conv2d", "stride", stride),
                 padding=_two("conv2d", "padding", padding), dilation=_two("conv2d", "dilation", dilation),
                 groups=int(groups))
    activation = getattr(conv_config, "activation", None) if conv_config is not None else None
    if activation is not None:
        if getattr(activation, "op_type", None) != UnaryOpType.RELU:
            raise NotImplementedError(f"numeric_ttnn.conv2d: activation {activation!r} is not modelled")
        y = torch.relu(y)
    return _conv_output(y, out_channels, dtype, input_tensor, weight_tensor, bias_tensor, return_weights_and_bias)


def conv_transpose2d(*, input_tensor, weight_tensor, device, in_channels, out_channels, batch_size, input_height,
                     input_width, kernel_size, stride=(1, 1), padding=(0, 0), output_padding=(0, 0),
                     dilation=(1, 1), groups=1, bias_tensor=None, dtype=None, conv_config=None,
                     return_weights_and_bias=False, return_output_dim=False, **kw):
    """As ``conv2d`` for a transposed convolution (PyTorch weight layout ``(in, out/groups, kh, kw)``)."""
    _check_kw("conv_transpose2d", kw, ignored=("compute_config", "mirror_kernel"))
    if return_output_dim:
        raise NotImplementedError("numeric_ttnn.conv_transpose2d: return_output_dim=True is not modelled")
    if conv_config is not None and getattr(conv_config, "activation", None) is not None:
        raise NotImplementedError("numeric_ttnn.conv_transpose2d: a fused activation is not modelled")
    x = _conv_input("conv_transpose2d", input_tensor, batch_size, input_height, input_width, in_channels)
    w = _data(weight_tensor, "conv_transpose2d")
    k = _two("conv_transpose2d", "kernel_size", kernel_size)
    if tuple(w.shape) != (in_channels, out_channels // groups) + k:
        raise ValueError(f"numeric_ttnn.conv_transpose2d: weight {tuple(w.shape)} is not ({in_channels}, "
                         f"{out_channels // groups}, {k[0]}, {k[1]})")
    y = F.conv_transpose2d(x, w, _conv_bias("conv_transpose2d", bias_tensor),
                           stride=_two("conv_transpose2d", "stride", stride),
                           padding=_two("conv_transpose2d", "padding", padding),
                           output_padding=_two("conv_transpose2d", "output_padding", output_padding),
                           groups=int(groups), dilation=_two("conv_transpose2d", "dilation", dilation))
    return _conv_output(y, out_channels, dtype, input_tensor, weight_tensor, bias_tensor, return_weights_and_bias)


# ============================================================================ everything else

def __getattr__(name: str):
    raise _missing(name)
