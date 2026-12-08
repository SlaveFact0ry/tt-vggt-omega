# P-4 교차 재생 쌍 회차 검증

검증일: 2026-12-08. 대상: 작업 트리의 `port/device/e2e_driver.py`(970줄, sha256 `3579417c495ac0d6`, HEAD 대비 변경분)와 `models/tests/test_e2e_driver_host.py`(1598줄, sha256 `55f03d17775b5d1a`). 회차 이름은 "쌍 회차"(`CROSS_PAIR_SEQ`, `_cross_pair_plan`, `_cross_pair_round`, JSON `cross_pairs`)입니다. 보드는 열지 않았고 `tt-smi`, `board_run.sh`, 드라이버의 기기 실행도 하지 않았습니다. `~/tt-vggt`, `~/tt-metal`은 읽기만 했습니다. 저장소 파일은 이 문서 외에는 바꾸지 않았고(두 대상 파일의 sha256이 시작과 끝에서 같음), 변형과 이전 버전 비교는 스크래치 디렉터리의 복사본에서만 돌렸습니다. 변형 실행은 저장소를 심볼릭 링크로 비춘 트리에 드라이버와 테스트 파일의 복사본만 두고 돌렸습니다.

## 결과 요약

- 판단: 이 드라이버로 보드를 열어도 됩니다. 막힘은 없습니다. 아래를 소스와 실행으로 확인했습니다. (1) 순서 상수가 사용자의 순서와 글자 그대로 같고, 연속한 17개에서 16쌍이 4 x 4 전부입니다. (2) 실제 `TtVggtOmega.__call__`에서 17단계 모두 같은 연산(호스트 임베드, 호스트 텐서, 입력 복사, `execute_trace`, 읽기)만 하고, `_prepare`, eager 워밍, 재캡처, 해제 경로에 닿지 않습니다. (3) 건너뛰는 실행의 기존 필드와 종료 코드가 이전 드라이버와 같습니다(차이는 아래 표). (4) 비교 기준은 단계별 자기 케이스의 eager `fin0`입니다.
- 고칠 것 2건, 참고 7건입니다. 고칠 것은 둘 다 테스트의 구멍이고 드라이버 코드는 맞습니다. 보드 실행 전에 고치는 것이 좋습니다.
- 테스트: 77 passed(105.8초), 구현자의 보고와 같습니다.
- 변형 24개 중 20개를 잡았고 4개가 살아남았습니다. 살아남은 4개 가운데 2개(M10, M20)는 결과에 영향이 없는 동등 변형으로 판단하고, 2개(M06, M16)는 위의 고칠 것입니다(표 E).
- 가짜 장치(fake)가 보여 주는 것과 보드 실행만 보여 줄 수 있는 것은 G에 적었습니다.

## 발견 사항

| # | 등급 | 위치 | 무엇 | 왜 | 고칠 방법 |
| --- | --- | --- | --- | --- | --- |
| 1 | 고칠 것 | 테스트(변형 M06) | 쌍 회차가 네 출력 중 `camera_and_register_tokens`를 비교에서 빼도(`e2e_driver.py:657`을 세 출력 비교로 바꾼 변형) 77개가 모두 통과합니다. 가짜 장치의 주입(`pair_value`)은 네 출력을 모두 같은 양만큼 흔들고, 기준을 옮기는 테스트는 `pose_enc`만 옮깁니다(`test_cross_pair_reference_is_the_cases_eager_fin0`의 `move`) | "각 출력을 비트 비교"가 사용자 지시입니다. 지금 코드는 `_same4`로 넷을 모두 비교하므로 맞지만, 나중에 한 출력이 빠져도 테스트가 모릅니다. 보드 결과의 `identical`이 이 비교에서 나옵니다 | 출력마다 하나씩 흔드는 매개변수화 테스트(네 번) 또는 `_same4`가 네 출력 각각의 차이에서 False를 내는지 보는 단위 테스트 |
| 2 | 고칠 것 | `e2e_driver.py:655`, 테스트(변형 M16) | 쌍 회차에서 `_require_trace(port, S)`를 지워도 77개가 모두 통과합니다. 이 호출이 실제 클래스의 느린 경로(`_prepare`, 해제, 재캡처)로 들어가는 것을 막는 마지막 방어입니다(`ttnn_vggt_omega.py:1285-1299`) | CONTEX 10절(트레이스가 살아 있는 동안 eager 그래프 금지)이 막힘 기준입니다. 지금은 앞 단계(`_traced_case`의 `_require_trace`)가 먼저 실패해서 쌍 회차에 닿지 않으므로 도달하지는 못합니다(추론). 그래도 방어가 테스트로 고정돼 있지 않습니다. 소스 계약 테스트는 쌍 회차에 `_require_trace`가 있는지 보지 않습니다 | 소스 계약에 "`_cross_pair_round` 안에서 `_require_trace`가 `port(`보다 앞선다"를 추가하거나, 회차 시작 때 트레이스 하나를 빼 둔 상태에서 rc 3과 호출 없음을 단언하는 테스트 |
| 3 | 참고 | `e2e_driver.py:245`, `golden_driver.py:324-337` | `_same4`(`gd._same`)는 `torch.equal`입니다. NaN은 자기 자신과도 False라서 NaN 출력은 실패(안전한 쪽)입니다. 모양이 다르면 False입니다. 그러나 dtype이 달라도 값이 같으면 True이고(float32 대 float64, bf16 확인), `+0.0`과 `-0.0`도 같다고 봅니다. 실제 경로에서는 `_read`가 `.float()`를 거쳐 dtype이 항상 float32이므로 영향은 없습니다(추론) | "비트 비교"라는 말과 약간 다릅니다 | 없음. 필요하면 dtype 동일성도 단언 |
| 4 | 참고 | `e2e_driver.py:632-645`, 계획 | 지금 골든이 내는 종류는 `synthetic`, `real`, `real_tabletop`(S = 1, 2) 세 가지입니다. `real_indoor`는 골든이 없어서(`golden/incoming/real_indoor`만 있음) `--kind all`에 들어가지 않고, 이름으로 지정하면 거부됩니다. 의도한 실행 `--kind all --S 1,2,3,4`의 17단계 종류는 아래 C에 있습니다 | 브리프의 "네 종류"는 현재 세 종류입니다 | 없음 |
| 5 | 참고 | `e2e_driver.py:678-682` | 종류가 하나뿐인 실행(예: 나중에 `real_indoor` 하나)은 같은 S 연속 재생 4쌍이 모두 같은 입력입니다. JSON에는 `same_s_pairs: 4`, `same_s_pairs_distinct_input: 0`과 요약 로그의 `0/4`로 남지만, 한계를 설명하는 문장 필드는 없고 `status`는 그대로 `pass`입니다 | 같은 S, 같은 입력의 연속 재생은 "입력 복사가 안 된 낡은 입력"을 가려내지 못합니다 | 결과 문서에서 이 숫자를 함께 적으십시오. 코드는 정직하게 숫자를 냅니다 |
| 6 | 참고 | `e2e_driver.py:618-629` | `_cross_pair_plan`은 `kinds[S]`가 없는 S에서 `KeyError`가 납니다. 회차가 S 목록이 정확히 1..4일 때만 돌아서(640행) 도달하지 못합니다 | 방어가 건너뛰기 조건 하나에 기대고 있습니다 | 없음 |
| 7 | 참고 | `e2e_driver.py:936-938`, 변형 M10, M20 | `pairs_ok`와 단계 실패 시 `rc` 갱신(변형 M20)은 다른 곳과 겹칩니다. 쌍 회차가 돌았고 어느 단계가 다르면 `pr["status"]="fail"`이 `rc`를 1로 올리고(`e2e_driver.py:684-685`), 돌지 못한 경우는 `rc`가 0이 아닙니다. 그래서 `all_ok`가 `pairs_ok`를 빼도, 단계의 `rc` 갱신을 빼도 결과가 같습니다(동등 변형, 추론) | 이중 안전장치입니다 | 없음 |
| 8 | 참고 | `e2e_driver.py:740-741`, `phases_s` | `phases_s`에 `cross_pairs`가 건너뛴 실행에도 생깁니다(구현자가 밝힌 차이). 이 필드는 시간 기록이라 판정에 쓰이지 않습니다 | 기존 필드의 유일한 구조 차이입니다 | 없음 |
| 9 | 참고 | 저장소 `port/device/__pycache__` | 검증 도중(15:52:55) `port/device/__pycache__`가 생겼습니다(`e2e_driver`, `golden_driver`, `trace_driver`의 pyc). 내 실행은 모두 바이트코드를 끄고 돌렸고 복사 트리에서만 돌았으므로 내 것이 아니라고 봅니다(추론, 다른 에이전트의 테스트 실행으로 보임). `.gitignore`에 들어 있습니다 | 저장소에 흔적이 남아 있습니다 | 소유한 쪽이 지우십시오. 내가 만들지 않아서 지우지 않았습니다 |

## A. 지시와 브리프 대조

| 항목 | 판정 | 근거 |
| --- | --- | --- |
| 순서가 사용자 지시와 글자 그대로 같다 | 같음 | `e2e_driver.py:88`의 `(1, 1, 2, 2, 1, 3, 3, 1, 4, 4, 2, 3, 2, 4, 3, 4, 1)`, `port/LOG.md:1254`의 지시문과 대조. 테스트도 같은 값을 따로 적어 비교합니다(`PAIR_SEQ`, 소스 계약의 `e2e.CROSS_PAIR_SEQ == PAIR_SEQ`) |
| 16쌍이 4 x 4 전부 | 맞음 | 연속 쌍을 직접 계산하면 (1,1) (1,2) (2,2) (2,1) (1,3) (3,3) (3,1) (1,4) (4,4) (4,2) (2,3) (3,2) (2,4) (4,3) (3,4) (4,1)이고 정렬하면 16개 순서쌍 전부입니다. 드라이버는 상수가 아니라 돌아간 단계에서 센다(`e2e_driver.py:675-677`: `done`은 `identical`이 있는 단계, `pairs`는 `prev_S`가 있는 것) |
| 각 출력을 그 단계 (종류, S)의 eager 기준과 비트 비교 | 맞음 | `d = data[(kind, S)]`(647행), `_same4(fin, d["fin0"])`(657행). `fin0`은 eager 케이스가 `_finish`로 만든 것이고(`:376,389`) 이후 단계는 읽기만 합니다 |
| 비교가 빈 비교가 될 수 있는가 | 아님 | `fin`은 그 호출이 새로 읽은 것이고 `fin0`과 다른 객체입니다. 가짜 장치에서 직접 확인: 두 비교 대상의 `data_ptr`이 한 번도 같지 않았고(164회), `fin0`의 해시가 eager 직후와 쌍 회차 시작 때 10개 케이스 모두 같았습니다(`first_timed`, 원시 `raw0`, 이미지와 저장소 공유 없음). 실제 `ttnn.to_torch`가 새 호스트 버퍼를 주는지는 소스로 보지 못했습니다(추론: 장치 텐서의 읽기는 복사) |
| 빈 dict | 아님 | `gd._same`은 키 집합이 다르면 False입니다. `_same4`는 네 키를 꺼내므로 키가 없으면 `KeyError`가 나서 단계 오류(rc 3)입니다 |
| 같은 S 연속 재생에 다른 입력 | 종류가 둘 이상이면 맞음 | C의 계획 참조. 종류별 방문 횟수 n에 대해 `kinds[S][n % 종류 수]`(`:628`) |
| `_cross_s_round`/`cross_s` 불변 | 맞음 | diff에 없음. 이전 대 새 JSON의 `cross_s`가 값까지 같음 |
| S 목록이 정확히 1..4일 때만, 아니면 `skipped` | 맞음 | `ctx.S_list != list(gd.S_ALL)`(640행). `ctx.S_list`는 케이스가 있는 S(`select_cases`의 `S_list`, `:147`) |
| 단계 실패는 rc 1로 이어가고, 예외는 rc 3으로 멈춤 | 맞음 | `:655-672`. 테스트 `test_cross_pair_fault_at_one_step`, `test_cross_pair_round_stops_at_an_exception`. 변형 M08(예외 뒤 계속), M24(실패에서 멈춤)를 잡음 |
| 단계마다 JSON, 실행 중 단계가 재생 전에 디스크에 | 맞음 | 650-651행(재생 전), `finally`의 쓰기(667행). 테스트가 매 `execute_trace` 때의 디스크 상태를 봅니다(`pair_disk`). 변형 M11 잡음 |
| 살아 있는 창 안에서 `port(images)`와 `_require_trace`만 | 맞음 | 아래 B. 소스 계약이 `_cross_pair_round`를 `LIVE`에 넣고 시계, `synchronize_device` 없음을 단언 |
| 전체 통과 조건이 회차를 포함 | 맞음 | `:936-940`, 단 겹침(발견 7) |
| 시간 주장 없음 | 맞음 | 쌍 회차에 `perf_counter`와 시간 필드가 없고 테스트가 단언합니다 |
| KeyboardInterrupt | 맞음 | `:659-662`가 단계와 회차를 `interrupted`로 적고 다시 올립니다. `finally`가 JSON을 쓰고, `main`의 `except KeyboardInterrupt`(885행)가 rc 130을 정하고 정리(`synchronize_device`, `port.release()` 한 번, `close_device`)는 이전과 같은 `finally`입니다. 테스트 `cross_pair` 사건이 확인(트레이스 4개가 한 번씩 해제됨, 정리 순서) |

## B. 실제 클래스에서 17단계가 하는 일

`ttnn_vggt_omega.py:1274-1308` 기준입니다. `images`의 S로 `S not in self._traces`를 보는데, 네 트레이스(S = 1..4, 모두 `graph == "full"`)가 `warm`에서 잡혀 살아 있으므로 모든 단계에서 거짓입니다. 그래서 `ondemand` 해제(1286-1288행), 미워밍 해제와 재캡처(1289-1299행), `_capture`(1300행), `_prepare`는 어디서도 실행되지 않습니다. `__call__`이 `cfg.trace_mode == "off"`가 아닌 한 `_prepare`/`_graph` 줄(1278-1283)에도 닿지 않습니다. `_require_trace(port, S)`(`e2e_driver.py:471-476`)가 그 앞에서 한 번 더 `S in port._traces and graph == "full"`을 확인합니다.

17단계 모두 같은 연산입니다.

1. `host_embed(images)`: 호스트 torch만(기기 없음).
2. `host_input(tokens)`: `ttnn.from_torch`로 호스트 텐서(기기 할당 없음).
3. `ttnn.copy_host_to_device_tensor(host_in, tr["in"], cq_id=0)`: 그 S의 영구 입력에 복사.
4. `ttnn.execute_trace(device, tr["tid"], cq_id=0, blocking=False)`.
5. `_read(tr["outs"])`: 출력마다 `ttnn.to_torch(...)`(블로킹 읽기, 호스트로 복사 뒤 반환).
6. `_finish`: 호스트만.

S를 매번 바꾸는 것(1 -> 1, 1 -> 2, ... 4 -> 1)도, 마지막 단계 17(S = 1의 다섯 번째 재생)도 같은 6가지입니다. 이전 트레이스의 읽기가 블로킹이라 다른 S의 복사 전에 끝나 있습니다. 쌍 회차 자체는 `synchronize_device`, `to_device`, 해제 등 다른 기기 호출을 하지 않습니다(소스 계약, 호출 이름 검사). 실제 `ttnn`에서 S 전환이 겹치는 영구 입력을 건드리는지(설계 3.1.2의 우려)는 가짜 장치의 보수적 모델로만 검증했습니다(G).

## C. 의도한 실행의 계획

실제 `_cross_pair_plan`을 골든 매니페스트로 계산했습니다(`--kind all --S 1,2,3,4`, 케이스 10개, `S_list = [1, 2, 3, 4]`이므로 회차가 돕니다).

| 단계 | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S | 1 | 1 | 2 | 2 | 1 | 3 | 3 | 1 | 4 | 4 | 2 | 3 | 2 | 4 | 3 | 4 | 1 |
| 종류 | synthetic | real | synthetic | real | real_tabletop | synthetic | real | synthetic | synthetic | real | real_tabletop | synthetic | synthetic | synthetic | real | real | real |

같은 S 연속 4쌍(단계 0-1, 2-3, 5-6, 8-9)은 모두 종류가 달라서 `same_s_pairs_distinct_input`이 4/4입니다. `real_tabletop`은 S = 1, 2에만 있어서 S = 1의 세 번째 방문, S = 2의 세 번째 방문에서만 쓰입니다.

- `--kind real_tabletop --S 1,2,3,4`: 케이스 S가 1, 2뿐이라 `S_list = [1, 2]`가 되어 회차는 `skipped`입니다. 이것이 맞습니다. `warm`도 S = 1, 2만 캡처하므로 트레이스 넷이 살아 있는 조건이 없습니다. 테스트가 이 경우를 직접 돌립니다(`test_cross_pair_round_skipped_without_four_traces`).
- `--kind real_indoor --S 1,2,3,4`: 지금은 골든이 없어 거부됩니다. 골든이 들어와 S 1..4를 낸다면 종류가 하나라 17단계가 모두 그 종류이고 `same_s_pairs_distinct_input`은 0/4로 기록됩니다(발견 5).

## D. 이전 드라이버 대 새 드라이버의 JSON

방법: 이전 드라이버(`git show HEAD:...`)를 스크래치에 복사하고, 같은 테스트 하네스(`_main`, 가짜 장치, `driver_env`)에서 두 드라이버를 같은 인자로 돌렸습니다(`--instr 0`). 여섯 가지 인자 `--kind synthetic --S 1`, `--S 1,2`, `--S 1,2,3,4`, `--kind all --S 1,2,3,4`, `--kind all --S 1,2,3`, `--kind real_tabletop --S 1,2,3,4`. 모든 경우에서 두 쪽의 rc는 0, `exit_code`와 `all_ok`는 같았습니다(True).

기존 필드의 차이 전체:

| 필드 | 차이 | 성격 |
| --- | --- | --- |
| `phases_s.cross_pairs` | 새 항목(건너뛴 실행에도) | 구현자가 밝힌 차이. 시간 기록 |
| `cross_pairs` | 새 최상위 필드 | 건너뛴 실행은 `{status: skipped, reason}` |
| 시간 값(`*_ms`, `*_s`, `loadavg`, `start`, `end`, `ckpt.mtime`, `phases_s.*`) | 실행마다 다름 | 잡음 |
| `timing_valid` | 일부 실행에서 True/False | 부하(loadavg) 기반의 잡음. 코드 변경과 무관 |
| 경로(`argv`의 `--out`, `ckpt.path`, `eager[].golden`), `env.BOARD_LOCK_PID` | 실행마다 다름 | 임시 디렉터리와 PID |

`eager`, `warm`의 구조와 판정, `cases`의 판정과 지표, `cross_s`(값 포함), `mem`, `knobs`, `device` 등 나머지 기존 필드는 값까지 같았습니다. 건너뛰는 실행에서 요약 로그의 쌍 회차 줄은 나오지 않습니다(테스트가 단언). `--S 1,2,3,4`(건너뛰지 않음)는 새 회차가 돌아 `cross_pairs` 내용이 추가됩니다. 이 실행은 새 회차가 17번의 재생을 더 하는 점에서 의도된 변경입니다. 종료 코드의 판정은 같은 조건에서 같았습니다.

## E. 변형 표

복사 트리의 드라이버에 변형을 하나씩 넣고 `-x`로 돌렸습니다. 처음에는 쌍 회차와 관련된 부분 집합(`cross_pair`, `source_contract`, `happy_path`, `check_failures`, `skipped`, 28개)으로, 살아남은 것은 전체 77개로 다시 돌렸습니다.

| # | 변형 | 결과 | 잡은 테스트 |
| --- | --- | --- | --- |
| M01 | 순서의 11번째 원소 2 -> 3 | 잡음 | `test_happy_path_four_traces_absent_scene` |
| M02 | 순서의 마지막 1 -> 2 | 잡음 | `test_happy_path_four_traces_absent_scene` |
| M03 | 비교 기준을 `first_timed`로 | 잡음 | `test_cross_pair_reference_is_the_cases_eager_fin0[fin0]` |
| M04 | 비교 생략(항상 True) | 잡음 | `test_cross_pair_fault_at_one_step` |
| M05 | 자기 자신과 비교(`_same4(fin, fin)`) | 잡음 | `test_cross_pair_fault_at_one_step` |
| M06 | 네 출력 중 `camera_and_register_tokens`를 비교에서 뺌 | 살아남음(전체 77 passed) | 없음 (발견 1) |
| M07 | 회전 제거(항상 첫 종류) | 잡음 | `test_happy_path_four_traces_absent_scene` |
| M08 | 예외 뒤에도 계속 | 잡음 | `test_cross_pair_round_stops_at_an_exception[pair_raises]` |
| M09 | 건너뛰기 조건 제거 | 잡음 | `test_check_failures[...]`(추론: S 목록이 짧을 때 계획이 `KeyError`) |
| M10 | `all_ok`가 회차를 무시 | 살아남음(전체 77 passed) | 없음. 동등 변형으로 판단(발견 7) |
| M11 | 재생 전 JSON 쓰기 제거 | 잡음 | `test_happy_path_four_traces_absent_scene` |
| M12 | 회차 안에 `synchronize_device` 추가 | 잡음 | `test_happy_path_four_traces_absent_scene` |
| M13 | 회차 안에 `port._prepare(S)`(eager 호출) | 잡음 | `test_driver_source_contract`(허용 이름 검사) |
| M14 | `pairs_cover_4x4`를 상수 True로 | 잡음 | `test_cross_pair_round_stops_at_an_exception[pair_raises]` |
| M15 | `prev_S`를 갱신하지 않음 | 잡음 | `test_happy_path_four_traces_absent_scene` |
| M16 | 회차 안의 `_require_trace` 제거 | 살아남음(전체 77 passed) | 없음 (발견 2) |
| M17 | 건너뛴 회차가 rc 1 | 잡음 | `test_check_failures[pcc32_low_only]` |
| M18 | 기준이 그 S의 첫 종류의 `fin0`(다른 케이스) | 잡음 | `test_cross_pair_reference_is_the_cases_eager_fin0[fin0]` |
| M19 | 입력이 그 S의 첫 종류의 이미지(다른 케이스) | 잡음 | `test_happy_path_four_traces_absent_scene` |
| M20 | 틀린 단계가 `rc`를 올리지 않음 | 살아남음(전체 77 passed) | 없음. 동등 변형으로 판단(발견 7) |
| M21 | `same_s_pairs_distinct_input`을 `same_s_pairs`로 | 잡음 | `test_cross_pair_fault_at_one_step` |
| M22 | 인터럽트를 삼킴(다시 올리지 않음) | 잡음 | `test_cross_pair_round_stops_at_an_exception[cross_pair]` |
| M23 | `pairs_ok`가 단계 수 확인을 뺌 | 잡음 | `test_check_failures[eager_repeat]` |
| M24 | 틀린 단계에서 회차를 멈춤 | 잡음 | `test_cross_pair_fault_at_one_step` |

느슨해진 AST 규칙: `len`, `enumerate`, `zip`, `list`는 파이썬 내장이고 `ttnn`에는 이 이름의 기기 함수가 없습니다. 허용 집합이 이름 하나로 함수와 속성을 구분하지 않고(`_called_names`) 모든 `LIVE` 함수에 공통이라는 점은 있지만, 금지 호출을 가리는 이름은 아닙니다. 변형 M12(`synchronize_device` 개수 고정)와 M13(`_prepare`가 허용 이름에 없음)이 잡혔고, `getattr`, 별칭 변수 호출, `release_trace` 같은 이름은 허용 집합 밖이라 여전히 잡힙니다(추론, 소스로 확인). 규칙은 금지 호출을 계속 잡습니다.

## F. 호스트 비용

17번의 재생은 단계마다 `fin`(depth, depth_conf는 프레임당 약 0.7 MB씩 float32, 나머지는 작음)을 하나 만들고 다음 단계에서 바뀝니다. 이미지는 `data`에 이미 있어 복사하지 않습니다. 쌍 회차가 새로 오래 붙잡는 큰 텐서는 없습니다(`steps`에는 작은 dict만). S = 4에서도 합쳐 수십 MB 수준입니다(추론). JSON은 단계마다 전체를 다시 쓰지만 크기가 작습니다. `host_embed`는 단계마다 CPU 일입니다(시간 주장 없음).

## G. 가짜 장치가 보여 주는 것과 못 보여 주는 것

가짜 장치가 보여 주는 것:
- 순서, 17단계의 종류 선택, 비교 대상(자기 케이스의 `fin0`), 단계별 JSON 기록 순서, 실패와 예외와 SIGINT에서의 동작과 정리, 건너뛰기, 쌍 회차의 호출이 `port(images)`와 `_require_trace`뿐임, 보수적 재생 모델(다른 트레이스의 `execute_trace` 뒤에는 자기 입력을 다시 복사해야 하고 낡은 읽기는 0.25만큼 틀림)에서 17단계가 통과함.
- 실제 `TtVggtOmega` 클래스의 제어 흐름(`HookedPort`가 상속). 17단계에서 `_prepare`, `_eager_warm`, `_capture`가 쌍 회차 중에 불리지 않음은 `_assert_no_eager_after_first_capture`가 전체 실행에서 봅니다.

보드 실행만 보여 줄 수 있는 것:
- 네 트레이스가 살아 있을 때 S를 바꿔 가며 재생해도 영구 입력과 출력 버퍼가 서로 덮어쓰이지 않는지, 비트 일치가 실제로 나오는지(eager 대 트레이스 일치는 케이스별로 이미 보지만, 전환 순서에 따른 상태는 이 회차가 처음).
- 멈춤 여부(CONTEX 10절). 단계마다 JSON에 실행 중 단계가 남으므로, 멈추면 어느 전환에서 멈췄는지 알 수 있습니다.
- `ttnn.to_torch`가 호출마다 새 호스트 버퍼를 주는지(비교가 낡은 읽기에 기대지 않는지). 소스 읽기로는 복사라고 보지만 실행해 본 것은 아닙니다.
- 입력이 같은 S 연속 재생(한 종류일 때)에서 입력 복사가 실제로 되는지는 못 가립니다(발견 5).

확인하지 못한 것: 실제 `ttnn` 바인딩에서의 `to_torch` 동작, 실행 중 SIGINT 도중의 `release_trace` 안전성(P-4 검증 14번과 같은 한계), 다른 에이전트가 같은 시간에 돌린 테스트와의 부하 간섭(내 테스트 시간은 부하 영향을 받았을 수 있고, 판정에는 영향이 없음).

## H. 실행한 것

- 기준 테스트: `test_e2e_driver_host.py` 77 passed(105.8초). 저장소에서 한 번에 pytest 프로세스 하나씩만 돌렸습니다.
- 이전 대 새 JSON 비교 6쌍, 별칭 검사 1건(가짜 장치), 변형 24개(부분 집합 24회, 전체 4회).
- 두 대상 파일의 sha256은 시작과 끝에서 같았습니다(`3579417c495ac0d6...`, `55f03d17775b5d1a...`).

## 수정분 재검증

재검증일: 2026-12-08 16:50경(시각은 `date`로 읽음). 검토한 해시: 드라이버 `port/device/e2e_driver.py` sha256 `3579417c495ac0d6`(첫 검증과 같아 코드는 바뀌지 않았습니다), 테스트 `models/tests/test_e2e_driver_host.py` sha256 `f00e1672f8e28257`(1663줄, 첫 검증은 `55f03d17775b5d1a`, 1598줄). 중간 버전의 커밋이 없어서 바뀐 곳은 `git --no-optional-locks diff HEAD`와 첫 검증 때의 메모(테스트 이름과 변형 결과)로 가렸습니다. 새로 생긴 것은 테스트 둘, 가짜 포트의 사건 둘(`pair_<출력>`, `pair_drop`), 소스 계약의 한 단언입니다. 보드는 열지 않았고 저장소 파일은 이 문서만 바꿨습니다.

판단: 이 드라이버와 이 테스트 파일로 보드에 가도 됩니다. 새 막힘은 없습니다.

| 항목 | 결과 | 근거 |
| --- | --- | --- |
| 발견 1(M06, 한 출력이 비교에서 빠져도 통과) | 반영됨 | `test_cross_pair_compares_each_output`이 출력마다 한 케이스(4개)입니다. 가짜 포트가 `_finish` 뒤에 쌍 회차 단계 10의 그 출력 하나만 1e-3 옮깁니다(원시 읽기와 나머지 세 출력은 그대로). 테스트가 같은 S, 같은 종류의 단계 2 출력과 비교해 달라진 출력이 정확히 그 이름 하나뿐임을 단언하므로(비어 있지 않음) 주입이 한 출력에만 작용함을 테스트 자신이 확인합니다. 변형: `camera_and_register_tokens`(M06), `depth`(M26), `depth_conf`(M27)를 비교에서 뺀 것은 각자 자기 케이스(`...[camera_and_register_tokens]`, `[depth]`, `[depth_conf]`)가 잡았고, `pose_enc`(M25)는 기존의 기준 이동 테스트가 잡았습니다 |
| 발견 2(M16, 회차 안의 `_require_trace` 제거) | 반영됨 | 행동 테스트 `test_cross_pair_round_missing_trace_makes_no_call`: 단계 9 직후 S = 2 트레이스를 해제하고 단계 10(4 -> 2)에서 rc 3, 단계 오류 문구가 `_require_trace`의 것(`S=2: no live full-graph trace (live [1, 3, 4]); no call made`), 이후 `port(...)` 호출 없음, 재캡처 없음, 트레이스 한 번씩 해제를 단언합니다. 앞 단계의 방어는 이미 끝난 뒤(트레이스 단계 이후)에 해제하므로 쌍 회차 자신의 `_require_trace`에 닿습니다. 소스 계약의 AST 단언(`_require_trace(port, S)`가 `fin = port(d['images'])` 바로 앞 문장)도 따로 M16을 잡았습니다(`-k source_contract`만 돌려 확인). M16은 전체 파일에서 행동 테스트가 먼저 잡았습니다 |
| 이전에 잡던 변형이 살아남지 않았는가 | 확인함 | 같은 복사 트리 방식으로 M01, M03, M04, M08, M12, M13, M18, M19, M22를 새 테스트 파일에 다시 돌렸고 모두 이전과 같은 테스트가 잡았습니다. 새로 살아남은 변형은 없습니다. 이전 동등 변형(M10, M20)은 다시 돌리지 않았고 판단은 그대로입니다 |

테스트: 82 passed(119.7초, 첫 검증은 77개). 변형: 이번에 12개(M06, M16 전체 파일 포함) 재실행, 새 변형 3개(M25-M27, 출력 하나씩 제외) 추가. 살아남은 것은 동등 변형 M10, M20뿐입니다.

참고(막힘 아님): `_cross_s_round`(`e2e_driver.py:608`)에도 `port(...)` 앞의 `_require_trace`가 테스트로 고정돼 있지 않습니다. 이 코드는 이번 변경이 아니고 P-4 보드에서 이미 돌았으며, 같은 앞 방어(`_traced_case`)가 먼저 실패하므로 이번 변경의 막힘 사유로 보지 않습니다. 원하면 같은 AST 단언을 한 줄 더하면 됩니다.

수정 뒤 등급별 개수: 막힘 0, 고칠 것 0(2건 반영됨), 참고 8(기존 7건 + 위의 `_cross_s_round` 1건). 첫 검증에서 `port/device/__pycache__`(15:52)가 남아 있다고 적은 것은 그대로이며 건드리지 않았습니다.
