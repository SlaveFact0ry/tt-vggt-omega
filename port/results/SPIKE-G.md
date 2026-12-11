# SPIKE-G: `ttnn.generic_op`가 p150a에서 쓸 수 있는 길인지 확인

상태(2026-12-11, 구현 에이전트):

- 이 문서는 구현 에이전트가 실행 파일(`port/results/SPIKE-G_device/`), 드라이버, `port/LOG.md`, tt-metal 소스를 읽고 썼습니다. 이 문서를 쓰고 고치는 동안 보드를 열지 않았고, 실제 `ttnn`을 불러오지 않았고, 코드를 고치지 않았고, pytest를 돌리지 않았습니다.
- 검증 A차(`port/results/SPIKE-G_verify.md`의 `## A차`)를 거쳤습니다. 결과는 막힘 0, 고칠 것 4, 참고 6이고, 다시 계산한 값 약 300개 중 불일치는 0개입니다.
- 그 뒤 A차의 고칠 것 1~4와 참고 5~7을 반영해 고쳤습니다(검증 뒤 수정). 고친 곳은 1절의 한계 문장과 표, 3.0.1절(규칙 이행, 새 절), 3.1절의 캐시 항목 문장, 3.2절의 다시 컴파일 문장, 3.3절의 해시 필드·캐시 적중 근거·런타임 인자 갱신, 5절, 6절의 리셋 줄, 7절 (b), 8절입니다. 같은 때 2.1절의 잘못된 절 참조("2.5절" → "3.2.1절")도 고쳤습니다. 이 수정분은 검증 B차(`port/results/SPIKE-G_verify.md`의 `## B차: A차 뒤의 수정분`)에서 확인했습니다. 결과는 막힘 0, 고칠 것 0, 참고 3이고, B차가 본 판은 423줄입니다. B차는 이 문장 하나만 바꾼 것을 뺀 나머지 내용을 확인했고, A차 판과의 줄 단위 비교는 하지 못했습니다.

사용자 지시(글자 그대로, `port/LOG.md` 2026-12-11 "21:38 SPIKE-G: 사용자 지시" 항목에서 옮김):

> 작업 SPIKE-G: ttnn.generic_op가 p150a에서 쓸 수 있는 길인지 확인 (예산 2 h, 넘으면 중단하고 보고)
>
> 배경: 포트 레포 안에 직접 쓴 커널을 두고 ttnn.generic_op로 부르는 길을 검토한다. 고정 태그의 tests/ttnn/unit_tests/operations/debug/test_generic_op.py는 Blackhole에서 건너뛰게 되어 있어("Not tested / built for Blackhole") 검증되지 않은 길이다. "안 된다"도 유효한 결과다. 우회 구현은 하지 않는다.
>
> 단계마다 통과해야 다음으로 간다. 실패하면 그 단계에서 멈추고 오류 전문을 보고한다.
>
> G1. eager, 트리 안 커널
>     - 위 테스트의 test_eltwise_exp를 p150a 코어 격자에 맞춰 옮긴다(커널은 tt-metal 트리의 기존 파일 그대로).
>     - 타일 수 1, 64, 704로 돌려 torch.exp 대비 float64 PCC와 최대 오차를 적는다.
>
> G2. 레포 안 커널 경로
>     - 같은 compute 커널 파일을 포트 레포(models/demos/vggt_omega/tt/kernels/)에 복사하고 그 경로로 부른다.
>     - 절대 경로가 거부되면 오류를 적고, KernelDescriptor.SourceType에 다른 값이 있는지 소스에서 확인해 보고한다.
>
> G3. 프로그램 캐시
>     - 같은 호출을 두 번 해서 두 번째가 캐시를 타는지, 입력 텐서를 바꿔도 결과가 맞는지 확인한다.
>
> G4. 트레이스
>     - generic_op 하나와 기존 op 하나(ttnn.add)를 이은 작은 그래프를 캡처하고 3회 재생한다. 재생끼리, 그리고 eager와 비트 단위로 같은지 확인한다.
>     - 포트의 트레이스 규칙을 지킨다: 캡처 전에 eager로 한 번 돌리고, 트레이스가 살아 있는 동안 eager로 돌리지 않는다.
>
> 규칙: 실행마다 제한 시간을 건다. 멈춤이 나면 SIGINT·SIGTERM만 쓰고 kill -9는 쓰지 않는다. 리셋은 사용자 승인 뒤에만 한다. BOARD.lock을 쓴다. ~/tt-metal은 고치지 않는다. 스파이크 코드는 port/spike/generic/에 두고 포트 클래스는 건드리지 않는다.
>
> 출력: port/results/SPIKE-G.md (단계별 통과·실패, 명령, 오류 전문, 재지 않은 것).

이 문서는 무엇이 돌았고 무엇이 관찰되었는지만 적습니다. `generic_op`를 쓸지 말지, 다음 단계, 커널 설계는 적지 않습니다.

## 1. 요약

네 단계가 모두 통과했습니다. 네 실행 모두 종료 코드 0이었고 멈춤은 없었습니다(`events.log`의 `program exit rc=0` 줄 넷, 각 JSON의 `exit_code` 0, `pass` true, `failed_at` null).

| 단계 | 결과 | 핵심 근거(출처) |
| --- | --- | --- |
| G1 eager, 트리 안 커널 | 통과 | 1·64·704 타일 모두 `torch.exp` 대비 `pcc64` ≥ 0.99997(0.9999710182 / 0.9999719685 / 0.9999718757), 최대 절대 오차 셋 다 0.011289669. 704 타일은 코어 묶음 둘(44코어 × 7, 66코어 × 6)로 돌았습니다. `ttnn.exp`와 셋 다 비트 단위로 같습니다(`spikeg_g1.json`). |
| G2 레포 안 커널 경로 | 통과 | 레포 사본을 절대 경로로 넘겼고 거부되지 않았습니다. 세 타일 수의 `pcc64`, 최대 오차, `ttnn.exp`와의 비트 동일성이 G1과 같습니다. 디스크립터 해시와 호출 시간은 G1과 다릅니다(`spikeg_g2.json`). |
| G3 프로그램 캐시 | 통과 | 64 타일. A 캐시 항목 0 → 1, B 1 → 1(A와 비트 단위로 같음), C(다른 입력 버퍼, 다른 데이터) 1 → 1, C는 `exp(X2)` 대비 `pcc64` 0.9999718214, `exp(X1)` 대비 0.0068(`spikeg_g3.json`). |
| G4 트레이스 | 통과 | 64 타일. `z = ttnn.add(generic_exp(x), x)`의 재생 셋이 eager와, 그리고 서로 비트 단위로 같습니다(다른 원소 0 / 65536). 다른 데이터 D2의 재생은 `exp(D2) + D2` 대비 `pcc64` 0.9999782194입니다. 해제 뒤 정리 오류는 없습니다(`spikeg_g4.json`). |

이 결과의 한계(자세한 것은 6절):

- 커널은 tt-metal 시험 커널을 고치지 않은 사본입니다. 포트를 위해 직접 쓴 커널은 시도하지 않았습니다.
- G3과 G4는 64 타일, 코어 묶음 하나(64코어 × 1)로만 돌았습니다. 묶음 둘의 경우는 G1·G2의 eager에서만 돌았습니다.
- `SourceType.SOURCE_CODE`는 시도하지 않았습니다.
- 각 단계는 한 번씩 돌렸습니다.

## 2. 무엇을 어떻게 옮겼나

### 2.1 원 테스트

원 테스트는 tt-metal `8b98410e730`의 `tests/ttnn/unit_tests/operations/debug/test_generic_op.py` 15~135줄 `test_eltwise_exp`입니다. 아래는 이 문서를 쓰며 직접 읽은 것입니다.

- 15줄: `@skip_for_blackhole("Not tested / built for Blackhole")`.
- 16줄: 타일 수는 `[1, 12, 64, 128]`입니다.
- 19줄: 입력은 seed 없는 `torch.rand(shape).to(torch.bfloat16)`입니다.
- 40~42줄: 코어 격자를 `ttnn.CoreCoord(7, 7)`(8 × 8)로 고정하고 `ttnn.split_work_to_cores(all_cores, num_tiles)`로 나눕니다.
- 43~45줄: 둘째 코어 묶음이 비어 있어야 한다고 단언합니다. 단언 메시지는 compute 커널이 타일 수를 컴파일 시 인자로 받아 묶음 둘을 지원하지 않는다고 적습니다.
- 77줄: compute 커널의 컴파일 시 인자는 `[work_per_core1, 1]`입니다.
- 90~91줄, 98~99줄: reader·writer는 `ttnn/cpp/ttnn/operations/eltwise/unary/device/kernels/dataflow/`의 `reader_unary_interleaved_start_id.cpp`, `writer_unary_interleaved_start_id.cpp`이고 `SourceType.FILE_PATH`를 명시합니다.
- 108~109줄: compute 커널은 `tests/tt_metal/tt_metal/test_kernels/compute/eltwise_sfpu.cpp`입니다. `source_type`은 주석 처리되어 있고 기본값(`FILE_PATH`)에 기댑니다. `port/LOG.md` 21:38 항목은 "커널 셋은 트리 안 상대 경로, `SourceType.FILE_PATH`"라고 적었는데, compute 커널은 명시가 아니라 기본값이라는 점만 다릅니다(nanobind의 기본값은 3.2.1절).
- 123~134줄: `ttnn.generic_op` 뒤 `ttnn.exp(input_tensor)`를 돌리고 `torch.allclose`로 단언합니다.

### 2.2 스파이크에서 다른 점

드라이버는 `port/spike/generic/spike_generic.py`(커밋 `5c2bbcf`, 832줄)입니다. 줄 번호는 그 파일의 것입니다.

| 항목 | 원 테스트 | 스파이크 | 출처 |
| --- | --- | --- | --- |
| 코어 격자 | 8 × 8 고정(40줄) | 장치가 알려 주는 `compute_with_storage_grid_size()` 전체. 이 보드에서 11 × 10(각 JSON의 `device.grid` `[11, 10]`) | 드라이버 299~301줄 |
| 코어 묶음 둘 | 단언으로 금지(43~45줄) | 둘째 묶음이 있으면 같은 compute 커널 파일로 `KernelDescriptor`를 묶음마다 하나씩, 그 묶음의 타일 수를 컴파일 시 인자로 둡니다 | 드라이버 302~304줄, 339~342줄 |
| compute 커널의 `core_ranges` | `core_grid` | 묶음(`group`) | 드라이버 340줄 |
| reader·writer 런타임 인자 | 묶음 하나의 코어마다 `[주소, 타일 수, 시작 타일]` | 묶음 둘의 코어를 차례로 돌며 같은 꼴. 합이 타일 수와 다르면 예외 | 드라이버 318~328줄 |
| 타일 수 | 1, 12, 64, 128 | G1·G2 1, 64, 704. G3·G4 64 | 드라이버 115~116줄 |
| 입력 데이터 | seed 없는 `torch.rand` | `torch.Generator().manual_seed(seed)`의 `torch.rand`를 bf16으로. 첫 데이터 seed 0, 둘째 데이터 seed 1 | 드라이버 117줄, 252~254줄 |
| `source_type` | reader·writer 명시, compute 기본값 | 셋 다 `FILE_PATH` 명시 | 드라이버 330~342줄 |
| 판정 | `ttnn.exp`와 `torch.allclose` | 1차: bf16으로 반올림한 입력의 `torch.exp`를 float64로 계산해 `pcc64` ≥ 0.9999(드라이버 자체 문턱, 프로젝트 기준선 아님), 모양, dtype, 유한성. 덧붙인 기록: `ttnn.exp`와의 비트 비교와 `torch.allclose`(판정하지 않음) | 드라이버 118~119줄, 400~407줄, 428~437줄 |
| 기록 | 로그만 | 캐시 항목 전후, 호출 시간, 버퍼 주소, `ttnn.compute_program_descriptor_hash` | 드라이버 351~376줄 |

### 2.3 같은 점

드라이버에서 직접 대조했습니다.

- 입력·출력 텐서: bf16, `TILE_LAYOUT`, `DRAM_MEMORY_CONFIG`, 출력은 `ttnn.allocate_tensor_on_device`로 미리 잡습니다(드라이버 257~272줄, 원 테스트 23~37줄).
- CB: 입력 CB 0, 출력 CB 16, 페이지 2 × 1024 바이트, 전체 2 페이지, bf16(드라이버 127~129줄, 306~313줄, 원 테스트 48~72줄).
- 커널 파일: reader·writer는 원 테스트와 같은 트리 안 상대 경로입니다(드라이버 125~126줄). compute 커널은 G1에서 원 테스트와 같은 트리 안 상대 경로이고(123줄), G2~G4에서는 바이트까지 같은 레포 사본입니다(3.2절).
- 인자: reader 컴파일 시 인자는 `TensorAccessorArgs(x)`, writer는 `[16] + TensorAccessorArgs(out)`, compute는 `[타일 수, 1]`입니다(드라이버 314~316줄, 341줄).
- define: `("SFPU_OP_EXP_INCLUDE", "1")`, `("SFPU_OP_CHAIN_0", "exp_tile_init(); exp_tile(0);")`(드라이버 130줄, 원 테스트 106줄).
- 설정 디스크립터: `ReaderConfigDescriptor`, `WriterConfigDescriptor`, `ComputeConfigDescriptor`, 세마포어 없음(드라이버 331~343줄).
- `port/LOG.md` 21:56 항목은 검증 에이전트가 원 테스트와 줄마다 대조해 "격자와 묶음 둘의 처리만 다름"이라고 보고했다고 적습니다(보고).

### 2.4 조율 세션이 고른 읽기

`port/LOG.md` 21:38 항목에 조율 세션의 선택으로 적힌 것입니다. 사용자가 바꿀 수 있습니다.

- "p150a 코어 격자에 맞춰"는 장치가 알려 주는 격자 전체(11 × 10)를 `split_work_to_cores`에 주는 것으로 읽었습니다.
- 코어 묶음이 둘 생기면 같은 커널 파일을 묶음마다 다른 컴파일 시 인자로 두 번 적습니다. 원 테스트의 8 × 8 격자로 돌아가는 것은 하지 않기로 했습니다.
- G2의 사본은 바이트까지 같은 사본으로 두고 절대 경로로 부릅니다. 거부되면 오류와 `SourceType`의 다른 값을 적고 멈추며, 다른 값으로 다시 시도하지 않기로 했습니다.
- 드라이버는 `board_run.sh` 밖에서는 `import ttnn` 전에 거부하고, 단계마다 따로 실행합니다.

## 3. 단계별 기록

### 3.0 공통

- 드라이버: 커밋 `5c2bbcf`의 `port/spike/generic/spike_generic.py`입니다. 작업 트리의 파일과 커밋 안의 파일 모두 sha256 앞자리가 `56120a2e6edf7049`입니다(이 문서를 쓰며 `sha256sum`으로 확인). 네 JSON의 `git.head`는 `5c2bbcf0e3308ee7f17007d8a03345f8cf914f15`이고, `git.dirty_tracked`는 `port/results/PUB-2.md` 하나입니다.
- 각 JSON의 `env`(접두사 `TT_`, `TTNN_`, `OMEGA_`, `BOARD_`의 변수, `port/device/golden_driver.py` 91줄)에 있는 `TT_` 변수는 `TT_DEVICE_ID`, `TT_METAL_HOME`, `TT_METAL_RUNTIME_ROOT`, `TT_WEIGHTS_REVISION`입니다. `TT_METAL_KERNEL_PATH`는 없습니다.
- 장치 기록(네 JSON의 `device`): `Arch.BLACKHOLE`, 격자 `[11, 10]`, `l1_small_size` 65536, `trace_region_size` 1610612736.
- 실행 순서(`port/LOG.md` 21:56 항목): g1 → g2 → g3은 앞 실행이 종료 코드 0일 때만 이어 돌렸고, G3의 JSON을 본 뒤 g4를 돌렸습니다.
- 드라이버 머리말(12~19줄)의 예시 명령은 `--wait 30 --owner agent-SPIKEG`를 씁니다. 실제로 쓴 명령은 `port/LOG.md` 21:53 항목대로 `--owner coordinator`, `--wait` 없음이고, `events.log`의 `owner=coordinator`가 이와 맞습니다.
- 시간의 뜻(드라이버 355~376줄): `call_ms`는 `synchronize_device` 뒤 `generic_op` 호출부터 그 뒤의 `synchronize_device`가 끝날 때까지입니다. `host_return_ms`는 `generic_op`가 돌아올 때까지입니다. 프로그램 캐시에 없는 첫 호출에는 프로그램 생성(커널 빌드 또는 빌드 캐시에서 불러오기 포함)이 들어갑니다(추론). 실행 시간 표의 "프로그램 시간"은 `events.log`의 `program exit rc=0 after <N>s`이고 `import ttnn`, 장치 열기·닫기를 포함합니다.

| 실행 | `lock taken`(시각) | 프로그램 시간 | 종료 코드 | 제한 | 시작 온도·전력 | 출처 |
| --- | --- | --- | --- | --- | --- | --- |
| `spikeg_g1` | 21:56:50 | 6초 | 0 | 600초 | 44.4 °C, 19.0 W | `events.log` |
| `spikeg_g2` | 21:56:57 | 6초 | 0 | 600초 | 45.0 °C, 19.0 W | `events.log` |
| `spikeg_g3` | 21:57:03 | 4초 | 0 | 300초 | 46.0 °C, 19.0 W | `events.log` |
| `spikeg_g4` | 21:57:25 | 4초 | 0 | 300초 | 45.7 °C, 19.0 W | `events.log` |

네 실행 모두 `tt-smi -s ok: board_type=p150a`이고 `aiclk= 800`, `dram_status=True`입니다(`events.log`, `spikeg_g*_ttsmi_check.txt`).

#### 3.0.1 지시의 "규칙" 이행

| 규칙 | 이행 | 근거 |
| --- | --- | --- |
| 실행마다 제한 시간 | 걸었습니다. g1·g2 600초, g3·g4 300초 | 3.1~3.4절의 명령(`board_run.sh <이름> <제한>`), `events.log`의 `program pid … limit 600s` / `limit 600s` / `limit 300s` / `limit 300s` 줄 |
| `BOARD.lock` 사용 | 썼습니다. 실행 뒤 `port/BOARD.lock`은 없습니다 | `events.log`의 `lock taken: owner=coordinator …` 줄 넷. 실행 뒤 없음은 `port/LOG.md` 21:57 항목, 그리고 이 수정 때(22:11) `test -e port/BOARD.lock`의 종료 코드 1 |
| 멈춤이 나면 SIGINT·SIGTERM만, `kill -9` 금지 | 멈춤이 없어 신호를 보낸 적이 없습니다. `kill -9`도 쓰지 않았습니다 | `events.log`에 네 실행 모두 `program exit rc=0 after <N>s`가 있고 `STOP:` 줄이 없습니다. `port/device/board_run.sh`는 제한 초과나 멈춤 요청이 있을 때 `STOP: <이유>`를 `events.log`에 적습니다(380~388줄). 프로그램에 신호를 보내는 `sig_program`(358~372줄, `kill -INT`와 `kill -TERM`)은 그 `if` 블록(386~433줄) 안의 416줄과 419줄에서만 불립니다. 91줄 주석은 "Never SIGKILL, never a board reset"이라고 적습니다 |
| 리셋은 사용자 승인 뒤에만 | 리셋하지 않았습니다 | 멈춤이 없었고(위), `events.log`와 `port/LOG.md`의 SPIKE-G 항목에 리셋 기록이 없습니다 |
| `~/tt-metal`은 고치지 않음 | 고치지 않았습니다(조율 세션과 구현 에이전트의 진술) | `git --no-optional-locks status --porcelain`의 열 항목이 모두 2026-07-08~2026-09-23에 수정된 것입니다(6절) |
| 스파이크 코드는 `port/spike/generic/` | 그곳에 있습니다 | 아래 `git diff` |
| 포트 클래스는 건드리지 않음 | 건드리지 않았습니다 | 아래 `git diff`에 `models/demos/vggt_omega/tt/ttnn_vggt_omega.py`가 없습니다. 지금 작업 트리에서 고친 추적 파일은 `port/LOG.md`, `port/results/PUB-2.md` 둘입니다(`git status --porcelain`) |

`git --no-optional-locks diff 44d99a9 5c2bbcf --stat`(작업 시작 때의 `main`부터 실행한 드라이버의 커밋까지, 이 수정 때 돌림):

```
 .../demos/vggt_omega/tt/kernels/eltwise_sfpu.cpp   |  80 ++
 port/LOG.md                                        |  68 ++
 port/spike/generic/README.md                       |  43 ++
 port/spike/generic/spike_generic.py                | 832 +++++++++++++++++++++
 4 files changed, 1023 insertions(+)
```

첫 줄의 경로는 git이 줄인 것이고, `--name-only`로 보면 `models/demos/vggt_omega/tt/kernels/eltwise_sfpu.cpp`입니다.

### 3.1 G1: eager, 트리 안 커널 (통과)

명령(`port/LOG.md` 21:53 항목):

```
port/device/board_run.sh spikeg_g1 600 --logs port/results/SPIKE-G_device --owner coordinator -- port/spike/generic/spike_generic.py --step g1
```

`events.log`:

```
2026-12-11 21:56:50 [spikeg_g1] lock taken: owner=coordinator pid=319352 start=2026-12-11T21:56:50+09:00 cmd=port/spike/generic/spike_generic.py --step g1
2026-12-11 21:56:57 [spikeg_g1] program exit rc=0 after 6s (log ~/tt-vggt-omega/port/results/SPIKE-G_device/spikeg_g1.log)
```

JSON의 `start` 21:56:51, `end` 21:56:55, `phases_s`는 `import` 1.346, `open_device` 0.321, `step_g1` 1.697, `close_device` 0.001초입니다. compute 커널로 넘긴 문자열은 `tests/tt_metal/tt_metal/test_kernels/compute/eltwise_sfpu.cpp`(상대 경로), `source_type` `FILE_PATH`입니다.

| 타일 수 | 코어 나눔(코어 수, 묶음, 코어당 타일) | `pcc64`(`torch.exp`, float64) | 최대 절대 오차 | `ttnn.exp`와 | 캐시 항목 전 → 후 | `call_ms` / `host_return_ms` | 입력 / 출력 주소 | 디스크립터 해시 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 1코어, 묶음 하나 `[0,0,0,0]` × 1 | 0.9999710181523679 | 0.011289669125668755 | 비트 단위로 같음, 다른 원소 0 / 1024 | 0 → 1 | 554.4134 / 554.2931 | 5848704 / 5850752 | 2965486067221261444 |
| 64 | 64코어, 묶음 하나 `[0,0,5,9]`, `[6,0,6,3]` × 1 | 0.9999719684628761 | 0.011289669125668755 | 비트 단위로 같음, 다른 원소 0 / 65536 | 2 → 3 | 0.798 / 0.7386 | 5848704 / 5865088 | 4628493551916175567 |
| 704 | 110코어, 묶음 둘: 44코어(`[0,0,3,9]`, `[4,0,4,3]`) × 7, 66코어(`[4,4,4,9]`, `[5,0,10,9]`) × 6 | 0.9999718757140726 | 0.011289669125668755 | 비트 단위로 같음, 다른 원소 0 / 720896 | 3 → 4 | 539.5382 / 539.4401 | 5848704 / 6028928 | 2614828687774277157 |

- 출처는 `spikeg_g1.json`의 `substeps[].results`입니다. 세 경우 모두 `returned` 주소가 `output` 주소와 같습니다.
- 세 경우 모두 `ttnn.exp` 비교의 `allclose_default`(원 테스트가 단언한 것)가 true입니다.
- 704 타일의 `tiles_assigned`는 704입니다. 44 × 7 + 66 × 6 = 704입니다.
- `generic_op` 호출마다 캐시 항목이 1 늘었습니다(`cache_entries_added` 1, 셋 다). 1 타일 호출 뒤(`cache_entries_after` 1)와 64 타일 호출 전(`cache_entries_before` 2) 사이에 항목이 1 늘었습니다. 1 → 2의 원인은 기록으로 판정할 수 없습니다(추론: 덧붙인 `ttnn.exp`). 그 사이에 드라이버가 한 일은 출력 읽기, 덧붙인 `ttnn.exp`와 그 읽기, 해제 셋(드라이버 427~438줄), 그리고 64 타일 입력의 `from_torch`, 출력의 `allocate_tensor_on_device`, 디스크립터 만들기와 해시 계산(415~424줄, `spikeg_g1.log`)입니다. 이 가운데 어느 것이 항목을 만들었는지는 따로 기록되지 않았습니다. 같은 일을 거친 64 타일 호출 뒤와 704 타일 호출 전 사이에는 항목이 3 → 3이라, 64 타일의 `ttnn.exp`는 항목을 더하지 않았습니다. 이 차이의 이유는 조사하지 않았습니다.
- 로그(`spikeg_g1.log`)의 `[spg +3.0] -> ttnn.exp ...`와 다음 줄 `[spg +3.5] -> to_torch ttnn.exp output` 사이에 0.5초가 지났습니다(1 타일 뒤의 `ttnn.exp`).

### 3.2 G2: 레포 안 커널 경로 (통과)

명령(`port/LOG.md` 21:53 항목):

```
port/device/board_run.sh spikeg_g2 600 --logs port/results/SPIKE-G_device --owner coordinator -- port/spike/generic/spike_generic.py --step g2
```

`events.log`:

```
2026-12-11 21:56:57 [spikeg_g2] lock taken: owner=coordinator pid=319755 start=2026-12-11T21:56:57+09:00 cmd=port/spike/generic/spike_generic.py --step g2
2026-12-11 21:57:03 [spikeg_g2] program exit rc=0 after 6s (log ~/tt-vggt-omega/port/results/SPIKE-G_device/spikeg_g2.log)
```

JSON의 `start` 21:56:57, `end` 21:57:01, `phases_s`는 `import` 1.34, `open_device` 0.297, `step_g2` 1.095, `close_device` 0.001초입니다.

커널 기록(`spikeg_g2.json`의 `kernel`):

- 넘긴 경로(`compute_source_passed`): `~/tt-vggt-omega/models/demos/vggt_omega/tt/kernels/eltwise_sfpu.cpp`. 드라이버는 실행 때 레포 루트에서 절대 경로를 만들어 넘기고(201줄), 기록에는 홈 폴더를 `~`로 적습니다(136~141줄).
- `source_type`: `FILE_PATH`.
- 트리 파일 `~/tt-metal/tests/tt_metal/tt_metal/test_kernels/compute/eltwise_sfpu.cpp`의 sha256: `94e54c0d6f232d5a26f395a1700ce2dfa419fd626e40698ad0a78076268fab0a`.
- 레포 사본 `models/demos/vggt_omega/tt/kernels/eltwise_sfpu.cpp`의 sha256: `94e54c0d6f232d5a26f395a1700ce2dfa419fd626e40698ad0a78076268fab0a`.
- `identical`: true. 이 문서를 쓰며 레포 사본의 sha256 앞자리 `94e54c0d6f232d5a`를 다시 확인했습니다.

| 타일 수 | 코어 나눔 | `pcc64` | 최대 절대 오차 | `ttnn.exp`와 | 캐시 항목 전 → 후 | `call_ms` / `host_return_ms` | 입력 / 출력 주소 | 디스크립터 해시 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | G1과 같음 | 0.9999710181523679 | 0.011289669125668755 | 비트 단위로 같음, 0 / 1024 | 0 → 1 | 514.1974 / 514.0878 | 5848704 / 5850752 | 4130019614564598050 |
| 64 | G1과 같음 | 0.9999719684628761 | 0.011289669125668755 | 비트 단위로 같음, 0 / 65536 | 2 → 3 | 0.6824 / 0.6338 | 5848704 / 5865088 | 9088234211181990542 |
| 704 | G1과 같음(44 × 7 + 66 × 6) | 0.9999718757140726 | 0.011289669125668755 | 비트 단위로 같음, 0 / 720896 | 3 → 4 | 532.4269 / 532.32 | 5848704 / 6028928 | 3829340435596396564 |

- `spikeg_g1.json`과 `spikeg_g2.json`을 비교하면(`diff`) 다른 것은 단계 이름, 시각, 잠금 pid, 커널 선택과 경로, `phases_s`, 디스크립터 해시, 호출 시간뿐입니다. 나눔, 정확도, `ttnn.exp` 비교, 캐시 항목 수, 버퍼 주소는 같습니다.
- compute 커널이 G2에서 다시 컴파일되었는지는 직접 기록되지 않았습니다. 첫 호출 514.1974 ms와 `BuildKernels`의 `13/22 hits`(6절)가 다시 컴파일한 경우와 맞는다는 것은 추론입니다.
- 절대 경로는 거부되지 않았습니다. 그래서 지시의 거부 분기("절대 경로가 거부되면 오류를 적고 …")는 일어나지 않았습니다. `SourceType.SOURCE_CODE`는 시도하지 않았습니다.

#### 3.2.1 `KernelDescriptor.SourceType`의 값과 경로 해석 (소스, 이 문서를 쓰며 직접 읽음)

거부가 일어나지 않았지만 지시가 요구한 소스 확인을 적습니다. 모두 tt-metal `8b98410e730`(`git rev-parse` 확인)의 파일이고 경로는 tt-metal 루트 기준입니다.

- `tt_metal/api/tt-metalium/program_descriptors.hpp` 141줄: `enum class SourceType { FILE_PATH, SOURCE_CODE };`. 값은 둘입니다.
- 같은 파일 144줄: `SourceType source_type = SourceType::FILE_PATH;`.
- `ttnn/cpp/ttnn-nanobind/program_descriptors.cpp` 702~708줄: `SourceType`을 `KernelDescriptor` 안의 enum으로 묶고 `FILE_PATH`("Kernel source is a file path"), `SOURCE_CODE`("Kernel source is inline code") 두 값을 내보냅니다.
- 같은 파일 762줄: 생성자의 `source_type` 기본값은 `FILE_PATH`입니다.
- `tt_metal/impl/kernels/kernel.cpp` 50~90줄 `resolve_path`: 절대 경로면 그대로 돌려줍니다(52~54줄). 상대 경로면 현재 작업 폴더(57~62줄), `TT_METAL_KERNEL_PATH`로 정한 커널 폴더(67~72줄, `rtoptions.is_kernel_dir_specified()`일 때), 시스템 커널 폴더(75~78줄), 루트 폴더(81~86줄) 순으로 찾고, 없으면 `TT_THROW("Kernel file {} doesn't exist in any of the searched paths!", ...)`(89줄)입니다.
- 같은 파일 118~122줄 `KernelSource::from_path`: 해석한 경로를 `path_`에 두고, `source_`에는 호출자가 준 경로 문자열을 둡니다. 주석은 `source_`가 "metadata/watcher/hash"에 쓰인다고 적습니다.
- G1의 상대 경로가 위 순서의 어느 단계에서 찾아졌는지는 실행 기록에 없습니다.

### 3.3 G3: 프로그램 캐시 (통과)

명령(`port/LOG.md` 21:53 항목):

```
port/device/board_run.sh spikeg_g3 300 --logs port/results/SPIKE-G_device --owner coordinator -- port/spike/generic/spike_generic.py --step g3
```

`events.log`:

```
2026-12-11 21:57:03 [spikeg_g3] lock taken: owner=coordinator pid=320091 start=2026-12-11T21:57:03+09:00 cmd=port/spike/generic/spike_generic.py --step g3
2026-12-11 21:57:07 [spikeg_g3] program exit rc=0 after 4s (log ~/tt-vggt-omega/port/results/SPIKE-G_device/spikeg_g3.log)
```

JSON의 `start` 21:57:04, `end` 21:57:06, `phases_s`는 `import` 1.336, `open_device` 0.238, `step_g3` 0.025, `close_device` 0.001초입니다. compute 커널은 레포 사본(절대 경로, `kernel.choice` `repo`)이고 64 타일, 묶음 하나(64코어 × 1)입니다.

호출(드라이버 444~516줄, `spikeg_g3.json`):

- A: 새 입력 X1(seed 0, 새 장치 버퍼), 새 출력 OA.
- B: A와 같은 X1 텐서, 새 출력 OB. 디스크립터는 OB의 주소로 다시 만듭니다.
- C: 새 입력 X2(seed 1, 새 장치 버퍼, X1은 그대로 잡혀 있음), 새 출력 OC.

| 호출 | 캐시 항목 전 → 후 | `call_ms` / `host_return_ms` | 입력 / 출력 주소 | 디스크립터 해시 | 정확도 |
| --- | --- | --- | --- | --- | --- |
| A | 0 → 1 | 3.9431 / 3.8818 | 5848704 / 5865088 | 9088234211181990542 | `exp(X1)` 대비 `pcc64` 0.9999719684628761, 최대 절대 오차 0.011289669125668755, 유한 |
| B | 1 → 1 | 0.1077 / 0.0657 | 5848704 / 5881472 | 9088234211181990542 | `exp(X1)` 대비 `pcc64` 0.9999719684628761, 최대 절대 오차 0.011289669125668755, 유한 |
| C | 1 → 1 | 0.1142 / 0.0691 | 5897856 / 5914240 | 9088234211181990542 | `exp(X2)` 대비 `pcc64` 0.999971821408498, 최대 절대 오차 0.011289669125668755, 유한 |

비교(`spikeg_g3.json`):

- B 대 A: 비트 단위로 같음, 다른 원소 0 / 65536, 최대 차이 0.0.
- C 대 `exp(X2)`: 위 표.
- C 대 `exp(X1)`(C가 A의 입력을 다시 썼다면 맞았을 기준): `pcc64` 0.006806256637389007, 최대 절대 오차 1.7130882807543353.
- C 대 A: 비트 단위로 다름, 다른 원소 65125 / 65536, 최대 차이 1.7109375.
- `verdict.observations`: `A_added` 1, `B_bit_equal_A` true, `C_added_cache_entry` false, `descriptor_hash_equal_ABC` true.
- 세 호출의 디스크립터 해시 9088234211181990542는 G2의 64 타일 해시와 같습니다(다른 프로세스, 같은 경로·같은 나눔).

"두 번째가 캐시를 타는지"에 대한 답은 간접 증거입니다. 드라이버가 읽은 `num_program_cache_entries`(드라이버 358줄, 368줄)는 항목 수이고 적중 수가 아닙니다. B와 C가 캐시를 탔다는 근거는 세 가지입니다. 항목 수가 1 → 1로 늘지 않았고, 디스크립터 해시가 A와 같고, `call_ms`가 0.1077 / 0.1142 ms로 A의 3.9431 ms보다 짧습니다. B는 A와 완전히 같은 호출이 아닙니다. 입력 텐서는 같고, 출력 버퍼(OB)가 새것이고, 디스크립터는 OB의 주소로 다시 만들었습니다(드라이버 471~477줄).

드라이버의 통과 기준(머리말 55~57줄, 467~503줄, 511~513줄): A가 X1에 맞음(`pcc64` ≥ 0.9999, 유한, 모양, dtype. A가 실패하면 단계를 끝냄), B가 캐시 항목을 늘리지 않음, C가 X2에 맞음(`pcc64` ≥ 0.9999, 유한, 모양, dtype)이고 A의 출력과 비트 단위로 다름. 판정 `verdict`는 `B.pass`와 `C.pass`로 이루어집니다. B가 A와 비트 단위로 같은지, C가 항목을 늘렸는지, C의 `exp(X1)` 대비 값은 기록만 합니다.

검토가 드라이버가 판정하지 않는다고 지적한 세 조건(`port/LOG.md` 21:56 항목의 고칠 것 (1)~(3))과 JSON에 있는 값입니다. 조율 세션이 JSON에서 확인했다고 `port/LOG.md` 21:57 항목에 적었고, 이 문서를 쓰며 같은 JSON을 다시 읽었습니다.

| 조건 | JSON의 값 | 성립 |
| --- | --- | --- |
| (1) A가 캐시 항목을 늘림 | A `cache_entries_added` 1(0 → 1), `verdict.observations.A_added` 1 | 예 |
| (2) B의 정확도 | B `pcc64` 0.9999719684628761, 유한, A와 비트 단위로 같음 | 예(드라이버 문턱 0.9999 기준) |
| (3) X2가 다른 버퍼·다른 데이터 | C의 입력 주소 5897856, A·B의 입력 주소 5848704. `inputs`의 seed는 X1 0, X2 1. C 출력이 `exp(X2)`에 맞고(`pcc64` 0.99997182) `exp(X1)`에는 맞지 않음(0.0068). C 대 A 다른 원소 65125 / 65536 | 예. 다만 JSON에 X1과 X2의 호스트 데이터를 직접 비교한 기록은 없고, 데이터가 다르다는 것은 seed와 출력 비교에서 나옵니다 |

tt-metal 소스가 해시에 대해 말하는 것:

- 이 문서를 쓰며 직접 읽은 것: `ttnn/cpp/ttnn/operations/generic/device/generic_op_device_operation.cpp` 48~112줄 `compute_program_descriptor_hash`의 커널 해시(53~69줄)는 `kernel_source`, `source_type`, `core_ranges`, `compile_time_args`, `named_compile_time_args`, `defines`, `common_runtime_args.size()`, `hash_named_args_schema(kernel.blaze_named_args)`(이름 붙은 런타임 인자의 틀만, 값은 아님), `runtime_args.size()`, `config.index()`, `config`를 넣습니다. 런타임 인자는 값이 아니라 개수가 들어갑니다. 115~123줄 `compute_program_hash`는 텐서 인자를 쓰지 않습니다(`/*tensor_args*/`). `kernel_source`가 해시에 들어가므로 G1과 G2의 해시가 다른 것과 맞습니다.
- 캐시 적중 때 런타임 인자를 이번 호출의 디스크립터에서 다시 복사한다는 것: 구현 에이전트가 처음 보고했고(`port/LOG.md` 21:53 항목), 검증 A차의 검증 에이전트가 소스에서 확인했으며(`port/results/SPIKE-G_verify.md`의 "런타임 인자 갱신"), 이 수정 때 아래 줄을 직접 열어 같은 내용을 읽었습니다.
  - generic op의 팩토리(`ttnn/cpp/ttnn/operations/generic/device/generic_op_program_factory.hpp` 17줄, `.cpp` 12~36줄)는 `create_descriptor`만 선언합니다. `create_descriptor`는 `operation_attributes.mesh_programs`에 든 이번 호출의 디스크립터를 그대로 돌려줍니다. `ttnn/cpp/ttnn/operations/generic/`에서 `emplace_runtime_args`와 `get_dynamic_runtime_args`를 찾으면 나오는 것이 없습니다(`grep`).
  - `ttnn/api/ttnn/mesh_device_operation_adapter.hpp`의 `DescriptorMeshWorkloadAdapter`(336~337줄, `ProgramDescriptorFactoryConcept` 팩토리용)의 캐시 적중 함수 `apply_descriptor`(644줄부터)에는 WorkloadDescriptor 변형(652줄), `override_runtime_arguments`가 있는 변형(668줄), 그 밖의 ProgramDescriptor 변형(695줄 `else`)이 있습니다. generic op은 마지막 것에 해당합니다. 같은 헤더의 다른 `apply_descriptor`(928줄, 964줄)는 ProgramSpec 팩토리용 어댑터(793줄, 960줄)의 것입니다. generic 팩토리가 `ProgramDescriptorFactoryConcept`에 맞는다는 것은 `create_descriptor`가 `ProgramDescriptor`를 돌려준다는 데서의 추론이고, 개념 정의는 읽지 않았습니다.
  - 그 안의 727~728줄 조건은 `!sv.resolved_bindings.rt_args.empty()` 또는 (`get_dynamic_runtime_args`가 돌려준 값이 있고 묶음이 있음)입니다. 382~383줄 주석에 따르면 `resolved_bindings`는 팩토리가 `emplace_runtime_args()`를 썼을 때 비어 있지 않습니다. generic op은 둘 다 쓰지 않으므로 749~753줄의 `else`로 갑니다. 거기서 `invoke_per_coord(...)`로 이번 호출의 디스크립터를 다시 얻고 `tt::tt_metal::apply_descriptor_runtime_args(program, desc)`를 부릅니다.
  - `tt_metal/impl/program/program_descriptors.cpp` 184줄부터의 `apply_descriptor_runtime_args`는 디스크립터의 커널마다 코어별 런타임 인자를 캐시된 프로그램의 인자에 값으로 덮어쓰고(185~192줄), 공통 런타임 인자도 제자리에서 덮어씁니다(193~204줄).
  - G3 C의 결과(새 주소의 X2에 맞는 출력)는 이것과 맞습니다.
  - 확인하지 않은 것(검증 에이전트와 같은 단서): 이것은 소스 읽기입니다. `TT_DESCRIPTOR_PATCHING_PARITY_CHECK` 같은 컴파일 조건, 설치된 `ttnn`이 이 헤더의 이 경로로 빌드되었는지(헤더 안 다른 변형이 골라질 가능성), `resolve_bindings`가 generic op에서 실제로 빈 `rt_args`를 내는지(382~383줄 주석에 기댐)는 확인하지 않았습니다.

### 3.4 G4: 트레이스 (통과)

명령(`port/LOG.md` 21:53 항목):

```
port/device/board_run.sh spikeg_g4 300 --logs port/results/SPIKE-G_device --owner coordinator -- port/spike/generic/spike_generic.py --step g4
```

`events.log`:

```
2026-12-11 21:57:25 [spikeg_g4] lock taken: owner=coordinator pid=320384 start=2026-12-11T21:57:25+09:00 cmd=port/spike/generic/spike_generic.py --step g4
2026-12-11 21:57:29 [spikeg_g4] program exit rc=0 after 4s (log ~/tt-vggt-omega/port/results/SPIKE-G_device/spikeg_g4.log)
```

JSON의 `start` 21:57:25, `end` 21:57:28, `phases_s`는 `import` 1.343, `open_device` 0.333, `step_g4` 0.042, `close_device` 0.001초입니다. 그래프는 `z = ttnn.add(generic_exp(x), x)`, 64 타일(묶음 하나, 64코어 × 1), compute 커널은 레포 사본입니다.

실제로 돈 순서(드라이버 519~680줄, `spikeg_g4.log`의 `->` 줄, `spikeg_g4.json`):

| 소단계 | 한 일 | 기록 |
| --- | --- | --- |
| `eager` | 새 텐서에 데이터 D(seed 0)로 그래프를 한 번 돌리고 결과를 읽은 뒤 텐서를 모두 해제 | 캐시 항목 0 → 2, 디스크립터 해시 9088234211181990542, `exp(D) + D` 대비 `pcc64` 0.9999780284732463, 최대 절대 오차 0.019102169125668755, 유한. 판정 통과 |
| `warm_on_trace_tensors` | 영구 트레이스 입력(`ttnn.to_device`, D)과 `generic_op`의 영구 출력(미리 잡음) 위에서 트레이스 없이 그래프를 한 번 돌리고 결과를 읽은 뒤 그 결과만 해제 | 주소 `trace_in` 5848704, `trace_exp` 5865088. 캐시 항목 2 → 2. eager와 비트 단위로 같음(다른 원소 0 / 65536). 관찰 |
| `capture` | `begin_trace_capture`(cq 0, SIGINT 보류) → 그래프 → `end_trace_capture`(SIGINT 보류) → `synchronize_device` → `ttnn.mark_corruptible`(세 트레이스 텐서) | 캐시 항목 2 → 2, 트레이스 id `MeshTraceId(0)`, 주소 `trace_in` 5848704, `trace_exp` 5865088, `trace_z` 5881472, `mark_corruptible` true. 관찰 |
| `replay_0` | D를 트레이스 입력에 복사 → 재생 → 읽기 | `upload_ms` 0.0848, `replay_ms` 0.0531, `dispatch_ms` 0.0069. eager와 비트 단위로 같음(0 / 65536, 최대 차이 0.0). 통과 |
| `replay_1` | 같음 | 0.0788 / 0.0608 / 0.0125. eager와 비트 단위로 같음(0 / 65536). `replay_0`과 비트 단위로 같음(0 / 65536, 최대 차이 0.0). 통과 |
| `replay_2` | 같음 | 0.0869 / 0.0547 / 0.0057. eager와 같음(0 / 65536). `replay_0`과 같음(0 / 65536). 통과 |
| `replay_d2` | D2(seed 1)를 트레이스 입력에 복사 → 재생 → 읽기 | 0.0836 / 0.0501 / 0.0057. `exp(D2) + D2` 대비 `pcc64` 0.9999782194210076, 최대 절대 오차 0.019102169125668755, 유한. eager와 비트 단위로 다름(다른 원소 65158 / 65536, 최대 차이 2.703125). 관찰 |
| `release` | `release_trace(MeshTraceId(0))`(SIGINT 보류) → 트레이스 텐서 셋 해제 | `error` null. 관찰 |

- `verdict`: 판정은 `replay_0.pass`, `replay_1.pass`, `replay_2.pass` 셋이고 모두 true입니다. `observations`는 `replay_d2_pcc64` 0.9999782194210076, `replay_d2_bit_equal_eager` false입니다.
- 재생 시간의 뜻(드라이버 615~631줄): `upload_ms`는 `copy_host_to_device_tensor`와 그 뒤 `synchronize_device`까지, `replay_ms`는 `execute_trace(blocking=False)`부터 그 뒤 `synchronize_device`까지, `dispatch_ms`는 `execute_trace`가 돌아올 때까지입니다.
- 정리: JSON에 `cleanup_errors` 키가 없습니다. 드라이버는 정리 오류가 있을 때만 이 키를 씁니다(812~813줄). 로그에 `release_trace`, `deallocate trace_z`, `deallocate trace_exp`, `deallocate trace_in`, `close_device`, `device closed`가 차례로 있습니다.

포트의 트레이스 규칙과의 대응(드라이버 줄 / 포트 `models/demos/vggt_omega/tt/ttnn_vggt_omega.py` 줄):

- 캡처 전에 eager로 한 번: 드라이버 537~557줄의 `eager`가 캡처 전에 돕니다. 포트는 `warm`(1322줄)이 `_eager_warm`(1185줄)으로 각 S를 eager로 먼저 돌립니다.
- 예열은 캡처 전, 트레이스가 없을 때: 드라이버 559~579줄은 영구 입력 위에서 한 번 돌립니다. 포트 `_capture` 1220~1232줄은 `if not self._traces:`일 때만 영구 입력 위에서 한 번 돌리고, 주석은 트레이스가 살아 있을 때의 eager 실행이 p150a를 두 번 멈추게 했다고 적습니다(1222~1224줄).
- 캡처: 드라이버 581~600줄과 포트 1244~1261줄이 같은 꼴입니다(`begin_trace_capture`를 SIGINT 보류 안에서, 시작된 캡처는 `finally`에서 한 번만 끝냄). 드라이버는 포트의 `_call_sigint_deferred`(포트 173줄)를 그대로 불러 씁니다(드라이버 734줄).
- 캡처 뒤: 드라이버 601~611줄(`synchronize_device`, `mark_corruptible`)과 포트 1264~1271줄이 같은 꼴입니다.
- `end_trace_capture` 뒤 `release_trace`까지의 장치 호출: 로그에는 `synchronize_device`, `copy_host_to_device_tensor`, `execute_trace`, `to_torch`만 있습니다. 그 사이의 `buffer_address()`(606~607줄)와 `mark_corruptible`(611줄)은 호스트 쪽 조회·표시입니다(드라이버 주석 609줄. 장치 호출이 아니라는 것은 주석에 따른 것으로, 소스로 확인하지 않음). D와 D2의 호스트 텐서는 캡처 전에 만듭니다(560~561줄).
- 재생: 포트 `__call__`(1364~1366줄)은 `copy_host_to_device_tensor` → `execute_trace(blocking=False)` → 읽기입니다. 드라이버는 그 사이에 `synchronize_device`를 더 넣었습니다(619~628줄).
- 해제: 드라이버 656~666줄의 `release_trace` 뒤 텐서 해제. 포트는 `_release_trace`(1303줄)입니다.

### 3.5 오류 전문

오류는 없었습니다.

- 네 JSON 모두 최상위 `error` null, `traceback` null, `interrupted` false, `failed_at` null이고 `cleanup_errors` 키가 없습니다.
- 모든 소단계(G1·G2 각 셋, G3 셋, G4 여덟)의 `error`와 `traceback`이 null입니다.
- 오류가 났다면 그 전문(예외 종류, 메시지, 전체 traceback)은 JSON의 최상위 `error`·`traceback`과 그 소단계의 `error`·`traceback`, 그리고 `spikeg_g*.log`의 `[spg] ERROR` 줄에 있었을 것입니다(드라이버 771~778줄).
- 네 `.log`에서 `warn|error|fail|except|traceback|critical|fatal`(대소문자 무시)을 찾았습니다. 맞은 줄은 파일마다 셋입니다. 하나는 `ttnn.CONFIG` 덤프 줄(설정 이름 `throw_exception_on_fallback`, `comparison_mode_should_raise_exception`에 걸림)이고, 하나는 `[spg +…] exit 0 (pass True, failed_at None)` 줄입니다. 나머지 하나는 장치를 열 때 나온 `warning` 줄로, 메인보드 모델을 알 수 없어 `bus_id`를 `tray_id`로 쓴다는 내용(`physical_system_discovery.cpp:119`)입니다. 메인보드 모델 이름이 들어 있어 여기에 옮기지 않습니다. 네 실행 모두 같은 줄입니다.
- 로그 끝의 `BuildKernels` 줄(빌드 캐시 통계, 오류 아님)은 6절에 적습니다.

## 4. 예측 대 측정

예측은 `port/LOG.md` 21:53 항목의 표입니다(측정 전, 모두 추론). 측정은 이 문서의 3절입니다.

| # | 예측 | 측정 | 맞음 |
| --- | --- | --- | --- |
| G1-a | 1, 64 타일 통과. `pcc64` 0.99996~0.99998, 최대 절대 오차 0.008~0.016, 타일 수마다 캐시 항목 +1 | 통과. `pcc64` 0.9999710182, 0.9999719685. 최대 절대 오차 0.011289669. `generic_op` 호출마다 +1 | 맞음 |
| G1-b | 704 타일(묶음 둘) 통과 | 통과, `pcc64` 0.9999718757 | 맞음 |
| G1-c | `ttnn.exp`와 같거나 아주 가까움 | 세 타일 수 모두 비트 단위로 같음 | 맞음 |
| G2 | 절대 경로 받아들여짐. 수치는 G1과 같음. compute 커널은 다시 컴파일됨 | 받아들여짐. 수치는 G1과 같음. 다시 컴파일되었는지는 직접 기록이 없음(첫 호출 514.2 ms, 빌드 캐시 통계 22 중 13 적중이 그쪽과 맞는다는 것은 추론) | 앞 둘 맞음. 셋째는 기록으로 판정할 수 없음 |
| G3 | A +1, B +0, C +0. B는 A와 비트 단위로 같고 C는 X2에 맞음 | A 0 → 1, B 1 → 1, C 1 → 1. B는 A와 비트 단위로 같음. C는 `exp(X2)` 대비 0.9999718214 | 맞음 |
| G4 | 재생 셋이 서로, 그리고 eager와 비트 단위로 같음. 다른 데이터의 재생은 `pcc64` ≥ 0.9999 | 비트 단위로 같음(다른 원소 0). D2 재생 0.9999782194 | 맞음 |
| 공통 | 멈춤 없음 | 멈춤 없음 | 맞음 |
| 공통 | 단계마다 10~120초(커널 JIT 컴파일 포함) | 프로그램 시간 6, 6, 4, 4초(`events.log`) | 빗나감 |

`port/LOG.md` 21:57 항목은 G2를 "맞음"으로 적었습니다. 이 문서는 "다시 컴파일됨" 부분을 판정할 수 없는 것으로 적습니다.

## 5. 검토

`port/LOG.md` 21:56 항목에 적힌 보드 실행 전 검토(별도 검증 에이전트, 보고만)입니다. 검토 문서는 따로 없고, 아래는 LOG에 적힌 그대로입니다.

- 결과: g1~g4 모두 보드 실행 가능, 막힘 0, 고칠 것 5, 참고 6. 참고 여섯의 내용은 LOG에 적혀 있지 않습니다.
- 그 밖에 검토가 보고한 것: 묶음 둘일 때 코어마다 reader·compute·writer의 타일 수가 같은 값에서 나옴. 704 타일의 나눔(44 × 7 + 66 × 6)을 `work_split.cpp`에서 다시 계산해 같음. G4의 순서가 포트의 `_capture`와 같음. JIT 산출물은 `~/.cache/tt-metal-cache/`로 가고 `~/tt-metal` 밖임(`tt_metal/jit_build/build.cpp` 113~132줄, 이 문서를 쓰며 읽지 않음).

고칠 것 다섯은 드라이버에 반영하지 않았습니다(스파이크). 실행한 판은 검토한 판 그대로이고, 커밋 `5c2bbcf`로 돌렸습니다(LOG 21:56 항목). 실행한 드라이버의 sha256 앞자리는 LOG에 적힌 `56120a2e6edf7049`와 같습니다(3.0절).

| # | 고칠 것(LOG) | 결과에 미치는 것 |
| --- | --- | --- |
| (1) | G3에서 A가 캐시 항목을 늘렸는지 검사하지 않음 | JSON에서 A `cache_entries_added` 1입니다(3.3절). 판정에 들지 않았을 뿐 조건은 성립합니다. |
| (2) | G3에서 B의 정확도를 판정하지 않음 | B `pcc64` 0.9999719684628761, A와 비트 단위로 같음(3.3절). |
| (3) | G3에서 X2가 다른 버퍼·다른 데이터라는 것을 검사하지 않음 | 입력 주소 5897856 ≠ 5848704. 데이터가 다르다는 것은 seed와 출력 비교에서 나옵니다(3.3절). |
| (4) | 소단계가 시작될 때 JSON을 쓰지 않음(로그 줄은 있음) | 멈춤이나 충돌이 났을 때 어느 소단계에서였는지가 JSON에 남지 않는 문제입니다. 이번 실행에는 멈춤도 충돌도 없어 결과에 영향이 없습니다. |
| (5) | G1·G2의 덧붙인 `ttnn.exp` 비교에서 예외가 나면 종료 코드 3이 됨 | 여섯 경우 모두 `vs_ttnn_exp`가 기록되었고 오류가 없었습니다. 결과에 영향이 없습니다. |

실행 뒤 이 문서의 검증:

- 검증 A차(별도 검증 에이전트, `port/results/SPIKE-G_verify.md`의 `## A차`)를 거쳤습니다. 결과는 막힘 0, 고칠 것 4, 참고 6이고, 다시 계산한 값 약 300개 중 불일치는 0개입니다.
- A차의 고칠 것 넷(1절의 한계, 규칙 이행, 3.1절 캐시 항목 문장의 라벨, 3.3절 런타임 인자 갱신)과 참고 5~7을 반영해 고쳤습니다(검증 뒤 수정). 이 수정분은 검증 B차(`port/results/SPIKE-G_verify.md`의 `## B차: A차 뒤의 수정분`)에서 확인했습니다. 결과는 막힘 0, 고칠 것 0, 참고 3이고, B차가 본 판은 423줄입니다. B차는 이 문장 하나만 바꾼 것을 뺀 나머지 내용을 확인했고, A차 판과의 줄 단위 비교는 하지 못했습니다.

## 6. 재지 않은 것과 하지 않은 것

- 포트를 위해 직접 쓴 커널은 시도하지 않았습니다. 레포의 `eltwise_sfpu.cpp`는 tt-metal 시험 커널을 고치지 않은 사본입니다(sha256 같음, 3.2절). 지시의 배경("직접 쓴 커널")에 대한 답은 경로와 호출 방식까지만입니다.
- 레포로 옮긴 것은 compute 커널 하나입니다. reader와 writer는 tt-metal 트리 안의 파일을 상대 경로로 불렀습니다(각 JSON의 `kernel.reader`, `kernel.writer`).
- `SourceType.SOURCE_CODE`, compute 커널의 레포 안 상대 경로, `TT_METAL_KERNEL_PATH`는 시도하지 않았습니다. 실행 환경 기록에 `TT_METAL_KERNEL_PATH`는 없습니다(3.0절).
- G3과 G4는 64 타일, 코어 묶음 하나(64코어 × 1)로만 돌았습니다. 묶음 둘의 경우(704 타일)는 G1·G2의 eager에서만 돌았습니다.
- G4는 작은 그래프 하나(`generic_op` 하나와 `ttnn.add` 하나), D 재생 셋과 D2 재생 하나, 한 프로세스였습니다. 긴 재생 연속, 포트 그래프 안의 `generic_op`, 포트의 트레이스와 함께 살아 있는 경우는 재지 않았습니다. 이 커밋에 트레이스 안에서 `generic_op`를 쓰는 테스트나 모델이 없다는 것은 구현 에이전트의 보고입니다(LOG 21:53 항목).
- 데이터 형식은 bf16, 연산은 `exp`뿐입니다. fp32나 다른 형식, 다른 SFPU 연산은 돌리지 않았습니다.
- 성능은 기록된 호출 시간 밖에서는 재지 않았습니다. `call_ms`는 동기화까지의 벽시계 시간이고, 프로그램 캐시에 없는 첫 호출에는 프로그램 생성이 들어갑니다(3.0절). 장치 프로파일러는 쓰지 않았습니다. 각 호출은 한 번씩이라 반복 측정의 분포는 없습니다.
- 커널 빌드 캐시가 실행 전에 비어 있었는지는 알 수 없습니다. 각 로그 끝의 `BuildKernels` 줄은 다음과 같습니다. G1 `JIT cache stats: 10/22 hits (45.5%) [10 cached, 5 build-once dedup, 0 merged artifacts, 0 merged genfiles]`, G2 `13/22 hits (59.1%) [13 cached, 5 build-once dedup, …]`, G3 `11/11 hits (100.0%) [11 cached, 0 build-once dedup, …]`, G4 `16/16 hits (100.0%) [16 cached, 0 build-once dedup, …]`. 이 숫자가 무엇을 세는지는 소스에서 확인하지 않았습니다. JIT 산출물이 `~/.cache/tt-metal-cache/`로 간다는 것은 검토 에이전트가 `tt_metal/jit_build/build.cpp`에서 읽었다고 보고한 것입니다.
- 원 테스트가 Blackhole에서 건너뛰는 이유는 조사하지 않았습니다. `skip_for_blackhole`은 tt-metal `models/common/utility_functions.py` 1076~1077줄에서 `ti_skip(is_blackhole(), reason=reason_str)`이고, `ti_skip`(1072~1073줄)은 `pytest.mark.skipif`를 돌려줍니다(이 문서를 쓰며 직접 읽음). 표시 외의 이유(알려진 문제 등)는 찾지 않았습니다.
- 프로그램 캐시의 프로세스 사이 동작은 재지 않았습니다. 각 단계는 새 프로세스였고, 각 프로세스의 첫 호출 전 캐시 항목은 0이었습니다(JSON).
- 기록된 경로(`~/tt-vggt-omega/models/...`)에는 레포의 위치가 들어 있습니다. 실제로 넘긴 문자열은 실행 때 레포 루트에서 만든 절대 경로입니다(드라이버 201줄). 레포를 다른 위치에 받으면 경로 문자열이 달라집니다. `kernel_source` 문자열이 프로그램 해시에 들어간다는 것은 직접 확인했습니다(3.3절). 경로가 다르면 커널을 따로 컴파일한다는 것은 구현 에이전트가 `kernel.cpp`에서 읽었다고 보고한 것이고, 빌드 캐시 쪽으로는 확인하지 않았습니다.
- 각 단계는 한 번씩만 돌렸습니다.
- 보드 리셋은 필요하지 않았고 하지 않았습니다(근거는 3.0.1절).
- `~/tt-metal`은 고치지 않았습니다(조율 세션과 구현 에이전트의 진술). 이 문서를 쓰며 `git --no-optional-locks status --porcelain`으로 본 것은 수정된 추적 파일 셋(모두 `tt_metal/programming_examples/` 아래)과 추적하지 않는 항목 일곱(루트에 셋, `tt_metal/programming_examples/` 아래 폴더 넷)입니다. 열 항목 모두 수정 시각이 2026-07-08~2026-09-23으로 이 작업(2026-12-11) 전입니다. 수정된 파일 셋은 구현 에이전트와 검토 에이전트도 보고했습니다(LOG). 추적하지 않는 일곱 항목은 LOG에 적혀 있지 않습니다.
- `NOTICE`와 `README.md`는 고치지 않았습니다(7절).

## 7. 사용자 결정이 필요한 것

(a) 커널 사본의 표기

- `models/demos/vggt_omega/tt/kernels/eltwise_sfpu.cpp`는 tt-metal `tests/tt_metal/tt_metal/test_kernels/compute/eltwise_sfpu.cpp`(`8b98410e730`)를 고치지 않은 사본입니다. 첫 줄의 `SPDX-FileCopyrightText: © 2023 Tenstorrent USA, Inc.`와 `SPDX-License-Identifier: Apache-2.0` 머리가 그대로 있습니다.
- 레포의 `NOTICE`는 changh95/tt-vggt에서 온 파일만 적습니다. 이 사본은 레포의 첫 tt-metal 유래 파일입니다.
- `NOTICE`와 `README.md`는 고치지 않았습니다.
- 선택지: `NOTICE`에 항목을 더함 / 스파이크 뒤 사본을 지움 / 그대로 둠.

(b) 스파이크 코드와 커널 사본을 레포에 남길지

- 커밋 `5c2bbcf`는 파일 넷을 바꿨습니다(`git show --stat 5c2bbcf`의 `4 files changed, 1023 insertions(+)`, 3.0.1절의 `git diff`와 같은 목록).
- 그중 스파이크 파일은 셋입니다: `port/spike/generic/spike_generic.py`(832줄), `port/spike/generic/README.md`(43줄), 커널 사본 `models/demos/vggt_omega/tt/kernels/eltwise_sfpu.cpp`(80줄).
- 나머지 하나인 `port/LOG.md`(68줄 추가)는 작업 기록입니다.
- 선택지(스파이크 파일 셋에 대해): 셋을 남김 / 일부를 지움 / 모두 지움.
- 실행 결과 파일 `port/results/SPIKE-G_device/`와 이 문서는 아직 커밋되지 않았습니다(`git status`의 `??`).

## 8. 시계

- 시작: 21:37(LOG 21:38 항목). 예산 2시간, 23:37까지.
- 보드 실행: 21:56:50~21:57:29(`events.log`의 첫 `lock taken`부터 마지막 `program exit`까지).
- 이 문서를 처음 다 쓴 시각: 22:04(`date`).
- 검증 A차 뒤 수정을 마친 시각: 22:14(`date`).

## 9. 덧붙임: 커널 사본을 옮긴 뒤의 G2 재실행 (2026-12-11 정리 작업)

이 절은 검증 A·B차 뒤에 조율 세션이 덧붙인 것이고, 별도 검증을 받지 않았습니다(검증 뒤 수정, 재검증 안 됨). 1~8절의 글은 고치지 않았습니다.

- 사용자 지시(`port/LOG.md` 2026-12-11 "22:21 정리 작업: 사용자 지시" 1번)에 따라 커널 사본을 `models/demos/vggt_omega/tt/kernels/eltwise_sfpu.cpp`에서 `port/spike/generic/kernels/eltwise_sfpu.cpp`로 옮겼습니다(커밋 `e30ec71`, `git mv`, 내용은 그대로이고 sha256은 `94e54c0d6f232d5a26f395a1700ce2dfa419fd626e40698ad0a78076268fab0a`). 1~8절과 `port/results/SPIKE-G_verify.md`, 그때의 실행 파일이 적은 경로는 옮기기 전의 경로입니다.
- 드라이버는 경로 상수 `REPO_COMPUTE`와 설명 글 한 줄, 두 줄만 바뀌었습니다(`git diff 5c2bbcf e30ec71 -- port/spike/generic/spike_generic.py`, sha256 앞자리 `29950e57b54c5695`). 바꾼 것은 실행 전에 별도 검증 에이전트가 검토했습니다(`port/LOG.md` "정리 작업: 1~3번의 수정과 검토" 항목: 막힘 0).
- `NOTICE`에 이 파일의 tt-metal 유래를 적었습니다(같은 커밋). 7절 (a)와 (b)는 이것으로 정해졌습니다: `NOTICE`에 더하고, `port/spike/generic/`은 저장소에 남깁니다.
- 재실행 명령: `port/device/board_run.sh spikeg_g2_moved 600 --logs port/results/SPIKE-G_device --owner coordinator -- port/spike/generic/spike_generic.py --step g2`
- 결과(`port/results/SPIKE-G_device/spikeg_g2_moved.json`, `events.log`): 22:24:37~22:24:43, 프로그램 6초, 종료 코드 0, `pass` true, 멈춤 없음, 시작 44.0 °C·19.0 W. 코드 커밋은 JSON의 `git.head` = `e30ec71`. 넘긴 경로는 `~/tt-vggt-omega/port/spike/generic/kernels/eltwise_sfpu.cpp`(절대 경로, `FILE_PATH`), 사본과 트리 파일의 sha256은 같습니다.

  | 타일 수 | 코어 나눔 | `pcc64` | 최대 절대 오차 | `ttnn.exp`와 비트 단위로 같은지 | 캐시 항목 | `call_ms` | 디스크립터 해시 |
  | --- | --- | --- | --- | --- | --- | --- | --- |
  | 1 | 1코어 × 1 | 0.9999710182 | 0.011289669 | 같음(다른 원소 0) | 0 → 1 | 509.75 | 2679354258214676800 |
  | 64 | 64코어 × 1 | 0.9999719685 | 0.011289669 | 같음(다른 원소 0) | 2 → 3 | 0.694 | 11316961230966290215 |
  | 704 | 44코어 × 7 + 66코어 × 6 | 0.9999718757 | 0.011289669 | 같음(다른 원소 0) | 3 → 4 | 526.78 | 17392066550089957743 |

  `pcc64`와 최대 절대 오차는 첫 G2(`spikeg_g2.json`)와 같은 값입니다(JSON의 값끼리 `==`로 비교). 디스크립터 해시 셋은 첫 G2와 다릅니다(경로 문자열이 다름).
- 다시 돌린 것은 G2뿐입니다. G3와 G4는 옮긴 경로로 다시 돌리지 않았습니다.
