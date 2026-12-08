# P-5 op report 빌더 검증

검증일: 2026-12-09. 대상: 작업 트리의 `port/device/profile_report.py`(1409줄, sha256 `64a2d303cfea6b9c`)와 `models/tests/test_profile_report.py`(587줄, `a434af06dc2f35d8`), 그리고 이 도구가 S = 1, S = 4 프로파일에서 만든 `port/profile/t1/report_S1`, `port/profile/t4/report_S4`의 표입니다. 보드는 열지 않았고 `tt-smi`, `board_run.sh`도 쓰지 않았습니다. `~/tt-vggt`, `~/tt-metal`은 읽기만 했고 소스와 `port/profile/` 아래 파일은 바꾸지 않았습니다. 재계산 스크립트와 재빌드 결과는 스크래치 폴더에만 두었습니다. 로그 CSV(`profile_log_device.csv`)는 열지 않았습니다.

방법: 도구를 import하지 않고 표준 라이브러리 `csv`로 원본 ops CSV를 직접 읽어 신호 행, 단계, 종류, 그룹, 프로그램 값을 다시 계산했습니다. `ops_marked.csv`의 값은 행마다 제 코드로 다시 계산해 비교했습니다. 값이 어긋나는 곳이 없어서 도구 소스는 쌍 맞추기 부분(`shape_check`, `FAMILIES`)과 표 문장 생성부(`_write_md`)만 읽었습니다.

## 결과 요약

- 막힘 0건, 고칠 것 2건, 참고 9건.
- 판정: 두 표(`table_stage_kind`, `table_top20`)는 결과 문서에 지금 그대로 넣어도 됩니다 (yes). 숫자는 모두 원본 CSV에서 다시 만들어졌고, 계산값 열도 모든 행에서 일치합니다. 다만 표를 문서로 옮길 때 "고칠 것" 2건(상태 이름의 정의 동봉, `shape_check.md`의 한 문장)은 같이 처리해 주십시오. 둘 다 숫자가 아니라 설명 문구입니다.
- 재계산 최대 차이: 표 1 칸(커널 시간 ns, 호출 수) 0, 표 2 순위·호출·합계(ns) 0(평균·점유율 차이는 1e-9 미만), programs.csv 0, 계산값 열 행별 0건 불일치(S = 1 행렬곱 495 + 데이터 이동 398, S = 4 행렬곱 606 + 데이터 이동 855), 단계 합계 0.
- 테스트 35 passed. `build`를 S = 1, S = 4 모두 스크래치에 다시 돌려 `diff -r`로 비교한 결과 저장소 산출물과 바이트 단위로 같습니다(결정성 확인).

## 1. 순방향과 단계 배정

원본 CSV에서 `P5_FWD_BEGIN/END_<i>_<kind>`를 직접 찾아 순방향 4개를 나누고, 표시된 순방향(`P5_FWD_BEGIN_3_marked`)에서 `P5_STAGE_*` 쌍으로 단계를 배정했습니다. 쌍 밖의 행은 `glue`입니다.

| 항목 | S = 1 | S = 4 |
|---|---|---|
| 순방향별 op 행 수 (warm/plain/plain/marked) | 2044 x 4 | 2954 x 4 |
| 순방향별 커널 합 ms | 100.273 / 100.339 / 100.329 / 100.394 | 456.965 / 456.814 / 457.065 / 457.032 |
| 순방향별 FW 합 ms (별도 보고 값) | 129.830 / 134.374 / 134.604 / 134.318 | 701.739 / 725.747 / 726.008 / 725.891 |
| 단계 쌍 수 (backbone/final_ln/assemble/frame/global/register/camera/dense) | 24/1/1/24/19/5/1/1 | 24/1/1/24/19/5/1/4 |
| 순방향 밖 op 행 | 0 | 0 |

단계별 행 수와 커널 합(ms)도 도구와 같습니다. S = 1: backbone 528 / 30.755, final_ln 1 / 0.030, assemble 7 / 0.192, frame 576 / 31.811, global 418 / 24.156, register 155 / 2.491, camera 88 / 2.572, dense 264 / 8.194, glue 7 / 0.193. S = 4: backbone 528 / 116.591, final_ln 1 / 0.107, assemble 7 / 0.403, frame 576 / 118.665, global 418 / 173.925, register 175 / 4.210, camera 94 / 3.275, dense 1056 / 32.977, glue 99 / 6.879. 작성자가 알려 준 숫자(2044행 100.394 ms, 2954행 457.032 ms, 상태별 개수)는 모두 확인됐습니다.

참고(아래 참고 1): S = 4의 glue는 99행 6.879 ms로 S = 1(7행 0.193 ms)보다 훨씬 큽니다. 내용은 ReshapeView 38행(5.663 ms)과 그 FillPad 38행, Slice 17행, Concat 4행, Tilize 1행입니다.

## 2. 표 1 (단계 x 종류)

35개 채워진 칸(S = 1, S = 4 각각)의 호출 수와 커널 ns를 원본 CSV와 `op_kind_map.csv`로 다시 계산했습니다. 최대 차이 0 ns, 호출 수 불일치 0건입니다. md 표의 소수 셋째 자리 반올림 값도 같습니다. 원본 CSV의 OP CODE 24종 전부가 매핑 표에 있습니다(미지 코드 0). 소스의 `OP_KIND`(40항목)와 두 `op_kind_map.csv`는 항목과 설명이 완전히 같습니다. 즉 적힌 매핑과 적용된 매핑이 일치합니다.

독자가 다르게 분류할 수 있는 매핑 선택(결함이 아니라 사실입니다). 마킹된 순방향 기준 커널 ms(전체 대비 %)입니다.

| OP CODE | 들어간 종류 | S = 1 | S = 4 |
|---|---|---|---|
| TypecastDeviceOperation | elementwise | 2.905 (2.9) | 10.150 (2.2) |
| NlpCreateHeads + NLPConcatHeads | data_movement | 3.404 + 1.621 (5.0) | 6.031 + 4.421 (2.3) |
| Halo, Move, InterleavedToSharded, ShardedToInterleaved (conv 내부 op) | data_movement (conv 아님) | 0.612 (0.6) | 2.552 (0.6) |
| Tilize, TilizeWithValPadding, Untilize 계열 | data_movement | 1.291 (1.3) | 2.808 (0.6) |
| FillPad | data_movement | 0.038 (0.0) | 0.335 (0.1) |
| ReshapeView | data_movement | 0.248 (0.2) | 6.782 (1.5) |
| RotaryEmbedding | rope | 2.438 (2.4) | 7.292 (1.6) |

`other` 열은 두 S 모두 비어 있습니다(Reduce, SDPA 행 없음).

## 3. 표 2 (상위 20)

- 도구의 그룹 키(종류, OP CODE, 입력의 슬롯별 논리 shape / 패딩 shape / dtype / layout; 쌍이 맞춰진 행은 그래프 shape, 아니면 CSV shape)를 `ops_marked.csv`에서 따로 구현해 그룹을 만들었습니다. 두 S 모두 20행의 순서, 호출 수, 커널 합(ns)이 일치하고 평균(ms/호출)과 점유율도 일치합니다(불일치 0).
- 그래프 보정 키로 그룹은 S = 1에서 251개, S = 4에서 279개입니다. 원본 CSV가 찍은 shape(`OP CODE`, CSV 입력 shape)만으로 묶으면 215개, 240개입니다. 같은 값을 원본에서 독립적으로 세어 20번째 그룹보다 큰 그룹이 빠진 것이 없음을 확인했습니다. 보정 키의 20번째 그룹은 S = 1에서 1.514 ms, S = 4에서 5.302 ms입니다.
- CSV shape로 묶은 그룹이 보정으로 나뉘는 경우(상위 20 안의 것): S = 1은 BinaryNg 152호출 -> 4개, BinaryNg 181호출 -> 14개, Unary 77호출 -> 5개로 쪼개집니다. S = 4는 BinaryNg 152호출 -> 5개, BinaryNg 268호출 -> 15개, Unary -> 6개입니다. 행렬곱, Softmax, LayerNorm 등 나머지 상위 그룹은 쪼개지지 않습니다. 그래서 CSV 키의 상위 20과 보정 키의 상위 20은 elementwise 그룹의 구성이 다르고(보정 쪽은 단계별로 갈라진 elementwise 그룹이 순위에 오름), 행렬곱 계열은 같습니다. 즉 보정의 영향은 elementwise와 단계 간 캐시 shape 공유에 집중됩니다.
- Conv2d 21행(S = 1, 합계 3.091 ms)은 입력 shape 조합이 10가지(첫 입력의 Y, X와 출력 X 기준)라 여러 그룹으로 나뉘어 상위 20에 한 줄로 나타나지 않습니다. 표 1에는 conv 열 3.091 ms로 나타납니다. 그룹 개수와 순위는 제가 세지 않았고 도구의 상위 20 20행이 제 재계산과 일치함만 확인했습니다.
- S = 4의 20번째(5.302053 ms)와 21번째(5.301899 ms) 그룹 차이는 0.154 us입니다(아래 참고 3).

## 4. programs.csv

S = 1 218개, S = 4 247개 프로그램이 `(OP CODE, PROGRAM HASH)`마다 한 행이고 키 중복이 없으며 호출 합이 2044, 2954로 순방향 행 수와 같습니다. 모든 프로그램에서 호출 수, 커널 합, 평균, 최소, 최대, CORE COUNT 최소/최대가 제 재계산과 일치합니다(불일치 0). 상위 10개 프로그램의 값도 확인했습니다(예: S = 1 1위 Matmul 43호출 9,878,684 ns, 22코어, S = 4 1위 Softmax 19호출 58,024,339 ns, 110코어). CORE COUNT가 호출마다 달라지는 프로그램은 없습니다(`core_count_varies`가 모두 거짓). CSV 값 그대로입니다.

per-RISC 열: 도구의 `RE_RISC`가 BRISC/NCRISC/TRISC0-2/ERISC 열을 걸러 내고(profile_report.py:69, 788), `ops_marked.csv`와 `programs.csv`에서 이 열들이 빠져 있음을 헤더로 확인했습니다. 두 `report_S*` 폴더에서 RISC 이름이 나오는 곳은 `report.json`의 `per_risc_columns_dropped`(버린 열 목록) 하나뿐입니다. `DEVICE FW DURATION`은 표 머리글의 별도 합계(134.318 ms, 725.891 ms)와 `ops_marked.csv`의 원시 열로만 나타나고 표에는 쓰이지 않습니다.

## 5. 계산값 열

도구가 쓰는 공식(`FORMULAS`, profile_report.py:181)을 코드(`computed`, :243)와 대조했습니다. 전치 플래그(`transpose_a/b`), 배치 규칙 `bc`(같으면 그 값, 한쪽이 1이면 다른 쪽), 논리와 패딩 두 변종, 입력 바이트에 바이어스 포함, 데이터 이동은 출력 바이트만 세는 규칙이 문서와 코드에서 같습니다. 이 데이터에서 전치 플래그가 켜진 행은 0건이므로(K 방향은 `permute`로 따로 만듭니다) 전치 분기는 시험되지 않았습니다. 테스트가 그 분기를 다룹니다(`test_batched_matmul_broadcast_and_transpose_formula`).

행 전수 재계산: 쌍이 맞춰진 행은 `graph_inputs/graph_outputs` 문자열에서, 나머지는 CSV 열에서 shape를 읽어 제 코드로 macs, macs_padded, bias_adds, in/out 바이트(논리, 패딩), bytes_moved(논리, 패딩)를 계산해 `ops_marked.csv`와 비교했습니다. 불일치 0건입니다. 또 `ops_marked.csv`의 행값을 (단계, 종류)로 합쳐 `table_stage_kind.csv`와 비교한 60개 값(S마다)도 모두 같습니다. 행렬곱의 K 불일치는 모든 행에서 없었고(`computed_note`가 두 S 모두 비어 있음), 제 스크립트의 `K == K` 단언도 통과했습니다.

손으로 계산한 12행(S = 1, 행 번호는 CSV 행):

| 행 | 연산 | 손계산 | 표 값 |
|---|---|---|---|
| 6731 | frame qkv linear (689 x 1024 x 3072) | 2,167,406,592 MAC | 일치. 이 qkv는 CSV에 INPUT_2가 없어 바이어스 없음. in 7,702,528 B = (689 x 1024 + 1024 x 3072) x 2 |
| 6743 | frame proj linear (689 x 1024 x 1024), 바이어스 있음 | 722,468,864 MAC, 바이어스 705,536 | 일치. in 3,510,272 B = 3,508,224 + 바이어스 논리 1 x 1024 x 2 |
| 6738 | 점수 matmul q x k^T (16 x 689 x 64 x 689), 출력 fp32 | 486,114,304 MAC | 일치. in 2,822,144 B, out 30,382,144 B |
| 6740 | context matmul (fp32 확률 x bf16 V) | 486,114,304 MAC | 일치. in 31,793,216 B |
| 6748 | MLP fc1 (689 x 1024 x 4096) | 2,889,875,456 MAC, 바이어스 2,822,144 | 일치 |
| 6750 | MLP fc2 (689 x 4096 x 1024) | 2,889,875,456 MAC, 바이어스 705,536 | 일치 |
| 8073 | dense gather matmul (672 x 689 x 256) | 118,530,048 MAC | 일치. in 1,278,784 B |
| 7983 | camera linear (17 x 2048 x 6144) | 213,909,504 MAC, 바이어스 104,448 | 일치 |
| 6737 | transpose (16 x 689 x 64, bf16) | 1,411,072 B | 일치 |
| 6721 / 6725 | slice (672 x 1024 fp32) / concat (689 x 1024 fp32) | 2,752,512 B / 2,822,144 B | 일치(패딩값 2,752,512 / 2,883,584) |
| 6732 | NlpCreateHeads (출력 q, k, v 3개) | 3 x 16 x 689 x 64 x 2 = 4,233,216 B | 일치 |
| 8164 | TilizeWithValPadding (11 x 8192 fp32) | 360,448 B | 일치 |

S = 4에서도 5행을 손으로 확인했습니다. global qkv (2756 x 1024 x 3072) 8,669,626,368, global 점수 (16 x 2756 x 64 x 2756) 7,777,828,864, camera linear (68 x 2048 x 6144) 855,638,016, camera 점수 (16 x 68 x 128 x 68) 9,469,952, camera slice (4 x 1 x 2048 x 4 B) 32,768입니다. 모두 표와 같습니다.

단계 합계 대조: S = 1 backbone 행렬곱은 블록당 677 x 1024 x (3072 + 1024 + 4096 + 4096) + 2 x 16 x 677 x 677 x 64 = 9.4576 GMAC이고 24블록이면 226.98 GMAC으로 표의 226.975와 같습니다. S = 4 global은 블록당 2756 x 1024 x 12288 + 2 x 16 x 2756^2 x 64 = 50.237 GMAC, 19블록 954.5 GMAC으로 표의 954.449와 같습니다. 세 번째로 S = 1 frame 행렬곱(231.405 GMAC)을 `ops_marked.csv` 144행의 합으로 확인했습니다.

## 6. shape 보정과 쌍 맞추기

- 알려진 단계 크기와의 대조(`graph_inputs`의 입력 0, elementwise 행): S = 1은 backbone 677행(192행 전부, CSV도 677), frame 689행(CSV는 677이 120행, 689가 72행으로 섞여 찍힘), global 689행입니다. S = 4는 backbone 4 x 677, frame 4 x 689, global 1 x 2756입니다(CSV는 backbone, frame, global 모두 W = 1에 677 또는 689를 찍음). 즉 보정값이 그래프의 알려진 단계 크기와 같고 backbone은 그대로 677입니다.
- 독립 증거: 쌍과 무관하게 같은 fp32 BinaryNg(두 입력 모두 fp32)의 "시간 / 패딩 원소 수"를 보정된 shape로 계산하면 S = 1에서 backbone 31.5, frame 31.4, global 31.6, S = 4에서 backbone 28.0, frame 28.1, global 27.6 ns/천원소로 단계 사이에 평평합니다. S = 4 global이 CSV의 677행이 아니라 2756행으로 보정된 것이 시간으로도 뒷받침됩니다(같은 프로그램 해시가 4배 큰 shape에 쓰였는데 CSV의 shape로 계산하면 4배 어긋납니다).
- 332행(S = 1) / 504행(S = 4)의 `mismatch` 중 dtype이 CSV와 그래프에서 다른 비교는 0건입니다. layout만 다른 행이 12행씩 있고(slice, concat; 참고 2), 나머지는 shape 차이입니다. 쌍이 틀렸다면 dtype 불일치가 섞였을 텐데 없다는 것이 쌍 가정의 증거입니다.
- 읽어서 확인한 10행(frame 0번 블록, 행 6729-6752): `_block`(ttnn_vggt_omega.py:643)과 `_attention`(:595)의 호출 순서 typecast, layer_norm, linear(qkv), nlp_create_qkv_heads, layer_norm x 2(qk norm), rotary_embedding x 2, permute, matmul(점수), softmax, matmul(context), nlp_concat_heads, typecast, linear(proj), multiply(ls1), add, typecast, layer_norm, linear(fc1), gelu, linear(fc2), multiply(ls2), add가 CSV 행 순서와 하나씩 일치합니다. 그중 `mismatch` 행은 multiply 6744/6751, add 6745/6752, gelu 6749(전부 677 -> 689 보정)이고 같은 계열의 위치와 의미가 맞습니다. 다른 단계의 mismatch(global 6768/6769, camera 7992, dense 8090, register 6855/6870)도 이름과 위치가 맞는 호출에 짝지어졌습니다. 열 번째 이후의 camera gelu(8066, 그래프 1 x 1 x 1 x 1024)와 dense add(8331, 그래프 1 x 1 x 10752 x 256)는 코드를 한 줄씩 대조하지는 않았고 호출 이름과 순서만 확인했습니다(아래 "못 다룬 것").
- 쌍 가정(같은 단계 인스턴스 안에서 계열별로 CSV 행 수와 가짜 launch 수가 같을 때만 순서대로 짝짓기)의 증거: 단계 인스턴스 수가 그래프와 CSV에서 모두 같고(24/1/1/24/19/5/1/S), 짝지어진 인스턴스에서 행 수가 같으며, 위 dtype 0건, 행렬곱 K 정합, 시간 대비 크기 평탄성이 있습니다. 조용히 어긋날 수 있는 곳은 구체적으로 두 가지입니다. (a) 한 계열 안에서 shape가 같은 연산끼리의 교환(예: 같은 shape의 add 둘)은 보정값이 같아서 호출 라벨만 틀리고 숫자는 안 변합니다. (b) shape가 서로 다른 연산이 한 계열에 섞인 곳, 즉 dense 단계의 binary(add) 계열(그래프 shape 1x11x32x256, 1x21x64x256, 1x42x128x256, 1x1x10752x256 등)과 layout 계열(tilize/untilize)은 CSV가 캐시된 첫 shape를 찍어서 `mismatch`의 보정값을 오직 순서에만 의존합니다. 한 연산이 빠지고 다른 하나가 더해져 개수가 우연히 같아지면 보정값이 바뀐 채 `mismatch`로 표시됩니다. 이 데이터에서 그런 징후(dtype 불일치, K 불일치, 시간 이상)는 없었지만 dense 단계는 시간 증거도 약합니다(보정 shape별 ns/천원소가 28-60으로 흔들림, 작은 shape에서 launch 오버헤드가 큼).
- `contradicted`(5행 / 20행)은 전부 dense의 ReshapeViewDeviceOperation입니다. dense 한 인스턴스에서 CSV 13행 대 가짜 launch 7개라 계열 전체가 쌍 맞추기에서 빠지고, 그중 CSV shape가 단계 그래프에 없고 같은 프로그램 해시가 앞선 순방향에 있는 5행이 `contradicted`, 나머지 8행이 `unpaired`입니다. 이 13행의 합은 0.248 ms(0.25%)이고 계산값(bytes moved)은 CSV shape를 씁니다. S = 4는 인스턴스 4개의 52행(0.535 + 0.472 = 1.007 ms, 0.22%)입니다. 정의대로 맞게 분류됐습니다. 값이 캐시된 shape일 수 있다는 점은 표에서 CSV 값으로 남습니다.
- `not_modelled`(114행 / 366행)는 두 부류입니다. (i) dense의 conv 내부 op(InterleavedToSharded, Halo, Move, ShardedToInterleaved 각 21행 = 84행, S = 4는 84행씩 336행)와 (ii) assemble/register의 slice, concat 내부 tilize/untilize 30행. (ii)가 conv 내부는 아니지만 가짜가 같은 일을 launch로 모형화하지 않아 짝이 없는 것이 맞습니다(register/assemble의 `layout` 계열은 launch 0개). 분류는 맞습니다. 다만 아래 "고칠 것 1".
- 전체: `not_modelled` + `contradicted` + `unpaired` 행은 S = 1에서 1.82 ms(1.8%), S = 4에서 5.26 ms(1.2%)입니다. 데이터 이동 바이트로는 S = 1 400.6 + 8.0 + 7.9 = 416.5 MB로 `moved` 합계 1073.99 MB의 38.8%입니다(참고 7).

## 7. 테스트와 결정성

`source ~/tt-vggt/env.sh; PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider models/tests/test_profile_report.py` 1회: 35 passed (3.6 s). 파일에는 `def test_` 24개가 있고 파라미터화로 35개가 됩니다. `build`를 S = 1, S = 4 모두 스크래치 폴더에 다시 실행한 결과 `diff -rq`가 두 폴더 모두 동일(출력 파일 10개)입니다. 두 `report_S*` 폴더의 어느 파일에도 절대 홈 경로 문자열이 없습니다(grep 확인).

## 고칠 것

1. `shape_check.md` 20번째 줄(생성 코드 profile_report.py:1115, `NOT_EMITTED` :169-172)의 문장이 `not_modelled`를 "ttnn-internal ops the fake never emits (Halo, Move, ..., Tilize, TilizeWithValPadding, Untilize, UntilizeWithUnpadding, UntilizeCodegen)"로 정의합니다. 그러나 같은 OP CODE들이 `layout` 계열(profile_report.py:154)로 가짜의 `tilize`/`to_layout` launch와 짝지어져 dense에서 `confirmed`입니다(예: S = 1 행 8164, 8179, 8181). 가짜가 이 연산을 전혀 안 낸다는 말은 틀립니다. 실제 규칙은 "짝이 없는 이 OP CODE의 행"입니다. 숫자에는 영향이 없고 표 1의 `not_modelled` 114 / 366과 그 구성은 맞습니다. 문장만 고치면 됩니다.
2. `table_stage_kind.md`, `table_top20.md`의 머리글(`_head`)이 "shape status"의 6개 이름(confirmed, mismatch, contradicted, not_modelled, unpaired, not_in_graph)을 쓰면서 정의는 `shape_check.md`에만 있습니다(`_head`는 상태 개수 줄에 "(shape_check.md)"라고만 적음). 표만 결과 문서에 옮기면 `contradicted`나 `unpaired`가 무엇인지 독자가 알 수 없습니다. 옮길 때 `shape_check.md` 20번째 줄의 정의 문단(고칠 것 1을 반영한 것)을 함께 넣어야 합니다. `confirmed` / `mismatch`의 뜻(쌍이 맞춰진 행에서 CSV와 그래프 shape가 같음 / 다름)도 같이 필요합니다.

## 참고

1. 표 1 md의 glue 행은 S = 4에서 99행 6.879 ms(1.5%)입니다. 단계 쌍 밖에서 도는 dense 프레임 사이 reshape와 slice가 대부분입니다(ReshapeView 38행 5.663 ms). 합계에는 들어 있고 표에 `glue` 행으로 따로 나타납니다.
2. `layout`만 다른 `mismatch`는 12행씩(S = 1, S = 4; assemble 2행, register 10행): CSV는 ROW_MAJOR, 그래프는 TILE인 slice와 concat입니다(예: 행 6721, 6725). 이 행들은 그래프의 layout으로 보정되어 `padded` 열(패딩 바이트)이 TILE 패딩(예: 677 -> 704) 기준입니다. 실제 장치는 ROW_MAJOR라 패딩이 없습니다. 영향은 작고(assemble 데이터 이동 16.744 MB 논리 대 16.867 MB 패딩), 논리 열은 같습니다.
3. S = 4의 상위 20 컷 경계(20위 5.302053 ms, 21위 5.301899 ms)는 0.15 us 차이입니다. 컷 경계 순서는 안정적이지 않습니다(S = 1은 1.514 대 1.394 ms로 분명합니다).
4. 요청한 "바이어스가 있는 qkv linear"는 이 포트에 없습니다. 모든 qkv linear는 CSV에 INPUT_2가 없고(backbone, frame, global 각 24호출, S = 1과 S = 4) 바이어스가 있는 행렬곱은 proj, fc1, fc2, camera, register, dense의 linear입니다(S = 1 243행, S = 4 270행). 위 5절은 proj(6743)로 바이어스 열을 확인했습니다.
5. 데이터 이동의 `bytes moved`는 출력 바이트만 셉니다(문서에도 적혀 있음). FillPad나 Slice처럼 읽기 쪽이 크거나 일부만 쓰는 연산은 쓰기량과 다릅니다. 예: S = 1 행 8062 FillPad는 8192 B로 집계됐습니다(1행 슬라이스 전체 출력 크기).
6. 표 2의 `CORE COUNT`는 그룹 안 값을 `/`로 이은 것이며 이 데이터에서는 그룹마다 한 값입니다.
7. 데이터 이동 계산값의 합계에는 CSV shape만 쓰인 행(`csv only`, S = 1 127행)이 포함되고 그 바이트가 전체의 큰 몫입니다(S = 1 `not_modelled` 400.6 MB + contradicted 8.0 + unpaired 7.9 = 416.5 MB, 합계 1073.99 MB의 38.8%; S = 4는 1602.5 + 31.9 + 31.8 MB). 표의 `source` 열이 이 구성을 숫자(csv=graph / graph (csv differs) / csv only)로 보여 줍니다. 숨겨진 것은 없습니다.
8. 생성된 md에 해석이나 권고 문장은 없습니다(`_write_md`, `_head` 전체와 산출 md를 훑음). 정의 문구 두 군데만 가설적 표현입니다: `contradicted` 정의의 "copied shape of a cached program"(shape_check.md 20번째 줄)과 `FORMULAS`의 "(graph-corrected)". 사용자의 "사실만" 지시에 어긋나지는 않습니다.
9. `ops_marked.csv`는 행마다 `DEVICE FW DURATION [ns]`, `DEVICE KERNEL DURATION PER CORE MIN/MAX/AVG` 등 원시 열을 그대로 가지고 있습니다. per-RISC 열이 아니므로 사용자의 주의사항에 걸리지 않지만, 이 열들을 unpack/math/pack 분해로 읽지 않도록 문서에서 따로 쓰지 않는 편이 안전합니다(표에는 쓰이지 않음).

## 못 다룬 것

- 소스 전체 줄 읽기는 하지 않았습니다(쌍 맞추기, 계열 표, 계산식, 표 생성부만). `run_graph`(가짜 기록기)와 `segment`는 읽지 않았고, 그 결과는 그래프 JSON을 통한 행 수, 단계 수, 순서 일치로만 검증했습니다. 그래프 JSON 자체(`graph_S1.json`, `graph_S4.json`)를 가짜를 다시 돌려 재생성해 비교하지는 않았습니다.
- dense 단계의 `mismatch` 52행(S = 1) / 208행(S = 4)에 대해 코드와 한 줄씩 대조한 것은 호출 이름과 순서 수준입니다. DPT 헤드 코드 전체를 읽지는 않았습니다.
- 순방향별 FW 합계는 제 재계산과 표가 같음을 확인했으나(위 1절), `DEVICE FW DURATION`의 의미(FW 시작/끝 사이클)는 검증 범위 밖입니다.
- BFLOAT8_B / BFLOAT4_B 바이트 계수(1088/1024, 576/1024)는 이 데이터에 해당 dtype이 없어서 시험하지 못했습니다.
- 표 1, 2의 md 서식(열 정렬, 소수 자릿수)은 숫자 일치만 보았고 렌더링은 보지 않았습니다.

## 최종 판정

`table_stage_kind`(표 1과 계산값 표)와 `table_top20`(표 2)은 결과 문서에 현재 값 그대로 넣어도 됩니다. yes. 단, 위 "고칠 것" 2건(`not_modelled`의 문장 정정과 상태 이름 정의를 표와 함께 옮기기)은 같은 문서에서 처리해야 합니다. 숫자를 바꾸는 수정은 필요 없습니다.

## 수정분 재검증

재검증 시각: 2026-12-09 00:16. 대상: `port/device/profile_report.py` sha256 `86389452b883fae5`(이전 `64a2d303cfea6b9c`), `models/tests/test_profile_report.py` `fe969365d2ffca40`(36개). 저장소의 `report_S1`, `report_S4`는 이전 버전 산출물 그대로 두고, 새 도구로 두 S를 스크래치 폴더에 새로 빌드해 비교했습니다. 보드와 소스, `port/profile/`은 건드리지 않았습니다.

- 고칠 것 1 해결: `status_definitions()`(profile_report.py:179)의 `not_modelled` 정의가 "짝이 없는 행이며 Halo, Move, InterleavedToSharded, ShardedToInterleaved, Reshard, PaddedSlice, SliceWrite, 또는 가짜의 tilize / to_layout launch와 짝이 안 맞은 tilize/untilize 계열"입니다. 분류 코드(`NOT_EMITTED` 검사가 `contradicted` / `unpaired` 판정보다 앞에 있고 짝지어진 행은 제외)와 일치합니다. 나머지 다섯 상태 정의도 코드와 맞습니다: `contradicted` = 단계 그래프에 없는 shape이며 같은 해시가 앞에 있음, `not_in_graph` = 그래프에 없는 shape이며 앞선 같은 해시 없음, `unpaired` = 짝 없음, `not_modelled` 코드 아님, 모든 shape이 그래프에 있음, `confirmed` / `mismatch` = 순서 짝지음에서 비교 텐서가 같음 / 다름.
- 고칠 것 2 해결: 여섯 정의가 `table_stage_kind.md`, `table_top20.md`, `shape_check.md` 머리에 같은 문구로 들어갑니다(세 파일 모두 "Shape statuses:" 문단 추가, 구 20번째 줄의 틀린 문장은 사라짐).
- 숫자 불변: `programs.csv`, `op_kind_map.csv`, `shape_check.json`은 바이트까지 같습니다. `ops_marked.csv`는 `not_modelled` 행의 `shape_note`만 다릅니다(S = 1 114행, S = 4 366행 전부, 다른 칸 차이 0). 두 표 csv의 데이터 행은 S 둘 다 완전히 같고(행 수 같음) 머리글만 다릅니다(계산값 열에 "(계산값)" 붙음, 평문 계산값 열 남은 것 없음, 열 수 같음). 표 md는 정의 문단, 머리글, 점유율 행의 끝 빈 칸(이제 열 수가 다른 행과 같음)만 다르고 데이터 줄은 같습니다. `report.json`은 `table_stage_kind_notes` 키만 추가되고 나머지는 같습니다(합계 행 포함 설명, "합하면 각 행이 네 번 셈").
- 테스트 36 passed(1회). 새 산출물에 절대 홈 경로 문자열 없음.
- 막힘 0, 고칠 것 0, 참고 0(새로 생긴 것 없음, 이전 참고 1-9는 그대로 유효).
- 판정(버전 `86389452b883fae5`): 수정된 도구의 표는 결과 문서에 그대로 넣어도 됩니다(yes). 저장소의 `report_S*`는 이전 버전 산출물이므로 코디네이터가 새 도구로 다시 빌드하면 위 비교대로 정의 문단과 머리글만 바뀝니다.
