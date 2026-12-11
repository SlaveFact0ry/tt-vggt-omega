# tt-vggt-omega

> **Noncommercial research use only.**
> This repository uses the VGGT-Omega Research Materials ([facebookresearch/vggt-omega][vggt-omega] @ `48b23c8`) under the FAIR Noncommercial Research License, and is distributed under that same licence ([`LICENSE`](./LICENSE)).
> Model weights, tensors derived from them, and golden or reference output tensors are not part of this repository.

tt-vggt-omega ports the VGGT-Omega checkpoint `vggt_omega_1b_416_reproduce.pt` to a single Tenstorrent p150a board.
It adapts the fused path of [tt-vggt][tt-vggt] (`ttnn_vggt_fused.py`, `fused_tables.py`), which runs VGGT-1B on one p150a, to the VGGT-Omega architecture.
It is meant for noncommercial research on running VGGT-Omega on Tenstorrent hardware.

The port targets one input shape, 336×512 (height × width), with 1 to 4 frames and batch size 1.

## Status

The integration task (P-4) and the profile-data task (P-5) of the porting stage were run on one p150a on 2026-12-08.
The P-4 gate, the required PCC line of `port/CONTEX.md` section 5, is a provisional pass by the project owner's judgement of 2026-12-08.
The gate is confirmed when the PCC of scene C (`real_indoor`) is in.

### Accuracy (PCC)

`pcc64` is the Pearson correlation coefficient computed in float64 (`models/demos/vggt_omega/metrics.py`) between a port output and the fp32 torch reference output.
The required line is `pcc64` ≥ 0.99 for each of the four outputs `pose_enc`, `depth`, `depth_conf` and `camera_and_register_tokens`.
The table gives, per S, the minimum `pcc64` over the four outputs and the output it comes from (default path, P-4 run e3).

| S (frames) | Synthetic input | Real input (`desert_road`) |
| --- | --- | --- |
| 1 | 0.99945669 (`depth_conf`) | 0.99958599 (`depth`) |
| 2 | 0.99817776 (`depth_conf`) | 0.99966593 (`depth`) |
| 3 | 0.99834076 (`depth_conf`) | 0.99958384 (`depth`) |
| 4 | 0.99846684 (`depth_conf`) | 0.99956702 (`depth`) |

All 40 values of run e3 (4 outputs × 10 cases) are ≥ 0.99.
The ten cases include a second real scene, `real_tabletop`, whose reference exists for S = 1 and 2 only; its minimums are 0.99973978 (S = 1) and 0.99964204 (S = 2).
The P-5 runs b1 and b2 gave the same synthetic `pcc64` values as run e3, to the last float digit.

### Latency

`e2e_ms` is the best of 3 timed calls of the traced forward pass, after one untimed call, measured from the call to its finished host outputs (host embedding, upload, trace execution, output read and host post-processing).
Conditions: synthetic input, 336×512, batch size 1, one p150a, default path (attention = matmul), all four traces live.

| S (frames) | P-4 `e2e_ms` (ms), run e3 | P-5 `e2e_ms` (ms), run b1 |
| --- | --- | --- |
| 1 | 105.11 | 105.12 |
| 2 | 209.35 | 210.88 |
| 3 | 330.84 | 333.33 |
| 4 | 470.99 | 469.70 |

The synthetic `e2e_ms` of the other P-4 runs (e1, e2, e4, e5) lies within 105.24–105.60, 208.96–211.59, 331.80–333.18 and 468.58–472.51 ms for S = 1 to 4 (`port/results/P-4.md`, section 5.2 and the added section on the 16-pair cross-replay run).

### SDPA attention

SDPA attention exists as a knob and is not the default; the default attention path is matmul (`port/CONTEX.md` section 2).
In the port class it is `FusedConfig.ATTN` (`"matmul"` or `"sdpa"`, read from the sub-knob `VGGT_FUSED_ATTN`, default `"matmul"`) in `models/demos/vggt_omega/tt/ttnn_vggt_omega.py`.
The driver `port/device/e2e_driver.py` selects it with `--attn matmul|sdpa` (default `matmul`).
The SDPA path was measured once, in the P-5 run of 2026-12-08, at S = 1 and S = 4 only (two traces live, for S = 1 and S = 4), with the same `e2e_ms` and `pcc64` definitions as above:

| Input | S (frames) | `e2e_ms` (ms) | Minimum `pcc64` over the four outputs |
| --- | --- | --- | --- |
| Synthetic | 1 | 68.86 | 0.99941863 |
| Real (`desert_road`) | 1 | 68.63 | 0.99955989 |
| Synthetic | 4 | 238.00 | 0.99835936 |
| Real (`desert_road`) | 4 | 240.70 | 0.99933855 |

### Not done in this stage

- Scene C (`real_indoor`) has not been measured, so the P-4 gate is not yet confirmed.
- Optimisation is not part of the porting stage (`port/CONTEX.md` section 1): the knob defaults of tt-vggt `51e97e7` are unchanged, and P-5 gives tables and raw data only, without bottleneck analysis or optimisation proposals.

### Full results and licence

Full results, in Korean, are in `port/results/P-4.md` (integration) and `port/results/P-5.md` (profile data); the P-5 raw data under `port/profile/` is not committed.
Earlier tasks: `port/results/P-0.md`, `port/stage1/RESULT.md` (P-1), `port/results/P-2.md`, `port/results/P-2_3.md` and `port/results/P-3.md`.
This repository is distributed under the FAIR Noncommercial Research License ([`LICENSE`](./LICENSE)), and files derived from changh95/tt-vggt @ `51e97e7` or copied from tenstorrent/tt-metal @ `8b98410e730` carry the Apache-2.0 notice ([`NOTICE`](./NOTICE), [`third_party/APACHE-2.0.txt`](./third_party/APACHE-2.0.txt)); see [License](#license).

## Pinned versions

| Component | Commit |
| --- | --- |
| [facebookresearch/vggt-omega][vggt-omega] | `48b23c8` |
| [changh95/tt-vggt][tt-vggt] | `51e97e7` |
| [tenstorrent/tt-metal][tt-metal] | `8b98410e730` |

## Project structure

```text
tt-vggt-omega/
  LICENSE                      # FAIR Noncommercial Research License, copied from vggt-omega @48b23c8
  NOTICE                       # which files derive from changh95/tt-vggt @51e97e7 or copy tenstorrent/tt-metal @8b98410e730 (Apache-2.0)
  third_party/APACHE-2.0.txt   # Apache-2.0 license text
  README.md                    # noncommercial research use only; states use of the VGGT-Omega Research Materials
  .gitignore                   # weights/ golden/ .venv-gpu/, Python caches, generated/ port/profile/ port/BOARD.lock, probe/* except REPORT.md and reuse_table.md, vggt-omega/ .vscode/
  models/demos/vggt_omega/tt/  # port code
  models/tests/                # host proofs, fake-ttnn dry run
  port/                        # CONTEX.md, LOG.md, PUBLISH_CHECK.md, device/, results/, spike/, stage1/ (port/profile/ is ignored raw profile data)
  port/spike/generic/          # generic_op spike (SPIKE-G): driver and an unmodified tt-metal test kernel (Apache-2.0, see NOTICE); not part of the port
  probe/                       # REPORT.md, reuse_table.md from the probing stage; the rest of probe/ is not committed
  golden/                      # reference tensors, never committed
```

## Acknowledgements

This port adapts [changh95/tt-vggt][tt-vggt] @ `51e97e7`, which runs VGGT-1B on one p150a.
The tt-vggt README at that commit lists the following credits (the local path given in its third item is omitted here):

- **VGGT model**: Meta AI, `facebookresearch/vggt`, Apache 2.0.
- **Tenstorrent SDK** (`tt-metal`, `tt-nn`): Tenstorrent, Apache 2.0.
- **Sibling `mast3r` port** on the same hardware provided the ttnn layout-handling pattern reference.

## License

This repository as a whole is distributed under the FAIR Noncommercial Research License in [`LICENSE`](./LICENSE).
Its clauses include the following conditions:

- Clause 1.b.i: the Research Materials "or any outputs or results of the Research Materials" must not be used "in connection with any commercial uses or for any uses other than Noncommercial Research Uses".
- Clause 1.b.ii: distribution of the Research Materials "and any derivative works thereof" is subject to the licence; whoever distributes them "may only do so under the terms of this Agreement" and must "provide a copy of this Agreement".
- Clause 1.b.iii: a publication of research results obtained in connection with the Research Materials "must acknowledge the use of Research Materials".
- Clause 1.b.iv: use "must comply with applicable laws and regulations" and adhere to the FAIR Acceptable Use Policy, which is part of [`LICENSE`](./LICENSE).

Certain files are derived from changh95/tt-vggt @ `51e97e7`, which is licensed under the Apache License 2.0.
Those files are listed in [`NOTICE`](./NOTICE).
The file `port/spike/generic/kernels/eltwise_sfpu.cpp` is an unmodified copy from tenstorrent/tt-metal @ `8b98410e730`, which is licensed under the Apache License 2.0; it is listed in [`NOTICE`](./NOTICE) as well.
The Apache License 2.0 text is in [`third_party/APACHE-2.0.txt`](./third_party/APACHE-2.0.txt).

[vggt-omega]: https://github.com/facebookresearch/vggt-omega
[tt-vggt]: https://github.com/changh95/tt-vggt
[tt-metal]: https://github.com/tenstorrent/tt-metal
