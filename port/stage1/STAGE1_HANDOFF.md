# P-1 인계: 토큰 조립(R8)과 레지스터 단계(R16)

작성 2026-12-06, P-0(보드를 열지 않음).
이 문서는 사용자가 P-1을 시작할 때 읽습니다.
P-0에서는 아래 하네스와 스크립트를 기기에서 한 번도 돌리지 않았습니다.
문법 검사(`py_compile`, `bash -n`), `harness.py --help`, 가짜 ttnn 위의 드라이런만 했습니다.

## 1. P-1이 무엇이고 무엇이 준비돼 있나

P-1은 사용자 몫입니다(`port/CONTEX.md` 4절).
토큰 조립(677행 → 689행)과 레지스터 단계(프레임마다 특수 17행을 모아 블록을 돌리고 되돌리기)를 구현하고, 트레이스 캡처를 확인하고, 토큰 순서를 고릅니다.
끝나면 `port/stage1/RESULT.md`를 씁니다(8절 틀).
그 파일이 생기기 전에는 에이전트가 P-2의 3번과 P-4를 시작하지 않습니다.

준비된 것:

| 파일 | 내용 |
| --- | --- |
| `port/stage1/user_impl_template.py` | 사용자 모듈의 시그니처와 계약. `port/stage1/user_impl.py`로 복사해 채웁니다 |
| `port/stage1/harness.py` | 골든 입력으로 eager 실행, 캡처·재생, 비트 비교를 하는 기기 드라이버 |
| `port/stage1/run_stage1.sh` | 보드 잠금, `tt-smi -s` 점검, 감시 타이머로 하네스를 감싸는 실행 스크립트 |
| `models/demos/vggt_omega/tt/placeholder_stage1.py` | 자리 구현(eager 전용). 계약을 만족하는 참고 구현이기도 합니다 |
| `models/demos/vggt_omega/tt/ttnn_vggt_omega.py` | `TtVggtOmega._assemble`과 `_register_stage`가 사용자 모듈을 부릅니다 |
| `golden/{synthetic,real}/S{1..4}/fp32.pt` | 3090에서 뽑은 fp32 기준값(에이전트 A). 하네스가 쓰는 키는 6절 |

사용자 모듈을 그래프에 넣는 곳은 생성자 인자 하나입니다.

```python
TtVggtOmega(model, device, stage1=user_impl_module)
```

## 2. 계약

시그니처는 `port/stage1/user_impl_template.py`에 있고, 자리 구현도 같은 시그니처입니다.

```python
def prepare(port, S) -> None            # 선택: S에 필요한 상수를 캡처 전에 모두 만듦
def assemble(port, x, S):               # x (S,677,1024) fp32 TILE = 백본 최종 LN 출력, port.order 순서
                                        # -> (S,689,1024) fp32 TILE, port.order 순서
def register_stage(port, tokens, p, S): # tokens (S,689,1024) fp32 TILE = 프레임 블록 출력
                                        # p = port._block_params(inter_frame_blocks[i], rope=False)
                                        # -> (S,689,1024) fp32 TILE, port.order 순서
```

텐서 규약:

- 모든 텐서는 fp32 TILE이고 행은 `port.order` 순서입니다.
- 입력(`x`, `tokens`)은 해제하지도 고치지도 않습니다. 호출한 쪽이 해제합니다. 하네스는 매 S마다 입력이 그대로 남았는지(`input_intact`) 확인합니다.
- 출력의 타일 패딩 칸은 0이어야 합니다. slice와 reshape에는 `pad_value=0.0`을 넘기거나 `port._reshape`를 씁니다(`ttnn_vggt_omega.py` 모듈 docstring의 타일 패딩 규칙). 하네스는 이것을 확인하지 못합니다(호스트로 읽으면 패딩이 잘림).
- 출력 안에서 호스트로 읽지 않습니다(`to_torch` 없음). 캡처 안에서는 읽기가 안 됩니다.
- 호스트에서 기기로 올리는 일(`from_torch(..., device=...)`, 상수 만들기)은 캡처 안에서 하지 않습니다. 재생 때 다시 일어나지 않기 때문입니다. 이런 상수는 `prepare(port, S)`에서 만들고 해제하지 않습니다. 하네스와 `TtVggtOmega`는 S마다 eager 실행 전에 `prepare`를 부릅니다(`TtVggtOmega._prepare`).
- 행 번호를 숫자로 쓰지 않습니다. `port.bb_patch`, `port.agg_special`, `port.agg_patch`와 `omega_constants`의 도우미(`bb_patch_rows`, `agg_special_rows`, `agg_patch_rows`, `camera_row`)를 씁니다.
- 첫 피연산자의 배치가 1이고 둘째가 배치인 matmul은 쓰지 않습니다(9절).

`_assemble`의 경계는 설계 기본값 (a)입니다.
최종 fp32 LayerNorm은 `_backbone`에 있고, `assemble`은 LN 출력을 받아 행만 옮깁니다.
tt-vggt처럼 LN까지 `assemble`에 넣는 (b)로 바꾸려면 `_backbone`의 표시된 두 줄을 옮기고, 하네스 입력 키를 `bb_out_prenorm`으로 바꿉니다(골든에 그 키가 있음).
이 경계는 사용자 확인 대기 중입니다(설계 12.1).

## 3. `TOKEN_ORDER`

정의는 `models/demos/vggt_omega/tt/omega_constants.py`의 한 줄입니다.

```python
TOKEN_ORDER = SPECIAL_FIRST             # <-- THE one line (CONTEX §4). The user chooses in P-1.
```

`special_first`는 upstream 순서 [특수 | 패치], `patch_first`는 [패치 672 | 특수]입니다.
기본값 `special_first`는 잠정값이고, P-1에서 사용자가 고릅니다.
하네스에서는 그 줄을 고치지 않고 `--order patch_first`로 다른 순서를 시험할 수 있습니다.

이 한 줄에서 나오는 것:

- RoPE 표의 항등 행(cos 1, sin 0) 위치: 백본 677행, 집계기 689행(`omega_tables.rope_table_from_module`).
- 특수 토큰 표가 들어갈 행(`assemble`의 concat 순서).
- 조밀 헤드의 패치 행 gather 행렬(`omega_tables.patch_gather_matrix`).
- 카메라 slice(`_camera_tokens`, `agg_special_rows`).
- 자리 구현의 slice 위치.
- 골든 변환(`omega_tables.to_port_order`, `from_port_order`).

드라이런(가짜 ttnn, 한 번의 eager 순전파, S = 1~4 모두 같음)에서 센 우회 경로 수입니다.

| 순서 | 타일 경계 밖 시작 slice | concat 축이 패딩된 concat |
| --- | --- | --- |
| `special_first` | 6 (조립 `5:677` 1 + 레지스터 `17:689` 5) | 6 (조립 1 + 레지스터 5) |
| `patch_first` | 0 | 6 (조립 1 + 레지스터 5) |

`ttnn.slice`는 TILE 입력의 시작 행·열이 32의 배수가 아니면 내부에서 untilize → slice → tilize로 처리합니다(`slice.cpp` 244-250).
`ttnn.concat`은 TILE 입력 하나라도 concat 축에 타일 패딩이 있으면 untilize → concat → tilize로 처리합니다(`concat.cpp` 93-128).
`patch_first`에서는 특수 블록이 행 672(= 21타일)에서 시작해 slice가 모두 정렬되지만, 17행 블록의 패딩 때문에 concat 우회는 남습니다.
카메라 slice는 두 순서 모두 정렬돼 있습니다.

## 4. 자리 구현

파일은 `models/demos/vggt_omega/tt/placeholder_stage1.py`이고, 첫머리에 "자리 구현 기준"이 적혀 있습니다.

```python
# assemble: 백본 패치 행 slice + 특수 표 concat
patch = ttnn.slice(x, [0, pr.start, 0], [S, pr.stop, C], pad_value=0.0)
out = ttnn.concat([spec, patch] if special_first else [patch, spec], dim=1)

# register_stage: 특수 행 slice -> (1, S*17, C) -> _block -> (S, 17, C) -> 패치 행 slice와 concat
reg = ttnn.slice(tokens, [0, sr.start, 0], [S, sr.stop, C], pad_value=0.0)
y = port._block(port._reshape_owned(reg, (1, S * 17, C)), p, rope=None, free_input=True)
out = ttnn.concat([back, patch] if special_first else [patch, back], dim=1)
```

근거는 T-5 1b(`probe/device/t5_results.md` 5절, 416², eager)입니다.
레지스터 단계 전체가 PCC 0.99999991~0.99999992, 패치 676행 비트 동일, eager 1.75~2.01 ms(S = 1~4)로 돌았고 멈춤은 없었습니다.
블록 본체만은 PCC 0.99999985~0.99999988, eager 1.29~1.60 ms였습니다.
트레이스 캡처 안에서는 확인한 적이 없습니다.

자리 구현은 eager 전용입니다.
실제 ttnn에서 캡처 중에 부르면 `TtVggtOmega`가 `RuntimeError("자리 구현 ...")`로 거부합니다(`_guard_placeholder`, `_capture` 시작 전에도 한 번 검사).
하네스는 `--impl placeholder --trace`이면 캡처를 건너뛰고 `"trace": "skipped: 자리 구현 eager-only"`로 적습니다.

## 5. 실행

하네스는 반드시 `run_stage1.sh`로 시작합니다.
직접 실행하면 기기를 열기 전에 거부합니다(`STAGE1_LOCK_PID`와 잠금 파일 확인).

```bash
cd ~/tt-vggt-omega
cp port/stage1/user_impl_template.py port/stage1/user_impl.py     # 그리고 채움

# 자리 구현, 조립, 합성 입력, S = 1~4 (eager만)
port/stage1/run_stage1.sh asm_ph 600 -- --stage assemble --kind synthetic --impl placeholder --S 1,2,3,4

# 사용자 구현, 레지스터 단계(블록 2), 실제 영상 입력, 캡처·재생 5회
port/stage1/run_stage1.sh reg_user 900 -- --stage register --kind real --impl user --trace --replays 5 --tag try1

# 다른 순서를 시험(상수 파일은 그대로)
port/stage1/run_stage1.sh reg_pf 900 -- --stage register --kind real --impl user --order patch_first --trace
```

`run_stage1.sh <name> <limit_s> [--wait 분] -- <하네스 인자>`:

| 단계 | 동작 |
| --- | --- |
| 1 | `port/BOARD.lock`이 있으면 내용을 보이고 종료 코드 75로 끝납니다. `--wait N`이면 30초마다 최대 N분 기다립니다 |
| 2 | 잠금을 원자적으로 씁니다: `owner=${STAGE1_OWNER:-user} pid=<스크립트 pid> start=<시각> cmd=<인자>`. 종료할 때 잠금이 아직 자기 것이고 `STALLED` 표시가 없을 때만 지웁니다 |
| 3 | `timeout 60 ~/.tenstorrent-venv/bin/tt-smi -s`를 `logs/<name>_ttsmi.json`에 씁니다. 실패, 시간 초과, 빈 출력, JSON 아님, 장치 목록 없음이면 "board anomaly — not opening, report to user"를 찍고 종료 코드 2로 끝납니다 |
| 4 | `setsid python harness.py ...`를 따로 세션으로 띄우고, 로그는 `logs/<name>.log`입니다. 2초마다 살아 있는지 봅니다 |
| 5 | `limit_s`를 넘기거나 스크립트가 SIGINT·SIGTERM을 받으면 gdb 스택(`logs/<name>_gdb_<시각>.txt`) → SIGINT → 60초 → SIGTERM → 60초 순서로 멈춥니다. 그래도 살아 있으면 잠금에 `STALLED <시각>`을 덧붙이고 잠금을 남긴 채 종료 코드 124로 끝납니다 |
| 6 | 하네스 종료 코드가 0이 아니면 보고하고 그 코드로 끝납니다. 자동 스모크 테스트와 리셋은 없습니다 |

순서는 설계 9절과 한 곳이 다릅니다.
설계는 `tt-smi -s` 뒤에 잠금을 쓰지만, 이 스크립트는 잠금을 먼저 잡고 `tt-smi -s`를 돌립니다(점검과 시작 사이에 다른 실행이 끼어들지 못하게).

`tt-smi -s`의 JSON 구조는 P-0에서 확인하지 못했습니다(tt-smi를 돌리지 않음).
스크립트는 최상위 키 `device_info`가 비어 있지 않은 목록인지 봅니다.
첫 실행에서 실제 스냅샷과 맞춰 보고, 키 이름이 다르면 `STAGE1_TTSMI_DEVICE_KEY=<키>`로 바꿉니다.
구조를 모르면 스크립트는 열지 않는 쪽(종료 코드 2)으로 끝납니다.

주의 두 가지:

- `tt-smi -s` 사전 점검은 장치가 목록에 있는지만 확인합니다. 목록에는 있지만 멈춘 보드(앞 실험이 남긴 상태 등)는 걸러내지 못합니다.
- 제한 시간에 닿거나 스크립트가 SIGINT·SIGTERM을 받으면, SIGINT를 보내기 전에 세션의 프로세스마다 gdb 스택을 남깁니다(프로세스당 최대 180초, `run_stage1.sh` 151줄). 그래서 멈추는 데 몇 분이 걸릴 수 있습니다.

하네스 인자:

| 인자 | 뜻 |
| --- | --- |
| `--stage {assemble,register}` | 시험할 단계 |
| `--S 1,2,3,4` | 프레임 수(기본 1,2,3,4) |
| `--kind {real,synthetic}` | 골든 입력 종류 |
| `--impl {placeholder,user}` | 자리 구현 또는 `--impl-path`의 사용자 모듈(기본 `port/stage1/user_impl.py`) |
| `--block 2` | 레지스터 블록 번호(2, 6, 9, 14, 20). 골든은 2뿐이고, 나머지는 `--hook-tag`의 훅 덤프를 씁니다(6절) |
| `--order` | 토큰 순서 덮어쓰기(기본 `TOKEN_ORDER`) |
| `--trace`, `--replays 5` | 캡처 뒤 재생 횟수(사용자 구현만) |
| `--tag NAME` | 결과 파일 이름 앞부분(기본 `stage1`) |

`VGGT_FUSED_*` 환경 변수가 하나라도 있으면 하네스는 거부합니다(기본 노브로만 잼).
하네스는 `allow_ptrace`(`probe/device/t5_common.py`에서 복사)로 gdb가 붙을 수 있게 하고, `ttnn.CONFIG.throw_exception_on_fallback = True`로 둡니다.
장치는 `ttnn.open_device(device_id=0, l1_small_size=tables.l1_small_bytes(), trace_region_size=tables.trace_region_bytes())`로 엽니다(64 KiB, 1536 MiB, 환경 변수 `VGGT_L1_SMALL_KB`, `VGGT_TRACE_REGION_MB`로 바꿈).
SIGTERM 처리기는 없어서 SIGTERM이면 프로세스가 끝납니다. SIGINT면 `finally`에서 `ttnn.close_device`가 돕니다.
오류가 나면 그 S를 기록하고 남은 S는 돌리지 않은 채 장치를 닫습니다.

결과는 `port/stage1/logs/<tag>_<stage>_<impl>.json`입니다.

멈춤이 났을 때:

1. 그 실험을 멈추고 기록합니다. 스크립트가 `STALLED` 표시와 함께 잠금을 남깁니다.
2. `kill -9`는 쓰지 않습니다(리셋 없이는 복구되지 않음).
3. `logs/<name>_gdb_*.txt`와 `logs/<name>.log`의 마지막 줄을 봅니다.
4. 보드 리셋(`tt-smi -r 0`)은 사용자가 판단합니다. 리셋과 확인 뒤 `port/BOARD.lock`을 직접 지웁니다.

## 6. 골든과 순서 변환

골든은 upstream 순서([특수 | 패치])로 저장돼 있습니다.
하네스는 `golden_io.load_case(kind, S, "fp32", keys=...)`로 읽고 `omega_tables.to_port_order(t, n_special, order)`로 바꿉니다.

| 단계 | 입력(골든 키, n_special) | 기대값(골든 키, n_special) |
| --- | --- | --- |
| assemble | `bb_out_norm` (S,677,1024), 5 | `agg_tokens_in` (S,689,1024), 17 |
| register, 블록 2 | `reg2_stage_in` (S,689,1024), 17 | `reg2_stage_out` (S,689,1024), 17 |

다른 레지스터 블록 b는 훅 덤프를 먼저 만듭니다(3090, 에이전트 A의 스크립트).

```bash
cd ~/tt-vggt-omega && PYTHONDONTWRITEBYTECODE=1 .venv-gpu/bin/python \
    -m models.demos.vggt_omega.reference.hook_dump --kind real --S 2 --precision fp32 \
    --module aggregator.frame_blocks.6 --module aggregator.frame_blocks.7 --which both --tag reg6
```

하네스는 `aggregator.frame_blocks.<b>`의 첫 호출 출력을 입력으로, `aggregator.frame_blocks.<b+1>`의 첫 호출 입력을 기대값으로 씁니다(`--block 6 --hook-tag reg6`).

## 7. 하네스가 보고하는 합격 검사

S마다:

| 필드 | 뜻 | 합격 |
| --- | --- | --- |
| `bit_exact` | 출력 = 기대값(`torch.equal`) | assemble: 필수 |
| `pcc` | `metrics.pcc`(tt-vggt `test_vggt.py`의 정의) | register: 0.99999 이상 |
| `patch_rows_exact` | 출력의 패치 행 = 입력의 패치 행(비트) | register: 필수 |
| `eager_repeat_identical` | eager 4회(워밍업 1 + 측정 3) 출력이 서로 비트 동일 | 필수 |
| `input_intact` | 실행 뒤 입력 텐서가 살아 있고 값이 그대로 | 필수 |
| `eager_ms`, `eager_ms_all` | 측정 3회의 최솟값과 전체(앞뒤 `synchronize_device`) | 기록 |
| `trace_captured`, `replay_identical`, `replay_ms` | 캡처 성공, 재생 출력 = eager 출력(비트), 재생 시간 최솟값 | `--trace`일 때 필수 |
| `ok` | 위 필수 검사 모두 | |

최상위에는 `impl`(`"placeholder (자리 구현 기준)"` 또는 경로), `order`, `knobs`, `stalls: 0`, `all_ok`, 골든 출처가 들어갑니다.
하네스 종료 코드는 모두 합격이면 0, 검사 실패나 오류면 1, 기기를 열기 전에 거부하면 2입니다.

## 8. `RESULT.md` 틀

P-1을 끝내면 아래 틀로 `port/stage1/RESULT.md`를 씁니다.

```markdown
# P-1 결과: 토큰 조립과 레지스터 단계

작성 <date>, 사용자.

## 고른 것

- TOKEN_ORDER: special_first | patch_first  (omega_constants.py 한 줄을 이 값으로 바꿈)
- _assemble 경계: (a) LN 출력을 받음 | (b) LN 포함
- assemble 형태: <slice+concat | 0/1 gather matmul | ...> 한두 문장
- register_stage 형태: <...> 한두 문장
- 구현 파일: port/stage1/user_impl.py (또는 경로)

## 측정 (하네스 JSON: port/stage1/logs/<tag>_<stage>_user.json)

| 단계 | S | eager ms | 재생 ms | PCC | 비트 동일 / 패치 행 | 재생 = eager |
| --- | --- | --- | --- | --- | --- | --- |
| assemble | 1 | | | | | |
| register (블록 2) | 1 | | | | | |

## 주의할 점

- <캡처 안에서만 보인 것, 우회 경로, 멈춤 여부 등>

## 에이전트가 다음에 할 일

- TtVggtOmega(..., stage1=<user module>)로 자리 구현을 교체 (생성자 인자 하나).
- P-2의 3번(집계기 전체 트레이스)과 P-4(통합).
```

## 9. 안전 규칙 (`port/CONTEX.md` 10절 그대로)

**기록**
- 측정 전에 숫자 예측을 `port/LOG.md`에 적습니다. 시각은 `date`로 읽어 적습니다.
- 과제마다 `port/results/P-x.md`를 씁니다. 예측 대 측정 표를 넣고, 측정하지 않은 판단에는 '추론'이라고 표시합니다. 수치마다 출처 파일을 적습니다.
- 결과 문서는 작성하지 않은 별도 에이전트가 검증합니다. 검증 뒤 고친 곳은 다시 검증받거나 "검증 뒤 수정, 재검증 안 됨"이라고 표시합니다.

**보드**
- 보드는 사용자와 함께 씁니다. 사용자가 P-1 실험으로 보드를 쓰는 동안에는 열지 않습니다. 기기 실행 전에 `port/BOARD.lock`이 없는지 확인하고, 있으면 기다립니다. 실행하는 동안에는 쓰는 쪽과 시각을 적은 잠금 파일을 두고, 끝나면 지웁니다.
- 기기 세션을 시작할 때 `tt-smi -s`로 보드 상태를 확인합니다. 이상이 있으면 열지 말고 보고합니다(사용자 실험에서 멈춤이 났을 수 있음).
- 기기 실행은 별도 프로세스에서 감시 타이머와 함께 돌립니다. 끝낼 때는 SIGINT나 SIGTERM을 씁니다. `kill -9`는 쓰지 않습니다(리셋 없이는 복구되지 않음).
- 트레이스가 살아 있는 동안에는 그래프를 eager로 돌리지 않습니다(tt-vggt에서 이 경우 두 번 멈춤).
- 첫 피연산자의 배치가 1이고 둘째가 배치인 matmul을 쓰지 않습니다(tt-vggt에서 멈춤). 상수 행렬은 배치만큼 복제합니다.
- fp32 `ttnn.softmax`는 N이 약 4,100 이상이면 멈춥니다. `large_softmax_n` 4000을 유지합니다.
- 멈춤이 나면 그 실험을 중단하고 기록한 뒤 보고합니다. **보드 리셋(`tt-smi -r 0`)은 사용자 승인 뒤에만** 합니다.

**하지 않는 것**
- `~/tt-vggt`, `~/tt-metal`의 파일 수정.
- 시스템 패키지 설치, 드라이버·펌웨어 변경.
- 2절의 결정 변경, 최적화.
