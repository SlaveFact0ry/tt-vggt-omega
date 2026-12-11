# OPT-0 `OPT-0.md` 검증

## A차: 1절과 2절

검증 2026-12-11 14:45 KST(`date`, `OPT-0.md` 수정 시각 14:38:10 뒤), 독립 검증자(에이전트, 문서와 도구를 쓰지 않음). 대상은 `port/results/OPT-0.md`(2,031줄)의 `## 1. 설정 덤프`(3~1769줄)와 `## 2. 자동 선택 경로`(1770~2031줄), 그리고 1절을 만든 `port/device/op_config_dump.py`(382줄)입니다. 3절은 아직 없어 보지 않았습니다. 보드, `port/device/board_run.sh`, 실제 `ttnn`은 쓰지 않았고 `~/tt-metal`과 `~/tt-vggt`는 읽기만 했습니다. 이 파일 말고 쓴 파일은 작업 폴더 `/tmp/claude-1000/s/718327949986/scratchpad`의 임시 스크립트와 출력뿐입니다.

### 방법(명령 그대로)

1. 1절 숫자는 도구를 쓰지 않고 표준 라이브러리 `csv`(`csv.field_size_limit(sys.maxsize)`)로 짠 임시 판독기(`chk.py`, `chk2.py`)로 다시 셌습니다. 역할은 가중치·바이어스 모양과 출력 dtype으로 제가 다시 골랐고, 프로그램은 `PROGRAM HASH`로 묶었습니다. 원시 CSV의 행 이음은 `csv_row`가 아니라 `GLOBAL CALL COUNT`와 `OP CODE`로 따로 찾아 맞췄습니다.
2. 도구 실행(문서 1.1절의 세 명령을 출력 폴더만 `.../scratchpad/v`로 바꿔 실행):

```
python3 port/device/op_config_dump.py port/profile/t4/report_S4 --compare 38 53 > .../v/a.md
python3 port/device/op_config_dump.py port/profile/t4/report_S4 --compare 16 38 > .../v/b.md
python3 port/device/op_config_dump.py port/profile/t1/report_S1 > .../v/c.md
```

3. 2절은 `git --no-optional-locks -C ~/tt-metal rev-parse --short=11 HEAD`, 같은 곳 `status --porcelain -- <2.1절의 17개 파일>`, 그리고 인용된 줄을 `awk 'NR>=a && NR<=b'`로 열어 읽었습니다. 모양별 산수는 `create_simple_matmul_program_config`, `get_per_core_factor`, `get_multi_dim_per_core_factor`, `get_matmul_subblock_params`, factory의 `num_blocks_y/x`를 파이썬으로 옮긴 `sim.py`에서 네 모양(frame, global, S = 1, backbone)과 `max_l1_space` 다섯 값(300,000 ~ 1,400,000 B)으로 돌렸습니다.
4. `python3 port/device/redact_paths.py --check port/results/OPT-0.md port/device/op_config_dump.py`(결과는 맨 아래).

### 결과 요약

막힘 0건, 고칠 것 1건, 참고 8건입니다. 다시 계산한 값은 아래 "다시 계산한 수"에 적었고 숫자 불일치는 0건입니다. 고칠 것 1건은 숫자가 아니라 구분 표시(계산/추론)입니다. 2절의 인용 줄과 분기 조건은 모두 소스와 맞았습니다.

| 심각도 | 번호 | 위치 | 한 줄 |
| --- | --- | --- | --- |
| 막힘 | 없음 | | 틀린 숫자도, 소스와 다른 인용도, 사용자가 뺀 제안·튜닝 문장도 찾지 못했습니다. |
| 고칠 것 | F1 | 2절 2.3.2절 표 7, 8, 11번 줄(1899, 1900, 1903줄) | 실행 시 값(`max_l1_space`)에 달린 결과(`per_core_factor` 8, `num_blocks` 3·4 / 11·4, `core_range` (4, 3) / (0, 0))를 조건 없이 "계산"으로 적었습니다. |
| 참고 | N1 | 1.6절, `op_config_dump.py` 머리말, `--compare` 표 머리글 | "Every field one row"가 사실이 아닙니다. 표에 없는 `ops_marked.csv` 열이 있습니다. |
| 참고 | N2 | 2.3.2절 끝 단락(1917줄) | "임시 스크립트에서 `max_l1_space = 500,000` B …"는 저장소에 없는 스크립트의 결과입니다(제가 다시 만들어 같은 값을 얻었습니다). |
| 참고 | N3 | 2.1절 둘째 명령 묶음 | 포트 쪽 커밋을 `5b5409a`로 적었는데 지금 HEAD는 `bb37f0b`입니다. |
| 참고 | N4 | 1.1절 | 인용한 명령 블록에 사슬 뒤의 `wc`, `sha256sum`, `diff`, `echo "exit $?"`가 없고, 줄이 `\`로 나뉘어 있습니다. |
| 참고 | N5 | 1.9절(1766줄) | "`~/tt-metal`의 소스를 읽지 않았습니다"가 같은 문서의 2절과 맞부딪혀 읽힙니다. |
| 참고 | N6 | 2.3.4절 끝 단락(1980줄), 2.5절 8번 | 배치 `B`와 "덮는 범위의 남는 타일(행 24 대 22 …)" 서술이 시간 차이의 설명처럼 읽힐 수 있습니다. |
| 참고 | N7 | `op_config_dump.py` `Folder.by_pid`, `programs()` | 프로그램의 모든 행을 한 덩어리로 세고 역할 일치 여부를 확인하지 않습니다. 이 자료에서는 모든 행이 일치합니다. |
| 참고 | N8 | 1.1절 | 문서에 작업 폴더 경로(`/tmp/claude-1000/s/718327949986/scratchpad/opt0`)가 들어 있습니다. |

## 1절 확인

### 1.2 셈한 행, 호출 수, 코어 수, kernel 시간

- 행 선택: `ops_marked.csv`의 모든 행(S = 4 2,954, S = 1 2,044)이라는 문장은 맞습니다. 원시 CSV에서 마지막 `P5_FWD_BEGIN_3_marked`(S = 4는 8868행)와 `END`(11981행) 사이의 `OP TYPE != signpost` 행을 직접 세면 2,954와 2,044입니다. `profile_report.py` 머리말 18~20줄("the last one if several")과 40~41줄(RISC별 열을 쓰지 않음)을 읽었고, `report.json`의 `selected_forward`는 `P5_FWD_BEGIN_3_marked`, `rule`은 "the last P5_FWD_*_marked pair in the CSV"입니다. P-5 0.2절의 sha256 일곱 값(문서 1.2절 표의 여섯 파일 포함 앞 16자)이 모두 맞습니다.
- 도구 파일의 줄 수(382), 바이트(18,404), sha256 앞 16자(`50856b0983e3ea01`)와 세 출력의 줄·바이트·sha256 앞 16자(898 / 95,165 / `395c2d091fba3f8f`, 898 / 95,133 / `a987df4337929b8f`, 751 / 70,827 / `de9d82db661b93b1`)가 모두 맞습니다.
- 역할 규칙으로 제가 고른 행은 네 역할 모두 backbone 24, frame 24, global 19, register 5(역할마다 72개 단계 인스턴스)이고 `shape_status`는 288행 모두 `confirmed`, `graph_call`은 모두 `linear`입니다. 역할별 프로그램 번호와 `PROGRAM HASH`가 문서의 번호와 같습니다.
- 프로그램 28개(S = 4 16, S = 1 12)의 호출 수, CORE COUNT, kernel 최솟값·중앙값·최댓값·평균을 다시 셌고 문서 1.5절 표와 모두 같습니다. fc2는 S = 4 16·38·53·72와 S = 1 16·38·53을 모두 포함하며, fc1·qkv·proj는 열 여섯 프로그램을 더 봤습니다(요청은 여섯 이상). S = 1 38의 단계별 줄(frame 24, global 19)의 최솟값·중앙값은 보지 않았고 `(all)` 줄만 맞췄습니다. `programs.csv`의 `kernel_ns_mean`·`min`·`max`·`core_count_*`는 S = 4 16·38·53·72와 S = 1 16·38·53에서 같습니다.
- 행렬곱 행 수는 S = 4 606, S = 1 495(`op_kind_map.csv` `rows_in_marked_forward`와 같음). `MinimalMatmulDeviceOperation`은 0행입니다. 규칙에 걸리지 않은 행렬곱 가운데 가중치 마지막 두 차원에 1024, 3072, 4096이 있는 것은 S = 4 프로그램 100(1행), 101(1행), 131(8행), 132(8행), S = 1 75, 76, 105(2행), 106(2행)로 1.4절 표와 같습니다. 1024 → 1024 linear가 헤드에 없다는 문장도 맞습니다.

### 1.3 RISC별 열

- 원시 CSV에 `DEVICE BRISC/NCRISC/TRISC0/TRISC1/TRISC2/ERISC KERNEL DURATION [ns]`가 있고(0부터 센 열 25~30), `ops_marked.csv`에는 없으며(134열 = 107 − 6 + 33), 문서가 이름 댄 원시 CSV는 `report.json` `inputs.csv.path`와 같은 파일이고 sha256이 맞습니다.
- 행 이음 `csv_row`: 제 독립 이음(`GLOBAL CALL COUNT`와 `OP CODE`로 원시 행을 찾아 `PROGRAM HASH`와 kernel 시간을 비교)에서 불일치 0(S = 4 2,954행, S = 1 2,044행). `csv_row`로 이은 것과도 불일치 0입니다. 여러 행(OP CODE, GLOBAL CALL COUNT, PROGRAM HASH)을 눈으로 대조한 것은 이 전수 비교로 대신했습니다.
- 두 fc2 프로그램(S = 4 38, 53)의 BRISC, NCRISC, TRISC0~2 최솟값·중앙값·최댓값(30개 값)을 원시 CSV에서 직접 구해 1.6절 표와 비교했고 같습니다. 같은 열의 나머지(S = 4 16·72 포함 프로그램 28개 × 여섯 열, 곧 kernel 시간 열과 RISC 다섯 열의 "최솟값 / 중앙값 / 최댓값 (행 수)" 문자열 168개)가 문서 본문에 글자 그대로 들어 있습니다(불일치 0). ERISC는 모든 행이 비어 있습니다. 네 역할 288행에서 BRISC~TRISC2 값이 모두 있고 `DEVICE KERNEL DURATION PER CORE MIN/MAX/AVG`, CB 대기, DISPATCH, NOC·DRAM·ETH 열이 비어 있다는 표(1.3절)도 맞습니다. S = 1의 같은 표는 S = 4 표와 글자까지 같습니다(`diff` 출력 없음).

### 1.4 역할 규칙

- 규칙이 고르는 행은 정확히 288행/S입니다(위). 문서가 말하는 모호함(같은 모양과 dtype의 linear가 블록 밖에 있으면 같은 역할로 잡힘, 규칙에 걸리지 않은 행렬곱 목록, 다른 노브·다른 S에서는 확인하지 않음)은 사실이고 과장이 없습니다. 이 자료에서는 역할 네 개의 weight 모양이 서로 겹치지 않아 첫 일치가 우연히 가려지는 일이 없습니다.
- 소스 줄: `ttnn_vggt_omega.py` 414(`qkv_b`), 546~564(`_linear`), 595·599, 643·652, 665, 669가 문서가 말하는 문장 그대로입니다.

### 1.5 과제 글과의 대조

- `macs` 11,559,501,824 = 4 × 689 × 4096 × 1024 = 2756 × 4096 × 1024, 38과 53 같음. `macs_padded` 11,811,160,064(4 × 704 …)와 11,676,942,336(2784 …), backbone `macs` 11,358,175,232(4 × 677 …)를 손으로 맞췄습니다.
- backbone은 677행이고 frame은 689행이라는 지적, 88코어(16·38 모두 24행 전부 88), 110코어(53, 19행 전부 110)와 `AVAILABLE WORKER CORE COUNT` 110이 맞습니다. 평균 515,970.333(16)과 516,284.125(38)는 ms 소수 셋째 자리로 0.516, 53의 평균 309,458.316은 0.309입니다. 문서가 "0.310은 P-5 3.4절 표 2의 `mean ms/call` 0.3095를 다시 반올림한 값으로 보입니다(추론)"라고 적은 것은 `P-5.md` 575줄(3.4절 표 2, 항목 17)의 0.3095와 맞고 추론 표시도 정직합니다.
- "kernel 설정은 같다": `compute_kernel_config` 여섯 필드, `MATH FIDELITY`, `COMPUTE KERNEL SOURCE`는 같고 `COMPUTE KERNEL HASH`는 다르다는 문장이 맞습니다.

### 1.6 ATTRIBUTES와 나란히 놓은 표

- 프로그램 38(24행)과 53(19행)의 `ATTRIBUTES`는 각각 한 가지 글뿐입니다. 제가 CSV에서 뽑은 글이 문서에 인용된 글과 글자 그대로 같습니다(38은 문서에 8번, 53은 2번 나옵니다). 두 글의 차이는 `program_config`의 `out_block_h`(3 / 9)와 `per_core_M`(3 / 9) 둘뿐이고, 열쇠 순서도 같습니다.
- 1.6절 표(106줄)를 줄마다 파싱해 "값이 다르면 ≠, 같으면 빈칸"을 확인했습니다. 어긋난 줄 0입니다(시간 줄은 행 수 괄호를 뺀 최솟값 / 중앙값 / 최댓값으로 비교). 표 아래 요약 목록(`≠`가 붙은 설정 필드, 같은 필드, 계산값, 시간 열)도 표와 맞습니다. 16대 38 비교(`b.md`)에서 `≠`가 붙은 줄을 직접 뽑아 문서 1.6절 마지막 단락과 맞췄고 `PM BANDWIDTH`만 같고 나머지 시간 줄(PM IDEAL, PM COMPUTE 포함)이 다릅니다.
- 도구 출력과 문서: 세 출력의 모든 비어 있지 않은 줄(제목 줄 제외)이 문서 1절에 들어 있습니다(빠진 줄 0). 1.7·1.8절은 도구 출력의 역할별 부분과 줄 단위로 같고(제목 줄 제외, 안내 문장 한 줄씩만 문서가 더함), 1.6절 표는 `a.md`의 "Side by side" 표 121줄과 같은 순서로 이어져 있습니다. 소절 제목으로 바꾼 줄은 줄마다 대조하지 않았습니다.

### 도구 코드를 읽은 결과

- 머리말이 말하는 것을 코드가 합니다: 모든 행을 읽고(필터 없음), 원시 CSV의 sha256과 네 열 이음을 확인해 어긋나면 `SystemExit`, `ATTRIBUTES` 쌍이 글을 다시 이루지 못하면 `ValueError`, 중앙값은 `statistics.median`, 파일을 쓰지 않습니다. `RE_TIME`이 ns·% 열을, `RE_STAMP`가 TS·CYCLE 열을 가립니다.
- 행을 조용히 버리거나 엉뚱한 프로그램에 붙이는 길은 찾지 못했습니다. 시간 값이 빈 행은 통계에서 빠지지만 괄호 안 행 수에 나타납니다. 역할이 없는 행렬곱은 "규칙에 걸리지 않은 행" 표로 드러납니다(N7은 아래).

## 2절 확인

### 커밋과 파일

- `rev-parse --short=11 HEAD`는 `8b98410e730`, 전체 해시 `8b98410e730bb504fea43a88609756e34821d91d`이고 2.1절의 17개 파일 `status --porcelain`은 빈 출력, 종료 상태 0입니다. `~/tt-metal`에는 쓰지 않았습니다. 포트 쪽 파일 `models/demos/vggt_omega/tt/ttnn_vggt_omega.py`, `omega_tables.py`도 `status`가 비어 있고 `programs.csv` 둘의 sha256 앞 16자(`92ec47bc20bf9c06`, `947f287b3ce3cfe8`)가 맞습니다.

### 인용 줄

- 분기 조건과 필드 산수에 쓰인 인용은 전부 열어 읽었습니다: `matmul_program_config.cpp` 28~43(`is_narrow_shape`), 45~71, 73~186, 974~1010, 913~967, 1013~1094, 1096~1343 전체(1117, 1125~1143, 1146~1166, 1168~1181, 1185~1229, 1235~1237, 1263, 1289~1340), `matmul.cpp` 27~40, 139~215, 217~363, 414~452, `matmul_device_operation.cpp` 2095~2123, 2127~2160, 2201~2209, 2374~2384, 2736~2855, `matmul_program_config_types.hpp` 25~38과 106~128, `matmul_utilities.cpp` 18~64, 66~77, 79~85, `.hpp` 23, 95~125, factory `.cpp` 98, 154, 160, 194~200, 267~270, 275~341(310, 311 포함), 448~453, 486~491, 1141~1146, 3392~3529. 모두 문서가 말하는 내용과 같습니다.
- 표본으로 열어 본 나머지: `matmul_nanobind.cpp` 824~898(`linear` 기본값 `transpose_a/b = false`, `program_config = None`, `core_grid = None`), `ttnn/ttnn/operations/matmul.py` 109~112, factory `.hpp` 14~46과 `mesh_device_operation_adapter.hpp` 517~532, `shape.hpp` 12~18, `tt_backend_api_types.hpp` 137~139(bf16 2048 B, fp32 4096 B), `compute_kernel_config.cpp` 70~75, `dev_mem_map.h` 33(`MEM_L1_SIZE` 1536 × 1024), 2.4절의 함수 시작 줄(230, 320, 427, 631, 900, 495~504, 544~546, 560~566, 567~569, 582~590, 749, 827), 포트 쪽 190~196, 264~272, 416~419, 643~647, 663~670, 678~692, 711~726, `omega_tables.py` 285~288, 298~299, 345~348, `port/LOG.md` 388줄. 어긋난 줄 0입니다. 2.3.4절의 "옛 경로 `create_program_mcast_in0_in1`(1571-)과 1733~1734줄의 `num_blocks_y/x`"도 맞습니다.

### 호출 경로와 조건 순서

- `ttnn.linear`(`matmul_nanobind.cpp` 824) → C++ `linear`(`matmul.cpp` 414) → `bound_matmul` → 223/230/239의 세 검사(해당 없음) → `create_matmul_attributes`(`program_config` 비어 있음) → `get_program_config`(수동 전치 판단용) → `get_post_process_bias`(문서 2.2절 8번의 따라가기와 같고 `post_process_bias = false`) → `ttnn::prim::matmul`의 2836 분기 → `get_program_config` → 1020 반환 없음 → `generate_matmul_program_config`(926 샤딩, 942 `core_grid`는 둘 다 해당 없음) → `create_simple_matmul_program_config` 순서로 제가 직접 따라갔습니다. 문서가 건너뛴 앞 분기를 찾지 못했습니다. `create_simple_matmul_program_config` 안에서도 1237(1D in0), 1263(1D in1)이 1289보다 앞이고 문서의 표(2.3.2절 18, 19번)가 그 순서입니다. 2749~2755줄의 `increase_fidelity`와 `are_inputs_32F`는 사용자 `compute_kernel_config`가 없을 때의 기본값에만 쓰이는데, 덤프의 `compute_kernel_config`가 사용자 설정과 같다는 점은 문서 2.5절 8번이 확인하지 못했다고 적었습니다. 이 점은 맞는 정직한 표시입니다.

### 모양별 산수와 88 / 110

- 문서의 표 2.3.1~2.3.4를 제 `sim.py`로 다시 계산했습니다. frame과 backbone(`Mt` 22, 배치 4), S = 1(`Mt` 22, 배치 1), global(`Mt` 87, 배치 1) 모두 `in0_block_w` 1, `per_core_M` 3 / 3 / 3 / 9, `per_core_N` 3, `out_block_h/w` 3·3 / 9·3, 부분블록 (3, 1), 코어 격자 11 × 8 = 88 / 11 × 10 = 110으로 문서 표와 `programs.csv`의 `program_config`·`core_count_min/max`(t4 16, 38, 53, t1 38)가 같습니다. `get_multi_dim_per_core_factor`의 첫 검사 추정 크기 86,016 B와 221,184 B, `get_per_core_factor`의 1,867,776 B와 540,672 B, `num_blocks_y` 8 / 10, `num_blocks_x` 11, `in1_mcast_num_dests` 7 / 9, `MtKt` 2816 / 11136, `last_per_core_M` 1 / 6, 덮는 타일 24·33 / 90·33도 손으로 맞췄습니다.
- 88과 110의 차이가 factory 194줄의 `num_blocks_y`(8 대 10)에서 나오고 `per_core_M`(`div_up(Mt, 10)`)과 `Mt`에 달렸다는 서술과 "배치 4는 `per_core_M`과 코어 수에 들어가지 않는다"는 서술이 코드와 맞습니다. 2.3.2절 끝 단락의 "`max_l1_space = 500,000` B로 `f = 4`가 되어도 최종 config가 같다"도 `sim.py`로 다시 만들어 맞았습니다(300,000 ~ 1,400,000 B 모든 값에서 최종 config 같음).

### 구분(사실 / 계산 / 추론)

- 사실로 적은 항목(포트 코드, `matmul.cpp`, `matmul_device_operation.cpp`, factory 구조)은 모두 파일:줄에서 읽은 것입니다. 추론 표시한 여섯 항목(격자 11 × 10, `max_l1_space`, 메모리 배치, 랭크, `CORE COUNT`의 뜻, 프로그램 생성 연결)은 코드만으로는 정해지지 않는 것이 맞고, 사실로 적었으나 추론인 항목은 F1을 빼고 찾지 못했습니다. 2.3.2절 2~4번의 "사실(값은 덤프…)"은 값이 덤프에서 온다고 그 줄에 적었고 추론 3이 받습니다.

### 타지 않은 분기

- 2.4절의 항목은 진입 조건이 소스와 맞습니다(1140~1143의 `is_wide`/`is_tall`, 1164~1166, 1187~1211, 1237, 1263, 1289, 1300의 `else`쪽, 1301~1304의 `transpose_mcast` 쪽 식, 1342, `get_matmul_program_config`, `create_matmul_program_config`의 갈래). 줄 번호도 맞았습니다.

## 발견

### F1 (고칠 것) 2.3.2절 7, 8, 11번 줄의 `max_l1_space` 의존

7번 `get_per_core_factor` 결과 8, 8번 `num_blocks_y/x`(frame 3·4, global 11·4), 11번 `core_range`(frame (4, 3), global (0, 0))는 `get_max_l1_space`(실행 시 L1 상태, 2.5절 추론 2)에 달린 값입니다. 7번 줄의 "구분" 칸만 `max_l1_space`를 가리키고 8, 11번은 "계산"뿐입니다. 2.5절 추론 2도 위쪽 한계(1,867,776 B보다 작음)만 말하고 8번 값이 나오려면 `max_l1_space`가 540,672 B보다 커야 한다는 아래쪽 조건을 적지 않았습니다. `sim.py`에서 `max_l1_space`를 500,000 B로 두면 `per_core_factor`가 4가 되어 `num_blocks_y/x`가 frame 6·8, global 22·8로 달라지고, global의 `core_range`는 여전히 (0, 0)이지만 frame은 (8, 6)이 됩니다(최종 config는 같음). 문서가 이 사실을 2.3.2절 끝 단락에 적었으므로 틀린 서술은 아니고, 표의 칸에 조건을 표시하면 됩니다. 이 값들이 최종 config에 영향이 없다는 결론은 맞습니다.

### 참고

- N1 1.6절과 도구 머리글("Every field one row")은 사실과 다릅니다. `ops_marked.csv`에는 표에 나오지 않는 열이 있습니다: `stage_instance`, `shape_source`, `pair_basis`, `graph_inputs`, `graph_outputs`, `shape_note`, `same_hash_earlier`, `hash_first`, `bytes_moved`, `bytes_moved_padded`, 그리고 `macs_csv`·`macs_padded_csv` 등 `_csv`로 끝나는 계산 열 여덟 개. 38과 53 사이에서 값이 다른 것은 `macs_padded_csv`와 `graph_inputs`(모양, 이미 같은 정보가 표에 있음)이고 나머지는 같거나 비어 있습니다. 그래서 결론이 바뀌지 않습니다. "필드"를 "도구가 고른 필드"라고 적으면 됩니다.
- N2 2.3.2절 끝 단락의 "임시 스크립트" 결과는 저장소에서 다시 만들 수 없습니다(커밋하지 않음). 이 검증에서 같은 결과를 얻었습니다.
- N3 2.1절은 포트 쪽 커밋을 `5b5409a`라 적었는데 검증 시점 HEAD는 `bb37f0b`(14:36:25, `e2e_driver.py`와 `port/LOG.md` 등)입니다. `OPT-0.md`의 수정 시각(14:38:10)이 그 뒤입니다. 읽은 두 포트 파일은 두 커밋 사이에 바뀌지 않았고(`diff --stat`에 나오지 않음, `status` 빈 출력) 서술은 맞습니다. 쓸 때 HEAD였던 것을 적은 것으로 보입니다.
- N4 1.1절은 "한 줄의 `&&` 사슬"이라 하면서 블록은 줄바꿈과 `\`로 나뉘고 사슬 뒤의 검증 명령은 빠져 있습니다. 문서가 뒤 명령의 존재를 글로 적었으므로 숨긴 것은 없습니다.
- N5 1.9절의 "program_config가 ttnn 안에서 어떻게 골라졌는지는 보지 않았습니다. `~/tt-metal`의 소스를 읽지 않았습니다"는 1절 한정이지만, 같은 문서 2절이 바로 그 소스를 읽었으므로 "이 절에서는"을 붙이면 헷갈리지 않습니다(절 제목은 "이 절에서 하지 않은 것"입니다).
- N6 2.3.4절 끝 단락("읽은 범위의 factory 코드에서 `B`가 쓰이는 곳은 …")과 2.5절 8번("덮는 범위의 남는 타일 …")은 사실과 미확인을 구분해 적었고 제안도 시간 설명도 없습니다. 다만 frame의 배치 4와 남는 타일 수를 앞세운 점이 읽는 사람에게 차이의 원인을 암시할 수 있습니다. 사용자가 뺀 "왜 한쪽이 느린가"에 해당하는 문장은 아니라고 판단했습니다. 지시를 더 엄격히 읽으면 이 두 군데만 담담한 목록으로 낮출 수 있습니다.
- N7 `op_config_dump.py`는 프로그램 번호(`program_id`)로 묶은 모든 행을 한 프로그램으로 셉니다. 역할에 걸리지 않는 행이 같은 `program_id`에 섞여도 단언이 없습니다. 이 자료에서는 프로그램마다 호출 수가 역할 일치 행 수와 같습니다(S = 1 38의 43 = 24 + 19 포함). 표 머리 문장이 "역할이 같은 행"이라고 말하지는 않으므로 거짓은 아닙니다.
- N8 문서 1.1절이 작업 폴더의 세션 경로를 적었습니다. `redact_paths.py`는 통과하며 홈 경로·로그인·호스트는 아닙니다.

### 제안·튜닝·원인 설명 문장

`OPT-0.md` 1·2절 전체와 도구 머리말을 읽고 "빠르·느리·원인·이유·제안·권장·튜닝·유리·병목" 등으로 줄마다 훑었습니다. program_config 값을 제안하거나, 어떤 설정을 쓰라거나, 한 프로그램이 왜 느린지 설명하는 문장은 없습니다. 1.9절, 2절 머리, 2.5절이 "제안하지 않았다"를 밝히고 있습니다. 경계에 있는 문장은 N6 두 군데뿐이고 막힘이 아닙니다. "다른 격자이면 … 값과 코어 수가 달라집니다"(2.5절 1번)는 값의 의존을 말할 뿐 제안이 아닙니다.

### 인용한 명령, 출처 이름, 공개 위생

- 1.1절 세 명령은 제가 같은 명령(출력 위치만 다름)을 돌려 출력의 줄·바이트·sha256이 문서의 값과 같았습니다. 2.1절 명령(`git ... rev-parse`, `status --porcelain`)은 그대로 돌려 같은 결과를 얻었습니다.
- 숫자마다 파일 이름이 있는지: 1.5절 과제 글 대조표는 "S = 4 표와 1.6절 표"라고 출처 절을 적고, 2절은 `programs.csv` 두 파일을 머리에서 이름 댔습니다. 빠진 곳을 찾지 못했습니다.
- `python3 port/device/redact_paths.py --check port/results/OPT-0.md port/device/op_config_dump.py` 결과는 맨 아래에 적었습니다.

## 다시 계산한 수

- 프로그램 28개 × (호출 수, CORE COUNT, 최솟값, 중앙값, 최댓값, 평균) = 168개 값을 원자료에서 다시 셌고 문서와 불일치 0.
- 프로그램 28개 × 여섯 시간 열(kernel과 RISC 다섯)의 "최솟값 / 중앙값 / 최댓값 (행 수)" 168개 문자열(숫자 672개)이 문서 본문에 있는지 확인, 불일치 0. 이 가운데 fc2 38·53의 RISC 값 30개는 원시 CSV 값과 1.6절 표를 따로 대조했습니다.
- 행 이음 2,954 + 2,044행 × 네 열 이음 확인, 불일치 0. 규칙이 고르는 행 288 + 288, 매칭 안 된 행렬곱 표 16행, 행렬곱 행 수 606 / 495, 신호 행 구간 2개와 행 수 2개, `programs.csv` 값 28개 안팎, 도구 출력 파일 3개의 줄·바이트·sha256 9개, 입력 파일 sha256 7개, 1.6절 표 106줄의 `≠` 표시, `ATTRIBUTES` 글 2개(필드 17쌍씩), `macs` 계열 4개, 0.516 / 0.309 반올림 3개.
- 2절: 모양 네 개 × 약 30개 파생 값(표 2.3.1~2.3.4)을 `sim.py`와 손으로 다시 계산, 불일치 0. 열어 본 파일:줄 인용은 약 110개이고 어긋난 것 0.
- 합쳐 숫자 약 1,100개를 다시 계산했고 불일치 0, 서술·구분의 문제는 F1 한 건입니다.

## 확인하지 못한 것

- 1.7·1.8절의 fc1, qkv, proj와 fc2 16·72의 `ATTRIBUTES` 원문과 필드 표는 도구 출력과 줄 단위로 같은 것만 확인했고, 글자마다 CSV와 대조한 것은 S = 4 38과 53뿐입니다(요청 범위). 단, 프로그램 28개의 시간 값은 CSV에서 다시 셌습니다.
- S = 1 38의 단계별(frame, global) 최솟값·중앙값·평균과 1.7·1.8절의 소절 제목 줄 변환은 보지 않았습니다.
- 도구의 `parse_attributes`가 만드는 필드 분해는 두 프로그램의 `ATTRIBUTES` 글에 대해서만 맞춰 봤습니다. 문서 1.2절이 말하는 "행렬곱 행 전부에서 이 나누기가 원문으로 다시 이어짐"(S = 4 606행, S = 1 495행)은 도구가 매 실행에서 검사하는 항목이라 따로 되풀이하지 않았습니다.
- 커널 소스(reader, writer, compute)와 `launch`, `init_device_compute_kernel_config`, `ttnn::bind_function` 래퍼, 프로파일러 코드(`CORE COUNT`의 의미)는 읽지 않았습니다. 문서 2.5절이 같은 것을 확인하지 못했다고 적었으므로 경계가 맞다는 것까지만 봤습니다.
- 실제 `max_l1_space`와 장치 격자 값(보드에서만 확인 가능)은 검증하지 못했습니다. 덤프와 `port/LOG.md` 388줄이 11 × 10을 뒷받침한다는 것만 읽었습니다.
- P-5 문서의 다른 절, 3절(아직 없음)은 이 차의 범위가 아닙니다.

## 공개 위생 확인

```
python3 port/device/redact_paths.py --check port/results/OPT-0.md port/device/op_config_dump.py port/results/OPT-0_verify.md
note: board ids: 17 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked
0 of 3 file(s) name the home path, login, host or a board id
```

`OPT-0.md`와 `op_config_dump.py` 둘만 검사해도 0건입니다(앞서 같은 출력 `0 of 2 file(s)`).

## B차: 1·2절의 수정분, 3절, 4절

검증 2026-12-11 19시대 KST(`port/LOG.md`의 19:26 항목이 마지막인 시점, HEAD `c2bbc14`), 독립 검증자(에이전트, 문서를 쓰지 않았고 A차 검증자와도 별개). 대상은 `port/results/OPT-0.md`(2,697줄, 미추적 파일)입니다: A차 뒤 고친 1절과 2절의 수정분, 새로 쓴 3절(3.1~3.5)과 4절, 맨 위 상태 단락. 보드, `port/device/board_run.sh`, 실제 `ttnn`은 쓰지 않았고 `~/tt-metal`과 `~/tt-vggt`는 읽기만 했습니다(`git --no-optional-locks`). pytest는 돌리지 않았습니다(쓰는 파이썬에 pytest 모듈이 없어 수집도 되지 않았습니다). 이 파일 말고 쓴 파일은 세션 작업 폴더의 `opt0_vB` 아래 임시 파일뿐입니다.

### 방법(명령 그대로)

1. 1절 도구 출력 다시 만들기(1.1절의 세 명령을 출력 폴더만 임시 폴더로 바꿔 실행. 둘째로 1.1절의 한 줄 사슬 전체를 문서에서 뽑아 `<임시 폴더>`만 바꿔 실행):

```
python3 port/device/op_config_dump.py port/profile/t4/report_S4 --compare 38 53 > t4_38_53.md
python3 port/device/op_config_dump.py port/profile/t4/report_S4 --compare 16 38 > t4_16_38.md
python3 port/device/op_config_dump.py port/profile/t1/report_S1 > t1.md
wc -l -c *.md; sha256sum *.md; sha256sum port/device/op_config_dump.py; wc -lc port/device/op_config_dump.py
```

   그 뒤 세 출력의 모든 비어 있지 않은 줄(제목 줄 제외)이 `OPT-0.md`에 줄 그대로 있는지, 그리고 `OPT-0.md`의 1.5~1.8절(252~1790줄)에서 도구 출력에 없는 줄이 무엇인지 파이썬(`-I`)으로 대조했습니다.
2. 2절: `~/tt-metal`에서 `rev-parse --short=11 HEAD`, 2.1절의 17개 파일 `status --porcelain`, `matmul_program_config.cpp` 28~71, 1112~1182, 1285~1345줄, `matmul_utilities.cpp` 15~90줄, `matmul_utilities.hpp` 23줄을 `awk 'NR>=a && NR<=b'`로 열었고, `get_estimated_size_of_cbs`의 식에 `per_core_factor` 16, 8, 4와 `get_multi_dim`의 (3, 3, 1), (9, 3, 1)을 넣어 540,672 / 1,867,776 / 172,032 / 86,016 / 221,184 B를 손으로 다시 계산했습니다. 포트 쪽은 `git --no-optional-locks show 3b3f799:models/demos/vggt_omega/tt/ttnn_vggt_omega.py`와 `5b5409a:` 판을 임시 파일로 받아 인용된 모든 줄을 열었습니다.
3. 3.1절: `git --no-optional-locks show 3b3f799 --stat`, `--numstat`, 같은 커밋의 파일 sha256(`sha256sum`), 파일의 149~172, 197~232, 143~148줄 등과 `models/tests/test_omega_graph_dryrun.py`의 335~345, 400~510줄을 읽었고, `git --no-optional-locks diff --stat 3b3f799 HEAD -- <포트 쪽 파일>`로 이후 변경 없음을 확인했습니다. `omega_constants.py`, `port/stage1/user_impl.py` 61줄, `port/device/e2e_driver.py` 918줄, `grep -n ProgramConfig models/demos/vggt_omega/tt/*.py`, `grep -c program_config port/device/e2e_driver.py port/device/golden_driver.py`도 직접 돌렸습니다.
4. 3.2절: 문서의 비교 스크립트(3.2.3절)를 글자 그대로 돌려 출력이 같은지 보았고, 그 밖에 `port/results/OPT-0_device/opt0_before1.json`, `opt0_before2.json`, `opt0_after1.json`에서 `python3 -I`로 64자 해시 48개(경우 4 × 출력 4 × 실행 3)를 표의 앞 16자와 줄마다 대조, `dtype`·`shape`, `pcc64` 최소값과 그 출력 이름, `e2e_ms`, `loadavg`, `git.head`, `git.dirty_tracked`, `knobs`, `device`, `scenes`, `timing_valid`, `trace_eq_eager_finished`, `repeat_identical`, `exit_code`, `all_ok`, `interrupted`를 읽었고, `events.log`의 `lock taken`, `program exit`, `tt-smi -s ok` 줄을 문서와 줄 단위로(`lock taken` 9줄은 글자 그대로) 대조했습니다. `port/device/e2e_driver.py`의 58~62, 85, 277~289, 419, 560~586줄, `golden_driver.py` 77줄, `git --no-optional-locks show bb37f0b --numstat`, `git --no-optional-locks show 83e77b3 --stat`을 읽었습니다.
5. 3.3절: `git --no-optional-locks show 83e77b3:port/device/op_bench.py`와 `c2bbc14:`, 같은 두 커밋의 `models/tests/test_op_bench_host.py`를 임시 파일로 받아 sha256(앞 16자)과 줄 수를 세고, 문서가 인용한 줄(docstring 1~106줄, 코드 125~163, 189~262, 300~360, 374~416, 428~655줄, 테스트 489~525줄)을 모두 열었습니다. `git --no-optional-locks diff 83e77b3 c2bbc14 -- port/device/op_bench.py`와 `show c2bbc14 --stat --numstat`를 직접 읽었습니다. 세 JSON(`port/device/op_bench_configs/p5_auto_*.json`)은 `port/profile/t4/report_S4/programs.csv`(`program_id` 38, 53)와 `port/profile/t1/report_S1/programs.csv`(38)의 `attributes` 글에서 `program_config(...)`의 열두 필드를 정규식으로 뽑아 값마다(격자, 여섯 정수, `transpose_mcast`, `fuse_batch`, `fused_activation`, `allowed_worker_cores`) 견주었고 `program_hash`와 `program_id`가 `source` 글에 있는지, sha256 앞 16자도 보았습니다.
6. 3.4절: 문서의 계산 명령(3.4.2절)을 글자 그대로 돌려 출력이 같은지 보았고, 여섯 JSON(`opt0_b1_1x4x689_auto` … `opt0_b6_1x1x689_cfg`)에서 `times_ms` 200개, `min_ms`, `median_ms`, `host_return_median_ms`, `warm`, `program_config`(캐시 항목, `auto_equals_config`, `how_obtained`, `used`와 파일의 `fields`와 `constructed.fields_readback`의 `==`), `checks`, `accuracy` 두 기준, `tensors`, `device`, `git`, `loadavg`, `timing_valid`, `exit_code`를 읽었습니다. P-5 평균·최솟값·중앙값은 `programs.csv`와 문서 1.5절 표와 견주었습니다. 여섯 `board_run.sh` 명령은 `port/LOG.md`의 19:26 항목과 문자열 포함으로 대조했습니다. 로그의 `warning` 줄은 `grep -ci warning`으로 셌습니다. P-5 쪽 인용은 `port/results/P-5.md`의 `grep -n`으로, `profile_driver.py` 1줄과 86줄을 열어 확인했습니다.
7. 3.5절과 3.2.5절: `port/LOG.md`의 14:36, 15:10, 19:08, 19:09, 19:16, 19:19, 19:26 항목을 읽고 문서의 예측 표와 `==`로 견주었습니다. 문서의 `>` 인용 줄(3.1, 3.3.7 포함)이 `port/LOG.md`에 글자 그대로 들어 있는지 파이썬으로 확인했고, 3절의 큰따옴표 인용을 `port/LOG.md`, `port/results/P-5.md`, `op_bench.py`에서 찾았습니다.
8. 전체: 제안·튜닝·원인 설명 단어를 `grep -n`으로 훑고(권장, 추천, 유리, 병목, 최적, 개선, 빠르, 느리, 원인, 이유, 때문 등) 1.5절 이후를 줄마다 읽었습니다. 홈 경로·`/tmp/`·세션 폴더 이름·메인보드 이름에 대한 `grep -n`와 `python3 port/device/redact_paths.py --check port/results/OPT-0.md port/device/op_config_dump.py port/results/OPT-0_verify.md`(결과는 맨 아래).

### 결과 요약

막힘 0건, 고칠 것 1건, 참고 10건입니다. 숫자 불일치는 0건입니다. 고칠 것 1건은 "출력(그대로)"이라고 적은 인용의 줄 순서입니다. 1·2절의 수정분은 A차 항목을 모두 반영했고(아래 표), 3절과 4절의 값은 모두 원자료와 맞았습니다. 3절이 설정값을 제안하거나 시간 차이의 원인을 설명하는 문장은 찾지 못했습니다.

| 심각도 | 번호 | 위치 | 한 줄 |
| --- | --- | --- | --- |
| 막힘 | 없음 | | 틀린 숫자도, 소스와 다른 인용도, 지시가 뺀 제안·튜닝·원인 설명도, 추출한 값처럼 적은 식별 후보도 찾지 못했습니다. |
| 고칠 것 | F1 | 1.1절 55~56줄 | "출력(그대로)"의 `grep -n` 두 줄이 명령이 내는 순서와 반대입니다. |
| 참고 | N1 | 1.6절 339줄 | A차의 "다른 열은 `macs_padded_csv`와 `graph_inputs`뿐"이 불완전한 것을 그대로 옮겼습니다(결론은 안 바뀜). |
| 참고 | N2 | 3.3절 머리(2311줄) | `op_bench.py` 42줄, 테스트 163줄은 `--stat`의 합이고 `--numstat`이 아닙니다(3.1절은 구분해 적음). |
| 참고 | N3 | 3.3.3절(2378줄) | "460-468"의 468줄은 `warm["first_call_s"]`이고 호출 넷은 460~467입니다. |
| 참고 | N4 | 3.3.5절 | "`fields`는 그 클래스 생성자의 모든 키워드를 요구"는 도구의 표(`CONFIG_CLASSES` 155~163)가 한 말이고 실제 ttnn 생성자와는 대조되지 않았습니다. |
| 참고 | N5 | 4.2절 2689줄 | "`~/tt-metal`, `~/tt-vggt`를 고치지 않음"의 근거로 2.1절의 `status`를 들었는데 그것은 17개 파일만 덮습니다. |
| 참고 | N6 | 3.1절(2100, 2132~2140줄) | 키를 빼면 자동 선택이 유지된다는 설명과 사용 예의 `release()` 뒤 새 인스턴스 안내는 통로의 사용법입니다(값 제안 아님, 경계). |
| 참고 | N7 | 문서 밖 | `port/results/OPT-0_device/opt0_b*.log` 여섯에 tt-metal의 메인보드 이름 경고 줄이 있습니다(문서는 이름을 적지 않음). |
| 참고 | N8 | 4절 | 3시간 예산 150% 초과와 멈춤·재개(`port/LOG.md` 19:00, 19:01)는 문서 어디에도 없습니다(지시가 요구한 항목은 아님). |
| 참고 | N9 | 3.3절 머리(2318줄), 3.1절(2150줄) | 테스트 개수 39 / 56은 다시 세지 못했습니다(20개는 맞음). |
| 참고 | N10 | 맨 위(3줄), 4.3절 | 상태 문장은 B차 뒤 갱신해야 하고, 갱신과 고친 곳은 재검증 대상입니다. |

### A차 항목이 어떻게 처리되었나

| A차 | 처리 | 확인 |
| --- | --- | --- |
| F1(2.3.2절 7, 8, 11번) | 반영 | 7, 8, 11, 20(앞 항), 22번의 "구분" 칸이 "가정 아래의 계산"이고 가정은 `540,672 B < max_l1_space ≤ 1,867,776 B`입니다. 2.5절 추론 2도 위쪽과 아래쪽 조건을 모두 적고 아래쪽(540,672 B 초과)은 코드로도 덤프로도 확인하지 못했다고 적었습니다. 제가 다시 도출한 값: `get_per_core_factor`(`matmul_program_config.cpp` 45~71, 66~67이 `size < max_l1_space` 검사)가 `get_estimated_size_of_cbs`(`matmul_utilities.cpp` 18~64)를 `in0_block_w = 2`(1117줄)로 부릅니다. `MCAST_INPUT_BUFFERING_DEPTH` 2(`.hpp` 23), in0·in1·out·bias 타일 2048 B, interm 4096 B이므로 f = 16: 131,072 + 131,072 + 524,288 + 1,048,576 + 32,768 = **1,867,776 B**, f = 8: 65,536 + 65,536 + 131,072 + 262,144 + 16,384 = **540,672 B**, f = 4: 32,768 + 32,768 + 32,768 + 65,536 + 8,192 = 172,032 B. 모두 문서와 같습니다. f = 4일 때 `num_blocks_y/x`는 (a)(c)(d) 21/4 + 1 = 6, 31/4 + 1 = 8, (b) 86/4 + 1 = 22, 8, `core_range`는 (8, 6)과 (0, 0)으로 문서와 같습니다. 8 / `(4, 3)`은 f = 8에서 (22 − 1)/8 + 1 = 3, (32 − 1)/8 + 1 = 4, global 11·4와 (0, 0)(11 > 10)입니다. |
| N1(1.6절 "Every field one row") | 반영 | 1.6절 325~339줄이 표가 덮는 여섯 묶음과 표에 없는 26열(`ops_marked.csv` 134열 중 `profile_report.py`가 더한 33열 가운데 표에 나오는 11열을 뺀 22열 + 시각 네 열)을 이름까지 적었습니다. 제가 두 CSV의 머리글에서 다시 센 결과가 같습니다(134 = 107 − 6 + 33, 표에 나오는 추가 열 `stage`, `program_id`, `shape_status`, `graph_call`과 계산 열 일곱). 다만 N1(이 표 아래 참고)을 보십시오. |
| N2(임시 스크립트) | 한 줄 설명 | 2.3.2절 끝 단락이 "저장소에 넣지 않음"과 A차의 재현(300,000~1,400,000 B)을 적습니다. |
| N3(`ttnn_vggt_omega.py` 줄 번호) | 반영 | 2절이 인용하는 줄을 `3b3f799` 파일에서 모두 열었습니다(아래 표). 1.4절의 595, 643, 599, 652, 665, 669, 546~564, 414줄은 "커밋 `5b5409a`의 파일"이라고 적었고(167줄), 그 판에서 모두 문장대로 맞으며 `5b5409a`와 `bb37f0b` 사이에 이 파일은 바뀌지 않았습니다(`git diff --stat` 빈 출력). `omega_tables.py`도 `5b5409a`~`3b3f799` 사이 변경 없음(빈 출력), `3b3f799`~`83e77b3`(포트 쪽 파일, 테스트, 드라이버, `port/stage1/`)도 빈 출력이고 `c2bbc14` 지금도 `ttnn_vggt_omega.py`는 같습니다. |
| N4(1.1절 명령 블록) | 반영(F1 하나 남음) | 한 줄 사슬을 문서에서 그대로 뽑아 `<임시 폴더>`만 바꿔 돌렸습니다. `wc`(898 95165 / 898 95133 / 751 70827), `sha256sum` 앞 16자(`395c2d091fba3f8f`, `a987df4337929b8f`, `de9d82db661b93b1`), `772c772`, `exit 0`이 문서와 같습니다. 어긋남은 `grep -n`의 두 줄 순서입니다(F1). 처음 사슬의 원문을 찾지 못했다는 설명은 정직합니다. |
| N5(1.9절) | 반영 | 1.9절의 해당 줄이 "이 절(1절)에서는 … 2절이 읽어 적었습니다(검증 A차 N5)"로 고쳐졌습니다. |
| N6(배치와 남는 타일) | 한 줄 설명 | 2.3.4절 끝에 "이 단락과 2.5절 8번은 … 시간 차이를 설명하지 않습니다(검증 A차 N6)"가 있습니다. 문장의 사실(`B`가 쓰이는 곳 154, 160, 452~453, 490줄, 22 대 24 등)은 그대로 맞습니다. |
| N7(도구가 역할 불일치를 검사하지 않음) | 한 줄 설명 | 1.4절 171줄에 적혔고, 이 두 CSV에서는 모든 프로그램의 호출 수가 역할 일치 행 수와 같다는 말이 A차의 확인과 같습니다. |
| N8(작업 폴더 경로) | 반영 | 홈 경로, `/tmp/` 경로, 로그인 이름, 세션 폴더 이름, 호스트 이름을 문서에서 `grep`으로 찾았고 0건입니다. 임시 폴더는 `<임시 폴더>`로 적혔습니다. |

### 1·2절의 의도하지 않은 변화 확인

- 1.1절의 세 명령 출력은 줄·바이트·sha256 앞 16자가 문서와 A차 기록과 모두 같습니다(`op_config_dump.py` 382줄, 18,404 바이트, `50856b0983e3ea01`도 같음). 1.5~1.8절(252~1790줄) 가운데 도구 출력에 없는 줄은 73줄이고 모두 제목 줄, 설명 문장(254~256, 308~319, 321~339, 466~473, 477, 1147줄), 소절 제목뿐입니다. `t4_38_53.md`와 `t1.md`의 비어 있지 않은 모든 줄(제목 제외)은 문서에 줄 그대로 있습니다(빠진 줄 0). `t4_16_38.md`의 비교 표(47줄)는 문서가 줄로 싣지 않고 1.6절 473줄이 요약하는데, 제가 그 표에서 `≠`가 붙은 줄을 뽑아 요약과 맞췄습니다(`program_id`, `PROGRAM HASH`, `stage (rows)`, 입력 0·출력 0 논리 모양, `PM REQ I/O BW`, `macs`·`bias_adds`·`in_bytes`·`out_bytes`, `PM BANDWIDTH`를 뺀 시간 열; 같은 것은 패딩 모양, 커널 소스·해시·크기, `CORE COUNT` 88, 호출 수 24, ATTRIBUTES 필드).
- 2절 표본 값 열두 개를 A차 기록과 비교했습니다: `Mt` 22 / 87, 86,016 B와 221,184 B, 1,867,776 B와 540,672 B, `num_blocks_y` 8 / 10, `num_blocks_x` 11, `in1_mcast_num_dests` 7 / 9, `MtKt` 2816 / 11136, `last_per_core_M` 1 / 6, 덮는 타일 24·33 / 90·33, `out_subblock` (3, 1), `per_core_M` 3 / 9. 모두 같습니다.
- `~/tt-metal` HEAD `8b98410e730`, 2.1절 17개 파일 `status --porcelain` 빈 출력과 `exit=0`, 두 `programs.csv`의 sha256 앞 16자와 바이트 수(282,355 / 252,534)가 문서와 같습니다.

### 2절 포트 쪽 줄 번호(N3) 확인표(`3b3f799` 파일)

`240-242`(`kcfg_hifi4`), `313-318`(`_bf16`), `454-468` 안의 `465`(`fc2_w`, `fc2_b`), `593-616`(`_linear`: 599~600 `hifi4 = fp32_out`, 601 `minimal`, 609~613 `kw`, 614~615 `program_config`, 616 `ttnn.linear`), `695-734`(`_block`: 701 `fc2_pc`, 703 `B, N = x.shape`, 722~726, 726 fc2 호출), `737-749`(`_backbone`, 738~742), `769-794`(`_aggregator`, 778 frame, 782 global reshape), 724(`ttnn.gelu`)를 모두 열었고 문서가 말하는 문장 그대로입니다. 어긋난 줄 0, 열어 본 줄 약 45줄입니다. 읽은 파일 표(1862줄)의 범위도 같습니다. `omega_tables.py`는 267, 285, 287, 298~299, 345, 347줄이 맞습니다.

## 3.1절 확인

- `3b3f799`: `--stat` 14 files, 10,228 insertions, 13 deletions(제가 `--numstat`의 합으로도 같은 값을 얻음), 코드는 `ttnn_vggt_omega.py` +71 −12와 `test_omega_graph_dryrun.py` +170 −1입니다. 파일 sha256 앞 16자 `9bce0dc04ae6745e`가 맞습니다. 두 파일은 `83e77b3`과 `c2bbc14`(HEAD)에서도 같습니다(`diff --stat` 빈 출력).
- 생성자 인자(213~216), 클래스 docstring(199~211), `PROGRAM_CONFIG_STAGES`(145), `PROGRAM_CONFIG_OPS`(146), `S_VALUES`(`omega_constants.py` 27), `_check_program_configs` 149~170의 거절 갈래 일곱(156~157, 159~160, 161~162, 163~164, 165~166, 167~169, 154), 생성자 230(`MappingProxyType`), 700 `AssertionError`, 701, 726, 614~616, 601~603, `release()` 1369, `run_stage("block")` 1464~1465, qkv 651, proj 709, fc1 722, `ttnn.matmul` 679·686, 카메라 828·832, 헤드 966·1023·1030, 763~767, `user_impl.py` 61, `e2e_driver.py` 918이 모두 문서와 같습니다. 항목이 없을 때 `kw`에 `program_config`를 넣지 않는 것(609~616)과 키워드 순서(`bias`, `compute_kernel_config`, `dtype`)도 같습니다.
- 호출 수: 24(`dino_blocks` 489), 24(`DEPTH` `omega_constants.py` 24), 19(`REGISTER_BLOCKS` `(2, 6, 9, 14, 20)` 25 → 24 − 5), 4(`cam_blocks` 504, docstring 806 "4 trunk blocks"), register 5, 한 S에서 `_block` fc2 76번과 통로가 덮는 71번이 모두 맞습니다.
- 설정값 없음: `grep -n 'ProgramConfig' models/demos/vggt_omega/tt/*.py`의 출력은 `ttnn_vggt_omega.py:260`의 `ttnn.SDPAProgramConfig` 한 줄, `grep -c program_config port/device/e2e_driver.py port/device/golden_driver.py`는 0, 0으로 문서와 같습니다. 드라이버가 `program_configs`를 넘기지 않는 것은 918줄이 보여 줍니다.
- 테스트(파일 줄과 함수): `test_program_configs_default_adds_nothing` 405~425, `test_program_config_reaches_only_its_site` 428~448(435 개수 24 / 24 / 19 / 4, 436 개수 5), `test_program_config_baked_into_s4_capture` 451~473, `test_program_configs_refused` 476~486(`parametrize` 13개, 478에 `register`·`inter`, 479~480에 `4.0`·`True`·`"4"`), `test_program_configs_minimal_and_read_only` 489~505, `_CallLog` 341. 각 설명(고정하는 것)이 테스트 본문과 같고 항목 수 합 1 + 4 + 1 + 13 + 1 = 20도 맞습니다. 47 → 67은 `port/LOG.md`의 값을 옮긴 것이고 제가 다시 세지는 못했습니다(N9).
- `port/LOG.md` 인용 두 줄(15:10 항목)은 글자 그대로 들어 있고 "보고된 것"으로 표시되었으며, `.shape` 읽기가 740줄 `S = x.shape[0]`으로 보인다는 문장은 "추론"으로 표시되었습니다. 이 줄이 `bb37f0b`의 `_backbone`(680~684)에 없는 것도 확인했습니다.
- "`+83 −13`을 19:16 정정 2가 `+71 −12`로 고쳤다"는 문장은 `port/LOG.md` 19:16 항목과 같습니다.

## 3.2절 확인

- 3.2.1: `bb37f0b`는 3 files, 166 insertions, 5 deletions(`e2e_driver.py` +25 −1, `test_e2e_driver_host.py` +91 −4, `port/LOG.md` +50). `e2e_driver.py`의 419, 584(두 필드), 570, 572~581, 580, 277~289(`_digest4`), 280, 85가 문서와 같고 docstring 58~62의 인용 다섯 줄이 글자 그대로입니다. `golden_driver.py` 77줄 `LOADAVG_MAX = 4.0`, `extract_golden.py` 73줄과 `golden_io.py` 6줄의 `desert_road`도 맞습니다. `e2e_driver.py`는 `bb37f0b`에서 `c2bbc14`까지 바뀌지 않았고(`diff --stat` 빈 출력) `port/device/`와 `port/stage1/`의 변경은 `op_bench.py`와 `op_bench_configs/` 세 파일뿐입니다.
- 3.2.2: `events.log`의 `lock taken` 줄 아홉이 글자 그대로 들어 있고, 문서의 표 세 줄(잠금 → 종료, 40 / 38 / 38초, 종료 코드 0, `all_ok` true, 온도·전력 45.7 °C 19.0 W / 53.1 °C 22.0 W / 45.8 °C 19.0 W)이 맞습니다. 1분 부하 시작 / eager / 시간 측정(`loadavg_start[0]`, `eager[*].loadavg[0]`, `cases[*].loadavg[0]`)이 세 실행 모두 문서와 같습니다(2.64 / 2.83~2.99 / 2.54~2.68, 2.05 / 2.52~2.66 / 2.29~2.40, 2.66 / 3.53~3.99 / 3.14~3.32). `git.head` `bb37f0b`, `bb37f0b`, `3b3f799`, `git.dirty_tracked`(기준 둘 ` M port/results/PUB-2.md`, 고친 뒤 `events.log`와 `PUB-2.md`), `knobs`(`matmul` `linear`, `attn` `matmul`, `trace` `multi`), `device.grid` `[11, 10]`, `runs` 3, `stage1.sha256` `848c7e9a78d79fbd…`(`sha256sum port/stage1/user_impl.py`의 앞 16자도 같음), `scenes.cases` 네 경우, `real_tabletop` S = 1, 2가 맞습니다. 파일이 들어 있는 커밋(`before*`는 `3b3f799`, `after1`은 `83e77b3`)도 `git show --stat`로 맞았습니다.
- 3.2.3: 64자 전체를 비교한 해시 쌍(`before2` 대 `before1`, `after1` 대 둘, 실행 안의 `first_timed_sha256` 대 `fin0_sha256`과 `cases[*].fin0_sha256` 대 `eager[*].fin0_sha256`)이 모두 **16 / 16**이고 합쳐 32 / 32입니다. 문서의 출력 여섯 줄이 제가 돌린 출력과 같습니다. 표의 앞 16자 48칸이 JSON과 줄마다 같고(어긋난 칸 0) `dtype`·`shape` 16개도 같습니다. `trace_eq_eager_finished`, `repeat_identical`, `timing_valid`는 세 실행 12경우 모두 true입니다. 해시의 정의 문장(C 순서, 리틀엔디언, 자기 dtype, `-0.0`과 `0.0`을 다르게 봄)이 `_digest4`와 같습니다.
- 3.2.4: 경우별 최소 `pcc64`와 그 출력 이름(합성 S = 1 `depth_conf` 0.99945669, 실제 S = 1 `depth` 0.99958599, 합성 S = 4 `depth_conf` 0.99846684, 실제 S = 4 `depth` 0.99956702), 세 실행에서 16개 `pcc64` 실수값이 `==`, `e2e_ms` 열두 값(105.2397, 105.3041, 104.6552, 104.6363, 104.4071, 105.0980, 468.8205, 468.7869, 471.1433, 473.3450, 471.4417, 472.1538)이 맞습니다.
- 3.2.5: B1~B5, A1~A3 예측 문장이 `port/LOG.md` 14:36, 15:10 항목과 같고 측정 칸이 위 값과 같습니다. B5를 "일부 아님"으로 적은 것은 38초가 40~70초 밖이므로 맞고 19:16 정정 1과 같습니다.
- 3.2.6: "보이는 것, 재지 않은 것" 네 항목은 데이터와 맞고 과장이 없습니다. "보이는 것"은 `3b3f799`(기본값 None)와 `bb37f0b`의 eager 기준 출력과 트레이스 첫 시간 측정 출력이 비트까지 같다는 데 한정되어 있습니다.

## 3.3~3.5절 확인

- `op_bench.py`(`83e77b3`) 655줄, sha256 앞 16자 `6ec005018e19e333`, `c2bbc14` 669줄 `2a947bf254b42fba`, 테스트 `c2bbc14` 821줄 `bbf34dc9a178970a`가 맞습니다. `83e77b3`의 세 JSON과 여섯 측정 JSON의 `git.head`가 `83e77b3`이고 `dirty_tracked`에 `op_bench.py`가 없습니다.
- `git diff 83e77b3 c2bbc14 -- port/device/op_bench.py`는 docstring, `identify`(`a_added`를 개수로, `a_one`), 검사 한 곳(`call_A_added_entry` `>= 1` → `call_A_added_one_entry` 1)뿐이고 `fc2_call`, `upload_bf16`, `kernel_config`, `_call_window`, 시간 창 루프, 장치 열기·닫기, 읽기에는 바뀐 줄이 없습니다. 문서의 설명(3.3절 머리)과 같습니다. docstring이 12줄 늘어 `identify`가 374 → 386줄(12), `measure`가 428 → 442줄(14)로 밀린다는 문장도 맞습니다. `c2bbc14`의 변경 파일 수와 줄 수(34 files, 6,502 insertions, 30 deletions, `events.log` +36, `port/LOG.md` +33, JSON·로그·`tt-smi` 30개)가 맞습니다.
- 3.3.1~3.3.6의 인용 줄을 모두 열었습니다(약 75개): 코드의 `fc2_call` 338~343, `kernel_config` 331~335, `upload_bf16` 326~328, `SHAPES` 128, `K_IN, N_OUT` 129, `SEED` 130, `WARM_CALLS` 131, `DEFAULT_REPEAT` 132, `DATA` 135~138, `host_data` 316~323(입력, 가중치, 바이어스 순서와 분포), 437~439, 590, 569, 595~597, `_call_window` 346~354(문서가 실은 코드 블록은 글자 그대로), 481~488, 460~467, 472~475, `identify` 374~399와 세 `how_obtained`, `accuracy` 402~416, 497, 500~506, 305~311·584, `load_config` 215~260, `CONFIG_CLASSES` 155~163, 164~165, 189~212, 247~250, 577~583, `main` 516~534, 557·573·605·630~632(rc), 598·491·640(쓰기), 테스트 `test_call_pinned_to_the_port` 489~525(501~504, 506~516, 518~525), docstring의 1~2(인용 글자 그대로), 4~5, 18~21, 26~28, 50~52, 55~67, 69~79, 81~100, 102~105. 어긋난 줄 0(N3의 468줄은 끝 줄 하나의 경계).
- `how_obtained` 세 값과 조건, 한계("후보 하나만 확인하거나 아니라고 함, 모르는 config는 꺼내지 않음")가 코드(`identify`)와 docstring 65~67과 같습니다. 문서가 "실제로 쓰인 program_config"를 장치에서 꺼낸 것처럼 적은 곳은 없습니다: 3.3.4절 제목과 표("identified, not extracted", `used`는 장치에서 읽은 값이 아님), 3.4.2절 표(`how_obtained` 칸), 4.1절 끝에서 둘째 줄과 4.2절의 해당 행이 모두 한계를 적었습니다. 캐시 키가 속성 전체로 만들어진다는 근거는 "보고된 것, 이 문서 작성자는 그 줄을 다시 읽지 않았다"로 표시되었습니다(저도 `~/tt-metal`의 그 줄은 이번에 읽지 않았습니다. 확인하지 못한 것에 적음).
- 세 JSON(`op_bench_configs`)은 `programs.csv`의 `attributes`에서 `program_config`의 열두 필드를 뽑아 값마다 견줬고 세 파일 모두 열두 필드 전부 같습니다(어긋남 0). `source` 글의 `program_id`, `program_hash`(9248499247620903282, 3162117444530246255, 15045621528811879680)가 `programs.csv`의 `program_hash`와 같고, sha256 앞 16자(`efaea7d3a7c47ba7`, `d2f173229896d688`, `777d3ce558eb48cf`)와 `source`의 인용도 맞습니다. `class`는 모두 `MatmulMultiCoreReuseMultiCastProgramConfig`, 모양에 따라 다른 필드는 `out_block_h`·`per_core_M` 3 / 9 / 3입니다.
- 3.4.1: 여섯 명령 문자열이 `port/LOG.md` 19:26 항목의 코드 줄과 글자 그대로 같고, `lock taken` 줄 여섯이 같고, 잠금 → 종료 시각과 4초, 종료 코드 0, `all_ok` true, 온도·전력(45.4/19, 45.8/19, 46.6/19, 46.7/20, 47.2/20, 47.3/20), `loadavg_start[0]`과 `loadavg_before_timing[0]`(0.17/0.17, 0.24/0.24, 0.22/0.22, 0.20/0.20, 0.34/0.34, 0.34/0.40), `timing_valid` true, `git.head`가 맞습니다. `device`(`Arch.BLACKHOLE`, `[11, 10]`, 65,536, 1,610,612,736, 세 e2e JSON도 같음), 로그의 `warning` 줄이 실행마다 하나라는 것도 맞습니다.
- 3.4.2: 문서의 계산 명령을 돌린 출력 열 줄이 문서와 같습니다. `min_ms`, `median_ms`, 5·95 백분위, 최댓값, `host_return_median_ms`(0.1491, 0.13265, 0.1505, 0.1032, 0.1338, 0.13305), 호출 A의 `warm.untimed_ms[0]`(6.6038, 6.9545, 6.1926, 6.1675, 6.0359, 6.4521), 캐시 항목 `0 / 1 / 1 / 1` 여섯, `auto_equals_config` true 여섯, `how_obtained`, `used.fields` = 파일 `fields` = `constructed.fields_readback`(`==`), `checks` 통과와 항목 이름(auto 일곱, config 여섯, 옛 이름 `call_A_added_entry`), 두 기준의 `pcc64`와 `max_abs_err`(0.9999999063 / 0.00551176 / 0.9999971516 / 0.01299822와 0.9999999062 / 0.00527287 / 0.9999971622 / 0.01249719), 텐서 명세 모양과 패딩 모양, dtype, layout, 메모리가 모두 같습니다. 4 × 689 = 2756이라 두 모양의 값이 같다는 문장은 "추론"으로 표시되어 있고 JSON 값이 실제로 같습니다.
- 3.4.3: P-5 평균 516,284.125 / 309,458.316 / 127,518.791 ns, 최솟값, 중앙값(`programs.csv`와 1.5절 표 값)과 차(+0.0730, +0.1318, +0.0757, +0.1323, +0.0751, +0.1392), 비 1.6683 / 1.5299 / 1.4671이 맞습니다. 정의 표가 말하는 P-5의 조건(Tracy 아래 marked 순전파, 트레이스 재생이 아님)은 `port/results/P-5.md` 971줄("트레이스는 프로파일러 아래에서 재지 않았습니다"), 1067줄, 344줄(3.1절 "eager 순전파 넷")과 `profile_driver.py` 1줄·86줄(`KIND = "synthetic"`), 5.3절 환경 변수, 1.6절 표의 빈 `METAL TRACE ID`(462, 593줄 등)와 같습니다. 문서가 `port/LOG.md` 14:22, 19:09 항목의 "트레이스 재생 중"이 19:26 정정 1로 고쳐졌다고 적은 것도 LOG와 같습니다. 두 값의 차이를 설명하지 않는다는 문장이 있고, 설명하는 문장은 없습니다.
- 3.4.4: 차이 여섯(+0.03425, +0.00645, +0.01410, +0.0043, +0.0148, +0.0036)이 맞습니다.
- 3.5: M1~M9 예측 문장이 `port/LOG.md` 19:08 항목의 표와 같습니다. 측정(0.6481, 0.44175, 0.2667, 1.4671, 0.03425 / 0.00645 / 0.01410, 0 → 1 여섯, `auto_equals_config` 여섯 true, 0.9999999062~0.9999999063, 4초와 종료 코드 0)과 판정(M5 일부 아님, M9 일부 아님, 나머지 맞음)이 맞습니다. 19:09 항목의 반올림 네 값(`median_ms` b2 0.4417, b4 0.6139; `host_return_median_ms` b2 0.1326, b6 0.1331)과 19:26 정정 2의 "`median_ms` 가운데 넷"이 부정확하다는 지적도 사실입니다(LOG 표를 제가 JSON과 견줌).

## 4절과 완결성

- 사용자 지시 항목을 하나씩 문서와 대조했습니다(지시 원문은 `port/LOG.md` 14:22 항목).

  | 지시 | 어디에 있나 | 판정 |
  | --- | --- | --- |
  | 1. 두 CSV에서 fc2 두 프로그램, 참고로 fc1·qkv·proj의 행 | 1.5, 1.7, 1.8절 | 전달 |
  | 1. ATTRIBUTES 전문(program_config 종류와 모든 필드, compute_kernel_config, 출력 dtype과 memory_config), 입력·출력 모양과 메모리 배치, CORE COUNT, kernel 최솟값·중앙값·최댓값 | 1.7, 1.8절(`ATTRIBUTES as printed`와 필드 표) | 전달. 입력의 자세한 memory_config가 CSV에 없는 것은 1.9절과 4.2절에 있음 |
  | 1. RISC별 시간 열이 있으면 적고 없으면 없다고 | 1.3, 1.6~1.8절 | 전달(원시 CSV에만 있고 `ops_marked.csv`에는 없음, ERISC 빈 열) |
  | 1. 두 fc2 필드를 나란히 놓은 표와 다른 필드 표시 | 1.6절 | 전달 |
  | 2. `matmul_program_config.cpp`의 분기, 줄 번호, 사실과 추론 구분 | 2절 | 전달 |
  | 3. 장치에서 fc2 한 op, 입력 모양·dtype·compute_kernel_config를 포트와 같게 | 3.3.1, 3.4.2절 | 전달(호스트 테스트 T6가 호출·kernel 설정·올리기를 고정). `compute_kernel_config`는 객체를 다시 읽지 않았음이 4.1절에 있음 |
  | 3. `--shape`, `--config`, `--repeat` | 3.3.2절 | 전달 |
  | 3. 출력(JSON): 호출당 시간 최솟값·중앙값, 실제로 쓰인 program_config, float64 PCC와 최대 절대 오차 | 3.3.3, 3.3.4, 3.3.6, 3.4.2절 | 전달. "실제로 쓰인"은 캐시 동일성으로 식별한 후보이고 한계가 3.3.4, 4.1, 4.2절에 있음 |
  | 3. 포트 클래스 주입 통로, 기본값 None, None이면 비트 단위로 같음, S = 1, 4 출력 4종 확인 | 3.1, 3.2절 | 전달 |
  | 3. 자동 선택으로 두 모양을 재어 P-5의 0.516, 0.310 ms와 비교 | 3.4.3절 | 전달(0.310이 0.309와 다르다는 것, 정의가 다른 양이라는 것을 적음) |
  | 규칙: `BOARD.lock`과 `board_run.sh` | 3.2.2, 3.4.1절 | 아홉 실행 모두 `lock taken` 줄이 있음 |
  | 규칙: `~/tt-metal`, `~/tt-vggt`를 고치지 않음 | 4.2절 | 진술은 있고 근거가 약함(N5) |
  | 규칙: 멈춤이 나면 중단하고 보고 | 3.2.2, 3.4.1, 4.2절 | 보드 멈춤 없음. 예산 초과 멈춤은 문서에 없음(N8) |
  | 출력: `OPT-0.md`(표, 명령 그대로, 재지 않은 것) | 이 문서, 4.1절 | 전달 |

  지시가 요구했으나 전달도 4절의 "하지 않음"도 아닌 항목은 찾지 못했습니다. 지시가 "하지 말라"고 한 것(설정값 제안, 튜닝)은 문서에서 찾지 못했습니다.
- 4.1절의 각 항목이 참인지 확인했습니다. (a) 자동 선택 값 말고 다른 config를 돌린 보드 실행 없음: b4~b6의 `--config`가 모두 P-5 덤프 값이고 `auto_equals_config` true. 참. (b) 항목을 넣은 보드 실행 없음: `opt0_after1`의 `git.head`와 드라이버 918줄. 참. (c) S = 2, 3, `real_tabletop` 미실행: `scenes.cases` 네 경우. 참. (d) 해시로 견준 것은 eager와 첫 시간 측정뿐: 참. (e) 모양 세 개만: `SHAPES`. 참. (f) 장치 kernel 시간, RISC별 시간, 트레이스 재생 미측정: `op_bench.py`는 호스트 벽시계와 eager뿐. 참. (g) 되풀이성 미측정: 모양·방식마다 한 번. 참. (h) `c2bbc14` 판으로 재측정 안 함: 여섯 JSON `git.head` `83e77b3`, 옛 검사 이름. 참. (i) 난수 입력, 호스트에서 올린 입력: `host_data`, `upload_bf16`. 참. (j) 올리는 텐서는 입력·가중치·바이어스·출력뿐(437~439, 454~455, 480줄): 참. (k) `compute_kernel_config`는 요청한 값과 `repr`만: JSON이 그렇고 `repr`는 객체 주소를 담은 글입니다. 참. (l) 3.2절 `device.grid` `[11, 10]`: 참. (m) 그 밖의 항목(`max_l1_space` 미확인, 커널 미독해, 코어별 시간 등 빈 열, pytest 미실행)은 1.9, 2.5절과 일치합니다.
- 상태 진술: 맨 위 단락과 4.3절은 서로 같고 사실과 같습니다. A차 반영 항목과 "재검증 안 됨", 3·4절 "검증되지 않음"이라는 진술이 정확합니다(문서는 B차를 기다립니다).

## 발견

### F1 (고칠 것) 1.1절 55~56줄: "출력(그대로)"의 `grep -n` 두 줄 순서가 명령과 반대입니다

41줄의 사슬은 `grep -n '^## Side by side' t4_38_53.md t4_16_38.md`로 인수 순서가 `t4_38_53.md`, `t4_16_38.md`이고, `grep`은 인수 순서대로 출력하므로 실제 출력은 `t4_38_53.md:772:## Side by side: program 38 and program 53` 다음에 `t4_16_38.md:772:## Side by side: program 16 and program 38`입니다. 문서의 55줄은 `t4_16_38.md`, 56줄은 `t4_38_53.md` 순서입니다. 제가 같은 한 줄 사슬을 문서에서 그대로 뽑아 돌린 출력(앞의 `wc`, `sha256sum`, `diff`, `exit 0`은 문서와 같음)에서 이 두 줄만 순서가 다릅니다. 바른 순서로 바꾸거나 "출력 순서만 다듬었음"이라고 적으면 됩니다. 숫자에는 영향이 없습니다.

### 참고

- N1 1.6절 339줄은 A차의 "38과 53 사이에서 값이 다른 열은 `macs_padded_csv`와 `graph_inputs`뿐"을 옮기고 "이 수정에서는 그 값을 다시 견주지 않았습니다"라고 적었습니다. 제가 26열을 38(24행)과 53(19행)에서 견줬습니다. 프로그램 안에서 한 값인 열 가운데 38과 53 사이에서 다른 것은 `graph_inputs`, `graph_outputs`, `macs_padded_csv`, `in_bytes_padded_csv`, `out_bytes_padded_csv` 다섯입니다(`op_kind`, `shape_source`, `pair_basis`, `shape_note`, `same_hash_earlier`, `bytes_moved` 계열, `macs_csv`, `bias_adds_csv`, `in_bytes_csv`, `out_bytes_csv`, `computed_note`는 같거나 비어 있음). 나머지(`csv_row`, `stage_instance`, `hash_first`, 시각 네 열)는 프로그램 안에서도 행마다 다릅니다. 모두 표의 모양·`macs_padded`·`in_bytes_padded`·`out_bytes_padded`가 이미 싣는 정보라 결론은 바뀌지 않습니다. 그 문장을 "A차가 둘이라고 적었으나 다섯입니다(B차)"로 두면 정확합니다.
- N2 3.3절 머리(2311줄)의 "`op_bench.py` 42줄, 테스트 163줄이 바뀌었고"는 `git show --stat`이 적는 바뀐 줄의 합(28 + 14, 147 + 16)입니다. 3.1절은 같은 혼동(LOG의 "+83 −13")을 고친 값(`--numstat` +71 −12)으로 적었으므로, 여기도 `--numstat`의 +28 −14, +147 −16이라고 적거나 "`--stat`의 합"이라고 적으면 3.1절과 맞습니다.
- N3 3.3.3절(2378줄)의 "시간 창 루프 앞의 재지 않는 호출 넷(460-468)"에서 호출 넷은 460~467줄이고 468줄은 `warm["first_call_s"]` 한 줄입니다(코드 `83e77b3`). 영향이 없는 경계 한 줄입니다.
- N4 3.3.5절: "`fields`는 그 클래스 생성자의 모든 키워드를 요구하고"는 도구의 표 `CONFIG_CLASSES`(155~163)와 `_REUSE_MCAST_2D` 등이 적은 이름·꼴이고, 실제 ttnn 생성자(실제 `ttnn`을 이 검증에서 쓰지 못함)와 대조된 것은 아닙니다. 세 JSON이 보드에서 객체로 만들어져 `constructed.fields_readback`이 `used.fields`와 같다는 것(3.4.2절)은 `MatmulMultiCoreReuseMultiCastProgramConfig` 한 클래스에 대해서만 보드에서 확인되었습니다. 나머지 네 클래스는 호스트 테스트의 가짜 ttnn으로만 다뤘다는 한 줄이 있으면 정확합니다.
- N5 4.2절 2689줄: "`~/tt-metal`, `~/tt-vggt`를 고치지 않음 | 2.1절(`status` 빈 출력)"의 2.1절 `status`는 `~/tt-metal`의 17개 파일만 덮고 `~/tt-vggt`와 나머지 트리는 덮지 않습니다. 지금 두 트리에는 이 작업과 무관한 미커밋 수정이 있습니다: `~/tt-metal`(`tt_metal/programming_examples/` 세 파일, 추적되지 않는 `file`, `new_pe.sh`), `~/tt-vggt`(`models/demos/vggt/tt/fused_tables.py`, `ttnn_vggt_fused.py`, `models/tests/` 세 파일). 수정 시각(mtime)은 모두 2026-07~11월로 이 작업(2026-12-11 14:19~) 이전이고 `~/tt-vggt` HEAD는 `51e97e7`로 시작 때와 같습니다. 그래서 진술은 참으로 보이지만, 2.1절의 `status`가 근거가 되려면 "이 작업 전의 수정은 있다"는 말이 필요합니다.
- N6 3.1절 2100줄("ttnn의 자동 선택을 두려면 키를 빼야 합니다")과 2132~2140줄의 사용 예(`make_my_program_config()` 자리표시, "다른 config를 쓰려면 `release()` 뒤 새 인스턴스")는 통로의 사용법이고 값 제안이나 튜닝 조언이 아닙니다. 코드(`_check_program_configs` 메시지 166, docstring 207~208)와 같은 말입니다. 경계로만 적습니다.
- N7 `port/results/OPT-0_device/opt0_b*.log` 여섯(커밋됨)에는 tt-metal이 찍은 `Unknown motherboard '<메인보드 모델>'` 경고 줄이 있습니다. 문서는 이름을 적지 않았고(3.4.1절) `redact_paths.py --check`도 이것을 잡지 않습니다(로그인, 호스트, 홈 경로, 보드 id만 봄). 하드웨어 모델명은 공개 위생 규칙에 걸리는지 사용자가 정할 일입니다.
- N8 `port/LOG.md` 19:00, 19:01 항목은 3시간 예산의 150% 초과로 멈추고 사용자가 이어서 하라고 답한 것을 적었습니다. `OPT-0.md`의 4절은 이 멈춤과 재개를 적지 않습니다(4.2절의 "멈춤이 나면 중단하고 보고" 행은 보드 멈춤만 말하고 "아홉 실행에서 멈춤은 없었습니다"). 지시의 "멈춤"이 보드 멈춤인지 예산 규칙인지는 지시 원문이 정하지 않았으므로, 4.2절 그 행에 예산 초과와 재개가 LOG에 있다는 한 줄을 더하면 빈 곳이 없어집니다.
- N9 테스트 개수 39(`83e77b3`)와 56(`c2bbc14`), 47 → 67은 다시 세지 못했습니다. 이 검증이 쓸 수 있는 파이썬에 pytest가 없어 수집을 못 했고, 문서의 항목 분해(6 + 5 + 2 + … = 39, 6 + 7 + 6 + … = 56)는 `CHECK_CASES`, `BAD_CONFIGS`, `REFUSALS` 같은 모듈 값을 평가해야 해서 정적으로도 대조하지 못했습니다. 3.1절의 새 테스트 20개(1 + 4 + 1 + 13 + 1)는 `parametrize` 목록으로 맞습니다. 문서가 "pytest를 돌리지 않았고 LOG의 보고"라고 밝히므로 숨긴 것은 없습니다.
- N10 맨 위 단락(3줄)과 4.3절의 "B차를 기다립니다"는 이 검증 뒤 갱신해야 하고, 갱신과 F1·참고에 따른 수정은 `port/CONTEX.md` 10절에 따라 다시 검증이 필요합니다.

### 제안·튜닝·원인 설명 문장

3.1~4절을 줄마다 읽고 단어(권장, 추천, 유리, 병목, 최적, 개선, 빠르, 느리, 원인, 이유, 때문, 해 보)로 훑었습니다. program_config 값을 제안하거나, 어떤 설정을 쓰라거나, 한 fc2가 왜 느린지 설명하는 문장은 없습니다. "원인"이 나오는 곳은 모두 "재지 않았습니다"(3.4.3절 끝, 3.4.4절, 3.5절 끝, 4.1절)이고 "이유"는 도구가 하나의 프로그램만 허용하는 이유(바이어스가 합쳐짐, 3.3절 머리)와 `minimal` 거절 이유(3.1절)에 쓰였습니다. 3.4.3절은 "두 값의 차이가 어디서 오는지는 재지 않았고, 이 문서는 해석하지 않습니다"라고 적었습니다. 1·2절은 A차의 검토 결과와 같고(2.3.4절 끝과 2.5절 8번의 한 줄 설명 포함) 변화가 없습니다. 경계는 N6뿐입니다.

### 구분 표시 없는 추론, 출처 없는 숫자, 절 사이의 모순

- 구분 없이 추론을 사실처럼 적은 곳을 찾지 못했습니다. 3.1절의 camera fc2가 1절 표에 없는 이유(추론), `.shape` 읽기(추론), 3.4.2절의 두 모양 값이 같은 이유(추론), `max_l1_space`·격자(추론), 캐시 키 근거(보고된 것, 다시 읽지 않음)에 모두 표시가 있습니다.
- 출처 없는 숫자: 3.2.1절의 "+25 −1" 등은 `git show --numstat`, 3.2.4절의 `e2e_ms`와 `pcc64`는 JSON 필드, 3.4.2절의 백분위와 최댓값은 계산 명령, 3.4.3절은 1.5절 표를 가리킵니다. 빠진 것을 찾지 못했습니다.
- 절 사이의 모순: 0.309 대 0.310(요약표 32줄, 1.5절 317줄, 3.4.3절 2594줄, 4.2절 2687줄이 모두 같은 말), 커밋 이름(`3b3f799`, `83e77b3`, `c2bbc14`, `bb37f0b`, `5b5409a`의 사용이 절마다 같음. 2.1절의 "포트 쪽 파일(이 저장소, 커밋 `3b3f799`)"과 3.1절의 sha256, 3.2.2절 표의 `git.head`가 맞물림), 줄 번호(2절과 3.1절이 같은 `3b3f799` 파일의 줄을 같은 번호로 적음: 726, 614~616, 701, 740~742), 호출 수(24 / 24 / 19 / 5 / 4, 76 / 71)에서 모순을 찾지 못했습니다.

## 다시 계산한 수

- 1·2절: 도구 출력 세 파일(898 / 898 / 751줄)을 다시 만들어 줄·바이트·sha256 9개, `op_config_dump.py` 줄·바이트·sha256 3개, 문서에 있어야 하는 줄(1.5~1.8절 출력 줄 약 1,650줄, 어긋남 0)과 문서에만 있는 줄 73개의 분류, `ops_marked.csv` 열 분석(134 / 107 / 33 / 22 / 4와 26열 이름, 38 대 53의 열 26개 견줌), F1 도출 숫자 약 15개(540,672, 1,867,776, 172,032, 86,016, 221,184, 세 `num_blocks`, `core_range`, 조건 순서와 줄 번호 6개), 표본 값 12개, 포트 줄 인용 약 45개, `tt-metal` 인용 약 20개.
- 3.1절: 인용 줄 약 70개, 상수·호출 수 약 15개, 테스트 줄 약 25개, 커밋·`numstat` 약 10개.
- 3.2절: 해시 48개(64자 전체로 쌍 비교 32 + 16 + 사본), 일치 개수 6줄(문서 출력과 같음), `pcc64` 16 × 3, 최소 `pcc64` 4, `e2e_ms` 12, 부하 9, `lock taken` 9줄, 온도·전력 6, `git.head`·`dirty_tracked` 6, 종료 코드·`all_ok` 6, 기타 JSON 필드 약 20.
- 3.3절: 인용 줄 약 90개, sha256·줄 수 6, 세 JSON × 열두 필드 36과 `program_hash`·sha256·`source` 9.
- 3.4절: 여섯 JSON × (최솟값, 중앙값, 5·95 백분위, 최댓값, 호스트 반환 중앙값, 호출 A, 캐시 4, 정확도 4, 부하 2, 텐서 20 등) 약 270, 차·비 약 24, P-5 숫자 9, 명령 문자열 6.
- 3.5·3.2.5절: 예측 17개와 측정 값 약 40개.
- 합쳐 줄 단위 약 1,650줄과 값 약 900개를 다시 계산하거나 대조했고, **숫자 불일치는 0건**입니다. 불일치가 아닌 어긋남은 F1(순서)과 참고 N1(A차 문장의 불완전), N2, N3입니다.

## 확인하지 못한 것

- 호스트 테스트의 통과와 개수(39 / 56 / 67)는 돌리지도 다시 세지도 못했습니다(N9). 문서도 "보고된 것"으로 적었습니다.
- 캐시 키가 연산 속성 전체로 만들어진다는 것(`matmul_device_operation.cpp` 2831~2856, `device_operation.hpp` 398~420)과 자동 선택 config를 Python에서 꺼내는 길이 없다는 것은 `~/tt-metal`에서 다시 읽지 않았습니다. 문서가 보고된 것으로 적었고 b4~b6(여섯 JSON의 캐시 `0 / 1 / 1 / 1`)이 그 동작과 모순되지 않는다는 것까지만 봤습니다.
- 실제 `ttnn`의 program config 생성자 이름과 키워드(`CONFIG_CLASSES`, N4), `max_l1_space`, 장치 격자의 실행 시 값은 확인하지 못했습니다(보드와 실제 `ttnn`을 쓰지 않음).
- 1.7·1.8절의 fc1·qkv·proj와 fc2 16·72의 `ATTRIBUTES` 원문을 CSV 글자와 대조하지는 않았습니다(도구 출력과의 줄 단위 대조까지). A차가 38과 53, 시간 값을 대조했습니다.
- 1절의 `csv_row` 이음과 도구가 매 실행에서 하는 검사는 도구의 출력(문서 머리줄 "joined … equal in all rows")이 다시 만들어진다는 것까지만 확인했고 따로 되풀이하지 않았습니다(A차가 했습니다).
- `~/tt-vggt`의 어느 파일이 이 작업에서 읽혔는지, 3.3.1절의 `omega_tables.l1_small_bytes`·`trace_region_bytes` 값(`~/tt-vggt-omega/models/demos/vggt_omega/tt/omega_tables.py`의 81, 89줄에서 `{}`로 부름)은 줄 수준으로만 보았고 계산은 하지 않았습니다. 대신 여섯 JSON과 세 e2e JSON의 `device` 값이 같다는 것을 확인했습니다.
- 한국어 서술의 문체와 표 서식은 보지 않았습니다.

## 공개 위생 확인

```
python3 port/device/redact_paths.py --check port/results/OPT-0.md port/device/op_config_dump.py port/results/OPT-0_verify.md
```

```
note: board ids: 17 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked
0 of 3 file(s) name the home path, login, host or a board id
```

## C차: B차 뒤의 수정분

검증 2026-12-11 19시대 KST, 독립 검증자(에이전트, B차와 같은 검증자가 이어서 함. 문서를 쓰지 않았음). 대상은 B차 뒤 고친 `port/results/OPT-0.md`(2,737줄, sha256 앞 16자 `63e033da5c60d598`)의 해당 자리뿐입니다: 맨 위 상태 단락(3~9줄), 1.1절(38~70줄), 1.6절(341~351줄), 3.1절(2164~2166줄), 3.3절 머리(2322~2335줄), 3.3.3절(2391줄), 3.3.5절(2419~2427줄), 4.2절(2706~2707줄), 새 4.3절(2710~2720줄), 4.4절(2722~2737줄). 보드, `port/device/board_run.sh`, 실제 `ttnn`은 쓰지 않았고 `~/tt-metal`과 `~/tt-vggt`는 읽기만 했습니다(`git --no-optional-locks`). A차와 B차 글은 고치지 않았습니다.

### 방법(명령 그대로)

1. 1.1절: `type grep`(이 셸에서 `grep`은 셸 함수이고 함께 들어 있는 `ugrep`을 부름), `grep -n '^## Side by side' t4_38_53.md t4_16_38.md`를 함수 `grep`으로 여섯 번, `command grep ...`으로 세 번 되풀이, `command grep --version`.
2. 1.6절 N1: `python3`(표준 `csv`)로 `port/profile/t4/report_S4/ops_marked.csv`의 `program_id` 38(24행)과 53(19행)에서 26열을 열마다 "프로그램 안에서 한 값인지, 두 프로그램이 같은지, 모두 빈지" 분류.
3. 3.3절 N2: `git --no-optional-locks diff --numstat 83e77b3 c2bbc14 -- port/device/op_bench.py models/tests/test_op_bench_host.py port/LOG.md port/results/OPT-0_device/events.log`, 같은 경로의 `--stat`.
4. N4: `git --no-optional-locks -C ~/tt-metal status --porcelain -- ttnn/cpp/ttnn/operations/matmul/matmul_nanobind.cpp`(빈 출력), 그 파일에서 `nb::kw_only()` 뒤의 `nb::arg("…")` 이름을 파이썬 정규식으로 뽑아 `op_bench.py`(`83e77b3`)의 `_REUSE_MCAST_2D`, `_REUSE_MCAST_1D`, `_DRAM_SHARDED`와 포트 클래스 표를 `ast`로 읽은 이름 집합과 비교, `grep -n MatmulMultiCoreProgramConfig`로 그 파일에 클래스가 있는지 확인, `op_bench.py` 141~154줄의 주석.
5. N5: 두 트리에서 `git --no-optional-locks status --porcelain`의 줄 수(수정 / 추적 안 됨), `rev-parse --short=11 HEAD`, 항목마다 `find … -type f -printf '%TY-%Tm-%Td %TH:%TM'`의 최댓값(경로는 출력하지 않음), `tt-metal` 쪽은 상대 경로만 출력.
6. N8: 4.3절과 4.2절의 큰따옴표 인용을 파이썬 `in`으로 `port/LOG.md` 전문에서 찾았습니다.
7. N9: `git --no-optional-locks show bb37f0b:models/tests/test_omega_graph_dryrun.py`, `3b3f799:` 판, `83e77b3:models/tests/test_op_bench_host.py`, `c2bbc14:` 판을 임시 파일로 받아 `ast`로 `test_` 함수마다 `parametrize` 곱을 셈(`S_ALL` = `S_VALUES` 4, `ORDERS` = `TOKEN_ORDERS` 2, `PROGRAM_CONFIG_STAGES` 4, `SHAPES` 3, `CHECK_CASES`·`BAD_CONFIGS`·`REFUSALS`는 모듈의 `dict` 항목 수). pytest는 이 파이썬에 없어 돌리지 않았습니다.
8. 4.3/4.4 참조: `grep -n '4\.3\|4\.4' port/results/OPT-0.md`.
9. B차와 같은 표 대조 되풀이: 1.1절의 세 도구 출력(임시 폴더에 다시 만든 `t4_38_53.md`, `t4_16_38.md`, `t1.md`)과 1.5~1.8절(261~1159줄 사이)의 줄 대조, 3.2.3절 비교 스크립트와 3.4.2절 계산 명령을 문서에서 그대로 뽑아 돌려 문서의 "출력(그대로)"과 비교, 3.2.3절 표의 앞 16자 48칸을 JSON과 비교.
10. `python3 port/device/redact_paths.py --check port/results/OPT-0.md port/device/op_config_dump.py port/results/OPT-0_verify.md`(결과는 맨 아래).

### 결과 요약

막힘 0건, 고칠 것 0건, 참고 2건입니다. 숫자 불일치는 0건입니다. B차의 F1에 대해서는 문서 작성자의 설명이 맞고 B차의 원인 진단(인수 순서가 반대라는 것)이 틀렸습니다(아래 C1).

| 심각도 | 번호 | 위치 | 한 줄 |
| --- | --- | --- | --- |
| 막힘 | 없음 | | |
| 고칠 것 | 없음 | | |
| 참고 | C1 | 1.1절 63~69줄 | 설명은 맞습니다. 인용 블록은 19:41의 실제 출력이고 GNU `grep`의 출력과도 같습니다. `command grep`으로 적으면 재현성이 더 좋지만 필수는 아닙니다. |
| 참고 | C2 | 3~9줄, 4.4절 2735~2736줄 | "C차에서 확인 예정" 문장이 두 군데 있고 C차 기록 뒤에는 둘 다 바꿔야 합니다. 권장 문장은 아래. |

### B차 항목별 확인

| B차 | 판정 | 확인한 것 |
| --- | --- | --- |
| F1(1.1절 grep 순서) | 처리됨, 설명 맞음 | `type grep`은 "grep is a function"이고 함수 본문이 번들된 `ugrep`(`ARGV0=ugrep`)을 부릅니다. 같은 `grep -n '^## Side by side' t4_38_53.md t4_16_38.md`를 함수 `grep`으로 여섯 번 돌렸더니 한 번은 `t4_38_53.md`가 먼저, 다섯 번은 `t4_16_38.md`가 먼저였습니다(순서가 일정하지 않음). `command grep`(GNU grep 3.7)은 세 번 모두 인수 순서(`t4_38_53.md` 먼저)였습니다. 그래서 문서 67~68줄의 문장(에이전트 셸에서 `grep`은 셸 함수이고 `ugrep`을 부름, 순서가 실행마다 다름, 19:05는 `t4_16_38.md`가 먼저, 19:41은 인수 순서, GNU grep 3.7은 인수 순서)은 모두 사실입니다. 앞 판의 인용(19:05)도 실제 출력이었고 B차가 "명령이 내는 순서와 반대라서 틀린 인용"이라고 한 것은 잘못이었습니다. 지금의 블록(55~56줄)은 인수 순서이고, 같은 사슬을 GNU `grep`으로 돌린 출력과 글자 그대로 같습니다. 즉 충실한 출력입니다. 나머지 줄(`wc` 898 95165 / 898 95133 / 751 70827, `sha256sum` 앞 16자 `395c2d091fba3f8f` / `a987df4337929b8f` / `de9d82db661b93b1`, `772c772`, `exit 0`)도 같습니다. 19:41이라는 시각과 `date` 줄은 제가 확인할 수 없습니다(제 실행은 다른 시각). 문서에 홈 경로나 `ugrep` 실행 파일의 경로는 적히지 않았습니다. |
| N1(1.6절 26열 분류) | 맞음 | 제가 38(24행)과 53(19행)에서 26열을 분류했습니다. 프로그램 안에서 한 값이고 두 프로그램이 다른 열 5: `graph_inputs`, `graph_outputs`, `macs_padded_csv`, `in_bytes_padded_csv`, `out_bytes_padded_csv`. 한 값이고 같은 열 8: `op_kind`, `shape_source`, `pair_basis`, `same_hash_earlier`, `macs_csv`, `bias_adds_csv`, `in_bytes_csv`, `out_bytes_csv`. 모두 빈 열 6: `shape_note`, `bytes_moved`, `bytes_moved_padded`, `bytes_moved_csv`, `bytes_moved_padded_csv`, `computed_note`. 행마다 다른 열 7: `csv_row`, `stage_instance`, `hash_first`, `HOST START TS`, `HOST END TS`, `DEVICE FW START CYCLE`, `DEVICE FW END CYCLE`. 합 26, 이름까지 문서(348~351줄)와 같습니다. 26열 목록(343~344줄)도 B차에서 맞춘 것과 같습니다. |
| N2(3.3절 머리 `--numstat`) | 맞음 | `--numstat`: `op_bench.py` +28 −14, `test_op_bench_host.py` +147 −16, `port/LOG.md` +33 −0, `events.log` +36 −0. `--stat` 합 42(28 + 14)와 163(147 + 16). 문서 2324줄과 같고 "42와 163은 더한 줄과 뺀 줄의 합"이라는 설명도 맞습니다. 34 files, 6502 insertions, 30 deletions와 "나머지 30개"도 B차에서 맞춘 값 그대로입니다. |
| N3(3.3.3절 460-467) | 맞음 | 2391줄이 "(460-467)"입니다(`83e77b3` 코드에서 호출 넷이 460~467줄, 468줄은 `warm["first_call_s"]`). |
| N4(3.3.5절 키워드 표와 바인딩) | 맞음 | `~/tt-metal`의 `matmul_nanobind.cpp`는 `status` 빈 출력(`8b98410e730` 그대로). `nb::kw_only()` 뒤 `nb::arg` 이름 집합이 도구의 표와 다섯 클래스 모두 같습니다: `MatmulMultiCoreReuseProgramConfig` 7(71~77줄), `…MultiCastProgramConfig` 12(184~195), `…MultiCast1DProgramConfig` 17(390~406), `…MultiCastDRAMShardedProgramConfig` 4(566~569), `…BatchedDRAMShardedProgramConfig` 4(622~625)로 문서의 줄 범위와 개수가 같습니다. `MatmulMultiCoreProgramConfig`는 그 파일에 한 번도 나오지 않습니다(클래스로 묶이지 않음). 바인딩에 기본값(`= nb::none()`)이 있는 키워드가 있다는 문장도 맞습니다(예: `allowed_worker_cores = nb::none()`). 단서 둘(값의 꼴은 바인딩과 대조하지 않음, 실제 `ttnn`으로 생성자를 부른 것은 `MatmulMultiCoreReuseMultiCastProgramConfig` 한 클래스뿐)과 "19:08, 19:19 항목은 검토가 이 표를 바인딩과 대조했다고 적지 않는다"도 LOG와 맞습니다. 표 위 주석(`op_bench.py` 143~144줄)이 `matmul_nanobind.cpp`를 출처로 적었다는 것도 맞습니다. 값의 꼴은 저도 확인하지 못했습니다. |
| N5(4.2절, 4.3절 두 트리) | 맞음 | `~/tt-metal`: 수정 3, 추적 안 됨 7, HEAD `8b98410e730`. 상대 경로는 `tt_metal/programming_examples/` 아래 일곱(수정 파일 셋과 추적 안 된 디렉터리 `inspect_device`, `my_kernel`, `my_sfpu_test`, `myy_kernel`)과 뿌리의 추적 안 된 `file`, `new_pe.sh`, `op_name` 셋이고 2.1절의 17개 파일은 하나도 없습니다(해당 경로 `status`가 0줄). `~/tt-vggt`: 수정 6, 추적 안 됨 2, HEAD `51e97e7`. 항목들의 수정 시각 최댓값은 `~/tt-metal` 2026-09-23, `~/tt-vggt` 2026-11-29 04:33으로, 문서의 "가장 늦은 것이 2026-11-29 04:33"과 같고 작업 시작(12-11 14:19)보다 앞섭니다. HEAD 두 값은 `port/LOG.md` 14:22 항목과 같습니다. 4.2절 2706줄의 "17개 파일만 덮음, 트리 전체에는 이 작업 전부터 있던 수정이 있음"도 맞습니다. 결론의 근거는 수정 시각과 HEAD이고 2.1절의 `status`는 17개 파일뿐이라는 4.3절 마지막 줄도 정확합니다. |
| N8(4.2절 2707줄, 4.3절 일정) | 맞음 | 4.3절의 큰따옴표 인용 다섯 개가 모두 `port/LOG.md`에 글자 그대로 있습니다(항목 제목 "14:22 OPT-0: 사용자 지시 (예산 3시간, 시계 14:19부터)", "고친 뒤 실행의 결과, 그리고 예산 150% 초과로 멈춤", 19:00 항목의 세 문장, "사용자 답 (이어서 진행)", 사용자 답 "이어서 해야지. 필요없으면 sigterm해도되지"). 19:01 항목이 SIGTERM을 보냈다고 적은 요약도 LOG와 같습니다. "그 뒤의 일은 모두 18:49 뒤"도 LOG 시각(19:08~19:26)과 맞습니다. |
| 번호 바꿈(4.3 → 4.4) | 맞음 | `grep -n '4\.3\|4\.4'`로 본 문서 안의 참조는 9줄("자세한 상태는 4.4절"), 2706·2707줄(4.2절 행, 새 4.3절), 2710줄(새 4.3 제목), 2722줄(4.4 제목), 2732·2733·2735줄(4.4 안의 설명)뿐이고 모두 맞는 절을 가리킵니다. 옛 4.3(상태)을 가리키는 곳은 남지 않았습니다. 다른 표의 `0.43` 같은 값이 `grep`에 걸린 것은 숫자입니다. |
| N9(3.1절 2164줄 테스트 개수) | 맞음 | 정적으로 센 값: `bb37f0b`의 `test_omega_graph_dryrun.py` 47, `3b3f799`는 67(새 테스트 1 + 4 + 1 + 13 + 1 = 20), `83e77b3`의 `test_op_bench_host.py` 39(6 + 5 + 2 + 2 + 1 + 1 + 13 + 7 + 1 + 1), `c2bbc14`는 56(6 + 7 + 6 + 1 + 1 + 6 + 1 + 2 + 1 + 1 + 13 + 9 + 1 + 1). 3.3절 2331줄의 분해와 문서가 적은 곱(`K.S_VALUES` 4, `K.TOKEN_ORDERS` 2, `PROGRAM_CONFIG_STAGES` 4)이 같습니다. "이 문서 작성자가 pytest를 돌려 센 수가 아니다"라는 출처 문장도 정직합니다. 이것도 pytest로 수집한 개수는 아닙니다. |
| N10(상태 문장) | 현재는 참, 갱신 필요 | 아래 C2. |

### B차 이후 다른 곳이 바뀌지 않았는지

B차 때 `OPT-0.md`의 사본이나 해시를 남기지 않았으므로 줄 단위 diff는 할 수 없습니다. 그래서 값이 있는 곳을 다시 대조했습니다.

- 1.5~1.8절(261~1159줄 가운데 도구 출력과 같아야 하는 줄): `t4_38_53.md`와 `t1.md`의 제목 아닌 비어 있지 않은 줄이 모두 문서에 있습니다(빠진 줄 0). 도구 출력에 없는 줄 41개는 모두 설명 문장, 소절 제목, 과제 글 대조 표(317~326줄), 1.6절의 26열 설명, `≠` 요약 목록뿐입니다. `t4_16_38.md`의 비교 표는 B차와 같이 요약만 있습니다.
- 3.2.3절의 비교 스크립트와 3.4.2절의 계산 명령을 문서에서 뽑아 돌린 출력이 문서의 "출력(그대로)"과 글자 그대로 같습니다(여섯 줄, 열 줄). 3.2.3절 표 16행 × 3의 앞 16자 48칸이 JSON과 같습니다(어긋남 0).
- 도구 출력의 줄·바이트·sha256, `op_config_dump.py`(382줄, 18,404 바이트, `50856b0983e3ea01`)가 같습니다.
- `git --no-optional-locks status --short`: 저장소에서 `port/LOG.md`, `port/results/PUB-2.md` 수정과 `op_config_dump.py`, `OPT-0.md`, `OPT-0_verify.md`의 추적 안 됨 상태 그대로이고 HEAD는 `c2bbc14`입니다.

### 발견

- C1 (참고) 1.1절 63~69줄. 설명이 사실이고 인용도 충실합니다. 더 재현하기 좋게 하려면 명령의 `grep`을 `command grep`으로 적거나(그러면 어느 셸에서나 인수 순서), 지금처럼 "함수 `grep`은 순서가 일정하지 않다"는 설명을 두면 됩니다. 필수는 아닙니다(명령 문장을 바꾸면 "돌린 글자 그대로"가 거짓이 되므로 지금의 방식이 맞는 선택입니다). B차 F1의 원인 설명(인수 순서가 반대)은 이 환경의 `grep` 함수 때문에 틀렸고 그 정정은 위 표에 적었습니다.
- C2 (참고) 3~9줄 8번째 줄의 "C차에서 확인 예정입니다. C차 기록이 없으면 재검증 안 됨입니다."와 4.4절 2735~2736줄의 같은 문장은 지금은 참(C차 기록이 이 파일에 없다가 이 항목으로 생김)이지만 C차가 기록된 뒤에는 낡습니다. 아래의 권장 문장으로 두 곳을 같이 바꾸면 됩니다.

### 권장하는 마지막 상태 문장(C차가 기록된 뒤)

맨 위 단락의 "그 뒤 B차의 F1, … 상태 문장을 반영해 다시 고쳤습니다. 이것은 검증 뒤 수정이고, C차에서 확인 예정입니다. C차 기록이 없으면 재검증 안 됨입니다." 줄과 4.4절의 "이 B차 뒤의 수정은 검증 뒤 수정입니다. C차에서 확인 예정이고, C차 기록이 없으면 재검증 안 됨입니다(`port/CONTEX.md` 10절)." 줄을 각각 다음 한 문장으로 바꿉니다.

> B차 뒤의 수정은 검증 C차(`port/results/OPT-0_verify.md`의 `## C차: B차 뒤의 수정분`)가 확인했습니다. 결과는 막힘 0, 고칠 것 0, 참고 2입니다. 이 문장을 적은 것이 C차 뒤 이 문서의 유일한 수정입니다.

이 문장은 C차 기록이 있는 지금도 사실이고(결과 숫자가 이 항목과 같음), 두 곳의 다른 문장은 그대로 둬도 거짓이 되지 않습니다(4.4절의 목록은 B차 뒤의 수정을 나열한 것). 이후 수정이 이 문장 말고 있었는지는 아래 해시로 확인할 수 있습니다: C차 검증 시점의 `OPT-0.md` sha256 앞 16자는 `63e033da5c60d598`(2,737줄)이고, 위 두 줄 말고는 같아야 합니다.

### 다시 계산한 수

- N1 26열 × 두 프로그램 행(24 + 19)에서 분류 26개, N2 `--numstat` 값 8개와 `--stat` 합 2개, N4 클래스 5개의 키워드 이름 집합(7 + 12 + 17 + 4 + 4 = 44개 이름)과 줄 범위 5개, N5 개수 4개와 HEAD 2개와 수정 시각 2개와 경로 10개, N8 인용 5개, N9 테스트 개수 4개와 분해 항목 약 45개, 참조 8곳, B차 표 대조(도구 출력 줄 약 1,650줄, 해시 48칸, 명령 출력 16줄), `grep` 순서 실행 9번. 숫자 불일치는 0건입니다.

### 확인하지 못한 것

- 1.1절의 19:41 시각과 그 `date` 줄은 제가 확인할 수 없습니다(그 실행은 이 검증 밖).
- B차 뒤에 3.1~3.5절의 다른 문장이 바뀌지 않았다는 것은 줄 단위로는 확인할 수 없습니다(B차 때 사본을 남기지 않음). 값이 있는 표와 명령 출력만 위처럼 다시 대조했고, 고쳤다고 적힌 곳과 그 이웃(3.3절 머리, 3.3.3절, 3.3.5절, 4.2~4.4절, 3.1절 2164~2166줄)은 읽었습니다. 사본이 이제 있으니(제 임시 폴더) 이후 변화는 해시로 확인할 수 있습니다.
- 바인딩 쪽 값의 꼴(`int`, `coord` 등)과 `nb::arg(...).noconvert()`의 영향은 보지 않았습니다. pytest 통과와 수집 개수는 확인하지 못했습니다.
- 한국어 문체와 표 서식.

## 공개 위생 확인(C차)

```
python3 port/device/redact_paths.py --check port/results/OPT-0.md port/device/op_config_dump.py port/results/OPT-0_verify.md
```

```
note: board ids: 17 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked
0 of 3 file(s) name the home path, login, host or a board id
```
