"""On-demand I/O dump of named upstream modules on the golden input (P-0 design section 5).

Block-level intermediates are not all stored in the golden; this script dumps the inputs and/or
outputs of any `named_modules()` entry for one golden case, so P-2 can find the first diverging block.

    cd ~/tt-vggt-omega && PYTHONDONTWRITEBYTECODE=1 .venv-gpu/bin/python \
        -m models.demos.vggt_omega.reference.hook_dump --kind synthetic --S 1 --precision fp32 \
        --module aggregator.inter_frame_blocks.2 [--module ...] [--which both] [--tag NAME]
    ... -m models.demos.vggt_omega.reference.hook_dump --list

Images come from golden/<kind>/S<N>/fp32.pt["images"] (same input as the golden). Precision modes are the
golden's (extract_golden.set_mode). Output: golden/hooks/<tag>/<kind>_S<S>_<precision>/<module>.pt =
{"calls": [{"args": [...], "kwargs": {...}, "out": ...}, ...], "meta": {...}}, one entry per call of the
module in call order; lists and tuples kept; tensors as fp32 CPU copies (inputs copied before the forward
of the module, outputs after). Load with torch.load(..., weights_only=True). Token tensors are in upstream order.
"""

import argparse
import json
import os
import sys
import warnings
from collections import OrderedDict

if __package__ in (None, ""):  # run as a file: put the repo root on sys.path
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 4)))

import torch

from models.demos.vggt_omega.reference import golden_io as gio

gio.add_paths()


def hook_path(tag: str, kind: str, S: int, precision: str, module: str) -> str:
    return os.path.join(gio.GOLDEN_ROOT, "hooks", tag, f"{kind}_S{S}_{precision}", f"{module}.pt")


def module_names() -> list:
    """named_modules() names of VGGTOmega(), built without weights (meta device; CPU fallback)."""
    from vggt_omega.models import VGGTOmega

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            with torch.device("meta"):
                model = VGGTOmega()
        except Exception:
            model = VGGTOmega()
    return [name for name, _ in model.named_modules() if name]


def to_saveable(x, dtypes: list):
    """Tensors -> fp32 CPU copies; lists, tuples and dicts kept; other values plain or str()."""
    if isinstance(x, torch.Tensor):
        dtypes.append(str(x.dtype))
        return x.detach().to(device="cpu", dtype=torch.float32, copy=True)
    if isinstance(x, torch.Size):
        return list(x)
    if isinstance(x, list):
        return [to_saveable(v, dtypes) for v in x]
    if isinstance(x, tuple):
        return tuple(to_saveable(v, dtypes) for v in x)
    if isinstance(x, dict):
        return {str(k): to_saveable(v, dtypes) for k, v in x.items()}
    if x is None or isinstance(x, (bool, int, float, str)):
        return x
    return str(x)


class Recorder:
    def __init__(self, module, which: str):
        self.calls = []
        self.dtypes = []
        self.handles = []
        if which in ("in", "both"):
            self.handles.append(module.register_forward_pre_hook(self._pre, with_kwargs=True))
        if which in ("out", "both"):
            self.handles.append(module.register_forward_hook(self._post, with_kwargs=True))
        self.which = which

    def _pre(self, module, args, kwargs):
        d = []
        self.calls.append({"args": to_saveable(list(args), d), "kwargs": to_saveable(dict(kwargs), d)})
        self.dtypes.append({"in": sorted(set(d))})

    def _post(self, module, args, kwargs, output):
        d = []
        out = to_saveable(output, d)
        if self.which == "out":
            self.calls.append({"out": out})
            self.dtypes.append({"out": sorted(set(d))})
        else:
            self.calls[-1]["out"] = out
            self.dtypes[-1]["out"] = sorted(set(d))

    def remove(self):
        for h in self.handles:
            h.remove()


def describe(x) -> str:
    if isinstance(x, torch.Tensor):
        return f"T{list(x.shape)}"
    if isinstance(x, (list, tuple)):
        inner = ", ".join(describe(v) for v in x)
        return f"[{inner}]" if isinstance(x, list) else f"({inner})"
    if isinstance(x, dict):
        return "{" + ", ".join(f"{k}: {describe(v)}" for k, v in x.items()) + "}"
    return repr(x)


def main() -> None:
    from models.demos.vggt_omega.reference import extract_golden as eg

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--kind", choices=gio.kinds())   # default kinds and the scenes of MANIFEST.json
    parser.add_argument("--S", type=int, choices=gio.S_VALUES)
    parser.add_argument("--precision", choices=gio.PRECISIONS, default="fp32")
    parser.add_argument("--module", action="append", default=[], help="named_modules() name; repeatable")
    parser.add_argument("--which", choices=("in", "out", "both"), default="both")
    parser.add_argument("--tag", default="default")
    parser.add_argument("--list", action="store_true", help="print the module names and exit")
    parser.add_argument("--ckpt", default=gio.CKPT_PATH)
    args = parser.parse_args()

    if args.list:
        print("\n".join(module_names()))
        return
    if args.kind is None or args.S is None or not args.module:
        parser.error("--kind, --S and at least one --module are required (or --list)")

    images = gio.load_case(args.kind, args.S, "fp32", keys=["images"], mmap=False)["images"]
    sha = eg.verify_checkpoint(args.ckpt)
    model = eg.build_model(args.ckpt)
    modules = dict(model.named_modules())
    unknown = [m for m in args.module if m not in modules]
    if unknown:
        raise SystemExit(f"unknown module(s) {unknown}; see --list")

    eg.set_mode(model, args.precision)
    recorders = OrderedDict((m, Recorder(modules[m], args.which)) for m in args.module)
    try:
        with torch.inference_mode():
            model(images.cuda())
            torch.cuda.synchronize()
    finally:
        for r in recorders.values():
            r.remove()

    for name, r in recorders.items():
        path = hook_path(args.tag, args.kind, args.S, args.precision, name)
        meta = OrderedDict(
            module=name, module_class=type(modules[name]).__name__, kind=args.kind, S=args.S,
            precision=args.precision, mode=eg.mode_description(args.precision), tf32_state=eg.tf32_state(),
            which=args.which, n_calls=len(r.calls), call_dtypes_before_float=r.dtypes,
            images_from=os.path.relpath(gio.case_path(args.kind, args.S, "fp32"), gio.GOLDEN_ROOT) + '["images"]',
            checkpoint_sha256=sha, device=torch.cuda.get_device_name(0), torch=torch.__version__, created=eg.now(),
            token_order="upstream", created_by="models/demos/vggt_omega/reference/hook_dump.py")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        torch.save({"calls": r.calls, "meta": json.loads(json.dumps(meta))}, path)  # plain types: weights_only
        first = r.calls[0] if r.calls else {}
        print(f"{name}: {len(r.calls)} call(s); first call "
              f"{ {k: describe(v) for k, v in first.items()} } -> {path}")


if __name__ == "__main__":
    main()
