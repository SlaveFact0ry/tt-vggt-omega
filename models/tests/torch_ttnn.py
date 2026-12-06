"""Numeric fake ``ttnn`` for host tests: real fp32 torch math behind the ttnn calls that
``TtVggtOmega.__init__(parts=())``, ``_host_conv_w``/``_host_conv_b``, ``_conv_unit``, ``_conv``
(conv2d branch), ``_resconv`` and ``_free`` make (P-0 design section 7).

The scope is deliberately bounded: any other module attribute, and any other tensor attribute,
raises ``AttributeError("torch_ttnn: op not in scope")`` so a test can never pass through a
silently faked op.  Shapes follow ttnn's flat conv layout ``(1, 1, N*H*W, C)``.

Precision model: tensors hold torch data in their ttnn dtype (``bfloat16`` values are stored as
``torch.bfloat16``); every op computes in fp32 and rounds its result to the output dtype
(``typecast`` to bf16 = round through ``torch.bfloat16``).  ``conv2d`` runs ``F.conv2d`` in fp32
on the (bf16-valued) host weights, fuses the ReLU of ``conv_config.activation`` and returns
``(out, (weight, bias))`` when ``return_weights_and_bias`` is set.  ``deallocate`` marks a tensor
freed; any later use raises ``RuntimeError`` (use-after-free).
"""
from __future__ import annotations

import itertools
from types import SimpleNamespace

import torch
import torch.nn.functional as F

IS_FAKE = True

_OUT_OF_SCOPE = "torch_ttnn: op not in scope"


class DataType:
    def __init__(self, name: str, torch_dtype: torch.dtype):
        self.name = name
        self.torch_dtype = torch_dtype

    def __repr__(self) -> str:
        return f"torch_ttnn.{self.name}"


float32 = DataType("float32", torch.float32)
bfloat16 = DataType("bfloat16", torch.bfloat16)


class Layout:
    def __init__(self, name: str):
        self.name = name

    def __repr__(self) -> str:
        return f"torch_ttnn.{self.name}"


TILE_LAYOUT = Layout("TILE_LAYOUT")
ROW_MAJOR_LAYOUT = Layout("ROW_MAJOR_LAYOUT")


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
    def __init__(self, activation=None, **kw):
        self.activation = activation
        for k, v in kw.items():
            setattr(self, k, v)


def init_device_compute_kernel_config(arch, **kw):
    return SimpleNamespace(arch=arch, **kw)


class FakeDevice:
    def arch(self):
        return "fake_blackhole"

    def compute_with_storage_grid_size(self):
        return SimpleNamespace(x=13, y=10)


_addr = itertools.count(1)


class Tensor:
    """A ttnn-like tensor wrapping torch data.  Only the attributes listed in the design exist."""

    __slots__ = ("_data", "_dtype", "_layout", "_on_device", "_freed", "_addr")

    def __init__(self, data: torch.Tensor, dtype: DataType, layout: Layout, on_device: bool):
        self._data = data.to(dtype.torch_dtype).contiguous()
        self._dtype = dtype
        self._layout = layout
        self._on_device = on_device
        self._freed = False
        self._addr = next(_addr)

    def _live(self) -> torch.Tensor:
        if self._freed:
            raise RuntimeError("torch_ttnn: use of a deallocated tensor")
        return self._data

    @property
    def shape(self):
        return self._live().shape

    @property
    def dtype(self) -> DataType:
        return self._dtype

    @property
    def layout(self) -> Layout:
        return self._layout

    def is_sharded(self) -> bool:
        return False

    def buffer_address(self) -> int:
        self._live()
        return self._addr

    def __getattr__(self, name: str):
        raise AttributeError(f"{_OUT_OF_SCOPE}: Tensor.{name}")


def _dtype_of(dtype, default: DataType) -> DataType:
    if dtype is None:
        return default
    if not isinstance(dtype, DataType):
        raise TypeError(f"torch_ttnn: unknown dtype {dtype!r}")
    return dtype


def from_torch(t: torch.Tensor, dtype=None, layout=None, device=None, **kw) -> Tensor:
    if kw:
        raise AttributeError(f"{_OUT_OF_SCOPE}: from_torch kwargs {sorted(kw)}")
    dt = _dtype_of(dtype, float32 if t.dtype == torch.float32 else bfloat16)
    return Tensor(t.detach(), dt, layout or ROW_MAJOR_LAYOUT, device is not None)


def to_torch(t: Tensor) -> torch.Tensor:
    return t._live().clone()


def deallocate(t: Tensor) -> None:
    t._live()
    t._freed = True


def _new(data32: torch.Tensor, dtype: DataType, like: Tensor) -> Tensor:
    return Tensor(data32, dtype, like.layout, True)


def relu(x: Tensor, **kw) -> Tensor:
    if kw:
        raise AttributeError(f"{_OUT_OF_SCOPE}: relu kwargs {sorted(kw)}")
    return _new(torch.relu(x._live().float()), x.dtype, x)


def typecast(x: Tensor, dtype, **kw) -> Tensor:
    if kw:
        raise AttributeError(f"{_OUT_OF_SCOPE}: typecast kwargs {sorted(kw)}")
    return _new(x._live().float(), _dtype_of(dtype, x.dtype), x)


def add(a: Tensor, b: Tensor, **kw) -> Tensor:
    if kw:
        raise AttributeError(f"{_OUT_OF_SCOPE}: add kwargs {sorted(kw)}")
    out_dt = float32 if float32 in (a.dtype, b.dtype) else bfloat16
    return _new(a._live().float() + b._live().float(), out_dt, a)


_CONV_KW = {"input_tensor", "weight_tensor", "bias_tensor", "device", "in_channels", "out_channels",
            "batch_size", "input_height", "input_width", "kernel_size", "stride", "padding",
            "return_weights_and_bias", "dtype", "compute_config", "conv_config"}


def conv2d(**kw):
    unknown = set(kw) - _CONV_KW
    if unknown:
        raise AttributeError(f"{_OUT_OF_SCOPE}: conv2d kwargs {sorted(unknown)}")
    x, w, b = kw["input_tensor"], kw["weight_tensor"], kw.get("bias_tensor")
    N, H, W = kw["batch_size"], kw["input_height"], kw["input_width"]
    cin, cout = kw["in_channels"], kw["out_channels"]
    xd = x._live().float()
    if tuple(xd.shape) != (1, 1, N * H * W, cin):
        raise ValueError(f"torch_ttnn.conv2d: input {tuple(xd.shape)} != flat (1, 1, {N}*{H}*{W}, {cin})")
    wd = w._live().float()
    if tuple(wd.shape[:2]) != (cout, cin) or tuple(wd.shape[2:]) != tuple(kw["kernel_size"]):
        raise ValueError(f"torch_ttnn.conv2d: weight {tuple(wd.shape)} vs ({cout}, {cin}, {kw['kernel_size']})")
    bd = b._live().float().reshape(-1) if b is not None else None
    y = F.conv2d(xd.reshape(N, H, W, cin).permute(0, 3, 1, 2), wd, bd,
                 stride=tuple(kw["stride"]), padding=tuple(kw["padding"]))
    cfg = kw.get("conv_config")
    act = getattr(cfg, "activation", None) if cfg is not None else None
    if act is not None:
        if getattr(act, "op_type", None) != UnaryOpType.RELU:
            raise AttributeError(f"{_OUT_OF_SCOPE}: conv2d activation {act!r}")
        y = torch.relu(y)
    Ho, Wo = y.shape[-2:]
    flat = y.permute(0, 2, 3, 1).reshape(1, 1, N * Ho * Wo, cout)
    out = Tensor(flat, _dtype_of(kw.get("dtype"), x.dtype), x.layout, True)
    if kw.get("return_weights_and_bias"):
        return out, (w, b)
    return out


def __getattr__(name: str):
    raise AttributeError(f"{_OUT_OF_SCOPE}: {name}")
