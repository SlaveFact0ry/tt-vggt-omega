"""P-5: per-stage times of upstream VGGT-Omega on the RTX 3090 at 336x512, as shipped and fp32, S = 1..4.

The model, the two precision modes and the warm-up / timing protocol are those of bench_3090.py and
extract_golden.py (imported, not re-implemented): ``eg.build_model`` (strict load, eval, cuda), ``eg.set_mode``
("shipped" = ``model.autocast=True``, aggregator under CUDA autocast bf16, heads fp32, process-default TF32;
"fp32" = ``model.autocast=False``, TF32 off), the forward under ``torch.inference_mode()`` with the input
already on the GPU.  Input: the synthetic golden input ``golden/synthetic/S{S}/fp32.pt["images"]``
(``gio.load_case``, as port/device/e2e_driver.py loads it), shape (1, S, 3, 336, 512).

    cd ~/tt-vggt-omega && PYTHONDONTWRITEBYTECODE=1 .venv-gpu/bin/python \
        -m models.demos.vggt_omega.reference.bench_3090_stages [--S 1,2,3,4] [--modes shipped,fp32] \
        [--warmup 3] [--runs 10] [--out port/profile/gpu/bench_3090_stages.json] [--force]

Refuses to start while ``port/BOARD.lock`` exists (a board measurement is running) unless ``--force``.

Per mode (outer) and S (inner):
  1. unhooked: ``--warmup`` runs, then ``--runs`` timed runs of synchronize -> t0 -> model(x) -> synchronize -> t1.
  2. hooked: forward pre-hooks and forward hooks on the category modules below; each TOP-LEVEL call of a
     category is bracketed by ``torch.cuda.synchronize()`` + ``time.perf_counter()`` in its pre-hook and its
     hook; a category call made inside another category's call is not timed (counted as nested).  Same
     warm-up and run counts; per run ``other`` = hooked total - sum of the categories.

Categories (upstream module paths; board stage of port/device/e2e_driver.py FullStageClock):
  patch_embed  aggregator.patch_embed.patch_embed (PatchEmbed conv)      board host_embed (host), approximately:
               host_embed also does the input normalisation and the cls/storage token concat, both inline
               upstream (in ``other``)
  backbone     aggregator.patch_embed.blocks.0..23                      board backbone, exactly (24 block calls)
  final_ln     aggregator.patch_embed.norm                              board final_ln, exactly
  frame        aggregator.frame_blocks.0..23                            board frame, exactly
  global       aggregator.inter_frame_blocks.i, type "global" (19)      board global, exactly
  register     aggregator.inter_frame_blocks.{2,6,9,14,20}, type "register": the block call only
               board register, approximately: the row gather/scatter around the block is inline upstream
  camera       camera_head (its 4 trunk blocks inside)                  board camera, approximately: includes
               _apply_camera_activation, which the board runs on the host (_finish)
  dense        dense_head                                               board dense, approximately: ONE call over
               all S frames upstream (frames_chunk_size=8 >= S) vs one call per frame on the board; includes
               pixel_shuffle / permute / exp, which the board runs on the host (_finish)
  other        hooked total - sum of the above                          board glue + assemble + host parts: not
               the same content
Inline upstream steps (not modules, cannot be hooked; they fall into ``other``), upstream checkout vggt-omega/:
  vggt_omega/models/aggregator.py:122-123         input normalisation and view (board: host_embed)
  vggt_omega/models/layers/vision_transformer.py:220-227  cls/storage token concat (board: host_embed)
  vggt_omega/models/layers/vision_transformer.py:240      backbone RoPE, module aggregator.patch_embed.rope_embed,
                                                          called once per block (24), not a category
  vggt_omega/models/aggregator.py:125-126,132     camera/register token expand and token assembly (board: assemble)
  vggt_omega/models/aggregator.py:136-141         aggregator RoPE (module aggregator.rope_embed, once)
  vggt_omega/models/aggregator.py:204-214,219-233 register row gather / scatter (board: inside register)
  vggt_omega/models/aggregator.py:164             cache concat of layers 4, 11, 17, 23
  vggt_omega/models/vggt_omega.py:43-48,56,58     autocast context, camera_and_register_tokens .contiguous()

Writes ``--out`` (JSON; default port/profile/gpu/bench_3090_stages.json, git-ignored).  All paths in it are
repo-relative; the text is passed through port/device/redact_paths.redact_text (home directory -> ``~``).
Exits 1 if a call count per forward differs from the expected one (the JSON is written first).
"""

import argparse
import importlib.util
import json
import math
import os
import statistics
import subprocess
import sys
import time
from collections import OrderedDict

if __package__ in (None, ""):  # run as a file: put the repo root on sys.path
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 4)))

import torch

from models.demos.vggt_omega.reference import bench_3090 as b3
from models.demos.vggt_omega.reference import extract_golden as eg
from models.demos.vggt_omega.reference import golden_io as gio

CATEGORIES = ("patch_embed", "backbone", "final_ln", "frame", "global", "register", "camera", "dense")
MODES = ("shipped", "fp32")
KIND = "synthetic"
BOARD_LOCK = os.path.join(gio.REPO_ROOT, "port", "BOARD.lock")
DEFAULT_OUT = os.path.join(gio.REPO_ROOT, "port", "profile", "gpu", "bench_3090_stages.json")
DENSE_FRAMES_CHUNK = 8      # DenseHead.forward default frames_chunk_size (dense_head.py:77)

# category -> (board stage, correspondence, detail)
CORRESPONDENCE = OrderedDict([
    ("patch_embed", ("host_embed (host side)", "approximately",
                     "PatchEmbed conv only; normalisation and cls/storage concat are inline upstream (other)")),
    ("backbone", ("backbone", "exactly", "24 top-level block calls")),
    ("final_ln", ("final_ln", "exactly", "backbone final LayerNorm")),
    ("frame", ("frame", "exactly", "24 frame blocks")),
    ("global", ("global", "exactly", "19 inter-frame blocks of type global")),
    ("register", ("register", "approximately",
                  "block call only; row gather/scatter inline upstream (aggregator.py:204-214,219-233, other)")),
    ("camera", ("camera", "approximately", "includes _apply_camera_activation (host side on the board)")),
    ("dense", ("dense", "approximately",
               "one call over all S frames upstream vs one per frame on the board; includes "
               "pixel_shuffle/permute/exp (host side on the board)")),
    ("other", ("glue / assemble / host parts", "not at all", "hooked total - sum of the categories")),
])

NOTES = [
    "Inline upstream steps (not module calls, cannot be hooked) fall into 'other'; files under the upstream "
    "checkout vggt-omega/ (commit in meta.upstream_commit):",
    "vggt_omega/models/aggregator.py:122-123 input normalisation and view (board: host_embed)",
    "vggt_omega/models/layers/vision_transformer.py:220-227 cls/storage token concat in prepare_tokens_with_masks "
    "(board: host_embed)",
    "vggt_omega/models/layers/vision_transformer.py:240 backbone RoPE: module aggregator.patch_embed.rope_embed "
    "called before each of the 24 blocks, outside the block call; not a category",
    "vggt_omega/models/aggregator.py:125-126,132 camera/register token expand and token assembly torch.cat "
    "(board: assemble)",
    "vggt_omega/models/aggregator.py:136-141 aggregator RoPE (module aggregator.rope_embed, once per forward)",
    "vggt_omega/models/aggregator.py:204-214 and 219-233 register row gather (reshape of the special rows) and "
    "scatter (cat / view / cat) around the register block (board: inside register)",
    "vggt_omega/models/aggregator.py:164 cache concat torch.cat([frame_tokens, tokens], -1) for layers 4, 11, 17, 23",
    "vggt_omega/models/vggt_omega.py:43-48,56,58 autocast context entry/exit and camera_and_register_tokens "
    ".contiguous()",
    "camera = camera_head.forward (camera_head.py:45-73) incl. token_norm, 4 trunk blocks, trunk_norm, "
    "camera_branch and _apply_camera_activation (camera_head.py:73,76-80; host side on the board)",
    "dense = dense_head.forward: one call over all S frames upstream (frames_chunk_size=8 >= S, dense_head.py:84-85); "
    "the board calls the dense head once per frame; includes pixel_shuffle/permute/exp (dense_head.py:142-143,146-150), "
    "host side on the board (_finish)",
    "patch_embed = aggregator.patch_embed.patch_embed (PatchEmbed) only; board host_embed also covers the "
    "normalisation and cls/storage concat (inline upstream, in other)",
    "Only top-level calls of a category are timed: a category module called inside another category's call is "
    "counted in nested_calls_per_forward and not timed separately (none expected with these modules)",
    "Every timed category call adds two torch.cuda.synchronize() + perf_counter() pairs; hook_overhead_ms = min "
    "hooked total - min unhooked total",
]


# ---------------------------------------------------------------------------- category accounting

class StageTimer:
    """Forward pre-hooks / hooks on ``entries`` = [(category, name, module)].  Each TOP-LEVEL category call is
    timed as sync -> clock in the pre-hook, sync -> clock in the hook; a category call while another one is
    open is nested: counted, not timed.  ``sync`` and ``clock`` are injectable (tests stub CUDA)."""

    def __init__(self, entries, sync, clock=time.perf_counter):
        self.entries = list(entries)
        self.categories = tuple(dict.fromkeys(c for c, _, _ in self.entries))
        self.sync, self.clock = sync, clock
        self.handles = []
        self.reset()

    def reset(self) -> None:
        self.acc = {c: 0.0 for c in self.categories}
        self.calls = {c: 0 for c in self.categories}
        self.nested = {c: 0 for c in self.categories}
        self.stack = []

    def _pre(self, cat):
        def hook(module, args):
            if self.stack:
                self.stack.append((cat, None))
                self.nested[cat] += 1
                return
            self.sync()
            self.stack.append((cat, self.clock()))
        return hook

    def _post(self, cat):
        def hook(module, args, output):
            top, t0 = self.stack.pop()
            assert top == cat, (top, cat)
            if t0 is None:
                return
            self.sync()
            self.acc[cat] += self.clock() - t0
            self.calls[cat] += 1
        return hook

    def install(self) -> None:
        assert not self.handles, "already installed"
        try:
            for cat, _, module in self.entries:
                self.handles.append(module.register_forward_pre_hook(self._pre(cat)))
                self.handles.append(module.register_forward_hook(self._post(cat)))
        except BaseException:
            self.remove()
            raise

    def remove(self) -> None:
        for h in self.handles:
            h.remove()
        self.handles = []

    def breakdown_ms(self, total_s: float) -> OrderedDict:
        """{category: ms, ..., other: total - sum, total: ms} of the run just finished."""
        out = OrderedDict((c, self.acc[c] * 1e3) for c in self.categories)
        out["other"] = total_s * 1e3 - sum(out.values())
        out["total"] = total_s * 1e3
        return out


def timed_forward(model, x, sync, clock=time.perf_counter) -> float:
    """sync -> t0 -> model(x) -> sync -> t1; returns seconds."""
    sync()
    t0 = clock()
    out = model(x)
    sync()
    t1 = clock()
    del out
    return t1 - t0


def hooked_runs(model, x, timer, warmup, runs, sync, clock=time.perf_counter):
    """``warmup`` + ``runs`` forwards with the timer's hooks installed (removed afterwards).  Returns the timed
    runs: [{"ms": breakdown, "calls": {...}, "nested": {...}}]."""
    timer.install()
    try:
        for _ in range(warmup):
            timer.reset()
            timed_forward(model, x, sync, clock)
        records = []
        for _ in range(runs):
            timer.reset()
            total = timed_forward(model, x, sync, clock)
            assert not timer.stack, "unbalanced hooks"
            records.append({"ms": timer.breakdown_ms(total), "calls": dict(timer.calls),
                            "nested": dict(timer.nested)})
    finally:
        timer.remove()
    return records


def summarise_hooked(records) -> OrderedDict:
    """Per-run category sums, the breakdown of the run with the smallest hooked total, per-category minima."""
    totals = [r["ms"]["total"] for r in records]
    i_min = min(range(len(totals)), key=totals.__getitem__)
    keys = list(records[0]["ms"])
    return OrderedDict(
        runs_ms=[OrderedDict((k, round(v, 4)) for k, v in r["ms"].items()) for r in records],
        min_run_index=i_min,
        min_run_breakdown_ms=OrderedDict((k, round(v, 4)) for k, v in records[i_min]["ms"].items()),
        category_min_ms=OrderedDict((k, round(min(r["ms"][k] for r in records), 4)) for k in keys if k != "total"),
        hooked_total_ms=OrderedDict(all=[round(t, 4) for t in totals], min=round(min(totals), 4)),
    )


def check_calls(records, expected) -> tuple:
    """(calls of the first run, nested calls of the first run, ok): every run has exactly ``expected`` top-level
    calls and no nested ones."""
    calls, nested = records[0]["calls"], records[0]["nested"]
    ok = all(r["calls"] == expected and not any(r["nested"].values()) for r in records)
    return calls, nested, ok


# ---------------------------------------------------------------------------- upstream model

def category_entries(model) -> list:
    """[(category, upstream module path, module)] of the upstream VGGTOmega (see the module docstring)."""
    agg = model.aggregator
    bb = agg.patch_embed
    entries = [("patch_embed", "aggregator.patch_embed.patch_embed", bb.patch_embed)]
    entries += [("backbone", f"aggregator.patch_embed.blocks.{i}", b) for i, b in enumerate(bb.blocks)]
    entries.append(("final_ln", "aggregator.patch_embed.norm", bb.norm))
    entries += [("frame", f"aggregator.frame_blocks.{i}", b) for i, b in enumerate(agg.frame_blocks)]
    for i, b in enumerate(agg.inter_frame_blocks):
        kind = agg.inter_frame_attention_types[i]
        if kind not in ("global", "register"):
            raise ValueError(f"inter_frame_blocks.{i}: unknown attention type {kind!r}")
        entries.append((kind, f"aggregator.inter_frame_blocks.{i}", b))
    entries.append(("camera", "camera_head", model.camera_head))
    entries.append(("dense", "dense_head", model.dense_head))
    return entries


def expected_calls(S: int) -> dict:
    """Top-level calls per forward: one per category module, dense once per chunk of 8 frames."""
    return {"patch_embed": 1, "backbone": 24, "final_ln": 1, "frame": 24, "global": 19, "register": 5,
            "camera": 1, "dense": math.ceil(S / DENSE_FRAMES_CHUNK)}


# ---------------------------------------------------------------------------- run

def rel(path: str) -> str:
    """Repo-relative path (or the path with the home directory as ~ when outside the repo)."""
    path = os.path.abspath(path)
    if path == gio.REPO_ROOT or path.startswith(gio.REPO_ROOT + os.sep):
        return os.path.relpath(path, gio.REPO_ROOT)
    home = os.path.expanduser("~")
    return "~" + path[len(home):] if path.startswith(home + os.sep) else path


def git_head() -> str:
    try:
        return subprocess.run(["git", "-C", gio.REPO_ROOT, "rev-parse", "HEAD"], capture_output=True, text=True,
                              timeout=30).stdout.strip()
    except Exception as e:  # informational only
        return f"unknown ({e})"


def cudnn_flags() -> OrderedDict:
    return OrderedDict(enabled=torch.backends.cudnn.enabled, benchmark=torch.backends.cudnn.benchmark,
                       deterministic=torch.backends.cudnn.deterministic, allow_tf32=torch.backends.cudnn.allow_tf32,
                       version=torch.backends.cudnn.version())


def load_redactor():
    """port/device/redact_paths.redact_text (standard library only; loaded from its file)."""
    path = os.path.join(gio.REPO_ROOT, "port", "device", "redact_paths.py")
    spec = importlib.util.spec_from_file_location("_redact_paths", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.redact_text


def write_json(path: str, doc, redact) -> None:
    data = redact(json.dumps(doc, indent=1).encode())
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def load_input(S: int) -> tuple:
    x = gio.load_case(KIND, S, "fp32", keys=("images",), mmap=False)["images"].float().contiguous()
    info = OrderedDict(golden=rel(gio.case_path(KIND, S, "fp32")), key="images", shape=list(x.shape),
                       dtype=str(x.dtype), equal_to_recipe=bool(torch.equal(x, eg.synthetic_images(S))),
                       recipe=eg.SYNTHETIC_RECIPE)
    return x, info


def run_case(model, entries, x_cpu, S, warmup, runs) -> OrderedDict:
    sync = torch.cuda.synchronize
    x = x_cpu.cuda()
    res = OrderedDict()
    unhooked = []
    for _ in range(warmup):
        timed_forward(model, x, sync)
    for _ in range(runs):
        unhooked.append(timed_forward(model, x, sync) * 1e3)
    res["unhooked_total_ms"] = OrderedDict(all=[round(t, 4) for t in unhooked], min=round(min(unhooked), 4),
                                           median=round(statistics.median(unhooked), 4))
    timer = StageTimer(entries, sync)
    records = hooked_runs(model, x, timer, warmup, runs, sync)
    res.update(summarise_hooked(records))
    res["hook_overhead_ms"] = round(res["hooked_total_ms"]["min"] - res["unhooked_total_ms"]["min"], 4)
    exp = expected_calls(S)
    calls, nested, ok = check_calls(records, exp)
    res["calls_per_forward"] = calls
    res["nested_calls_per_forward"] = nested
    res["expected_calls_per_forward"] = exp
    res["calls_ok"] = ok
    del x
    return res


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", default=DEFAULT_OUT)
    p.add_argument("--S", default="1,2,3,4")
    p.add_argument("--modes", default=",".join(MODES))
    p.add_argument("--warmup", type=int, default=3)
    p.add_argument("--runs", type=int, default=10)
    p.add_argument("--ckpt", default=gio.CKPT_PATH)
    p.add_argument("--force", action="store_true", help="run even while port/BOARD.lock exists")
    a = p.parse_args(argv)
    a.S = [int(s) for s in a.S.split(",") if s]
    a.modes = [m for m in a.modes.split(",") if m]
    if not a.S or any(s not in gio.S_VALUES for s in a.S):
        p.error(f"--S values must be in {gio.S_VALUES}")
    if not a.modes or any(m not in MODES for m in a.modes):
        p.error(f"--modes must be in {MODES}")
    if a.runs < 1 or a.warmup < 0:
        p.error("--runs >= 1 and --warmup >= 0")
    return a


def main(argv=None) -> int:
    args = parse_args(argv)
    lock_start = os.path.exists(BOARD_LOCK)
    if lock_start and not args.force:
        print(f"refused: {rel(BOARD_LOCK)} exists (a board measurement is running); --force to run anyway",
              file=sys.stderr)
        return 2
    redact = load_redactor()
    me = os.path.abspath(__file__)
    meta = OrderedDict(
        started=eg.now(), argv=[rel(sys.argv[0])] + sys.argv[1:], git_head=git_head(),
        script=OrderedDict(path=rel(me), sha256=eg.sha256_file(me)), upstream_commit=eg.upstream_commit(),
        board_lock_at_start=lock_start, force=args.force, gpu_at_start=b3.gpu_snapshot(),
        load_at_start=b3.load_snapshot(),
        protocol=(f"per mode (outer) and S (inner): unhooked warmup={args.warmup}, runs={args.runs} of sync, t0, "
                  "model(x), sync, t1 under torch.inference_mode, input on the GPU; then hooked (same counts): "
                  "forward pre-hook / hook on each category module, sync + perf_counter around each top-level "
                  "category call; other = hooked total - sum of categories"),
        warmup=args.warmup, runs=args.runs, S=args.S, modes=args.modes, input_kind=KIND,
    )
    print(f"start {meta['started']} load1 {meta['load_at_start']['loadavg_1m']} lock {lock_start}", flush=True)

    meta["ckpt"] = rel(args.ckpt)
    meta["ckpt_sha256"] = eg.verify_checkpoint(args.ckpt)
    model = eg.build_model(args.ckpt)
    entries = category_entries(model)
    meta["env"] = eg.env_info()
    meta["mode_descriptions"] = OrderedDict((m, eg.mode_description(m)) for m in args.modes)
    meta["categories"] = OrderedDict(
        (c, OrderedDict(modules=[n for cat, n, _ in entries if cat == c], board_stage=stage,
                        correspondence=corr, detail=detail))
        for c, (stage, corr, detail) in CORRESPONDENCE.items())
    meta["notes"] = NOTES
    inputs = {S: load_input(S) for S in args.S}

    doc = OrderedDict(meta=meta, results=OrderedDict((m, OrderedDict()) for m in args.modes))
    all_ok = True
    with torch.inference_mode():
        for mode in args.modes:
            eg.set_mode(model, mode)
            for S in args.S:
                x_cpu, info = inputs[S]
                case = OrderedDict(mode=mode, S=S, input=info, autocast=model.autocast, tf32_state=eg.tf32_state(),
                                   cudnn=cudnn_flags(), board_lock_at_start=os.path.exists(BOARD_LOCK),
                                   load_at_start=b3.load_snapshot())
                case.update(run_case(model, entries, x_cpu, S, args.warmup, args.runs))
                case["load_at_end"] = b3.load_snapshot()
                case["board_lock_at_end"] = os.path.exists(BOARD_LOCK)
                doc["results"][mode][str(S)] = case
                all_ok &= case["calls_ok"]
                br = case["min_run_breakdown_ms"]
                print(f"{mode:7s} S={S} unhooked min {case['unhooked_total_ms']['min']:.2f} median "
                      f"{case['unhooked_total_ms']['median']:.2f} | hooked min {case['hooked_total_ms']['min']:.2f} "
                      f"(overhead {case['hook_overhead_ms']:.2f}) | "
                      + " ".join(f"{k} {v:.2f}" for k, v in br.items() if k != "total")
                      + f" | calls {case['calls_per_forward']} ok {case['calls_ok']} | load1 "
                      f"{case['load_at_start']['loadavg_1m']}->{case['load_at_end']['loadavg_1m']}", flush=True)
                write_json(args.out, doc, redact)   # partial result after every case
            eg.set_mode(model, "shipped")

    meta["gpu_at_end"] = b3.gpu_snapshot()
    meta["load_at_end"] = b3.load_snapshot()
    meta["board_lock_at_end"] = os.path.exists(BOARD_LOCK)
    meta["finished"] = eg.now()
    meta["calls_ok"] = all_ok
    write_json(args.out, doc, redact)
    print(f"written {rel(args.out)} calls_ok {all_ok} lock at end {meta['board_lock_at_end']}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
