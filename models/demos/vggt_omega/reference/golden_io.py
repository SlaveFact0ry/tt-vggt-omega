"""Golden format: the single implementation of read/write for `golden/` (P-0 design section 5).

Layout under GOLDEN_ROOT:

    MANIFEST.json
    inputs/real/desert_road_f{idx:04d}.png
    inputs/<scene>/<i>_<name>[, <i>_<stem>_crop3x2.png]   scene images (copies; 3:2 crop when needed)
    {synthetic,real}/S{S}/fp32.pt       FP32_KEYS + "meta"
    {synthetic,real}/S{S}/shipped.pt    SHIPPED_KEYS + "meta"
    <scene>/S{S}/{fp32,shipped}.pt      the same, for the S values the scene offers
    targets.json
    bench/latency_3090.json
    hooks/<tag>/<kind>_S<S>_<precision>/<module>.pt

Kinds: the default KINDS (synthetic, real; S = 1..4 each) are what callers iterate;
additional real scenes (extract_golden --scene) are listed in MANIFEST.json["scenes"]
with the S values each offers (case S = the scene's first S images) and are used only
when named: kinds(), s_values(kind), scenes().

Every case file is one dict of fp32 CPU tensors plus "meta" (plain JSON-like
types only), saved with torch.save (zipfile format), so it loads with
weights_only=True and mmap=True. All token tensors are in UPSTREAM order
([special | patch]); consumers convert with omega_tables.to_port_order.

Paths follow the shared environment contract (design section 1):
OMEGA_GOLDEN, OMEGA_CKPT and OMEGA_UPSTREAM, each defaulting to a path
computed from this file. Pure torch; imports under both interpreters.
"""

import json
import os
import sys

import torch

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
GOLDEN_ROOT = os.environ.get("OMEGA_GOLDEN") or os.path.join(REPO_ROOT, "golden")
CKPT_PATH = os.environ.get("OMEGA_CKPT") or os.path.join(REPO_ROOT, "weights", "vggt_omega_1b_416_reproduce.pt")
UPSTREAM_PATH = os.environ.get("OMEGA_UPSTREAM") or os.path.join(REPO_ROOT, "vggt-omega")

KINDS = ("synthetic", "real")   # the default kinds, S = 1..4 each (scenes are not in here)
PRECISIONS = ("fp32", "shipped")
S_VALUES = (1, 2, 3, 4)

_DECLARED_SCENES = {}           # scene -> S values of a scene this process is writing (not yet in MANIFEST.json)

OUT_KEYS = ("pose_enc", "depth", "depth_conf", "camera_and_register_tokens")
FP32_KEYS = (
    "images",               # (1,S,3,336,512)  model input
    "bb_tokens_in",         # (S,677,1024)     pre-hook aggregator.patch_embed.blocks.0, args[0][0]
    "bb_out_prenorm",       # (S,677,1024)     pre-hook aggregator.patch_embed.norm, args[0]
    "bb_out_norm",          # (S,677,1024)     hook output of aggregator.patch_embed.norm
    "agg_tokens_in",        # (S,689,1024)     pre-hook aggregator.frame_blocks.0, args[0]
    "reg2_stage_in",        # (S,689,1024)     hook output of aggregator.frame_blocks.2
    "reg2_block_in",        # (1,S*17,1024)    pre-hook aggregator.inter_frame_blocks.2, args[0]
    "reg2_block_out",       # (1,S*17,1024)    hook output of aggregator.inter_frame_blocks.2
    "reg2_stage_out",       # (S,689,1024)     pre-hook aggregator.frame_blocks.3, args[0]
    "cache_04",             # (S,689,2048)     hook on aggregator: output[0][4][0]
    "cache_11",             # (S,689,2048)     output[0][11][0]
    "cache_17",             # (S,689,2048)     output[0][17][0]
    "cache_23",             # (S,689,2048)     output[0][23][0]
    "dense_fused",          # (S,256,84,128)   pre-hook dense_head.proj, args[0]
) + OUT_KEYS                # pose_enc (1,S,9), depth (1,S,336,512,1), depth_conf (1,S,336,512),
                            # camera_and_register_tokens (1,S,17,2048)
SHIPPED_KEYS = ("images",) + OUT_KEYS


def scenes() -> dict:
    """{scene kind: S values it offers} from MANIFEST.json["scenes"] (plus a scene declared by this
    process); {} when there is no manifest."""
    found = {}
    if os.path.isfile(os.path.join(GOLDEN_ROOT, "MANIFEST.json")):
        found = {name: tuple(rec["S_values"]) for name, rec in load_manifest().get("scenes", {}).items()}
    found.update(_DECLARED_SCENES)
    return found


def declare_scene(kind: str, s_values_offered) -> None:
    """Make `kind` a valid kind in this process before MANIFEST.json lists it (extract_golden --scene)."""
    _DECLARED_SCENES[kind] = tuple(s_values_offered)


def kinds() -> tuple:
    """Every kind golden offers: the default KINDS, then the scenes."""
    return KINDS + tuple(k for k in scenes() if k not in KINDS)


def s_values(kind: str) -> tuple:
    """The S values `kind` offers (S_VALUES for a default kind); ValueError for an unknown kind."""
    if kind in KINDS:
        return S_VALUES
    offered = scenes().get(kind)
    if offered is None:
        raise ValueError(f"kind must be one of {kinds()}, got {kind!r}")
    return offered


def _check(kind: str, S: int, precision: str) -> None:
    offered = s_values(kind)
    if S not in offered:
        raise ValueError(f"S must be one of {offered} for kind {kind!r}, got {S!r}")
    if precision not in PRECISIONS:
        raise ValueError(f"precision must be one of {PRECISIONS}, got {precision!r}")


def case_path(kind: str, S: int, precision: str = "fp32") -> str:
    _check(kind, S, precision)
    return os.path.join(GOLDEN_ROOT, kind, f"S{S}", f"{precision}.pt")


def save_case(kind, S, precision, tensors: dict, meta: dict) -> str:
    """Write one case file (fp32 CPU tensors + meta) atomically; returns its path."""
    path = case_path(kind, S, precision)
    expected = FP32_KEYS if precision == "fp32" else SHIPPED_KEYS
    if tuple(tensors) != expected:
        raise ValueError(f"{precision} keys must be {expected} in this order, got {tuple(tensors)}")
    payload = {}
    for k, t in tensors.items():
        if not isinstance(t, torch.Tensor):
            raise TypeError(f"{k}: expected a tensor, got {type(t)}")
        payload[k] = t.detach().to(device="cpu", dtype=torch.float32).contiguous()
    payload["meta"] = json.loads(json.dumps(meta))  # plain JSON types only (weights_only=True loadable)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    torch.save(payload, tmp)
    os.replace(tmp, path)
    return path


def load_case(kind, S, precision="fp32", keys=None, mmap=True) -> dict:
    """Load one case on the CPU with weights_only=True.

    keys=None returns every tensor plus "meta"; otherwise exactly the requested keys
    (include "meta" in keys to get it). Missing keys raise KeyError.
    """
    path = case_path(kind, S, precision)
    data = torch.load(path, map_location="cpu", weights_only=True, mmap=mmap)
    if keys is None:
        return data
    missing = [k for k in keys if k not in data]
    if missing:
        raise KeyError(f"{path} has no {missing}; available: {sorted(data)}")
    return {k: data[k] for k in keys}


def available(kind=None, S=None, precision="fp32") -> bool:
    """True if every selected case file exists (kind None = the default KINDS, S None = every S the kind
    offers); False for an S in S_VALUES that the named scene does not offer."""
    for k in KINDS if kind is None else (kind,):
        offered = s_values(k)
        if S is not None and S in S_VALUES and S not in offered:
            return False
        if not all(os.path.isfile(case_path(k, s, precision)) for s in (offered if S is None else (S,))):
            return False
    return True


def load_manifest() -> dict:
    with open(os.path.join(GOLDEN_ROOT, "MANIFEST.json")) as f:
        return json.load(f)


def add_paths() -> None:
    """Put REPO_ROOT and UPSTREAM_PATH on sys.path (shared environment contract)."""
    for p in (UPSTREAM_PATH, REPO_ROOT):
        if p not in sys.path:
            sys.path.insert(0, p)
