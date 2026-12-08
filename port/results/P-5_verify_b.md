# P-5 결과 문서 검증 (후반: 6, 7, 3, 4, 9~12절과 문서 전체의 해석 검사)

검증일: 2026-12-09. 대상: `port/results/P-5.md`(1601줄, 작업 트리 판). 검증자는 문서를 쓰지 않았습니다. 호스트에서만 읽고 계산했습니다(보드, `tt-smi`, GPU, pytest 없음. 문서, 소스, `port/profile/` 수정 없음). 계산은 제 스크립트가 원자료 JSON·CSV를 직접 읽어 했고 `profile_summary.py`의 출력은 비교 기준으로 쓰지 않았습니다. 스크래치 파일은 `/tmp/claude-1000/s/883963389314/scratchpad/p5_verify_b/`에 있습니다.

## 결과 요약

- 막힘 0건, 고칠 것 2건, 참고 6건.
- 판정: 6절(3090 표, 비), 7절(SDPA), 3.6절의 숫자와 3·4절의 표 옮김은 원자료와 모두 일치합니다. 병목 해석, 원인 설명, 최적화 제안은 문서 전체에서 찾지 못했습니다. 고칠 것 두 건(표 생성기 판 해시, 4.3절 열 이름)을 고치면 통과로 봅니다.
- 다시 계산한 수: 약 970개. 어긋난 것 0개(7절 PCC 차이 17칸은 음수 부호가 `−`(문서)와 `-`(제 출력)로 달랐을 뿐 값은 같습니다).

## 막힘

없음.

## 고칠 것

**1. 표 생성기 판 해시가 지금 파일과 다릅니다(문서 91, 337, 1560줄, 10절).**
- 문서: `port/device/profile_report.py`의 sha256 `64a2d303cfea6b9c`, 76,574 바이트(91줄), 스키마 `p5-report/2`. `port/results/P-5_tools_verify_report.md`도 같은 해시(1409줄)를 검증했다고 적습니다.
- 확인: 지금 파일은 sha256 `86389452b883fae5`, 1439줄, 78,949 바이트, 수정 시각 00:15:43입니다. 표 파일(`report.json` 00:03, 00:04)과 문서(00:11)보다 늦습니다. 즉 문서에 옮긴 표는 이전 판이 만든 것입니다.
- 영향 확인: 지금 판으로 S = 1을 `build`로 다시 만들어(`--out`은 스크래치) 비교했습니다. `programs.csv`는 바이트까지 같습니다. `report.json`의 수는 모두 같고 `table_stage_kind_notes` 키 하나만 늘었습니다. 마크다운 표의 수도 같고 글만 다릅니다: 머리 칸의 "(계산값)" 표시를 도구가 직접 붙이는 열이 늘었고, "Shape statuses" 정의 블록이 `table_stage_kind.md`·`shape_check.md`에 들어왔고, `share %` 줄 끝의 빈 칸이 하나 늘었습니다. `ops_marked.csv`의 `not_modelled` 행의 사유 글이 바뀌었습니다. S = 4는 돌리지 않았습니다.
- 고칠 방법: 문서가 어느 판의 산출물인지 한 가지로 정하십시오. (가) 지금 판으로 두 보고서를 다시 만들고 해시, 크기, 테스트 수(문서 1560줄 "35개". 지금 테스트 파일은 `fe969365d2ffca40`, 36,606 바이트)를 갱신하거나, (나) 옛 판의 해시를 그대로 두고 "지금 작업 트리의 도구는 이후에 바뀜"이라고 사실로 적으십시오. 어느 쪽이든 `P-5_tools_verify_report.md`가 본 판과 문서의 판이 같은지 맞춰야 합니다.

**2. 4.3절 프로그램별 열 이름이 `programs.csv`와 다릅니다(문서 951줄).**
- 문서: "`macs`, `bias_adds`, `in_bytes`, `out_bytes`, `bytes_moved`(각각 `_csv`, `_padded`, `_padded_csv`)".
- 확인: `programs.csv` 머리에서 `bias_adds`는 `bias_adds`, `bias_adds_csv` 둘뿐이고 `_padded`, `_padded_csv`가 없습니다. 코드도 같습니다(`profile_report.py` `computed()`: `bias_adds`는 `variant == "logical"`에서만 채움). 나머지 넷(`macs`, `in_bytes`, `out_bytes`, `bytes_moved`)은 세 접미사가 모두 있습니다.
- 바로잡기: `bias_adds`는 `_csv`만 있다고 적으십시오.

## 참고

**1. 6.1절 표의 "같음(exactly)"은 단계 경계가 같다는 뜻이고 계산 내용이 같다는 뜻이 아닙니다(문서 1066~1069줄, 1063줄 열 이름).** 마지막 열 "내용이 다른 곳"은 근사 줄에만 채워져 있고 같음 줄은 비었습니다. 업스트림 어텐션은 `torch.nn.functional.scaled_dot_product_attention`(`vggt-omega/vggt_omega/models/layers/attention.py` 137, 180줄)이고 보드 기본 경로는 `attn=matmul`의 `_attention`입니다(`ttnn_vggt_omega.py` 595줄~). 3090 모드(autocast bf16 또는 fp32)와 보드의 dtype 구성도 같지 않습니다. 이것은 사실이므로 한 줄로 "같음 = 경계가 같음, 연산 구현·dtype은 같지 않음"이라고 적어 두면 독자가 비를 읽을 때 오해하지 않습니다. 지금 표에 †가 없는 비는 이 줄 때문에 같은 내용의 비교로 읽힐 수 있습니다. 두 쪽의 동기화 비용 줄(`sync_overhead_ms`, `hook_overhead_ms`)은 표 아래에 있어 요구는 충족합니다.

**2. 6.1절 1076줄의 RoPE 문장.** "백본 RoPE … 블록 호출 밖"은 맞습니다(`vision_transformer.py` 240줄: `rope_embed(H, W)`가 블록 호출 밖에서 블록마다 불립니다). 다만 RoPE를 적용하는 곱셈은 블록 호출 안(`frame`, `backbone` 범주)에 있고 `other`로 가는 것은 사인·코사인 표를 만드는 호출입니다. "표 만들기만 `other`, 적용은 범주 안"이라고 구분해 적으면 정확합니다. 보드 쪽 대응을 대조하지 않았다는 문장은 사실이고 그대로 두어도 됩니다.

**3. 도구 읽기에서 확인한 것(문제 없음).** `bench_3090_stages.py`(커밋 `c23b0b6`, sha256 `71ac241f5bcd0349…`, 두 JSON의 `meta.script.sha256`과 같음): 두 모드는 `eg.set_mode`를 불러 씁니다(`extract_golden.py` 95~105줄: shipped = `model.autocast=True`+프로세스 기본 TF32, fp32 = `autocast=False`+TF32 끔). 업스트림 기본값은 `autocast=True`입니다(`vggt_omega.py` 28줄). 입력은 `golden/synthetic/S{S}/fp32.pt`이고 JSON `input.equal_to_recipe`가 여덟 경우 모두 참, 모양 `[1, S, 3, 336, 512]`입니다. 사전 훅과 사후 훅 모두 `torch.cuda.synchronize()` 다음에 `perf_counter()`를 읽습니다(`StageTimer._pre`, `_post`). 최상위 호출만 잽니다(`stack`이 비어 있지 않으면 `nested`로만 셈. 모든 경우 `nested_calls_per_forward`가 0). 범주 모듈은 백본 24블록(`aggregator.patch_embed.blocks.i`), 프레임 24, 전역 19와 레지스터 5(`inter_frame_attention_types`로 갈림), `camera_head`, `dense_head`, 맞습니다. `other = 총합 − 범주 합`(`breakdown_ms`), 모든 경우에서 제가 다시 계산해 일치했습니다. 줄 번호 인용(84-98, 186-191, 194-202, 225-236, 239-244, 338, 머리말 40-49)이 맞고, 업스트림 인용도 맞습니다(`aggregator.py` 122-123 정규화, 164 캐시 이어붙이기, 204-214·219-233 레지스터 모으기·흩기, `vision_transformer.py` 220-227·240, `dense_head.py` 84-85·142-143·146-150, `camera_head.py`의 활성화는 `forward` 마지막 줄). 대응 표시(patch_embed·register·camera·dense 근사, backbone·final_ln·frame·global 같음, other 다름)와 보드 쪽 사실(`_finish`에서 카메라 활성화, `finish_dense`에서 pixel_shuffle·exp, `_dense_heads`가 프레임마다 `_dense_head` 호출, `host_embed` = 정규화+패치 임베딩+토큰 이어붙이기)도 코드와 맞습니다. 레지스터 단계 안에 행 모으기·흩기가 들어 있다는 문장은 사용자 단계 1 모듈(`stage1.register_stage`)을 열어 확인하지 않았습니다.

**4. 7.1절 줄 인용.** `knob_refusal`은 163줄에서 시작하고(문서의 169-175는 본문 일부), `fused_env`는 157줄에서 시작합니다. 문서의 "`:157-160`, `:169-175`"는 검토 파일(`P-5_tools_verify_attn.md`)을 옮긴 것이고 내용상 틀리지 않습니다. 포트 구성 `:894`는 맞습니다.

**5. 3.5절 쌍 표.** 문서는 (단계, 계열) 쌍 가운데 CSV 행 ≠ 그래프 launch인 네 쌍만 옮기고(645~657줄) 전체 70·73쌍 표는 `shape_check.md`에 둡니다. 문서가 그렇게 밝히고 있고 66/70, 69/73이라는 수는 `report.json` `shape_check.pairing`과 같습니다. 그대로 두어도 됩니다.

**6. 검증란.** 1599~1601줄 "아직 검증받지 않았습니다"는 이 검증과 다른 검증자의 파일이 들어오면 갱신하십시오.

## 항목별 확인

### 6절

- 원자료 `bench_3090_stages_run2.json`(sha256 `4d10f764bd51e9ab`)과 `run1.json`(`35d78b8a9500079d`)의 해시, `meta`(인자, 예열, 시작·끝, `git_head`, 부하, GPU 스냅샷, `calls_ok`), 경우마다의 부하 범위(1.02~1.05, 1.67~1.82)가 6.2절 조건 표와 같습니다.
- 2회차·1회차의 네 표(모드 × 회차 × S 1~4): 범주 8줄, `other`, 훅 넣은 합 최솟값·최대, 훅 없는 최솟값·중앙값·최대, `hook_overhead_ms`, 오버헤드 %, 부하 시작 → 끝을 모두 JSON에서 다시 계산해 비교했습니다. 336칸, 어긋남 0. 중앙값은 `statistics.median`과도 같습니다.
- 실행 순서 표 16줄(`unhooked_total_ms.all`, `hooked_total_ms.all`, 마지막 − 첫째, `min_run_index`): 어긋남 0.
- 비 표: b2 ÷ 2회차 두 모드(11칸 × 4 × 2 + 참고 두 줄) 그리고 b1 ÷ 1회차 두 모드를 `eager[*].breakdown_ms`, `decomp_min.host_embed_ms`, `e2e_ms`, `decomp_min.execute_ms`, `eager_ms`와 3090 `min_run_breakdown_ms`, `unhooked_total_ms.min`으로 다시 계산했습니다. 반올림 전 값 사용, 4자리 일치, 어긋남 0. `sync_overhead_ms`, `hook_overhead_ms` 줄도 맞습니다. 근사·다름 줄은 모두 †가 붙어 있고 같음 줄에는 없습니다(문서 1229줄의 규칙과 같음).
- 8.2절 G1(기준 대비 %, `golden/bench/latency_3090.json`), G3~G5(범위와의 차), G6(b1 ÷ 2회차: 2.2958, 2.0847, 3.7105, 3.6708)도 맞습니다.

### 7절

- `p5_s1_sdpa.json`과 b2, `p4_e5_all.json`에서 7.3절 열 개 줄, 차이·비 여섯 줄(`e2e_ms`, `execute`, `eager_ms`의 차와 비), 7.4절 PCC 16칸의 `pcc64`·`pcc`·e5 `pcc64`·차이·`mandatory_ok`·`target_pcc64`·`target_ok`·`case_target_pcc64`와 네 개의 4종 최솟값 줄, 7.5절 검사 열, 7.6절 단계 표 여섯 줄(9줄 합, `min(instr_total_all)`, `eager_ms`, `sync_overhead_ms`)을 다시 계산했습니다. 어긋남 0(앞에서 말한 부호 표기 차이 제외). `cross_s`, `cross_pairs`(`skipped`와 사유), `knobs`(나머지가 b1과 같고 `attn`만 `sdpa`), `attn_arg`, `exit_code` 0, `all_ok`, `runs`/`instr`/`decomp` 3/3/3, 부하 범위도 맞습니다. 실행 시각은 `events.log`의 `program exit … after 42s`(23:57:15)와 같습니다.
- 코드 사실: `ATTN = ("matmul", "sdpa")` 57줄, `fused_option("ATTN", "matmul", …)` 71줄, `UNPORTED_KNOB_DEFAULTS` 130~136줄에 `attn` 없음, 거부 179~183줄, `SDPAProgramConfig` 211~215줄, `_attention`의 sdpa 분기 616~623줄, `transpose_k_heads` 602~603줄, 포트 클래스 sha256 `663f56ddf4b4712e…`, 모두 맞습니다.
- 기본값 불변: `git diff 86bf302 HEAD -- models/demos/vggt_omega/tt/`는 0줄입니다. `37438cc`의 드라이버는 `--attn` 기본 `matmul`, `fused_env("matmul") == {}`, 포트 구성 `FusedConfig(fused_env(args.attn))`(894줄), `knob_refusal`이 `FusedConfig({})`를 고정값과 대조합니다. 드라이버 sha256 `a3b7ebe8abe44d32`는 `git show 37438cc:…`의 해시와 같다고 문서가 적었고, 현재 `HEAD`의 파일도 `37438cc` 이후 바뀌지 않았습니다(`git diff 37438cc HEAD --stat` 빈 출력).

### 3, 4절

- 옮김 충실도: S = 1·4 각각 `table_stage_kind.md`(70줄), `table_top20.md`(26줄), `shape_check.md`의 모든 표를 문서 해당 구간의 줄과 칸 단위로 대조했습니다(머리의 "(계산값)" 표시 차이는 무시). 빠진 줄 0. `shape_check.md`의 (단계, 계열) 쌍 전체 표만 문서가 일부(네 줄)만 옮겼고 이는 참고 5입니다.
- 3.2절 상위 20 프로그램(`#`, `program_id`, OP CODE, op 종류, 호출 수, kernel 합, 평균, 코어 수): `programs.csv`를 `kernel_ns_sum` 내림차순으로 정렬한 것과 S = 1·4 40줄 모두 일치합니다. 총 프로그램 수 218, 247, 총 kernel 100.394, 457.032 ms도 맞습니다.
- 3.6절: 단계 표 두 개(각 10줄: op 행 수, kernel 합, b2 `breakdown_ms`, 비, 차), 순전파별 표(kernel 합, FW 합, `eager_ms`, 비)와 b1·b2 비를 `report.json`과 t1·t4·b1·b2 JSON에서 다시 계산해 어긋남 0.
- 본문 수: 3.1절 요약 표(상태별 행 수 1585/332/5/114/0/8, 2032/504/20/366/0/32, 필드 `layout` 12·`shape` 320 또는 492, 8.2절 T8의 66/70·69/73)가 `report.json`과 같습니다. 문서의 "배치"는 `layout`을 가리킵니다.
- 4.1절 식과 코드: 원소 수 W·Z·Y·X, dtype별 바이트(BFLOAT8_B 1088/1024, BFLOAT4_B 576/1024 포함), A·B 판독과 `transpose_a/b`, 배치 = bc(W)·bc(Z), 곱셈·덧셈 = batch·M·K·N, 바이어스는 곱셈·덧셈에서 빼고 `bias_adds = batch·M·N`(논리 모양만), 입력 바이트는 입력 전부(바이어스 포함)의 합, 이동 바이트는 출력만의 합(쓰는 쪽), 논리/패딩 둘 다, 모양 출처는 짝지은 행(`confirmed`, `mismatch`)은 그래프 값이고 나머지는 CSV, `_csv` 열 병행: 모두 `FORMULAS`와 `computed()`가 구현한 대로입니다. 계산값 열 머리에는 "(계산값)" 표시가 있고(4.2절 `--mark-from` 사용), 3.4절 표 2의 계산 열도 같습니다. 사용자의 두 주의(모양은 그래프와 대조, RISC별 열은 unpack/math/pack 분해가 아님)는 3.1절 342줄, 3.5절 579~585줄에 그대로 지켜져 있고 `report.json`의 `per_risc_columns_dropped`가 있습니다.
- 확인하지 못한 것: `table_top20`, `table_stage_kind`의 계산 열 수치 자체는 다른 검증자의 일입니다(이 검증에서는 문서 = 생성 파일만 확인).

### 9~12절

- 9절 한계는 사실로만 적혀 있고, 제가 본 다른 한계(위 참고 1의 계산 내용 차이)를 빼면 빠진 것이 없습니다. 재지 않은 원인은 모두 "원인은 재지 않았습니다"로 적혀 있습니다.
- 10절 명령 가운데 두 개를 돌렸습니다: `profile_summary.py ratio b2=… G2`는 6.3절 표와 같은 출력(4자리까지)을 냅니다. `profile_summary.py gpu G2`는 6.2절 표의 머리와 첫 줄과 같습니다. 해시, 경로는 맞습니다(도구 해시는 고칠 것 1).
- 11절 시각: 보드 실행 여섯의 `lock taken`~`program exit`(b1 23:06:30~23:07:14, b2 23:36:08~23:37:02, t1 23:49:09, t4 23:53:30~23:55:22, sdpa 23:56:32~23:57:15)이 `events.log`와 같고, 프로그램 시간 합 44+67+54+142+112+42 = 461초가 맞고, 시계 시작 23:01과 150% 시각 05:01도 맞습니다. 3090 1·2회차 시각은 JSON `meta`와 같습니다.
- 12절 작성 기록은 진행 순서 설명이며 숫자 주장은 없습니다.

## 문서 전체의 해석 검사 (지시 5번)

`병목`, `원인`, `때문`, `이유`, `지배`, `개선`, `최적화`, `제안`, `권고`, `해야`, `유리`, `비중`, `빠른`, `느린` 등으로 전체 1601줄을 훑고 1~5절, 6.1, 9~12절의 모든 서술 줄을 읽었습니다.

- 병목을 해석하거나 최적화 대상을 순서 매기거나 최적화를 제안하는 문장: **없음**.
- 표시 없이 안 잰 원인을 설명하는 문장: **없음**. 원인 문장은 모두 "원인은 재지 않았습니다"(117, 188, 322, 1014, 1160, 1161, 1224, 1440, 1479, 1484줄) 또는 "각각의 몫은 재지 않았습니다"(1018, 1486줄)로 끝납니다. 1224줄의 "(LOG는 예열 부족으로 보았고 '추론'으로 적음)"은 출처를 밝힌 인용이고 문서 자신의 판단이 아닙니다.
- 경계에 있는 문장(해석은 아니며 참고만):
  - 217줄 "단계마다 `synchronize_device`가 앞뒤로 들어가므로 장치 쪽 단계 값에는 그 동기화의 시간이 들어 있고, 합은 `eager_ms`보다 큽니다": 측정 방식의 정의와 `sync_overhead_ms`(합 − `eager_ms`)의 사실이어서 해석이 아닙니다.
  - 1075, 1231줄 "두 쪽 모두 자기 동기화 비용을 품고 있습니다": 같은 이유로 사실입니다.
  - 8.1절 4~6번 맞음/틀림, 8.2절 G·T·S 행의 판정: 예측과 측정의 비교이며 해석이 아닙니다(허용).
- 출처가 없는 숫자: 찾지 못했습니다. 6.3절의 비, 7.3절의 차, 8.2절의 %p는 모두 "계산"으로 표시되고 출처 줄이 있습니다.
- 로그인 이름과 홈 디렉터리 절대 경로: 문서에서 `grep`으로 0건입니다. 이 검증 파일에도 쓰지 않았습니다.

## 하지 않은 것

- S = 4의 `profile_report.py build` 재생성 비교(S = 1만 했습니다).
- 3·4절 표의 계산값 열 수치(다른 검증자의 일). 이 검증은 문서 = 생성 파일만 확인했습니다.
- 사용자 단계 1 모듈의 `register_stage` 안에 행 모으기·흩기가 들어 있다는 6.1절의 보드 쪽 문장.
- 2.1절의 보드 쪽 동기화 문장과 1~2·5·8절의 표(다른 검증자의 몫).
- `bench_3090_stages.py`의 CPU 단위 테스트 실행(읽기만 했습니다).
- 문서의 b1·e5·e3·e4 값 원자료 해시 일부(0.2절 표)는 6절·7절에 쓰인 파일(3090 두 회차, b2, sdpa) 외에는 확인하지 않았습니다.

## 수정분 재검증

검증 시각: 2026-12-09 00:28(`date`). 방법: 수정 전 문서 사본과 지금 문서의 `diff`(175줄)에서 제 몫(3, 4, 6, 7, 9절)의 변경 줄을 모두 읽었고 해석 점검은 변경된 모든 줄에 했습니다. 표는 제 스크립트로 다시 만든 보고서 파일과 칸 단위로 대조했습니다.

- 막힘 0건, 고칠 것 0건(작은 잔여 하나는 참고 1), 참고 2건.
- 판정: 통과.

**B1 (도구 판)** 고쳐졌습니다.
- 인용: 지금 `port/device/profile_report.py`는 sha256 `86389452b883fae5`, 78,949 바이트이고 `git log`의 마지막 커밋이 `b6e93b2`입니다. 테스트 파일 해시 `fe969365d2ffca40`, 36,606 바이트도 문서(0.2절 표, 3절 머리, 10절)와 같습니다. 테스트 36개는 `pytest`가 이 환경에 없어 세지 못했습니다(`def test_`는 25개이고 나머지는 매개변수 확장으로 보입니다. 확인하지 못함).
- 옮김: S = 1·4의 `table_stage_kind.md`, `table_top20.md`와 `shape_check.md`의 모든 표(머리 줄 포함)를 다시 만든 파일과 대조해 빠진 줄 0입니다. `shape_check.md`의 (단계, 계열) 전체 쌍 표는 이전처럼 네 줄만 옮겼고 그 사실을 문서가 밝힙니다.
- "숫자는 같다" 주장: 다시 만들기 전 폴더(`report_S1_before_rebuild`, `report_S4_before_rebuild`)와 비교했습니다. 두 S 모두 `programs.csv`, `op_kind_map.csv`, `shape_check.json`이 바이트까지 같습니다. `ops_marked.csv`는 `shape_note` 열만 다르고 S = 1 114행, S = 4 366행이며 `not_modelled` 행 수와 같습니다. 세 마크다운 파일의 모든 줄에서 숫자 토큰을 비교해 차이 0입니다(바뀐 것은 머리 글과 정의 블록뿐). 6절, 7절의 표는 이번 변경에 들어 있지 않고 숫자 토큰이 그대로입니다.
- 상태 정의 여섯(문서 586~592줄)은 `status_definitions()`의 영어 문장과 뜻이 같습니다. `not_modelled`는 "Halo, Move, InterleavedToSharded, ShardedToInterleaved, Reshard, PaddedSlice, SliceWrite는 짝이 없는 행이면, Tilize 계열 다섯은 가짜의 `tilize`/`to_layout` launch와 짝지어지지 않은 경우만"으로 도구의 고친 규칙을 정확히 옮겼습니다.

**B2 (`bias_adds`)** 고쳐졌습니다(967줄). `programs.csv` 머리에서 `bias_adds`, `bias_adds_csv`만 있고 나머지 넷은 세 변종이 있으며, 코드(`computed()`)도 논리 모양에서만 채웁니다.

**B3 (6.1절, 7.1절)** 맞습니다.
- 1092줄: 업스트림 `F.scaled_dot_product_attention`은 `attention.py` 137, 180줄에서 확인했고, 보드 기본 `attn=matmul` 경로는 `_attention` 595줄~, 정밀도 줄 "bf16 가중치, fp32 잔차·점수·softmax, 어텐션은 matmul 경로"는 `port/CONTEX.md` 27줄에 있습니다.
- 1093줄: `rope_embed`는 표를 만드는 호출이고 적용은 블록 안이라는 구분이 `vision_transformer.py` 240줄과 맞습니다.
- 1332줄: `fused_env` 157, `knob_refusal` 163줄부터(검사 169~175줄), 포트 구성 894줄을 `a3b7ebe8abe44d32` 판에서 확인했습니다.

**새 사실(594~601줄)** 다시 계산해 맞습니다.
- 모양이 CSV뿐인 `data_movement` 행의 `bytes_moved` 몫(`ops_marked.csv`의 `shape_source`로 계산): S = 1 416.529 / 1073.990 MB = 38.8 %, S = 4 1666.116 / 5252.065 MB = 31.7 %.
- 표 2의 묶음 순위: S = 1 20위 1.513859 ms, 21위 1.393795 ms. S = 4 20위 5.302053 ms, 21위 5.301899 ms, 차이 0.154 us. 21위는 `ops_marked.csv`를 문서의 묶음 키로 묶어 구했고, 1~20위가 `report.json`의 `table_top`과 같음을 먼저 확인했습니다.
- 바이어스 입력이 있는 행렬곱 행: S = 1 243, S = 4 270(전체 matmul_linear 495, 606).
- 쓰이지 않은 식 분기(전치 플래그, 블록 부동소수 dtype)와 12행의 배치만 다른 mismatch는 이전 검증에서 확인한 `shape_check.mismatch_fields`와 같습니다.

**해석 점검(변경된 모든 줄)** 병목 해석, 최적화 제안, 표시 없는 원인 문장은 없습니다. 새로 들어온 원인 문장은 모두 "원인은 재지 않았습니다(추론: 동기화)"로 표시됐습니다(2.1, 2.2, 6.1, 6.3절). 새 사실 목록의 "읽기 쪽이 큰 op(FillPad, Slice 등)는 이 값과 읽은 양이 다릅니다"는 정의에서 나온 사실입니다(경계 문장, 해석 아님).

**참고**
1. 1502줄(9절)에 "표 생성기의 검토는 진행 중입니다(10절)"가 그대로 남아 있습니다. 검토는 끝났으므로 지우거나 고치십시오. 같은 이유로 20줄의 "(자료 대기)"도 낡은 글입니다(제 몫 밖).
2. 11절 첫 문단에 "보드 실행은 … 23:57:15까지입니다."와 "보드 실행은 23:57:15(sdpa의 `program exit`)에 끝났습니다."가 겹칩니다. 숫자는 맞고 문장만 중복입니다.

로그인 이름과 홈 디렉터리 경로: 이 파일과 문서에서 0건입니다.
