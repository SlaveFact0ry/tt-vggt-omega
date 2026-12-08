"""Category accounting of reference/bench_3090_stages.py on a toy CPU module (CUDA synchronisation stubbed,
a fake clock that advances by 1 s per read): top-level-only timing, call counts, other = total - sum."""

import torch
import torch.nn as nn

from models.demos.vggt_omega.reference import bench_3090_stages as bs


class Leaf(nn.Module):
    def forward(self, x):
        return x + 1


class Outer(nn.Module):
    def __init__(self):
        super().__init__()
        self.inner = Leaf()

    def forward(self, x):
        return self.inner(x) * 2


class Toy(nn.Module):
    def __init__(self):
        super().__init__()
        self.a = Leaf()
        self.b = nn.ModuleList([Leaf(), Leaf()])
        self.c = Outer()

    def forward(self, x):
        x = self.a(x)
        for m in self.b:
            x = m(x)
        x = x - 3          # inline step: not a module, lands in other
        return self.c(x)


class FakeClock:
    def __init__(self):
        self.t = -1.0

    def __call__(self):
        self.t += 1.0
        return self.t


def _setup():
    model = Toy()
    # c.inner is categorised as "b" but runs inside c: nested, not timed
    entries = [("a", "a", model.a), ("b", "b.0", model.b[0]), ("b", "b.1", model.b[1]), ("c", "c", model.c),
               ("b", "c.inner", model.c.inner)]
    syncs = []
    return model, entries, (lambda: syncs.append(1)), syncs


def test_top_level_timing_counts_and_other():
    model, entries, sync, syncs = _setup()
    clock = FakeClock()
    timer = bs.StageTimer(entries, sync, clock)
    recs = bs.hooked_runs(model, torch.zeros(2), timer, warmup=1, runs=2, sync=sync, clock=clock)
    assert len(recs) == 2
    for r in recs:
        assert r["calls"] == {"a": 1, "b": 2, "c": 1}
        assert r["nested"] == {"a": 0, "b": 1, "c": 0}
        ms = r["ms"]
        # clock reads: t0, (pre, post) x 4 top-level calls, t1 -> each call 1 s, total 9 s
        assert ms == {"a": 1000.0, "b": 2000.0, "c": 1000.0, "other": 5000.0, "total": 9000.0}
        assert ms["other"] == ms["total"] - (ms["a"] + ms["b"] + ms["c"])
    # per forward: 2 around the forward + 2 per top-level call (nested call: none); 3 forwards
    assert len(syncs) == 3 * (2 + 2 * 4)
    assert timer.handles == []
    calls, nested, ok = bs.check_calls(recs, {"a": 1, "b": 2, "c": 1})
    assert calls == {"a": 1, "b": 2, "c": 1} and nested["b"] == 1 and not ok   # nested call -> not ok
    assert bs.check_calls(recs, {"a": 1, "b": 3, "c": 1})[2] is False


def test_hooks_removed_and_summary():
    model, entries, sync, _ = _setup()
    entries = entries[:4]
    clock = FakeClock()
    timer = bs.StageTimer(entries, sync, clock)
    recs = bs.hooked_runs(model, torch.zeros(2), timer, warmup=0, runs=3, sync=sync, clock=clock)
    assert bs.check_calls(recs, {"a": 1, "b": 2, "c": 1})[2] is True
    before = dict(timer.calls)
    model(torch.zeros(2))                                   # hooks removed: nothing recorded
    assert timer.calls == before and timer.stack == []
    recs[1]["ms"]["total"] -= 0.5                           # make run 1 the fastest
    s = bs.summarise_hooked(recs)
    assert s["min_run_index"] == 1
    assert s["hooked_total_ms"]["min"] == 8999.5
    assert s["category_min_ms"]["a"] == 1000.0 and "total" not in s["category_min_ms"]
    assert len(s["runs_ms"]) == 3


def test_expected_calls():
    assert bs.expected_calls(1) == {"patch_embed": 1, "backbone": 24, "final_ln": 1, "frame": 24, "global": 19,
                                    "register": 5, "camera": 1, "dense": 1}
    assert bs.expected_calls(4)["dense"] == 1 and bs.expected_calls(9)["dense"] == 2
