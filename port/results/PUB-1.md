# PUB-1: 공개 전 정리와 재스캔

**PUB-2(2026-12-11)에서 고친 것**: 부록에 있던 스크립트 여덟 개의 전문을 뺐고(사용자 지시: 문서에 스크립트 전문을 싣지 않음), 그 자리에 줄 수와 sha256만 남겼습니다. 명령 목록 안에 here-document로 들어 있던 스크립트 본문 가운데 15줄이 넘는 넷(부록 셋, 6.4절 하나)도 한 줄 자리표시로 바꿨습니다. 그래서 727줄의 "아래는 마지막 판의 전문입니다"와 7절의 "4번의 스크립트는 이 문서의 부록에 전문이 있습니다"는 빼기 전의 글에 대한 말입니다. 이 문서가 적는 커밋 해시 `72173a6`, `5a634e3`, `c2c18b2`, `ebb5763`, `c23e647`은 PUB-2의 이력 고치기 전의 해시이고 지금 이력에는 없습니다(대응 표는 `port/results/PUB-2.md`). "검증" 절의 "부록의 코드 블록 8개는 스크립트 파일과 `cmp`로 같음"은 빼기 전의 글에 대한 것입니다. `port/results/PUB-0.md` 부록의 가짜 값은 PUB-2에서 자리표시로 바뀌었으므로, 이 문서가 그 값의 줄 번호(1343~1345줄)로 적은 내용은 고치기 전의 판에 대한 것입니다. 그 밖의 본문, 숫자, 표는 바꾸지 않았습니다.

2026-12-11 09:22~09:38 KST(4번), 09:42~09:51 KST(1-3, 5, 6번), 09:54~09:58 KST(스캔 D와 3, 4, 5번 보충)(`date`), 구현 에이전트. 7번과 검증 절은 조율 세션이 채웠습니다(10:05). 검증: `port/results/PUB-1_verify.md`(별도 검증 에이전트, A~D차). **검증 뒤 수정, 재검증 안 됨**(조율 세션, 2026-12-11 10:05): "검증" 절에 적은 곳들입니다.

최종 HEAD는 `c23e647ee4714cc13f7c160311e1e4aa3c63b51d`입니다. 마지막 스캔(6.5의 스캔 D)은 `main` = `c23e647ee4714cc13f7c160311e1e4aa3c63b51d`, 태그 `port-baseline` = `f013c1e958a617a6860bdc76ecd469384fb71c4a` → `ab24d4344561a06ad1db4650eb0fe0df9e64d711`에 대해서만 맞습니다.

이 문서에는 식별자의 값(홈 경로, 로그인 이름, 호스트 이름, 보드·ASIC id, 커밋 작성자의 이름·이메일)을 적지 않습니다. 경로는 `~/...`, 저장소 기준 경로, 또는 `$W1/...`(`W1=/tmp/claude-1000/s/582078103497/scratchpad/pub0/pub1`)로 적습니다.

## 요약

| 항목 | 결과 | 절 |
|---|---|---|
| 1 `.gitignore`와 probe 두 파일 | `5a634e3`(09:40:26): `.gitignore`에 7줄 덧붙임(기존 줄 변경 0, `probe/*`와 `!` 두 줄), `probe/REPORT.md` 318줄 42,819 B, `probe/reuse_table.md` 289줄 55,302 B. 훅 `0 of 284 file(s)`, 검증자 A2 `0 of 2 file(s)`, 스캔 C에서 두 파일에 걸린 칸 0. `probe/`의 나머지 101개 파일은 무시됩니다. 두 파일은 저장소에 없는 파일(무시되는 `probe/`, `~/explore_vggt_omega/`, `~/tt-vggt/`, `~/tt-metal/`, 상류 소스)을 가리키고 문장은 한국어입니다. | 1 |
| 2 README Project structure | `c2c18b2`(09:40:27): 구조 블록 3줄 추가, 2줄 삭제(`.gitignore` 줄, `port/` 줄 고침, `probe/` 줄 더함). 세 줄 모두 명령으로 다시 확인했습니다. `models/` 하위 줄과 `port/CONTEX.md`의 옛 블록은 그대로입니다. | 2 |
| 3 LOG 정정 항목 | `ebb5763`(09:41:26): `port/LOG.md`에 57줄 덧붙임(지운 줄 0). 정정 항목은 1625-1633줄이고 정정 셋(1283줄 둘, 1286줄 하나)을 담습니다. 검증자의 문구 고침 둘을 반영했습니다. 그 뒤 `c23e647`(09:53:38)이 `port/LOG.md`에 10줄을 덧붙여(지운 줄 0, 1635-1643줄) "09:41 PUB-1" 항목의 `omega_mirror.py` 문장 하나를 정정하고 `PUB-0.md` 부록의 가짜 값을 적었습니다. | 3 |
| 4 Apache-2.0 조건 점검 | (a) `third_party/APACHE-2.0.txt`는 `/usr/share/common-licenses/Apache-2.0`과 바이트 동일합니다(202줄, 11,358 B). 구조 요소가 모두 있고, 부록의 자리표시 `[yyyy]`, `[name of copyright owner]`는 그대로입니다. `41ad3e4`에서 들어온 뒤 바뀐 적이 없습니다. (b) 이력 전체의 경로 282개(모두 HEAD에 있음, 이름 바뀜·삭제 0)를 tt-vggt `51e97e7`의 텍스트 파일 21개와 견주었습니다. 측정 "강함"은 3개이고 모두 NOTICE에 있습니다. NOTICE에 없는데 tt-vggt 함수 본문과 연속으로 같은 줄을 담은 파일이 1개입니다(`models/tests/test_ttvggt_runner_host.py`, 측정 "약함", 원본 넷, 그대로 같은 연속 8줄). NOTICE의 7줄 가운데 측정 근거가 약한 것이 3개, FLOOR 아래가 1개(`omega_mirror.py`)입니다. NOTICE의 원본 경로는 모두 내보내기본에 있습니다. 이력에만 있던 파생 파일은 없습니다. (c) NOTICE의 7개 파일은 모든 판의 1-2줄에 저장소, 커밋, 원본 경로, Apache-2.0, "Modified (수정함)"을 적습니다. 수정 시점은 적혀 있지 않습니다. 4(c): 원본 여섯 파일에 저작권·SPDX·저자 줄이 없습니다. 4(d): 원본 커밋에 `NOTICE`·`LICENSE` 파일이 없습니다. | 4 |
| 5 PUB-0 파일 커밋 | `72173a6`(09:21:15): 파일 8개(1,889줄 추가), 훅 `0 of 282 file(s)`. 태그 뒤 오늘의 커밋은 6개(`c42098c`, `72173a6`, `5a634e3`, `c2c18b2`, `ebb5763`, `c23e647`)이고 모두 훅을 거쳤습니다. push 없음. | 5 |
| 6 새 클론 재스캔 | 스캔 D(최종, `main` = `c23e647…`, 태그 그대로): 클론 623 = 실제 저장소 623(blob 351, tree 222, commit 49, tag 1), 닿지 않는 객체 0. 도구 `0 of 623 object(s)`, `0 of 284 file(s)`, 둘 다 `exit 0`. 가리는 대상 패턴 0, 금지 경로 0, 5 MB 넘는 blob 0, 이진 blob 0, 대조 63/63, 6/6, 37/37. 앞 HEAD `ebb5763`의 스캔 C(619)와의 차이는 새 `port/LOG.md` 하나가 더한 것뿐입니다(객체 +4, PCI +1/+1, `bus_id` +1/+4, 내용 속 커밋 이름 +1/+1). 스캔 B와 C 사이에 참고 수 칸 다섯(토큰 형태, 개인 키, GPU UUID, MAC, 다른 홈 경로)이 0에서 1-3이 된 것은 모두 `PUB-0.md` 부록의 가짜 값입니다. | 6 |
| 7 작업 폴더 삭제 | 10:04:34에 `/tmp/claude-1000/s/582078103497/scratchpad/pub0`을 통째로 지웠습니다(파일 2,440개, 63,669,775 B: 클론 일곱, identities 파일 넷, 스크립트와 출력, tt-vggt export 둘). 남은 것 없음. | 7 |

## 1. `.gitignore`와 probe 두 파일

커밋 `5a634e3`(2026-12-11 09:40:26, `chore: ignore editor settings, upstream clone and probe folder; add probing report and reuse table`). 파일 셋, 614줄 추가. 훅 출력은 `0 of 284 file(s) …`입니다(조율 세션의 기록).

`git show 5a634e3 -- .gitignore`의 차이 부분(그대로. 커밋 머리의 작성자 줄은 신원 값이라 `--format=`으로 뺐습니다):

```diff
diff --git a/.gitignore b/.gitignore
index 2bd98f1..1176277 100644
--- a/.gitignore
+++ b/.gitignore
@@ -13,3 +13,10 @@ __pycache__/
 .pytest_cache/
 generated/
 port/profile/
+
+# Added 2026-12-11 (PUB-1): editor settings, the upstream source clone, the probing-stage folder
+.vscode/
+vggt-omega/
+probe/*
+!probe/REPORT.md
+!probe/reuse_table.md
```

- 덧붙임뿐입니다(`+` 7줄, `-` 0줄). 앞의 열두 패턴은 그대로입니다.
- `probe/`가 아니라 `probe/*`인 이유: git은 무시된 폴더 안의 파일을 `!` 규칙으로 다시 넣지 못합니다. 검증자가 임시 저장소에서 확인했습니다(`port/results/PUB-1_verify.md` A1, git 2.34.1). `probe/`와 `!` 두 줄이면 `git add -A --dry-run`이 두 파일을 올리지 않습니다. `probe/*`와 `!` 두 줄이면 두 파일만 올립니다. 하위 폴더의 같은 이름(`probe/sub/REPORT.md`)은 무시됩니다(예외는 정확히 두 경로).
- 검증자의 확인(A1, 커밋 전 작업 트리): `git status --short --untracked-files=all`이 네 줄뿐, `git ls-files -ci --exclude-standard` 0줄, `git add -A --dry-run`이 `.gitignore`, `README.md`, `probe/REPORT.md`, `probe/reuse_table.md` 네 줄뿐.
- HEAD `ebb5763`에서 다시 돌린 것(그 뒤의 `c23e647`은 `port/LOG.md`만 바꿈): `git ls-files probe`는 `probe/REPORT.md probe/reuse_table.md`입니다. `find probe -type f | wc -l`은 103이고, `git status --porcelain --ignored --untracked-files=all -- probe`의 `!!` 줄은 101개입니다(무시되는 나머지 101개 파일). `git ls-files -ci --exclude-standard | wc -l`은 0입니다. `git check-ignore -v probe/x`는 `.gitignore:20:probe/*`입니다. `git status --short`에는 `port/results/PUB-1.md`, `port/results/PUB-1_verify.md` 두 줄만 나옵니다.

두 파일:

| 파일 | 줄 | 크기 | 훅(커밋 때, 커밋 전체) | 검증자 A2(두 파일) | 스캔 C(6절) |
|---|---|---|---|---|---|
| `probe/REPORT.md` | 318 | 42,819 B | `0 of 284 file(s)` | `0 of 2 file(s)`, `exit 0`. 자체 메모리 스캔 모든 항 0 | 걸린 칸 0(가리는 대상, 참고 수, 추가 참고 수 모두. `$W1/new_hits.py`) |
| `probe/reuse_table.md` | 289 | 55,302 B | 같음 | 같음 | 같음 |

- 들어 있지 않은 것(검증자 A2, 이 문서가 `grep`으로 다시 셈): `/home/`, `/Users/` 0곳, 토큰 형태 0곳, 이메일 형태 0곳, 코드 펜스 0개. `@`는 파일마다 한 곳이고 이메일이 아닙니다(`REPORT.md`는 커밋 표기 `` `vggt-omega` @ `48b23c8` ``, `reuse_table.md`는 연산 표기 `Scatter @ reg`).
- 저장소에 없는 파일을 가리키는 곳(경로 모양 문자열의 수, 이 문서의 `grep -o -E`):

| 가리키는 곳 | `REPORT.md` | `reuse_table.md` |
|---|---|---|
| `~/explore_vggt_omega/` | 1 | 0 |
| `~/tt-vggt/` | 1 | 2 |
| `~/tt-metal/` | 0 | 1 |
| `~/tt-vggt-omega/`(무시되는 `probe/`, `weights/`) | 2 | 0 |
| `ref/…`, `device/…`(무시되는 `probe/`의 나머지, `probe/` 접두 포함) | 12곳(8줄) | 14곳(13줄) |
| 상류 소스 경로 `vggt_omega/models`, `heads`, `layers` | 0 | 4곳(2줄) |
| tt-vggt 경로 `models/demos/vggt/` | 0 | 1 |
| `facebookresearch/vggt-omega` | 1 | 0 |

- 글: 문장은 한국어이고, 식별자, 경로, 표의 이름은 ASCII입니다. 글자 가운데 한글 음절의 비율은 `REPORT.md` 0.65(한글 음절 8,695, ASCII 영문자 4,650), `reuse_table.md` 0.40(8,210, 12,448)입니다.
- 가중치 파일 이름이 `REPORT.md`에 두 번 있고 가중치 자체는 없습니다(검증자 A2).
- 두 파일은 tt-vggt `51e97e7`의 텍스트 파일과 같은 의미 있는 줄이 0줄입니다(4.6).

## 2. README Project structure

커밋 `c2c18b2`(2026-12-11 09:40:27, `docs: align README project structure with the repository`). 훅 출력은 `0 of 284 file(s) …`입니다(조율 세션의 기록).

`git show --format= c2c18b2 -- README.md`(그대로):

````diff
diff --git a/README.md b/README.md
index b29fd69..2d83ab7 100644
--- a/README.md
+++ b/README.md
@@ -88,10 +88,11 @@ tt-vggt-omega/
   NOTICE                       # which files derive from changh95/tt-vggt @51e97e7 (Apache-2.0)
   third_party/APACHE-2.0.txt   # Apache-2.0 license text
   README.md                    # noncommercial research use only; states use of the VGGT-Omega Research Materials
-  .gitignore                   # weights/ .venv-gpu/ golden/ probe/ref/*.pt probe/device/*.pt
+  .gitignore                   # weights/ golden/ .venv-gpu/, Python caches, generated/ port/profile/ port/BOARD.lock, probe/* except REPORT.md and reuse_table.md, vggt-omega/ .vscode/
   models/demos/vggt_omega/tt/  # port code
   models/tests/                # host proofs, fake-ttnn dry run
-  port/                        # LOG.md, results/, stage1/, profile/
+  port/                        # CONTEX.md, LOG.md, PUBLISH_CHECK.md, device/, results/, stage1/ (port/profile/ is ignored raw profile data)
+  probe/                       # REPORT.md, reuse_table.md from the probing stage; the rest of probe/ is not committed
   golden/                      # reference tensors, never committed
 ```
 
````

줄별 확인(HEAD `ebb5763`에서 다시 돌림. 그 뒤의 `c23e647`은 `port/LOG.md`만 바꿈):

| README 줄(HEAD) | 명령 | 출력 |
|---|---|---|
| 91 `.gitignore` | `grep -v -E '^\s*(#\|$)' .gitignore \| tr '\n' ' '` | `weights/ .venv-gpu/ golden/ probe/ref/*.pt probe/device/*.pt probe/ref/t5_inputs/ port/BOARD.lock __pycache__/ *.pyc .pytest_cache/ generated/ port/profile/ .vscode/ vggt-omega/ probe/* !probe/REPORT.md !probe/reuse_table.md`(패턴 17개). 주석이 따로 적지 않은 `probe/ref/*.pt`, `probe/device/*.pt`, `probe/ref/t5_inputs/`는 `probe/*` 안에 듭니다. "Python caches"는 `__pycache__/`, `*.pyc`, `.pytest_cache/`입니다. |
| 94 `port/` | `git ls-files port \| awk -F/ '{print ($3=="") ? $2 : $2"/"}' \| sort -u`, `git ls-files port/profile \| wc -l`, `git check-ignore -v port/profile/x` | `CONTEX.md device/ LOG.md PUBLISH_CHECK.md results/ stage1/`, `0`, `.gitignore:15:port/profile/	port/profile/x` |
| 95 `probe/` | `git ls-files probe`, `git check-ignore -v probe/x` | `probe/REPORT.md probe/reuse_table.md`, `.gitignore:20:probe/*	probe/x` |
| 블록 전체 | `git ls-tree --name-only HEAD`, `git check-ignore -v golden/x` | `.gitignore LICENSE NOTICE README.md models port probe third_party`(모두 블록에 있음), `.gitignore:4:golden/	golden/x` |

- 바뀌지 않은 줄: `models/` 줄은 `models/demos/vggt_omega/tt/`와 `models/tests/` 둘뿐입니다. `git ls-files models/demos/vggt_omega`의 직속 항목은 `__init__.py metrics.py reference/ tt/`이고, `__init__.py`, `metrics.py`, `reference/`는 블록에 없습니다(이번 변경 밖, 검증자 A3 참고도 같음).
- `port/CONTEX.md` 37-48줄에는 옛 블록이 그대로 있습니다(`.gitignore` 줄 `# weights/ .venv-gpu/ golden/ probe/ref/*.pt probe/device/*.pt`, `port/` 줄 `# LOG.md, results/, stage1/, profile/`, `probe/` 줄 없음). 작업 지시 문서이고 `41ad3e4`(2026-12-06) 뒤로 바뀌지 않았습니다.

## 3. LOG 정정 항목

커밋 `ebb576344809dfc3a1b7e0c70dc5bfafb41678df`(2026-12-11 09:41:26, `docs: log PUB-1 instruction and corrections to the 2026-12-08 16:24 entry`). 훅 출력은 `0 of 284 file(s) …`입니다(조율 세션의 기록).

- `git show ebb5763 --stat`: `port/LOG.md | 57 +++…`, `1 file changed, 57 insertions(+)`. `git diff c2c18b2 ebb5763 -- port/LOG.md | grep -c '^-[^-]'`은 `0`입니다(지운 줄·바꾼 줄 0). 덩어리는 `@@ -1574,3 +1574,60 @@` 하나로, 파일 끝에 덧붙였습니다.
- 더한 항목 둘(HEAD의 `port/LOG.md`, 1633줄): `### 09:41 PUB-1: 사용자 답과 지시 (…)` 1578줄, `### 09:41 앞 항목 정정: 2026-12-08 16:24 항목의 세 곳 (PUB-1 3번)` 1625-1633줄(정정 1은 1628줄, 정정 2는 1629줄부터, 정정 3은 1633줄).
- 정정 1(1283줄 "15:07 항목의 빈 곳"): "15:07" 제목은 없고, 그 빈 곳은 "15:01" 항목의 1247줄에 적혀 있습니다. 그 항목을 가리킨 것으로 보인다는 말에 추론 표시를 붙였습니다.
- 정정 2(1283줄 "필드별 개수와 길이는 같음: 7, 16, 5, 10, 10, 10"): 기록으로 뒷받침되지 않습니다. 개수는 `ASIC_ID`가 옛 1, 새 0이고, 옛 길이는 `BOARD_ID_HIGH`와 `ASIC_ID`의 것만 적혀 있습니다.
- 정정 3(1286줄 "지금까지 커밋은 하지 않았습니다"): 15:01:18의 `99a6da3`(`port/LOG.md` 43줄 추가, "14:50", "15:00", "15:01" 항목)이 빠진 범위의 문장이고, 461 = 457 + 4(커밋 1, 트리 2, blob 1)입니다.
- 검증자의 문구 고침 둘(`port/results/PUB-1_verify.md` A4, 커밋 전에 검증자의 글로 반영): (1) 정정 1의 "'15:07 항목'은 '15:01 항목'으로 읽습니다"를 추론 표시를 붙인 문장으로 바꿈(HEAD 1628줄에 "(추론: 내용이 1247줄과 맞고, 15:07 제목은 없음)"이 있음). (2) 정정 3의 "이 파일 어디에도 적혀 있지 않았습니다"(PUB-0 항목 1571줄이 이미 적음)와 "맞는 문장은 …"(추정)을 기록 범위의 문장으로 바꿈(HEAD 1633줄에 "이 파일에서 처음 적는 곳은 2026-12-11 \"09:05\" 항목의 1571줄입니다"와 "(이 커밋을 빼려던 뜻인지는 기록에 없음)"이 있음).

**두 번째 정정 항목(`c23e647`).** 커밋 `c23e647ee4714cc13f7c160311e1e4aa3c63b51d`(2026-12-11 09:53:38, `docs: log a correction to the PUB-1 entry and a note on the PUB-0 control values`). 훅 출력은 `0 of 284 file(s) …`입니다(조율 세션의 기록).

- `git show c23e647 --stat`: `port/LOG.md | 10 ++++++++++`, `1 file changed, 10 insertions(+)`. `git diff ebb5763 c23e647 -- port/LOG.md | grep -c '^-[^-]'`은 `0`입니다(지운 줄·바꾼 줄 0). 덩어리는 `@@ -1631,3 +1631,13 @@` 하나로, 파일 끝에 덧붙였습니다. HEAD의 `port/LOG.md`는 1643줄입니다.
- 제목(1635줄): `### 09:54 앞 항목 정정: 2026-12-11 "09:41 PUB-1" 항목의 한 곳, 그리고 `PUB-0.md` 부록의 가짜 값`. 항목은 1635-1643줄입니다.
- 정정하는 것: "09:41 PUB-1" 항목 1621줄의 `omega_mirror.py` 문장입니다. 그 줄은 `omega_mirror.py` 10줄에 대한 관찰을 두 쪽(구현, 검증)이 같게 보고한 것처럼 적었고, 원본이 "다르다"고 적었습니다. 정정 항목은 10줄의 관찰이 구현 에이전트의 보고이고, 파일 1줄은 `NOTICE`와 같은 원본을 적으며 10줄은 `block_forward`에 원본을 하나 더 적는다고 바로잡습니다(검증 C차 C2의 고칠 것 1). 검증이 C차에서 본 것(원본 625-707줄의 의미 있는 줄 68개 가운데 이 파일과 글자 그대로 같은 줄 0개)도 적습니다.
- 함께 적은 것: `PUB-0.md` 부록의 가짜 값(1343-1345줄 등, `72173a6`부터 이력에 있음). 고치지 않았고 결정 목록으로 갑니다(16번).
- 제목의 시각과 커밋 시각: 제목은 09:54이고 커밋 시각은 09:53:38입니다. 조율 세션의 기록으로는 제목을 쓸 때 `date`가 09:53:18이었고 분을 올려 적었습니다.

## 4. Apache-2.0 조건 점검

점검만 했고 고친 것은 없습니다. 저장소에 만든 파일은 이 문서 하나입니다. 대상은 HEAD `72173a6`입니다. 작업 트리에서는 다른 에이전트가 `.gitignore`와 `README.md`를 고치는 중이어서(그 뒤 `5a634e3`, `c2c18b2`로 커밋됨), `README.md`는 HEAD 판을 읽었습니다. `ebb5763`과 최종 HEAD `c23e647`(둘 다 경로 284개)에서 `derive_scan.py`를 다시 돌린 측정 절의 출력은 `72173a6` 때와 글자까지 같습니다(`$W1/derive_scan_ebb5763.out`, `$W1/derive_scan_c23e647.out`). `NOTICE`와 `third_party/`는 작업 트리에 차이가 없습니다(`git status --short`, `git diff --stat HEAD`). tt-vggt 원본은 `~/tt-vggt`에서 `git archive 51e97e7`로 `$W1/ttvggt`에 풀어 읽었습니다(파일 25개, `~/tt-vggt`에는 쓰지 않음). NOTICE의 원본 여섯 파일은 내보내기본의 `git hash-object`와 `git -C ~/tt-vggt rev-parse 51e97e7:<경로>`가 같습니다. 보드, pytest, 네트워크는 쓰지 않았습니다. 이 절은 사실만 적고 준수 여부는 판단하지 않습니다.

### 4.1 (a) `third_party/APACHE-2.0.txt`가 전문인지

파일의 사실(`$W1/apache_check.py`, `wc`, `sha256sum`, `git`):

| 항목 | 값 |
|---|---|
| 줄 수, 크기 | 202줄(줄바꿈 202개), 11,358 B |
| sha256 | `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30` |
| git blob | `d645695673349e3947e8e5ae42332d0ac3164cd7`(`/usr/share/common-licenses/Apache-2.0`의 `git hash-object`와 같음) |
| 글자 | ASCII만, CR 0, 탭 0, 줄 끝 공백 0, 마지막 줄바꿈 있음. 1줄은 빈 줄 |
| 들어온 커밋 | `git log --all --follow`: `41ad3e4 2026-12-06 17:31:10 +0900 chore: scaffold repository and license files` 한 줄뿐입니다. 이 경로를 바꾼 커밋은 없습니다(blob 1개). |
| LOG의 기록 | `port/LOG.md` 36줄: "`third_party/APACHE-2.0.txt`는 apache.org의 `LICENSE-2.0.txt`(11,358 B, sha256 `cfc7749b96f6…bc523d30`)입니다." 잰 sha256과 앞뒤가 같습니다. |

구조 검사(스크립트가 줄 단위 정규식으로 찾음, 줄 번호는 파일의 줄 번호):

| 요소 | 줄 |
|---|---|
| 제목 `Apache License` | 2 |
| `Version 2.0, January 2004` | 3 |
| `http://www.apache.org/licenses/` | 4 |
| `TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION` | 6 |
| 1. Definitions. | 8 |
| 2. Grant of Copyright License. | 67 |
| 3. Grant of Patent License. | 74 |
| 4. Redistribution. / (a) / (b) / (c) / (d) | 90 / 95 / 98 / 101 / 107 |
| 5. Submission of Contributions. | 131 |
| 6. Trademarks. | 139 |
| 7. Disclaimer of Warranty. | 144 |
| 8. Limitation of Liability. | 154 |
| 9. Accepting Warranty or Additional Liability. | 166 |
| `END OF TERMS AND CONDITIONS` | 177 |
| `APPENDIX: How to apply the Apache License to your work.` | 179 |
| 부록 견본 `Copyright [yyyy] [name of copyright owner]` | 190 |
| 견본 `Licensed under the Apache License, Version 2.0 (the "License");` | 192 |
| 견본 `http://www.apache.org/licenses/LICENSE-2.0` | 196 |
| 견본 마지막 줄 `limitations under the License.` | 202(파일의 마지막 줄) |

- 모든 요소가 있고 위 순서대로 나옵니다(스크립트 출력 `all found elements in ascending line order: True`).
- 본문의 대괄호 표현은 `[name of copyright owner]`, `[yyyy]` 둘뿐이고 자리표시 그대로입니다.

로컬 사본과의 비교(네트워크 없음). "정규화"는 CRLF를 LF로, 줄 끝 공백을 지우고, 앞뒤의 빈 줄을 지운 것입니다. diff는 정규화한 줄의 `difflib.unified_diff`에서 `+`/`-` 줄 수입니다.

| 비교 대상 | 크기 | 바이트 같음 | 정규화 뒤 같음 | diff(+/- 줄) |
|---|---|---|---|---|
| `/usr/share/common-licenses/Apache-2.0` | 11,358 B, 202줄 | 예 | 예 | 0 |
| `~/tt-metal/LICENSE` | 10,173 B, 176줄 | 아니오 | 아니오 | 25. 정규화한 줄로 견주면 이 저장소 파일의 178-202줄(빈 줄 1줄과 부록 24줄)이 없고 나머지는 같습니다(스크립트의 `--detail` 출력은 `-` 줄 25개뿐). |

다른 로컬 사본 전체: `~/tt-metal`(읽기만), `~/miniconda3/lib/python3.14/site-packages`, `~/.local/lib`, `~/tt-metal/python_env/lib`, `~/tt-vggt-omega/.venv-gpu/lib`, `/usr/lib/python3/dist-packages` 아래의 `LICENSE*`/`LICENCE*`/`COPYING*` 파일과 `*.dist-info/licenses/` 아래 파일 가운데, 앞 60줄에 `Apache License`와 `Version 2.0, January 2004`가 있는 것 158개(내용 67가지)를 견주었습니다.

| 묶음 | 파일 수 | 결과 |
|---|---|---|
| 바이트 같음 | 25 | 시스템 사본 1, `~/miniconda3` 3, `~/tt-metal/.cpmcache` 5, `~/tt-metal/python_env` 9, `~/tt-vggt-omega/.venv-gpu` 7. sha256이 모두 `cfc7749b…`입니다. |
| 정규화 뒤만 같음 | 23 | 21개(내용 1가지, 11,357 B)는 이 파일에서 첫 바이트(첫 빈 줄)를 뺀 것과 바이트 같습니다(표본 1개를 `cmp`로 확인, 21개는 sha256이 같음). 2개(내용 1가지, 11,357 B)는 이 파일에서 마지막 줄바꿈을 뺀 것과 바이트 같습니다(표본 1개를 `cmp`로 확인). |
| 다름 | 110 | 부록의 자리표시를 채운 것(예: `Copyright 2023 Tenstorrent Inc.`), 중괄호 자리표시, `https` 주소, 부록이 없는 것(`~/tt-metal/LICENSE` 등), 다른 라이선스와 한 파일에 묶인 것 등입니다. 전체 목록은 `$W1/apache_check.out`에 있습니다. |

답(사실): `third_party/APACHE-2.0.txt`는 이 기기의 `/usr/share/common-licenses/Apache-2.0`과 바이트 같고, 같은 바이트의 사본이 다른 24곳에 있습니다. `~/tt-metal/LICENSE`와는 부록이 없는 점만 다릅니다.

독립 검증(`port/results/PUB-1_verify.md` B1)도 `/usr/share/common-licenses/Apache-2.0`과 바이트 같다고 적습니다. 같은 절은 `~/tt-metal/LICENSE`가 "첫 줄부터 다르다"고 적고 파이썬 `site-packages`에서 같은 사본을 찾지 못했다고 적습니다. 이 문서의 수는 4.1의 명령으로 잰 것입니다(`~/tt-metal/LICENSE`의 1줄은 `Apache License`이고 이 파일의 1줄은 빈 줄입니다. 찾은 폴더는 4.1에 적었습니다).

### 4.2 (b) NOTICE가 tt-vggt에서 온 파일을 모두 적는지

#### 4.2.1 방법

- 전체 집합: `git log --all -M -C --raw`에 나오는 모든 경로와 HEAD의 추적 파일. 참조는 `refs/heads/main`, `refs/remotes/origin/main`, `refs/tags/port-baseline` 셋이고 커밋은 45개입니다. 경로 282개 = HEAD 추적 파일 282개입니다. 상태 수는 A 282, M 105이고 R, C, D는 0입니다. 그래서 이력에만 있는 경로와 이름이 바뀐 경로는 없습니다. 모든 판의 blob 345개를 읽었고, 282개 모두 텍스트입니다(앞 64 KiB에 NUL 없음).
- 내보내기본: 파일 25개 가운데 텍스트 21개(PNG 4개 제외). 최상위 항목은 `.gitignore`, `DEVICE_VALIDATION.md`, `GPU_COMPARISON.md`, `README.md`, `TODO.md`, `co3d_eval_results.md`, `eval_vggt.py`, `make_demo.py`, `media/`, `models/`, `profile_tracy.sh`, `results.tsv`, `test_vggt.py`입니다. 지시가 예로 든 `run_stage1`, `env.sh`라는 파일은 내보내기본에 없습니다.
- 근거 1(선언): 파일 자신의 글(모든 판)에서 `tt-vggt`, `tt_vggt`, `ttvggt`, `changh95`, `51e97e7`, tt-vggt 파일 이름(`.py`·`.sh`는 확장자 뺀 이름, 그 밖은 전체 이름. `README.md`, `TODO.md`, `__init__`, `.gitignore`는 뺌)을 적은 줄을 찾고, 그 가운데 같은 줄에 유래를 뜻하는 낱말(`derived`, `adapted`, `taken`, `copied`, `copy of`, `ported`, `based on`, `modified from`, `origin`, `verbatim`, `kept from`, `borrowed`, `가져`, `본뜸`, `본떠`, `본뜬`, `베껴`, `베낀`, `복사`, `유래`, `파생`, `옮겨`, `옮긴`)이 있는 줄을 "선언 후보"로 셉니다. 코드 파일(`.py`, `.sh`, `.hook`)은 모든 줄, 그 밖은 1-30줄만 셉니다. 후보는 손으로 읽어 "유래 선언"과 "언급"으로 나눴습니다.
- 근거 2(기록): 커밋 메시지 45개(`git log --all`)와 HEAD 전체의 `git grep`(tt-vggt 파일 이름과 유래 낱말이 한 줄에 있는 것 92줄)을 손으로 읽었습니다.
- 근거 3(측정): HEAD 판(삭제된 파일은 마지막 판, 이번에는 없음)의 텍스트 파일 282개 × 내보내기본 텍스트 21개 = 5,922쌍. 정의와 문턱은 스크립트 머리(부록 `derive_scan.py`)에 결과를 보기 전에 적었습니다. 첫 실행은 독스트링의 문법 오류로 결과 없이 멈췄고, 결과를 본 뒤에 바꾼 것은 근거 1의 파일 이름 정규식(`results`, `.gitignore`가 일반 낱말에 걸려서)뿐입니다. 문턱과 측정 코드는 바꾸지 않았습니다.
  - 의미 있는 줄: 앞뒤 공백을 뗀 줄이 12자 이상이고, 단순 import가 아니고, 괄호·구두점·주석 표시만으로 된 줄이 아닌 것.
  - `shared`: 저장소 파일의 의미 있는 줄(중복 포함) 가운데 같은 글자의 줄이 원본에 있는 줄 수. `share` = `shared` / 저장소 파일의 의미 있는 줄 수.
  - `run`: 두 파일의 의미 있는 줄 열에서 가장 긴 연속 일치(`SequenceMatcher`, autojunk 끔). `ratio`: 빈 줄을 뺀 줄 열의 `SequenceMatcher(...).ratio()`.
  - FLOOR(표에 넣음): `shared` ≥ 10, 또는 `shared` ≥ 3이고 `share` ≥ 0.20.
  - 강함: `share` ≥ 0.25이고 `shared` ≥ 20, 또는 `run` ≥ 10. 약함: FLOOR 위이고 강함이 아님.
  - `extra`: 한 파일에서, 최선 원본(`shared`가 가장 큰 것)과 겹치지 않고 다른 원본과만 겹치는 서로 다른 줄의 수. 10 이상이면 "둘 이상의 원본"으로 표시.
  - `hmax`: 그 파일의 모든 판에서 같은 원본에 대한 `shared`의 최댓값.

#### 4.2.2 대조군: NOTICE의 7쌍

| 저장소 파일(HEAD) | NOTICE의 원본 | shared | 의미 있는 줄 | share | run | ratio | 등급 | hmax |
|---|---|---|---|---|---|---|---|---|
| `models/demos/vggt_omega/tt/ttnn_vggt_omega.py` | `models/demos/vggt/tt/ttnn_vggt_fused.py` | 631 | 1202 | 0.525 | 125 | 0.519 | 강함 | 651 |
| `models/demos/vggt_omega/tt/omega_tables.py` | `models/demos/vggt/tt/fused_tables.py` | 196 | 434 | 0.452 | 48 | 0.502 | 강함 | 196 |
| `models/demos/vggt_omega/metrics.py` | `test_vggt.py` | 10 | 56 | 0.179 | 8 | 0.081 | 약함 | 10 |
| `models/tests/fake_ttnn.py` | `models/tests/fake_ttnn.py` | 432 | 468 | 0.923 | 261 | 0.956 | 강함 | 432 |
| `models/tests/test_omega_graph_dryrun.py` | `models/tests/test_fused_graph_dryrun.py` | 44 | 275 | 0.160 | 4 | 0.143 | 약함 | 44 |
| `models/tests/test_omega_host.py` | `models/tests/test_fused_host.py` | 15 | 491 | 0.031 | 1 | 0.006 | 약함 | 15 |
| `models/tests/omega_mirror.py` | `models/tests/test_fused_host.py` | 2 | 159 | 0.013 | 1 | - | FLOOR 아래 | - |

- `metrics.py`의 10줄은 `pcc` 함수 본문입니다(저장소 52-60줄 = 원본 46-54줄, 서로 다른 줄 8가지).
- `test_omega_host.py`의 15줄은 서로 다른 줄 3가지(`torch.manual_seed(0)`, `with torch.no_grad():`, `for C in (256, 512, 1024):`)입니다.
- `omega_mirror.py`는 `test_fused_host.py`와 2줄, `ttnn_vggt_fused.py`와 2줄, `ttnn_vggt.py`와 1줄이 같고 나머지 원본과는 0줄입니다(`pair_detail.py`). 원본 `test_fused_host.py`에는 torch 미러 함수 `_dpt_fused_torch`(368줄)와 `_camera_fused_torch`(440줄)가 있습니다.

#### 4.2.3 FLOOR 위 전체 순위(24쌍, 파일 12개)

| # | 저장소 파일(HEAD) | tt-vggt 파일 @51e97e7 | shared | 의미 있는 줄 | share | run | ratio | 등급 | 서로 다른 줄 | hmax |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `models/demos/vggt_omega/tt/ttnn_vggt_omega.py` | `models/demos/vggt/tt/ttnn_vggt_fused.py` | 631 | 1202 | 0.525 | 125 | 0.519 | 강함 | | 651 |
| 2 | `models/tests/fake_ttnn.py` | `models/tests/fake_ttnn.py` | 432 | 468 | 0.923 | 261 | 0.956 | 강함 | | 432 |
| 3 | `models/demos/vggt_omega/tt/omega_tables.py` | `models/demos/vggt/tt/fused_tables.py` | 196 | 434 | 0.452 | 48 | 0.502 | 강함 | | 196 |
| 4 | `models/tests/test_ttvggt_runner_host.py` | `models/demos/vggt/tt/ttnn_vggt_fused.py` | 53 | 970 | 0.055 | 5 | 0.055 | 약함 | 44 | 53 |
| 5 | `models/tests/test_omega_graph_dryrun.py` | `models/tests/test_fused_graph_dryrun.py` | 44 | 275 | 0.160 | 4 | 0.143 | 약함 | 29 | 44 |
| 6 | `models/tests/test_ttvggt_runner_host.py` | `models/demos/vggt/tt/ttnn_vggt.py` | 36 | 970 | 0.037 | 4 | 0.037 | 약함 | 32 | 36 |
| 7 | `models/tests/test_ttvggt_runner_host.py` | `test_vggt.py` | 22 | 970 | 0.023 | 7 | 0.054 | 약함 | 22 | 22 |
| 8 | `models/tests/numeric_ttnn.py` | `models/tests/fake_ttnn.py` | 21 | 428 | 0.049 | 3 | 0.041 | 약함 | 18 | 21 |
| 9 | `models/tests/test_omega_host.py` | `models/tests/test_fused_host.py` | 15 | 491 | 0.031 | 1 | 0.006 | 약함 | 3 | 15 |
| 10 | `models/tests/test_ttvggt_runner_host.py` | `eval_vggt.py` | 12 | 970 | 0.012 | 5 | 0.031 | 약함 | 12 | 12 |
| 11 | `models/tests/torch_ttnn.py` | `models/tests/fake_ttnn.py` | 12 | 137 | 0.088 | 3 | 0.048 | 약함 | 11 | 12 |
| 12 | `port/results/P-0_numeric_sensitivity.out` | `make_demo.py` | 12 | 649 | 0.018 | 1 | 0.006 | 약함 | 1 | 12 |
| 13 | `port/results/P-0_numeric_sensitivity.out` | `models/demos/vggt/tt/ttnn_vggt.py` | 12 | 649 | 0.018 | 1 | 0.005 | 약함 | 1 | 12 |
| 14 | `port/results/P-0_numeric_sensitivity.out` | `models/demos/vggt/tt/ttnn_vggt_fused.py` | 12 | 649 | 0.018 | 1 | 0.003 | 약함 | 1 | 12 |
| 15 | `port/results/P-0_numeric_sensitivity.out` | `test_vggt.py` | 12 | 649 | 0.018 | 1 | 0.007 | 약함 | 1 | 12 |
| 16 | `models/demos/vggt_omega/tt/ttnn_vggt_omega.py` | `models/demos/vggt/tt/ttnn_vggt.py` | 11 | 1202 | 0.009 | 1 | 0.005 | 약함 | 8 | 11 |
| 17 | `models/tests/test_omega_host.py` | `eval_vggt.py` | 11 | 491 | 0.022 | 1 | 0.016 | 약함 | 1 | 11 |
| 18 | `models/tests/test_omega_host.py` | `make_demo.py` | 11 | 491 | 0.022 | 1 | 0.021 | 약함 | 1 | 11 |
| 19 | `models/tests/test_omega_host.py` | `models/demos/vggt/tt/ttnn_vggt.py` | 11 | 491 | 0.022 | 1 | 0.008 | 약함 | 1 | 11 |
| 20 | `models/tests/test_omega_host.py` | `models/demos/vggt/tt/ttnn_vggt_fused.py` | 11 | 491 | 0.022 | 1 | 0.006 | 약함 | 1 | 11 |
| 21 | `models/tests/test_omega_host.py` | `test_vggt.py` | 11 | 491 | 0.022 | 1 | 0.017 | 약함 | 1 | 11 |
| 22 | `port/device/trace_driver.py` | `models/demos/vggt/tt/ttnn_vggt.py` | 11 | 507 | 0.022 | 1 | 0.006 | 약함 | 3 | 11 |
| 23 | `models/demos/vggt_omega/metrics.py` | `test_vggt.py` | 10 | 56 | 0.179 | 8 | 0.081 | 약함 | 8 | 10 |
| 24 | `port/device/e2e_driver.py` | `models/demos/vggt/tt/ttnn_vggt.py` | 10 | 772 | 0.013 | 1 | 0.006 | 약함 | 3 | 10 |

- "서로 다른 줄"은 겹친 줄을 글자로 묶은 수입니다(`$W1/weak_pairs.out`). 12-15, 17-21번은 한 줄이 되풀이된 것입니다(`t0 = time.perf_counter()` 12번, `with torch.no_grad():` 11번). 22, 24번은 `ttnn.synchronize_device(dev)`, `t0 = time.perf_counter()`, `gc.collect()` 세 줄입니다.
- 8, 11번(`numeric_ttnn.py`, `torch_ttnn.py`)의 줄은 ttnn 대역의 이름과 속성 줄입니다(예: `class MathFidelity:`, `class UnaryOpType:`, `RELU = "RELU"`, `class UnaryWithParam:`, `class Conv2dConfig:`, `self.activation = activation`, `def compute_with_storage_grid_size(self):`). 가장 긴 연속은 3줄(원본 446-450줄)입니다.
- 4, 6, 7, 10번(`test_ttvggt_runner_host.py`)의 줄은 이 테스트 안의 가짜 내보내기본(`FAKE_TEST_VGGT` 등, 63-410줄 부근)에 있습니다. `test_vggt.py`와는 `pcc` 본문(저장소 85-92줄 = 원본 47-54줄, 들여쓰기까지 그대로 같은 8줄. 표의 `run` 7은 의미 있는 줄로 센 것이고 `return 0.0`(10자)이 빠짐), `multi_pcc` 본문(저장소 97-103줄 = 원본 58-64줄, 그대로 같은 7줄. 저장소 96줄은 더해진 줄이고 `scores = {}`(11자)는 의미 있는 줄이 아님), 가져오기 경로 설정(71-76줄 = 원본 29-31, 37-39줄), `torch.manual_seed(seed)`(원본 110줄), `_PCC_KEYS`(원본 117줄)가 같습니다. `ttnn_vggt.py`와는 `_get_model`, `fused_model`, `_ensure_installed`, `vggt_forward`, `release_device_state` 구간(원본 58-114줄, 1343-1458줄)의 줄, `ttnn_vggt_fused.py`와는 `FusedConfig`·`TtVggt`의 머리, `_free`, 캡처·재생·해제 구간(원본 89-246줄, 1221-1337줄)의 줄이 같습니다.
- 4, 6, 7, 10번의 `shared`(53 / 36 / 22 / 12)는 4.2.1의 규칙으로 센 수입니다: 저장소 파일의 의미 있는 줄(앞뒤 공백만 뗌, 12자 이상, 단순 import와 구두점만의 줄은 뺌)을 중복까지 세고, 같은 글자의 줄이 원본에 있으면 셉니다. 서로 다른 줄로 세면 44 / 32 / 22 / 12입니다(표의 "서로 다른 줄"). 검증 C차 C4의 규칙(서로 다른 줄, 줄 안의 공백을 하나로 줄임, 다른 제외 없음)으로 다시 세면 12자 이상 47 / 38 / 26 / 17, 8자 이상 53 / 42 / 33 / 26이고, 검증의 수와 같습니다. 이 문서의 53은 그 8자 규칙의 53과 우연히 같습니다.
- 이력의 다른 판에서만 FLOOR를 넘는 쌍은 없습니다. `hmax`가 HEAD와 다른 것은 1번(651 > 631)뿐입니다.
- FLOOR 아래의 참고(지시가 짚은 폴더, 파일마다 가장 많이 겹친 원본의 `shared`): `port/device/` 13개는 0-11줄(`ttvggt_runner.py` 8줄, `board_run.sh` 1줄), `port/stage1/`의 코드 4개는 0-6줄(`run_stage1.sh` 1줄, `harness.py` 6줄), `models/demos/vggt_omega/` 중 `tt/` 밖 파일은 `metrics.py`(10줄) 말고 0-4줄, `models/tests/`의 나머지 테스트는 0-9줄입니다(`$W1/focus_best.out`).

#### 4.2.4 파일별 최선 원본과 추가 원본

| 저장소 파일 | 최선 원본(shared, 등급) | 다른 원본의 `extra` | 둘 이상의 원본 |
|---|---|---|---|
| `ttnn_vggt_omega.py` | `ttnn_vggt_fused.py`(631, 강함) | `ttnn_vggt.py` +0 | 아니오 |
| `fake_ttnn.py` | `models/tests/fake_ttnn.py`(432, 강함) | - | 아니오 |
| `omega_tables.py` | `fused_tables.py`(196, 강함) | - | 아니오 |
| `test_ttvggt_runner_host.py` | `ttnn_vggt_fused.py`(53, 약함) | `ttnn_vggt.py` +30, `test_vggt.py` +21, `eval_vggt.py` +11 | 예(문턱 10) |
| `test_omega_graph_dryrun.py` | `test_fused_graph_dryrun.py`(44, 약함) | - | 아니오 |
| `numeric_ttnn.py` | `models/tests/fake_ttnn.py`(21, 약함) | - | 아니오 |
| `test_omega_host.py` | `test_fused_host.py`(15, 약함) | 다섯 파일 모두 +0 | 아니오 |
| `torch_ttnn.py` | `models/tests/fake_ttnn.py`(12, 약함) | - | 아니오 |
| `P-0_numeric_sensitivity.out` | `make_demo.py`(12, 약함) | 셋 모두 +0 | 아니오 |
| `trace_driver.py` | `ttnn_vggt.py`(11, 약함) | - | 아니오 |
| `metrics.py` | `test_vggt.py`(10, 약함) | - | 아니오 |
| `e2e_driver.py` | `ttnn_vggt.py`(10, 약함) | - | 아니오 |

`test_ttvggt_runner_host.py`의 `eval_vggt.py` +11은 `ttnn_vggt_fused.py`에 견준 값입니다. 그 11줄은 `test_vggt.py`에도 있는 가져오기 경로 줄과 `pcc` 본문 줄입니다.

#### 4.2.5 근거 1: 파일 자신의 선언

선언 후보가 있는 경로는 21개, tt-vggt를 적은 줄이 하나라도 있는 경로는 130개(코드 파일 45개)입니다(`$W1/derive_scan.out` 1절). 손으로 나눈 결과:

| 파일 | 줄 | 글(그대로) | 종류 |
|---|---|---|---|
| NOTICE의 7개 파일 | 1 | `# Derived from changh95/tt-vggt @51e97e7, <원본 경로> (Apache-2.0; see NOTICE, third_party/APACHE-2.0.txt).` | 유래 선언(모든 판) |
| `omega_tables.py` | 9 | "Kept verbatim from tt-vggt ``fused_tables.py``: knob parsing (``fused_option``, ``fused_int``)," | 유래 선언 |
| `metrics.py` | 13 | "`pcc` is a verbatim copy of `pcc()` in tt-vggt `test_vggt.py` lines 46-53" | 유래 선언 |
| `ttnn_vggt_omega.py` | 28 | "Tile-padding rule (kept from tt-vggt): every reshape goes through ``_reshape`` …" | 유래 선언(규칙) |
| `omega_mirror.py` | 10 | "- ``block_forward``  <- ``_block`` / ``_attention`` (tt-vggt ``ttnn_vggt_fused.py`` 625-707)" | 대응 표시(낱말 규칙에는 걸리지 않음, 머리를 읽어 찾음) |
| `test_ttvggt_runner_host.py` | 7, 65 | "- ``FAKE_EXPORT``: ``test_vggt.py`` (the real import-root code, ``pcc`` / ``multi_pcc`` / ``print_result`` /", `FAKE_TEST_VGGT = '''"""Fake tt-vggt test_vggt.py (runner host tests)."""` | 언급(유래 낱말 없음) |
| `numeric_ttnn.py` | 36, 43 | "- ``fake_ttnn.py`` (shape fake, derived from tt-vggt): …", "Independent code (not derived from tt-vggt)." | 다른 파일에 대한 말과 자기 독립 선언 |
| `models/tests/test_profile_report.py` | 9 | "… ``build`` on a signpost-augmented copy of the tt-vggt reference CSV" | 언급(시험 입력) |
| `port/device/ttvggt_runner.py` | 15 | "export's ``test_vggt.py`` is imported (its sys.path setup), every module must come from the export (upstream" | 언급(`imported`가 낱말 `ported`에 걸림) |
| `models/tests/test_omega_graph_dryrun.py` | 10 | "RAM).  The device class receives ``fake_ttnn`` by injection; the real ``ttnn`` is never imported." | 언급(같은 이유) |

결과 문서(`port/results/`)의 후보 13줄은 검증 문서 머리의 대상 목록, 실행 로그, `P-0_verify/ast_compare.*`(포트와 원본을 견주는 도구) 등이고, 자기 유래를 적은 줄은 없습니다. 나머지 코드 파일(드라이버, 러너, 테스트)은 tt-vggt를 재거나, 견주거나, 그 측정값을 적는 언급만 있습니다.

#### 4.2.6 근거 2: 기록

| 기록 | 글(그대로 또는 요지) | 가리키는 파일 |
|---|---|---|
| 커밋 `8193cfb`(2026-12-06) 메시지 | "Device graph class for VGGT-Omega at 336x512 derived from tt-vggt 51e97e7, …" | `ttnn_vggt_omega.py` |
| `port/LOG.md` 120줄, `port/results/P-0.md` 34줄 | "`ttnn_vggt_omega.py`(1,265줄)는 `ttnn_vggt_fused.py`를 복사해 고친 것입니다." | `ttnn_vggt_omega.py` |
| `port/CONTEX.md` 25줄 | "바탕 코드 \| tt-vggt `51e97e7`의 fused 경로(`ttnn_vggt_fused.py`, `fused_tables.py`)" | 포트 코드 전체(파일 이름 없음) |
| `port/CONTEX.md` 136줄(계획) | "호스트 증명 … tt-vggt의 `models/tests/test_fused_host.py`를 본뜹니다." | `test_omega_host.py`(이름은 적지 않음) |
| `port/LOG.md` 92줄, `port/results/P-0.md` 132줄 | "`test_vggt.py` 46-53줄의 `pcc()`를 그대로 옮긴 `models/demos/vggt_omega/metrics.py`의 `pcc`" | `metrics.py` |
| `port/results/P-0.md` 452줄 | "`models/tests/numeric_ttnn.py`(새 파일, 580줄) … tt-vggt 코드에서 가져온 것은 없음(독립 코드라 NOTICE 줄이 필요 없음)" | `numeric_ttnn.py`(독립) |
| `port/results/P-0_verify.md` 129줄 | 머리글 있는 7개가 NOTICE 7줄과 일치. 머리글 없는 파일은 30자 이상 코드 줄로 견주어 파생 증거 없음. "`test_omega_host.py`와 `omega_mirror.py`는 공유 줄이 3% 미만인데도 파생으로 적혀 있어 과다 기재 쪽입니다(해 없음)." | P-0 때의 7개 |
| `port/results/P-2.md` 406줄 | "`port/device/board_run.sh` … `port/stage1/run_stage1.sh` @50f10d4에서 복사해 고친 것(머리말 6-8줄)" | 이 저장소 안의 파일끼리. `run_stage1.sh`라는 파일은 tt-vggt 내보내기본에 없습니다. |
| `port/LOG.md` 40줄, `port/results/P-0.md` 347줄 | `probe/device/ttv51/`에 tt-vggt 파일 사본 2개(`fused_tables.py`, `ttnn_vggt_fused.py`, Apache-2.0)가 출처 표시 없이 있음 | 추적하지 않는 폴더(4.6) |

`test_ttvggt_runner_host.py`, `fake_ttnn.py`, `test_omega_graph_dryrun.py`, `omega_mirror.py`를 tt-vggt에서 가져왔다는 기록은 커밋 메시지와 HEAD 문서에서 찾지 못했습니다(`FAKE_EXPORT`, `가짜 내보내기` 등으로도 찾음. `port/results/P-4_tools_verify_ttvggt.md` 84줄은 테스트가 가짜 내보내기본을 만든다고만 적습니다).

#### 4.2.7 세 집합의 비교

| 파일 | NOTICE | 머리 선언 | 기록 | 측정 |
|---|---|---|---|---|
| `models/demos/vggt_omega/tt/ttnn_vggt_omega.py` | 예 | 예(1줄) | 예 | 강함 |
| `models/demos/vggt_omega/tt/omega_tables.py` | 예 | 예(1, 9줄) | 일부(CONTEX 25줄) | 강함 |
| `models/tests/fake_ttnn.py` | 예 | 예(1줄) | 없음 | 강함 |
| `models/demos/vggt_omega/metrics.py` | 예 | 예(1, 13줄) | 예 | 약함(`run` 8, 들여쓰기까지 그대로 같은 연속 9줄: 저장소 52-60줄 = 원본 46-54줄) |
| `models/tests/test_omega_graph_dryrun.py` | 예 | 예(1줄) | 없음 | 약함 |
| `models/tests/test_omega_host.py` | 예 | 예(1줄) | 계획(CONTEX 136줄) | 약함(서로 다른 줄 3가지) |
| `models/tests/omega_mirror.py` | 예 | 예(1줄. 10줄은 `ttnn_vggt_fused.py`를 적음) | 없음 | FLOOR 아래 |
| `models/tests/test_ttvggt_runner_host.py` | 아니오 | 아니오(7, 65줄은 언급) | 없음 | 약함, 원본 넷, 그대로 같은 연속 8줄 |
| `models/tests/numeric_ttnn.py` | 아니오 | 독립 선언(43줄) | 독립(P-0.md 452줄) | 약함(대역 이름 줄) |
| `models/tests/torch_ttnn.py` | 아니오 | 아니오 | 없음 | 약함(대역 이름 줄) |
| `port/device/trace_driver.py`, `port/device/e2e_driver.py`, `port/results/P-0_numeric_sensitivity.out` | 아니오 | 아니오 | 없음 | 약함(같은 1-3줄의 되풀이) |

결과:

1. 이 점검의 근거로 tt-vggt 줄을 담았는데 NOTICE에 없는 파일: 강함 기준으로는 0개입니다. 약함 가운데 원본 함수 본문과 연속으로 같은 줄을 담은 것은 `models/tests/test_ttvggt_runner_host.py` 하나입니다. 원본 경로는 `test_vggt.py`(29-31, 37-39, 47-54, 58-64, 110, 117줄), `models/demos/vggt/tt/ttnn_vggt.py`(58-114, 1343-1458줄 구간), `models/demos/vggt/tt/ttnn_vggt_fused.py`(89-246, 1221-1337줄 구간), 그리고 같은 줄이 있는 `eval_vggt.py`입니다. 이 파일은 2026-12-08 `b8b73f9`에서 들어왔고, NOTICE의 마지막 변경(`8193cfb`, 2026-12-06)보다 뒤입니다. 독립 검증(`port/results/PUB-1_verify.md` B차, C차 C4)은 같은 파일을 자기 규칙으로 셉니다: 서로 다른 줄을, 줄 안의 공백을 하나로 줄여, import 등을 빼지 않고 세어 `ttnn_vggt_fused.py`, `ttnn_vggt.py`, `test_vggt.py`, `eval_vggt.py`와 47 / 38 / 26 / 17줄(12자 이상), 53 / 42 / 33 / 26줄(8자 이상)이고, 가짜 tt-vggt 내보내기본을 흉내 낸 줄이라고 설명합니다. 이 문서가 그 규칙으로 다시 세어 같은 여덟 수를 얻었습니다(4.2.3). 그 검증은 이 파일을 파생으로도 비파생으로도 분류하지 않습니다.
2. NOTICE 원본 경로가 내보내기본에 없는 줄: 0개(여섯 경로 모두 있고 blob이 같음).
3. 최선 원본이 NOTICE와 다르거나 원본이 더 있는 줄: `omega_mirror.py` 하나입니다. NOTICE와 머리 1줄은 `test_fused_host.py`, 머리 10줄은 `ttnn_vggt_fused.py` 625-707줄을 적습니다. 측정은 두 원본 모두 2줄이라 최선 원본이 정해지지 않습니다. 내보내기본에서 `_attention`은 625줄, `_block`은 673줄, 다음 메서드 `_dinov2`는 710줄에서 시작합니다.
4. 둘 이상의 tt-vggt 파일에서 온 파일: 측정으로는 `test_ttvggt_runner_host.py`(`extra` +30, +21, +11). 머리 선언으로는 `omega_mirror.py`(두 파일 이름). `ttnn_vggt_omega.py`는 `ttnn_vggt.py`와 11줄이 같지만 모두 `ttnn_vggt_fused.py`에도 있습니다(+0).
5. 이력에만 있던 파생 파일: 0개(삭제·이름 바뀜 0).
6. NOTICE의 커밋 표기: 커밋은 20줄("Certain files in this repository are derived from changh95/tt-vggt at commit 51e97e7."), 24줄("(changh95/tt-vggt @51e97e7, Apache-2.0)"), 27줄 제목("Files derived from changh95/tt-vggt @51e97e7")에 있습니다. 31-37줄의 항목 7개는 커밋을 다시 적지 않고, 29줄이 그 형식("<path in this repo>  <-  <path in tt-vggt>  (modified)")을 적습니다. 항목마다 원본 경로는 있습니다.

### 4.3 (c) 각 파일의 머리가 출처와 수정을 적는지

`$W1/head_check.py`, HEAD 판의 1-30줄. 칸의 값은 그 요소가 처음 나오는 줄입니다.

| 파일 | 저장소 `changh95/tt-vggt` | 커밋 `51e97e7` | 원본 경로 | 라이선스 Apache-2.0 | 수정 표시 | 수정 시점 |
|---|---|---|---|---|---|---|
| `models/demos/vggt_omega/tt/ttnn_vggt_omega.py` | 1 | 1 | 1 | 1 | 2 | 없음 |
| `models/demos/vggt_omega/tt/omega_tables.py` | 1 | 1 | 1 | 1 | 2 | 없음 |
| `models/demos/vggt_omega/metrics.py` | 1 | 1 | 1 | 1 | 2 | 없음 |
| `models/tests/fake_ttnn.py` | 1 | 1 | 1 | 1 | 2 | 없음 |
| `models/tests/test_omega_graph_dryrun.py` | 1 | 1 | 1 | 1 | 2 | 없음 |
| `models/tests/test_omega_host.py` | 1 | 1 | 1 | 1 | 2 | 없음 |
| `models/tests/omega_mirror.py` | 1 | 1 | 1 | 1 | 2 | 없음 |
| `models/tests/test_ttvggt_runner_host.py`(NOTICE 밖) | 없음 | 없음 | 7(가짜 내보내기본의 내용으로 `test_vggt.py`를 적음. 유래로 적지는 않음) | 없음 | 없음 | 없음 |
| `models/tests/numeric_ttnn.py`(NOTICE 밖, 참고) | 없음 | 없음 | 없음 | 없음 | 없음 | 없음(36, 43줄은 30줄 밖) |
| `models/tests/torch_ttnn.py`(NOTICE 밖, 참고) | 없음 | 없음 | 없음 | 없음 | 없음 | 없음 |

- NOTICE 7개의 2줄은 모두 `# Modified (수정함) for VGGT-Omega in tt-vggt-omega.`입니다. 무엇을 언제 바꿨는지는 머리에 없습니다. 파일이 들어온 커밋은 7개 모두 `8193cfb`(2026-12-06)입니다.
- 이력: NOTICE 7개의 모든 판(`ttnn_vggt_omega.py` 5판, `metrics.py` 4판, `test_omega_graph_dryrun.py` 2판, 나머지 1판)에 1-2줄의 다섯 요소가 있습니다.
- 머리에서 원본의 줄 범위를 적은 곳: `metrics.py` 13줄은 "`test_vggt.py` lines 46-53"이라고 적습니다. 내보내기본에서 `pcc`는 46줄(`def`)부터 54줄(`return`)까지입니다. `port/results/P-0.md` 132줄도 46-53줄로 적습니다.
- 머리의 수정 표시가 없는 파일: `test_ttvggt_runner_host.py`(출처로 적은 요소 없음. 7줄의 `test_vggt.py`는 언급), `numeric_ttnn.py`·`torch_ttnn.py`(모든 요소 없음, 측정은 대역 이름 줄만).

### 4.4 Apache-2.0 4조의 사실

`third_party/APACHE-2.0.txt` 90-122줄(그대로):

```
   4. Redistribution. You may reproduce and distribute copies of the
      Work or Derivative Works thereof in any medium, with or without
      modifications, and in Source or Object form, provided that You
      meet the following conditions:

      (a) You must give any other recipients of the Work or
          Derivative Works a copy of this License; and

      (b) You must cause any modified files to carry prominent notices
          stating that You changed the files; and

      (c) You must retain, in the Source form of any Derivative Works
          that You distribute, all copyright, patent, trademark, and
          attribution notices from the Source form of the Work,
          excluding those notices that do not pertain to any part of
          the Derivative Works; and

      (d) If the Work includes a "NOTICE" text file as part of its
          distribution, then any Derivative Works that You distribute must
          include a readable copy of the attribution notices contained
          within such NOTICE file, excluding those notices that do not
          pertain to any part of the Derivative Works, in at least one
          of the following places: within a NOTICE text file distributed
          as part of the Derivative Works; within the Source form or
          documentation, if provided along with the Derivative Works; or,
          within a display generated by the Derivative Works, if and
          wherever such third-party notices normally appear. The contents
          of the NOTICE file are for informational purposes only and
          do not modify the License. You may add Your own attribution
          notices within Derivative Works that You distribute, alongside
          or as an addendum to the NOTICE text from the Work, provided
          that such additional attribution notices cannot be construed
          as modifying the License.
```

- **4(a) 라이선스 사본.** 전문은 `third_party/APACHE-2.0.txt`에 있습니다(4.1). 그것을 가리키는 곳: `NOTICE` 22줄("The Apache License 2.0 text is in third_party/APACHE-2.0.txt."), `README.md`(HEAD) 73줄(상태 절의 링크), 89줄(구조 목록), 110-111줄(License 절, `NOTICE`와 `third_party/APACHE-2.0.txt` 링크), `port/CONTEX.md` 41줄, NOTICE 7개 파일의 1줄("see NOTICE, third_party/APACHE-2.0.txt"). 저장소 최상위 `LICENSE`는 FAIR Noncommercial Research License입니다(`NOTICE` 7줄).
- **4(b) 바꾼 파일의 표시.** 4.3의 결과입니다. NOTICE 7개는 모든 판의 2줄에 `# Modified (수정함) for VGGT-Omega in tt-vggt-omega.`가 있고, `NOTICE` 23줄("These files were modified.")과 각 항목의 "(modified)"가 있습니다. 바꾼 내용과 시점은 적혀 있지 않습니다. `test_ttvggt_runner_host.py`에는 이런 줄이 없습니다.
- **4(c) 원본의 저작권·특허·상표·귀속 표시.** 원본 여섯 파일(`ttnn_vggt_fused.py`, `fused_tables.py`, `test_vggt.py`, `models/tests/fake_ttnn.py`, `test_fused_graph_dryrun.py`, `test_fused_host.py`)에서 `copyright`, `SPDX`, `(c)`, `©`, `licence`/`license`, `author`, `written by`, `contributors`, `all rights` 검색 결과는 `test_fused_host.py` 357줄의 `(C)`(코드 안의 변수, 표시 아님) 하나뿐입니다. 저작권 줄, SPDX 줄, 저자 줄, 귀속 표시는 원본 여섯 파일에 없습니다. `test_ttvggt_runner_host.py`가 줄을 공유하는 `ttnn_vggt.py`, `eval_vggt.py`에도 없습니다. 내보내기본 전체에서 SPDX 줄은 `make_demo.py` 2줄(`# SPDX-License-Identifier: Apache-2.0`) 하나이고, 저장소 파일 가운데 `make_demo.py`와 겹치는 것은 되풀이된 한 줄(4.2.3의 12번)뿐입니다. 파일 머리가 아닌 곳: tt-vggt `README.md` 417-423줄의 `## Credits` 절에 항목 셋이 있습니다("**VGGT model**: Meta AI, `facebookresearch/vggt`, Apache 2.0.", "**Tenstorrent SDK** (`tt-metal`, `tt-nn`): Tenstorrent, Apache 2.0.", 같은 하드웨어의 `mast3r` 포트가 ttnn 배치 처리 방식의 참고가 됐다는 항목). 이 저장소의 `README.md`(HEAD)와 `NOTICE`에는 `facebookresearch/vggt`, `Meta AI`, `Tenstorrent SDK`, `mast3r`, `Credits`가 없습니다(`git grep` 0건). 이 절이 4(c)의 "attribution notices from the Source form"에 드는지는 판단하지 않았습니다.
- **4(d) 원본의 NOTICE 파일.** `51e97e7`의 파일은 25개이고, 이름에 `licen`, `notice`, `copying`, `authors`가 들어간 파일은 0개입니다(`git ls-tree -r`). 최상위 항목은 4.2.1에 적었습니다. 원본에는 `NOTICE` 파일과 `LICENSE` 파일이 없습니다. 이 저장소의 `NOTICE` 21줄이 근거로 드는 README의 License 절은 tt-vggt `README.md` 442-444줄입니다(그대로):

```
## License

Apache 2.0 — same as upstream VGGT and tt-metal.
```

- **원본이 제3자에서 가져온 것(머리 기준).** 원본 여섯 파일의 머리(1-14줄)에는 파일이 tt-metal이나 VGGT에서 왔다는 글이 없습니다. 본문에는 upstream `vggt` 모듈의 import(예: `test_fused_host.py` 186, 230, 361줄, `ttnn_vggt_fused.py` 360, 1200줄)와 tt-metal에 대한 언급(`fused_tables.py` 94줄 "tt-metal issue 48869", `ttnn_vggt_fused.py` 1231, 1274줄 "tt-metal TraceCorrectness")이 있고, `test_vggt.py` 25-36줄은 tt-metal과 `facebookresearch/vggt`의 가져오기 경로를 설정합니다. 모두 유래 표시가 아니라 언급입니다.

### 4.5 빠진 것 목록

1. `models/tests/test_ttvggt_runner_host.py` — NOTICE에 없음. 근거: 측정 약함(문턱 아래)이지만 원본 넷과 겹침(`ttnn_vggt_fused.py` 53줄, `ttnn_vggt.py` 36줄, `test_vggt.py` 22줄, `eval_vggt.py` 12줄. 의미 있는 줄을 중복까지 센 수, 4.2.3). `test_vggt.py`의 `pcc` 본문 8줄(저장소 85-92줄 = 원본 47-54줄)과 `multi_pcc` 본문 7줄(저장소 97-103줄 = 원본 58-64줄)이 들여쓰기까지 그대로 같습니다. 파일 7줄은 가짜 내보내기본의 `test_vggt.py`를 "the real import-root code"라고 적습니다. 유래 기록은 없습니다. 독립 검증(`port/results/PUB-1_verify.md` B차, C차 C4)은 같은 파일을 자기 규칙으로 셉니다: 서로 다른 줄을, 줄 안의 공백을 하나로 줄여, import 등을 빼지 않고 세어 `ttnn_vggt_fused.py`, `ttnn_vggt.py`, `test_vggt.py`, `eval_vggt.py`와 47 / 38 / 26 / 17줄(12자 이상), 53 / 42 / 33 / 26줄(8자 이상)이고, 가짜 tt-vggt 내보내기본을 흉내 낸 줄이라고 설명합니다. 이 문서가 그 규칙으로 다시 세어 같은 여덟 수를 얻었습니다(4.2.3). 그 검증은 이 파일을 파생으로도 비파생으로도 분류하지 않습니다.
2. `models/tests/test_ttvggt_runner_host.py` — 머리에 출처 줄 없음(저장소 `changh95/tt-vggt` 없음, 커밋 `51e97e7` 없음, 원본 경로를 유래로 적지 않음, 라이선스 이름 없음, "수정" 표시 없음). 근거: 4.3 표.
3. `models/tests/omega_mirror.py` — 원본 경로 불일치: 머리 10줄이 `ttnn_vggt_fused.py` 625-707줄을 적는데 NOTICE 37줄과 머리 1줄은 `test_fused_host.py`만 적음. 근거: 머리 10줄, 측정은 두 원본 모두 2줄(FLOOR 아래).
4. (참고, 목록의 종류 밖) NOTICE의 7개 파일 — 수정 시점과 바꾼 내용이 머리에 없음. 근거: 4.3 표의 "수정 시점" 칸.
5. (참고) tt-vggt `README.md` 417-423줄의 Credits 세 항목 — 이 저장소의 `README.md`·`NOTICE`에 없음. 근거: 4.4 4(c).
6. 보존할 표시(4(c))의 누락 — 없음. 원본 여섯 파일에 저작권·SPDX·저자·귀속 줄이 없습니다.

FLOOR 위이지만 같은 줄이 대역 이름이나 되풀이된 1-3줄뿐인 파일(`numeric_ttnn.py`, `torch_ttnn.py`, `trace_driver.py`, `e2e_driver.py`, `port/results/P-0_numeric_sensitivity.out`)은 위 목록에 넣지 않았습니다. `numeric_ttnn.py`는 스스로 독립 코드라고 적고(43줄), P-0.md 452줄도 그렇게 기록합니다. 판단은 4.2.3 표로 합니다.

### 4.6 이 점검이 정하지 못한 것

- 줄 겹침은 파생을 증명하지도 배제하지도 못합니다. 고쳐 쓴 코드, 이름을 바꾼 코드(예: `ft.` → `tables.`), 줄을 나누거나 합친 코드는 같은 줄로 잡히지 않습니다. 그래서 `test_omega_host.py`(3가지 줄), `omega_mirror.py`(2줄)의 낮은 수는 "가져오지 않았다"는 뜻이 아닙니다. 반대로 공용 관용구(`with torch.no_grad():` 등)와 ttnn API 이름은 독립 코드에서도 겹칩니다.
- 문턱(FLOOR, 강함)은 이번에 정한 값이고 법적 기준이 아닙니다. NOTICE 대조군 7개 가운데 3개만 "강함"이었습니다.
- tt-vggt는 `51e97e7`의 내보내기본하고만 견주었습니다. `~/tt-vggt`의 다른 커밋과 미커밋 수정(`port/LOG.md` 970줄: 여섯 파일)은 보지 않았습니다.
- 추적하지 않는 폴더(`probe/`, `vggt-omega/`, `.vscode/`)는 4번의 전체 집합(`72173a6`) 밖이었습니다. 기록(`port/LOG.md` 40줄, `port/results/P-0.md` 347줄)은 `probe/device/ttv51/`에 tt-vggt 파일 사본 둘이 출처 표시 없이 있다고 적습니다. 이 폴더는 지금 `probe/*`로 무시됩니다. `.gitignore` 21-22줄이 예외로 둔 `probe/REPORT.md`, `probe/reuse_table.md`(`5a634e3`으로 추적됨)는 내보내기본과 같은 의미 있는 줄이 0줄입니다(작업 트리에서 잼, 커밋된 판과 같은 크기). 최종 HEAD의 전체 집합(284개)으로 다시 돌린 측정도 같았습니다.
- NOTICE가 적는 저장소 이름 `changh95/tt-vggt`와 `~/tt-vggt`의 원격: `port/LOG.md` 40줄과 `port/results/P-0.md` 350줄은 `~/tt-vggt`의 `origin`이 다른 계정의 저장소이고 `upstream` 원격이 `changh95/tt-vggt`라고 적습니다. `51e97e7`이 `changh95/tt-vggt`에 있는지는 네트워크 없이 확인하지 못했습니다.
- VGGT-Omega upstream(FAIR 라이선스)에서 온 파일은 분석하지 않았습니다. 눈에 띈 것만 적습니다: `models/demos/vggt_omega/tt/omega_constants.py` 3-4줄("Values come from port/CONTEX.md section 6 and the upstream vggt_omega sources @48b23c8."), upstream을 불러 쓰는 `omega_host.py`와 `models/demos/vggt_omega/reference/` 아래 파일.
- tt-vggt 원본이 제3자 코드를 담는지는 파일 머리만 봤습니다. 본문 안의 출처 없는 복사는 찾지 않았습니다.
- 법적 판단은 하지 않았습니다: 1-2줄의 주석이 4(b)의 "prominent notices"인지, README Credits가 4(c)의 표시인지, 약한 겹침이 "Derivative Works"인지.

## 5. PUB-0 파일 커밋

커밋 `72173a6`(2026-12-11 09:21:15, `docs: PUB-0 pre-publication check, verification and id re-read run`). 훅 출력은 `0 of 282 file(s) …`입니다(조율 세션의 기록). `git show --format= --name-status 72173a6`:

```
M	port/LOG.md
A	port/results/PUB-0.md
A	port/results/PUB-0_verify.md
M	port/results/board_ids/events.log
A	port/results/board_ids/ids_20261211_083621.log
A	port/results/board_ids/ids_20261211_083621_ttsmi.err
A	port/results/board_ids/ids_20261211_083621_ttsmi.json
A	port/results/board_ids/ids_20261211_083621_ttsmi_check.txt
```

- `8 files changed, 1889 insertions(+)`. `ids_20261211_083621.log`의 blob은 커밋 `56e4daf`의 `ids_20261208_162328.log`와 같은 blob(`1001fb3…`)이고 `_ttsmi.err`는 빈 blob이어서, 이 커밋의 새 blob은 여섯입니다.

태그 `port-baseline`(`ab24d43`) 뒤 오늘의 커밋(`git log port-baseline..main`, 6개. 모두 pre-commit 훅을 거쳤고 우회 없음: 조율 세션의 기록):

| 커밋 | 시각 | 메시지 | 파일 | 훅 출력(조율 세션의 기록) |
|---|---|---|---|---|
| `c42098c` | 08:53:56 | `docs: update README status with P-4 and P-5 results` | `README.md` | `0 of 276 file(s) …`(`PUB-0.md` 요약 4행) |
| `72173a6` | 09:21:15 | `docs: PUB-0 pre-publication check, verification and id re-read run` | 8 | `0 of 282 file(s) …` |
| `5a634e3` | 09:40:26 | `chore: ignore editor settings, upstream clone and probe folder; add probing report and reuse table` | 3 | `0 of 284 file(s) …` |
| `c2c18b2` | 09:40:27 | `docs: align README project structure with the repository` | 1 | `0 of 284 file(s) …` |
| `ebb5763` | 09:41:26 | `docs: log PUB-1 instruction and corrections to the 2026-12-08 16:24 entry` | 1 | `0 of 284 file(s) …` |
| `c23e647` | 09:53:38 | `docs: log a correction to the PUB-1 entry and a note on the PUB-0 control values` | 1 | `0 of 284 file(s) …` |

`git rev-list --count port-baseline..main`과 `git rev-list --count origin/main..main`은 둘 다 6입니다. 아무것도 push하지 않았습니다.

## 6. 새 클론 재스캔(스캔 C, 최종 스캔 D)

**스캔 C(6.1-6.4)는 앞 HEAD의 스캔입니다: `main` = `ebb576344809dfc3a1b7e0c70dc5bfafb41678df`, 태그 `port-baseline` = `f013c1e958a617a6860bdc76ecd469384fb71c4a` → `ab24d4344561a06ad1db4650eb0fe0df9e64d711`에 대해서 맞았고, `c23e647`이 더해진 지금의 `main`에는 맞지 않습니다. 최종 스캔은 6.5의 스캔 D(`main` = `c23e647ee4714cc13f7c160311e1e4aa3c63b51d`)입니다.** 두 스캔 모두 `port/results/PUB-1.md`, `port/results/PUB-1_verify.md`(추적하지 않음)와 GitHub 쪽(접속하지 않음)은 다루지 않습니다.

방법은 PUB-0의 스캔 A, B와 같습니다(`PUB-0.md` 3.3, 3.10). `W=/tmp/claude-1000/s/582078103497/scratchpad/pub0`. 스크립트 `$W/pub0_scan.py`(sha256 `7695c5a2c148ef03eb0b797755d277c70920095b89d9e51e099b2987731cb97f`, 36,199 B)와 `$W/pub0_control.sh`(sha256 `520b91e70609ad3c6947b213f9c63ad28a74a95729ffb8d9ca92518c7bcbf672`, 3,173 B)는 커밋된 `port/results/PUB-0.md`(HEAD) 부록의 코드 블록과 바이트 같습니다(이 문서가 블록을 잘라 견줌. PUB-0 검증자도 `cmp`로 같다고 적음: `PUB-0_verify.md` 254줄). 시작 09:42:55 KST.

### 6.1 클론과 객체 수

- 클론: `git clone --no-local "$PWD" "$W/cloneC"`. 클론의 참조 `refs/heads/main`, `refs/remotes/origin/HEAD`, `refs/remotes/origin/main` → `ebb5763…`(commit), `refs/tags/port-baseline` → `f013c1e…`(tag). HEAD = `refs/heads/main` = `ebb576344809dfc3a1b7e0c70dc5bfafb41678df`. 팩 1개, loose 0.
- 실제 저장소의 참조(스캔 C 때): `refs/heads/main` → `ebb5763…`, `refs/remotes/origin/main` → `ab24d43…`, `refs/tags/port-baseline` → `f013c1e…`(tag). 작업 트리: `?? port/results/PUB-1.md`, `?? port/results/PUB-1_verify.md`뿐.

| | 객체 | blob | tree | commit | tag |
|---|---|---|---|---|---|
| 클론 `cat-file --batch-all-objects` | 619 | 350 | 220 | 48 | 1 |
| 실제 저장소 `rev-list --objects --all`(모든 참조에서 닿는 것) | 619 | 350 | 220 | 48 | 1 |
| 실제 저장소 `cat-file --batch-all-objects`(저장된 전부) | 619 | 350 | 220 | 48 | 1 |
| 스캔 B(PUB-0) | 595 | 339 | 211 | 44 | 1 |
| `ebb5763`에서 닿고 `c42098c`에서 닿지 않는 것 | 24 | 11 | 9 | 4 | 0 |

- `main`에서만 닿는 객체는 618개입니다(`git rev-list --objects --no-object-names main | wc -l`). 클론의 619개와의 차이 1은 태그 객체입니다(`port/PUBLISH_CHECK.md` 4절 1의 방식은 `main`만 받으므로 그 방식의 객체 수는 618이 됩니다).
- `git fsck --unreachable --no-reflogs` 출력: 클론 0줄, 실제 저장소 0줄(닿지 않는 객체 0).
- 실제 저장소에만 있는 것(읽기만): reflog 47줄(`HEAD` 23, `refs/heads/main` 23, `refs/remotes/origin/main` 1), stash 없음(`no refs/stash`), `refs/original` 0, notes 0, 추적하지 않는 두 파일과 무시되는 파일. git 2.34.1.

### 6.2 검토받은 도구(클론 안의 사본)

```
note: board ids: 17 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked
0 of 619 object(s) name the home path, login, host or a board id
exit 0
note: board ids: 17 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked
0 of 284 file(s) name the home path, login, host or a board id
exit 0
```

통과 조건(`port/PUBLISH_CHECK.md` 4절 2): 두 명령 모두 마지막 줄 `0 of N …`과 `exit 0`: 예. `--objects`의 `N`(619) = 클론의 객체 수(619), 0 아님: 예(4절 1의 `main`만 받는 클론이라면 618). 두 명령 모두 `note: board ids: 17 search term(s) checked`(0 아님): 예. 284는 HEAD의 추적 파일 수입니다(`git -C "$W/cloneC" ls-tree -r HEAD --name-only | grep -c ''` = 284).

대조와 독립 스캔: `sh "$W/pub0_control.sh" "$W"` → `control exit 0`(대조 저장소의 스캔은 기대대로 `exit 1`, `37 of 37 expected (pattern, place) hits found`). `python3 -I "$W/pub0_scan.py" "$W/cloneC" …` → `scan exit 0`, 마지막 줄 `exit status: 0 (no redacted hit)`. 출력 `$W/scanC.out`(200줄)과 `$W/control_C.out`(187줄)에는 값이 없습니다: 같은 셸에서 홈 경로, 로그인 이름, 호스트 이름을 메모리로 읽어 센 수가 모두 0이고, 도구 `--check`가 `0 of 2 file(s)`, `exit 0`입니다. `$W/identities_C.txt`는 모드 600이고 출력하지 않았습니다.

### 6.3 스캔 B와 C

| 수 | 스캔 B | 스캔 C | 차이와 이유 |
|---|---|---|---|
| 클론의 객체 | 595 | 619 | +24: blob 11, tree 9, commit 4(새 커밋 넷) |
| `--objects` / `--tracked`의 N | 595 / 276 | 619 / 284 | +24 / +8(`72173a6`의 새 파일 6, `5a634e3`의 2) |
| 참조 이름 | 6 | 6 | 0 |
| 실제 저장소 reflog 줄 | 39 | 47 | +8(`HEAD` 4, `refs/heads/main` 4) |
| 가리는 대상 패턴(13행 × 9곳) | 모두 0/0 | 모두 0/0 | 0 |
| `id.BOARD_ID_HIGH/short` | 12/30 | 12/30 | 0 |
| `id_field_with_value` | 7/58 | 8/59 | +1/+1: `port/results/PUB-0.md` 1341줄(부록의 대조 스크립트가 심는 가짜 값, "a list value: no") |
| `motherboard_model` | 22/22 | 22/22 | 0 |
| `pci_bus_address` | 111/163 | 117/170 | +6/+7: `port/LOG.md` 새 판 둘(각 380줄), `PUB-0.md` 1342줄(가짜 값), `board_ids/events.log` 3, 9줄, `ids_20261211_083621_ttsmi.json` 84줄, `ids_20261211_083621_ttsmi_check.txt` 1줄 |
| `bus_id_key` | 123/247 | 130/271 | +7/+24: `port/LOG.md` 새 판 둘(각 4곳: 1197, 1207, 1240, 1569줄), `PUB-0.md` 9곳, `PUB-0_verify.md` 3곳(208, 242, 263줄), `events.log` 2, `ttsmi.json` 1, `ttsmi_check.txt` 1 |
| `token_like/ghp_` | 0 | 1/1 | `PUB-0.md` 1343줄(가짜 값) |
| `private_key_block` | 0 | 1/1 | `PUB-0.md` 1344줄(가짜 머리 줄 하나, END 줄 없음) |
| `gpu_uuid` | 0 | 1/1 | `PUB-0.md` 1345줄(가짜 값) |
| `mac_address` | 0 | 1/1 | `PUB-0.md` 1345줄(가짜 값) |
| 그 밖의 `token_like`(`gho_`, `github_pat_`, `hf_`, `sk-`, `AKIA`, `xox?-`) | 0 | 0 | 0 |
| `email_like` | 10곳, 5종 | 11곳, 6종 | +1: `PUB-0.md` 1345줄, 예약 예시 도메인(가짜 값). 공개 메일 서비스 주소는 1종 그대로 |
| `other_home_path` | 0 | 3곳, 이름 2 | `PUB-0.md` 1339, 1345, 1349줄(가짜 이름 둘) |
| 신원: 이름 / 주소 / 쌍 | 1 / 1 / 1 | 1 / 1 / 1 | 0 |
| 커밋(작성자, 커미터) | 44, 44 | 48, 48 | +4 |
| 시간대 `+0900`(커밋 날짜 칸) | 88 | 96 | +8(커밋 4 × 2) |
| 내용 속 커밋 이름 | 40/46 | 42/48 | +2: `port/LOG.md`의 새 판 둘(`72173a6`, `ebb5763`)이 40줄의 같은 글을 담음 |
| 내용 속 커밋 주소 | 2/2 | 2/2 | 0 |
| 서로 다른 경로 / `rev-list` 경로 | 293 / 253 | 302 / 260 | +9(새 파일 8과 `probe` 트리) / +7 |
| 금지 경로, 5 MB 넘는 blob, 이진 blob | 0, 0, 0 | 0, 0, 0 | 0 |
| blob 크기 합 (B) | 11,045,996 | 11,817,343 | +771,347 = 새 blob 11개 크기의 합 |
| 가장 큰 blob | `port/LOG.md` 243,445 B | `port/LOG.md` 261,729 B | 새 판 |
| `.git` `du -sb` / 파일 크기 합 (B) | 1,287,363 / 1,217,731 | 1,465,687 / 1,396,055 | +178,324 / +178,324 |
| 대조(메모리 / 필드 / 가짜 저장소) | 63/63, 6/6, 37/37 | 63/63, 6/6, 37/37 | 0 |

- 0에서 1-3으로 오른 칸(`token_like/ghp_`, `private_key_block`, `gpu_uuid`, `mac_address`, `other_home_path`)과 `email_like`, `id_field_with_value`의 늘어남은 모두 `port/results/PUB-0.md` 1339-1349줄 한 곳입니다. 이 줄들은 PUB-0 부록 "### `$W/pub0_control.sh` (대조, 가짜 값만)"(1316줄부터)의 대조 스크립트 본문이고, 스크립트가 일회용 저장소에 심는 가짜 값입니다(위치는 `$W1/new_hits.py`로 셈. 값은 출력하지 않고, 다른 홈 경로의 이름은 앞 두 글자와 길이만 봄: 하나는 `fake`를 담고 하나는 `other`로 시작). 이 칸들은 가리는 대상이 아니고 참고 수입니다. 가짜 토큰은 접두 뒤 36자로 GitHub 개인 토큰의 형식과 길이가 같습니다. GitHub의 secret scanning이나 push protection이 이 줄을 거는지는 확인하지 않았습니다(네트워크 없음).
- 새 blob 11개(`git rev-list --objects ebb5763 --not c42098c`): `.gitignore`, `README.md`, `port/LOG.md` 둘, `port/results/PUB-0.md`, `port/results/PUB-0_verify.md`, `port/results/board_ids/events.log`, `ids_20261211_083621_ttsmi.json`, `ids_20261211_083621_ttsmi_check.txt`, `probe/REPORT.md`, `probe/reuse_table.md`. `.gitignore`, `README.md`, 두 probe 파일에는 어느 칸도 걸리지 않았습니다.
- `diff "$W/scanB.out" "$W/scanC.out"`의 나머지 줄은 걸린 옛 blob마다 "든 커밋 수"가 4씩 늘어난 것(새 커밋 넷도 그 blob을 담음)과, 신원 문자열 목록에서 `port/LOG.md`의 판 둘이 더해지고 "in HEAD"가 옮겨 간 것입니다.

### 6.4 명령 (실행한 그대로)

````sh
cd ~/tt-vggt-omega && date '+%Y-%m-%d %H:%M %Z'; git --no-optional-locks log --oneline -6; git --no-optional-locks status --short; git --no-optional-locks for-each-ref --format='%(refname) %(objectname) %(objecttype)'; W=/tmp/claude-1000/s/582078103497/scratchpad/pub0; ls "$W" | head -50; sha256sum "$W/pub0_scan.py" "$W/pub0_control.sh"
cd ~/tt-vggt-omega && git --no-optional-locks show HEAD:port/results/PUB-0.md > "$W1/PUB-0_head.md"; sed -n '109,202p;334,409p' "$W1/PUB-0_head.md"
python3 -I - "$W1/PUB-0_head.md" "$W" <<'EOF'
import sys, re, hashlib
md=open(sys.argv[1],encoding='utf-8').read().split('\n')
W=sys.argv[2]
def block(head):
    i=next(k for k,l in enumerate(md) if l.startswith(head))
    j=next(k for k in range(i+1,len(md)) if md[k].startswith('```'))
    fence=md[j].strip('`a-z') or '```'
    k=next(k for k in range(j+1,len(md)) if md[k].startswith(md[j][:3]) and md[k].strip()==md[j][:len(md[k].strip())] and set(md[k].strip())=={'`'})
    return '\n'.join(md[j+1:k])+'\n'
for head,f in (("### `$W/pub0_scan.py`","pub0_scan.py"),("### `$W/pub0_control.sh`","pub0_control.sh")):
    b=block(head).encode()
    d=open(W+'/'+f,'rb').read()
    print(f, "appendix bytes", len(b), "file bytes", len(d), "equal", b==d, "sha256 appendix", hashlib.sha256(b).hexdigest()[:16])
EOF
grep -n -i -E 'pub0_scan|pub0_control|byte|cmp|sha256' ~/tt-vggt-omega/port/results/PUB-0_verify.md | head -20 | cut -c1-300
cd ~/tt-vggt-omega && W=/tmp/claude-1000/s/582078103497/scratchpad/pub0 && date '+%H:%M:%S'; git for-each-ref; git rev-parse HEAD; git --no-optional-locks status --short; test -e "$W/cloneC" && echo "cloneC exists" || git clone --no-local "$PWD" "$W/cloneC" 2>&1 | sed 's#/home/[^ ]*#<path>#g'; C="$W/cloneC"; git -C "$C" for-each-ref; git -C "$C" rev-parse HEAD; git -C "$C" symbolic-ref HEAD; git -C "$C" cat-file --batch-all-objects --batch-check | wc -l; git -C "$C" cat-file --batch-all-objects --batch-check | awk '{print $2}' | sort | uniq -c; git -C "$C" fsck --unreachable --no-reflogs 2>&1 | wc -l; git -C "$C" count-objects -v | grep -E 'count|in-pack|packs'
cd ~/tt-vggt-omega && git rev-list --objects --no-object-names --all | wc -l; git rev-list --objects --no-object-names --all | git cat-file --batch-check='%(objecttype)' | sort | uniq -c; git cat-file --batch-all-objects --batch-check | wc -l; git cat-file --batch-all-objects --batch-check | awk '{print $2}' | sort | uniq -c; git reflog --all | wc -l; for f in $(find .git/logs -type f); do printf '  %s %s\n' "$(wc -l < "$f")" "$f"; done; git fsck --unreachable --no-reflogs 2>&1 | wc -l; git rev-parse -q --verify refs/stash || echo "no refs/stash"; git for-each-ref refs/original | wc -l; git for-each-ref refs/notes | wc -l; git --version; git rev-list --objects --no-object-names main | wc -l; git rev-list --objects --no-object-names ebb5763 --not c42098c | git cat-file --batch-check='%(objecttype)' | sort | uniq -c
(cd "$W/cloneC" && python3 port/device/redact_paths.py --check --objects); echo "exit $?"; (cd "$W/cloneC" && python3 port/device/redact_paths.py --check --tracked); echo "exit $?"; git -C "$W/cloneC" ls-tree -r HEAD --name-only | grep -c ''
ls -d "$W/control" 2>/dev/null; sed -n '1,30p' "$W/pub0_control.sh" | grep -n -E 'control|rm ' | head
tail -15 "$W/pub0_control.sh"
cd ~/tt-vggt-omega && sh "$W/pub0_control.sh" "$W" > "$W/control_C.out"; echo "control exit $?"; python3 -I "$W/pub0_scan.py" "$W/cloneC" --origin-repo "$HOME/tt-vggt-omega" --identities-out "$W/identities_C.txt" > "$W/scanC.out"; echo "scan exit $?"; du -sb "$W/cloneC/.git"; du -sh "$W/cloneC/.git"; wc -l "$W/scanC.out" "$W/scanB.out" "$W/control_C.out" "$W/control_B.out"; diff "$W/control_B.out" "$W/control_C.out" | head; tail -5 "$W/control_C.out"
grep -n -E 'control|63|of 6|memory|field' "$W/control_C.out" | head -12; echo ====; diff "$W/scanB.out" "$W/scanC.out"
sed -n '1,36p;51,110p' "$W/scanC.out" | cut -c1-260
sed -n '110,200p' "$W/scanC.out" | cut -c1-200
grep -n -E '^[A-Z_]+ *=|re\.compile|def (find|count|scan|email|other_home|extra)' "$W/pub0_scan.py" | head -60 | cut -c1-200
sed -n '340,380p' "$W/pub0_scan.py"; grep -n 'def ' "$W/pub0_scan.py" | sed -n '1,60p' | cut -c1-120
cd ~/tt-vggt-omega && git --no-optional-locks rev-list --objects ebb5763 --not c42098c | while read o p; do t=$(git cat-file -t $o); [ "$t" = blob ] && echo "$o $(git cat-file -s $o) $p"; done; for c in 72173a6 5a634e3 c2c18b2 ebb5763; do echo "== $c"; git --no-optional-locks show --stat --format='%h %ad %s' --date=format:'%H:%M:%S' $c | cat; done
sed -n '379,394p' "$W/pub0_scan.py"; cd "$W/pub1" && python3 -I - <<'EOF'
(여기 있던 스크립트 본문 20줄은 PUB-2에서 뺌)
EOF
cd "$W/cloneC" && python3 -I "$W/pub1/new_hits.py" "$W/pub0_scan.py" ebb5763 c42098c
cd "$W/cloneC" && python3 -I - "$W/pub0_scan.py" <<'EOF'
import sys, subprocess, importlib.util
spec=importlib.util.spec_from_file_location("ps", sys.argv[1]); ps=importlib.util.module_from_spec(spec); spec.loader.exec_module(ps)
d=subprocess.run(["git","cat-file","blob","ee5999214b8ffd9c1f01d6d621c82a3093b48ed9"],stdout=subprocess.PIPE).stdout
ln=lambda i: d.count(b"\n",0,i)+1
for m in ps.FIELD_RE.finditer(d):
    if m.group(2)!=b"REDACTED": print("field at L", ln(m.start()), "field name", m.group(1).decode(), "value len", len(m.group(2)), "value has 'fake'/'zz':", b"fake" in m.group(2).lower() or b"zz" in m.group(2).lower())
for m in __import__('re').finditer(rb"@", d):
    e=ps.find_emails(d[max(0,m.start()-64):m.start()+100])
    if e: print("email-like at L", ln(m.start()), "domain ends", e[0][1][-8:].decode())
for m in ps.OTHER_HOME_RE.finditer(d):
    print("other home at L", ln(m.start()), "name starts", m.group(1)[:5].decode())
lines=d.split(b"\n")
for i,l in enumerate(lines,1):
    if l.startswith(b"### ") and (b"pub0_control" in l or b"pub0_scan" in l) or l.startswith(b"## \xec\x82\xac\xec\x9a\xa9\xec\x9e\x90"): print("heading L", i, l[:60].decode())
EOF
cd ~/tt-vggt-omega && grep -n '^#' port/PUBLISH_CHECK.md; awk '/^## 4/{f=1} f' port/PUBLISH_CHECK.md | head -40 | cut -c1-300; git rev-parse 72173a6:port/results/board_ids/ids_20261211_083621.log 72173a6:port/results/board_ids/ids_20261211_083621_ttsmi.err; git log --all --format=%h --find-object=$(git rev-parse 72173a6:port/results/board_ids/ids_20261211_083621.log) | tail -1; git ls-tree -r 56e4daf port/results/board_ids/ | awk '{print $3, $4}' | cut -c1-12,41-
cd ~/tt-vggt-omega && python3 -I - "$W/scanC.out" "$W/control_C.out" <<'EOF'
import os, sys, pwd, socket
home=os.path.realpath(os.path.expanduser('~')); login=pwd.getpwuid(os.getuid()).pw_name; host=socket.gethostname()
for p in sys.argv[1:]:
    t=open(p,encoding='utf-8',errors='replace').read()
    print(os.path.basename(p), "home", t.count(home), "login", t.count(login), "host", t.count(host))
EOF
python3 port/device/redact_paths.py --check "$W/scanC.out" "$W/control_C.out"; echo "exit $?"; stat -c '%a' "$W/identities_C.txt"
cd ~/tt-vggt-omega && python3 -I - "$W/pub0_scan.py" <<'EOF'
import sys, subprocess, importlib.util
spec=importlib.util.spec_from_file_location("ps", sys.argv[1]); ps=importlib.util.module_from_spec(spec); spec.loader.exec_module(ps)
d=subprocess.run(["git","show","HEAD:port/results/PUB-0.md"],stdout=subprocess.PIPE).stdout
for m in ps.TOKEN_RES["ghp_"].finditer(d): print("ghp_ token-like length after prefix", len(m.group(0))-4, "line", d.count(b"\n",0,m.start())+1)
for m in ps.PRIVATE_KEY_RE.finditer(d): print("private key header line", d.count(b"\n",0,m.start())+1, "followed by END line:", b"-----END" in d[m.end():m.end()+400])
EOF
git show HEAD:port/results/PUB-0.md | sed -n '1336,1350p' | sed -E 's/(ghp_)[A-Za-z0-9]+/\1<…>/; s/([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}/<mac>/; s/GPU-[0-9a-fA-F-]+/GPU-<…>/' | cut -c1-160
````

(`W1=$W/pub1`. 같은 단계에서 1-3, 5절의 사실을 위해 돌린 명령은 부록 "명령 (2차)"에 있습니다.)

### 6.5 스캔 D (최종, `c23e647`)

**스캔 D는 `main` = `c23e647ee4714cc13f7c160311e1e4aa3c63b51d`, 태그 `port-baseline` = `f013c1e958a617a6860bdc76ecd469384fb71c4a` → `ab24d4344561a06ad1db4650eb0fe0df9e64d711`에 대해서만 맞습니다.** `port/results/PUB-1.md`, `port/results/PUB-1_verify.md`(추적하지 않음)와 GitHub 쪽(접속하지 않음)은 다루지 않습니다. 방법과 스크립트는 스캔 C와 같습니다(두 스크립트의 sha256이 6절 머리와 같음). 시작 09:54:16 KST.

- 클론: `git clone --no-local "$PWD" "$W/cloneD"`. 클론의 참조 `refs/heads/main`, `refs/remotes/origin/HEAD`, `refs/remotes/origin/main` → `c23e647…`(commit), `refs/tags/port-baseline` → `f013c1e…`(tag). HEAD = `refs/heads/main` = `c23e647ee4714cc13f7c160311e1e4aa3c63b51d`. 팩 1개, loose 0.
- 실제 저장소의 참조: `refs/heads/main` → `c23e647…`, `refs/remotes/origin/main` → `ab24d43…`, `refs/tags/port-baseline` → `f013c1e…`(tag). 작업 트리: `?? port/results/PUB-1.md`, `?? port/results/PUB-1_verify.md`뿐.
- 객체: 클론 623 = 실제 저장소의 모든 참조에서 닿는 것 623 = 저장된 전부 623(blob 351, tree 222, commit 49, tag 1). `c23e647`에서 닿고 `ebb5763`에서 닿지 않는 것은 넷입니다: 커밋 1(297 B), 트리 2(최상위 278 B, `port` 215 B), blob 1(`port/LOG.md` 264,618 B). 조율 세션이 예상한 셋보다 트리가 하나 많습니다: `port/LOG.md`가 바뀌면 `port` 트리와 최상위 트리가 둘 다 새로 생깁니다. `main`에서만 닿는 객체는 622개입니다(+ 태그 객체 1 = 623).
- `git fsck --unreachable --no-reflogs` 출력: 클론 0줄, 실제 저장소 0줄. 실제 저장소에만 있는 것: reflog 49줄(`HEAD` 24, `refs/heads/main` 24, `refs/remotes/origin/main` 1), stash 없음, `refs/original` 0, notes 0.

검토받은 도구(클론 D 안의 사본, 글자 그대로):

```
note: board ids: 17 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked
0 of 623 object(s) name the home path, login, host or a board id
exit 0
note: board ids: 17 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked
0 of 284 file(s) name the home path, login, host or a board id
exit 0
```

통과 조건(`port/PUBLISH_CHECK.md` 4절 2): 두 명령 모두 마지막 줄 `0 of N …`과 `exit 0`: 예. `--objects`의 `N`(623) = 클론의 객체 수(623), 0 아님: 예(4절 1의 `main`만 받는 클론이라면 622). 두 명령 모두 `note: board ids: 17 search term(s) checked`: 예. 284는 HEAD의 추적 파일 수입니다(`git -C "$W/cloneD" ls-tree -r HEAD --name-only | grep -c ''` = 284).

대조 `control exit 0`(대조 저장소의 스캔은 기대대로 `exit 1`, `37 of 37 expected (pattern, place) hits found`), 스캔 `scan exit 0`, 마지막 줄 `exit status: 0 (no redacted hit)`. `$W/scanD.out`(201줄)과 `$W/control_D.out`(187줄)에는 값이 없습니다(같은 셸의 메모리 검사 0건, 도구 `--check` `0 of 2 file(s)`, `exit 0`). `$W/identities_D.txt`는 모드 600이고 출력하지 않았습니다.

| 수 | 스캔 C (`ebb5763`) | 스캔 D (`c23e647`) | 차이와 이유 |
|---|---|---|---|
| 클론의 객체 | 619 | 623 | +4 |
| blob / tree / commit / tag | 350 / 220 / 48 / 1 | 351 / 222 / 49 / 1 | +1 / +2 / +1 / 0 |
| 실제 저장소: 모든 참조 / 저장된 전부 / `main`만 | 619 / 619 / 618 | 623 / 623 / 622 | +4 |
| `--objects` / `--tracked`의 N | 619 / 284 | 623 / 284 | +4 / 0 |
| 참조 이름 | 6 | 6 | 0 |
| 실제 저장소 reflog 줄 | 47 | 49 | +2(`HEAD` 1, `refs/heads/main` 1) |
| 가리는 대상 패턴(13행 × 9곳) | 모두 0/0 | 모두 0/0 | 0 |
| `id.BOARD_ID_HIGH/short` | 12/30 | 12/30 | 0 |
| `id_field_with_value` | 8/59 | 8/59 | 0 |
| `motherboard_model` | 22/22 | 22/22 | 0 |
| `pci_bus_address` | 117/170 | 118/171 | +1/+1: 새 `port/LOG.md`(380줄) |
| `bus_id_key` | 130/271 | 131/275 | +1/+4: 새 `port/LOG.md`(1197, 1207, 1240, 1569줄) |
| `token_like/ghp_`, `private_key_block`, `gpu_uuid`, `mac_address` | 각 1/1 | 각 1/1 | 0 |
| 그 밖의 `token_like` | 0 | 0 | 0 |
| `email_like` | 11곳, 6종 | 11곳, 6종 | 0 |
| `other_home_path` | 3곳, 이름 2 | 3곳, 이름 2 | 0 |
| 신원: 이름 / 주소 / 쌍 | 1 / 1 / 1 | 1 / 1 / 1 | 0 |
| 커밋(작성자, 커미터) | 48, 48 | 49, 49 | +1 |
| 시간대 `+0900`(커밋 날짜 칸) | 96 | 98 | +2 |
| 내용 속 커밋 이름 | 42/48 | 43/49 | +1/+1: 새 `port/LOG.md`가 40줄의 같은 글을 담음 |
| 내용 속 커밋 주소 | 2/2 | 2/2 | 0 |
| 서로 다른 경로 / `rev-list` 경로 | 302 / 260 | 302 / 260 | 0 |
| 금지 경로, 5 MB 넘는 blob, 이진 blob | 0, 0, 0 | 0, 0, 0 | 0 |
| blob 크기 합 (B) | 11,817,343 | 12,081,961 | +264,618 = 새 `port/LOG.md` |
| 가장 큰 blob | `port/LOG.md` 261,729 B | `port/LOG.md` 264,618 B | 새 판 |
| `.git` `du -sb` / 파일 크기 합 (B) | 1,465,687 / 1,396,055 | 1,471,286 / 1,401,654 | +5,599 / +5,599 |
| 대조(메모리 / 필드 / 가짜 저장소) | 63/63, 6/6, 37/37 | 63/63, 6/6, 37/37 | 0 |

- 새 blob(`c23e647`의 `port/LOG.md`)에 걸린 것은 PCI 주소 1곳(380줄), `bus_id` 4곳, 커밋 이름 1곳(40줄)이고, 모두 앞 판들에 있던 줄입니다(`$W1/new_hits.py`). 새 정정 항목(1635-1643줄)은 가짜 값을 줄 번호와 종류로만 적고 값을 담지 않아서, 토큰 형태, 개인 키, GPU UUID, MAC, 다른 홈 경로, 이메일 형태 칸은 늘지 않았습니다.
- `diff "$W/scanC.out" "$W/scanD.out"`의 나머지 줄은 걸린 옛 blob마다 "든 커밋 수"가 1씩 늘어난 것과, 신원 문자열 목록의 "in HEAD"가 새 `port/LOG.md`로 옮겨 간 것입니다.

명령(스캔 D, 실행한 그대로. `W=/tmp/claude-1000/s/582078103497/scratchpad/pub0`):

````sh
cd ~/tt-vggt-omega && W=/tmp/claude-1000/s/582078103497/scratchpad/pub0 && date '+%H:%M:%S'; git for-each-ref; git rev-parse HEAD; git --no-optional-locks status --short; sha256sum "$W/pub0_scan.py" "$W/pub0_control.sh" | cut -c1-64; test -e "$W/cloneD" && echo "cloneD exists" || git clone --no-local "$PWD" "$W/cloneD" 2>&1 | sed 's#/home/[^ ]*#<path>#g'; C="$W/cloneD"; git -C "$C" for-each-ref; git -C "$C" rev-parse HEAD; git -C "$C" symbolic-ref HEAD; git -C "$C" cat-file --batch-all-objects --batch-check | wc -l; git -C "$C" cat-file --batch-all-objects --batch-check | awk '{print $2}' | sort | uniq -c; git -C "$C" fsck --unreachable --no-reflogs 2>&1 | wc -l; git -C "$C" count-objects -v | grep -E 'count|in-pack|packs'
cd ~/tt-vggt-omega && W=/tmp/claude-1000/s/582078103497/scratchpad/pub0; git rev-list --objects --no-object-names --all | wc -l; git rev-list --objects --no-object-names --all | git cat-file --batch-check='%(objecttype)' | sort | uniq -c; git cat-file --batch-all-objects --batch-check | wc -l; git cat-file --batch-all-objects --batch-check | awk '{print $2}' | sort | uniq -c; git reflog --all | wc -l; for f in $(find .git/logs -type f); do printf '  %s %s\n' "$(wc -l < "$f")" "$f"; done; git fsck --unreachable --no-reflogs 2>&1 | wc -l; git rev-parse -q --verify refs/stash || echo "no refs/stash"; git for-each-ref refs/original | wc -l; git for-each-ref refs/notes | wc -l; git rev-list --objects --no-object-names main | wc -l; git rev-list --objects c23e647 --not ebb5763 | while read o p; do echo "$(git cat-file -t $o) $(git cat-file -s $o) ${p:-<root>}"; done; git --no-optional-locks show --stat --format='%h %ad %s' --date=format:'%F %T' c23e647 | cat; git --no-optional-locks diff ebb5763 c23e647 -- port/LOG.md | grep -c '^-[^-]'; git --no-optional-locks diff ebb5763 c23e647 -- port/LOG.md | grep '^@@'
W=/tmp/claude-1000/s/582078103497/scratchpad/pub0; (cd "$W/cloneD" && python3 port/device/redact_paths.py --check --objects); echo "exit $?"; (cd "$W/cloneD" && python3 port/device/redact_paths.py --check --tracked); echo "exit $?"; git -C "$W/cloneD" ls-tree -r HEAD --name-only | grep -c ''; ls -d "$W/control" 2>/dev/null; cd ~/tt-vggt-omega && sh "$W/pub0_control.sh" "$W" > "$W/control_D.out"; echo "control exit $?"; python3 -I "$W/pub0_scan.py" "$W/cloneD" --origin-repo "$HOME/tt-vggt-omega" --identities-out "$W/identities_D.txt" > "$W/scanD.out"; echo "scan exit $?"; du -sb "$W/cloneD/.git"; wc -l "$W/scanD.out" "$W/control_D.out"; tail -3 "$W/control_D.out"; grep -n -E 'matcher control' "$W/control_D.out" "$W/scanD.out"; tail -1 "$W/scanD.out"
W=/tmp/claude-1000/s/582078103497/scratchpad/pub0; diff "$W/scanC.out" "$W/scanD.out" | grep -v -E '^[<>]     hit [0-9a-f]{40} blob:|^[<>]     [0-9a-f]{40} blob [0-9]+ occurrence' | cut -c1-220; cd "$W/cloneD" && python3 -I "$W/pub1/new_hits.py" "$W/pub0_scan.py" c23e647 ebb5763; cd ~/tt-vggt-omega && python3 -I - "$W/scanD.out" "$W/control_D.out" <<'EOF'
import os, sys, pwd, socket
home=os.path.realpath(os.path.expanduser('~')); login=pwd.getpwuid(os.getuid()).pw_name; host=socket.gethostname()
for p in sys.argv[1:]:
    t=open(p,encoding='utf-8',errors='replace').read()
    print(os.path.basename(p), "home", t.count(home), "login", t.count(login), "host", t.count(host))
EOF
python3 port/device/redact_paths.py --check "$W/scanD.out" "$W/control_D.out"; echo "exit $?"; stat -c '%a' "$W/identities_D.txt"
````

(그 밖의 3차 명령은 부록 "명령 (3차)"에 있습니다.)

## 7. 작업 폴더 삭제

조율 세션이 했습니다(2026-12-11 10:04:34, 모든 에이전트가 끝난 뒤).

- 지운 것: `/tmp/claude-1000/s/582078103497/scratchpad/pub0` 폴더 전체. 이 문서의 `$W`(PUB-0의 작업 폴더)이고 `$W1`(`pub0/pub1`)과 검증 에이전트의 폴더(`pub0/verify`)가 그 안에 있었습니다. 지우기 전: 파일 2,440개, 63,669,775 B(`find … -type f | wc -l`, `du -sb`).
- 안에 있던 것: 구현 에이전트의 클론 넷(`cloneA`~`cloneD`), 검증 에이전트의 클론 셋(`verify/cloneV`, `cloneV2`, `cloneV3`), 신원 값 파일 넷(`identities.txt`, `identities_B.txt`, `identities_C.txt`, `identities_D.txt`. 각 600), 스캔·대조 스크립트와 출력(`pub0_scan.py`, `pub0_control.sh`, `scanA.out`~`scanD.out`, `control_A.out`~`control_D.out`), 태그 메시지 파일, README 출처 표, 4번의 스크립트와 출력(`pub1/`), tt-vggt `51e97e7`의 export 둘(`pub1/ttvggt`, `verify/ttvggt`), 검증 에이전트의 스크립트와 임시 저장소.
- 명령: `rm -rf "$W"`(종료 코드 0). 지운 뒤: `pub0` 없음, 상위 폴더 `scratchpad`는 비어 있음. `/tmp` 아래 세 단계까지에서 이 사용자 소유의 `identities*`, `clone*`, `publish_check*`, `pub0*`, `pub1*` 이름: 0개.
- 지우지 않은 것: `~/.config/tt-vggt-omega/board_ids.json`(id 목록. 훅과 점검 도구가 쓰는 파일이고 작업 폴더가 아님). `/tmp`의 다른 항목(이 작업이 만들지 않은 것)은 건드리지 않았습니다.
- 스크립트의 글은 남아 있습니다: `pub0_scan.py`와 `pub0_control.sh`는 `port/results/PUB-0.md`의 부록에, 4번의 스크립트는 이 문서의 부록에 전문이 있습니다. PUB-0과 PUB-1의 작업은 신원 값을 저장소의 파일에 새로 적지 않았습니다(전부터 파일 내용에 들어 있던 곳은 `port/results/PUB-0.md` 3.5.1. 값은 `git log --format='%an <%ae>'`로 다시 볼 수 있음).

## 검증

별도 검증 에이전트 하나가 네 차례 봤습니다(`port/results/PUB-1_verify.md`. 보드 없이, 저장소는 읽기만, 자기 클론과 export는 임시 폴더에). 이 절은 조율 세션이 검증 에이전트의 보고를 옮겨 적은 것입니다.

- **A차**(1·2번의 수정, 두 probe 파일, LOG 정정 항목의 초안. 커밋 전): 막힘 0, 고칠 것 2, 참고 7. `.gitignore`는 덧붙이기만 했고 추적하던 파일이 무시 대상이 된 것은 0, `git add -A --dry-run`은 기대한 네 파일만 냄. 임시 저장소에서 확인: `probe/`로 적으면 예외 두 파일이 스테이징되지 않고 `probe/*`로 적으면 그 둘만 됨. 두 probe 파일은 도구 `0 of 2 file(s) …`, 자체 검색 0건, 코드 블록 0개. README 블록의 모든 줄이 맞음. 고칠 것 둘은 정정 항목 초안의 문구(추론을 사실처럼 적은 곳, PUB-0 항목 때문에 틀려진 문장)이고 커밋 전에 검증 에이전트의 글대로 반영했습니다.
- **B차**(4번의 독립 확인. 이 문서를 읽지 않고 함): 막힘 0, 고칠 것 0, 참고 6. 라이선스 전문, `NOTICE`의 일곱 줄, 머리의 다섯 요소, 4절 (a)~(d)의 사실이 이 문서와 같음. `test_ttvggt_runner_host.py`는 수만 적고 분류하지 않음(4.2, 4.5에 적힌 대로).
- **C차**(커밋 넷, LOG "09:41" 항목, `ebb5763`에 대한 자체 스캔, 4번의 대조): 막힘 0, 고칠 것 1, 참고 6. 자체 클론 619개에서 도구 `0 of 619`·`0 of 284`, 자체 검색 0건. 고칠 것은 LOG "09:41" 항목의 `omega_mirror.py` 문장(누구의 보고인지)이고, 정정 항목을 커밋 `c23e647`로 더했습니다(3절). 4번의 수(`pcc` 8줄, `multi_pcc` 7줄, 공유 줄 수의 세는 규칙)는 그 뒤 구현 에이전트가 다시 세어 이 문서에 반영했습니다.
- **D차**(커밋 `c23e647`, 최종 HEAD에 대한 자체 스캔, 이 문서 대조): 막힘 0, 고칠 것 1, 참고 4. 자체 클론 623개(커밋 49, 트리 222, blob 351, 태그 1. 실제 저장소의 닿는 객체와 차이 0)에서 도구 `0 of 623 object(s) …`·`0 of 284 file(s) …`, 둘 다 `exit 0`, 자체 검색 0건(대조 35곳 검출), 금지 경로 0, 5 MB 넘는 blob 0. 스캔이 유효한 곳: `main` = `c23e647ee4714cc13f7c160311e1e4aa3c63b51d`, 태그 객체 `f013c1e958a617a6860bdc76ecd469384fb71c4a`. 이 문서의 값 약 190개를 대조해 불일치 1(고칠 것: 4.4절 4(a)의 README 줄 번호 "110줄" → "110-111줄"). 부록의 코드 블록 8개는 스크립트 파일과 `cmp`로 같음. 이 문서에서 식별자 값, 커밋 이름·주소, 메인보드 모델 0건.
- D차의 참고 가운데 알아 둘 것:
  - 검증 에이전트 자신의 B차 정정: "유래를 적은 커밋 메시지가 없다"는 B차의 말은 제목만 검색한 결과였고, 커밋 `8193cfb`의 본문에 "derived from tt-vggt 51e97e7"이 있습니다(이 문서 4.2.6이 인용. 그 파일들은 이미 `NOTICE`에 있음).
  - 결정 1번의 "비공개 원격에 이미 올라가 있습니다"는 git 기록이 아니라 사용자의 말(`port/LOG.md` 1533줄)과 로컬 `origin/main` 참조에 기댑니다.
  - 4.5절 3번의 "불일치"와 LOG 정정 항목의 "`NOTICE`에 없는 원본 하나가 파일 10줄에 더 적혀 있습니다"는 같은 사실을 다르게 적은 것입니다.
- **검증하지 않은 것**: 4번의 출력 파일(`$W1/*.out`) 자체, 4.2.3의 바닥값 아래 폴더별 수, `.git` 크기와 reflog 줄 수, 훅 출력(조율 세션의 기록. 검증 에이전트의 `--tracked` 실행은 같은 수 284), GitHub의 비밀 검사가 `PUB-0.md`의 가짜 값에 반응하는지(네트워크에 접속하지 않음), 법적 판단.
- 조율 세션이 덧붙이는 사실 둘: LOG "09:54" 정정 항목의 제목 시각은 `date` 09:53:18을 올림한 것이고 그 커밋의 시각은 09:53:38입니다(3절). 스캔 D와 검증 D차 뒤에는 커밋하지 않았습니다(`git rev-parse main` = `c23e647…`, 이 절을 쓸 때).
- **검증 뒤 수정, 재검증 안 됨**(조율 세션, 2026-12-11 10:05): 이 절과 7절을 채움. 머리말에 검증 줄을 더함. 요약 표 7행을 채움. 4.4절 4(a)의 "110줄"을 D차의 글대로 "110-111줄"로 고침. 그 밖의 숫자와 표는 건드리지 않았습니다.

## 부록

### 스크립트

모두 `$W1`에 있고 `python3 -I`로 돌렸습니다(표준 라이브러리만). 아래는 마지막 판의 전문입니다.

#### `$W1/apache_check.py`

4번 (a)에서 `third_party/APACHE-2.0.txt`가 Apache-2.0 전문인지 로컬의 라이선스 파일들과 대조한 스크립트. 198줄, sha256 `e5e354b68c7ecff226f7ff7a9bc632fd281735dca1cfed51fe5ef5fa395107f4`(코드 블록 안의 글 전체, 줄 끝 포함). 전문은 PUB-2(2026-12-11, 사용자 지시)에서 이 문서에서 뺐습니다.

#### `$W1/derive_scan.py`

4번 (b)에서 `NOTICE`와 따로 tt-vggt @51e97e7에서 온 파일 목록을 다시 만든 스크립트(파일 자신의 선언, 내보내기본과의 줄 겹침). 273줄, sha256 `c206675392154669b42463cef1bd576ac91c1881616f91404d6d5e33979818f9`(코드 블록 안의 글 전체, 줄 끝 포함). 전문은 PUB-2(2026-12-11, 사용자 지시)에서 이 문서에서 뺐습니다.

#### `$W1/pair_detail.py`

4번 (b)에서 고른 (저장소 파일, tt-vggt 파일) 쌍의 공유 줄 수, 비율, 가장 긴 연속 구간을 `derive_scan.py`와 같은 줄 규칙으로 낸 스크립트. 73줄, sha256 `3bb48ffbe13de162b0828d85e877dc67605c2758290ad0d61543b3c91214b451`(코드 블록 안의 글 전체, 줄 끝 포함). 전문은 PUB-2(2026-12-11, 사용자 지시)에서 이 문서에서 뺐습니다.

#### `$W1/head_check.py`

4번 (c)에서 각 파일의 첫 30줄이 tt-vggt 출처(저장소, 커밋, 원본 경로, 라이선스, 수정, 날짜)를 적는지 HEAD 판과 옛 판에서 본 스크립트. 75줄, sha256 `120cbf5ef119ed86aef30f2d1e8e2886c09184a478279895634016e9cfdf61f4`(코드 블록 안의 글 전체, 줄 끝 포함). 전문은 PUB-2(2026-12-11, 사용자 지시)에서 이 문서에서 뺐습니다.

#### `$W1/assemble.py`

이 문서의 표시 줄 자리에 스크립트 전문과 명령 목록을 넣은 스크립트. 34줄, sha256 `920f4e207e43e67b2090ff6b93440218664fe2247b5af2d0244e47888976f439`(코드 블록 안의 글 전체, 줄 끝 포함). 전문은 PUB-2(2026-12-11, 사용자 지시)에서 이 문서에서 뺐습니다.

### 명령 (실행한 그대로)

모든 명령은 `W1=/tmp/claude-1000/s/582078103497/scratchpad/pub0/pub1`이 정해진 셸에서 돌렸습니다. 명령 안에 이 값을 글자로 적은 곳은 `$W1`로 바꿔 적었습니다(그 밖은 그대로). 스크립트 넷은 Write 도구로 만들었고 `derive_scan.py`의 독스트링 두 줄은 첫 실행 전에 Edit 도구로 더했습니다. Read 도구로 읽은 것: `port/CONTEX.md` 33-54줄, `port/results/PUB-0.md` 1-110줄과 1398줄-끝, `$W1/apache_check.out`.

````sh
# 상태와 문서 형식
cd ~/tt-vggt-omega && git --no-optional-locks status --short | head -30; git --no-optional-locks log --oneline -5; date '+%Y-%m-%d %H:%M %Z'; ls; ls port/results | head -50; ls -la "$W1" | sed 's#/home/[^ ]*#~#g'
cd ~/tt-vggt-omega && cat -n NOTICE; echo ----; wc -l port/results/PUB-0.md; head -c 0 /dev/null; grep -n '^#' port/results/PUB-0.md | head -60
cd ~/tt-vggt-omega && grep -n '^#' port/CONTEX.md | head -40; echo ---; ls port; ls port/device port/stage1 2>/dev/null; ls models models/tests models/demos/vggt_omega models/demos/vggt_omega/tt third_party

# tt-vggt 51e97e7 내보내기 (~/tt-vggt는 읽기만)
cd ~/tt-vggt-omega && git --no-optional-locks -C ~/tt-vggt rev-parse --verify '51e97e7^{commit}' >/dev/null && echo "commit ok"; mkdir -p "$W1/ttvggt" && git --no-optional-locks -C ~/tt-vggt archive 51e97e7 | tar -x -C "$W1/ttvggt"; echo "archive exit $?"; cd "$W1/ttvggt" && find . -type f | sort | head -100; find . -type f | wc -l
cd "$W1/ttvggt" && grep -n -i -E 'licen|copyright|spdx|apache|author|tt-metal|vggt.*(from|adapted)|facebook' README.md | head -40; echo; wc -l README.md; ls -la | sed 's#/home/[^ ]*#~#g'
cd "$W1/ttvggt" && sed -n '410,444p' README.md | cat -n | sed 's/^/L+409 /' | sed 's#/home/[A-Za-z0-9_]*#/home/<user>#g'

# (a) 라이선스 전문
cd ~/tt-vggt-omega && f=third_party/APACHE-2.0.txt; wc -l -c "$f"; sha256sum "$f"; ls -la /usr/share/common-licenses/ 2>&1 | head; file "$f"; grep -c $'\r' "$f"; tail -c 200 "$f" | od -c | tail -5
cd ~ && ( find tt-metal -maxdepth 4 \( -name .git -prune \) -o -type f \( -iname 'LICENSE*' -o -iname 'COPYING*' \) -print 2>/dev/null | head -400 ) > "$W1/ttmetal_lic.txt"; wc -l "$W1/ttmetal_lic.txt"; head -40 "$W1/ttmetal_lic.txt"
cd ~ && python3 -I -c "import site,sys; print(sys.version.split()[0]); print([p.replace(__import__('os').path.expanduser('~'),'~') for p in site.getsitepackages()+[site.getusersitepackages()]])"; ls -d tt-metal/python_env tt-vggt-omega/.venv-gpu 2>&1 | sed 's#^#~/#'; ls /usr/lib/python3/dist-packages | wc -l
cd "$W1" && python3 -I - <<'EOF'
import re
p='apache_check.py'
s=open(p).read()
s=s.replace('groups.setdefault(h, []).append(show(p))','groups.setdefault(h, []).append(rp)')
s=s.replace('''        d = open(os.path.realpath(paths[0].replace("~", HOME, 1)) if paths[0].startswith("~") else paths[0], "rb").read()''','''        d = open(paths[0], "rb").read()''')
s=s.replace('''        for p in sorted(paths)[:6]:
            print("     ", p)''','''        for p in sorted(paths)[:6]:
            print("     ", show(p))''')
open(p,'w').write(s)
EOF
grep -n 'show(p)\|paths\[0\]\|append(rp)' apache_check.py
cd ~/tt-vggt-omega && SP=""; for d in ~/miniconda3/lib/python3.14/site-packages ~/.local/lib ~/tt-metal/python_env/lib ~/tt-vggt-omega/.venv-gpu/lib /usr/lib/python3/dist-packages; do [ -d "$d" ] && SP="$SP $d"; done; time python3 -I "$W1/apache_check.py" third_party/APACHE-2.0.txt /usr/share/common-licenses/Apache-2.0 ~/tt-metal $SP > "$W1/apache_check.out" 2>&1; echo "exit $?"; wc -l "$W1/apache_check.out"; grep -c -E '/home/' "$W1/apache_check.out"
cd "$W1" && python3 -I - <<'EOF'
(여기 있던 스크립트 본문 49줄은 PUB-2에서 뺌)
EOF
cd ~/tt-vggt-omega && SP=""; for d in ~/miniconda3/lib/python3.14/site-packages ~/.local/lib ~/tt-metal/python_env/lib ~/tt-vggt-omega/.venv-gpu/lib /usr/lib/python3/dist-packages; do [ -d "$d" ] && SP="$SP $d"; done; python3 -I "$W1/apache_check.py" --detail /usr/share/common-licenses/Apache-2.0 --detail ~/tt-metal/LICENSE third_party/APACHE-2.0.txt /usr/share/common-licenses/Apache-2.0 ~/tt-metal $SP > "$W1/apache_check.out" 2>&1; echo "exit $?"; grep -c '/home/' "$W1/apache_check.out"; sed -n '1,35p' "$W1/apache_check.out"; sed -n '/^== detail/,$p' "$W1/apache_check.out"; grep -n -A1 'sha256 cfc7749b96f63bd3' "$W1/apache_check.out" | head -3
cd ~/tt-vggt-omega && grep -n -E '^\s*(Apache License|Version 2.0|TERMS AND|END OF TERMS|APPENDIX|Copyright \[|[0-9]\. [A-Z])' third_party/APACHE-2.0.txt; sed -n '1p' third_party/APACHE-2.0.txt | od -c | head -2; echo; git --no-optional-locks log --all --follow --format='%h %ad %s' --date=iso -- third_party/APACHE-2.0.txt; echo; git --no-optional-locks log --all --format='%h' -- third_party/APACHE-2.0.txt | while read c; do echo "$c $(git rev-parse $c:third_party/APACHE-2.0.txt 2>/dev/null)"; done; git rev-parse HEAD:third_party/APACHE-2.0.txt; git hash-object /usr/share/common-licenses/Apache-2.0; git --no-optional-locks diff --stat HEAD -- third_party/ ; git --no-optional-locks status --short third_party/
cd ~/tt-vggt-omega && sed -n '90,130p' third_party/APACHE-2.0.txt; echo ----; git --no-optional-locks grep -n -i -E 'APACHE-2\.0\.txt|common-licenses' HEAD -- port/LOG.md README.md NOTICE port/CONTEX.md port/PUBLISH_CHECK.md | cut -c1-300
cd ~/tt-vggt-omega && git --no-optional-locks show HEAD:README.md | sed -n '95,125p'; echo ----; git --no-optional-locks show HEAD:port/LOG.md | sed -n '20,60p' | cut -c1-400

# (b) 전체 집합
cd ~/tt-vggt-omega && git --no-optional-locks for-each-ref --format='%(refname) %(objecttype)'; git --no-optional-locks rev-list --all | wc -l; git --no-optional-locks log --all --diff-filter=A --name-only --format= | sort -u | wc -l; git --no-optional-locks ls-files | wc -l; git --no-optional-locks log --all -M --diff-filter=R --name-status --format='%h' | grep -E '^R' | head -20; git --no-optional-locks log --all --diff-filter=D --name-only --format='%h %s' | head -60
cd ~/tt-vggt-omega && git --no-optional-locks log --all --diff-filter=A --name-only --format= | sort -u > "$W1/added.txt"; git --no-optional-locks ls-files | sort > "$W1/head.txt"; comm -3 "$W1/added.txt" "$W1/head.txt" | wc -l; git --no-optional-locks log --all --name-only --format= | sort -u | wc -l; git --no-optional-locks log --all -M -C --name-status --format= | cut -f1 | sort | uniq -c; awk -F/ '{print $1"/"$2}' "$W1/head.txt" | sort | uniq -c | sort -rn | head -30
cd ~/tt-vggt-omega && git --no-optional-locks grep -n -i -E 'tt-vggt|tt_vggt|changh95|51e97e7|ttvggt|ttnn_vggt_fused|fused_tables|test_fused|fake_ttnn|test_vggt|profile_tracy|torch_vggt|eval_vggt|make_demo' HEAD -- '*.py' '*.sh' '*.hook' '.gitignore' | grep -v '^HEAD:port/results/' | cut -c1-220 | awk -F: '{print $2}' | sort | uniq -c | sort -rn
cd ~/tt-vggt-omega && for f in models/demos/vggt_omega/tt/ttnn_vggt_omega.py models/demos/vggt_omega/tt/omega_tables.py models/demos/vggt_omega/metrics.py models/tests/fake_ttnn.py; do echo "=== $f"; git --no-optional-locks show HEAD:"$f" | head -30 | cat -n | cut -c1-200; done
cd ~/tt-vggt-omega && for f in models/tests/test_omega_graph_dryrun.py models/tests/test_omega_host.py models/tests/omega_mirror.py port/device/ttvggt_runner.py models/tests/test_ttvggt_runner_host.py; do echo "=== $f"; git --no-optional-locks show HEAD:"$f" | head -30 | cat -n | cut -c1-220; done

# (b) 측정. 첫 실행은 독스트링의 문법 오류로 결과 없이 끝남
cd ~/tt-vggt-omega && time python3 -I "$W1/derive_scan.py" "$W1/ttvggt" > "$W1/derive_scan.out" 2>&1; echo "exit $?"; wc -l "$W1/derive_scan.out"; grep -c '/home/' "$W1/derive_scan.out"; sed -n '1,8p' "$W1/derive_scan.out" | cut -c1-400
cd "$W1" && python3 -I - <<'EOF'
p='derive_scan.py'
s=open(p).read()
s=s.replace('`)`, `]),`, `"""`, `# ----`','`)`, `]),`, a triple quote, `# ----`',1)
open(p,'w').write(s)
EOF
cd ~/tt-vggt-omega && time python3 -I "$W1/derive_scan.py" "$W1/ttvggt" > "$W1/derive_scan.out" 2>&1; echo "exit $?"; wc -l "$W1/derive_scan.out"; grep -c '/home/' "$W1/derive_scan.out"; sed -n '1,8p' "$W1/derive_scan.out" | cut -c1-600
sed -n '/== 3 measured: control/,$p' "$W1/derive_scan.out" | cut -c1-260
cd ~/tt-vggt-omega && python3 -I "$W1/pair_detail.py" "$W1/ttvggt" 'models/tests/omega_mirror.py:*' 'port/stage1/harness.py:*' 2>&1 | awk '{ if ($0 ~ /shared 0 \//) next; print }' | cut -c1-250
cd ~/tt-vggt-omega && python3 -I "$W1/pair_detail.py" "$W1/ttvggt" --lines 'models/demos/vggt_omega/metrics.py:test_vggt.py' 'models/tests/test_omega_host.py:models/tests/test_fused_host.py' 'models/tests/test_omega_host.py:eval_vggt.py' 'models/tests/numeric_ttnn.py:models/tests/fake_ttnn.py' 'models/tests/torch_ttnn.py:models/tests/fake_ttnn.py' 'port/device/trace_driver.py:models/demos/vggt/tt/ttnn_vggt.py' 'port/device/e2e_driver.py:models/demos/vggt/tt/ttnn_vggt.py' 'port/results/P-0_numeric_sensitivity.out:make_demo.py' 2>&1 | cut -c1-200
cd ~/tt-vggt-omega && python3 -I "$W1/pair_detail.py" "$W1/ttvggt" --lines 'models/tests/test_ttvggt_runner_host.py:test_vggt.py' 'models/tests/test_ttvggt_runner_host.py:models/demos/vggt/tt/ttnn_vggt_fused.py' 'models/tests/test_ttvggt_runner_host.py:models/demos/vggt/tt/ttnn_vggt.py' 'models/tests/test_ttvggt_runner_host.py:eval_vggt.py' 'models/tests/test_ttvggt_runner_host.py:models/demos/vggt/reference/torch_vggt.py' 2>&1 | cut -c1-200

# (b) 근거 1: 파일 이름 정규식 고침(문턱·측정은 그대로) 뒤 세 번째 실행
cd "$W1" && python3 -I - <<'EOF'
p='derive_scan.py'
s=open(p).read()
old='''    names = sorted({os.path.splitext(os.path.basename(r))[0] for r in orig} - {"README", "TODO", "__init__"})
    ref_rx = re.compile(r"tt-vggt|tt_vggt|ttvggt|changh95|51e97e7|\\b(" + "|".join(map(re.escape, names)) + r")\\b",
                        re.I)'''
new='''    # tt-vggt file names: stems of its .py / .sh files, full names of its other files; generic names left out
    # (README, TODO, __init__, .gitignore; results.tsv is searched with its extension)
    names = sorted({os.path.splitext(os.path.basename(r))[0] if r.endswith((".py", ".sh")) else os.path.basename(r)
                    for r in orig} - {"README.md", "TODO.md", "__init__", ".gitignore"})
    ref_rx = re.compile(r"tt-vggt|tt_vggt|ttvggt|changh95|51e97e7|(?<![\\w.])(" + "|".join(map(re.escape, names))
                        + r")(?![\\w])", re.I)'''
assert old in s, "pattern"
s=s.replace(old,new)
open(p,'w').write(s)
EOF
cd ~/tt-vggt-omega && python3 -I "$W1/derive_scan.py" "$W1/ttvggt" > "$W1/derive_scan.out" 2>&1; echo "exit $?"; grep -c '/home/' "$W1/derive_scan.out"; sed -n '/== 1 declared/,/== 3 measured: control/p' "$W1/derive_scan.out" | grep -v '^port/results/' | cut -c1-330
sed -n '/== 1 declared/,/== 3 measured: control/p' "$W1/derive_scan.out" | awk '/^port\/results\//{show=($0 !~ /declaring lines: 0$/); if(show) print; next} /^      L/{ if(show) print substr($0,1,330); next} {show=0}' | head -80; echo; sed -n '/== 1 declared/,/== 3 measured: control/p' "$W1/derive_scan.out" | grep -c '^port/results/'
cd ~/tt-vggt-omega && git --no-optional-locks show HEAD:models/tests/test_ttvggt_runner_host.py | sed -n '40,130p' | cat -n | sed 's/^ *\([0-9]*\)/L+39 \1/' | cut -c1-200

# (b) 근거 2: 기록
cd ~/tt-vggt-omega && git --no-optional-locks log --all --format='@@ %h %ad %s%n%b' --date=short > "$W1/commit_msgs.txt"; grep -c '^@@' "$W1/commit_msgs.txt"; grep -n -i -E 'tt-vggt|tt_vggt|ttvggt|changh95|51e97e7|ttnn_vggt_fused|fused_tables|test_fused|fake_ttnn|test_vggt|profile_tracy|run_stage1|env\.sh|본뜹|본떠|가져|adapted|derived|based on|copied|notice' "$W1/commit_msgs.txt" | cut -c1-300
sed -n '105,135p' "$W1/commit_msgs.txt" | cut -c1-200; echo ...; sed -n '40,50p' "$W1/commit_msgs.txt" | cut -c1-200
cd ~/tt-vggt-omega && git --no-optional-locks grep -n -I -E 'ttnn_vggt_fused|fused_tables|test_fused_host|test_fused_graph_dryrun|fake_ttnn|test_vggt|profile_tracy|run_stage1|env\.sh|torch_vggt|ttnn_vggt\.py|eval_vggt|make_demo|tt-vggt|changh95|51e97e7' HEAD > "$W1/grep_refs.txt"; wc -l < "$W1/grep_refs.txt"; grep -E '본뜹|본떠|본뜬|본뜸|가져|adapted|derived|based on|copied|copy of|verbatim|그대로|따왔|옮겨|옮긴|파생|유래|베껴|복사|출처' "$W1/grep_refs.txt" > "$W1/grep_decl.txt"; wc -l < "$W1/grep_decl.txt"; cut -d: -f2 "$W1/grep_decl.txt" | sort | uniq -c | sort -rn
grep -E '^HEAD:(port/LOG.md|port/CONTEX.md|port/stage1/STAGE1_HANDOFF.md|README.md):' "$W1/grep_decl.txt" | cut -c1-420
grep -E '^HEAD:port/results/(P-0|P-0_verify|P-2|P-4|P-4_tools_verify_ttvggt|P-4_verify|P-4_tools_verify_omega|PUB-0|PUB-0_verify|P-5|P-2_tools_verify|P-5_tools_verify_profile)\.md:' "$W1/grep_decl.txt" | cut -c1-380
cd ~/tt-vggt-omega && git --no-optional-locks grep -n -I -E 'FAKE_EXPORT|FAKE_TEST_VGGT|가짜 내보내기|가짜 tt-vggt|fake tt-vggt|fake export' HEAD -- port models | cut -c1-330 | head -30; echo; git --no-optional-locks grep -n -I -E 'omega_mirror|torch_ttnn' HEAD -- port/LOG.md port/CONTEX.md | cut -c1-330 | head -20
cd ~/tt-vggt-omega && git --no-optional-locks show HEAD:port/results/P-0_verify.md | sed -n '127,131p'; echo; git --no-optional-locks show HEAD:port/results/P-0.md | sed -n '28,40p;448,456p' | cut -c1-600
cd ~/tt-vggt-omega && git --no-optional-locks show HEAD:port/LOG.md | sed -n '96,124p' | cut -c1-420
grep -E 'test_fused_graph_dryrun|test_fused_host|fake_ttnn\.py|omega_mirror|fused_tables' "$W1/grep_refs.txt" | grep -E '^HEAD:(port/LOG.md|port/CONTEX.md|port/results/P-0.md|port/results/P-0_verify.md):' | cut -c1-330 | head -30

# (b) 지시가 짚은 폴더의 파일별 최대 겹침
cd ~/tt-vggt-omega && args=""; for f in $(git --no-optional-locks ls-files 'port/device/*' 'port/stage1/*.py' 'port/stage1/*.sh' 'models/demos/vggt_omega/*.py' 'models/demos/vggt_omega/reference/*' 'models/demos/vggt_omega/tt/*' 'models/tests/*'); do args="$args $f:*"; done; python3 -I "$W1/pair_detail.py" "$W1/ttvggt" $args > "$W1/focus_all.out" 2>&1; echo "exit $?"; python3 -I - "$W1/focus_all.out" <<'EOF' > "$W1/focus_best.out"
import sys,re
best={}
for ln in open(sys.argv[1]):
    m=re.match(r'(\S+) <- (\S+) \| shared (\d+) / (\d+) non-trivial \(([\d.]+)\) \| longest run (\d+)',ln)
    if not m: continue
    f,o,s,n,sh,run=m.group(1),m.group(2),int(m.group(3)),int(m.group(4)),float(m.group(5)),int(m.group(6))
    if f not in best or (s,run)>(best[f][1],best[f][4]): best[f]=(o,s,n,sh,run)
for f in sorted(best):
    o,s,n,sh,run=best[f]
    print("%-52s %-42s %4d %5d %6.3f %3d"%(f,o if s else '-',s,n,sh,run))
EOF
cat "$W1/focus_best.out"
cd "$W1/ttvggt" && grep -n -E '^def |^class |^    def ' models/tests/test_fused_host.py | head -40; wc -l models/tests/*.py models/demos/vggt/tt/*.py test_vggt.py eval_vggt.py profile_tracy.sh make_demo.py models/demos/vggt/reference/torch_vggt.py
cd ~/tt-vggt-omega && for f in models/tests/numeric_ttnn.py models/tests/torch_ttnn.py; do echo "=== $f"; git --no-optional-locks show HEAD:"$f" | head -46 | cat -n | cut -c1-200; done

# (c) 머리
cd ~/tt-vggt-omega && python3 -I "$W1/head_check.py" models/demos/vggt_omega/tt/ttnn_vggt_omega.py=models/demos/vggt/tt/ttnn_vggt_fused.py models/demos/vggt_omega/tt/omega_tables.py=models/demos/vggt/tt/fused_tables.py models/demos/vggt_omega/metrics.py=test_vggt.py models/tests/fake_ttnn.py=models/tests/fake_ttnn.py models/tests/test_omega_graph_dryrun.py=models/tests/test_fused_graph_dryrun.py models/tests/test_omega_host.py=models/tests/test_fused_host.py models/tests/omega_mirror.py=models/tests/test_fused_host.py models/tests/test_ttvggt_runner_host.py models/tests/numeric_ttnn.py models/tests/torch_ttnn.py > "$W1/head_check.out" 2>&1; echo "exit $?"; cat "$W1/head_check.out"
sed -n '44,56p' "$W1/ttvggt/test_vggt.py" | cat -n | sed 's/^ *\([0-9]*\)/L+43 \1/'; cd ~/tt-vggt-omega && git --no-optional-locks show HEAD:models/demos/vggt_omega/metrics.py | sed -n '50,62p' | cat -n | sed 's/^ *\([0-9]*\)/L+49 \1/'; sed -n '620,712p' "$W1/ttvggt/models/demos/vggt/tt/ttnn_vggt_fused.py" | grep -n -E 'def '

# 4조: 원본의 표시, 원본의 파일 목록
cd "$W1/ttvggt" && for f in models/demos/vggt/tt/ttnn_vggt_fused.py models/demos/vggt/tt/fused_tables.py test_vggt.py models/tests/fake_ttnn.py models/tests/test_fused_graph_dryrun.py models/tests/test_fused_host.py; do echo "=== $f"; grep -n -i -E 'copyright|spdx|\(c\)|©|licen[cs]e|author|written by|contributors|all rights' "$f" | cut -c1-200; done; echo; echo "=== whole export"; grep -rn -i -E 'copyright|spdx|©|all rights reserved' . | cut -c1-200 | sed 's#/home/[A-Za-z0-9_]*#/home/<user>#g'
cd "$W1/ttvggt" && for f in models/demos/vggt/tt/ttnn_vggt_fused.py models/demos/vggt/tt/fused_tables.py test_vggt.py models/tests/fake_ttnn.py models/tests/test_fused_graph_dryrun.py models/tests/test_fused_host.py make_demo.py; do echo "=== $f"; head -14 "$f" | cat -n | cut -c1-180; done; grep -n -i -E 'tt-metal|tt_metal|facebookresearch|from vggt|adapted|derived|ported|based on|taken from|copied' models/demos/vggt/tt/ttnn_vggt_fused.py models/demos/vggt/tt/fused_tables.py test_vggt.py models/tests/fake_ttnn.py models/tests/test_fused_graph_dryrun.py models/tests/test_fused_host.py | cut -c1-200 | head -40

# 범위 밖 참고: probe 두 문서(읽기만)
cd ~/tt-vggt-omega && ls -la probe/REPORT.md probe/reuse_table.md 2>&1 | awk '{print $5, $NF}'; git --no-optional-locks status --short probe/REPORT.md probe/reuse_table.md .gitignore; git --no-optional-locks check-ignore -v probe/REPORT.md probe/reuse_table.md; python3 -I - "$W1" <<'EOF'
import sys, os, importlib.util
W1=sys.argv[1]
spec=importlib.util.spec_from_file_location("ds", os.path.join(W1,"derive_scan.py")); ds=importlib.util.module_from_spec(spec); spec.loader.exec_module(ds)
exp=os.path.join(W1,"ttvggt")
orig={}
for dp,dn,fn in os.walk(exp):
    for f in fn:
        p=os.path.join(dp,f); d=open(p,'rb').read()
        if ds.is_text(d): orig[os.path.relpath(p,exp)]=set(x.strip() for x in ds.lines_of(d))
for rp in ("probe/REPORT.md","probe/reuse_table.md"):
    d=open(rp,'rb').read()
    nt=[x.strip() for x in ds.lines_of(d) if ds.nontrivial(x)]
    best=sorted(((sum(1 for x in nt if x in s),o) for o,s in orig.items()), reverse=True)[:3]
    print(rp, "non-trivial", len(nt), "| top:", best)
EOF

# NOTICE 이력, VGGT-Omega 참고, 텍스트 수
cd ~/tt-vggt-omega && git --no-optional-locks log --all --format='%h %ad %s' --date=iso -- NOTICE; git --no-optional-locks diff 41ad3e4 8193cfb -- NOTICE | head -40; git --no-optional-locks status --short NOTICE README.md LICENSE third_party
cd ~/tt-vggt-omega && git --no-optional-locks grep -n -I -i -E '48b23c8|facebookresearch/vggt-omega|(copied|taken|ported|adapted|derived|verbatim)[^.]{0,40}upstream|upstream[^.]{0,40}(verbatim|copied|copy)' HEAD -- '*.py' '*.sh' | cut -c1-230 | head -30
cd ~/tt-vggt-omega && git --no-optional-locks show HEAD:models/demos/vggt_omega/tt/omega_constants.py | sed -n '1,8p'; git --no-optional-locks show HEAD:models/demos/vggt_omega/tt/omega_host.py | sed -n '1,14p'
cd ~/tt-vggt-omega && n=0; b=0; for f in $(git --no-optional-locks ls-files); do if git --no-optional-locks show "HEAD:$f" | head -c 65536 | grep -qaP '\x00'; then b=$((b+1)); echo "binary: $f"; else n=$((n+1)); fi; done; echo "text $n binary $b"

# (a) 바이트 같음·정규화 같음 목록과 1바이트 차이 확인
cd ~/tt-vggt-omega && python3 -I - "$W1" <<'EOF'
(여기 있던 스크립트 본문 23줄은 PUB-2에서 뺌)
EOF
cd ~ && head -c 1 .local/lib/python3.10/site-packages/safetensors-0.8.0.dist-info/licenses/LICENSE | od -c | head -1; cmp <(tail -c +2 tt-vggt-omega/third_party/APACHE-2.0.txt) .local/lib/python3.10/site-packages/safetensors-0.8.0.dist-info/licenses/LICENSE && echo "equal without first byte"; cmp <(head -c 11357 tt-vggt-omega/third_party/APACHE-2.0.txt) tt-metal/python_env/lib/python3.10/site-packages/tenacity-9.2.1.dist-info/licenses/LICENSE && echo "equal without last newline"

# 4(c), 4(d)
cd ~/tt-vggt-omega && git --no-optional-locks grep -n -I -E 'facebookresearch/vggt([^-]|$)|mast3r|Credits|Tenstorrent SDK|Meta AI' HEAD -- README.md NOTICE | cut -c1-250; git --no-optional-locks show HEAD:README.md | grep -n -E '^#' | head -30
git --no-optional-locks -C ~/tt-vggt ls-tree -r --name-only 51e97e7 | wc -l; git --no-optional-locks -C ~/tt-vggt ls-tree -r --name-only 51e97e7 | grep -i -c -E 'licen|notice|copying|authors'; git --no-optional-locks -C ~/tt-vggt ls-tree --name-only 51e97e7 | tr '\n' ' '; echo; for f in models/demos/vggt/tt/ttnn_vggt_fused.py models/demos/vggt/tt/fused_tables.py test_vggt.py models/tests/fake_ttnn.py models/tests/test_fused_graph_dryrun.py models/tests/test_fused_host.py; do echo "$f $(git --no-optional-locks -C ~/tt-vggt rev-parse 51e97e7:$f | cut -c1-12) $(git hash-object $W1/ttvggt/$f | cut -c1-12)"; done; date '+%Y-%m-%d %H:%M %Z'

# 수 세기와 약한 쌍의 줄
sed -n '/== 1 declared/,/== 3 measured: control/p' "$W1/derive_scan.out" | grep -c 'ref lines'; sed -n '/== 1 declared/,/== 3 measured: control/p' "$W1/derive_scan.out" | grep 'ref lines' | grep -vc 'declaring lines: 0$'; sed -n '/== 1 declared/,/== 3 measured: control/p' "$W1/derive_scan.out" | grep 'ref lines' | grep -E '\.(py|sh|hook) ' | wc -l; grep -c . "$W1/grep_refs.txt"
cd ~/tt-vggt-omega && python3 -I "$W1/pair_detail.py" "$W1/ttvggt" --lines 'models/tests/test_ttvggt_runner_host.py:models/demos/vggt/tt/ttnn_vggt_fused.py' 'models/tests/test_omega_graph_dryrun.py:models/tests/test_fused_graph_dryrun.py' 'models/tests/test_ttvggt_runner_host.py:models/demos/vggt/tt/ttnn_vggt.py' 'models/tests/test_ttvggt_runner_host.py:test_vggt.py' 'models/tests/numeric_ttnn.py:models/tests/fake_ttnn.py' 'models/tests/test_omega_host.py:models/tests/test_fused_host.py' 'models/tests/test_ttvggt_runner_host.py:eval_vggt.py' 'models/tests/torch_ttnn.py:models/tests/fake_ttnn.py' 'port/results/P-0_numeric_sensitivity.out:make_demo.py' 'port/results/P-0_numeric_sensitivity.out:models/demos/vggt/tt/ttnn_vggt.py' 'port/results/P-0_numeric_sensitivity.out:models/demos/vggt/tt/ttnn_vggt_fused.py' 'port/results/P-0_numeric_sensitivity.out:test_vggt.py' 'models/demos/vggt_omega/tt/ttnn_vggt_omega.py:models/demos/vggt/tt/ttnn_vggt.py' 'models/tests/test_omega_host.py:eval_vggt.py' 'models/tests/test_omega_host.py:make_demo.py' 'models/tests/test_omega_host.py:models/demos/vggt/tt/ttnn_vggt.py' 'models/tests/test_omega_host.py:models/demos/vggt/tt/ttnn_vggt_fused.py' 'models/tests/test_omega_host.py:test_vggt.py' 'port/device/trace_driver.py:models/demos/vggt/tt/ttnn_vggt.py' 'models/demos/vggt_omega/metrics.py:test_vggt.py' 'port/device/e2e_driver.py:models/demos/vggt/tt/ttnn_vggt.py' > "$W1/weak_pairs.out" 2>&1; echo "exit $?"; awk '/ <- /{if(name)print name" distinct "n; name=$1" <- "$3; n=0; next} /^    repo/{n++} END{print name" distinct "n}' "$W1/weak_pairs.out"; sed -n '/test_omega_graph_dryrun.py <- /,/ <- /p' "$W1/weak_pairs.out" | head -50 | cut -c1-160
cd ~/tt-vggt-omega && sed -n '90,122p' third_party/APACHE-2.0.txt | cat -A | grep -c '\^I'; git --no-optional-locks show HEAD:README.md | sed -n '69,74p;86,90p' | cut -c1-200; date '+%Y-%m-%d %H:%M %Z'

# 문서 조립과 검사
grep -c '```' "$W1"/apache_check.py "$W1"/derive_scan.py "$W1"/pair_detail.py "$W1"/head_check.py "$W1"/assemble.py; grep -n '/home/' "$W1"/*.py "$W1/commands_section.md" | cut -c1-200
cd "$W1" && python3 -I - <<'EOF'
p='assemble.py'
s=open(p).read()
s=s.replace('MARKER = "<!-- SCRIPTS -->\\n"\n','MARKER = "<!-- SCRIPTS -->\\n"\nFENCE = "`" * 3\n',1)
s=s.replace('        if "```" in body:','        if FENCE in body:',1)
s=s.replace('''        parts.append("#### `$W1/%s`\\n\\n```python\\n%s%s```\\n" % (name, body, "" if body.endswith("\\n") else "\\n"))''',
            '''        parts.append("#### `$W1/%s`\\n\\n%spython\\n%s%s%s\\n" % (name, FENCE, body, "" if body.endswith("\\n") else "\\n", FENCE))''',1)
open(p,'w').write(s)
EOF
grep -c '```' assemble.py; grep -n 'FENCE' assemble.py
cd "$W1" && python3 -I - <<'EOF'
p='commands_section.md'
s=open(p).read()
assert s.count('\n```sh\n')==1 and s.endswith('\n```\n')
s=s.replace('\n```sh\n','\n````sh\n',1)
s=s[:-4]+'````\n'
open(p,'w').write(s)
EOF
grep -n '^````' "$W1/commands_section.md"; grep -n '^```' "$W1/commands_section.md" | grep -v '^[0-9]*:````'
cd ~/tt-vggt-omega && python3 -I "$W1/assemble.py" port/results/PUB-1.md "$W1"
cd ~/tt-vggt-omega && grep -n '<!-- SCRIPTS -->' port/results/PUB-1.md | cut -c1-120; python3 port/device/redact_paths.py --check port/results/PUB-1.md; echo "exit $?"
cd "$W1/ttvggt" && for f in models/demos/vggt/tt/ttnn_vggt.py eval_vggt.py; do echo "=== $f"; grep -n -i -E 'copyright|spdx|\(c\)|©|licen[cs]e|author|written by|contributors|all rights' "$f" | cut -c1-200; done; date '+%Y-%m-%d %H:%M %Z'
# 조립 뒤에 이 문서의 글자 세 곳(머리의 시각, 요약의 "FLOOR" 표기, 이 목록의 끝)을 python3 -I 문자열 치환 한 번(표준 입력 스크립트)으로 고침
cd ~/tt-vggt-omega && python3 port/device/redact_paths.py --check port/results/PUB-1.md; echo "exit $?"
````

### 2차 스크립트

#### `$W1/new_hits.py`

6번에서 새 blob(NEW에서 닿고 OLD에서 닿지 않는 것)에 `pub0_scan.py`의 참고 수 패턴이 걸리는 수와 줄 번호만 낸 스크립트. 63줄, sha256 `7c8d23f50915aa66dabdee942234bdaeb6afb823f44e7dd86b9d66894e32ca23`(코드 블록 안의 글 전체, 줄 끝 포함). 전문은 PUB-2(2026-12-11, 사용자 지시)에서 이 문서에서 뺐습니다.

#### `$W1/fill_round2.py`

2차에서 이 문서의 1-3, 5, 6, 7절과 요약을 채우고 결정 목록과 2차 스크립트·명령을 덧붙인 스크립트(치환마다 정확히 한 번 맞아야 함). 82줄, sha256 `cbd181d47324834cdbb06cd41239813991a3435cd2b213f116d51882d5b6c1d3`(코드 블록 안의 글 전체, 줄 끝 포함). 전문은 PUB-2(2026-12-11, 사용자 지시)에서 이 문서에서 뺐습니다.

### 명령 (2차: 1-3, 5절과 4절 보충, 실행한 그대로)

6절의 명령은 6.4에 있습니다. `W=/tmp/claude-1000/s/582078103497/scratchpad/pub0`, `W1=$W/pub1`. Read 도구로 읽은 것: `port/results/PUB-1_verify.md` 전체. `5a634e3`의 `git show`는 커밋 머리(작성자 줄)까지 출력했고, 그 출력은 이 문서에 옮기지 않았습니다(1절의 차이는 `--format=`을 붙인 것과 같은 글입니다).

````sh
cd ~/tt-vggt-omega && wc -l port/results/PUB-1_verify.md; grep -n '^#' port/results/PUB-1_verify.md
cd ~/tt-vggt-omega && git --no-optional-locks show 5a634e3 -- .gitignore | cat; echo =====; cat -n .gitignore; echo =====; wc -lc probe/REPORT.md probe/reuse_table.md; git --no-optional-locks ls-files probe; find probe -type f | wc -l; git --no-optional-locks status --porcelain --ignored --untracked-files=all -- probe | awk '{print $1}' | sort | uniq -c; git ls-files -ci --exclude-standard | wc -l; ls -la .benchmarks 2>&1 | head -5; git check-ignore -v .benchmarks .benchmarks/x 2>&1
cd ~/tt-vggt-omega && for f in probe/REPORT.md probe/reuse_table.md; do echo "== $f"; for p in '/home/' '/Users/' '@' 'ghp_|github_pat_|hf_[A-Za-z0-9]{30}|sk-[A-Za-z0-9]{20}|AKIA[0-9A-Z]{16}' '~/explore_vggt_omega/' '~/tt-vggt/' '~/tt-metal/' '~/tt-vggt-omega/' '(^|[^/A-Za-z_.-])(probe/)?(ref|device)/[A-Za-z0-9_*.-]+' 'vggt_omega/(models|heads|layers)' 'models/demos/vggt/' 'facebookresearch/vggt-omega' '```'; do printf '  %-60s lines %s occurrences %s\n' "$p" "$(grep -c -E -- "$p" "$f")" "$(grep -o -E -- "$p" "$f" | wc -l)"; done; python3 -I -c "
import sys,unicodedata
t=open(sys.argv[1],encoding='utf-8').read()
h=sum(1 for c in t if '가'<=c<='힣'); l=sum(1 for c in t if c.isascii() and c.isalpha())
print('  Hangul syllables',h,'ASCII letters',l,'Hangul share of letters %.2f'%(h/(h+l)))
" "$f"; done
cd ~/tt-vggt-omega && grep -o -E '.{0,12}@.{0,12}' probe/REPORT.md probe/reuse_table.md; echo ====; git --no-optional-locks show --format= c2c18b2 -- README.md | cat; echo ====; git --no-optional-locks show HEAD:README.md | sed -n '83,97p' | cat -n | sed 's/^ *\([0-9]*\)/L+82 \1/'
cd ~/tt-vggt-omega && grep -v -E '^\s*(#|$)' .gitignore | tr '\n' ' '; echo; git ls-files port | awk -F/ '{print ($3=="") ? $2 : $2"/"}' | sort -u | tr '\n' ' '; echo; git ls-files port/profile | wc -l; git check-ignore -v port/profile/x probe/x probe/REPORT.md golden/x; echo "rc $?"; git ls-files probe | tr '\n' ' '; echo; git ls-files models/demos/vggt_omega | awk -F/ '{print ($5=="") ? $4 : $4"/"}' | sort -u | tr '\n' ' '; echo; git ls-tree --name-only HEAD | tr '\n' ' '; echo; git show HEAD:port/CONTEX.md | sed -n '37,48p' | cat -n | sed 's/^ *\([0-9]*\)/L+36 \1/'; git log --format='%h %ad %s' --date=format:'%F %T' -1 -- port/CONTEX.md
cd ~/tt-vggt-omega && git --no-optional-locks show --stat --format='%h %ad %s' --date=format:'%F %T' ebb5763 | cat; git --no-optional-locks diff c2c18b2 ebb5763 -- port/LOG.md | grep -c '^-[^-]'; git --no-optional-locks diff c2c18b2 ebb5763 -- port/LOG.md | grep '^@@'; grep -n -E '^## |^### ' port/LOG.md | tail -6; wc -l port/LOG.md
cd ~/tt-vggt-omega && sed -n '1625,1633p' port/LOG.md | cut -c1-900
cd ~/tt-vggt-omega && git --no-optional-locks log --format='%h %ad %s' --date=format:'%F %T' port-baseline..main | cat; git rev-list --count port-baseline..main; git rev-list --count origin/main..main; git --no-optional-locks show --format= --name-status 72173a6 | cat; head -3 ~/tt-metal/LICENSE | cat -A | cut -c1-60
cd ~/tt-vggt-omega && python3 -I "$W1/derive_scan.py" "$W1/ttvggt" > "$W1/derive_scan_ebb5763.out" 2>&1; echo "exit $?"; diff <(sed -n '/== 3 measured: control/,$p' "$W1/derive_scan.out") <(sed -n '/== 3 measured: control/,$p' "$W1/derive_scan_ebb5763.out"); sed -n '1,4p' "$W1/derive_scan_ebb5763.out" | cut -c1-200; grep -c '/home/' "$W1/derive_scan_ebb5763.out"
cd ~/tt-vggt-omega && grep -n -E '추론: 내용이 1247줄과 맞고|처음 적는 곳은 2026-12-11' port/LOG.md | cut -c1-80; grep -n '^- \*\*정정\|^### 09:41' port/LOG.md | cut -c1-60; git --no-optional-locks show --format= --stat 72173a6 | tail -1; date '+%H:%M'
cd ~/tt-vggt-omega && grep -n -E '^답\(사실\)|이 파일은 2026-12-08 `b8b73f9`|유래 기록은 없습니다|추적하지 않는 폴더\(`probe/`|^6\. \*\*원본 저장소 이름|^7\. \*\*약한 겹침' port/results/PUB-1.md | cut -c1-80; grep -c '유래 기록은 없습니다\.' port/results/PUB-1.md
cd ~/tt-vggt-omega && sed -n '90p;330p;361p;362p' port/results/PUB-1.md; sed -n '316p' port/results/PUB-1.md | grep -o '유래 기록은 없습니다\.$'; sed -n '232p' port/results/PUB-1.md | grep -o '이 파일은 2026-12-08.*$'
cd "$W1" && python3 -I - <<'EOF'
p='round2_sections.md'
s=open(p,encoding='utf-8').read()
# SEC2 diff contains an indented ``` line: use a four-backtick fence for that block
a=s.index('`git show --format= c2c18b2 -- README.md`(그대로):\n\n```diff\n')
b=s.index('```\n\n줄별 확인', a)
blk=s[a:b+4]
blk2=blk.replace('```diff\n','````diff\n',1)
blk2=blk2[:-4]+'````\n'
s=s[:a]+blk2+s[b+4:]
# 6.4 command block: four-backtick fence
s=s.replace('### 6.4 명령 (실행한 그대로)\n\n```sh\n','### 6.4 명령 (실행한 그대로)\n\n````sh\n',1)
s=s.replace("| cut -c1-160\n```\n\n(`W1=$W/pub1`.","| cut -c1-160\n````\n\n(`W1=$W/pub1`.",1)
s=s.replace('| 가장 큰 blob | `port/LOG.md` 234,113 B |','| 가장 큰 blob | `port/LOG.md` 243,445 B |',1)
open(p,'w',encoding='utf-8').write(s)
print(s.count('````'))
EOF
grep -n '^````\|^ ```\|^```' "$W1/round2_sections.md" | head -20
# 문서 채우기와 검사 (round2_sections.md, round2_extra.md, 이 목록은 Write 도구로 만든 글 조각)
cd ~/tt-vggt-omega && cp port/results/PUB-1.md "$W1/PUB-1_before_round2.md"; python3 -I "$W1/fill_round2.py" port/results/PUB-1.md "$W1" "$(date '+%H:%M')"; echo "exit $?"; python3 port/device/redact_paths.py --check port/results/PUB-1.md; echo "exit $?"; wc -l port/results/PUB-1.md; grep -n '^## \|^### ' port/results/PUB-1.md | grep -v '^[0-9]*:#### ' | head -60
# 첫 채우기는 글 조각을 "@@"로 나눠 diff의 "@@ … @@" 줄에서 잘렸음. 백업으로 되돌리고 나누는 규칙을 "줄 전체가 @@NAME@@"로 고친 뒤 다시 채움
cd ~/tt-vggt-omega && cp "$W1/PUB-1_before_round2.md" port/results/PUB-1.md   # 그 뒤 fill_round2.py의 blocks() 고침(python3 -I 문자열 치환, 부록의 스크립트 전문이 고친 판)
cd ~/tt-vggt-omega && python3 -I "$W1/fill_round2.py" port/results/PUB-1.md "$W1" "$(date '+%H:%M')"; echo "exit $?"
cd ~/tt-vggt-omega && python3 port/device/redact_paths.py --check port/results/PUB-1.md; echo "exit $?"; wc -l port/results/PUB-1.md
# "사용자가 결정할 것"을 문서 끝으로 옮김(지시: 마지막 절), 그 뒤 이 목록에 아래 줄들을 더함
cd ~/tt-vggt-omega && python3 -I - port/results/PUB-1.md <<'EOF'
import sys
p=sys.argv[1]
s=open(p,encoding='utf-8').read()
a=s.index('\n## 사용자가 결정할 것\n'); b=s.index('\n## 부록\n')
assert a<b and s.count('\n## 사용자가 결정할 것\n')==1 and s.count('\n## 부록\n')==1
dec=s[a:b]
s=s[:a]+s[b:]
if not s.endswith('\n'): s+='\n'
s=s+dec.rstrip('\n')[0:]+'\n'
s=s.replace(s[a:a+0],'',0)
open(p,'w',encoding='utf-8').write(s)
EOF
grep -n '^## ' port/results/PUB-1.md; tail -c 300 port/results/PUB-1.md; python3 port/device/redact_paths.py --check port/results/PUB-1.md; echo "exit $?"
cd ~/tt-vggt-omega && python3 port/device/redact_paths.py --check port/results/PUB-1.md; echo "exit $?"; wc -l port/results/PUB-1.md
````

### 3차 스크립트

#### `$W1/fill_round3.py`

3차에서 최종 HEAD `c23e647`, 스캔 D, LOG의 두 번째 정정, 4번 대조를 이 문서에 반영한 스크립트(치환 횟수가 하나라도 다르면 쓰지 않음). 117줄, sha256 `eef1f62667afcb488b8148a81a5123a7c8034e555e27fe691663b3caea155b14`(코드 블록 안의 글 전체, 줄 끝 포함). 전문은 PUB-2(2026-12-11, 사용자 지시)에서 이 문서에서 뺐습니다.

### 명령 (3차: 4번 대조, 3·5절 보충, 실행한 그대로)

스캔 D의 명령은 6.5에 있습니다. `W=/tmp/claude-1000/s/582078103497/scratchpad/pub0`, `W1=$W/pub1`. Read 도구는 쓰지 않았습니다. 글 조각 `round3_text.md`, `round3_commands.md`와 스크립트 `fill_round3.py`는 Write 도구로 만들었습니다(`round3_text.md`의 마지막 조각 `D16`은 아래 첫 `python3 -I` 명령으로 더함).

````sh
cd ~/tt-vggt-omega && W1=/tmp/claude-1000/s/582078103497/scratchpad/pub0/pub1; git show HEAD:models/tests/test_ttvggt_runner_host.py | sed -n '84,104p' | cat -n | sed 's/^ *\([0-9]*\)/R\1+83/'; sed -n '45,65p' "$W1/ttvggt/test_vggt.py" | cat -n | sed 's/^ *\([0-9]*\)/O\1+44/'; python3 -I - "$W1" <<'EOF'
(여기 있던 스크립트 본문 18줄은 PUB-2에서 뺌)
EOF
cd ~/tt-vggt-omega && grep -n '^## \|^### ' port/results/PUB-1_verify.md | tail -12; awk '/^## C차/{f=1} f' port/results/PUB-1_verify.md | cut -c1-400 | head -80
cd ~/tt-vggt-omega && W1=/tmp/claude-1000/s/582078103497/scratchpad/pub0/pub1; grep -n -E '^## |^### ' port/LOG.md | tail -4; wc -l port/LOG.md; sed -n '1634,1643p' port/LOG.md | cut -c1-700; git log -1 --format='%h %ad' --date=format:'%F %T' c23e647; python3 -I "$W1/derive_scan.py" "$W1/ttvggt" > "$W1/derive_scan_c23e647.out" 2>&1; echo "exit $?"; diff <(sed -n '/== 3 measured: control/,$p' "$W1/derive_scan.out") <(sed -n '/== 3 measured: control/,$p' "$W1/derive_scan_c23e647.out") && echo "measured sections identical"; sed -n '2,3p' "$W1/derive_scan_c23e647.out"
cd ~/tt-vggt-omega && f=port/results/PUB-1.md; grep -n -E '연속 7줄|6줄\(98-103|59-64|46-54, 59-64|5커밋|618|ebb5763|커밋 48개|42개 48곳|\(연속 7줄과 6줄\)|둘 다 5|5개\(|태그 뒤 오늘의 커밋|derive_scan_ebb5763|NOTE|공유 47줄' "$f" | grep -v -E '^(1[3-9][0-9][0-9]|[2-9][0-9][0-9][0-9]):' | cut -c1-170
cd ~/tt-vggt-omega && f=port/results/PUB-1.md; awk '/^## 사용자가 결정할 것/{f=1} f' "$f" | grep -n -E 'ebb5763|5커밋|618|48개|42개|연속 7줄|1339|ab24d43' | cut -c1-200; sed -n '1,4p' "$f" | cut -c1-200; sed -n '125p;326p;410p' "$f"
cd ~/tt-vggt-omega && f=port/results/PUB-1.md; awk '/^## 사용자가 결정할 것/{f=1} f' "$f" | sed -n '5p;6p;12,14p;20p'; sed -n '15,16p;440,442p;461p' "$f"
# 그 다음 명령은 python3 -I 표준 입력 스크립트로 round3_text.md 끝의 @@END@@ 앞에 @@D16@@ 조각을 넣었습니다(조각의 글 = 결정 목록 16번의 글, assert로 끝 표시를 확인). 이어서:
grep -c '^@@' "$W1/round3_text.md"
cd ~/tt-vggt-omega && cp port/results/PUB-1.md "$W1/PUB-1_before_round3.md"; python3 -I "$W1/fill_round3.py" port/results/PUB-1.md "$W1" "$(date '+%H:%M')"; echo "exit $?"
cd ~/tt-vggt-omega && python3 port/device/redact_paths.py --check port/results/PUB-1.md; echo "exit $?"; wc -l port/results/PUB-1.md
# 그 뒤 python3 -I 문자열 치환 두 번: 6절 제목에 "최종 스캔 D", 6.1의 "실제 저장소의 참조(스캔 C 때)"; 4.2.7의 metrics.py 행(run 8과 그대로 같은 9줄), 결정 6에 검증 C차의 로컬 참조 사실, 이 줄들
cd ~/tt-vggt-omega && python3 port/device/redact_paths.py --check port/results/PUB-1.md; echo "exit $?"; wc -l port/results/PUB-1.md
````

## 사용자가 결정할 것

고르지 않고 사실과 선택지만 적습니다. 1-7은 4번에서, 8-16은 1-3, 5, 6번에서 나온 것입니다.

1. **`models/tests/test_ttvggt_runner_host.py`.** 사실: NOTICE와 머리에 출처가 없습니다. 가짜 내보내기본 안에 tt-vggt `test_vggt.py`의 `pcc`·`multi_pcc` 본문과 들여쓰기까지 같은 줄(연속 8줄과 7줄)이 있고, `ttnn_vggt.py`·`ttnn_vggt_fused.py`의 제어 흐름 줄이 섞여 있습니다(측정 약함, 원본 넷). 2026-12-08 `b8b73f9`에서 들어왔고, `ab24d43`까지는 비공개 원격에 이미 올라가 있습니다. 선택지: (a) NOTICE에 줄을 더하고 머리에 출처·수정 줄을 넣음(새 커밋) / (b) 가짜 내보내기본을 tt-vggt 줄과 겹치지 않게 다시 씀(옛 판은 이력에 남음) / (c) 그대로 둠.
2. **`models/tests/omega_mirror.py`의 원본 경로.** 사실: NOTICE와 머리 1줄은 `test_fused_host.py`, 머리 10줄은 `ttnn_vggt_fused.py` 625-707줄을 적습니다. 측정은 두 원본 모두 2줄입니다. `port/results/P-0_verify.md` 129줄은 이 파일과 `test_omega_host.py`를 "과다 기재 쪽"으로 적었습니다. `port/LOG.md`의 "09:41 PUB-1" 항목 1621줄이 이 파일에 대해 두 쪽의 같은 보고처럼 적은 문장은 `c23e647`의 정정 항목(1635-1643줄)이 바로잡았습니다(끝난 일). 선택지: 그대로 둠 / NOTICE 줄과 머리에 `ttnn_vggt_fused.py`를 더함 / 항목을 뺌.
3. **측정 근거가 약한 NOTICE 항목(`test_omega_host.py`, `test_omega_graph_dryrun.py`, `metrics.py`).** 사실: 셋 다 머리 선언이 있고, `metrics.py`는 함수 본문 9줄이 그대로입니다. 나머지 둘의 겹침은 서로 다른 줄 3가지, 29가지입니다. 선택지: 그대로 둠(넓게 적음) / 항목을 줄임.
4. **머리의 수정 시점과 내용.** 사실: NOTICE 7개의 2줄은 "Modified (수정함) for VGGT-Omega in tt-vggt-omega."뿐이고 시점·내용이 없습니다. 들어온 커밋은 `8193cfb`(2026-12-06)입니다. 선택지: 그대로 둠 / 시점이나 바꾼 것의 요지를 더함(새 커밋).
5. **tt-vggt README의 Credits 세 항목.** 사실: tt-vggt `README.md` 417-423줄에 있고, 이 저장소의 `README.md`·`NOTICE`에는 없습니다. tt-vggt에는 `NOTICE` 파일이 없습니다. 선택지: 그대로 둠 / `NOTICE`나 README에 귀속 줄을 더함.
6. **tt-vggt 코드의 출처(원본 저장소 이름).** 사실: `NOTICE`(20, 24, 27줄)와 일곱 파일의 1줄은 `changh95/tt-vggt @51e97e7`을 적습니다. `port/LOG.md` 40줄(그대로. 계정 이름은 커밋 이름과 같아 `<커밋 이름과 같은 계정>`으로 바꿈): "- 3절과 다른 점: `~/tt-vggt`의 origin은 `<커밋 이름과 같은 계정>/tt-vggt`입니다(문서와 NOTICE는 `changh95/tt-vggt`로 적음. 커밋 `51e97e7`은 같음). `probe/device/ttv51/`에 tt-vggt 파일 사본(Apache-2.0, 출처 표시 없음)이 있어, `probe/`를 커밋하려면 NOTICE 줄이 필요합니다." `port/results/P-0.md` 350줄은 `~/tt-vggt`에 `upstream` 원격으로 `changh95/tt-vggt`도 있다고 적습니다. `51e97e7`이 `changh95/tt-vggt`에 있는지는 네트워크 없이 확인하지 못했습니다(4.6). 검증 C차(C4)는 `~/tt-vggt`의 로컬 참조에서 `51e97e7`이 `upstream/*` 원격 추적 브랜치 2개에 들고 `origin/*`에는 들지 않는다고 적습니다(로컬 참조만, 네트워크 없음). 선택지: 사용자가 GitHub에서 확인 / NOTICE에 실제로 받은 저장소도 적음 / 그대로 둠.
7. **약한 겹침만 있는 파일(`numeric_ttnn.py`, `torch_ttnn.py`).** 사실: 같은 줄은 ttnn 대역의 이름과 속성 줄(18가지, 11가지)이고, `numeric_ttnn.py`는 독립 코드라고 스스로 적습니다. 선택지: 그대로 둠 / 사용자가 표(4.2.3)의 줄을 직접 봄.
8. **`PUB-1.md`와 `PUB-1_verify.md`.** 사실: 둘 다 추적하지 않는 채로 남깁니다. 마지막 스캔(스캔 D)은 `main` = `c23e647…`에 대한 것이고 두 파일을 담지 않습니다. 커밋하면 HEAD가 바뀌므로 `port/PUBLISH_CHECK.md` 4절의 점검을 다시 해야 합니다(이 문서가 기록한 해시도 그 커밋의 것이 아니게 됨). 두 파일의 `redact_paths.py --check` 결과는 "검증" 절과 끝 확인에 있습니다. 선택지: 커밋하고 4절의 점검을 다시 함 / 커밋하지 않음 / 하나만 커밋.
9. **push.** 사실: push는 사용자가 합니다. `main`은 로컬 `origin/main`(`ab24d43`)보다 6커밋 앞이고 아무것도 push하지 않았습니다. `git push <원격> main`은 태그를 보내지 않고, 태그는 `git push <원격> port-baseline`으로 따로 보내야 합니다. 스캔 D는 `git rev-parse main`이 `c23e647ee4714cc13f7c160311e1e4aa3c63b51d`를 출력하는 동안에만 맞습니다. `port/PUBLISH_CHECK.md` 4절 1의 `main`만 받는 클론이면 객체 수는 622입니다(태그 객체 1개 적음). 선택지: `main`만 push / `main`과 태그를 push / push하지 않음.
10. **커밋 이메일.** 사실: 이번 작업에서 바꾸지 않았습니다. 커밋 49개와 태그가 한 신원을 씁니다(스캔 D). PUB-0 3.5.1처럼 이름과 주소가 파일 내용에도 있습니다: 이름은 blob 43개 49곳(PUB-0의 40/46에 `port/LOG.md`의 새 판 셋이 더해짐. HEAD에서는 `port/LOG.md` 40줄, `port/results/P-0.md`, `port/results/P-0_verify.md`), 주소는 blob 2개 2곳(`port/results/P-0_verify.md`). 사용자가 따로 정합니다(선택지는 PUB-0 결정 목록 1번).
11. **두 probe 파일의 글.** 사실: 저장소에 없는 파일을 가리키는 곳이 있습니다(1절 표: `~/explore_vggt_omega/` 1, `~/tt-vggt/` 3, `~/tt-metal/` 1, `~/tt-vggt-omega/` 2, 무시되는 `probe/` 나머지 26곳, 상류 소스 경로 4, tt-vggt 경로 1). 문장은 한국어입니다(한글 음절 비율 0.65, 0.40). 선택지: 그대로 둠 / 저장소에 없는 곳이라는 표시를 더함 / 영어 요약을 더함(어느 것이든 새 커밋).
12. **`probe/device/ttv51/`.** 사실: LOG 40줄과 `port/results/P-0.md` 347줄은 이 폴더에 tt-vggt 파일 사본 둘(`fused_tables.py`, `ttnn_vggt_fused.py`, 출처 표시 없음)이 있다고 적습니다. 추적하지 않고 지금 `probe/*`로 무시되어 공개되지 않습니다. 선택지: 그대로 둠 / 사용자가 로컬에서 지움 / 커밋하려면 NOTICE 줄과 머리가 필요함(LOG 40줄).
13. **README에서 바꾸지 않은 줄.** 사실: 구조 블록의 `models/` 줄은 `models/demos/vggt_omega/tt/`와 `models/tests/` 둘이고, `models/demos/vggt_omega/`의 `__init__.py`, `metrics.py`, `reference/`는 없습니다. `port/CONTEX.md` 37-48줄은 옛 블록을 담습니다(지시 문서). 선택지: 그대로 둠 / 새 커밋으로 줄을 더함(그 뒤 4절 점검).
14. **빈 폴더 `.benchmarks/`.** 사실: 저장소 최상위에 빈 폴더 `.benchmarks/`가 있습니다(폴더 수정 시각 2026-12-06 18:00). git은 빈 폴더를 보이지 않으므로 `git status`에 나오지 않고, 이 폴더에 걸리는 무시 규칙은 없습니다(`git check-ignore`가 아무것도 출력하지 않음). 저장소 객체에는 없습니다. 선택지: 그대로 둠 / `.gitignore`에 더함 / 사용자가 지움.
15. **4번의 곁가지 사실.** 사실: `metrics.py` 13줄과 `port/results/P-0.md` 132줄은 `pcc`를 tt-vggt `test_vggt.py`의 "46-53"줄로 적고, 내보내기본에서 그 함수는 46-54줄입니다. tt-vggt README의 Credits 절이 README·NOTICE에 없다는 것은 5번, 머리에 수정 시점이 없다는 것은 4번에 있습니다. 선택지: 그대로 둠 / 줄 범위를 고침(새 커밋).
16. **`PUB-0.md` 부록의 가짜 값.** 사실: 커밋된 `port/results/PUB-0.md`의 부록 "### `$W/pub0_control.sh` (대조, 가짜 값만)"(1316줄부터)은 대조 스크립트의 전문이고, 대조를 위해 심는 가짜 값을 글자 그대로 담습니다. HEAD에서 1343줄은 GitHub 개인 토큰과 형식·길이(접두 뒤 36자)가 같은 문자열, 1344줄은 개인 키 머리 줄(END 줄 없음), 1345줄은 GPU UUID, MAC, 다른 사용자의 홈 경로, 예약 도메인의 이메일 형태입니다(1339, 1341, 1349줄에도 가짜 홈 경로와 필드 값). 스캔 B와 C 사이에 0이 아니게 된 참고 수 칸이 모두 이 줄들이고(6.3), 스캔 D에서도 같습니다(6.5). 커밋 `72173a6`부터 이력에 있고, 태그 뒤의 여섯 커밋은 모두 push되지 않았습니다. `port/LOG.md` 1635-1643줄(`c23e647`)이 이 사실을 적었고, 고치지 않았습니다. 이력에서 지우는 것은 이력 고치기이고 이번 작업에서는 금지돼 있습니다(모든 커밋 id와 태그가 바뀜). 부록을 고치는 새 커밋은 옛 blob을 이력에 남깁니다. GitHub의 secret scanning이나 push protection이 이 줄에 반응하는지는 확인하지 않았습니다(네트워크 없음). 선택지: 그대로 둠 / push 때 GitHub가 막으면 그때 정함 / 새 커밋으로 부록의 가짜 값 표기를 바꿈(옛 판은 이력에 남음) / push 전에 이력 고치기(이번 작업 밖, 사용자가 따로 정함).
