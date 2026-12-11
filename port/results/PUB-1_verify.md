# PUB-1 검증 (공개 후속 작업)

**PUB-2(2026-12-11)에서 고친 것(검증 에이전트가 아니라 구현 에이전트가 고침, 사용자 지시)**: 글자 그대로 적혀 있던 가짜 값 한 곳(개인 키 머리줄)을 자리표시로 바꿨습니다. 스크립트 전문은 이 문서에 없었습니다. 이 문서가 적는 커밋 해시 `72173a6`, `5a634e3`, `c2c18b2`, `ebb5763`, `c23e647`은 PUB-2의 이력 고치기 전의 해시입니다(대응 표는 `port/results/PUB-2.md`). 그 밖의 글과 숫자는 바꾸지 않았습니다.

## A차: .gitignore, README 구조 블록, probe 두 파일, LOG 정정 초안

검증 2026-12-11 KST, 독립 검증자(에이전트, 문서를 쓰지 않음). 대상은 HEAD `72173a6` 위의 작업 트리 변경(`.gitignore`, `README.md`), 추적하지 않는 `probe/REPORT.md`, `probe/reuse_table.md`, 그리고 `port/LOG.md`에 덧붙일 정정 초안(`pub1/log_correction_draft.md`)입니다. 읽기 전용 git만 썼습니다(`git add -A --dry-run`만, 실제 `add` 없음). `port/results/PUB-1.md`는 읽지 않았습니다. 값(홈 경로, 이름, 이메일, id)은 적지 않았습니다. `V=/tmp/claude-1000/s/582078103497/scratchpad/pub0/verify`.

### 요약

막힘 0건, 고칠 것 2건(둘 다 A4의 문구), 참고 7건.

| 항목 | 결과 |
| --- | --- |
| A1 `.gitignore` | 덧붙임뿐(7줄 추가, 기존 줄 변경 0). 의미가 맞음. 추적 파일이 무시된 것 0. `git add -A --dry-run`은 네 줄만. `probe/*` + `!` 두 줄이 필요하다는 주장이 임시 저장소에서 확인됨 |
| A2 probe 두 파일 | 도구 `0 of 2`, exit 0. 내 스캔 모든 항 0. 코드 펜스 0개 |
| A3 README 블록 | 한 덩어리(`## Project structure`의 블록 안), 거짓인 줄 0, 빠진 최상위 항목 0 |
| A4 LOG 정정 초안 | 줄 번호·숫자·커밋 사실은 모두 맞음. 고칠 것 2: 정정 3의 "이 파일 어디에도 적혀 있지 않았습니다"(지금은 한 곳에 적힘), 정정 1의 추론 표시 |

### A1. `.gitignore`

```sh
git diff -- .gitignore; git status --short --untracked-files=all
git check-ignore -v <경로>     # .vscode/x, vggt-omega/a, probe/ref/t5_inputs/x.pt, probe/device/a.py, probe/REPORT.md, probe/reuse_table.md, probe/sub/REPORT.md, probe/other.md, golden/x, port/profile/x
git ls-files -ci --exclude-standard | wc -l
git add -A --dry-run
# 임시 저장소 $V/gi/{literal,star}: probe/REPORT.md, probe/reuse_table.md, probe/x.md, probe/sub/y.md
printf 'probe/\n!probe/REPORT.md\n!probe/reuse_table.md\n' > literal/.gitignore     # 사용자가 쓴 글자
printf 'probe/*\n!probe/REPORT.md\n!probe/reuse_table.md\n' > star/.gitignore       # 구현자의 글자
(cd literal && git add -A --dry-run); (cd star && git add -A --dry-run)
```

- 차이: 빈 줄, 주석 한 줄, 다섯 패턴(`.vscode/`, `vggt-omega/`, `probe/*`, `!probe/REPORT.md`, `!probe/reuse_table.md`)을 파일 끝에 덧붙인 것뿐입니다(`+` 줄 7, `-` 줄 0). 앞의 열두 패턴은 그대로입니다.
- `git status --short --untracked-files=all`: 정확히 ` M .gitignore`, ` M README.md`, `?? probe/REPORT.md`, `?? probe/reuse_table.md` 네 줄. `.vscode/`, `vggt-omega/`, `probe/`의 나머지 69개 파일은 더 이상 나오지 않습니다.
- `check-ignore -v`: `.vscode/x` → 18줄 `.vscode/`, `vggt-omega/a` → 19줄, `probe/ref/t5_inputs/x.pt`와 `probe/device/a.py`, `probe/sub/REPORT.md`, `probe/other.md` → 20줄 `probe/*`, `probe/REPORT.md` → 21줄 `!probe/REPORT.md`(무시 안 됨), `probe/reuse_table.md` → 22줄 `!`(무시 안 됨), `golden/x` → 4줄, `port/profile/x` → 15줄. 이름이 같아도 하위 폴더의 `probe/sub/REPORT.md`는 무시됩니다(예외는 정확히 두 경로).
- `git ls-files -ci --exclude-standard`: 0줄(추적하는 파일이 무시 대상이 되지 않음).
- `git add -A --dry-run`: `.gitignore`, `README.md`, `probe/REPORT.md`, `probe/reuse_table.md` 네 줄뿐.
- 구현자의 주장("git은 제외된 폴더 안의 파일을 다시 넣을 수 없어 `probe/*`를 썼다")은 임시 저장소에서 맞았습니다(git 2.34.1). `probe/` 글자 그대로 + `!` 두 줄: `git add -A --dry-run`이 두 파일을 하나도 올리지 않음(예외 무효). `probe/*` + `!` 두 줄: `probe/REPORT.md`, `probe/reuse_table.md` 둘만 올림. 사용자의 글자(`probe/`)와 뜻은 같고 예외가 동작하게 하는 쓰기입니다(사실).

### A2. probe 두 파일

```sh
python3 port/device/redact_paths.py --check probe/REPORT.md probe/reuse_table.md; echo "exit $?"
wc -lc probe/REPORT.md probe/reuse_table.md
python3 -I $V/a2.py     # 내 메모리 스캔, 수만 출력
```

- 도구: `note: board ids: 17 search term(s) checked; 3 … not checked`, `0 of 2 file(s) name the home path, login, host or a board id`, `exit 0`.
- 내 스캔(실행 시점의 `$HOME`, 로그인, 호스트 이름과 첫 마디, 메인보드 모델, 커밋 이름과 이메일, id 값과 변형 18개를 대소문자 무시 부분 문자열로): 두 파일 모두 모든 항 0. 패턴: PCI 주소 0, `bus_id` 0, 토큰 형태 0, 개인 키 0, 이메일 형태 0, `/home/<x>/`·`/Users/<x>/` 0, GPU UUID 0, MAC 0. (둘 다 0이므로 "검색어 길이 3 미만은 건너뜀" 규칙의 영향은 없습니다.)
- 크기: `probe/REPORT.md` 318줄 42,819 B, `probe/reuse_table.md` 289줄 55,302 B, 합 607줄 98,121 B.
- 코드 펜스(```) 0개, 들여쓴 코드 줄 0, 인용(`>`) 줄 0. 표 줄은 REPORT 183, reuse_table 154. 긴 코드 인용은 없습니다(찾은 것은 표와 문장). URL(`http`, `git@`) 0.
- 저장소에 없는 파일을 가리키는 것(경로 모양의 낱말만, 값 없음):
  - `REPORT.md`: `probe/ref/`와 그 안의 `ref/t1_load.log`, `ref/t2_*.log`, `ref/t4_bench.json`, `ref/t4_results.md`, `t5_inputs/`, `device/logs/`, `device/t5_results.md`, `probe/device/inter2_params.pt`(모두 무시되는 `probe/`의 나머지), `eval/model.py`와 `facebookresearch/vggt-omega`(상류), `~/explore_vggt_omega/CONTEXT.md`, `~/tt-vggt/DEVICE_VALIDATION.md`(저장소 밖), `~/tt-vggt-omega/probe/`, `~/tt-vggt-omega/weights/`(무시되는 폴더).
  - `reuse_table.md`: `device/t5_results.md`, `ref/t2_shapes.log`(무시되는 `probe/`), `vggt_omega/models/...`와 `heads/`, `layers/`(상류 소스 경로), `models/demos/vggt/tt/`(tt-vggt 경로), `~/tt-vggt/env.sh`, `~/tt-vggt/vggt_ref/vggt/models/aggregator.py`, `~/tt-metal/ttnn/cpp/ttnn/operations/`(저장소 밖).
  - 저장소 안에서 이 두 파일을 가리키는 문서는 `port/CONTEX.md`, `port/LOG.md`, `port/results/P-0_verify.md`입니다(PUB-0에서 센 것).
- 체크포인트 파일 이름 `vggt_omega_1b_416_reproduce.pt`는 `REPORT.md`에 두 번 있습니다(README에도 이미 있는 이름). 가중치 자체는 없습니다.
- `REPORT.md`는 "작성 2026-12-06", 상류 `facebookresearch/vggt-omega` @ `48b23c8`을 대상으로 한 타진 보고서이고, 상류 코드의 긴 원문 인용은 없습니다.

### A3. README 구조 블록

```sh
git diff -- README.md
git ls-tree --name-only HEAD; git ls-files port | awk -F/ '{print ($3=="") ? $2 : $2"/"}' | sort -u
git ls-files models | awk -F/ '{print $1"/"$2"/"$3"/"$4}' | sort -u
git check-ignore -v golden/x port/profile/x; grep -v -E '^\s*(#|$)' .gitignore
```

- 변경은 `## Project structure`의 코드 블록 안 한 덩어리(`@@ -88,10 +88,11 @@`)뿐입니다. `.gitignore` 줄과 `port/` 줄을 고치고 `probe/` 줄 하나를 더했습니다.
- 줄별: 최상위 추적 항목은 `.gitignore`, `LICENSE`, `NOTICE`, `README.md`, `models`, `port`, `third_party`이고 블록에 모두 있습니다. `probe/`는 두 파일을 커밋한 뒤에 맞고, `golden/`은 무시 대상이며 "never committed"가 참입니다(`.gitignore` 4줄, 작업 트리에는 없을 수 있음).
- `port/` 줄: `git ls-files port` 직속 항목은 `CONTEX.md`, `device/`, `LOG.md`, `PUBLISH_CHECK.md`, `results/`, `stage1/`이고 줄의 목록과 같습니다. `port/profile/`이 무시 대상이고 추적 0개라는 괄호도 참입니다.
- `.gitignore` 주석 줄이 말하는 것: `weights/ golden/ .venv-gpu/`, "Python caches"(= `__pycache__/`, `*.pyc`, `.pytest_cache/`), `generated/ port/profile/ port/BOARD.lock`, `probe/*` 예외 둘, `vggt-omega/ .vscode/`. 파일의 패턴 열 개 묶음(`probe/ref/*.pt`, `probe/device/*.pt`, `probe/ref/t5_inputs/`)은 `probe/*`가 포함하고 줄에 없는 이름은 없습니다. 거짓인 줄 0, 빠진 최상위 항목 0.
- 사실(참고): `models/` 줄은 기존 두 줄(`models/demos/vggt_omega/tt/`, `models/tests/`)뿐이고, 추적하는 `models/demos/vggt_omega/`에는 `__init__.py`, `metrics.py`, `reference/`도 있습니다. 이번 변경 밖의 줄입니다.

### A4. LOG 정정 초안

```sh
cat $S/pub1/log_correction_draft.md            # S=/tmp/claude-1000/s/582078103497/scratchpad/pub0
sed -n <줄>p port/LOG.md                         # 1228, 1231, 1247, 1278, 1280, 1283, 1286
git show 99a6da3 --stat --format='%h %ad %s' --date=format:'%F %T'; git show 99a6da3 --numstat --format=
git diff 99a6da3^ 99a6da3 | grep '^+###'; git log --format='%h %ad' --date=format:%T -1 ad31bf6
git rev-list --objects --no-object-names 99a6da3 --not 62ec7a6 | git cat-file --batch-check='%(objecttype)' | sort | uniq -c
git rev-list --objects --no-object-names 62ec7a6 | wc -l; git rev-list --objects --no-object-names 99a6da3 | wc -l
grep -n 99a6da3 port/LOG.md; grep -n '^## \|^### ' port/LOG.md | tail -4
sed -n 2,9p port/results/board_ids/ids_20261208_162328.log
```

확인된 사실: 
- `99a6da3`: 2026-12-08 15:01:18, 메시지 "docs: log P-4 provisional pass, history scan, backup removal and pre-commit hook", 파일 `port/LOG.md` 하나, 43줄 추가 0줄 삭제, 추가된 제목은 "14:50", "15:00", "15:01" 셋입니다. 다음 커밋은 `ad31bf6`(17:15:33)이고 그 사이 커밋은 없습니다(`62ec7a6..99a6da3`도 이 커밋 하나).
- 도달 객체: `62ec7a6` 457개, `99a6da3` 461개, 더해진 네 객체는 commit 1, tree 2, blob 1입니다.
- 줄 번호: 1228(옛 목록의 필드 일곱, 각 1종)·1231(`ASIC_ID` 4자, `BOARD_ID_HIGH`의 5자 `0x`·4자·3자리 십진 표기)·1247("지운 뒤의 재검색은 계획대로 되지 않았습니다")·1278(새 목록 필드)·1280(461개 0건)·1283("15:07 항목"과 "7, 16, 5, 10, 10, 10")·1286("지금까지 커밋은 하지 않았습니다")이 초안의 인용과 맞습니다. 정정 2의 여섯 길이(7, 16, 5, 10, 10, 10)와 필드 배정은 실행 로그 2~9줄(`Hostname` 7, `board_id` 16, `BOARD_ID` 0, `BOARD_ID_HIGH` 5, `BOARD_ID_LOW` 10, `ASIC_ID` 0, `ASIC_ID_HIGH` 10, `ASIC_ID_LOW` 10)과 같습니다. LOG의 제목에 "15:07"은 없습니다(15:00, 15:01, 15:28, 16:24, 17:16).
- 붙일 자리: LOG의 마지막 날짜 제목은 `## 2026-12-11`(1526줄)이고 마지막 항목은 `### 09:05 PUB-0`(1528줄)이어서, 초안은 그 뒤에 붙는 것이 맞습니다.

정정별 판정:
- 정정 1: 사실(제목이 없음, 그 문장이 가리킨 빈 곳이 1247줄에 있음)은 맞습니다. "'15:07 항목'은 '15:01 항목'으로 읽습니다"는 추론입니다(15:07이 오기인지, 쓰려다 만 항목인지는 기록에 없음). 아래 고칠 것 1.
- 정정 2: 맞고 기록을 넘지 않습니다. 개수(`ASIC_ID` 옛 1, 새 0)와 길이(기록된 옛 길이는 `BOARD_ID_HIGH`와 `ASIC_ID`뿐)의 서술이 1228, 1231, 1278줄과 실행 로그에서 따라 나옵니다. "옛 값과 새 값을 견주지 못했다는 같은 줄의 말은 그대로입니다"도 1283줄의 글입니다.
- 정정 3: 사실(커밋, 시각, 43줄, 세 제목, 다음 커밋, 461 = 457 + 4)은 맞습니다. 두 곳이 기록보다 앞섭니다: ("이 파일 어디에도 적혀 있지 않았습니다"는 지금은 `grep -n 99a6da3 port/LOG.md`가 1571줄(PUB-0 항목)에서 한 줄을 찾으므로 시제와 범위를 바로잡아야 합니다), "맞는 문장은 '`99a6da3` 뒤로는 커밋하지 않았습니다'"는 1286줄을 쓴 사람의 뜻이 아니라 기록에서의 추정입니다. 아래 고칠 것 2.

### 발견

| 심각도 | 곳 | 내용 |
| --- | --- | --- |
| 막힘 | 없음 | |
| 고칠 것 1 | 초안 정정 1의 마지막 문장 | 추론이 사실처럼 쓰였습니다. 바꿀 글: "그 문장이 가리킨 빈 곳(지운 뒤 id 값과 그 다른 표기를 다시 찾지 못함)은 \"15:01 가리기 전 이력의 백업 삭제\" 항목의 1247줄에 적혀 있습니다. \"15:07 항목\"이 이 항목을 가리킨 것으로 보입니다(추론: 내용이 1247줄과 맞고, 15:07 제목은 없음)." |
| 고칠 것 2 | 초안 정정 3의 둘째·셋째 문장 | "이 커밋은 이 파일 어디에도 적혀 있지 않았습니다"는 이 정정이 붙는 시점에는 맞지 않고(1571줄), "맞는 문장은 …"은 추정입니다. 바꿀 글: "2026-12-08의 항목들에는 이 커밋의 이름이 적혀 있지 않았습니다(이 파일에서 처음 적는 곳은 2026-12-11 \"09:05\" 항목의 1571줄입니다). `99a6da3` 다음 커밋은 17:15:33의 `ad31bf6`이므로, 16:24 항목이 쓰여진 때에는 `99a6da3` 뒤로 커밋이 없었습니다. 1286줄은 이 커밋을 빼고 \"지금까지 커밋은 하지 않았습니다\"라고 적었습니다(이 커밋을 빼려던 뜻인지는 기록에 없음)." 나머지 문장(461개 = 457개 + 객체 4개: 커밋 1, 트리 2, blob 1)은 그대로 둡니다. |
| 참고 | A1 | `.gitignore`의 예외는 정확히 두 경로입니다. `probe/` 하위의 같은 이름 파일(`probe/sub/REPORT.md`)은 무시됩니다. 사용자 글자(`probe/`)와 구현자 글자(`probe/*`)의 차이는 임시 저장소에서 재현되었습니다. |
| 참고 | A2 | 두 파일은 저장소 밖(`~/explore_vggt_omega/`, `~/tt-vggt/`, `~/tt-metal/`)과 무시되는 `probe/` 나머지(로그, 결과 표, `.pt`)를 가리킵니다. 가중치 파일 이름이 `REPORT.md`에 두 번 있으나 가중치 자체는 없습니다. 긴 코드 인용은 없습니다. |
| 참고 | A3 | `models/` 줄은 추적하는 `models/demos/vggt_omega/`의 `metrics.py`, `__init__.py`, `reference/`를 말하지 않습니다(이번 변경 밖). |
| 참고 | A3 | README 블록의 `probe/` 줄은 두 파일을 커밋한 뒤에만 참입니다(지금은 두 파일이 추적되지 않음). |
| 참고 | A4 | 초안의 앞머리 "줄 번호는 이 파일의 줄 번호입니다"는 정정이 붙은 뒤에도 같은 줄 번호를 가리킵니다(기존 줄은 바뀌지 않으므로). 붙일 때 시각만 `HH:MM`을 채우면 됩니다. |
| 참고 | A4 | 초안이 "PUB-1 3번"을 근거로 적는데 `port/results/PUB-1.md`는 이 검증에서 읽지 않았습니다. |
| 참고 | 전반 | 이 검증은 작업 트리의 상태를 본 것이어서 커밋 뒤에 `git add -A --dry-run`의 네 줄이 곧 커밋될 내용이 됩니다. 커밋 전 훅이 스테이징된 내용을 다시 봅니다. |

### 경로 검사

```
python3 port/device/redact_paths.py --check port/results/PUB-1_verify.md; echo "exit $?"
```

## B차: Apache-2.0 조건 점검 (사실만, 법적 판단 없음)

검증 2026-12-11 KST, 같은 독립 검증자. `PUB-1.md`와 `pub1/` 폴더는 읽지 않았습니다. 원본은 `git --no-optional-locks -C ~/tt-vggt archive 51e97e7 | tar -x -C $V/ttvggt`로 내보낸 사본(파일 25개)만 읽었습니다(`~/tt-vggt`, `~/tt-metal`은 읽기만, 네트워크 없음). `V=/tmp/claude-1000/s/582078103497/scratchpad/pub0/verify`. 내 스크립트: `$V/b2.py`(겹침 측정, 척도와 문턱은 파일 머리의 주석에 보기 전에 적음), `$V/b2c.py`(NOTICE 일곱 쌍), `$V/b3.py`(머리 30줄).

### 요약

막힘 0건, 고칠 것 0건(고칠 것은 이 작업에서 고치지 않고 목록만 적음), 참고는 아래 목록.

| 항목 | 결과 |
| --- | --- |
| B1 | `third_party/APACHE-2.0.txt`는 `/usr/share/common-licenses/Apache-2.0`과 바이트 같음(202줄 11,358 B). 9개 조항, 끝 문구, 부록이 모두 있음 |
| B2 | 일곱 쌍은 내 척도에서 모두 원본 1위. 선언이 없는데 겹침이 floor 위인 파일 4개, `NOTICE`에 있지 않은 선언된 파생 파일 0개, 원본 경로가 없는 `NOTICE` 항목 0개 |
| B3 | 일곱 파생 파일은 머리 1~2줄에 다섯 요소(저장소, 커밋, 원본 경로, 라이선스 이름, 수정함)가 모두 있음. 빠진 것이 있는 파일은 선언 목록 밖에서만 찾음 |
| B4 | (a) 있음, (b) = B3, (c) 원본 여섯에 저작권·SPDX·작성자 줄 0, (d) 내보낸 사본에 `NOTICE`·`LICENSE` 파일 없음, README의 License 절은 442~444줄 |

### B1. 라이선스 본문

```sh
wc -lc third_party/APACHE-2.0.txt; sha256sum third_party/APACHE-2.0.txt | cut -c1-16
cmp /usr/share/common-licenses/Apache-2.0 third_party/APACHE-2.0.txt && echo BYTE-EQUAL
diff <(tr -s ' \t\n' ' ' </usr/share/common-licenses/Apache-2.0) <(tr -s ' \t\n' ' ' <third_party/APACHE-2.0.txt)
grep -n "^   [1-9]\. \|END OF TERMS\|APPENDIX" third_party/APACHE-2.0.txt
git log --format='%h %ad %s' --date=format:'%F %T' --follow -- third_party/APACHE-2.0.txt
```

- 202줄, 11,358 B, sha256 앞 16자 `cfc7749b96f63bd3`. `/usr/share/common-licenses/Apache-2.0`의 sha256 앞 16자와 줄 수, 크기가 같고 `cmp`가 바이트 같음, 공백 정규화 뒤에도 같음(차이 줄 0).
- 구조: 1행 "Apache License", 2행 "Version 2.0, January 2004", 조항 1(8줄)~9(166줄), 177줄 "END OF TERMS AND CONDITIONS", 179줄 "APPENDIX: How to apply the Apache License to your work". 모두 있음.
- 추가한 커밋: `41ad3e4`(2026-12-06 17:31:10, `chore: scaffold repository and license files`) 하나뿐이고 그 뒤로 바뀌지 않았습니다(`git log --follow` 1줄).
- `~/tt-metal/LICENSE`는 첫 줄부터 다릅니다(공백 정규화 뒤에도 다름: 다른 머리글이 붙은 판). 파이썬 `site-packages`에는 공백 정규화 뒤 같은 Apache 사본이 없었습니다. 그래서 본문 대조 기준은 Debian의 `common-licenses` 사본 하나입니다.

### B2. 파생 파일 목록을 `NOTICE` 없이 다시 만들기

척도(보기 전에 정함): 줄을 앞뒤 공백을 떼고 연속 공백을 하나로 줄인 뒤 12자 미만이면 버립니다. `c_line(F, O)` = F의 서로 다른 정규화 줄 가운데 원본 O에도 있는 줄의 비율. `c_blk` = F의 연속 세 줄 묶음 가운데 O에도 있는 비율. 강함: `c_line` ≥ 0.30이고 공유 줄 ≥ 15. 약함: 0.10~0.30. 표시 floor: 0.05이고 공유 ≥ 5줄. 전체 집합(universe): 모든 참조의 모든 커밋에 있는 경로의 모든 판 + HEAD 추적 파일 = 282개 경로(HEAD 추적 282와 같고, 이력에만 있는 경로 0개). 원본은 내보낸 사본의 텍스트 파일 25개 가운데 200자 이상인 것.

```sh
python3 -I $V/b2.py     # 모든 파일 × 모든 판 × 모든 원본, 파일마다 최고 일치
python3 -I $V/b2c.py    # NOTICE의 일곱 쌍(양성 대조)
```

양성 대조(HEAD 판 텍스트 기준, 이름이 붙은 원본의 값과 순위):

| 파생 파일 | 이름이 붙은 원본 | `c_line` | `c_blk` | 공유 줄 | 순위 | 척도에서의 등급 |
| --- | --- | --- | --- | --- | --- | --- |
| `models/tests/fake_ttnn.py` | `models/tests/fake_ttnn.py` | 0.918 | 0.886 | 405 | 1 | 강함 |
| `models/demos/vggt_omega/tt/ttnn_vggt_omega.py` | `models/demos/vggt/tt/ttnn_vggt_fused.py` | 0.493 | 0.336 | 551 | 1 | 강함 |
| `models/demos/vggt_omega/tt/omega_tables.py` | `models/demos/vggt/tt/fused_tables.py` | 0.438 | 0.384 | 186 | 1 | 강함 |
| `models/demos/vggt_omega/metrics.py` | `test_vggt.py` | 0.145(이력 최고판 0.296) | 0.109 | 8 | 1 | 약함(공유 8줄) |
| `models/tests/test_omega_graph_dryrun.py` | `models/tests/test_fused_graph_dryrun.py` | 0.136(이력 최고판 0.144) | 0.014 | 33 | 1 | 약함 |
| `models/tests/test_omega_host.py` | `models/tests/test_fused_host.py` | 0.011 | 0.000 | 5 | 1 | floor 아래 |
| `models/tests/omega_mirror.py` | `models/tests/test_fused_host.py` | 0.025 | 0.000 | 4 | 1 | floor 아래 |

일곱 쌍 모두 이름이 붙은 원본이 25개 가운데 1위입니다. 척도의 강함 등급에는 셋만 들고, 둘은 약함, 둘은 floor 아래입니다. 즉 마지막 둘은 줄 겹침으로는 파생을 확인할 수 없고 머리글의 선언으로만 확인됩니다(`omega_mirror.py`는 같은 원본 `test_fused_host.py`와 `ttnn_vggt_fused.py`가 공유 4줄로 공동 1위).

floor(0.05, 공유 ≥ 5줄) 위의 순위(전체 아홉 줄. 이력의 모든 판 가운데 최고, 최고 일치 원본):

| `c_line` | 공유 줄 | 파일 | 최고 일치 원본 | 선언 |
| --- | --- | --- | --- | --- |
| 0.918 | 405/441 | `models/tests/fake_ttnn.py` | 같은 이름 | 있음(NOTICE) |
| 0.576 | 573/995 | `models/demos/vggt_omega/tt/ttnn_vggt_omega.py` | `ttnn_vggt_fused.py` | 있음 |
| 0.438 | 186/425 | `models/demos/vggt_omega/tt/omega_tables.py` | `fused_tables.py` | 있음 |
| 0.296 | 8/27 | `models/demos/vggt_omega/metrics.py` | `test_vggt.py` | 있음 |
| 0.144 | 33/229 | `models/tests/test_omega_graph_dryrun.py` | `test_fused_graph_dryrun.py` | 있음 |
| 0.101 | 14/139 | `models/tests/torch_ttnn.py` | `models/tests/fake_ttnn.py` | 없음 |
| 0.054 | 22/406 | `models/tests/numeric_ttnn.py` | `models/tests/fake_ttnn.py` | "독립 코드"(아래) |
| 0.051 | 5/98 | `models/demos/vggt_omega/tt/omega_host.py` | `make_demo.py` | 없음 |
| 0.050 | 47/934 | `models/tests/test_ttvggt_runner_host.py` | `ttnn_vggt_fused.py` | 없음 |

그 아래(floor 미만, 0.04 이하)에는 `port/stage1/harness.py`, `port/device/{ttvggt_runner,trace_driver,e2e_driver,profile_driver,profile_summary,profile_report,golden_driver}.py`, 나머지 테스트가 있고 모두 `c_line` 0.036 이하, 공유 줄은 대부분 `import`, `if __name__ == "__main__":`, `sys.exit(main())`, `t0 = time.perf_counter()` 같은 일반 줄입니다(`port/device/e2e_driver.py`와 `ttvggt_runner.py`의 test_vggt.py 공유 7줄과 8줄을 직접 봄).

세 종류의 증거(따로):

1. 파일 자신의 선언(출처를 밝히는 문장): 일곱 파일만(머리 1~2줄, B3). `models/demos/vggt_omega/metrics.py` 13줄은 "`pcc`는 tt-vggt `test_vggt.py` 46~53줄의 `pcc()`의 그대로 복사본", `omega_tables.py` 9줄은 "tt-vggt `fused_tables.py`에서 그대로 둔 것"이라 적습니다. `models/tests/numeric_ttnn.py` 36줄은 "`fake_ttnn.py`(shape fake, tt-vggt에서 파생)"를 설명하고 43줄은 "독립 코드(tt-vggt에서 파생되지 않음)"라고 선언합니다. 그 밖의 파일은 tt-vggt를 언급만 합니다(`port/device/ttvggt_runner.py` 머리는 tt-vggt 커밋 `51e97e7`의 읽기 전용 내보내기를 자기 코드가 불러 측정한다고 쓰며 파생을 선언하지 않음, 머리 30줄 안에서 `repo` 1줄, `commit` 1줄).
2. 커밋 메시지, `port/LOG.md`, 결과 문서의 기록: 커밋 메시지에서 파생을 말하는 것은 없음(`git log --all`에서 tt-vggt, apache, notice, derive, licen 포함 제목 3개는 `chore: scaffold repository and license files`와 tt-vggt 실행기·결과를 올린 커밋 둘). `port/LOG.md` 37줄("`NOTICE`의 파생 파일 목록은 비어 있고 파일을 넣을 때마다 한 줄씩 채웁니다"), 40줄과 `port/results/P-0.md` 347줄(추적하지 않는 `probe/device/ttv51/`에 tt-vggt 파일 사본 둘(`fused_tables.py`, `ttnn_vggt_fused.py`)이 출처 표시 없이 있음 — 저장소에는 들어가지 않음), `port/results/P-0.md` 452줄("`numeric_ttnn.py`: tt-vggt 코드에서 가져온 것은 없음. 독립 코드라 NOTICE 줄이 필요 없음"), `port/results/P-0_verify.md` 129줄("머리글이 있는 파일 7개가 `NOTICE`의 7줄과 일치"). 일곱 파일 밖의 파생을 적은 기록은 찾지 못했습니다.
3. 측정한 겹침: 위의 순위. 선언이 있는 파일 일곱은 모두 위쪽이거나(다섯) floor 아래(둘)입니다.

결과:

- 내 증거로는 파생인데 `NOTICE`에 없는 파일: 선언이나 기록으로는 0개. 겹침만 floor 위인 것은 4개이며 모두 선언이 없습니다: `models/tests/torch_ttnn.py`(`c_line` 0.101, 공유 14줄, `fake_ttnn.py`와 클래스·함수 이름과 `import`가 겹침: `Conv2dConfig`, `FakeDevice`, `MathFidelity`, `UnaryOpType`, `UnaryWithParam`, `arch`, `compute_with_storage_grid_size`, `RELU = "RELU"` 등 ttnn 이름 틀), `models/tests/numeric_ttnn.py`(0.054, 22줄, 같은 종류, 파일 안에 "독립 코드"라는 선언과 P-0.md 452줄), `models/demos/vggt_omega/tt/omega_host.py`(0.051, 5줄, `make_demo.py`, 일반 줄), `models/tests/test_ttvggt_runner_host.py`(0.050, 47줄, `ttnn_vggt_fused.py`와 `class FusedConfig:`, `class TtVggt:`, `S = int(images.shape[1])`, `if S not in self._traces:`, `host_in = self.host_input(self.host_embed(images))`, `from models.demos.vggt.tt import fused_tables as ft`처럼 가짜 tt-vggt 소스를 흉내 낸 줄. 이 파일은 머리 3줄에서 가짜 tt-vggt 저장소를 만든다고 밝힘). 값만 적었고 파생 여부의 판단은 하지 않습니다.
- `NOTICE`의 원본 경로가 `51e97e7`에 없는 항목: 0개(일곱 쌍의 원본 여섯 파일 모두 내보낸 사본에 있음. 줄 수 `ttnn_vggt_fused.py` 1,345, `fused_tables.py` 457, `test_vggt.py` 220, `fake_ttnn.py` 624, `test_fused_graph_dryrun.py` 227, `test_fused_host.py` 537).
- 최고 일치가 다른 원본이거나 원본이 더 있는 `NOTICE` 항목: `models/tests/omega_mirror.py`는 `test_fused_host.py`와 `ttnn_vggt_fused.py`가 같은 공유 4줄(0.025)로 공동 1위이고, `test_omega_host.py`는 `test_fused_host.py` 5줄(0.011)이 1위이고 `ttnn_vggt_fused.py`, `ttnn_vggt.py`, `make_demo.py`가 4줄씩입니다. 모두 floor 아래여서 줄 겹침으로는 어느 원본인지 가릴 수 없습니다. 나머지 다섯은 이름이 붙은 원본이 단독 1위입니다.
- 이력에만 있던 파생 파일: 0개(이력 전체 경로 282개 = HEAD 추적 경로).
- `port/device/`(드라이버, `ttvggt_runner.py`, `board_run.sh`), `port/stage1/`, `models/tests/`의 나머지, `models/demos/vggt_omega/`의 `tt/` 밖: 위 표의 floor 아래이거나 선언된 일곱 밖입니다. `board_run.sh`는 머리 30줄에 tt-vggt가 없습니다. `ttvggt_runner.py`는 tt-vggt 내보내기를 실행 때 불러 쓰며(자기 코드로 복사하지 않음, 공유 8줄은 일반 줄) 파일 안에 tt-vggt 소스의 복사본을 넣지 않았습니다(측정으로는 확인되지 않음).
- 참고: `port/results/P-0_verify/ast_compare.py`는 원본과 파생 파일의 정의를 비교하는 도구이고 머리에 `51e97e7`과 `ttnn_vggt_fused.py`를 적지만 원본 코드를 담지 않습니다(겹침 floor 미만).

### B3. 머리 30줄의 요소

```sh
python3 -I $V/b3.py       # 추적 파일 283개의 머리 30줄에서 tt-vggt, 51e97e7, apache, 수정, 원본 경로, copyright/spdx의 첫 줄 번호
python3 -I - <<'PY'       # 일곱 파일의 1줄이 NOTICE의 쌍과 같은 글자인지
PY
```

- 일곱 `NOTICE` 파일 모두: 1줄에 `Derived from changh95/tt-vggt @51e97e7, <원본 경로> (Apache-2.0; see NOTICE, third_party/APACHE-2.0.txt).`, 2줄에 `Modified (수정함) for VGGT-Omega in tt-vggt-omega.` 요소별로 저장소 1줄, 커밋 1줄, 원본 경로 1줄(NOTICE의 쌍과 글자까지 같음), 라이선스 이름(Apache-2.0) 1줄, 수정함 2줄: 예/예/예/예/예. 라이선스 파일 가리킴(`NOTICE`, `third_party/APACHE-2.0.txt`)도 1줄.
- 요소가 빠진 파일(선언 목록 안): 0개.
- 선언 목록 밖의 파일 가운데 머리 30줄에 tt-vggt 이름이 있는 것은 `models/demos/vggt_omega/reference/{bench_3090,bench_3090_stages,extract_golden,hook_dump}.py`(8, 10, 6, 6줄), `models/tests/{test_profile_report,test_ttvggt_runner_host}.py`, `port/device/{e2e_driver,profile_driver,ttvggt_runner}.py`, 문서와 로그입니다. 이들은 파생을 선언하지 않는 언급입니다. 위의 `ttvggt_runner.py`만 머리에 `51e97e7`을 적습니다.

### B4. 라이선스 4조 (글자 순서대로, 사실만)

- (a) 라이선스 사본: `third_party/APACHE-2.0.txt`(B1). `NOTICE`는 "The Apache License 2.0 text is in third_party/APACHE-2.0.txt"(22줄 부근)와 "tt-vggt is licensed under the Apache License, Version 2.0, as stated in the License section of its README."라고 적고, README의 `## License` 절은 `third_party/APACHE-2.0.txt`를 가리키는 줄과 `NOTICE`를 가리키는 줄을 둡니다(106~108줄 부근, PUB-0에서 본 것과 같음). README 상태 절의 마지막 단락도 같은 두 파일을 가리킵니다.
- (b) 바꾼 파일에 바꿨다는 눈에 띄는 표시: B3과 같음(일곱 파일의 2줄, `NOTICE`의 "These files were modified.").
- (c) 원본의 저작권·특허·상표·출처 표시 유지: 내보낸 사본 25개 파일 가운데 `copyright`, `SPDX`, `(c)`, 작성자 줄이 있는 것은 `make_demo.py` 2줄의 `SPDX-License-Identifier: Apache-2.0` 하나뿐이고, 이 파일은 `NOTICE`의 어떤 쌍의 원본도 아닙니다. 여섯 원본(`test_vggt.py`, `ttnn_vggt_fused.py`, `fused_tables.py`, `fake_ttnn.py`, `test_fused_graph_dryrun.py`, `test_fused_host.py`)의 머리 4줄에는 모두 모듈 문서 문자열뿐이고 저작권·SPDX·작성자 줄이 없습니다. 그래서 파생 파일이 유지해야 할 그런 줄은 원본에 없습니다(사실). 파생 파일도 그런 줄을 새로 만들지는 않았습니다.
- (d) `NOTICE` 파일: 내보낸 사본에 `LICENSE`, `NOTICE`, `COPYING`으로 시작하는 파일이 없습니다(`find . -iname 'LICENSE*' -o -iname 'NOTICE*' -o -iname 'COPYING*'`가 0줄. 원본 README 아래 `vggt_ref/LICENSE.txt`는 별도 클론의 파일이고 내보낸 사본에 없음). 원본 README의 License 절은 442줄 `## License`, 444줄 "Apache 2.0 — same as upstream VGGT and tt-metal."이 전부이고, 419~420줄은 "**VGGT model**: Meta AI, `facebookresearch/vggt`, Apache 2.0."와 "**Tenstorrent SDK** (`tt-metal`, `tt-nn`): Tenstorrent, Apache 2.0."입니다. 내보낸 사본의 `.gitignore`는 라이선스 파일을 포함하지 않습니다.

### 참고(목록)

1. `NOTICE` 일곱 쌍은 모두 내 겹침 척도에서 이름이 붙은 원본을 1위로 잡았으나, 일곱 가운데 둘(`test_omega_host.py` 0.011, `omega_mirror.py` 0.025)은 floor 아래여서 줄 겹침만으로는 확인되지 않고 선언과 `port/results/P-0_verify.md` 129줄로만 뒷받침됩니다.
2. 선언은 없지만 겹침이 floor 위인 파일 넷(`torch_ttnn.py`, `numeric_ttnn.py`, `omega_host.py`, `test_ttvggt_runner_host.py`). 값은 위 표. `numeric_ttnn.py`만 파일 안(43줄)과 P-0.md 452줄에 "독립 코드"라는 기록이 있습니다.
3. `~/tt-vggt`의 origin이 다른 소유자 이름이라는 점과 `NOTICE`가 `changh95/tt-vggt`로 적는다는 점은 LOG 40줄과 P-0.md 350줄에 이미 기록되어 있습니다(커밋 `51e97e7` 같음).
4. 추적하지 않는 `probe/device/ttv51/`의 tt-vggt 사본 둘은 이 작업의 `.gitignore`(`probe/*`) 때문에 커밋되지 않습니다(`git add -A --dry-run`, A차).
5. 내보낸 사본에 `NOTICE`·`LICENSE` 파일이 없고 README의 License 절이 한 줄이어서, `NOTICE`가 근거로 삼는 문장은 그 한 줄뿐입니다.
6. 결정하지 못한 것: 줄 겹침이 낮은 파일(`omega_host.py` 등)이 원본의 구조를 따랐는지(번역·재작성)는 이 척도로 알 수 없습니다. 법적 의미의 파생 여부 판단은 하지 않았습니다. 이력은 이미 다시 쓰여 있어(경로 282개가 HEAD와 같음) 이력에만 있던 파일은 없습니다.

### 경로 검사

```
python3 port/device/redact_paths.py --check port/results/PUB-1_verify.md; echo "exit $?"
```

## C차: 최종 커밋 점검, PUB-1 LOG 항목, 최종 스캔, 4번 조정 사항

검증 2026-12-11 KST, 같은 독립 검증자. `port/results/PUB-1.md`는 읽지 않았습니다. 값(이름, 이메일, 계정 이름, 홈 경로, id)은 적지 않았습니다. `V=/tmp/claude-1000/s/582078103497/scratchpad/pub0/verify`.

### 요약

막힘 0건, 고칠 것 1건(PUB-1 LOG 항목의 귀속 한 곳), 참고 6건.

| 항목 | 결과 |
| --- | --- |
| C1 커밋 넷 | 각 커밋이 말한 파일만 건드림. `ebb5763`은 57줄 추가, 삭제 0. 정정 항목은 초안과 제목의 시각만 다르고 내 두 수정이 들어 있음. 첨부 줄 0, 신원 1, 태그 불변 |
| C2 PUB-1 LOG 항목 | 사실은 대부분 맞음. 고칠 것 1: `omega_mirror.py` 10줄 관찰을 검증 에이전트도 보고한 것처럼 묶음 |
| C3 최종 스캔 | HEAD `ebb576344809dfc3a1b7e0c70dc5bfafb41678df`, 태그 객체 `f013c1e958a617a6860bdc76ecd469384fb71c4a`에서 유효. 객체 619(blob 350, tree 220, commit 48, tag 1), 도구 `0 of 619`/`0 of 284`, 내 스캔 0건, 대조 35건 |
| C4 조정 사항 | 아래 표. 구현자의 수치 가운데 줄 번호와 일치 항목은 맞고, 공유 줄 수는 문턱에 따라 달라 내 수는 다름 |

### C1. 커밋 넷

```sh
git log --format='%h %H %ad %s' --date=format:%T -5
for c in 72173a6 5a634e3 c2c18b2 ebb5763; do git show --stat --format='%an|%cn %s' $c; git show -s --format=%B $c | grep -ci "co-authored\|generated with"; done
git log --format='%an|%ae|%cn|%ce' | sort -u | wc -l; git rev-parse port-baseline; git rev-parse 'port-baseline^{}'
git diff ebb5763^ ebb5763 -- port/LOG.md | grep -c '^-[^-]'; git diff --numstat ebb5763^ ebb5763
git show ebb5763:port/LOG.md | tail -57 > $V/log_new.txt          # 정정 항목은 49줄부터
diff $S/pub1/log_correction_draft.md $V/log_corr.txt
git diff 5a634e3^ 5a634e3 -- .gitignore; git diff c2c18b2^ c2c18b2 -- README.md
```

- `72173a6`(09:21:15): `port/LOG.md`(+52), `port/results/PUB-0.md`, `PUB-0_verify.md`, `board_ids/events.log`(+6), 실행 파일 넷(`ids_20261211_083621.log`, `_ttsmi.err`, `_ttsmi.json`, `_ttsmi_check.txt`). 합 8파일, 1,889줄 추가, 삭제 0. 말한 것과 같습니다.
- `5a634e3`(09:40:26): `.gitignore`(+7), `probe/REPORT.md`(318줄), `probe/reuse_table.md`(289줄). 3파일, 614줄 추가. `.gitignore`의 추가는 A차에서 본 일곱 줄(빈 줄, 주석, `.vscode/`, `vggt-omega/`, `probe/*`, `!probe/REPORT.md`, `!probe/reuse_table.md`)과 같습니다.
- `c2c18b2`(09:40:27): `README.md`만(+3 -2). 바뀐 줄은 A차에서 본 세 줄(`.gitignore` 주석 줄, `port/` 줄, 새 `probe/` 줄)과 같습니다. `.gitignore`와 README 블록이 A차 판과 같다는 것은 이 diff로 확인했습니다.
- `ebb5763`(09:41:26, 전체 `ebb576344809dfc3a1b7e0c70dc5bfafb41678df`): `port/LOG.md`만, 57줄 추가, `-` 줄 0(기존 줄 변경 없음). 항목 두 개(`### 09:41 PUB-1: …`, `### 09:41 앞 항목 정정: …`).
- 정정 항목(49줄부터 끝까지)과 `pub1/log_correction_draft.md`의 `diff`는 첫 줄의 제목 시각(`HH:MM` → `09:41`) 하나뿐입니다. 초안에는 이미 제 두 수정 글이 들어 있고 커밋된 글도 같습니다(정정 1의 "추론: 내용이 1247줄과 맞고, 15:07 제목은 없음", 정정 3의 "이 파일에서 처음 적는 곳은 2026-12-11 …", "이 커밋을 빼려던 뜻인지는 기록에 없음"이 각 1회, 옛 문장 "어디에도 적혀 있지 않았습니다"는 0회).
- 네 커밋 메시지의 `Co-Authored-By`/`Generated with` 줄: 0. 서로 다른 이름·주소 쌍: 1(author = committer, 전체 이력). 태그: 객체 `f013c1e`(= `f013c1e958a617a6860bdc76ecd469384fb71c4a`), 가리키는 커밋 `ab24d43`, 불변.
- 작업 트리: `?? port/results/PUB-1.md`, `?? port/results/PUB-1_verify.md`만 남음(그 밖의 변경 없음).

### C2. PUB-1 LOG 항목(`ebb5763`의 2~48줄)

항목별 확인:

| 서술 | 확인 |
| --- | --- |
| 커밋 `72173a6`(09:21), `5a634e3`(09:40), `c2c18b2`(09:40) | 맞음(위 C1). 훅의 `0 of 282`/`284`/`284`는 조율 세션의 기록이며, 추적 파일 수 282(`72173a6` 뒤), 284(`5a634e3` 뒤)와 맞습니다(`git ls-tree -r <커밋> --name-only | wc -l`와 `--tracked` 출력이 같은 수) |
| `.gitignore` 끝에 일곱 줄 | 맞음 |
| 두 probe 파일 `--check` `0 of 2`, exit 0 | 맞음(A차) |
| `probe/REPORT.md` 318줄, `reuse_table.md` 289줄 | 맞음 |
| "`probe/` 아래의 나머지 101개 파일은 무시됩니다" | 맞음: `git ls-files -o -i --exclude-standard probe | wc -l` = 101(`find probe -type f` 103개 − 추적 2개) |
| "추적하던 파일 가운데 무시 대상이 된 것은 없습니다" | 맞음: `git ls-files -ci --exclude-standard | wc -l` = 0 |
| 검증 에이전트가 임시 저장소에서 `probe/` 글자는 두 파일이 스테이징되지 않음을 확인 | 맞음(A차) |
| "A차 … 막힘 0, 고칠 것 2, 반영함, 참고 7. B차 … 막힘 0, 고칠 것 0, 참고 6" | 맞음 |
| "두 쪽이 같게 보고한 것" 첫째(Apache 본문 바이트 같음, 202줄 11,358 B, `41ad3e4` 뒤 불변) | 내 B1과 같음 |
| 둘째(`NOTICE` 일곱 줄, 원본 경로 여섯이 `51e97e7`에 모두 있음, 일곱 파일의 머리 1~2줄의 다섯 요소, `NOTICE`는 커밋을 줄마다가 아니라 앞글과 목록 제목에 적음) | 내 B2·B3과 같음 |
| 셋째(선언·기록으로 확인되는데 `NOTICE`에 없는 파일 0개, 이력에만 있던 유래 파일 0개) | 내 B2와 같음(내 보고는 "선언이나 기록으로는 0, 겹침만 floor 위인 파일 4개") |
| 넷째(원본 여섯 머리에 저작권·SPDX·작성자 줄 없음, export에 `LICENSE`·`NOTICE` 없음, 근거는 README의 License 절) | 내 B4와 같음 |
| 다섯째(겹침 측정으로는 일곱 쌍 가운데 셋만 뚜렷, `omega_mirror.py`는 두 쪽 모두 바닥값 아래, `test_omega_host.py`는 한쪽 약함·한쪽 바닥값 아래) | 내 쪽: 셋 강함(`fake_ttnn.py` 0.918, `ttnn_vggt_omega.py` 0.493, `omega_tables.py` 0.438), `omega_mirror.py` 0.025와 `test_omega_host.py` 0.011은 모두 바닥값 아래(내 척도에서 `test_omega_host.py`는 "약함"이 아님). 문장은 "두 쪽의 척도가 다름"이라고 밝혀 틀리지 않음 |
| 여섯째, `test_ttvggt_runner_host.py`: 선언과 기록 없음, tt-vggt 파일들과 같은 줄이 있음(가짜 export), "검증 에이전트는 수만 적고 판정하지 않았습니다" | 내 B2와 같음(0.050, 47줄, 판정 없음) |
| 일곱째, `omega_mirror.py`: "`NOTICE`가 적은 원본(`test_fused_host.py`)과 파일 10줄이 적은 원본(`ttnn_vggt_fused.py`)이 다릅니다" | 사실은 맞음(10줄에 `ttnn_vggt_fused.py` 625-707이 적혀 있음, C4). 그러나 이 관찰은 내 B차에 없습니다. 내가 보고한 것은 줄 겹침에서 `test_fused_host.py`와 `ttnn_vggt_fused.py`가 공유 4줄로 공동 1위라는 것뿐 |
| "구현 에이전트와 검증 에이전트가 서로의 결과를 보지 않고 따로 함" | 맞음(나는 `PUB-1.md`와 `pub1/`을 읽지 않았음) |

고칠 것(새 정정 항목으로, 기존 줄은 고치지 않음): 위 마지막 행. 항목은 "두 쪽의 보고가 갈린 것" 아래에 `omega_mirror.py` 10줄 관찰을 한 문장으로 두 쪽의 보고처럼 적습니다. 바꿀 글(정정 항목으로 덧붙임): "정정: 2026-12-11 \"09:41 PUB-1\" 항목에서 `omega_mirror.py`의 10줄이 `ttnn_vggt_fused.py` 625~707줄을 적고 있다는 관찰은 구현 에이전트의 보고입니다. 검증 에이전트는 이 줄을 보고하지 않았고, 줄 겹침에서 `test_fused_host.py`와 `ttnn_vggt_fused.py`가 파일과 각각 공유 4줄(0.025)로 공동 1위라고 보고했습니다. 검증 에이전트가 따로 센 10줄이 적은 625~707줄(원본의 의미 있는 줄 68개)과 이 파일의 공유 줄은 0개입니다."

### C3. 최종 스캔

```sh
git clone -q --no-local "$PWD" $V/cloneV2
git -C $V/cloneV2 cat-file --batch-all-objects --batch-check | awk '{c[$2]++} END{for(k in c)print k,c[k]}'
git rev-list --objects --no-object-names --all | git cat-file --batch-check='%(objecttype)' | sort | uniq -c
comm -3 <(git -C $V/cloneV2 cat-file --batch-all-objects --batch-check='%(objectname)' | sort) <(git rev-list --objects --no-object-names --all | sort -u) | wc -l
git -C $V/cloneV2 fsck --unreachable --no-reflogs 2>&1 | wc -l; git -C $V/cloneV2 rev-list --objects --no-object-names main | wc -l
(cd $V/cloneV2 && python3 port/device/redact_paths.py --check --objects; echo "exit $?"; python3 port/device/redact_paths.py --check --tracked; echo "exit $?")
python3 -I $V/myscan.py $V/cloneV2 real; python3 -I $V/myscan.py $V/ctl/r1 $V/ctl/terms.json    # 대조
python3 -I $V/r3.py cloneV2; python3 -I $V/r3d.py       # 참고 수, 새 blob별 기여
for c in $(git rev-list --all); do git ls-tree -r -t --name-only $c; done | sort -u > $V/allp3.txt
```

- 이 스캔이 유효한 것: HEAD `ebb576344809dfc3a1b7e0c70dc5bfafb41678df`(`main`), 태그 `port-baseline`의 객체 `f013c1e958a617a6860bdc76ecd469384fb71c4a`(가리키는 커밋 `ab24d43`). 클론의 HEAD가 같음.
- 객체: commit 48, tree 220, blob 350, tag 1, 합 619. 실제 저장소의 `rev-list --objects --all` 집합과 `comm -3` 차이 0, 저장된 전부도 619, 클론의 `fsck --unreachable --no-reflogs` 0줄. `main`만에서 닿는 객체 618(+ 태그 1 = 619).
- 도구(클론 안): `--objects`: `note: board ids: 17 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked`, `0 of 619 object(s) name the home path, login, host or a board id`, `exit 0`. `--tracked`: 같은 note 줄, `0 of 284 file(s) …`, `exit 0`. `PUBLISH_CHECK.md` 4.2: 마지막 줄 `0 of N`과 exit 0 충족, note의 17 ≠ 0 충족, `--objects`의 619는 모든 참조를 받은 클론의 객체 수와 같고(`main`만 받는 4.2절의 1 방식이면 618).
- 내 방법(`myscan.py`, 이름 5개와 id 18개 검색어, 모든 객체의 원문과 경로, 참조 이름, 태그 필드): 객체 619개, 합계 0건. 양성 대조(가짜 값 저장소): 35건(이전과 같음).
- 금지 경로: 모든 커밋의 서로 다른 경로 302개에서 금지 규칙 합 0건(`weights/`, `.venv-gpu/`, `golden/`, `generated/`, `.vscode/`, `vggt-omega/`, `port/profile/`, 캐시, 확장자 열 개, 자격 증명 이름 포함). `probe`로 시작하는 경로는 3개(`probe`, `probe/REPORT.md`, `probe/reuse_table.md`)뿐이고 `.vscode/`, `vggt-omega/` 경로는 어떤 커밋에도 없습니다.
- 크기: blob 350개 합 11,817,343 B, 가장 큰 다섯 261,729 / 251,425 / 243,445 / 238,531 / 236,496 B(앞 둘은 `port/LOG.md`와 다른 판), 5,242,880 B 초과 0, 5,000,000 B 초과 0, 이진 blob 0.
- 신원: 이름 1, 주소 1, 쌍 1(author = committer = tagger, 주소 종류 공개 메일 제공자), 커밋 48, 시간대 `+0900`만(96).
- 참고 수와 PUB-0 스캔 B(595개 객체)와의 차이를 네 커밋이 더한 blob 11개의 기여로 설명한 것(`r3d.py`가 blob마다 센 값):

| 수 | 스캔 B(595) | 지금(619) | 차이 | 기여한 새 blob |
| --- | --- | --- | --- | --- |
| 메인보드 모델 | 22/22 | 22/22 | 0 | 없음 |
| PCI 주소 | 111/163 | 117/170 | +6/+7 | `board_ids/events.log`(2), `..._ttsmi.json`(1), `..._ttsmi_check.txt`(1), 새 `port/LOG.md` 판 둘(각 1), `PUB-0.md`(1) |
| `bus_id` | 123/247 | 130/271 | +7/+24 | 같은 blob들과 `PUB-0_verify.md`(3)를 합쳐 합 24곳 |
| 이름이 내용에 | 40/46 | 42/48 | +2/+2 | 새 `port/LOG.md` 판 둘(각 1) |
| 주소가 내용에 | 2/2 | 2/2 | 0 | 없음 |
| 이메일 형태 | 10곳, 5종 | 11곳, 6종 | +1 | `PUB-0.md`(1) |
| 필드 이름 뒤 값 | 7/58 | 8/59 | +1/+1 | `PUB-0.md`(1, 목록의 값과 같지 않음) |
| 짧은 검색어 | 12/30 | 12/30 | 0 | 없음 |

차이는 모두 `72173a6`과 `ebb5763`의 새 blob(`PUB-0.md`, `PUB-0_verify.md`, 새 id 실행 파일 셋, 새 `events.log`, 새 `port/LOG.md` 판 둘)이 설명하고, `5a634e3`의 `.gitignore`와 두 probe 파일, `c2c18b2`의 README는 위 모든 수에 기여가 0입니다.

### C4. 4번 조정 사항

```sh
python3 -I - <<'PY'   # test_ttvggt_runner_host.py 와 test_vggt.py 의 일치 구간(difflib, 들여쓰기 그대로, 그리고 strip 뒤), 공유 줄 수(문턱 12, 8, 6자)
PY
sed -n 417,423p $V/ttvggt/README.md; grep -c -i "mast3r\|Credits" README.md NOTICE
git --no-optional-locks -C ~/tt-vggt remote -v; git --no-optional-locks -C ~/tt-vggt branch -r --contains 51e97e7
```

`models/tests/test_ttvggt_runner_host.py`:

| 주장 | 내가 센 것 |
| --- | --- |
| `ttnn_vggt_fused.py`와 공유 53, `ttnn_vggt.py` 36, `test_vggt.py` 22, `eval_vggt.py` 12 | 공유 줄 수는 문턱에 따라 다릅니다. 12자 이상(내 B2의 척도): 47 / 38 / 26 / 17. 8자 이상: 53 / 42 / 33 / 26. 6자 이상: 55 / 43 / 34 / 27. `ttnn_vggt_fused.py`의 53은 8자 문턱에서 재현되고 나머지 셋은 구현자의 쪽이 더 작습니다(구현자의 "의미 있는 줄" 거름 규칙이 다른 것으로 보임, 확인 못함) |
| 85~92줄이 `test_vggt.py` 47~54줄(`pcc` 본문)과 같음, 7줄 연속 | 같음. 들여쓰기까지 그대로 같습니다(strip 전후 같은 결과). 일치 구간은 원본 47~54 ↔ 이 파일 85~92(본문 8줄, `return float(...)`까지). 이 파일 84줄의 `def pcc(a, b):`는 원본 46줄의 `def pcc(a: torch.Tensor, b: torch.Tensor) -> float:`와 다릅니다(주석 없음). 구현자의 "7줄"은 한 줄 적게 센 것으로 보임(`return 0.0` 포함 8줄이 연속) |
| 6줄이 `multi_pcc` 본문(원본 59~64)과 같음 | 원본 58~64 ↔ 이 파일 97~103이 같고(`scores = {}`부터 `return min(scores.values()), scores`까지 7줄, 들여쓰기 그대로), 원본의 58줄이 `scores = {}`이므로 구현자의 59~64는 한 줄 적게 센 것입니다. 이 파일은 96줄에 `_tsv.CALLS.append(...)`를 더했습니다. `def multi_pcc(ref, out, keys):`(95줄)도 원본 57줄과 주석이 다릅니다 |
| 이 파일 7줄이 내용을 "the real import-root code"라 부름 | 맞음: 7줄 "- ``FAKE_EXPORT``: ``test_vggt.py`` (the real import-root code, ``pcc`` / ``multi_pcc`` / ``print_result`` /"(1~2줄은 이 파일이 실제 tt-vggt 없이 가짜 export를 만든다고 적음) |
| `b8b73f9`에서 추가되었고 `NOTICE`가 마지막으로 바뀐 때보다 뒤 | 맞음: 추가 `b8b73f9`(2026-12-08 00:59:21), `NOTICE` 마지막 변경 `8193cfb`(2026-12-06 18:17:55) |
| 파생을 적은 커밋 메시지나 문서 없음 | B2와 같음(내 쪽에서 찾지 못함) |

`models/tests/omega_mirror.py`: 10줄 전문은 "- ``block_forward``  <- ``_block`` / ``_attention`` (tt-vggt ``ttnn_vggt_fused.py`` 625-707)"입니다. 원본의 625~707줄은 `def _attention`(625)과 `def _block`(673)을 담습니다(이름은 맞음). 파일의 서로 다른 정규화 줄 163개 가운데 그 구간(의미 있는 줄 68개)과 같은 줄은 0개, `ttnn_vggt_fused.py` 전체와는 4개, `test_fused_host.py`와는 4개입니다. 이 파일의 `block_forward`는 51줄에 있습니다.

`models/demos/vggt_omega/metrics.py` 13줄은 "`pcc` is a verbatim copy of `pcc()` in tt-vggt `test_vggt.py` lines 46-53"입니다. 원본에서 `def pcc`는 46줄, 본문은 47~54줄이고 54줄이 `return float(...)`, 55줄은 빈 줄입니다. 그래서 "46-53"은 마지막 `return` 줄(54)을 뺀 구간입니다(구현자의 "46~54" 말이 맞음). 이 파일의 `pcc` 본문과 원본의 대조는 하지 않았습니다(15줄 이하의 인용 범위 서술만 확인).

README의 Credits: `51e97e7` export의 README `## Credits`는 417줄, 항목은 419~423줄(419 VGGT model: Meta AI `facebookresearch/vggt`, Apache 2.0; 420 Tenstorrent SDK `tt-metal`, `tt-nn`: Tenstorrent, Apache 2.0; 421~423 sibling `mast3r` port 참조 항목)입니다. 이 저장소의 `README.md`와 `NOTICE`에서 "Credits"와 "mast3r"는 0회입니다(`grep -c` 0, 0). 이 저장소의 README는 tt-metal을 고정 버전 표(81줄)와 링크(115줄)로 적고 VGGT-Omega 자료의 표시는 106줄에 있습니다.

`51e97e7`의 출처 기록: `port/LOG.md` 40줄("`~/tt-vggt`의 origin은 … (문서와 NOTICE는 `changh95/tt-vggt`로 적음. 커밋 `51e97e7`은 같음)")과 `port/results/P-0.md` 350줄("`~/tt-vggt`에는 `upstream` 원격으로 `changh95/tt-vggt`도 있음 … `51e97e7`이 그 원격에 있는지는 확인하지 않음")이 적습니다. 두 줄에는 계정 이름이 있어 여기에 옮기지 않았습니다. 내가 읽기 전용으로 본 것: `~/tt-vggt`의 원격은 둘이고, `origin`은 다른 계정의 저장소, `upstream`은 `changh95/tt-vggt`입니다. `51e97e7`은 로컬의 `upstream/*` 원격 추적 브랜치 2개에 들어 있고(`git branch -r --contains`) `origin/*`에는 없습니다(네트워크 없이 로컬 참조만 본 것). 이 저장소 자체의 문서가 `51e97e7`의 출처로 적는 것은 `NOTICE`와 README의 "changh95/tt-vggt @ `51e97e7`"입니다.

### 발견

| 심각도 | 곳 | 내용 |
| --- | --- | --- |
| 막힘 | 없음 | |
| 고칠 것 | PUB-1 LOG 항목(`ebb5763`)의 "두 쪽의 보고가 갈린 것" 중 `omega_mirror.py` 문장 | 10줄의 `ttnn_vggt_fused.py` 625-707 언급은 구현 에이전트의 관찰이고 검증 에이전트의 보고가 아닙니다. 새 정정 항목으로 덧붙일 글은 C2에 적었습니다. |
| 참고 | 같은 항목의 머리 "두 쪽이 같게 보고한 것" | 아래 한 하위 항목이 "두 쪽의 보고가 갈린 것"이라고 스스로 밝히므로 틀리지는 않으나, 목록 머리는 모두 같은 것으로 읽힙니다. |
| 참고 | C4 | 구현자의 "7줄"과 "6줄"은 내 계산으로 각각 8줄(원본 47~54)과 7줄(원본 58~64)입니다. 공유 줄 수 53/36/22/12는 문턱에 따라 달라지고 내 값은 위 표. 어느 쪽도 파생 판단을 담지 않았습니다. |
| 참고 | C3 | 최종 스캔은 모든 참조를 받은 클론(619개)이고 `PUBLISH_CHECK.md` 4.2의 `main`만 받는 클론이면 618개입니다. |
| 참고 | C4 | `51e97e7`이 `upstream`의 로컬 추적 브랜치에 있는 것은 로컬 참조 기록일 뿐 네트워크로 확인한 것이 아닙니다. |
| 참고 | C4 | tt-vggt README의 Credits 절(417~423줄)은 이 저장소의 README와 `NOTICE`에 반영되어 있지 않습니다. 사실만 적습니다. |
| 참고 | C3 | 네 커밋과 `PUB-0` 스캔 B의 차이는 모두 새 blob 11개의 기여로 설명됩니다(위 표). |

### 경로 검사

```
python3 port/device/redact_paths.py --check port/results/PUB-1_verify.md; echo "exit $?"
```

## D차: 최종 HEAD `c23e647`

검증 2026-12-11 KST, 같은 독립 검증자. D1과 D2는 `port/results/PUB-1.md`를 읽기 전에 했고 아래에 먼저 적었습니다. D3은 그 뒤에 읽고 대조했습니다. 값은 적지 않았습니다. `V=/tmp/claude-1000/s/582078103497/scratchpad/pub0/verify`.

### D1. 커밋 `c23e647`

```sh
git log --format='%h %H %ad %s' --date=format:%T -2
git show --stat --format='%an|%cn' c23e647; git show -s --format=%B c23e647 | grep -ci "co-authored\|generated with"
git diff --numstat c23e647^ c23e647; git diff c23e647^ c23e647 | grep -c '^-[^-]'
git log --format='%an|%ae|%cn|%ce' | sort -u | wc -l; git rev-parse port-baseline
sed -n 1621p port/LOG.md; sed -n 1,2p models/tests/omega_mirror.py; sed -n 10p models/tests/omega_mirror.py
grep -n "09:54\|^### 09:41" port/LOG.md; grep -n "대조, 가짜 값만" port/results/PUB-0.md
git show <커밋>:port/results/PUB-0.md | md5sum       # 72173a6, 5a634e3, ebb5763, c23e647
python3 -I - <<'PY'   # PUB-0.md 1343~1345줄의 종류만 정규식으로 확인
PY
```

- 커밋 `c23e647ee4714cc13f7c160311e1e4aa3c63b51d`(2026-12-11 09:53:38): `port/LOG.md` 하나만, 10줄 추가, 삭제 0. 첨부 줄(`Co-Authored-By`, `Generated with`) 0. 이름·주소 쌍은 전체 이력에서 1개(같은 신원): 예. 태그 객체 `f013c1e958a617a6860bdc76ecd469384fb71c4a` 그대로.
- 사실(알려진 불일치): 항목 제목은 "09:54"이고 커밋 시각은 09:53:38입니다. 제목 시각이 커밋 시각보다 22초 늦습니다.
- 항목의 서술 대조:
  - "1621줄"은 정정하려는 문장이 있는 줄입니다(`port/LOG.md` 1621줄, "두 쪽의 보고가 갈린 것: `test_ttvggt_runner_host.py` …" 항목 안에 `omega_mirror.py` 문장이 있고 "다릅니다"가 있음). 맞음.
  - 지적의 출처 "C차 C2: 고칠 것 1", "B차에서 이 줄을 보고하지 않았고, … 각각 공유 4줄(0.025)로 공동 1위", "C차에서 … 의미 있는 줄 68개 … 공유 줄은 0개": 내 보고와 같음.
  - "파일의 1줄은 `NOTICE`와 같은 원본(`models/tests/test_fused_host.py`)을 적고, 10줄은 함수 하나(`block_forward`)에 대해 원본을 하나 더 적습니다": `omega_mirror.py` 1줄은 `Derived from changh95/tt-vggt @51e97e7, models/tests/test_fused_host.py`, 10줄은 ``- ``block_forward`` <- ``_block`` / ``_attention`` (tt-vggt ``ttnn_vggt_fused.py`` 625-707)``. 맞음.
  - "그 줄은 '두 쪽이 같게 보고한 것'이라는 목록 안에 있지만 줄의 첫머리가 적듯이 두 쪽이 갈린 것입니다": 맞음(내 C차 참고와 같음).
  - `PUB-0.md` 부록의 가짜 값: 부록 제목은 `### \`$W/pub0_control.sh\` (대조, 가짜 값만)`(PUB-0.md 1316줄, 제목에 "가짜 값만"이 있음). 1343줄: GitHub 개인 토큰 형식(`ghp_` + 영숫자 20자 이상, 줄 길이 40)의 문자열 하나, 1344줄: `<fake private-key header: 5 hyphens, the words BEGIN OPENSSH PRIVATE and KEY, 5 hyphens>` 머리줄 하나, 1345줄: GPU UUID, MAC 주소, `/home/<다른 사용자>/` 경로, `example.com` 이메일 형태가 한 줄에. 항목의 "1343줄, 1344줄, 1345줄 등"과 같습니다. 같은 부록의 앞쪽(1340~1342줄)에는 가짜 id 문자열, JSON 필드, 가짜 보드 이름·PCI 주소·`bus_id` 글자가 있습니다.
  - "커밋 `72173a6`부터 이력에 있음": `PUB-0.md`를 건드린 커밋은 `72173a6` 하나이고, 그 blob의 md5가 `5a634e3`, `ebb5763`, `c23e647`에서 모두 같습니다(`587afb3a`). 맞음.
  - 가리는 대상 패턴에 걸리지 않음: 이 파일은 내 스캔과 도구에서 0건(D2). 맞음.
  - 항목이 "GitHub의 비밀 검사나 push 보호가 반응하는지는 확인하지 못했습니다(네트워크에 접속하지 않음)"라고 적은 것은 내가 검증할 수 없는 말이며 과장이 아닙니다.
  - 항목의 마지막 문장("이 항목을 담는 커밋으로 HEAD가 바뀝니다. 6번의 스캔은 이 커밋에 대해 한 번 더 하고 …"): 내 D2가 이 HEAD에서 유효한 스캔입니다.
- 틀리거나 기록보다 강한 서술: 찾지 못했습니다(제목 시각 22초 차이는 사실로만 적음).

### D2. 최종 스캔(내 클론 `cloneV3`)

```sh
git clone -q --no-local "$PWD" $V/cloneV3
git -C $V/cloneV3 rev-parse HEAD; git -C $V/cloneV3 cat-file --batch-all-objects --batch-check | awk '{c[$2]++} END{for(k in c)print k,c[k]}'
comm -3 <(git -C $V/cloneV3 cat-file --batch-all-objects --batch-check='%(objectname)' | sort) <(git rev-list --objects --no-object-names --all | sort -u) | wc -l
git -C $V/cloneV3 fsck --unreachable --no-reflogs 2>&1 | wc -l; git -C $V/cloneV3 rev-list --objects --no-object-names main | wc -l
(cd $V/cloneV3 && python3 port/device/redact_paths.py --check --objects; echo "exit $?"; python3 port/device/redact_paths.py --check --tracked; echo "exit $?")
python3 -I $V/myscan.py $V/cloneV3 real; python3 -I $V/myscan.py $V/ctl/r1 $V/ctl/terms.json
python3 -I $V/r3.py cloneV3
```

- 이 스캔이 유효한 것: HEAD `c23e647ee4714cc13f7c160311e1e4aa3c63b51d`, 태그 객체 `f013c1e958a617a6860bdc76ecd469384fb71c4a`(가리키는 커밋 `ab24d43`).
- 객체: commit 49, tree 222, blob 351, tag 1, 합 623. 실제 저장소의 `rev-list --objects --all` 집합과 차이 0, 저장된 전부도 623, `fsck --unreachable --no-reflogs` 0줄, `main`만에서 닿는 것 622(+ 태그 1).
- 도구: `--objects` `0 of 623 object(s) …`, `exit 0`, `--tracked` `0 of 284 file(s) …`, `exit 0`, 둘 다 `note: board ids: 17 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked`. `PUBLISH_CHECK.md` 4.2 충족(`main`만 받는 방식이면 622).
- 내 방법: 객체 623개, 합계 0건, 대조 35건.
- 금지 경로 0건(서로 다른 경로 302개), `probe` 경로는 3개(`probe`, `probe/REPORT.md`, `probe/reuse_table.md`)뿐. blob 351개 합 12,081,961 B, 가장 큰 264,618 B(`port/LOG.md`), 5,242,880 B 초과 0, 5,000,000 B 초과 0, 이진 blob 0.
- 신원: 1 쌍(author = committer = tagger, 주소 종류 공개 메일 제공자), 커밋 49, 시간대 `+0900`만(98).
- 참고 수(앞 스캔 `ebb5763`의 619개 객체 대비 +4 객체: 커밋 1, 트리 2, blob 1 = 새 `port/LOG.md` 판): 메인보드 모델 22/22(변화 0), PCI 주소 118/171(+1/+1), `bus_id` 131/275(+1/+4), 이름이 내용에 43/49(+1/+1), 주소가 내용에 2/2(0), 이메일 형태 11곳 6종(0), 필드 이름 뒤 값 8/59(0), 짧은 검색어 12/30(0). 차이는 새 `port/LOG.md` blob 하나가 설명합니다.


### D3. `port/results/PUB-1.md`(2,063줄) 대조

여기서부터 `PUB-1.md`를 읽었습니다. D1과 D2는 읽기 전에 위에 적었습니다.

```sh
python3 -I - <<'PY'   # PUB-1.md 의 diff 블록 둘을 git show 와 비교; 부록의 스크립트 여덟 블록을 pub1/ 의 파일과 비교(`==`)
PY
git rev-list --count port-baseline..main; git rev-list --count origin/main..main; git ls-tree -r HEAD --name-only | grep -c ''
git log --format='%h %ad' --date=format:%T port-baseline..main; git show --format= --name-status 72173a6
git cat-file -s c23e647^{commit}; git cat-file -s c23e647^{tree}; git cat-file -s c23e647:port; git cat-file -s c23e647:port/LOG.md
python3 -I $V/r3.py cloneV3; python3 -I - <<'PY'   # 내 메모리 검색어를 PUB-1.md 에서 찾음(수만)
PY
```

- 몇 개를 확인했나: 값 약 190개(커밋 id·시각·파일 수·줄 수 40, 줄 번호 인용 35, 객체·참고 수와 표 칸 60, 본문 인용과 요소 표 30, 결정 항목의 사실 25), 불일치 1(아래 고칠 것 1). 스크립트 블록 8개 바이트 비교 8/8 같음. 코드 펜스 속 diff 블록 2/2가 `git show` 출력과 같음.
- 1, 2, 3, 5절: `.gitignore` diff와 README diff(둘 다 `git show` 출력과 글자까지 같음), 커밋 id·시각·메시지·파일 수(`5a634e3` 3파일 614줄, `c2c18b2` +3 −2, `ebb5763` 57줄, `c23e647` 10줄, `72173a6` 8파일), 훅 수 282/284(추적 파일 수와 맞음), "101개 무시", LOG 줄 번호(1578, 1625-1633, 1635-1643, 1621, 1643줄 전체, 덩어리 머리 `@@ -1574,3 +1574,60 @@`, `@@ -1631,3 +1631,13 @@`), 시각 사실(제목 09:54, 커밋 09:53:38), `git rev-list --count port-baseline..main` = 6, `origin/main..main` = 6: 모두 맞습니다.
- 4절: 4.1(바이트 동일, 202줄 11,358 B, git blob `d645695…`는 `git hash-object`와 같음, 구조 줄 번호, `~/tt-metal/LICENSE`와의 차이)은 내 B1과 같습니다. 문서가 더 넓게 찾은 사본 25곳(`.venv-gpu`와 `~/miniconda3` 등)은 내 B1이 보지 않은 폴더이고 문서가 내 B1의 "site-packages에서 못 찾음"과의 차이를 4.1 끝에 스스로 설명합니다. 4.2.2의 대조군 7쌍은 문서의 척도(FLOOR, 강함)로 셋 강함, 셋 약함, 하나 FLOOR 아래이고, 내 척도에서는 셋 강함, 둘 약함, 둘 FLOOR 아래입니다(척도가 다르다는 것을 문서도 적음). `test_ttvggt_runner_host.py`의 53/36/22/12와 47/38/26/17, 53/42/33/26은 내 수와 같고, `pcc` 85-92 = 47-54(8줄), `multi_pcc` 97-103 = 58-64(7줄)도 같습니다(들여쓰기까지). `metrics.py`의 52-60 = 46-54(9줄, def 줄 포함)도 같습니다. 4.3의 요소 표, 4.4의 4(a)~4(d)(`NOTICE` 20-24, 27, 31-37줄, README 442-444줄, Credits 417-423줄, `(C)` 한 줄)도 내 B3, B4, C4와 같습니다.
- 4.5 빠진 것 목록 6항: 1~3항은 재현됩니다(위). 4~6항은 사실이고 "참고"로 표시됩니다. 분류의 차이는 중립으로 적혀 있습니다: 1항이 "그 검증은 이 파일을 파생으로도 비파생으로도 분류하지 않습니다"라고 적고, 3항이 `omega_mirror.py`를 "원본 경로 불일치"라고 부르는 것은 머리 1줄과 10줄이 가리키는 원본이 다르다는 사실을 가리킵니다.
- 법적 판단 문장: 없음. 4.6 끝이 "법적 판단은 하지 않았습니다"라고 밝히고 결정 목록도 선택지만 적습니다.
- 6절: 스캔 C(619개 객체, `ebb5763`)와 스캔 D(623개 객체, `c23e647`)의 모든 수가 내 C차와 D2와 같습니다: 객체 종류별(350/220/48/1과 351/222/49/1), 도구 줄, PCI 117/170 → 118/171, `bus_id` 130/271 → 131/275, 이름 42/48 → 43/49, 주소 2/2, 이메일 11곳 6종, 필드 이름 뒤 값 8/59, blob 합 11,817,343 → 12,081,961, 가장 큰 blob 261,729 → 264,618, 경로 302, 커밋 48 → 49, 시간대 96 → 98. 6절 머리와 6.5의 유효성 문장은 HEAD `c23e647ee4714cc13f7c160311e1e4aa3c63b51d`와 태그 객체 `f013c1e958a617a6860bdc76ecd469384fb71c4a` → `ab24d43…`을 적고, 스캔 C 머리가 "지금의 `main`에는 맞지 않습니다"라고 밝혀 `ebb5763`을 최종으로 내놓은 곳은 없습니다. 스캔 D가 새 객체 넷(커밋 297 B, 트리 278 B와 215 B, blob 264,618 B)이라는 것도 `git cat-file -s`와 같습니다.
- 부록: 스크립트 8개(`apache_check.py`, `derive_scan.py`, `pair_detail.py`, `head_check.py`, `assemble.py`, `new_hits.py`, `fill_round2.py`, `fill_round3.py`)의 코드 블록이 `pub1/`의 같은 이름 파일과 바이트 같습니다(블록을 잘라 문자열로 비교, 8/8). 명령 몇 개(`git rev-list --count`, `ls-tree | grep -c`, `git log`, `git show --name-status`)를 읽기 전용으로 돌려 문서의 수가 나왔습니다.
- 값 검사: 내 메모리 검색어(홈 경로, 로그인, 호스트 이름, 메인보드 모델, 커밋 이름과 주소, id와 변형)가 `PUB-1.md`에서 0건이고 `/home/<이름>` 꼴은 문서가 다른 사용자 이름을 `<user>`로 바꾸거나 가짜 값으로만 적었습니다(절대 경로 0). 결정 6항의 `port/LOG.md` 40줄 인용은 계정 이름이 `<커밋 이름과 같은 계정>`으로 바뀌어 있고 값은 없습니다. 이 "커밋 이름과 같음"은 `origin` URL의 소유자 부분과 커미터 이름이 같다는 내 C차의 확인과 같은 사실입니다.
- 결정 목록(2044줄부터, 문서의 마지막 절): 열여섯 항이 사실과 선택지만 적고 고르지 않습니다. 내 A~D차의 모든 쟁점이 들어 있습니다: 1(`test_ttvggt_runner_host.py`), 2(`omega_mirror.py` 두 원본), 3·4(약한 항목, 수정 시점), 5(Credits), 6(`51e97e7`의 출처와 `~/tt-vggt` 원격), 7(`numeric_ttnn.py`, `torch_ttnn.py`), 8(`PUB-1*.md` 미커밋), 9(push와 태그, 622 대 623), 10(커밋 이메일), 11~13(probe 글, `ttv51`, README의 남은 줄), 14(빈 `.benchmarks/`: 폴더가 있고 수정 시각 2026-12-06 18:00, 무시 규칙 없음, 내가 확인), 15(`pcc` 줄 범위 46-53 대 46-54), 16(`PUB-0.md` 부록의 가짜 값: 1343, 1344, 1345줄과 1339, 1341, 1349줄의 종류가 내 D1과 같음). 빠진 것을 찾지 못했습니다.
- `## 7.`(714줄)과 `## 검증`(718줄): 조율 세션의 자리표시 한 줄씩뿐입니다(예상대로).

### 발견

| 심각도 | `PUB-1.md` 줄 | 내용 |
| --- | --- | --- |
| 막힘 | 없음 | |
| 고칠 것 1 | 406 (4.4의 4(a)) | "`README.md`(HEAD) 73줄(상태 절의 링크), 89줄(구조 목록), 110줄(License 절, 링크)"에서 `third_party/APACHE-2.0.txt`를 가리키는 License 절의 줄은 111줄입니다(110줄은 `NOTICE` 링크, 111줄이 "The Apache License 2.0 text is in [`third_party/APACHE-2.0.txt`](…)"). 바꿀 글: "…, 89줄(구조 목록), 110-111줄(License 절, `NOTICE`와 `third_party/APACHE-2.0.txt` 링크)". |
| 참고 | 내 B차 | 내 B2는 "커밋 메시지에서 파생을 말하는 것은 없음"이라고 적었으나 그것은 제목 줄만 본 것이었습니다. 문서가 4.2.6에서 든 커밋 `8193cfb`의 본문("Device graph class for VGGT-Omega at 336x512 derived from tt-vggt 51e97e7, …")이 파생을 적습니다(`git log --format=%B 8193cfb`로 확인, 파일 `ttnn_vggt_omega.py`, 이미 `NOTICE`에 있음). 일곱 파일 밖의 파생을 적은 커밋 본문은 내 쪽에서도 찾지 못했습니다. |
| 참고 | 결정 1항 | "`ab24d43`까지는 비공개 원격에 이미 올라가 있습니다"는 저장소 안의 git 기록이 아니라 사용자의 말을 근거로 합니다(`port/LOG.md` 1533줄: "사용자가 이 레포를 GitHub 비공개 레포로 push했…"). 로컬 `origin/main`이 `ab24d43`이라는 것은 git으로 확인됩니다. |
| 참고 | 4.5 3항 | `omega_mirror.py`를 "원본 경로 불일치"라고 부르는 것은 사실(머리 1줄과 10줄이 다른 원본을 적음)의 이름이고, `c23e647`의 정정 항목은 같은 사실을 "NOTICE에 없는 원본 하나가 파일 10줄에 더 적혀 있습니다"라고 적습니다. 두 표현이 다르지만 모순은 아닙니다. |
| 참고 | 요약 4행과 4.2.2 | 문서의 척도에서 `test_omega_host.py`는 "약함"(공유 15줄), 내 척도에서는 FLOOR 아래(공유 5줄)입니다. 문서가 척도가 다르다는 것을 적고 PUB-1 LOG 항목도 같은 말을 합니다. |
| 참고 | 결정 16항 | 가짜 값 줄 번호(1339, 1341, 1343, 1344, 1345, 1349)는 HEAD의 `PUB-0.md`에서 내가 확인했습니다. GitHub의 비밀 검사가 반응하는지는 확인한 사람이 없습니다(문서와 LOG가 같은 말). |
| 참고 | 확인하지 않은 것 | 문서의 4.2.3 FLOOR 아래 폴더별 수(`port/device/` 13개 0-11줄 등)와 `$W1/*.out` 출력 파일의 내용은 읽지 않았습니다(내 측정으로는 같은 방향). 3차 부록(`fill_round3.py`)이 문서를 어떻게 채웠는지의 내용은 바이트 비교만 했습니다. `.git` 크기(`du -sb`) 수와 reflog 줄 수는 내 쪽에서 세지 않았습니다. 훅의 `0 of 284` 출력은 조율 세션의 기록이고 내 `--tracked` `0 of 284`와 수가 맞습니다. 법적 판단은 하지 않았습니다. |

### 경로 검사

```
python3 port/device/redact_paths.py --check port/results/PUB-1_verify.md port/results/PUB-1.md; echo "exit $?"
```
