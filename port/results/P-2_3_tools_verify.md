# P-2 항목 3 트레이스 도구 검증

검증일: 2026-12-07. 대상: HEAD `9fd0d74` 위의 작업 트리. `models/demos/vggt_omega/tt/ttnn_vggt_omega.py`(변경분), `port/device/trace_driver.py`(675줄), `models/tests/test_omega_subgraph_trace.py`, `test_omega_subgraph_numeric.py`, `test_trace_driver_host.py`. 보드는 열지 않았고 실제 `ttnn`은 한 번도 불러오지 않았습니다. 저장소 파일은 바꾸지 않았습니다(변형본은 스크래치 디렉터리의 복사본에서만 돌렸습니다).

## 결과 요약

- 막힘은 없습니다. 클래스의 트레이스 창과 드라이버의 제어 흐름 모두에서, 캡처가 열린 채 남는 경로, 트레이스가 살아 있는 동안 그래프 코드가 도는 경로, 장치가 열린 채 남는 경로를 찾지 못했습니다.
- 고칠 것 5건, 참고 10건입니다.
  - 고칠 것 1건은 클래스입니다. `warm()`을 두 번 부르면 `_eager_warm`이 거부 전에 상수 업로드와 입력 할당을 합니다. 드라이버는 도달하지 못합니다.
  - 나머지 4건은 테스트의 구멍입니다. 코드를 읽어 보면 해당 줄은 맞지만, 지우거나 바꿔도 통과하는 변형이 있습니다(판정 검사 3개, 정리 순서, 측정 창, 지표 짝짓기).
- 실제 ttnn 호출은 모두 pinned 트리(`8b98410e730`) 소스로 확인했습니다. 틀린 호출은 없습니다. 보드에서만 확인되는 것은 맨 아래에 적었습니다.
- 테스트: 전체 347 passed(270.8초). stage-1 구현 실행 33 passed, skip 0(117.1초). 내 변형 39개 중 22개를 잡았고 17개는 통과했습니다(표 아래에서 분류).
- 판단: 보드를 열어도 됩니다. 조건은 "보드 개시 판단"에 적었습니다. 첫 실행은 `--graph agg --kind synthetic --S 1`이 맞습니다.

## 검증 범위와 방법

- 클래스: `git diff`(321줄) 전체와 `_capture`, `_abandon_capture`, `_release_trace`, `_call_sigint_deferred`, `_trunk`, `warm`, `__call__`, `release`, `run_stage`, `_eager_warm`을 줄 단위로 읽었습니다.
- 드라이버: 675줄 전체를 읽고 `golden_driver.py`의 `Ctx`, `compare`, `_check`, `_finish_checks`, `_same`, `_Shadow`, `StageClock`, `check_guarded`, `write_json`과 대조했습니다.
- 실제 ttnn 호출: `tt-metal`의 nanobind 바인딩, `ttnn/operations/trace.cpp`, `mesh_device.cpp`, `fd_mesh_command_queue.cpp`, `mesh_trace.cpp`, `tensor_apis.cpp`, `tilize_with_val_padding*`, `memory_reporter.cpp`, `distributed.cpp`를 읽었습니다.
- 고정 해시 재도출: `git archive 9fd0d74 models`를 스크래치 트리에 풀고 수정 전 클래스로 테스트의 두 고정 절차(순서 2가지 x S 1..4의 즉시 실행 런치열 sha256과 `warm(S_ALL)` 뒤 `trace_ops`)를 다시 돌렸습니다. 테스트 파일의 상수 8개와 `trace_ops` 4개가 모두 일치합니다. 수정 전 클래스의 sha256도 테스트가 적은 `7f48f5e8...`과 같습니다.
- 드라이버의 골든 로더(`load_golden`)를 `golden_driver.load_case_inputs`와 실제 골든 파일로 비교했습니다(synthetic/real x S=1,2, agg와 bbagg): 입력과 참조가 비트까지 같습니다.
- 내 탐침: 가짜 ttnn 위에서 `warm()` 두 번, `__call__` S=2 미워밍 경로를 직접 돌렸습니다.
- 변형 39개: 스크래치 복사본에 문자열 치환을 적용하고 새 테스트 두 파일(`test_omega_subgraph_trace.py`, `test_trace_driver_host.py`, 68개)을 돌렸습니다.

## 발견 사항

| # | 등급 | 위치 | 무엇 | 왜 | 고칠 방법 |
| --- | --- | --- | --- | --- | --- |
| 1 | 고칠 것 | `ttnn_vggt_omega.py:1126-1128` (`_eager_warm`) | 트레이스가 살아 있을 때 `_prepare(S)`와 `to_device`가 `_trunk`의 거부(1020행)보다 먼저 돕니다. 내 탐침: `warm((1,))` 뒤 `warm((2,))`는 RuntimeError를 내지만 `_per_s`에 S=2 상수가 올라가고 장치 버퍼 2개가 늘며, `x_in`은 해제되지 않습니다 | CONTEX §10은 트레이스가 살아 있는 동안 장치 할당을 금합니다. 도달 경로는 `trace_mode=multi`에서 `warm()`을 두 번 부르는 경우뿐이고, 트레이스 드라이버는 `warm`/`_eager_warm`을 부를 수 없습니다(AST 테스트가 금지). P-4가 맞닥뜨릴 수 있습니다 | `_eager_warm`(또는 `warm`) 첫 줄에서 `self._traces`가 있으면 거부하고, 테스트에 `Stats.live()` 불변 단언을 추가하십시오. 현재 테스트(`test_no_eager_graph_while_trace_live`, 312행)는 런치만 셉니다 |
| 2 | 고칠 것 | `test_trace_driver_host.py` | 판정 검사 `repeat_identical`, `input_intact`, `trace_input_intact`를 지워도 68개 모두 통과합니다(변형 M14, M15, M18). `trace_input_intact`가 엉뚱한 kind와 비교해도 통과합니다(M22) | 이 세 검사는 보드 결과의 판정 근거인데, 스탠드인 출력이 항상 같아서 한 번도 실패하지 않습니다. 코드는 맞게 쓰여 있습니다(`trace_driver.py:340-341, 472`) | 스탠드인에 변형 한 가지씩을 추가하십시오. 즉시 실행의 k번째 읽기만 값을 바꾸기, 영구 입력 버퍼를 덮어쓰기, 마지막 kind의 입력만 다르게 하기. 각각 rc 1과 해당 `fail_reasons`를 단언합니다 |
| 3 | 고칠 것 | `trace_driver.py:629-644`, 테스트 | 정리 순서(SIG_IGN, `port.release()`, `close_device`)가 고정되어 있지 않습니다. `close_device`를 `release` 앞으로 옮겨도 통과합니다(M12) | 살아 있는 트레이스가 있는 채 장치를 닫는 것이 막아야 할 사건입니다. 테스트는 "닫힘 == 열림"만 봅니다 | 스탠드인의 `close_device`가 `Stats.trace_ops`가 비었는지 단언하게 하거나, 호출 순서 로그를 비교하십시오 |
| 4 | 고칠 것 | `trace_driver.py:226-242, 384-392`, 테스트 | 측정 창이 테스트로 고정되어 있지 않습니다. 재생 창에 `_read`를 넣기(M34), `blocking=True`(M35), `execute_trace` 뒤 `synchronize_device` 삭제(M36), 즉시 실행 창에 읽기 넣기(M43)가 모두 통과합니다 | 이 도구의 산출물이 시간입니다. 설계 3.5의 창 정의를 코드가 지키는지는 제가 읽어서 확인했습니다(아래 E)만, 이후 수정에서 깨져도 알 수 없습니다 | 스탠드인에 `synchronize_device`, `execute_trace`, `to_torch`, `perf_counter` 호출 순서 로그를 남기고 창마다 "sync, t0, 호출, t_ret, sync, t1, 그 뒤에 읽기" 순서를 단언하십시오 |
| 5 | 고칠 것 | `trace_driver.py:136-164, 208-217`, 테스트 | 호스트 테스트의 골든은 0이고 `metrics.pcc`/`pcc64`는 1.0 스텁이라, 어떤 참조와 짝짓는지와 포트 순서 변환이 시험되지 않습니다. 캐시 참조를 `cache_04`로 고정(M41), `camera_and_register_tokens`를 `cache_04`에서 자르기(M42), 입력의 `to_port_order` 생략(M44)이 모두 통과합니다 | 코드는 맞습니다. 위의 실제 골든 비교에서 `load_golden`이 `golden_driver`와 같은 입력/참조를 냅니다. 기본 순서가 `special_first`라 변환이 항등에 가까워 순서 오류가 값으로 드러나지도 않습니다 | `gd.compare`를 감시하는 테스트로 (키, 참조 이름)을 단언하고, `load_golden`을 `gd.load_case_inputs`와 비교하는 작은 테스트(임시 골든)를 더하십시오 |
| 6 | 참고 | `trace_driver.py:93, 124` | `--impl-sha256`은 선택입니다. 빼면 해시를 확인하지 않습니다 | 계획된 실행은 모두 붙이므로 영향 없음. JSON에는 전체 sha256이 남습니다 | 필수로 바꾸는 것을 고려하십시오 |
| 7 | 참고 | `trace_driver.py:377-399` | `--kind`를 하나만 주면 연속 재생이 같은 입력을 읽어, 두 번째 이후 재생이 실제로 다시 실행됐는지는 구분되지 않습니다 | 첫 재생은 캡처 때 입력(0)과 다른 입력을 올리므로 즉시 실행과 일치하면 실행이 입증됩니다. 이후 재생은 입증하지 못합니다 | 첫 실행(T1)은 그대로 하되 재생의 증거로는 T2/T4(두 kind)를 쓰십시오 |
| 8 | 참고 | `trace_driver.py:484-486` | 라이브 창의 결과(캡처 시간, 재생 시간, 비교)는 `run_S`가 끝날 때 한 번만 JSON에 씁니다 | SIGINT에서는 `finally`가 씁니다. 장치가 멈춰 SIGTERM으로 죽으면 그 S의 라이브 창 데이터는 JSON에 없고 stdout 로그(`[p2t ...]`의 캡처/재생 줄)에만 남습니다. 실제 장치 멈춤 때의 증거 수집은 `board_run.sh` 몫입니다 | 필요하면 재생 라운드마다 쓰십시오(`write_json`은 원자적임) |
| 9 | 참고 | `ttnn_vggt_omega.py:142-160` | 호출이 예외를 내면 붙잡은 SIGINT는 버려집니다(문서에 적혀 있음). 예: 그래프 예외와 `end` 중 SIGINT가 겹치면 SIGINT는 사라지고 예외(rc 3)로 끝납니다 | 이미 풀려 나가는 중이라 정리는 같은 경로를 탑니다. rc가 130 대신 3이고 `interrupted`가 false일 뿐입니다 | 그대로 두어도 됩니다 |
| 10 | 참고 | `ttnn_vggt_omega.py:1200-1204` | `mark_corruptible`은 이 도구가 처음 실제로 실행합니다. 소스상 `TT_METAL_TRACE_ALLOC_TRACKING`이 없으면 추적 id 제거만 하므로 데이터 효과가 없습니다. 단 텐서가 `ttnn.Tensor`가 아니거나 미할당이면 ValueError/TypeError를 냅니다 | 이미 등록된 뒤라서 던져도 `_release_trace`로 정리되고 rc 3으로 끝납니다. 틀리면 첫 실행이 "깨끗한 실패"로 끝날 뿐입니다 | 첫 실행에서 rc 3이 나오면 이 줄부터 보십시오 |
| 11 | 참고 | `ttnn_vggt_omega.py:1148` | `_capture`가 `_prepare(S)`를 부르므로 `warm()` 흐름에서는 사용자 `prepare(port, S)`가 S당 두 번 불립니다. 사용자 구현은 `None`만 돌려줘 무해합니다. 템플릿 문서는 멱등성을 요구하지 않습니다 | P-4에서 `prepare`가 업로드를 하게 되면 이중 업로드가 됩니다 | 템플릿에 "멱등이어야 함"을 적으십시오 |
| 12 | 참고 | `test_omega_subgraph_trace.py:57-66` | 고정 해시는 가짜의 런치 이름열이라 연산 인자(dtype, 설정)의 변화는 잡지 못합니다. 두 토큰 순서의 해시가 같은 것도 그 때문입니다. `git diff` 상 `_trunk` 본문은 옛 `_graph` 976-988행과 같은 순서이고 `_input_tiles`는 그대로입니다 | 완전한 증명은 아니지만 diff와 해시가 함께 맞습니다 | 없음 |
| 13 | 참고 | `ttnn_vggt_omega.py:1236-1253`, `trace_driver.py:635` | `release_trace`가 예외를 내면 항목이 남고, 정리의 `port.release()`가 같은 tid로 한 번 더 시도합니다(의도된 재시도, 테스트됨). 두 번째 호출이 반쯤 해제된 트레이스에서 어떻게 되는지는 보드에서만 압니다 | 장치가 이미 이상한 상태일 때의 이야기입니다 | 없음 |
| 14 | 참고 | 장치 소스 | `begin_mesh_trace`는 트레이스 객체를 만든 뒤 `record_begin`을 부릅니다(`mesh_device.cpp:1417-1424`). `begin`이 그 사이에서 예외를 내면 tid가 없어 해제하지 못하지만 장치를 닫으면 사라집니다. `end`가 용량 초과 외의 이유로 예외를 낼 때 `_abandon_capture`가 부르는 `release_trace`의 안전성도 용량 초과 경우만 소스로 확인했습니다 | 설계 4절이 같은 한계를 적고 있습니다 | 보드에서 확인 |
| 15 | 참고 | `port/LOG.md` | 작업 트리에서 `port/LOG.md`가 수정되어 있습니다(+38줄). 요청된 "기존 파일은 HEAD와 같다"에서 클래스 외에 이 문서 하나가 다릅니다. 도구 파일은 모두 HEAD와 같습니다(`git status`) | 기록 문서이고 도구가 아닙니다 | 없음 |

## A. 실제 ttnn 호출 (소스 대조)

소스는 `tt-metal`(pinned 트리) 기준입니다. "확인"은 소스에서 확인한 것입니다.

| 호출 | 쓰이는 곳 | 소스 근거 | 판정 |
| --- | --- | --- | --- |
| `begin_trace_capture(dev, cq_id=0)` | 클래스 1180행 근처(닫힘 안) | `ttnn/cpp/ttnn-nanobind/operations/trace.cpp:36-44`(`mesh_device`는 위치 인자, `cq_id`는 kw_only, GIL 해제), `ttnn/cpp/ttnn/operations/trace.cpp:17-21`, `tt_metal/distributed/mesh_device.cpp:1401-1424`. int에서 `QueueId`로 암시 변환: `ttnn/cpp/ttnn-nanobind/types.cpp:72`. P-1 하네스가 같은 호출을 보드에서 썼음 | 확인 |
| `end_trace_capture(dev, tid, cq_id=0)` | 1187행 근처 | `trace.cpp:46-55`(`trace_id` 위치 인자, `cq_id` kw), `mesh_device.cpp:1426-1466`. `register_active_trace`는 예외에서도 실행됨(1429-1431). 용량 초과의 `TT_FATAL`은 `record_end()` 뒤 `mesh_trace.cpp:77-82`에서 남(CQ는 이미 캡처 밖) | 확인 |
| `execute_trace(dev, tid, cq_id=0, blocking=False)` | 드라이버 386행 | `trace.cpp:57-67`(`blocking` kw_only 기본 True), `ttnn/ttnn/__init__.py:188-197`(추적 환경이 없으면 nanobind 함수 그대로. 있으면 `gc.collect()`가 앞서므로 드라이버가 거부), `fd_mesh_command_queue.cpp:1353-1394`(`blocking`일 때만 `finish_nolock`, 아니면 명령만 큐에 넣음) | 확인 |
| `synchronize_device(dev)`(재생 뒤) | 드라이버 388행 | `ttnn-nanobind/device.cpp:607-621`, `tt_metal/distributed/distributed.cpp:154-169`: `cq_id`가 없으면 모든 CQ를 `finish`. 따라서 비차단 재생이 끝날 때까지 기다림 | 확인 |
| `release_trace(dev, tid)` | 1219, 1246행 | `trace.cpp:69-73`, `mesh_device.cpp:1374-1385`, `sub_device_manager.cpp:144`(풀에서 erase, 버퍼 없는 트레이스에도 안전) | 확인 |
| `int(tid)` | 드라이버 372행 | `trace.cpp:25`(`MeshTraceId.__int__`) | 확인 |
| `copy_host_to_device_tensor(host, dev_t, cq_id=0)` | 드라이버 380행 | `ttnn-nanobind/operations/core.cpp:329-365`(위치 인자 둘, `cq_id` 선택), `ttnn/core/tensor/tensor_ops.cpp:173-185`, `tt_metal/impl/tensor/tensor_apis.cpp:152-161`: 논리 shape, dtype, page config(레이아웃)만 같으면 됨. 호스트 사양 전체가 같을 필요는 없음. 호스트 RM fp32 `(S,n,1024)`는 `host_input`이 `to_device`한 장치 텐서와 같은 shape/dtype/RM입니다. 다른 모델에서도 같은 호출이 쓰임 | 확인 |
| `to_device(host_in, dev)` | 드라이버 252행, 클래스 1149행 | 기존 사용(P-2 `_f32`와 같은 API) | 확인(기존) |
| `tilize_with_zero_padding(x_in, use_multicore=True)`, `(S, n, 1024)` fp32 RM, n = 677 또는 689 | `_input_tiles` | `tilize_with_val_padding.cpp:173-210`: 높이를 32로 올림(689 에서 704, 677 에서 704), `compute_output_specs`(device 쪽 178-215행)가 논리 shape를 입력 그대로 유지하므로 하류가 보는 논리 행 수는 689/677 그대로. 다중 코어 기본 팩토리는 패딩 블록을 `distribute_work(logical, padded)`로 나눔(`..._default_program_factory.cpp:174`). fp32는 `UnpackToDestFp32`와 `fp32_dest_acc_en`로 정확. 32 타일/행이 임계 `> 32`가 아니라서 기본 팩토리 선택. 이 정확한 형태(fp32, 32의 배수가 아닌 높이, S>1)의 실제 데이터 정확성은 소스가 설계상 지원할 뿐 실행으로 본 적이 없음 | 소스상 그럴듯하나 미확인. 첫 실행의 `input_intact`와 PCC가 증거 |
| `get_memory_view(dev, BufferType.TRACE)`와 `trace_bytes_per_bank` | `gd.memory_view`, 드라이버 462행 | `ttnn/ttnn/device.py:211`, `ttnn-nanobind/device.cpp:527`, `memory_reporter.cpp:162-173`, `allocator.cpp:396-405`(TRACE는 전용 `trace_buffer_manager_`의 통계). 통계 조회뿐이라 장치 할당/입출력 없음. 트레이스 버퍼는 `mesh_trace.cpp:50-100`에서 `BufferType::TRACE`로 만들어지므로 라이브 값에서 해제 뒤 값을 뺀 것이 그 트레이스의 뱅크당 바이트(페이지 올림 포함). P-2 R0가 `mem.after_open.TRACE`를 이미 기록함 | 확인 |
| `mark_corruptible(t)` | 1200-1204행 | `ttnn/ttnn/__init__.py:200-207`, `unsafe_allocation_tracker.py:43-64`, `mesh_device.cpp:313-317`. 추적이 꺼져 있으면 장치 상태에 영향 없음. 텐서가 `ttnn.Tensor`이고 할당되어 있어야 함(발견 10) | 확인 |
| `to_torch(t)`, 비차단 재생과 `synchronize_device` 뒤 | `port._read`, 드라이버 393행 | `ttnn/ttnn/operations/core.py:438-439`: `from_device`로 호스트로 가져온 뒤 호스트에서 변환하므로 장치 할당이 없음. 같은 CQ 0이라 읽기는 재생 뒤에 줄을 섬. 동기화도 이미 끝남 | 확인 |
| 캡처로 트레이스 출력/영구 입력이 옮겨짐? | 클래스가 보유하는 텐서 | tt-metal 할당기는 버퍼를 옮기지 않습니다. 캡처 안에서 할당된 출력과 캡처 전에 할당된 입력은 주소가 고정입니다. 캡처가 만드는 것은 명령열(트레이스 버퍼)뿐입니다 | 확인(할당기 구조에서 추론, 이동 코드 없음) |
| 캡처 전에 할당되고 캡처 안에서 해제되는 텐서 | `_trunk`, `_input_tiles` | 순서: 워밍 출력은 `begin` 앞에서 해제됩니다(1163행의 `_free`, `_capturing = True`는 1170행). 캡처 안의 해제 대상은 캡처 안에서 만든 중간값뿐입니다. `_input_tiles`는 영구 입력을 해제하지 않고(새 TILE 텐서를 만듦), 번들/상수는 해제하지 않습니다. 사용자 `assemble`/`register_stage`도 입력을 해제하지 않음(`user_impl.py:44-69`) | 확인 |

## B. 트레이스 창의 모든 출구

표기: begin=`begin_trace_capture`, end=`end_trace_capture`. "한 번"은 정확히 한 번입니다.

| 출구 | end 호출 | 해제 | 입력/출력 해제 | `_capturing` | SIGINT |
| --- | --- | --- | --- | --- | --- |
| 정상 | begin이 돌려줬으면 한 번 | 소유자(드라이버 `finally`)가 한 번 | `_release_trace`가 해제 뒤에 | 끝남 | 처리기 복원됨(`finally`) |
| 워밍 실행의 예외/SIGINT (1166행 앞) | begin 전이라 없음 | tid 없음, 없음 | `_abandon_capture`가 입력 해제(워밍 출력은 중간 예외 시 샘) | 아직 켜지 않음 | 보류 없음. KeyboardInterrupt 그대로 전파 |
| 자리 구현 가드 | tid 없음, 없음 | 없음 | 입력 해제 | 안쪽 `finally`가 끔 | 해당 없음 |
| begin 안의 SIGINT | begin이 tid를 닫힘 안에서 묶음, 이어서 `deliver()`가 KeyboardInterrupt, `finally`가 end 한 번 | `_abandon_capture`가 한 번 | 입력 해제(출력 없음) | 끔 | 복원. 보류된 SIGINT는 올라가는 예외 자체 |
| begin이 예외 | tid 없음, 없음 | 트레이스 객체가 소스상 남을 수 있으나 장치 닫으면 사라짐(발견 14) | 입력 해제 | 끔 | 해당 없음 |
| 캡처된 그래프 안의 예외/SIGINT | `finally`가 end 한 번 | `_abandon_capture`가 한 번 | 출력이 만들어졌으면 해제, 입력 해제(출력이 없으면 중간값은 새지만 장치 닫으면 사라짐) | 끔 | 복원. end 중에 붙잡힌 SIGINT는 버려짐(발견 9) |
| end 안의 SIGINT | end가 끝까지 감, 등록, 그 뒤 `deliver()`가 KeyboardInterrupt | 드라이버 `finally`의 `_release_trace`가 한 번 | 해제 뒤에 | 끔 | 복원 |
| end가 예외(용량 초과 등) | 한 번 시도됨 | 미등록이므로 `_abandon_capture`가 한 번 | 출력과 입력 해제 | 안쪽 `finally`가 끔 | 복원 |
| end 뒤 등록 전 (아주 좁음) | 이미 한 번 | 등록 전 KeyboardInterrupt는 `except`에서 `_abandon_capture`가 한 번 해제 | 해제 | 끔 | 같음 |
| 동기화 중 예외/SIGINT | 이미 한 번 | 등록됨, 소유자가 한 번 | 해제 뒤에 | 끔 | 복원 |
| `mark_corruptible` 중 | 이미 한 번 | 등록됨, 소유자가 한 번 | 같음 | 끔 | 같음 |
| release 중 SIGINT | 해당 없음 | 닫힘 안에서 `released`를 기록, 항목 삭제 뒤 `deliver()` | 해제됨, 이후 `release()`가 두 번째 호출 없음 | 해당 없음 | 복원 후 전달 |
| release가 예외 | 해당 없음 | 항목이 남고 `released`는 False, 재시도 가능(발견 13) | 아무것도 해제 안 함 | 해당 없음 | 보류는 버려짐 |

- 편차 (1) 평가: tid와 `released`를 붙잡는 호출 안에서 저장하는 것은 틈이 없습니다. 저장은 C++ 호출이 돌아온 직후의 한 문장(딕셔너리 대입)이고, 그 순간 설치된 처리기는 `held.append`뿐이라 KeyboardInterrupt를 낼 수 없습니다. 파이썬이 C 호출 뒤 신호를 처리하는 시점이 처리기 복원 뒤로 밀리는 가장 불리한 경우에도(복원 직후 올라오는 KeyboardInterrupt) tid가 이미 묶여 있어서 begin 쪽은 end/해제로 이어지고, end 쪽은 미등록으로 `_abandon_capture`가 해제합니다. 새 문제는 찾지 못했습니다. 닫힘 안에서 begin이 돌려준 뒤 실패할 수 있는 문장이 없습니다.
- 편차 (2)~(9) 중 코드에 영향이 있는 것은 (2) `_trunk`의 ValueError(호스트만), (3) 하위 그래프의 부품 검사, (6) 첫 비통과 eager 케이스 뒤 나머지 kind 건너뜀(`run_S` 426-428행, `all_ok`는 거짓이므로 안전), (7) `after_release`를 `finally` 안에서 기록(`mem_view`가 실패해도 기록하지 않고 계속), (8) 비어 있지 않은 `TT_METAL_TRACE_ALLOC_TRACKING` 거부(더 엄격함)입니다. 문제를 찾지 못했습니다.
- 프로세스 전역 신호: 주 스레드가 아니면(`threading.current_thread() is not main_thread()`) 교체하지 않고(테스트 `test_call_sigint_deferred`), SIG_IGN/SIG_DFL/None이면 `callable`이 아니라서 교체하지 않습니다. 드라이버 정리가 SIG_IGN을 먼저 거는 뒤의 `port.release()`는 그냥 호출됩니다. 안전합니다.
- 1초 이하의 이론적 틈: `_capturing = True`(1170행)와 `_guard_placeholder` 호출(1174행) 사이는 파이썬에서 신호 처리 점검이 일어나는 호출 지점(`_guard_placeholder`) 전에 `try` 영역이 시작되므로 실질적으로 틈이 아닙니다.

## C. "트레이스가 살아 있는 동안 즉시 실행 없음"

- 드라이버: `_capture`가 돌아온 뒤 `_release_trace`까지의 흐름은 `_live_window`(362-409행)와 `run_S`의 `finally`입니다. 그 안의 장치 호출은 `copy_host_to_device_tensor`, `synchronize_device`, `execute_trace`, `to_torch`(`port._read`와 입력 확인), `get_memory_view`(`gd.memory_view`)뿐입니다. `_cache_metrics`와 `_same`은 호스트 torch입니다. 변형 M5(그래프 호출), M5b(`to_device`), M19(`run_stage`)를 넣으면 테스트가 실패합니다(AST와 런치/버퍼 창 단언).
- 클래스: `_trunk`의 거부(1020행)는 `warm` 안의 `_graph`, `__call__`의 세 모드, `_capture`의 워밍 실행(`not self._traces`일 때만), `_eager_warm`의 `_graph` 호출을 막습니다. `run_stage`는 1341-1343행에서 따로 막습니다(기존). 변형 M4가 3개 테스트에 걸립니다.
- 예외: `_eager_warm`의 `_prepare(S)`와 `to_device`(발견 1). 도달 조건은 `trace_mode=multi`에서 `warm()`을 연속 두 번 부르는 것입니다. 내 탐침이 가짜 ttnn에서 재현했습니다(S=2 상수 업로드, 버퍼 2개 누수). 트레이스 드라이버는 `warm`과 `_eager_warm`을 부르지 않으므로(`test_driver_source_contract`) 도달하지 못합니다.
- `__call__`: 다중 모드에서 미워밍 S는 살아 있는 트레이스를 모두 해제한 뒤 `_eager_warm`합니다(탐침으로 확인, 경고 로그 후 정상). 미워밍이지만 `_per_s`에는 있는 S(`run_stage`가 만든 경우)는 워밍 없이 캡처되는 기존 D6이 그대로입니다(설계가 P-4로 미룬 것).
- 새로 생긴 거부는 `warm()` 두 번째 호출과 `_graph`/`run_stage` 직접 호출입니다. P-4의 정상 흐름(`warm` 한 번 뒤 `__call__`)에서는 영향이 없습니다.

## D. 전체 그래프 동작 불변

- 연산열: `_trunk`는 옛 `_graph` 976-988행을 같은 순서와 같은 `_stage` 이름으로 옮겼고 `_input_tiles`는 그대로입니다. 위의 고정 해시 재도출이 일치합니다(순서 2 x S 4개 해시, 런치 수 1924/2208/2386/2564, `trace_ops` 4개).
- P-4의 `warm()`/`__call__`에서 설계에 적힌 것 외의 동작 변화: `_capture`가 `_prepare(S)`를 부르고(워밍된 S에서는 상수가 이미 있어 무동작, 사용자 `prepare`는 두 번째 호출), 같은 S 중복 캡처를 거부하고, 하위 그래프 트레이스를 `__call__`이 거부하고, `release_trace` 실패가 항목을 지우지 않습니다. 모두 설계 2절에 있고 발견 1과 11 외에는 문제가 없습니다.

## E. 드라이버 정확성

- 거부는 모두 `import ttnn` 앞입니다. `parse_args`의 argparse 오류, `refuse_reason`(환경), `gd.check_guarded()`(잠금, STALLED/ORPHANED, ppid), GPU 점검, 출력 경로, 그리고 `import torch` 뒤의 `load_impl`(파일 없음, 자리 구현, sha256, 호출 가능한 `assemble`/`register_stage`), 골든/체크포인트 누락입니다. 하위 프로세스 테스트가 `ttnn` import를 막는 훅으로 14개 거부와 `--help`를 확인합니다. 사용자 모듈은 sha 검사 뒤에 실행되고 `omega_constants`만 가져옵니다.
- 잠금/소유자: `main`이 `gd.check_guarded()`를 그대로 부릅니다. `golden_driver`를 가져오는 것은 부작용이 없습니다(SIGINT 처리기, 환경, `ttnn`/`torch` import가 그대로임을 확인).
- 사용자 파일: 기본 경로 `port/stage1/user_impl.py`, sha256 `848c7e9a...`(내가 계산, 계획된 접두사와 일치). 전체 sha256, 경로, mtime이 JSON `stage1`에 기록됩니다. 자리 구현은 `os.path.samefile`로 거부됩니다. 클래스의 `_guard_placeholder`가 두 번째 방어선입니다.
- 측정 창은 설계 3.5와 같습니다. 즉시 실행: `sync, t0, fn, t_ret, sync, t1`, 그 뒤 읽기/해제(226-242행). 재생: 업로드와 그 동기화 뒤 `sync, t0, execute_trace(blocking=False), t_ret, sync, t1`, 읽기는 창 밖(384-393행). 즉시 실행 창에 입력 타일화는 들어가고 업로드는 빠집니다.
- 판정 검사는 올바른 텐서에 걸립니다. 4개 캐시와 `camera_and_register_tokens`는 `gd.compare`의 `mandatory_ok`(float64 `pcc64` >= 0.99와 shape/유한성)로 판정하고 float32 `pcc`는 기록만 합니다(변형 M7, M45가 잡힘). 골든은 `to_port_order`로 포트 순서로 바뀐 것을 쓰고 `camera_and_register_tokens`만 업스트림 순서 그대로 비교합니다(특수 행도 `agg_special_rows(port.order)`로 잘라 `golden_driver`와 같은 식, 실제 골든에서 로더 동일성 확인). 재생 대 즉시 실행은 `raw0`와 비교합니다(M6이 잡힘).
- 실패는 rc 1을 만들고 나머지 S를 건너뜁니다(`_run_all`, 변형 M16이 잡힘). `all_ok`는 rc 0, 정리 오류 없음, 케이스 통과 수 == 케이스 수 == `|S| x |kind|`, 트레이스 통과 수 == 트레이스 수 == `|S|`일 때만 참입니다. 건너뜀이나 오류가 하나라도 있으면 rc가 0이 아니거나 개수가 맞지 않습니다.
- 종료 코드: 0/1/2/3/130은 설계대로입니다. 호스트 단계의 일반 예외는 rc 2(장치 미열림), `import ttnn` 뒤의 예외는 rc 3입니다.
- JSON: `gd.write_json`이 원자적이고(`golden_driver.py:249-256`) 케이스마다, S마다, 끝에서 씁니다(발견 8).
- 정리 순서: `finally`가 SIG_IGN, `port.release()`(살아 있는 트레이스를 먼저 해제), `close_device` 순서입니다. 각 단계는 개별 `try`입니다. 파이썬 오류로 장치가 열린 채 남는 경로는 찾지 못했습니다(`TtVggtOmega` 생성 중 예외는 `port`가 None이라 `release`는 없지만 `close_device`는 실행됨). 순서의 테스트 고정은 발견 3.
- 열려 있는 `open_device` 중 SIGINT는 `dev`가 묶인 뒤 올립니다.

## F. 테스트

| 실행 | 결과 | 시간 |
| --- | --- | --- |
| `python -m pytest -q -p no:cacheprovider models/tests` (전체) | 347 passed | 270.8초(4분 33초) |
| `OMEGA_STAGE1_IMPL=port/stage1/user_impl.py ... test_omega_subgraph_numeric.py test_omega_graph_numeric.py` | 33 passed, skip 0(`-rs`로 확인) | 117.1초(1분 59초) |
| 변형 실행용: 새 테스트 2개 파일(`test_omega_subgraph_trace.py` 37 + `test_trace_driver_host.py` 31) | 기준선 68 passed | 병렬 실행이라 변형마다 2.5~4.6분 |

`golden_driver.py`의 자체 계약 테스트(`test_golden_driver_host.py`)는 전체 실행에서 통과했고 파일은 HEAD와 바이트가 같습니다(`git status`: 클래스, `port/LOG.md`, 새 파일만 변경).

### 변형 (39개, 스크래치 복사본)

| 변형 | 결과 | 잡은 테스트 |
| --- | --- | --- |
| M1 `finally`에서 end 삭제 | 잡힘(27 실패) | `test_subgraph_trace_plumbing`, `test_full_graph_trace_ops_pinned`, `test_no_eager_graph_while_trace_live` 등 |
| M2 `released` 무시하고 해제 | 통과 | 동치에 가까움: 플래그가 선 항목은 `_free`가 실패한 경우뿐이라 도달 불가 |
| M2b 포기 뒤 `released` 해제하고 `_traces`에 등록(이중 해제) | 잡힘(5) | `test_capture_failure_paths[warm/guard/begin/...]` |
| M3 `_capture`의 `_prepare` 삭제 | 잡힘(2) | `test_capture_prepares_constants[full/bbagg]` |
| M4 `_trunk` 거부 삭제 | 잡힘(3) | `test_no_eager_graph_while_trace_live[full/agg/bbagg]` |
| M5 드라이버 라이브 창에서 그래프 호출 | 잡힘(4) | `test_happy_path`, `test_replay_mismatch_fails` 등 |
| M5b 드라이버 라이브 창에서 `to_device`(할당) | 잡힘(5) | `test_happy_path`, `test_interrupt_paths[release]` 등 |
| M19 드라이버 라이브 창에서 `run_stage` | 잡힘(2) | `test_happy_path[agg]`, `test_driver_source_contract` |
| M6 재생을 즉시 실행이 아닌 자기 자신과 비교 | 잡힘(1) | `test_replay_mismatch_fails` |
| M6b 첫 재생과의 비교 삭제 | 통과 | 중복 검사(모든 재생이 즉시 실행과 같으면 첫 재생과도 같음) |
| M7 판정을 float32 `pcc`로 | 잡힘(1) | `test_check_failure_stops_remaining_S` |
| M45 판정 줄에서 `pcc >= 0.99` 직접 사용 | 잡힘(1) | 같은 테스트 |
| M8 불일치 때 `_release_trace` 건너뜀 | 통과 | 정리의 `port.release()`가 해제하고 S 루프도 멈추므로 안전성은 같음(실패하면 다음 S가 없음) |
| M9 포기 시 입력 해제 삭제 | 잡힘(5) | `test_capture_failure_paths[...]` |
| M10 `end` 전에 등록(I3 위반) | 잡힘(18) | 다수 |
| M11 SIGINT 붙잡기 제거 | 잡힘(2) | `test_capture_failure_paths[begin]`, `test_release_trace_sigint_is_idempotent` |
| M12 `close_device`를 `release` 앞으로 | 통과 | 없음(발견 3) |
| M13 `all_ok`가 개수를 무시 | 통과 | 동치에 가까움: rc 0이면 개수가 이미 맞음 |
| M14 `repeat_identical` 검사 삭제 | 통과 | 없음(발견 2) |
| M15 `input_intact` 검사 삭제 | 통과 | 없음(발견 2) |
| M16 실패 뒤에도 S 루프 계속 | 잡힘(3) | `test_check_failure_stops_remaining_S` 등 |
| M17 `_capturing` 복원 삭제 | 잡힘(10) | `test_no_eager_graph_while_trace_live` 등 |
| M18 `trace_input_intact` 검사 삭제 | 통과 | 없음(발견 2) |
| M20 포기 시 `release_trace` 삭제 | 잡힘(6) | `test_capture_failure_paths[begin/graph/end_raises...]` |
| M21 트레이스가 있어도 워밍 실행 | 잡힘(3) | `test_full_graph_trace_ops_pinned`, `test_capture_prepares_constants` |
| M22 `trace_input_intact`를 엉뚱한 kind와 비교 | 통과 | 없음(발견 2, 골든이 0이라) |
| M23 `trace.captured`를 항상 참으로 | 통과 | 동치에 가까움: tid가 없으면 `_capture`가 예외를 냈음 |
| M24 sha 검사 삭제 | 잡힘(1) | `test_refusals[sha_mismatch]` |
| M25 자리 구현 허용 | 잡힘(1) | `test_refusals[placeholder]` |
| M26 거부 앞에서 `import ttnn` | 잡힘(10) | `test_refusals[...]` |
| M27 `_input_tiles`가 영구 입력을 해제 | 잡힘(36) | `test_subgraph_eager_shapes_and_leaks` 등 |
| M31 등록 뒤 `deliver()` 삭제 | 잡힘(2) | `test_capture_failure_paths[end]`, `test_interrupt_paths[end]` |
| M34 재생 창에 읽기 넣기 | 통과 | 없음(발견 4) |
| M35 `blocking=True` | 통과 | 없음(발견 4) |
| M36 재생 뒤 `synchronize_device` 삭제 | 통과 | 없음(발견 4) |
| M43 즉시 실행 창에 읽기 넣기 | 통과 | 없음(발견 4) |
| M41 캐시 참조를 `cache_04`로 고정 | 통과 | 없음(발견 5) |
| M42 `camera_and_register_tokens`를 엉뚱한 캐시에서 자르기 | 통과 | 없음(발견 5) |
| M44 입력의 `to_port_order` 생략 | 통과 | 없음(발견 5) |

- 잡힘 22, 통과 17. 통과 중 동치에 가깝다고 본 것은 M2, M6b, M8, M13, M23(5개)이고 나머지 12개(M12, M14, M15, M18, M22, M34, M35, M36, M43, M41, M42, M44)는 테스트 구멍으로 발견 2-5에 적었습니다.
- 클래스의 안전 변형(M1, M3, M4, M9, M10, M11, M17, M20, M21, M27, M31, M2b)은 모두 잡힙니다. 실제로 막아야 하는 것이 클래스 안에서 시험된다는 뜻입니다. 구멍은 드라이버의 판정/측정 층에 몰려 있습니다.
- 한계: 가짜에서 신호는 `raise_signal`로 동기 전달됩니다. "C 호출이 돌아온 뒤 저장 전" 틈은 가짜로 구분할 수 없습니다(편차 (1)을 설계 논리로만 평가함).

## 보드 개시 판단

- 보드를 열어도 됩니다(막힘 없음). 순서와 조건:
  - H0는 통과했습니다(전체 347, stage-1 33, `sha256sum` 접두사 `848c7e9a78d79fbd`).
  - 첫 실행 `p2_t1_agg_syn_s1`(`--graph agg --kind synthetic --S 1`)에서 볼 것: 캡처가 끝나는지(`capture.*`), `trace.captured`, `replay_identical`, `trace_input_intact`, `trace_bytes_per_bank`, `input_intact`(첫 `tilize_with_zero_padding` 결과의 증거), P-2 항목 2의 `pcc64` 값과의 일치.
  - rc 3이 나오고 오류가 `mark_corruptible`에서 나면 발견 10을 보십시오(장치 상태는 이미 정리됨).
  - 발견 1-5는 위 실행을 막지 않습니다. 단 발견 2-4는 넓히는 실행(T2, T4) 전에 고치는 것이 좋습니다. 이 도구의 판정 검사와 측정 창이 이후 수정에서 조용히 깨질 수 있기 때문입니다.
- 계획된 멈춤 조건은 설계 6절 그대로 유효합니다.

## 검증하지 못한 것과 이유

- 보드에서만 알 수 있는 것: 신호가 C++ 호출(`end_trace_capture`의 트레이스 버퍼 쓰기, `execute_trace` 뒤 동기화, `release_trace`) 안에 막혀 있을 때의 파이썬 처리 시점. 멈춘 호출이 돌아오지 않을 때 SIGTERM만 남는 것은 설계가 가정한 대로이며 확인할 수 없습니다. 용량 초과 외의 이유로 `end`가 예외를 낼 때 트레이스 상태, `begin`의 부분 실패, 두 번째 `release_trace`(발견 13, 14).
- 첫 실제 실행인 것들: fp32 RM 입력의 `tilize_with_zero_padding`(S>1, 689/677행), RM fp32 호스트에서 장치로의 `copy_host_to_device_tensor`(P-1은 TILE을 썼음), `mark_corruptible`, 트레이스 크기와 `TRACE` 영역의 실제 사용량, 실제 재생 시간.
- 가짜에서 증명되지 않는 것: C 호출이 돌아온 직후 처리기 교체 사이의 신호 틈(편차 (1)의 소스 수준 논증만).
- 읽지 않은 것: `_backbone`, `_aggregator`, `_block`, `_attention` 안쪽(이 검토는 트레이스 창과 드라이버에 한정). 설계가 "읽음"이라 적은 캡처 안 호스트 입출력 부재도 이번에 다시 읽지 않았습니다. 호스트 `numeric` 테스트는 공식 확인이며 정밀도 예측이 아닙니다.
- 지표 짝짓기와 시간 창은 호스트에서 코드를 읽고 실제 골든 로더 비교만 했습니다(발견 4, 5의 테스트 구멍 때문에 자동 보증은 없음).
- 변형 시험은 새 테스트 2개 파일만 대상으로 했습니다. 기존 테스트가 잡을 수 있는 변형이 있는지는 보지 않았습니다.

## 수정분 재검토 (8a504f9 → 작업 트리)

검증일: 2026-12-07. 대상: `git diff 8a504f9 -- models/ port/device/`(클래스 +8/-3, 드라이버 +8/-5, 테스트 두 파일). 보드와 실제 `ttnn`은 쓰지 않았고 변형은 스크래치 복사본에서만 돌렸습니다. `port/LOG.md`와 `port/results/P-2_device/events.log`를 뺀 추적 파일 중 바뀐 것은 위 네 개뿐입니다(`git diff --name-only`).

### 결과 요약

- 막힘 없음, 고칠 것 없음, 참고 2건. 이전 고칠 것 5건은 모두 해결되었습니다.
- 테스트: 전체 354 passed(272.4초). stage-1 구현 실행 33 passed, skip 0(111.6초). 전체 그래프 고정 해시/`trace_ops` 테스트 9개 통과(전체 실행에 포함).
- 이 작업 트리로 넓은 실행(S=1..4 두 입력, 이어서 `bbagg`)을 위해 보드를 열어도 됩니다.

### 1. 이전 발견 5건

| # | 상태 | 근거 |
| --- | --- | --- |
| 1 `_eager_warm` | 해결 | `ttnn_vggt_omega.py` `_eager_warm` 첫 문장이 `_refuse_eager_while_live()`이고 `_prepare`/`to_device`보다 앞입니다. 조건과 메시지는 이전 `_trunk`의 것과 같습니다. 테스트는 런치, 버퍼, `Stats.live()`, S별 상수, 살아 있는 트레이스가 거부 호출로 바뀌지 않음을 단언합니다. 변형 N2(거부를 `_prepare` 뒤로)가 `test_no_eager_graph_while_trace_live` 3개에 걸립니다 |
| 2 판정 검사 3개 | 해결 | 새 테스트 `test_eager_repeat_mismatch_fails`, `test_eager_input_changed_fails`, `test_trace_input_changed_fails`가 각각 M14, M15, M18을 잡고, M22는 `test_happy_path`/`test_reference_pairing`이 잡습니다 |
| 3 정리 순서 | 해결 | `_assert_cleanup`이 SEQ에서 `release`(SIG_IGN 상태)가 `close`(트레이스 없음)보다 앞임을 단언합니다. M12가 16개에 걸립니다 |
| 4 측정 창 | 해결 | `_assert_windows`가 창 순서를 단언합니다. M34, M35, M36, M43 모두 잡힘 |
| 5 지표 짝짓기/순서 | 해결 | `test_reference_pairing[agg|bbagg]`(patch_first, 행 의존 골든)와 `test_load_golden_matches_golden_driver[order]`. M41, M42, M44 모두 잡힘 |

### 2. 드라이버 델타

- 라이브 창 안의 새 문장은 `gd.write_json(out_path, report)` 두 곳(재생 루프 앞 한 번, 매 라운드 끝)과 결과 딕셔너리를 항목에 미리 붙이는 대입뿐입니다. `write_json`은 `open`/`json.dump`/`fsync`/`os.replace`이고 장치 API를 부르지 않습니다.
- 쓰기가 예외(예: 디스크 가득)를 내면 `_live_window`가 예외로 나가고 `run_S`의 안쪽 `finally`가 `_release_trace`를 실행합니다. 그 뒤 `except Exception`이 오류로 기록하고, 바깥 `finally`의 `write_json`이 다시 실패하면 예외가 `main`의 `except Exception`(rc 3)으로 올라가며 정리(SIG_IGN, `release`, `close_device`)가 실행됩니다. 트레이스는 해제되고 장치는 닫힙니다.
- 타이밍 문장은 8a504f9와 같습니다(diff에 타이밍 줄 변경 없음). 쓰기는 라운드의 모든 kind 루프가 끝난 뒤이고 다음 라운드 첫 업로드 `t0`보다 앞이라 업로드 창, 재생 창 모두 밖입니다. 변형 N1(재생 창 안), N1b(업로드 창 안)이 `test_happy_path`에 걸립니다.
- 정상 경로의 최종 JSON 내용은 같습니다(딕셔너리를 일찍 붙이고 제자리에서 채울 뿐이고 키 순서만 달라짐). `replay_identical_all`도 같은 객체입니다.

### 3. 클래스 델타

- 거부 조건과 메시지가 동일하고 `_trunk`와 `_eager_warm`만 부릅니다. 다른 흐름은 바뀌지 않았습니다. 전체 그래프 고정 테스트가 통과합니다.

### 4. 변형(작업 트리 기준 직접 재생성, 새 테스트 75개)

| 변형 | 결과 | 잡은 테스트 |
| --- | --- | --- |
| M12 `close_device`가 `release` 앞 | 잡힘(16) | `test_happy_path`, `test_interrupt_paths` 등 |
| M14 `repeat_identical` 검사 삭제 | 잡힘(1) | `test_eager_repeat_mismatch_fails` |
| M15 `input_intact` 삭제 | 잡힘(1) | `test_eager_input_changed_fails` |
| M18 `trace_input_intact` 삭제 | 잡힘(1) | `test_trace_input_changed_fails` |
| M22 엉뚱한 kind와 비교 | 잡힘(4) | `test_happy_path`, `test_reference_pairing` |
| M34 재생 창에 읽기 | 잡힘(2) | `test_happy_path[agg/bbagg]` |
| M35 `blocking=True` | 잡힘(2) | 같음 |
| M36 재생 뒤 sync 삭제 | 잡힘(2) | 같음 |
| M41 참조 고정 | 잡힘(2) | `test_reference_pairing` |
| M42 엉뚱한 캐시에서 자르기 | 잡힘(2) | 같음 |
| M43 즉시 실행 창에 읽기 | 잡힘(3) | `test_happy_path`, `test_eager_repeat_mismatch_fails` |
| M44 `to_port_order` 생략 | 잡힘(2) | `test_reference_pairing`, `test_load_golden_matches_golden_driver` |
| N1 `write_json`을 재생 창 안으로 | 잡힘(2) | `test_happy_path` |
| N1b `write_json`을 업로드 창 안으로 | 잡힘(2) | 같음 |
| N2 `_eager_warm`이 `_prepare` 뒤에 거부 | 잡힘(3) | `test_no_eager_graph_while_trace_live` |
| N3 첫 재생 앞 쓰기 삭제 | 잡힘(2) | `test_happy_path` |
| N4 라운드 사이 쓰기 삭제 | 잡힘(2) | 같음 |

17개 모두 잡혔습니다(이전 12개 통과가 0으로).

### 5. 새 테스트의 결합과 공허 통과

- 보조 함수는 정상 경로에서 실제로 돕니다. `test_happy_path`가 `_assert_cleanup()`과 `_assert_windows(n_eager=24, n_replays=12)`를 부르고, 두 함수가 먼저 개수(`len(eager)`, `len(replays)`)를 단언하므로 SEQ가 비어 있거나 스파이가 설치되지 않으면 실패합니다(공허 통과 불가). 위 변형이 같은 보조 함수로 실제로 실패하는 것이 그 증거입니다.
- 결합: 창 단언은 드라이버 함수 이름 `_eager_run`, `_live_window`와 `sys._getframe` 호출자 이름에 의존합니다. 이름을 바꾸면 테스트가 조용히 통과하지 않고 개수 단언으로 실패합니다. 안전한 방향의 결합이고 `참고`입니다(함수 이름 변경 시 상수 `WINDOWS`를 같이 고칠 것).

### 판정

- 막힘 0, 고칠 것 0, 참고 2(이름 결합, 그리고 라운드 끝 쓰기가 디스크 오류에서 rc 3으로 끝나는 것은 의도된 안전 방향). 보드를 열어도 됩니다.

### 검증하지 못한 것

- 보드에서만 아는 것은 앞 절과 같습니다. 첫 실행(agg, synthetic, S=1)이 보드에서 통과한 사실은 이 검토가 아니라 보고에 근거합니다.
