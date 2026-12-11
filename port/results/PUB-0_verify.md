# PUB-0 검증 (공개 전 점검)

## 1차: README 상태 절

검증 2026-12-11 KST, 독립 검증자(에이전트, 문서를 쓰지 않음). 대상은 작업 트리의 `README.md` `## Status` 절(커밋 전 변경)입니다. 2차(스캔 보고서)는 이 문서의 다음 절에 이어서 씁니다.

### 무엇을 어떻게 봤나

- 범위: `git diff --stat`, `git diff -- README.md`, `git diff -U0 -- README.md | grep '^@@'`. 읽기 전용 git만 썼습니다. 보드, `tt-smi`, 드라이버, pytest는 쓰지 않았고 `board_ids.json`은 열지 않았습니다.
- 숫자: 원자료 JSON을 제 스크립트(`python3 -I`, 스크래치 `pub0/verify/v.py`)로 읽었습니다. `port/results/P-4_device/p4_e3_all.json`(e3), `p4_e1`·`e2`·`e4`·`e5` JSON, `port/profile/b1/p5_b1_syn.json`, `port/profile/b2/p5_b2_syn_instr10.json`, `port/profile/sdpa/p5_s1_sdpa.json`(git 무시, 디스크). 구현자의 출처 표(`readme_sources.md`)는 색인으로만 썼고, 값은 JSON에서 다시 계산했습니다.
- 사실: `port/results/P-4.md`(0, 1, 5.1, 5.2절), `port/results/P-5.md`(0.4, 1.1, 1.2, 7절), `port/LOG.md` 2026-12-08 14:50, 23:01, 23:59, 00:29(2026-12-09) 항목, `port/CONTEX.md` 1, 2, 5, 8절, `models/demos/vggt_omega/tt/ttnn_vggt_omega.py` 50-75줄, `models/demos/vggt_omega/tt/omega_tables.py` 58-66줄, `models/demos/vggt_omega/metrics.py` 63-68줄, `port/device/e2e_driver.py` 11-15, 80-112, 157-175, 894줄.
- 파일 존재와 무시: `git ls-files --error-unmatch`(README가 가리키는 열네 개 경로), `git check-ignore -v port/profile/b1/p5_b1_syn.json`, `git ls-files port/profile`(0줄), `grep -n '^## ' README.md`.
- 경로 검사: `python3 port/device/redact_paths.py --check README.md`(아래 결과).

### 건수

- 다시 계산한 값 26개(PCC 표 8, `real_tabletop` 최솟값 2, SDPA 최솟값 4, 지연 표 8, SDPA 지연 4): 불일치 0.
- `mandatory_ok` 40/40(e3, 10경우 × 4출력). `real_tabletop` 경우는 S = 1, 2뿐(`scenes.s_values`). `scenes.absent_pending` = [`real_indoor`].
- b1 대 e3, b2 대 e3: 합성 네 경우(S = 1~4) × 출력 네 개(`pose_enc`, `depth`, `depth_conf`, `camera_and_register_tokens`)의 `pcc64` 16칸씩, 32칸 모두 JSON float 값이 같음(불일치 0). 같다고 확인한 것은 `pcc64`뿐이고(`pcc`, `max_abs_diff`는 보지 않음), 실제·탁자 경우는 b1·b2에 없습니다. README 문장은 "synthetic `pcc64`"로 범위를 맞게 한정했습니다.
- 범위: README.md만 변경(`git diff --stat`, `port/results/board_ids/`는 기대된 것으로 제외). 덩어리 하나 `@@ -15,2 +15,57 @@`, 지워진 줄은 옛 두 줄("Porting is in progress…", "There are no device results yet.")뿐이고 `## Pinned versions`(73줄) 앞에서 끝납니다. `## Status`(13줄) 밖의 줄은 바뀌지 않았습니다.
- 막힘 0건, 고칠 것 1건, 참고 9건.

### 발견

| 심각도 | README 줄 | 문서가 말하는 것 | 근거가 말하는 것 / 고칠 문장 |
| --- | --- | --- | --- |
| 막힘 | 없음 | | 틀린 숫자도, 근거 없는 판정도 찾지 못했습니다. |
| 고칠 것 | SDPA 절 "The SDPA path was measured once…" 줄과 지연 절 "Conditions" 줄 | 지연 절은 조건을 "all four traces live"로 적고, SDPA 절은 "with the same metrics as above"로 표를 같은 조건처럼 이어 붙임 | SDPA 실행(`p5_s1_sdpa.json`)은 `--S 1,4`라 `warm.captured` = [1, 4], 트레이스가 둘만 살아 있었습니다(`P-5.md` 7.2절: 경우는 합성·실제 × S = 1, 4의 넷). "같은 지표"는 창의 정의로는 맞지만, 위 조건(트레이스 넷)은 이 표에 해당하지 않습니다. 고칠 문장: "The SDPA path was measured once, in the P-5 run of 2026-12-08, at S = 1 and S = 4 only (two traces live, for S = 1 and S = 4), with the same `e2e_ms` and `pcc64` definitions as above:" |
| 참고 | 지연 표 "P-4 `e2e_ms` (ms), run e3" | 열 머리가 e3 하나 | e3은 P-4 실행 e1~e5 가운데 e1~e4(`P-4.md` 5.2절이 표로 싣는 네 실행) 범위에서 S마다 가장 작은 값입니다. 합성 `e2e_ms`의 실행별 범위(ms): S = 1 105.11(e3)~105.60(e2), S = 2 209.35(e3)~211.59(e4), S = 3 330.84(e3)~333.18(e4), S = 4 470.99(e3)~472.51(e4). 5번째 실행 e5(16쌍 교차 재생, `P-4.md` 추가 절)는 S = 2 208.96, S = 4 468.58로 e3보다 작습니다. 문서가 e3을 머리로 삼는 곳은 PCC 표(`P-4.md` 18줄: "PCC 표는 e3 하나로 적습니다")와 5.2절 표의 첫 실행이고, 지연의 대표 실행이라고 적은 줄은 찾지 못했습니다. 틀린 값은 아니지만 독자는 e3이 실행 가운데 낮은 쪽이라는 것을 모릅니다. 원하면 한 줄 추가: "The synthetic `e2e_ms` of the other P-4 runs (e1, e2, e4, e5) lies within 105.24–105.60, 208.96–211.59, 331.80–333.18 and 468.58–472.51 ms for S = 1–4 (`port/results/P-4.md`, section 5.2)." (e5 값은 같은 문서의 추가 절에 있고 5.2절 표에는 없으므로 출처 표기는 "sections 5.2 and the added section on cross replays"로 고쳐야 합니다.) |
| 참고 | 지연 표 열 머리 "run b1" | b1 하나 | P-5의 합성 4경우는 b1(`e2e_ms` 105.12 / 210.88 / 333.33 / 469.70)과 b2(계측 10회 실행, 106.13 / 211.14 / 331.62 / 472.05)가 있고 `P-5.md` 1.2절 표에는 b2가 먼저 나옵니다. README의 선택(b1: 계측 3회, 즉 P-4와 같은 도구 판 `3579417c495ac0d6`)은 근거가 있으나 문서에 적혀 있지 않습니다. b1·b2의 차이는 최대 1.0 ms(S = 1)입니다. 구현자의 선택으로 보고합니다. |
| 참고 | 전반 | 실행 이름 e3, b1 | 본문에서 e3, b1이 무엇인지 설명이 없습니다. 아래 "Full results" 줄이 P-4.md, P-5.md를 가리키지만 열 머리에서는 해결되지 않습니다. 필요하면 열 머리를 "P-4 (`port/results/P-4.md`), run e3"처럼 고칠 수 있습니다. |
| 참고 | 상태 첫 단락, "Not done" 첫 항목 | "scene C (`real_indoor`)" | "scene C"는 `port/LOG.md`와 `P-4.md`의 용어이고 README 안에는 정의가 없습니다. 괄호의 `real_indoor`는 JSON의 `absent_pending`과 같은 이름입니다. 필요하면 "a third real scene, scene C (`real_indoor`)" 정도로 풀 수 있습니다. 판단은 조율 세션 몫. |
| 참고 | 상태 첫 단락 "project owner's judgement" | 문서들의 "사용자" | `port/LOG.md` 14:50 항목: "P-4 게이트는 잠정 통과. 장면 C의 PCC가 들어오면 확정한다."(사용자 답, 글자 그대로), 항목의 요약 줄 "P-4 게이트: 잠정 통과(사용자 판정). 확정은 장면 C(`real_indoor`)의 PCC가 들어온 뒤입니다." README의 날짜(2026-12-08)와 조건이 일치합니다. 확정하는 쪽도 사용자입니다(`LOG.md` 00:29 "그 PCC가 들어오면 사용자가 P-4 게이트를 확정"). README의 "The gate is confirmed when…"은 누가 확정하는지 말하지 않지만 틀리지 않습니다. 용어 "project owner"는 구현자의 추가입니다. |
| 참고 | "the knob defaults of tt-vggt `51e97e7` are unchanged" | 노브 기본값 불변 | 근거: `port/results/P-5.md` 0.4절 노브 줄("기본값은 바꾸지 않았습니다", 129줄)과 7.1절(1332줄), `port/device/e2e_driver.py` 80줄 주석("FusedConfig({}).as_dict() = tt-vggt 51e97e7's defaults … refused … if it changes")과 `knob_refusal` 163-175줄(장치를 열기 전에 거부). 이 주장은 "드라이버가 고정한 기본값이 실행 때 같았다"는 뜻으로 뒷받침되고, 포트 클래스 파일 전체에 대한 선언은 아닙니다. 문장은 그 범위를 넘지 않지만 위치(최적화 항목 안)와 출처 쪽수는 README에 없습니다. |
| 참고 | 지연 절 `e2e_ms` 정의 | 3회 최솟값, 첫 호출 1회 제외, 호출에서 호스트 출력까지 | `e2e_driver.py`/`P-4.md` 5.1절/`P-5.md` 1.1절과 같습니다: `t0 = perf_counter(); fin = port(images); t1 = perf_counter()`, 시간 안 재는 첫 호출 1회 뒤 3회의 최솟값, `synchronize_device` 없음, 창 안은 `host_embed`, `host_input`, 복사, `execute_trace`, `_read`, `_finish`. README의 "host embedding, upload, trace execution, output read and host post-processing"는 이 순서의 요약이고 틀리지 않습니다("host post-processing"은 `_finish`의 문서 설명 "호스트 마무리"에 해당). 조건 줄의 합성 입력, 336×512(JSON `depth.shape`), 배치 1(`CONTEX.md` 2절), 기본 경로(`knobs.attn` = matmul), 트레이스 넷(`warm.captured` [1, 2, 3, 4], e3과 b1)도 맞습니다. |
| 참고 | 구현자가 사용자 목록에 더한 것 | `real_tabletop` 문장, "(in Korean)", `port/profile/` 언급, 영국식 철자, `###` 소제목, "project owner's judgement" | 사실만 보고합니다. `real_tabletop` 문장의 값(0.99973978, 0.99964204, S = 1·2뿐)은 맞습니다. "(in Korean)"은 맞습니다(두 문서 모두 한국어). `port/profile/`이 커밋되지 않았다는 것은 맞습니다(`.gitignore` 15줄, `git check-ignore`가 잡음, `git ls-files port/profile` 0줄). 영국식 철자("Optimisation", "licence", "judgement")는 README의 기존 문장("licence", 4줄과 102줄)과 맞습니다. `###` 소제목은 README 다른 곳에 선례가 없고(`##` 절뿐) 문법상 문제는 없습니다. |
| 참고 | 상태 첫 줄과 "Earlier stages" 줄 | "of the porting stage"와 "Earlier stages: P-0…P-3" | 같은 절 안에서 P-4·P-5가 "porting stage"의 과제이고 P-0~P-3이 "earlier stages"라고 읽힐 수 있습니다. `CONTEX.md` 1절은 "이 단계"를 포팅 전체로 씁니다. 틀림은 아니고 용어의 겹침입니다. 고치려면 "Earlier tasks:"로 바꿀 수 있습니다. |

### 요청 항목별 결과

1. 범위: 위 "건수". 통과.
2. 숫자와 사실 주장
   - PCC 표 8칸: 모두 e3 JSON의 `cases[*].metrics.<출력>.pcc64` 최솟값과 같고 출력 이름도 같습니다(합성 S = 1~4가 `depth_conf`, 실제 `desert_road` S = 1~4가 `depth`). "All 40 values ≥ 0.99": `mandatory_ok` 40/40.
   - `real_tabletop`: S = 1 0.9997397813 → 0.99973978(`depth_conf`), S = 2 0.9996420390 → 0.99964204(`depth_conf`). 맞습니다.
   - b1·b2 대 e3: 위 "건수"(합성 네 경우 × 출력 4종 = 16칸씩, `pcc64`, 불일치 0).
   - 지연 표 8칸: e3 105.1067, 209.3543, 330.8367, 470.9879 → 105.11, 209.35, 330.84, 470.99. b1 105.1163, 210.8814, 333.331, 469.698 → 105.12, 210.88, 333.33, 469.70. 맞습니다(문서가 인쇄하는 자릿수, 반올림 규칙은 `P-4.md` 19줄).
   - e3의 위치: 위 "참고"의 범위.
   - SDPA 절: `FusedConfig.ATTN = ("matmul", "sdpa")`(57줄), 기본 "matmul"(71줄), 환경 변수 `VGGT_FUSED_ATTN`(`omega_tables.py` 63줄 `VGGT_FUSED_{name}`), `e2e_driver.py` `--attn` 선택지 matmul·sdpa, 기본 matmul(111-112줄). 모두 맞습니다. "measured once": `port/profile/`과 `port/results/` JSON 가운데 `attn_arg` `sdpa`인 것은 `p5_s1_sdpa.json` 하나, `P-5.md` 7.1절 "이 실행 전에는 … 보드에 올린 적이 없습니다", 7.2절 "이 한 번뿐입니다", `LOG.md` 23:59 항목. 표 네 줄: 68.8616 → 68.86 / 0.99941863, 68.6289 → 68.63 / 0.99955989, 238.001 → 238.00 / 0.99835936, 240.6967 → 240.70 / 0.99933855. 맞습니다. 표는 어느 출력이 최솟값인지 적지 않습니다(PCC 표와 다름, 사실).
   - 게이트 문장: 위 "참고"(판정 날짜 2026-12-08, 사용자, 조건 장면 C). `LOG.md` 14:50의 해당 줄은 위 표에 인용했습니다.
   - "Not done": `port/CONTEX.md` 1절 17줄 "최적화는 이 단계에 없습니다"와 같습니다. 장면 C 미측정은 `P-4.md` 1절과 `LOG.md` 00:29, `absent_pending`으로 뒷받침됩니다. 가리키는 파일 열네 개는 모두 `git ls-files`에 있습니다(`port/CONTEX.md`, `P-0.md`, `port/stage1/RESULT.md`, `P-2.md`, `P-2_3.md`, `P-3.md`, `P-4.md`, `P-5.md`, `LICENSE`, `NOTICE`, `third_party/APACHE-2.0.txt`, `metrics.py`, `ttnn_vggt_omega.py`, `e2e_driver.py`). `port/stage1/RESULT.md`가 P-1의 결과 파일이라는 것은 `CONTEX.md` 65, 149줄이 뒷받침합니다.
   - 라이선스 줄: `LICENSE`는 FAIR Noncommercial Research License이고 `NOTICE`가 tt-vggt `51e97e7`의 Apache-2.0 파생 파일과 `third_party/APACHE-2.0.txt`를 가리키며, README의 `## License` 절(96줄)과 같습니다. 앵커 `#license`는 96줄 "## License"로 풀립니다. 링크 세 개(`./LICENSE`, `./NOTICE`, `./third_party/APACHE-2.0.txt`)는 커밋된 파일입니다.
3. 문구: 해석, 원인 설명, 순위, 권고, 약속을 하는 문장은 찾지 못했습니다("without bottleneck analysis or optimisation proposals"는 하지 않았다는 선언입니다). 근거보다 더 말하는 곳은 위 "고칠 것" 하나(SDPA 조건)입니다.
4. 형식: 표 세 개가 열 수에 맞고(PCC 3열, 지연 3열, SDPA 4열) 구분 줄이 있습니다. 한 줄에 한 문장입니다(마침표 뒤에 이어지는 문장이 있는 줄을 찾는 검사에서 0줄). 라이선스 줄의 세미콜론은 한 문장 안입니다.
5. 경로 검사:

```
python3 port/device/redact_paths.py --check README.md
note: board ids: 17 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked
0 of 1 file(s) name the home path, login, host or a board id
exit 0
```

### 확인하지 못한 것

- e3·b1이 아닌 실행의 PCC 값은 e1·e2·e4·e5 가운데 지연만 읽었고 PCC는 읽지 않았습니다(README가 쓰지 않음).
- 3090 쪽 값, Tracy 값은 README에 없어 보지 않았습니다.

## 2차: 커밋·태그·전체 검색

검증 2026-12-11 KST, 같은 독립 검증자. 대상은 `main` = `c42098c`(README 상태 절 커밋), 주석 태그 `port-baseline`(`ab24d43`), 그리고 저장소의 모든 객체입니다. `port/results/PUB-0.md`는 읽지 않았습니다. 저장소에서 바꾼 것은 이 문서의 이 절뿐입니다(읽기 전용 git, 네트워크 없음, 보드 없음). 값(홈 경로, 로그인 이름, 호스트 이름, id, 신원 값)은 어디에도 적지 않았습니다. 가짜 값은 `$V` 아래의 통제용 저장소에만 있습니다. `V=/tmp/claude-1000/s/582078103497/scratchpad/pub0/verify`.

### 요약

막힘 0건, 고칠 것 0건, 참고 7건.

| 항목 | 결과 |
| --- | --- |
| 1 커밋 `c42098c` | README.md 한 파일(+59 −2), 한 덩어리 `@@ -15,2 +15,59 @@`. 세 수정 모두 맞음. 범위 문장의 여덟 경계 모두 JSON과 일치. 첨부 줄 없음. 신원 하나 |
| 2 태그 | 주석 태그, `ab24d43`을 가리킴, `P-5.md`를 건드린 유일한 커밋. 메시지 여섯 줄 모두 출처와 일치 |
| 3 전체 검색 | 새 클론 객체 595(commit 44, tree 211, blob 339, tag 1), 실제 저장소의 닿는 집합과 차이 0. 도구 `--objects` 0 of 595, `--tracked` 0 of 276, 둘 다 exit 0. 내 방법(b) 총 0건, 양성 대조 통과 |
| 4 `pub0_scan.py` | 주장한 자리를 모두 읽음. 변형 17개 가운데 15개를 대조가 잡고 둘은 동치 변형 |
| 5 금지 경로·크기 | 금지 경로 0건. 가장 큰 blob 243,445 바이트(`port/LOG.md`), 5,242,880 초과 0, 5,000,000 초과 0 |
| 6 신원 | 이름 1, 주소 1, 쌍 1(author = committer = tagger). 주소 종류: 공개 메일 제공자. 이름과 주소 모두 HEAD의 blob 내용에도 있음 |
| 7 id 재검색 | 지운 직후(15:01)에는 id로 다시 찾지 못했음. 재검색은 16:24에 실제로 돌았음 |

### 1. 커밋 `c42098c`

```sh
git show c42098c --stat; git show c42098c -s --format=%B | tail -5
git diff ab24d43 c42098c --stat; git diff ab24d43 c42098c -U0 -- README.md | grep '^@@'
git show c42098c:README.md | sed -n 13,80p | grep -n "SDPA path was measured\|other P-4\|Earlier"
git log --format='%an|%ae|%cn|%ce' | sort -u | wc -l
python3 -I - <<'PY'   # e1, e2, e4, e5 의 합성 e2e_ms 범위 (JSON cases[*].e2e_ms, kind == synthetic)
PY
grep -n "16쌍" port/results/P-4.md | head -3; grep -n "^### 5.2" port/results/P-4.md
```

- 변경 파일은 `README.md`뿐(59 추가, 2 삭제), 덩어리는 하나(`## Status` 안). 1차에서 본 판(+57 −2)과의 차이는 세 수정이 더한 두 줄뿐입니다.
- SDPA 문장은 제가 제안한 글과 글자까지 같습니다("(two traces live, for S = 1 and S = 4)", "with the same `e2e_ms` and `pcc64` definitions as above:"). "Earlier tasks:"로 바뀌었습니다.
- 범위 줄: 합성 `e2e_ms`의 e1, e2, e4, e5 최소~최대를 JSON에서 다시 계산했습니다. S = 1 105.24~105.60, S = 2 208.96~211.59, S = 3 331.80~333.18, S = 4 468.58~472.51. 문장의 여덟 경계와 모두 같습니다(불일치 0).
- 가리키는 곳: "section 5.2"는 `P-4.md`의 `### 5.2 끝에서 끝까지 (ms)`(229줄)에 있고(e1, e2, e4 값), "the added section on the 16-pair cross-replay run"은 `## 16쌍 교차 재생 (e5, 2026-12-08 추가)`(621줄)입니다. e5 값은 후자에 있어 두 절을 함께 적은 것이 맞습니다.
- 커밋 메시지: 제목 한 줄, 첨부 줄 없음(`Co-Authored-By` 없음). author와 committer는 같은 하나의 신원이고 다른 커밋과도 같습니다: 예(`git log --format='%an|%ae|%cn|%ce' | sort -u | wc -l` = 1).

### 2. 태그 `port-baseline`

```sh
git cat-file -t port-baseline; git cat-file -p port-baseline | grep -v '^tagger'
git rev-list --count ab24d43 -- port/results/P-5.md; git log --oneline --all -- port/results/P-5.md
git --no-optional-locks -C ~/tt-metal describe --tags --always 8b98410e730
git --no-optional-locks -C ~/tt-metal rev-list --count v0.78.0-dev20260820..8b98410e730
```

- 종류 `tag`(주석), 가리키는 객체 `ab24d43`(commit), `tagger` 줄은 하나(출력하지 않음). `git log --all -- port/results/P-5.md`는 `ab24d43` 하나뿐이므로 P-5.md를 건드린 유일한 커밋입니다.
- 메시지의 줄별 근거:
  - "P-4 gate: provisional pass (user's judgement, 2026-12-08). Scene C … confirmed when its PCC is in": `port/LOG.md` 2026-12-08 14:50 항목("P-4 게이트는 잠정 통과. 장면 C의 PCC가 들어오면 확정한다.")과 같습니다.
  - "P-5: latency tables for S = 1..4 on the default path (port/results/P-5.md)": `P-5.md` 1.2절 표(합성 S = 1~4, 기본 노브)와 같습니다.
  - "Default attention path: matmul (attn=matmul)": `port/CONTEX.md` 2절 정밀도 줄("어텐션은 matmul 경로")과 코드 기본값(`ttnn_vggt_omega.py` 71줄 `fused_option("ATTN", "matmul", …)`).
  - "tt-metal pin: 8b98410e730 (git describe: v0.78.0-dev20260820-25-g8b98410e730, 25 commits after tag v0.78.0-dev20260820)": `CONTEX.md` 2절의 고정값(26줄)과 README 고정 버전 표. describe 출력이 메시지와 글자까지 같고 `rev-list --count`가 25입니다.
  - "Upstream commits: facebookresearch/vggt-omega @48b23c8, changh95/tt-vggt @51e97e7": README 고정 버전 표와 `NOTICE`(13, 20줄)와 같습니다.
- 메시지에 신원·경로·id는 없습니다(아래 3의 검색이 태그 객체를 읽음).

### 3. 내 클론에서의 전체 검색

```sh
V=/tmp/claude-1000/s/582078103497/scratchpad/pub0/verify
git clone -q --no-local "$PWD" $V/cloneV
git -C $V/cloneV cat-file --batch-all-objects --batch-check | awk '{c[$2]++} END{for(k in c)print k,c[k]}'
git rev-list --all --objects --no-object-names | sort -u > $V/real_reach.txt
git -C $V/cloneV cat-file --batch-all-objects --batch-check='%(objectname)' | sort > $V/clone_objs.txt
comm -3 $V/clone_objs.txt $V/real_reach.txt | wc -l
git cat-file --batch-all-objects --batch-check | wc -l
(cd $V/cloneV && python3 port/device/redact_paths.py --check --objects; echo "exit $?")
(cd $V/cloneV && python3 port/device/redact_paths.py --check --tracked; echo "exit $?")
(cd $V/cloneV && git rev-list --objects --no-object-names main | wc -l)
python3 -I $V/myscan.py $V/cloneV real        # 내 방법(b), 값은 메모리에서만
python3 -I $V/myscan.py $V/ctl/r1 $V/ctl/terms.json   # 양성 대조(가짜 값)
```

- 클론: 브랜치 `main`, 원격 추적 `origin/main`, 태그 `port-baseline`, HEAD는 `c42098c`로 실제 저장소와 같습니다. 객체: commit 44, tree 211, blob 339, tag 1, 합 595. 실제 저장소의 `rev-list --all --objects`가 내는 집합(595)과 `comm -3` 차이 0, 실제 저장소의 전체 객체 수도 595(닿지 않는 객체 0).
- (a) 도구: `--objects` 마지막 줄 `0 of 595 object(s) name the home path, login, host or a board id`, `exit 0`, `note: board ids: 17 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked`. `--tracked` `0 of 276 file(s) …`, `exit 0`, 같은 `note` 줄. `PUBLISH_CHECK.md` 4.2의 통과 조건: 마지막 줄 `0 of N …`과 `exit 0` 충족, `note: board ids: N` 줄이 있고 N = 17(0 아님) 충족, `--objects`의 N이 1의 객체 수와 같을 것: 4.2절의 1은 `main`만 가져온 새 클론의 수이고 `git rev-list --objects --no-object-names main`은 594입니다. 제 클론의 595는 594에 태그 객체 하나(주석 태그, `main`에서 닿지 않는 객체)가 더해진 것이어서 같은 수가 아니라 "594 + 태그 1"입니다. 4.2절의 절차(`fetch --no-tags main`)로 만든 클론이라면 594이고 일치합니다. 태그를 같이 올릴 때는 595가 맞는 수입니다.
- (b) 내 방법: 도구도 `pub0_scan.py`도 쓰지 않은 제 스크립트(`$V/myscan.py`)가 실행 시점의 `$HOME`, 로그인 이름, 호스트 이름(첫 마디 포함)과 메모리에 올린 id 목록의 값에서 만든 검색어(적힌 표기, `0x` 유무, 앞자리 0 제거, 16진↔10진, 상·하위를 이어 붙인 것, 6자 이상 18개)로, `cat-file --batch-all-objects`의 모든 객체 원문(blob 내용, 트리의 이름, 커밋의 작성자·커미터 줄과 메시지, 태그의 헤더·tagger·메시지)을 대소문자 무시 부분 문자열로 찾았습니다. 추가로 `rev-list --all --objects`의 경로, `for-each-ref`의 참조 이름과 신원 필드, 태그의 `cat-file -p`. 검색한 객체 595개(tree 211, blob 339, commit 44, tag 1). 이름 검색어 5개(홈 경로, 로그인, 호스트 이름, 호스트 첫 마디, 목록의 Hostname), id 검색어 18개. 전체 0건(패턴별 0, 자리별 0). 마지막 줄 `hits total 0`. 부분 문자열이어서 도구의 낱말 단위 규칙보다 엄격합니다.
- 양성 대조(가짜 값 `zzfake…`, 통제용 저장소 `$V/ctl/r1`): 홈 경로(blob), 로그인 이름이 낱말 그대로·파일 이름(트리)·커밋 작성자·커밋 메시지·태그 메시지·태그 헤더·참조 이름에 있을 때, 호스트 이름(첫 마디), id의 대문자 16진, 10진, 상·하위 이어 붙임, 6자 미만의 id 조각(`BOARD_ID_` 계열 변형)이 모두 걸려 합 35건(자리별: tree 4, blob 7, commit 8, tag 2, 경로 1, 참조 11, `tag -p` 2). 깨끗한 저장소 `ctl/r0`은 0건. 즉 (b)는 자리마다 걸릴 수 있습니다.

### 4. `pub0_scan.py` 검토

```sh
sed -n 1,761p /tmp/claude-1000/s/582078103497/scratchpad/pub0/pub0_scan.py     # 읽기만
cd $V/mut   # 가짜 값 저장소 repo, ids.json, expect.txt(14줄), mutate.py
python3 -I /tmp/…/pub0/pub0_scan.py repo --ids ids.json --home /home/zzfakeuser --login zzfakeuser --host zzfakehost.example --dmi-dir dmi --expect expect.txt
python3 -I mutate.py
```

- 읽는 범위: `read_objects`가 `cat-file --batch-all-objects --batch`로 모든 객체를 읽고(닿지 않는 것 포함), `places_of`가 blob(내용), tree(항목 이름, 해시 길이는 객체 id에서 계산), commit(작성자·커미터 줄, 나머지 헤더, 메시지), tag(tagger 줄, 나머지 헤더, 메시지)로 나눕니다. 참조 이름과 심볼릭 참조, `HEAD`는 `ref_names`. 모든 커밋의 전체 경로는 `ls-tree -r -t -z`로, `rev-list --objects` 경로와 합집합으로 금지 경로 규칙을 적용합니다. 주장한 아홉 자리 모두 코드에 있습니다.
- 대소문자와 길이: 로그인·호스트·id는 `re.I` 부분 문자열(낱말 단위 패턴을 따로 둠), 홈 경로만 대소문자 구분(`flags=0`). 6자 규칙은 `is_searched`(길이 6 이상이고 `0x`를 뗀 몸통에 0 외의 글자). 짧은 항은 "short" 묶음으로 토큰 단위로만 세고 종료 코드에 넣지 않습니다. id 변형은 `forms_and_ints`(적힌 형태, 몸통, 앞자리 0 제거, 16진·10진 상호 변환, 8자리 채움)와 `joined_forms`(상·하위 이어 붙임 두 형태와 10진). 검색어 자체 대조(실제 검색어를 합성 문자열에 넣어 자신의 매처로 찾는지) 57개 중 57개가 찾힘.
- 크기: `s > limit`을 5,242,880과 5,000,000 둘에 적용합니다(통제 저장소의 5,242,881 바이트 blob 하나와 5,100,000 바이트 blob 하나에서 각각 1, 2건). 정확히 5,242,880 바이트인 blob은 "초과"가 아니므로 통과로 셉니다(사실).
- 금지 경로 규칙: `weights`, `.venv-gpu`, `golden`, `__pycache__`, `.pytest_cache`, `generated`, `.vscode`, `.idea`를 경로 어디서나, `port/profile`, `vggt-omega`, `probe/ref/t5_inputs`를 루트에서, `port/BOARD.lock`, 확장자 열 개(`.tracy` 포함)와 `.pyc`, 자격 증명 이름. 통제 저장소에서 `weights/`(트리와 blob 2건)와 `*.pt` 1건이 걸림.
- 변형 시험(복사본에 한 곳씩 깨뜨려 같은 가짜 값 저장소와 `--expect` 14줄로 돌림): 17개 중 15개를 잡았습니다(종료 코드 3 또는 출력 변화). 잡은 것: 트리 이름, 커밋 메시지, 태그 메시지, tagger, 참조 이름, 커밋 작성자 줄, blob 읽기를 끈 것, 6자 규칙을 60으로, 대소문자 구분으로, 10진 변형 삭제, 이어 붙인 형태 삭제, 5 MB 비교 방향, `weights` 규칙 삭제, `.pt` 규칙 삭제, 커밋 경로 순회 삭제. 못 잡은 둘은 동치 변형입니다: 하나는 `0x` 형태 삭제(같은 id가 `0x` 없는 형태로도 걸려 결과가 같음), 다른 하나는 홈 경로 검색어를 세 글자 줄인 것(앞부분 부분 문자열이어서 같은 곳에서 걸림). 둘 다 출력이 바뀌지 않아 대조로 구별할 수 없는 변형입니다.
- 한계(사실): 홈 경로만 대소문자를 구분하므로 다른 철자로 쓰인 홈 경로는 로그인 이름 부분 문자열로 걸러집니다. 일부 짧은 항은 종료 코드에 들어가지 않습니다.

### 5. 금지 경로와 blob 크기(내 명령)

```sh
git rev-list --all --objects | awk 'NF>1{ $1=""; print substr($0,2)}' | sort -u > $V/allpaths.txt     # 254 경로
for c in $(git rev-list --all); do git ls-tree -r -t --name-only $c; done | sort -u > $V/allpaths2.txt  # 293 경로
grep -ciE '<규칙별 정규식>' $V/allpaths.txt        # 열세 규칙
grep -ciE '(^|/)(weights|\.venv-gpu|golden|generated|\.vscode|__pycache__|\.pytest_cache)(/|$)|^port/profile(/|$)|^vggt-omega(/|$)|\.(pyc|pt|pth|ckpt|safetensors|npy|npz|bin|onnx|h5|tracy|pem|key)$|^port/BOARD\.lock$|(^|/)(\.env|\.netrc|id_rsa|credentials|token)' $V/allpaths2.txt
git rev-list --all --objects | git cat-file --batch-check='%(objecttype) %(objectsize) %(rest)' | awk '$1=="blob"' | sort -k2 -n -r | head -3
git rev-list --all --objects | git cat-file --batch-check='%(objecttype) %(objectsize)' | awk '$1=="blob" && $2>5242880' | wc -l   # 그리고 5000000
```

- 금지 경로: 규칙 열세 개 모두 0건(`allpaths.txt` 254 경로). 모든 커밋의 모든 경로를 합친 293 경로에서도 합친 규칙이 0건. `weights/`, `.venv-gpu/`, `golden/`, `generated/`, `port/profile/`, `vggt-omega/`, `.vscode/`, `__pycache__`, `.pyc`, `.pytest_cache`, `port/BOARD.lock`, 텐서·가중치 확장자 열 개, 자격 증명류 이름 모두 0.
- 가장 큰 blob: 243,445 바이트, 경로 `port/LOG.md`(그다음 238,531, 236,496도 `port/LOG.md`의 앞선 판). 5,242,880 바이트 초과 0개, 5,000,000 바이트 초과 0개.

### 6. 신원

```sh
git log --all --format='%an|%ae'; git log --all --format='%cn|%ce'; git for-each-ref refs/tags --format='%(taggername)|%(taggeremail)'
# 값은 제 스크립트의 메모리에서 비교. HEAD의 blob 내용에서 이름과 주소(대소문자 무시)를 줄 단위로 찾음
```

- 서로 다른 이름 1, 서로 다른 주소 1, (이름, 주소) 쌍 1. author, committer, tagger가 모두 같은 쌍입니다(커밋 44개, 주석 태그 1개). 주소의 종류: 공개 메일 제공자 1(noreply 0, 기타 0, 기기 이름 형태 0). 이름이나 주소의 로컬 부분이 로그인 이름과 같은지: 아니오.
- 이름이 blob 내용에도 있는가: 예. HEAD에서 4줄: `port/LOG.md` 40줄, `port/results/P-0.md` 350줄, `port/results/P-0_verify.md` 130, 164줄. 주소가 blob 내용에도 있는가: 예, `port/results/P-0_verify.md` 165줄 1줄(이 문서가 가리키는 것은 위치뿐이고 값은 적지 않습니다). 판단: 신원 자체는 공개 이력에 어차피 드러나므로 이것이 비밀 유출은 아니지만, 소유자가 주소를 문서 안에 두는 것을 의도했는지는 소유자가 정할 일입니다(참고).

### 7. 사용자 과제의 2번: 백업 삭제 뒤 id 재검색이 실제로 돌았는가

답: 삭제 직후에는 돌지 못했고(기록된 실수), 16:24에 돌았습니다. 근거는 `port/LOG.md`의 글입니다.

- 15:00 항목(1225줄 시작): 지우기 전에 남길 이력(커밋 25, 트리 143, blob 289, 합 457)을 실제 id 값(Hostname 1, board_id 1, BOARD_ID_HIGH 1 등 7종)과 다른 표기 20종으로 검색해 0건(1229~1233줄 부근). 백업 쪽 92개 객체에서는 31개가 걸려 검색이 동작함을 대조했습니다.
- 15:01 항목(1243줄 시작): 15:01에 `refs/original` 삭제, reflog 만료, `gc --prune=now`(1245줄). 객체 549 → 457(1246줄). 1247줄: "지운 뒤의 재검색은 계획대로 되지 않았습니다(조율 세션의 실수)." `--help`가 처리되지 않아 id 값을 0개로 다시 모아 `terms.json`을 덮어썼고, 그래서 지운 뒤에는 이름·홈 경로(0건)와 필드 이름 검사만 돌았고 "id 값과 그 다른 표기는 지운 뒤에 다시 찾지 못했습니다". 1248줄은 그 대신 서는 근거를 "추론"으로 적습니다(457개 객체가 지우기 전 검색된 집합과 같다는 것). 즉 15:01 직후의 id 재검색은 없었습니다.
- 15:28 항목(1252줄): 사용자 지시 "tt-smi -s에서 id 값을 다시 읽어 저장소 밖에 두고, 지금 저장소 전체를 한 번 더 검색해 보고한다".
- 16:24 항목(1265줄): 16:23:28~16:23:31 보드에서 id를 다시 읽음(1278줄 부근, 종료 코드 0, 목록 필드 개수 7, 16, 5, 10, 10, 10). 1279줄: "지금 저장소 전체 재검색(조율 세션, 16:24, 새로 읽은 목록으로. 검색어 17개, 6자 미만이거나 0뿐이어서 찾지 않은 것 3개)". 1280줄: 저장소의 모든 객체 461개(닿지 않는 객체 0): 0건(홈 경로, 로그인 이름, 호스트 이름, 보드·ASIC id). 1281~1282줄: 추적 파일 246개, 색인 246개 0건, 추적하지 않는 새 파일 11개 0건. 1283줄: "15:07 항목의 빈 곳(지운 뒤 id 값으로는 다시 찾지 못함)이 이것으로 메워졌습니다. 단, 옛 값과 새로 읽은 값이 같은지는 옛 값이 없어 견주지 못했습니다(필드별 개수와 길이는 같음 …)."
- 저장소 안에서의 정황(LOG 밖):
  - 실행 폴더 `port/results/board_ids/ids_20261208_162328*`(`.log`, `_ttsmi.json`, `_ttsmi.err`, `_ttsmi_check.txt`)가 커밋 `56e4daf`(2026-12-08 17:15:39)에 있고, 그 폴더의 `events.log`에 `ids_20261208_162328`의 줄 여섯이 있습니다: 16:23:28 잠금, 16:23:29 `tt-smi -s ok`, 16:23:31 `program exit rc=0 after 2s`, 홈 경로 바꿈. LOG의 16:23:28~16:23:31과 같습니다.
  - 객체 수: `99a6da3`(15:01:18, 지운 직후의 로그 커밋)에서 닿는 객체가 461개입니다(`git rev-list --objects 99a6da3 | wc -l`). 16:24 항목의 461과 같고(그 시각의 저장소 = `99a6da3`), 15:01 항목의 457에 그 커밋의 객체 4개가 더해진 수입니다. 이후 `56e4daf` 494, `86bf302`(17:16:06) 498.
  - 추적하는 파일 가운데 검색 결과 출력은 없습니다(`git ls-files | grep -i "scan\|histscan\|search"` 0줄). 검색 스크립트와 보고서는 LOG(1226줄)대로 세션 작업 폴더에 있어 저장소 안에서 재현할 수 없습니다. 16:24의 0건은 LOG의 기록으로만 뒷받침됩니다.
  - 이번 점검(위 3)이 오늘 08:36에 다시 읽은 목록(17개 검색어)으로 595개 객체를 0건으로 확인하므로, 16:24 이후 추가된 객체까지 현재 시점에서 id로 다시 검색된 셈입니다.
- 한계(사실): 16:24에 쓴 목록의 값과 지우기 전에 쓴 값이 같은지는 증명되지 않았습니다(LOG 1283줄). 따라서 "지운 뒤 옛 값으로의 id 재검색"은 없고, 새로 읽은 값으로의 재검색(16:24)과 오늘의 재검색(08:36 목록)이 있습니다. 보드의 id는 바뀌지 않는 값이라는 것이 이 둘을 이어 주는 전제입니다(추론).

### 발견

| 심각도 | 곳 | 내용 |
| --- | --- | --- |
| 막힘 | 없음 | 걸린 객체, 금지 경로, 큰 blob 모두 0건입니다. |
| 고칠 것 | 없음 | 커밋 `c42098c`와 태그 메시지에 틀린 곳이 없습니다. |
| 참고 | `PUBLISH_CHECK.md` 4.2 | `--objects`의 N과 비교하는 "1의 객체 수"는 `main`만 가져온 클론 기준(594)입니다. 태그까지 올린다면 올릴 클론의 객체 수는 595입니다(태그 객체 1). 절차의 한 문장으로 태그 경우를 적어 두면 헷갈리지 않습니다. 이번에는 둘 다 설명이 됩니다. |
| 참고 | 태그와 참조 | 태그 객체의 `tagger` 줄은 신원 하나이고 검색은 0건입니다. 4.2절의 클론(`fetch --no-tags main`)에는 태그가 들어가지 않으므로 태그를 올리려면 `git push <원격> port-baseline`을 따로 해야 하고, 그 전에 태그 객체까지 같은 검색을 받았다는 것은 이 점검(595개)으로 확인됩니다. |
| 참고 | 신원 | 이름과 공개 메일 제공자 주소가 HEAD의 blob 내용에도 있습니다(위 6의 위치). 이력에서는 이미 드러나는 신원이므로 비밀은 아니지만, 문서에 주소를 두려는 것이었는지는 소유자의 판단입니다. |
| 참고 | `port/results/board_ids/` | 실행 폴더의 `events.log`와 `_ttsmi.json` 등에 `bus_id`가 들어 있습니다. 이것은 2026-12-08 14:50 사용자의 결정("메인보드 모델 이름과 PCI 버스 번호는 가리지 않는다")에 따른 것입니다. 값은 적지 않았습니다. |
| 참고 | id 재검색 | 위 7. 지운 직후의 id 검색은 없고(LOG가 시인), 새로 읽은 목록으로의 검색은 16:24와 이번 점검에 있습니다. 16:24의 결과는 저장소 안에서 재현되는 증거가 없고 LOG의 글입니다. |
| 참고 | `pub0_scan.py` | 변형 17개 중 15개를 대조가 잡았고 못 잡은 둘은 출력이 같은 동치 변형입니다. 홈 경로만 대소문자를 구분합니다. |
| 참고 | 내 검색의 범위 | 닿는 객체 595개만이 아니라 클론에 있는 모든 객체를 읽었고(같은 수), 압축·인코딩된 값, 바이트 순서가 뒤집힌 16진, 구분자로 끊긴 값은 찾지 않았습니다(`PUBLISH_CHECK.md` 4.5의 한계와 같습니다). |

### 경로 검사

```
python3 port/device/redact_paths.py --check port/results/PUB-0_verify.md; echo "exit $?"
```

## 3차: `port/results/PUB-0.md` 대조

검증 2026-12-11 KST. 대상은 최종판 `port/results/PUB-0.md`(1,402줄)의 요약, 1~4절, 부록, "사용자가 결정할 것"입니다. 같은 원칙(읽기 전용, 값 없음)을 지켰고, 저장소에서 바꾼 것은 이 문서의 이 절뿐입니다. `V=/tmp/claude-1000/s/582078103497/scratchpad/pub0/verify`.

### 요약

막힘 0건, 고칠 것 0건, 참고 5건. 확인한 값 약 120개(객체 수 12, 도구 출력 줄 8, 패턴·참고 수 22, 신원·내용 속 신원 12, 경로·크기 14, 태그·커밋·diff 줄 20, LOG 줄 번호와 인용 18, 명령·부록 4, 결정 목록 사실 8), 불일치 0.

### 1. 숫자와 사실

```sh
# 객체 수: A = ab24d43 에서 닿는 것 + 태그 객체, B = 모든 참조
(git rev-list --objects --no-object-names ab24d43; git rev-parse port-baseline) | sort -u | git cat-file --batch-check='%(objecttype)' | sort | uniq -c
git rev-list --objects --no-object-names --all | git cat-file --batch-check='%(objecttype)' | sort | uniq -c
git rev-list --all --objects | git cat-file --batch-check='%(objecttype) %(rest)' | awk '$1=="blob"||$1=="tree"' | cut -d' ' -f2- | awk 'NF' | sort -u | wc -l
for c in $(git rev-list --all); do git ls-tree -r -t --name-only $c; done | sort -u | wc -l
python3 -I $V/r3.py        # 내 코드, cloneV(= c42098c)의 모든 blob을 읽고 값 없이 수만 출력
(cd $V/../cloneB && python3 port/device/redact_paths.py --check --objects; echo "exit $?"; python3 port/device/redact_paths.py --check --tracked; echo "exit $?")
```

- 객체 수: 스캔 A 592(blob 338, tree 210, commit 43, tag 1), 스캔 B 595(339, 211, 44, 1)가 문서의 표와 같고 실제 저장소의 저장된 전부(595)와 reflog 줄(지금 39)도 같습니다. 클론 B에서 직접 센 595, 종류 같음, `fsck --unreachable --no-reflogs` 0줄.
- 도구 출력: 클론 B에서 `--objects` `0 of 595`, `--tracked` `0 of 276`, 둘 다 `exit 0`, 검색어 17/미검색 3. 문서의 글자 그대로 출력과 같습니다(A의 592는 내 계산(`rev-list --objects ab24d43` + 태그 객체)으로 ab24d43 + 태그 객체 = 592를 확인).
- 패턴별 수: 제 스크립트로 이름·id 검색어를 다시 만들어 객체 595개를 읽었을 때 0건(2차). 짧은 검색어(`BOARD_ID_HIGH` 3개, 토큰 단위): blob 12개 30곳, 일치. 필드 이름 뒤 값: blob 7개 58곳, 목록의 값과 같은 것 0, 일치.
- 참고 수(내 코드, 값 출력 없음): 메인보드 모델 blob 22개 22곳, PCI 주소 blob 111개 163곳, `bus_id` blob 123개 247곳. 일치. 이메일 형태 blob에서 10곳, 서로 다른 주소 5개, 공개 메일 서비스 2곳(주소 하나)과 예약 도메인 8곳(주소 넷)으로 문서의 "공개 1, 예약 4"와 같습니다.
- 신원: 이름 1, 주소 1, 쌍 1(author = committer = tagger), 주소 종류 공개 메일 서비스, 커밋 43(A)·44(B), 시간대 `+0900`만(88), 커미터 이름 = `origin` URL의 소유자 부분(예), `identities*.txt` 권한 600. 일치.
- 내용 속 신원: 이름 낱말 단위 blob 40개 46곳(부분 문자열로도 같음), 주소 blob 2개 2곳, HEAD에서 이름 `port/LOG.md` 40줄, `port/results/P-0.md` 350줄, `port/results/P-0_verify.md` 130, 164줄, 주소 같은 파일 165줄(1차에서 확인한 위치). 이름이 든 줄 42개 모두에 `tt-vggt`가 있어 "모두 `<이름>/tt-vggt`로 적은 곳"이 맞습니다.
- 경로·크기: 서로 다른 경로 293, `rev-list` 경로 253, 금지 경로 0(2차), blob 339개 합 11,045,996 B, 가장 큰 다섯 243,445 / 238,531 / 236,496 / 234,113 / 231,594 B, 5 MB·5,000,000 B 초과 0, 이진 blob 0, 새 `README.md` blob 7,264 B(옛 판 3,272 B). 모두 일치.
- 1절: 태그 객체 id(앞 7자 `f013c1e`)와 가리키는 커밋, 태거 날짜 `2026-12-11 08:37:40 +0900`, 메시지(`git for-each-ref --format='%(contents)'`와 문서의 코드 블록을 `diff`로 비교: 같음), `rev-list --count port-baseline..HEAD` = 1, 변경 파일은 `README.md`뿐(59 추가, 2 삭제), 로컬 `origin/main`이 `ab24d43`, tt-metal `describe` 출력 `v0.78.0-dev20260820-25-g8b98410e730`(`rev-list --count` 25). 모두 일치.
- 4절: `git diff port-baseline HEAD -- README.md`를 파일로 받아 문서의 diff 블록과 `cmp`: 글자까지 같음. 커밋 id 전체가 `git rev-parse HEAD`와 같음. 목록 (a)의 diff 줄 번호(12, 29, 44, 51, 60-63, 67, 68)를 diff 파일에서 grep으로 확인: 모두 맞음. 목록 (b): `.gitignore` 주석의 패턴 다섯, `.gitignore`의 패턴 12(`grep -v -E '^\s*(#|$)' .gitignore | wc -l`), `port/` 줄의 내용과 추적되는 `port/` 항목(`CONTEX.md device/ LOG.md PUBLISH_CHECK.md results/ stage1/`), `port/profile/` 무시와 추적 0 모두 참. 1차 검증 인용(막힘 0, 고칠 것 1, 참고 9, 그 파일 21줄, 값 26개, 32칸) 맞음.
- 2절: 인용과 줄 번호를 `sed -n <줄>p port/LOG.md`로 하나씩 대조했습니다. 1245, 1247, 1248, 1278, 1279, 1280, 1281, 1282, 1283, 1286줄과 15:00 항목의 1228~1233줄이 문서의 인용·번호와 맞습니다(말줄임 표시 "…"만 있고 고쳐 쓴 곳 없음). 15:01 직후의 재검색에서 id 값을 찾지 않았다는 것(1247줄)을 약화하지도 강화하지도 않았습니다. 16:24 검색은 "LOG가 적습니다"로 한정되어 있고 출력이 저장소에 없다는 것(`git grep` 결과 0)과 461 = `99a6da3`의 도달 객체 수(`62ec7a6`는 457, 더해진 객체 넷)를 같은 숫자로 확인했습니다. `99a6da3`(15:01:18)과 `ad31bf6` 사이에 커밋이 없다는 것도 같습니다(`git log 99a6da3..ad31bf6` 1줄). `PUBLISH_tools_verify.md` 46줄과 214줄의 인용도 맞습니다.
- 3절의 대조 수(63/63, 6/6, 37/37)는 도구 출력이어서 제가 다시 계산하지 않았고, 부록 스크립트를 2차에서 제 변형 시험(17개 중 15개 검출)으로 검토한 것이 근거입니다.

### 2. 명령과 부록

- 문서가 적은 명령 가운데 클론·객체 수·종류별 수·`fsck` 줄 수·두 번의 도구 실행을 클론 B와 실제 저장소에서 읽기 전용으로 다시 돌려 문서의 숫자를 얻었습니다(위 1).
- 부록: 문서의 코드 블록을 `sed`로 잘라 파일로 만든 뒤 `cmp`로 비교했습니다. `sed -n 540,1300p port/results/PUB-0.md > $V/app_scan.py; cmp $V/app_scan.py $S/pub0_scan.py`는 같음(761줄), `sed -n 1306,1384p … > $V/app_ctl.sh; cmp $V/app_ctl.sh $S/pub0_control.sh`도 같음. `$S`는 `/tmp/claude-1000/s/582078103497/scratchpad/pub0`. 2차에서 검토한 스크립트와 같은 경로·같은 줄 수(761)입니다.

### 3. "패턴 이름과 수만" 규칙

내 메모리의 검색어(홈 경로, 로그인 이름, 호스트 이름과 첫 마디, 메인보드 모델, 신원의 이름·주소, id 값과 변형)를 `PUB-0.md`의 바이트에 대소문자 무시로 찾았습니다. 모든 항에서 0건. 도구 `--check`도 `0 of 1 file(s) …`입니다. 절대 홈 경로 대신 `~`, `$HOME`, `$W`가 쓰였고 `/home/…`는 가짜 값(`fakeusr9q`, `otherperson`)과 규칙 이름뿐입니다. `W=/tmp/claude-1000/…`는 홈 경로가 아닙니다.

### 4. "사용자가 결정할 것"과 서술

- 이 절은 문서의 마지막 절이고(1387줄, 부록 뒤) 열두 항이 사실을 쓰고 선택지만 늘어놓을 뿐 고르지 않습니다.
- 빠진 것 대조: 이름·주소가 내용에도 있음(1항), 태그를 따로 push해야 함과 594 대 595(3항), 16:24 출력이 저장소에 없음(8항), 커밋하지 않은 파일(4항), 추적도 무시도 안 된 폴더(5항: `probe/` 69개 파일 228,938,069 B, `.vscode/` 1개, `vggt-omega/`가 자기 `.git`을 가짐은 모두 제 재계산과 같음), README의 낡은 줄(6항), 옛 id 값과 새 id 값을 견주지 못함(11항), 2차의 `bus_id` 항(10항), 2차의 `pub0_scan.py` 한계(3.9절)가 모두 있습니다. 빠진 것은 찾지 못했습니다.

### 발견

| 심각도 | 곳 | 내용 |
| --- | --- | --- |
| 막힘 | 없음 | 틀린 숫자, 값의 노출, 1절~4절의 거짓 문장을 찾지 못했습니다. |
| 고칠 것 | 없음 | |
| 참고 | 2.3절 3번(`PUB-0.md` 2.3절)과 결정 8항 | LOG 1286줄의 "지금까지 커밋은 하지 않았습니다"와 `99a6da3`(15:01:18)을 불일치로 적었습니다. 사실은 맞습니다(`99a6da3`은 15:01의 LOG 항목을 담은 커밋). 다만 1286줄은 같은 줄의 앞 문장("두 구현 에이전트의 수정 → … → 커밋") 다음의 묶음, 곧 16:24 이후의 작업에 대한 말로 읽을 수도 있습니다. 문서는 사실만 적었고 해석을 붙이지 않았으므로 그대로 두어도 됩니다. |
| 참고 | 결정 1항, 12항, 3.9절 | "비공개 저장소에는 `ab24d43`까지 이미 올라가 있습니다"와 "비공개 저장소에 push한 뒤에 했고"의 근거는 로컬 참조 `origin/main`(= `ab24d43`)과 조율 세션의 말이고, 저장소 안의 문서나 명령으로 확인되지는 않습니다(원격이 둘 설정돼 있음은 `git remote -v`가 두 줄을 내는 것까지만 확인, 이름·주소는 안 봄). 문서가 3.1절에서 "GitHub 쪽에는 접속하지 않았습니다"라고 밝히므로 틀리지는 않습니다. |
| 참고 | 2.1절 끝 "답" 문장 | "16:24에 16:23에 보드에서 새로 읽은 목록으로…"의 "16:24에 16:23에"가 어색합니다. 뜻은 LOG와 같습니다. 고치려면 "16:24에, 16:23에 보드에서 새로 읽은 목록으로". |
| 참고 | 4절 | 1차 이후의 수정 셋을 "아직 재검증되지 않았습니다"라고 적은 문장은 제 2차(`c42098c`의 세 수정 확인, 범위 줄 여덟 경계, 문구)로 재검증된 상태입니다. `## 검증` 절이 비어 있으므로(예상대로 조율 세션의 자리표시자 한 줄) 거기서 채우면 됩니다. |
| 참고 | `## 검증`(531줄) | 조율 세션의 자리표시자 한 줄만 있습니다(예상대로). 부록 앞에 있고 마지막 절이 아닙니다. |

### 경로 검사

```
python3 port/device/redact_paths.py --check port/results/PUB-0_verify.md port/results/PUB-0.md; echo "exit $?"
```
