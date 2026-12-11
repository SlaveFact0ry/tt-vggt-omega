# SPIKE-G: `ttnn.generic_op` on the p150a

A spike, not part of the port. It answers one question: can a kernel kept in this repository be run through
`ttnn.generic_op` on one p150a (Blackhole)? "It does not work" is a valid answer. The spike has no workarounds: a
failing step ends its run, and the full error text goes into the JSON and the log. The port class is not used or
changed.

Background: tt-metal's `tests/ttnn/unit_tests/operations/debug/test_generic_op.py::test_eltwise_exp` (pinned
`8b98410e730`) is skipped on Blackhole ("Not tested / built for Blackhole"), so this path has not been tested here.

## Steps

Run one step per process, only through the watchdog, and only after the previous step passed. Any other way of
starting the driver makes it refuse (rc 2) before it imports `ttnn`.

```
port/device/board_run.sh spikeg_g1 600 --wait 30 --logs port/results/SPIKE-G_device --owner agent-SPIKEG -- \
  port/spike/generic/spike_generic.py --step g1
port/device/board_run.sh spikeg_g2 600 --wait 30 --logs port/results/SPIKE-G_device --owner agent-SPIKEG -- \
  port/spike/generic/spike_generic.py --step g2
port/device/board_run.sh spikeg_g3 300 --wait 30 --logs port/results/SPIKE-G_device --owner agent-SPIKEG -- \
  port/spike/generic/spike_generic.py --step g3
port/device/board_run.sh spikeg_g4 300 --wait 30 --logs port/results/SPIKE-G_device --owner agent-SPIKEG -- \
  port/spike/generic/spike_generic.py --step g4
```

| step | what | pass |
|------|------|------|
| g1 | eager, compute kernel from the tt-metal tree; 1, 64, 704 tiles on the device's own grid | per count: the call returned, shape and dtype as expected, all values finite, pcc64 vs `torch.exp` >= 0.9999 |
| g2 | as g1, with the compute kernel copy in this repository passed as an absolute path | as g1 |
| g3 | program cache: call A, then B (same input, new output), then C (new input buffer) at 64 tiles | A correct; B adds no cache entry; C matches `exp(X2)` and differs from A |
| g4 | trace of `ttnn.add(generic_exp(x), x)`: eager first, then capture, 3 replays, release | the 3 replays are bit-equal to each other and to the eager result |

The 0.9999 threshold is the driver's own choice for this spike. The module docstring of `spike_generic.py` documents
the JSON fields and exit codes.

## Kernel copy

`models/demos/vggt_omega/tt/kernels/eltwise_sfpu.cpp` is an unmodified, byte-identical copy of tt-metal's
`tests/tt_metal/tt_metal/test_kernels/compute/eltwise_sfpu.cpp` at commit `8b98410e730` (Apache-2.0; its SPDX header
is kept). sha256 `94e54c0d6f232d5a26f395a1700ce2dfa419fd626e40698ad0a78076268fab0a`. The driver checks that the two
files are identical before it imports `ttnn`, and refuses `--kernel repo` if they are not. Only the compute kernel is
copied: the reader and writer stay in the tt-metal tree.
