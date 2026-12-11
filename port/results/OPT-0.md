# OPT-0: fc2 두 프로그램의 설정 비교와 단독 측정 도구

상태(2026-12-11, 구현 에이전트):

- 1절과 2절은 검증 A차(`port/results/OPT-0_verify.md` `## A차: 1절과 2절`)를 거쳤고, 그 뒤 A차 항목을 반영해 고쳤습니다.
- 검증 B차(같은 파일 `## B차: 1·2절의 수정분, 3절, 4절`)가 그 수정분과 3절(3.1~3.5), 4절을 확인했습니다. 결과는 막힘 0, 고칠 것 1, 참고 10입니다.
- 그 뒤 B차의 F1, N1, N2, N3, N4, N5, N8, N9와 상태 문장을 반영해 다시 고쳤습니다. B차 뒤의 수정은 검증 C차(`port/results/OPT-0_verify.md`의 `## C차: B차 뒤의 수정분`)가 확인했습니다. 결과는 막힘 0, 고칠 것 0, 참고 2입니다. 이 문장을 두 곳(문서 머리와 4.4절)에 적은 것이 C차 뒤 이 문서의 유일한 수정입니다.
- 3.3절은 측정에 쓴 `op_bench.py`(`83e77b3`)와 측정 뒤 수정(`c2bbc14`)을 함께 적습니다.
- 자세한 상태는 4.4절에 있습니다.

## 1. 설정 덤프

2026-12-11, 구현 에이전트. 덤프 명령은 14:30:43~14:30:44 KST에 돌렸습니다(출력 파일의 수정 시각, `stat`). 보드를 열지 않았고, 실제 `ttnn`을 불러오지 않았고, `port/device/board_run.sh` 아래에서 아무것도 돌리지 않았습니다. 읽은 것은 P-5의 Tracy 실행 t4(S = 4)와 t1(S = 1)이 남긴 파일과 저장소의 소스뿐입니다.

사용자 지시(글자 그대로):

> 배경: P-5 S=4에서 fc2가 두 모양으로 불린다. backbone·frame은 1x4x689x4096(88코어, 0.516 ms/호출), global은 1x1x2756x4096(110코어, 0.310 ms/호출). 연산량과 kernel 설정은 같다. 사용자가 이 차이를 직접 분석하고 program_config를 정한다. 이 작업은 자료와 도구만 만든다. 설정값을 제안하거나 튜닝하지 않는다.
>
> 1. 설정 덤프 (보드 불필요)
>    - port/profile/t4/report_S4/ops_marked.csv와 t1 쪽에서 fc2 두 프로그램, 참고로 fc1, qkv, proj의 행을 뽑는다.
>    - 프로그램마다 적는다: ATTRIBUTES 전문(program_config 종류와 모든 필드, compute_kernel_config, 출력 dtype과 memory_config), 입력·출력의 모양과 메모리 배치, CORE COUNT, kernel 시간의 최솟값·중앙값·최댓값.
>    - CSV에 RISC별 시간 열(BRISC, NCRISC, TRISC0~2 kernel duration)이 있으면 같이 적는다. 없으면 없다고 적는다.
>    - 두 fc2의 필드를 나란히 놓은 표를 만들고, 다른 필드에 표시한다.

이 절은 자료만 적습니다. 두 프로그램의 시간이 왜 다른지, program_config를 어떻게 정할지는 적지 않습니다.

요약(출처는 각 절):

| 항목 | 결과 | 절 |
|---|---|---|
| S = 4의 fc2 프로그램 | 넷입니다: backbone `program_id` 16(입력 0 1x4x677x4096, 24호출, 88코어), frame 38(1x4x689x4096, 24호출, 88코어), global 53(1x1x2756x4096, 19호출, 110코어), register 72(1x1x68x4096, 5호출, 32코어). | 1.5 |
| S = 4 fc2 kernel 최솟값 / 중앙값 / 최댓값(ns) | 16: 512,368 / 516,245.5 / 519,321. 38: 507,470 / 516,073.5 / 521,110. 53: 303,654 / 306,419 / 317,451. 72: 77,268 / 77,519 / 77,656. | 1.5 |
| S = 1의 fc2 프로그램 | 셋입니다: backbone 16(1x1x677x4096, 24호출, 88코어), frame과 global이 함께 쓰는 38(1x1x689x4096, 43호출, 88코어), register 53(1x1x17x4096, 5호출, 32코어). | 1.5 |
| S = 1 fc2 kernel 최솟값 / 중앙값 / 최댓값(ns) | 16: 126,202 / 127,755.5 / 130,432. 38: 124,556 / 127,335 / 130,777. 53: 59,282 / 59,359 / 59,401. | 1.5 |
| RISC별 시간 열 | 원시 Tracy CSV에 있습니다. BRISC, NCRISC, TRISC0, TRISC1, TRISC2는 값이 있고 ERISC는 비어 있습니다. `ops_marked.csv`에는 없습니다(`profile_report.py`가 뺌). | 1.3 |
| S = 4 frame(38) 대 global(53)에서 다른 설정 필드 | program_config의 `out_block_h`(3 / 9)와 `per_core_M`(3 / 9), 입력 0과 출력 0의 모양, `CORE COUNT`(88 / 110), `COMPUTE KERNEL HASH`, `DATA MOVEMENT KERNEL HASH`, `TENSIX ... MAX KERNEL SIZE [B]` 다섯 열, `PM REQ I BW`, `PM REQ O BW`입니다. | 1.6 |
| S = 4 backbone(16) 대 frame(38) | ATTRIBUTES의 모든 필드, 타일 패딩 모양, `CORE COUNT`, 커널 소스·해시·크기가 같습니다. 다른 것은 논리 모양(677 / 689)과 그 모양에서 나온 값, 프로그램 해시, 시간 열입니다. | 1.6 |
| 과제 글의 숫자와의 대조 | 0.516 ms는 16과 38의 평균과 맞습니다. 0.310 ms는 53의 평균 309,458.316 ns를 소수 셋째 자리로 반올림한 0.309와 다릅니다. backbone의 입력 0은 1x4x689x4096이 아니라 1x4x677x4096입니다. | 1.5 |

### 1.1 도구와 명령

- 도구: `port/device/op_config_dump.py`(새 파일, 382줄, 18,404 바이트, sha256 `50856b0983e3ea01`, 파이썬 표준 라이브러리만). 보고서 폴더 하나를 읽고 마크다운을 표준 출력으로 냅니다. 파일을 쓰지 않습니다. 용도, 사용법, 셈하는 행, 역할 규칙은 파일 머리의 docstring에 있습니다.
- 처음 덤프를 만든 명령: 14:30:43~14:30:44 KST에 저장소 뿌리에서 세 도구 명령을 `&&` 사슬로 돌렸고, 같은 사슬 뒤에 `wc`, `sha256sum`, `diff`, `echo "exit $?"`가 있었습니다(이 문서의 첫 판). 이 수정에서는 그 사슬의 원문을 찾지 못했습니다. 첫 판은 출력 폴더 지정과 세 도구 명령만 `\`로 줄을 나눠 옮겼고, 출력 폴더로 세션의 임시 폴더 경로를 적었습니다(검증 A차 N4, N8).
- 다시 돌린 명령: 그래서 검증 뒤 수정 때(2026-12-11 19:05 KST, 명령 끝의 `date`) 같은 세 도구 명령과 확인 명령을 한 줄의 사슬로 다시 돌렸습니다. 검증 B차의 F1 뒤 같은 사슬을 한 번 더 돌렸고(19:41), 아래 출력은 그 19:41의 것입니다. 아래는 돌린 글자 그대로입니다. 바꾼 것은 임시 폴더(커밋하지 않음)의 경로 하나이고, 그 자리에 `<임시 폴더>`를 적었습니다. 저장소 뿌리에서 아무 빈 폴더를 `O`에 넣으면 같은 명령이 됩니다.

```
cd ~/tt-vggt-omega && O=<임시 폴더> && mkdir -p "$O" && python3 port/device/op_config_dump.py port/profile/t4/report_S4 --compare 38 53 > "$O/t4_38_53.md" && python3 port/device/op_config_dump.py port/profile/t4/report_S4 --compare 16 38 > "$O/t4_16_38.md" && python3 port/device/op_config_dump.py port/profile/t1/report_S1 > "$O/t1.md" && (cd "$O" && wc -l -c t4_38_53.md t4_16_38.md t1.md && sha256sum t4_38_53.md t4_16_38.md t1.md | awk '{print substr($1,1,16), $2}' && diff t4_38_53.md t4_16_38.md | head -n 1 && grep -n '^## Side by side' t4_38_53.md t4_16_38.md); echo "exit $?"; date '+%F %T %Z'
```

출력(그대로):

```
   898  95165 t4_38_53.md
   898  95133 t4_16_38.md
   751  70827 t1.md
  2547 261125 total
395c2d091fba3f8f t4_38_53.md
a987df4337929b8f t4_16_38.md
de9d82db661b93b1 t1.md
772c772
t4_38_53.md:772:## Side by side: program 38 and program 53
t4_16_38.md:772:## Side by side: program 16 and program 38
exit 0
2026-12-11 19:41:11 KST
```

- `grep` 두 줄의 순서: 이 명령을 돌린 셸(에이전트 환경)에서 `grep`은 실행 환경이 정의한 셸 함수였고, 함께 들어 있는 `ugrep`을 부릅니다(`type grep`). 그 출력에서 두 파일의 순서는 실행마다 달랐습니다. 19:05의 출력은 `t4_16_38.md`, `t4_38_53.md`의 순서였고(이 문서의 앞 판, 검증 B차 F1), 19:41의 출력은 위와 같이 인수 순서입니다. 시스템의 GNU grep 3.7(`command grep`)은 인수 순서대로 냅니다. 두 판의 다른 줄은 모두 같았습니다(`date` 줄 제외).
- 출력 파일(임시 폴더, 커밋하지 않음. 위 명령으로 다시 만들 수 있음). 줄, 바이트, sha256 앞 16자는 14:30의 처음 출력에 대해 이 문서의 첫 판이 적은 값과 19:05, 19:41에 다시 만든 출력이 같습니다:

| 파일 | 줄 | 바이트 | sha256 앞 16자 |
|---|---|---|---|
| `t4_38_53.md` | 898 | 95,165 | `395c2d091fba3f8f` |
| `t4_16_38.md` | 898 | 95,133 | `a987df4337929b8f` |
| `t1.md` | 751 | 70,827 | `de9d82db661b93b1` |

- 두 S = 4 출력은 771줄까지 같습니다. `diff`의 첫 줄이 `772c772`이고, 772줄은 두 파일 모두 마지막 절(`--compare`의 표)의 제목 줄입니다(위 출력).
- 1.2~1.8절에서 "출력 그대로"라고 적은 부분은 이 세 출력에서 옮긴 것입니다. 출력의 절 제목 줄은 이 문서의 소절 제목으로 바꿨고, 역할별 절은 제목 줄의 수준을 낮추고 끝에 "(S = n)"을 붙였습니다. 그 밖의 줄(표 머리와 칸의 영어 글 포함)은 바꾸지 않았습니다. 옮기는 일은 임시 폴더의 조립 스크립트가 했습니다(커밋하지 않음).

### 1.2 읽은 자료와 셈한 행

- 입력 파일은 모두 커밋하지 않는 `port/profile/` 아래에 있습니다(P-5 0.2절). sha256은 P-5 0.2절에 적힌 값과 모두 같습니다.

| 파일 | sha256 앞 16자 | P-5 0.2절의 값과 |
|---|---|---|
| `port/profile/t4/report_S4/ops_marked.csv` | `a193b8ce8a61c862` | 같음 |
| `port/profile/t4/report_S4/report.json` | `a5b05019a5159f81` | 같음 |
| `port/profile/t4/tracy/reports/2026_12_08_23_58_35/ops_perf_results_2026_12_08_23_58_35.csv` | `4ec021dc1e8643a4` | 같음 |
| `port/profile/t1/report_S1/ops_marked.csv` | `c96e0794b3fc639f` | 같음 |
| `port/profile/t1/report_S1/report.json` | `8f38d67bb5ebbd76` | 같음 |
| `port/profile/t1/tracy/reports/2026_12_08_23_52_35/ops_perf_results_2026_12_08_23_52_35.csv` | `bc7d0f2aafe3add6` | 같음 |

- 셈한 행: `ops_marked.csv`의 모든 행입니다. 이 파일은 `profile_report.py build`가 Tracy op CSV에서 마지막 `P5_FWD_*_marked` signpost 쌍(순전파 3) 안의 op 행만 옮긴 것입니다(`profile_report.py` 머리말 18-20줄, `report.json` `selected_forward`). P-5 3·4절의 표와 호출당 평균도 이 행으로 만들었습니다(P-5 3.1절).
- 행 수는 S = 4 2,954행, S = 1 2,044행입니다(아래 도구 출력 머리. `report.json` `marked.ops`와 같음).
- 같은 실행의 나머지 세 순전파(warm 하나, plain 둘)의 행은 셈하지 않았습니다.
- RISC별 열은 `ops_marked.csv`에 없으므로 원시 CSV(`report.json` `inputs.csv.path`)의 데이터 행 `csv_row`에서 가져왔습니다. 도구는 원시 CSV의 sha256이 `report.json`의 값과 같은지 확인하고, 다르면 멈춥니다. 도구는 이은 모든 행에서 OP CODE, GLOBAL CALL COUNT, PROGRAM HASH, DEVICE KERNEL DURATION [ns]가 같은지 확인하고, 다르면 멈춥니다. 두 S 모두 모든 행에서 같았습니다.
- 시간 값은 값이 있는 행의 최솟값 / 중앙값 / 최댓값입니다(`statistics.median`). 행 수가 짝수면 중앙값은 가운데 두 값의 평균이라 `.5`가 붙을 수 있습니다. 표의 괄호 안 수는 값이 있는 행의 수입니다. 평균은 "프로그램 요약" 표(1.5절)에만 있습니다.
- `ATTRIBUTES`는 `'키': '값'` 쌍으로 나누고, `이름(a=1;b=2)` 꼴의 값은 필드로 나눕니다. 괄호 안의 `;`에서는 나누지 않습니다. 쌍을 다시 이은 글이 원문과 다르면 도구가 멈춥니다.
- 도구 밖의 별도 확인: 두 CSV의 행렬곱 행 전부(S = 4 606행, S = 1 495행. `op_kind_map.csv`의 `MatmulDeviceOperation` `rows_in_marked_forward`와 같은 수)에서 이 나누기가 원문으로 다시 이어졌습니다.

S = 4 출력의 머리(그대로):

- Rows: `port/profile/t4/report_S4/ops_marked.csv`, 2954 op rows = forward `P5_FWD_BEGIN_3_marked` (report.json `selected_forward.rule`: the last P5_FWD_*_marked pair in the CSV).
- Raw CSV: `port/profile/t4/tracy/reports/2026_12_08_23_58_35/ops_perf_results_2026_12_08_23_58_35.csv`, sha256 `4ec021dc1e8643a4` = report.json `inputs.csv.sha256`, 107 columns; ops_marked.csv has 134. Joined on `csv_row`: OP CODE, GLOBAL CALL COUNT, PROGRAM HASH, DEVICE KERNEL DURATION [ns] equal in all 2954 rows.
- Raw-CSV columns not in ops_marked.csv (taken from the raw CSV): `DEVICE BRISC KERNEL DURATION [ns]`, `DEVICE NCRISC KERNEL DURATION [ns]`, `DEVICE TRISC0 KERNEL DURATION [ns]`, `DEVICE TRISC1 KERNEL DURATION [ns]`, `DEVICE TRISC2 KERNEL DURATION [ns]`, `DEVICE ERISC KERNEL DURATION [ns]`.

S = 1 출력의 머리(그대로):

- Rows: `port/profile/t1/report_S1/ops_marked.csv`, 2044 op rows = forward `P5_FWD_BEGIN_3_marked` (report.json `selected_forward.rule`: the last P5_FWD_*_marked pair in the CSV).
- Raw CSV: `port/profile/t1/tracy/reports/2026_12_08_23_52_35/ops_perf_results_2026_12_08_23_52_35.csv`, sha256 `bc7d0f2aafe3add6` = report.json `inputs.csv.sha256`, 107 columns; ops_marked.csv has 134. Joined on `csv_row`: OP CODE, GLOBAL CALL COUNT, PROGRAM HASH, DEVICE KERNEL DURATION [ns] equal in all 2044 rows.
- Raw-CSV columns not in ops_marked.csv (taken from the raw CSV): `DEVICE BRISC KERNEL DURATION [ns]`, `DEVICE NCRISC KERNEL DURATION [ns]`, `DEVICE TRISC0 KERNEL DURATION [ns]`, `DEVICE TRISC1 KERNEL DURATION [ns]`, `DEVICE TRISC2 KERNEL DURATION [ns]`, `DEVICE ERISC KERNEL DURATION [ns]`.

### 1.3 RISC별 시간 열

답: RISC별 열은 원시 Tracy CSV에 있고, `ops_marked.csv`에는 없습니다.

- 원시 CSV(107열)에 `DEVICE BRISC KERNEL DURATION [ns]`, `DEVICE NCRISC KERNEL DURATION [ns]`, `DEVICE TRISC0 KERNEL DURATION [ns]`, `DEVICE TRISC1 KERNEL DURATION [ns]`, `DEVICE TRISC2 KERNEL DURATION [ns]`, `DEVICE ERISC KERNEL DURATION [ns]`의 여섯 열이 있습니다(0부터 센 원시 열 번호 25-30).
- `profile_report.py`는 이 여섯 열을 `ops_marked.csv`에 쓰지 않습니다(머리말 40-41줄, `report.json` `per_risc_columns_dropped`).
- 그래서 `ops_marked.csv`는 134열입니다(원시 107열 − 여섯 열 + 생성기가 더한 33열, 계산).
- 네 역할의 행(S = 4 288행, S = 1 288행)에서 BRISC, NCRISC, TRISC0, TRISC1, TRISC2의 다섯 열은 모든 행에 값이 있습니다.
- 같은 행에서 ERISC 열은 모든 행이 비어 있습니다.
- 이 열의 뜻에 대해 P-5 3.1절은 "사용자가 알려 준 대로 이 열은 각 RISC에서의 op 전체 구간이고 unpack·math·pack의 분해가 아니"라고 적습니다. 이 절은 그 이상을 확인하지 않았습니다.
- 값은 1.7·1.8절의 역할별 "timing columns" 표와 1.6절의 나란히 놓은 표에 있습니다.

근거: 원시 CSV 머리에서 이름이 `[ns]`, `(%)`, `TS`, `CYCLE`로 끝나는 열 전부입니다(S = 4 출력 그대로). S = 1 출력의 같은 표는 이 표와 글자까지 같습니다(이 문서를 조립한 스크립트의 `assert`로 확인). 이 네 꼴에 들지 않는 나머지 원시 열의 이름에는 `TIME`, `DURATION`, `LATENCY`, `[us]`, `[ms]`가 들어가지 않습니다(두 원시 CSV의 머리 전체를 정규식으로 확인).

Columns whose name ends in `[ns]` or `(%)` (summarised below) or `TS` / `CYCLE` (absolute stamps, listed only). Rows with a value: among the rows matched by a role.

| raw column # (0-based) | column | in ops_marked.csv | rows with a value |
|---|---|---|---|
| 11 | `HOST START TS` | yes | 288 / 288 |
| 12 | `HOST END TS` | yes | 288 / 288 |
| 13 | `HOST DURATION [ns]` | yes | 288 / 288 |
| 14 | `DEVICE FW START CYCLE` | yes | 288 / 288 |
| 15 | `DEVICE FW END CYCLE` | yes | 288 / 288 |
| 16 | `OP TO OP LATENCY [ns]` | yes | 288 / 288 |
| 17 | `OP TO OP LATENCY BR/NRISC START [ns]` | yes | 288 / 288 |
| 18 | `DEVICE FW DURATION [ns]` | yes | 288 / 288 |
| 19 | `DEVICE KERNEL DURATION [ns]` | yes | 288 / 288 |
| 20 | `DEVICE KERNEL DURATION DM START [ns]` | yes | 288 / 288 |
| 21 | `DEVICE KERNEL DURATION PER CORE MIN [ns]` | yes | 0 / 288 |
| 22 | `DEVICE KERNEL DURATION PER CORE MAX [ns]` | yes | 0 / 288 |
| 23 | `DEVICE KERNEL DURATION PER CORE AVG [ns]` | yes | 0 / 288 |
| 24 | `DEVICE KERNEL FIRST TO LAST START [ns]` | yes | 288 / 288 |
| 25 | `DEVICE BRISC KERNEL DURATION [ns]` | no | 288 / 288 |
| 26 | `DEVICE NCRISC KERNEL DURATION [ns]` | no | 288 / 288 |
| 27 | `DEVICE TRISC0 KERNEL DURATION [ns]` | no | 288 / 288 |
| 28 | `DEVICE TRISC1 KERNEL DURATION [ns]` | no | 288 / 288 |
| 29 | `DEVICE TRISC2 KERNEL DURATION [ns]` | no | 288 / 288 |
| 30 | `DEVICE ERISC KERNEL DURATION [ns]` | no | 0 / 288 |
| 31 | `DEVICE COMPUTE CB WAIT FRONT [ns]` | yes | 0 / 288 |
| 32 | `DEVICE COMPUTE CB RESERVE BACK [ns]` | yes | 0 / 288 |
| 33 | `DISPATCH TOTAL CQ CMD OP TIME [ns]` | yes | 0 / 288 |
| 34 | `DISPATCH GO SEND WAIT TIME [ns]` | yes | 0 / 288 |
| 94 | `PM IDEAL [ns]` | yes | 288 / 288 |
| 95 | `PM COMPUTE [ns]` | yes | 288 / 288 |
| 96 | `PM BANDWIDTH [ns]` | yes | 288 / 288 |
| 99 | `PM FPU UTIL (%)` | yes | 288 / 288 |
| 100 | `NOC UTIL (%)` | yes | 0 / 288 |
| 101 | `MULTICAST NOC UTIL (%)` | yes | 0 / 288 |
| 102 | `DRAM BW UTIL (%)` | yes | 0 / 288 |
| 103 | `DRAM BW UTIL PER CTRL (%)` | yes | 0 / 288 |
| 104 | `ETH BW UTIL (%)` | yes | 0 / 288 |
| 105 | `NPE CONG IMPACT (%)` | yes | 0 / 288 |
| 106 | `TT_DNN_DEVICE_OP_TT_HOST_FUNC [ns]` | yes | 288 / 288 |

- 네 역할의 288행 모두에서 비어 있는 열: `DEVICE KERNEL DURATION PER CORE MIN/MAX/AVG [ns]`, `DEVICE ERISC KERNEL DURATION [ns]`, `DEVICE COMPUTE CB WAIT FRONT [ns]`, `DEVICE COMPUTE CB RESERVE BACK [ns]`, `DISPATCH TOTAL CQ CMD OP TIME [ns]`, `DISPATCH GO SEND WAIT TIME [ns]`, `NOC UTIL (%)`, `MULTICAST NOC UTIL (%)`, `DRAM BW UTIL (%)`, `DRAM BW UTIL PER CTRL (%)`, `ETH BW UTIL (%)`, `NPE CONG IMPACT (%)`(위 표, 두 S 같음).
- `TS`와 `CYCLE` 네 열은 절대 시각이라 최솟값 / 중앙값 / 최댓값을 내지 않았습니다.
- `PM ...` 열이 무엇을 뜻하는지는 확인하지 않았습니다.

### 1.4 역할을 가린 규칙

- 규칙: OP CODE가 `MatmulDeviceOperation` 또는 `MinimalMatmulDeviceOperation`이고, 입력 1(가중치)의 논리 모양, 입력 2(바이어스)의 논리 모양 또는 없음, 출력 0의 dtype이 아래 표와 같으면 그 역할입니다(도구의 `ROLES`).
- 단계(`stage`)와 `graph_call`은 규칙에 넣지 않았고, 결과를 확인하는 데만 썼습니다.
- 소스의 근거: `models/demos/vggt_omega/tt/ttnn_vggt_omega.py`의 `_attention`(595줄~)과 `_block`(643줄~)에서 qkv는 599줄 `self._linear(n, p["qkv_w"], p["qkv_b"])`, proj는 652줄 `self._linear(ctx, p["proj_w"], p["proj_b"], fp32_out=True)`, fc1은 665줄 `self._linear(n2, p["fc1_w"], p["fc1_b"])`, fc2는 669줄 `self._linear(h2, p["fc2_w"], p["fc2_b"], fp32_out=True)`입니다. 이 절의 줄 번호는 커밋 `5b5409a`의 파일입니다(이 파일은 `bb37f0b`에서도 같음). 커밋 `3b3f799`가 `program_configs` 통로를 더해 줄이 옮겨졌고, 지금 파일의 줄 번호는 2.1절과 2.2절에 있습니다(fc2 호출은 726줄).
- `_linear`(546-564줄)는 `fp32_out=True`일 때 `dtype=ttnn.float32`와 HiFi4 kernel 설정을 넘깁니다. 그래서 규칙의 출력 dtype은 proj·fc2가 FLOAT32, qkv·fc1이 BFLOAT16입니다. CSV의 값도 그렇습니다(아래 표).
- `qkv_b`는 체크포인트에 qkv 바이어스가 없으면 `None`입니다(414줄). 두 CSV의 qkv 행에는 입력 2가 없습니다(P-5 3.5절에도 같은 사실).
- 두 실행에는 `MinimalMatmulDeviceOperation` 행이 0개입니다(`op_kind_map.csv` `rows_in_marked_forward`).
- 도구는 역할에 걸린 행이 하나라도 있는 `program_id`의 모든 행을 그 프로그램으로 세고, 역할에 걸리지 않은 행이 섞였는지는 검사하지 않습니다(검증 A차 N7). 이 두 CSV에서는 네 역할의 모든 프로그램에서 모든 행이 그 역할에 걸립니다(검증 뒤 수정 때, 도구의 `Folder`로 프로그램마다 행 수와 역할 일치 행 수를 견준 임시 확인, 커밋하지 않음, 어긋난 프로그램 0개).

S = 4(출력 그대로):

| role | OP CODE | input 1 (logical) | input 2 (logical) | output 0 dtype |
|---|---|---|---|---|
| fc2 | MatmulDeviceOperation or MinimalMatmulDeviceOperation | 1x1x4096x1024 | 1x1x1x1024 | FLOAT32 |
| fc1 | MatmulDeviceOperation or MinimalMatmulDeviceOperation | 1x1x1024x4096 | 1x1x1x4096 | BFLOAT16 |
| qkv | MatmulDeviceOperation or MinimalMatmulDeviceOperation | 1x1x1024x3072 | absent | BFLOAT16 |
| proj | MatmulDeviceOperation or MinimalMatmulDeviceOperation | 1x1x1024x1024 | 1x1x1x1024 | FLOAT32 |

| role | matched rows by stage |
|---|---|
| fc2 | backbone:24, frame:24, global:19, register:5 |
| fc1 | backbone:24, frame:24, global:19, register:5 |
| qkv | backbone:24, frame:24, global:19, register:5 |
| proj | backbone:24, frame:24, global:19, register:5 |

Block order (matched rows of one stage instance, CSV row order, read as qkv, proj, fc1, fc2 repeating):

| stage | stage instances | instances in that order | matched rows |
|---|---|---|---|
| backbone | 24 | 24 | 96 |
| frame | 24 | 24 | 96 |
| global | 19 | 19 | 76 |
| register | 5 | 5 | 20 |

Matmul rows matched by no role whose input 1 has a 1024, 3072 or 4096 dim (last two dims):

| program_id | stage | input 0 | input 1 | input 2 | output 0 dtype | rows |
|---|---|---|---|---|---|---|
| 100 | camera | 1x1x4x2048 | 1x1x2048x1024 | 1x1x1x1024 | BFLOAT16 | 1 |
| 101 | camera | 1x1x4x1024 | 1x1x1024x32 | 1x1x1x32 | FLOAT32 | 1 |
| 131 | dense | 1x1x689x2048 | 1x1x2048x1024 | 1x1x1x1024 | BFLOAT16 | 8 |
| 132 | dense | 1x1x672x689 | 1x1x689x1024 | absent | BFLOAT16 | 8 |

S = 1(출력 그대로):

| role | OP CODE | input 1 (logical) | input 2 (logical) | output 0 dtype |
|---|---|---|---|---|
| fc2 | MatmulDeviceOperation or MinimalMatmulDeviceOperation | 1x1x4096x1024 | 1x1x1x1024 | FLOAT32 |
| fc1 | MatmulDeviceOperation or MinimalMatmulDeviceOperation | 1x1x1024x4096 | 1x1x1x4096 | BFLOAT16 |
| qkv | MatmulDeviceOperation or MinimalMatmulDeviceOperation | 1x1x1024x3072 | absent | BFLOAT16 |
| proj | MatmulDeviceOperation or MinimalMatmulDeviceOperation | 1x1x1024x1024 | 1x1x1x1024 | FLOAT32 |

| role | matched rows by stage |
|---|---|
| fc2 | backbone:24, frame:24, global:19, register:5 |
| fc1 | backbone:24, frame:24, global:19, register:5 |
| qkv | backbone:24, frame:24, global:19, register:5 |
| proj | backbone:24, frame:24, global:19, register:5 |

Block order (matched rows of one stage instance, CSV row order, read as qkv, proj, fc1, fc2 repeating):

| stage | stage instances | instances in that order | matched rows |
|---|---|---|---|
| backbone | 24 | 24 | 96 |
| frame | 24 | 24 | 96 |
| global | 19 | 19 | 76 |
| register | 5 | 5 | 20 |

Matmul rows matched by no role whose input 1 has a 1024, 3072 or 4096 dim (last two dims):

| program_id | stage | input 0 | input 1 | input 2 | output 0 dtype | rows |
|---|---|---|---|---|---|---|
| 75 | camera | 1x1x1x2048 | 1x1x2048x1024 | 1x1x1x1024 | BFLOAT16 | 1 |
| 76 | camera | 1x1x1x1024 | 1x1x1024x32 | 1x1x1x32 | FLOAT32 | 1 |
| 105 | dense | 1x1x689x2048 | 1x1x2048x1024 | 1x1x1x1024 | BFLOAT16 | 2 |
| 106 | dense | 1x1x672x689 | 1x1x689x1024 | absent | BFLOAT16 | 2 |

규칙이 모호할 수 있는 곳(사실만):

- 규칙은 가중치의 모양, 바이어스의 유무와 모양, 출력 dtype만 봅니다. 같은 모양과 dtype의 linear가 트랜스포머 블록 밖에 있으면 그것도 같은 역할로 잡힙니다.
- 이 두 CSV에서는 네 역할의 행이 모두 backbone, frame, global, register 단계에만 있습니다. 역할마다 24 / 24 / 19 / 5행이고 두 S가 같습니다(위 표).
- 규칙에 걸리지 않은 행렬곱 가운데 가중치의 마지막 두 차원에 1024, 3072, 4096이 있는 것은 S = 4에서 네 프로그램(camera 100·101, dense 131·132), S = 1에서 네 프로그램(camera 75·76, dense 105·106)입니다(위 표).
- 그 가운데 가중치가 1x1x1024x1024인 행은 없습니다. 헤드(camera, dense)에 1024 → 1024 linear는 이 두 CSV에 없습니다.
- 가중치 1x1x2048x1024에 바이어스 1x1x1x1024인 행(S = 4 camera 100과 dense 131, S = 1 camera 75와 dense 105)은 K가 2048이고 출력이 BFLOAT16이라 proj에 걸리지 않습니다.
- 블록 순서 검사: 단계 인스턴스마다 규칙에 걸린 행을 CSV 행 순서로 읽으면, 모든 인스턴스(두 S 각 72개)가 qkv, proj, fc1, fc2의 되풀이입니다(위 "Block order" 표). 이 순서는 소스의 호출 순서(599, 652, 665, 669줄)와 같습니다.
- 네 역할의 288행은 두 S 모두 모양 대조 상태가 `confirmed`이고, 짝지은 파이썬 호출이 `linear`입니다(1.7·1.8절 표의 `shape_status (rows)`, `graph_call op (rows)` 줄. 상태의 정의는 P-5 3.5절).
- 다른 노브(예: `VGGT_FUSED_MATMUL`)나 다른 S의 실행에서 이 규칙이 같은 행만 고르는지는 확인하지 않았습니다.

### 1.5 프로그램 요약과 과제 글의 숫자

- `program_id`는 보고서 폴더마다 따로 매긴 번호입니다. S = 4의 16과 S = 1의 16은 서로 다른 프로그램입니다(PROGRAM HASH가 다름).
- S = 1에서는 frame과 global의 입력이 같은 모양(1x1x689x…)이라 한 프로그램을 함께 씁니다(fc2 38, fc1 37, qkv 27, proj 36). 아래 S = 1 표는 이 프로그램을 단계별 줄과 `(all)` 줄로 나눠 적습니다.
- 한 단계만 쓰는 프로그램의 `kernel mean ns`와 S = 1 38의 `(all)` 줄 값은 `programs.csv`의 `kernel_ns_mean`과 같습니다(S = 4 16·38·53과 S = 1 16·38·53을 대조). 단계별 줄(S = 1 38의 frame, global)의 평균은 `programs.csv`에 없는 값입니다.

S = 4(출력 그대로):

Kernel = `DEVICE KERNEL DURATION [ns]`.

| role | program_id | PROGRAM HASH | stage | calls | CORE COUNT (rows) | input 0 logical | kernel min ns | kernel median ns | kernel max ns | kernel mean ns |
|---|---|---|---|---|---|---|---|---|---|---|
| fc2 | 16 | 5850419204498830066 | backbone | 24 | 88:24 | 1x4x677x4096 | 512368 | 516245.5 | 519321 | 515970.333 |
| fc2 | 38 | 9248499247620903282 | frame | 24 | 88:24 | 1x4x689x4096 | 507470 | 516073.5 | 521110 | 516284.125 |
| fc2 | 53 | 3162117444530246255 | global | 19 | 110:19 | 1x1x2756x4096 | 303654 | 306419 | 317451 | 309458.316 |
| fc2 | 72 | 7288980269390440654 | register | 5 | 32:5 | 1x1x68x4096 | 77268 | 77519 | 77656 | 77493.2 |
| fc1 | 14 | 14117399787469324158 | backbone | 24 | 88:24 | 1x4x677x1024 | 285647 | 288578.5 | 291022 | 288496.958 |
| fc1 | 37 | 11058155722150451668 | frame | 24 | 88:24 | 1x4x689x1024 | 286751 | 289046.5 | 292261 | 289146.583 |
| fc1 | 52 | 573663393290105140 | global | 19 | 110:19 | 1x1x2756x1024 | 191956 | 193733 | 195849 | 193773.158 |
| fc1 | 71 | 10544541926471750402 | register | 5 | 64:5 | 1x1x68x1024 | 28755 | 29087 | 29188 | 29024 |
| qkv | 3 | 109950996805399503 | backbone | 24 | 88:24 | 1x4x677x1024 | 225356 | 226765.5 | 230189 | 226949.792 |
| qkv | 27 | 9541782626304592446 | frame | 24 | 88:24 | 1x4x689x1024 | 224670 | 227573.5 | 230447 | 227823.625 |
| qkv | 43 | 14380328712798605076 | global | 19 | 110:19 | 1x1x2756x1024 | 151866 | 153616 | 155236 | 153765.684 |
| qkv | 62 | 15581972572379571508 | register | 5 | 96:5 | 1x1x68x1024 | 30185 | 30316 | 30517 | 30318.2 |
| proj | 11 | 10834777717469207727 | backbone | 24 | 88:24 | 1x4x677x1024 | 167587 | 168611.5 | 170961 | 168667.375 |
| proj | 36 | 13388833197550617032 | frame | 24 | 88:24 | 1x4x689x1024 | 167559 | 168798.5 | 170182 | 168682.833 |
| proj | 51 | 6791028468993710483 | global | 19 | 110:19 | 1x1x2756x1024 | 111640 | 113664 | 115179 | 113420.737 |
| proj | 70 | 167619932515814091 | register | 5 | 32:5 | 1x1x68x1024 | 22965 | 23130 | 23302 | 23131 |

S = 1(출력 그대로):

Kernel = `DEVICE KERNEL DURATION [ns]`.

| role | program_id | PROGRAM HASH | stage | calls | CORE COUNT (rows) | input 0 logical | kernel min ns | kernel median ns | kernel max ns | kernel mean ns |
|---|---|---|---|---|---|---|---|---|---|---|
| fc2 | 16 | 17398010738707111795 | backbone | 24 | 88:24 | 1x1x677x4096 | 126202 | 127755.5 | 130432 | 127760.708 |
| fc2 | 38 | 15045621528811879680 | frame | 24 | 88:24 | 1x1x689x4096 | 124556 | 127350 | 130777 | 127590 |
| fc2 | 38 | 15045621528811879680 | global | 19 | 88:19 | 1x1x689x4096 | 125001 | 127335 | 130095 | 127428.842 |
| fc2 | 38 | 15045621528811879680 | (all) | 43 | 88:43 | 1x1x689x4096 | 124556 | 127335 | 130777 | 127518.791 |
| fc2 | 53 | 12577147875293095133 | register | 5 | 32:5 | 1x1x17x4096 | 59282 | 59359 | 59401 | 59346.8 |
| fc1 | 14 | 329680945407563631 | backbone | 24 | 88:24 | 1x1x677x1024 | 71277 | 72541.5 | 73662 | 72470.5 |
| fc1 | 37 | 10325917785726624371 | frame | 24 | 88:24 | 1x1x689x1024 | 71490 | 72349 | 73839 | 72398 |
| fc1 | 37 | 10325917785726624371 | global | 19 | 88:19 | 1x1x689x1024 | 71107 | 72324 | 74038 | 72485.474 |
| fc1 | 37 | 10325917785726624371 | (all) | 43 | 88:43 | 1x1x689x1024 | 71107 | 72344 | 74038 | 72436.651 |
| fc1 | 52 | 992723746239945526 | register | 5 | 64:5 | 1x1x17x1024 | 22479 | 22709 | 22939 | 22736.6 |
| qkv | 3 | 5262603858375083611 | backbone | 24 | 88:24 | 1x1x677x1024 | 57267 | 58200.5 | 58967 | 58074.792 |
| qkv | 27 | 3331193592609134428 | frame | 24 | 88:24 | 1x1x689x1024 | 56926 | 57880 | 58581 | 57912.208 |
| qkv | 27 | 3331193592609134428 | global | 19 | 88:19 | 1x1x689x1024 | 56533 | 58089 | 58492 | 57898.421 |
| qkv | 27 | 3331193592609134428 | (all) | 43 | 88:43 | 1x1x689x1024 | 56533 | 57980 | 58581 | 57906.116 |
| qkv | 43 | 8523959813425153330 | register | 5 | 96:5 | 1x1x17x1024 | 24470 | 24501 | 24542 | 24503.8 |
| proj | 11 | 3640955934034465524 | backbone | 24 | 88:24 | 1x1x677x1024 | 42106 | 42567.5 | 43542 | 42680.792 |
| proj | 36 | 4918534654381752768 | frame | 24 | 88:24 | 1x1x689x1024 | 41947 | 42538 | 43376 | 42589.083 |
| proj | 36 | 4918534654381752768 | global | 19 | 88:19 | 1x1x689x1024 | 42099 | 42547 | 43380 | 42520.053 |
| proj | 36 | 4918534654381752768 | (all) | 43 | 88:43 | 1x1x689x1024 | 41947 | 42547 | 43380 | 42558.581 |
| proj | 51 | 9534675389966786709 | register | 5 | 32:5 | 1x1x17x1024 | 16194 | 16219 | 16243 | 16219.8 |

과제 글의 숫자와의 대조(S = 4. 자료의 출처는 위 S = 4 표와 1.6절 표):

| 과제 글 | 자료 | 대조 |
|---|---|---|
| backbone·frame은 1x4x689x4096 | frame(38)의 입력 0은 1x4x689x4096입니다. backbone(16)의 입력 0은 1x4x677x4096입니다. 둘의 타일 패딩 모양은 모두 1x4x704x4096입니다. | backbone은 다릅니다(677행). |
| 88코어 | 16과 38의 `CORE COUNT`는 모든 행(24행, 24행)에서 88입니다. | 같습니다. |
| 0.516 ms/호출 | kernel 평균은 515,970.333 ns(16), 516,284.125 ns(38)입니다. 중앙값은 516,245.5 ns, 516,073.5 ns입니다. | 평균을 ms 소수 셋째 자리로 반올림하면 둘 다 0.516입니다(계산). |
| global은 1x1x2756x4096 | 53의 입력 0은 1x1x2756x4096(패딩 1x1x2784x4096)입니다. | 같습니다. |
| 110코어 | 53의 `CORE COUNT`는 모든 행(19행)에서 110입니다. `AVAILABLE WORKER CORE COUNT`도 110입니다. | 같습니다. |
| 0.310 ms/호출 | kernel 평균은 309,458.316 ns이고 중앙값은 306,419 ns입니다. P-5 3.4절 표 2의 `mean ms/call`은 0.3095입니다. | 평균을 ms 소수 셋째 자리로 반올림하면 0.309입니다(계산). 0.310은 0.3095를 다시 반올림한 값으로 보입니다(추론). |
| 연산량은 같다 | `profile_report.py`의 계산값 `macs`(논리 모양)는 38과 53 모두 11,559,501,824입니다. 타일 패딩 모양의 `macs_padded`는 11,811,160,064(38), 11,676,942,336(53)입니다. backbone(16)의 `macs`는 11,358,175,232입니다. | 논리 모양으로는 38과 53이 같고, 패딩 모양으로는 다릅니다. |
| kernel 설정은 같다 | `compute_kernel_config`의 여섯 필드와 `MATH FIDELITY` 열(HiFi4)은 38과 53이 같습니다. `COMPUTE KERNEL SOURCE`도 같습니다. `COMPUTE KERNEL HASH`는 다릅니다. | compute_kernel_config는 같습니다. 커널 해시가 무엇으로 정해지는지는 확인하지 않았습니다. |

### 1.6 S = 4 fc2 두 프로그램 나란히: frame(38)과 global(53)

명령 `--compare 38 53`의 표입니다(`t4_38_53.md` 그대로). 두 값이 다르면 `differs` 칸에 `≠`가 있습니다. 시간 열의 줄은 최솟값 / 중앙값 / 최댓값을 견주고 괄호 안의 행 수는 견주지 않습니다.

표가 덮는 것은 도구가 고른 아래 여섯 묶음입니다(`op_config_dump.py`의 `Folder.fields`와 `field_table`을 읽음). 표 바로 위 영어 줄의 "Every field one row"는 도구가 찍은 글 그대로이고, 뜻은 이 여섯 묶음입니다(검증 A차 N1).

1. 프로그램을 가리키는 여섯 줄: `program_id`, `PROGRAM HASH`, 그리고 `stage`, `shape_status`, `graph_call` 열과 행 수의 세기(`stage (rows)`, `calls (rows)`, `shape_status (rows)`, `graph_call op (rows)`).
2. `ATTRIBUTES`: 서로 다른 글의 수와, 첫 행 `ATTRIBUTES`의 모든 키와 필드.
3. 입력·출력 슬롯마다 논리 모양, 패딩 모양, layout, dtype, memory. `INPUT_n_*`와 `OUTPUT_n_*` 42열(S = 4)을 슬롯마다 다섯 줄로 묶은 것입니다.
4. `OP CODE`부터의 원시 열 가운데 `ATTRIBUTES`, `INPUT_*`/`OUTPUT_*`, 이름이 `[ns]`·`(%)`로 끝나는 열, `TS`·`CYCLE`로 끝나는 열을 뺀 29열. 이 가운데 두 프로그램의 모든 행이 빈 열 넷은 표 아래 "Empty in every row" 줄에, 프로그램 안에서 값이 바뀌는 `GLOBAL CALL COUNT`는 "Not constant" 줄에 있고, 나머지 24열(`PROGRAM HASH` 포함)이 표의 줄입니다.
5. `profile_report.py`의 계산 열 일곱(`computed:` 줄): `macs`, `macs_padded`, `bias_adds`, `in_bytes`, `in_bytes_padded`, `out_bytes`, `out_bytes_padded`.
6. 원시 CSV에서 이름이 `[ns]`·`(%)`로 끝나는 열 가운데 두 프로그램 어느 쪽에든 값이 있는 열의 최솟값 / 중앙값 / 최댓값(17줄, RISC별 다섯 열 포함). 값이 하나도 없는 시간 열(1.3절 표의 `0 / 288` 열)은 표에도 표 아래 줄에도 나오지 않습니다.

`ops_marked.csv`(134열)에서 이 표에 나오지 않는 열은 다음 26열입니다(S = 4 머리글에서 셈, 도구 코드의 고르는 규칙과 대조):

- `profile_report.py`가 더한 열 22개: `csv_row`, `stage_instance`, `op_kind`, `shape_source`, `pair_basis`, `graph_inputs`, `graph_outputs`, `shape_note`, `same_hash_earlier`, `hash_first`, `bytes_moved`, `bytes_moved_padded`, `_csv`로 끝나는 아홉 열(`macs_csv`, `macs_padded_csv`, `bias_adds_csv`, `in_bytes_csv`, `in_bytes_padded_csv`, `out_bytes_csv`, `out_bytes_padded_csv`, `bytes_moved_csv`, `bytes_moved_padded_csv`), `computed_note`.
- 절대 시각 네 열: `HOST START TS`, `HOST END TS`, `DEVICE FW START CYCLE`, `DEVICE FW END CYCLE`(1.3절 표에만 이름이 있음).

이 26열을 38(24행)과 53(19행)에서 견준 결과입니다(검증 B차 N1 뒤 이 문서 작성자가 `ops_marked.csv`에서 다시 셈, 임시 확인, 커밋하지 않음). 검증 A차는 다른 열을 `macs_padded_csv`와 `graph_inputs` 둘이라고 적었지만, 다섯입니다.

- 프로그램 안에서 한 값이고 38과 53 사이에서 다른 열(5): `graph_inputs`, `graph_outputs`, `macs_padded_csv`, `in_bytes_padded_csv`, `out_bytes_padded_csv`. 같은 정보(입력 0과 출력 0의 모양, `macs_padded`, `in_bytes_padded`, `out_bytes_padded`)가 표에 있습니다.
- 프로그램 안에서 한 값이고 두 프로그램이 같은 열(8): `op_kind`, `shape_source`, `pair_basis`, `same_hash_earlier`, `macs_csv`, `bias_adds_csv`, `in_bytes_csv`, `out_bytes_csv`.
- 두 프로그램의 모든 행이 빈 열(6): `shape_note`, `bytes_moved`, `bytes_moved_padded`, `bytes_moved_csv`, `bytes_moved_padded_csv`, `computed_note`.
- 프로그램 안에서도 행마다 다른 열(7): `csv_row`, `stage_instance`, `hash_first`, 절대 시각 네 열.

Every field one row (fields as above, then the timing columns as min / median / max (rows)); `≠` = the two values differ (timing rows: min, median or max; the row counts are not compared).

| field | program 38 | program 53 | differs |
|---|---|---|---|
| program_id | 38 | 53 | ≠ |
| PROGRAM HASH | 9248499247620903282 | 3162117444530246255 | ≠ |
| stage (rows) | frame:24 | global:19 | ≠ |
| calls (rows) | 24 | 19 | ≠ |
| shape_status (rows) | confirmed:24 | confirmed:19 | ≠ |
| graph_call op (rows) | linear:24 | linear:19 | ≠ |
| ATTRIBUTES distinct texts | 1 | 1 |  |
| ATTR bcast_batch | true | true |  |
| ATTR compute_kernel_config | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) |  |
| ATTR compute_kernel_config.math_fidelity | HiFi4 | HiFi4 |  |
| ATTR compute_kernel_config.math_approx_mode | 0 | 0 |  |
| ATTR compute_kernel_config.fp32_dest_acc_en | 1 | 1 |  |
| ATTR compute_kernel_config.packer_l1_acc | 1 | 1 |  |
| ATTR compute_kernel_config.dst_full_sync_en | 0 | 0 |  |
| ATTR compute_kernel_config.throttle_level | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE |  |
| ATTR global_cb | std::nullopt | std::nullopt |  |
| ATTR output_dtype | DataType::FLOAT32 | DataType::FLOAT32 |  |
| ATTR output_mem_config | MemoryConfig (kind) | MemoryConfig (kind) |  |
| ATTR output_mem_config.memory_layout | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED |  |
| ATTR output_mem_config.buffer_type | BufferType::DRAM | BufferType::DRAM |  |
| ATTR output_mem_config.shard_spec | std::nullopt | std::nullopt |  |
| ATTR output_mem_config.nd_shard_spec | std::nullopt | std::nullopt |  |
| ATTR output_mem_config.created_with_nd_shard_spec | 0 | 0 |  |
| ATTR output_mem_config.per_core_allocation | 0 | 0 |  |
| ATTR output_tile | Tile (kind) | Tile (kind) |  |
| ATTR output_tile.tile_shape | {32; 32} | {32; 32} |  |
| ATTR output_tile.face_shape | {16; 16} | {16; 16} |  |
| ATTR output_tile.num_faces | 4 | 4 |  |
| ATTR program_config | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCastProgramConfig (kind) |  |
| ATTR program_config.compute_with_storage_grid_size | 11-10 | 11-10 |  |
| ATTR program_config.in0_block_w | 1 | 1 |  |
| ATTR program_config.out_subblock_h | 3 | 3 |  |
| ATTR program_config.out_subblock_w | 1 | 1 |  |
| ATTR program_config.out_block_h | 3 | 9 | ≠ |
| ATTR program_config.out_block_w | 3 | 3 |  |
| ATTR program_config.per_core_M | 3 | 9 | ≠ |
| ATTR program_config.per_core_N | 3 | 3 |  |
| ATTR program_config.transpose_mcast | 0 | 0 |  |
| ATTR program_config.fused_activation | std::nullopt | std::nullopt |  |
| ATTR program_config.fuse_batch | 0 | 0 |  |
| ATTR program_config.allowed_worker_cores | {[0-0 - 10-9]} | {[0-0 - 10-9]} |  |
| ATTR sub_device_id | std::nullopt | std::nullopt |  |
| ATTR transpose_a | false | false |  |
| ATTR transpose_b | false | false |  |
| ATTR untilize_out | false | false |  |
| ATTR user_core_coord | std::nullopt | std::nullopt |  |
| ATTR user_fused_activation | std::nullopt | std::nullopt |  |
| ATTR user_run_batched | false | false |  |
| tensor sets distinct | 1 | 1 |  |
| in0 logical | 1x4x689x4096 | 1x1x2756x4096 | ≠ |
| in0 padded | 1x4x704x4096 | 1x1x2784x4096 | ≠ |
| in0 layout | TILE | TILE |  |
| in0 dtype | BFLOAT16 | BFLOAT16 |  |
| in0 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| in1 logical | 1x1x4096x1024 | 1x1x4096x1024 |  |
| in1 padded | 1x1x4096x1024 | 1x1x4096x1024 |  |
| in1 layout | TILE | TILE |  |
| in1 dtype | BFLOAT16 | BFLOAT16 |  |
| in1 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| in2 logical | 1x1x1x1024 | 1x1x1x1024 |  |
| in2 padded | 1x1x32x1024 | 1x1x32x1024 |  |
| in2 layout | TILE | TILE |  |
| in2 dtype | BFLOAT16 | BFLOAT16 |  |
| in2 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| out0 logical | 1x4x689x1024 | 1x1x2756x1024 | ≠ |
| out0 padded | 1x4x704x1024 | 1x1x2784x1024 | ≠ |
| out0 layout | TILE | TILE |  |
| out0 dtype | FLOAT32 | FLOAT32 |  |
| out0 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| OP CODE | MatmulDeviceOperation | MatmulDeviceOperation |  |
| OP TYPE | tt_dnn_device | tt_dnn_device |  |
| DEVICE ID | 0 | 0 |  |
| DEVICE ARCH | blackhole | blackhole |  |
| MATH FIDELITY | HiFi4 | HiFi4 |  |
| CORE COUNT | 88 | 110 | ≠ |
| AVAILABLE WORKER CORE COUNT | 110 | 110 |  |
| COMPUTE KERNEL SOURCE | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] |  |
| COMPUTE KERNEL HASH | ['bmm_large_block_zm_fused_bias_activation/4833962113877632623/'] | ['bmm_large_block_zm_fused_bias_activation/5368623451748360100/'] | ≠ |
| DATA MOVEMENT KERNEL SOURCE | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] |  |
| DATA MOVEMENT KERNEL HASH | ['reader_bmm_tile_layout_in0_receiver/1149918110296008019/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/14409708226290710542/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/8896285228000616813/'; 'reader_bmm_tile_layout_in0_sender_padding/17490049428708839264/'] | ['reader_bmm_tile_layout_in0_receiver/5791161362150577243/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/2963984262971137888/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/1573655070827843508/'; 'reader_bmm_tile_layout_in0_sender_padding/7212068503556404185/'] | ≠ |
| PROGRAM CACHE HIT | False | False |  |
| TENSIX DM 0 MAX KERNEL SIZE [B] | 2972 | 2836 | ≠ |
| TENSIX DM 1 MAX KERNEL SIZE [B] | 1144 | 1172 | ≠ |
| TENSIX COMPUTE 0 MAX KERNEL SIZE [B] | 2552 | 2332 | ≠ |
| TENSIX COMPUTE 1 MAX KERNEL SIZE [B] | 2976 | 3128 | ≠ |
| TENSIX COMPUTE 2 MAX KERNEL SIZE [B] | 3320 | 3344 | ≠ |
| ACTIVE ETH DM 0 MAX KERNEL SIZE [B] | 0 | 0 |  |
| ACTIVE ETH DM 1 MAX KERNEL SIZE [B] | 0 | 0 |  |
| IDLE ETH DM 0 MAX KERNEL SIZE [B] | 0 | 0 |  |
| IDLE ETH DM 1 MAX KERNEL SIZE [B] | 0 | 0 |  |
| PM REQ I BW | [151.73263549804688; 55.175506591796875] | [150.00840759277344; 55.175506591796875] | ≠ |
| PM REQ O BW | [75.86631774902344] | [75.00420379638672] | ≠ |
| computed: macs | 11559501824 | 11559501824 |  |
| computed: macs_padded | 11811160064 | 11676942336 | ≠ |
| computed: bias_adds | 2822144 | 2822144 |  |
| computed: in_bytes | 30967808 | 30967808 |  |
| computed: in_bytes_padded | 31522816 | 31260672 | ≠ |
| computed: out_bytes | 11288576 | 11288576 |  |
| computed: out_bytes_padded | 11534336 | 11403264 | ≠ |
| HOST DURATION [ns] min / median / max (rows) | 2340 / 2620 / 5700 (24) | 2411 / 2571 / 6300 (19) | ≠ |
| OP TO OP LATENCY [ns] min / median / max (rows) | 509 / 524 / 539 (24) | 510 / 526 / 541 (19) | ≠ |
| OP TO OP LATENCY BR/NRISC START [ns] min / median / max (rows) | 522 / 531.5 / 546 (24) | 510 / 551 / 558 (19) | ≠ |
| DEVICE FW DURATION [ns] min / median / max (rows) | 510141 / 518799.5 / 523812 (24) | 306296 / 309044 / 320091 (19) | ≠ |
| DEVICE KERNEL DURATION [ns] min / median / max (rows) | 507470 / 516073.5 / 521110 (24) | 303654 / 306419 / 317451 (19) | ≠ |
| DEVICE KERNEL DURATION DM START [ns] min / median / max (rows) | 507464 / 516066 / 521088 (24) | 303624 / 306396 / 317423 (19) | ≠ |
| DEVICE KERNEL FIRST TO LAST START [ns] min / median / max (rows) | 1130 / 1149 / 1164 (24) | 1110 / 1133 / 1155 (19) | ≠ |
| DEVICE BRISC KERNEL DURATION [ns] min / median / max (rows) | 507455 / 516055 / 521085 (24) | 303621 / 306396 / 317423 (19) | ≠ |
| DEVICE NCRISC KERNEL DURATION [ns] min / median / max (rows) | 493972 / 502164.5 / 507227 (24) | 255541 / 257759 / 269130 (19) | ≠ |
| DEVICE TRISC0 KERNEL DURATION [ns] min / median / max (rows) | 494847 / 503032.5 / 508121 (24) | 258333 / 260588 / 272048 (19) | ≠ |
| DEVICE TRISC1 KERNEL DURATION [ns] min / median / max (rows) | 494929 / 503118.5 / 508198 (24) | 258154 / 260399 / 271867 (19) | ≠ |
| DEVICE TRISC2 KERNEL DURATION [ns] min / median / max (rows) | 494988 / 503177.5 / 508259 (24) | 258450 / 260701 / 272157 (19) | ≠ |
| PM IDEAL [ns] min / median / max (rows) | 152035 / 152035 / 152035 (24) | 152035 / 152035 / 152035 (19) |  |
| PM COMPUTE [ns] min / median / max (rows) | 152035 / 152035 / 152035 (24) | 152035 / 152035 / 152035 (19) |  |
| PM BANDWIDTH [ns] min / median / max (rows) | 41961 / 41961 / 41961 (24) | 41484 / 41484 / 41484 (19) | ≠ |
| PM FPU UTIL (%) min / median / max (rows) | 29.175 / 29.46 / 29.959 (24) | 47.892 / 49.617 / 50.068 (19) | ≠ |
| TT_DNN_DEVICE_OP_TT_HOST_FUNC [ns] min / median / max (rows) | 2340 / 2620 / 5700 (24) | 2411 / 2571 / 6300 (19) | ≠ |

Empty in every row: `SUB DEVICE ID`, `PARALLELIZATION STRATEGY`, `METAL TRACE ID`, `METAL TRACE REPLAY SESSION ID`.

Not constant within any of these programs (not shown): `GLOBAL CALL COUNT`.

- `≠`가 붙은 설정 필드: `ATTR program_config.out_block_h`(3 / 9), `ATTR program_config.per_core_M`(3 / 9), `in0 logical`, `in0 padded`, `out0 logical`, `out0 padded`, `CORE COUNT`(88 / 110), `COMPUTE KERNEL HASH`, `DATA MOVEMENT KERNEL HASH`, `TENSIX DM 0/1`과 `TENSIX COMPUTE 0/1/2 MAX KERNEL SIZE [B]`, `PM REQ I BW`, `PM REQ O BW`(위 표).
- program_config의 나머지 필드(종류 `MatmulMultiCoreReuseMultiCastProgramConfig`, `compute_with_storage_grid_size` 11-10, `in0_block_w` 1, `out_subblock_h` 3, `out_subblock_w` 1, `out_block_w` 3, `per_core_N` 3, `transpose_mcast` 0, `fused_activation`, `fuse_batch` 0, `allowed_worker_cores`)는 같습니다(위 표).
- 출력 dtype(FLOAT32)과 `output_mem_config`(INTERLEAVED, DRAM)는 같습니다(위 표).
- 계산값 가운데 `macs`, `bias_adds`, `in_bytes`, `out_bytes`(논리 모양)는 같고, `_padded` 셋은 다릅니다(위 표).
- `program_id`, `PROGRAM HASH`, `stage (rows)`, `calls (rows)`는 두 프로그램을 가리키는 값이라 다릅니다. `shape_status (rows)`(`confirmed:24` / `confirmed:19`)와 `graph_call op (rows)`(`linear:24` / `linear:19`)는 행 수만 다릅니다.
- 시간 열 가운데 `PM IDEAL [ns]`와 `PM COMPUTE [ns]`(둘 다 152,035)만 같고 나머지는 다릅니다(위 표).

backbone(16)과 frame(38): 명령 `--compare 16 38`(`t4_16_38.md`)의 표에서 `≠`는 `program_id`, `PROGRAM HASH`, `stage (rows)`, `in0 logical`(1x4x677x4096 / 1x4x689x4096), `out0 logical`, `PM REQ I BW`, `PM REQ O BW`, 계산값 `macs`·`bias_adds`·`in_bytes`·`out_bytes`, 그리고 `PM BANDWIDTH [ns]`를 뺀 시간 열에만 있습니다. ATTRIBUTES의 모든 필드, 패딩 모양(1x4x704x…), `CORE COUNT`(88), 커널 소스·해시·크기, 호출 수(24)는 같습니다.

### 1.7 프로그램별 덤프, S = 4

역할마다 세 표입니다: 필드(프로그램이 열, `≠` = 네 프로그램의 값이 모두 같지는 않음. 덮는 열은 1.6절 여섯 묶음의 1~5와 같음), 시간 열(최솟값 / 중앙값 / 최댓값 (값이 있는 행 수)), ATTRIBUTES 원문(프로그램마다, 행 수와 함께). 모든 프로그램에서 `ATTRIBUTES distinct texts`와 `tensor sets distinct`는 1입니다. 곧 한 프로그램의 모든 행이 같은 ATTRIBUTES 글과 같은 입력·출력 모양·dtype·배치를 가집니다. 출력 그대로입니다.

#### fc2 (S = 4)

##### fc2: fields (S = 4)

`ATTR k` = an ATTRIBUTES key, `ATTR k.f` = field f of its `Name(...)` value; `inN` / `outN` = tensor slot N of the CSV; `computed:` = profile_report.py's computed columns (계산값); `differs` = `≠` when the programs' values are not all equal.

| field | program 16 | program 38 | program 53 | program 72 | differs |
|---|---|---|---|---|---|
| program_id | 16 | 38 | 53 | 72 | ≠ |
| PROGRAM HASH | 5850419204498830066 | 9248499247620903282 | 3162117444530246255 | 7288980269390440654 | ≠ |
| stage (rows) | backbone:24 | frame:24 | global:19 | register:5 | ≠ |
| calls (rows) | 24 | 24 | 19 | 5 | ≠ |
| shape_status (rows) | confirmed:24 | confirmed:24 | confirmed:19 | confirmed:5 | ≠ |
| graph_call op (rows) | linear:24 | linear:24 | linear:19 | linear:5 | ≠ |
| ATTRIBUTES distinct texts | 1 | 1 | 1 | 1 |  |
| ATTR bcast_batch | true | true | true | true |  |
| ATTR compute_kernel_config | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) |  |
| ATTR compute_kernel_config.math_fidelity | HiFi4 | HiFi4 | HiFi4 | HiFi4 |  |
| ATTR compute_kernel_config.math_approx_mode | 0 | 0 | 0 | 0 |  |
| ATTR compute_kernel_config.fp32_dest_acc_en | 1 | 1 | 1 | 1 |  |
| ATTR compute_kernel_config.packer_l1_acc | 1 | 1 | 1 | 1 |  |
| ATTR compute_kernel_config.dst_full_sync_en | 0 | 0 | 0 | 0 |  |
| ATTR compute_kernel_config.throttle_level | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE |  |
| ATTR global_cb | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_dtype | DataType::FLOAT32 | DataType::FLOAT32 | DataType::FLOAT32 | DataType::FLOAT32 |  |
| ATTR output_mem_config | MemoryConfig (kind) | MemoryConfig (kind) | MemoryConfig (kind) | MemoryConfig (kind) |  |
| ATTR output_mem_config.memory_layout | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED |  |
| ATTR output_mem_config.buffer_type | BufferType::DRAM | BufferType::DRAM | BufferType::DRAM | BufferType::DRAM |  |
| ATTR output_mem_config.shard_spec | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_mem_config.nd_shard_spec | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_mem_config.created_with_nd_shard_spec | 0 | 0 | 0 | 0 |  |
| ATTR output_mem_config.per_core_allocation | 0 | 0 | 0 | 0 |  |
| ATTR output_tile | Tile (kind) | Tile (kind) | Tile (kind) | Tile (kind) |  |
| ATTR output_tile.tile_shape | {32; 32} | {32; 32} | {32; 32} | {32; 32} |  |
| ATTR output_tile.face_shape | {16; 16} | {16; 16} | {16; 16} | {16; 16} |  |
| ATTR output_tile.num_faces | 4 | 4 | 4 | 4 |  |
| ATTR program_config | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCast1DProgramConfig (kind) | ≠ |
| ATTR program_config.compute_with_storage_grid_size | 11-10 | 11-10 | 11-10 | 11-10 |  |
| ATTR program_config.in0_block_w | 1 | 1 | 1 | 2 | ≠ |
| ATTR program_config.out_subblock_h | 3 | 3 | 3 | 3 |  |
| ATTR program_config.out_subblock_w | 1 | 1 | 1 | 1 |  |
| ATTR program_config.out_block_h | 3 | 3 | 9 | 3 | ≠ |
| ATTR program_config.out_block_w | 3 | 3 | 3 | 1 | ≠ |
| ATTR program_config.per_core_M | 3 | 3 | 9 | 3 | ≠ |
| ATTR program_config.per_core_N | 3 | 3 | 3 | 1 | ≠ |
| ATTR program_config.transpose_mcast | 0 | 0 | 0 | (absent) | ≠ |
| ATTR program_config.fused_activation | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR program_config.mcast_in0 | (absent) | (absent) | (absent) | 1 | ≠ |
| ATTR program_config.gather_in0 | (absent) | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.hop_cores | (absent) | (absent) | (absent) | {} | ≠ |
| ATTR program_config.num_global_cb_receivers | (absent) | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.untilize_out | (absent) | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.fuse_batch | 0 | 0 | 0 | 0 |  |
| ATTR program_config.allowed_worker_cores | {[0-0 - 10-9]} | {[0-0 - 10-9]} | {[0-0 - 10-9]} | {[0-0 - 10-9]} |  |
| ATTR program_config.stream_in1 | (absent) | (absent) | (absent) | 0 | ≠ |
| ATTR sub_device_id | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR transpose_a | false | false | false | false |  |
| ATTR transpose_b | false | false | false | false |  |
| ATTR untilize_out | false | false | false | false |  |
| ATTR user_core_coord | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR user_fused_activation | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR user_run_batched | false | false | false | false |  |
| tensor sets distinct | 1 | 1 | 1 | 1 |  |
| in0 logical | 1x4x677x4096 | 1x4x689x4096 | 1x1x2756x4096 | 1x1x68x4096 | ≠ |
| in0 padded | 1x4x704x4096 | 1x4x704x4096 | 1x1x2784x4096 | 1x1x96x4096 | ≠ |
| in0 layout | TILE | TILE | TILE | TILE |  |
| in0 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in0 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| in1 logical | 1x1x4096x1024 | 1x1x4096x1024 | 1x1x4096x1024 | 1x1x4096x1024 |  |
| in1 padded | 1x1x4096x1024 | 1x1x4096x1024 | 1x1x4096x1024 | 1x1x4096x1024 |  |
| in1 layout | TILE | TILE | TILE | TILE |  |
| in1 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in1 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| in2 logical | 1x1x1x1024 | 1x1x1x1024 | 1x1x1x1024 | 1x1x1x1024 |  |
| in2 padded | 1x1x32x1024 | 1x1x32x1024 | 1x1x32x1024 | 1x1x32x1024 |  |
| in2 layout | TILE | TILE | TILE | TILE |  |
| in2 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in2 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| out0 logical | 1x4x677x1024 | 1x4x689x1024 | 1x1x2756x1024 | 1x1x68x1024 | ≠ |
| out0 padded | 1x4x704x1024 | 1x4x704x1024 | 1x1x2784x1024 | 1x1x96x1024 | ≠ |
| out0 layout | TILE | TILE | TILE | TILE |  |
| out0 dtype | FLOAT32 | FLOAT32 | FLOAT32 | FLOAT32 |  |
| out0 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| OP CODE | MatmulDeviceOperation | MatmulDeviceOperation | MatmulDeviceOperation | MatmulDeviceOperation |  |
| OP TYPE | tt_dnn_device | tt_dnn_device | tt_dnn_device | tt_dnn_device |  |
| DEVICE ID | 0 | 0 | 0 | 0 |  |
| DEVICE ARCH | blackhole | blackhole | blackhole | blackhole |  |
| MATH FIDELITY | HiFi4 | HiFi4 | HiFi4 | HiFi4 |  |
| CORE COUNT | 88 | 88 | 110 | 32 | ≠ |
| AVAILABLE WORKER CORE COUNT | 110 | 110 | 110 | 110 |  |
| COMPUTE KERNEL SOURCE | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] |  |
| COMPUTE KERNEL HASH | ['bmm_large_block_zm_fused_bias_activation/4833962113877632623/'] | ['bmm_large_block_zm_fused_bias_activation/4833962113877632623/'] | ['bmm_large_block_zm_fused_bias_activation/5368623451748360100/'] | ['bmm_large_block_zm_fused_bias_activation/11883210986015374588/'] | ≠ |
| DATA MOVEMENT KERNEL SOURCE | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ≠ |
| DATA MOVEMENT KERNEL HASH | ['reader_bmm_tile_layout_in0_receiver/1149918110296008019/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/14409708226290710542/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/8896285228000616813/'; 'reader_bmm_tile_layout_in0_sender_padding/17490049428708839264/'] | ['reader_bmm_tile_layout_in0_receiver/1149918110296008019/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/14409708226290710542/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/8896285228000616813/'; 'reader_bmm_tile_layout_in0_sender_padding/17490049428708839264/'] | ['reader_bmm_tile_layout_in0_receiver/5791161362150577243/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/2963984262971137888/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/1573655070827843508/'; 'reader_bmm_tile_layout_in0_sender_padding/7212068503556404185/'] | ['reader_bmm_tile_layout_in1_sender_writer_padding/15691391554555086212/'; 'reader_bmm_tile_layout_in0_receiver/1383428206654418294/'; 'reader_bmm_tile_layout_in0_sender_padding/9784647345162799529/'] | ≠ |
| PROGRAM CACHE HIT | False | False | False | False |  |
| TENSIX DM 0 MAX KERNEL SIZE [B] | 2972 | 2972 | 2836 | 2060 | ≠ |
| TENSIX DM 1 MAX KERNEL SIZE [B] | 1144 | 1144 | 1172 | 1148 | ≠ |
| TENSIX COMPUTE 0 MAX KERNEL SIZE [B] | 2552 | 2552 | 2332 | 2220 | ≠ |
| TENSIX COMPUTE 1 MAX KERNEL SIZE [B] | 2976 | 2976 | 3128 | 1924 | ≠ |
| TENSIX COMPUTE 2 MAX KERNEL SIZE [B] | 3320 | 3320 | 3344 | 3220 | ≠ |
| ACTIVE ETH DM 0 MAX KERNEL SIZE [B] | 0 | 0 | 0 | 0 |  |
| ACTIVE ETH DM 1 MAX KERNEL SIZE [B] | 0 | 0 | 0 | 0 |  |
| IDLE ETH DM 0 MAX KERNEL SIZE [B] | 0 | 0 | 0 | 0 |  |
| IDLE ETH DM 1 MAX KERNEL SIZE [B] | 0 | 0 | 0 | 0 |  |
| PM REQ I BW | [154.4211883544922; 56.153160095214844] | [151.73263549804688; 55.175506591796875] | [150.00840759277344; 55.175506591796875] | [51.542274475097656; 549.7842407226562] | ≠ |
| PM REQ O BW | [77.2105941772461] | [75.86631774902344] | [75.00420379638672] | [25.771137237548828] | ≠ |
| computed: macs | 11358175232 | 11559501824 | 11559501824 | 285212672 | ≠ |
| computed: macs_padded | 11811160064 | 11811160064 | 11676942336 | 402653184 | ≠ |
| computed: bias_adds | 2772992 | 2822144 | 2822144 | 69632 | ≠ |
| computed: in_bytes | 30574592 | 30967808 | 30967808 | 8947712 | ≠ |
| computed: in_bytes_padded | 31522816 | 31522816 | 31260672 | 9240576 | ≠ |
| computed: out_bytes | 11091968 | 11288576 | 11288576 | 278528 | ≠ |
| computed: out_bytes_padded | 11534336 | 11534336 | 11403264 | 393216 | ≠ |

Empty in every row: `SUB DEVICE ID`, `PARALLELIZATION STRATEGY`, `METAL TRACE ID`, `METAL TRACE REPLAY SESSION ID`.

Not constant within any of these programs (not shown): `GLOBAL CALL COUNT`.

##### fc2: timing columns (S = 4)

| column: min / median / max (rows with a value) | program 16 | program 38 | program 53 | program 72 |
|---|---|---|---|---|
| HOST DURATION [ns] | 2350 / 2530 / 6140 (24) | 2340 / 2620 / 5700 (24) | 2411 / 2571 / 6300 (19) | 2390 / 2580 / 4710 (5) |
| OP TO OP LATENCY [ns] | 513 / 524 / 535 (24) | 509 / 524 / 539 (24) | 510 / 526 / 541 (19) | 493 / 500 / 539 (5) |
| OP TO OP LATENCY BR/NRISC START [ns] | 517 / 533 / 544 (24) | 522 / 531.5 / 546 (24) | 510 / 551 / 558 (19) | 493 / 501 / 539 (5) |
| DEVICE FW DURATION [ns] | 515097 / 519010 / 522021 (24) | 510141 / 518799.5 / 523812 (24) | 306296 / 309044 / 320091 (19) | 78590 / 78732 / 78879 (5) |
| DEVICE KERNEL DURATION [ns] | 512368 / 516245.5 / 519321 (24) | 507470 / 516073.5 / 521110 (24) | 303654 / 306419 / 317451 (19) | 77268 / 77519 / 77656 (5) |
| DEVICE KERNEL DURATION DM START [ns] | 512359 / 516240.5 / 519321 (24) | 507464 / 516066 / 521088 (24) | 303624 / 306396 / 317423 (19) | 77268 / 77510 / 77656 (5) |
| DEVICE KERNEL FIRST TO LAST START [ns] | 1103 / 1140.5 / 1167 (24) | 1130 / 1149 / 1164 (24) | 1110 / 1133 / 1155 (19) | 1149 / 1179 / 1188 (5) |
| DEVICE BRISC KERNEL DURATION [ns] | 512359 / 516230.5 / 519321 (24) | 507455 / 516055 / 521085 (24) | 303621 / 306396 / 317423 (19) | 77268 / 77504 / 77656 (5) |
| DEVICE NCRISC KERNEL DURATION [ns] | 498956 / 502534 / 505481 (24) | 493972 / 502164.5 / 507227 (24) | 255541 / 257759 / 269130 (19) | 73761 / 73947 / 74115 (5) |
| DEVICE TRISC0 KERNEL DURATION [ns] | 499816 / 503402.5 / 506344 (24) | 494847 / 503032.5 / 508121 (24) | 258333 / 260588 / 272048 (19) | 74402 / 74581 / 74738 (5) |
| DEVICE TRISC1 KERNEL DURATION [ns] | 499896 / 503479 / 506435 (24) | 494929 / 503118.5 / 508198 (24) | 258154 / 260399 / 271867 (19) | 74111 / 74296 / 74453 (5) |
| DEVICE TRISC2 KERNEL DURATION [ns] | 499943 / 503535 / 506479 (24) | 494988 / 503177.5 / 508259 (24) | 258450 / 260701 / 272157 (19) | 74431 / 74615 / 74771 (5) |
| PM IDEAL [ns] | 149388 / 149388 / 149388 (24) | 152035 / 152035 / 152035 (24) | 152035 / 152035 / 152035 (19) | 15258 / 15258 / 15258 (5) |
| PM COMPUTE [ns] | 149388 / 149388 / 149388 (24) | 152035 / 152035 / 152035 (24) | 152035 / 152035 / 152035 (19) | 3752 / 3752 / 3752 (5) |
| PM BANDWIDTH [ns] | 41961 / 41961 / 41961 (24) | 41961 / 41961 / 41961 (24) | 41484 / 41484 / 41484 (19) | 15258 / 15258 / 15258 (5) |
| PM FPU UTIL (%) | 28.766 / 28.938 / 29.156 (24) | 29.175 / 29.46 / 29.959 (24) | 47.892 / 49.617 / 50.068 (19) | 4.832 / 4.84 / 4.856 (5) |
| TT_DNN_DEVICE_OP_TT_HOST_FUNC [ns] | 2350 / 2530 / 6140 (24) | 2340 / 2620 / 5700 (24) | 2411 / 2571 / 6300 (19) | 2390 / 2580 / 4710 (5) |

Empty in every row of these programs: `DEVICE KERNEL DURATION PER CORE MIN [ns]`, `DEVICE KERNEL DURATION PER CORE MAX [ns]`, `DEVICE KERNEL DURATION PER CORE AVG [ns]`, `DEVICE ERISC KERNEL DURATION [ns]`, `DEVICE COMPUTE CB WAIT FRONT [ns]`, `DEVICE COMPUTE CB RESERVE BACK [ns]`, `DISPATCH TOTAL CQ CMD OP TIME [ns]`, `DISPATCH GO SEND WAIT TIME [ns]`, `NOC UTIL (%)`, `MULTICAST NOC UTIL (%)`, `DRAM BW UTIL (%)`, `DRAM BW UTIL PER CTRL (%)`, `ETH BW UTIL (%)`, `NPE CONG IMPACT (%)`.

##### fc2: ATTRIBUTES as printed (S = 4)

program 16 (24 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi4;math_approx_mode=0;fp32_dest_acc_en=1;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::FLOAT32'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCastProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=1;out_subblock_h=3;out_subblock_w=1;out_block_h=3;out_block_w=3;per_core_M=3;per_core_N=3;transpose_mcast=0;fused_activation=std::nullopt;fuse_batch=0;allowed_worker_cores={[0-0 - 10-9]})'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

program 38 (24 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi4;math_approx_mode=0;fp32_dest_acc_en=1;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::FLOAT32'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCastProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=1;out_subblock_h=3;out_subblock_w=1;out_block_h=3;out_block_w=3;per_core_M=3;per_core_N=3;transpose_mcast=0;fused_activation=std::nullopt;fuse_batch=0;allowed_worker_cores={[0-0 - 10-9]})'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

program 53 (19 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi4;math_approx_mode=0;fp32_dest_acc_en=1;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::FLOAT32'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCastProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=1;out_subblock_h=3;out_subblock_w=1;out_block_h=9;out_block_w=3;per_core_M=9;per_core_N=3;transpose_mcast=0;fused_activation=std::nullopt;fuse_batch=0;allowed_worker_cores={[0-0 - 10-9]})'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

program 72 (5 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi4;math_approx_mode=0;fp32_dest_acc_en=1;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::FLOAT32'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCast1DProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=2;out_subblock_h=3;out_subblock_w=1;out_block_h=3;out_block_w=1;per_core_M=3;per_core_N=1;fuse_batch=0;fused_activation=std::nullopt;mcast_in0=1;gather_in0=0;hop_cores={};num_global_cb_receivers=0;untilize_out=0;allowed_worker_cores={[0-0 - 10-9]};stream_in1=0)'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

#### fc1 (S = 4)

##### fc1: fields (S = 4)

`ATTR k` = an ATTRIBUTES key, `ATTR k.f` = field f of its `Name(...)` value; `inN` / `outN` = tensor slot N of the CSV; `computed:` = profile_report.py's computed columns (계산값); `differs` = `≠` when the programs' values are not all equal.

| field | program 14 | program 37 | program 52 | program 71 | differs |
|---|---|---|---|---|---|
| program_id | 14 | 37 | 52 | 71 | ≠ |
| PROGRAM HASH | 14117399787469324158 | 11058155722150451668 | 573663393290105140 | 10544541926471750402 | ≠ |
| stage (rows) | backbone:24 | frame:24 | global:19 | register:5 | ≠ |
| calls (rows) | 24 | 24 | 19 | 5 | ≠ |
| shape_status (rows) | confirmed:24 | confirmed:24 | confirmed:19 | confirmed:5 | ≠ |
| graph_call op (rows) | linear:24 | linear:24 | linear:19 | linear:5 | ≠ |
| ATTRIBUTES distinct texts | 1 | 1 | 1 | 1 |  |
| ATTR bcast_batch | true | true | true | true |  |
| ATTR compute_kernel_config | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) |  |
| ATTR compute_kernel_config.math_fidelity | HiFi2 | HiFi2 | HiFi2 | HiFi2 |  |
| ATTR compute_kernel_config.math_approx_mode | 0 | 0 | 0 | 0 |  |
| ATTR compute_kernel_config.fp32_dest_acc_en | 0 | 0 | 0 | 0 |  |
| ATTR compute_kernel_config.packer_l1_acc | 1 | 1 | 1 | 1 |  |
| ATTR compute_kernel_config.dst_full_sync_en | 0 | 0 | 0 | 0 |  |
| ATTR compute_kernel_config.throttle_level | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE |  |
| ATTR global_cb | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_dtype | DataType::BFLOAT16 | DataType::BFLOAT16 | DataType::BFLOAT16 | DataType::BFLOAT16 |  |
| ATTR output_mem_config | MemoryConfig (kind) | MemoryConfig (kind) | MemoryConfig (kind) | MemoryConfig (kind) |  |
| ATTR output_mem_config.memory_layout | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED |  |
| ATTR output_mem_config.buffer_type | BufferType::DRAM | BufferType::DRAM | BufferType::DRAM | BufferType::DRAM |  |
| ATTR output_mem_config.shard_spec | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_mem_config.nd_shard_spec | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_mem_config.created_with_nd_shard_spec | 0 | 0 | 0 | 0 |  |
| ATTR output_mem_config.per_core_allocation | 0 | 0 | 0 | 0 |  |
| ATTR output_tile | Tile (kind) | Tile (kind) | Tile (kind) | Tile (kind) |  |
| ATTR output_tile.tile_shape | {32; 32} | {32; 32} | {32; 32} | {32; 32} |  |
| ATTR output_tile.face_shape | {16; 16} | {16; 16} | {16; 16} | {16; 16} |  |
| ATTR output_tile.num_faces | 4 | 4 | 4 | 4 |  |
| ATTR program_config | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCast1DProgramConfig (kind) | ≠ |
| ATTR program_config.compute_with_storage_grid_size | 11-10 | 11-10 | 11-10 | 11-10 |  |
| ATTR program_config.in0_block_w | 1 | 1 | 1 | 2 | ≠ |
| ATTR program_config.out_subblock_h | 3 | 3 | 3 | 3 |  |
| ATTR program_config.out_subblock_w | 2 | 2 | 2 | 2 |  |
| ATTR program_config.out_block_h | 3 | 3 | 9 | 3 | ≠ |
| ATTR program_config.out_block_w | 12 | 12 | 12 | 2 | ≠ |
| ATTR program_config.per_core_M | 3 | 3 | 9 | 3 | ≠ |
| ATTR program_config.per_core_N | 12 | 12 | 12 | 2 | ≠ |
| ATTR program_config.transpose_mcast | 0 | 0 | 0 | (absent) | ≠ |
| ATTR program_config.fused_activation | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR program_config.mcast_in0 | (absent) | (absent) | (absent) | 1 | ≠ |
| ATTR program_config.gather_in0 | (absent) | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.hop_cores | (absent) | (absent) | (absent) | {} | ≠ |
| ATTR program_config.num_global_cb_receivers | (absent) | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.untilize_out | (absent) | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.fuse_batch | 0 | 0 | 0 | 0 |  |
| ATTR program_config.allowed_worker_cores | {[0-0 - 10-9]} | {[0-0 - 10-9]} | {[0-0 - 10-9]} | {[0-0 - 10-9]} |  |
| ATTR program_config.stream_in1 | (absent) | (absent) | (absent) | 0 | ≠ |
| ATTR sub_device_id | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR transpose_a | false | false | false | false |  |
| ATTR transpose_b | false | false | false | false |  |
| ATTR untilize_out | false | false | false | false |  |
| ATTR user_core_coord | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR user_fused_activation | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR user_run_batched | false | false | false | false |  |
| tensor sets distinct | 1 | 1 | 1 | 1 |  |
| in0 logical | 1x4x677x1024 | 1x4x689x1024 | 1x1x2756x1024 | 1x1x68x1024 | ≠ |
| in0 padded | 1x4x704x1024 | 1x4x704x1024 | 1x1x2784x1024 | 1x1x96x1024 | ≠ |
| in0 layout | TILE | TILE | TILE | TILE |  |
| in0 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in0 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| in1 logical | 1x1x1024x4096 | 1x1x1024x4096 | 1x1x1024x4096 | 1x1x1024x4096 |  |
| in1 padded | 1x1x1024x4096 | 1x1x1024x4096 | 1x1x1024x4096 | 1x1x1024x4096 |  |
| in1 layout | TILE | TILE | TILE | TILE |  |
| in1 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in1 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| in2 logical | 1x1x1x4096 | 1x1x1x4096 | 1x1x1x4096 | 1x1x1x4096 |  |
| in2 padded | 1x1x32x4096 | 1x1x32x4096 | 1x1x32x4096 | 1x1x32x4096 |  |
| in2 layout | TILE | TILE | TILE | TILE |  |
| in2 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in2 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| out0 logical | 1x4x677x4096 | 1x4x689x4096 | 1x1x2756x4096 | 1x1x68x4096 | ≠ |
| out0 padded | 1x4x704x4096 | 1x4x704x4096 | 1x1x2784x4096 | 1x1x96x4096 | ≠ |
| out0 layout | TILE | TILE | TILE | TILE |  |
| out0 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| out0 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| OP CODE | MatmulDeviceOperation | MatmulDeviceOperation | MatmulDeviceOperation | MatmulDeviceOperation |  |
| OP TYPE | tt_dnn_device | tt_dnn_device | tt_dnn_device | tt_dnn_device |  |
| DEVICE ID | 0 | 0 | 0 | 0 |  |
| DEVICE ARCH | blackhole | blackhole | blackhole | blackhole |  |
| MATH FIDELITY | HiFi2 | HiFi2 | HiFi2 | HiFi2 |  |
| CORE COUNT | 88 | 88 | 110 | 64 | ≠ |
| AVAILABLE WORKER CORE COUNT | 110 | 110 | 110 | 110 |  |
| COMPUTE KERNEL SOURCE | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] |  |
| COMPUTE KERNEL HASH | ['bmm_large_block_zm_fused_bias_activation/312312563761575988/'] | ['bmm_large_block_zm_fused_bias_activation/312312563761575988/'] | ['bmm_large_block_zm_fused_bias_activation/14317945371771315014/'] | ['bmm_large_block_zm_fused_bias_activation/10285036967519608015/'] | ≠ |
| DATA MOVEMENT KERNEL SOURCE | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ≠ |
| DATA MOVEMENT KERNEL HASH | ['reader_bmm_tile_layout_in0_receiver/9632714267453328736/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/17799009262309919121/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/5422030004799273662/'; 'reader_bmm_tile_layout_in0_sender_padding/10930612094146619455/'] | ['reader_bmm_tile_layout_in0_receiver/9632714267453328736/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/17799009262309919121/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/5422030004799273662/'; 'reader_bmm_tile_layout_in0_sender_padding/10930612094146619455/'] | ['reader_bmm_tile_layout_in0_receiver/10994661774806745574/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/17465077820889463518/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/6412331812064874477/'; 'reader_bmm_tile_layout_in0_sender_padding/10214031516600252227/'] | ['reader_bmm_tile_layout_in1_sender_writer_padding/11639614109527828038/'; 'reader_bmm_tile_layout_in0_receiver/15026559400430906929/'; 'reader_bmm_tile_layout_in0_sender_padding/17955840572848141384/'] | ≠ |
| PROGRAM CACHE HIT | False | False | False | False |  |
| TENSIX DM 0 MAX KERNEL SIZE [B] | 3176 | 3176 | 3012 | 2212 | ≠ |
| TENSIX DM 1 MAX KERNEL SIZE [B] | 1156 | 1156 | 1176 | 1148 | ≠ |
| TENSIX COMPUTE 0 MAX KERNEL SIZE [B] | 2376 | 2376 | 2256 | 2176 | ≠ |
| TENSIX COMPUTE 1 MAX KERNEL SIZE [B] | 3356 | 3356 | 3260 | 1940 | ≠ |
| TENSIX COMPUTE 2 MAX KERNEL SIZE [B] | 4084 | 4084 | 4172 | 3976 | ≠ |
| ACTIVE ETH DM 0 MAX KERNEL SIZE [B] | 0 | 0 | 0 | 0 |  |
| ACTIVE ETH DM 1 MAX KERNEL SIZE [B] | 0 | 0 | 0 | 0 |  |
| IDLE ETH DM 0 MAX KERNEL SIZE [B] | 0 | 0 | 0 | 0 |  |
| IDLE ETH DM 1 MAX KERNEL SIZE [B] | 0 | 0 | 0 | 0 |  |
| PM REQ I BW | [77.20955657958984; 112.3048095703125] | [75.8658218383789; 110.35028839111328] | [75.00370788574219; 110.35028839111328] | [12.885568618774414; 549.7842407226562] | ≠ |
| PM REQ O BW | [308.8382263183594] | [303.4632873535156] | [300.01483154296875] | [51.542274475097656] | ≠ |
| computed: macs | 11358175232 | 11559501824 | 11559501824 | 285212672 | ≠ |
| computed: macs_padded | 11811160064 | 11811160064 | 11676942336 | 402653184 | ≠ |
| computed: bias_adds | 11091968 | 11288576 | 11288576 | 278528 | ≠ |
| computed: in_bytes | 13942784 | 14041088 | 14041088 | 8536064 | ≠ |
| computed: in_bytes_padded | 14417920 | 14417920 | 14352384 | 8847360 | ≠ |
| computed: out_bytes | 22183936 | 22577152 | 22577152 | 557056 | ≠ |
| computed: out_bytes_padded | 23068672 | 23068672 | 22806528 | 786432 | ≠ |

Empty in every row: `SUB DEVICE ID`, `PARALLELIZATION STRATEGY`, `METAL TRACE ID`, `METAL TRACE REPLAY SESSION ID`.

Not constant within any of these programs (not shown): `GLOBAL CALL COUNT`.

##### fc1: timing columns (S = 4)

| column: min / median / max (rows with a value) | program 14 | program 37 | program 52 | program 71 |
|---|---|---|---|---|
| HOST DURATION [ns] | 2430 / 2530 / 4860 (24) | 2370 / 2545 / 7890 (24) | 2330 / 2551 / 6081 (19) | 2480 / 2610 / 3190 (5) |
| OP TO OP LATENCY [ns] | 441 / 451.5 / 515 (24) | 436 / 449 / 516 (24) | 441 / 448 / 530 (19) | 530 / 532 / 542 (5) |
| OP TO OP LATENCY BR/NRISC START [ns] | 441 / 452 / 524 (24) | 436 / 450.5 / 518 (24) | 441 / 450 / 530 (19) | 530 / 532 / 542 (5) |
| DEVICE FW DURATION [ns] | 311299 / 314837 / 318656 (24) | 312996 / 315766 / 318479 (24) | 247646 / 249110 / 251250 (19) | 50117 / 50202 / 50595 (5) |
| DEVICE KERNEL DURATION [ns] | 285647 / 288578.5 / 291022 (24) | 286751 / 289046.5 / 292261 (24) | 191956 / 193733 / 195849 (19) | 28755 / 29087 / 29188 (5) |
| DEVICE KERNEL DURATION DM START [ns] | 285646 / 288577.5 / 291021 (24) | 286751 / 289046 / 292261 (24) | 191950 / 193733 / 195846 (19) | 28753 / 29087 / 29188 (5) |
| DEVICE KERNEL FIRST TO LAST START [ns] | 1139 / 1220.5 / 1242 (24) | 1134 / 1206 / 1226 (24) | 1154 / 1220 / 1242 (19) | 1142 / 1160 / 1161 (5) |
| DEVICE BRISC KERNEL DURATION [ns] | 285638 / 288572.5 / 291019 (24) | 286749 / 289041 / 292259 (24) | 191941 / 193728 / 195846 (19) | 28753 / 29085 / 29188 (5) |
| DEVICE NCRISC KERNEL DURATION [ns] | 259905 / 262630.5 / 265575 (24) | 261370 / 263468.5 / 266503 (24) | 103794 / 104524 / 104665 (19) | 22488 / 22827 / 22976 (5) |
| DEVICE TRISC0 KERNEL DURATION [ns] | 262549 / 265121.5 / 268074 (24) | 263844 / 266149.5 / 269128 (24) | 111594 / 112249 / 112398 (19) | 23235 / 23556 / 23711 (5) |
| DEVICE TRISC1 KERNEL DURATION [ns] | 262506 / 265073 / 268020 (24) | 263810 / 266106 / 269087 (24) | 111333 / 111987 / 112120 (19) | 22831 / 23162 / 23317 (5) |
| DEVICE TRISC2 KERNEL DURATION [ns] | 262577 / 265150 / 268093 (24) | 263883 / 266177.5 / 269161 (24) | 111668 / 112321 / 112465 (19) | 23295 / 23623 / 23777 (5) |
| PM IDEAL [ns] | 74695 / 74695 / 74695 (24) | 76018 / 76018 / 76018 (24) | 76018 / 76018 / 76018 (19) | 15258 / 15258 / 15258 (5) |
| PM COMPUTE [ns] | 74695 / 74695 / 74695 (24) | 76018 / 76018 / 76018 (24) | 76018 / 76018 / 76018 (19) | 1877 / 1877 / 1877 (5) |
| PM BANDWIDTH [ns] | 41961 / 41961 / 41961 (24) | 41961 / 41961 / 41961 (24) | 41484 / 41484 / 41484 (19) | 15258 / 15258 / 15258 (5) |
| PM FPU UTIL (%) | 25.666 / 25.883 / 26.149 (24) | 26.01 / 26.3 / 26.51 (24) | 38.815 / 39.239 / 39.602 (19) | 6.431 / 6.453 / 6.528 (5) |
| TT_DNN_DEVICE_OP_TT_HOST_FUNC [ns] | 2430 / 2530 / 4860 (24) | 2370 / 2545 / 7890 (24) | 2330 / 2551 / 6081 (19) | 2480 / 2610 / 3190 (5) |

Empty in every row of these programs: `DEVICE KERNEL DURATION PER CORE MIN [ns]`, `DEVICE KERNEL DURATION PER CORE MAX [ns]`, `DEVICE KERNEL DURATION PER CORE AVG [ns]`, `DEVICE ERISC KERNEL DURATION [ns]`, `DEVICE COMPUTE CB WAIT FRONT [ns]`, `DEVICE COMPUTE CB RESERVE BACK [ns]`, `DISPATCH TOTAL CQ CMD OP TIME [ns]`, `DISPATCH GO SEND WAIT TIME [ns]`, `NOC UTIL (%)`, `MULTICAST NOC UTIL (%)`, `DRAM BW UTIL (%)`, `DRAM BW UTIL PER CTRL (%)`, `ETH BW UTIL (%)`, `NPE CONG IMPACT (%)`.

##### fc1: ATTRIBUTES as printed (S = 4)

program 14 (24 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi2;math_approx_mode=0;fp32_dest_acc_en=0;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::BFLOAT16'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCastProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=1;out_subblock_h=3;out_subblock_w=2;out_block_h=3;out_block_w=12;per_core_M=3;per_core_N=12;transpose_mcast=0;fused_activation=std::nullopt;fuse_batch=0;allowed_worker_cores={[0-0 - 10-9]})'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

program 37 (24 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi2;math_approx_mode=0;fp32_dest_acc_en=0;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::BFLOAT16'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCastProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=1;out_subblock_h=3;out_subblock_w=2;out_block_h=3;out_block_w=12;per_core_M=3;per_core_N=12;transpose_mcast=0;fused_activation=std::nullopt;fuse_batch=0;allowed_worker_cores={[0-0 - 10-9]})'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

program 52 (19 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi2;math_approx_mode=0;fp32_dest_acc_en=0;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::BFLOAT16'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCastProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=1;out_subblock_h=3;out_subblock_w=2;out_block_h=9;out_block_w=12;per_core_M=9;per_core_N=12;transpose_mcast=0;fused_activation=std::nullopt;fuse_batch=0;allowed_worker_cores={[0-0 - 10-9]})'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

program 71 (5 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi2;math_approx_mode=0;fp32_dest_acc_en=0;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::BFLOAT16'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCast1DProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=2;out_subblock_h=3;out_subblock_w=2;out_block_h=3;out_block_w=2;per_core_M=3;per_core_N=2;fuse_batch=0;fused_activation=std::nullopt;mcast_in0=1;gather_in0=0;hop_cores={};num_global_cb_receivers=0;untilize_out=0;allowed_worker_cores={[0-0 - 10-9]};stream_in1=0)'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

#### qkv (S = 4)

##### qkv: fields (S = 4)

`ATTR k` = an ATTRIBUTES key, `ATTR k.f` = field f of its `Name(...)` value; `inN` / `outN` = tensor slot N of the CSV; `computed:` = profile_report.py's computed columns (계산값); `differs` = `≠` when the programs' values are not all equal.

| field | program 3 | program 27 | program 43 | program 62 | differs |
|---|---|---|---|---|---|
| program_id | 3 | 27 | 43 | 62 | ≠ |
| PROGRAM HASH | 109950996805399503 | 9541782626304592446 | 14380328712798605076 | 15581972572379571508 | ≠ |
| stage (rows) | backbone:24 | frame:24 | global:19 | register:5 | ≠ |
| calls (rows) | 24 | 24 | 19 | 5 | ≠ |
| shape_status (rows) | confirmed:24 | confirmed:24 | confirmed:19 | confirmed:5 | ≠ |
| graph_call op (rows) | linear:24 | linear:24 | linear:19 | linear:5 | ≠ |
| ATTRIBUTES distinct texts | 1 | 1 | 1 | 1 |  |
| ATTR bcast_batch | true | true | true | true |  |
| ATTR compute_kernel_config | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) |  |
| ATTR compute_kernel_config.math_fidelity | HiFi2 | HiFi2 | HiFi2 | HiFi2 |  |
| ATTR compute_kernel_config.math_approx_mode | 0 | 0 | 0 | 0 |  |
| ATTR compute_kernel_config.fp32_dest_acc_en | 0 | 0 | 0 | 0 |  |
| ATTR compute_kernel_config.packer_l1_acc | 1 | 1 | 1 | 1 |  |
| ATTR compute_kernel_config.dst_full_sync_en | 0 | 0 | 0 | 0 |  |
| ATTR compute_kernel_config.throttle_level | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE |  |
| ATTR global_cb | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_dtype | DataType::BFLOAT16 | DataType::BFLOAT16 | DataType::BFLOAT16 | DataType::BFLOAT16 |  |
| ATTR output_mem_config | MemoryConfig (kind) | MemoryConfig (kind) | MemoryConfig (kind) | MemoryConfig (kind) |  |
| ATTR output_mem_config.memory_layout | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED |  |
| ATTR output_mem_config.buffer_type | BufferType::DRAM | BufferType::DRAM | BufferType::DRAM | BufferType::DRAM |  |
| ATTR output_mem_config.shard_spec | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_mem_config.nd_shard_spec | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_mem_config.created_with_nd_shard_spec | 0 | 0 | 0 | 0 |  |
| ATTR output_mem_config.per_core_allocation | 0 | 0 | 0 | 0 |  |
| ATTR output_tile | Tile (kind) | Tile (kind) | Tile (kind) | Tile (kind) |  |
| ATTR output_tile.tile_shape | {32; 32} | {32; 32} | {32; 32} | {32; 32} |  |
| ATTR output_tile.face_shape | {16; 16} | {16; 16} | {16; 16} | {16; 16} |  |
| ATTR output_tile.num_faces | 4 | 4 | 4 | 4 |  |
| ATTR program_config | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCast1DProgramConfig (kind) | ≠ |
| ATTR program_config.compute_with_storage_grid_size | 11-10 | 11-10 | 11-10 | 11-10 |  |
| ATTR program_config.in0_block_w | 1 | 1 | 1 | 2 | ≠ |
| ATTR program_config.out_subblock_h | 3 | 3 | 3 | 3 |  |
| ATTR program_config.out_subblock_w | 1 | 1 | 1 | 1 |  |
| ATTR program_config.out_block_h | 3 | 3 | 9 | 3 | ≠ |
| ATTR program_config.out_block_w | 9 | 9 | 9 | 1 | ≠ |
| ATTR program_config.per_core_M | 3 | 3 | 9 | 3 | ≠ |
| ATTR program_config.per_core_N | 9 | 9 | 9 | 1 | ≠ |
| ATTR program_config.transpose_mcast | 0 | 0 | 0 | (absent) | ≠ |
| ATTR program_config.fused_activation | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR program_config.mcast_in0 | (absent) | (absent) | (absent) | 1 | ≠ |
| ATTR program_config.gather_in0 | (absent) | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.hop_cores | (absent) | (absent) | (absent) | {} | ≠ |
| ATTR program_config.num_global_cb_receivers | (absent) | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.untilize_out | (absent) | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.fuse_batch | 0 | 0 | 0 | 0 |  |
| ATTR program_config.allowed_worker_cores | {[0-0 - 10-9]} | {[0-0 - 10-9]} | {[0-0 - 10-9]} | {[0-0 - 10-9]} |  |
| ATTR program_config.stream_in1 | (absent) | (absent) | (absent) | 0 | ≠ |
| ATTR sub_device_id | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR transpose_a | false | false | false | false |  |
| ATTR transpose_b | false | false | false | false |  |
| ATTR untilize_out | false | false | false | false |  |
| ATTR user_core_coord | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR user_fused_activation | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR user_run_batched | false | false | false | false |  |
| tensor sets distinct | 1 | 1 | 1 | 1 |  |
| in0 logical | 1x4x677x1024 | 1x4x689x1024 | 1x1x2756x1024 | 1x1x68x1024 | ≠ |
| in0 padded | 1x4x704x1024 | 1x4x704x1024 | 1x1x2784x1024 | 1x1x96x1024 | ≠ |
| in0 layout | TILE | TILE | TILE | TILE |  |
| in0 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in0 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| in1 logical | 1x1x1024x3072 | 1x1x1024x3072 | 1x1x1024x3072 | 1x1x1024x3072 |  |
| in1 padded | 1x1x1024x3072 | 1x1x1024x3072 | 1x1x1024x3072 | 1x1x1024x3072 |  |
| in1 layout | TILE | TILE | TILE | TILE |  |
| in1 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in1 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| out0 logical | 1x4x677x3072 | 1x4x689x3072 | 1x1x2756x3072 | 1x1x68x3072 | ≠ |
| out0 padded | 1x4x704x3072 | 1x4x704x3072 | 1x1x2784x3072 | 1x1x96x3072 | ≠ |
| out0 layout | TILE | TILE | TILE | TILE |  |
| out0 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| out0 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| OP CODE | MatmulDeviceOperation | MatmulDeviceOperation | MatmulDeviceOperation | MatmulDeviceOperation |  |
| OP TYPE | tt_dnn_device | tt_dnn_device | tt_dnn_device | tt_dnn_device |  |
| DEVICE ID | 0 | 0 | 0 | 0 |  |
| DEVICE ARCH | blackhole | blackhole | blackhole | blackhole |  |
| MATH FIDELITY | HiFi2 | HiFi2 | HiFi2 | HiFi2 |  |
| CORE COUNT | 88 | 88 | 110 | 96 | ≠ |
| AVAILABLE WORKER CORE COUNT | 110 | 110 | 110 | 110 |  |
| COMPUTE KERNEL SOURCE | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] |  |
| COMPUTE KERNEL HASH | ['bmm_large_block_zm_fused_bias_activation/1660365390774663153/'] | ['bmm_large_block_zm_fused_bias_activation/1660365390774663153/'] | ['bmm_large_block_zm_fused_bias_activation/5510762352187505204/'] | ['bmm_large_block_zm_fused_bias_activation/3368952053601790127/'] | ≠ |
| DATA MOVEMENT KERNEL SOURCE | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ≠ |
| DATA MOVEMENT KERNEL HASH | ['reader_bmm_tile_layout_in0_receiver/1143851996180725632/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/4980250522015889722/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/16958304299545459680/'; 'reader_bmm_tile_layout_in0_sender_padding/9880607084258094750/'] | ['reader_bmm_tile_layout_in0_receiver/1143851996180725632/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/4980250522015889722/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/16958304299545459680/'; 'reader_bmm_tile_layout_in0_sender_padding/9880607084258094750/'] | ['reader_bmm_tile_layout_in0_receiver/15232853764029011257/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/11517265290284692598/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/5497464439218400839/'; 'reader_bmm_tile_layout_in0_sender_padding/8390823949662821746/'] | ['reader_bmm_tile_layout_in1_sender_writer_padding/3785765455841142414/'; 'reader_bmm_tile_layout_in0_receiver/3781917526888357177/'; 'reader_bmm_tile_layout_in0_sender_padding/12481727852014787528/'] | ≠ |
| PROGRAM CACHE HIT | False | False | False | False |  |
| TENSIX DM 0 MAX KERNEL SIZE [B] | 2112 | 2112 | 2032 | 1592 | ≠ |
| TENSIX DM 1 MAX KERNEL SIZE [B] | 1156 | 1156 | 1176 | 1148 | ≠ |
| TENSIX COMPUTE 0 MAX KERNEL SIZE [B] | 2280 | 2280 | 2148 | 2388 | ≠ |
| TENSIX COMPUTE 1 MAX KERNEL SIZE [B] | 2624 | 2624 | 2380 | 1908 | ≠ |
| TENSIX COMPUTE 2 MAX KERNEL SIZE [B] | 2748 | 2748 | 2760 | 2724 | ≠ |
| ACTIVE ETH DM 0 MAX KERNEL SIZE [B] | 0 | 0 | 0 | 0 |  |
| ACTIVE ETH DM 1 MAX KERNEL SIZE [B] | 0 | 0 | 0 | 0 |  |
| IDLE ETH DM 0 MAX KERNEL SIZE [B] | 0 | 0 | 0 | 0 |  |
| IDLE ETH DM 1 MAX KERNEL SIZE [B] | 0 | 0 | 0 | 0 |  |
| PM REQ I BW | [102.94654083251953; 112.30531311035156] | [101.1535415649414; 110.34931945800781] | [100.00406646728516; 110.34931945800781] | [17.180007934570312; 549.76025390625] | ≠ |
| PM REQ O BW | [308.839599609375] | [303.46063232421875] | [300.01220703125] | [51.54001998901367] | ≠ |
| computed: macs | 8518631424 | 8669626368 | 8669626368 | 213909504 | ≠ |
| computed: macs_padded | 8858370048 | 8858370048 | 8757706752 | 301989888 | ≠ |
| computed: in_bytes | 11837440 | 11935744 | 11935744 | 6430720 | ≠ |
| computed: in_bytes_padded | 12058624 | 12058624 | 11993088 | 6488064 | ≠ |
| computed: out_bytes | 16637952 | 16932864 | 16932864 | 417792 | ≠ |
| computed: out_bytes_padded | 17301504 | 17301504 | 17104896 | 589824 | ≠ |

Empty in every row: `SUB DEVICE ID`, `PARALLELIZATION STRATEGY`, `METAL TRACE ID`, `METAL TRACE REPLAY SESSION ID`, `computed: bias_adds`.

Not constant within any of these programs (not shown): `GLOBAL CALL COUNT`.

##### qkv: timing columns (S = 4)

| column: min / median / max (rows with a value) | program 3 | program 27 | program 43 | program 62 |
|---|---|---|---|---|
| HOST DURATION [ns] | 2310 / 2435 / 9050 (24) | 2320 / 2600.5 / 6170 (24) | 2400 / 2560 / 5140 (19) | 2370 / 2540 / 2740 (5) |
| OP TO OP LATENCY [ns] | 437 / 452.5 / 101987 (24) | 439 / 466.5 / 524 (24) | 441 / 456 / 523 (19) | 529 / 532 / 536 (5) |
| OP TO OP LATENCY BR/NRISC START [ns] | 439 / 452.5 / 101989 (24) | 439 / 466.5 / 524 (24) | 441 / 456 / 524 (19) | 529 / 532 / 536 (5) |
| DEVICE FW DURATION [ns] | 229097 / 252941.5 / 255297 (24) | 251710 / 254337.5 / 257596 (24) | 207231 / 208872 / 210452 (19) | 51324 / 51481 / 51553 (5) |
| DEVICE KERNEL DURATION [ns] | 225356 / 226765.5 / 230189 (24) | 224670 / 227573.5 / 230447 (24) | 151866 / 153616 / 155236 (19) | 30185 / 30316 / 30517 (5) |
| DEVICE KERNEL DURATION DM START [ns] | 225356 / 226764 / 230189 (24) | 224670 / 227573.5 / 230446 (24) | 151863 / 153616 / 155236 (19) | 30185 / 30316 / 30517 (5) |
| DEVICE KERNEL FIRST TO LAST START [ns] | 228 / 1203 / 1239 (24) | 1133 / 1187.5 / 1225 (24) | 1133 / 1204 / 1266 (19) | 1135 / 1153 / 1165 (5) |
| DEVICE BRISC KERNEL DURATION [ns] | 225355 / 226764 / 230187 (24) | 224670 / 227570 / 230446 (24) | 151859 / 153616 / 155231 (19) | 30184 / 30314 / 30515 (5) |
| DEVICE NCRISC KERNEL DURATION [ns] | 207456 / 208349.5 / 212103 (24) | 206817 / 209172 / 212179 (24) | 87495 / 88266 / 88795 (19) | 25781 / 25894 / 26067 (5) |
| DEVICE TRISC0 KERNEL DURATION [ns] | 209176 / 210115 / 213818 (24) | 208581 / 210914.5 / 213901 (24) | 92586 / 93377 / 93776 (19) | 26057 / 26165 / 26339 (5) |
| DEVICE TRISC1 KERNEL DURATION [ns] | 209197 / 210134 / 213840 (24) | 208596 / 210933.5 / 213915 (24) | 92576 / 93373 / 93765 (19) | 25994 / 26102 / 26270 (5) |
| DEVICE TRISC2 KERNEL DURATION [ns] | 209286 / 210227 / 213934 (24) | 208696 / 211028 / 214011 (24) | 92863 / 93656 / 94054 (19) | 26233 / 26348 / 26516 (5) |
| PM IDEAL [ns] | 56021 / 56021 / 56021 (24) | 57014 / 57014 / 57014 (24) | 57014 / 57014 / 57014 (19) | 11444 / 11444 / 11444 (5) |
| PM COMPUTE [ns] | 56021 / 56021 / 56021 (24) | 57014 / 57014 / 57014 (24) | 57014 / 57014 / 57014 (19) | 1408 / 1408 / 1408 (5) |
| PM BANDWIDTH [ns] | 31471 / 31471 / 31471 (24) | 31471 / 31471 / 31471 (24) | 31113 / 31113 / 31113 (19) | 11444 / 11444 / 11444 (5) |
| PM FPU UTIL (%) | 24.337 / 24.705 / 24.859 (24) | 24.741 / 25.053 / 25.377 (24) | 36.727 / 37.115 / 37.542 (19) | 4.614 / 4.644 / 4.665 (5) |
| TT_DNN_DEVICE_OP_TT_HOST_FUNC [ns] | 2310 / 2435 / 9050 (24) | 2320 / 2600.5 / 6170 (24) | 2400 / 2560 / 5140 (19) | 2370 / 2540 / 2740 (5) |

Empty in every row of these programs: `DEVICE KERNEL DURATION PER CORE MIN [ns]`, `DEVICE KERNEL DURATION PER CORE MAX [ns]`, `DEVICE KERNEL DURATION PER CORE AVG [ns]`, `DEVICE ERISC KERNEL DURATION [ns]`, `DEVICE COMPUTE CB WAIT FRONT [ns]`, `DEVICE COMPUTE CB RESERVE BACK [ns]`, `DISPATCH TOTAL CQ CMD OP TIME [ns]`, `DISPATCH GO SEND WAIT TIME [ns]`, `NOC UTIL (%)`, `MULTICAST NOC UTIL (%)`, `DRAM BW UTIL (%)`, `DRAM BW UTIL PER CTRL (%)`, `ETH BW UTIL (%)`, `NPE CONG IMPACT (%)`.

##### qkv: ATTRIBUTES as printed (S = 4)

program 3 (24 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi2;math_approx_mode=0;fp32_dest_acc_en=0;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::BFLOAT16'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCastProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=1;out_subblock_h=3;out_subblock_w=1;out_block_h=3;out_block_w=9;per_core_M=3;per_core_N=9;transpose_mcast=0;fused_activation=std::nullopt;fuse_batch=0;allowed_worker_cores={[0-0 - 10-9]})'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

program 27 (24 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi2;math_approx_mode=0;fp32_dest_acc_en=0;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::BFLOAT16'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCastProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=1;out_subblock_h=3;out_subblock_w=1;out_block_h=3;out_block_w=9;per_core_M=3;per_core_N=9;transpose_mcast=0;fused_activation=std::nullopt;fuse_batch=0;allowed_worker_cores={[0-0 - 10-9]})'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

program 43 (19 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi2;math_approx_mode=0;fp32_dest_acc_en=0;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::BFLOAT16'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCastProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=1;out_subblock_h=3;out_subblock_w=1;out_block_h=9;out_block_w=9;per_core_M=9;per_core_N=9;transpose_mcast=0;fused_activation=std::nullopt;fuse_batch=0;allowed_worker_cores={[0-0 - 10-9]})'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

program 62 (5 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi2;math_approx_mode=0;fp32_dest_acc_en=0;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::BFLOAT16'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCast1DProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=2;out_subblock_h=3;out_subblock_w=1;out_block_h=3;out_block_w=1;per_core_M=3;per_core_N=1;fuse_batch=0;fused_activation=std::nullopt;mcast_in0=1;gather_in0=0;hop_cores={};num_global_cb_receivers=0;untilize_out=0;allowed_worker_cores={[0-0 - 10-9]};stream_in1=0)'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

#### proj (S = 4)

##### proj: fields (S = 4)

`ATTR k` = an ATTRIBUTES key, `ATTR k.f` = field f of its `Name(...)` value; `inN` / `outN` = tensor slot N of the CSV; `computed:` = profile_report.py's computed columns (계산값); `differs` = `≠` when the programs' values are not all equal.

| field | program 11 | program 36 | program 51 | program 70 | differs |
|---|---|---|---|---|---|
| program_id | 11 | 36 | 51 | 70 | ≠ |
| PROGRAM HASH | 10834777717469207727 | 13388833197550617032 | 6791028468993710483 | 167619932515814091 | ≠ |
| stage (rows) | backbone:24 | frame:24 | global:19 | register:5 | ≠ |
| calls (rows) | 24 | 24 | 19 | 5 | ≠ |
| shape_status (rows) | confirmed:24 | confirmed:24 | confirmed:19 | confirmed:5 | ≠ |
| graph_call op (rows) | linear:24 | linear:24 | linear:19 | linear:5 | ≠ |
| ATTRIBUTES distinct texts | 1 | 1 | 1 | 1 |  |
| ATTR bcast_batch | true | true | true | true |  |
| ATTR compute_kernel_config | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) |  |
| ATTR compute_kernel_config.math_fidelity | HiFi4 | HiFi4 | HiFi4 | HiFi4 |  |
| ATTR compute_kernel_config.math_approx_mode | 0 | 0 | 0 | 0 |  |
| ATTR compute_kernel_config.fp32_dest_acc_en | 1 | 1 | 1 | 1 |  |
| ATTR compute_kernel_config.packer_l1_acc | 1 | 1 | 1 | 1 |  |
| ATTR compute_kernel_config.dst_full_sync_en | 0 | 0 | 0 | 0 |  |
| ATTR compute_kernel_config.throttle_level | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE |  |
| ATTR global_cb | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_dtype | DataType::FLOAT32 | DataType::FLOAT32 | DataType::FLOAT32 | DataType::FLOAT32 |  |
| ATTR output_mem_config | MemoryConfig (kind) | MemoryConfig (kind) | MemoryConfig (kind) | MemoryConfig (kind) |  |
| ATTR output_mem_config.memory_layout | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED |  |
| ATTR output_mem_config.buffer_type | BufferType::DRAM | BufferType::DRAM | BufferType::DRAM | BufferType::DRAM |  |
| ATTR output_mem_config.shard_spec | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_mem_config.nd_shard_spec | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_mem_config.created_with_nd_shard_spec | 0 | 0 | 0 | 0 |  |
| ATTR output_mem_config.per_core_allocation | 0 | 0 | 0 | 0 |  |
| ATTR output_tile | Tile (kind) | Tile (kind) | Tile (kind) | Tile (kind) |  |
| ATTR output_tile.tile_shape | {32; 32} | {32; 32} | {32; 32} | {32; 32} |  |
| ATTR output_tile.face_shape | {16; 16} | {16; 16} | {16; 16} | {16; 16} |  |
| ATTR output_tile.num_faces | 4 | 4 | 4 | 4 |  |
| ATTR program_config | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCast1DProgramConfig (kind) | ≠ |
| ATTR program_config.compute_with_storage_grid_size | 11-10 | 11-10 | 11-10 | 11-10 |  |
| ATTR program_config.in0_block_w | 1 | 1 | 1 | 2 | ≠ |
| ATTR program_config.out_subblock_h | 3 | 3 | 3 | 3 |  |
| ATTR program_config.out_subblock_w | 1 | 1 | 1 | 1 |  |
| ATTR program_config.out_block_h | 3 | 3 | 9 | 3 | ≠ |
| ATTR program_config.out_block_w | 3 | 3 | 3 | 1 | ≠ |
| ATTR program_config.per_core_M | 3 | 3 | 9 | 3 | ≠ |
| ATTR program_config.per_core_N | 3 | 3 | 3 | 1 | ≠ |
| ATTR program_config.transpose_mcast | 0 | 0 | 0 | (absent) | ≠ |
| ATTR program_config.fused_activation | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR program_config.mcast_in0 | (absent) | (absent) | (absent) | 1 | ≠ |
| ATTR program_config.gather_in0 | (absent) | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.hop_cores | (absent) | (absent) | (absent) | {} | ≠ |
| ATTR program_config.num_global_cb_receivers | (absent) | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.untilize_out | (absent) | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.fuse_batch | 0 | 0 | 0 | 0 |  |
| ATTR program_config.allowed_worker_cores | {[0-0 - 10-9]} | {[0-0 - 10-9]} | {[0-0 - 10-9]} | {[0-0 - 10-9]} |  |
| ATTR program_config.stream_in1 | (absent) | (absent) | (absent) | 0 | ≠ |
| ATTR sub_device_id | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR transpose_a | false | false | false | false |  |
| ATTR transpose_b | false | false | false | false |  |
| ATTR untilize_out | false | false | false | false |  |
| ATTR user_core_coord | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR user_fused_activation | std::nullopt | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR user_run_batched | false | false | false | false |  |
| tensor sets distinct | 1 | 1 | 1 | 1 |  |
| in0 logical | 1x4x677x1024 | 1x4x689x1024 | 1x1x2756x1024 | 1x1x68x1024 | ≠ |
| in0 padded | 1x4x704x1024 | 1x4x704x1024 | 1x1x2784x1024 | 1x1x96x1024 | ≠ |
| in0 layout | TILE | TILE | TILE | TILE |  |
| in0 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in0 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| in1 logical | 1x1x1024x1024 | 1x1x1024x1024 | 1x1x1024x1024 | 1x1x1024x1024 |  |
| in1 padded | 1x1x1024x1024 | 1x1x1024x1024 | 1x1x1024x1024 | 1x1x1024x1024 |  |
| in1 layout | TILE | TILE | TILE | TILE |  |
| in1 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in1 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| in2 logical | 1x1x1x1024 | 1x1x1x1024 | 1x1x1x1024 | 1x1x1x1024 |  |
| in2 padded | 1x1x32x1024 | 1x1x32x1024 | 1x1x32x1024 | 1x1x32x1024 |  |
| in2 layout | TILE | TILE | TILE | TILE |  |
| in2 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in2 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| out0 logical | 1x4x677x1024 | 1x4x689x1024 | 1x1x2756x1024 | 1x1x68x1024 | ≠ |
| out0 padded | 1x4x704x1024 | 1x4x704x1024 | 1x1x2784x1024 | 1x1x96x1024 | ≠ |
| out0 layout | TILE | TILE | TILE | TILE |  |
| out0 dtype | FLOAT32 | FLOAT32 | FLOAT32 | FLOAT32 |  |
| out0 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| OP CODE | MatmulDeviceOperation | MatmulDeviceOperation | MatmulDeviceOperation | MatmulDeviceOperation |  |
| OP TYPE | tt_dnn_device | tt_dnn_device | tt_dnn_device | tt_dnn_device |  |
| DEVICE ID | 0 | 0 | 0 | 0 |  |
| DEVICE ARCH | blackhole | blackhole | blackhole | blackhole |  |
| MATH FIDELITY | HiFi4 | HiFi4 | HiFi4 | HiFi4 |  |
| CORE COUNT | 88 | 88 | 110 | 32 | ≠ |
| AVAILABLE WORKER CORE COUNT | 110 | 110 | 110 | 110 |  |
| COMPUTE KERNEL SOURCE | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] |  |
| COMPUTE KERNEL HASH | ['bmm_large_block_zm_fused_bias_activation/12196149694405899118/'] | ['bmm_large_block_zm_fused_bias_activation/12196149694405899118/'] | ['bmm_large_block_zm_fused_bias_activation/16570582238881758358/'] | ['bmm_large_block_zm_fused_bias_activation/4150764496463013714/'] | ≠ |
| DATA MOVEMENT KERNEL SOURCE | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ≠ |
| DATA MOVEMENT KERNEL HASH | ['reader_bmm_tile_layout_in0_receiver/548060378845359268/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/12421801927797577457/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/11956036122996072079/'; 'reader_bmm_tile_layout_in0_sender_padding/8325868702787364821/'] | ['reader_bmm_tile_layout_in0_receiver/548060378845359268/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/12421801927797577457/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/11956036122996072079/'; 'reader_bmm_tile_layout_in0_sender_padding/8325868702787364821/'] | ['reader_bmm_tile_layout_in0_receiver/9421120630441447570/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/2903783403062740153/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/15220968064566617339/'; 'reader_bmm_tile_layout_in0_sender_padding/11932164690109109910/'] | ['reader_bmm_tile_layout_in1_sender_writer_padding/10451072043072851337/'; 'reader_bmm_tile_layout_in0_receiver/2439066323763231653/'; 'reader_bmm_tile_layout_in0_sender_padding/7212579211643741290/'] | ≠ |
| PROGRAM CACHE HIT | False | False | False | False |  |
| TENSIX DM 0 MAX KERNEL SIZE [B] | 2976 | 2976 | 2896 | 2056 | ≠ |
| TENSIX DM 1 MAX KERNEL SIZE [B] | 1156 | 1156 | 1176 | 1148 | ≠ |
| TENSIX COMPUTE 0 MAX KERNEL SIZE [B] | 2564 | 2564 | 2340 | 2224 | ≠ |
| TENSIX COMPUTE 1 MAX KERNEL SIZE [B] | 2976 | 2976 | 3128 | 1924 | ≠ |
| TENSIX COMPUTE 2 MAX KERNEL SIZE [B] | 3336 | 3336 | 3364 | 3220 | ≠ |
| ACTIVE ETH DM 0 MAX KERNEL SIZE [B] | 0 | 0 | 0 | 0 |  |
| ACTIVE ETH DM 1 MAX KERNEL SIZE [B] | 0 | 0 | 0 | 0 |  |
| IDLE ETH DM 0 MAX KERNEL SIZE [B] | 0 | 0 | 0 | 0 |  |
| IDLE ETH DM 1 MAX KERNEL SIZE [B] | 0 | 0 | 0 | 0 |  |
| PM REQ I BW | [154.41705322265625; 56.15165328979492] | [151.7316436767578; 55.17514419555664] | [150.00741577148438; 55.17514419555664] | [51.54903030395508; 549.8563232421875] | ≠ |
| PM REQ O BW | [308.8341064453125] | [303.4632873535156] | [300.01483154296875] | [103.09806060791016] | ≠ |
| computed: macs | 2839543808 | 2889875456 | 2889875456 | 71303168 | ≠ |
| computed: macs_padded | 2952790016 | 2952790016 | 2919235584 | 100663296 | ≠ |
| computed: bias_adds | 2772992 | 2822144 | 2822144 | 69632 | ≠ |
| computed: in_bytes | 7645184 | 7743488 | 7743488 | 2238464 | ≠ |
| computed: in_bytes_padded | 7929856 | 7929856 | 7864320 | 2359296 | ≠ |
| computed: out_bytes | 11091968 | 11288576 | 11288576 | 278528 | ≠ |
| computed: out_bytes_padded | 11534336 | 11534336 | 11403264 | 393216 | ≠ |

Empty in every row: `SUB DEVICE ID`, `PARALLELIZATION STRATEGY`, `METAL TRACE ID`, `METAL TRACE REPLAY SESSION ID`.

Not constant within any of these programs (not shown): `GLOBAL CALL COUNT`.

##### proj: timing columns (S = 4)

| column: min / median / max (rows with a value) | program 11 | program 36 | program 51 | program 70 |
|---|---|---|---|---|
| HOST DURATION [ns] | 2600 / 2745 / 7740 (24) | 2630 / 2855 / 6580 (24) | 2390 / 2730 / 2991 (19) | 2580 / 2630 / 6380 (5) |
| OP TO OP LATENCY [ns] | 461 / 490 / 500 (24) | 461 / 489.5 / 521 (24) | 465 / 475 / 536 (19) | 443 / 447 / 453 (5) |
| OP TO OP LATENCY BR/NRISC START [ns] | 462 / 490 / 501 (24) | 461 / 489.5 / 525 (24) | 465 / 475 / 536 (19) | 443 / 447 / 453 (5) |
| DEVICE FW DURATION [ns] | 176008 / 177875 / 180123 (24) | 175949 / 178077 / 180765 (24) | 124973 / 127315 / 130521 (19) | 24996 / 25221 / 25330 (5) |
| DEVICE KERNEL DURATION [ns] | 167587 / 168611.5 / 170961 (24) | 167559 / 168798.5 / 170182 (24) | 111640 / 113664 / 115179 (19) | 22965 / 23130 / 23302 (5) |
| DEVICE KERNEL DURATION DM START [ns] | 167586 / 168611.5 / 170959 (24) | 167559 / 168798.5 / 170182 (24) | 111640 / 113664 / 115179 (19) | 22965 / 23130 / 23302 (5) |
| DEVICE KERNEL FIRST TO LAST START [ns] | 741 / 1130.5 / 1259 (24) | 519 / 1207 / 1240 (24) | 1147 / 1208 / 1246 (19) | 1207 / 1221 / 1238 (5) |
| DEVICE BRISC KERNEL DURATION [ns] | 167586 / 168608.5 / 170959 (24) | 167556 / 168794.5 / 170180 (24) | 111638 / 113664 / 115178 (19) | 22961 / 23129 / 23302 (5) |
| DEVICE NCRISC KERNEL DURATION [ns] | 154059 / 154958.5 / 157197 (24) | 154116 / 155050 / 156364 (24) | 64384 / 66138 / 67805 (19) | 19450 / 19497 / 19520 (5) |
| DEVICE TRISC0 KERNEL DURATION [ns] | 154935 / 155812 / 158059 (24) | 154967 / 155913.5 / 157209 (24) | 67176 / 69073 / 70513 (19) | 20080 / 20123 / 20151 (5) |
| DEVICE TRISC1 KERNEL DURATION [ns] | 154997 / 155885 / 158125 (24) | 155031 / 155988 / 157290 (24) | 66976 / 68870 / 70305 (19) | 19806 / 19842 / 19880 (5) |
| DEVICE TRISC2 KERNEL DURATION [ns] | 155067 / 155955.5 / 158200 (24) | 155107 / 156058.5 / 157356 (24) | 67301 / 69199 / 70630 (19) | 20115 / 20160 / 20181 (5) |
| PM IDEAL [ns] | 37348 / 37348 / 37348 (24) | 38009 / 38009 / 38009 (24) | 38009 / 38009 / 38009 (19) | 3814 / 3814 / 3814 (5) |
| PM COMPUTE [ns] | 37348 / 37348 / 37348 (24) | 38009 / 38009 / 38009 (24) | 38009 / 38009 / 38009 (19) | 939 / 939 / 939 (5) |
| PM BANDWIDTH [ns] | 20980 / 20980 / 20980 (24) | 20980 / 20980 / 20980 (24) | 20742 / 20742 / 20742 (19) | 3814 / 3814 / 3814 (5) |
| PM FPU UTIL (%) | 21.846 / 22.151 / 22.286 (24) | 22.334 / 22.517 / 22.684 (24) | 33 / 33.44 / 34.046 (19) | 4.03 / 4.06 / 4.089 (5) |
| TT_DNN_DEVICE_OP_TT_HOST_FUNC [ns] | 2600 / 2745 / 7740 (24) | 2630 / 2855 / 6580 (24) | 2390 / 2730 / 2991 (19) | 2580 / 2630 / 6380 (5) |

Empty in every row of these programs: `DEVICE KERNEL DURATION PER CORE MIN [ns]`, `DEVICE KERNEL DURATION PER CORE MAX [ns]`, `DEVICE KERNEL DURATION PER CORE AVG [ns]`, `DEVICE ERISC KERNEL DURATION [ns]`, `DEVICE COMPUTE CB WAIT FRONT [ns]`, `DEVICE COMPUTE CB RESERVE BACK [ns]`, `DISPATCH TOTAL CQ CMD OP TIME [ns]`, `DISPATCH GO SEND WAIT TIME [ns]`, `NOC UTIL (%)`, `MULTICAST NOC UTIL (%)`, `DRAM BW UTIL (%)`, `DRAM BW UTIL PER CTRL (%)`, `ETH BW UTIL (%)`, `NPE CONG IMPACT (%)`.

##### proj: ATTRIBUTES as printed (S = 4)

program 11 (24 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi4;math_approx_mode=0;fp32_dest_acc_en=1;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::FLOAT32'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCastProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=1;out_subblock_h=3;out_subblock_w=1;out_block_h=3;out_block_w=3;per_core_M=3;per_core_N=3;transpose_mcast=0;fused_activation=std::nullopt;fuse_batch=0;allowed_worker_cores={[0-0 - 10-9]})'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

program 36 (24 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi4;math_approx_mode=0;fp32_dest_acc_en=1;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::FLOAT32'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCastProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=1;out_subblock_h=3;out_subblock_w=1;out_block_h=3;out_block_w=3;per_core_M=3;per_core_N=3;transpose_mcast=0;fused_activation=std::nullopt;fuse_batch=0;allowed_worker_cores={[0-0 - 10-9]})'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

program 51 (19 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi4;math_approx_mode=0;fp32_dest_acc_en=1;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::FLOAT32'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCastProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=1;out_subblock_h=3;out_subblock_w=1;out_block_h=9;out_block_w=3;per_core_M=9;per_core_N=3;transpose_mcast=0;fused_activation=std::nullopt;fuse_batch=0;allowed_worker_cores={[0-0 - 10-9]})'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

program 70 (5 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi4;math_approx_mode=0;fp32_dest_acc_en=1;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::FLOAT32'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCast1DProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=2;out_subblock_h=3;out_subblock_w=1;out_block_h=3;out_block_w=1;per_core_M=3;per_core_N=1;fuse_batch=0;fused_activation=std::nullopt;mcast_in0=1;gather_in0=0;hop_cores={};num_global_cb_receivers=0;untilize_out=0;allowed_worker_cores={[0-0 - 10-9]};stream_in1=0)'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

### 1.8 프로그램별 덤프, S = 1

1.7절과 같은 형식입니다. 출력 그대로입니다.

#### fc2 (S = 1)

##### fc2: fields (S = 1)

`ATTR k` = an ATTRIBUTES key, `ATTR k.f` = field f of its `Name(...)` value; `inN` / `outN` = tensor slot N of the CSV; `computed:` = profile_report.py's computed columns (계산값); `differs` = `≠` when the programs' values are not all equal.

| field | program 16 | program 38 | program 53 | differs |
|---|---|---|---|---|
| program_id | 16 | 38 | 53 | ≠ |
| PROGRAM HASH | 17398010738707111795 | 15045621528811879680 | 12577147875293095133 | ≠ |
| stage (rows) | backbone:24 | frame:24, global:19 | register:5 | ≠ |
| calls (rows) | 24 | 43 | 5 | ≠ |
| shape_status (rows) | confirmed:24 | confirmed:43 | confirmed:5 | ≠ |
| graph_call op (rows) | linear:24 | linear:43 | linear:5 | ≠ |
| ATTRIBUTES distinct texts | 1 | 1 | 1 |  |
| ATTR bcast_batch | true | true | true |  |
| ATTR compute_kernel_config | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) |  |
| ATTR compute_kernel_config.math_fidelity | HiFi4 | HiFi4 | HiFi4 |  |
| ATTR compute_kernel_config.math_approx_mode | 0 | 0 | 0 |  |
| ATTR compute_kernel_config.fp32_dest_acc_en | 1 | 1 | 1 |  |
| ATTR compute_kernel_config.packer_l1_acc | 1 | 1 | 1 |  |
| ATTR compute_kernel_config.dst_full_sync_en | 0 | 0 | 0 |  |
| ATTR compute_kernel_config.throttle_level | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE |  |
| ATTR global_cb | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_dtype | DataType::FLOAT32 | DataType::FLOAT32 | DataType::FLOAT32 |  |
| ATTR output_mem_config | MemoryConfig (kind) | MemoryConfig (kind) | MemoryConfig (kind) |  |
| ATTR output_mem_config.memory_layout | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED |  |
| ATTR output_mem_config.buffer_type | BufferType::DRAM | BufferType::DRAM | BufferType::DRAM |  |
| ATTR output_mem_config.shard_spec | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_mem_config.nd_shard_spec | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_mem_config.created_with_nd_shard_spec | 0 | 0 | 0 |  |
| ATTR output_mem_config.per_core_allocation | 0 | 0 | 0 |  |
| ATTR output_tile | Tile (kind) | Tile (kind) | Tile (kind) |  |
| ATTR output_tile.tile_shape | {32; 32} | {32; 32} | {32; 32} |  |
| ATTR output_tile.face_shape | {16; 16} | {16; 16} | {16; 16} |  |
| ATTR output_tile.num_faces | 4 | 4 | 4 |  |
| ATTR program_config | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCast1DProgramConfig (kind) | ≠ |
| ATTR program_config.compute_with_storage_grid_size | 11-10 | 11-10 | 11-10 |  |
| ATTR program_config.in0_block_w | 1 | 1 | 2 | ≠ |
| ATTR program_config.out_subblock_h | 3 | 3 | 1 | ≠ |
| ATTR program_config.out_subblock_w | 1 | 1 | 1 |  |
| ATTR program_config.out_block_h | 3 | 3 | 1 | ≠ |
| ATTR program_config.out_block_w | 3 | 3 | 1 | ≠ |
| ATTR program_config.per_core_M | 3 | 3 | 1 | ≠ |
| ATTR program_config.per_core_N | 3 | 3 | 1 | ≠ |
| ATTR program_config.transpose_mcast | 0 | 0 | (absent) | ≠ |
| ATTR program_config.fused_activation | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR program_config.mcast_in0 | (absent) | (absent) | 1 | ≠ |
| ATTR program_config.gather_in0 | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.hop_cores | (absent) | (absent) | {} | ≠ |
| ATTR program_config.num_global_cb_receivers | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.untilize_out | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.fuse_batch | 0 | 0 | 0 |  |
| ATTR program_config.allowed_worker_cores | {[0-0 - 10-9]} | {[0-0 - 10-9]} | {[0-0 - 10-9]} |  |
| ATTR program_config.stream_in1 | (absent) | (absent) | 0 | ≠ |
| ATTR sub_device_id | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR transpose_a | false | false | false |  |
| ATTR transpose_b | false | false | false |  |
| ATTR untilize_out | false | false | false |  |
| ATTR user_core_coord | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR user_fused_activation | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR user_run_batched | false | false | false |  |
| tensor sets distinct | 1 | 1 | 1 |  |
| in0 logical | 1x1x677x4096 | 1x1x689x4096 | 1x1x17x4096 | ≠ |
| in0 padded | 1x1x704x4096 | 1x1x704x4096 | 1x1x32x4096 | ≠ |
| in0 layout | TILE | TILE | TILE |  |
| in0 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in0 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| in1 logical | 1x1x4096x1024 | 1x1x4096x1024 | 1x1x4096x1024 |  |
| in1 padded | 1x1x4096x1024 | 1x1x4096x1024 | 1x1x4096x1024 |  |
| in1 layout | TILE | TILE | TILE |  |
| in1 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in1 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| in2 logical | 1x1x1x1024 | 1x1x1x1024 | 1x1x1x1024 |  |
| in2 padded | 1x1x32x1024 | 1x1x32x1024 | 1x1x32x1024 |  |
| in2 layout | TILE | TILE | TILE |  |
| in2 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in2 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| out0 logical | 1x1x677x1024 | 1x1x689x1024 | 1x1x17x1024 | ≠ |
| out0 padded | 1x1x704x1024 | 1x1x704x1024 | 1x1x32x1024 | ≠ |
| out0 layout | TILE | TILE | TILE |  |
| out0 dtype | FLOAT32 | FLOAT32 | FLOAT32 |  |
| out0 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| OP CODE | MatmulDeviceOperation | MatmulDeviceOperation | MatmulDeviceOperation |  |
| OP TYPE | tt_dnn_device | tt_dnn_device | tt_dnn_device |  |
| DEVICE ID | 0 | 0 | 0 |  |
| DEVICE ARCH | blackhole | blackhole | blackhole |  |
| MATH FIDELITY | HiFi4 | HiFi4 | HiFi4 |  |
| CORE COUNT | 88 | 88 | 32 | ≠ |
| AVAILABLE WORKER CORE COUNT | 110 | 110 | 110 |  |
| COMPUTE KERNEL SOURCE | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] |  |
| COMPUTE KERNEL HASH | ['bmm_large_block_zm_fused_bias_activation/6053119525184967561/'] | ['bmm_large_block_zm_fused_bias_activation/6053119525184967561/'] | ['bmm_large_block_zm_fused_bias_activation/17749051470752353399/'] | ≠ |
| DATA MOVEMENT KERNEL SOURCE | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ≠ |
| DATA MOVEMENT KERNEL HASH | ['reader_bmm_tile_layout_in0_receiver/11365029058728211694/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/6100059346823822797/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/3306854281495648800/'; 'reader_bmm_tile_layout_in0_sender_padding/990677429107361174/'] | ['reader_bmm_tile_layout_in0_receiver/11365029058728211694/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/6100059346823822797/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/3306854281495648800/'; 'reader_bmm_tile_layout_in0_sender_padding/990677429107361174/'] | ['reader_bmm_tile_layout_in1_sender_writer_padding/8679123698616157491/'; 'reader_bmm_tile_layout_in0_receiver/11696013605478280642/'; 'reader_bmm_tile_layout_in0_sender_padding/13516489256109064105/'] | ≠ |
| PROGRAM CACHE HIT | False | False | False |  |
| TENSIX DM 0 MAX KERNEL SIZE [B] | 2836 | 2836 | 2036 | ≠ |
| TENSIX DM 1 MAX KERNEL SIZE [B] | 1116 | 1116 | 1084 | ≠ |
| TENSIX COMPUTE 0 MAX KERNEL SIZE [B] | 2276 | 2276 | 2116 | ≠ |
| TENSIX COMPUTE 1 MAX KERNEL SIZE [B] | 2776 | 2776 | 1780 | ≠ |
| TENSIX COMPUTE 2 MAX KERNEL SIZE [B] | 3280 | 3280 | 2680 | ≠ |
| ACTIVE ETH DM 0 MAX KERNEL SIZE [B] | 0 | 0 | 0 |  |
| ACTIVE ETH DM 1 MAX KERNEL SIZE [B] | 0 | 0 | 0 |  |
| IDLE ETH DM 0 MAX KERNEL SIZE [B] | 0 | 0 | 0 |  |
| IDLE ETH DM 1 MAX KERNEL SIZE [B] | 0 | 0 | 0 |  |
| PM REQ I BW | [154.41705322265625; 224.6066131591797] | [151.7316436767578; 220.70057678222656] | [17.180757522583008; 549.7842407226562] | ≠ |
| PM REQ O BW | [77.20852661132812] | [75.8658218383789] | [8.590378761291504] | ≠ |
| computed: macs | 2839543808 | 2889875456 | 71303168 | ≠ |
| computed: macs_padded | 2952790016 | 2952790016 | 134217728 | ≠ |
| computed: bias_adds | 693248 | 705536 | 17408 | ≠ |
| computed: in_bytes | 13936640 | 14034944 | 8529920 | ≠ |
| computed: in_bytes_padded | 14221312 | 14221312 | 8716288 | ≠ |
| computed: out_bytes | 2772992 | 2822144 | 69632 | ≠ |
| computed: out_bytes_padded | 2883584 | 2883584 | 131072 | ≠ |

Empty in every row: `SUB DEVICE ID`, `PARALLELIZATION STRATEGY`, `METAL TRACE ID`, `METAL TRACE REPLAY SESSION ID`.

Not constant within any of these programs (not shown): `GLOBAL CALL COUNT`.

##### fc2: timing columns (S = 1)

| column: min / median / max (rows with a value) | program 16 | program 38 | program 53 |
|---|---|---|---|
| HOST DURATION [ns] | 2220 / 2450.5 / 6130 (24) | 2160 / 2390 / 31200 (43) | 2360 / 2510 / 4911 (5) |
| OP TO OP LATENCY [ns] | 13026 / 21370.5 / 52263 (24) | 8380 / 21824 / 37627 (43) | 71141 / 71504 / 102415 (5) |
| OP TO OP LATENCY BR/NRISC START [ns] | 13041 / 21382.5 / 52267 (24) | 8390 / 21836 / 37641 (43) | 71143 / 71504 / 102415 (5) |
| DEVICE FW DURATION [ns] | 128385 / 129959 / 132623 (24) | 126742 / 129535 / 132967 (43) | 61013 / 61064 / 61130 (5) |
| DEVICE KERNEL DURATION [ns] | 126202 / 127755.5 / 130432 (24) | 124556 / 127335 / 130777 (43) | 59282 / 59359 / 59401 (5) |
| DEVICE KERNEL DURATION DM START [ns] | 126199 / 127745.5 / 130419 (24) | 124550 / 127328 / 130770 (43) | 59282 / 59359 / 59399 (5) |
| DEVICE KERNEL FIRST TO LAST START [ns] | 232 / 243.5 / 281 (24) | 221 / 241 / 281 (43) | 296 / 314 / 339 (5) |
| DEVICE BRISC KERNEL DURATION [ns] | 126199 / 127745 / 130416 (24) | 124550 / 127328 / 130759 (43) | 59273 / 59359 / 59399 (5) |
| DEVICE NCRISC KERNEL DURATION [ns] | 112275 / 113603.5 / 116236 (24) | 111048 / 113316 / 116711 (43) | 57773 / 57856 / 57890 (5) |
| DEVICE TRISC0 KERNEL DURATION [ns] | 113084 / 114431 / 117043 (24) | 111865 / 114156 / 117527 (43) | 58067 / 58141 / 58192 (5) |
| DEVICE TRISC1 KERNEL DURATION [ns] | 112876 / 114215.5 / 116836 (24) | 111652 / 113925 / 117310 (43) | 57899 / 57984 / 58021 (5) |
| DEVICE TRISC2 KERNEL DURATION [ns] | 113298 / 114622.5 / 117242 (24) | 112068 / 114353 / 117747 (43) | 58119 / 58194 / 58247 (5) |
| PM IDEAL [ns] | 37348 / 37348 / 37348 (24) | 38009 / 38009 / 38009 (43) | 15258 / 15258 / 15258 (5) |
| PM COMPUTE [ns] | 37348 / 37348 / 37348 (24) | 38009 / 38009 / 38009 (43) | 939 / 939 / 939 (5) |
| PM BANDWIDTH [ns] | 15258 / 15258 / 15258 (24) | 15258 / 15258 / 15258 (43) | 15258 / 15258 / 15258 (5) |
| PM FPU UTIL (%) | 28.634 / 29.234 / 29.594 (24) | 29.064 / 29.85 / 30.516 (43) | 1.581 / 1.582 / 1.584 (5) |
| TT_DNN_DEVICE_OP_TT_HOST_FUNC [ns] | 2220 / 2450.5 / 6130 (24) | 2160 / 2390 / 31200 (43) | 2360 / 2510 / 4911 (5) |

Empty in every row of these programs: `DEVICE KERNEL DURATION PER CORE MIN [ns]`, `DEVICE KERNEL DURATION PER CORE MAX [ns]`, `DEVICE KERNEL DURATION PER CORE AVG [ns]`, `DEVICE ERISC KERNEL DURATION [ns]`, `DEVICE COMPUTE CB WAIT FRONT [ns]`, `DEVICE COMPUTE CB RESERVE BACK [ns]`, `DISPATCH TOTAL CQ CMD OP TIME [ns]`, `DISPATCH GO SEND WAIT TIME [ns]`, `NOC UTIL (%)`, `MULTICAST NOC UTIL (%)`, `DRAM BW UTIL (%)`, `DRAM BW UTIL PER CTRL (%)`, `ETH BW UTIL (%)`, `NPE CONG IMPACT (%)`.

##### fc2: ATTRIBUTES as printed (S = 1)

program 16 (24 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi4;math_approx_mode=0;fp32_dest_acc_en=1;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::FLOAT32'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCastProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=1;out_subblock_h=3;out_subblock_w=1;out_block_h=3;out_block_w=3;per_core_M=3;per_core_N=3;transpose_mcast=0;fused_activation=std::nullopt;fuse_batch=0;allowed_worker_cores={[0-0 - 10-9]})'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

program 38 (43 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi4;math_approx_mode=0;fp32_dest_acc_en=1;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::FLOAT32'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCastProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=1;out_subblock_h=3;out_subblock_w=1;out_block_h=3;out_block_w=3;per_core_M=3;per_core_N=3;transpose_mcast=0;fused_activation=std::nullopt;fuse_batch=0;allowed_worker_cores={[0-0 - 10-9]})'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

program 53 (5 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi4;math_approx_mode=0;fp32_dest_acc_en=1;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::FLOAT32'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCast1DProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=2;out_subblock_h=1;out_subblock_w=1;out_block_h=1;out_block_w=1;per_core_M=1;per_core_N=1;fuse_batch=0;fused_activation=std::nullopt;mcast_in0=1;gather_in0=0;hop_cores={};num_global_cb_receivers=0;untilize_out=0;allowed_worker_cores={[0-0 - 10-9]};stream_in1=0)'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

#### fc1 (S = 1)

##### fc1: fields (S = 1)

`ATTR k` = an ATTRIBUTES key, `ATTR k.f` = field f of its `Name(...)` value; `inN` / `outN` = tensor slot N of the CSV; `computed:` = profile_report.py's computed columns (계산값); `differs` = `≠` when the programs' values are not all equal.

| field | program 14 | program 37 | program 52 | differs |
|---|---|---|---|---|
| program_id | 14 | 37 | 52 | ≠ |
| PROGRAM HASH | 329680945407563631 | 10325917785726624371 | 992723746239945526 | ≠ |
| stage (rows) | backbone:24 | frame:24, global:19 | register:5 | ≠ |
| calls (rows) | 24 | 43 | 5 | ≠ |
| shape_status (rows) | confirmed:24 | confirmed:43 | confirmed:5 | ≠ |
| graph_call op (rows) | linear:24 | linear:43 | linear:5 | ≠ |
| ATTRIBUTES distinct texts | 1 | 1 | 1 |  |
| ATTR bcast_batch | true | true | true |  |
| ATTR compute_kernel_config | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) |  |
| ATTR compute_kernel_config.math_fidelity | HiFi2 | HiFi2 | HiFi2 |  |
| ATTR compute_kernel_config.math_approx_mode | 0 | 0 | 0 |  |
| ATTR compute_kernel_config.fp32_dest_acc_en | 0 | 0 | 0 |  |
| ATTR compute_kernel_config.packer_l1_acc | 1 | 1 | 1 |  |
| ATTR compute_kernel_config.dst_full_sync_en | 0 | 0 | 0 |  |
| ATTR compute_kernel_config.throttle_level | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE |  |
| ATTR global_cb | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_dtype | DataType::BFLOAT16 | DataType::BFLOAT16 | DataType::BFLOAT16 |  |
| ATTR output_mem_config | MemoryConfig (kind) | MemoryConfig (kind) | MemoryConfig (kind) |  |
| ATTR output_mem_config.memory_layout | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED |  |
| ATTR output_mem_config.buffer_type | BufferType::DRAM | BufferType::DRAM | BufferType::DRAM |  |
| ATTR output_mem_config.shard_spec | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_mem_config.nd_shard_spec | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_mem_config.created_with_nd_shard_spec | 0 | 0 | 0 |  |
| ATTR output_mem_config.per_core_allocation | 0 | 0 | 0 |  |
| ATTR output_tile | Tile (kind) | Tile (kind) | Tile (kind) |  |
| ATTR output_tile.tile_shape | {32; 32} | {32; 32} | {32; 32} |  |
| ATTR output_tile.face_shape | {16; 16} | {16; 16} | {16; 16} |  |
| ATTR output_tile.num_faces | 4 | 4 | 4 |  |
| ATTR program_config | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCast1DProgramConfig (kind) | ≠ |
| ATTR program_config.compute_with_storage_grid_size | 11-10 | 11-10 | 11-10 |  |
| ATTR program_config.in0_block_w | 1 | 1 | 2 | ≠ |
| ATTR program_config.out_subblock_h | 3 | 3 | 1 | ≠ |
| ATTR program_config.out_subblock_w | 2 | 2 | 2 |  |
| ATTR program_config.out_block_h | 3 | 3 | 1 | ≠ |
| ATTR program_config.out_block_w | 12 | 12 | 2 | ≠ |
| ATTR program_config.per_core_M | 3 | 3 | 1 | ≠ |
| ATTR program_config.per_core_N | 12 | 12 | 2 | ≠ |
| ATTR program_config.transpose_mcast | 0 | 0 | (absent) | ≠ |
| ATTR program_config.fused_activation | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR program_config.mcast_in0 | (absent) | (absent) | 1 | ≠ |
| ATTR program_config.gather_in0 | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.hop_cores | (absent) | (absent) | {} | ≠ |
| ATTR program_config.num_global_cb_receivers | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.untilize_out | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.fuse_batch | 0 | 0 | 0 |  |
| ATTR program_config.allowed_worker_cores | {[0-0 - 10-9]} | {[0-0 - 10-9]} | {[0-0 - 10-9]} |  |
| ATTR program_config.stream_in1 | (absent) | (absent) | 0 | ≠ |
| ATTR sub_device_id | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR transpose_a | false | false | false |  |
| ATTR transpose_b | false | false | false |  |
| ATTR untilize_out | false | false | false |  |
| ATTR user_core_coord | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR user_fused_activation | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR user_run_batched | false | false | false |  |
| tensor sets distinct | 1 | 1 | 1 |  |
| in0 logical | 1x1x677x1024 | 1x1x689x1024 | 1x1x17x1024 | ≠ |
| in0 padded | 1x1x704x1024 | 1x1x704x1024 | 1x1x32x1024 | ≠ |
| in0 layout | TILE | TILE | TILE |  |
| in0 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in0 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| in1 logical | 1x1x1024x4096 | 1x1x1024x4096 | 1x1x1024x4096 |  |
| in1 padded | 1x1x1024x4096 | 1x1x1024x4096 | 1x1x1024x4096 |  |
| in1 layout | TILE | TILE | TILE |  |
| in1 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in1 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| in2 logical | 1x1x1x4096 | 1x1x1x4096 | 1x1x1x4096 |  |
| in2 padded | 1x1x32x4096 | 1x1x32x4096 | 1x1x32x4096 |  |
| in2 layout | TILE | TILE | TILE |  |
| in2 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in2 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| out0 logical | 1x1x677x4096 | 1x1x689x4096 | 1x1x17x4096 | ≠ |
| out0 padded | 1x1x704x4096 | 1x1x704x4096 | 1x1x32x4096 | ≠ |
| out0 layout | TILE | TILE | TILE |  |
| out0 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| out0 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| OP CODE | MatmulDeviceOperation | MatmulDeviceOperation | MatmulDeviceOperation |  |
| OP TYPE | tt_dnn_device | tt_dnn_device | tt_dnn_device |  |
| DEVICE ID | 0 | 0 | 0 |  |
| DEVICE ARCH | blackhole | blackhole | blackhole |  |
| MATH FIDELITY | HiFi2 | HiFi2 | HiFi2 |  |
| CORE COUNT | 88 | 88 | 64 | ≠ |
| AVAILABLE WORKER CORE COUNT | 110 | 110 | 110 |  |
| COMPUTE KERNEL SOURCE | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] |  |
| COMPUTE KERNEL HASH | ['bmm_large_block_zm_fused_bias_activation/18363854424804634035/'] | ['bmm_large_block_zm_fused_bias_activation/18363854424804634035/'] | ['bmm_large_block_zm_fused_bias_activation/9400242070967182874/'] | ≠ |
| DATA MOVEMENT KERNEL SOURCE | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ≠ |
| DATA MOVEMENT KERNEL HASH | ['reader_bmm_tile_layout_in0_receiver/16082168591250405284/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/10153282399059332135/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/8863206250571796239/'; 'reader_bmm_tile_layout_in0_sender_padding/12989201659750187843/'] | ['reader_bmm_tile_layout_in0_receiver/16082168591250405284/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/10153282399059332135/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/8863206250571796239/'; 'reader_bmm_tile_layout_in0_sender_padding/12989201659750187843/'] | ['reader_bmm_tile_layout_in1_sender_writer_padding/12114721209800472881/'; 'reader_bmm_tile_layout_in0_receiver/188061657027968661/'; 'reader_bmm_tile_layout_in0_sender_padding/9485334985732157119/'] | ≠ |
| PROGRAM CACHE HIT | False | False | False |  |
| TENSIX DM 0 MAX KERNEL SIZE [B] | 3012 | 3012 | 2204 | ≠ |
| TENSIX DM 1 MAX KERNEL SIZE [B] | 1112 | 1112 | 1084 | ≠ |
| TENSIX COMPUTE 0 MAX KERNEL SIZE [B] | 2224 | 2224 | 2080 | ≠ |
| TENSIX COMPUTE 1 MAX KERNEL SIZE [B] | 3216 | 3216 | 1700 | ≠ |
| TENSIX COMPUTE 2 MAX KERNEL SIZE [B] | 4040 | 4040 | 2948 | ≠ |
| ACTIVE ETH DM 0 MAX KERNEL SIZE [B] | 0 | 0 | 0 |  |
| ACTIVE ETH DM 1 MAX KERNEL SIZE [B] | 0 | 0 | 0 |  |
| IDLE ETH DM 0 MAX KERNEL SIZE [B] | 0 | 0 | 0 |  |
| IDLE ETH DM 1 MAX KERNEL SIZE [B] | 0 | 0 | 0 |  |
| PM REQ I BW | [77.20439147949219; 449.1891784667969] | [75.86382293701172; 441.3895263671875] | [4.295189380645752; 549.7842407226562] | ≠ |
| PM REQ O BW | [308.81756591796875] | [303.4552917480469] | [17.180757522583008] | ≠ |
| computed: macs | 2839543808 | 2889875456 | 71303168 | ≠ |
| computed: macs_padded | 2952790016 | 2952790016 | 134217728 | ≠ |
| computed: bias_adds | 2772992 | 2822144 | 69632 | ≠ |
| computed: in_bytes | 9783296 | 9807872 | 8431616 | ≠ |
| computed: in_bytes_padded | 10092544 | 10092544 | 8716288 | ≠ |
| computed: out_bytes | 5545984 | 5644288 | 139264 | ≠ |
| computed: out_bytes_padded | 5767168 | 5767168 | 262144 | ≠ |

Empty in every row: `SUB DEVICE ID`, `PARALLELIZATION STRATEGY`, `METAL TRACE ID`, `METAL TRACE REPLAY SESSION ID`.

Not constant within any of these programs (not shown): `GLOBAL CALL COUNT`.

##### fc1: timing columns (S = 1)

| column: min / median / max (rows with a value) | program 14 | program 37 | program 52 |
|---|---|---|---|
| HOST DURATION [ns] | 2221 / 2365 / 5030 (24) | 2200 / 2400 / 6150 (43) | 2440 / 2491 / 5280 (5) |
| OP TO OP LATENCY [ns] | 538 / 38235.5 / 91019 (24) | 487 / 33418 / 93920 (43) | 59283 / 65449 / 68991 (5) |
| OP TO OP LATENCY BR/NRISC START [ns] | 540 / 38246.5 / 91026 (24) | 487 / 33418 / 93932 (43) | 59283 / 65449 / 68991 (5) |
| DEVICE FW DURATION [ns] | 73201 / 74750 / 77686 (24) | 73297 / 74627 / 92700 (43) | 24334 / 24579 / 24816 (5) |
| DEVICE KERNEL DURATION [ns] | 71277 / 72541.5 / 73662 (24) | 71107 / 72344 / 74038 (43) | 22479 / 22709 / 22939 (5) |
| DEVICE KERNEL DURATION DM START [ns] | 71266 / 72532 / 73655 (24) | 71097 / 72337 / 74025 (43) | 22478 / 22707 / 22939 (5) |
| DEVICE KERNEL FIRST TO LAST START [ns] | 244 / 257 / 1147 (24) | 227 / 258 / 1190 (43) | 304 / 323 / 333 (5) |
| DEVICE BRISC KERNEL DURATION [ns] | 71266 / 72530 / 73655 (24) | 71097 / 72324 / 74025 (43) | 22478 / 22701 / 22939 (5) |
| DEVICE NCRISC KERNEL DURATION [ns] | 45888 / 46928 / 47693 (24) | 46050 / 46885 / 48052 (43) | 19396 / 19619 / 19821 (5) |
| DEVICE TRISC0 KERNEL DURATION [ns] | 48826 / 49584.5 / 50268 (24) | 48881 / 49656 / 50527 (43) | 21961 / 22187 / 22430 (5) |
| DEVICE TRISC1 KERNEL DURATION [ns] | 48570 / 49333 / 49999 (24) | 48627 / 49404 / 50273 (43) | 20571 / 20661 / 20864 (5) |
| DEVICE TRISC2 KERNEL DURATION [ns] | 48889 / 49644 / 50327 (24) | 48936 / 49710 / 50590 (43) | 20814 / 20896 / 21119 (5) |
| PM IDEAL [ns] | 18675 / 18675 / 18675 (24) | 19005 / 19005 / 19005 (43) | 15258 / 15258 / 15258 (5) |
| PM COMPUTE [ns] | 18675 / 18675 / 18675 (24) | 19005 / 19005 / 19005 (43) | 470 / 470 / 470 (5) |
| PM BANDWIDTH [ns] | 15258 / 15258 / 15258 (24) | 15258 / 15258 / 15258 (43) | 15258 / 15258 / 15258 (5) |
| PM FPU UTIL (%) | 25.352 / 25.744 / 26.201 (24) | 25.669 / 26.27 / 26.727 (43) | 2.049 / 2.07 / 2.091 (5) |
| TT_DNN_DEVICE_OP_TT_HOST_FUNC [ns] | 2221 / 2365 / 5030 (24) | 2200 / 2400 / 6150 (43) | 2440 / 2491 / 5280 (5) |

Empty in every row of these programs: `DEVICE KERNEL DURATION PER CORE MIN [ns]`, `DEVICE KERNEL DURATION PER CORE MAX [ns]`, `DEVICE KERNEL DURATION PER CORE AVG [ns]`, `DEVICE ERISC KERNEL DURATION [ns]`, `DEVICE COMPUTE CB WAIT FRONT [ns]`, `DEVICE COMPUTE CB RESERVE BACK [ns]`, `DISPATCH TOTAL CQ CMD OP TIME [ns]`, `DISPATCH GO SEND WAIT TIME [ns]`, `NOC UTIL (%)`, `MULTICAST NOC UTIL (%)`, `DRAM BW UTIL (%)`, `DRAM BW UTIL PER CTRL (%)`, `ETH BW UTIL (%)`, `NPE CONG IMPACT (%)`.

##### fc1: ATTRIBUTES as printed (S = 1)

program 14 (24 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi2;math_approx_mode=0;fp32_dest_acc_en=0;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::BFLOAT16'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCastProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=1;out_subblock_h=3;out_subblock_w=2;out_block_h=3;out_block_w=12;per_core_M=3;per_core_N=12;transpose_mcast=0;fused_activation=std::nullopt;fuse_batch=0;allowed_worker_cores={[0-0 - 10-9]})'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

program 37 (43 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi2;math_approx_mode=0;fp32_dest_acc_en=0;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::BFLOAT16'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCastProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=1;out_subblock_h=3;out_subblock_w=2;out_block_h=3;out_block_w=12;per_core_M=3;per_core_N=12;transpose_mcast=0;fused_activation=std::nullopt;fuse_batch=0;allowed_worker_cores={[0-0 - 10-9]})'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

program 52 (5 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi2;math_approx_mode=0;fp32_dest_acc_en=0;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::BFLOAT16'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCast1DProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=2;out_subblock_h=1;out_subblock_w=2;out_block_h=1;out_block_w=2;per_core_M=1;per_core_N=2;fuse_batch=0;fused_activation=std::nullopt;mcast_in0=1;gather_in0=0;hop_cores={};num_global_cb_receivers=0;untilize_out=0;allowed_worker_cores={[0-0 - 10-9]};stream_in1=0)'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

#### qkv (S = 1)

##### qkv: fields (S = 1)

`ATTR k` = an ATTRIBUTES key, `ATTR k.f` = field f of its `Name(...)` value; `inN` / `outN` = tensor slot N of the CSV; `computed:` = profile_report.py's computed columns (계산값); `differs` = `≠` when the programs' values are not all equal.

| field | program 3 | program 27 | program 43 | differs |
|---|---|---|---|---|
| program_id | 3 | 27 | 43 | ≠ |
| PROGRAM HASH | 5262603858375083611 | 3331193592609134428 | 8523959813425153330 | ≠ |
| stage (rows) | backbone:24 | frame:24, global:19 | register:5 | ≠ |
| calls (rows) | 24 | 43 | 5 | ≠ |
| shape_status (rows) | confirmed:24 | confirmed:43 | confirmed:5 | ≠ |
| graph_call op (rows) | linear:24 | linear:43 | linear:5 | ≠ |
| ATTRIBUTES distinct texts | 1 | 1 | 1 |  |
| ATTR bcast_batch | true | true | true |  |
| ATTR compute_kernel_config | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) |  |
| ATTR compute_kernel_config.math_fidelity | HiFi2 | HiFi2 | HiFi2 |  |
| ATTR compute_kernel_config.math_approx_mode | 0 | 0 | 0 |  |
| ATTR compute_kernel_config.fp32_dest_acc_en | 0 | 0 | 0 |  |
| ATTR compute_kernel_config.packer_l1_acc | 1 | 1 | 1 |  |
| ATTR compute_kernel_config.dst_full_sync_en | 0 | 0 | 0 |  |
| ATTR compute_kernel_config.throttle_level | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE |  |
| ATTR global_cb | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_dtype | DataType::BFLOAT16 | DataType::BFLOAT16 | DataType::BFLOAT16 |  |
| ATTR output_mem_config | MemoryConfig (kind) | MemoryConfig (kind) | MemoryConfig (kind) |  |
| ATTR output_mem_config.memory_layout | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED |  |
| ATTR output_mem_config.buffer_type | BufferType::DRAM | BufferType::DRAM | BufferType::DRAM |  |
| ATTR output_mem_config.shard_spec | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_mem_config.nd_shard_spec | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_mem_config.created_with_nd_shard_spec | 0 | 0 | 0 |  |
| ATTR output_mem_config.per_core_allocation | 0 | 0 | 0 |  |
| ATTR output_tile | Tile (kind) | Tile (kind) | Tile (kind) |  |
| ATTR output_tile.tile_shape | {32; 32} | {32; 32} | {32; 32} |  |
| ATTR output_tile.face_shape | {16; 16} | {16; 16} | {16; 16} |  |
| ATTR output_tile.num_faces | 4 | 4 | 4 |  |
| ATTR program_config | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCast1DProgramConfig (kind) | ≠ |
| ATTR program_config.compute_with_storage_grid_size | 11-10 | 11-10 | 11-10 |  |
| ATTR program_config.in0_block_w | 1 | 1 | 2 | ≠ |
| ATTR program_config.out_subblock_h | 3 | 3 | 1 | ≠ |
| ATTR program_config.out_subblock_w | 1 | 1 | 1 |  |
| ATTR program_config.out_block_h | 3 | 3 | 1 | ≠ |
| ATTR program_config.out_block_w | 9 | 9 | 1 | ≠ |
| ATTR program_config.per_core_M | 3 | 3 | 1 | ≠ |
| ATTR program_config.per_core_N | 9 | 9 | 1 | ≠ |
| ATTR program_config.transpose_mcast | 0 | 0 | (absent) | ≠ |
| ATTR program_config.fused_activation | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR program_config.mcast_in0 | (absent) | (absent) | 1 | ≠ |
| ATTR program_config.gather_in0 | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.hop_cores | (absent) | (absent) | {} | ≠ |
| ATTR program_config.num_global_cb_receivers | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.untilize_out | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.fuse_batch | 0 | 0 | 0 |  |
| ATTR program_config.allowed_worker_cores | {[0-0 - 10-9]} | {[0-0 - 10-9]} | {[0-0 - 10-9]} |  |
| ATTR program_config.stream_in1 | (absent) | (absent) | 0 | ≠ |
| ATTR sub_device_id | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR transpose_a | false | false | false |  |
| ATTR transpose_b | false | false | false |  |
| ATTR untilize_out | false | false | false |  |
| ATTR user_core_coord | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR user_fused_activation | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR user_run_batched | false | false | false |  |
| tensor sets distinct | 1 | 1 | 1 |  |
| in0 logical | 1x1x677x1024 | 1x1x689x1024 | 1x1x17x1024 | ≠ |
| in0 padded | 1x1x704x1024 | 1x1x704x1024 | 1x1x32x1024 | ≠ |
| in0 layout | TILE | TILE | TILE |  |
| in0 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in0 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| in1 logical | 1x1x1024x3072 | 1x1x1024x3072 | 1x1x1024x3072 |  |
| in1 padded | 1x1x1024x3072 | 1x1x1024x3072 | 1x1x1024x3072 |  |
| in1 layout | TILE | TILE | TILE |  |
| in1 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in1 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| out0 logical | 1x1x677x3072 | 1x1x689x3072 | 1x1x17x3072 | ≠ |
| out0 padded | 1x1x704x3072 | 1x1x704x3072 | 1x1x32x3072 | ≠ |
| out0 layout | TILE | TILE | TILE |  |
| out0 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| out0 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| OP CODE | MatmulDeviceOperation | MatmulDeviceOperation | MatmulDeviceOperation |  |
| OP TYPE | tt_dnn_device | tt_dnn_device | tt_dnn_device |  |
| DEVICE ID | 0 | 0 | 0 |  |
| DEVICE ARCH | blackhole | blackhole | blackhole |  |
| MATH FIDELITY | HiFi2 | HiFi2 | HiFi2 |  |
| CORE COUNT | 88 | 88 | 96 | ≠ |
| AVAILABLE WORKER CORE COUNT | 110 | 110 | 110 |  |
| COMPUTE KERNEL SOURCE | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] |  |
| COMPUTE KERNEL HASH | ['bmm_large_block_zm_fused_bias_activation/4756333924367789460/'] | ['bmm_large_block_zm_fused_bias_activation/4756333924367789460/'] | ['bmm_large_block_zm_fused_bias_activation/7877229384115010995/'] | ≠ |
| DATA MOVEMENT KERNEL SOURCE | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ≠ |
| DATA MOVEMENT KERNEL HASH | ['reader_bmm_tile_layout_in0_receiver/12035667030137202780/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/12263123755945294404/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/7825948058694190420/'; 'reader_bmm_tile_layout_in0_sender_padding/9858950996601402327/'] | ['reader_bmm_tile_layout_in0_receiver/12035667030137202780/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/12263123755945294404/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/7825948058694190420/'; 'reader_bmm_tile_layout_in0_sender_padding/9858950996601402327/'] | ['reader_bmm_tile_layout_in1_sender_writer_padding/7241292474537809571/'; 'reader_bmm_tile_layout_in0_receiver/8737115372900812310/'; 'reader_bmm_tile_layout_in0_sender_padding/1225320185208389705/'] | ≠ |
| PROGRAM CACHE HIT | False | False | False |  |
| TENSIX DM 0 MAX KERNEL SIZE [B] | 2032 | 2032 | 1568 | ≠ |
| TENSIX DM 1 MAX KERNEL SIZE [B] | 1112 | 1112 | 1084 | ≠ |
| TENSIX COMPUTE 0 MAX KERNEL SIZE [B] | 2092 | 2092 | 2320 | ≠ |
| TENSIX COMPUTE 1 MAX KERNEL SIZE [B] | 2408 | 2408 | 1812 | ≠ |
| TENSIX COMPUTE 2 MAX KERNEL SIZE [B] | 2704 | 2704 | 2360 | ≠ |
| ACTIVE ETH DM 0 MAX KERNEL SIZE [B] | 0 | 0 | 0 |  |
| ACTIVE ETH DM 1 MAX KERNEL SIZE [B] | 0 | 0 | 0 |  |
| IDLE ETH DM 0 MAX KERNEL SIZE [B] | 0 | 0 | 0 |  |
| IDLE ETH DM 1 MAX KERNEL SIZE [B] | 0 | 0 | 0 |  |
| PM REQ I BW | [102.94102478027344; 449.19720458984375] | [101.14999389648438; 441.38177490234375] | [5.726668834686279; 549.76025390625] | ≠ |
| PM REQ O BW | [308.8230895996094] | [303.4499816894531] | [17.180007934570312] | ≠ |
| computed: macs | 2129657856 | 2167406592 | 53477376 | ≠ |
| computed: macs_padded | 2214592512 | 2214592512 | 100663296 | ≠ |
| computed: in_bytes | 7677952 | 7702528 | 6326272 | ≠ |
| computed: in_bytes_padded | 7733248 | 7733248 | 6356992 | ≠ |
| computed: out_bytes | 4159488 | 4233216 | 104448 | ≠ |
| computed: out_bytes_padded | 4325376 | 4325376 | 196608 | ≠ |

Empty in every row: `SUB DEVICE ID`, `PARALLELIZATION STRATEGY`, `METAL TRACE ID`, `METAL TRACE REPLAY SESSION ID`, `computed: bias_adds`.

Not constant within any of these programs (not shown): `GLOBAL CALL COUNT`.

##### qkv: timing columns (S = 1)

| column: min / median / max (rows with a value) | program 3 | program 27 | program 43 |
|---|---|---|---|
| HOST DURATION [ns] | 2170 / 2390 / 4860 (24) | 2220 / 2370 / 4450 (43) | 2481 / 2580 / 9650 (5) |
| OP TO OP LATENCY [ns] | 55018 / 63837.5 / 106701 (24) | 57258 / 65297 / 95692 (43) | 62437 / 66293 / 74826 (5) |
| OP TO OP LATENCY BR/NRISC START [ns] | 55024 / 63847.5 / 106703 (24) | 57267 / 65303 / 95698 (43) | 62439 / 66293 / 74826 (5) |
| DEVICE FW DURATION [ns] | 59465 / 60405.5 / 61179 (24) | 58730 / 60187 / 60766 (43) | 26403 / 26450 / 26504 (5) |
| DEVICE KERNEL DURATION [ns] | 57267 / 58200.5 / 58967 (24) | 56533 / 57980 / 58581 (43) | 24470 / 24501 / 24542 (5) |
| DEVICE KERNEL DURATION DM START [ns] | 57254 / 58197 / 58958 (24) | 56515 / 57980 / 58579 (43) | 24470 / 24501 / 24542 (5) |
| DEVICE KERNEL FIRST TO LAST START [ns] | 236 / 250.5 / 284 (24) | 228 / 252 / 287 (43) | 303 / 322 / 329 (5) |
| DEVICE BRISC KERNEL DURATION [ns] | 57253 / 58196 / 58958 (24) | 56507 / 57979 / 58573 (43) | 24470 / 24501 / 24537 (5) |
| DEVICE NCRISC KERNEL DURATION [ns] | 39238 / 39693.5 / 40444 (24) | 38893 / 39626 / 40178 (43) | 22806 / 22812 / 22833 (5) |
| DEVICE TRISC0 KERNEL DURATION [ns] | 40946 / 41411 / 42154 (24) | 40604 / 41338 / 41887 (43) | 23010 / 23014 / 23041 (5) |
| DEVICE TRISC1 KERNEL DURATION [ns] | 40916 / 41376 / 42133 (24) | 40581 / 41308 / 41858 (43) | 22940 / 22944 / 22971 (5) |
| DEVICE TRISC2 KERNEL DURATION [ns] | 41121 / 41586.5 / 42347 (24) | 40792 / 41507 / 42073 (43) | 23046 / 23069 / 23089 (5) |
| PM IDEAL [ns] | 14006 / 14006 / 14006 (24) | 14254 / 14254 / 14254 (43) | 11444 / 11444 / 11444 (5) |
| PM COMPUTE [ns] | 14006 / 14006 / 14006 (24) | 14254 / 14254 / 14254 (43) | 352 / 352 / 352 (5) |
| PM BANDWIDTH [ns] | 11444 / 11444 / 11444 (24) | 11444 / 11444 / 11444 (43) | 11444 / 11444 / 11444 (5) |
| PM FPU UTIL (%) | 23.752 / 24.065 / 24.457 (24) | 24.332 / 24.584 / 25.214 (43) | 1.434 / 1.437 / 1.438 (5) |
| TT_DNN_DEVICE_OP_TT_HOST_FUNC [ns] | 2170 / 2390 / 4860 (24) | 2220 / 2370 / 4450 (43) | 2481 / 2580 / 9650 (5) |

Empty in every row of these programs: `DEVICE KERNEL DURATION PER CORE MIN [ns]`, `DEVICE KERNEL DURATION PER CORE MAX [ns]`, `DEVICE KERNEL DURATION PER CORE AVG [ns]`, `DEVICE ERISC KERNEL DURATION [ns]`, `DEVICE COMPUTE CB WAIT FRONT [ns]`, `DEVICE COMPUTE CB RESERVE BACK [ns]`, `DISPATCH TOTAL CQ CMD OP TIME [ns]`, `DISPATCH GO SEND WAIT TIME [ns]`, `NOC UTIL (%)`, `MULTICAST NOC UTIL (%)`, `DRAM BW UTIL (%)`, `DRAM BW UTIL PER CTRL (%)`, `ETH BW UTIL (%)`, `NPE CONG IMPACT (%)`.

##### qkv: ATTRIBUTES as printed (S = 1)

program 3 (24 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi2;math_approx_mode=0;fp32_dest_acc_en=0;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::BFLOAT16'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCastProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=1;out_subblock_h=3;out_subblock_w=1;out_block_h=3;out_block_w=9;per_core_M=3;per_core_N=9;transpose_mcast=0;fused_activation=std::nullopt;fuse_batch=0;allowed_worker_cores={[0-0 - 10-9]})'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

program 27 (43 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi2;math_approx_mode=0;fp32_dest_acc_en=0;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::BFLOAT16'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCastProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=1;out_subblock_h=3;out_subblock_w=1;out_block_h=3;out_block_w=9;per_core_M=3;per_core_N=9;transpose_mcast=0;fused_activation=std::nullopt;fuse_batch=0;allowed_worker_cores={[0-0 - 10-9]})'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

program 43 (5 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi2;math_approx_mode=0;fp32_dest_acc_en=0;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::BFLOAT16'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCast1DProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=2;out_subblock_h=1;out_subblock_w=1;out_block_h=1;out_block_w=1;per_core_M=1;per_core_N=1;fuse_batch=0;fused_activation=std::nullopt;mcast_in0=1;gather_in0=0;hop_cores={};num_global_cb_receivers=0;untilize_out=0;allowed_worker_cores={[0-0 - 10-9]};stream_in1=0)'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

#### proj (S = 1)

##### proj: fields (S = 1)

`ATTR k` = an ATTRIBUTES key, `ATTR k.f` = field f of its `Name(...)` value; `inN` / `outN` = tensor slot N of the CSV; `computed:` = profile_report.py's computed columns (계산값); `differs` = `≠` when the programs' values are not all equal.

| field | program 11 | program 36 | program 51 | differs |
|---|---|---|---|---|
| program_id | 11 | 36 | 51 | ≠ |
| PROGRAM HASH | 3640955934034465524 | 4918534654381752768 | 9534675389966786709 | ≠ |
| stage (rows) | backbone:24 | frame:24, global:19 | register:5 | ≠ |
| calls (rows) | 24 | 43 | 5 | ≠ |
| shape_status (rows) | confirmed:24 | confirmed:43 | confirmed:5 | ≠ |
| graph_call op (rows) | linear:24 | linear:43 | linear:5 | ≠ |
| ATTRIBUTES distinct texts | 1 | 1 | 1 |  |
| ATTR bcast_batch | true | true | true |  |
| ATTR compute_kernel_config | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) | ComputeKernelConfig (kind) |  |
| ATTR compute_kernel_config.math_fidelity | HiFi4 | HiFi4 | HiFi4 |  |
| ATTR compute_kernel_config.math_approx_mode | 0 | 0 | 0 |  |
| ATTR compute_kernel_config.fp32_dest_acc_en | 1 | 1 | 1 |  |
| ATTR compute_kernel_config.packer_l1_acc | 1 | 1 | 1 |  |
| ATTR compute_kernel_config.dst_full_sync_en | 0 | 0 | 0 |  |
| ATTR compute_kernel_config.throttle_level | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE | ThrottleLevel::NO_THROTTLE |  |
| ATTR global_cb | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_dtype | DataType::FLOAT32 | DataType::FLOAT32 | DataType::FLOAT32 |  |
| ATTR output_mem_config | MemoryConfig (kind) | MemoryConfig (kind) | MemoryConfig (kind) |  |
| ATTR output_mem_config.memory_layout | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED | TensorMemoryLayout::INTERLEAVED |  |
| ATTR output_mem_config.buffer_type | BufferType::DRAM | BufferType::DRAM | BufferType::DRAM |  |
| ATTR output_mem_config.shard_spec | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_mem_config.nd_shard_spec | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR output_mem_config.created_with_nd_shard_spec | 0 | 0 | 0 |  |
| ATTR output_mem_config.per_core_allocation | 0 | 0 | 0 |  |
| ATTR output_tile | Tile (kind) | Tile (kind) | Tile (kind) |  |
| ATTR output_tile.tile_shape | {32; 32} | {32; 32} | {32; 32} |  |
| ATTR output_tile.face_shape | {16; 16} | {16; 16} | {16; 16} |  |
| ATTR output_tile.num_faces | 4 | 4 | 4 |  |
| ATTR program_config | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCastProgramConfig (kind) | MatmulMultiCoreReuseMultiCast1DProgramConfig (kind) | ≠ |
| ATTR program_config.compute_with_storage_grid_size | 11-10 | 11-10 | 11-10 |  |
| ATTR program_config.in0_block_w | 1 | 1 | 2 | ≠ |
| ATTR program_config.out_subblock_h | 3 | 3 | 1 | ≠ |
| ATTR program_config.out_subblock_w | 1 | 1 | 1 |  |
| ATTR program_config.out_block_h | 3 | 3 | 1 | ≠ |
| ATTR program_config.out_block_w | 3 | 3 | 1 | ≠ |
| ATTR program_config.per_core_M | 3 | 3 | 1 | ≠ |
| ATTR program_config.per_core_N | 3 | 3 | 1 | ≠ |
| ATTR program_config.transpose_mcast | 0 | 0 | (absent) | ≠ |
| ATTR program_config.fused_activation | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR program_config.mcast_in0 | (absent) | (absent) | 1 | ≠ |
| ATTR program_config.gather_in0 | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.hop_cores | (absent) | (absent) | {} | ≠ |
| ATTR program_config.num_global_cb_receivers | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.untilize_out | (absent) | (absent) | 0 | ≠ |
| ATTR program_config.fuse_batch | 0 | 0 | 0 |  |
| ATTR program_config.allowed_worker_cores | {[0-0 - 10-9]} | {[0-0 - 10-9]} | {[0-0 - 10-9]} |  |
| ATTR program_config.stream_in1 | (absent) | (absent) | 0 | ≠ |
| ATTR sub_device_id | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR transpose_a | false | false | false |  |
| ATTR transpose_b | false | false | false |  |
| ATTR untilize_out | false | false | false |  |
| ATTR user_core_coord | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR user_fused_activation | std::nullopt | std::nullopt | std::nullopt |  |
| ATTR user_run_batched | false | false | false |  |
| tensor sets distinct | 1 | 1 | 1 |  |
| in0 logical | 1x1x677x1024 | 1x1x689x1024 | 1x1x17x1024 | ≠ |
| in0 padded | 1x1x704x1024 | 1x1x704x1024 | 1x1x32x1024 | ≠ |
| in0 layout | TILE | TILE | TILE |  |
| in0 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in0 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| in1 logical | 1x1x1024x1024 | 1x1x1024x1024 | 1x1x1024x1024 |  |
| in1 padded | 1x1x1024x1024 | 1x1x1024x1024 | 1x1x1024x1024 |  |
| in1 layout | TILE | TILE | TILE |  |
| in1 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in1 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| in2 logical | 1x1x1x1024 | 1x1x1x1024 | 1x1x1x1024 |  |
| in2 padded | 1x1x32x1024 | 1x1x32x1024 | 1x1x32x1024 |  |
| in2 layout | TILE | TILE | TILE |  |
| in2 dtype | BFLOAT16 | BFLOAT16 | BFLOAT16 |  |
| in2 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| out0 logical | 1x1x677x1024 | 1x1x689x1024 | 1x1x17x1024 | ≠ |
| out0 padded | 1x1x704x1024 | 1x1x704x1024 | 1x1x32x1024 | ≠ |
| out0 layout | TILE | TILE | TILE |  |
| out0 dtype | FLOAT32 | FLOAT32 | FLOAT32 |  |
| out0 memory | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED | DEV_1_DRAM_INTERLEAVED |  |
| OP CODE | MatmulDeviceOperation | MatmulDeviceOperation | MatmulDeviceOperation |  |
| OP TYPE | tt_dnn_device | tt_dnn_device | tt_dnn_device |  |
| DEVICE ID | 0 | 0 | 0 |  |
| DEVICE ARCH | blackhole | blackhole | blackhole |  |
| MATH FIDELITY | HiFi4 | HiFi4 | HiFi4 |  |
| CORE COUNT | 88 | 88 | 32 | ≠ |
| AVAILABLE WORKER CORE COUNT | 110 | 110 | 110 |  |
| COMPUTE KERNEL SOURCE | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/compute/bmm_large_block_zm_fused_bias_activation.cpp'] |  |
| COMPUTE KERNEL HASH | ['bmm_large_block_zm_fused_bias_activation/4836759297828594472/'] | ['bmm_large_block_zm_fused_bias_activation/4836759297828594472/'] | ['bmm_large_block_zm_fused_bias_activation/11592789639222041274/'] | ≠ |
| DATA MOVEMENT KERNEL SOURCE | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_receiver_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ['ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in1_sender_writer_padding.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_receiver.cpp'; 'ttnn/cpp/ttnn/operations/matmul/device/kernels/dataflow/reader_bmm_tile_layout_in0_sender_padding.cpp'] | ≠ |
| DATA MOVEMENT KERNEL HASH | ['reader_bmm_tile_layout_in0_receiver/1098444227632043121/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/13122407339282835660/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/18140523764153737635/'; 'reader_bmm_tile_layout_in0_sender_padding/11863460827445488313/'] | ['reader_bmm_tile_layout_in0_receiver/1098444227632043121/'; 'reader_bmm_tile_layout_in1_receiver_writer_padding/13122407339282835660/'; 'reader_bmm_tile_layout_in1_sender_writer_padding/18140523764153737635/'; 'reader_bmm_tile_layout_in0_sender_padding/11863460827445488313/'] | ['reader_bmm_tile_layout_in1_sender_writer_padding/15853522071700815197/'; 'reader_bmm_tile_layout_in0_receiver/10606149788242200509/'; 'reader_bmm_tile_layout_in0_sender_padding/16767245178828740751/'] | ≠ |
| PROGRAM CACHE HIT | False | False | False |  |
| TENSIX DM 0 MAX KERNEL SIZE [B] | 2896 | 2896 | 2052 | ≠ |
| TENSIX DM 1 MAX KERNEL SIZE [B] | 1112 | 1112 | 1084 | ≠ |
| TENSIX COMPUTE 0 MAX KERNEL SIZE [B] | 2276 | 2276 | 2120 | ≠ |
| TENSIX COMPUTE 1 MAX KERNEL SIZE [B] | 2776 | 2776 | 1780 | ≠ |
| TENSIX COMPUTE 2 MAX KERNEL SIZE [B] | 3284 | 3284 | 2680 | ≠ |
| ACTIVE ETH DM 0 MAX KERNEL SIZE [B] | 0 | 0 | 0 |  |
| ACTIVE ETH DM 1 MAX KERNEL SIZE [B] | 0 | 0 | 0 |  |
| IDLE ETH DM 0 MAX KERNEL SIZE [B] | 0 | 0 | 0 |  |
| IDLE ETH DM 1 MAX KERNEL SIZE [B] | 0 | 0 | 0 |  |
| PM REQ I BW | [154.4005126953125; 224.5825653076172] | [151.71966552734375; 220.6831512451172] | [17.18301010131836; 549.8563232421875] | ≠ |
| PM REQ O BW | [308.801025390625] | [303.4393310546875] | [34.36602020263672] | ≠ |
| computed: macs | 709885952 | 722468864 | 17825792 | ≠ |
| computed: macs_padded | 738197504 | 738197504 | 33554432 | ≠ |
| computed: bias_adds | 693248 | 705536 | 17408 | ≠ |
| computed: in_bytes | 3485696 | 3510272 | 2134016 | ≠ |
| computed: in_bytes_padded | 3604480 | 3604480 | 2228224 | ≠ |
| computed: out_bytes | 2772992 | 2822144 | 69632 | ≠ |
| computed: out_bytes_padded | 2883584 | 2883584 | 131072 | ≠ |

Empty in every row: `SUB DEVICE ID`, `PARALLELIZATION STRATEGY`, `METAL TRACE ID`, `METAL TRACE REPLAY SESSION ID`.

Not constant within any of these programs (not shown): `GLOBAL CALL COUNT`.

##### proj: timing columns (S = 1)

| column: min / median / max (rows with a value) | program 11 | program 36 | program 51 |
|---|---|---|---|
| HOST DURATION [ns] | 2290 / 2470 / 4770 (24) | 2310 / 2550 / 6220 (43) | 2550 / 2640 / 2650 (5) |
| OP TO OP LATENCY [ns] | 456 / 483.5 / 492 (24) | 462 / 483 / 539 (43) | 91852 / 94554 / 98227 (5) |
| OP TO OP LATENCY BR/NRISC START [ns] | 457 / 484 / 492 (24) | 462 / 484 / 540 (43) | 91856 / 94554 / 98227 (5) |
| DEVICE FW DURATION [ns] | 46073 / 46798.5 / 47798 (24) | 45904 / 46665 / 47973 (43) | 17923 / 17937 / 17973 (5) |
| DEVICE KERNEL DURATION [ns] | 42106 / 42567.5 / 43542 (24) | 41947 / 42547 / 43380 (43) | 16194 / 16219 / 16243 (5) |
| DEVICE KERNEL DURATION DM START [ns] | 42105 / 42564 / 43542 (24) | 41944 / 42544 / 43379 (43) | 16193 / 16219 / 16243 (5) |
| DEVICE KERNEL FIRST TO LAST START [ns] | 1196 / 1229.5 / 1253 (24) | 1056 / 1234 / 1260 (43) | 319 / 331 / 342 (5) |
| DEVICE BRISC KERNEL DURATION [ns] | 42105 / 42561 / 43535 (24) | 41944 / 42544 / 43376 (43) | 16185 / 16219 / 16241 (5) |
| DEVICE NCRISC KERNEL DURATION [ns] | 28299 / 28638.5 / 29237 (24) | 28042 / 28576 / 29251 (43) | 14732 / 14743 / 14756 (5) |
| DEVICE TRISC0 KERNEL DURATION [ns] | 29121 / 29460.5 / 30050 (24) | 28853 / 29400 / 30068 (43) | 15020 / 15023 / 15043 (5) |
| DEVICE TRISC1 KERNEL DURATION [ns] | 28900 / 29234.5 / 29833 (24) | 28633 / 29173 / 29849 (43) | 14862 / 14871 / 14876 (5) |
| DEVICE TRISC2 KERNEL DURATION [ns] | 29336 / 29666.5 / 30273 (24) | 29072 / 29608 / 30270 (43) | 15069 / 15084 / 15104 (5) |
| PM IDEAL [ns] | 9338 / 9338 / 9338 (24) | 9503 / 9503 / 9503 (43) | 3814 / 3814 / 3814 (5) |
| PM COMPUTE [ns] | 9338 / 9338 / 9338 (24) | 9503 / 9503 / 9503 (43) | 235 / 235 / 235 (5) |
| PM BANDWIDTH [ns] | 5245 / 5245 / 5245 (24) | 5245 / 5245 / 5245 (43) | 3814 / 3814 / 3814 (5) |
| PM FPU UTIL (%) | 21.446 / 21.937 / 22.177 (24) | 21.906 / 22.335 / 22.655 (43) | 1.447 / 1.449 / 1.451 (5) |
| TT_DNN_DEVICE_OP_TT_HOST_FUNC [ns] | 2290 / 2470 / 4770 (24) | 2310 / 2550 / 6220 (43) | 2550 / 2640 / 2650 (5) |

Empty in every row of these programs: `DEVICE KERNEL DURATION PER CORE MIN [ns]`, `DEVICE KERNEL DURATION PER CORE MAX [ns]`, `DEVICE KERNEL DURATION PER CORE AVG [ns]`, `DEVICE ERISC KERNEL DURATION [ns]`, `DEVICE COMPUTE CB WAIT FRONT [ns]`, `DEVICE COMPUTE CB RESERVE BACK [ns]`, `DISPATCH TOTAL CQ CMD OP TIME [ns]`, `DISPATCH GO SEND WAIT TIME [ns]`, `NOC UTIL (%)`, `MULTICAST NOC UTIL (%)`, `DRAM BW UTIL (%)`, `DRAM BW UTIL PER CTRL (%)`, `ETH BW UTIL (%)`, `NPE CONG IMPACT (%)`.

##### proj: ATTRIBUTES as printed (S = 1)

program 11 (24 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi4;math_approx_mode=0;fp32_dest_acc_en=1;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::FLOAT32'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCastProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=1;out_subblock_h=3;out_subblock_w=1;out_block_h=3;out_block_w=3;per_core_M=3;per_core_N=3;transpose_mcast=0;fused_activation=std::nullopt;fuse_batch=0;allowed_worker_cores={[0-0 - 10-9]})'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

program 36 (43 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi4;math_approx_mode=0;fp32_dest_acc_en=1;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::FLOAT32'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCastProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=1;out_subblock_h=3;out_subblock_w=1;out_block_h=3;out_block_w=3;per_core_M=3;per_core_N=3;transpose_mcast=0;fused_activation=std::nullopt;fuse_batch=0;allowed_worker_cores={[0-0 - 10-9]})'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

program 51 (5 rows):

```text
{'bcast_batch': 'true'; 'compute_kernel_config': 'ComputeKernelConfig(math_fidelity=HiFi4;math_approx_mode=0;fp32_dest_acc_en=1;packer_l1_acc=1;dst_full_sync_en=0;throttle_level=ThrottleLevel::NO_THROTTLE)'; 'global_cb': 'std::nullopt'; 'output_dtype': 'DataType::FLOAT32'; 'output_mem_config': 'MemoryConfig(memory_layout=TensorMemoryLayout::INTERLEAVED;buffer_type=BufferType::DRAM;shard_spec=std::nullopt;nd_shard_spec=std::nullopt;created_with_nd_shard_spec=0;per_core_allocation=0)'; 'output_tile': 'Tile(tile_shape={32; 32};face_shape={16; 16};num_faces=4)'; 'program_config': 'MatmulMultiCoreReuseMultiCast1DProgramConfig(compute_with_storage_grid_size=11-10;in0_block_w=2;out_subblock_h=1;out_subblock_w=1;out_block_h=1;out_block_w=1;per_core_M=1;per_core_N=1;fuse_batch=0;fused_activation=std::nullopt;mcast_in0=1;gather_in0=0;hop_cores={};num_global_cb_receivers=0;untilize_out=0;allowed_worker_cores={[0-0 - 10-9]};stream_in1=0)'; 'sub_device_id': 'std::nullopt'; 'transpose_a': 'false'; 'transpose_b': 'false'; 'untilize_out': 'false'; 'user_core_coord': 'std::nullopt'; 'user_fused_activation': 'std::nullopt'; 'user_run_batched': 'false'}
```

### 1.9 이 절에서 하지 않은 것

- 두 프로그램의 시간 차이를 해석하지 않았고, program_config 값을 제안하지 않았습니다(사용자 지시).
- 코어별 kernel 시간(`DEVICE KERNEL DURATION PER CORE MIN/MAX/AVG [ns]`)은 CSV의 칸이 비어 있어 적지 못했습니다. CB 대기, DISPATCH, NOC·DRAM·ETH 사용률 열도 비어 있습니다(1.3절).
- `DEVICE ERISC KERNEL DURATION [ns]`는 비어 있습니다(1.3절).
- 입력 텐서의 메모리 배치는 CSV의 `INPUT_n_MEMORY` 글(`DEV_1_DRAM_INTERLEAVED`)뿐입니다. 입력의 shard spec 같은 자세한 memory_config는 CSV에 없습니다. 출력의 memory_config는 ATTRIBUTES의 `output_mem_config`에 있습니다.
- 셈한 행은 marked 순전파 하나입니다. 같은 실행의 나머지 세 순전파는 셈하지 않았습니다(1.2절).
- `PROGRAM CACHE HIT` 열은 네 역할의 모든 행(두 S 각 288행)에서 `False`입니다. 생성기의 `same_hash_earlier` 열(같은 OP CODE와 PROGRAM HASH가 더 앞의 행에 같은 모양으로 있음)은 같은 288행 모두에서 `True`입니다. 두 값이 왜 이렇게 나오는지는 확인하지 않았습니다.
- `PM ...` 열, `COMPUTE KERNEL HASH`, `DATA MOVEMENT KERNEL HASH`가 무엇으로 정해지는지 확인하지 않았습니다.
- 이 절(1절)에서는 program_config가 ttnn 안에서 어떻게 골라졌는지 보지 않았고, `~/tt-metal`의 소스를 읽지 않았습니다. 그 경로는 2절이 `~/tt-metal`의 소스를 읽어 적었습니다(검증 A차 N5).
- 도구의 테스트는 만들지 않았습니다. 대신 kernel 시간의 최솟값·중앙값·최댓값·평균(S = 4 16, 38, 53, 72와 S = 1 16, 38, 53)을 도구 밖에서 `ops_marked.csv`로 다시 계산해 같은 값을 얻었습니다. ATTRIBUTES 나누기는 1.2절 끝의 별도 확인이 있습니다.
- 원자료는 커밋하지 않으므로(P-5 0.2절) 저장소만으로는 이 절의 숫자를 다시 만들 수 없습니다. 1.2절의 sha256으로 같은 파일인지만 가릴 수 있습니다.

## 2. 자동 선택 경로

이 절은 `program_config`를 주지 않은 fc2의 `ttnn.linear` 호출에서, 고정 태그 `8b98410e730`의 tt-metal이 어떤 program config와 program factory를 고르는지 소스만 읽고 적은 것입니다. 보드는 쓰지 않았고 `ttnn`을 import하지 않았습니다. 설정값 제안, 튜닝, 어느 쪽이 빠른지에 대한 설명은 적지 않습니다. tt-metal 안의 경로는 tt-metal 루트 기준이고, 줄 번호는 모두 `8b98410e730`의 줄 번호입니다. 항목마다 다음 셋 가운데 하나를 붙입니다.

- **사실**: 코드에서 읽은 것입니다(파일:줄).
- **계산**: 읽은 식에 이 호출의 모양을 넣어 이 문서 작성자가 한 산수입니다.
- **추론**: 코드만으로는 정해지지 않는 것입니다(장치의 실행 시 값, 다른 도구의 표기 방식 등). 모아서 2.5절에 다시 적습니다.

덤프로 확인한 값에는 "덤프와 일치"를 적습니다. 덤프는 `port/profile/t4/report_S4/programs.csv`(S = 4)와 `port/profile/t1/report_S1/programs.csv`(S = 1)이고, 읽은 행은 S = 4의 `program_id` 16(backbone), 38(frame), 53(global)과 S = 1의 38(frame 24회 + global 19회)입니다. 읽은 열은 `attributes`, `core_count_min`, `core_count_max`, `csv_input_sets`입니다. 이하 "덤프 t4 38"은 앞 파일의 `program_id` 38 행을 뜻합니다.

### 2.1 읽은 파일과 커밋 확인 명령(글자 그대로)

tt-metal 커밋과 작업 트리 상태:

```
git --no-optional-locks -C ~/tt-metal rev-parse --short=11 HEAD
git --no-optional-locks -C ~/tt-metal rev-parse HEAD
git --no-optional-locks -C ~/tt-metal status --porcelain -- ttnn/cpp/ttnn/operations/matmul/matmul.cpp ttnn/cpp/ttnn/operations/matmul/matmul_nanobind.cpp ttnn/cpp/ttnn/operations/matmul/device/matmul_device_operation.cpp ttnn/cpp/ttnn/operations/matmul/device/config/matmul_program_config.cpp ttnn/cpp/ttnn/operations/matmul/device/config/matmul_program_config.hpp ttnn/cpp/ttnn/operations/matmul/device/config/matmul_program_config_types.hpp ttnn/cpp/ttnn/operations/matmul/device/utilities/matmul_utilities.hpp ttnn/cpp/ttnn/operations/matmul/device/utilities/matmul_utilities.cpp ttnn/cpp/ttnn/operations/matmul/device/factory/matmul_multicore_reuse_mcast_2d_program_factory.hpp ttnn/cpp/ttnn/operations/matmul/device/factory/matmul_multicore_reuse_mcast_2d_program_factory.cpp ttnn/cpp/ttnn/operations/core/compute_kernel/compute_kernel_config.cpp ttnn/api/ttnn/tensor/shape/shape.hpp ttnn/api/ttnn/mesh_device_operation_adapter.hpp ttnn/api/ttnn/operation_concepts.hpp ttnn/ttnn/operations/matmul.py tt_metal/api/tt-metalium/tt_backend_api_types.hpp tt_metal/hw/inc/internal/tt-1xx/blackhole/dev_mem_map.h; echo "exit=$?"
```

출력: `8b98410e730`, `8b98410e730bb504fea43a88609756e34821d91d`, 그리고 `status`는 빈 출력과 `exit=0`이었습니다. 위 17개 파일은 작업 트리에서 고쳐지지 않았으므로 작업 트리의 파일을 그대로 읽었습니다(`git show`는 쓰지 않았습니다).

포트 쪽 파일(이 저장소, 커밋 `3b3f799`):

```
cd ~/tt-vggt-omega && git --no-optional-locks rev-parse --short HEAD; git --no-optional-locks status --porcelain -- models/demos/vggt_omega/tt/ttnn_vggt_omega.py models/demos/vggt_omega/tt/omega_tables.py; echo "exit=$?"; sha256sum port/profile/t4/report_S4/programs.csv port/profile/t1/report_S1/programs.csv | awk '{print substr($1,1,16), $2}'; stat -c '%s %n' port/profile/t4/report_S4/programs.csv port/profile/t1/report_S1/programs.csv
```

출력(다시 돌림. 같은 셸에서 이 명령 뒤에 돌린 `date`는 2026-12-11 19:07:44 KST): `3b3f799`, 빈 `status`, `exit=0`, `92ec47bc20bf9c06 port/profile/t4/report_S4/programs.csv`(282,355 바이트), `947f287b3ce3cfe8 port/profile/t1/report_S1/programs.csv`(252,534 바이트). 두 sha256은 `port/results/P-5.md` 0.2절 표의 값과 같습니다(커밋하지 않는 파일).

이 절의 첫 판은 같은 명령의 출력 `5b5409a`를 적었습니다. 그 뒤 커밋 `3b3f799`가 `ttnn_vggt_omega.py`에 `program_configs` 통로를 더해(3.1절) 줄 번호가 바뀌었으므로, 2절이 인용하는 `ttnn_vggt_omega.py`의 줄 번호는 모두 `3b3f799`의 파일에서 다시 열어 맞췄습니다(검증 A차 N3). `omega_tables.py`는 `5b5409a`와 `3b3f799` 사이에 바뀌지 않았습니다(`git --no-optional-locks diff --stat 5b5409a 3b3f799 -- models/demos/vggt_omega/tt/omega_tables.py`의 빈 출력). `program_configs`에 항목이 없으면(기본값 None) fc2 호출은 바뀌지 않았습니다: `_linear`는 `program_config`가 None이면 `ttnn.linear`에 그 키워드를 넘기지 않습니다(`ttnn_vggt_omega.py` 614-616). 2.2~2.5절은 이 기본값의 호출을 다룹니다. 이 수정을 하는 동안 HEAD가 `83e77b3`(`op_bench.py` 커밋, 19:08:38)으로 바뀌었지만, 포트 쪽 파일은 `3b3f799`와 같습니다(`git --no-optional-locks diff --stat 3b3f799 83e77b3 -- models/demos/vggt_omega/tt/ models/tests/test_omega_graph_dryrun.py port/device/e2e_driver.py port/device/golden_driver.py port/stage1/`의 빈 출력).

덤프의 `attributes`를 읽은 명령:

```
cd ~/tt-vggt-omega && python3 -I - <<'EOF'
import csv, sys
csv.field_size_limit(sys.maxsize)
def show(path, ids):
    with open(path, newline="") as f:
        rows = {r["program_id"]: r for r in csv.DictReader(f)}
    for i in ids:
        r = rows[i]
        print("=====", path, "id", i)
        for k in ["op_kind","op_code","calls","kernel_ns_mean","core_count_min","core_count_max","csv_input_sets","csv_output_sets","graph_input_sets","stages","n_attributes"]:
            print(f"  {k}: {r[k]}")
        print("  attributes:")
        for part in r["attributes"].strip("{}").split("; '"):
            print("     ", part)
show("port/profile/t4/report_S4/programs.csv", ["16","38","53"])
show("port/profile/t1/report_S1/programs.csv", ["38"])
EOF
```

읽은 파일:

| 파일 | 읽은 곳 |
| --- | --- |
| `models/demos/vggt_omega/tt/ttnn_vggt_omega.py`(이 저장소, `3b3f799`) | 240-242, 313-318, 454-468, 593-616, 695-734, 737-749, 769-794줄 |
| `models/demos/vggt_omega/tt/omega_tables.py`(이 저장소) | 267-299, 347줄 |
| `ttnn/cpp/ttnn/operations/matmul/matmul_nanobind.cpp` | 824-898줄(`linear` 바인딩) |
| `ttnn/ttnn/operations/matmul.py` | 109-112줄(golden 함수 연결) |
| `ttnn/cpp/ttnn/operations/matmul/matmul.cpp` | 전체(631줄) |
| `ttnn/cpp/ttnn/operations/matmul/device/matmul_device_operation.cpp` | 2093-2160, 2196-2209, 2368-2384, 2736-2879줄 |
| `ttnn/cpp/ttnn/operations/matmul/device/config/matmul_program_config.cpp` | 전체(1345줄) |
| `ttnn/cpp/ttnn/operations/matmul/device/config/matmul_program_config.hpp` | 전체 |
| `ttnn/cpp/ttnn/operations/matmul/device/config/matmul_program_config_types.hpp` | 전체 |
| `ttnn/cpp/ttnn/operations/matmul/device/utilities/matmul_utilities.hpp` | 전체 |
| `ttnn/cpp/ttnn/operations/matmul/device/utilities/matmul_utilities.cpp` | 1-110, 250-268줄 |
| `ttnn/cpp/ttnn/operations/matmul/device/factory/matmul_multicore_reuse_mcast_2d_program_factory.hpp` | 전체 |
| `ttnn/cpp/ttnn/operations/matmul/device/factory/matmul_multicore_reuse_mcast_2d_program_factory.cpp` | 39-108, 140-353, 376-500, 1130-1159, 3380-3552줄 |
| `ttnn/api/ttnn/mesh_device_operation_adapter.hpp` | 505-532줄 |
| `ttnn/api/ttnn/tensor/shape/shape.hpp` | 10-20줄(`get_batch_size`) |
| `ttnn/cpp/ttnn/operations/core/compute_kernel/compute_kernel_config.cpp` | 70-75줄(`get_fp32_dest_acc_en`) |
| `tt_metal/api/tt-metalium/tt_backend_api_types.hpp` | 121-149줄(`tile_size`) |
| `tt_metal/hw/inc/internal/tt-1xx/blackhole/dev_mem_map.h` | 33줄(`MEM_L1_SIZE`) |

계산은 손으로 하고, 2.3절의 C++ 식을 옮긴 임시 Python 스크립트로 네 모양 모두 한 번 더 맞춰 보았습니다(스크립트는 저장소에 넣지 않았습니다). 결과는 손 계산과 같았습니다.

### 2.2 호출에서 설정 결정까지의 경로

| # | 위치 | 코드에서 읽은 사실 | 이 호출에서의 값 | 구분 |
| --- | --- | --- | --- | --- |
| 1 | `ttnn_vggt_omega.py` 726 → 593-616 | `_linear(h2, p["fc2_w"], p["fc2_b"], fp32_out=True, program_config=fc2_pc)`(726). `fc2_pc`는 `program_configs`에 `(stage, "fc2", S)` 항목이 없으면 None(701). `hifi4 = fp32_out`(599-600), 기본 경로(601의 `"minimal"`이 아님)에서 `kw = {"bias": b, "compute_kernel_config": self.kcfg_hifi4, "dtype": ttnn.float32}`(609-613), `program_config`가 None이 아닐 때만 `kw["program_config"]`를 넣고(614-615), `ttnn.linear(h, w, **kw)`(616). 항목이 없으면 `program_config`, `memory_config`, `core_grid`, `transpose_*`는 넘기지 않습니다 | 덤프 op가 `MatmulDeviceOperation`이므로 `minimal_matmul`이 아닌 이 경로입니다. 덤프와 일치(t4 16·38·53, t1 38) | 사실 |
| 2 | `ttnn_vggt_omega.py` 240-242 | `kcfg_hifi4`: HiFi4, `math_approx_mode=False`, `fp32_dest_acc_en=True`, `packer_l1_acc=True` | 덤프 `compute_kernel_config`가 `HiFi4; math_approx_mode=0; fp32_dest_acc_en=1; packer_l1_acc=1`. 덤프와 일치 | 사실 |
| 3 | `ttnn_vggt_omega.py` 703, 722-726, 778, 782, 738-742 | `h2 = gelu(fc1 출력)`이고 `_block`의 `x`는 3차원 `(B, N, C)`(703). frame은 `(S, 689, C)`(778), global은 S > 1이면 `reshape(f, (1, S*N, C))`(782), backbone은 `(S, 677, C)`(738-742). 그래서 `h2`는 3차원 `(B, N, 4096)` bf16 TILE | 2.3.1절 표 | 사실 |
| 4 | `omega_tables.py` 287, 298-299, 347; `ttnn_vggt_omega.py` 313-318, 465 | `fc2_w = _t(mlp.fc2.weight)`(347), `_t`는 `.t().contiguous().float()`(298-299)이므로 호스트에서 미리 전치한 `(4C, C) = (4096, 1024)`. `_bf16(f.fc2_w)`(465)는 `shape` 없이 올리므로 2차원 bf16 TILE. bias는 `_bf16(f.fc2_b, (1, 1, -1))`로 `(1, 1, 1024)` bf16 TILE. `from_torch`에 `memory_config`를 넘기지 않습니다(317-318) | 덤프의 입력 1은 `1x1x4096x1024 BFLOAT16 TILE DEV_1_DRAM_INTERLEAVED`, 입력 2는 `1x1x1x1024(pad 1x1x32x1024) BFLOAT16 TILE DEV_1_DRAM_INTERLEAVED`. 덤프는 4차원으로 적습니다(2.5절 추론 4) | 사실 |
| 5 | `matmul_nanobind.cpp` 824, 881-898; `ttnn/ttnn/operations/matmul.py` 109-112 | `ttnn::bind_function<"linear">`가 C++ `linear`를 묶습니다. 키워드 기본값: `transpose_a/b = false`(887-888), `memory_config = None`(889), `program_config = None`(891), `core_grid = None`(894). Python 쪽은 golden 함수만 붙입니다 | 덤프 `transpose_a: false`, `transpose_b: false`. 덤프와 일치 | 사실 |
| 6 | `matmul.cpp` 414-452 `linear` | `core_grid`가 없으면 `user_core_coord = nullopt`(430-433). `user_run_batched = is_input_batched(b.logical_shape())`(434; 27-40은 앞쪽 차원 중 1보다 큰 것이 있는지 봄). `MatmulParams{program_config, bcast_batch=nullopt, memory_config 없으면 DRAM_MEMORY_CONFIG, dtype, compute_kernel_config, untilize_out=false, ...}`(436-450) → `bound_matmul`(451) | `b`가 2차원이라 앞쪽 차원이 없어 `user_run_batched = false`. 출력 메모리는 DRAM 인터리브, dtype FLOAT32. 덤프 `user_run_batched: false`, `user_core_coord: std::nullopt`, `output_mem_config` DRAM INTERLEAVED, `output_dtype: FLOAT32`. 덤프와 일치 | 사실, 계산 |
| 7 | `matmul.cpp` 217-363 `bound_matmul` | 223(랭크 0), 230(샤딩 입력), 239(부피 0) 검사 → 252-253 `create_matmul_attributes` → 255-259 `bias_single_tile_size = tile_size(bias dtype)` → 260-266 `get_program_config(...)`, 이 결과는 270-275의 수동 전치 판단에만 씀 → 297-305 `get_post_process_bias` → 307-308 `create_matmul_attributes` 다시 → 310-316 `ttnn::prim::matmul(a, b, post_process_bias ? nullopt : bias, ...)` | 세 검사 모두 해당 없음. bias는 bf16이므로 `tile_size(Float16_b) = 1024 × 2 = 2048` B(`tt_backend_api_types.hpp` 137-138). 고른 config가 MultiCast 계열이라 수동 전치 없음(전치 플래그도 false) | 사실, 계산 |
| 8 | `matmul.cpp` 139-215 `get_post_process_bias` | 151 bias 있음 → 155-156 `is_reuse_config`(사용자 config가 `MatmulMultiCoreReuseProgramConfig`인가) → 157-165 `reuse_config_fuses_full_block_bias`(111-113: config가 없으면 false) → 167 → 171 `is_input_batched(b)` → 176 `is_input_batched(bias)` → 181-186 bias padded `[-2]`가 타일 높이와 다르면 후처리 → 188 config 있음? → 191 `user_core_coord` 없음 → 196 출력이 DRAM이 아니면 후처리 → 198-210 `a`가 샤딩이 아니고 a·b·출력이 모두 DRAM 인터리브가 아니면 후처리 | `is_reuse_config = false`, 171 false(`b` 2차원), 176 false(`(1, 1, 1024)`의 앞쪽 차원이 모두 1), bias padded `[-2] = 32` = 타일 높이 32, 출력 DRAM, 모두 DRAM 인터리브 → `post_process_bias = false`. bias는 matmul 프로그램에 함께 들어갑니다. 덤프의 `MatmulDeviceOperation` 행에 입력 2(bias)가 있음. 덤프와 일치 | 사실, 계산 |
| 9 | `matmul_device_operation.cpp` 2736-2827 `create_matmul_attributes` | 2757-2758 `bcast_batch = parameters.bcast_batch.value_or(get_broadcast_batch(...))`; `get_broadcast_batch`(2095-2123)는 `b` padded 모양의 `get_batch_size`가 1이면 true, config가 없으면 2105-2106에서 그대로 반환. 2789-2791 dtype이 주어졌으면 그 값. 2794-2800 `init_device_compute_kernel_config`. 반환값의 `program_config`는 여전히 비어 있음(2813) | `get_batch_size((4096, 1024)) = 1`(`shape.hpp` 12-18, 앞쪽 차원 없음) → `bcast_batch = true`. 덤프 `bcast_batch: true`. 덤프와 일치 | 사실, 계산 |
| 10 | `matmul_device_operation.cpp` 2829-2855 `ttnn::prim::matmul` | **program_config가 없을 때 정하는 곳**: 2836 `program_config`가 없으면 2837-2841 bias 타일 크기 → 2843-2849 `get_program_config(...)`를 `normalized_attributes.program_config`에 저장 → 2851-2852 `normalize_program_config(config, device->compute_with_storage_grid_size())` → 2853-2854 `launch` | bias 타일 2048 B | 사실 |
| 11 | `matmul_program_config.cpp` 1013-1094 `get_program_config` | 1020-1022 config가 있으면 그대로 반환. 없으면 1023-1034 `generate_matmul_program_config(..., attributes.output_dtype.value_or(a.dtype()))`. 1038-1092 검사(격자 ≤ 장치 격자, 값 > 0, `per_core_M % out_subblock_h == 0`, `per_core_N % out_subblock_w == 0`; `allowed_worker_cores`는 이때 비어 있어 1074-1090 검사는 건너뜀) | output dtype FLOAT32. 검사는 `3 % 3`, `9 % 3`, `3 % 1`이 모두 0이라 통과 | 사실, 계산 |
| 12 | `matmul_program_config.cpp` 913-967 `generate_matmul_program_config` | 926-940 `a`가 샤딩이면 `get_matmul_program_config` → 941-954 `user_core_coord`가 있으면 `create_matmul_program_config` → 955-966 그 밖에는 `create_simple_matmul_program_config(..., device->compute_with_storage_grid_size())`(956) | `a`는 DRAM 인터리브(덤프 입력 0 `DEV_1_DRAM_INTERLEAVED`), `core_grid` 없음 → **955-966 `create_simple_matmul_program_config`** | 사실 |
| 13 | `matmul_program_config.cpp` 1096-1343 `create_simple_matmul_program_config` | 2.3절 | 네 모양 모두 1289-1340 분기 → `MatmulMultiCoreReuseMultiCastProgramConfig`(1327-1339) | 사실, 계산 |
| 14 | `matmul_program_config_types.hpp` 106-128 `normalize_program_config` | MultiCast config에 `allowed_worker_cores`가 없으면 `CoreRange((0,0), (grid.x-1, grid.y-1))`로 채움(113-119). 여기서 `grid`는 config의 `compute_with_storage_grid_size` | `(0,0)-(10,9)`. 덤프 `allowed_worker_cores={[0-0 - 10-9]}`. 덤프와 일치 | 사실, 계산 |
| 15 | `matmul_device_operation.cpp` 2201-2209, 2374-2384 | 검증(`validate_on_program_cache_miss`)과 `compute_output_specs`도 `get_program_config`를 부르지만, 이때는 config가 채워져 있어 1020-1021에서 그대로 돌아옵니다 | 새로 고르지 않음 | 사실 |
| 16 | `matmul_device_operation.cpp` 2127-2160 `select_program_factory` | 2138-2139 `MatmulMultiCoreReuseMultiCastProgramConfig` → `MatmulMultiCoreReuseMcast2DProgramFactory` | 2D mcast factory | 사실 |
| 17 | factory `.hpp` 14-46; `mesh_device_operation_adapter.hpp` 517-532; factory `.cpp` 3392-3529 | factory 구조체는 `override_runtime_arguments`와 `create_descriptor`만 선언합니다(34-45). 어댑터는 `DescriptorFactory::create_descriptor`를 부릅니다(522-531). `create_descriptor`는 `create_program_mcast_in0_in1_descriptor`(39-)를 부릅니다(3486-3528) | 2.3.4절 | 사실(launch에서 어댑터까지의 연결은 2.5절 추론 6) |

### 2.3 모양별 분기와 계산 (표)

#### 2.3.1 입력값

| | (a) frame, S = 4 | (b) global, S = 4 | (c) S = 1(frame·global 공통) | (d) backbone, S = 4 |
| --- | --- | --- | --- | --- |
| 덤프 행 | t4 38 | t4 53 | t1 38 | t4 16 |
| 덤프 입력 0 | `1x4x689x4096(pad 1x4x704x4096)` | `1x1x2756x4096(pad 1x1x2784x4096)` | `1x1x689x4096(pad 1x1x704x4096)` | `1x4x677x4096(pad 1x4x704x4096)` |
| 포트 코드의 `h2` 모양(사실, 2.2절 3) | `(4, 689, 4096)` | `(1, 2756, 4096)` | `(1, 689, 4096)` | `(4, 677, 4096)` |
| padded 모양(계산, 32의 배수로 올림) | `(4, 704, 4096)` | `(1, 2784, 4096)` | `(1, 704, 4096)` | `(4, 704, 4096)` |
| `Mt = padded[-2] / 32`(1114; `matmul_utilities.hpp` 101-102, `fuse_batch=false`라 높이만 씀) | 22 | 87 | 22 | 22 |
| `Kt = 4096 / 32`(1115; hpp 112-114) | 128 | 128 | 128 | 128 |
| `Nt = 1024 / 32`(1116; hpp 123-125, `b` padded `(4096, 1024)`) | 32 | 32 | 32 | 32 |
| `get_batch_size(a padded)`(`shape.hpp` 12-18, 앞쪽 차원의 곱) | 4 | 1 | 1 | 4 |
| `get_batch_size(b padded)` | 1 | 1 | 1 | 1 |

과제 글은 backbone과 frame을 함께 `1x4x689x4096`으로 적었지만, 덤프의 backbone 행(t4 16)은 `1x4x677x4096(pad 1x4x704x4096)`입니다. padded 모양이 frame과 같으므로 아래 계산도 같습니다.

네 모양에 공통인 값: `in0`·`in1` 타일 2048 B(bf16, `tt_backend_api_types.hpp` 138), bias 타일 2048 B, 중간(interm) 타일 4096 B(`estimate_interm_tile_size`가 `fp32_dest_acc_en`이면 `tile_size(Float32)`를 돌려줌, `matmul_utilities.cpp` 69-70; `get_fp32_dest_acc_en`은 `compute_kernel_config.cpp` 70-75), 장치 격자 `num_cores_x = 11`, `num_cores_y = 10`(1120-1121, 값은 2.5절 추론 1).

#### 2.3.2 `create_simple_matmul_program_config`에서 평가되는 조건(순서대로)

| 순서 | 줄 | 식 | (a) frame | (b) global | (c) S = 1 | (d) backbone | 구분 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 1117 | `in0_block_w = 2` | 2 | 2 | 2 | 2 | 사실 |
| 2 | 1125-1127 | `all_interleaved` = a, 출력, b가 모두 INTERLEAVED | true | true | true | true | 사실(값은 덤프의 `DEV_1_DRAM_INTERLEAVED`와 `output_mem_config`) |
| 3 | 1129-1131 | `all_dram` = a, b, 출력이 모두 DRAM | true | true | true | true | 같음 |
| 4 | 1133 | `all_dram_interleaved = all_dram && all_interleaved` | true | true | true | true | 계산 |
| 5 | 1135-1137, 28-43 | `height = a padded[-2]`, `width = b padded[-1]`; `is_narrow_shape`: 정수 비율 > 8이면 true, 아니면 `all_dram`일 때 `height ≤ 32 or width ≤ 32` | 704, 1024: `1024 / 704 = 1` → false | 2784, 1024: `2784 / 1024 = 2` → false | 1 → false | 1 → false | 계산 |
| 6 | 1138-1143 | `is_wide`, `is_tall`은 `all_interleaved && is_narrow`일 때만 정함 | 둘 다 false | false | false | false | 계산 |
| 7 | 1146-1155, 45-71 | `per_core_M = per_core_N = get_per_core_factor(...)`: `f = 16, 8, 4, 2` 순으로 L1 추정 크기 < `max_l1_space`인 첫 `f` | `f = 16`: 1,867,776 B, `f = 8`: 540,672 B(2.3.3절) → 8(가정 아래) | 같음 | 같음 | 같음 | 가정 아래의 계산: `540,672 B < max_l1_space ≤ 1,867,776 B`라는 가정(추론 2) |
| 8 | 1158-1159 | `num_blocks_y = (Mt-1)/8 + 1`, `num_blocks_x = (Nt-1)/8 + 1` | 3, 4 | 11, 4 | 3, 4 | 3, 4 | 가정 아래의 계산(7번의 가정, 추론 2) |
| 9 | 1164-1166 | `(출력 샤딩 or num_blocks_y > 1 or num_blocks_x > 1) and Kt % in0_block_w != 0`이면 `in0_block_w = 1` | `128 % 2 = 0` → 안 바뀜 | 같음 | 같음 | 같음 | 계산 |
| 10 | 1181 | `all_dram_interleaved or (num_blocks_x × num_blocks_y ≤ 110 and Kt % in0_block_w == 0)` | true(앞 항) | true | true | true | 계산 |
| 11 | 1182, 1168-1179 | `core_range = get_core_range(num_blocks_y, num_blocks_x, 10, 11)`: 둘 다 1이 아니고 행 ≤ 10, 열 ≤ 11이면 `(x, y) = (num_blocks_x, num_blocks_y)`, 아니면 `(0, 0)` | `(4, 3)` | `(0, 0)`(행 11 > 10) | `(4, 3)` | `(4, 3)` | 가정 아래의 계산(7번의 가정, 추론 2) |
| 12 | 1185-1211 | 출력이 BLOCK_SHARDED일 때의 1D 격자 검사 | 출력 샤딩 아님 → 두 플래그 false | 같음 | 같음 | 같음 | 계산 |
| 13 | 1215-1216 | `a_batch_broadcast = all_interleaved and batch(a) == 1 and batch(b) > 1` | `batch(b) = 1` → false | false | false | false | 계산 |
| 14 | 1218-1221 | `use_mcast_1d_in0_config = (is_wide and not a_batch_broadcast) or (core_range.y == 0 and 출력 샤딩 and ...)` | false | false | false | false | 계산 |
| 15 | 1222-1225 | `use_mcast_1d_in1_config = is_tall or a_batch_broadcast or (core_range.y == 0 and 출력 샤딩 and ...)` | false | false | false | false | 계산 |
| 16 | 1226-1229 | `use_mcast_2d_config = all_dram_interleaved or (...)` | true | true | true | true | 계산 |
| 17 | 1235-1236 | `single_row/col_blocks_prefer_1d = core_range.y/x == 1 and not all_dram_interleaved` | false | false | false | false | 계산 |
| 18 | 1237 | 1D mcast_in0 분기 조건 | false → 안 탐 | false | false | false | 계산 |
| 19 | 1263 | 1D mcast_in1 분기 조건 | false → 안 탐 | false | false | false | 계산 |
| 20 | 1289 | `(core_range.y > 0 and num_blocks_x ≤ 11 and num_blocks_y ≤ 10) or use_mcast_2d_config` | true(두 항 모두) | true(뒤 항만; `core_range.y = 0`) | true(두 항) | true(두 항) | 계산 → **1289-1340 분기를 탐**. 결과 true는 뒤 항만으로 정해집니다. 앞 항의 값은 7번의 가정 아래의 계산입니다 |
| 21 | 1290-1292 | `transpose_mcast = a가 BLOCK_SHARDED && COL_MAJOR` | false | false | false | false | 계산 |
| 22 | 1293-1299 | 임시값 `out_block_h/w = per_core_M/N = 8`, `out_subblock = (4, 2)`, `2 != 8`이라 `out_subblock_h = 1` | 1300-1326에서 모두 덮어씀 | 같음 | 같음 | 같음 | 가정 아래의 계산(값 8은 7번의 가정, 추론 2) |
| 23 | 1300 | `all_dram_interleaved`이면 1301-1325 실행 | true | true | true | true | 계산 |

7, 8, 11번의 값(그리고 20번 앞 항의 값과 22번의 임시값)은 실행 시 값 `max_l1_space`에 달립니다(검증 A차 F1). `get_per_core_factor`(45-71)는 `f = 16, 8, 4, 2` 순으로 L1 추정 크기 < `max_l1_space`인 첫 `f`를 돌려주므로(66-67), 8이 나오는 것은 `f = 16`의 1,867,776 B가 `max_l1_space` 이상이고 `f = 8`의 540,672 B가 `max_l1_space`보다 작을 때, 곧 `540,672 B < max_l1_space ≤ 1,867,776 B`일 때뿐입니다(계산, 추정 크기는 2.3.3절). 그래서 표의 7, 8, 11번은 이 가정 아래의 계산이고, `max_l1_space`의 실제 값은 확인하지 않았습니다(추론 2). 가정 밖의 예: `172,032 B < max_l1_space ≤ 540,672 B`이면(`f = 4`의 추정 크기는 2.3.3절의 식으로 32,768 + 32,768 + 32,768 + 65,536 + 8,192 = 172,032 B) `f = 4`이고, `num_blocks_y, num_blocks_x`는 (a)(c)(d) 6, 8, (b) 22, 8, `core_range`는 (a)(c)(d) `(8, 6)`, (b) `(0, 0)`입니다(계산).

이 중간값들은 모두 `all_dram_interleaved = true`나 `출력 샤딩 = false`로 결과가 정해지는 조건에만 들어가고, 22번 임시값은 1300-1326에서 덮어써지므로, 이 네 모양에서는 `get_per_core_factor`의 값이 최종 config에 영향을 주지 않습니다(계산). 임시 스크립트(저장소에 넣지 않음)에서 `max_l1_space = 500,000` B로 두어 `f = 4`가 나오게 해도 최종 config는 같았습니다. 검증 A차가 따로 만든 스크립트도 300,000~1,400,000 B의 다섯 값에서 최종 config가 같았다고 적었습니다(`OPT-0_verify.md` "모양별 산수와 88 / 110", 검증 A차 N2).

#### 2.3.3 결과 config의 필드별 계산과 덤프 대조

| 필드 | 줄 | 식 | (a) frame | (b) global | (c) S = 1 | (d) backbone | 덤프 값 | 덤프와 일치 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `compute_with_storage_grid_size` | 1328(956) | `{num_cores_x, num_cores_y}` = 장치 격자 | 11 × 10 | 11 × 10 | 11 × 10 | 11 × 10 | `11-10`(네 행) | 일치 |
| `in0_block_w` | 1301 → 1319 | `Kt % num_cores_x == 0 ? Kt / num_cores_x : 1` = `128 % 11 = 7` → 1, 그 뒤 `get_multi_dim_per_core_factor` 결과 `[2]` | 1 | 1 | 1 | 1 | 1 / 1 / 1 / 1 | 일치 |
| `per_core_M` | 1303 | `div_up(Mt, num_cores_y)` | `div_up(22, 10) = 3` | `div_up(87, 10) = 9` | 3 | 3 | 3 / 9 / 3 / 3 | 일치 |
| `per_core_N` | 1304 | `div_up(Nt, num_cores_x)` | `div_up(32, 11) = 3` | 3 | 3 | 3 | 3 / 3 / 3 / 3 | 일치 |
| `out_block_h` | 1306-1317, 84-97 | `get_multi_dim_per_core_factor(per_core_M, per_core_N, in0_block_w=1, interm 4096 B, adjust_in0_block_w=true)[0]`; 첫 검사(95-96)에서 L1 추정 < `max_l1_space`이면 입력값 그대로 | 추정 86,016 B → 3 | 추정 221,184 B → 9 | 3 | 3 | 3 / 9 / 3 / 3 | 일치 |
| `out_block_w` | 1318 | 같은 함수의 `[1]` | 3 | 3 | 3 | 3 | 3 / 3 / 3 / 3 | 일치 |
| `out_subblock_h`, `out_subblock_w` | 1321-1325, 974-1010, 16-25 | `get_matmul_subblock_params(out_block_h, out_block_w, false, false, fp32_dest_acc_en=true)`: `SUBBLOCK_HW_CHOICES`를 순서대로 보며(첫 값이 h, 986-987) `h × w > 4`는 건너뛰고(988-993) `out_block_h % h == 0`이고 `out_block_w % w == 0`인 첫 쌍(1004-1006) | `(3, 1)` | `(3, 1)` | `(3, 1)` | `(3, 1)` | 3, 1(네 행) | 일치 |
| `transpose_mcast` | 1290-1292, 1336 | 2.3.2절 21번 | false | false | false | false | 0 | 일치 |
| `fused_activation` | 1337 | `std::nullopt` | 없음 | 없음 | 없음 | 없음 | `std::nullopt` | 일치 |
| `fuse_batch` | 1338 | `false`로 명시(구조체 기본값은 true, `matmul_program_config_types.hpp` 36) | false | false | false | false | 0 | 일치 |
| `allowed_worker_cores` | `matmul_program_config_types.hpp` 117-118(2.2절 14) | `(0,0)-(grid.x-1, grid.y-1)` | `(0,0)-(10,9)` | 같음 | 같음 | 같음 | `{[0-0 - 10-9]}` | 일치 |
| (참고) `bcast_batch` | `matmul_device_operation.cpp` 2757-2758, 2095-2107 | `batch(b padded) == 1` | true | true | true | true | true | 일치 |

부분블록 표를 따라간 과정(계산): `(out_block_h, out_block_w) = (3, 3)`이면 `(4,2)`부터 `(1,5)`까지 열두 쌍은 `h × w > 4`라 건너뛰고, `(2,2)`는 `3 % 2 ≠ 0`, `(4,1)`은 `3 % 4 ≠ 0`, `(1,4)`는 `3 % 4 ≠ 0`, `(3,1)`에서 `3 % 3 = 0`, `3 % 1 = 0`이라 `(3, 1)`입니다. `(9, 3)`이면 `(2,2)`는 `9 % 2 ≠ 0`, `(4,1)`은 `9 % 4 ≠ 0`, `(1,4)`는 `3 % 4 ≠ 0`, `(3,1)`에서 성립해 `(3, 1)`입니다.

L1 추정 크기(`get_estimated_size_of_cbs`, `matmul_utilities.cpp` 18-64). `a`가 샤딩이 아니라 `in2 = 0`(43-48), 전치가 없어 `in0_transpose = 0`(58-62)입니다. `MCAST_INPUT_BUFFERING_DEPTH = 2`(`matmul_utilities.hpp` 23). 출력 CB는 출력 dtype이 아니라 `in0`의 타일 크기(bf16 2048 B)로 추정합니다(38-40, 53).

```
size = M·k·2·2048 (in0) + N·k·2·2048 (in1) + M·N·2048 (out) + M·N·4096 (interm) + N·2048 (bias)
get_per_core_factor, M = N = 16, k = 2: 131,072 + 131,072 + 524,288 + 1,048,576 + 32,768 = 1,867,776
get_per_core_factor, M = N = 8,  k = 2:  65,536 +  65,536 + 131,072 +   262,144 + 16,384 =   540,672
get_multi_dim, (3, 3, 1):                12,288 +  12,288 +  18,432 +    36,864 +  6,144 =    86,016
get_multi_dim, (9, 3, 1):                36,864 +  12,288 +  55,296 +   110,592 +  6,144 =   221,184
```

이 경로에서 각 요소가 들어가는 곳(사실):

- bias: `bias_single_tile_size = 2048`이 L1 추정의 bias 항(`matmul_utilities.cpp` 56)에만 들어갑니다. bias를 matmul에 넣을지는 `matmul.cpp` 139-215에서 정해지고(2.2절 8), config 선택과는 따로입니다.
- 출력 dtype FLOAT32: `get_program_config` 1034에서 `output_dtype`으로 넘어가지만, `estimate_interm_tile_size`는 `fp32_dest_acc_en`이 true이면 출력 dtype을 보지 않고 4096 B를 돌려주고(69-70), 출력 CB 추정은 `in0` 타일 크기로 합니다(38-40). 그래서 이 호출에서 출력 dtype은 config 계산의 숫자에 들어가지 않습니다(계산).
- `bcast_batch`: config 선택 함수에는 들어가지 않습니다. factory에 `operation_attributes.bcast_batch`로 넘어가 컴파일 인자 `bcast_B`가 됩니다(factory `.cpp` 3405-3407, 491).
- 배치 차원: `create_simple_matmul_program_config`의 `Mt`는 `padded[-2]`만 씁니다(1114, `fuse_batch=false`). 배치는 1216(`a_batch_broadcast`)과 1202(BLOCK_SHARDED 검사)에서만 쓰이고, 두 곳 모두 결과를 바꾸지 않습니다. 그래서 배치 4인 (a)·(d)와 배치 1인 (c)의 config는 같습니다(계산). 덤프와 일치: t4 16, t4 38, t1 38의 `program_config` 문자열이 같습니다.
- L1 한도: 1146-1155(`get_per_core_factor`)와 1306-1316(`get_multi_dim_per_core_factor`)에서 `get_max_l1_space`(`matmul_utilities.cpp` 79-85)와 비교합니다. 앞의 것은 결과에 영향이 없고(2.3.2절 끝), 뒤의 것은 첫 검사(95-96)를 통과해야 덤프 값이 나옵니다(추론 2).
- 격자: 956에서 읽은 장치 격자가 1301(`in0_block_w`), 1303-1304(`per_core_M/N`), 1328에 들어갑니다.
- 부분블록 표: `SUBBLOCK_HW_CHOICES`(16-25)를 `get_matmul_subblock_params`(974-1010)가 씁니다. 같은 표를 `get_subblock_sizes`(188-201)도 쓰지만 이 함수는 순서쌍의 첫 값을 w로 읽고(192-193) 이 경로에서는 불리지 않습니다.

#### 2.3.4 program factory와 코어 수 88 / 110

`MatmulMultiCoreReuseMcast2DProgramFactory::create_descriptor`(factory `.cpp` 3392-3529)와 `create_program_mcast_in0_in1_descriptor`(39-)에서:

| 줄 | 식 | (a) frame | (b) global | (c) S = 1 | (d) backbone | 구분 |
| --- | --- | --- | --- | --- | --- | --- |
| 3467 | `B = fuse_batch ? 1 : get_batch_size(a padded)` | 4 | 1 | 1 | 4 | 계산 |
| 3468-3471 | `Mt = get_M_dim(a padded, tile, fuse_batch=false)`, `Mt_per_batch`, `Kt`, `Nt` | 22, 22, 128, 32 | 87, 87, 128, 32 | 22, 22, 128, 32 | 22, 22, 128, 32 | 계산 |
| 3475-3483 | 시작 코어 = `allowed_worker_cores`의 bounding box 시작, `sub_device_id`가 있으면 그 시작 | `(0, 0)`(덤프 `sub_device_id: std::nullopt`) | 같음 | 같음 | 같음 | 계산 |
| 98 | `num_blocks = K / in0_block_w`(K 방향 블록 수) | 128 | 128 | 128 | 128 | 계산 |
| 194 | `num_blocks_y = (M - 1) / per_core_M + 1` | `21 / 3 + 1 = 8` | `86 / 9 + 1 = 10` | 8 | 8 | 계산 |
| 195 | `num_blocks_x = (N - 1) / per_core_N + 1` | `31 / 3 + 1 = 11` | 11 | 11 | 11 | 계산 |
| 196-200 | `num_cores_with_work_c = num_blocks_x`, `_r = num_blocks_y`, `transpose_mcast`이면 맞바꿈 | 11, 8 | 11, 10 | 11, 8 | 11, 8 | 계산 |
| 219-264 | `in0`이 BLOCK_SHARDED일 때만 `num_cores_c/r`를 넓힘 | 인터리브라 안 탐 | 같음 | 같음 | 같음 | 계산 |
| 267-270 | `all_cores = (0,0)-(c-1, r-1)` | `(0,0)-(10,7)`, 11 × 8 = **88** | `(0,0)-(10,9)`, 11 × 10 = **110** | **88** | **88** | 계산 |
| 275-341 | 커널을 놓는 범위: 왼쪽 열(275-277), 위 행(280-282), 모서리 뺀 왼쪽 열(285-290), 모서리 뺀 위 행(293-298), `split_half = c > 2 && r > 1 && !in0_is_sharded`(310), `half_core = c / 2 = 5`(311), 수신 코어 x 1-5(313-318)와 x 6-10(335-341), y 1..r-1 | 합집합 = 직사각형 전체 88 | 110 | 88 | 88 | 계산 |
| 448-449 | `in0_mcast_num_dests = num_blocks_x - 1`(인터리브 in0 sender 컴파일 인자) | 10 | 10 | 10 | 10 | 계산 |
| 486-487 | `in1_mcast_num_dests = num_blocks_y - 1` | 7 | 9 | 7 | 7 | 계산 |
| 451-453, 489-491 | 컴파일 인자 `MtKt = M × K`, `batch = B`, `KtNt = K × N`, `bcast_B` | 2816, 4, 4096, 1 | 11136, 1, 4096, 1 | 2816, 1, 4096, 1 | 2816, 4, 4096, 1 | 계산 |
| 1141-1146 | `last_per_core_M = M % per_core_M`(0이면 `per_core_M`), `last_per_core_N` 같은 식 | 1, 2 | 6, 2 | 1, 2 | 1, 2 | 계산 |
| (194-195에서) | 코어가 덮는 타일 수: 행 `num_blocks_y × per_core_M`, 열 `num_blocks_x × per_core_N` | 24(실제 22), 33(실제 32) | 90(실제 87), 33(실제 32) | 24, 33 | 24, 33 | 계산 |

덤프의 코어 수: t4 38 `core_count_min = core_count_max = 88`, t4 53 `110`, t1 38 `88`, t4 16 `88`. 위 `all_cores`의 코어 수와 같습니다. 덤프와 일치(`port/profile/t4/report_S4/programs.csv`, `port/profile/t1/report_S1/programs.csv`). 프로파일러의 `CORE COUNT`가 이 직사각형의 코어 수를 세는 값이라는 것은 프로파일러 코드를 읽지 않았으므로 추론입니다(추론 5). 정리하면 88과 110의 차이는 코드상 194줄의 `num_blocks_y`(8 대 10)에서 나오고, 그 값은 `per_core_M`(1303, `div_up(Mt, 10)`)과 `Mt`(22 대 87)로 정해집니다(계산). frame의 배치 4는 `per_core_M`과 코어 수에는 들어가지 않습니다. 읽은 범위의 factory 코드에서 `B`가 쓰이는 곳은 CB 이중 버퍼 조건(154, 160: `B * num_blocks > 1`, 네 모양 모두 `num_blocks = 128`이라 true)과 컴파일 인자(452-453, 490)입니다. 커널이 `B`를 어떻게 도는지는 읽지 않았습니다(2.5절). 이 단락과 2.5절 8번은 코드에서 읽은 값과 읽지 않은 곳을 적은 것이고, 두 프로그램의 시간 차이를 설명하지 않습니다(검증 A차 N6).

### 2.4 타지 않은 분기

호출 경로의 분기(`matmul.cpp`, `matmul_device_operation.cpp`):

- `matmul.cpp` 223-228: 입력 랭크가 0이면 예외.
- `matmul.cpp` 230-236: 입력이 샤딩이면 활성화 함수 인자 금지 검사.
- `matmul.cpp` 239-248: 입력 부피가 0이면 `handle_zero_volume_matmul`(0으로 채운 출력 + bias).
- `matmul.cpp` 326-333: `post_process_bias`가 true이면 matmul 뒤 `ttnn::add`로 bias를 따로 더함.
- `matmul_device_operation.cpp` 2836: `program_config`가 이미 있으면 자동 선택을 건너뜀.
- `matmul_device_operation.cpp` 2134-2157: 다른 config 종류별 factory(`MatmulMultiCoreProgramFactory`, `MatmulMultiCoreReuseOptimizedProgramFactory`, 1D mcast 두 가지, DRAM 샤딩 두 가지).

`get_program_config`와 `generate_matmul_program_config`:

- 1020-1022: 사용자가 `program_config`를 주면 그대로 반환.
- 926-940: `a`가 샤딩이면 `get_matmul_program_config`(631-911, `fuse_batch = !user_run_batched`).
- 942-954: `core_grid`(→ `user_core_coord`)를 주면 `create_matmul_program_config`(427-627).

`create_simple_matmul_program_config`(1096-1343) 안:

- 1140-1143: `all_interleaved && is_narrow`일 때만 `is_wide`/`is_tall`을 정함(정수 높이·너비 비율 > 8, 또는 `all_dram`이면서 한 변이 32 이하).
- 1164-1166: (출력 샤딩 또는 블록 수 > 1)이고 `Kt`가 홀수이면 `in0_block_w = 1`.
- 1187-1211: 출력이 BLOCK_SHARDED이고 샤드 격자가 1행 또는 1열이면 1D 플래그를 켜고, 이때 `b`도 배치면 `TT_FATAL`.
- 1237-1262: `(single_row_blocks_prefer_1d and not a_batch_broadcast) or use_mcast_1d_in0_config`이면 `get_mcast_1d_config(..., mcast_in0=true)`(320-425) → `MatmulMultiCoreReuseMultiCast1DProgramConfig`.
- 1263-1288: `single_col_blocks_prefer_1d or use_mcast_1d_in1_config`이면 `get_mcast_1d_config(..., mcast_in0=false)`.
- 1289-1299, 1327-1339에서 1300이 false인 경우: `all_dram_interleaved`가 아니면 `per_core_M/N`과 `out_block_h/w`는 `get_per_core_factor` 값, 부분블록은 `(4, 2)` 또는 `out_subblock_w != per_core_N`이면 `(1, 2)`로 2D config를 만듦.
- 1301-1304의 `transpose_mcast = true` 쪽 식: `in0_block_w = Kt % num_cores_x == 0 ? Kt / num_cores_y : 1`(조건은 `num_cores_x`, 나누는 수는 `num_cores_y`), `per_core_M = div_up(Mt, num_cores_x)`, `per_core_N = div_up(Nt, num_cores_y)`.
- `get_multi_dim_per_core_factor` 99-185: 첫 검사(95)에서 L1에 들어가지 않으면 `per_core_M`, `per_core_N`의 약수 쌍을 크기 큰 순으로 보며 들어가는 것을 고름. `adjust_in0_block_w = true`(156-169)이면 같은 출력 블록에서 `in0_block_w`를 먼저 줄임.
- 1342: 1181의 조건이 false이면 `MatmulMultiCoreProgramConfig{}`.

같은 파일에서 이 경로가 부르지 않는 함수(한 줄씩):

- `create_matmul_1d_systolic_array_program_config`(230-318): `create_matmul_program_config`의 546·569줄에서 불림. `fuse_batch = true`인 1D config.
- `get_mcast_1d_config`(320-425): 위 1237·1263 분기에서 불림.
- `create_matmul_program_config`(427-627): `core_grid`가 있을 때. `b`가 배치이면 `MatmulMultiCoreReuseProgramConfig`(477-539, L1에 안 들어가면 495-504에서 `create_simple_matmul_program_config`로), 좁은 모양 또는 한 변이 32 이하이고 `a`가 BLOCK_SHARDED가 아니면 1D systolic(544-559), `a`가 BLOCK이 아닌 샤딩이면 1D systolic(567-581), 그 밖에는 `MatmulMultiCoreReuseMultiCastProgramConfig`(560-566 또는 582-587에서 블록 값, 590-626에서 config; 인터리브 `a`는 `k_tiles_per_core`를 4에서 시작해 `Kt`의 약수로 줄임).
- `get_matmul_program_config`(631-911): `a`가 샤딩일 때. 인자 `matmul`(= `!user_run_batched`)이 true이면 WIDTH/HEIGHT 샤딩 → 1D(663-748), BLOCK 샤딩이고 격자가 1행·1열이 아니면 → 2D(749-826). false이면 `MatmulMultiCoreReuseProgramConfig`(827-899). 어느 것에도 해당하지 않으면 `create_matmul_program_config`(900-910).
- `get_subblock_sizes`(188-201), `can_cbs_fit_in_l1`(203-226): 위 함수들에서만 쓰임.

### 2.5 추론과 확인하지 못한 것

1. **장치 격자 11 × 10**(추론): 코드는 `device->compute_with_storage_grid_size()`(956)를 읽을 뿐이고 값은 실행 시 정해집니다. 근거: 덤프 `compute_with_storage_grid_size=11-10`(네 행), `port/LOG.md` 388줄 "디바이스: Blackhole, 연산 그리드 11×10". 다른 격자이면 1301, 1303-1304, 1328의 값과 코어 수가 달라집니다(식은 2.3절).
2. **`max_l1_space`**(추론): `get_max_l1_space`(`matmul_utilities.cpp` 79-85)는 `lowest_occupied_compute_l1_address()`가 있으면 그 값, 없으면 `l1_size_per_core()`에서 `get_base_allocator_addr(L1)`을 뺀 값이고, 실행 시 장치 상태에 따라 정해집니다. 덤프 값이 나오려면 `get_multi_dim_per_core_factor`의 첫 검사(95)가 통과해야 하므로 global은 221,184 B보다, frame·backbone·S = 1은 86,016 B보다 커야 합니다. Blackhole의 `MEM_L1_SIZE`는 1,572,864 B(`dev_mem_map.h` 33)이지만, `l1_size_per_core()`가 이 값을 돌려주는지와 base 주소, 그때 L1에 잡혀 있던 버퍼는 읽지 않았습니다. 2.3.2절 7, 8, 11번의 중간값(`per_core_factor` 8, `num_blocks` 3·4 / 11·4, `core_range` (4, 3) / (0, 0))이 나오려면 `max_l1_space`가 540,672 B보다 크고 1,867,776 B 이하여야 합니다(계산, `get_per_core_factor` 45-71). 위쪽 조건: 82줄의 두 갈래(`lowest_occupied_compute_l1_address()`, `l1_size_per_core()`)가 모두 L1 크기 이하의 값이고 `l1_size_per_core()`가 `MEM_L1_SIZE` 1,572,864 B라면, 83줄에서 base 주소를 뺀 `max_l1_space`는 1,572,864 B 이하라 성립합니다(추론). 아래쪽 조건(540,672 B 초과)은 코드로도 덤프로도 확인하지 못했습니다. 덤프로 확인되는 것은 최종 config뿐이고, `get_per_core_factor`의 값은 최종 config에 영향이 없습니다(2.3.2절 끝).
3. **입력과 weight의 메모리 배치**(추론): 포트 코드는 `from_torch`(313-318)와 `ttnn.gelu`(724)에 `memory_config`를 넘기지 않고, 이 기본값이 DRAM 인터리브라는 것은 tt-metal 코드에서 읽지 않았습니다. 덤프의 세 입력과 출력이 `DEV_1_DRAM_INTERLEAVED`이므로 2.3.2절 2-4번은 덤프 값을 쓴 것입니다. fc1 출력(gelu 입력)은 `linear`의 기본 출력 메모리 `DRAM_MEMORY_CONFIG`(`matmul.cpp` 439)입니다(사실).
4. **랭크**(추론): 포트 코드에서 `h2`는 3차원, weight는 2차원, bias는 3차원입니다(2.2절 3-4). 덤프는 `1x4x689x4096`, `1x1x4096x1024`, `1x1x1x1024`처럼 4차원으로 적는데, 이것이 프로파일러의 표기 방식이라는 것은 추론입니다. 읽은 식은 랭크에 따라 달라지지 않습니다: `get_batch_size`는 앞쪽 차원의 곱이고(`shape.hpp` 12-18), `get_M_dim`·`get_K_dim`·`get_N_dim`은 `[-2]`, `[-1]`만 씁니다.
5. **`CORE COUNT`의 뜻**(추론): factory의 `all_cores`(267-270)와 커널 범위(275-341)가 88 / 110 코어의 직사각형이라는 것은 코드에서 계산했지만, 프로파일러의 `CORE COUNT`가 바로 이 코어 수를 센 값이라는 것은 프로파일러 코드를 읽지 않았으므로 추론입니다. 값은 덤프와 일치합니다.
6. **프로그램을 만드는 함수**(추론): factory 구조체가 `create_descriptor`만 선언하고(factory `.hpp` 41-45) 어댑터가 `create_descriptor`를 부르는 것(`mesh_device_operation_adapter.hpp` 522-531)은 읽었지만, `launch`(2853)에서 이 어댑터까지의 연결은 따라가지 않았습니다. 같은 파일의 옛 경로 `create_program_mcast_in0_in1`(1571-)도 같은 식으로 `num_blocks_y/x`를 셉니다(1733-1734).
7. **두 번의 `get_program_config`**(추론): `bound_matmul` 260줄과 `ttnn::prim::matmul` 2843줄이 같은 텐서와 같은 인자(전치 플래그가 바뀌지 않음)로 부르므로 같은 config가 나온다고 봅니다. 앞의 결과는 수동 전치 판단(270-275)에만 쓰이고, attribute에 저장되는 것은 뒤의 것입니다(사실).
8. **확인하지 못한 것**:
   - 커널(reader, writer, compute)이 `B`(배치), `bcast_B`, `MtKt`, `last_per_core_M`을 어떻게 쓰는지는 읽지 않았습니다. 그래서 frame의 배치 4가 코어마다 어떤 순서로 처리되는지, 덮는 범위의 남는 타일(행 24 대 22, 90 대 87, 열 33 대 32)이 계산되는지 건너뛰는지는 코드로 확인하지 않았습니다.
   - `init_device_compute_kernel_config`(2794-2800)가 사용자 설정을 그대로 두는지는 읽지 않았고, 덤프의 `compute_kernel_config`가 사용자 설정과 같다는 것만 확인했습니다.
   - factory의 CB 크기(141-189), `packer_l1_acc_en`(104), 검증 함수(`validate_on_program_cache_miss` 2166-)의 세부는 이 절의 범위 밖이라 따라가지 않았습니다.

## 3. 단독 측정 도구와 주입 통로

2026-12-11, 구현 에이전트. 이 절은 지시 3번을 적습니다: 포트 클래스의 주입 통로(3.1), 그 추가 전후의 보드 출력 비교(3.2), 단독 측정 도구 `port/device/op_bench.py`(3.3), 그 측정(3.4), 예측 대 측정(3.5). 이 절을 쓰면서 보드를 쓰지 않았고, 실제 `ttnn`을 불러오지 않았고, pytest를 돌리지 않았습니다. 3.2의 보드 실행 셋과 3.4의 여섯은 조율 세션이 `port/device/board_run.sh`로 돌린 것이고, 이 절은 그 실행이 남긴 파일을 읽었습니다. 이 절도 설정값을 제안하지 않고, 두 프로그램의 시간 차이를 해석하지 않습니다.

지시 3번(`port/LOG.md` 2026-12-11 14:22 항목의 사용자 지시, 글자 그대로):

> 3. 단독 측정 도구 port/device/op_bench.py
>    - fc2 한 op만 장치에서 돌린다. 입력 모양, dtype, compute_kernel_config는 포트와 같게 한다.
>    - 인자: --shape (1x4x689 | 1x1x2756 | 1x1x689), --config (JSON 파일, 없으면 자동 선택), --repeat.
>    - 출력(JSON): 호출당 시간(앞뒤로 synchronize_device, repeat회의 최솟값·중앙값), 실제로 쓰인 program_config, torch fp32 대비 float64 PCC와 최대 절대 오차.
>    - 포트 클래스에 호출 지점별 program_config 주입 통로를 추가한다. 기본값은 None이고, None이면 지금과 비트 단위로 같아야 한다. S=1, 4 출력 4종이 추가 전과 같은지 확인한다.
>    - 자동 선택으로 두 모양을 재어 P-5의 0.516, 0.310 ms와 비교한다.

### 3.1 포트 클래스의 주입 통로

출처는 커밋 `3b3f799`(2026-12-11 15:10:02 +0900)입니다. `git show 3b3f799 --stat`은 14 files changed, 10228 insertions(+), 13 deletions(-)이고, 코드는 두 파일입니다: `models/demos/vggt_omega/tt/ttnn_vggt_omega.py` +71 −12, `models/tests/test_omega_graph_dryrun.py` +170 −1(`git show --numstat`). `port/LOG.md` 15:10 항목의 "+83 −13"은 19:16 항목 "앞 항목 정정: 오늘 OPT-0 항목의 두 곳"의 정정 2가 이 값으로 고쳤습니다. 나머지는 `port/LOG.md` +33과 기준 실행 `opt0_before1`, `opt0_before2`의 파일입니다. 아래 줄 번호는 이 커밋의 `ttnn_vggt_omega.py`(sha256 앞 16자 `9bce0dc04ae6745e`)와 테스트 파일의 것이고, 두 파일은 `83e77b3`에서도 같습니다(2.1절). 따로 적지 않은 줄 번호는 `ttnn_vggt_omega.py`의 것입니다.

통로가 하는 일(사실):

- 인자: `TtVggtOmega(model, device, cfg=None, *, parts=PARTS, order=None, ttnn_module=None, stage1=None, program_configs=None)`입니다(213-216). `program_configs`는 키워드 전용이고 기본값은 None입니다. 클래스 docstring(199-211)이 통로를 설명합니다.
- 키: `(stage, op, S)`입니다. stage는 `PROGRAM_CONFIG_STAGES = ("backbone", "frame", "global", "camera")`(145), op는 `PROGRAM_CONFIG_OPS = ("fc2",)`(146), S는 `consts.S_VALUES`(1, 2, 3, 4; `omega_constants.py` 27)입니다. 값은 `ttnn.linear`의 `program_config` 키워드로 그대로 넘어갑니다(614-615).
- 한 stage의 모든 블록이 같은 항목을 쓰고, 한 S의 항목은 다른 S에서 쓰이지 않습니다(docstring 202-204). `_block`은 `site = (stage, S)`로 `self.program_configs.get((site[0], "fc2", site[1]))`를 읽습니다(701).
- 항목이 없을 때: `fc2_pc`가 None이고(701), `_linear(..., program_config=None)`(726)은 `kw`에 `program_config`를 넣지 않으므로(614-615) `ttnn.linear(h, w, bias=..., compute_kernel_config=..., dtype=...)`(609-613, 616)로 부릅니다. `program_config` 키워드가 없는 호출이고, 통로를 더하기 전과 같은 인자입니다(docstring 204-205).
- 생성 시 거절(`ValueError`, `_check_program_configs` 149-170, 생성자 230에서 한 번 부름):
  - 키가 세 값의 튜플이 아님(156-157).
  - stage가 넷 밖(159-160). `"register"`와 `"inter"`도 거절됩니다(테스트 478).
  - op가 `fc2`가 아님(161-162).
  - S가 `int`가 아니거나 1~4 밖(163-164). `type(S) is not int`로 보므로 `True`, `4.0`, `"4"`도 거절됩니다(테스트 479-480).
  - 값이 None(165-166). ttnn의 자동 선택을 두려면 키를 빼야 합니다.
  - 항목이 하나라도 있고 `VGGT_FUSED_MATMUL=minimal`(`cfg.matmul == "minimal"`, 167-169). `minimal_matmul`은 자기 `MinimalMatmulConfig`를 쓰기 때문입니다(메시지 168-169). `_linear`의 `minimal` 갈래도 `program_config`가 None이 아니면 거절합니다(601-603).
  - `program_configs={}`는 None과 같습니다(154 `dict(program_configs or {})`).
  - config가 그 모양에 맞는지는 포트가 보지 않고, ttnn이 첫 호출에서 봅니다(docstring 211).
- 읽기 전용: 생성 때 만든 dict 사본(154)을 `MappingProxyType`으로 감싸 `self.program_configs`에 둡니다(230). 생성 뒤 항목을 바꾸는 API는 없습니다(docstring 206-208).
- 트레이스: eager 실행과 S의 모든 트레이스가 S의 항목을 씁니다. 트레이스는 캡처할 때의 config를 굽습니다. 다른 config를 쓰려면 `release()`(1369-) 뒤 새 인스턴스를 만들어야 합니다(docstring 207-208).
- `_block`에 넷 밖의 stage를 `site`로 주면 "항목 없음"이 아니라 `AssertionError`입니다(700).

호출 지점과 한 S에서 덮는 fc2 호출 수:

| stage | 호출 지점 | 한 S에서의 fc2 호출 수 | 근거 |
| --- | --- | --- | --- |
| `backbone` | `_backbone` 740-742, `site=("backbone", S)`, `S = x.shape[0]`(740) | 24 | `self.dino_blocks`(489)의 블록마다 한 번. 테스트 435가 24로 고정 |
| `frame` | `_aggregator` 777-778, `site=("frame", S)` | 24 | `consts.DEPTH = 24`(`omega_constants.py` 24). 테스트 435 |
| `global` | `_aggregator` 779-784, `i`가 `REGISTER_BLOCKS`에 없을 때만 `site=("global", S)` | 19 | `REGISTER_BLOCKS = (2, 6, 9, 14, 20)`(`omega_constants.py` 25)이므로 24 − 5 = 19(계산). 테스트 435 |
| `camera` | `_camera_head` 816-817, `site=("camera", S)` | 4 | `self.cam_blocks`(504, `ch.trunk`), docstring 806 "4 trunk blocks". 테스트 435 |

- 한 S의 순전파에서 `_block`의 fc2는 76번 불리고(24 + 24 + 19 + 5 + 4, register 5 포함), 통로가 덮는 것은 71번입니다(계산).
- camera 블록의 폭은 `CAM_DIM` 2048입니다(`omega_constants.py` 23). 그래서 camera의 fc2는 1절의 역할 규칙(가중치 1x1x4096x1024)에 걸리지 않고 1절의 표에 없습니다(추론: camera fc2 행의 모양을 덤프에서 확인하지 않았습니다).

통로가 덮지 않는 것(docstring 209-211과 코드):

- register 단계: `_aggregator`는 `REGISTER_BLOCKS`의 `i`에서 `_register_stage`를 부르고(779-780), 이것은 `self.stage1.register_stage(...)`로 사용자 코드에 넘깁니다(763-767). 그 `_block` 호출은 사용자의 `port/stage1/user_impl.py` 61줄 `port._block(g, p, rope=None, free_input=True)`이고 `site`가 없으므로 항목을 찾지 않습니다(701). 한 S에서 5번입니다(테스트 436이 5로 고정).
- `run_stage("block")`: `_block(...)` 호출(1464-1465)에 `site`가 없습니다.
- 같은 블록의 qkv(651), proj(709), fc1(722)의 `_linear` 호출은 `program_config`를 넘기지 않습니다.
- 그 밖의 행렬곱: attention의 `ttnn.matmul`(679, 686), camera 가지의 `ttnn.linear`(828, 832), dense 헤드의 `ttnn.linear`(966, 1023, 1030).

포트에 들어 있는 설정값: 이 통로에 넣을 program config 값은 포트에 없습니다. `grep -n 'ProgramConfig' models/demos/vggt_omega/tt/*.py`의 출력은 `ttnn_vggt_omega.py:260`의 `ttnn.SDPAProgramConfig` 한 줄이고, 이것은 `cfg.attn == "sdpa"`일 때의 SDPA 설정입니다(258-262). 보드 드라이버 `port/device/e2e_driver.py`는 `program_configs`를 넘기지 않고 포트를 만듭니다(918). `port/device/e2e_driver.py`와 `port/device/golden_driver.py`에는 `program_config`라는 글자가 없습니다(`grep -c 'program_config' port/device/e2e_driver.py port/device/golden_driver.py`의 출력 0, 0).

쓰는 예(자리표시 객체. 설정값이 아닙니다):

```python
from models.demos.vggt_omega.tt.ttnn_vggt_omega import TtVggtOmega

pc = make_my_program_config()      # 자리표시: 사용자가 만드는 ttnn program config 객체
port = TtVggtOmega(model, device, program_configs={("global", "fc2", 4): pc})
# ... S = 4의 한 순전파에서 global 단계 fc2 19번만 pc를 받고, 다른 곳과 다른 S는 ttnn의 자동 선택 ...
port.release()                     # 다른 config를 쓰려면 release() 뒤 새 인스턴스
pc2 = make_my_other_program_config()   # 자리표시
port = TtVggtOmega(model, device, program_configs={("global", "fc2", 4): pc2})
```

호스트 증거 1: `models/tests/test_omega_graph_dryrun.py`에 더해진 테스트(가짜 ttnn. 이 절을 쓰면서 돌리지 않았습니다):

| 테스트 | 줄 | 항목 수 | 고정하는 것 |
| --- | --- | --- | --- |
| `test_program_configs_default_adds_nothing` | 405-425 | 1 | 인자를 주지 않은 포트와 `program_configs={}`인 포트가 생성, eager S = 1·4, `release()`에서 같은 ttnn 호출을 같은 인자로 하고(호출 기록기 `_CallLog`, 341-), 어느 호출에도 `program_config` 키워드가 없음 |
| `test_program_config_reaches_only_its_site` | 428-448 | 4(stage마다) | 항목 `(stage, "fc2", 4)`가 S = 4에서 그 stage의 fc2 linear(24 / 24 / 19 / 4개, 435)에만 같은 객체로 닿고, S = 1에서는 어디에도 닿지 않고, register 블록의 fc2(5개, 436)에는 닿지 않음. 닿은 호출의 키워드는 `bias`, `compute_kernel_config`, `dtype`, `program_config` 넷뿐 |
| `test_program_config_baked_into_s4_capture` | 451-473 | 1 | `("global", "fc2", 4)`로 `warm((1, 4))`: S = 4 캡처가 global fc2 19개를 그 config로 기록하고 S = 1 캡처는 없이 기록. config를 단 호출은 2 × 19개(eager warm S = 4와 S = 4 캡처)뿐. S = 4 재생은 `execute_trace` 하나. `release()` 뒤 트레이스 없음 |
| `test_program_configs_refused` | 476-486 | 13 | 키 모양, stage, op, S, None 값의 잘못된 입력 13가지가 생성 시 `ValueError` |
| `test_program_configs_minimal_and_read_only` | 489-505 | 1 | `VGGT_FUSED_MATMUL=minimal`과 항목: 생성과 `_linear` 모두 `ValueError`. `minimal`과 `{}`는 받아들임. `program_configs`에 쓰면 `TypeError`. 넘긴 dict를 뒤에 바꿔도 반영되지 않음. `_block(site=("register", 1))`은 `AssertionError` |

- 항목 수의 합은 1 + 4 + 1 + 13 + 1 = 20입니다(`parametrize` 목록에서 셈, 계산). `port/LOG.md` 15:10 항목은 "테스트 20개(47 → 67)"라고 적었습니다.
- 47 → 67은 이 문서 작성자가 `bb37f0b`와 `3b3f799`의 테스트 파일에서 테스트 함수와 `parametrize` 목록을 정적으로 세어도 같았습니다(`K.S_VALUES` 4개, `K.TOKEN_ORDERS` 2개, `PROGRAM_CONFIG_STAGES` 4개를 넣음. 검증 B차 N9 뒤). 이 문서의 테스트 개수(20, 47 → 67, 3.3절의 39 → 56)는 `port/LOG.md`의 보고와 이 정적 셈이고, 이 문서 작성자가 pytest를 돌려 센 수가 아닙니다.

호스트 증거 2: 고치기 전 모듈과 고친 모듈의 호출 기록 비교. 비교 스크립트는 커밋하지 않았으므로, 아래는 에이전트들이 보고하고 조율 세션이 `port/LOG.md`에 적은 것입니다(2026-12-11 "15:10 OPT-0: 주입 통로(포트 클래스)의 검토와 고친 뒤 실행의 예측" 항목, 글자 그대로):

> - 호스트에서의 같음(가짜 ttnn, HEAD `bb37f0b`의 모듈 대 고친 모듈의 호출 기록 전체): 구현 에이전트 106,927개 호출에서 차이 0. 검증 에이전트가 따로 쓴 비교(기본 생성 1,291, eager S = 1 5,741, eager S = 4 6,921, 사용자 단계 1 모듈로 `warm((1,4))`와 재생 25,920, 같은 것의 SDPA 22,881)에서도 호출·launch·출력 차이 0. 유일한 차이는 `_backbone` 호출마다 텐서의 `.shape` 읽기 1회(호스트 메타데이터, 장치 호출 아님).
> - 검토(별도 검증 에이전트, 보고만): 막힘 0, 고칠 것 0, 참고 6. 변이 셋(항상 키워드를 넘김, S를 무시, 전역에 frame 키)이 각각 테스트 하나를 실패시킴. pytest(한 번에 한 프로세스): 구현 쪽 열 파일 모두 통과(67, 20, 13, 42, 37, 38, 101, 25, 56, 4개), 검증 쪽 `test_omega_graph_dryrun.py` 67, `test_omega_subgraph_trace.py` 42 통과.

- 그 `.shape` 읽기는 740줄 `S = x.shape[0]`으로 보입니다(추론: 비교 스크립트를 보지 못했습니다). 이 줄은 `bb37f0b`의 `_backbone`에 없고 `3b3f799`에서 더해졌습니다(`git show 3b3f799`의 diff).

### 3.2 추가 전과 후의 출력 비교 (보드)

#### 3.2.1 비교를 가능하게 한 도구 변경(`bb37f0b`)

- 커밋 `bb37f0b`(2026-12-11 14:36:25 +0900): 3 files changed, 166 insertions(+), 5 deletions(-). `port/device/e2e_driver.py` +25 −1, `models/tests/test_e2e_driver_host.py` +91 −4, `port/LOG.md` +50(`git show --numstat`).
- 더한 필드(`e2e_driver.py`): `eager[*].fin0_sha256`(419, eager 기준 출력 `fin0`), `cases[*].fin0_sha256`(584, 그 경우의 `fin0_sha256` 사본), `cases[*].first_timed_sha256`(584, 트레이스의 첫 시간 측정 호출 출력).
- 첫 시간 측정 호출: `_traced_case`는 재지 않는 예열 호출 하나(570) 뒤 `--runs`번(이 실행들에서 3) 재고, `fins[1]`이 첫 시간 측정 호출의 출력입니다(572-581).
- 해시의 정의(`e2e_driver.py` docstring 58-62, 글자 그대로):

> Output digests (records, never a check; ``_digest4``, host only, outside every window, no device call):
> ``eager[*].fin0_sha256`` of the eager reference ``fin0``; ``cases[*].first_timed_sha256`` of the case's first timed
> end-to-end output, next to a copy of that case's ``fin0_sha256``.  Each is ``{output: {"sha256", "dtype", "shape"}}``
> in ``OUTPUTS`` order, sha256 over the tensor's raw bytes as C-contiguous little-endian data in its own dtype: equal
> digests in two runs mean bit-equal outputs.

- `_digest4`(277-289)는 출력마다 `detach().cpu().contiguous()`의 numpy 배열을 리틀엔디언으로 바꿔 `tobytes(order="C")`의 sha256을 냅니다. docstring은 `_same4`(`torch.equal`)와 달리 -0.0과 0.0을 다르게 본다고 적습니다(280). 출력 넷은 `OUTPUTS = ("pose_enc", "depth", "depth_conf", "camera_and_register_tokens")`입니다(85).
- `e2e_driver.py`는 `bb37f0b`에서 `83e77b3`까지 바뀌지 않았습니다(HEAD가 `83e77b3`일 때 돌린 `git --no-optional-locks diff --stat bb37f0b HEAD -- port/device/ port/stage1/`의 출력에 `e2e_driver.py`가 없음. 출력은 `op_bench.py`와 `op_bench_configs/`의 네 파일뿐). 세 실행 모두 같은 드라이버입니다.

#### 3.2.2 명령과 실행

`port/results/OPT-0_device/events.log`의 `lock taken` 줄(글자 그대로):

```
2026-12-11 14:36:30 [opt0_before1] lock taken: owner=coordinator pid=229166 start=2026-12-11T14:36:30+09:00 cmd=port/device/e2e_driver.py --kind synthetic,real --S 1,4 --impl-sha256 848c7e9a78d79fbd
2026-12-11 14:37:19 [opt0_before2] lock taken: owner=coordinator pid=229961 start=2026-12-11T14:37:19+09:00 cmd=port/device/e2e_driver.py --kind synthetic,real --S 1,4 --impl-sha256 848c7e9a78d79fbd
2026-12-11 15:10:09 [opt0_after1] lock taken: owner=coordinator pid=243061 start=2026-12-11T15:10:09+09:00 cmd=port/device/e2e_driver.py --kind synthetic,real --S 1,4 --impl-sha256 848c7e9a78d79fbd
```

- 조율 세션이 `port/LOG.md`에 적은 `board_run.sh` 명령은 기준 실행이 `port/device/board_run.sh opt0_before1|opt0_before2 900 --logs port/results/OPT-0_device --owner coordinator -- port/device/e2e_driver.py --kind synthetic,real --S 1,4 --impl-sha256 848c7e9a78d79fbd`(14:36 항목), 고친 뒤 실행이 `port/device/board_run.sh opt0_after1 900 --logs port/results/OPT-0_device --owner coordinator -- port/device/e2e_driver.py --kind synthetic,real --S 1,4 --impl-sha256 848c7e9a78d79fbd`(15:10 항목)입니다.
- `--impl-sha256 848c7e9a78d79fbd`는 사용자 단계 1 코드 `port/stage1/user_impl.py`의 sha256 앞자리이고, 세 JSON의 `stage1.sha256`이 모두 이 값으로 시작합니다.
- 세 실행 모두 `--kind synthetic,real --S 1,4`이므로 경우는 넷(합성 S = 1, 실제 S = 1, 합성 S = 4, 실제 S = 4)입니다(JSON `scenes.cases`). 실제 입력 `real`은 `desert_road`입니다(`models/demos/vggt_omega/reference/extract_golden.py` 73, `golden_io.py` 6).
- 세 실행 모두 드라이버는 `program_configs`를 넘기지 않으므로 `opt0_after1`도 기본값 None입니다(3.1절, `e2e_driver.py` 918).
- `opt0_before1`, `opt0_before2`의 파일은 커밋 `3b3f799`에, `opt0_after1`의 파일은 커밋 `83e77b3`에 들어 있습니다(`git show --stat`).

| 실행 | 코드 커밋(JSON `git.head`) | 잠금 → 종료(`events.log`) | 프로그램 시간(`events.log`) | 종료 코드 | `all_ok` | 시작 온도, 전력(`tt-smi -s ok` 줄) | 1분 부하: 시작 / eager / 시간 측정 경우 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `opt0_before1` | `bb37f0b` | 14:36:30 → 14:37:10 | 40초 | 0 | true | 45.7 °C, 19.0 W | 2.64 / 2.83~2.99 / 2.54~2.68 |
| `opt0_before2` | `bb37f0b` | 14:37:19 → 14:37:57 | 38초 | 0 | true | 53.1 °C, 22.0 W | 2.05 / 2.52~2.66 / 2.29~2.40 |
| `opt0_after1` | `3b3f799` | 15:10:09 → 15:10:47 | 38초 | 0 | true | 45.8 °C, 19.0 W | 2.66 / 3.53~3.99 / 3.14~3.32 |

- 출처: 종료 코드는 `events.log`의 `program exit rc=0`과 JSON `exit_code` 0, `all_ok`와 `interrupted`(셋 모두 false)는 JSON입니다. 멈춤 줄은 `events.log`에 없습니다.
- 1분 부하는 JSON `host.loadavg_start[0]`(소수 둘째 자리로 반올림), `eager[*].loadavg[0]`, `cases[*].loadavg[0]`입니다.
- JSON `git.dirty_tracked`는 기준 실행 둘이 ` M port/results/PUB-2.md`, `opt0_after1`이 ` M port/results/OPT-0_device/events.log`와 ` M port/results/PUB-2.md`입니다. 포트 클래스와 드라이버는 목록에 없습니다.
- 세 JSON의 `knobs`는 `matmul` `linear`, `attn` `matmul`, `trace` `multi`이고, `device.grid`는 `[11, 10]`, `runs`는 3입니다.

#### 3.2.3 출력 해시

`eager[*].fin0_sha256`의 앞 16자입니다(세 JSON). 비교는 64자 전체로 했습니다(아래 스크립트의 `len(v) == 64` 단언).

| 경우 | 출력 | dtype, 모양 | `opt0_before1` | `opt0_before2` | `opt0_after1` |
| --- | --- | --- | --- | --- | --- |
| synthetic S = 1 | `pose_enc` | float32, 1x1x9 | `f849f070d68d4606` | `f849f070d68d4606` | `f849f070d68d4606` |
| synthetic S = 1 | `depth` | float32, 1x1x336x512x1 | `00aa1be8484afc36` | `00aa1be8484afc36` | `00aa1be8484afc36` |
| synthetic S = 1 | `depth_conf` | float32, 1x1x336x512 | `6b4cf0a4aa0c736e` | `6b4cf0a4aa0c736e` | `6b4cf0a4aa0c736e` |
| synthetic S = 1 | `camera_and_register_tokens` | float32, 1x1x17x2048 | `1e410b6e33cf3f59` | `1e410b6e33cf3f59` | `1e410b6e33cf3f59` |
| real S = 1 | `pose_enc` | float32, 1x1x9 | `101a8a35546a4e13` | `101a8a35546a4e13` | `101a8a35546a4e13` |
| real S = 1 | `depth` | float32, 1x1x336x512x1 | `bef9cffced7285e1` | `bef9cffced7285e1` | `bef9cffced7285e1` |
| real S = 1 | `depth_conf` | float32, 1x1x336x512 | `e2eddba453763771` | `e2eddba453763771` | `e2eddba453763771` |
| real S = 1 | `camera_and_register_tokens` | float32, 1x1x17x2048 | `705e5f02b0ea9176` | `705e5f02b0ea9176` | `705e5f02b0ea9176` |
| synthetic S = 4 | `pose_enc` | float32, 1x4x9 | `ddf4f3cc2798d69b` | `ddf4f3cc2798d69b` | `ddf4f3cc2798d69b` |
| synthetic S = 4 | `depth` | float32, 1x4x336x512x1 | `aa06e991d9c00cc5` | `aa06e991d9c00cc5` | `aa06e991d9c00cc5` |
| synthetic S = 4 | `depth_conf` | float32, 1x4x336x512 | `c146f78bf075b22b` | `c146f78bf075b22b` | `c146f78bf075b22b` |
| synthetic S = 4 | `camera_and_register_tokens` | float32, 1x4x17x2048 | `e89643b132d02e34` | `e89643b132d02e34` | `e89643b132d02e34` |
| real S = 4 | `pose_enc` | float32, 1x4x9 | `3612c57ebcc19f52` | `3612c57ebcc19f52` | `3612c57ebcc19f52` |
| real S = 4 | `depth` | float32, 1x4x336x512x1 | `46a82d3faa6310b5` | `46a82d3faa6310b5` | `46a82d3faa6310b5` |
| real S = 4 | `depth_conf` | float32, 1x4x336x512 | `e35bb82f39b9d929` | `e35bb82f39b9d929` | `e35bb82f39b9d929` |
| real S = 4 | `camera_and_register_tokens` | float32, 1x4x17x2048 | `203915ca5111049a` | `203915ca5111049a` | `203915ca5111049a` |

비교 명령(2026-12-11 19시대, 저장소 뿌리에서 글자 그대로):

```
cd ~/tt-vggt-omega && python3 -I - <<'EOF'
import json
D = "port/results/OPT-0_device/"
O = ("pose_enc", "depth", "depth_conf", "camera_and_register_tokens")
R = {r: json.load(open(D + "opt0_" + r + ".json")) for r in ("before1", "before2", "after1")}
def dig(r, part, key):  # {(kind, S, output): sha256 64 hex}
    return {(c["kind"], c["S"], o): c[key][o]["sha256"] for c in R[r][part] for o in O}
def same(a, b):
    assert a.keys() == b.keys() and all(len(v) == 64 for v in [*a.values(), *b.values()])
    return f"{sum(a[k] == b[k] for k in a)} / {len(a)}"
E, F, T = ("eager", "fin0_sha256"), ("cases", "fin0_sha256"), ("cases", "first_timed_sha256")
print("before2 vs before1: fin0", same(dig("before2", *E), dig("before1", *E)), "first_timed", same(dig("before2", *T), dig("before1", *T)))
for b in ("before1", "before2"):
    print(f"after1 vs {b}: fin0", same(dig("after1", *E), dig(b, *E)), "first_timed", same(dig("after1", *T), dig(b, *T)))
for r in R:
    print(f"{r}: first_timed vs fin0", same(dig(r, *T), dig(r, *E)), "cases fin0 vs eager fin0", same(dig(r, *F), dig(r, *E)))
EOF
```

출력(그대로):

```
before2 vs before1: fin0 16 / 16 first_timed 16 / 16
after1 vs before1: fin0 16 / 16 first_timed 16 / 16
after1 vs before2: fin0 16 / 16 first_timed 16 / 16
before1: first_timed vs fin0 16 / 16 cases fin0 vs eager fin0 16 / 16
before2: first_timed vs fin0 16 / 16 cases fin0 vs eager fin0 16 / 16
after1: first_timed vs fin0 16 / 16 cases fin0 vs eager fin0 16 / 16
```

- `opt0_before2` 대 `opt0_before1`: `fin0_sha256` 16개 중 16개가 같습니다(`first_timed_sha256`도 16 / 16).
- `opt0_after1` 대 `opt0_before1`: `fin0_sha256` 16 / 16과 `first_timed_sha256` 16 / 16, 합쳐 32개 중 32개가 같습니다. `opt0_before2`와 견줘도 32 / 32입니다.
- 한 실행 안: 세 실행 모두 `first_timed_sha256`이 `fin0_sha256`과 16 / 16 같습니다. `cases[*].fin0_sha256`은 `eager[*].fin0_sha256`의 사본이고 16 / 16 같습니다.
- 드라이버의 검사 `trace_eq_eager_finished`와 `repeat_identical`(`torch.equal`, 예열과 시간 측정 셋)은 세 실행의 12개 경우 모두 true입니다(JSON `cases[*]`).

#### 3.2.4 경우별 최소 `pcc64`와 `e2e_ms`

`pcc64`는 JSON `cases[*].metrics[출력].pcc64`, `e2e_ms`는 JSON `cases[*].e2e_ms`(시간 측정 셋의 최솟값, `e2e_driver.py` 580)입니다.

| 경우 | `pcc64`가 가장 낮은 출력 | 최소 `pcc64`(세 실행) | `e2e_ms` `opt0_before1` | `e2e_ms` `opt0_before2` | `e2e_ms` `opt0_after1` |
| --- | --- | --- | --- | --- | --- |
| synthetic S = 1 | `depth_conf` | 0.99945669 | 105.2397 | 105.3041 | 104.6552 |
| real S = 1 | `depth` | 0.99958599 | 104.6363 | 104.4071 | 105.0980 |
| synthetic S = 4 | `depth_conf` | 0.99846684 | 468.8205 | 468.7869 | 471.1433 |
| real S = 4 | `depth` | 0.99956702 | 473.3450 | 471.4417 | 472.1538 |

- 최소 `pcc64`는 소수 여덟째 자리로 반올림한 값입니다. 네 경우 × 출력 넷의 `pcc64` float 값 16개는 세 실행에서 그대로 같습니다(JSON 값의 `==` 비교).
- 세 실행의 1분 부하는 시간 측정 경우에서 2.29~3.32로 1을 넘었습니다(3.2.2절 표). 그래서 `e2e_ms`는 참고용입니다. 이 실행들의 목적은 해시였습니다(`port/LOG.md` 14:36 항목).
- 드라이버의 `timing_valid`는 12개 경우 모두 true입니다. 드라이버의 문턱은 `LOADAVG_MAX = 4.0`입니다(`port/device/golden_driver.py` 77).

#### 3.2.5 예측 대 측정

예측은 조율 세션이 측정 전에 `port/LOG.md`에 적은 것입니다(B1~B5는 14:36 항목, A1~A3은 15:10 항목). 측정은 위 표에서 읽었습니다.

| # | 예측 | 측정 | 맞음 |
| --- | --- | --- | --- |
| B1 | 두 기준 실행의 `fin0_sha256`, 네 경우 × 출력 4종: 16개 모두 같음 | 16 / 16 같음 | 맞음 |
| B2 | 한 실행 안에서 `first_timed_sha256` = `fin0_sha256`: 네 경우 모두 같음 | `opt0_before1` 16 / 16, `opt0_before2` 16 / 16 | 맞음 |
| B3 | 최소 `pcc64`(합성 S = 1 / 4, 실제 S = 1 / 4) 0.99945669 / 0.99846684 / 0.99958599 / 0.99956702 | 두 기준 실행 모두 0.99945669 / 0.99846684 / 0.99958599 / 0.99956702 | 맞음 |
| B4 | `e2e_ms` 합성 S = 1 / S = 4: 104~108 / 465~480 ms | `opt0_before1` 105.2397 / 468.8205, `opt0_before2` 105.3041 / 468.7869 | 맞음(참고용 값) |
| B5 | 실행 시간과 종료 코드: 40~70초, 0, 멈춤 없음 | 40초, 38초. 종료 코드 0, 0. 멈춤 없음 | 일부 아님: `opt0_before2`의 38초가 40~70초 밖입니다. 종료 코드와 멈춤은 맞음 |
| A1 | `opt0_after1`의 `fin0_sha256`과 `first_timed_sha256`, 네 경우 × 출력 4종: 기준 실행의 값과 32개 모두 같음 | 32 / 32 같음(`opt0_before1`, `opt0_before2` 모두와) | 맞음 |
| A2 | 종료 코드, 시간: 0, 35~60초, 멈춤 없음 | 0, 38초, 멈춤 없음 | 맞음 |
| A3 | `e2e_ms` 합성 S = 1 / S = 4: 104~108 / 465~480 ms | 104.6552 / 471.1433 | 맞음(참고용 값) |

- `port/LOG.md` 14:43 항목은 B5를 "맞음"으로 적었습니다. 같은 항목의 표가 `opt0_before2`를 38초로 적고 있어, 이 문서는 시간 부분을 "아님"으로 적었습니다. `port/LOG.md` 19:16 항목 "앞 항목 정정: 오늘 OPT-0 항목의 두 곳"의 정정 1이 이것을 "B5 일부 빗나감(둘째 실행 38초)"으로 고쳤습니다.

#### 3.2.6 이 비교가 보이는 것과 보이지 않는 것

- 보이는 것: `program_configs=None`(기본값)인 `3b3f799`의 포트 클래스가 S = 1과 S = 4에서, 두 입력(합성, 실제 `desert_road`)에 대해, 출력 넷의 eager 기준 출력과 트레이스의 첫 시간 측정 출력을 통로를 더하기 전(`bb37f0b`)과 비트까지 같게 냈습니다(3.2.3절).
- 재지 않은 것: S = 2와 S = 3은 돌리지 않았습니다. 입력 `real_tabletop`(JSON `scenes.s_values`에 S = 1, 2가 있음)도 돌리지 않았습니다.
- 재지 않은 것: `program_configs`에 항목을 넣은(None이 아닌) 실행은 보드에서 한 번도 하지 않았습니다. 그래서 통로로 넘긴 config가 보드에서 쓰이는지, 트레이스에 구워지는지는 보드에서 확인하지 않았습니다(호스트 테스트만 있음, 3.1절).
- 해시로 견준 것은 eager 기준 출력과 첫 시간 측정 출력뿐입니다. 나머지 두 시간 측정 출력과 예열 출력은 드라이버의 `repeat_identical`(`torch.equal`)로만 견줬습니다.

### 3.3 도구 `port/device/op_bench.py`

이 소절은 커밋 `83e77b3`(2026-12-11 19:08:38 +0900)의 `port/device/op_bench.py`를 읽고 적습니다. 파일은 655줄이고 sha256 앞 16자는 `6ec005018e19e333`입니다(`git --no-optional-locks show 83e77b3:port/device/op_bench.py`의 출력에서 셈). 3.4의 여섯 실행은 이 판으로 돌았습니다. 여섯 JSON의 `git.head`가 `83e77b3`이고, `git.dirty_tracked`에 `op_bench.py`가 없습니다. 아래 줄 번호는 따로 적지 않으면 `83e77b3`의 `op_bench.py` 줄 번호입니다.

측정 뒤 수정(커밋 `c2bbc14`, 2026-12-11 19:19:06 +0900):

- `git show c2bbc14 --stat`: 34 files changed, 6502 insertions(+), 30 deletions(-). `git show --numstat`으로는 `port/device/op_bench.py` +28 −14, `models/tests/test_op_bench_host.py` +147 −16, `port/LOG.md` +33 −0, `port/results/OPT-0_device/events.log` +36 −0입니다. 나머지는 3.4절 여섯 실행의 JSON·로그·`tt-smi` 스냅숏 30개입니다. `--stat`이 적는 42와 163은 더한 줄과 뺀 줄의 합입니다.
- `c2bbc14`의 `op_bench.py`는 669줄, sha256 앞 16자 `2a947bf254b42fba`입니다. 테스트 파일은 821줄, `bbf34dc9a178970a`입니다(`git show c2bbc14:<경로>`의 출력에서 셈).
- 바뀐 것은 다음과 같습니다(`git --no-optional-locks diff 83e77b3 c2bbc14 -- port/device/op_bench.py`를 이 문서 작성자가 읽음).
  - docstring: 호출 A가 캐시 항목을 정확히 하나 늘려야 한다는 것과 그 이유(바이어스가 행렬곱에 합쳐져 fc2 호출이 프로그램 하나임). 검증은 글의 꼴과 값의 형만 보고, 모양에 맞는지는 호출 A에서 ttnn만 본다는 것. 사용자 config가 장치를 멈추지 않는다고 도구가 증명할 수 없고, 멈추면 감시 타이머가 끊고 작업을 멈추고 보고한다는 것(`port/CONTEX.md` 10절). 종료 코드의 자세한 설명.
  - `identify`: `auto_equals_config`는 A가 항목을 정확히 하나 늘렸을 때만 정하고, 아니면 null입니다(`83e77b3`은 하나 이상).
  - 검사: `program_cache.call_A_added_entry`(문턱 `>= 1`)가 `program_cache.call_A_added_one_entry`(문턱 1)로 바뀌었습니다.
- 장치로 가는 호출의 줄은 바뀌지 않았습니다. 이것은 이 문서 작성자의 diff 읽기입니다. 바뀐 줄은 docstring, `identify`, 검사 한 줄뿐이고, `fc2_call`, `upload_bf16`, `kernel_config`, `_call_window`, 재지 않는 호출과 시간 창 루프, 장치 열기·닫기, 출력 읽기에는 바뀐 줄이 없습니다. `c2bbc14`에서는 docstring이 12줄 늘어, 코드 줄 번호가 `identify` 앞은 12줄, 그 뒤는 14줄 밀립니다.
- 호스트 테스트 항목은 39개에서 56개로 늘었습니다. 이 문서 작성자가 두 판의 테스트 파일에서 테스트 함수와 `parametrize` 목록을 정적으로 셌습니다(pytest를 돌리지 않음). `83e77b3`은 6 + 5 + 2 + 2 + 1 + 1 + 13 + 7 + 1 + 1 = 39, `c2bbc14`는 6 + 7 + 6 + 1 + 1 + 6 + 1 + 2 + 1 + 1 + 13 + 9 + 1 + 1 = 56입니다. `port/LOG.md` 19:19 항목도 "39 → 56개"라고 적었습니다.
- 재검토는 `port/LOG.md` 19:19 항목 "`op_bench.py`의 측정 뒤 수정과 재검토"가 적었습니다(보고된 것): "커밋 가능, 막힘 0, 고칠 것 0, 참고 3. pytest `56 passed in 12.57s`(구현 쪽 `56 passed in 12.64s`)". 같은 항목은 구현 에이전트와 재검토 에이전트도 장치로 가는 호출이 같다는 것을 diff로 확인했다고 적었습니다.
- 3.4절의 여섯 JSON은 `83e77b3`으로 잰 것이라 옛 검사 이름 `program_cache.call_A_added_entry`를 담고 있습니다. 여섯 파일 모두 옛 이름이 있고 새 이름은 없습니다(`grep -l`).
- 고친 판(`c2bbc14`)으로 측정을 되풀이하지 않았습니다. 3.4절의 값은 모두 `83e77b3`의 판으로 잰 것입니다.
- 3.3.1~3.3.6은 `83e77b3`을 적습니다. 두 판이 다른 곳(3.3.4의 A 검사와 `"unknown"`의 조건, 3.3.5의 멈춤 경고, 3.3.6의 종료 코드 설명)에는 `c2bbc14`의 내용을 따로 적었습니다.

#### 3.3.1 목적과 호출

- 목적(docstring 1-2, 글자 그대로): "the VGGT-Omega port's ``fc2`` alone on the p150a -- time per call, the program_config it ran with, and its accuracy against torch.  The tool gives data only: it proposes no program_config and tunes nothing."
- 감시 타이머(`port/device/board_run.sh`) 아래에서만 돕니다. 다른 방법으로 띄우면 `import ttnn` 전에 거절합니다(docstring 4-5, `main` 516-534). 한 프로세스가 한 모양과 한 방식만 잽니다(docstring 5).
- 잰 호출(`fc2_call` 338-343): `ttnn.linear(h, w, bias=b, compute_kernel_config=kcfg, dtype=ttnn.float32)`입니다. `program_config`가 None이 아닐 때만 `program_config` 키워드를 더합니다.

포트의 fc2 호출과의 대응(`ttnn_vggt_omega.py`는 `3b3f799` = `83e77b3`의 줄 번호):

| 항목 | `op_bench.py`(`83e77b3`) | 포트 `ttnn_vggt_omega.py` |
| --- | --- | --- |
| 호출 | `fc2_call` 338-343: `kw = {"bias": b, "compute_kernel_config": kcfg, "dtype": ttnn.float32}`, `program_config`가 None이 아니면 `kw["program_config"]`, `ttnn.linear(h, w, **kw)` | `_linear(h2, p["fc2_w"], p["fc2_b"], fp32_out=True, program_config=fc2_pc)`(726) → 609-616(2.2절 1번) |
| kernel 설정 | `kernel_config` 331-335: `init_device_compute_kernel_config(dev.arch(), math_fidelity=HiFi4, math_approx_mode=False, fp32_dest_acc_en=True, packer_l1_acc=True)` | `kcfg_hifi4` 240-242(같은 인자) |
| 올리기 | `upload_bf16` 326-328: `from_torch(t.contiguous(), dtype=bfloat16, layout=TILE_LAYOUT, device=dev)`, `memory_config` 없음 | `_bf16` 313-318 |
| 가중치 | (4096, 1024) bf16(`K_IN, N_OUT` 129, 올리기 438) | `fc2_w` (4096, 1024) bf16(465, 2.2절 4번) |
| 바이어스 | `b_bf.reshape(1, 1, -1)` → (1, 1, 1024) bf16(439) | `_bf16(f.fc2_b, (1, 1, -1))`(465) |
| 입력 | `--shape`의 (B, M, 4096)(`SHAPES` 128): `1x4x689` (4, 689, 4096), `1x1x2756` (1, 2756, 4096), `1x1x689` (1, 689, 4096). 호스트에서 올린 텐서(437) | `h2`: frame (S, 689, 4096), global(S > 1) (1, S·689, 4096), S = 1 (1, 689, 4096)(2.2절 3번). 장치의 `ttnn.gelu` 출력(724) |
| 장치 열기 | `open_device(device_id=0, l1_small_size, trace_region_size)`(590). 크기는 `omega_tables.l1_small_bytes({})`, `trace_region_bytes({})`(569). 여섯 JSON `device`: 65,536 B, 1,610,612,736 B | 3.2절 세 JSON의 `device`도 65,536 B, 1,610,612,736 B |

- `--shape` 이름과 P-5 프로그램의 대응(docstring 18-21): `1x4x689`는 t4 프로그램 38(frame fc2, S = 4), `1x1x2756`은 t4 53(global fc2, S = 4), `1x1x689`는 t1 38(frame과 global fc2, S = 1)입니다.
- 3.4의 여섯 JSON `tensors`가 기록한 입력의 모양, 패딩 모양, dtype, layout, 메모리(`DataType.BFLOAT16`, `Layout.TILE`, DRAM `INTERLEAVED`)는 1.6절과 2.3.1절이 적은 덤프의 입력 0(t4 38, t4 53, t1 38, `DEV_1_DRAM_INTERLEAVED`)과 같은 모양과 배치입니다. 덤프는 4차원으로 적고(앞에 1), JSON은 3차원으로 적습니다(2.5절 추론 4).
- 호스트 테스트 T6 `test_call_pinned_to_the_port`(`models/tests/test_op_bench_host.py`의 `83e77b3` 판 489-525, `program_config` None과 sentinel의 2항목)가 다음을 고정합니다. 가짜 ttnn(`StandIn`)의 호출 기록으로 봅니다. 이 문서를 쓰면서 돌리지 않았습니다.
  - `kernel_config`의 `init_device_compute_kernel_config` 호출 인자가 포트의 `kcfg_hifi4` 호출과 같습니다(501-504).
  - `upload_bf16`이 입력, 가중치, (1, 1, -1)로 바꾼 바이어스에서 포트 `_bf16`과 같은 텐서(bf16, 같은 모양과 값, contiguous)와 같은 키워드 객체로 `from_torch`를 부릅니다(506-516).
  - `fc2_call`과 `port._linear(h, w, b, fp32_out=True, program_config=pc)`가 각각 `linear`를 한 번 부르고, 위치 인자(`h`, `w`), 키워드 이름과 순서, 키워드 값(같은 객체)이 같습니다. `program_config` 키워드는 `pc`가 None이 아닐 때만 있습니다(518-525).

#### 3.3.2 인자와 데이터

- `--shape`: 필수, `1x4x689`, `1x1x2756`, `1x1x689` 가운데 하나(175-177).
- `--config`: 기본 None(자동 선택, "auto" 방식). 파일을 주면 "config" 방식(178-180, docstring 26-28).
- `--repeat`: 시간 측정 호출 수, 기본 200(`DEFAULT_REPEAT` 132, 181). 1보다 작으면 거절(184-185).
- `--out`: JSON 경로, 기본은 `$BOARD_LOGS/$BOARD_RUN_NAME.json`(182).
- 데이터(`host_data` 316-323): `torch.Generator().manual_seed(0)`(`SEED` 130) 하나에서 입력 `randn(B, M, 4096)`, 가중치 `randn(4096, 1024) / 64`, 바이어스 `0.1 * randn(1024)`의 순서로 뽑습니다. 셋 모두 fp32이고, 그 뒤 `.to(torch.bfloat16)`로 바꿔 올립니다. JSON `data`에 같은 글이 있습니다(`DATA` 135-138).
- 이 값은 seed를 고정한 난수이고, 체크포인트의 가중치가 아닙니다. 이것은 조율 세션의 선택입니다(`port/LOG.md` 14:22 항목 "`op_bench.py`의 입력·가중치·바이어스는 seed를 고정한 난수입니다(체크포인트를 읽지 않음)", 분포는 14:43 항목 "기준 계산"의 "난수는 seed 0, 입력 N(0,1), 가중치 N(0,1)/64, 바이어스 0.1·N(0,1)").

#### 3.3.3 시간 창과 그 앞의 호출

시간 창(`_call_window` 346-354, 글자 그대로):

```python
def _call_window(ttnn, dev, h, w, b, kcfg, program_config):
    """One call in the timing window -> (output, (t1 - t0) ms, (t_ret - t0) ms)."""
    ttnn.synchronize_device(dev)
    t0 = time.perf_counter()
    out = fc2_call(ttnn, h, w, b, kcfg, program_config)
    t_ret = time.perf_counter()
    ttnn.synchronize_device(dev)
    t1 = time.perf_counter()
    return out, (t1 - t0) * 1e3, (t_ret - t0) * 1e3
```

- `times_ms`는 호출마다의 (t1 − t0) ms이고, `host_return_ms`는 (t_ret − t0) ms입니다. 둘 다 소수 넷째 자리로 반올림해 적습니다(481-482).
- 출력은 창 뒤에 해제합니다. 마지막 시간 측정 호출의 출력만 정확도 계산에 남깁니다(483-484).
- `min_ms`는 `min(times_ms)`, `median_ms`는 `statistics.median(times_ms)`, `host_return_median_ms`는 `host_return_ms`의 중앙값입니다(486-488).
- docstring은 `times_ms`를 "host enqueue + device + completion"이라 적고, P-5의 값은 Tracy의 장치 kernel 시간이라 같은 양이 아니라고 적습니다(50-52).
- 시간 창 루프 앞의 재지 않는 호출 넷(460-467)은 같은 `_call_window`를 쓰고, 출력은 바로 해제합니다(452-458):
  1. A: 재는 방식.
  2. B: 다른 방식. auto 방식이면 기준 파일 `op_bench_configs/p5_auto_<shape>.json`의 config, config 방식이면 auto입니다.
  3. 재는 방식의 예열 둘(`WARM_CALLS - 1`, `WARM_CALLS = 3` 131).
- JSON `warm.calls`는 auto 실행에서 `["A:auto", "B:explicit", "warm:auto", "warm:auto"]`, config 실행에서 `["A:explicit", "B:auto", "warm:explicit", "warm:explicit"]`입니다(3.4절 여섯 JSON).
- 프로그램 캐시 항목 수 `num_program_cache_entries()`는 A 앞, A 뒤, B 뒤(461-465)와 시간 창 루프 뒤(485)에 읽습니다.
- 시간 창 루프 바로 앞에서 1분 부하(`loadavg_before_timing`)와 GPU 사용을 읽고, `timing_valid`는 1분 부하 ≤ `LOADAVG_MAX`(4.0, `port/device/golden_driver.py` 77)이고 GPU 작업이 없을 때 true입니다(472-475).

#### 3.3.4 "실제로 쓰인 program_config"가 이 도구에서 뜻하는 것

`how_obtained`의 세 값(docstring 59-64, `identify` 374-399):

| `how_obtained` | 방식과 조건 | `used` |
| --- | --- | --- |
| `"passed with --config"` | config 방식(382-385) | 파일의 config 그대로. `constructed`에는 ttnn 객체에서 다시 읽은 필드, `repr`, `to_json()`이 있습니다(305-311, 584) |
| `"identified by program-cache identity"` | auto 방식이고, A(auto)가 캐시 항목을 늘렸고 B(기준 파일의 config를 명시)가 늘리지 않음(386-391) | 기준 파일의 config. 장치에서 읽은 값이 아닙니다(`how_obtained_note`: "identified, not extracted") |
| `"unknown"` | auto 방식이고, B가 항목을 늘렸거나 A가 늘리지 않음(392-399). `c2bbc14`에서는 B가 항목을 늘렸거나 A가 정확히 하나를 늘리지 않음 | null. 검사 `program_config.identified`가 실패해 종료 코드 1(504-506) |

- `auto_equals_config`는 A가 항목을 늘렸을 때 "B 뒤 항목 수 = A 뒤 항목 수"이고, 그렇지 않으면 null입니다(377-379). `c2bbc14`에서는 A가 항목을 정확히 하나 늘렸을 때만 정합니다. config 방식에서는 자동 선택이 파일의 config와 같은 프로그램을 도는지를 뜻합니다(docstring 66-67).
- 근거로 docstring은 프로그램 캐시 키가 정규화된 `program_config`를 담은 연산 속성 전체의 정확한 부호화라고 적습니다(55-58). 이 문서 2.2절 10번과 14번에서 읽은 대로, 자동 선택된 config는 `normalized_attributes.program_config`에 저장되고 `normalize_program_config`를 거칩니다. 캐시 키가 그 속성 전체로 만들어진다는 것은 검토 에이전트가 tt-metal `matmul_device_operation.cpp` 2831~2856줄과 `device_operation.hpp` 398~420줄에서 확인했다고 `port/LOG.md` 19:08 항목이 적었습니다. 이 문서 작성자는 그 줄을 다시 읽지 않았습니다(보고된 것).
- 검사(`gd._check`): `program_cache.call_A_added_entry`(A 뒤 − A 앞, 문턱 `>= 1`, 500-501), `program_cache.no_compile_in_timed_loop`(시간 창 루프 뒤 = B 뒤, 502-503), auto 방식만 `program_config.identified`(505-506). `c2bbc14`에서는 첫 검사가 `program_cache.call_A_added_one_entry`(문턱 1)입니다. 3.4절의 여섯 JSON에는 옛 이름이 있습니다.
- 한계: 이 확인은 저장된 후보 하나와 같은지를 확인하거나 아니라고 할 뿐입니다. 모르는 config를 꺼내지 않습니다. 자동 선택이 다른 값이면 결과는 "unknown"이고 값은 나오지 않습니다(docstring 65-67).
- 이 tt-metal 판(`8b98410e730`)에는 자동 선택된 config를 Python에서 꺼내는 길이 없다고 설계 에이전트가 소스를 읽어 보고했습니다(`port/LOG.md` 14:43 항목 "3번 설계": "고르는 C++ 함수는 Python에 묶여 있지 않고, 디버그 로그 줄은 Release 빌드에서 빠져 있음. Tracy 경로(P-5)는 되지만 프로세스 시작 환경이 필요하고 시간을 흐트러뜨림"). 이 문서 작성자는 이 보고를 소스에서 다시 확인하지 않았습니다.

#### 3.3.5 `--config` 파일

- 형식 `op_bench-program-config/1`(docstring 69-79, `load_config` 215-260): 최상위 키는 `format`, `class`, `fields`와 선택 키 `source`(글)입니다.
- `class`는 다섯 클래스(`CONFIG_CLASSES` 155-163) 가운데 하나입니다: `MatmulMultiCoreReuseProgramConfig`, `MatmulMultiCoreReuseMultiCastProgramConfig`, `MatmulMultiCoreReuseMultiCast1DProgramConfig`, `MatmulMultiCoreReuseMultiCastDRAMShardedProgramConfig`, `MatmulMultiCoreReuseMultiCastBatchedDRAMShardedProgramConfig`. `MatmulMultiCoreProgramConfig`는 Python에서 만들 수 없어 거절합니다(164-165).
- `fields`는 그 클래스 생성자의 모든 키워드를 요구하고, 모르는 키워드는 거절합니다(247-250). 여기서 "모든 키워드"는 도구 자신의 표(`_REUSE_MCAST_2D` 등과 `CONFIG_CLASSES`, 145-163)입니다. 표 위 주석(143-144)은 이 표가 tt-metal `8b98410e730`의 `ttnn/cpp/ttnn/operations/matmul/matmul_nanobind.cpp`에서 왔다고 적습니다.
  - 이 문서 작성자가 그 파일(작업 트리, `status` 빈 출력)의 다섯 클래스 생성자에서 `nb::kw_only()` 뒤의 `nb::arg` 이름을 뽑아 표와 견줬습니다. 다섯 모두 이름 집합이 같았습니다: 7 / 12 / 17 / 4 / 4개(`MatmulMultiCoreReuseProgramConfig` 71-77, `MatmulMultiCoreReuseMultiCastProgramConfig` 184-195, `MatmulMultiCoreReuseMultiCast1DProgramConfig` 390-406, 두 DRAM 샤딩 클래스 566-569, 622-625줄). `MatmulMultiCoreProgramConfig`는 그 파일에 클래스로 묶여 있지 않습니다.
  - 바인딩에는 기본값이 있는 키워드(`= nb::none()` 등)가 있지만, 도구는 기본값 없이 모두를 요구합니다.
  - 값의 꼴은 바인딩과 견주지 않았습니다. 실제 `ttnn`에서 생성자를 부른 것은 3.4절의 보드 실행에서 `MatmulMultiCoreReuseMultiCastProgramConfig` 한 클래스뿐입니다(`constructed.fields_readback`이 파일의 `fields`와 같음). 나머지 네 클래스는 호스트 테스트의 가짜 ttnn으로만 다뤘습니다.
  - `port/LOG.md`의 19:08, 19:19 항목은 검토 에이전트가 이 표를 바인딩과 대조했다고 적지 않습니다.
- 값의 꼴은 `int`(0 이상, bool 아님), `bool`, `coord` `{"x", "y"}`, `crs` `[{"start", "end"}, ...]`, `act` `{"op_type", "params"}`이고, null은 꼴 이름이 "?"로 끝날 때만 됩니다(189-212).
- 문제가 있으면 `import ttnn` 전에 종료 코드 2로 거절합니다. `import ttnn` 뒤 ttnn 객체를 만들다 실패해도 종료 코드 2이고, 장치를 열지 않습니다(577-583).
- 사용자가 쓴 config는 형식만 검사합니다. 그 값이 그 모양에 맞는지는 호출 A에서 ttnn이 검사하고, 거기서 오류가 나면 종료 코드 3입니다(docstring 77-78).
- 이 도구는 장치 멈춤을 막지 못합니다. `83e77b3`의 docstring은 사용자 config가 멈춤을 낼 수 있다는 것을 적지 않습니다(검토의 고칠 것 1). `c2bbc14`의 docstring은 이렇게 적습니다(글자 그대로): "The tool cannot prove that a user-written config will not hang the device: on a hang the watchdog (``port/device/board_run.sh``) stops the run, and the work stops and is reported (``port/CONTEX.md`` section 10)." 실행은 감시 타이머(`board_run.sh`)를 거치고, 멈춤이 나면 `port/CONTEX.md` 10절(멈추면 중단·기록·보고, 보드 리셋은 사용자 승인 뒤)과 11절을 따릅니다.

포함된 세 파일(`83e77b3`, `port/device/op_bench_configs/`):

| 파일 | sha256 앞 16자 | `class` | 모양에 따라 다른 필드 | `source`(글자 그대로) |
| --- | --- | --- | --- | --- |
| `p5_auto_1x4x689.json` | `efaea7d3a7c47ba7` | `MatmulMultiCoreReuseMultiCastProgramConfig` | `out_block_h` 3, `per_core_M` 3 | "P-5 auto-selected config (copied from data, not a proposal): port/profile/t4/report_S4/programs.csv program_id 38 program_hash 9248499247620903282 (frame fc2, 1x4x689x4096), column attributes" |
| `p5_auto_1x1x2756.json` | `d2f173229896d688` | 같음 | `out_block_h` 9, `per_core_M` 9 | "P-5 auto-selected config (copied from data, not a proposal): port/profile/t4/report_S4/programs.csv program_id 53 program_hash 3162117444530246255 (global fc2, 1x1x2756x4096), column attributes" |
| `p5_auto_1x1x689.json` | `777d3ce558eb48cf` | 같음 | `out_block_h` 3, `per_core_M` 3 | "P-5 auto-selected config (copied from data, not a proposal): port/profile/t1/report_S1/programs.csv program_id 38 program_hash 15045621528811879680 (frame and global fc2, 1x1x689x4096), column attributes" |

- 세 파일의 나머지 필드는 같습니다. `compute_with_storage_grid_size` `{"x": 11, "y": 10}`, `in0_block_w` 1, `out_subblock_h` 3, `out_subblock_w` 1, `out_block_w` 3, `per_core_N` 3, `transpose_mcast` false, `fused_activation` null, `fuse_batch` false, `allowed_worker_cores` `[{"start": {"x": 0, "y": 0}, "end": {"x": 10, "y": 9}}]`입니다.
- 세 파일은 덤프의 복사본이고 제안이 아닙니다. 이 문서 작성자가 `programs.csv`의 `attributes` 글에서 `program_config`의 열두 필드를 뽑아 세 파일(`83e77b3` 판)과 견줬고, 열쇠와 값이 모두 같았습니다(임시 확인, 커밋하지 않음). 검토 에이전트도 같은 대조를 했다고 `port/LOG.md` 19:08 항목이 적었습니다.

#### 3.3.6 정확도, JSON, 종료 코드

- 정확도(`accuracy` 402-416): 마지막 시간 측정 호출의 출력을 `to_torch`로 읽고(497), 장치를 닫은 뒤 호스트에서 계산합니다(626-629). 기준은 둘입니다.
  - `ref_bf16_operands`(주 기준): bf16으로 반올림한 피연산자의 torch fp32 행렬곱 + 바이어스.
  - `ref_fp32_originals`: fp32 원본의 torch fp32 행렬곱 + 바이어스.
- `pcc64`는 `models.demos.vggt_omega.metrics.pcc64`(float64)이고, `max_abs_err`는 float64의 max |out − ref|입니다. 기록일 뿐 문턱은 없습니다(docstring 98-100).
- JSON 스키마는 `opt0-op-bench/1`입니다(`SCHEMA` 125). 필드 묶음(docstring 81-97): `schema`, `argv`, `start`, `end`, `exit_code`, `interrupted`, `all_ok`, `status`, `fail_reasons`, `git`, `env`, `host`, `phases_s`, `device`, `shape`, `repeat`, `data`, `call`, `compute_kernel_config`, `tensors`, `program_config`(`mode`, `config_file`, `reference_file`, `constructed`, `used`, `how_obtained`, `how_obtained_note`, `cache_entries`, `auto_equals_config`), `warm`, `loadavg_before_timing`, `gpu_compute_apps_before_timing`, `timing_valid`, `times_ms`, `host_return_ms`, `min_ms`, `median_ms`, `host_return_median_ms`, `accuracy`, `checks`, `error`, `traceback`, `cleanup_errors`입니다. 장치를 연 뒤, 시간 창 루프 뒤, 끝에 씁니다(598, 491, 640).
- `compute_kernel_config`에는 요청한 값(`requested`)과 객체의 `repr`만 있습니다. `repr`는 객체 주소를 담은 글이고 필드 값을 담지 않습니다(3.4절 JSON).
- 종료 코드(docstring 102-105):
  - 0: 모든 검사 통과.
  - 1: 검사 실패(텐서 명세, A가 캐시 항목을 늘리지 않음, 시간 창 루프 안의 컴파일, auto 방식의 확인 실패).
  - 2: 거절, 장치를 열지 않음.
  - 3: `import ttnn` 뒤의 예외(열린 장치는 `finally`에서 닫음).
  - 130: 감시 타이머의 SIGINT(`interrupted: true`).
- `c2bbc14`의 종료 코드 설명은 다음이 다릅니다.
  - 1의 조건 하나가 "A가 캐시 항목을 정확히 하나 늘리지 않음"입니다.
  - 2에 `import ttnn` 전의 예외(경로, `allow_ptrace`, torch와 모델 코드 import, 2단계의 호스트 데이터)를 더합니다. 이때 보고서는 `error`, `traceback`과 함께 쓰입니다.
  - 3은 `import ttnn` 자체를 포함한 그 뒤의 예외입니다. 정확도 계산의 오류는 장치를 닫은 뒤 `accuracy.error`에 적습니다.
  - 이 갈래들의 코드는 두 판이 같습니다(`83e77b3` 557, 573, 605, 630-632줄. diff에 바뀐 줄 없음). `c2bbc14`는 docstring에 적기만 했습니다.
  - `port/LOG.md` 19:19 항목은 `try` 앞의 코드에서 예외가 나면 보고서 없이 종료 상태 1로 끝나는 가장자리를 재검토의 참고 1로 적고, 고치지 않았다고 적었습니다.

#### 3.3.7 검토(보고된 것)

`port/LOG.md` 19:08 항목(글자 그대로, 앞 두 줄):

> - 구현 에이전트의 보고(19:0x에 다시 깨운 뒤): `port/device/op_bench.py`(655줄, sha256 앞자리 `6ec005018e19e333`), `port/device/op_bench_configs/p5_auto_{1x4x689,1x1x2756,1x1x689}.json`(P-5 덤프의 `program_config`를 옮긴 것. `source`에 보고서 폴더, program_id, program_hash), `models/tests/test_op_bench_host.py`(690줄). pytest 한 프로세스 `39 passed in 11.63s`. 스키마 `opt0-op-bench/1`. 인자는 `--shape`, `--config`, `--repeat`(기본 200), `--out`.
> - 검토(별도 검증 에이전트, 보고만): 보드 실행 가능, 막힘 0. 고칠 것: (1) 사용자 설정이 멈춤을 낼 수 있다는 것을 docstring이 적지 않음, (2) 첫 호출의 캐시 항목 검사가 `>= 1`인데 `== 1`이어야 함(바이어스가 따로 더해지는 경로를 가리려고), (3) 테스트 빈 곳(장치를 연 뒤의 예외, 정확도 계산 예외, 업로드·읽기 중 SIGINT 등). 셋 다 장치로 가는 호출을 바꾸지 않습니다. 검증 쪽 pytest `39 passed in 10.90s`. 포트의 `_linear(..., fp32_out=True)`와 같은 호출인 것, 세 JSON이 `programs.csv`의 글과 필드마다 같은 것, 프로그램 캐시 키가 설정을 채운 뒤의 속성 전체로 만들어지는 것(tt-metal `matmul_device_operation.cpp` 2831~2856줄, `device_operation.hpp` 398~420줄)을 검증 에이전트가 확인했습니다.

- 정리: 막힘 0, 고칠 것 3, 호스트 테스트는 구현 쪽과 검증 쪽 모두 39개 통과로 보고됐습니다. 이 문서 작성자는 pytest를 돌리지 않았습니다.
- 고칠 것 (2)와 이 측정: 3.4절 여섯 실행 모두 A가 캐시 항목을 0에서 1로 정확히 하나 늘렸습니다(JSON `cache_entries`). 그래서 `>= 1`과 `== 1`은 이 여섯 실행의 판정에서 같은 결과를 냅니다(계산). `port/LOG.md` 19:19 항목도 같은 판단을 적었습니다.
- 고칠 것 셋은 `c2bbc14`에 반영됐고, 재검토 결과는 막힘 0, 고칠 것 0, 참고 3입니다(3.3절 머리, 보고된 것).

### 3.4 측정

#### 3.4.1 명령과 실행

조율 세션이 준 `board_run.sh` 명령 여섯(글자 그대로, `port/LOG.md` 19:26 항목 "앞 항목 정정과 보충: P-5 kernel 시간의 조건, 측정 여섯의 명령 전문"의 보충):

```
port/device/board_run.sh opt0_b1_1x4x689_auto 300 --logs port/results/OPT-0_device --owner coordinator -- port/device/op_bench.py --shape 1x4x689
port/device/board_run.sh opt0_b2_1x1x2756_auto 300 --logs port/results/OPT-0_device --owner coordinator -- port/device/op_bench.py --shape 1x1x2756
port/device/board_run.sh opt0_b3_1x1x689_auto 300 --logs port/results/OPT-0_device --owner coordinator -- port/device/op_bench.py --shape 1x1x689
port/device/board_run.sh opt0_b4_1x4x689_cfg 300 --logs port/results/OPT-0_device --owner coordinator -- port/device/op_bench.py --shape 1x4x689 --config port/device/op_bench_configs/p5_auto_1x4x689.json
port/device/board_run.sh opt0_b5_1x1x2756_cfg 300 --logs port/results/OPT-0_device --owner coordinator -- port/device/op_bench.py --shape 1x1x2756 --config port/device/op_bench_configs/p5_auto_1x1x2756.json
port/device/board_run.sh opt0_b6_1x1x689_cfg 300 --logs port/results/OPT-0_device --owner coordinator -- port/device/op_bench.py --shape 1x1x689 --config port/device/op_bench_configs/p5_auto_1x1x689.json
```

- 19:08 항목 "`op_bench.py`의 검토와 측정의 예측"은 b2~b6을 `…`로 줄여 적었고, 19:26 항목이 전문을 보충했습니다.
- 19:26 항목은 이 명령들을 한 셸에서 차례로 돌렸다고 적습니다. 각 실행 앞에 1분 부하 1 미만을 최대 10분 기다렸고, 앞의 종료 코드가 0일 때만 다음으로 갔습니다. 19:08 항목은 실행마다 한 프로세스, 한도 300초라고 적습니다. `port/results/OPT-0_device/events.log`의 `lock taken` 줄(글자 그대로)은 프로그램 부분을 담습니다:

```
2026-12-11 19:08:45 [opt0_b1_1x4x689_auto] lock taken: owner=coordinator pid=282789 start=2026-12-11T19:08:45+09:00 cmd=port/device/op_bench.py --shape 1x4x689
2026-12-11 19:08:50 [opt0_b2_1x1x2756_auto] lock taken: owner=coordinator pid=283041 start=2026-12-11T19:08:50+09:00 cmd=port/device/op_bench.py --shape 1x1x2756
2026-12-11 19:08:54 [opt0_b3_1x1x689_auto] lock taken: owner=coordinator pid=283266 start=2026-12-11T19:08:54+09:00 cmd=port/device/op_bench.py --shape 1x1x689
2026-12-11 19:08:59 [opt0_b4_1x4x689_cfg] lock taken: owner=coordinator pid=283461 start=2026-12-11T19:08:59+09:00 cmd=port/device/op_bench.py --shape 1x4x689 --config port/device/op_bench_configs/p5_auto_1x4x689.json
2026-12-11 19:09:03 [opt0_b5_1x1x2756_cfg] lock taken: owner=coordinator pid=283664 start=2026-12-11T19:09:03+09:00 cmd=port/device/op_bench.py --shape 1x1x2756 --config port/device/op_bench_configs/p5_auto_1x1x2756.json
2026-12-11 19:09:08 [opt0_b6_1x1x689_cfg] lock taken: owner=coordinator pid=283892 start=2026-12-11T19:09:08+09:00 cmd=port/device/op_bench.py --shape 1x1x689 --config port/device/op_bench_configs/p5_auto_1x1x689.json
```

| 실행 | 잠금 → 종료(`events.log`) | 프로그램 시간(`events.log`) | 종료 코드 | `all_ok` | 시작 온도, 전력(`tt-smi -s ok` 줄) | 1분 부하: 시작 / 시간 창 루프 앞 | `timing_valid` | 코드 커밋(JSON `git.head`) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `opt0_b1_1x4x689_auto` | 19:08:45 → 19:08:50 | 4초 | 0 | true | 45.4 °C, 19.0 W | 0.17 / 0.17 | true | `83e77b3` |
| `opt0_b2_1x1x2756_auto` | 19:08:50 → 19:08:54 | 4초 | 0 | true | 45.8 °C, 19.0 W | 0.24 / 0.24 | true | `83e77b3` |
| `opt0_b3_1x1x689_auto` | 19:08:54 → 19:08:59 | 4초 | 0 | true | 46.6 °C, 19.0 W | 0.22 / 0.22 | true | `83e77b3` |
| `opt0_b4_1x4x689_cfg` | 19:08:59 → 19:09:03 | 4초 | 0 | true | 46.7 °C, 20.0 W | 0.20 / 0.20 | true | `83e77b3` |
| `opt0_b5_1x1x2756_cfg` | 19:09:03 → 19:09:08 | 4초 | 0 | true | 47.2 °C, 20.0 W | 0.34 / 0.34 | true | `83e77b3` |
| `opt0_b6_1x1x689_cfg` | 19:09:08 → 19:09:12 | 4초 | 0 | true | 47.3 °C, 20.0 W | 0.34 / 0.40 | true | `83e77b3` |

- 출처: 종료 코드는 `events.log`의 `program exit rc=0`과 JSON `exit_code`이고, `all_ok`, `interrupted`(여섯 모두 false)는 JSON입니다. `events.log`에 멈춤 줄은 없습니다.
- 1분 부하는 JSON `host.loadavg_start[0]`(소수 둘째 자리로 반올림)과 `loadavg_before_timing[0]`입니다.
- `git.dirty_tracked`는 여섯 모두 ` M port/results/OPT-0_device/events.log`, ` M port/results/PUB-2.md`입니다.
- 여섯 JSON의 `device`는 모두 `arch` `Arch.BLACKHOLE`, `grid` `[11, 10]`, `l1_small_size` 65,536, `trace_region_size` 1,610,612,736입니다. `grid`는 장치를 연 뒤 `dev.compute_with_storage_grid_size()`로 읽은 값입니다(595-597).
- 여섯 실행의 로그(`opt0_b*_*.log`)에 있는 `warning` 줄은 실행마다 하나이고, 모두 메인보드 이름을 모른다는 tt-metal의 줄입니다.

#### 3.4.2 결과

계산 명령(저장소 뿌리에서 글자 그대로. 2026-12-11 19시대):

```
cd ~/tt-vggt-omega && python3 -I - <<'EOF'
import json, statistics as st
D = "port/results/OPT-0_device/opt0_"
J = {r: json.load(open(D + r + ".json")) for r in ("b1_1x4x689_auto", "b2_1x1x2756_auto", "b3_1x1x689_auto",
                                                    "b4_1x4x689_cfg", "b5_1x1x2756_cfg", "b6_1x1x689_cfg")}
for r, d in J.items():
    t = d["times_ms"]
    q = st.quantiles(t, n=20, method="inclusive")     # q[0] = 5th, q[18] = 95th percentile
    assert len(t) == d["repeat"] and d["min_ms"] == min(t) and d["median_ms"] == st.median(t)
    print(r, len(t), d["min_ms"], d["median_ms"], f"p5 {q[0]:.4f} p95 {q[18]:.4f} max {max(t)}")
P5 = {"1x4x689": 516284.125e-6, "1x1x2756": 309458.316e-6, "1x1x689": 127518.791e-6}   # ms, section 1.5 means
A = {d["shape"]: d for d in J.values() if d["program_config"]["mode"] == "auto"}
C = {d["shape"]: d for d in J.values() if d["program_config"]["mode"] == "config"}
for s, p in P5.items():
    a, c = A[s], C[s]
    print(s, f"P-5 {p:.6f} | auto min {a['min_ms']} ({a['min_ms'] - p:+.4f}) median {a['median_ms']} ({a['median_ms'] - p:+.4f})"
          f" | auto - config: median {a['median_ms'] - c['median_ms']:+.5f} min {a['min_ms'] - c['min_ms']:+.4f}")
r = lambda m: m["1x4x689"] / m["1x1x2756"]
print(f"ratio 1x4x689 / 1x1x2756: P-5 {r(P5):.4f}, auto min {r({s: d['min_ms'] for s, d in A.items()}):.4f}, "
      f"auto median {r({s: d['median_ms'] for s, d in A.items()}):.4f}")
EOF
```

출력(그대로):

```
b1_1x4x689_auto 200 0.5893 0.6481 p5 0.6100 p95 0.7002 max 0.7208
b2_1x1x2756_auto 200 0.3852 0.44175 p5 0.4094 p95 0.4779 max 0.5136
b3_1x1x689_auto 200 0.2026 0.2667 p5 0.2217 p95 0.3225 max 0.3394
b4_1x4x689_cfg 200 0.585 0.61385 p5 0.6006 p95 0.6541 max 0.6783
b5_1x1x2756_cfg 200 0.3704 0.4353 p5 0.3731 p95 0.4916 max 0.5034
b6_1x1x689_cfg 200 0.199 0.2526 p5 0.2172 p95 0.3032 max 0.388
1x4x689 P-5 0.516284 | auto min 0.5893 (+0.0730) median 0.6481 (+0.1318) | auto - config: median +0.03425 min +0.0043
1x1x2756 P-5 0.309458 | auto min 0.3852 (+0.0757) median 0.44175 (+0.1323) | auto - config: median +0.00645 min +0.0148
1x1x689 P-5 0.127519 | auto min 0.2026 (+0.0751) median 0.2667 (+0.1392) | auto - config: median +0.01410 min +0.0036
ratio 1x4x689 / 1x1x2756: P-5 1.6683, auto min 1.5299, auto median 1.4671
```

- 백분위수 5와 95, 최댓값은 이 문서 작성자가 `times_ms`에서 계산한 값입니다(`statistics.quantiles(..., n=20, method="inclusive")`의 첫째와 열아홉째 값). 도구는 이 값을 내지 않습니다.
- `min_ms`, `median_ms`, `host_return_median_ms`, 캐시 항목, 정확도 값은 JSON 필드를 그대로 읽었습니다.

시간(ms. JSON `times_ms` 200개):

| 실행 | 모양 | 방식 | `repeat` | `min_ms` | 5 백분위(계산) | `median_ms` | 95 백분위(계산) | 최댓값(계산) | `host_return_median_ms` | 호출 A의 `warm.untimed_ms[0]` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| b1 | 1x4x689 | auto | 200 | 0.5893 | 0.6100 | 0.6481 | 0.7002 | 0.7208 | 0.1491 | 6.6038 |
| b2 | 1x1x2756 | auto | 200 | 0.3852 | 0.4094 | 0.44175 | 0.4779 | 0.5136 | 0.13265 | 6.9545 |
| b3 | 1x1x689 | auto | 200 | 0.2026 | 0.2217 | 0.2667 | 0.3225 | 0.3394 | 0.1505 | 6.1926 |
| b4 | 1x4x689 | config | 200 | 0.5850 | 0.6006 | 0.61385 | 0.6541 | 0.6783 | 0.1032 | 6.1675 |
| b5 | 1x1x2756 | config | 200 | 0.3704 | 0.3731 | 0.4353 | 0.4916 | 0.5034 | 0.1338 | 6.0359 |
| b6 | 1x1x689 | config | 200 | 0.1990 | 0.2172 | 0.2526 | 0.3032 | 0.3880 | 0.13305 | 6.4521 |

program_config와 캐시:

| 실행 | 캐시 항목(앞 / A 뒤 / B 뒤 / 시간 창 루프 뒤) | `auto_equals_config` | `how_obtained` | `used`(`class` `MatmulMultiCoreReuseMultiCastProgramConfig`) |
| --- | --- | --- | --- | --- |
| b1 | 0 / 1 / 1 / 1 | true | `identified by program-cache identity` | `p5_auto_1x4x689.json`의 필드(`per_core_M` 3, `out_block_h` 3) |
| b2 | 0 / 1 / 1 / 1 | true | `identified by program-cache identity` | `p5_auto_1x1x2756.json`의 필드(`per_core_M` 9, `out_block_h` 9) |
| b3 | 0 / 1 / 1 / 1 | true | `identified by program-cache identity` | `p5_auto_1x1x689.json`의 필드(`per_core_M` 3, `out_block_h` 3) |
| b4 | 0 / 1 / 1 / 1 | true | `passed with --config` | `p5_auto_1x4x689.json`의 필드 |
| b5 | 0 / 1 / 1 / 1 | true | `passed with --config` | `p5_auto_1x1x2756.json`의 필드 |
| b6 | 0 / 1 / 1 / 1 | true | `passed with --config` | `p5_auto_1x1x689.json`의 필드 |

- 여섯 실행 모두 `used.fields`는 해당 파일의 `fields`와 같고, `constructed.fields_readback`(ttnn 객체에서 다시 읽은 값)과도 같습니다(JSON의 `==` 비교, 임시 확인).
- 여섯 실행의 `checks`는 모두 통과했습니다. auto 실행은 일곱 개(`tensor.input`, `tensor.weight`, `tensor.bias`, `tensor.output`, `program_cache.call_A_added_entry`, `program_cache.no_compile_in_timed_loop`, `program_config.identified`), config 실행은 앞의 여섯 개입니다.

정확도(JSON `accuracy`, 마지막 시간 측정 호출의 출력):

| 실행 | `ref_bf16_operands` `pcc64` | `max_abs_err` | `ref_fp32_originals` `pcc64` | `max_abs_err` |
| --- | --- | --- | --- | --- |
| b1, b2, b4, b5 | 0.9999999063 | 0.00551176 | 0.9999971516 | 0.01299822 |
| b3, b6 | 0.9999999062 | 0.00527287 | 0.9999971622 | 0.01249719 |

- 값은 소수 열째(`pcc64`)와 여덟째(`max_abs_err`) 자리로 반올림했습니다.
- `1x4x689`와 `1x1x2756`의 값이 같습니다. 두 모양은 입력 원소 수가 같습니다(4 × 689 = 2756, 계산). 같은 seed에서 같은 값이 같은 순서로 뽑힌다고 봅니다(추론, 텐서 값을 견주지 않았습니다).

텐서 명세(JSON `tensors`, 여섯 실행에서 모양마다 같음. dtype은 입력·가중치·바이어스 `DataType.BFLOAT16`, 출력 `DataType.FLOAT32`, layout은 모두 `Layout.TILE`, `memory_config`는 모두 `TensorMemoryLayout::INTERLEAVED`, `BufferType::DRAM`):

| 모양 | 입력 모양 / 패딩 | 가중치 | 바이어스 모양 / 패딩 | 출력 모양 / 패딩 |
| --- | --- | --- | --- | --- |
| 1x4x689 | [4, 689, 4096] / [4, 704, 4096] | [4096, 1024] / [4096, 1024] | [1, 1, 1024] / [1, 32, 1024] | [4, 689, 1024] / [4, 704, 1024] |
| 1x1x2756 | [1, 2756, 4096] / [1, 2784, 4096] | 같음 | 같음 | [1, 2756, 1024] / [1, 2784, 1024] |
| 1x1x689 | [1, 689, 4096] / [1, 704, 4096] | 같음 | 같음 | [1, 689, 1024] / [1, 704, 1024] |

#### 3.4.3 P-5와 나란히(자동 선택)

| 모양 | P-5 프로그램과 호출 수(1.5절) | P-5 kernel 평균 ms(1.5절) | P-5 최솟값 / 중앙값 ms(1.5절) | op_bench `min_ms` | 차(op_bench − P-5 평균) | op_bench `median_ms` | 차(op_bench − P-5 평균) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1x4x689 | t4 38(frame), 24 | 0.516284 | 0.507470 / 0.516074 | 0.5893 | +0.0730 | 0.6481 | +0.1318 |
| 1x1x2756 | t4 53(global), 19 | 0.309458 | 0.303654 / 0.306419 | 0.3852 | +0.0757 | 0.44175 | +0.1323 |
| 1x1x689 | t1 38(frame 24 + global 19), 43 | 0.127519 | 0.124556 / 0.127335 | 0.2026 | +0.0751 | 0.2667 | +0.1392 |

- P-5 값은 1.5절 표의 ns를 ms로 옮긴 것입니다(`kernel mean ns` 516,284.125, 309,458.316, 127,518.791). 과제 글의 0.310 ms는 1.5절이 적은 대로 309,458.316 ns(셋째 자리 0.309)와 다릅니다.
- 두 S = 4 모양의 비(1x4x689 ÷ 1x1x2756)는 P-5 평균 1.6683, op_bench `min_ms` 1.5299, op_bench `median_ms` 1.4671입니다(계산, 위 출력).

두 값의 정의가 다른 점(사실):

| | P-5 | op_bench |
| --- | --- | --- |
| 양 | Tracy op 보고서의 `DEVICE KERNEL DURATION [ns]`(장치 kernel 시간). 프로그램 행의 평균 | 호스트 `time.perf_counter`로 잰 두 `synchronize_device` 사이의 벽시계(t1 − t0). docstring은 "host enqueue + device + completion"이라 적음(50) |
| 표본 | marked 순전파 하나의 행: 24 / 19 / 43호출(1.5절) | 재지 않는 호출 넷 뒤 시간 측정 호출 200번 |
| 실행 | 모델 전체의 eager 순전파 안. P-5 3.1절과 5절은 Tracy 실행 t1·t4의 순전파를 eager 장치 그래프라고 적고("트레이스는 프로파일러 아래에서 재지 않았습니다"), 1.6절 표에서 38·53의 행은 `METAL TRACE ID`가 비어 있습니다 | eager, 이 op 하나만 장치에서 돎 |
| 데이터 | 체크포인트 가중치와 합성 골든 입력으로 계산된 그 순전파의 활성값(`port/device/profile_driver.py` 1줄, `KIND = "synthetic"` 86줄) | seed 0의 난수(3.3.2절) |
| 환경 | 프로파일러 켬(Tracy, `TT_METAL_PROFILER_SYNC` 1 등, P-5 5.3절), marked 순전파의 창 안에 단계 signpost | 프로파일러 없음(JSON `env`에 프로파일러 변수 없음) |

- `port/LOG.md` 14:22 항목과 19:09 항목은 P-5의 값을 "트레이스 재생 중"의 값이라고 적었습니다. 이 표는 `port/results/P-5.md` 3.1절과 5절, 그리고 덤프의 빈 `METAL TRACE ID`를 따랐습니다. `port/LOG.md` 19:26 항목 "앞 항목 정정과 보충: P-5 kernel 시간의 조건, 측정 여섯의 명령 전문"의 정정 1이 그 글을 "Tracy 아래의 eager 순전파"로 고쳤습니다.
- 두 값의 차이가 어디서 오는지는 재지 않았고, 이 문서는 해석하지 않습니다.

#### 3.4.4 auto 대 `--config`(같은 모양, 덤프 값)

| 모양 | auto `median_ms` | config `median_ms` | 차(auto − config) | auto `min_ms` | config `min_ms` | 차(auto − config) |
| --- | --- | --- | --- | --- | --- | --- |
| 1x4x689 | 0.6481 | 0.61385 | +0.03425 | 0.5893 | 0.5850 | +0.0043 |
| 1x1x2756 | 0.44175 | 0.4353 | +0.00645 | 0.3852 | 0.3704 | +0.0148 |
| 1x1x689 | 0.2667 | 0.2526 | +0.01410 | 0.2026 | 0.1990 | +0.0036 |

- 각 쌍의 두 실행 모두 `auto_equals_config`가 true입니다. 곧 두 실행에서 자동 선택과 파일의 config가 같은 프로그램 캐시 항목에 맞았습니다(3.3.4절).
- 쌍마다 한 번씩만 쟀고(실행 순서 b1 … b6, 3.4.1절), 같은 조건을 되풀이한 실행은 없습니다. 차이의 원인은 재지 않았습니다.

### 3.5 예측 대 측정

예측은 조율 세션이 측정 전에 `port/LOG.md` 19:08 항목에 적은 것입니다(설계 에이전트의 값, 모두 추론). 측정은 이 문서 작성자가 여섯 JSON과 `events.log`에서 읽은 값입니다(3.4절).

| # | 예측 | 측정 | 맞음 |
| --- | --- | --- | --- |
| M1 | `1x4x689` auto `median_ms` 0.60 ms(0.56~0.70) | 0.6481 | 맞음(범위 안) |
| M2 | `1x1x2756` auto `median_ms` 0.40 ms(0.35~0.50) | 0.44175 | 맞음(범위 안) |
| M3 | `1x1x689` auto `median_ms` 0.21 ms(0.17~0.30) | 0.2667 | 맞음(범위 안) |
| M4 | M1 / M2의 비 1.5(1.3~1.7) | 1.4671 | 맞음(범위 안) |
| M5 | `--config`(덤프 값) 대 auto의 `median_ms` 차, 모양마다 0.03 ms 이내 | 0.03425 / 0.00645 / 0.01410 ms(1x4x689 / 1x1x2756 / 1x1x689) | 일부 아님: 1x4x689의 0.03425 ms가 0.03 ms를 넘습니다. 다른 두 모양은 맞음 |
| M6 | 첫 호출(A)이 늘리는 캐시 항목 정확히 1 | 여섯 실행 모두 0 → 1 | 맞음 |
| M7 | auto = 덤프 값(`auto_equals_config`), 세 모양 모두 true | auto 세 실행 true(config 세 실행도 true) | 맞음 |
| M8 | `pcc64`(bf16 피연산자 기준) 0.999999 초과 | 0.9999999062~0.9999999063 | 맞음 |
| M9 | 실행마다 시간과 종료 코드 30~70초, 0, 멈춤 없음 | 여섯 모두 4초, 종료 코드 0, 멈춤 없음 | 일부 아님: 시간(4초)이 30~70초 밖입니다. 종료 코드와 멈춤 없음은 맞음 |

- `port/LOG.md` 19:09 항목의 판정과 견줌: M1~M4, M6~M8은 같습니다. M5는 LOG가 "한 곳 빗나감", M9는 "빗나감"이라 적었고, 이 표는 같은 사실을 "일부 아님"으로 나눠 적었습니다. 판정이 갈리는 곳은 없습니다.
- LOG 19:09 항목의 표에서 네 값은 JSON 값을 소수 넷째 자리로 줄인 것입니다. `median_ms` 둘(b2 0.4417, b4 0.6139; JSON 0.44175, 0.61385)과 `host_return_median_ms` 둘(b2 0.1326, b6 0.1331; JSON 0.13265, 0.13305)입니다.
- LOG 19:09 항목의 "시작 전 1분 부하 0.17~0.34"는 JSON `host.loadavg_start[0]`의 범위와 같습니다. 시간 창 루프 앞의 `loadavg_before_timing[0]`은 0.17~0.40입니다(b6 0.40).
- 이 두 가지는 `port/LOG.md` 19:26 항목 "앞 항목 정정과 보충: P-5 kernel 시간의 조건, 측정 여섯의 명령 전문"의 정정 2가 고쳤습니다. 정정 2는 줄인 값 넷을 "`median_ms` 가운데 넷"이라고 적었는데, 표에서 줄인 `median_ms`는 둘이고 나머지 둘은 `host_return_median_ms`입니다.
- M5와 M9가 빗나간 원인은 재지 않았습니다.

## 4. 재지 않은 것과 하지 않은 것

### 4.1 재지 않은 것

- 자동 선택 값 말고 다른 program_config는 장치에서 한 번도 돌리지 않았습니다. `--config` 세 실행(b4~b6)도 P-5 덤프의 자동 선택 값을 옮긴 파일을 썼습니다(3.3.5절). 설정을 정하는 것은 사용자의 몫입니다(`port/LOG.md` 14:22 지시의 배경).
- 주입 통로(`program_configs`)에 None이 아닌 항목을 넣은 보드 실행은 없습니다. 항목이 config로 넘어가고 트레이스에 구워지는 것은 호스트 테스트(가짜 ttnn)로만 고정했습니다(3.1절).
- 추가 전후 비교(3.2절)는 S = 1, 4와 합성, 실제(`desert_road`) 입력만입니다. S = 2, 3과 `real_tabletop`은 돌리지 않았습니다. 지시가 "S=1, 4 출력 4종"을 말했습니다.
- 추가 전후 비교에서 해시로 견준 것은 eager 기준 출력과 트레이스의 첫 시간 측정 출력뿐입니다. 나머지 두 시간 측정 출력은 드라이버의 `torch.equal` 검사(`repeat_identical`)로만 견줬습니다(3.2.6절).
- op_bench는 fc2 하나와 세 모양만 잽니다. backbone의 `1x4x677`(P-5 t4 16)과 register의 모양(t4 72 `1x1x68`, t1 53 `1x1x17`)은 재지 않았습니다. `--shape`의 세 값은 지시가 정했습니다.
- 단독 op의 장치 kernel 시간(Tracy)은 재지 않았습니다. op_bench는 호스트 벽시계만 냅니다. 그래서 P-5 값과 같은 양을 견준 표는 없습니다(3.4.3절).
- 단독 op의 RISC별 시간(BRISC, NCRISC, TRISC0~2)은 재지 않았습니다. RISC별 시간은 P-5 모델 실행의 것만 있습니다(1.3절, 1.6절).
- 단독 op를 트레이스로 캡처해 재생한 시간은 재지 않았습니다. op_bench는 eager입니다.
- op_bench 시간의 되풀이성은 재지 않았습니다. 모양과 방식마다 한 번(200회 호출)씩 쟀고, 같은 조건의 둘째 실행은 없습니다.
- 측정 뒤에 고친 판(`c2bbc14`)으로는 보드 측정을 되풀이하지 않았습니다. 3.4절의 값은 `83e77b3`의 판으로 잰 것이고, 여섯 JSON의 검사 이름은 옛 이름입니다(3.3절 머리). `port/LOG.md` 19:19 항목은 장치로 가는 호출이 `83e77b3`과 같다는 것과 고친 판으로 다시 재지 않았다는 것을 적습니다.
- op_bench는 체크포인트 가중치와 실제 활성값이 아니라 seed를 고정한 난수로 잽니다(3.3.2절). 포트의 실제 값으로 단독 op를 잰 실행은 없습니다.
- op_bench의 입력은 호스트에서 올린 텐서입니다. 포트에서처럼 `ttnn.gelu`가 장치에서 만든 텐서를 입력으로 잰 실행은 없습니다. 기록된 텐서 명세는 덤프와 같습니다(3.3.1절).
- op_bench가 장치에 올리는 텐서는 입력, 가중치, 바이어스와 호출의 출력뿐입니다(`op_bench.py` 437-439, 454-455, 480). 모델 가중치와 트레이스가 올라 있는 포트 실행과 같은 L1·DRAM 상태에서 잰 단독 op 시간은 없습니다. 장치는 포트와 같은 `l1_small_size`, `trace_region_size`로 열었습니다(3.3.1절).
- M5(1x4x689의 auto 대 config 차)와 M9(실행 시간)의 예측이 빗나간 원인은 재지 않았습니다.
- 두 fc2 프로그램(frame 88코어, global 110코어)의 시간 차이는 분석하지 않았고, program_config 값을 제안하지 않았습니다. 이것은 사용자의 몫입니다(지시).
- 자동 선택된 config는 프로그램 캐시 동일성으로 덤프 값과 같다는 것을 확인했을 뿐, 장치나 ttnn에서 꺼내지 않았습니다(3.3.4절).
- 2절의 실행 시 값 `max_l1_space`는 어느 도구도 읽지 않았습니다(2.5절 추론 2). 장치 격자는 2절에서 추론이었습니다(2.5절 추론 1). op_bench JSON `device.grid`는 op_bench 프로세스가 장치를 연 뒤 `compute_with_storage_grid_size()`로 읽은 `[11, 10]`이고(3.4.1절), 3.2절 e2e JSON의 `device.grid`도 `[11, 10]`입니다. 둘 다 그 프로세스에서 읽은 값입니다. P-5 실행의 격자는 덤프의 `compute_with_storage_grid_size=11-10`으로만 보입니다(2.5절 추론 1).
- op_bench가 장치에 넘긴 `compute_kernel_config`의 값은 다시 읽지 않았습니다. JSON에는 요청한 값과 객체의 `repr`만 있습니다(3.3.6절). 포트와 같은 호출이라는 것은 호스트 테스트 T6가 고정합니다.
- 커널(reader, writer, compute)이 배치와 남는 타일을 어떻게 다루는지는 읽지 않았습니다(2.5절 8번).
- 1절의 코어별 kernel 시간, CB 대기, DISPATCH, NOC·DRAM·ETH 사용률 열은 CSV에서 비어 있어 적지 못했습니다(1.9절). 입력의 자세한 memory_config는 CSV에 없습니다(1.9절).
- 이 문서 작성자는 이 문서를 쓰면서 pytest를 돌리지 않았습니다. 호스트 테스트의 통과는 `port/LOG.md`가 적은 에이전트들의 보고입니다(3.1절, 3.3.7절).

### 4.2 지시와 이 문서의 대조

지시(`port/LOG.md` 14:22 항목)의 항목마다 이 문서에서 다룬 곳과 빈 곳:

| 지시 항목 | 이 문서 | 빈 곳 |
| --- | --- | --- |
| 1. `ops_marked.csv`(t4, t1)에서 fc2 두 프로그램과 참고로 fc1, qkv, proj의 행을 뽑음 | 1.5, 1.7, 1.8절 | 없음 |
| 1. 프로그램마다 ATTRIBUTES 전문, 입력·출력의 모양과 메모리 배치, CORE COUNT, kernel 최솟값·중앙값·최댓값 | 1.7, 1.8절 | 입력의 메모리 배치는 CSV의 `DEV_1_DRAM_INTERLEAVED` 글뿐입니다(1.9절) |
| 1. RISC별 시간 열이 있으면 적고 없으면 없다고 적음 | 1.3, 1.6, 1.7, 1.8절 | ERISC 열은 비어 있습니다 |
| 1. 두 fc2의 필드를 나란히 놓은 표, 다른 필드 표시 | 1.6절 | 표는 도구가 고른 여섯 묶음이고, `ops_marked.csv`의 26열은 빠졌습니다(1.6절) |
| 2. `matmul_program_config.cpp`에서 두 모양이 타는 분기, 줄 번호, 사실과 추론 구분 | 2절 | 실행 시 값(격자, `max_l1_space`)은 장치에서 읽지 않았습니다. 커널 코드는 읽지 않았습니다(2.5절) |
| 3. fc2 한 op만 장치에서, 입력 모양·dtype·compute_kernel_config를 포트와 같게 | 3.3.1, 3.4절 | 데이터는 난수이고, 입력은 호스트에서 올린 텐서입니다(4.1절) |
| 3. 인자 `--shape`, `--config`, `--repeat` | 3.3.2절 | 없음(`--out`이 더 있음) |
| 3. 출력: 호출당 시간(앞뒤 `synchronize_device`, 최솟값·중앙값) | 3.3.3, 3.4.2절 | 없음 |
| 3. 출력: 실제로 쓰인 program_config | 3.3.4, 3.4.2절 | auto 방식에서는 덤프 후보와 같다는 확인입니다. 값을 꺼내지 않습니다 |
| 3. 출력: torch fp32 대비 float64 PCC와 최대 절대 오차 | 3.3.6, 3.4.2절 | 없음(기준 둘) |
| 3. 포트 클래스에 호출 지점별 program_config 주입 통로, 기본값 None | 3.1절 | 통로는 `(stage, "fc2", S)` 단위입니다. 블록별, qkv·proj·fc1, register 단계는 없습니다(설계 선택, `port/LOG.md` 14:43 항목) |
| 3. None이면 비트 단위로 같아야 함, S = 1, 4 출력 4종이 추가 전과 같은지 확인 | 3.2절 | S = 2, 3, `real_tabletop`은 돌리지 않았습니다 |
| 3. 자동 선택으로 두 모양을 재어 P-5의 0.516, 0.310 ms와 비교 | 3.4.3절 | 두 값은 정의가 다른 양입니다. 같은 양(단독 op의 장치 kernel 시간)은 재지 않았습니다 |
| 규칙: 보드는 `BOARD.lock`과 `board_run.sh`를 거침 | 3.2.2, 3.4.1절 | 없음. 아홉 실행 모두 `events.log`에 `lock taken` 줄이 있습니다 |
| 규칙: `~/tt-metal`, `~/tt-vggt`를 고치지 않음 | 2.1절(`status` 빈 출력)과 4.3절 | 이 문서 작업에서는 둘을 읽기만 했습니다. 2.1절의 `status`는 `~/tt-metal`의 인용한 17개 파일만 덮습니다. 두 트리 전체에는 이 작업 전부터 있던 커밋하지 않은 수정이 있습니다(4.3절) |
| 규칙: 멈춤이 나면 중단하고 보고 | 3.2.2, 3.4.1절, 4.3절 | 아홉 보드 실행에서 장치 멈춤은 없었습니다. 예산 150% 초과에 따른 멈춤과 재개는 `port/LOG.md` 19:00, 19:01 항목에 있습니다(4.3절) |
| 출력: `OPT-0.md`(표, 명령 그대로, 재지 않은 것) | 이 문서 | 1.1절의 처음 덤프 사슬은 원문을 찾지 못해 다시 돌린 명령을 적었습니다. 여섯 op_bench 실행의 `board_run.sh` 명령 전문은 `port/LOG.md` 19:26 항목에 보충되어 3.4.1절에 옮겼습니다 |

### 4.3 일정과 두 트리의 상태

- 예산: 지시의 예산은 3시간이고 시계는 14:19부터입니다(`port/LOG.md` "14:22 OPT-0: 사용자 지시 (예산 3시간, 시계 14:19부터)").
- 멈춤: `port/LOG.md` 19:00 항목 "고친 뒤 실행의 결과, 그리고 예산 150% 초과로 멈춤"은 이렇게 적습니다(글자 그대로): "시계 14:19에 시작한 3시간 예산의 150%는 18:49이고, 이 항목을 쓰는 지금은 그 뒤입니다. 15:11 뒤로 조율 세션은 `op_bench.py` 구현 에이전트의 보고를 기다리기만 했고, 그 보고는 오지 않았습니다. 사용자가 18:59에 상태를 물어 확인했습니다."
- 재개: `port/LOG.md` 19:01 항목 "사용자 답 (이어서 진행)"의 사용자 답(글자 그대로): "이어서 해야지. 필요없으면 sigterm해도되지". 같은 항목은 조율 세션이 남아 있던 기다리기 셸에 SIGTERM을 보냈고, 남은 3번을 이어 갔다고 적습니다.
- 그 뒤의 일(op_bench 측정, 측정 뒤 수정, 이 문서의 3.3~4절, 검증 B차)은 모두 18:49 뒤입니다(`port/LOG.md` 19:08~19:26 항목, 이 문서의 시각).
- `~/tt-metal`과 `~/tt-vggt`: 이 문서 작성자가 `git --no-optional-locks status --porcelain`으로 두 트리 전체를 보았습니다(2026-12-11 19시대, 검증 B차 N5 뒤). HEAD는 `8b98410e730`과 `51e97e7`이고, 작업 시작 때 `port/LOG.md` 14:22 항목이 적은 값과 같습니다.
  - `~/tt-metal`에는 고친 추적 파일 셋과 추적되지 않는 항목 일곱이 있습니다. 모두 `tt_metal/programming_examples/` 아래이거나 트리 뿌리의 파일입니다. 2.1절의 17개 파일은 그 가운데 없습니다.
  - `~/tt-vggt`에는 고친 추적 파일 여섯과 추적되지 않는 파일 둘이 있습니다.
  - 이 항목들의 수정 시각(mtime)은 가장 늦은 것이 2026-11-29 04:33이고, 이 작업의 시작(2026-12-11 14:19)보다 앞섭니다.
  - 그래서 이 작업이 두 트리를 고치지 않았다는 근거는 수정 시각과 HEAD이고, 2.1절의 `status`는 17개 파일에 대한 근거입니다.

### 4.4 이 문서의 상태

- 1절과 2절: 검증 A차(`port/results/OPT-0_verify.md` `## A차: 1절과 2절`)를 거쳤습니다. A차 뒤의 수정이 있었습니다. 고칠 것 F1과 참고 N1, N3, N4, N5, N8의 반영, N2, N6, N7의 한 줄, 1.4절의 줄 번호 커밋, 2.1절의 HEAD 변경입니다. 이 수정은 검증 B차(`## B차: 1·2절의 수정분, 3절, 4절`)가 확인했습니다.
- 3절(3.1~3.5)과 4절: 검증 B차를 거쳤습니다. 결과는 막힘 0, 고칠 것 1, 참고 10, 숫자 불일치 0입니다. B차는 3.3절의 `c2bbc14` 부분과 `port/LOG.md` 19:19, 19:26 항목의 인용도 보았습니다.
- B차 뒤의 수정(이번 판)은 다음과 같습니다.
  - F1: 1.1절의 출력을 19:41에 다시 돌린 것으로 바꾸고, `grep` 두 줄의 순서에 대한 설명을 더했습니다.
  - N1: 1.6절에서 표에 없는 26열을 38과 53에서 견준 결과를 다시 적었습니다(다른 열 다섯).
  - N2: 3.3절 머리에 `--numstat`의 줄 수를 적었습니다.
  - N3: 3.3.3절의 줄 범위를 460-467로 고쳤습니다.
  - N4: 3.3.5절에 키워드 표의 출처와 바인딩 대조를 더했습니다.
  - N5: 4.2절의 행을 고치고, 4.3절에 두 트리의 상태를 더했습니다.
  - N8: 4.2절의 행을 고치고, 4.3절에 일정을 더했습니다. 앞 판의 4.3절(이 상태 절)은 4.4절이 되었습니다.
  - N9: 3.1절에 테스트 개수의 출처를 한 줄 더했습니다.
  - 맨 위 상태 단락과 이 4.4절을 고쳤습니다.
- B차 뒤의 수정은 검증 C차(`port/results/OPT-0_verify.md`의 `## C차: B차 뒤의 수정분`)가 확인했습니다. 결과는 막힘 0, 고칠 것 0, 참고 2입니다. 이 문장을 두 곳(문서 머리와 4.4절)에 적은 것이 C차 뒤 이 문서의 유일한 수정입니다(`port/CONTEX.md` 10절).
- B차의 N6(3.1절 사용법 문장, 경계)과 N7(실행 로그의 메인보드 이름 줄, 문서 밖)에 따라 바꾼 곳은 없습니다.
