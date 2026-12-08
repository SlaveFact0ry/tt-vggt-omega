# P-5 프로파일 드라이버 보드 프로그램 검증

검증일: 2026-12-08. 대상: `port/device/profile_driver.py`(904줄, sha256 접두 `9a329bf9b428fda9`)와 `models/tests/test_profile_driver_host.py`(sha256 접두 `a90d78a76e9a2faf`). 둘 다 미커밋 새 파일입니다. 보드는 열지 않았고 `board_run.sh`, `tt-smi`, 드라이버의 보드 모드는 돌리지 않았습니다. `~/tt-vggt`, `~/tt-metal`은 읽기만 했습니다(고정 트리 `tools/tracy/__main__.py`, `__init__.py`, `common.py`, `serve_wasm.py`, `tracy_ttnn.py`, `process_ops_logs.py`, 캡처 도구 소스 `capture/src/capture.cpp`). 저장소 파일은 이 문서 외에는 바꾸지 않았습니다. 변형은 스크래치 디렉터리의 복사본에서만 돌렸습니다.

## 결과 요약

- 판단: 이 프로그램은 지금 그대로 S = 1로 보드에서 돌려도 됩니다. S = 1 결과(아래 5절의 신호)를 본 뒤 S = 4도 지금 그대로 돌려도 됩니다. 막힘은 없습니다.
- 막힘 0건, 고칠 것 2건, 참고 9건입니다. 고칠 것 둘은 보드 안전을 직접 해치지 않는 보강입니다(잠금이 ORPHANED로 남는 쪽의 위험을 줄입니다). S = 1 전에 고치면 좋고, 고치지 않아도 실행을 막지 않습니다.
- 테스트: 21 passed(27.9초), 기대와 같습니다.
- `--check`: `check: ok`(종료 코드 0). 아무것도 만들지 않았고(`port/profile` 안에 `_review_check` 없음) 기기를 열지 않았습니다.
- 변형 8개 모두 테스트가 잡았습니다(표 D).
- 도달하지 못한 것: 실제 Tracy 클라이언트와 캡처 도구를 붙인 실행(보드 없이는 불가), `python -m tracy`의 `runctx` 아래에서 `sys.exit(main())`이 끝나는 실제 모습, 실제 `ttnn`의 `close_device`가 장치 프로파일러 데이터를 읽는지, `SIGCHLD`를 `ttnn`이 건드리는지. 모두 5절에 "첫 실행만 확인할 수 있는 것"으로 올렸습니다.

## 발견 사항

| # | 등급 | 위치 | 무엇 | 왜 | 고칠 방법 |
| --- | --- | --- | --- | --- | --- |
| 1 | 고칠 것 | `profile_driver.py:324-327`(`Capture.poll`), `:354`, `:745` | `os.waitpid`가 `ChildProcessError`를 내면 캡처 도구가 이미 끝난 것으로 간주하고 `"not a child"`를 돌려줍니다. 살아 있는지 확인하지 않습니다. 이때 `stop`은 `alive_before_stop=False`로 보고 flush 대기와 SIGINT를 건너뛰고, 프로그램이 캡처 도구가 살아 있는 채 끝납니다 | 자식이 아니게 되는 경우는 `ttnn`이나 다른 라이브러리가 `SIGCHLD`를 `SIG_IGN`으로 두어 자식이 자동으로 회수되는 때입니다(그러면 캡처 도구가 살아 있어도 `waitpid`가 실패합니다). 드물지만, 일어나면 감시자가 잠금에 ORPHANED를 남기고 사용자가 손으로 풀어야 합니다. 보드 자체에는 영향이 없습니다 | `ChildProcessError`일 때 `os.kill(pid, 0)`으로 생존을 보고, 살아 있으면 `None`을 돌려 기다리게 하십시오. 죽었으면 지금처럼 문자열 |
| 2 | 고칠 것 | `profile_driver.py:786-793`(`check_main`), `:256-259`(`tracy_prereqs`) | `--check`는 `import tracy`만 확인합니다. `python -m tracy`는 시작할 때 `tracy.serve_wasm`(websockets, asyncio)과, `runctx` 안에서 `tracy.tracy_ttnn`(seaborn, ttnn)을 가져옵니다(`__main__.py:10`, `__init__.py:78`). 이 모듈이 없으면 exec 뒤에 자식이 바로 죽습니다 | 이 환경에서는 `seaborn`, `websockets`, `loguru`, `click`, `pandas`가 모두 있습니다(`find_spec`으로 확인). 그래서 지금은 일어나지 않습니다. 그래도 exec 뒤에 죽으면 프로그램이 끝나는 순간 캡처 도구는 `pdeathsig`로 죽지만 몇 ms 동안 살아 있어, 감시자의 끝 확인과 겹치면 잠금이 ORPHANED가 될 수 있습니다(추론) | `tracy_prereqs`에 `find_spec`으로 `seaborn`, `websockets`, `click`, `pandas` 네 모듈 확인을 더하십시오 |
| 3 | 참고 | `board_run.sh` 13항, `profile_driver.py:570` | 캡처 도구는 같은 세션, 같은 그룹의 일반 자식입니다. 그래서 감시자의 정지 순서(SIGINT, 60초, SIGTERM)는 그룹 전체에 가므로 캡처 도구도 직접 받습니다. SIGINT를 받으면 캡처 도구는 연결을 끊고 지금까지의 `.tracy`를 저장한 채 끝납니다(`capture.cpp:134-139`). 파이썬 쪽은 KeyboardInterrupt를 받아 장치를 닫고, `Capture.stop`은 이미 끝난 캡처 도구를 보고 flush 대기를 건너뜁니다(`:354-357`). 즉 정지 때의 `.tracy`는 닫기 전까지의 호스트 데이터만 담습니다 | 정지 경로의 의도된 결과입니다. 정상 경로의 `.tracy`와 구분해서 읽어야 합니다 | 없음. JSON의 `tracy.capture.alive_before_stop`과 `interrupted`로 구분됩니다 |
| 4 | 참고 | `capture.cpp:117-128` | 캡처 도구의 SIGINT 처리기는 연결이 된 뒤에야 설치됩니다. 연결 전에는 기본 동작(종료)입니다. 감시자 정지가 exec 직후, `ttnn` 가져오기 전에 와도 캡처 도구는 SIGINT로 바로 죽습니다. 자식이 거부(rc 2)를 하고 끝나는 경로(`:745`, 대기 1초 이하의 flush 뒤 SIGINT)에서도 연결이 없으면 바로 끝납니다 | 연결을 기다리며 무한히 도는 캡처 도구가 남지 않습니다 | 없음 |
| 5 | 참고 | `profile_driver.py:194`, 실험 | `setpriv --pdeathsig TERM`은 부모의 `exec` 뒤에도 유지됩니다. 스크래치에서 같은 구조(`Popen([setpriv ... sleep 40])` 뒤 `os.execv`로 `sleep 2`로 교체)를 돌려, 부모가 exec 중에는 자식이 살아 있고(`S sleep`) 부모가 끝난 직후 자식이 사라지는 것을 확인했습니다. `tracy-capture`에는 파일 권한(capability)이 없고 일반 실행 파일입니다(`getcap` 빈 출력). 시그널은 부모를 만든 스레드가 끝날 때 가는데, 시작기는 단일 스레드이고 exec도 같은 스레드에서 합니다 | 설계의 주장이 맞습니다 | 없음 |
| 6 | 참고 | `~/tt-metal/tools/tracy/__main__.py:361-407` | `--no-capture-tool` 경로가 하는 일은 환경 변수 설정(`TTNN_OP_PROFILER`, `TT_METAL_PROFILER_TRACE_TRACKING`), `Path(-o).mkdir(exist_ok)`, 스크립트 컴파일, `sys.path.insert(0, 스크립트 폴더)`, `runctx`뿐입니다. 새 세션이나 자식은 만들지 않습니다(`os.setsid`, `launch_server_subprocess`, `run_report_setup`은 `else` 가지, 즉 캡처 도구를 쓰는 경로에만 있습니다). 시그널 처리기도 바꾸지 않습니다(`signal.signal`은 `:438-439`, 같은 `else` 가지). `runctx`는 `sys.setprofile(tracy_marker_func)`를 걸고 `finally`에서 풉니다(`__init__.py:77-87`). 드라이버의 `sys.exit(rc)`는 `SystemExit`로 `exec`를 빠져나가고 `main()`은 잡지 않으므로 종료 코드가 rc 그대로입니다. 드라이버의 정리는 `child_main`의 `finally` 안에서 이미 끝난 뒤입니다. `tracy`를 가져올 때 `common.py:32`가 `build/profiler/build_wasm/traces`를 `mkdir`하지만 이미 있어 아무것도 만들지 않습니다(`tracy_prereqs`가 존재를 요구합니다, `:254`). `serve_wasm` 가져오기는 서버를 시작하지 않습니다 | 설계의 주장이 맞습니다 | 없음 |
| 7 | 참고 | `profile_driver.py:475-481` | 첫 `warm` 순전파의 출력은 비교에 들어가지 않습니다. 기준은 첫 `plain`이고 이후 `plain`, `marked`만 그것과 비트 비교합니다(`:470-473`) | 사용자의 "출력을 비트 비교"는 이 세 번에 대해 충족됩니다. 워밍과 같은지는 보지 않습니다. 컴파일 직후 첫 실행이므로 값이 다를 이유는 없습니다 | 없음. 원하면 워밍도 기준과 비교 |
| 8 | 참고 | `profile_driver.py:407-409`, `:422-429` | 타이밍 창은 e2e의 `_eager_run`과 같은 문장입니다(동기화, t0, `_graph`, t_ret, 동기화, t1). 창 앞(`BEGIN`)과 뒤(`END`)의 신호는 창 밖입니다. `marked` 순전파에서는 단계 신호가 창 안에서 호출되므로(`signpost`는 loguru 로그와 `ttnn.tracy_message`) 그 순전파의 시간은 `plain`보다 큽니다. JSON에 종류별로 따로 기록되므로 "프로파일러 켬 대 끔" 총 시간은 `plain` 두 번으로 읽으십시오. 어느 경우든 `sys.setprofile` 훅이 모든 파이썬 호출에 걸려 있어 호스트 디스패치 시간이 훅 없는 실행보다 크게 늘 수 있습니다(스톡 `-r` 흐름 그대로) | 결과 해석에 필요합니다 | 결과 문서에 `plain`만 총 시간으로 쓴다고 적으십시오 |
| 9 | 참고 | `profile_driver.py:352-379`, `:745` | flush 대기 30초는 추정입니다(주석도 그렇게 적었습니다). 클라이언트 큐에 남은 이벤트는 SIGINT 때 버려지고(`TracyProfiler.cpp`), `--post`가 마지막 `P5_FWD_END` 신호가 보고서에 있는지 보여 줍니다. 장치 데이터가 큰 S = 4(프로그램 20000개)에서는 30초가 모자랄 수 있습니다(추론) | S = 1 결과로 판단 가능 | 5절 신호 참고 |
| 10 | 참고 | `profile_driver.py:581-595`, `:570-573` | 시작기에서 `Popen` 직후 `try`에 들어가기 전(572-573행)에 SIGINT가 오면 KeyboardInterrupt가 잡히지 않고 rc 1로 끝납니다. 이때 캡처 도구도 같은 SIGINT를 받아(연결 전, 기본 동작) 죽고, 못 죽어도 `pdeathsig`가 있습니다. 보드는 열리지 않았습니다 | 영향 없음 | 없음 |
| 11 | 참고 | `profile_driver.py:558`, `:229`, `board_run.sh` 로그 검사 | 실행 폴더 재사용 없음: `board_run.sh`가 기존 `<name>.log`를 거부하고(64), 시작기가 `tracy` 폴더가 있으면 거부하고(`_creatable`), `os.makedirs`는 `exist_ok` 없이 만듭니다. 폴더를 지우는 코드는 없습니다(`--post`의 `process_ops`가 `reports/<날짜>`를 `rm -rf` 후 다시 만드는 것은 `tracy` 하위의 새 날짜 폴더에만 해당합니다, `process_ops_logs.py:1440`) | 설계의 주장이 맞습니다 | 없음 |
| 12 | 참고 | `profile_driver.py:92-96`, `board_run.sh` 17항 | 쓰이는 경로는 모두 `$BOARD_LOGS/tracy` 아래입니다. `.logs/tracy_profile_log_host.tracy`(캡처 도구), `.logs/profile_log_device.csv`와 기타 장치 프로파일러 파일(`TT_METAL_PROFILER_DIR`), `launch.json`, `capture.log`, 사후 처리 때 `.logs/tracy_ops_times.csv`, `.logs/tracy_ops_data.csv`, `reports/<날짜>/…`, `post_process.log`. `~/tt-metal` 아래에는 쓰지 않습니다: `PYTHONDONTWRITEBYTECODE=1`이 `board_run.sh`에서 내보내지고(`--post`는 `:851`에서 직접 설정), `traces` 폴더는 이미 있고, `embed.tracy` 링크와 GUI 서버는 캡처 도구 경로에만 있습니다. `board_run.sh`의 홈 경로 치환(17항)은 로그 폴더 바로 아래 파일만 다루므로(`-maxdepth 1`) `tracy/` 안 파일에는 홈 경로가 그대로 남습니다(`.tracy`, CSV의 소스 경로). `port/profile/`은 `.gitignore`에 있어 커밋되지는 않습니다. 다만 결과 문서에 이 파일의 내용을 옮길 때는 `~`로 바꿔야 합니다 | 확인하지 못한 것은 C++ 런타임이 `~/tt-metal/generated` 같은 곳에 따로 쓰는지입니다(이 실행에서 처음 켜는 장치 프로파일러가 쓰는 경로) | 첫 S = 1 실행 전 표식 파일을 만들고, 실행 뒤 `~/tt-metal`에서 그 표식보다 새 파일을 찾아 보십시오(5절) |

## A. 프로세스 구조와 시그널(읽기와 실험으로 확인한 것)

- 보드를 여는 프로세스: `board_run.sh`가 `setsid env --default-signal=INT python <프로그램>`으로 시작하는 프로세스 P가 시작기입니다. P는 캡처 도구를 `Popen`으로 시작한 뒤(`:570`) `os.execve`로 같은 pid에서 `python -m tracy --no-capture-tool …`로 바뀝니다(`:590`). pid와 부모가 그대로라서 `golden_driver.check_guarded`(`:190`의 `getppid() == BOARD_LOCK_PID`)를 자식이 다시 통과합니다. `tracy`의 `Popen(preexec_fn=os.setsid)`는 `--no-capture-tool`에서 호출되지 않습니다(`__main__.py:409-429`는 `else` 가지).
- 그룹 밖으로 나가는 자식: 코드 전체에서 새 세션을 만드는 호출(`start_new_session`, `setsid`, `setpgid`, `preexec_fn`, `shell=`)이 없습니다(소스 계약 테스트가 AST로 검사하고, 변형 M1이 이를 잡습니다). 캡처 도구의 그룹과 세션은 `group_check`가 exec 전(`:583`)과 자식 시작 때(`:638`) 두 번 확인합니다. `nvidia-smi`는 `subprocess.run`의 일반 자식이고 시간 제한(30초)이 있습니다.
- 정지 순서가 각 단계에서 하는 일:
  - exec 전(torch와 포트 모듈 가져오기, 거부 검사, 0.5초 대기): KeyboardInterrupt는 `except`로 잡혀 캡처 도구를 멈추고 130(`:591-592`). 보드는 열리지 않았습니다.
  - exec 직후, 장치 열기 전: 자식의 `try`가 KeyboardInterrupt를 잡아 130. `dev`가 없으므로 `close`는 건너뛰고 캡처만 멈춥니다(대기는 1초 이하, `:745`).
  - 장치 열기 중: SIGINT를 붙잡아 두었다가 열린 뒤 `KeyboardInterrupt`(`:689-698`). e2e와 같습니다.
  - 순전파 중: KeyboardInterrupt, `finally`에서 SIGINT 무시, `synchronize_device`, `release`, `close_device`(e2e와 같은 순서와 같은 보호).
  - 닫는 중과 flush 대기 중과 캡처 대기 중: SIGINT는 무시 상태(`:722`)이므로 60초 안에 끝나지 않으면 감시자가 SIGTERM을 보내고, 기본 처리로 프로세스가 죽습니다. 이 점은 다른 모든 드라이버와 같은 규칙입니다. 이 시점에 캡처 도구도 같은 SIGTERM을 받습니다.
- 캡처 도구가 살아 있는 채 프로그램이 끝나는 경우: `stop`이 SIGINT, `capture-wait` 대기, SIGTERM, 60초 대기까지 가고 SIGKILL은 보내지 않습니다(`:353-379`, 테스트 `test_capture_stop_never_sigkill`, 변형 M2가 잡힘). 그래도 살아 있으면 `left_alive`로 rc 3이고 프로그램이 끝나며 감시자가 ORPHANED를 남깁니다. 이는 규칙이 요구하는 방향입니다(잠금을 풀지 않음). 단 발견 1의 경우는 이 점검에 닿지 못합니다.
- 무한 대기: 코드에 한도 없는 대기가 없습니다. `_wait`는 시간 제한이 있고(`:343-351`), `waitpid`는 `WNOHANG`, `nvidia-smi`는 30초 제한입니다. 최악의 시간은 (실행) + flush 30 + 캡처 900 + SIGTERM 60 = 실행 + 990초입니다. 감시자 한도 1500초와는 실행이 510초 안에 끝날 때만 맞습니다. 넘으면 감시자가 한도에서 SIGINT를 보내고(캡처 도구도 같이 받아 저장을 시작), 60초 뒤 SIGTERM으로 둘 다 죽입니다. 그러면 장치는 이미 닫혔어도 `.tracy`가 잘릴 수 있습니다. 프로파일러를 켠 실행 시간은 이전 e2e S = 1(약 11초)에 비해 훅 때문에 느려지지만 수십 배가 아니면 한도 안입니다(추정). 한도는 S = 1 결과로 정하십시오(5절).
- 시그널 처리기: 자식은 `python -m tracy`가 건드리지 않은 기본 처리기에서 시작하고(`:662`가 상속된 `SIG_IGN`을 복구), 장치를 여는 동안만 붙잡기 처리기를 쓰고, 정리는 `SIG_IGN`으로 합니다.

## B. 기기 경로 동등성(HEAD의 `e2e_driver.py`와 문장 단위로 대조)

- 거부가 장치 열기 전: 시작기는 환경, 잠금 보호, GPU, 폴더, 도구, `host_refusals`(스테이지 1 sha256, 노브 고정, `OUT_KEYS`, 골든, 체크포인트)를 `import ttnn` 없이 합니다. 실제로 `host_refusals`를 호출한 뒤 `ttnn`이 `sys.modules`에 없음을 확인했습니다(`torch`만 있음). 자식은 같은 검사를 다시 하고 장치는 그 뒤에 엽니다(`:635-661`이 `:691`보다 앞). 변형 M6(자식의 보호 검사 삭제)을 테스트가 잡습니다.
- 열기 매개변수: `ttnn.open_device(device_id=0, l1_small_size=EXPECTED_L1_SMALL, trace_region_size=EXPECTED_TRACE_REGION)`는 HEAD `e2e_driver.py:861-862`와 글자가 같습니다. 포트 생성 `tvo.TtVggtOmega(model, dev, tvo.FusedConfig({}), parts=tvo.PARTS, stage1=impl)`도 HEAD `:872` 근처와 같습니다. 입력은 합성 골든 `case_path("synthetic", S, "fp32")`의 `images`입니다.
- 창: `profiled_run`의 동기화, t0, `port._graph(x_dev, S)`, t_ret, 동기화, t1, 읽기와 해제(`finally`)는 HEAD `_eager_run`(`:298-318`)과 같은 문장 순서입니다. 신호 호출 둘이 창 앞뒤에 붙을 뿐입니다. 서명 `port._read`, `port._free(*port._flat_outs(outs))`도 같습니다.
- 신호 래퍼가 장치 호출을 더하지 않음: `SignpostClock`은 `FullStageClock`을 상속해 `ttnn=None, dev=None`으로 만들고(`:395-398`), `_wrap`을 신호 두 번(`ctx.signpost`)과 원 함수 호출로 다시 정의합니다. 동기화가 없습니다. 변형 M4(래퍼 안에 `synchronize_device` 추가)를 테스트가 잡습니다. 단계 분류는 상속한 `install`이 하므로 `FullStageClock`과 같습니다(테스트가 독립 계산과 비교).
- 트레이스 API 없음: 소스 계약 테스트가 `warm`, `_capture`, `_eager_warm`, `execute_trace`, `begin_trace_capture`, `end_trace_capture`, `capture_trace` 이름을 AST로 금지하고, 가짜 `ttnn`은 트레이스 API 호출을 기록하고 예외를 냅니다. 실행 중에도 `port._traces`가 비어 있음을 매 순전파마다 확인합니다(`:448`). 변형 M5(`port.warm` 추가)를 테스트가 잡습니다.
- 정리 순서: `synchronize_device`, `port.release()`, `gc.collect()`, `close_device`, 그다음 캡처 정지(`:722-745`). e2e(HEAD `:895-916`)와 같고 캡처 정지만 더 있습니다. 어느 지점의 KeyboardInterrupt도 `finally`로 모입니다(`:712-721`). 변형 M8(`close_device` 삭제)을 테스트가 잡습니다.
- 환경: 시작기가 설정하는 여섯 개(`TT_METAL_PROFILER_DIR`, `_SYNC=1`, `_CPP_POST_PROCESS=1`, `_PROGRAM_SUPPORT_COUNT`, `TT_METAL_DEVICE_PROFILER=1`, `TRACY_PORT`)는 스톡 부모(`__main__.py:205`, `:259`, `:338`, `:359`, `:422`, `:427`)와 같고, 자식 쪽 둘(`TTNN_OP_PROFILER`, `TT_METAL_PROFILER_TRACE_TRACKING`)은 `:365-366`입니다. 자식은 이 여덟 개가 기대값과 정확히 같은지 검사하고(`:288-300`), 다른 프로파일러 변수(`FOREIGN_ENV`)가 있으면 거부합니다. 변형 M7(`TT_METAL_PROFILER_DIR` 누락)을 테스트가 잡습니다. `TT_METAL_DEVICE_PROFILER`는 `golden_driver.REFUSED_ENV`에 있으므로 자식은 이 여덟 개를 뺀 환경으로 `td.refuse_reason`을 호출합니다(`:288`).
- 노브 고정: `e2e.knob_refusal`을 시작기와 자식이 각각 호출합니다. `FusedConfig({})`이므로 기본값입니다.

## C. 경로 목록

발견 12에 있습니다. 한 가지 더: 시작기의 `launch.json`은 `_tilde`로 홈 경로를 `~`로 바꿔 씁니다. `capture.log`와 `post_process.log`는 도구가 쓰는 대로이고, `tracy/` 안이라 `board_run.sh` 17항 치환 대상이 아닙니다.

## D. 테스트와 변형

- `source ~/tt-vggt/env.sh; PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider models/tests/test_profile_driver_host.py`: 21 passed, 27.9초.
- `python port/device/profile_driver.py --check port/profile/_review_check --S 1 --impl-sha256 848c7e9a78d79fbd`: 캡처 명령(`setpriv --pdeathsig TERM -- ~/tt-metal/build/tools/profiler/bin/tracy-capture -o …/tracy/.logs/tracy_profile_log_host.tracy -f -p 8086`), 환경 여섯 개, 자식이 더하는 둘, exec 명령(`-m tracy --no-capture-tool -r --sync-host-device -o … -n … profile_driver.py --child … --support-count 12000 --plain 2 --marked 1 --flush-wait 30.0 --capture-wait 900.0`), 계획 `['warm', 'plain', 'plain', 'marked']`, `check: ok`, 종료 코드 0. 실행 전후 `port/profile`의 내용이 같습니다(`b1`, `gpu`).

| 변형 | 내용 | 결과 |
| --- | --- | --- |
| M1 | 캡처 도구를 `start_new_session=True`로 시작 | 잡음(`test_launcher_capture_plain_child_then_exec_stock_child`, 소스 계약 테스트도 대상) |
| M2 | SIGTERM 대기 뒤 `os.kill(pid, 9)` 추가 | 잡음(`test_source_contract_no_new_session_no_sigkill_no_trace`) |
| M3 | 정리에서 `cap.stop` 호출을 빈 기록으로 대체(캡처 도구를 기다리지 않고 종료) | 잡음(`test_child_plan_window_signposts_and_json`) |
| M4 | `SignpostClock._wrap`의 신호 앞에 `synchronize_device` 추가 | 잡음(같은 테스트, 동기화 열이 창 안에서 어긋남) |
| M5 | `run_forwards`에 `port.warm((S,))` 추가 | 잡음(가짜 `ttnn`이 `begin_trace_capture` 호출을 거부) |
| M6 | 자식의 `gd.check_guarded()` 삭제 | 잡음(`test_child_refusals_before_the_device`, `lock_pid` 사례) |
| M7 | `parent_env`에서 `TT_METAL_PROFILER_DIR` 삭제 | 잡음(자식의 환경 비교 거부) |
| M8 | `ttnn.close_device(dev)` 삭제 | 잡음(`test_child_plan_window_signposts_and_json`) |

한계: 테스트는 가짜 `ttnn`과 가짜 `tracy`, 그리고 SIGINT에 0으로 끝나며 `.tracy`를 쓰는 대역 캡처 도구로 도는 호스트 시험입니다. 실제 Tracy 클라이언트와 캡처 도구의 상호작용, `runctx` 아래 종료는 시험하지 않습니다.

## 5. 첫 보드 실행(S = 1)만 확인할 수 있는 것과 신호

S = 4는 아래가 모두 "정상"일 때 시작하십시오. 실행 전에 `~/tt-metal` 아래에 표식 파일을 하나 만들지 말고(읽기 전용 규칙), 실행 뒤 `find ~/tt-metal -newer <저장소 안의 표식 파일> -not -path '*/.git/*'`로 새 파일이 있는지만 보십시오(표식은 저장소나 스크래치에 둡니다).

| 확인할 것 | 정상 신호 | 실패 신호 |
| --- | --- | --- |
| 시작기 거부 | 로그에 `[p5p] capture tool pid N (port P); exec: …` | `[p5p] refusing (rc 2, device not opened): …`(거부 사유가 그대로), 종료 코드 2 |
| 캡처 도구가 시작 직후 죽음 | 위 exec 줄 | `[p5p] ERROR (rc 3, device not opened): capture tool exited at once …`, 종료 코드 3, `tracy/capture.log`에 이유 |
| `python -m tracy` 가져오기 실패 | 자식의 첫 `[p5p]` 줄(`golden_load` 단계) | exec 줄 뒤에 파이썬 트레이스백이 있고 `[p5p]` 줄이 없음, 종료 코드 1, JSON 없음 |
| 자식 거부 | 없음 | `[p5p] refusing (rc 2, device not opened): …` 두 번째 줄(시작기 줄 뒤) |
| 장치 열림과 순전파 | `forward 0 warm begin` … `forward 3 marked end`, `identical_to_first_plain True` | `[p5p] ERROR …`(rc 3), `forward … not identical`(rc 1) |
| 장치 닫기 | `device closed`, `phases_s.close_device` | `close_device` 단계가 길게 이어지고 줄이 없음(장치 프로파일러 읽기 중) |
| 캡처 정지 | `capture: waiting 30 s …`, `capture tool pid N: rc 0 left_alive False after X s` | `alive N s after SIGINT: SIGTERM`, `left_alive True`(rc 3, 잠금 ORPHANED), `rc -15` |
| `.tracy` 파일 | JSON `tracy.tracy_file_bytes`가 양수 | `None`(rc 1) |
| 마지막 신호가 보고서에 들어갔는지 | `--post`가 `last forward signpost: P5_FWD_END_3_marked` | 그보다 앞에서 끝남: flush 30초 부족, `--flush-wait`를 늘림 |
| 프로그램 수 한도 | `--post`의 `markers dropped / buffers full: False` | `True`: `--support-count`를 늘리고 다시 |
| `capture.log`의 연결 | `Connecting to 127.0.0.1:P...`와 `Trace size …` | 연결되지 않음 또는 `failed!` |
| `~/tt-metal` 쓰기 | 새 파일 없음(`__pycache__`, `generated` 포함) | 새 파일이 있으면 알려야 함 |
| 걸린 시간 | `stop_s`, `phases_s.close_device`, 총 시간을 기록해 S = 4 한도 결정 | 실행 + 990초가 한도를 넘을 가능성 |

S = 4 한도: S = 1의 (장치 닫기 시간 + `stop_s`)를 20000/12000 이상으로 키워 보고, `감시자 한도 > 실행 + flush + 캡처 쓰기 + 60`을 만족시키십시오. 한도에서 잘리면 `.tracy`가 잘리고 장치 쪽도 닫기 도중 SIGTERM을 받을 수 있습니다(아래).

Tracy 도구의 실패가 보드를 리셋이 필요한 상태로 남길 수 있는가: 호스트 쪽 실패(캡처 도구 사망, 포트 충돌, `.tracy` 쓰기 실패, 사후 처리 실패)는 장치에 아무 호출도 더하지 않으므로 리셋 사유가 아닙니다(근거: 신호 래퍼에 장치 호출 없음, 정지 경로가 SIGKILL 없음, 캡처 도구는 장치와 통신하지 않는 호스트 TCP 클라이언트). 잠금은 발견 1의 경우를 빼면 안전하게 남거나 풀립니다. 리셋이 필요해질 수 있는 경로는 도구가 아니라 장치 쪽 프로파일러입니다. (1) 이 실행이 처음으로 `TT_METAL_DEVICE_PROFILER=1`을 켜므로 모든 커널이 프로파일러 판으로 새로 컴파일되고(`첫 호출` 시간이 길어짐) 장치 DRAM에 프로파일러 버퍼가 잡힙니다. (2) `close_device`가 장치 프로파일러 데이터를 읽는 동안 SIGINT는 무시되고, 감시자 한도(60초 후 SIGTERM)에 걸리면 장치를 연 채 프로세스가 죽는 다른 드라이버와 같은 위험이 생깁니다. 그래서 한도를 넉넉히 잡는 것이 가장 효과적인 보드 안전 조치입니다. (3) 프로그램 수 한도(`12000`)를 넘으면 데이터가 버려질 뿐이라는 것은 이 트리에서 확인하지 못했습니다(`profiler.cpp`의 "buffers were full" 문구를 드라이버가 쓰는 것만 확인). 추정이며 S = 1의 `--post`가 보여 줍니다.

## 수정분 재검증

재검증일: 2026-12-08 23:50(`date` 기준). 대상: `port/device/profile_driver.py`(sha256 접두 `073a10ade7ab0380`, 이전 `9a329bf9b428fda9`)와 `models/tests/test_profile_driver_host.py`(`6b187157b38bb93a`, 이전 `a90d78a76e9a2faf`). 이전 판의 복사본과 `diff -u`로 바뀐 줄을 모두 읽었습니다. 보드와 `--check` 외의 보드 모드는 열지 않았습니다.

- 결과: 막힘 0건, 고칠 것 0건, 참고 2건입니다. 판단: 이 버전(`073a10ade7ab0380`)은 지금 그대로 S = 1로 돌려도 되고, S = 1 결과가 정상이면 S = 4도 돌려도 됩니다.
- (a) 두 고칠 것은 요청대로 고쳐졌습니다. 발견 1: `Capture.poll`이 `ChildProcessError`에서 `kill(pid, 0)`으로 판단합니다(ESRCH면 `"gone (not a child)"`, EPERM이나 성공이면 `None`이라 `stop`이 flush 대기, SIGINT, 한정 대기, SIGTERM, 한정 대기를 그대로 밟습니다). `stop`의 `os.kill` 오류는 `signal_errors`에 기록되어 정리를 막지 않습니다. 발견 2: `TRACY_CHILD_MODULES` 여덟 개를 `find_spec`으로 확인하고, 없으면 캡처 도구 시작 전에 거부(rc 2)합니다. 정상 경로(캡처 도구가 살아 있는 우리 자식)에서는 `waitpid`가 성공하므로 새 가지에 들어가지 않습니다. 장치 경로, 순전파 계획, 정리 순서, 대기 한도(30, 900, 60초)는 차이 목록에 한 줄도 없습니다.
- (b) 덧붙인 세 가지는 정상 실행을 거부하거나 정지를 건너뛰게 하지 않습니다. `find_spec`은 최상위 모듈이라 부모 패키지를 가져오지 않습니다. 실제로 여덟 개를 호출한 뒤 `sys.modules`에 새 항목이 하나도 없고 `ttnn`, `numpy`도 없음을 확인했고 여덟 개 모두 있습니다. `stop`의 pid <= 1 또는 자기 pid 보호는 실제 캡처 pid(자식, 1보다 크고 자기 pid와 다름)와 맞을 수 없습니다. 자식의 "우리 자식이 아니면 거부"(`:655-658`)는 exec 뒤 캡처 도구가 우리 자식이므로 `waitable`이 참이고, 거부는 캡처 pid가 살아 있는데 자식이 아닐 때만입니다(드라이버가 자식이 아닌 도구를 멈추지 못하는 경우를 장치 열기 전에 막는 쪽). `--capture-pid > 1`은 시작기가 넘기는 실제 pid에서 항상 참입니다.
- (c) 테스트 25 passed(29.8초, 기대와 같음). `--check`는 `check: ok`이고 `port/profile`에는 새 폴더가 생기지 않았습니다(`b1`, `b2`, `gpu`는 이전부터). 변형 3개를 모두 테스트가 잡았습니다: n1(`poll`을 이전 동작으로 되돌림, `test_capture_not_waitable` 세 사례), n2(누락 모듈 검사 무력화, `test_launcher_refuses_missing_tracy_child_modules`), n3(SIGTERM 뒤 `kill(pid, 9)` 추가, 소스 계약 테스트와 `alive_eperm_stays`).
- 참고 1: `stop`이 `skipped`로 돌아오면(pid <= 1 또는 자기 pid) 기록의 `rc`가 `None`이라 정상 종료여도 상위가 rc 1로 봅니다. 비정상 경로에서만 일어나므로 영향 없음. 참고 2: 자식이 아닌 캡처 도구가 죽은 경우의 `rc`는 문자열 `"gone (not a child)"`이라 `capture["rc"] != 0`으로 rc 1이 됩니다(이전과 같은 방향).
- S = 1 실행에서 새로 볼 것: JSON `tracy.capture`에 `signal_errors` 또는 `skipped` 키가 있으면 비정상입니다(정상 실행에는 없어야 합니다). 로그에 `is not a child of this process` 거부가 있으면 캡처 pid 관계가 어긋난 것입니다. 그 외의 확인 항목은 5절 그대로입니다.
