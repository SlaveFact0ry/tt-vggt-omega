# tt-vggt-omega

> **Noncommercial research use only.**
> This repository uses the VGGT-Omega Research Materials ([facebookresearch/vggt-omega][vggt-omega] @ `48b23c8`) under the FAIR Noncommercial Research License, and is distributed under that same licence ([`LICENSE`](./LICENSE)).
> Model weights, tensors derived from them, and golden or reference output tensors are not part of this repository.

tt-vggt-omega ports the VGGT-Omega checkpoint `vggt_omega_1b_416_reproduce.pt` to a single Tenstorrent p150a board.
It adapts the fused path of [tt-vggt][tt-vggt] (`ttnn_vggt_fused.py`, `fused_tables.py`), which runs VGGT-1B on one p150a, to the VGGT-Omega architecture.
It is meant for noncommercial research on running VGGT-Omega on Tenstorrent hardware.

The port targets one input shape, 336×512 (height × width), with 1 to 4 frames and batch size 1.

## Status

Porting is in progress, at the preparation stage.
There are no device results yet.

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
  NOTICE                       # which files derive from changh95/tt-vggt @51e97e7 (Apache-2.0)
  third_party/APACHE-2.0.txt   # Apache-2.0 license text
  README.md                    # noncommercial research use only; states use of the VGGT-Omega Research Materials
  .gitignore                   # weights/ .venv-gpu/ golden/ probe/ref/*.pt probe/device/*.pt
  models/demos/vggt_omega/tt/  # port code
  models/tests/                # host proofs, fake-ttnn dry run
  port/                        # LOG.md, results/, stage1/, profile/
  golden/                      # reference tensors, never committed
```

## License

This repository as a whole is distributed under the FAIR Noncommercial Research License in [`LICENSE`](./LICENSE).
Its clauses include the following conditions:

- Clause 1.b.i: the Research Materials "or any outputs or results of the Research Materials" must not be used "in connection with any commercial uses or for any uses other than Noncommercial Research Uses".
- Clause 1.b.ii: distribution of the Research Materials "and any derivative works thereof" is subject to the licence; whoever distributes them "may only do so under the terms of this Agreement" and must "provide a copy of this Agreement".
- Clause 1.b.iii: a publication of research results obtained in connection with the Research Materials "must acknowledge the use of Research Materials".
- Clause 1.b.iv: use "must comply with applicable laws and regulations" and adhere to the FAIR Acceptable Use Policy, which is part of [`LICENSE`](./LICENSE).

Certain files are derived from changh95/tt-vggt @ `51e97e7`, which is licensed under the Apache License 2.0.
Those files are listed in [`NOTICE`](./NOTICE).
The Apache License 2.0 text is in [`third_party/APACHE-2.0.txt`](./third_party/APACHE-2.0.txt).

[vggt-omega]: https://github.com/facebookresearch/vggt-omega
[tt-vggt]: https://github.com/changh95/tt-vggt
[tt-metal]: https://github.com/tenstorrent/tt-metal
