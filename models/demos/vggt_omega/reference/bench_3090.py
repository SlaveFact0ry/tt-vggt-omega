"""P-0: end-to-end latency of upstream VGGT-Omega on the RTX 3090 at 336x512, shipped and fp32.

Protocol of probe/ref/t4_bench.py: input already on the GPU; the timed region is exactly `model(x)` under
torch.inference_mode() with torch.cuda.synchronize() right before and right after. N_WARM = 3 (+5 on the
first case), N_TIMED = 3, report the min. Shipped first, then fp32; reset_peak_memory_stats before the
timed runs. Cases in t4_bench order (S outer, kind inner). Inputs are the golden inputs (same functions).

    cd ~/tt-vggt-omega && PYTHONDONTWRITEBYTECODE=1 .venv-gpu/bin/python \
        -m models.demos.vggt_omega.reference.bench_3090

Writes $OMEGA_GOLDEN/bench/latency_3090.json:
    {kind: {S: {shipped_ms, shipped_min_ms, fp32_ms, fp32_min_ms, peak_mem_bytes, fp32_peak_mem_bytes, ...}},
     "conditions": {...}}   ("conditions": GPU utilisation/memory and load average before and after, env, TF32)
"""

import argparse
import json
import os
import subprocess
import sys
import time
from collections import OrderedDict

if __package__ in (None, ""):  # run as a file: put the repo root on sys.path
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 4)))

import torch

from models.demos.vggt_omega.reference import golden_io as gio
from models.demos.vggt_omega.reference import extract_golden as eg

N_TIMED = 3
N_WARM = 3
N_WARM_FIRST_EXTRA = 5


def gpu_snapshot() -> dict:
    q = "utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw,clocks.sm"
    try:
        out = subprocess.run(["nvidia-smi", f"--query-gpu={q}", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=30).stdout.strip()
        apps = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory",
                               "--format=csv,noheader"], capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception as e:
        return {"error": str(e)}
    vals = [v.strip() for v in out.splitlines()[0].split(",")]
    return OrderedDict(zip(["utilization_gpu_pct", "memory_used_mib", "memory_total_mib", "temperature_c",
                            "power_w", "clock_sm_mhz"], vals), compute_apps=apps.splitlines(), time=eg.now())


def load_snapshot() -> dict:
    with open("/proc/loadavg") as f:
        la = f.read().split()
    return OrderedDict(loadavg_1m=float(la[0]), loadavg_5m=float(la[1]), loadavg_15m=float(la[2]),
                       nproc=os.cpu_count(), time=eg.now())


def timed(model, x):
    torch.cuda.synchronize()
    t0 = time.perf_counter()
    out = model(x)
    torch.cuda.synchronize()
    return time.perf_counter() - t0, out


def ms(values):
    return [round(v * 1000, 2) for v in values]


def run_case(model, x_cpu, first: bool) -> dict:
    x = x_cpu.cuda()
    res = OrderedDict()

    eg.set_mode(model, "shipped")
    for _ in range(N_WARM + (N_WARM_FIRST_EXTRA if first else 0)):
        timed(model, x)
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    res["mem_before_forward_bytes"] = torch.cuda.memory_allocated()
    times = []
    for _ in range(N_TIMED):
        t, out = timed(model, x)
        times.append(t)
        del out
    res["shipped_ms"] = ms(times)
    res["shipped_min_ms"] = min(res["shipped_ms"])
    res["peak_mem_bytes"] = torch.cuda.max_memory_allocated()
    res["shipped_tf32_state"] = eg.tf32_state()

    eg.set_mode(model, "fp32")
    for _ in range(N_WARM):
        timed(model, x)
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    times = []
    for _ in range(N_TIMED):
        t, out = timed(model, x)
        times.append(t)
        del out
    res["fp32_ms"] = ms(times)
    res["fp32_min_ms"] = min(res["fp32_ms"])
    res["fp32_peak_mem_bytes"] = torch.cuda.max_memory_allocated()
    res["fp32_tf32_state"] = eg.tf32_state()
    eg.set_mode(model, "shipped")
    return res


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ckpt", default=gio.CKPT_PATH)
    parser.add_argument("--video", default=eg.REAL_VIDEO)
    parser.add_argument("--frame-start", type=int, default=eg.REAL_FRAME_START)
    parser.add_argument("--frame-step", type=int, default=eg.REAL_FRAME_STEP)
    parser.add_argument("--json", default=os.path.join(gio.GOLDEN_ROOT, "bench", "latency_3090.json"))
    args = parser.parse_args()

    conditions = OrderedDict(started=eg.now(), gpu_before=gpu_snapshot(), load_before=load_snapshot())
    print("before:", json.dumps(conditions, indent=1))

    S_max = max(gio.S_VALUES)
    real_all, indices, info, _ = eg.real_images(S_max, args.video, args.frame_start, args.frame_step)
    inputs = {"synthetic": {S: eg.synthetic_images(S) for S in gio.S_VALUES},
              "real": {S: real_all[:, :S].contiguous() for S in gio.S_VALUES}}
    # frames are nested across S: the S-frame real input is the first S frames (same as extract_golden)
    for S in gio.S_VALUES:
        assert torch.equal(inputs["real"][S], eg.preprocess([os.path.join(gio.GOLDEN_ROOT, info["png"][str(i)]["path"])
                                                             for i in indices[:S]]))

    conditions["ckpt_sha256"] = eg.verify_checkpoint(args.ckpt)
    model = eg.build_model(args.ckpt)
    conditions["weights_bytes"] = torch.cuda.memory_allocated()
    conditions["env"] = eg.env_info()
    conditions["protocol"] = (f"input on GPU; sync, model(x), sync under inference_mode; N_WARM={N_WARM} "
                              f"(+{N_WARM_FIRST_EXTRA} on the first case), N_TIMED={N_TIMED}, min reported; "
                              "shipped then fp32 per case; reset_peak_memory_stats before the timed runs; "
                              "case order S outer, kind inner (t4_bench)")
    conditions["modes"] = {"shipped": eg.mode_description("shipped"), "fp32": eg.mode_description("fp32")}
    conditions["inputs"] = {"synthetic": eg.SYNTHETIC_RECIPE,
                            "real": f"{os.path.basename(args.video)} frames {indices} (first S), "
                                    f"crop {info.get('crop_box')}, load_and_preprocess_images(mode="
                                    f"{eg.PREPROCESS_MODE!r}, image_resolution={eg.IMAGE_RESOLUTION})"}
    conditions["gpu_after_model_load"] = gpu_snapshot()
    conditions["load_at_measurement_start"] = load_snapshot()

    results = OrderedDict((kind, OrderedDict()) for kind in gio.KINDS)
    with torch.inference_mode():
        first = True
        for S in gio.S_VALUES:
            for kind in gio.KINDS:
                res = run_case(model, inputs[kind][S], first)
                res["loadavg_1m_after_case"] = load_snapshot()["loadavg_1m"]
                first = False
                results[kind][str(S)] = res
                print(f"S={S} {kind:9s} shipped {res['shipped_ms']} (min {res['shipped_min_ms']}) ms, "
                      f"fp32 {res['fp32_ms']} (min {res['fp32_min_ms']}) ms, peak "
                      f"{res['peak_mem_bytes'] / 2**30:.3f} / {res['fp32_peak_mem_bytes'] / 2**30:.3f} GiB, "
                      f"load1 {res['loadavg_1m_after_case']}", flush=True)

    conditions["gpu_after"] = gpu_snapshot()
    conditions["load_after"] = load_snapshot()
    conditions["finished"] = eg.now()
    out = OrderedDict(results)
    out["conditions"] = conditions
    os.makedirs(os.path.dirname(args.json), exist_ok=True)
    with open(args.json, "w") as f:
        json.dump(out, f, indent=1)
    print(f"written {args.json}")


if __name__ == "__main__":
    main()
