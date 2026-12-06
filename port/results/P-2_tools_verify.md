# P-2/P-3 기기 실행 도구 검증

검증일: 2026-12-06. 대상: `port/device/board_run.sh`, `ttsmi_check.py`, `golden_driver.py`, 호스트 테스트 셋, `numeric_ttnn.py` 추가분. 보드는 열지 않았습니다.

## 검증 범위와 방법

- `board_run.sh`는 `diff port/stage1/run_stage1.sh port/device/board_run.sh`를 길잡이로 전체를 줄 단위로 읽었습니다. 머리말에 적힌 차이 10개를 diff와 하나씩 대조했습니다.
- 실행 가능한 `kill -9`, `-KILL`, `SIGKILL`, `tt-smi -r`는 없습니다(주석과 메시지 문자열에만 있음).
- 스크래치 디렉터리(`/tmp/claude-1000/s/883963389314/scratchpad/verify_tools/t1`)에서 두 시험 전용 override(`BOARD_LOCK_FILE`, `BOARD_TT_SMI`는 스텁)를 모두 걸고 `board_run.sh`를 한 번 돌려 SIGHUP 동작을 확인했습니다.
- `ttsmi_check.py`는 설치된 tt_smi 5.3.1의 `backend.py`(`get_dram_training_status`, `get_device_info`, `get_logs_json`), `log.py`, `tt_smi.py`, `utils.py`와 대조했습니다.
- `golden_driver.py`는 전체를 읽고, `ttnn_vggt_omega.py`의 `_block`, `_backbone`, `_aggregator`, `_camera_head`, `_dense_head(s)`, `_dense_prelude`, `_free`, `_reshape_owned`, `_prepare`, `_consts`, `run_stage`, `release`와 소비/유지 의미를 대조했습니다.
- 호스트에서 `import torch`, `metrics`, `omega_constants`, `omega_host`, `omega_tables`, `placeholder_stage1`, `golden_io`를 불러온 뒤 `"ttnn" in sys.modules`가 False임을 확인했습니다. 따라서 거부 경로가 `import ttnn` 앞에 머무는 구조는 맞습니다.
- float32 PCC 오차는 `golden/synthetic/S{1,2,4}/fp32.pt`의 `cache_04`, `cache_23`, `bb_out_norm`, `depth`로 직접 쟀습니다. 자기 자신과 비교한 값과, 표준편차의 1e-3, 1e-2배 잡음을 얹은 복사본과 비교한 값입니다.
- 테스트: `python -m pytest -q -p no:cacheprovider models/tests`.

## 결과 요약

- 테스트는 210 passed, 152.9초입니다.
- 막힘은 없습니다.
- 고칠 것은 4건입니다. SIGHUP이 잠금을 지우는 문제, pgid 경고만 하고 신호를 보내는 문제, float32 PCC의 편향, 그리고 `dram_status`로 인한 첫 접촉 거부 가능성입니다.
- 첫 접촉 (a), (b), (c)는 진행해도 된다고 판단합니다. 조건은 아래 "발견 사항"의 마지막에 적었습니다.

## 발견 사항

### 막힘

없음.

### 고칠 것

1. SIGHUP을 받으면 프로그램이 도는 채로 잠금이 지워집니다. `board_run.sh` 160-161행의 `trap cleanup EXIT`와 162행의 `trap ... INT TERM`만 있고 HUP 처리가 없습니다.
   - 스텁으로 재현했습니다. 실행기에 `kill -HUP`을 보내자 잠금 파일이 사라졌고 프로그램(별도 세션)은 계속 돌았습니다.
   - 원인은 bash가 HUP으로 죽을 때 EXIT trap을 실행하는데, 그때 STALLED 표시가 없어서 `cleanup`이 잠금을 지우기 때문입니다.
   - ssh 연결이 끊기는 상황이 곧 보드를 쓰는 중에 잠금이 없어지는 상황입니다. `run_stage1.sh`에도 같은 결함이 있습니다.
   - 권고: HUP도 `stop_requested=1`로 받거나, 실행기를 `nohup`/`tmux` 안에서 시작하십시오.
2. pgid 확인이 경고에 그칩니다. 196-199행에서 `pgid != pid`이면 경고만 남기고 그 그룹에 `kill -INT -- -$pgid`를 보냅니다.
   - `setsid`가 새 세션을 못 만들면(예: setsid가 fork하는 경우) pgid가 실행기 자신의 그룹이 됩니다. 그러면 실행기와 호출한 셸의 그룹 전체에 SIGINT/SIGTERM이 가고, `pgrep -s`는 사용자 셸에 gdb를 붙입니다.
   - 일반 비대화형 실행에서는 일어나지 않습니다. `ps`가 실패하면 `pgid=$pid`로 되돌아가므로 거기까지는 안전합니다.
   - 권고: `pgid != pid`이거나 pgid가 실행기 자신의 pgid/sid와 같으면 신호와 gdb를 건너뛰고 pid만 보내십시오.
3. float32 `metrics.pcc`의 오차가 `metrics.py` 머리말의 "약 5e-6"보다 훨씬 큽니다. 필수선 0.99 판정은 `golden_driver.py` `compare()` 안의 `d["pcc"] >= MANDATORY_PCC`입니다.
   - 오차는 텐서 크기에 따라 커지고 부호가 일정하게 양(+)입니다(float32 값이 더 큼). `pcc(x, x)`를 직접 쟀습니다.

     | 텐서 | 원소 수 | S=1 | S=2 | S=4 |
     |---|---|---|---|---|
     | `cache_04` | S x 1.41M | 1.8e-4 | 3.8e-4 | 9.6e-4 |
     | `cache_23` | S x 1.41M | 2.1e-4 | 5.5e-4 | 1.43e-3 |
     | `bb_out_norm` | S x 0.69M | 2.0e-5 | 4.6e-5 | 1.35e-4 |
     | `depth` | S x 0.17M | 8e-7 | 3.8e-6 | 6e-6 |

   - 잡음을 얹은 복사본(진짜 PCC 0.9999995, 0.99995)에서도 `pcc - pcc64` 차이가 같은 크기입니다. 오차는 값이 아니라 텐서 크기와 평균 대비 크기에 매달려 있습니다.
   - 0.99 판정이 뒤집힐 수 있는가: 실제 PCC가 0.99 바로 아래 약 1.4e-3 이내(0.9886 이상)인 aggregator 캐시가 float32에서는 통과할 수 있습니다. 그 밖의 경우에는 뒤집히지 않습니다.
   - `pcc64`를 JSON에 같이 남기므로 사후 확인은 됩니다. 판정 자체를 `min(pcc, pcc64)`로 하거나 `pcc64`로 하는 편이 안전합니다. `metrics.py` 머리말의 5e-6 문구도 고쳐야 합니다.
4. `dram_status`(아래 "읽은 내용" 참고)가 건강한 p150a에서도 False일 수 있습니다. 그러면 점검기가 열기를 거부하고(종료 코드 2) 사용자 판단으로 넘어갑니다. 안전 방향의 실패입니다. 첫 접촉 (a)에서 이것이 나오면 그 출력의 `smbus_telem.DDR_STATUS` 값을 보고 점검기 기준을 정하십시오.

### 참고

- `board_run.sh`의 중단 순서: 증거(`find` timeout 60 s) -> gdb(pid마다 `timeout 180`) -> SIGINT -> 대기 -> SIGTERM -> 대기 -> STALLED + 종료 124.
  - gdb가 없으면 오류가 로그에 남고 다음으로 넘어갑니다. gdb가 멈추면 pid당 180초에서 끊깁니다.
  - 한도에 도달한 뒤 SIGINT까지 몇 분이 걸릴 수 있습니다. 이 사이 프로세스는 gdb에 멈춰 있습니다. `run_stage1.sh`와 같은 성격입니다.
- 잠금 소유 판정은 `grep -q "pid=$$ "`와 `STALLED` 부재입니다. 다른 소유자의 잠금은 지우거나 덮어쓰지 않습니다(75로 종료, noclobber로 원자적 생성). `cd`나 `exit 64` 같은 초기 종료도 trap이 소유 잠금만 지웁니다. `exit 2`(보드 이상)에서는 잠금이 풀립니다. STALLED 잠금은 종료해도 남습니다.
- 잠금 파일을 만든 직후부터 trap 설치 전까지의 창이 한 줄 정도 있습니다(무시해도 됨).
- override 방어는 맞게 작동합니다. 하나만 설정하거나, 대기 override만 설정하거나, 잠금 경로가 `port/BOARD.lock`(`realpath -m`로 비교)과 같으면 64로 거부합니다. 기본값은 실제 `tt-smi`와 실제 잠금 경로입니다. `BOARD_TT_SMI`나 `BOARD_LOCK_FILE`가 있으면 드라이버도 거부합니다(`REFUSED_ENV`).
- `set -u` 함정: 빈 `$*`, `${1:-}`, `"$@"`는 문제없습니다. `--wait` 등의 값 누락은 `usage`로 갑니다. 종료 코드 통과는 `wait "$pid"; rc=$?`가 맞습니다.
- `ttsmi_check.py`의 모든 경로는 닫힌 방향으로 실패합니다. 알 수 없는 레이아웃, 읽기 오류, 인자 오류는 1을 돌려줍니다. 처리되지 않은 예외도 파이썬 트레이스백과 비0 종료라서 실행기는 거부합니다. `board_type`, `dram_status`, 장치 수가 모두 필요합니다. `dram_status`의 불리언은 `is True`로 비교하므로 `1`을 True로 오인하지 않습니다.
- 드라이버: 모든 거부(환경, 잠금, GPU 사용 중, 골든/훅 파일, 체크포인트, 카메라 trunk 깊이)는 `import ttnn` 앞입니다. 잠금 가드는 `BOARD_LOCK_PID` 숫자, 잠금 안의 `pid=<PID> `, STALLED 부재, 부모 pid 일치를 모두 봅니다. 부모 pid는 시작 때만 확인합니다.
- `close_device`는 `finally`에서 항상 시도합니다. SIGINT는 `finally` 첫 줄에서 무시로 바뀌므로 정리 중에 끊기지 않습니다. SIGTERM에는 핸들러가 없어서 기본 동작으로 즉시 죽습니다. 즉 SIGINT로 정리가 되고 SIGTERM이 최후 수단이라는 의도대로이며, SIGTERM으로는 항상 끝낼 수 있습니다. 정리 단계(release, close_device, JSON)는 각각 try로 격리되어 있습니다.
- 에러 경로에서는 `inp`/`out` 같은 지역 텐서가 해제되지 않은 채 `close_device`로 갈 수 있습니다. 보드는 닫히지만 종료 시 경고가 날 수 있습니다.
- 소유권/수명 대조 결과 이중 해제, 해제 후 사용, 공유 버퍼 해제는 찾지 못했습니다.
  - backbone: `_backbone(x)`가 입력을 소비하고 드라이버는 `inp = None`만 합니다. 출력은 `read` 뒤 `free`로 해제됩니다.
  - aggregator: `_aggregator(t, S)`가 입력을 소비하고 네 캐시(`inters`)를 돌려주며, 드라이버가 `_free(*outs)`로 해제합니다. S=1의 뷰 공유는 포트 안에서 처리됩니다.
  - camera: `_camera_head`가 `cam_special`을 소비하지 않으므로 상주 입력 하나를 반복 사용하고 `finally`에서 해제합니다. `input_intact`로 확인합니다.
  - dense: `_dense_head`는 `ins`를 해제하지 않습니다. S>1은 `_dense_heads`가 슬라이스를 해제하고, S=1은 드라이버의 상주 입력이 `finally`에서 해제됩니다.
  - 한계: 8번 실행하는 동안 같은 입력 텐서를 쓰는 camera/dense는 `input_intact`로만 보증됩니다.
  - 메모리 누수 기록(`leak_bytes_per_bank`)은 run 0 뒤와 마지막 실행 뒤를 비교합니다.
- StageClock/탭 래퍼는 계측 및 탭 실행에만 설치되고 `finally`에서 제거됩니다. `_Shadow.set`은 이미 가려져 있으면 예외를 냅니다. 동기화(`synchronize_device`)는 즉시 실행 모드에서 안전합니다. `TapProxy`는 `port.ttnn`을 바꾸지만 `add`/`linear` 외에는 그대로 전달하고 `remove`에서 복원합니다.
- 골든 키와 순서: backbone은 `bb_out_norm`을 입력과 같은 방식(`to_port_order`)으로 바꾸고 포트 출력의 패치 행(`bb_patch_rows`)만 비교합니다(전체 행은 참고용 `bb_norm_all`). camera 입력은 `cache_23[:, :17]`로 업스트림 순서 그대로입니다. `camera_and_register_tokens`와의 일치를 먼저 확인하고 다르면 거부합니다. `pose_enc`는 `finish_pose`로 비교합니다.
- 측정 정의: 입력을 먼저 올리고, 시간 측정 전 동기화, 호출, 반환 시각, 동기화, 종료 시각입니다. 호스트 전송은 제외됩니다. `eager_ms`는 워밍(run 0) 뒤 3회의 최솟값입니다. PCC는 run 0 출력 기준이고, `repeat_identical`은 이후 모든 실행의 원출력을 run 0과 비트 비교합니다. 이름이 말하는 것과 같습니다.
- 스모크는 `ttnn.add`를 두 번(fp32, bf16) 부릅니다. 지시서의 "한 번의 덧셈"과 다르지만 머리말에는 "two ttnn.add"로 적혀 있고 위험은 같습니다.
- 드라이버는 `ttnn.CONFIG.throw_exception_on_fallback = True`를 설정합니다. 기존 `harness.py`와 같은 줄입니다. 트레이스 API는 없습니다. 노브/환경 변경도 없고, `FusedConfig({})`와 `VGGT_FUSED_*` 등의 거부로 고정됩니다.
- 테스트의 한계: 호스트 테스트는 가짜 ttnn(`numeric_ttnn`)과 스텁 tt-smi를 씁니다. 감시 테스트(`test_limit_sigint_ignored_then_sigterm`, `test_limit_stalled_program_keeps_lock_with_mark`)는 실제 SIGINT/SIGTERM으로 한도 경로를 지납니다. 거부 테스트는 하위 프로세스에서 `import ttnn`을 막는 훅으로 `ttnn`이 불러와지지 않았음을 증명합니다. 가짜는 실제 소유권(`deallocate` 이중 해제 오류)과 실제 기기 예외를 재현하지 못하므로 4번 항목의 수명 검증은 코드 대조로만 확인했습니다. HUP과 setsid 실패 경로는 테스트가 없습니다.

### `dram_status`에 대한 내 읽기 (추론)

- `get_logs_json`은 `board_info`에 `device_infos[i]`(dict)를 그대로 넣습니다. 따라서 `dram_status`는 JSON 불리언 `true/false`로 나옵니다(pydantic이 문자열로 바꾸지 않음). 점검기는 `true`와 `"True"/"true"` 둘 다 받습니다.
- Blackhole은 번들 버전이 0x13070000 이상이면 `DDR_STATUS == 0x55555555`일 때만 True입니다. `p100a`만 예외 규칙이 있고 p150a는 그 밖의 경우 False입니다. 이 보드의 번들은 19.11이라고 하므로 이 분기입니다.
- 0x55555555는 GDDR 8채널의 학습 완료와 BIST 완료가 모두 선 상태입니다. 펌웨어가 BIST를 돌리지 않았거나 상위 16비트를 채우지 않으면(예: 0x5555) 건강한 p150a도 False가 됩니다. 이 가능성을 소스로는 배제할 수 없습니다.
- 점검기가 이 보드에서 무엇을 할지: 0x55555555이면 통과, 아니면 거부(종료 2)하며 받은 출력(`smbus_telem.DDR_STATUS` 포함)을 `<name>_ttsmi_check.txt`에 남깁니다. 실제 값은 모릅니다.

### 첫 접촉 go / no-go

- (a) 스냅샷만 실행하는 실행: 가도 됩니다. 거부 사유가 보이지 않습니다. 이 실행은 실제 잠금과 실제 `tt-smi -s`를 쓰고 장치를 열지 않습니다. 출력에서 볼 것은 `<name>_ttsmi_check.txt`의 마지막 줄(`board_type`, `dram_status`, `stdout_pure_json`, 최상위 키), `events.log`, 그리고 종료 후 `port/BOARD.lock`이 사라졌는지입니다. 종료 2가 나오면 `DDR_STATUS` 원값을 읽고 사용자에게 보고하십시오. 보드 이상일 수도, 점검 기준 문제일 수도 있습니다. `--help`는 `import ttnn` 전에 argparse가 끝내므로 장치를 열지 않습니다(테스트로 증명됨).
- (b) 스모크: 가도 됩니다. 단 (a)가 정상으로 끝난 뒤에, 그리고 위 고칠 것 1번(HUP)을 알고 `nohup`/`tmux` 안에서 시작하는 조건으로 하십시오. 볼 것은 `open_device`/`close_device` 단계 시간, `device closed` 줄, `fp32_add_exact`/`bf16_add_max_abs`, JSON의 `mem.after_open`(DRAM 뱅크 수와 여유), 종료 코드 0, 잠금 해제입니다.
- (c) backbone synthetic S=1: 가도 됩니다. 단 (b)가 깨끗하게 끝난 뒤에, 그리고 `--S 1 --kind synthetic`처럼 명시한 상태에서 하십시오. 볼 것은 `upload_weights` 단계 시간, 가중치 DRAM(`weights_mib_per_bank`), `first_call_s`(첫 호출 컴파일 시간), `loadavg`/`gpu_compute_apps`/`timing_valid`, `repeat_identical`, `input_intact`, `pcc`와 `pcc64`를 나란히, `leak_bytes_per_bank`입니다. 멈춤이 나면 중단하고 보고하십시오(리셋 금지). float32 `pcc`는 3번처럼 크기에 따라 부풀 수 있으니 `pcc64`를 같이 읽으십시오(backbone S=1은 약 2e-5로 작습니다).

## 검증하지 못한 것과 이유

- 실제 보드에서의 동작(실제 `tt-smi -s` 출력 레이아웃, `DDR_STATUS` 값, 실제 ttnn 예외, 소유권 오류)은 보드를 열지 않는다는 제약 때문에 확인하지 못했습니다. 소스 대조와 가짜 ttnn 시험까지만 했습니다.
- `ttnn_vggt_omega.py` 전 구간(특히 `_attention`, `_conv`, `_upsample` 안의 해제)은 읽지 않았습니다. 드라이버가 호출하는 진입점의 소비/유지 의미까지만 봤습니다.
- 훅 덤프 경로(`--tap-all`, `--stage block`의 `_hook_sanity`, `_block_to_port`)와 `first_divergence` 규칙의 수치 논리는 줄 단위로 검증하지 못했습니다. 읽기만 했고 가짜 ttnn 테스트가 지나가는 범위에 맡겼습니다.
- `setsid`가 실제로 fork하는 상황과 gdb가 멈추는 상황은 재현하지 못했습니다(코드 읽기로만 판단).
- 새 테스트 파일의 줄 단위 검토는 하지 않았습니다. 테스트 이름과 거부/감시 테스트의 구조만 확인했습니다.
- 호스트 부하 하의 `timing_valid` 임계값(`LOADAVG_MAX = 4.0`, 24코어)은 추정값이라 평가하지 못했습니다.

## 수정분 재검토

검증일: 2026-12-06. 대상: 수정된 `board_run.sh`(377줄 전체를 다시 읽음), `golden_driver.py`의 `compare()`, `check_guarded()`, SIGINT 보정, `metrics.py` 머리말. 보드, 실제 `tt-smi`, 실제 잠금은 쓰지 않았습니다. `board_run.sh`는 두 시험 전용 override와 스텁으로 스크래치 디렉터리(`/tmp/claude-1000/s/883963389314/scratchpad/verify_tools/t2`)에서만 돌렸습니다.

### 결과 요약

- 막힘 없음. 고칠 것 없음. 이전 고칠 것 1, 2, 3은 해결된 것으로 확인했습니다.
- 테스트: `test_board_run_host.py` + `test_ttsmi_check.py` 60 passed(17.1초), 드라이버 `-k refus` 13 passed(12.6초). 전체 스위트(218)는 다시 돌리지 않았습니다.

### 1. board_run.sh 전체 재검토

- 잠금이 프로그램이 살아 있는 채로 지워지는 경로: 찾지 못했습니다. `cleanup`은 소유 잠금이고 STALLED/ORPHANED가 없고 `program_left`가 거짓일 때만 `rm`합니다. 실행기를 SIGUSR1로 죽여 보니(처리되지 않는 신호) 잠금에 `ORPHANED` 줄이 붙고 유지되었습니다. HUP은 정지 요청으로 처리되어 SIGINT, 프로그램 rc=130 종료, 잠금 해제 순서로 끝났습니다(이전의 잠금 소실 재현은 사라짐).
- STALLED/ORPHANED 잠금이 지워지는 경로: 없습니다. ORPHANED 잠금은 프로그램이 끝난 뒤에도 남고, 다음 실행은 75로 거부됩니다(확인함). 사용자가 직접 지워야 하는 보수적 동작입니다. 알고 있으면 됩니다.
- 잘못된 pid/그룹에 신호: `group_ok`는 pgid == sid == 프로그램 pid, pid > 1, 실행기의 pgid/sid와 다를 때만 1입니다. 아니면 `sig_program`이 프로그램 pid 하나에만 보냅니다. 2초 폴링이 끝났거나(10회) 폴링 중 프로그램이 끝난 경우(`ps` 빈 값이면 중단)에는 pid 하나로 떨어집니다. 그룹 0/1이나 pid 1로 가는 경로는 없습니다. pid 재사용은 2초 폴링 안에서는 현실적이지 않습니다.
- `cleanup`은 `set -u` 아래에서도 안전합니다(`pid`, `pgid`가 잠금 생성 직후 빈 문자열로 초기화됨). `set -e`는 쓰지 않습니다. `ps`/`pgrep`만 호출하므로 멈출 곳이 없습니다.
- `env --default-signal=INT`: 이 기계의 coreutils는 8.32이고 옵션을 지원합니다. 지원하지 않는 `env`를 PATH 앞에 둔 가짜로 흉내 내자 잠금을 만들기 전에 64로 거부했습니다.
- 정상 종료 rc 통과: 프로그램 rc 7이 그대로 7로 나왔고 잠금이 풀렸습니다. 한도에 걸린 경우는 124이고 프로그램 rc(130)는 events.log에 기록됩니다. 설계대로입니다.
- 작업 셸 점검(`set -m` 거부)과 `BOARD_TEST_NO_SETSID`의 시험 모드 전용 제한은 코드로 확인했습니다.

### 2. 네 번째 결함의 독립 확인

- 비대화형 bash 스크립트에서 `setsid python stub.py &`로 띄운 스텁은 `signal.getsignal(SIGINT) == SIG_IGN`을 출력했습니다. `setsid env --default-signal=INT python stub.py &`로는 `default_int_handler`를 출력했습니다. 구현자의 측정과 일치합니다.
- 실제 `board_run.sh`로 띄운 프로그램은 한도 도달 때 SIGINT로 KeyboardInterrupt가 올라 rc=130으로 끝났습니다(SIGTERM까지 가지 않음).
- 드라이버의 보정(`golden_driver.py:1300-1304`)은 거부 검사 뒤, `try` 앞에 있습니다. 따라서 이후의 KeyboardInterrupt는 `main`의 `except KeyboardInterrupt`로 들어가 `interrupted: true`, rc=130이 되고 `finally`에서 `port.release()`와 `close_device`로 이어집니다. 이 흐름은 코드로 확인했고 호스트 테스트가 가짜 ttnn으로 다룹니다.
- 추론(보드 없이는 확인 불가): SIGINT가 C++ ttnn 호출 안에서 막혀 있는 동안 파이썬 핸들러는 호출이 돌아올 때까지 미뤄집니다. 호출이 영영 안 돌아오면 KeyboardInterrupt가 오지 않고 감시자의 SIGTERM이 마지막 수단이 됩니다(정리 없이 종료). 설계가 가정한 대로입니다.
- `run_stage1.sh`는 이 결함이 그대로 남아 있습니다(바꾸지 않기로 한 도구). 사용자가 쓸 때 알아야 합니다.

### 3. golden_driver.py 변경

- `compare()`: `mandatory_ok = shape_ok and finite and ok32 and ok64`. 두 지표 모두 0.99 이상이어야 하고 nan은 False입니다. 이전 판정(float32 단독)보다 엄격해지기만 하므로 실패를 통과로 바꿀 수 없습니다. pcc32와 pcc64가 갈리면 `mandatory_reason`에 `MANDATORY_DISAGREE`가 남습니다.
- `check_guarded()`는 STALLED와 ORPHANED 둘 다 거부합니다. ORPHANED 거부는 `-k refus` 테스트가 다룹니다.

### 4. 첫 접촉 go / no-go (재판정)

- (a) Go. (b) Go. (c) Go. 순서와 볼 항목은 앞 절과 같습니다. (a)에서 `dram_status`로 거부될 가능성은 그대로입니다.
- 도구 셸의 백그라운드(tty 없음, tmux 없음)에서 실행기를 돌려도 됩니다. HUP과 신호 사망이 이제 잠금을 지우지 않고(ORPHANED 유지), SIGINT도 프로그램에 전달됩니다. 단 `nohup` 같은 보호 없이 실행기가 SIGKILL로 죽으면(예: 도구 셸이 강제 종료) 잠금은 표시 없이 남고 프로그램은 계속 돌 수 있습니다. 이 경우 잠금이 남는 쪽이라 보드 안전에는 불리하지 않습니다.

### 검증하지 못한 것

- 실제 보드에서의 SIGINT 동작과 `close_device` 도달. 호스트 시험과 코드 읽기까지만 했습니다.
- 전체 스위트 재실행(구현자가 218 passed를 보고함).
- `setsid`가 fork하는 상황의 재현.
