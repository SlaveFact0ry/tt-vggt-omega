# P-1 결과: 토큰 조립과 레지스터 단계

작성 2026-12-07. 결정(토큰 순서, 형태)과 보드 실행 네 번은 사용자의 것이고, 글은 사용자의 요청으로 에이전트가 하네스 JSON에서 옮겨 썼습니다(`port/LOG.md` 2026-12-07 18:29 항목).
표와 본문의 수치는 모두 아래 결과 JSON 네 개, `port/stage1/logs/events.log`, 실행 로그에서 스크립트로 뽑았습니다.

## 고른 것

- `TOKEN_ORDER`: `special_first`. `models/demos/vggt_omega/tt/omega_constants.py` 44행 `TOKEN_ORDER = SPECIAL_FIRST`를 그대로 둡니다. 사용자의 말은 "special_first로 가고 RESULT.md 써줘"입니다. 조율 세션이 이 순서를 권한 근거는 셋입니다(`port/LOG.md` 2026-12-07 18:29 항목). P-2·P-3의 기기 측정이 모두 이 순서였고(`port/results/P-2_device`, `P-3_device`의 실행 JSON 여섯 개의 `order`가 모두 `special_first`), 재생 시간 차이는 순전파 한 번에 1 ms 미만으로 봤으며(추론, 측정 절의 마지막 표: S = 4에서 0.777 ms), 포팅 단계의 목표는 정확도이지 최적화가 아닙니다.
- `_assemble` 경계: LN 출력을 받아 행만 옮깁니다. 최종 fp32 LayerNorm은 `_backbone`에 있습니다(2026-12-06 사용자 확정, `port/LOG.md` 18:53 항목 2번. 고를 것 없음).
- `assemble` 형태: 백본 패치 672행을 `ttnn.slice`(`pad_value=0.0`)로 잘라 특수 토큰 표 `port._consts(S)["special"]`(S, 17, 1024)과 `ttnn.concat(dim=1)`로 잇습니다. 순서는 `port.order`를 따릅니다([특수 | 패치]). 잘라 낸 패치 텐서는 concat 뒤 해제하고, 특수 표는 해제하지 않습니다.
- `register_stage` 형태: 특수 17행 slice → `port._reshape_owned`로 (1, S×17, 1024) → `port._block(..., rope=None, free_input=True)` → (S, 17, 1024)로 되돌림 → 패치 672행 slice와 concat(순서는 `port.order`). T-5 1b가 eager로 확인한 형태입니다(`port/stage1/STAGE1_HANDOFF.md` 4절).
- `prepare`: 없음(`return None`). 쓰는 상수는 특수 토큰 표 하나이고, `TtVggtOmega._prepare(S)`가 캡처 전에 `_consts(S)`로 만듭니다(`models/demos/vggt_omega/tt/ttnn_vggt_omega.py` 537-543줄).
- 구현 파일: `port/stage1/user_impl.py`, sha256 `848c7e9a78d79fbd…`. 마지막 수정 시각 18:20:48은 첫 보드 실행 시작(18:21:57)보다 앞섭니다. 실행 때의 해시는 기록되지 않았으므로(JSON `impl`에는 경로만 있음), 보드에서 돈 것이 이 내용이라는 것은 수정 시각에서 나온 추론입니다.
- 자리 구현과의 차이: `assemble`과 `register_stage`는 `models/demos/vggt_omega/tt/placeholder_stage1.py`의 두 함수와 docstring까지 같고, 다른 것은 `omega_constants`의 별칭(`consts.` → `K.`) 다섯 줄뿐입니다(`bb_patch_rows`, `agg_special_rows`, `agg_patch_rows`, `SPECIAL_FIRST` 두 곳). `K`는 틀(`port/stage1/user_impl_template.py`)의 import 줄이 정한 별칭입니다. 파일의 나머지(머리 docstring, import, `prepare`)는 틀과 같고(빈 줄 위치만 다름), 틀의 원래 자리 함수 둘(`NotImplementedError`)은 파일 끝에 주석으로 남아 있습니다.

## 측정

호스트 숫자 실행 테스트(`STAGE1_HANDOFF.md` 10절, 기본 경우 20개): 사용자의 첫 실행은 12개가 실패했습니다. 조율 세션의 안내("`consts.`를 `K.`로")가 `consts`의 치환으로 적용되어 44행의 `port._consts(S)`가 `port._K(S)`로 바뀐 것이 원인입니다(`port/LOG.md` 2026-12-07 18:29 항목). 그 한 줄을 되돌린 뒤 사용자가 `20 passed`를 보고했습니다. 조율 세션은 고친 파일과 바이트가 같은 사본으로 `20 passed in 44.50s`를, 에이전트는 이 문서를 쓰며 지금 파일(위 sha256)로 `20 passed in 45.59s`를 확인했습니다.

보드 실행은 모두 사용자가 `port/stage1/run_stage1.sh`(`owner=user`)로 돌렸습니다. 공통 조건은 `--kind real --impl user --trace`, S = 1, 2, 3, 4(기본), 재생 5회(기본), 레지스터 블록 2(기본)입니다. 시각은 2026-12-07 KST입니다. 프로그램 시작 → 끝과 한도는 `events.log`의 값이고, JSON `start` → `end`는 호스트 로드(골든, 모델)가 끝난 뒤부터 장치를 닫을 때까지입니다.

골든(`STAGE1_HANDOFF.md` 6절, `port/stage1/harness.py` 125-155줄): 조립은 입력 `bb_out_norm`, 기대값 `agg_tokens_in`이고, 레지스터 블록 2는 입력 `reg2_stage_in`, 기대값 `reg2_stage_out`입니다. upstream 순서로 저장된 것을 `omega_tables.to_port_order`로 실행의 순서로 바꿨습니다. 파일은 네 JSON의 `golden`대로 `golden/real/S1/fp32.pt`, `golden/real/S2/fp32.pt`, `golden/real/S3/fp32.pt`, `golden/real/S4/fp32.pt`입니다.

| 실행 | 하네스 인자 | 프로그램 시작 → 끝 | 한도 | 종료 코드 | JSON `start` → `end` | 결과 JSON |
| --- | --- | --- | --- | --- | --- | --- |
| `asm_sf` | `--stage assemble --kind real --impl user --trace --tag sf` | 18:21:57 → 18:22:11 (14 s) | 600 s | 0 | 18:22:06 → 18:22:09 | `port/stage1/logs/sf_assemble_user.json` |
| `reg_sf` | `--stage register --kind real --impl user --trace --tag sf` | 18:22:34 → 18:22:49 (14 s) | 900 s | 0 | 18:22:44 → 18:22:46 | `port/stage1/logs/sf_register_user.json` |
| `asm_pf` | `--stage assemble --kind real --impl user --trace --order patch_first --tag pf` | 18:22:55 → 18:23:09 (14 s) | 600 s | 0 | 18:23:04 → 18:23:06 | `port/stage1/logs/pf_assemble_user.json` |
| `reg_pf` | `--stage register --kind real --impl user --trace --order patch_first --tag pf` | 18:23:17 → 18:23:31 (14 s) | 900 s | 0 | 18:23:26 → 18:23:29 | `port/stage1/logs/pf_register_user.json` |

네 JSON 모두 `all_ok` true이고, 출력은 모든 S에서 (S, 689, 1024) FLOAT32 TILE입니다(`out_spec`). `stalls`도 넷 다 0이지만, 하네스가 시작할 때 상수로 적고 갱신하지 않는 값이라(`harness.py` 319줄) 멈춤이 없었다는 근거가 아닙니다. `knobs`는 넷이 같은 기본값입니다(`trace: multi`, `matmul: linear`, `large_softmax_n` 4000 등. 하네스는 `VGGT_FUSED_*`가 있으면 거부).

### 고른 순서: `special_first`

출처: 조립 행은 `port/stage1/logs/sf_assemble_user.json`, 레지스터 행은 `port/stage1/logs/sf_register_user.json`의 `per_S`.

| 단계 | S | eager ms | 재생 ms | PCC float32 / float64 | 비트 동일(조립) / 패치 행 동일(레지스터) | eager 반복 동일 | 입력 보존 | 캡처 | 재생 = eager |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 조립 | 1 | 0.324 | 0.222 | 1.0000191 / 1.0000000000 | True | True | True | True | True |
| 조립 | 2 | 0.358 | 0.290 | 1.0000522 / 1.0000000000 | True | True | True | True | True |
| 조립 | 3 | 0.432 | 0.376 | 1.0000920 / 1.0000000000 | True | True | True | True | True |
| 조립 | 4 | 0.514 | 0.463 | 1.0001387 / 1.0000000000 | True | True | True | True | True |
| 레지스터 (블록 2) | 1 | 2.625 | 0.542 | 1.0000456 / 0.9999999141 | True | True | True | True | True |
| 레지스터 (블록 2) | 2 | 2.726 | 0.684 | 1.0000894 / 0.9999998991 | True | True | True | True | True |
| 레지스터 (블록 2) | 3 | 1.791 | 0.754 | 1.0001647 / 0.9999999014 | True | True | True | True | True |
| 레지스터 (블록 2) | 4 | 1.965 | 0.885 | 1.0002239 / 0.9999998942 | True | True | True | True | True |

### 쟀지만 고르지 않은 순서: `patch_first`

출처: 조립 행은 `port/stage1/logs/pf_assemble_user.json`, 레지스터 행은 `port/stage1/logs/pf_register_user.json`의 `per_S`.

| 단계 | S | eager ms | 재생 ms | PCC float32 / float64 | 비트 동일(조립) / 패치 행 동일(레지스터) | eager 반복 동일 | 입력 보존 | 캡처 | 재생 = eager |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 조립 | 1 | 0.255 | 0.154 | 1.0000252 / 1.0000000000 | True | True | True | True | True |
| 조립 | 2 | 0.269 | 0.201 | 1.0000597 / 1.0000000000 | True | True | True | True | True |
| 조립 | 3 | 0.313 | 0.243 | 1.0000984 / 1.0000000000 | True | True | True | True | True |
| 조립 | 4 | 0.371 | 0.309 | 1.0001493 / 1.0000000000 | True | True | True | True | True |
| 레지스터 (블록 2) | 1 | 2.436 | 0.482 | 1.0000089 / 0.9999999141 | True | True | True | True | True |
| 레지스터 (블록 2) | 2 | 4.498 | 0.609 | 1.0000437 / 0.9999998991 | True | True | True | True | True |
| 레지스터 (블록 2) | 3 | 2.033 | 0.646 | 1.0000886 / 0.9999999014 | True | True | True | True | True |
| 레지스터 (블록 2) | 4 | 1.775 | 0.760 | 1.0001594 / 0.9999998942 | True | True | True | True | True |

- `eager ms`는 S마다 워밍업 1회 뒤 측정 3회의 최솟값(`eager_ms`)이고, `재생 ms`는 캡처 1회 뒤 `execute_trace` 5회의 최솟값(`replay_ms`)입니다. 회마다 앞뒤로 `synchronize_device`를 부르고, 출력 읽기(`to_torch`)는 시간 밖입니다(`port/stage1/harness.py` 170-186줄, 242-251줄). 회별 값은 `eager_ms_all`, `replay_ms_all`에 있습니다.
- `eager 반복 동일`은 eager 4회의 출력이 서로 비트 동일, `재생 = eager`는 재생 5회의 출력이 모두 eager 첫 출력과 비트 동일이라는 뜻입니다.
- PCC float32(`pcc`)는 16개 값이 모두 1보다 크게 읽힙니다(1.0000089~1.0002239). 기록만 하고, 판정은 float64 `pcc64`로 합니다. 조립의 합격 조건은 골든과 비트 동일이고(이때 `pcc64`는 1과 1.2e-14 안에서 같고 S = 1에서는 1보다 조금 큼), 레지스터는 `pcc64` 0.99999 이상과 패치 행 비트 동일입니다(`STAGE1_HANDOFF.md` 7절).
- 레지스터 출력은 골든과 비트 동일이 아닙니다(`bit_exact` False). `max_abs`는 S = 1 / 2 / 3 / 4에서 0.0318 / 0.0400 / 0.0368 / 0.0394이고 두 순서가 같습니다. 두 순서의 `pcc64` 차이는 최대 8.0e-15입니다(두 순서의 출력끼리 비트 비교는 하지 않았습니다).

### 두 순서의 재생 시간 차이

| `special_first` − `patch_first` (재생 ms) | S = 1 | S = 2 | S = 3 | S = 4 |
| --- | --- | --- | --- | --- |
| 조립 | 0.068 (31%) | 0.089 (31%) | 0.132 (35%) | 0.154 (33%) |
| 레지스터 (블록 2) | 0.060 (11%) | 0.075 (11%) | 0.108 (14%) | 0.125 (14%) |
| 순전파 한 번 추정: 조립 1 + 레지스터 5 (추론) | 0.368 | 0.466 | 0.672 | 0.777 |

괄호는 `special_first` 재생 시간에 대한 비율입니다. 모든 단계와 S에서 `patch_first`의 재생이 짧습니다. 마지막 행은 추론입니다. 블록 2만 쟀고, 레지스터 블록 다섯이 블록 2와 같은 차이를 낸다고 가정한 계산이며, 순서에 따라 함께 바뀌는 다른 곳(RoPE 표, 카메라 slice, 조밀 헤드 gather, `STAGE1_HANDOFF.md` 3절)과 전체 그래프 트레이스 안의 시간은 들어 있지 않습니다.

## 주의할 점

- 이 네 실행은 이 포트의 `assemble`이 보드에서 돈 첫 실행이고, 두 함수가 트레이스 캡처 안에서 돈 첫 실행입니다. P-2 2번은 골든 조립 토큰에서 시작해 조립이 돌지 않았고 실행이 모두 eager였으며(`port/results/P-2.md` 3줄), P-3은 골든 캐시 층을 넣어 두 함수 모두 돌지 않았습니다(`port/results/P-3.md` 3줄). T-5 1b의 레지스터 단계도 eager뿐이었습니다(`STAGE1_HANDOFF.md` 4절).
- 보드에서는 `--kind real`만 돌렸고 합성 입력은 돌리지 않았습니다. 사용자 구현이 합성 입력을 거친 것은 호스트 숫자 실행 테스트뿐입니다. 그 기본 경우는 두 순서 × 합성 S = 1·2, `special_first` 실제 S = 4, `TOKEN_ORDER` 합성 S = 1입니다(`models/tests/test_omega_graph_numeric.py` 99-104줄).
- 레지스터 단계는 블록 2만 따로 돌렸습니다. 블록 6, 9, 14, 20은 따로 돌리지 않았습니다. 같은 형태의 자리 구현은 P-2 2번에서 다섯 블록 모두 eager로 돌았습니다(`port/results/P-2.md` 240줄, `port/results/P-2_device/p2_r3_agg.json`).
- 이 형태는 `STAGE1_HANDOFF.md` 3절이 `special_first`에 대해 센 우회 경로를 그대로 가집니다. 순전파 한 번에 타일 경계 밖에서 시작하는 slice 6개(조립 `5:677` 1 + 레지스터 `17:689` 5)와 concat 축이 패딩된 concat 6개(조립 1 + 레지스터 5)입니다. 가짜 ttnn 드라이런에서 센 수이고 기기에서 잰 것이 아닙니다. 이번 실행은 그 가운데 조립 몫과 레지스터 블록 2 몫(각 slice 1, concat 1)만 돌렸습니다. `patch_first`는 같은 표에서 slice 우회 0, concat 우회 6입니다.
- 멈춤은 없었습니다. 근거는 `port/stage1/logs/events.log`입니다. 네 실행 모두 종료 코드 0이고 시작 14초 뒤에 끝났으며(한도 600 s, 900 s), 네 실행 줄에 `STALLED`, `ORPHANED` 표시와 `WARNING`이 없습니다. 잠금도 풀렸습니다. 네 실행 모두 감시 스크립트가 정상 경로로 잠금을 지운 뒤에만 쓰는 홈 경로 가리기 줄이 있고(`port/device/board_run.sh` 248-249줄), 지금 `port/BOARD.lock`이 없습니다. 실행 전 `tt-smi -s` 점검은 넷 다 통과했습니다(p150a, `dram_status` True). 보드 리셋은 하지 않았습니다(감시 스크립트는 리셋하지 않고, `events.log`와 `port/LOG.md`에 리셋 기록이 없음).
- 레지스터 실행의 eager 시간은 S에 대해 단조롭지 않습니다. S = 1 / 2 / 3 / 4에서 `special_first` 2.625 / 2.726 / 1.791 / 1.965 ms, `patch_first` 2.436 / 4.498 / 2.033 / 1.775 ms입니다. 원인은 살펴보지 않았습니다. `reg_pf` S = 4의 측정 3회는 2.986 / 1.775 / 1.786 ms로 첫 회가 튀었습니다(최솟값에는 들지 않음). 조립의 eager 시간과 네 실행의 재생 시간은 S에 따라 늘고, 재생 5회의 퍼짐은 최대 0.029 ms(`reg_pf` S = 2)입니다.
- 실행 로그(`port/stage1/logs/{asm_sf,reg_sf,asm_pf,reg_pf}.log`)의 경고는 `Unknown motherboard … falling back to bus_id as tray_id` 한 줄씩뿐이고, P-2·P-3의 기기 로그에도 있던 것입니다(`port/results/P-2.md` 119줄, 영향은 살펴보지 않음). 로그 머리의 `Initial ttnn.CONFIG`에 찍힌 `throw_exception_on_fallback=false`는 import 때의 초기값이고, 하네스는 import 바로 뒤에 True로 둡니다(`harness.py` 322-326줄). JIT 캐시는 넷 다 모두 적중했습니다(`asm_sf` 21/21, `reg_sf` 220/220, `asm_pf` 20/20, `reg_pf` 217/217).
- 이 실행들의 숫자 예측은 측정 전에 적지 않았습니다(`port/LOG.md` 2026-12-07 18:29 항목).
- 아직 모르는 것: (1) 두 함수가 전체 그래프 트레이스 안에서 다른 op와 한 캡처에 들어가 조립 1회, 레지스터 단계 5회로 돌 때의 동작(P-2 3번, P-4). (2) 출력의 타일 패딩 칸이 0인지. 하네스는 호스트로 읽어 패딩이 잘리므로 보지 못하고(`STAGE1_HANDOFF.md` 2절), 호스트 숫자 실행 테스트도 보지 않습니다(같은 문서 10절 "보지 않는 것", `port/LOG.md` 2026-12-06 18:53 항목 5번).

## 에이전트가 다음에 할 일

- `TtVggtOmega(..., stage1=<user module>)`로 자리 구현을 교체합니다(생성자 인자 하나, 모듈은 `port/stage1/user_impl.py`).
- P-2의 3번(집계기 전체 트레이스, 사용자 구현으로)과 P-4(통합).

## 검증

- 2026-12-07에 작성하지 않은 별도 에이전트가 검증했습니다(`port/results/P-1_verify.md`: 막힘 0, 고칠 것 3, 참고 4. 표 176칸 가운데 176칸, 본문 수치 26개 가운데 26개 일치).
- 검증 뒤 고친 곳(수치와 표는 그대로): 8행(권한 근거 둘 → 셋), 13행(실행 때 해시 없음, 추론 표시), 18행(첫 실패의 원인), 22행(골든 키와 파일, 새 줄), 31행(`stalls`는 상수라 근거 아님), 81행(호스트 테스트의 기본 경우), 84행(멈춤 없음의 근거를 `events.log`로 한정), 88행(타일 패딩 인용 위치), 이 절. 같은 검증자가 다시 봅니다.
- 수정분 재검증: 같은 검증자가 2026-12-07에 고친 곳을 다시 봤습니다. 막힘 0, 고칠 것 0, 참고 0이고 표 176칸과 본문 수치 26개는 그대로 맞습니다(`port/results/P-1_verify.md`의 "수정분 재검증" 절). 이 줄은 그 재검증 뒤에 조율 세션이 채웠습니다.
- 검증 뒤 수정, 재검증됨: `port/results/P-4_verify.md`의 '기계적 수정 둘' 절(2026-12-08). 수정은 P-4 결과 문서를 쓴 에이전트(2026-12-08): 12행의 클래스 줄 번호를 `512-518줄`에서 `537-543줄`로 고쳤습니다. 옛 번호는 `9fd0d74` 때의 `_prepare` 위치이고, 클래스가 그 뒤 바뀌어 지금(`b8b73f9`부터) `_prepare`는 537-543줄에 있습니다(`port/results/P-2_3.md` 10절 셋째 항목). 문장의 내용은 그대로입니다.
