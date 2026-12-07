# P-4 Ω 종단 드라이버 도구 검증 (PART A)

검증일: 2026-12-08. 대상: HEAD `a1f8527` 위의 작업 트리. `port/device/e2e_driver.py`(867줄), `models/demos/vggt_omega/tt/ttnn_vggt_omega.py`(변경분 +19/-9), `models/tests/test_e2e_driver_host.py`(58개), `models/tests/test_omega_subgraph_trace.py`(+5개), `models/tests/test_omega_graph_numeric.py`(1줄). `port/device/ttvggt_runner.py`와 그 테스트는 다른 검토자의 몫이라 읽지 않았습니다. 보드는 열지 않았고 실제 `ttnn`은 한 번도 불러오지 않았습니다. 저장소 파일은 바꾸지 않았습니다(변형본은 스크래치 복사본에서만 돌렸습니다). pytest는 항상 한 프로세스씩 돌렸습니다.

## 결과 요약

- 막힘은 없습니다. 캡처가 열린 채 남는 경로, 트레이스가 살아 있는 동안 그래프 코드가 도는 경로, 장치가 열린 채 남는 경로, 낡은 트레이스 출력으로 판정하는 경로, 틀린 실제 ttnn 호출을 찾지 못했습니다.
- 고칠 것 1건, 참고 9건입니다.
  - 고칠 것: `mem.derived`의 값(`trace_bytes`, `trace_fits` 등)이 테스트로 고정되어 있지 않습니다. 코드는 제가 손으로 만든 보고서로 확인했고 맞습니다. 이 값들은 예측 19, 17, 18의 판정 근거입니다.
- 테스트: 전체 474개 중 471 passed, 3 failed. 실패 3개는 `test_board_run_host.py`의 HUP 시험이고 부하(load 12)에서만 나며 단독 재실행에서 통과했습니다(이 작업과 무관, 파일은 HEAD와 같음). stage-1 구현 실행 33 passed, skip 0. 내 변형 40개 중 33개를 잡았고 7개가 통과했습니다(5개는 동치 또는 도달 불가, 2개는 위 고칠 것과 참고).
- 판단: 이 작업 트리로 run 2(`--kind synthetic --S 1`)를 위해 보드를 열어도 됩니다. 단 `port/LOG.md` 22:05 항목에 따르면 보드 측정은 장면 C에 대한 사용자의 답 뒤에 시작합니다(그 결정은 이 검토 밖입니다).

## 검증 범위와 방법

- 클래스 델타(`git diff` 전체)와 `_eager_warm`, `_capture`, `_abandon_capture`, `_release_trace`, `warm`, `__call__`, `release`, `_call_sigint_deferred`를 줄 단위로 읽었습니다.
- 드라이버 867줄 전체를 읽고 `golden_driver.py`(`compare`, `_check`, `_finish_checks`, `_same`, `_Shadow`, `write_json`, `memory_view`)와 `trace_driver.py`(`load_impl`, `TraceStageClock`, `_eager_run`)에 대조했습니다.
- 설계(`P4_DESIGN.md` 1-3, 5-8, 11절)와 `port/CONTEX.md` 10절, tt-vggt `51e97e7`의 `test_vggt.py`(129, 133-135)와 `ttnn_vggt_fused.py`의 `__call__`을 읽었습니다.
- tt-metal(고정 트리 `8b98410e730`) 소스로 A절의 질문을 확인했습니다. 쓴 파일: `ttnn/api/ttnn/device_operation.hpp`, `ttnn/api/ttnn/tensor/{tensor,storage}.hpp`, `tt_metal/distributed/{mesh_workload,mesh_device,mesh_trace,fd_mesh_command_queue}.cpp`, `ttnn/cpp/ttnn/operations/data_movement/reshape_view/device/reshape_tiled_program_factory.cpp`, `ttnn/cpp/ttnn/operations/sliding_window/{sliding_window.cpp,halo/device/untilize_with_halo_program_factory.cpp}`, `ttnn/cpp/ttnn/operations/conv/conv2d/conv2d.cpp`, `ttnn/ttnn/operations/core.py`, `tech_reports/AdvancedPerformanceOptimizationsForModels/TraceCorrestness.md`.
- 고정 해시 재도출: `git archive a1f8527 models`를 스크래치 트리에 풀고(수정 전 클래스) 작업 트리의 `test_omega_subgraph_trace.py`를 올려 고정 시험 9개를 돌렸습니다(8개 런치 해시 + `trace_ops`). 모두 통과합니다. 클래스 델타에는 ttnn 호출 변경이 없어(순수 파이썬 3줄과 `release()`) 이 결과는 당연하지만, 상수가 수정 전 클래스에서 나온 값이라는 점은 직접 확인했습니다.
- 호스트 단독 실행: 잠금 없이 드라이버를 시작하면 rc 2로 거부, `--runs 0`은 argparse 거부, `golden_io`는 `synthetic`, `real`, `real_tabletop`(S 1, 2)만 내놓고 `real_indoor`는 없습니다.
- `mem.derived`의 산술은 손으로 만든 보고서(`_derive_mem` 직접 호출)로 확인했습니다.
- 변형 40개: 스크래치 트리의 복사본에 문자열 치환을 하나씩 적용하고 `test_e2e_driver_host.py`와 `test_omega_subgraph_trace.py`(100개)만 `-x`로 돌렸습니다. 변형 없는 스크래치 트리의 기준선은 100 passed(115.6초)입니다.

## 발견 사항

| # | 등급 | 위치 | 무엇 | 왜 | 고칠 방법 |
| --- | --- | --- | --- | --- | --- |
| 1 | 고칠 것 | `e2e_driver.py:611-634`(`_derive_mem`), `test_e2e_driver_host.py:699` | 테스트는 `mem.derived`의 키 집합만 봅니다. `trace_bytes`가 TRACE 대신 DRAM 차이를 내거나(변형 M24) `trace_fits`가 뒤집혀도(M30) 100개 모두 통과합니다. 스탠드인의 메모리 뷰는 정적이라 값이 늘 0입니다 | 이 값들은 예측 17-19(트레이스 바이트, 입출력 DRAM, 트레이스 네 개 상태)를 채우는 결과 문서의 근거입니다. 현재 코드는 맞습니다(손으로 만든 보고서: `trace_bytes` 2 MiB, 3 MiB, `trace_total` 10 MiB, `eager_residue` 14 MiB, 헤드룸 계산 모두 기대와 일치) | `_derive_mem`에 직접 만든 `report`(캡처마다 TRACE/DRAM이 늘어나는 단계 목록)를 주고 기대값을 단언하는 단위 시험 한 개 |
| 2 | 참고 | `e2e_driver.py:410-419` | `--runs`가 1인 시험에서는 즉시 실행의 `eager_ms = min(eager)`가 `max`로 바뀌어도 통과합니다(M33). 트레이스 쪽 `e2e_ms`의 최선값은 `test_windows_pinned`(runs 2)가 잡습니다(M17) | 즉시 실행 시간은 예측 10(111/221/347/490 ms)의 기준이라 최선값 의미가 바뀌면 조용히 틀립니다. 코드는 맞습니다 | 즉시 실행도 `--runs 2` 한 번을 시험에 더하십시오 |
| 3 | 참고 | `e2e_driver.py:808-815` | `close_device`가 살아 있는 트레이스를 둔 채 불릴 수 있습니다(새 `release()`가 한 트레이스의 `release_trace`에서 실패했을 때). tt-metal은 이를 거부하지 않습니다(A5). 호스트 스탠드인 시험으로 순서와 `cleanup_errors`, rc 3은 고정되어 있습니다 | 구현자가 적은 위험 그대로입니다. 이 경우 JSON에 `cleanup_errors`가 남고 rc 3입니다 | 없음. 보드에서 `close_device`가 이 경우 멈추면 그 실행은 멈춤으로 처리 |
| 4 | 참고 | `e2e_driver.py:808-815` | SIGINT가 `execute_trace(blocking=False)` 뒤 읽기 전에 오면 정리의 `release_trace`가 도는 중인 재생과 겹칠 수 있습니다. `release_trace`는 버퍼 장부만 지우고 동기화하지 않습니다(`mesh_device.cpp:1374-1385`). tt-vggt의 SIGINT 경로도 같습니다 | 드문 순서이고 장치를 닫으면 끝납니다. 멈춘 장치에서 `synchronize_device`를 먼저 부르면 정리가 멈추므로 넣지 않는 것이 맞습니다 | 그대로 두십시오 |
| 5 | 참고 | `e2e_driver.py:694-699, 803-807` | 호스트 단계(골든, 모델, 토큰) 예외는 `rc`가 아직 2라서 rc 2로 끝납니다(JSON에는 `error`가 남음). 문서의 "2 = 장치 열기 전 거부"와 약간 어긋나지만 장치는 열리지 않았습니다 | 해석만 헷갈립니다 | 문서에 한 줄, 또는 그 예외에 rc 3 |
| 6 | 참고 | `e2e_driver.py:563-583, 578-580` | 진행 중인 케이스는 끝날 때에만 JSON에 씁니다. 케이스 안에서 멈춰 SIGTERM으로 끝나면 디스크에는 직전 케이스까지만 있고 그 케이스의 `e2e` 줄은 stdout 로그(`[p4e +...]`)에만 있습니다 | P-2 항목 3 검증의 8번과 같은 성격입니다. 웜 단계는 `WarmProbe`가 단계마다 씁니다 | 필요하면 `--runs` 루프 안에서 쓰기 |
| 7 | 참고 | `e2e_driver.py:118-139` | 편차 (2): `--kind all --S 3,4`는 `real_tabletop`(S 1, 2만)이 남는 S가 없어서 거부됩니다. 계획된 run 4, 6은 `--S 1,2,3,4`라 영향이 없습니다 | 메시지가 분명합니다 | 그대로 |
| 8 | 참고 | `ttnn_vggt_omega.py:1144-1200`(`_capture`) | `_capture(S)`는 S가 `_warmed`에 없어도 다른 트레이스가 살아 있으면 가드 없이 캡처합니다(설계가 일부러 둠). 클래스 호출처는 `warm()`(모든 S를 먼저 워밍)과 `__call__`(수정됨)뿐이고 드라이버는 `warm`만 부릅니다. `release()`는 `_warmed`를 비우지 않지만 `_per_s`와 가중치를 지우므로 그 뒤 호출은 어차피 AttributeError입니다 | 도달 경로 없음 | 없음 |
| 9 | 참고 | `mesh_trace.cpp:62-82` | 트레이스 영역 초과로 `end_trace_capture`가 실패하면 실패한 트레이스의 크기가 `trace_buffers_size_`에 더해진 채 남습니다(`MeshTraceBuffer` 소멸자는 `mesh_buffer`가 할당된 경우만 되돌림). 앞선 트레이스는 영향이 없고 드라이버는 거기서 멈춥니다 | 예측 총량 약 11 MiB/뱅크 대 192 MiB/뱅크라 일어날 가능성은 낮습니다 | 없음 |
| 10 | 참고 | `models/tests/test_board_run_host.py` | 전체 실행에서 HUP 시험 3개가 실패했습니다(`test_hup_is_a_stop_request_lock_released_after_the_program`, `test_hup_with_a_program_ignoring_int_and_term_keeps_a_stalled_lock`, `test_no_home_path_step_on_stalled_orphaned_or_busy_exits`). 부하 12에서였고 같은 시험을 단독으로 돌리면 3 passed(16초)입니다. 파일과 `board_run.sh`는 HEAD와 같습니다 | 타이밍 의존입니다. 다른 검토자의 pytest와 겹친 부하가 원인으로 보이고 이 작업과 무관합니다 | 부하가 없을 때 다시 돌려 확인 |

## A. 소스로만 확인할 수 있는 것 (tt-metal `8b98410e730`)

| 항목 | 소스 근거 | 판정 |
| --- | --- | --- |
| 1a. 프로그램 캐시 키에 버퍼 주소가 들어가는가 | 기본 해시 = `hash_objects(type, operation_attributes, tensor_args)`(`ttnn/api/ttnn/device_operation.hpp:60-71`, 캐시 조회 405-420). `Tensor::attribute_values`는 저장소와 `tensor_spec`(`tensor.hpp:253`)이고 `DeviceStorage::attribute_values`는 비어 있음(`storage.hpp:191-192`). 즉 키는 연산 인자와 텐서 사양이고 주소가 아님. 다른 입력 텐서로 `_eager_warm(S)`가 채운 항목을 지속 입력이 맞힘 | 확인(기본 해시를 쓰는 연산에 대해). 사용자 지정 해시를 가진 연산(예: reshape_view `reshape_device_operation.cpp:48-62`)도 논리 shape, 메모리 설정, 텐서 인자만 해시함. 모든 연산의 해시를 읽지는 않았으므로 "기본 외 연산 전부"는 그럴듯하나 미확인 |
| 1b. 캡처 중 프로그램 캐시 미스 | 미스는 기본이 허용(`device_operation.hpp:417`은 `cache_misses_allowed`가 꺼졌을 때만 던짐). 미스면 워크로드를 만들고 첫 실행에서 `load_binaries`가 `TT_FATAL("Cannot load new binaries during trace capture...")`(`mesh_workload.cpp:153-159`). 팩토리 안의 호스트 쓰기도 `TT_FATAL`(`fd_mesh_command_queue.cpp:710, 749, 898`). 조용한 실패가 아니라 예외 | 확인. `_capture`의 포기 경로가 처리 |
| 1c. 캡처 중에 새로 할당되는 것(조회표, 준비된 가중치) | reshape 매핑 텐서는 팩토리에서 만들어 `.to_device`하고 캐시된 프로그램이 소유(`reshape_tiled_program_factory.cpp:444-446, 459-465`, 주석: 히트는 해시된 입력에만 의존하는 캐시된 매핑을 씀). halo 설정 텐서도 팩토리(미스)에서 올림(`sliding_window.cpp:1257-1274`, `untilize_with_halo_program_factory.cpp:436-448`). conv2d는 준비된 장치 가중치를 그대로 씀(`conv2d.cpp:210-227`; 무효면 되가져와 재업로드 = 캡처 중 `TT_FATAL`). `_conv`는 첫 호출에서 준비된 가중치를 저장하고(`ttnn_vggt_omega.py:786-809`) 밀집 헤드는 항상 키 S=1(919-934)이라 어느 S의 첫 즉시 실행이든 준비를 끝냄. `_consts(S)`는 `_prepare`가 이미 만듦(527-534) | 확인(소스 구조). 같은 키가 맞는지는 TC.md:48의 L1 자동 조정 주의가 남아 있어 그럴듯하나 미확인(L1은 실행 사이에 비어 있고 연산 순서가 같음) |
| 1d. 캡처되는 헤드 안의 호스트 입출력 | 그래프 코드(280-1090행)에서 `to_torch`/`to_device`/`copy_host`는 없음. `from_torch`는 283, 288행(가중치 호스트 변환, 장치 인자 없음). `synchronize_device`는 300행(`_stage`, 로그 수준 1과 캡처 중에는 동작 안 함). `ttnn.to_torch`는 `from_device`+호스트 변환(`core.py:438-441`). 캡처 중 읽기/쓰기/이벤트는 `TT_FATAL`(`fd_mesh_command_queue.cpp:710, 797, 945, 1042`) | 확인 |
| 2. 공존 트레이스와 주소 | 재생은 캡처 때 주소를 그대로 씀. 캡처가 끝나면 할당기는 그 임시값을 잊음(TC.md:37-40, 53-55). 따라서 뒤에 캡처한 트레이스의 입력/출력이 앞 트레이스의 임시 주소와 겹칠 수 있음. 반대(뒤 트레이스가 앞 트레이스의 입력/출력을 덮음)는 그 버퍼가 캡처 당시 살아 있어서 불가능. `mark_corruptible`은 검사기만 조용하게 함(TC.md:116, 126). 클래스 패턴(입력 쓰기 직후 `execute_trace`, 출력 읽기 직후)은 충분함. 드라이버는 이를 어기지 않음(B절) | 확인(할당 모델). 실제 겹침 여부는 보드에서만 |
| 3. `execute_trace(blocking=False)` 뒤 차단 읽기 | 같은 CQ 0. 트레이스 실행은 `expected_num_workers_completed_`를 갱신하고 완료를 기다리지 않음(`fd_mesh_command_queue.cpp:1353-1394`). 뒤따르는 `to_torch`는 `from_device(blocking=True)`(`core.py:438-439`, `ttnn-nanobind/operations/core.cpp:165-168`)로 같은 CQ에 읽기를 넣고 그 읽기는 워커 완료 카운트를 기다림(읽기 경로 940-975). 창에 장치 시간이 들어가고 데이터는 완료 뒤 값 | 확인 |
| 4. 트레이스 영역 | `trace_region_size`는 전체 예산, `trace_buffers_size_`가 패딩된 크기를 누적하고 초과면 `end_mesh_trace`에서 `TT_FATAL`(`mesh_trace.cpp:55-82`). 1536 MiB = 뱅크당 192 MiB. 초과 시 그 트레이스는 `record_end` 뒤 등록되어 있고(`mesh_device.cpp:1429-1431`) `_abandon_capture`가 `release_trace`로 지움. 앞 트레이스는 살아 있고 유효하나 실패한 트레이스의 크기가 장부에 남음(발견 9) | 확인 |
| 5. 트레이스가 살아 있는 채 `close_device` | `close_impl`(`mesh_device.cpp:965-1085`)은 살아 있는 트레이스를 검사하지도 풀지도 않고 CQ와 서브디바이스 관리자를 정리하며 트레이스 버퍼가 사라짐. `MeshTraceBuffer` 소멸자는 할당된 경우만 장부를 되돌림(`mesh_trace.cpp:174-180`). tt-vggt `test_vggt.py`도 같은 상태로 닫음(설계 F8) | 거부 없음은 확인. 닫는 동안 멈추지 않는지는 그럴듯하나 미확인(tt-vggt 선례) |

## B. "트레이스가 살아 있는 동안 eager 없음", 전체 경로

표기: 살아 있음 = 첫 `begin_trace_capture` 이후 모든 트레이스 해제 전. "정리" = `finally`의 SIG_IGN, `port.release()`, `close_device`.

| 경로 | eager 실행/할당이 가능한가 | 근거 |
| --- | --- | --- |
| 정상 | 아니오. eager 단계(`_eager_phase`)는 `_capture` 전이고 시작 시 `port._traces`가 비었음을 확인(387행). 그 뒤 `warm`이 모든 S를 eager 워밍하고 캡처. 이후 호출은 `port(images)`와 복사/실행/읽기뿐 | 드라이버 436, 463-468, 519-546, 599-601. AST 시험이 `_graph`는 `_eager_run`에서만, `port.warm(`은 한 번, `port.release(`는 `main`의 `finally`에서만임을 고정 |
| eager 단계의 예외/SIGINT | 트레이스가 없음. 입력은 `finally`에서 해제. 오류/무결성 실패는 `blocked`로 `warm`을 막음 | 384-420, `_run_all` 644-648. 변형 M03(무결성 실패가 `warm`을 안 막음) 잡힘 |
| `warm` 안의 `_eager_warm(k)` 예외 | 트레이스가 아직 없음(전부 eager가 먼저). 정리로 직행 | `ttnn_vggt_omega.py:1267-1272`. `test_interrupt_paths[eager_warm]` |
| 캡처 k(앞 k-1개 살아 있음)의 예외/SIGINT | `_capture`가 시작한 캡처를 한 번 끝내고 미등록이면 포기(해제+해제), 예외가 `warm` 밖으로. 드라이버는 `except`에서 기록하고 곧바로 정리. 정리가 1..k-1을 해제. 어떤 eager도 시도하지 않음 | 425-458, 799-808. `test_capture_error_releases_live_traces`, `test_interrupt_paths[begin_2..mark_2]` |
| `warm` 직후(메모리 뷰, 검사) | 장치 호출은 `get_memory_view`(통계만) | 447-458 |
| 재생 중(`port(images)`, 분해 재생) | 아니오. 매 호출 전 `_require_trace`가 S의 전체 그래프 트레이스가 있음을 확인해서 `__call__`의 느린 경로(해제 후 재캡처/eager 워밍)에 도달할 수 없음. `__call__` 본문에서 `S in _traces`면 그 분기 전체를 건너뜀 | 463-468, 519-536, `ttnn_vggt_omega.py:1285-1308` |
| 교차 S 라운드 | 같음(`_require_trace` 뒤 `port(images)`) | 586-606 |
| 정리 | SIG_IGN, `port.release()`(모든 트레이스 해제, 장치 텐서 삭제), `close_device`. 그래프를 돌리지 않음 | 808-851. `test_happy_path`의 `_assert_cleanup`, 변형 M20, M21 잡힘 |
| 클래스 `warm` 두 번 호출 | 드라이버는 `warm(`이 `_warm_phase`에 한 번뿐이고 `_run_all`이 한 번 부름. 클래스 자체는 `_eager_warm`이 `_refuse_eager_while_live`를 첫 줄에서 부름(1130) | AST 시험 |
| 클래스 `__call__`: multi | S가 트레이스에 없고 `_warmed`에도 없으면 느린 경로(전부 해제 후 `_eager_warm(S)`, 재캡처). 있으면 `_capture(S)`만 | 1285-1301. 시험 `test_call_warms_an_unwarmed_S_before_capturing`, M23(되돌리기) 잡힘 |
| 클래스 `__call__`: ondemand/off | ondemand는 다른 트레이스를 모두 해제한 뒤에만 `_capture`/`_eager_warm`. off는 트레이스가 없는 상태의 eager. 드라이버는 `EXPECTED_KNOBS`의 `trace: multi`를 고정해 이 두 모드에 도달하지 않음 | 1278-1288, `e2e_driver.py:71-76` |
| 클래스 `run_stage`, `_eager_warm`, `release` | 모두 `_trunk`/`_eager_warm`의 `_refuse_eager_while_live`가 막음. `release`는 그래프를 돌리지 않음 | 1015-1020, 1130 |
| SIGTERM(감시 타이머의 2단계) | 처리기 없음, 정리 없이 종료(이전 두 드라이버와 같음) | `board_run.sh` 설명 |

## C. 클래스 델타

- `_warmed`(247행): `_eager_warm`의 끝에서만 채웁니다(1140행). 내용은 `_refuse_eager_while_live`, `_prepare`, 입력 업로드, `_graph`, `_read`, `_finish`, 해제, `synchronize_device`가 모두 끝난 뒤입니다. 어느 단계가 던져도 채워지지 않고, 시험 `test_eager_warm_marks_warmed_only_on_success`가 그래프 실패와 마지막 동기화 실패 둘 다 고정합니다(M10, 일찍 채우기를 잡음). `__call__`은 `S not in _traces`일 때만 `_warmed`를 봅니다(1289행).
- `_warmed`를 비우지 않는 `release()`: 이후 `_per_s`와 가중치가 사라져 어떤 호출도 불가이고, 도달 가능한 흐름에서 틀리지 않습니다(발견 8).
- 새 `release()`(1310-1330): 모든 트레이스를 각자 `try`로 시도하고(`BaseException`이라 `_release_trace`가 장부 처리 뒤 전달하는 SIGINT도 모음) 장치 텐서를 지운 뒤 첫 오류를 다시 던집니다. 실패한 트레이스는 `_release_trace`가 항목을 남기므로 재시도가 됩니다. 두 번 불러도 안전합니다(남은 항목만 다시 시도, 텐서 속성은 `hasattr`로 이미 없음). SIG_IGN 상태에서는 `_call_sigint_deferred`가 `callable(prev)`가 아니라 처리기를 바꾸지 않아 신호가 아예 오지 않습니다. 시험 `test_release_continues_after_a_failing_trace`(오류와 SIGINT 두 경우, 변형 M11 잡힘).
- 전체 그래프 런치 고정: 수정 전 클래스로 고정 시험 9개 통과(검증 방법 참조). 델타에 ttnn 호출 변경이 없습니다.

## D. 드라이버 정확성

- 거부는 모두 `import ttnn` 앞입니다(AST 시험이 반환 두 곳이 `import ttnn`보다 앞임을 고정, 하위 프로세스 시험이 import 훅으로 확인). 편차 1(`--kind`/`--S` 거부가 `td.load_impl` 앞), 2(남는 S가 없는 kind는 `--kind all`에서도 거부), 6(`--impl-sha256` 필수, `--runs`/`--decomp` 1 이상, `--instr` 0 이상)은 모두 받아들일 만합니다.
- stage-1 해시: `td.load_impl`이 접두사를 확인하고 전체 sha256을 `report["stage1"]`에 기록합니다. 사용자 구현의 sha256은 `848c7e9a78d79fbd...`(설계의 접두사와 일치).
- 장면은 `golden_io.kinds()`와 `s_values(k)`에서 옵니다. `real_indoor`가 없으면 `scenes.absent_pending`에 보고하고 오류가 아닙니다(`--kind real_indoor`만 명시하면 거부). 변형 M14(리터럴 `(1,2,3,4)`) 잡힘, `test_scenes_from_golden_io` 두 경우.
- eager 무결성: 형상, 유한성, `repeat_identical`, `input_intact`, `tokens_deterministic`이 `blocks_capture`이고 하나라도 실패하면 `warm`을 부르지 않습니다(M03, M26 잡힘). eager PCC 미달은 캡처를 막지 않고 rc 1입니다(편차 3. 캡처 안전과 무관하고 트레이스 단계가 다시 판정하므로 받아들일 만함).
- 시간 창 세 개: (1) eager `sync; t0; port._graph; t_ret; sync; t1`, 읽기는 창 밖(`_eager_run`). (2) 주 창은 `t0 = perf_counter(); fin = port(images); t1 = perf_counter()`로 tt-vggt `test_vggt.py:133-135`와 문장이 같고, 앞에 무시되는 예열 호출 하나(129행), 최선값 `min`, `synchronize_device` 없음. 호출 안은 `host_embed`, `host_input`, `copy_host_to_device_tensor`, `execute_trace(blocking=False)`, 차단 읽기, `_finish`로 tt-vggt `TtVggt.__call__`(fused 1299-1331)과 같은 구성이고, 차이는 모델과 해상도뿐입니다. tt-vggt는 `t1`을 `times.append((perf_counter() - t0) * 1000)` 안에서 읽지만 호출 직후라 동치입니다. (3) 분해 재생은 `host_embed | host_input | sync | 복사 + sync | execute_trace(blocking=False) | sync | _read | _finish`이고 `synchronize_device`는 부분 사이에만 있으며 `_read`는 장치가 쉬는 동안입니다(`read_ms`에 실행 시간이 섞이지 않음). 문장 단위로 AST 시험이 고정하고 변형 M06(주 창에 호스트 작업), M07(`blocking=True`), M08(`t0` 앞 sync), M27(예열 삭제), M28(읽기 앞 sync) 모두 잡혔습니다.
- 지표 짝짓기: `pose_enc`, `depth`, `depth_conf`는 `_finish` 결과 대 같은 키의 골든, `camera_and_register_tokens`는 `(1,S,17,2048)`을 변환 없이 골든 키와 비교(P-3 `golden_driver.py:499-504, 883-884`와 같음), 탭은 `to_port_order(…, AGG_N_SPECIAL)`(P-3 `golden_driver.py:425, 462`와 같음, 호스트 임베드는 `BB_N_SPECIAL`). 깊이 프레임별 PCC도 P-3과 같은 식입니다. 변형 M18(depth_conf를 depth 골든과 짝), M19(탭을 `BB_N_SPECIAL`로) 잡힘.
- 판정: 검사는 `mandatory_ok`(float64 `pcc64 >= 0.99`, 형상, 유한)이고 float32 `pcc`는 기록만 합니다(M16, float32로 판정하는 변형 잡힘, `pcc32_low_only` 시험). 목표선은 기록만 하고 검사에 없습니다. 실패한 검사는 rc 1이고(M22 잡힘), `all_ok`는 `rc == 0`이고 정리 오류가 없고 모든 eager, 케이스가 `pass`이며 웜 `pass`이고 교차 S가 같은 경우에만 참입니다. 건너뜀/오류가 있으면 rc가 0이 아니라 `all_ok`가 거짓입니다(검사 항목 중복이 있어 M12, M29는 동치 변형).
- 종료 코드: 0/1/2/3/130은 문서대로이고, 정리 오류로 rc 0이 3이 됩니다. JSON은 케이스 단위(eager, 트레이스)와 웜 단계마다 원자적으로 다시 씁니다(`write_json`: 임시 파일, fsync, `os.replace`). 트레이스 단계에서 프로세스가 죽으면 디스크에는 직전 케이스까지와 웜 기록이 있습니다(발견 6).
- 정리 순서: SIG_IGN, `port.release()`, 정리 뒤 메모리 뷰, `gc.collect()`, `close_device`. `port = model = None` 뒤에 `gc.collect()`가 닫기 앞에 있어 파이썬 쪽 장치 텐서 참조가 닫기 뒤에 소멸하지 않습니다.
- 메모리 산술: `trace_bytes[S]`는 캡처 S 뒤 TRACE에서 앞 단계 TRACE를 뺀 값이고, `trace_total`은 `after_warm`과 `after_release`의 TRACE 차이, `trace_region_per_bank`는 TRACE `total_bytes_per_bank`, `dram_four_traces`는 `after_warm`의 DRAM 할당입니다. 모두 뱅크당 바이트이고 트레이스 영역 1536 MiB를 8뱅크로 나눈 192 MiB와 단위가 맞습니다. 값 시험은 없습니다(발견 1).

## E. 테스트

- 전체 `models/tests`: 471 passed, 3 failed, 439.7초(부하 11-12에서). 기대 474와 같습니다(354 + 58 + 5 + 57). 실패 3개는 `test_board_run_host.py` HUP 시험이고 단독 재실행에서 3 passed(16.4초)입니다(발견 10).
- stage-1 실행(`OMEGA_STAGE1_IMPL=port/stage1/user_impl.py`, `test_omega_subgraph_numeric.py`와 `test_omega_graph_numeric.py`): 33 passed, skip 0, 119.0초.
- 새 시험의 공허 통과: 보조 단언(`_assert_traces_released_once`, `_assert_no_eager_after_first_capture`, `_assert_live_windows`, `_assert_eager_windows`)은 모두 먼저 개수를 단언하므로 SEQ가 비거나 스파이가 설치되지 않으면 실패합니다. 주입 이벤트 시험은 `t.event is None`(신호가 실제로 발사됨)을 단언합니다. 공허 통과는 찾지 못했습니다.

변형(스크래치 복사본, 두 시험 파일 100개 대상, `-x`):

| 변형 | 결과 | 잡은 시험 |
| --- | --- | --- |
| M01 `warm`에 부분 S 목록 | 잡힘 | `test_happy_path` |
| M02 한 케이스의 eager 단계 건너뜀 | 잡힘 | `test_happy_path` |
| M03 무결성 실패가 `warm`을 막지 않음 | 잡힘 | `test_check_failures[eager_repeat]` |
| M04 교차 S가 낡은 출력을 읽음 | 잡힘 | `test_happy_path` |
| M05 `trace_input_intact`가 다른 트레이스 입력을 읽음 | 잡힘 | `test_happy_path` |
| M06 주 창 안에 호스트 작업 | 잡힘 | `test_driver_source_contract`(AST) |
| M07 분해 재생 `blocking=True` | 잡힘 | `test_windows_pinned` |
| M08 주 창 `t0` 앞 `synchronize_device` | 잡힘 | `test_windows_pinned` |
| M09 오류 뒤 `release` 시도 안 함 | 잡힘 | `test_capture_error_releases_live_traces` |
| M10 `_warmed`를 `_eager_warm` 시작에 채움 | 잡힘 | `test_eager_warm_marks_warmed_only_on_success` |
| M11 `release()`가 첫 오류에서 멈춤 | 잡힘 | `test_release_failure_does_not_skip_other_traces` |
| M12 건너뜀 케이스가 있어도 `all_ok` 참 | 통과 | 동치: 건너뜀은 rc가 0이 아닐 때만 생김 |
| M13 트레이스 케이스 뒤 JSON 안 씀 | 잡힘 | `test_happy_path`(디스크 상태) |
| M14 kind의 S를 리터럴 `(1,2,3,4)`로 | 잡힘 | `test_happy_path` |
| M15 트레이스 `repeat_identical` 강제 참 | 잡힘 | `test_check_failures[traced_repeat]` |
| M16 float32 `pcc`로 판정 | 잡힘 | `test_check_failures[traced_pcc64_low]` |
| M17 `e2e_ms`를 최선값이 아닌 마지막 값으로 | 잡힘 | `test_windows_pinned` |
| M18 depth_conf를 depth 골든과 짝 | 잡힘 | `test_happy_path` |
| M19 탭 참조를 `BB_N_SPECIAL`로 | 잡힘 | `test_reference_pairing` |
| M20 `close_device`가 `release` 앞 | 잡힘 | `test_happy_path`(`_assert_cleanup`) |
| M21 정리에서 SIG_IGN 안 거름 | 잡힘 | `test_happy_path` |
| M22 실패한 트레이스 케이스가 rc 1을 안 만듦 | 잡힘 | `test_check_failures[traced_pcc64_low]` |
| M23 D6 되돌림(`_per_s`) | 잡힘 | `test_call_warms_an_unwarmed_S_before_capturing` |
| M24 `trace_bytes`가 TRACE 대신 DRAM | 통과 | 시험 구멍(발견 1) |
| M25 웜의 `traces_live` 검사 삭제 | 잡힘 | `test_check_failures[warm_drop]` |
| M26 eager `input_intact`가 막지 않음 | 잡힘 | `test_check_failures[eager_input]` |
| M27 예열 호출 삭제 | 잡힘 | `test_check_failures[traced_repeat]` |
| M28 분해 재생의 읽기 뒤 `synchronize_device` | 잡힘 | `test_windows_pinned` |
| M29 `all_ok`가 교차 S를 무시 | 통과 | 동치: 교차 S 불일치는 rc 1 |
| M30 `trace_fits` 부등호 뒤집음 | 통과 | 시험 구멍(발견 1) |
| M31 `trace_input_intact`가 검사 목록에 없음 | 잡힘 | `test_check_failures[trace_input]` |
| M32 `trace_eq_eager_finished`를 자기 자신과 비교 | 잡힘 | `test_check_failures[replay_ne_eager]` |
| M33 eager `eager_ms`를 `max`로 | 통과 | `--runs 1`이라 `min`과 같음(발견 2) |
| M34 eager 단계 앞 살아 있는 트레이스 가드 삭제 | 통과 | 도달 불가 가드(방어용), 참고 |
| M35 교차 S 라운드 건너뜀 | 잡힘 | `test_happy_path` |
| M36 웜 상태 실패가 rc에 안 반영 | 통과 | 동치: `traces_live` 실패는 트레이스 부재 오류(rc 3)로도 드러남 |
| M37 `warm_run_first_only`를 항상 참으로 | 잡힘 | `test_happy_path` |
| M38 `open_device` 중 SIGINT를 붙잡지 않음 | 잡힘 | `test_scenes_from_golden_io[True]` |
| M39 정리 뒤 `after_release` 메모리 뷰 삭제 | 잡힘 | `test_happy_path` |
| M40 `after_warm` 메모리 뷰 삭제 | 잡힘 | `test_happy_path` |

40개 중 33개를 잡았습니다. 통과한 7개: 동치 3(M12, M29, M36), 도달 불가 가드 1(M34), 시험 구멍 3(M24, M30은 발견 1, M33은 발견 2).

## F. 추적 파일

- `git diff --name-only`: `models/demos/vggt_omega/tt/ttnn_vggt_omega.py`, `models/tests/test_omega_graph_numeric.py`, `models/tests/test_omega_subgraph_trace.py`, `port/LOG.md` 네 개뿐입니다(기대와 같음).
- `golden_driver.py`, `trace_driver.py`, `harness.py`, `board_run.sh`, `fake_ttnn.py`, `numeric_ttnn.py`: HEAD와 바이트가 같습니다(`git diff --quiet HEAD -- <파일>`로 각각 확인).
- `test_omega_graph_numeric.py`의 한 줄: 전체 행렬이 `gio.kinds()`와 `gio.s_values(k)`에서 오도록 바뀌어 `real_tabletop`이 들어갑니다. 설계와 같습니다.

## G. 계획된 실행(설계 7절 run 0, 2, 3, 4, 6, 7)

- 순서는 안전합니다. run 2는 S=1 트레이스 하나(예열 실행 있는 캡처, 헤드가 트레이스 안에서 처음 도는 실행)라 새 위험이 가장 적고, run 3(`--S 1,2`)이 첫 무예열 캡처(S=1이 살아 있는 상태)이며, run 4가 네 개 공존입니다. 실패하면 거기서 멈추면 되고 각 실행이 앞 실행을 포함하므로 원인이 한 단계씩 좁혀집니다.
- 한도(600, 600, 900, 900초)는 충분해 보입니다(추정: eager 7회 x 케이스, 웜 수 초, 재생 합쳐 케이스당 1 s 미만, 차가운 JIT는 최대 약 45 s).
- 바꿀 것은 없습니다. 다만 run 2 첫 결과에서 볼 것: `warm.steps[*].mem.TRACE`(캡처 한 개의 크기), `eager[*].taps`(캐시 네 층의 PCC), `cases[*].trace_eq_eager_finished`와 `trace_eq_eager_raw`, `mem.derived.trace_bytes`. rc 3이 `mark_corruptible`에서 나면 P-2 항목 3 검증의 발견 10을 보십시오.
- `port/LOG.md` 22:05: 보드 측정은 장면 C에 대한 사용자의 답이 있은 뒤에 시작합니다. 이 검토는 도구에 대한 판단이고 그 결정은 아닙니다.

## 보드 개시 판단

- 막힘 없음. 이 작업 트리로 run 2(`--kind synthetic --S 1 --impl-sha256 848c7e9a78d79fbd`)를 위해 보드를 열어도 됩니다. 조건은 `board_run.sh`의 잠금과 `tt-smi` 확인, 사용자의 장면 답입니다.
- 고칠 것 1건(`_derive_mem` 값 시험)은 run 2를 막지 않습니다. 단 결과 문서에 메모리 수치를 싣기 전에 고치는 것이 좋습니다.

## 검증하지 못한 것과 이유

- 보드에서만 알 수 있는 것: 실제 프로그램 캐시 히트(특히 무예열 캡처 S=2..4가 워밍과 같은 키를 쓰는지, TC.md:48의 L1 자동 조정), 캡처 안에서 처음 도는 밀집 헤드와 카메라 헤드의 conv2d, conv_transpose2d, `ttnn.slice`, 네 개 공존 트레이스의 주소 겹침과 재생 정확성, 트레이스 영역 실제 사용량, 첫 `close_device`가 트레이스가 살아 있을 때 멈추는지(실패 경로에서만), `execute_trace(blocking=False)` 뒤 읽기의 실제 창 길이.
- 스탠드인이 모델링한 것(한 트레이스의 재생이 다른 트레이스의 입력/출력을 지우는 보수적 모델)은 설계 3.1.2의 추론이고 실제 할당 주소를 보여 주지는 않습니다.
- 읽지 않은 것: `_backbone`, `_aggregator`, `_attention` 안쪽(앞선 검토와 P-2 항목 3의 보드 결과로 갈음), PART B의 파일.
- 모든 연산의 프로그램 해시 함수를 읽지는 않았습니다(A의 1a).

## 수정분 재검토

검증일: 2026-12-08. 비교 대상: 앞서 검토한 스크래치 복사본(`e2e_driver.py` 867줄, 시험 파일, 클래스)과 현재 작업 트리의 `diff`. 클래스는 바이트가 같습니다. 드라이버 변경은 세 곳뿐입니다(독스트링 30-31, 566행, 814-818행). 보드와 실제 `ttnn`은 쓰지 않았고 변형은 스크래치 복사본에서만 돌렸습니다.

### 결과 요약

- 막힘 0, 고칠 것 0, 참고 0(새로 생긴 것). 이전 고칠 것 1건과 참고 2건은 해결되었습니다.
- 판정: 정리 순서 (a) SIG_IGN, `synchronize_device`, `release`, `close`가 (b)보다 같거나 낫습니다. 되돌릴 필요가 없습니다.
- 이 작업 트리로 첫 실행(`--kind synthetic --S 1`)을 위해 보드를 열어도 됩니다.

### 정리 순서 판정 (소스 확인)

- `close_device`는 먼저 동기화합니다(`ttnn/ttnn/device.py:65-71`: `try: synchronize_device(device) except Exception: logger.exception(...)` 뒤 `_ttnn.device.close_device`). 따라서 멈춘 장치에서는 (a)와 (b) 모두 같은 동기화에서 멈추고 SIGTERM만 남습니다. 다만 (b)는 멈추기 전에 `release_trace`(호스트 장부)가 이미 끝나 있고 (a)는 아닙니다. 보드 리셋은 어차피 사용자가 정하므로 결과가 같습니다.
- `release_mesh_trace`는 서브디바이스 관리자에서 트레이스를 지우는 호스트 장부일 뿐 동기화하지 않습니다(`tt_metal/distributed/mesh_device.cpp:1374-1385`). 재생이 실행 중일 때 (b)는 그 트레이스의 버퍼와 출력/입력을 장치가 쓰는 동안 풀게 됩니다. (a)는 이를 없앱니다. 건강한 장치에서는 (a)가 더 안전합니다.
- 캡처가 열린 채 `synchronize_device`가 불릴 수 있는가: 정리 시점에는 `_capture`의 `finally`가 캡처를 이미 끝냅니다(앞 검토 B절). 설령 열려 있다면 동기화는 예외(`fd_mesh_command_queue.cpp:1042, 1106`의 이벤트 동기화 거부 계열)이고 새 `except Exception`이 `cleanup_errors`에 담아 `release`, 메모리 뷰, `close`가 이어집니다(시험 `test_cleanup_sync_error_still_releases_and_closes`).
- 나쁜 경로를 찾지 못했습니다. 동기화 오류가 `cleanup_errors`로 rc 0을 3으로 바꾸는 것은 의도된 방향입니다.

### 1. 이전 발견

| 발견 | 상태 | 근거 |
| --- | --- | --- |
| 1 `_derive_mem` 값 시험(고칠 것) | 해결 | `test_derive_mem_values`(3 경우, 열 개 값 정확)와 캡처에 따라 변하는 스탠드인 메모리 뷰. 내 M24, M30이 이제 잡힙니다 |
| 2 즉시 실행 최선값 | 해결 | `test_best_of_runs_is_the_minimum`: 가짜 시계(`_ScriptedClock`)가 세 창(`_eager_run`, `_e2e_call`, `_decomposed_replay`)의 읽기 횟수를 12/16/54로 고정하고 `eager_ms`, `e2e_ms`, `decomp_min` 값을 단언. 시계가 창에 안 걸리면 횟수 단언이 먼저 실패하므로 공허 통과가 아닙니다. M33이 잡힙니다 |
| 3 정리 동기화(참고, 조정자 요청) | 적용, 올바름 | 814-818행 |
| 5 호스트 단계 rc 2 | 적용 | `test_host_phase_exception_is_recorded_apart_from_a_refusal` (구현 내용은 그 시험으로 확인, 드라이버 diff에는 별도 변경이 없어 기록 방식 변경인지는 시험 이름 수준으로만 봄) |
| 6 케이스 진행 기록 | 적용 | 566행 |

### 2. 델타 줄 단위

- 566행(`gd.write_json`)은 `_traced_phase`에서 `status: "running"` 스텁을 붙인 직후, `_traced_case` 호출 전입니다. `_e2e_call`과 `_decomposed_replay` 밖이고 예열 호출보다도 앞이라 어떤 시간 창 안에도 들 수 없습니다. 호스트 파일 입출력뿐이라 장치 호출이 없습니다. 예외(OSError)는 `_traced_phase`의 `try` 밖에서 나와 `_run_all`, `main`의 `except Exception`으로 가고 rc 3이며 정리가 네 트레이스를 해제합니다(앞 검토의 "트레이스 케이스 밖 예외"와 같은 경로). 스텁은 케이스 끝의 `finally` 쓰기가 덮어씁니다.
- 814-818행: `dev is None`이면 건너뜁니다. `except Exception`이 오류를 `cleanup_errors`에 담고 그 뒤 `release`(819-823), 메모리 뷰, `close_device`가 계속됩니다. SIG_IGN 뒤라 SIGINT는 오지 않습니다. 순서는 SIG_IGN, sync, release, 메모리 뷰 4개, close입니다.
- `_assert_cleanup`은 정리 동기화가 정확히 한 번임을 먼저 세고(개수), 그 앞에 `release`/`close`가 없음을 단언한 뒤 순서열을 정확히 비교합니다.

### 3. 변형(스크래치, 두 시험 파일 대상 `-x`)

| 변형 | 결과 | 잡은 시험 |
| --- | --- | --- |
| M24 `trace_bytes`가 DRAM 차이 | 잡힘 | `test_happy_path`(그리고 `test_derive_mem_values`) |
| M30 `trace_fits` 뒤집음 | 잡힘 | `test_happy_path` |
| M33 `eager_ms = max` | 잡힘 | `test_best_of_runs_is_the_minimum` |
| R1 동기화를 `release` 뒤로 | 잡힘 | `test_happy_path`(`_assert_cleanup`) |
| R2 동기화 예외가 `release`를 건너뜀 | 잡힘 | `test_cleanup_sync_error_still_releases_and_closes[normal]` |
| R3 스텁 쓰기를 주 창 안으로 | 잡힘 | `test_happy_path`(이 변형은 `ctx.out_path`가 없어 AttributeError로 죽은 것이라 약한 변형입니다. 창 안 호스트 문장은 이전 M06처럼 AST 고정이 잡습니다) |
| R4 스텁을 케이스 전에 쓰지 않음 | 잡힘 | `test_happy_path`(디스크의 "running" 스텁) |

### 4. 시험 결과

- `test_e2e_driver_host.py`: 65 passed(85.5초). `test_omega_subgraph_trace.py`: 42 passed(56.9초). 전체 스위트는 다시 돌리지 않았습니다(클래스 무변경, 드라이버 델타가 세 곳).

### 판정

- 막힘 0, 고칠 것 0, 참고 0. 보드를 열어도 됩니다(첫 실행 `--kind synthetic --S 1`). `port/LOG.md` 22:05의 사용자 장면 답 조건은 그대로입니다.
