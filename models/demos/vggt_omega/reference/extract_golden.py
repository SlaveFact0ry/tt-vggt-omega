"""P-0 golden on the RTX 3090: inputs, fp32 save points, shipped outputs, target line, self-checks.

Pattern from probe/ref/t4_bench.py (model build, precision modes, sequential video reading).
Design: P-0 design section 5 plus the coordinator amendments (bb_out_prenorm, explicit mode="balanced").

    cd ~/tt-vggt-omega && PYTHONDONTWRITEBYTECODE=1 .venv-gpu/bin/python \
        -m models.demos.vggt_omega.reference.extract_golden [--video V --frame-start 120 --frame-step 18]

Writes under $OMEGA_GOLDEN (default R/golden): inputs/real/*.png, {synthetic,real}/S{1..4}/{fp32,shipped}.pt,
targets.json, MANIFEST.json. Exits non-zero if any self-check fails.

    ... -m models.demos.vggt_omega.reference.extract_golden --targets-only

recomputes only targets.json from the saved {fp32,shipped}.pt case files (no model, no GPU, no other file
written). targets.json holds, per case and output, the float32 `pcc` and the float64 `pcc64` (target-line
comparisons are judged in float64 since the user decision of 2026-12-06, port/LOG.md 18:53 item 6) and the
minimum over the 8 cases of each.
"""

import argparse
import datetime
import glob
import hashlib
import json
import os
import subprocess
import sys
import warnings
from collections import OrderedDict

if __package__ in (None, ""):  # run as a file: put the repo root on sys.path
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 4)))

import torch

from models.demos.vggt_omega import metrics
from models.demos.vggt_omega.reference import golden_io as gio

gio.add_paths()

CKPT_SHA256 = "e900833330eb0e570e10543e6108d0dd704fa7c8dbc32738a645987875298896"
IMG_H, IMG_W = 336, 512
IMAGE_RESOLUTION = 416      # load_and_preprocess_images(image_resolution=416), CONTEX section 8 P-0.3
PREPROCESS_MODE = "balanced"
PATCH = 16

# Real input: the user keeps this scene (2026-12-06) and wants two or three more scenes added before P-4
# (not yet chosen). Change here or on the CLI.
REAL_VIDEO = os.path.join(gio.UPSTREAM_PATH, "examples", "desert_road.mp4")
REAL_FRAME_START = 120
REAL_FRAME_STEP = 18        # 18 frames = 0.751 s at 23.976 fps; frames nested across S
REAL_CROP_ASPECT = (3, 2)   # width : height of the centre crop (gives 336 x 512 in balanced mode)

SYNTHETIC_RECIPE = "torch.manual_seed(0); torch.rand(1, S, 3, 336, 512)"

BB_N_SPECIAL, AGG_N_SPECIAL = 5, 17
CACHE_LAYERS = (4, 11, 17, 23)
RECOMPUTE_TOL = 1e-4

# ----------------------------------------------------------------------------
# environment, model, precision modes (as t4_bench)
# ----------------------------------------------------------------------------
DEFAULT_TF32 = {"matmul": torch.backends.cuda.matmul.allow_tf32, "cudnn": torch.backends.cudnn.allow_tf32}


def set_mode(model, mode: str) -> None:
    if mode == "shipped":
        model.autocast = True
        torch.backends.cuda.matmul.allow_tf32 = DEFAULT_TF32["matmul"]
        torch.backends.cudnn.allow_tf32 = DEFAULT_TF32["cudnn"]
    elif mode == "fp32":
        model.autocast = False
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
    else:
        raise ValueError(mode)


def tf32_state() -> dict:
    return {"matmul.allow_tf32": torch.backends.cuda.matmul.allow_tf32,
            "cudnn.allow_tf32": torch.backends.cudnn.allow_tf32,
            "cudnn.conv.fp32_precision": torch.backends.cudnn.conv.fp32_precision}


def mode_description(mode: str) -> str:
    if mode == "shipped":
        return ("as shipped: model.autocast=True (aggregator under CUDA autocast bf16, heads fp32), "
                f"process-default TF32 {DEFAULT_TF32}")
    return "full fp32: model.autocast=False, matmul.allow_tf32=False, cudnn.allow_tf32=False"


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 24), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_checkpoint(ckpt: str) -> str:
    digest = sha256_file(ckpt)
    if digest != CKPT_SHA256:
        raise SystemExit(f"checkpoint sha256 mismatch: {digest} != {CKPT_SHA256} ({ckpt})")
    return digest


def build_model(ckpt: str, device: str = "cuda"):
    """VGGTOmega() with a strict load of the checkpoint, eval, on `device` (t4_bench.build_model)."""
    from vggt_omega.models import VGGTOmega

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = VGGTOmega()
    state = torch.load(ckpt, map_location="cpu", weights_only=True)
    result = model.load_state_dict(state, strict=True)
    assert not result.missing_keys and not result.unexpected_keys
    del state
    return model.eval().to(device)


def env_info() -> dict:
    return OrderedDict(
        torch=torch.__version__, cuda=torch.version.cuda, cudnn=torch.backends.cudnn.version(),
        device=torch.cuda.get_device_name(0), capability=list(torch.cuda.get_device_capability(0)),
        bf16_supported=torch.cuda.is_bf16_supported(), default_tf32=dict(DEFAULT_TF32),
        cudnn_benchmark=torch.backends.cudnn.benchmark,
        sdp_backends={"flash": torch.backends.cuda.flash_sdp_enabled(),
                      "mem_efficient": torch.backends.cuda.mem_efficient_sdp_enabled(),
                      "cudnn": torch.backends.cuda.cudnn_sdp_enabled(),
                      "math": torch.backends.cuda.math_sdp_enabled()},
    )


def now() -> str:
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def upstream_commit() -> str:
    try:
        return subprocess.run(["git", "-C", gio.UPSTREAM_PATH, "rev-parse", "HEAD"], capture_output=True,
                              text=True, timeout=30).stdout.strip()
    except Exception as e:  # informational only
        return f"unknown ({e})"


# ----------------------------------------------------------------------------
# inputs
# ----------------------------------------------------------------------------
def synthetic_images(S: int) -> torch.Tensor:
    torch.manual_seed(0)
    return torch.rand(1, S, 3, IMG_H, IMG_W)


def real_frame_indices(S: int, start: int = REAL_FRAME_START, step: int = REAL_FRAME_STEP) -> list:
    return [start + step * k for k in range(S)]


def centre_crop_box(w: int, h: int, aspect=REAL_CROP_ASPECT) -> tuple:
    aw, ah = aspect
    if w * ah >= h * aw:  # too wide: crop the width
        cw = int(round(h * aw / ah))
        left = (w - cw) // 2
        return (left, 0, left + cw, h)
    ch = int(round(w * ah / aw))
    top = (h - ch) // 2
    return (0, top, w, top + ch)


def png_path(video: str, idx: int) -> str:
    stem = os.path.splitext(os.path.basename(video))[0]
    return os.path.join(gio.GOLDEN_ROOT, "inputs", "real", f"{stem}_f{idx:04d}.png")


def write_real_pngs(video: str, indices: list) -> dict:
    """Read the video sequentially (no seeking, as t4_bench.video_frames), BGR->RGB, 3:2 centre crop, lossless PNG."""
    import cv2
    from PIL import Image

    wanted = set(indices)
    cap = cv2.VideoCapture(video)
    if not cap.isOpened():
        raise RuntimeError(f"could not open {video}")
    info = OrderedDict(video=video, fps=cap.get(cv2.CAP_PROP_FPS),
                       frame_count_property=int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
                       width=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), height=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
    paths, i = OrderedDict(), 0
    os.makedirs(os.path.dirname(png_path(video, 0)), exist_ok=True)
    while len(paths) < len(wanted):
        ok, bgr = cap.read()
        if not ok:
            raise RuntimeError(f"could not read frame {i} of {video}")
        if i in wanted:
            img = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
            box = centre_crop_box(*img.size)
            info["crop_box"] = list(box)
            info["crop_size"] = [box[2] - box[0], box[3] - box[1]]
            p = png_path(video, i)
            img.crop(box).save(p, format="PNG")
            paths[i] = p
        i += 1
    cap.release()
    info["png"] = OrderedDict((str(k), {"path": os.path.relpath(p, gio.GOLDEN_ROOT), "sha256": sha256_file(p)})
                              for k, p in sorted(paths.items()))
    return info, [paths[k] for k in indices]


def preprocess(paths: list) -> torch.Tensor:
    from vggt_omega.utils.load_fn import load_and_preprocess_images

    x = load_and_preprocess_images(paths, mode=PREPROCESS_MODE, image_resolution=IMAGE_RESOLUTION, patch_size=PATCH)
    S = len(paths)
    assert tuple(x.shape) == (S, 3, IMG_H, IMG_W), f"preprocessed shape {tuple(x.shape)} != {(S, 3, IMG_H, IMG_W)}"
    return x[None]


def real_images(S: int, video: str = REAL_VIDEO, start: int = REAL_FRAME_START, step: int = REAL_FRAME_STEP):
    """(1,S,3,336,512) from the PNG crops, plus the video/crop info."""
    indices = real_frame_indices(S, start, step)
    info, paths = write_real_pngs(video, indices)
    return preprocess(paths), indices, info, paths


def build_inputs(video: str = REAL_VIDEO, start: int = REAL_FRAME_START, step: int = REAL_FRAME_STEP):
    """{kind: {S: (1,S,3,336,512)}} plus the real-input record for MANIFEST.

    Real frames are nested across S: the S-frame input is the first S frames of the S=4 set. This is
    asserted equal to preprocessing only those S PNGs (the preprocessing is per image).
    """
    from vggt_omega.utils.load_fn import load_and_preprocess_images

    S_max = max(gio.S_VALUES)
    real_all, indices, info, paths = real_images(S_max, video, start, step)
    inputs = {"synthetic": {S: synthetic_images(S) for S in gio.S_VALUES},
              "real": {S: real_all[:, :S].contiguous() for S in gio.S_VALUES}}
    for S in gio.S_VALUES:
        assert torch.equal(inputs["real"][S], preprocess(paths[:S])), f"real S={S} is not the first S frames"
    default_mode = load_and_preprocess_images(paths, image_resolution=IMAGE_RESOLUTION)
    record = OrderedDict(
        video=os.path.relpath(video, gio.REPO_ROOT) if video.startswith(gio.REPO_ROOT) else video,
        video_info={k: v for k, v in info.items() if k not in ("video", "png")},
        frame_indices=indices,
        frame_rule=f"idx = {start} + {step} * k, k = 0..S-1 (nested across S)",
        seconds_between_frames=step / info["fps"] if info["fps"] else None,
        crop=f"centre crop to {REAL_CROP_ASPECT[0]}:{REAL_CROP_ASPECT[1]} (w:h), PIL crop box {info.get('crop_box')}",
        png=info["png"],
        preprocessing=(f"load_and_preprocess_images(paths, mode={PREPROCESS_MODE!r}, "
                       f"image_resolution={IMAGE_RESOLUTION}, patch_size={PATCH}) -> [None]"),
        preprocessed_shape=list(real_all.shape[1:]),
        default_mode_call=f"load_and_preprocess_images(paths, image_resolution={IMAGE_RESOLUTION}) (mode left at default)",
        default_mode_shape=list(default_mode.shape),
        default_mode_equals_balanced=bool(torch.equal(default_mode, real_all[0])),
        neighbour_mean_abs_diff=[float((real_all[0, k + 1] - real_all[0, k]).abs().mean()) for k in range(S_max - 1)],
    )
    return inputs, record


# ----------------------------------------------------------------------------
# fp32 save points (hooks registered on the fp32 run only)
# ----------------------------------------------------------------------------
def _cpu32(t: torch.Tensor) -> torch.Tensor:
    return t.detach().to(device="cpu", dtype=torch.float32, copy=True)


class Capture:
    """Registers the save-point hooks of design section 5 (plus bb_out_prenorm); remove() takes them off."""

    def __init__(self, model):
        self.saved = OrderedDict()
        self.handles = []
        agg, pe = model.aggregator, model.aggregator.patch_embed

        def put(key, t):
            assert key not in self.saved, f"save point {key} hit twice in one forward"
            self.saved[key] = _cpu32(t)

        def pre(key, pick):
            def hook(module, args):
                put(key, pick(args))
            return hook

        def post(key, pick):
            def hook(module, args, output):
                put(key, pick(output))
            return hook

        def agg_hook(module, args, output):
            for i in CACHE_LAYERS:
                put(f"cache_{i:02d}", output[0][i][0])

        H = self.handles
        H.append(pe.blocks[0].register_forward_pre_hook(pre("bb_tokens_in", lambda a: a[0][0])))
        H.append(pe.norm.register_forward_pre_hook(pre("bb_out_prenorm", lambda a: a[0])))
        H.append(pe.norm.register_forward_hook(post("bb_out_norm", lambda o: o)))
        H.append(pe.register_forward_hook(post("_x_norm_patchtokens", lambda o: o["x_norm_patchtokens"])))
        H.append(agg.frame_blocks[0].register_forward_pre_hook(pre("agg_tokens_in", lambda a: a[0])))
        H.append(agg.frame_blocks[2].register_forward_hook(post("reg2_stage_in", lambda o: o)))
        H.append(agg.inter_frame_blocks[2].register_forward_pre_hook(pre("reg2_block_in", lambda a: a[0])))
        H.append(agg.inter_frame_blocks[2].register_forward_hook(post("reg2_block_out", lambda o: o)))
        H.append(agg.frame_blocks[3].register_forward_pre_hook(pre("reg2_stage_out", lambda a: a[0])))
        H.append(agg.register_forward_hook(agg_hook))
        H.append(model.dense_head.proj.register_forward_pre_hook(pre("dense_fused", lambda a: a[0])))

    def remove(self):
        for h in self.handles:
            h.remove()
        self.handles = []


def expected_shapes(S: int) -> dict:
    return OrderedDict(
        images=(1, S, 3, IMG_H, IMG_W),
        bb_tokens_in=(S, 677, 1024), bb_out_prenorm=(S, 677, 1024), bb_out_norm=(S, 677, 1024),
        agg_tokens_in=(S, 689, 1024), reg2_stage_in=(S, 689, 1024),
        reg2_block_in=(1, S * 17, 1024), reg2_block_out=(1, S * 17, 1024), reg2_stage_out=(S, 689, 1024),
        cache_04=(S, 689, 2048), cache_11=(S, 689, 2048), cache_17=(S, 689, 2048), cache_23=(S, 689, 2048),
        dense_fused=(S, 256, 84, 128),
        pose_enc=(1, S, 9), depth=(1, S, IMG_H, IMG_W, 1), depth_conf=(1, S, IMG_H, IMG_W),
        camera_and_register_tokens=(1, S, 17, 2048),
    )


def run_fp32(model, x_cpu):
    """One fp32 forward with the save-point hooks; returns (tensors in FP32_KEYS order, x_norm_patchtokens)."""
    set_mode(model, "fp32")
    cap = Capture(model)
    try:
        out = model(x_cpu.cuda())
    finally:
        cap.remove()
    torch.cuda.synchronize()
    saved = cap.saved
    xnp = saved.pop("_x_norm_patchtokens")
    saved["images"] = x_cpu.float().clone()
    for k in gio.OUT_KEYS:
        saved[k] = _cpu32(out[k])
    return OrderedDict((k, saved[k]) for k in gio.FP32_KEYS), xnp


def run_shipped(model, x_cpu):
    set_mode(model, "shipped")
    out = model(x_cpu.cuda())
    torch.cuda.synchronize()
    tensors = OrderedDict(images=x_cpu.float().clone())
    dtypes = OrderedDict()
    for k in gio.OUT_KEYS:
        tensors[k] = _cpu32(out[k])
        dtypes[k] = str(out[k].dtype)
    return tensors, dtypes


# ----------------------------------------------------------------------------
# self-checks
# ----------------------------------------------------------------------------
class Checks:
    def __init__(self):
        self.items = []

    def bitwise(self, case, name, a, b):
        same = a.shape == b.shape and torch.equal(a, b)
        diff = float((a.float() - b.float()).abs().max()) if a.shape == b.shape else None
        self.items.append(OrderedDict(case=case, check=name, kind="bitwise", passed=bool(same), max_abs_diff=diff))

    def at_most(self, case, name, value, limit):
        self.items.append(OrderedDict(case=case, check=name, kind="max_abs<=", value=value, limit=limit,
                                      passed=bool(value <= limit)))

    def true(self, case, name, ok, detail=None):
        self.items.append(OrderedDict(case=case, check=name, kind="assert", passed=bool(ok), detail=detail))

    @property
    def failed(self):
        return [c for c in self.items if not c["passed"]]


def special_tables(agg, S: int) -> torch.Tensor:
    """(S,17,1024) camera + register tokens exactly as Aggregator.forward builds them (fp32, CPU)."""
    from vggt_omega.models.aggregator import slice_expand_and_flatten

    cam = slice_expand_and_flatten(agg.camera_token, 1, S)
    reg = slice_expand_and_flatten(agg.register_token, 1, S)
    return _cpu32(torch.cat([cam, reg], dim=1))


def check_fp32_case(checks, case, model, t, xnp, S):
    agg = model.aggregator
    shapes = expected_shapes(S)
    bad = {k: list(t[k].shape) for k in shapes if tuple(t[k].shape) != shapes[k]}
    checks.true(case, "all save-point shapes as designed", not bad, detail=bad or None)
    nonfinite = [k for k in t if not bool(torch.isfinite(t[k]).all())]
    checks.true(case, "all save points finite", not nonfinite, detail=nonfinite or None)
    checks.bitwise(case, "bb_out_norm[:, 5:] == x_norm_patchtokens", t["bb_out_norm"][:, BB_N_SPECIAL:], xnp)
    with torch.inference_mode():
        renorm = _cpu32(agg.patch_embed.norm(t["bb_out_prenorm"].cuda()))
    checks.bitwise(case, "patch_embed.norm(bb_out_prenorm) == bb_out_norm (cuda fp32)", renorm, t["bb_out_norm"])
    checks.bitwise(case, "agg_tokens_in[:, 17:] == bb_out_norm[:, 5:]",
                   t["agg_tokens_in"][:, AGG_N_SPECIAL:], t["bb_out_norm"][:, BB_N_SPECIAL:])
    checks.bitwise(case, "agg_tokens_in[:, :17] == camera/register tables",
                   t["agg_tokens_in"][:, :AGG_N_SPECIAL], special_tables(agg, S))
    checks.bitwise(case, "reg2_block_in == reg2_stage_in[:, :17] gathered",
                   t["reg2_block_in"], t["reg2_stage_in"][:, :AGG_N_SPECIAL].reshape(1, S * AGG_N_SPECIAL, -1))
    checks.bitwise(case, "reg2_stage_out[:, :17].reshape(1, S*17, -1) == reg2_block_out",
                   t["reg2_stage_out"][:, :AGG_N_SPECIAL].reshape(1, S * AGG_N_SPECIAL, -1), t["reg2_block_out"])
    checks.bitwise(case, "reg2_stage_out[:, 17:] == reg2_stage_in[:, 17:]",
                   t["reg2_stage_out"][:, AGG_N_SPECIAL:], t["reg2_stage_in"][:, AGG_N_SPECIAL:])
    checks.bitwise(case, "cache_23[:, :17] == camera_and_register_tokens[0]",
                   t["cache_23"][:, :AGG_N_SPECIAL], t["camera_and_register_tokens"][0])
    with torch.inference_mode():
        rerun = _cpu32(agg.inter_frame_blocks[2](t["reg2_block_in"].cuda(), None))
    checks.at_most(case, "inter_frame_blocks[2](reg2_block_in) vs reg2_block_out",
                   float((rerun - t["reg2_block_out"]).abs().max()), RECOMPUTE_TOL)


# ----------------------------------------------------------------------------
# target line (targets.json)
# ----------------------------------------------------------------------------
TARGET_METRICS = (("pcc", ""), ("pcc64", "_pcc64"))   # (entry key, suffix of the min / argmin keys)


def target_entry(shipped: torch.Tensor, fp32: torch.Tensor) -> OrderedDict:
    """One output of one case: shipped vs fp32 in float32 (`pcc`) and float64 (`pcc64`), and max |diff|."""
    return OrderedDict(pcc=metrics.pcc(shipped, fp32), pcc64=metrics.pcc64(shipped, fp32),
                       max_abs=float((shipped - fp32).abs().max()))


def targets_document(targets: OrderedDict) -> OrderedDict:
    """targets.json: the per-case entries, then the minimum (and its case) over the 8 cases per metric."""
    doc = OrderedDict(targets)
    for metric, suffix in TARGET_METRICS:
        min_over, argmin = OrderedDict(), OrderedDict()
        for k in gio.OUT_KEYS:
            case, v = min(((f"{kind}/S{S}", targets[kind][str(S)][k][metric]) for kind in gio.KINDS
                           for S in gio.S_VALUES), key=lambda cv: cv[1])
            min_over[k], argmin[k] = v, case
        doc["min_over_cases" + suffix] = min_over
        doc["argmin_over_cases" + suffix] = argmin
    doc["definition"] = ("pcc = metrics.pcc(shipped, fp32) = tt-vggt test_vggt.py:46-53 pcc (float32, mean-centred); "
                         "pcc64 = metrics.pcc64(shipped, fp32) (float64, mean-centred); max_abs = max |shipped - fp32|; "
                         "min_over_cases / argmin_over_cases = minimum of pcc over the 8 cases (float32, kept as "
                         "before); min_over_cases_pcc64 / argmin_over_cases_pcc64 = minimum of pcc64 = the target "
                         "line at 336x512 (CONTEX section 5), judged in float64 since the user decision of "
                         "2026-12-06 (port/LOG.md 18:53 item 6); the mandatory line 0.99 stays on float32 pcc")
    doc["modes"] = {"shipped": mode_description("shipped"), "fp32": mode_description("fp32")}
    return doc


def write_targets(doc: OrderedDict) -> str:
    path = os.path.join(gio.GOLDEN_ROOT, "targets.json")
    with open(path, "w") as f:
        json.dump(doc, f, indent=1)
    return path


def targets_only() -> int:
    """Recompute targets.json from the saved case files; nothing else is read or written."""
    print(f"extract_golden --targets-only start {now()}; golden root {gio.GOLDEN_ROOT}", flush=True)
    targets = OrderedDict((kind, OrderedDict()) for kind in gio.KINDS)
    for kind in gio.KINDS:
        for S in gio.S_VALUES:
            fp32 = gio.load_case(kind, S, "fp32", keys=gio.OUT_KEYS)
            shipped = gio.load_case(kind, S, "shipped", keys=gio.OUT_KEYS)
            targets[kind][str(S)] = OrderedDict((k, target_entry(shipped[k], fp32[k])) for k in gio.OUT_KEYS)
            for k, v in targets[kind][str(S)].items():
                print(f"{kind}/S{S} {k:28s} pcc {v['pcc']:.8f} pcc64 {v['pcc64']:.8f} max_abs {v['max_abs']:.5f}")
    doc = targets_document(targets)
    path = write_targets(doc)
    for metric, suffix in TARGET_METRICS:
        print(f"target line {metric} (min over 8 cases): {json.dumps(doc['min_over_cases' + suffix])} "
              f"at {json.dumps(doc['argmin_over_cases' + suffix])}")
    print(f"wrote {path}; extract_golden --targets-only end {now()}")
    return 0


def roundtrip(checks, case, kind, S, precision, tensors):
    loaded = gio.load_case(kind, S, precision)
    keys_ok = [k for k in loaded if k != "meta"] == list(tensors)
    same = keys_ok and all(torch.equal(loaded[k], tensors[k]) for k in tensors)
    checks.true(case, f"golden_io.load_case({precision}) round-trip (weights_only=True, mmap) bit-identical",
                same, detail=None if keys_ok else [k for k in loaded])


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ckpt", default=gio.CKPT_PATH)
    parser.add_argument("--video", default=REAL_VIDEO)
    parser.add_argument("--frame-start", type=int, default=REAL_FRAME_START)
    parser.add_argument("--frame-step", type=int, default=REAL_FRAME_STEP)
    parser.add_argument("--targets-only", action="store_true",
                        help="recompute targets.json from the saved golden case files (no model, no GPU) and exit")
    args = parser.parse_args()
    if args.targets_only:
        return targets_only()

    started = now()
    print(f"extract_golden start {started}; golden root {gio.GOLDEN_ROOT}", flush=True)
    checks = Checks()

    # inputs (stale PNGs from an earlier frame choice are removed first)
    keep = {png_path(args.video, i) for i in real_frame_indices(max(gio.S_VALUES), args.frame_start, args.frame_step)}
    stale = [p for p in glob.glob(os.path.join(gio.GOLDEN_ROOT, "inputs", "real", "*.png")) if p not in keep]
    for p in stale:
        os.remove(p)
    inputs, real_record = build_inputs(args.video, args.frame_start, args.frame_step)
    real_record["stale_pngs_removed"] = [os.path.relpath(p, gio.GOLDEN_ROOT) for p in stale]
    checks.true("real", "preprocessed real shape == (S, 3, 336, 512) with mode='balanced'",
                real_record["preprocessed_shape"] == [max(gio.S_VALUES), 3, IMG_H, IMG_W],
                detail=real_record["preprocessed_shape"])
    checks.true("real", "neighbouring real frames differ (mean |diff| > 0)",
                all(v > 0 for v in real_record["neighbour_mean_abs_diff"]), detail=real_record["neighbour_mean_abs_diff"])
    print(f"real input: {json.dumps(real_record, default=str)}", flush=True)

    sha = verify_checkpoint(args.ckpt)
    checks.true("checkpoint", "sha256 == e9008333...8896 (full)", sha == CKPT_SHA256, detail=sha)
    model = build_model(args.ckpt)
    env = env_info()

    files = OrderedDict()
    targets = OrderedDict((kind, OrderedDict()) for kind in gio.KINDS)
    runtorun = OrderedDict()
    base_meta = OrderedDict(checkpoint=os.path.basename(args.ckpt), checkpoint_sha256=sha,
                            upstream="vggt-omega @" + upstream_commit()[:7], device=env["device"],
                            token_order="upstream [special | patch]; convert with omega_tables.to_port_order",
                            created_by="models/demos/vggt_omega/reference/extract_golden.py")
    with torch.inference_mode():
        for kind in gio.KINDS:
            for S in gio.S_VALUES:
                case = f"{kind}/S{S}"
                x_cpu = inputs[kind][S]
                source = (SYNTHETIC_RECIPE if kind == "synthetic" else
                          f"{real_record['video']} frames {real_record['frame_indices'][:S]}, "
                          f"{real_record['crop']}, {real_record['preprocessing']}")

                fp32, xnp = run_fp32(model, x_cpu)
                fp32_tf32 = tf32_state()
                check_fp32_case(checks, case, model, fp32, xnp, S)
                if S == 1:
                    again, _ = run_fp32(model, x_cpu)
                    runtorun[case] = OrderedDict((k, float((again[k] - fp32[k]).abs().max())) for k in fp32)
                    del again

                shipped, shipped_dtypes = run_shipped(model, x_cpu)
                shipped_tf32 = tf32_state()
                checks.bitwise(case, "shipped images == fp32 images", shipped["images"], fp32["images"])

                meta = OrderedDict(base_meta, kind=kind, S=S, source=source)
                p32 = gio.save_case(kind, S, "fp32", fp32, OrderedDict(
                    meta, precision="fp32", mode=mode_description("fp32"), tf32_state=fp32_tf32, created=now()))
                psh = gio.save_case(kind, S, "shipped", shipped, OrderedDict(
                    meta, precision="shipped", mode=mode_description("shipped"), tf32_state=shipped_tf32,
                    output_dtypes_before_float=shipped_dtypes, created=now()))
                roundtrip(checks, case, kind, S, "fp32", fp32)
                roundtrip(checks, case, kind, S, "shipped", shipped)

                targets[kind][str(S)] = OrderedDict((k, target_entry(shipped[k], fp32[k])) for k in gio.OUT_KEYS)
                for p, t in ((p32, fp32), (psh, shipped)):
                    files[os.path.relpath(p, gio.GOLDEN_ROOT)] = OrderedDict(
                        bytes=os.path.getsize(p), sha256=sha256_file(p),
                        tensors=OrderedDict((k, list(v.shape)) for k, v in t.items()))
                print(f"{case}: pcc(shipped, fp32) "
                      f"{ {k: round(v['pcc'], 6) for k, v in targets[kind][str(S)].items()} }; "
                      f"failed checks so far {len(checks.failed)}", flush=True)
                del fp32, shipped, xnp

    targets_doc = targets_document(targets)
    write_targets(targets_doc)

    finished = now()
    manifest = OrderedDict(
        created_by="models/demos/vggt_omega/reference/extract_golden.py", started=started, finished=finished,
        env=env, checkpoint=OrderedDict(path=os.path.relpath(args.ckpt, gio.REPO_ROOT)
                                        if args.ckpt.startswith(gio.REPO_ROOT) else args.ckpt, sha256=sha),
        upstream=OrderedDict(path=os.path.relpath(gio.UPSTREAM_PATH, gio.REPO_ROOT), commit=upstream_commit()),
        modes={"fp32": mode_description("fp32"), "shipped": mode_description("shipped"),
               "both": "torch.inference_mode(); hooks registered on the fp32 run only"},
        inputs=OrderedDict(synthetic=SYNTHETIC_RECIPE + " (generated separately for each S)", real=real_record),
        token_order="upstream [special | patch] in every file; consumers convert with omega_tables.to_port_order",
        save_points=OrderedDict(
            images="model input (1,S,3,336,512)",
            bb_tokens_in="forward pre-hook aggregator.patch_embed.blocks.0, args[0][0] (blocks take a list)",
            bb_out_prenorm="forward pre-hook aggregator.patch_embed.norm, args[0] (last backbone block output, "
                           "input of the final LN; coordinator amendment)",
            bb_out_norm="forward hook output of aggregator.patch_embed.norm (final LN of all 677 rows); "
                        "[:, 5:] == x_norm_patchtokens",
            agg_tokens_in="forward pre-hook aggregator.frame_blocks.0, args[0] (assembled tokens)",
            reg2_stage_in="forward hook output of aggregator.frame_blocks.2",
            reg2_block_in="forward pre-hook aggregator.inter_frame_blocks.2, args[0]",
            reg2_block_out="forward hook output of aggregator.inter_frame_blocks.2",
            reg2_stage_out="forward pre-hook aggregator.frame_blocks.3, args[0]",
            cache_XX="forward hook on aggregator: output[0][XX][0] (batch squeezed), XX in 04, 11, 17, 23",
            dense_fused="forward pre-hook dense_head.proj, args[0] (after the second _apply_pos_embed)",
            outputs="pose_enc, depth, depth_conf, camera_and_register_tokens: model outputs (.float() for shipped)",
        ),
        files=files,
        self_checks=checks.items,
        self_checks_failed=len(checks.failed),
        informational=OrderedDict(fp32_run_to_run_max_abs=runtorun),
        targets_file="targets.json",
    )
    with open(os.path.join(gio.GOLDEN_ROOT, "MANIFEST.json"), "w") as f:
        json.dump(manifest, f, indent=1)

    for metric, suffix in TARGET_METRICS:
        print(f"target line {metric} (min over 8 cases): {json.dumps(targets_doc['min_over_cases' + suffix])} "
              f"at {json.dumps(targets_doc['argmin_over_cases' + suffix])}")
    print(f"fp32 run-to-run max|diff|: {json.dumps(runtorun)}")
    print(f"self-checks: {len(checks.items) - len(checks.failed)}/{len(checks.items)} passed")
    for c in checks.failed:
        print(f"FAILED: {json.dumps(c)}")
    print(f"extract_golden end {finished}")
    return 1 if checks.failed else 0


if __name__ == "__main__":
    sys.exit(main())
