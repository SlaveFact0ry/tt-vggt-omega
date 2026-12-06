# P-1 도구 변경분 검증 (사용자가 1단계 실험을 돌리기 전)

검증일: 2026-12-06 밤(23:2x). 대상: 커밋 `95fc9be..cb02584`의 `port/device`, `port/stage1`, `models/tests`, `models/demos/vggt_omega` 변경분과 그 시점의 `golden/`. HEAD는 `dbe3cae`입니다. 검증자는 도구를 쓰지 않았습니다. 보드, 실제 `tt-smi`, 실제 `port/BOARD.lock`, `port/stage1/` 실행은 하지 않았고 `board_run.sh`는 두 시험 전용 override와 스크래치 디렉터리에서만 돌렸습니다. 이 문서에는 계정 이름과 홈 디렉터리 절대 경로를 적지 않았습니다(`~`).

## 검증 범위와 방법

- `port/stage1/run_stage1.sh`(48줄)와 `port/device/board_run.sh`(436줄)를 전부 읽었고, `95fc9be`와의 diff로 새로 들어간 16·17번 항목(스냅샷 마스킹, 홈 경로 마스킹)을 줄 단위로 따라갔습니다.
- 감시 스크립트의 시나리오를 스텁 `tt-smi`와 가짜 프로그램으로 다시 돌렸습니다: 정상 종료(rc 7 통과), 한도 도달(SIGINT, rc 124), HUP, 실행기 사망(SIGUSR1, ORPHANED), 보드 이상(장치 목록 비어 있음, rc 2). 각각 종료 코드, 잠금 파일, 로그의 마스킹을 봤습니다. 감시 스크립트 사본을 스크래치에 두고 마스킹 도구만 실패하는 것, 120초 넘게 멈추는 것으로 바꿔 종료 코드와 지연을 쟀습니다.
- `harness.py`는 `main()`과 `run_one()` 전체를 다시 읽고 단계별로 SIGINT가 어디로 가는지 따라갔습니다. `test_stage1_harness_host.py`를 옛 `harness.py`(`95fc9be`)에 대고 돌려 봤습니다(옛 파일을 스크래치에 두고 테스트 사본의 경로만 바꿈).
- `golden_driver.py`는 `95fc9be`와의 diff 전부를 읽었습니다.
- 마스킹 도구 둘은 적대적 입력으로 시험했습니다(`redact_ttsmi.py` 여덟 종, `redact_paths.py` 이름 경계, `.git`, 심볼릭 링크, 이진, 멱등). `redact_paths.py --check --tracked`와 `--staged`, 추적 파일과 git 이력의 계정 이름 검색을 직접 했습니다.
- 골든: `golden/MANIFEST.json`의 `files`에 기록된 sha256 열여섯 개를 원본 파일에 대조했고, 새 장면 `real_tabletop`의 기록, `targets.json`, 소비자 코드를 봤습니다.
- 전체 테스트를 실행했습니다.

## 결과 요약

- 테스트: `python -m pytest -q -p no:cacheprovider models/tests` -> **262 passed, 157.95초**(단독으로 돌렸을 때). 같은 스위트를 `( … & )`로 떼어 돌렸을 때는 2개가 실패했습니다(참고 3번, 원인은 도구가 아니라 시험의 가정).
- **막힘 없음.** 1단계를 이 도구들로 돌리지 못하게 할 결함을 찾지 못했습니다.
- 고칠 것 1건(공개 전에 git 이력 정리, 보드 실행과는 무관), 참고 일곱 건.
- `harness.py`의 SIGINT 경로는 네 단계(`open_device`, 정리, `begin_trace_capture`, 캡처 구간) 모두 `close_device`에 닿고, 살아 있는 트레이스는 정리 전에 끝내고 해제하며, 트레이스가 살아 있는 동안 즉시 실행 연산이 도는 구간은 찾지 못했습니다(아래 2번).
- `golden_driver.py`의 필수선은 `pcc64 >= 0.99`일 때만 통과합니다. 장치 쪽 코드 경로는 `open_device` SIGINT 처리 외에 바뀐 것이 없습니다.
- 새 장면 `real_tabletop`의 자기 점검 34개가 모두 통과했고, 원래 16개 케이스 파일은 sha256이 MANIFEST와 같습니다.
- 7번(래퍼 확인 실행)은 가도 됩니다.

## 발견 사항

### 막힘

없음.

### 고칠 것

1. **git 이력에 계정 이름이 남아 있습니다.** `refs/original/refs/heads/main`(이력을 다시 쓴 뒤 `filter-branch`가 남긴 백업)과 reflog 15줄이 마스킹 전의 커밋을 가리킵니다. `git log --all -p`에서 계정 이름이 97줄 나오고(`P-2_device`, `P-3_device`의 실행 기록, `P-0_*` 산출물 등), `git log HEAD -p`에서는 0줄입니다. 현재 `main`과 추적 파일 121개(`--check --tracked`와 `--staged` 모두 0건)는 깨끗합니다. 원격에 올리기 전에 `refs/original`을 지우고 reflog를 만료하고 `git gc --prune=now`를 해야 합니다. 보드 실행과는 무관합니다. 커밋 작성자 이름과 이메일은 계정 이름이 아니지만 이름이 남아 있습니다(사용자가 공개할 것인지 정할 일).

### 참고

1. **홈 경로 마스킹은 STALLED·ORPHANED 종료에서는 일부러 돌지 않습니다**(`board_run.sh` 238~247행의 `cleanup`이 그 전에 돌아옴, 시험으로 확인). 그 실행의 `events.log`, `<name>.log`, `_stop_*`, `_gdb_*`에는 홈 경로가 그대로 남습니다. 멈춤이 나면 사용자가 `python3 port/device/redact_paths.py port/stage1/logs`를 손으로 돌려야 공개해도 됩니다. 사용 설명서(`STAGE1_HANDOFF.md`)에 이 한 줄이 있으면 좋습니다.
2. **홈 마스킹의 경계 규칙.** `redact_paths.py`는 홈 경로 바로 뒤에 영문자, 숫자, `.`, `_`, `-`가 오면 바꾸지 않습니다(`/home/<계정>2/...`를 지키려는 규칙). 그래서 문장 끝의 `<홈 경로>.`처럼 마침표가 바로 붙은 경우는 남고, 그 사실은 `--check`가 '계정 이름'으로 잡아 줍니다. 실행 기록에서 흔한 형태(`<홈 경로>/…`)는 모두 바뀝니다. 이름이 들어간 디렉터리 이름 같은 파일 이름 자체는 바꾸지 않습니다.
3. **테스트가 떼어 돌리는 방식에 약합니다.** `( 명령 & )`처럼 부모가 곧 끝나는 방식으로 pytest를 시작하면 부모 pid가 1이 되고 SIGINT가 무시로 상속되어, `models/tests/test_golden_driver_host.py` 694~715행(`os.getppid()`가 1이면 'is not held by' 단언이 어긋남)과 `models/tests/test_stage1_harness_host.py`의 `[capture]` 경우(SIGINT가 무시라 KeyboardInterrupt가 안 남)가 실패합니다. 앞에서 붙여 돌리면 262개 모두 통과합니다. 도구의 결함이 아니라 시험이 부모 pid와 SIGINT 기본값을 가정하는 것입니다. tmux나 `nohup` 아래 전경에서는 문제없습니다. 시험 시작 때 이 가정을 검사하거나 설정해 주면 오진을 막습니다.
4. **`harness.py` 241행의 좁은 틈.** 캡처가 끝난 뒤 `res["trace_captured"] = True`와 그 다음 `try:` 사이에 SIGINT가 한 바이트코드 간격으로 들어오면, 캡처 정리(`except BaseException`)도 재생 구간의 `finally`도 거치지 않아 트레이스가 해제되지 않은 채 `close_device`로 갑니다. 확률은 매우 낮고 `close_device`는 여전히 닿습니다. 문장 하나를 `try:` 안으로 옮기면 사라집니다.
5. **`harness.py`는 `close_device`가 예외를 내면 결과 JSON을 쓰지 않습니다**(`finally` 안에서 `close_device` 뒤에 JSON 쓰기가 있음). 이 경우는 이미 보드가 이상한 상태이고 `<name>.log`에 내용이 남습니다.
6. **마스킹 지연과 실패.** 홈 마스킹은 잠금을 푼 뒤에 `timeout 120`으로 돌므로, 도구가 멈추면 실행기의 종료가 최대 120초 늦습니다(스텁으로 확인: 종료 코드는 그대로, `events.log`에 rc=124 경고). 도구가 실패해도 종료 코드는 바뀌지 않고(rc 5 통과 확인) 경고가 `events.log`에 남습니다. 보드와 잠금에는 영향이 없습니다. 원본 스냅샷이 든 임시 디렉터리(`/tmp/board_run_ttsmi.*`)는 실행기가 SIGKILL로 죽으면 남습니다(저장소 밖, 권한 700).
7. **새 장면은 하네스와 드라이버가 못 씁니다**(`golden_driver.py` 66행 `KINDS`, `harness.py`의 `--kind` choices가 `synthetic`, `real`뿐). 기존 소비자가 조용히 새 장면을 집어 오지 않는다는 점에서는 맞는 동작이고, 새 장면으로 기기 시험을 하려면 그때 바꾸면 됩니다.

## 항목별 확인 결과

### 1. `run_stage1.sh` + `board_run.sh`

- **래퍼**: 인자 처리와 따옴표는 맞습니다. `--wait`만 `--` 앞에서 받고 나머지는 사용법(종료 코드 64)입니다. 빈 배열 `"${wait_opt[@]}"`는 `set -u`에서 bash 5.1에서 문제없습니다(bash 4.3 이하에서는 오류가 나지만 이 기계는 5.1입니다). 래퍼는 잠금, 점검, 한도 어느 것도 직접 하지 않고 `exec`로 `board_run.sh`에 넘기며 `exec`가 pid를 유지하므로 `$$`가 같습니다. `board_run.sh`가 `STAGE1_LOCK_PID=$$`를 내보내고 잠금 줄이 `pid=$$ `를 담으므로 `harness.py`의 `check_guarded`(`pid=… ` 포함 여부, STALLED·ORPHANED 거부)와 맞습니다. 로그는 `--logs port/stage1/logs`로 가서 `harness.py`의 `LOGS`와 같은 곳입니다. `STAGE1_OWNER` 기본값은 `user`, `STAGE1_TTSMI_DEVICE_KEY`는 `BOARD_TTSMI_DEVICE_KEY`로 넘어갑니다.
- **(a) 스냅샷**: 원본은 저장소 밖 `mktemp -d`(권한 700)에 쓰이고, 거기서 점검기가 원본을 판정한 뒤 마스킹 도구가 세 파일(JSON, stderr, 점검 출력)을 바꾸고 마스킹된 사본만 로그 디렉터리로 갑니다. 임시 디렉터리가 저장소 안이거나, `mktemp`, 마스킹, 복사가 실패하면 `refuse_snapshot`이 종료 코드 2로 끝내고 프로그램은 시작하지 않습니다(마스킹 실패는 `[ ]` 대신 종료 코드로, 복사 실패는 `&&` 사슬로 잡힘). 보드 이상이면 마스킹된 점검 출력을 보여 주고 2로 끝납니다(스텁으로 확인). 임시 디렉터리는 정상 경로에서 바로, 그 밖에는 EXIT trap이 지웁니다.
- **(b) 홈 경로 마스킹**: `cleanup()`이 `rm -f "$LOCK"` 뒤에 `redact_home_paths`를 부릅니다. 그 앞에서 STALLED·ORPHANED, `program_left`면 돌아오므로, 프로그램이 살아 있거나 잠금을 쥔 채 도는 경로는 없습니다(`pid`만 추적하는 대체 모드에서 프로그램의 자식이 남아 있는 경우만 예외이고 이는 이미 문서화된 한계). 종료 코드는 안 바뀝니다(rc 7, 124, 2, 5 모두 통과). 대상 파일은 `<name>*`, `events.log`, 실행 중에 바뀐 파일(`-newermt`)이고 점 파일은 제외합니다.
  - 결과 JSON이나 `events.log` 손상: 임시 파일에 쓰고 크기·수정시각을 다시 본 뒤 `os.replace`합니다. 읽는 중에 늘어나면 다시 시작합니다(세 번). 시험에서 2만 줄 파일을 바꾸는 동안 300줄을 덧붙였더니 300줄이 모두 남았습니다.
  - 구현자가 말한 틈의 판단: 두 번째 `stat`과 `os.replace` 사이의 마이크로초 구간에 다른 실행기가 `events.log`에 덧붙이면 그 줄이 사라집니다. 다른 실행기는 잠금이 풀린 뒤에야 시작할 수 있고, 기다리는 실행기의 대기 주기는 30초이며 시작 후에도 스냅샷을 찍고 점검하는 데 1초 가까이 걸립니다. 그 사이 쓰이는 것은 `events.log`의 몇 줄 정도입니다. 잃는 것이 있어도 증거 줄 한두 줄이고 보드와 결과에는 영향이 없습니다. 받아들여도 됩니다. 반대로 다른 프로그램이 `>`로 열어 두고 쓰는 로그 파일을 바꾸면 그 파일의 뒷부분이 사라집니다(시험으로 확인: 40줄 중 11줄만 남음). 하지만 대상 목록은 마스킹 시작 때 한 번 만들어지고 다른 실행기의 프로그램 로그는 아직 없으며, 같은 로그 디렉터리에서 두 프로그램이 동시에 도는 일은 잠금이 막습니다.
- **(c) HUP/INT/TERM, STALLED, ORPHANED, 2초 확인, pid만 보내기**: 이전 검토 때와 같이 동작합니다. HUP은 중단 요청으로 처리되어 SIGINT, 프로그램 rc 130, 잠금 해제의 순서로 끝났고(홈 마스킹까지 돎), SIGUSR1로 죽인 실행기는 `ORPHANED` 줄을 남기고 잠금을 유지했으며 마스킹은 돌지 않았습니다. 한도 도달은 SIGINT 한 번으로 프로그램 rc 130, 실행기 124입니다. 종료 코드 통과(7)와 보드 이상 종료 2도 확인했습니다. 새 코드가 이 경로를 바꾼 곳은 없습니다.

### 2. `harness.py` SIGINT 경로 (단계별)

| 단계 | 워치독 SIGINT 뒤 | `close_device`에 닿는가 | 트레이스 | 즉시 실행 연산이 트레이스가 살아 있는 동안 도는가 |
| --- | --- | --- | --- | --- |
| `open_device` 중(321~331행) | 기록하는 처리기가 SIGINT를 잡아 두었다가 `open_device`가 돌아와 `dev`가 묶인 뒤 `try` 안(`if held: raise KeyboardInterrupt`)에서 올립니다 | 예, `finally`에서 | 없음 | 없음 |
| `open_device`가 예외를 냄 | 처리기를 되돌리고 그대로 다시 올립니다. `dev`가 없으므로 `finally`에 들어가지 않고 NameError도 안 남 | 닿을 장치가 없음 | 없음 | 없음 |
| 즉시 실행 단계(워밍, 시간 측정) | 기본 처리기가 KeyboardInterrupt를 올립니다. `run_one`의 `finally`가 입력을 해제하고 `main`의 `finally`로 | 예 | 없음 | 해당 없음 |
| `begin_trace_capture` 중(220~228행) | 같은 방식으로 `tid`가 묶일 때까지 붙잡았다가 `try` 안에서 올립니다 | 예 | `except BaseException`이 `end_trace_capture`, `release_trace` 순으로 실행하고 다시 올립니다. `tid`가 묶인 뒤이므로 닿습니다 | 해제 뒤에만 `deallocate(x)`가 돕니다 |
| 캡처 구간(`fn()` 실행 중, 230~240행) | KeyboardInterrupt가 `except BaseException`으로 들어가 위와 같은 정리 | 예 | 끝낸 뒤 해제 | 해제 뒤에만 |
| 재생 구간(246~257행) | `finally`가 `release_trace`, `deallocate(y_tr)` | 예 | 해제 | 해제 뒤에만 |
| 정리 중(356행~) | `finally` 첫 줄에서 SIGINT를 무시로 바꿉니다. 이후 SIGINT는 영향이 없고 SIGTERM이 최후 수단입니다 | 예, `release()` 실패해도 안쪽 `finally`에서 | 정리 시점에 살아 있는 트레이스는 없음 | 없음 |

- 틈: 참고 4번(캡처 직후 한 바이트코드 구간).
- 새 시험 3개(`test_sigint_during_open_device_still_closes`, `…capture…[begin]`, `…[capture]`)는 진짜 `harness.main()`을 돌립니다(`ttnn` 자리만 가짜이고 잠금 확인, 결과 JSON, `release` 흐름은 실제 코드). 옛 `harness.py`에 대고 돌리면 세 개 모두 실패합니다(`SIG_IGN` 단언과 `device closed` 등). 맞습니다.
- 기기에서만 알 수 있는 것(추론): SIGINT가 C++ 안에서 돌아오지 않는 호출(`open_device`, `begin_trace_capture`, `execute_trace`, 동기화)에 묶여 있으면 파이썬 처리기는 그 호출이 돌아올 때까지 미뤄지고, 돌아오지 않으면 SIGTERM만 남습니다. `end_trace_capture`와 `release_trace`가 도중에 멈춘 캡처 상태에서 제대로 끝나는지는 가짜로 알 수 없습니다.

### 3. `golden_driver.py`

- `mandatory_ok = shape_ok and finite and (pcc64 >= 0.99)`입니다(306행). `pcc64`가 None이거나 NaN이면 거짓이고, 0.99 미만이면 거짓입니다. float32 `pcc`는 `mandatory_ok_pcc32`로 기록되고, 둘이 갈리면 `mandatory_note`만 붙으며 실패가 아닙니다. 검사 목록(1078행)은 `mandatory_ok`를 그대로 씁니다. float64가 0.99 미만인 경우를 통과시킬 길은 없습니다.
- 장치 쪽 코드 경로의 변경은 `open_device` 주변의 SIGINT 붙잡기뿐입니다(`dev`가 묶인 뒤 `raise KeyboardInterrupt` -> 기존 `except KeyboardInterrupt`와 `finally`의 `close_device`). 나머지 diff는 주석, 문구, 판정 식입니다.

### 4. 마스킹 도구

- `redact_ttsmi.py`: 적대적 입력 여덟 가지(이스케이프된 따옴표, 중첩, 숫자·null 값, 줄 끝에서 잘린 문자열, 작은따옴표 키, 키와 값 사이 줄바꿈, 같은 키 두 번, 개체 값) 가운데 바꿀 수 있는 것은 모두 `"REDACTED"`로 바뀌었고, 바꿀 수 없는 것(개체 값, 작은따옴표 키, 키 뒤 줄바꿈)은 종료 코드 1로 파일을 그대로 두고 실패했습니다(실패 쪽으로 닫힘). 멱등입니다. 출력은 키 이름과 바이트 위치만 말하고 값은 말하지 않습니다.
- `redact_paths.py`: 홈 경로 세 형태를 바꾸고 `/home/<계정>2/…` 같은 이어지는 이름은 지킵니다. `.git` 안의 파일은 건드리지 않고(오류로 보고), 심볼릭 링크는 따라가지 않으며, 이진 파일은 건너뜁니다. 멱등이고 출력의 파일 이름에서 홈 경로, 계정, 호스트 이름을 바꿔 적습니다. 기계 값은 코드에 박혀 있지 않고 실행할 때 읽습니다. `--check --tracked`와 `--staged`는 121개 파일에서 0건입니다. 경계 규칙은 참고 2번.

### 5. 골든 도구

- 원래 케이스 파일 16개는 수정 시각이 17:59이고 sha256이 `MANIFEST.json`과 모두 같습니다(16/16).
- `targets.json`: 원래 8케이스 키(`min_over_cases`, `min_over_cases_pcc64` 등)의 값이 이전과 같고(예: `pose_enc` 0.9999960748470853), 모든 케이스 키(`min_over_all_cases`, `…_pcc64`, `cases_in_min_over_all_cases` 10개)가 더해졌습니다.
- `real_tabletop`(S=1, 2): 자기 점검 34개 모두 통과, 실패 0, 실행 사이 최대 차이 0. 원본 이미지가 779×520이라 가로 3:2로 자르려 아래 한 줄을 버린 779×519를 썼고 MANIFEST에 `any_cropped: true`, `crop_box [0,0,779,519]`로 적혀 있습니다. 홈 경로는 `~`입니다.
- 소비자: `golden_io.KINDS`는 그대로 `("synthetic", "real")`이고 기본 반복은 이것만 씁니다. 새 장면은 `gio.kinds()`, `gio.scenes()`로 이름을 대야만 보입니다. `bench_3090.py`, 드라이버, 하네스는 기본 종류만 씁니다. 따라서 조용히 새 장면을 집어 오지 않습니다.

### 6. 테스트

- 262 passed, 157.95초(단독 전경 실행). 참고 3번의 조건에서는 2개가 실패합니다.

### 7. 래퍼 확인 실행 `port/stage1/run_stage1.sh p1_wrapper_check 120 -- --help`: **Go**

- 해로울 것이 없습니다. `harness.py --help`는 인자 분석에서 끝나며 `ttnn`을 불러오지 않고 장치를 열지 않습니다(해당 줄은 `main()`보다 앞). 실제 잠금을 잡았다가 풉니다.
- 먼저 `port/stage1/logs`가 없으면 `board_run.sh`가 만듭니다(현재 없음). 이 디렉터리는 `.gitignore`에 없으므로 실행 뒤 로그 파일이 추적 후보로 나타납니다. 커밋 여부는 사용자가 정합니다.
- `STAGE1_OWNER`를 설정하면 잠금 소유자가 구분됩니다(기본 `user`는 사용자의 이름과 같아 보입니다). 예: `STAGE1_OWNER=agent-P1check`.
- 출력에서 볼 것:
  1. 종료 코드 0, 그리고 `port/BOARD.lock`이 사라졌는지.
  2. `events.log`의 `tt-smi -s ok` 줄(`board_type=p150a`, `dram_status=True`, `stdout_pure_json=true`)과 `snapshot files stored with the identifier fields redacted (…)` 줄, `program exit rc=0`, 마지막의 `home directory replaced by ~ in this run's files … N of M file(s) rewritten` 줄.
  3. `p1_wrapper_check_ttsmi.json`에서 `Hostname`, `board_id`, `BOARD_ID_HIGH/LOW`, `ASIC_ID`, `ASIC_ID_HIGH/LOW`가 `REDACTED`이고 `_ttsmi.err`, `_ttsmi_check.txt`에도 원본 값이 없는지, `/tmp/board_run_ttsmi.*`가 남아 있지 않은지.
  4. 잠금 줄이 `owner=<…> pid=… cmd=port/stage1/harness.py --help`인지.
  5. `python3 port/device/redact_paths.py --check port/stage1/logs`가 0건인지. 도구가 화면에 찍은 줄(실행 중 stdout)에는 홈 경로가 그대로 보이므로 문서에 붙여 넣을 때 `~`로 바꾸십시오(홈 마스킹 전에 찍힌 줄입니다).
  6. ASIC 온도와 전력이 이전 스냅샷(46~52 °C, 19~37 W) 범위인지.

## 검증하지 못한 것

- 실제 `run_stage1.sh`를 실행하는 것: `port/stage1/` 실행 금지로 하지 않았습니다. 래퍼가 감싸는 `board_run.sh`는 같은 인자 형태로 스크래치에서 돌려 봤고, 래퍼 자체는 코드 읽기와 `models/tests/test_run_stage1_host.py`의 통과로만 확인했습니다. 래퍼가 `harness.py --help`를 실제로 지나는 마지막 한 걸음은 7번의 실행에서 처음 확인됩니다.
- 기기에서만 알 수 있는 것 전부: C++ 호출에 묶인 SIGINT, `end_trace_capture`와 `release_trace`의 도중 중단, 실제 `tt-smi -s`의 마스킹 대상 키 목록이 전부인지(`smbus_telem`에 이 보드 스냅샷에는 없던 키가 다른 펌웨어에서 나타나는지).
- `redact_paths.py`의 `--staged`를 장기간 쓸 때의 성능, 매우 큰 로그 파일(수백 MB)에서의 메모리 사용(전체를 메모리에 읽음).
- `test_run_stage1_host.py`, `test_redact_*`, `test_board_run_host.py` 새 시험의 줄 단위 검토. 이름과 구조, 통과 여부만 봤습니다.
- 하네스 `--impl user` 경로와 사용자 구현 자체(사용자 소유).
- git 이력의 작성자 이름과 이메일 공개 여부는 판단하지 않았습니다.

## 수정분 재검토 (d1355e9)

검토일: 2026-12-06 밤. 대상: `git diff dbe3cae d1355e9`의 `harness.py`, `redact_paths.py`, 세 시험 파일, `STAGE1_HANDOFF.md`. 읽기만 했고 보드와 `port/stage1/` 실행은 하지 않았습니다.

### 결과: 막힘 없음, 고칠 것 없음

### 1. `harness.py` `run_one`의 트레이스 구간 (215~269행)

**(a) 구간의 모든 끝에서의 동작.** 함수 전체를 읽고 아래 표로 따라갔습니다. `release_trace`는 바깥 `finally`에만 있어 한 번만 불리고, `tid`가 `None`이면 부르지 않습니다(`is None` 비교라 트레이스 번호 0도 처리됨). `y_tr`은 `release_trace` 뒤에 해제합니다(튜플 순서).

| 끝나는 방식 | `end_trace_capture` | `release_trace` | 트레이스가 살아 있는 동안 도는 즉시 실행 연산 |
| --- | --- | --- | --- |
| 정상 | 안쪽 `try`에서 한 번 | 한 번, 그 뒤 `y_tr` 해제 | 없음 |
| 캡처 중 사용자 구현 예외 | 처리기가 한 번(캡처가 열려 있음) | 한 번(`y_tr`은 아직 `None`이라 해제 건너뜀) | 없음 |
| `begin_trace_capture`가 돌아오기 전 SIGINT | `tid`가 묶이면 처리기가 한 번 | 한 번 | 없음 |
| `end_trace_capture` 중 예외 | 처리기가 한 번 더 부르고 실패는 출력만 | 한 번 | 없음 |
| 캡처와 재생 사이의 SIGINT(`_capturing = False` 자리 포함) | 이미 끝남. 처리기를 거치지 않음 | 바깥 `finally`가 한 번 | 없음 |
| 재생 또는 읽기 중 예외나 SIGINT | 이미 끝남 | `finally`가 한 번, 그 뒤 `y_tr` 해제 | 없음 |

- 이전 검토의 틈(캡처 직후 `res["trace_captured"] = True` 전후에 들어오는 SIGINT가 트레이스를 해제하지 못함)은 닫혔습니다. 바깥 `try`가 `begin_trace_capture` 직후부터 재생 끝까지를 덮습니다.
- 남는 좁은 경우(참고): `end_trace_capture`가 돌아온 직후 같은 `try` 본문 안에서 SIGINT가 한 바이트코드 간격으로 들어오면 처리기가 이미 끝난 캡처에 `end_trace_capture`를 한 번 더 부릅니다. 예외면 잡아서 출력만 하므로(`except Exception`) 해제와 `close_device`에는 영향이 없습니다. 이 호출이 기기에서 해가 되는지는 기기에서만 알 수 있습니다.
- 트레이스가 살아 있는 동안 도는 것은 `end_trace_capture`, 플래그 되돌리기, 출력뿐이고, 즉시 실행 연산(`deallocate(x)`, 다음 S의 `_prepare`)은 모두 `release_trace` 뒤입니다. CONTEX 10절의 금지(트레이스가 살아 있는 동안 즉시 실행)에 걸리는 구간은 없습니다.

**(b) `finally`가 `main`의 정리를 건너뛰게 만들 수 있는가.** 아닙니다. 정상 경로에서만 정리 실패(`Exception`)를 다시 올리고(`done` 플래그), 그 예외는 `main`의 `except Exception`(`rc = 1`, 남은 S 중단)으로 가서 `finally`의 `close_device`에 닿습니다. 다른 예외가 이미 진행 중이면 정리 실패는 출력만 하고 원래 예외가 이깁니다. 정리 중 새 SIGINT(KeyboardInterrupt)가 들어와도 `main`의 `finally`는 그대로 실행되어 `close_device`에 닿습니다. `run_one` 바깥쪽 `finally`의 `ttnn.deallocate(x)`가 던지는 예외도 `main`의 같은 처리를 탑니다.

**(c) 정상 경로의 결과 JSON.** 같은 시험을 `dbe3cae`의 `harness.py`와 새 `harness.py`에 모두 돌려 비교했습니다(가짜 ttnn, `--trace --replays 3`, 사용자 구현은 SIGINT 없이): 두 결과의 `trace`("captured"), `trace_captured`(true), `replay_identical`(true), `replay_ms_all`의 개수(3), 트레이스 호출 순서(begin, end, release), 닫힌 장치 수(1), `ok`(가짜의 PCC 때문에 false), 종료 코드가 같습니다. 정상 경로에서 달라진 동작은 없습니다.

**시험.** `test_stage1_harness_host.py`, `test_omega_graph_dryrun.py`, `test_redact_paths.py`, `test_run_stage1_host.py`, `test_golden_driver_host.py`를 함께 돌려 125 passed(109초)입니다. 새 경우 `after_capture`는 `_capturing` 설정자가 SIGINT를 올려 '캡처와 재생 사이' 틈을 직접 만들고, 트레이스 호출이 정확히 begin, end, release 한 번씩인지, 재생이 시작되지 않았는지, 장치가 닫혔는지를 확인합니다. 진짜 `harness.main()`을 돌립니다.

### 2. `redact_paths.py`

- 새 규칙: 홈 경로 바로 뒤의 `.`는 그 뒤가 공백, 글의 끝, 또는 `"'`)]}>,;:` 중 하나일 때만 이름을 끝내는 것으로 보고 `~`로 바꿉니다(`<홈>.` -> `~.`). 그 밖의 `.`(`.bak`, `..`, `.x`, `.-`)와 `-`, 글자, 숫자, `_`는 이름의 연속으로 봐서 남깁니다. `--check`는 홈 경로 뒤가 글자, 숫자, `_`가 아니면 모두 '홈 경로'로 잡으므로, 남은 `.bak`, `-old` 등이 잡힙니다.
- 가짜 `HOME`, `LOGNAME`(스크래치)에서 20만 개의 무작위 문자열(경계 문자, 따옴표, 괄호, 비ASCII, 공백, 줄바꿈, 이어 붙은 이름 포함)을 만들어 확인했습니다: 재실행해도 변하지 않음(멱등), 바꾸고 남은 홈 경로 가운데 '다른 이름'(뒤에 글자, 숫자, `_`)이 아닌 것은 모두 `--check`가 잡음, 남은 계정 이름 단어도 모두 잡힘. 위반 0건입니다. 손으로 고른 열세 경우도 맞습니다(`saved <홈>.`는 `~.`, `<홈>.bak`, `<홈>..`, `<홈>.x`, `<홈>.-`, `<홈>-old`는 남고 flagged, `<홈>2`와 `<홈>s`는 남고 flagged 아님).
- 한 가지 알아 둘 점(참고): 홈 경로의 *앞*은 보지 않아 `x<홈>/y`도 `x~/y`로 바뀝니다(이전과 같음).

### 3. 시험 두 곳의 강건화가 단언을 약하게 하지 않는가

- `test_golden_driver_host.py` 705행: 남의 잠금 줄의 pid를 `1`에서 `os.getppid() + 1`로 바꿨습니다. '다른 pid가 쥔 잠금이면 거부' 단언이 부모 pid가 1일 때도 성립하게 하는 변경이고, 단언 자체는 그대로입니다.
- `test_stage1_harness_host.py`: 각 시험이 `main()`을 기본 SIGINT 처리기로 시작하고(`board_run.sh`가 `env --default-signal=INT`로 시작하는 것과 같음) 끝에 원래 상태로 되돌립니다. 이전에는 상속된 처리기에 의존했으므로 더 엄격합니다. 새 단언(`trace: replay`가 출력에 없음)은 추가이고, 트레이스 호출 순서, 닫힌 장치, JSON 단언은 그대로입니다.

### 검증하지 못한 것

- 이 변경분도 기기에서만 알 수 있는 것은 같습니다: 끝난 캡처에 대한 두 번째 `end_trace_capture`와, `release_trace`가 C++ 안에서 오래 걸릴 때의 SIGINT 처리.
- `test_redact_paths.py`의 새 시험을 줄 단위로 검토하지는 않았고, 위 무작위 시험과 통과 여부로 확인했습니다.
