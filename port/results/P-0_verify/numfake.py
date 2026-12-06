"""Independent numeric fake ttnn (verifier-written). Exact fp32 math, no bf16 rounding, logical shapes only."""
import os, itertools, torch, torch.nn.functional as F
BF16 = os.environ.get('NF_BF16') == '1'
from types import SimpleNamespace
_addr = itertools.count(1)
class DT:
    def __init__(s, n): s.name = n
    def __repr__(s): return s.name
float32 = DT("float32"); bfloat16 = DT("bfloat16")
class L:
    def __init__(s, n): s.n = n
ROW_MAJOR_LAYOUT = L("RM"); TILE_LAYOUT = L("TILE")
DRAM_MEMORY_CONFIG = None
IS_FAKE = False   # exercise real-ttnn code paths (placeholder guard) where possible
class T:
    def __init__(s, d, dtype, layout=TILE_LAYOUT):
        d = d.float()
        if BF16 and dtype is bfloat16: d = d.bfloat16().float()
        s.d = d.contiguous(); s.dtype = dtype; s.layout = layout; s.freed = False; s.addr = next(_addr)
    @property
    def shape(s):
        assert not s.freed, "use after free"
        return s.d.shape
    @property
    def padded_shape(s): return s.d.shape
    def is_sharded(s): return False
    def buffer_address(s):
        assert not s.freed; return s.addr
def _d(x):
    if isinstance(x, T):
        assert not x.freed, "use after free"; return x.d
    return x
def from_torch(t, dtype=None, layout=None, device=None, **kw):
    return T(t, dtype or float32, layout or ROW_MAJOR_LAYOUT)
def to_torch(t): return _d(t).clone()
def deallocate(t): _d(t); t.freed = True
def synchronize_device(d): pass
def typecast(x, dt, **kw): return T(_d(x), dt)
def clone(x, **kw): return T(_d(x), x.dtype)
def tilize_with_zero_padding(x, **kw): return T(_d(x), x.dtype, TILE_LAYOUT)
def to_layout(x, l, **kw): return T(_d(x), x.dtype, l)
def _dt(a, b=None):
    return float32 if any(isinstance(t, T) and t.dtype is float32 for t in (a, b)) else bfloat16
def add(a, b, **kw): return T(_d(a) + _d(b), _dt(a, b))
def subtract(a, b, **kw): return T(_d(a) - _d(b), _dt(a, b))
def multiply(a, b, **kw): return T(_d(a) * _d(b), _dt(a, b))
def relu(x, **kw): return T(torch.relu(_d(x)), x.dtype)
def gelu(x, **kw):
    assert not kw, kw   # default = exact (fast_and_approximate_mode=False in pinned tree)
    return T(F.gelu(_d(x)), x.dtype)
def layer_norm(x, weight=None, bias=None, epsilon=1e-5, compute_kernel_config=None, **kw):
    d = _d(x); C = d.shape[-1]
    w = _d(weight).reshape(-1) if weight is not None else None
    b = _d(bias).reshape(-1) if bias is not None else None
    return T(F.layer_norm(d, (C,), w, b, epsilon), x.dtype)
def linear(h, w, bias=None, compute_kernel_config=None, dtype=None, **kw):
    y = _d(h) @ _d(w)
    if bias is not None: y = y + _d(bias).reshape(-1)
    return T(y, dtype or h.dtype)
def matmul(a, b, compute_kernel_config=None, dtype=None, **kw):
    A, B = _d(a), _d(b)
    assert A.dim() == B.dim() and A.shape[:-2] == B.shape[:-2], ("batch mismatch", A.shape, B.shape)
    return T(A @ B, dtype or a.dtype)
def softmax(x, dim=-1, compute_kernel_config=None, **kw): return T(torch.softmax(_d(x), dim), x.dtype)
def permute(x, p): return T(_d(x).permute(*p), x.dtype)
def Shape(s): return tuple(s)
def reshape(x, shape, padded=None, pad_value=None, **kw):
    return T(_d(x).reshape(tuple(shape)), x.dtype, x.layout)
def slice(x, starts, ends, step=None, pad_value=None, **kw):
    d = _d(x); idx = tuple(builtins_slice(s, e) for s, e in zip(starts, ends)); return T(d[idx], x.dtype)
import builtins; builtins_slice = builtins.slice
def concat(ts, dim, **kw): return T(torch.cat([_d(t) for t in ts], dim=dim), ts[0].dtype)
class _Exp:
    @staticmethod
    def nlp_create_qkv_heads(x, num_heads, num_kv_heads, transpose_k_heads=False, **kw):
        d = _d(x); B, one, N, W = d.shape; H = num_heads; Dh = W // (3 * H); assert one == 1 and num_kv_heads == H
        q, k, v = d.reshape(B, N, 3, H, Dh).permute(2, 0, 3, 1, 4)
        if transpose_k_heads: k = k.transpose(-1, -2)
        return T(q, x.dtype), T(k, x.dtype), T(v, x.dtype)
    @staticmethod
    def nlp_concat_heads(x, **kw):
        d = _d(x); B, H, N, Dh = d.shape
        return T(d.transpose(1, 2).reshape(B, 1, N, H * Dh), x.dtype)
    @staticmethod
    def rotary_embedding(x, cos, sin, *a, **kw):
        d = _d(x); h = d.shape[-1] // 2
        rot = torch.cat([-d[..., h:], d[..., :h]], dim=-1)
        return T(d * _d(cos) + rot * _d(sin), x.dtype)
experimental = _Exp()
def conv2d(**kw):
    x, w, b = kw["input_tensor"], kw["weight_tensor"], kw.get("bias_tensor")
    N, H, W = kw["batch_size"], kw["input_height"], kw["input_width"]; cin, cout = kw["in_channels"], kw["out_channels"]
    xd = _d(x); assert tuple(xd.shape) == (1, 1, N * H * W, cin), xd.shape
    y = F.conv2d(xd.reshape(N, H, W, cin).permute(0, 3, 1, 2), _d(w), _d(b).reshape(-1) if b is not None else None,
                 stride=tuple(kw["stride"]), padding=tuple(kw["padding"]))
    cfg = kw.get("conv_config")
    if cfg is not None and getattr(cfg, "activation", None) is not None: y = torch.relu(y)
    Ho, Wo = y.shape[-2:]
    out = T(y.permute(0, 2, 3, 1).reshape(1, 1, N * Ho * Wo, cout), kw.get("dtype") or x.dtype, x.layout)
    return (out, (w, b)) if kw.get("return_weights_and_bias") else out
def conv_transpose2d(**kw):
    x, w, b = kw["input_tensor"], kw["weight_tensor"], kw.get("bias_tensor")
    N, H, W = kw["batch_size"], kw["input_height"], kw["input_width"]; cin, cout = kw["in_channels"], kw["out_channels"]
    xd = _d(x); assert tuple(xd.shape) == (1, 1, N * H * W, cin), xd.shape
    y = F.conv_transpose2d(xd.reshape(N, H, W, cin).permute(0, 3, 1, 2), _d(w), _d(b).reshape(-1) if b is not None else None,
                           stride=tuple(kw["stride"]), padding=tuple(kw["padding"]))
    Ho, Wo = y.shape[-2:]
    out = T(y.permute(0, 2, 3, 1).reshape(1, 1, N * Ho * Wo, cout), kw.get("dtype") or x.dtype, x.layout)
    return (out, (w, b)) if kw.get("return_weights_and_bias") else out
class MathFidelity: HiFi2 = HiFi4 = 0
class UnaryOpType: RELU = "relu"
def UnaryWithParam(op, *p): return SimpleNamespace(op_type=op)
def Conv2dConfig(activation=None, **kw): return SimpleNamespace(activation=activation)
def init_device_compute_kernel_config(arch, **kw): return SimpleNamespace(**kw)
class FakeDevice:
    def arch(self): return "fake"
    def compute_with_storage_grid_size(self): return SimpleNamespace(x=8, y=8)
