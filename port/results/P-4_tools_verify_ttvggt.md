# P-4 tt-vggt 러너 검증 (PART B)

검증일: 2026-12-07. 대상: 작업 트리의 `port/device/ttvggt_runner.py`(627줄), `models/tests/test_ttvggt_runner_host.py`(57개). 측정 대상 tt-vggt는 `51e97e7`(읽기 전용 내보내기본)입니다. 보드는 열지 않았고 실제 `ttnn`은 내가 띄운 어떤 프로세스에서도 불러오지 않았습니다. `~/tt-vggt`, `~/tt-metal`은 읽기만 했고(git은 `--no-optional-locks`의 읽기 명령만), 저장소 파일은 바꾸지 않았습니다. 변형본은 스크래치 디렉터리의 복사본에서만 돌렸습니다. PART A(`e2e_driver.py` 등)는 다루지 않았습니다.

## 결과 요약

- 막힘은 없습니다. 아래를 소스로 확인했습니다. (1) 첫 캡처 뒤에 그래프를 즉시 실행하는 경로가 없습니다. (2) 준비된 S의 호출은 복사, `execute_trace`, 읽기, 호스트 마무리만 합니다. (3) tt-vggt의 즉석 경로(해제, 즉시 워밍, 재캡처)는 러너가 호출 전마다 막습니다. (4) 측정 창이 `test_vggt.py:129-135`와 문장 단위로 같습니다. (5) `~/tt-vggt`에 쓰는 경로가 없습니다.
- 고칠 것 5건, 참고 9건입니다. 고칠 것 중 러너 코드는 2건(PCC 키 완전성 검사, `peak_dram` 0.0 표기)이고 3건은 테스트의 구멍입니다.
- 호스트에서 직접 확인했습니다. 코디네이터의 내보내기본으로 러너의 검증 단계를 돌리면 25개 파일의 git 블롭 SHA-1이 모두 맞고, 가중치가 오프라인으로 풀리고, 5개 모듈이 모두 내보내기본에서(upstream `vggt`는 `VGGT_REF`에서) 불러와지고, `ttnn`은 불러오지 않으며, `~/tt-vggt` 미변경 검사가 True입니다.
- 테스트: 57 passed(5.4초). `HOME`을 빈 디렉터리로 바꿔도 57 passed(8.3초)이고 `HOME`에는 아무것도 생기지 않았습니다. 변형 45개(동등 2개 제외 43개) 중 27개를 잡았고 16개는 통과했습니다(표 E).
- 판단: 이 러너로 보드를 열어도 됩니다. 조건은 G에 적었습니다. 첫 실행은 `--host-check`가 맞습니다.

## 검증 범위와 방법

- tt-vggt `51e97e7`: `test_vggt.py` 전체, `ttnn_vggt.py`(`_ensure_installed`, `vggt_forward`, `release_device_state`, 노브 함수들), `ttnn_vggt_fused.py`(`FusedConfig`, `TtVggt.__init__`, `_graph`, `host_embed`, `host_input`, `_read`, `_finish`, `_eager_warm`, `_capture`, `_release_trace`, `warm`, `__call__`, `release`), `fused_tables.py`의 노브 읽기, `torch_vggt.py`의 가중치 해석과 `load_vggt`. `env.sh`(비추적, 워치독이 source)도 읽었습니다.
- 러너 627줄 전체와 `golden_driver.py`/`trace_driver.py`의 쓰이는 부분(`refuse_reason`, `check_guarded`, `write_json`, `_git_info`, `memory_view`, `_check`, `_finish_checks`)을 읽었습니다.
- 실제 ttnn 호출: `tt-metal` 소스의 nanobind 바인딩과 파이썬 래퍼를 읽었습니다(B).
- 호스트 실행(F): 스크래치의 스크립트가 러너 모듈을 파일 경로로 불러 `verify_sources`와 `untouched_check`를 직접 호출했습니다. `env.sh`를 source한 깨끗한 환경, `ttnn` 임포트 차단 훅, 바이트코드 끔. `ttnn`이 불러와졌는지 `sys.modules`로 확인했습니다(False).
- 테스트: 한 번에 pytest 프로세스 하나. 변형은 스크래치에 `port/device`, `models/demos/vggt_omega`, 테스트 파일을 통째로 복사해 문자열 치환 후 `-x`로 돌렸습니다(기준 복사본 57 passed 확인).

## 발견 사항

| # | 등급 | 위치 | 무엇 | 왜 | 고칠 방법 |
| --- | --- | --- | --- | --- | --- |
| 1 | 고칠 것 | `ttvggt_runner.py:395-399, 407`(참조 키 필터 453) | 다섯 PCC 키가 모두 채점됐는지 검사가 없습니다. 참조 쪽은 `isinstance(o.get(k), Tensor)`로 빠진 키를 조용히 버리고, `multi_pcc`는 있는 키만의 min을 냅니다. 키가 하나 빠져도 `pcc_min`이 정상처럼 보입니다 | 두 포트를 나란히 놓을 숫자입니다. 실제 tt-vggt는 항상 5키를 내므로 지금은 도달하지 못하지만 값싼 방어입니다 | 검사 `pcc_keys_complete` 추가: `set(per_key) == set(keys)`(`_finish_checks`의 두 번째 검사). `ref_out[S]`가 5키인지도 `_measure`에서 단언 |
| 2 | 고칠 것 | `ttvggt_runner.py:507-511` | `tv.device_peak_dram_mb`는 이 `tt-metal` 트리에서 항상 0.0을 줍니다. 호출하는 두 API(`ttnn._ttnn.device.allocator_statistics`, `ttnn.get_memory_per_bank_dram_allocation_stats`)가 `ttnn`, `tt_metal`, `tools`의 어떤 소스에도 없어서(`peak_bytes`, `allocator_statistics` 검색 결과 0건) 두 시도가 모두 예외로 떨어지고 `return 0.0`입니다. 러너는 이 0.0을 `peak_dram_mb_test_vggt`로 기록하고 `print_result`가 `peak_dram: 0.00`을 로그에 찍습니다 | 0.00이 실제 측정처럼 읽힙니다. 장치를 건드리지는 않으므로 트레이스가 살아 있는 동안의 조회 위험은 없습니다(설계 A.6의 우려 해소) | JSON에 `peak_dram_mb_test_vggt_available: false`(값 0.0일 때)와 사유를 넣고, 메모리 수치는 MV4 보기(`mem.*`)만 쓴다고 결과 문서에 적으십시오 |
| 3 | 고칠 것 | 테스트(변형 M25, M26, M30) | 안전 거부 세 가지에 테스트가 없습니다. (a) 내보내기본 모듈이 내보내기본 밖에서 불러와진 경우(`import_export`의 `wrong`, 223-225행), (b) 작업 디렉터리가 내보내기본 안(531행의 두 번째 조건), (c) 고정 변수가 빈 값으로 설정된 경우(`k in environ`, 127행)를 지워도 57개가 모두 통과합니다 | "거부하지 않는 거부"가 막힘 기준입니다. 코드는 맞게 쓰여 있습니다(F에서 실제 내보내기본으로 (a) 확인) | (a) `sys.modules`에 엉뚱한 `__file__`의 모듈을 미리 심는 케이스, (b) `monkeypatch.chdir(env.export)` 케이스, (c) `VGGT_S_CANON=""` 케이스를 `REFUSALS`에 추가 |
| 4 | 고칠 것 | 테스트(M15a/b, M16, M20, M22) | 실패 분기가 한 번도 실행되지 않습니다. 스탠드인 출력이 결정적이어서 `repeat_identical`이 항상 True입니다. `_same`을 `return True`로 바꾸거나 `all`을 `any`로 바꿔도, `identical_to_timed`를 상수 True로 바꿔도, 실패한 케이스가 rc 1이 되지 않아도, 노브 검사가 항상 통과여도 모두 57 passed입니다 | 이 검사들이 보드 결과의 판정 근거입니다. 코드는 맞습니다 | 스탠드인에 "두 번째 `execute_trace`부터 출력을 바꾸는" 모드를 더해 rc 1, `all_ok False`, `fail_reasons`를 단언. 노브는 `FusedConfig`가 기본과 다른 값을 내는 스탠드인으로 `install.knobs_default` 실패와 호출 없음을 단언 |
| 5 | 고칠 것 | 테스트(M46, M08a/b, M23) | (a) 분해 재생이 다른 S의 트레이스를 실행해도 통과합니다(M46: `tr = fm._traces[sorted(fm._traces)[0]]`). 스탠드인 트레이스는 입력 shape를 따지지 않고, 이벤트 로그의 `("exec", blocking)`에 tid가 없습니다. (b) PCC를 마지막 타이밍 출력 대신 워밍업 출력으로 계산해도 통과합니다(M08, 스탠드인 출력이 결정적). (c) `print_result`에 pcc와 latency를 바꿔 넘겨도 통과합니다(M23, 테스트가 `(layer, status, seq)`만 기록) | (a)는 "쓰기 직전 입력, 읽기 직후 출력" 규칙에서 올바른 트레이스를 고르는 줄입니다. (c)는 로그의 grep 가능한 줄이 틀린 숫자를 낼 수 있습니다 | 스탠드인 `execute_trace`/`copy`가 tid와 입력 shape를 로그에 남기고 S별로 단언. `print_result` 스탠드인이 인자 전체를 기록해 `c["pcc_min"]`, `c["latency_ms"]`와 비교 |
| 6 | 참고 | `ttvggt_runner.py:325-331` | `_require_trace`는 `fused_model()`의 `_traces`와 래퍼 동일성만 봅니다. `vggt_forward` 안의 `_ensure_installed` 조기 반환(`ttnn_vggt.py:1344`, `_INSTALL_DONE[id(device)]`)은 보지 않습니다. 같은 장치 객체를 쓰는 한 도달하지 못합니다 | 조기 반환이 풀리면 `vggt_forward`가 `warm((1,))`을 불러 트레이스가 살아 있는 채 `_eager_warm`이 돕니다(위험한 경로) | 호출 전 `ctx.tvm._INSTALL_DONE.get(id(ctx.dev))`가 True인지도 `_require_trace`에서 단언 |
| 7 | 참고 | `ttvggt_runner.py:487-489`, 573행 | 설치 중에는 SIGINT를 붙잡고(`_deferred`) SIGTERM 처리기는 어디에도 없습니다. 워치독의 정지 순서(SIGINT, 60초, SIGTERM, 60초)가 설치 중에 오면, 설치가 60초 안에 끝나지 않는 한 SIGTERM으로 정리 없이 죽습니다. tt-vggt 자신의 `test_vggt.py`는 SIGTERM에서 장치를 닫습니다(185-190행). 구체적으로 `_ensure_installed`는 `51e97e7` 기준 DEVICE_VALIDATION이 1분 47초(레거시)~2분(퓨즈드, 커널 캐시 상태에 따라)을 적었고, 한도 1200초는 그보다 4배 이상 여유입니다 | 정상 설치가 한도 시간에 걸릴 가능성은 낮지만, 걸리면 캡처 중간에 SIGTERM이 옵니다. 설치 중 멈춤은 어차피 같은 결말입니다 | 한도를 아래 G처럼 정하고, 설치 진행은 로그의 `[vggt-fused]` 줄로 판단하십시오. 필요하면 설치 밖에서만 SIGTERM을 SIGINT와 같게 처리 |
| 8 | 참고 | `ttvggt_runner.py:573-580` | 정리가 `execute_trace(blocking=False)`와 `_read` 사이에서 KeyboardInterrupt로 시작되면 `release_device_state()`가 실행 중인 트레이스를 `release_trace`합니다(분해 재생에서 `execute_trace` 뒤, 동기화 전에도 같음). 정리에 `synchronize_device`가 없고 `close_device`가 처음에 동기화합니다(`ttnn/ttnn/device.py:65-71`) | 실행 중 트레이스의 해제가 안전한지는 소스만으로 확인하지 못했습니다(P-2_3 검증의 14번과 같은 한계) | 보드에서 확인. 원하면 정리의 `release` 앞에서 `synchronize_device`를 예외 무시로 한 번 부르십시오(멈춤이면 `close_device`도 같은 곳에서 멈춥니다) |
| 9 | 참고 | `ttvggt_runner.py:381-383` | `timing_valid`는 케이스 시작 시점의 loadavg(1분)로 판정합니다. 직전에 24스레드 CPU 참조 순전파와 설치(호스트 일)가 있어서 첫 케이스의 1분 부하가 `LOADAVG_MAX`(4.0)를 넘을 수 있습니다 | `timing_valid`는 기록일 뿐 검사가 아닙니다. False가 나오면 부하 때문인지 판단해야 합니다 | 결과 해석 때 `loadavg`를 함께 보십시오. 필요하면 참조 직후 케이스 전에 부하가 내려갈 때까지 대기 |
| 10 | 참고 | `ttvggt_runner.py:393`(`_same`) | 타이밍 호출 사이에 `torch.equal`로 큰 출력 5개를 비교합니다(창 밖). `test_vggt.py`에는 없는 호스트 일이라 다음 호출의 캐시 상태에 영향이 있을 수 있습니다 | 창 안이 아니라서 측정 정의는 같습니다. 영향은 미미할 것으로 봅니다(보드에서만 확인) | 걱정되면 비교를 모든 호출이 끝난 뒤로 미루십시오(출력 참조를 모아 두면 메모리만 늘어납니다) |
| 11 | 참고 | `ttvggt_runner.py:543`, 모듈 전체 | 러너와 테스트가 아직 추적되지 않습니다. `gd._git_info()`는 `--untracked-files=no`라서 JSON의 `git.head`만으로는 러너 파일을 복원하지 못합니다 | 결과의 재현성 | 실행 전에 커밋하거나 JSON에 러너의 sha256을 기록 |
| 12 | 참고 | `ttvggt_runner.py:76`(ENV 기록) | `TT_METAL_*`(프로파일러, 워처, 느린 디스패치, 트레이스 추적은 거부), `TTNN_*`의 나머지 변수는 기록만 하고 거부하지 않습니다. `env.sh`가 설정하는 것은 `TT_METAL_HOME`, `TT_METAL_RUNTIME_ROOT`, `VGGT_REF`, `TT_DEVICE_ID`, `TT_WEIGHTS_REVISION`, `HF_HUB_OFFLINE`와 PATH/venv이고 모두 기록되거나 고정됩니다 | 이 변수들은 tt-vggt 경로가 읽는 노브가 아닙니다 | 없음 |
| 13 | 참고 | `ttvggt_runner.py:160-176` | 미변경 검사는 mtime 기준이라 `.git` 안쪽 깊은 곳의 쓰기는 보지 못합니다(`.git` 항목 자체만 봄). 거짓 실패 원인은 못 찾았습니다. 러너가 하는 git 명령은 모두 `--no-optional-locks`이고, F에서 실제 `~/tt-vggt`로 같은 호출을 한 뒤에도 `untouched: True`였습니다 | 도구 자신이 거짓 실패를 만들지는 않습니다 | 없음 |
| 14 | 참고 | 테스트 전체 | 스탠드인 tt-vggt는 실제 코드가 아닙니다(`FAKE_FUSED` 등). 제어 흐름은 `51e97e7`과 같게 쓰였음을 읽어서 확인했지만, 실제 시그니처는 F에서 따로 확인했습니다(아래 B) | 스탠드인이 실제와 어긋나도 테스트는 모릅니다 | F의 시그니처 확인을 러너의 `--host-check`로 한 번 더 하십시오(첫 실행이 이미 그렇습니다) |

## A. tt-vggt 경로 (`51e97e7`)

| 질문 | 답 | 근거 |
| --- | --- | --- |
| A.1 즉시 실행과 캡처의 순서 | `_ensure_installed`가 S 집합 `seqs = tuple(prewarm_seqs)`(`S_CANON` 미설정이면 그대로)로 `TtVggt`를 만들고 `warm(seqs)`를 부릅니다. `warm`은 정렬한 S마다 `_eager_warm`을 모두 먼저 돌린 뒤, `multi`이면 정렬한 S마다 `_capture`를 합니다. (1,)이면 e1, c1. (1,2)이면 e1, e2, c1, c2. (1,2,3,4)이면 e1..e4, c1..c4. `_capture`는 `self._traces`가 비었을 때(=첫 캡처, S=1)만 퍼시스턴트 입력에서 워밍 실행을 하고, 이후 캡처는 워밍 없이 기록만 합니다. 첫 캡처의 `begin_trace_capture` 뒤에는 어떤 그래프도 즉시 실행되지 않습니다 | `ttnn_vggt.py:1344-1363`; `ttnn_vggt_fused.py:1288-1297`(warm), `1244-1279`(`_capture`, 워밍은 1248-1254, 캡처 1262-1268) |
| A.2 준비된 S의 호출 | `host_input(host_embed)`, `copy_host_to_device_tensor`, `execute_trace(blocking=False)`, 차단 `_read`, `_finish`뿐입니다. 즉석 경로는 `S not in self._traces`일 때만이고(`ondemand`는 다른 트레이스를 해제, `S not in self._per_s`이면 모든 트레이스 해제, 즉시 워밍, 재캡처), `trace_mode == "off"`는 즉시 실행입니다. 러너는 (i) `VGGT_FUSED_*`를 환경에서 거부하고 (ii) 설치 뒤 `traces == --prewarm`과 `knobs == 기본`을 검사해 실패하면 `vggt_forward`를 호출하지 않으며 (iii) 매 호출 전 `S in fm._traces`와 `fm is ctx.fm`을 단언합니다. 조기 반환이 다른 장치를 보는 경로는 같은 객체를 쓰는 한 없습니다(발견 6) | `ttnn_vggt_fused.py:1299-1331`; `ttnn_vggt.py:1405-1415`; 러너 325-331, 488-496 |
| A.3 환경 변수 | 읽는 변수와 러너의 처리. `TT_FUSED`(빈 값 또는 1만 허용), `VGGT_S_CANON`, `VGGT_WEIGHTS_DIR`, `HF_MODEL`, `VGGT_ENABLE_TRACK`, `VGGT_TT_SCRATCH`, `VGGT_TT_PRELUDE`, `VGGT_NO_PROGRAM_CACHE`, `VGGT_PREWARM_SEQS`(이 커밋은 읽지 않음)는 빈 값이어도 거부. `VGGT_FUSED_*`(트레이스 모드, attn, matmul, softmax, camera, input, gather, interp, ln32, reshape, prelude, OC2_FP32, LOG, LARGE_SOFTMAX_N, MM_BLOCKS, SDPA_CHUNKS)는 접두어로 거부, 설치 뒤 `as_dict()`도 기본과 비교(LOG는 사전에 없지만 접두어 거부로 덮임). `VGGT_TRACE_REGION_MB`, `VGGT_L1_SMALL_KB`는 `gd.REFUSED_ENV`로 거부. `TT_WEIGHTS_REVISION`은 해시 고정, `HF_HUB_OFFLINE=1` 고정, `TT_DEVICE_ID` 0 고정. `VGGT_BLOCK_TRACE`, `VGGT_TT_SCRATCH_COMPARE/ALL_BS`는 레거시 경로(`_install_ttnn_*`)에서만 읽혀 퓨즈드 경로에 닿지 않습니다. `HF_HOME`, `HF_HUB_CACHE`는 기록(가중치 경로도 기록). `env.sh`가 설정하는 값은 위와 같고 PATH에서 conda를 뺍니다 | `fused_tables.py:55-110`; `ttnn_vggt_fused.py:104-152`; `ttnn_vggt.py:345, 771, 786, 1358, 1373, 1383, 1392`; `torch_vggt.py:35-75`; 러너 68-70, 122-136 |
| A.4 쓰기 | `51e97e7`의 파이썬 코드에는 파일 쓰기가 없습니다(`open(`, `save`, `mkdir` 검색 0건). 쓰는 쪽은 tt-metal(작업 디렉터리의 `generated/`, `~/.cache/tt-metal-cache`)과 HF 캐시(오프라인 해시 리비전은 읽기)입니다. 러너는 작업 디렉터리가 `~/tt-vggt`나 내보내기본이면 거부하고(`board_run.sh`는 저장소 루트로 `cd`), 바이트코드를 끄고(`sys.dont_write_bytecode`, `PYTHONDONTWRITEBYTECODE=1`), git은 `--no-optional-locks`로 읽기만 합니다. `VGGT_REF`는 `~/tt-vggt/vggt_ref`(안쪽)이고 거기서 임포트해도 바이트코드를 쓰지 않습니다. F에서 실제로 확인했습니다 | 러너 40, 144-153, 531; `board_run.sh:314-318` |
| A.5 지연 창과 입력 | `test_vggt.py:129`에서 워밍업 호출 1회(창 밖), 130-135에서 `runs`회 `t0; vggt_forward(images, device); (t-t0)*1000`, 138에서 `min`. 러너 `_e2e_call`은 `t0 = perf_counter(); out = vggt_forward(images, device=dev); t1`이고 창 안에 동기화가 없으며(AST 테스트가 고정), 워밍업 1회, `min`입니다. 입력은 `_make_inputs(batch=1, S, 518)`(`manual_seed(0)`, `torch.rand`, [0,1)), 참조는 `load_vggt(eval_mode=True)` fp32 CPU의 `no_grad` 순전파이며 러너는 모두 내보내기본의 함수를 그대로 부릅니다. `multi_pcc`도 내보내기본 것(float32), float64는 `metrics.pcc64`. 차이는 두 가지입니다: 러너는 참조를 설치 앞에서 계산하고(test_vggt는 설치 뒤), `_require_trace`가 `t0` 앞에서 돕니다. 둘 다 창 밖입니다 | `test_vggt.py:109-138, 46-64`; 러너 333-340, 377-407, 444-455 |
| A.6 메모리 수치 | `device_peak_dram_mb`는 이 트리에서 0.0입니다(발견 2). 러너의 수치는 `get_memory_view`의 뱅크당 값입니다(DRAM, L1, L1_SMALL, TRACE를 열기 뒤, 설치 뒤, 재생 뒤, 해제 뒤에 기록, `derived`는 설치 전후 차). 단위가 다르므로 둘을 같은 줄에 놓지 마십시오 | `ttnn/ttnn/device.py:211`; `test_vggt.py:67-84` |

## B. 러너가 부르는 실제 ttnn (`tt-metal` 소스)

| 호출 | 소스 근거 | 판정 |
| --- | --- | --- |
| `open_device(device_id=0, l1_small_size, trace_region_size)` | `ttnn/cpp/ttnn-nanobind/device.cpp:69-80`(`kw_only`, 세 인자 모두 이름 있음). 값은 `l1_small_bytes()`=65536, `trace_region_bytes()`=1610612736(F에서 실제 계산) | 확인 |
| `dev.enable_program_cache()`, `arch()`, `compute_with_storage_grid_size()` | `ttnn/ttnn/_ttnn/multi_device/__init__.pyi:100`. `test_vggt.py:168-171`, `TtVggt.__init__`이 같은 호출을 함 | 확인 |
| `synchronize_device(dev)` | `ttnn/ttnn/device.py:76`(`_ttnn.device.synchronize_device`), 바인딩 `device.cpp:607` | 확인 |
| `copy_host_to_device_tensor(host, dev_t, cq_id=0)` | `ttnn/cpp/ttnn-nanobind/operations/core.cpp:329-345`(`cq_id` 선택 인자). `TtVggt.__call__`(1328)과 동일 호출 | 확인 |
| `execute_trace(dev, tid, cq_id=0, blocking=False)` | `ttnn/ttnn/__init__.py:188-197`(추적 환경 변수가 없으면 nanobind 함수 그대로), `ttnn-nanobind/operations/trace.cpp:57-67`(`blocking`, `cq_id`는 kw_only) | 확인 |
| `close_device(dev)` | `ttnn/ttnn/device.py:48-73`: 먼저 `synchronize_device`(실패해도 계속) 후 닫음 | 확인 |
| `get_memory_view(dev, BufferType.{DRAM,L1,L1_SMALL,TRACE})` | `device.py:211`, `device.cpp:527-540`, `tensor.cpp:82`(`TRACE` 값). 필드 이름은 `memory_reporter.hpp:77-81` | 확인 |
| `to_torch`(tt-vggt의 `_read` 경유) | tt-vggt 자신의 호출(1188-1196) | 확인 |

분해 재생이 쓰는 tt-vggt 내부 속성은 `51e97e7`에 모두 있고 시그니처가 같습니다(F에서 `inspect`로 확인). `fm._traces[S]`(`{"tid","in","outs"}`, 1277행), `host_embed(self, images)`, `host_input(self, tokens)`, `_read(self, outs)`, `_finish(self, got, images, S)`. 순서는 `__call__`과 같습니다(`host_input(host_embed(...))` 먼저). 한 번에 한 S의 트레이스만 실행하고, 입력을 쓴 직후 실행하며 읽기는 그 직후이므로 "쓰기 직전 입력, 읽기 직후 출력" 규칙을 지킵니다(트레이스가 여럿 살아 있어도 다른 트레이스는 실행하지 않음). 다만 이 줄이 올바른 트레이스를 고르는지는 테스트가 못 잡습니다(발견 5, M46).

## C. 안전 경로

- 거부는 모두 `import ttnn`과 내보내기본 임포트 앞입니다(`main` 521-534행, `verify_sources`의 git 검사들). 내보내기본 임포트는 `verify_export`(파일 집합과 블롭 SHA-1)가 통과한 뒤입니다. 테스트가 `ttnn` 임포트 시도와 내보내기본 임포트 여부를 거부 케이스마다 단언합니다.
- 내보내기본 검증: `git ls-tree -r -z 51e97e7`의 파일 집합과 비교(누락, 여분), 모드가 100644/100755가 아니거나 블롭이 아니면 거부, 심볼릭 링크 거부, 모든 파일의 `sha1("blob N\0"+data)` 비교. `~/tt-vggt`가 다른 커밋이거나 객체가 없어도 `rev-parse 51e97e7^{commit}`이 객체 저장소에서 풀리거나(같은 결과) rc≠0으로 `Refusal`(rc 2)입니다. 모호한 짧은 해시도 같은 경로입니다. 핀 커밋 전체 해시 비교가 있습니다.
- 락과 소유 확인: `gd.check_guarded()`(부모 pid와 락 줄, STALLED/ORPHANED 표시 확인). 테스트: 락 환경 변수 없음, 락이 남의 것.
- SIGINT: 열기 동안 붙잡았다가 `dev`가 묶인 뒤 `KeyboardInterrupt`(테스트 `open`), 설치 동안 전체를 붙잡고 끝난 뒤 전달(`install`: 캡처 4개 모두 완료, 정리에서 4개 해제), 타이밍 호출과 분해 재생 중에는 일반 KeyboardInterrupt로 정리(`timed`, `decomp`), 해제 중에는 이미 SIG_IGN이라 무시(`release`: rc 0). 정지 순서가 설치 중에 오면 일어나는 일은 발견 7에 적었습니다.
- 정리 순서: SIG_IGN, `release_device_state()`, 메모리 보기, `gc.collect()`, `close_device`. `_assert_cleanup`이 순서, 닫힘 1회, 닫을 때 살아 있는 트레이스 없음을 고정합니다(변형 M12, M18, M47로 확인). 해제 오류는 `cleanup_errors`와 rc 3입니다(M09로 확인).
- 종료 코드와 점진 JSON: 각 단계와 케이스 뒤 `write_json`(원자적), 정리 뒤 마지막 기록. 코드는 설계의 표와 같습니다. 미변경 검사는 `all_ok`와 rc에 반영됩니다(M32로 확인).
- 막힘 기준 점검: 캡처가 열린 채 남는 경로는 러너 쪽에는 없습니다(캡처는 tt-vggt 안에만 있고 설치 동안 SIGINT를 붙잡습니다). tt-vggt 자신의 `_capture`가 begin과 end 사이 예외에서 캡처를 열어 두는 한계(설계 F9)는 러너가 고칠 수 없고, 설치가 예외로 끝나면 정리가 `release_trace`와 `close_device`를 합니다(테스트 `install_raises`). 장치가 열린 채 남는 파이썬 경로는 없습니다(`finally`가 모든 경로를 덮음).

## D. 검사와 지표

- `pcc_min`/`pcc_per_key` = 내보내기본의 `multi_pcc`(float32). `test_vggt.py:46-64`와 같은 함수이고 `_PCC_KEYS`도 내보내기본 것입니다. `pcc64_per_key`/`pcc64_min` = `metrics.pcc64`(float64), 같은 텐서 쌍. `test_vggt_status`는 `pcc_min >= 0.99`로 기록만 하고 검사가 아닙니다(테스트 `low_pcc`). 판정 검사는 `repeat_identical`(워밍업 출력과 각 타이밍 출력의 비트 비교), 설치 검사 둘, 미변경입니다.
- 참조 출력은 S별로 계산해 `ctx.ref_out[S]`에 두고 같은 `ctx.images[S]`를 기기 입력으로 씁니다(M07로 확인: 잘못된 S의 참조는 잡힘). 자기 자신과 비교하는 경로는 없습니다.
- 약점: 발견 1(키 완전성), 발견 4와 5(실패 분기와 마지막 출력 선택의 테스트 부재).

## E. 테스트와 변형

57 passed(5.4초, 기준), `HOME`을 빈 디렉터리로 바꾼 실행도 57 passed. 테스트는 `~/tt-vggt`나 내보내기본에 의존하지 않습니다(모든 것을 임시 디렉터리의 가짜 git 저장소와 가짜 내보내기본으로 만들고 `rv.TTVGGT`를 바꿉니다). 이 환경은 변형 실행 방식과 같은 인터프리터(`tt-metal` 가상환경)를 썼습니다.

| 변형 | 내용 | 결과 |
| --- | --- | --- |
| M01 | 블롭 해시 검사에서 `test_vggt.py` 하나만 건너뜀 | 통과(참고: 변조 테스트는 `ttnn_vggt.py` 하나만) |
| M02 | 저장소 아래 내보내기본 허용 | 잡힘 |
| M03 | `VGGT_REF` 청결 검사 제거 | 잡힘 |
| M04 | 설치를 `--prewarm` 대신 (1,)로 | 잡힘 |
| M05 | 워밍업 호출을 타이밍에 포함 | 잡힘 |
| M06 | best-of에서 min 대신 max | 잡힘 |
| M07 | 다른 S의 이미지로 참조 계산 | 잡힘 |
| M08a/b | float64 / float32 PCC를 마지막 타이밍 출력 대신 워밍업 출력으로 | 통과(발견 5) |
| M09 | 해제 오류를 삼키고 rc 0 | 잡힘 |
| M10 | 상태 해시를 자기 자신과 비교 | 잡힘 |
| M11 | `--S 2 --prewarm 1` 허용 | 잡힘 |
| M12 | 메모리 보기를 닫은 뒤에 | 잡힘 |
| M13 | 분해 재생의 `_require_trace` 제거 | 잡힘 |
| M14 | 래퍼 동일성 검사 제거 | 통과(참고) |
| M15a | `repeat_identical`을 `any`로 | 통과(발견 4) |
| M15b | `_same`이 항상 True | 통과(발견 4) |
| M16 | `identical_to_timed` 상수 True | 통과(발견 4) |
| M17 | 설치를 SIGINT 붙잡기 없이 | 잡힘 |
| M18 | SIG_IGN 설정 제거 | 잡힘 |
| M20 | 노브 검사 항상 통과 | 통과(발견 4) |
| M22 | 실패 케이스가 rc 1이 되지 않게 | 통과(발견 4) |
| M23 | `print_result`에 pcc와 latency를 바꿔 전달 | 통과(발견 5) |
| M25 | 작업 디렉터리가 내보내기본 안이어도 허용 | 통과(발견 3) |
| M26 | 빈 값의 고정 변수 허용 | 통과(발견 3) |
| M30 | 내보내기본 모듈 위치 검사 제거 | 통과(발견 3) |
| M31 | 심볼릭 링크 검사 제거 | 잡힘 |
| M32 | 미변경 실패가 rc에 반영되지 않게 | 잡힘 |
| M33 | `after_replays` 메모리 보기 제거 | 잡힘 |
| M34 | 트레이스 검사를 부분집합으로 완화 | 잡힘 |
| M35 | (`_read` 호출 위치, 코드가 같아져 동등 변형) | 제외 |
| M36 | 분해 재생의 `execute_trace`를 `blocking=True` | 잡힘 |
| M37 | (`copy`의 `cq_id` 생략, 기본값이 같아 동등 변형) | 제외 |
| M38 | 설치 S를 `--prewarm` 대신 `--S`로 | 잡힘 |
| M39 | 가중치 경로가 파일인지 검사 제거 | 통과(참고: `resolve_weights_path`가 예외를 내는 경우는 따로 테스트됨) |
| M40 | 핀 커밋 비교 제거 | 잡힘 |
| M41 | `_e2e_call`의 `_require_trace` 제거 | 잡힘 |
| M42 | 설치 검사가 실패해도 호출 | 잡힘 |
| M46 | 분해 재생이 다른 S의 트레이스를 사용 | 통과(발견 5) |
| M47 | `close_device`를 `release` 앞에 | 잡힘 |
| M50 | `_deferred`가 SIGINT 처리기를 복원하지 않음 | 잡힘 |
| M52 | 붙잡은 SIGINT를 전달하지 않음 | 잡힘 |
| M58 | 오류 뒤에도 남은 S를 계속 실행 | 통과(참고: `_require_trace`가 막아 위험하지는 않음) |
| M59 | 분해 재생에 다른 입력 | 잡힘 |
| M60 | 작업 디렉터리 `~/tt-vggt` 검사 제거 | 잡힘 |

합계: 45개 중 동등 2개 제외 43개. 27개 잡힘, 16개 통과(M01, M08a/b, M14, M15a/b, M16, M20, M22, M23, M25, M26, M30, M39, M46, M58). 공허한 단언은 보지 못했습니다. `test_window_and_decomposition_order`와 AST 계약 테스트가 창 순서를 고정하고, `test_no_real_ttnn_in_this_process`만 다른 테스트의 부작용을 가정하는 약한 단언입니다.

## F. 호스트 확인 (코디네이터의 내보내기본)

러너 모듈을 파일 경로로 불러 `verify_sources`를 직접 호출했습니다(`main`과 락 검사는 거치지 않음). `ttnn` 임포트 차단 훅, `env.sh`를 source한 깨끗한 환경, 바이트코드 끔.

- 환경 거부: `refuse_reason(os.environ)`이 None(그 환경에서).
- 내보내기본: 25개 파일 모두 `git ls-tree -r 51e97e7`와 일치, 핀 커밋 해석 일치.
- 가중치: 오프라인으로 해석됨(리비전 `860abec7…`, 5,026,367,224 B).
- `VGGT_REF`: 청결, HEAD `a288dd0f…`. 임포트한 5개 모듈(`test_vggt`, `torch_vggt`, `ttnn_vggt`, `ttnn_vggt_fused`, `fused_tables`)은 모두 내보내기본에서, `vggt.models.vggt`, `vggt.heads.head_act`는 `VGGT_REF`에서 불러와졌습니다. `sys.modules`에 `ttnn` 없음.
- `FusedConfig({})`와 `FusedConfig()`의 `as_dict()`가 같고(기본: `multi`, `matmul`, `legacy`, `device`, `rowmajor`, `matmul`, `exact`, `kernel`, `bf16`, `rm`, `mm_blocks` [8,4,4,2,2], `sdpa_chunks` [128,256]), `trace_region_bytes()`=1610612736, `l1_small_bytes()`=65536, `fused_model()`=None.
- `untouched_check`: 시작과 끝의 `git status --porcelain` 해시가 같고 변경 항목 없음 → True. 러너 자신의 git 호출이 `~/tt-vggt`와 `vggt_ref`를 바꾸지 않음을 보였습니다.

## G. 계획한 실행

- 1번 `--host-check`(한도 300초)가 맞는 첫 실행입니다. 워치독이 락과 `tt-smi` 확인을 하고 러너는 장치를 열지 않습니다. 같은 이름의 로그는 `board_run.sh`가 거부하므로 실행마다 다른 이름을 쓰십시오.
- 세 호출(`--S 1 --prewarm 1`, `--S 2 --prewarm 1,2`, `--S 1,2 --prewarm 1,2,3,4`)은 서로 독립 프로세스이고 순서는 이 순서가 좋습니다(작은 설치부터). 한도는 앞의 둘 900초, 마지막 1200초를 권합니다. 호스트 쪽은 가중치 로드와 CPU 참조(S=2 포함)가 앞서고 설치가 1~2분이며 측정 자체는 수 초라서 합계 5~8분으로 봅니다. 마지막 한도 1200초는 4배 안팎의 여유입니다(발견 7).
- Ω 실행이 앞뒤에 오는 "같은 세션" 조건은 러너가 JSON의 `start`/`end`, `loadavg`, `timing_valid`를 남겨서 판단할 수 있습니다. 세 호출 사이에 다른 락 보유자가 없어야 합니다.
- 실행 전에 러너와 테스트를 커밋하는 것을 권합니다(발견 11).

## 보드에서만 확인되는 것

- 실제 `execute_trace` 비차단 호출과 `_read`의 타이밍 의미, 그리고 `mark_corruptible`이 켜진 상태에서의 트레이스 여럿 동거(tt-vggt 자체가 이미 검증했다고 적은 부분이지만 이 러너 경로로는 처음).
- 설치가 중간에 예외로 끝났을 때 열린 캡처가 있는 상태에서의 `release_trace`와 `close_device`(tt-vggt의 한계, 설계 F9).
- KeyboardInterrupt가 비차단 `execute_trace` 직후에 왔을 때 실행 중 트레이스의 해제(발견 8).
- `get_memory_view`의 TRACE 값이 이 설정에서 의미 있는 뱅크당 바이트인지(앞선 P-2 결과가 이미 기록함).
- 설치 시간과 호스트 부하(발견 7, 9, 10).
- 실제 텐서 파이프라인의 PCC와 지연 수치 자체.

## 결론

막힘 0건, 고칠 것 5건, 참고 9건. 이 러너로 보드를 열어도 됩니다. 발견 1과 2는 코드 수정이 작아서 실행 전에 하시기를 권합니다(둘 다 보드를 열지 않는 결과 표기 문제입니다). 3, 4, 5는 테스트 보강이고 첫 실행을 막지 않습니다.

## 수정분 재검토

검토일: 2026-12-08. 비교 대상: 첫 검토 때 스크래치에 복사해 둔 러너(627줄)와 현재 러너(660줄)의 `diff` 전체. 테스트는 새 파일(1292줄, 70개)을 읽고 돌렸습니다. 보드와 실제 `ttnn`은 건드리지 않았고, 변형은 스크래치 복사본에서만 돌렸습니다.

### 결과

- 막힘 0, 고칠 것 0, 참고 2. 이 러너로 보드를 열어도 됩니다(첫 실행 `--host-check`).
- diff의 변경은 보고된 것이 전부입니다. 주 측정 창(`_e2e_call`), 워밍업 호출, `S in _traces` 검사, 환경 거부, 설치 중 SIGINT 붙잡기, `open_device` 부분은 한 줄도 바뀌지 않았습니다.
- 테스트 70 passed(7.0초, 한 프로세스).

### 1. 고칠 것 5건

| # | 판정 | 위치 | 확인 |
| --- | --- | --- | --- |
| 1 PCC 키 완전성 | 해결 | `ttvggt_runner.py:411-426`, 473-475 | 두 PCC를 `keys`에 대해 계산하고 `scored["pcc"] == scored["pcc64"] == sorted(keys)`를 검사로 넣었습니다(rc 1). 참조에 키가 없으면 `Refusal`로 멈춥니다 |
| 2 `peak_dram` | 해결 | 530-535 | 0.0은 `null`, `peak_dram_available: false`, 원값 `_raw` 기록. `print_result` 로그 줄은 tt-vggt 형식 그대로 0.00이 나오고 위 `prog.log`가 사유를 적습니다 |
| 3 안전 거부 테스트 | 해결 | 테스트 `cwd_in_export`, `empty_pin`, `module_elsewhere` | M25, M26, M30이 잡힙니다 |
| 4 실패 분기 테스트 | 해결 | `test_repeat_mismatch...`, `test_knobs_check_can_fail` | M15a/b, M16, M20, M22가 잡힙니다 |
| 5 트레이스 선택, PCC 입력, `print_result` | 해결 | `test_last_timed_output_is_scored`, tid와 S를 로그에 남기는 `exec`/`copy` | M46, M08a/b, M23이 잡힙니다 |

참고 9건 중 적용된 것: 8번(정리 앞 동기화), 9번(`loadavg_at_device_phase_start`, `timing_valid_sample`), 11번(`runner {path, sha256}`). 잘못 적용된 것은 없습니다. 나머지(6, 7, 10, 12, 13, 14)는 적용하지 않았고 그대로 유효합니다. 7번(설치 중 SIGTERM)은 설치 중에 정지 순서가 오면 여전히 정리 없이 죽습니다.

### 2. 장치 쪽 변경

- (a) `_same`(333행)의 `(k in a) == (k in b) and (k not in a or equal)`: 한쪽에만 있는 키는 불일치이고 양쪽에 모두 없는 키만 같다고 봅니다. 타이밍 출력에서 양쪽이 같은 키를 빠뜨리면 `repeat_identical`은 True이지만 `per_key`가 그 키를 갖지 못해 `pcc_keys_complete`가 반드시 실패합니다(`test_output_missing_key_fails_pcc_keys_complete`가 rc 1과 사유를 고정). 가려지는 경우는 워밍업 출력에만 키가 없고 마지막 출력에는 있는 경우뿐인데, tt-vggt는 결정적이라 도달하지 못합니다(참고 1).
- (b) 정리의 `synchronize_device`(606-609): `ctx.dev is not None` 안이라 장치를 열지 못한 경로에서는 실행되지 않습니다. 정상 경로와 "비차단 `execute_trace`와 읽기 사이의 인터럽트" 경로에서는 실행 중 트레이스가 끝난 뒤 `release_trace`가 돌아 이전의 "실행 중 해제" 위험이 사라집니다. 설치 중 캡처가 열린 채 남은 경우: `fd_mesh_command_queue.cpp:824-841`의 `finish_nolock`이 `enqueue_record_event_to_host_nolock`을 부르고, 그 안의 이벤트 헬퍼가 `:1042`에서 `TT_FATAL(!trace_id_.has_value(), "Event Synchronization is not supported during trace capture.")`로 던집니다. 소스상 파이썬 예외(`Exception`)가 되어 `except Exception`이 잡아 `cleanup_errors`에 적고 `release_device_state()`와 `close_device`는 그대로 실행됩니다(`test_cleanup_sync_error_still_releases_and_closes`, 변형 N2가 잡힘). 부작용: 그 경로에서 `cleanup_errors`가 남아 rc 0이 3이 됩니다. 이미 설치 실패(rc 3)이므로 무해합니다. 장치가 멈춰 동기화가 무한 대기하면 SIGINT는 이미 무시 상태라 워치독의 SIGINT는 효과가 없고 60초 뒤 SIGTERM으로 죽습니다. 이전에도 `release_trace`나 `close_device`의 첫 동기화(`ttnn/ttnn/device.py:65-71`)에서 같은 곳에 걸렸을 것이므로 결말이 같고, 정상 경로에서는 더 안전합니다. 수용 가능합니다.
- (c) 참조 키 누락의 `Refusal`(473-475)은 `ctx.imported = True`와 `import ttnn`(앞) 전이라 `main`의 일반 예외 처리에서 rc 2, 장치는 열리지 않고 정리도 돌지 않습니다(`test_reference_missing_key_stops_before_the_device`가 `t.opened == []`, 정리 이벤트 없음, JSON의 `error`를 단언. 변형 N4가 잡힘).
- (d) 위 diff 밖의 측정 경로는 동일합니다.

### 3. 변형

첫 검토의 통과 변형 16개를 새 파일에 다시 만들어 모두 잡았습니다: M01, M08a, M08b, M14, M15a, M15b, M16, M20, M22, M23, M25, M26, M30, M39, M46, M58 전부 잡힘.

새 변형(델타 대상):

| 변형 | 내용 | 결과 |
| --- | --- | --- |
| N1 | 정리의 동기화를 제거(해제 앞에 없음) | 잡힘 |
| N2 | 동기화 예외가 해제를 중단(`except`를 다른 예외로) | 잡힘 |
| N3 | `pcc_keys_complete`가 자기 자신과 비교 | 잡힘 |
| N3b | `pcc_keys_complete`가 float64 집합을 보지 않음 | 통과(참고 2) |
| N4 | 참조 키 정지를 끔 | 잡힘 |
| N5 | `_same`이 한쪽에만 있는 키를 같다고 봄 | 통과(참고 1) |
| N6 | `pcc_keys_complete`를 검사 목록에서 뺌 | 잡힘 |
| N7 | `peak_dram_mb_test_vggt`가 0.0을 null로 바꾸지 않음 | 잡힘 |

### 4. 공허함

`_assert_cleanup`은 정확히 세 이벤트의 목록(`cleanup_sync`, `release_device_state`, `close`)과 같은지 비교하므로 빈 로그는 실패합니다. `_assert_traces`는 `len(t.begun) == n`을 먼저 단언합니다. 부정형 단언(`not [...]`)을 쓰는 새 테스트(`knobs`, `reference_missing_key`)는 rc, 설치 검사 목록, `t.opened == []`, 트레이스 수 같은 긍정형 단언과 함께라서 빈 로그로는 통과하지 못합니다.

### 참고

1. `ttvggt_runner.py:333`: 워밍업 출력에만 키가 없고 마지막 출력에는 있으면 `repeat_identical`이 이를 불일치로 잡지만, 변형 N5(그 구분을 없앰)는 테스트가 잡지 못합니다. tt-vggt는 결정적이라 도달하지 못합니다.
2. `ttvggt_runner.py:415`: `pcc_keys_complete`의 float64 집합 항(N3b)은 float32 집합과 항상 같게 계산되는 구조라 독립된 테스트가 없습니다. 영향 없음.

redact 검사 출력은 아래 실행으로 확인합니다.
