"""P-0 golden on the RTX 3090: inputs, fp32 save points, shipped outputs, target line, self-checks.

Pattern from probe/ref/t4_bench.py (model build, precision modes, sequential video reading).
Design: P-0 design section 5 plus the coordinator amendments (bb_out_prenorm, explicit mode="balanced").

    cd ~/tt-vggt-omega && PYTHONDONTWRITEBYTECODE=1 .venv-gpu/bin/python \
        -m models.demos.vggt_omega.reference.extract_golden [--video V --frame-start 120 --frame-step 18]

Writes under $OMEGA_GOLDEN (default R/golden): inputs/real/*.png, {synthetic,real}/S{1..4}/{fp32,shipped}.pt,
targets.json, MANIFEST.json. Exits non-zero if any self-check fails.

    ... -m models.demos.vggt_omega.reference.extract_golden --targets-only

recomputes only targets.json from the saved {fp32,shipped}.pt case files of every kind (no model, no GPU, no
other file written). targets.json holds, per case and output, the float32 `pcc` and the float64 `pcc64`
(target-line comparisons are judged in float64 since the user decision of 2026-12-06, port/LOG.md 18:53 item 6),
the minimum of each over the 8 cases of the default kinds (keys `min_over_cases*`, unchanged) and over all
cases (keys `min_over_all_cases*`).

Additional real scenes (user decision 2026-12-06, port/LOG.md 22:27 item 3) are extra kinds, each an ordered
list of images; case S uses the first S images (nested), S = 1..len(images), len(images) <= 4:

    ... -m models.demos.vggt_omega.reference.extract_golden --scene NAME --images IMG1 [IMG2 ...] [--force]

copies the images to inputs/NAME/ (an image whose 3:2 centre crop, the video path's centre_crop_box, is not
the whole image is cropped and the crop saved as PNG next to the copy), writes NAME/S{1..n}/{fp32,shipped}.pt
with the same model build, precision modes, save points and self-checks as the default kinds, adds the cases
to targets.json and the scene to MANIFEST.json["scenes"]. Nothing of the default kinds is rewritten. It
refuses an existing scene unless --force (which deletes NAME/ and inputs/NAME/ first; hook dumps under
hooks/ are not touched). Exits non-zero if any self-check fails. The scenes so far:

    # B, real_tabletop (S = 1, 2): the indoor pair of tt-vggt
    ... --scene real_tabletop --images ~/tt-vggt/media/source_1.png ~/tt-vggt/media/source_2.png
    # C, real_indoor (S = 1..4): the user's photos in viewing order (README in golden/incoming/real_indoor/;
    # give the files' real extension, PNG also works)
    cd ~/tt-vggt-omega && PYTHONDONTWRITEBYTECODE=1 .venv-gpu/bin/python \\
        -m models.demos.vggt_omega.reference.extract_golden --scene real_indoor --images \\
        golden/incoming/real_indoor/1.jpg golden/incoming/real_indoor/2.jpg \\
        golden/incoming/real_indoor/3.jpg golden/incoming/real_indoor/4.jpg
"""

import argparse
import datetime
import glob
import hashlib
import json
import os
import re
import shutil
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

# Additional real scenes (--scene): names a scene may not take (default kinds and golden/ subfolders)
SCENE_NAME_RE = re.compile(r"[a-z][a-z0-9_]*")
RESERVED_NAMES = gio.KINDS + ("inputs", "hooks", "bench", "incoming")
EXIF_ORIENTATION = 0x0112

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


def nested_inputs(paths: list, s_values) -> tuple:
    """{S: (1,S,3,336,512)} from the images `paths` in order, plus the preprocessing record for MANIFEST.

    Inputs are nested across S: the S-image input is the first S images of the full set. This is asserted
    equal to preprocessing only those S images (the preprocessing is per image).
    """
    from vggt_omega.utils.load_fn import load_and_preprocess_images

    x_all = preprocess(paths)
    inputs = {S: x_all[:, :S].contiguous() for S in s_values}
    for S in s_values:
        assert torch.equal(inputs[S], preprocess(paths[:S])), f"S={S} is not the first S images"
    default_mode = load_and_preprocess_images(paths, image_resolution=IMAGE_RESOLUTION)
    record = OrderedDict(
        preprocessing=(f"load_and_preprocess_images(paths, mode={PREPROCESS_MODE!r}, "
                       f"image_resolution={IMAGE_RESOLUTION}, patch_size={PATCH}) -> [None]"),
        preprocessed_shape=list(x_all.shape[1:]),
        default_mode_call=f"load_and_preprocess_images(paths, image_resolution={IMAGE_RESOLUTION}) (mode left at default)",
        default_mode_shape=list(default_mode.shape),
        default_mode_equals_balanced=bool(torch.equal(default_mode, x_all[0])),
        neighbour_mean_abs_diff=[float((x_all[0, k + 1] - x_all[0, k]).abs().mean()) for k in range(len(paths) - 1)],
    )
    return inputs, record


def build_inputs(video: str = REAL_VIDEO, start: int = REAL_FRAME_START, step: int = REAL_FRAME_STEP):
    """{kind: {S: (1,S,3,336,512)}} for the default kinds plus the real-input record for MANIFEST.

    Real frames are nested across S: the S-frame input is the first S frames of the S=4 set (nested_inputs).
    """
    indices = real_frame_indices(max(gio.S_VALUES), start, step)
    info, paths = write_real_pngs(video, indices)
    real, pre = nested_inputs(paths, gio.S_VALUES)
    inputs = {"synthetic": {S: synthetic_images(S) for S in gio.S_VALUES}, "real": real}
    record = OrderedDict(
        video=os.path.relpath(video, gio.REPO_ROOT) if video.startswith(gio.REPO_ROOT) else video,
        video_info={k: v for k, v in info.items() if k not in ("video", "png")},
        frame_indices=indices,
        frame_rule=f"idx = {start} + {step} * k, k = 0..S-1 (nested across S)",
        seconds_between_frames=step / info["fps"] if info["fps"] else None,
        crop=f"centre crop to {REAL_CROP_ASPECT[0]}:{REAL_CROP_ASPECT[1]} (w:h), PIL crop box {info.get('crop_box')}",
        png=info["png"],
    )
    record.update(pre)
    return inputs, record


def check_inputs(checks, kind: str, record: dict, n: int, unit: str) -> None:
    """Input self-checks of a real kind: preprocessed shape and neighbouring images not identical."""
    checks.true(kind, f"preprocessed {kind} shape == (S, 3, 336, 512) with mode='balanced'",
                record["preprocessed_shape"] == [n, 3, IMG_H, IMG_W], detail=record["preprocessed_shape"])
    checks.true(kind, f"neighbouring {kind} {unit} differ (mean |diff| > 0)",
                all(v > 0 for v in record["neighbour_mean_abs_diff"]), detail=record["neighbour_mean_abs_diff"])


def display_path(path: str) -> str:
    """Repo-relative when inside the repo, else with the home directory written as ~ (for MANIFEST)."""
    path, home = os.path.abspath(path), os.path.expanduser("~")
    if path.startswith(gio.REPO_ROOT + os.sep):
        return os.path.relpath(path, gio.REPO_ROOT)
    return "~" + path[len(home):] if path.startswith(home + os.sep) else path


def scene_images(scene: str, sources: list, checks) -> tuple:
    """Copy the scene's images to inputs/<scene>/ in order; crop to 3:2 as the video path does when needed.

    An image is used as copied when centre_crop_box gives the whole image (it is 3:2 to the pixel);
    otherwise it is decoded as upstream decodes it (load_fn._load_rgb_image), centre-cropped with
    centre_crop_box and saved as a lossless PNG, which is then the model input. Returns (model input paths,
    per-image records).
    """
    from PIL import Image
    from vggt_omega.utils.load_fn import _load_rgb_image

    folder = os.path.join(gio.GOLDEN_ROOT, "inputs", scene)
    os.makedirs(folder, exist_ok=True)
    paths, records = [], []
    for i, src in enumerate(sources):
        copy = os.path.join(folder, f"{i}_{os.path.basename(src)}")
        shutil.copyfile(src, copy)
        src_sha, copy_sha = sha256_file(src), sha256_file(copy)
        checks.true(scene, f"image {i}: copy sha256 == source sha256", copy_sha == src_sha, detail=copy_sha)
        with Image.open(copy) as im:
            fmt, mode, (w, h) = im.format, im.mode, im.size
            orientation = im.getexif().get(EXIF_ORIENTATION)
        box = centre_crop_box(w, h)
        rec = OrderedDict(source=display_path(src), source_sha256=src_sha, format=fmt, mode=mode, size_wh=[w, h],
                          aspect_w_over_h=w / h, exif_orientation=orientation,
                          copy=os.path.relpath(copy, gio.GOLDEN_ROOT), copy_sha256=copy_sha)
        if box == (0, 0, w, h):
            rec.update(cropped=False, crop_box=None, model_input=rec["copy"], model_input_sha256=copy_sha)
            paths.append(copy)
        else:
            crop = os.path.join(folder, f"{i}_{os.path.splitext(os.path.basename(src))[0]}_crop3x2.png")
            _load_rgb_image(copy).crop(box).save(crop, format="PNG")
            rec.update(cropped=True, crop_box=list(box), crop_size_wh=[box[2] - box[0], box[3] - box[1]],
                       model_input=os.path.relpath(crop, gio.GOLDEN_ROOT), model_input_sha256=sha256_file(crop))
            paths.append(crop)
        if orientation not in (None, 1):
            print(f"WARNING {scene} image {i}: EXIF orientation {orientation}; upstream ignores it, so the "
                  "pixels go in as stored (possibly rotated)", flush=True)
        records.append(rec)
    return paths, records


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


MIN_KEYS_8 = tuple(f"{p}min_over_cases{s}" for _, s in TARGET_METRICS for p in ("", "arg"))   # the 8-case keys


def targets_document(targets: OrderedDict) -> OrderedDict:
    """targets.json: the per-case entries of every kind, then per metric the minimum (and its case) over the
    8 cases of the default kinds (`min_over_cases*`, as before) and over all cases (`min_over_all_cases*`)."""
    doc = OrderedDict(targets)
    scopes = (("over_cases", [(kind, S) for kind in gio.KINDS for S in gio.S_VALUES]),
              ("over_all_cases", [(kind, int(S)) for kind in targets for S in targets[kind]]))
    for scope, cases in scopes:
        for metric, suffix in TARGET_METRICS:
            min_over, argmin = OrderedDict(), OrderedDict()
            for k in gio.OUT_KEYS:
                case, v = min(((f"{kind}/S{S}", targets[kind][str(S)][k][metric]) for kind, S in cases),
                              key=lambda cv: cv[1])
                min_over[k], argmin[k] = v, case
            doc[f"min_{scope}{suffix}"] = min_over
            doc[f"argmin_{scope}{suffix}"] = argmin
    for scope, cases in scopes:
        doc[f"cases_in_min_{scope}"] = [f"{kind}/S{S}" for kind, S in cases]
    doc["definition"] = ("pcc = metrics.pcc(shipped, fp32) = tt-vggt test_vggt.py:46-53 pcc (float32, mean-centred); "
                         "pcc64 = metrics.pcc64(shipped, fp32) (float64, mean-centred); max_abs = max |shipped - fp32|; "
                         "per-case entries are <kind>/<S>: the default kinds synthetic and real (S = 1..4) and the "
                         "additional real scenes of MANIFEST.json['scenes'] (the S each offers); "
                         "min_over_cases / argmin_over_cases = minimum of pcc over the 8 cases of the default kinds "
                         "(cases_in_min_over_cases; float32, kept as before); min_over_cases_pcc64 / "
                         "argmin_over_cases_pcc64 = minimum of pcc64 over the same 8 cases = the target "
                         "line at 336x512 (CONTEX section 5), judged in float64 since the user decision of "
                         "2026-12-06 (port/LOG.md 18:53 item 6); these four keys keep their 8-case values when "
                         "scenes are added; min_over_all_cases / argmin_over_all_cases and min_over_all_cases_pcc64 "
                         "/ argmin_over_all_cases_pcc64 = the same minima over every case in this file "
                         "(cases_in_min_over_all_cases); the float64 pcc64 judges both the mandatory line 0.99 and "
                         "the target-line comparison, and the float32 pcc is recorded for reference only (user "
                         "decisions of 2026-12-06, port/LOG.md 18:53 item 6 and 22:27 item 2)")
    doc["modes"] = {"shipped": mode_description("shipped"), "fp32": mode_description("fp32")}
    return doc


def read_golden_json(name: str) -> dict:
    """golden/<name> parsed, {} when absent."""
    path = os.path.join(gio.GOLDEN_ROOT, name)
    if not os.path.isfile(path):
        return {}
    with open(path) as f:
        return json.load(f, object_pairs_hook=OrderedDict)


def write_golden_json(name: str, doc: dict) -> str:
    """Write golden/<name> atomically (indent 1)."""
    path = os.path.join(gio.GOLDEN_ROOT, name)
    with open(path + ".tmp", "w") as f:
        json.dump(doc, f, indent=1)
    os.replace(path + ".tmp", path)
    return path


def write_targets(doc: OrderedDict) -> str:
    return write_golden_json("targets.json", doc)


def print_target_lines(doc: OrderedDict) -> None:
    for scope, label in (("over_cases", "min over the 8 default cases"), ("over_all_cases", "min over all cases")):
        for metric, suffix in TARGET_METRICS:
            print(f"target line {metric} ({label}): {json.dumps(doc[f'min_{scope}{suffix}'])} "
                  f"at {json.dumps(doc[f'argmin_{scope}{suffix}'])}")


def targets_only() -> int:
    """Recompute targets.json from the saved case files of every kind; nothing else is read or written."""
    print(f"extract_golden --targets-only start {now()}; golden root {gio.GOLDEN_ROOT}", flush=True)
    targets = OrderedDict((kind, OrderedDict()) for kind in gio.kinds())
    for kind in targets:
        for S in gio.s_values(kind):
            fp32 = gio.load_case(kind, S, "fp32", keys=gio.OUT_KEYS)
            shipped = gio.load_case(kind, S, "shipped", keys=gio.OUT_KEYS)
            targets[kind][str(S)] = OrderedDict((k, target_entry(shipped[k], fp32[k])) for k in gio.OUT_KEYS)
            for k, v in targets[kind][str(S)].items():
                print(f"{kind}/S{S} {k:28s} pcc {v['pcc']:.8f} pcc64 {v['pcc64']:.8f} max_abs {v['max_abs']:.5f}")
    doc = targets_document(targets)
    path = write_targets(doc)
    print_target_lines(doc)
    print(f"wrote {path}; extract_golden --targets-only end {now()}")
    return 0


def roundtrip(checks, case, kind, S, precision, tensors):
    loaded = gio.load_case(kind, S, precision)
    keys_ok = [k for k in loaded if k != "meta"] == list(tensors)
    same = keys_ok and all(torch.equal(loaded[k], tensors[k]) for k in tensors)
    checks.true(case, f"golden_io.load_case({precision}) round-trip (weights_only=True, mmap) bit-identical",
                same, detail=None if keys_ok else [k for k in loaded])


# ----------------------------------------------------------------------------
# one case, the model (shared by the default kinds and the scenes)
# ----------------------------------------------------------------------------
def load_checked_model(checks, ckpt: str) -> tuple:
    """(checkpoint sha256, model on the GPU, env info) after the checkpoint check."""
    sha = verify_checkpoint(ckpt)
    checks.true("checkpoint", "sha256 == e9008333...8896 (full)", sha == CKPT_SHA256, detail=sha)
    model = build_model(ckpt)
    return sha, model, env_info()


def case_base_meta(ckpt: str, sha: str, env: dict) -> OrderedDict:
    return OrderedDict(checkpoint=os.path.basename(ckpt), checkpoint_sha256=sha,
                       upstream="vggt-omega @" + upstream_commit()[:7], device=env["device"],
                       token_order="upstream [special | patch]; convert with omega_tables.to_port_order",
                       created_by="models/demos/vggt_omega/reference/extract_golden.py")


def extract_case(model, checks, kind: str, S: int, x_cpu, source: str, base_meta: dict) -> tuple:
    """One case: fp32 run with the save points and its self-checks (a second fp32 run at S=1 for run-to-run),
    shipped run, both case files written and read back. Returns (target entries, file records, run-to-run or
    None). Call under torch.inference_mode()."""
    case = f"{kind}/S{S}"
    fp32, xnp = run_fp32(model, x_cpu)
    fp32_tf32 = tf32_state()
    check_fp32_case(checks, case, model, fp32, xnp, S)
    runtorun = None
    if S == 1:
        again, _ = run_fp32(model, x_cpu)
        runtorun = OrderedDict((k, float((again[k] - fp32[k]).abs().max())) for k in fp32)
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

    entries = OrderedDict((k, target_entry(shipped[k], fp32[k])) for k in gio.OUT_KEYS)
    files = OrderedDict()
    for p, t in ((p32, fp32), (psh, shipped)):
        files[os.path.relpath(p, gio.GOLDEN_ROOT)] = OrderedDict(
            bytes=os.path.getsize(p), sha256=sha256_file(p),
            tensors=OrderedDict((k, list(v.shape)) for k, v in t.items()))
    print(f"{case}: pcc(shipped, fp32) { {k: round(v['pcc'], 6) for k, v in entries.items()} }; "
          f"failed checks so far {len(checks.failed)}", flush=True)
    return entries, files, runtorun


def report_checks(checks, finished: str, name: str = "extract_golden") -> int:
    print(f"self-checks: {len(checks.items) - len(checks.failed)}/{len(checks.items)} passed")
    for c in checks.failed:
        print(f"FAILED: {json.dumps(c)}")
    print(f"{name} end {finished}")
    return 1 if checks.failed else 0


# ----------------------------------------------------------------------------
# additional real scenes (--scene)
# ----------------------------------------------------------------------------
def scene_refusal(scene: str, sources: list, force: bool):
    """Why --scene must not run (None if it may): bad name or images, missing default golden, existing scene."""
    if not SCENE_NAME_RE.fullmatch(scene) or scene in RESERVED_NAMES:
        return f"scene name {scene!r}: use [a-z][a-z0-9_]* and none of {RESERVED_NAMES}"
    if not 1 <= len(sources) <= max(gio.S_VALUES):
        return f"{len(sources)} images: a scene has 1..{max(gio.S_VALUES)} (case S uses the first S)"
    missing = [p for p in sources if not os.path.isfile(p)]
    if missing:
        return f"no such image file(s): {missing}"
    targets = read_golden_json("targets.json")
    if not read_golden_json("MANIFEST.json") or not all(k in targets for k in gio.KINDS + MIN_KEYS_8):
        return f"{gio.GOLDEN_ROOT} lacks MANIFEST.json or the default-kind targets; run the default extraction first"
    existing = [p for p in (os.path.join(gio.GOLDEN_ROOT, scene), os.path.join(gio.GOLDEN_ROOT, "inputs", scene))
                if os.path.exists(p)]
    if (scene in gio.scenes() or existing) and not force:
        return f"scene {scene!r} exists (MANIFEST.json['scenes'] or {existing}); pass --force to replace it"
    return None


def extract_scene(scene: str, sources: list, ckpt: str, force: bool) -> int:
    """--scene: inputs copy, cases S = 1..len(sources), targets.json and MANIFEST.json update (module docstring)."""
    from vggt_omega.utils.load_fn import load_and_preprocess_images

    reason = scene_refusal(scene, sources, force)
    if reason:
        print(f"extract_golden --scene refused (nothing written): {reason}", flush=True)
        return 2
    started = now()
    print(f"extract_golden --scene {scene} start {started}; golden root {gio.GOLDEN_ROOT}", flush=True)
    for p in (os.path.join(gio.GOLDEN_ROOT, scene), os.path.join(gio.GOLDEN_ROOT, "inputs", scene)):
        if force and os.path.isdir(p):
            print(f"--force: removing {p}", flush=True)
            shutil.rmtree(p)
    checks = Checks()
    s_values = tuple(range(1, len(sources) + 1))
    gio.declare_scene(scene, s_values)

    paths, images = scene_images(scene, sources, checks)
    inputs, pre = nested_inputs(paths, s_values)
    check_inputs(checks, scene, pre, len(sources), "images")
    with warnings.catch_warnings(record=True) as caught:   # differing shapes would be padded, with a warning
        warnings.simplefilter("always")
        uncropped = load_and_preprocess_images([os.path.join(gio.GOLDEN_ROOT, im["copy"]) for im in images],
                                               mode=PREPROCESS_MODE, image_resolution=IMAGE_RESOLUTION, patch_size=PATCH)
    used = inputs[len(sources)][0]
    record = OrderedDict(
        S_values=list(s_values),
        image_rule="case S uses the first S images in the order given (nested across S, like the video frames)",
        images=images,
        crop=(f"centre crop to {REAL_CROP_ASPECT[0]}:{REAL_CROP_ASPECT[1]} (w:h) with the video path's "
              "centre_crop_box when its box is not the whole image (decoded with load_fn._load_rgb_image, crop "
              "saved as PNG); otherwise the copy is the model input"),
        any_cropped=any(im["cropped"] for im in images),
        uncropped_call="the same load_and_preprocess_images call on the copies (no 3:2 crop)",
        uncropped_shape=list(uncropped.shape),
        uncropped_warnings=[str(w.message) for w in caught],
        uncropped_max_abs_diff_vs_model_input=(float((uncropped - used).abs().max())
                                               if uncropped.shape == used.shape else None),
    )
    record.update(pre)
    print(f"{scene} input: {json.dumps(record, default=str)}", flush=True)

    sha, model, env = load_checked_model(checks, ckpt)
    base_meta = case_base_meta(ckpt, sha, env)
    files, entries, runtorun = OrderedDict(), OrderedDict(), OrderedDict()
    with torch.inference_mode():
        for S in s_values:
            source = (f"scene {scene}: {[im['source'] for im in images[:S]]} (first {S} of {len(sources)}), "
                      f"model inputs {[im['model_input'] for im in images[:S]]}, {pre['preprocessing']}")
            entries[str(S)], case_files, rtr = extract_case(model, checks, scene, S, inputs[S], source, base_meta)
            files.update(case_files)
            if rtr is not None:
                runtorun[f"{scene}/S{S}"] = rtr

    old_targets = read_golden_json("targets.json")
    targets = OrderedDict((k, old_targets[k]) for k in gio.kinds() if k in old_targets and k != scene)
    targets[scene] = entries
    targets_doc = targets_document(targets)
    changed = [k for k in MIN_KEYS_8 if targets_doc[k] != old_targets[k]]
    checks.true(scene, "targets.json: the 8-case keys (min/argmin_over_cases[_pcc64]) unchanged", not changed,
                detail=changed or None)
    write_targets(targets_doc)

    finished = now()
    manifest = read_golden_json("MANIFEST.json")
    record.update(
        created_by="models/demos/vggt_omega/reference/extract_golden.py --scene", started=started, finished=finished,
        env=env, env_equals_manifest_env=env == manifest.get("env"),
        checkpoint=OrderedDict(path=display_path(ckpt), sha256=sha),
        upstream=OrderedDict(path=os.path.relpath(gio.UPSTREAM_PATH, gio.REPO_ROOT), commit=upstream_commit()),
        modes="as the default kinds (MANIFEST.json['modes'], ['save_points'], ['token_order'])",
        files=files, self_checks=checks.items, self_checks_failed=len(checks.failed),
        informational=OrderedDict(fp32_run_to_run_max_abs=runtorun),
    )
    manifest.setdefault("scenes", OrderedDict())[scene] = record
    write_golden_json("MANIFEST.json", manifest)

    for S, ent in entries.items():
        for k, v in ent.items():
            print(f"{scene}/S{S} {k:28s} pcc {v['pcc']:.8f} pcc64 {v['pcc64']:.8f} max_abs {v['max_abs']:.5f}")
    print_target_lines(targets_doc)
    if not record["env_equals_manifest_env"]:
        print("WARNING: env differs from MANIFEST.json['env'] of the default kinds (recorded in the scene)")
    print(f"fp32 run-to-run max|diff|: {json.dumps(runtorun)}")
    return report_checks(checks, finished, f"extract_golden --scene {scene}")


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog=__doc__[__doc__.index("Additional real scenes"):])
    parser.add_argument("--ckpt", default=gio.CKPT_PATH)
    parser.add_argument("--video", default=REAL_VIDEO)
    parser.add_argument("--frame-start", type=int, default=REAL_FRAME_START)
    parser.add_argument("--frame-step", type=int, default=REAL_FRAME_STEP)
    parser.add_argument("--targets-only", action="store_true",
                        help="recompute targets.json from the saved golden case files (no model, no GPU) and exit")
    parser.add_argument("--scene", default=None,
                        help="extract an additional real scene of this name from --images (see the module docstring)")
    parser.add_argument("--images", nargs="+", default=None,
                        help="--scene: the image files in order; case S uses the first S (S = 1..len, at most 4)")
    parser.add_argument("--force", action="store_true", help="--scene: replace an existing scene of that name")
    args = parser.parse_args()
    if (args.scene is None) != (args.images is None) or (args.force and args.scene is None):
        parser.error("--scene and --images go together (and --force only with them)")
    if args.targets_only:
        if args.scene is not None:
            parser.error("--targets-only takes no --scene")
        return targets_only()
    if args.scene is not None:
        return extract_scene(args.scene, args.images, args.ckpt, args.force)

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
    check_inputs(checks, "real", real_record, max(gio.S_VALUES), "frames")
    print(f"real input: {json.dumps(real_record, default=str)}", flush=True)

    sha, model, env = load_checked_model(checks, args.ckpt)

    files = OrderedDict()
    targets = OrderedDict((kind, OrderedDict()) for kind in gio.KINDS)
    runtorun = OrderedDict()
    base_meta = case_base_meta(args.ckpt, sha, env)
    with torch.inference_mode():
        for kind in gio.KINDS:
            for S in gio.S_VALUES:
                source = (SYNTHETIC_RECIPE if kind == "synthetic" else
                          f"{real_record['video']} frames {real_record['frame_indices'][:S]}, "
                          f"{real_record['crop']}, {real_record['preprocessing']}")
                targets[kind][str(S)], case_files, rtr = extract_case(model, checks, kind, S, inputs[kind][S],
                                                                      source, base_meta)
                files.update(case_files)
                if rtr is not None:
                    runtorun[f"{kind}/S{S}"] = rtr

    # scenes are not re-extracted here: their MANIFEST records and targets entries are carried over
    old_scenes = read_golden_json("MANIFEST.json").get("scenes", OrderedDict())
    old_targets = read_golden_json("targets.json")
    targets.update((s, old_targets[s]) for s in old_scenes if s in old_targets)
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
    if old_scenes:
        manifest["scenes"] = old_scenes
    write_golden_json("MANIFEST.json", manifest)

    print_target_lines(targets_doc)
    print(f"fp32 run-to-run max|diff|: {json.dumps(runtorun)}")
    return report_checks(checks, finished)


if __name__ == "__main__":
    sys.exit(main())
