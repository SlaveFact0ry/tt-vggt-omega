# PUB-0: 공개 전 점검

2026-12-11 08:59 KST(`date`), 구현 에이전트. 최종판입니다. 검증: `port/results/PUB-0_verify.md`(별도 검증 에이전트, 세 차례). **검증 뒤 수정, 재검증 안 됨**(조율 세션, 2026-12-11 09:04): "검증" 절에 적은 곳들입니다.

- 스캔 A(2026-12-11 08:39~08:48): `ab24d4344561a06ad1db4650eb0fe0df9e64d711` + 태그 `port-baseline`(태그 객체 `f013c1e958a617a6860bdc76ecd469384fb71c4a`). 로컬 `origin/main`의 상태와 태그입니다.
- 스캔 B(2026-12-11 08:55~08:56): `c42098c3bcb46650ed6c38e847461fdfaa0ae4c3`(`main`) + 같은 태그. 지금 커밋된 전부입니다.

이 문서에는 식별자의 값(홈 경로, 로그인 이름, 호스트 이름, 보드·ASIC id, 메인보드 모델, 작성자 이름·이메일)을 적지 않습니다. 경로는 `~/...`, 저장소 기준 경로, 또는 `$W/...`(`W=/tmp/claude-1000/s/582078103497/scratchpad/pub0`)로 적습니다.

## 요약

| 항목 | 결과 | 절 |
|---|---|---|
| 1 기준 태그 | 주석 태그 `port-baseline`이 `ab24d43`을 가리킵니다. 만들 때의 HEAD였고, 지금 HEAD `c42098c`는 1커밋 앞입니다(`README.md`만). 새 커밋과 태그는 로컬에만 있습니다. | 1 |
| 2 이전 작업 확인 | 15:01 삭제 직후의 재검색은 id 값을 찾지 않았습니다(LOG 1247줄). 16:24에 새로 읽은 목록으로 객체 461개 전체를 검색해 0건이라고 LOG가 적습니다(1279-1280줄). 그 검색의 출력은 저장소에 없습니다. 461은 커밋 `99a6da3`에서 닿는 객체 수와 같습니다. | 2 |
| 3 새 클론 전수 스캔 | 스캔 A, B 모두 가리는 대상 패턴 0건입니다. | 3 |
| 3.1 클론과 객체 수 | A: 592 = 592, B: 595 = 595(+3: 커밋, 트리, blob 각 1). 닿지 않는 객체 0. | 3.1, 3.10 |
| 3.3 검토받은 도구 | `--objects` A `0 of 592`, B `0 of 595`. `--tracked` 둘 다 `0 of 276`. 모두 `exit 0`, 검색어 17. 통과 조건을 만족합니다. | 3.3, 3.10 |
| 3.4 패턴별 수 (가리는 대상) | A, B 같음. 홈 경로, 로그인 이름, 호스트 이름, id 여덟 필드: 모든 곳에서 0건. 짧은 검색어(토큰 단위): blob 12개 30곳. 필드 이름 뒤 값: blob 7개 58곳, 목록의 값과 같은 것 없음. 대조 63/63, 37/37(두 번). | 3.4 |
| 3.5 신원 | 이름 1, 주소 1(공개 메일 서비스 주소). A 커밋 43개, B 44개와 태그가 한 신원. 커미터 이름 = `origin`의 소유자 이름. 이 이름(blob 40개 46곳)과 주소(blob 2개 2곳)가 파일 내용에도 있습니다. | 3.5 |
| 3.6 금지 경로·큰 blob | A, B 모두 금지 경로 0, 5 MB 넘는 blob 0, 이진 blob 0. | 3.6 |
| 3.7 참고 수 (가리지 않는 것) | A, B 같음. 메인보드 모델 blob 22개 22곳, PCI 주소 blob 111개 163곳, `bus_id` blob 123개 247곳. | 3.7 |
| 3.8 추가 참고 수 | A, B 같음. 토큰 형태 0, 개인 키 0, GPU UUID 0, MAC 0, 다른 홈 경로 0, 이메일 형태 5종. | 3.8 |
| 4 README 상태 절 | `c42098c`로 커밋(훅을 거침, `0 of 276 file(s) …`). 검증 1차: 막힘 0, 고칠 것 1, 참고 9. 그 뒤의 수정 셋은 2차 검증에서 재검증됐습니다(막힘 0, 고칠 것 0). | 4 |

## 1. 기준 태그

- 이름: `port-baseline`(주석 태그). 태그 객체: `f013c1e958a617a6860bdc76ecd469384fb71c4a`. 가리키는 커밋: `ab24d4344561a06ad1db4650eb0fe0df9e64d711`(`docs: P-5 profile tables, verification and summary script`).
- 태거 날짜: 2026-12-11 08:37:40 +0900. 조율 세션이 만들었고, 그때 HEAD가 이 커밋이었습니다(조율 세션의 기록). 08:39에 `git rev-parse HEAD`도 `ab24d43…`을 출력했습니다.
- HEAD와의 차이: 태그를 만들 때(08:37:40) 이 커밋이 HEAD였습니다. 지금 HEAD(`main`)는 `c42098c3bcb46650ed6c38e847461fdfaa0ae4c3`(2026-12-11 08:53:56 +0900, `docs: update README status with P-4 and P-5 results`)이고, 부모가 `ab24d43`이며 태그보다 1커밋 앞입니다(`git rev-list --count port-baseline..HEAD` = 1). 차이는 `README.md`뿐입니다(`git diff --stat port-baseline HEAD`: `README.md | 61 ++…`, `1 file changed, 59 insertions(+), 2 deletions(-)`). 로컬 `origin/main`은 아직 `ab24d43`(태그가 가리키는 커밋)입니다. 새 커밋과 태그는 모두 push하지 않았습니다.
- 메시지(글자 그대로, `$W/tag_message.txt`와 `cmp` 같음):

```
port-baseline: VGGT-Omega port on one p150a, state after P-5

- P-4 gate: provisional pass (user's judgement, 2026-12-08). Scene C (real_indoor) is not measured yet; the gate is confirmed when its PCC is in.
- P-5: latency tables for S = 1..4 on the default path (port/results/P-5.md).
- Default attention path: matmul (attn=matmul).
- tt-metal pin: 8b98410e730 (git describe: v0.78.0-dev20260820-25-g8b98410e730, 25 commits after tag v0.78.0-dev20260820).
- Upstream commits: facebookresearch/vggt-omega @48b23c8, changh95/tt-vggt @51e97e7.
```

- tt-metal: `git --no-optional-locks -C ~/tt-metal describe --tags --always 8b98410e730`의 출력은 `v0.78.0-dev20260820-25-g8b98410e730`입니다(조율 세션. 08:39~08:48 사이에 다시 돌려 같은 출력). 고정한 커밋은 사용자가 적은 태그 `v0.78.0-dev20260820`보다 25커밋 뒤입니다. 태그 메시지에 둘 다 적혀 있습니다.
- 태그는 로컬에만 있습니다. push하지 않았습니다. `git push <원격> main`은 태그를 보내지 않습니다(`port/PUBLISH_CHECK.md` 4절 1). GitHub 쪽은 확인하지 않았습니다.

## 2. 이전 작업 확인

질문: 가리기 전 이력의 백업을 지운 뒤 보드·ASIC id 재검색을 실제로 돌렸는가.

### 2.1 LOG의 글 (`port/LOG.md`, 2026-12-08)

- 삭제(15:01, 1245줄): "15:01에 조율 세션이 실행: `git update-ref -d refs/original/refs/heads/main`, `git reflog expire --expire=now --expire-unreachable=now --all`, `git gc --prune=now`."
- 삭제 직후의 재검색(1247줄): "**지운 뒤의 재검색은 계획대로 되지 않았습니다(조율 세션의 실수).** … 백업 쪽이 이미 없어서 id 값을 0개로 다시 모아 `terms.json`을 덮어썼습니다. 그래서 이어 돌린 `--all-objects`는 이름·홈 경로(0건), 필드 이름 검사(알려진 거짓 양성 8개뿐), `BOARD_ID_HIGH`의 토큰 표기(앞과 같은 우연 7 blob 13곳)만 찾았고, **id 값과 그 다른 표기는 지운 뒤에 다시 찾지 못했습니다**(종료 코드 0은 그 범위에서의 0입니다)."
- 같은 항목의 1248줄은 지우기 전 검색(1229-1230줄, `main`에서 닿는 객체 457개, id 값과 다른 표기 0건)에서 지운 뒤에도 값이 없다는 결론을 "추론"으로 적습니다. "지운 뒤에 직접 잰 것은 이름·홈 경로 0건과 객체 수·닿지 않는 객체 0개입니다."
- 보드에서 다시 읽기(1278줄): "**보드에서 id 읽기**(조율 세션, 16:23:28~16:23:31 …): `port/device/board_run.sh ids_20261208_162328 120 --logs port/results/board_ids --owner coordinator -- port/device/board_ids.py`. 종료 코드 0 …"
- 재검색(1279-1282줄): "**지금 저장소 전체 재검색**(조율 세션, 16:24, 새로 읽은 목록으로. 검색어 17개, 6자 미만이거나 0뿐이어서 찾지 않은 것 3개): 저장소의 모든 객체 461개(닿지 않는 객체 0): **0건**(홈 경로, 로그인 이름, 호스트 이름, 보드·ASIC id). 추적 파일의 작업 트리 246개: 0건. 색인 246개: 0건. 아직 추적하지 않은 새 파일과 이번 실행 폴더, 검토 문서 둘(11개 파일): 0건."
- 옛 값과의 비교(1283줄): "단, 옛 값과 새로 읽은 값이 같은지는 옛 값이 없어 견주지 못했습니다(필드별 개수와 길이는 같음: 7, 16, 5, 10, 10, 10)."

답(LOG의 글 기준): 삭제 직후(15:01)의 재검색은 id 값을 찾지 않았습니다. 16:24에, 16:23에 보드에서 새로 읽은 목록으로 저장소의 모든 객체 461개와 작업 트리, 색인을 검색했고 0건이라고 LOG가 적습니다. 옛 값과 새 값은 견주지 못했습니다.

### 2.2 LOG 밖의 근거

| 확인한 것 | 결과 |
|---|---|
| 16:23 실행 폴더 | `port/results/board_ids/ids_20261208_162328.log`, `_ttsmi.err`, `_ttsmi.json`, `_ttsmi_check.txt`(그리고 `events.log`)가 커밋 `56e4daf`(2026-12-08 17:15:39, `data: board id read run under the watchdog`)로 들어왔습니다. 실행 로그 2-9줄은 필드별 값의 개수와 길이입니다: `Hostname` 1×7, `board_id` 1×16, `BOARD_ID` 0, `BOARD_ID_HIGH` 1×5, `BOARD_ID_LOW` 1×10, `ASIC_ID` 0, `ASIC_ID_HIGH` 1×10, `ASIC_ID_LOW` 1×10. 2026-12-11 실행 로그(`ids_20261211_083621.log`) 2-9줄과 `cmp`로 같습니다. |
| LOG 항목을 더한 커밋 | 14:50, 15:00, 15:01 항목: `99a6da3`(2026-12-08 15:01:18). 15:28, 16:24, 17:16 항목: `86bf302`(2026-12-08 17:16:06). 1247줄의 실수 기록은 `99a6da3`의 `port/LOG.md`에 이미 있습니다. |
| 461이 맞는지 | `git rev-list --objects --no-object-names 99a6da3 \| wc -l` = 461, `62ec7a6` = 457. `99a6da3`이 더한 객체는 넷입니다(커밋 1, 트리 2(최상위, `port`), blob 1(`port/LOG.md`)). `99a6da3`(15:01:18)과 다음 커밋 `ad31bf6`(17:15:33) 사이에는 커밋이 없습니다. 16:24에 저장소의 객체가 `99a6da3`에서 닿는 것뿐이었다면 461과 맞습니다. 그때 다른 객체가 없었는지는 지금 확인할 수 없습니다. |
| 같은 무렵의 다른 기록 | `port/results/PUBLISH_tools_verify.md` 46줄(검증 에이전트, 16:00~16:22경)은 실제 저장소에서 4절 1을 돌려 "객체 수도 같았지만(461 = 461)"이라고 적습니다. 그때 클론의 도구는 옛 판이어서 id를 검사하지 않았다고 같은 줄이 적습니다. 214줄("보드 없이는 확인하지 못한 것" 절)은 "실제 목록이 생긴 뒤 저장소 전체(객체 461개)에서 거짓 양성이 없는지"를 확인하지 못한 것으로 적습니다. |
| 16:24 검색의 출력 | 저장소의 모든 커밋에 `0 of 461`, `461 object`라는 글이 없습니다(`git grep`). LOG에는 그 검색의 명령이 적혀 있지 않습니다. 그 검색의 결과는 LOG의 글(1279-1284줄)이 저장소 안의 유일한 기록입니다. |
| 검색어 수 17/3 | 2026-12-11 목록으로 클론의 도구를 돌린 출력도 `17 search term(s) checked; 3 term(s) … not checked`입니다(3.3). 2026-12-08의 목록과 값이 같은지는 알 수 없습니다(3.2, 옛 목록은 바뀜). |

### 2.3 LOG 글 안의 불일치

1. 1283줄은 "15:07 항목의 빈 곳(지운 뒤 id 값으로는 다시 찾지 못함)"이라고 적습니다. 15:07이라는 제목은 없습니다(제목은 15:00, 15:01). 내용은 15:01 항목의 1247줄과 맞습니다.
2. 1283줄은 "필드별 개수와 길이는 같음: 7, 16, 5, 10, 10, 10"이라고 숫자 여섯을 적습니다. 15:00 항목(1228줄)은 옛 목록에서 값이 있는 필드를 일곱으로 적고(`ASIC_ID` 1 포함), 1231줄은 `ASIC_ID`의 값을 "숫자가 아닌 빈 값 표시 낱말(4자)"이라고 적습니다. 16:23 목록에서 `ASIC_ID`는 0개입니다(1278줄). 15:00 항목에는 옛 값의 길이가 `BOARD_ID_HIGH`(5자 `0x` 표기, 1231줄) 말고는 적혀 있지 않습니다. 그래서 "같음"은 LOG의 글만으로는 확인할 수 없습니다.
3. 1286줄은 "지금까지 커밋은 하지 않았습니다"라고 적습니다. 15:01:18에 커밋 `99a6da3`이 있고, LOG에는 `99a6da3`이라는 글자가 없습니다(`grep -c` 0).
4. 조율 세션의 요약(삭제 직후에는 "이름과 홈 경로만" 찾음)과 LOG 1247줄의 차이: LOG는 이름·홈 경로 말고도 필드 이름 검사와 `BOARD_ID_HIGH`의 토큰 표기를 찾았다고 적습니다. id 값과 그 다른 표기를 찾지 않았다는 점은 같습니다.

## 3. 새 클론 전수 스캔

### 3.1 클론과 객체 수

- 클론: 08:39 KST, `git clone --no-local "$PWD" "$W/cloneA"`(모든 참조와 태그를 받음. `port/PUBLISH_CHECK.md` 4절 1의 `main`만 받는 방식과 다릅니다: 이번 지시가 모든 참조를 보라고 함). git 2.34.1.
- 클론의 참조: `refs/heads/main`, `refs/remotes/origin/HEAD`, `refs/remotes/origin/main` → `ab24d43…`(commit), `refs/tags/port-baseline` → `f013c1e…`(tag). HEAD = `refs/heads/main` = `ab24d43…`. 클론의 `origin`은 원래 저장소의 로컬 경로입니다(GitHub 아님).

| | 객체 | blob | tree | commit | tag |
|---|---|---|---|---|---|
| 클론 `cat-file --batch-all-objects --batch-check` | 592 | 338 | 210 | 43 | 1 |
| 실제 저장소 `rev-list --objects --all`(모든 참조에서 닿는 것) | 592 | 338 | 210 | 43 | 1 |
| 실제 저장소 `cat-file --batch-all-objects`(저장된 전부) | 592 | 338 | 210 | 43 | 1 |
| 스캔 B: 클론 `$W/cloneB` | 595 | 339 | 211 | 44 | 1 |
| 스캔 B: 실제 저장소 `rev-list --objects --all` | 595 | 339 | 211 | 44 | 1 |
| 스캔 B: 실제 저장소 저장된 전부 | 595 | 339 | 211 | 44 | 1 |

- 센 방법: 실제 저장소의 `git rev-list --objects --no-object-names --all`을 `git cat-file --batch-check='%(objecttype)'`에 넣어 종류별로 셌습니다. git 2.34.1의 `rev-list --objects --all`은 `refs/tags/port-baseline`이 가리키는 주석 태그 객체를 목록에 넣었습니다(tag 1). 그래서 따로 더하지 않았습니다.
- 클론: 팩 1개, loose 0, `git fsck --unreachable --no-reflogs` 출력 0줄(닿지 않는 객체 0).
- 실제 저장소에 있고 클론에 없는 것(읽기만 함): reflog 37줄(`HEAD` 18, `refs/heads/main` 18, `refs/remotes/origin/main` 1), 닿지 않는 객체 0(`git fsck --unreachable --no-reflogs` 출력 0줄), stash 없음, `refs/original` 0, notes 0, 추적하지 않는 파일과 무시되는 파일, 색인.
- 스캔 B(08:55, `git clone --no-local "$PWD" "$W/cloneB"`): 클론의 `refs/heads/main`, `refs/remotes/origin/HEAD`, `refs/remotes/origin/main` → `c42098c…`(클론의 `origin`은 원래 저장소이고 그 `main`이 `c42098c`), `refs/tags/port-baseline` → `f013c1e…`. HEAD = `refs/heads/main` = `c42098c…`. 팩 1개, loose 0, `fsck --unreachable` 출력 0줄. 실제 저장소의 `refs/remotes/origin/main`(`ab24d43`)은 클론 B에 참조로는 없고, `c42098c`의 부모로 들어 있습니다. 스캔 B 때 실제 저장소: reflog 39줄(`HEAD` 19, `refs/heads/main` 19, `refs/remotes/origin/main` 1), 닿지 않는 객체 0, stash 없음, `refs/original` 0, notes 0. `main`에서만 닿는 객체는 594개(태그 객체 제외)입니다.
- GitHub 쪽에는 접속하지 않았습니다(`fetch`, `ls-remote`, `gh` 없음). "GitHub에 있는 것"은 로컬 참조 `origin/main`(`ab24d43…`)으로 읽었습니다.

### 3.2 식별자 목록

- 2026-12-11 08:36:21~08:36:23에 조율 세션이 사용자의 지시대로 감시 스크립트를 거쳐 `tt-smi -s`에서 다시 읽었습니다: `port/device/board_run.sh ids_20261211_083621 120 --wait 30 --logs port/results/board_ids --owner coordinator -- port/device/board_ids.py`. 종료 코드 0, 2초, 잠금 해제, 멈춤·리셋 없음(조율 세션의 기록).
- 위치: `~/.config/tt-vggt-omega/board_ids.json`(저장소 밖, 파일 600, 폴더 700, 352 B). 여덟 필드의 값이 들어 있습니다. 필드별 값의 개수와 길이: `Hostname` 1×7, `board_id` 1×16, `BOARD_ID` 0, `BOARD_ID_HIGH` 1×5, `BOARD_ID_LOW` 1×10, `ASIC_ID` 0, `ASIC_ID_HIGH` 1×10, `ASIC_ID_LOW` 1×10(실행 로그 2-9줄). 2026-12-08 목록과 값이 같은지는 견주지 않았습니다(옛 목록은 바뀜).
- 이 점검은 목록 파일을 출력하지 않았습니다. 스크립트가 메모리로만 읽습니다.
- 스캔할 때 읽는 것(파일에 없음): 홈 경로(`$HOME`와 그 실제 경로, 이 기기에서는 1개), 로그인 이름(uid의 passwd 이름 = `id -un`), 호스트 이름(`hostname`, 점이 없어 1개), 메인보드 모델(`/sys/class/dmi/id/board_name`. `product_name`은 더해지지 않았습니다: 같거나 5자 이하이거나 읽을 수 없음. 어느 쪽인지는 출력하지 않음).
- 이 스크립트가 만든 id 검색어: 부분 문자열 20개, 토큰으로만 센 것 3개(필드별: `Hostname` 1, `board_id` 5, `BOARD_ID` 3(상위·하위 결합), `BOARD_ID_HIGH` 2 + 토큰 3, `BOARD_ID_LOW` 3, `ASIC_ID` 3(결합), `ASIC_ID_HIGH` 3, `ASIC_ID_LOW` 3). 도구의 검색어 17개는 모두 이 20개 안에 있습니다(메모리 안에서 집합 비교, 출력은 yes/no와 개수뿐). 더 많은 3개는 `Hostname`(도구는 호스트 이름으로 찾음)과 `BOARD_ID_HIGH`의 8자리 0 채움 표기 둘입니다(추론: 개수에서).

### 3.3 명령 (실행한 그대로)

A1, 클론과 객체 수(저장소 최상위에서):

```sh
cd ~/tt-vggt-omega
W=/tmp/claude-1000/s/582078103497/scratchpad/pub0
git status --short
git for-each-ref
git rev-parse HEAD
git clone --no-local "$PWD" "$W/cloneA"
C="$W/cloneA"
git -C "$C" for-each-ref
git -C "$C" rev-parse HEAD; git -C "$C" symbolic-ref HEAD
git -C "$C" cat-file --batch-all-objects --batch-check | wc -l
git -C "$C" cat-file --batch-all-objects --batch-check | awk '{print $2}' | sort | uniq -c
git -C "$C" fsck --unreachable --no-reflogs 2>&1 | wc -l
git -C "$C" count-objects -v
# 실제 저장소, 읽기만
git rev-list --objects --no-object-names --all | wc -l
git rev-list --objects --no-object-names --all | git cat-file --batch-check='%(objecttype)' | sort | uniq -c
git for-each-ref --format='%(objecttype) %(objectname)' | awk '$1=="tag"' | wc -l
git cat-file --batch-all-objects --batch-check | wc -l
git cat-file --batch-all-objects --batch-check | awk '{print $2}' | sort | uniq -c
git reflog --all | wc -l
for f in $(find .git/logs -type f); do printf '  %s %s\n' "$(wc -l < "$f")" "$f"; done
git fsck --unreachable --no-reflogs 2>&1 | wc -l
git rev-parse -q --verify refs/stash || echo "no refs/stash"
git for-each-ref refs/original | wc -l
git for-each-ref refs/notes | wc -l
git --version
```

A2, 검토받은 도구(클론 안의 사본):

```sh
(cd "$W/cloneA" && python3 port/device/redact_paths.py --check --objects); echo "exit $?"
(cd "$W/cloneA" && python3 port/device/redact_paths.py --check --tracked); echo "exit $?"
```

출력(글자 그대로):

```
note: board ids: 17 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked
0 of 592 object(s) name the home path, login, host or a board id
exit 0
note: board ids: 17 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked
0 of 276 file(s) name the home path, login, host or a board id
exit 0
```

통과 조건(`port/PUBLISH_CHECK.md` 4절 2): 두 명령 모두 마지막 줄 `0 of N …`과 `exit 0`: 예. `--objects`의 `N`(592) = 클론의 객체 수(592), 0 아님: 예. 두 명령 모두 `note: board ids: 17 search term(s) checked`(0 아님): 예. 276은 `HEAD`의 추적 파일 수입니다(`git ls-tree -r HEAD --name-only | wc -l` = 276).

A3-A5, 대조와 독립 스캔(스크립트 전문은 부록):

```sh
sh "$W/pub0_control.sh" "$W" > "$W/control_A.out"; echo "exit $?"
python3 -I "$W/pub0_scan.py" "$W/cloneA" --origin-repo "$HOME/tt-vggt-omega" --identities-out "$W/identities.txt" > "$W/scanA.out"; echo "exit $?"
du -sb "$W/cloneA/.git"; du -sh "$W/cloneA/.git"
```

종료 코드: 대조 `exit 0`(대조 저장소에서 스캔은 `exit 1`, 심은 값이 걸려야 하므로 기대대로), 스캔 `exit 0`. 출력 파일 `$W/scanA.out`(194줄)에는 값이 없습니다: 같은 셸에서 홈 경로·로그인 이름·호스트 이름을 메모리로 읽어 세어 0건, 클론의 도구 `--check`로 `0 of 1 file(s)`, `exit 0`.

그 밖에 돌린 확인 명령(2절, 3.2, 결정 목록의 근거. 저장소에서는 읽기만):

```sh
git for-each-ref --format='%(objectname) %(objecttype) -> %(*objectname) %(*objecttype) | tagger date %(taggerdate:iso)' refs/tags/port-baseline
git for-each-ref --format='%(contents)' refs/tags/port-baseline
git for-each-ref --format='%(contents)' refs/tags/port-baseline | head -c -1 | cmp - "$W/tag_message.txt" && echo yes
git --no-optional-locks -C ~/tt-metal describe --tags --always 8b98410e730
git ls-tree -r --name-only HEAD port/results/board_ids/
git log --all --format='%h %ad %s' --date=format:'%Y-%m-%d %H:%M:%S' --diff-filter=A -- 'port/results/board_ids/ids_20261208_162328*'
git log --all --reverse --format='%h %ad' --date=format:'%m-%d %H:%M' -S'### 16:24 16쌍' -- port/LOG.md   # 여섯 제목마다
for c in 62ec7a6 99a6da3 ad31bf6 bd02433 56e4daf; do git rev-list --objects --no-object-names $c | wc -l; done
git rev-list --objects 99a6da3 --not 62ec7a6
git grep -l -E '0 of 461|461 object' $(git rev-list --all) -- .
git grep -n -w '461' HEAD -- port/results/PUBLISH_tools_verify.md port/LOG.md
grep -n '^### .*15:0' port/LOG.md; grep -n '15:07' port/LOG.md; grep -c '99a6da3' port/LOG.md
for c in 99a6da3 86bf302 HEAD; do git show $c:port/LOG.md | grep -c -E '지운 뒤의 재검색은 계획대로|15:07 항목의 빈 곳'; done
cmp <(sed -n '2,9p' port/results/board_ids/ids_20261208_162328.log) <(sed -n '2,9p' port/results/board_ids/ids_20261211_083621.log) && echo identical
git ls-tree -r HEAD --name-only | grep -c ''
git ls-files | grep -E '^probe/'; git check-ignore -q probe/REPORT.md; echo $?
git grep -l -E 'probe/REPORT\.md|probe/reuse_table\.md' HEAD -- .
git --no-optional-locks status --porcelain --untracked-files=all
git --no-optional-locks status --porcelain --untracked-files=all -- probe | awk '{print $2}' | xargs -d '\n' du -cb | tail -1
test -e vggt-omega/.git && echo yes
```

- 2026-12-08 실행 로그의 2-9줄은 메인보드 모델을 가린 채로 정해진 낱말(`board_ids`, `value`, `length` 등)이 든 줄만 출력해 읽었습니다.
- 3.2의 검색어 집합 비교: 클론의 `redact_paths.py`의 `load_board_ids`, `id_terms`와 `pub0_scan.py`의 `load_ids`, `field_forms`, `is_searched`를 메모리에서 불러 두 집합의 크기와 포함 관계(yes/no)만 출력했습니다(`python3 -I`, 출력: `tool terms 17 skipped 3 | scan terms 20 | tool terms all in scan terms: yes | scan-only terms 3`).
- 3.5와 3.8의 파일 위치(`P-0_verify.md` 등)는 커밋 이름·주소를 `<commit name>`, `<commit e-mail>`로 바꾼 줄만 출력하는 일회용 스크립트로 확인했고, 같은 수를 지금은 `pub0_scan.py`의 "identity … in contents" 줄이 냅니다.

스캔 B의 명령과 출력은 3.10에 있습니다.

### 3.4 패턴별 수 (가리는 대상, 0이어야 함)

칸은 "걸린 객체 수 / 나온 횟수"입니다. 곳: `blob` 파일 내용, `tree_name` 트리 항목 이름(경로), `commit_ident` 커밋의 author·committer 줄, `commit_hdr` 그 밖의 커밋 머리 줄, `commit_msg` 커밋 메시지, `tag_tagger` 태그의 tagger 줄, `tag_hdr` 태그의 object·type·tag 줄, `tag_msg` 태그 메시지, `ref_name` 참조 이름(6개: `for-each-ref`의 이름과 심볼릭 대상, `HEAD`의 대상). 객체 592개를 모두 읽었습니다(blob 338, commit 43, tag 1, tree 210).

| 패턴 | 검색 방식 | 검색어 | blob | tree_name | commit_ident | commit_hdr | commit_msg | tag_tagger | tag_hdr | tag_msg | ref_name |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `home_path` | 글자 그대로, 대소문자 구분 | 1 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| `login_name/word` | 낱말 단위, 대소문자 무시 | 1 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| `login_name/substring` | 부분 문자열, 대소문자 무시 | 1 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| `host_name/word` | 낱말 단위(첫 마디 포함) | 1 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| `host_name/substring` | 부분 문자열 | 1 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| `id.Hostname` | 부분 문자열, 대소문자 무시 | 1 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| `id.board_id` | 〃 | 5 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| `id.BOARD_ID`(값 0개, 상위·하위 결합) | 〃 | 3 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| `id.BOARD_ID_HIGH` | 〃 | 2 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| `id.BOARD_ID_LOW` | 〃 | 3 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| `id.ASIC_ID`(값 0개, 상위·하위 결합) | 〃 | 3 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| `id.ASIC_ID_HIGH` | 〃 | 3 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| `id.ASIC_ID_LOW` | 〃 | 3 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |

짧은 검색어(short term, coincidences expected). 6자 미만이거나 0뿐인 검색어는 부분 문자열로 찾지 않고 앞뒤에 영문자·숫자·`_`가 없는 토큰으로만 셌습니다. 해당하는 것은 `BOARD_ID_HIGH`의 3개뿐입니다(다른 필드는 0개).

| 패턴 | 검색어 | 결과 | 걸린 blob(경로, 그 blob이 든 커밋 수) |
|---|---|---|---|
| `id.BOARD_ID_HIGH/short` | 3 | blob 12개 30곳, 다른 곳 0 | `port/results/P-2_device/p2_r3_agg.json`(36), `port/results/P-3.md` 세 판(31, 2, 1), `port/results/P-4.md` 세 판(10, 8, 1), `port/results/P-4_device/p4_e4_syn_real.json`(20), `port/results/P-4_device/p4_e4_syn_real.log`(20), `port/results/P-5.md`(1), `port/results/P-5_tools_verify_report.md`(2), `port/results/P-5_verify_a.md`(1) |

스캔 B: 같은 blob 12개 30곳입니다(새 `README.md` blob에는 없음).

2026-12-08(LOG 1231줄)에는 blob 7개 13곳이었습니다. 이번에는 그 뒤에 생긴 판(`P-4.md` 두 판, P-5 문서 셋)이 더해졌습니다. 이번 점검은 걸린 곳이 측정값의 일부인지 판정하지 않았습니다.

`id_field_with_value`(여덟 필드 이름 가운데 하나 뒤에 `:`나 `=`와 따옴표로 묶인 값이 오고, 그 값이 `"REDACTED"`가 아닌 곳): blob 7개 58곳, 다른 곳 0. 모두 목록의 값(그 표기 포함)과 같지 않습니다(스크립트의 판정, 출력은 yes/no뿐).

| blob | 경로 | 곳 | 목록의 값 | 든 커밋 수 |
|---|---|---|---|---|
| `a5ebfcfb83f3` | `models/tests/test_board_ids.py` | 14 | 아니오 | 16 |
| `09c53325f644` | `models/tests/test_board_run_host.py` | 9 | 아니오 | 29 |
| `8e22c992b97c` | `models/tests/test_board_run_host.py`(옛 판) | 9 | 아니오 | 3 |
| `4f34da81af2c` | `models/tests/test_redact_ttsmi.py` | 11 | 아니오 | 32 |
| `d063ecabcf4c` | `models/tests/test_run_stage1_host.py` | 8 | 아니오 | 32 |
| `0743415f12ec` | `models/tests/test_ttsmi_check.py` | 3 | 아니오 | 37 |
| `46568310e2f5` | `port/results/PUBLISH_tools_verify.md` | 4 | 아니오 | 16 |

스캔 B: 같은 blob 7개 58곳입니다. 위 표의 가리는 대상 패턴도 스캔 B에서 모든 칸이 0/0입니다(객체 595개).

2026-12-08(LOG 1232줄)의 목록(blob 8개 58곳)과 다릅니다: 이번에는 `test_board_ids.py`와 `PUBLISH_tools_verify.md`가 걸리고 `test_redact_paths.py`, `port/device/redact_ttsmi.py`는 걸리지 않습니다. 이번 패턴은 따옴표로 묶인 값이 필드 이름 바로 뒤에 오는 경우만 봅니다(부록의 `FIELD_RE`). 그때의 패턴은 저장소에 없어 견주지 못했습니다.

대조(0이 뜻을 갖게 하려고):

- 메모리 안: 실제 검색어 하나하나를 합성 바이트열에 넣어 그 검색어의 패턴으로 찾았습니다. 대소문자를 무시하는 패턴은 대문자 표기도 넣었습니다. 출력: `matcher control: 63 of 63 terms found`. 필드 이름 뒤 값: `matcher control (id_field_with_value): 6 of 6 list values judged real; REDACTED counted: no`.
- 가짜 값 저장소: `$W/control`에 `git init`으로 만들고 가짜 목록·가짜 홈 경로·로그인 이름·호스트 이름·메인보드 이름을 blob, 파일 이름, 커밋 메시지, 작성자·커미터 필드, 태그(태거, 태그 이름, 메시지), 참조 이름에 심었습니다(`$W/pub0_control.sh`, 부록). 기대한 (패턴, 곳) 37쌍이 모두 걸렸습니다: `control: 37 of 37 expected (pattern, place) hits found`. 끝난 뒤 `$W/control`을 지웠습니다. 실제 값은 디스크에 쓰지 않았습니다. 스캔 B 전에 대조를 다시 돌려 같은 결과(63/63, 6/6, 37/37)를 받았습니다(`$W/control_B.out`).

### 3.5 신원

`git log --all`(커밋 43개)의 작성자·커미터와 `refs/tags`의 태거(태그 1개)입니다. 값은 저장소 밖의 `$W/identities.txt`(권한 600)에만 있고, 사용자에게 따로 보입니다.

- 서로 다른 이름 1개, 이메일 주소 1개, (이름, 주소) 쌍 1개. `git log`의 신원과 커밋 객체의 머리 줄을 직접 읽은 신원이 같습니다.
- 주소의 종류: 공개 메일 서비스의 주소입니다(`users.noreply.github.com` 주소가 아님, 기기 고유의 `이름@호스트` 형태가 아님). 작성자 43커밋, 커미터 43커밋, 태그 1.
- 이름이나 주소의 로컬 부분이 로그인 이름과 같음: 아니오.
- 호스트 이름이 들어 있음: 아니오.
- 모든 커밋과 태그가 한 신원(작성자 = 커미터 = 태거): 예.
- 커미터 이름이 `origin` URL의 소유자 부분과 같음: 예(대소문자까지). `origin` URL은 실제 저장소의 설정에서 스크립트가 읽었고 출력하지 않았습니다.
- 커밋 날짜의 시간대: `+0900`만(작성 43, 커밋 43), 태그 `+0900`.
- 스캔 B: 커밋 44개(작성자 44, 커미터 44), 태그 1. 같은 한 신원이고 위의 판정은 모두 같습니다. 시간대 `+0900`만(88), 태그 `+0900`. 값은 `$W/identities_B.txt`(권한 600)에 있습니다.

#### 3.5.1 파일 내용 속의 신원 문자열 (조율 세션의 추가 항목, 가리는 규칙 밖)

- 커밋 이름(= `origin` URL의 소유자 부분)이 blob 내용에 있습니다(낱말 단위, 대소문자 무시). 이력 전체에서 blob 40개 46곳: `port/LOG.md` 34판(각 1곳), `port/results/P-0.md` 4판(각 2곳), `port/results/P-0_verify.md` 2판(각 2곳). HEAD에서는 `port/LOG.md` 40줄, `port/results/P-0.md` 350줄, `port/results/P-0_verify.md` 130, 164줄입니다. 모두 `~/tt-vggt`의 origin을 `<이름>/tt-vggt`로 적은 곳입니다.
- 커밋 이메일 주소가 `port/results/P-0_verify.md`에 있습니다. blob 2개(HEAD의 판과 옛 판 1개) 각 1곳, HEAD에서는 165줄("N-12. 커밋 작성자 메일(…)이 커밋 메타데이터에 들어 있습니다")입니다.
- 커밋 메시지, 태그 메시지, 트리 이름, 참조 이름에는 0입니다. 스캔 A와 B의 수가 같습니다(새 `README.md` blob에는 없음).

### 3.6 금지 경로와 큰 blob

모든 참조의 모든 커밋(43개)의 트리에 있는 경로(`ls-tree -r -t`, 최상위 트리 포함)와 `git rev-list --all --objects`의 경로(253개, 모두 커밋 트리 안에 있음)를 합친 서로 다른 경로 293개를 봤습니다.

쓴 목록(조율 세션이 `port/CONTEX.md` 3절, `port/PUBLISH_CHECK.md` 1절, `.gitignore`에서 읽은 것): `weights/`, `.venv-gpu/`, `golden/`, `probe/ref/*.pt`, `probe/device/*.pt`, `probe/ref/t5_inputs/`, `port/BOARD.lock`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `generated/`, `port/profile/`; 어디에 있든 확장자 `.pt`, `.pth`, `.ckpt`, `.safetensors`, `.npy`, `.npz`, `.bin`, `.onnx`, `.h5`, `.tracy`; 자격 증명 같은 이름 `.env`, `.netrc`, `.git-credentials`, `id_rsa*`, `id_ed25519*`, `*.pem`, `*.key`, `credentials*`, `token*`; 편집기·OS 파일 `.vscode/`, `.idea/`, `.DS_Store`; 상류 소스 폴더 `vggt-omega/`.

- 결과: 모든 패턴 0건(부록 스크립트의 규칙 35개). 첫 실행에서는 스크립트에 `*.pyc` 규칙이 빠져 있어 더한 뒤 대조와 스캔을 다시 돌렸습니다. 다른 수는 바뀌지 않았습니다.
- 5,242,880 B(5 × 1024 × 1024)보다 큰 blob: 0개. 5,000,000 B보다 큰 blob: 0개.
- 가장 큰 blob 다섯: 243,445 B, 238,531 B, 236,496 B, 234,113 B, 231,594 B. 모두 `port/LOG.md`의 판입니다.
- blob 338개, 압축 전 크기 합 11,038,732 B. 클론의 `.git`: 1,285,409 B(`du -sb`), 1.4M(`du -sh`). 스크립트가 센 파일 크기 합은 1,215,777 B입니다(폴더 크기를 빼고 셈).
- 스캔 B: 경로 293개(같음), 금지 경로 0, 5 MB 넘는 blob 0(두 기준 모두), 가장 큰 다섯 같음, blob 339개 합 11,045,996 B(+7,264 = 새 `README.md` blob의 크기), `.git` 1,287,363 B(`du -sb`), 1.4M(`du -sh`), 파일 크기 합 1,217,731 B, 이진 blob 0개.
- 이진 blob(앞 8000바이트에 NUL): 0개. 이진 blob이 있었다면 바이트로 검색하지만 그 안의 압축·인코딩된 내용은 들여다보지 않습니다.

### 3.7 참고 수: 가리지 않는 두 항목

사용자 결정(2026-12-08, `port/PUBLISH_CHECK.md` 1절)으로 가리지 않는 것입니다. 수만 적습니다.

| 패턴 | 결과(모두 blob, 다른 곳 0) |
|---|---|
| `motherboard_model`(`board_name`의 글, 대소문자 무시) | blob 22개 22곳 |
| `pci_bus_address`(`dddd:bb:dd.f`) | blob 111개 163곳 |
| `bus_id_key`(키 이름 `bus_id`) | blob 123개 247곳 |

스캔 B: 같은 수입니다(새 `README.md` blob에는 없음).

### 3.8 추가 참고 수 (조율 세션의 추가 항목, 사용자가 묻지 않음)

| 패턴 | 결과 |
|---|---|
| `token_like`(`ghp_`, `gho_`, `github_pat_`, `hf_` + 30자 이상, `sk-` + 20자 이상, `AKIA` + 16, `xox?-`) | 모두 0 |
| `private_key_block` | 0 |
| `gpu_uuid` | 0 |
| `mac_address` | 0 |
| `email_like`(blob, 커밋·태그 메시지) | blob에서 10곳, 서로 다른 주소 5개: 공개 메일 서비스 1(3.5의 커밋 주소와 같음, `port/results/P-0_verify.md`), 예약된 예시 도메인 4. 메시지에서는 0. |
| `other_home_path`(`/home/<이름>/`, `/Users/<이름>/`, 로그인 이름이 아닌 것) | 0곳, 이름 0개 |

`email_like`의 값은 `$W/identities.txt`, `$W/identities_B.txt`에만 있습니다. 스캔 B: 표의 모든 수가 같습니다.

### 3.9 이 스캔이 찾지 못하는 것과 보지 않은 것

찾지 못하는 것(`port/PUBLISH_CHECK.md` 4절 5와 같음):

- base64 같은 인코딩, 압축된 내용. JSON 이스케이프(`0` 등)나 UTF-16으로 쓰인 값.
- 바이트 순서를 뒤집은 16진 표기, 구분자로 끊긴 값, 이진으로 묶인 값.
- 6자보다 짧은 검색어와 0으로만 된 검색어(여기서는 토큰으로만 셌고, 우연한 일치와 가려지지 않음).
- 목록에 없는 값(다른 보드의 id, 목록을 만든 뒤 바뀐 호스트 이름, 예전의 호스트 이름).
- push 밖에서 올리는 것.

이 스크립트에 고유한 한계:

- 홈 경로는 `$HOME`과 그 실제 경로를 글자 그대로(대소문자 구분) 찾습니다. `~`나 다른 표기는 찾지 않습니다.
- `id_field_with_value`는 필드 이름 바로 뒤에 `:`/`=`와 따옴표로 묶인 값이 오는 경우만 셉니다.
- `email_like`, `token_like`, `mac_address`, `pci_bus_address`, `gpu_uuid`는 부록의 정규식이 잡는 형태만 셉니다. `token_like`는 정해진 일곱 형태뿐입니다.
- 짧은 검색어와 `id_field_with_value`에 걸린 곳의 내용은 판정하지 않았습니다(`id_field_with_value`는 목록 값과 같은지만 판정).

보지 않은 것:

- GitHub 쪽 자체: 비공개 저장소에 실제로 올라간 참조와 객체, 태그가 올라갔는지, 이슈·PR의 글, 저장소 설명, 위키, 릴리스, Actions 기록. 네트워크 원격에 접속하지 않았습니다.
- 작업 트리의 추적하지 않는 파일과 무시되는 파일(`.vscode/`, `probe/`, `vggt-omega/`, `port/results/board_ids/ids_20261211_083621*`, 수정 상태의 `port/results/board_ids/events.log`, `port/results/PUB-0_verify.md`, 이 문서). 이 가운데 `PUB-0_verify.md`, 실행 파일 넷, `events.log`는 08:56에 `python3 port/device/redact_paths.py --check`로 따로 봤습니다: `0 of 6 file(s) …`, `exit 0`(검색어 17). `PUB-0_verify.md`는 그 뒤에도 바뀔 수 있습니다(2차 검증 중). 이 문서의 검사는 끝에 적습니다(검증 절).
- `.git` 안의 객체가 아닌 파일(설정, reflog 등). 클론의 `.git/config`에는 원래 저장소의 로컬 경로가 `origin` URL로 들어 있습니다. 이것은 push되지 않습니다.

### 3.10 스캔 B와 A의 차이

명령(실행한 그대로, 저장소 최상위에서):

```sh
cd ~/tt-vggt-omega
W=/tmp/claude-1000/s/582078103497/scratchpad/pub0
git for-each-ref; git rev-parse HEAD; git --no-optional-locks status --short
git clone --no-local "$PWD" "$W/cloneB"
C="$W/cloneB"
git -C "$C" for-each-ref
git -C "$C" rev-parse HEAD; git -C "$C" symbolic-ref HEAD
git -C "$C" cat-file --batch-all-objects --batch-check | wc -l
git -C "$C" cat-file --batch-all-objects --batch-check | awk '{print $2}' | sort | uniq -c
git -C "$C" fsck --unreachable --no-reflogs 2>&1 | wc -l
git -C "$C" count-objects -v | grep -E 'count|in-pack|packs'
git rev-list --objects --no-object-names --all | wc -l
git rev-list --objects --no-object-names --all | git cat-file --batch-check='%(objecttype)' | sort | uniq -c
git cat-file --batch-all-objects --batch-check | wc -l
git cat-file --batch-all-objects --batch-check | awk '{print $2}' | sort | uniq -c
git reflog --all | wc -l; for f in $(find .git/logs -type f); do printf '  %s %s\n' "$(wc -l < "$f")" "$f"; done
git fsck --unreachable --no-reflogs 2>&1 | wc -l
git rev-parse -q --verify refs/stash || echo "no refs/stash"
git for-each-ref refs/original | wc -l; git for-each-ref refs/notes | wc -l
(cd "$W/cloneB" && python3 port/device/redact_paths.py --check --objects); echo "exit $?"
(cd "$W/cloneB" && python3 port/device/redact_paths.py --check --tracked); echo "exit $?"
rm -rf "$W/control"; sh "$W/pub0_control.sh" "$W" > "$W/control_B.out"; echo "control exit $?"
python3 -I "$W/pub0_scan.py" "$W/cloneB" --origin-repo "$HOME/tt-vggt-omega" --identities-out "$W/identities_B.txt" > "$W/scanB.out"; echo "scan exit $?"
du -sb "$W/cloneB/.git"; du -sh "$W/cloneB/.git"
diff "$W/scanA.out" "$W/scanB.out"
git rev-parse c42098c^
git rev-list --objects --no-object-names main | wc -l
git rev-list --objects --no-object-names c42098c --not ab24d43 | git cat-file --batch-check='%(objecttype)' | sort | uniq -c
git cat-file -s c42098c:README.md
```

검토받은 도구의 출력(클론 B 안의 사본, 글자 그대로):

```
note: board ids: 17 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked
0 of 595 object(s) name the home path, login, host or a board id
exit 0
note: board ids: 17 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked
0 of 276 file(s) name the home path, login, host or a board id
exit 0
```

통과 조건(`port/PUBLISH_CHECK.md` 4절 2): 마지막 줄 `0 of N …`과 `exit 0`: 예. `--objects`의 `N`(595) = 클론 B의 객체 수(595): 예. 검색어 줄 `17`: 예. 대조 `control exit 0`, 스캔 `scan exit 0`. `$W/scanB.out`에는 값이 없습니다(같은 셸의 메모리 검사 0건, 도구 `--check` `0 of 1 file(s)`, `exit 0`).

| 수 | 스캔 A | 스캔 B | 차이 |
|---|---|---|---|
| 클론의 객체 | 592 | 595 | +3 |
| blob / tree / commit / tag | 338 / 210 / 43 / 1 | 339 / 211 / 44 / 1 | +1 / +1 / +1 / 0 |
| 실제 저장소, 모든 참조에서 닿는 객체 | 592 | 595 | +3 |
| `c42098c`에서 닿고 `ab24d43`에서 닿지 않는 객체 | | blob 1, tree 1, commit 1 | |
| 참조 이름 | 6 | 6 | 0 |
| 실제 저장소 reflog 줄 | 37 | 39 | +2(`HEAD` 1, `refs/heads/main` 1) |
| `--objects` / `--tracked`의 N | 592 / 276 | 595 / 276 | +3 / 0 |
| 가리는 대상 패턴(13행 × 9곳) | 모두 0/0 | 모두 0/0 | 0 |
| `id.BOARD_ID_HIGH/short` | 12/30 | 12/30 | 0 |
| `id_field_with_value` | 7/58 | 7/58 | 0 |
| `motherboard_model` / `pci_bus_address` / `bus_id_key` | 22/22, 111/163, 123/247 | 같음 | 0 |
| `token_like`, `private_key_block`, `gpu_uuid`, `mac_address`, `other_home_path` | 0 | 0 | 0 |
| `email_like` | 10곳, 5종 | 10곳, 5종 | 0 |
| 신원: 이름 / 주소 / 쌍 | 1 / 1 / 1 | 1 / 1 / 1 | 0 |
| 커밋(작성자, 커미터) | 43, 43 | 44, 44 | +1 |
| 시간대 `+0900`(커밋 날짜 칸) | 86 | 88 | +2 |
| 내용 속 커밋 이름 / 주소 | 40/46, 2/2 | 같음 | 0 |
| 서로 다른 경로 / `rev-list` 경로 | 293 / 253 | 293 / 253 | 0 |
| 금지 경로, 5 MB 넘는 blob, 이진 blob | 0, 0, 0 | 0, 0, 0 | 0 |
| blob 크기 합 (B) | 11,038,732 | 11,045,996 | +7,264(새 `README.md` blob, 옛 판 3,272 B) |
| `.git` `du -sb` / 파일 크기 합 (B) | 1,285,409 / 1,215,777 | 1,287,363 / 1,217,731 | +1,954 / +1,954 |
| 대조(메모리 / 필드 / 가짜 저장소) | 63/63, 6/6, 37/37 | 63/63, 6/6, 37/37 | 0 |

`diff "$W/scanA.out" "$W/scanB.out"`의 나머지 줄은 걸린 blob마다 "든 커밋 수"가 1씩 늘어난 것(그 blob을 새 커밋 `c42098c`도 담음)과, 신원 문자열 목록에서 한 줄의 순서가 바뀐 것(정렬 키에 커밋 목록이 들어 있음)입니다. `$W/identities.txt`와 `$W/identities_B.txt`는 둘째 줄(클론 이름)과 커밋 수만 다릅니다.

## 4. README 상태 절

- 커밋: `c42098c3bcb46650ed6c38e847461fdfaa0ae4c3`, `docs: update README status with P-4 and P-5 results`, 2026-12-11 08:53:56 +0900. 파일 1개, 59줄 더함, 2줄 뺌. pre-commit 훅을 거쳤고(우회 없음) 훅 출력은 `0 of 276 file(s) …`입니다(조율 세션의 기록). push하지 않았습니다.
- `git diff port-baseline HEAD -- README.md`(글자 그대로):

```diff
diff --git a/README.md b/README.md
index 0199445..b29fd69 100644
--- a/README.md
+++ b/README.md
@@ -12,8 +12,65 @@ The port targets one input shape, 336×512 (height × width), with 1 to 4 frames
 
 ## Status
 
-Porting is in progress, at the preparation stage.
-There are no device results yet.
+The integration task (P-4) and the profile-data task (P-5) of the porting stage were run on one p150a on 2026-12-08.
+The P-4 gate, the required PCC line of `port/CONTEX.md` section 5, is a provisional pass by the project owner's judgement of 2026-12-08.
+The gate is confirmed when the PCC of scene C (`real_indoor`) is in.
+
+### Accuracy (PCC)
+
+`pcc64` is the Pearson correlation coefficient computed in float64 (`models/demos/vggt_omega/metrics.py`) between a port output and the fp32 torch reference output.
+The required line is `pcc64` ≥ 0.99 for each of the four outputs `pose_enc`, `depth`, `depth_conf` and `camera_and_register_tokens`.
+The table gives, per S, the minimum `pcc64` over the four outputs and the output it comes from (default path, P-4 run e3).
+
+| S (frames) | Synthetic input | Real input (`desert_road`) |
+| --- | --- | --- |
+| 1 | 0.99945669 (`depth_conf`) | 0.99958599 (`depth`) |
+| 2 | 0.99817776 (`depth_conf`) | 0.99966593 (`depth`) |
+| 3 | 0.99834076 (`depth_conf`) | 0.99958384 (`depth`) |
+| 4 | 0.99846684 (`depth_conf`) | 0.99956702 (`depth`) |
+
+All 40 values of run e3 (4 outputs × 10 cases) are ≥ 0.99.
+The ten cases include a second real scene, `real_tabletop`, whose reference exists for S = 1 and 2 only; its minimums are 0.99973978 (S = 1) and 0.99964204 (S = 2).
+The P-5 runs b1 and b2 gave the same synthetic `pcc64` values as run e3, to the last float digit.
+
+### Latency
+
+`e2e_ms` is the best of 3 timed calls of the traced forward pass, after one untimed call, measured from the call to its finished host outputs (host embedding, upload, trace execution, output read and host post-processing).
+Conditions: synthetic input, 336×512, batch size 1, one p150a, default path (attention = matmul), all four traces live.
+
+| S (frames) | P-4 `e2e_ms` (ms), run e3 | P-5 `e2e_ms` (ms), run b1 |
+| --- | --- | --- |
+| 1 | 105.11 | 105.12 |
+| 2 | 209.35 | 210.88 |
+| 3 | 330.84 | 333.33 |
+| 4 | 470.99 | 469.70 |
+
+The synthetic `e2e_ms` of the other P-4 runs (e1, e2, e4, e5) lies within 105.24–105.60, 208.96–211.59, 331.80–333.18 and 468.58–472.51 ms for S = 1 to 4 (`port/results/P-4.md`, section 5.2 and the added section on the 16-pair cross-replay run).
+
+### SDPA attention
+
+SDPA attention exists as a knob and is not the default; the default attention path is matmul (`port/CONTEX.md` section 2).
+In the port class it is `FusedConfig.ATTN` (`"matmul"` or `"sdpa"`, read from the sub-knob `VGGT_FUSED_ATTN`, default `"matmul"`) in `models/demos/vggt_omega/tt/ttnn_vggt_omega.py`.
+The driver `port/device/e2e_driver.py` selects it with `--attn matmul|sdpa` (default `matmul`).
+The SDPA path was measured once, in the P-5 run of 2026-12-08, at S = 1 and S = 4 only (two traces live, for S = 1 and S = 4), with the same `e2e_ms` and `pcc64` definitions as above:
+
+| Input | S (frames) | `e2e_ms` (ms) | Minimum `pcc64` over the four outputs |
+| --- | --- | --- | --- |
+| Synthetic | 1 | 68.86 | 0.99941863 |
+| Real (`desert_road`) | 1 | 68.63 | 0.99955989 |
+| Synthetic | 4 | 238.00 | 0.99835936 |
+| Real (`desert_road`) | 4 | 240.70 | 0.99933855 |
+
+### Not done in this stage
+
+- Scene C (`real_indoor`) has not been measured, so the P-4 gate is not yet confirmed.
+- Optimisation is not part of the porting stage (`port/CONTEX.md` section 1): the knob defaults of tt-vggt `51e97e7` are unchanged, and P-5 gives tables and raw data only, without bottleneck analysis or optimisation proposals.
+
+### Full results and licence
+
+Full results, in Korean, are in `port/results/P-4.md` (integration) and `port/results/P-5.md` (profile data); the P-5 raw data under `port/profile/` is not committed.
+Earlier tasks: `port/results/P-0.md`, `port/stage1/RESULT.md` (P-1), `port/results/P-2.md`, `port/results/P-2_3.md` and `port/results/P-3.md`.
+This repository is distributed under the FAIR Noncommercial Research License ([`LICENSE`](./LICENSE)), and files derived from changh95/tt-vggt @ `51e97e7` carry the Apache-2.0 notice ([`NOTICE`](./NOTICE), [`third_party/APACHE-2.0.txt`](./third_party/APACHE-2.0.txt)); see [License](#license).
 
 ## Pinned versions
 
```

- 검증(조율 세션의 기록): 독립 검증 에이전트의 1차 검토(`port/results/PUB-0_verify.md`의 "1차" 부분)는 막힘 0, 고칠 것 1, 참고 9입니다(그 파일 21줄에서 확인). 원 JSON에서 값 26개를 다시 계산해 불일치 0, b1/b2 = e3 `pcc64` 문장은 32칸 가운데 32칸에서 확인했습니다.
- 1차 검토 뒤 커밋 전에 구현 에이전트가 고친 것 셋입니다. 2차 검증에서 재검증됐습니다(`port/results/PUB-0_verify.md` 2차 1번: 세 수정 모두 커밋 `c42098c`에 지시대로 들어 있고, 범위의 여덟 값은 e1·e2·e4·e5의 원 JSON에서 다시 계산해 일치):
  1. 고칠 것 1: SDPA 문장이 살아 있던 트레이스가 둘(S = 1, S = 4)이라고 적고 `e2e_ms`, `pcc64`의 정의를 가리킵니다(차이 51줄).
  2. 나머지 P-4 실행(e1, e2, e4, e5)의 범위를 적은 줄을 더했습니다(차이 44줄). 표의 e3이 모든 S에서 e1~e4 가운데 가장 낮기 때문입니다. 구현 에이전트가 원 JSON에서 여덟 경계를 확인했습니다.
  3. "Earlier stages:" → "Earlier tasks:"(차이 68줄).

(a) 사용자가 적은 네 항목 밖에 이 절에 들어 있는 것(조율 세션의 목록, 위 차이에서 확인함):

- `real_tabletop` 문장(차이 29줄).
- 나머지 P-4 실행의 범위 줄(차이 44줄).
- "Not done in this stage" 목록(차이 60-63줄).
- P-0~P-3 결과를 가리키는 줄(차이 68줄)과 "in Korean"(차이 67줄).
- `port/profile/`의 P-5 원자료는 커밋하지 않는다는 말(차이 67줄).
- `###` 소제목 다섯(Accuracy (PCC), Latency, SDPA attention, Not done in this stage, Full results and licence).
- 문서의 "사용자"를 "the project owner's judgement"로 옮긴 표현(차이 12줄).

(b) README의 다른 곳에서 본, 고치지 않은 낡은 줄(`## Project structure`, 이 커밋의 차이 밖. 직접 확인함):

- `.gitignore` 줄의 주석은 패턴 다섯(`weights/ .venv-gpu/ golden/ probe/ref/*.pt probe/device/*.pt`)을 적습니다. `.gitignore`에는 패턴이 열둘 있습니다(`grep -v -E '^\s*(#|$)' .gitignore | wc -l` = 12).
- `port/` 줄은 `LOG.md, results/, stage1/, profile/`을 적습니다. `port/profile/`은 무시 대상이고(`git check-ignore`) 작업 트리에만 있으며 추적 파일은 0개입니다. 추적되는 `port/` 아래 항목은 `CONTEX.md`, `device/`, `LOG.md`, `PUBLISH_CHECK.md`, `results/`, `stage1/`이고, 이 줄에는 `device/`, `CONTEX.md`, `PUBLISH_CHECK.md`가 없습니다.

확인 명령:

```sh
git log -1 --format='%H %ad %s' --date=format:'%Y-%m-%d %H:%M:%S %z' c42098c
git rev-list --count port-baseline..HEAD
git diff --stat port-baseline HEAD
git rev-parse origin/main
git diff port-baseline HEAD -- README.md > "$W/readme_diff.txt"
python3 port/device/redact_paths.py --check "$W/readme_diff.txt"; echo "exit $?"
grep -n '^## \|^### ' README.md
sed -n '/^## Project structure/,/^## /p' README.md
grep -v -E '^\s*(#|$)' .gitignore | wc -l
git ls-files port | awk -F/ '{print ($3=="") ? $2 : $2"/"}' | sort -u
git ls-files 'port/profile*' | wc -l; git check-ignore -q port/profile/x && echo "port/profile ignored: yes"
grep -n -E '^#|막힘|고칠 것 [0-9]|참고 [0-9]+' port/results/PUB-0_verify.md
python3 port/device/redact_paths.py --check port/results/PUB-0_verify.md port/results/board_ids/ids_20261211_083621.log port/results/board_ids/ids_20261211_083621_ttsmi.err port/results/board_ids/ids_20261211_083621_ttsmi.json port/results/board_ids/ids_20261211_083621_ttsmi_check.txt port/results/board_ids/events.log; echo "exit $?"
```

`$W/readme_diff.txt`의 검사: `0 of 1 file(s) …`, `exit 0`.

## 검증

별도 검증 에이전트 하나가 세 차례 봤습니다(`port/results/PUB-0_verify.md`. 보드 없이, 저장소는 읽기만, 자기 클론은 `$W/verify/` 아래). 이 절은 조율 세션이 검증 에이전트의 보고를 옮겨 적은 것입니다.

- **1차**(README 상태 절, 커밋 전): 막힘 0, 고칠 것 1, 참고 9. 원 JSON에서 다시 계산한 값 26개, 불일치 0. b1·b2와 e3의 합성 `pcc64` 32칸 같음. 고칠 것(SDPA 실행에서 살아 있던 트레이스는 넷이 아니라 둘)은 커밋 전에 반영했습니다.
- **2차**(독립 확인. 이 문서를 읽지 않고 함): 막힘 0, 고칠 것 0, 참고 7.
  - 커밋 `c42098c`: `README.md`만, `## Status` 안의 덩어리 하나. 1차 뒤의 수정 셋 재검증(범위의 여덟 값을 e1·e2·e4·e5의 원 JSON에서 다시 계산해 일치). 커밋 메시지에 덧붙은 줄 없음, 신원은 다른 커밋과 같은 하나.
  - 태그: 주석 태그, `ab24d43`을 가리킴. 메시지의 문장마다 출처 확인(LOG 2026-12-08 14:50, `port/results/P-5.md` 표 1.2, `port/CONTEX.md` 2절과 코드 기본값, tt-metal `describe` 출력과 `rev-list --count` 25, README의 고정 판 표와 `NOTICE`).
  - 자기 클론(객체 595개: 커밋 44, 트리 211, blob 339, 태그 1. 실제 저장소의 닿는 객체와 차이 0): 검토받은 도구 `0 of 595 object(s) …`, `0 of 276 file(s) …`, 둘 다 `exit 0`, 검색어 17. 도구와 `pub0_scan.py`를 쓰지 않은 자체 검색(이름 검색어 5, id 검색어 18, 모든 객체의 원 바이트·경로·참조 이름·태거 줄): 모든 패턴, 모든 곳에서 0건. 가짜 값 저장소의 대조는 35곳 검출, 깨끗한 대조 저장소는 0.
  - `pub0_scan.py` 읽기와 변형 시험: 적힌 곳을 모두 읽음. 변형 17개 가운데 15개를 대조가 잡음(잡히지 않은 둘은 출력이 같은 변형: `0x` 표기 하나를 뺀 것, 홈 경로 검색어를 줄인 것). 홈 경로만 대소문자를 구분합니다.
  - 금지 경로 0(규칙 13개, 경로 293개), 가장 큰 blob 243,445 B(`port/LOG.md`), 5,242,880 B와 5,000,000 B를 넘는 blob 0.
  - 2절의 답과 LOG 밖 근거(커밋 `56e4daf`, `86bf302`, `99a6da3`의 닿는 객체 461개, 저장된 검색 출력 없음)를 따로 확인해 같은 결론.
- **3차**(이 문서 대조): 막힘 0, 고칠 것 0, 참고 5. 약 120개 값, 불일치 0. 부록의 두 코드 블록은 `$W/pub0_scan.py`(761줄), `$W/pub0_control.sh`와 `cmp`로 같음. 4절의 diff 블록은 `git diff port-baseline HEAD -- README.md`와 `cmp`로 같음. 2절의 인용과 줄 번호가 LOG와 맞고 약하게도 세게도 적지 않음. 이 문서에서 식별자 값(홈 경로, 로그인·호스트 이름, 메인보드 모델, 커밋 이름·주소, id와 그 다른 표기) 0건.
- **검증하지 않은 것**: 대조 수 63/63, 6/6, 37/37(스캔 스크립트의 출력 그대로), 조율 세션의 기록에 기대는 문장(훅 출력, 태그를 만들 때의 HEAD, 비공개 저장소에 `ab24d43`까지 올라가 있다는 것은 로컬 `origin/main` 참조에 기댐), GitHub 쪽.
- 3차의 참고 가운데 알아 둘 것: 2.3절 셋째 항목과 결정 8번의 LOG 1286줄("지금까지 커밋은 하지 않았습니다")은 그 뒤의 작업만 가리키는 말로도 읽힐 수 있습니다(검증 에이전트의 지적. 문서는 두 사실만 적습니다).
- **검증 뒤 수정, 재검증 안 됨**(조율 세션, 2026-12-11 09:04): 이 절을 채움. 머리말에 검증 줄을 더함. 요약 표 4행, 4절, 결정 7번의 "재검증 전"을 2차 결과로 바꿈. 2.1절 끝 문장에 쉼표 하나(3차 참고 3). 결정 4번에 마지막 내용 검사와 `port/LOG.md`의 새 항목을 더함. 숫자와 표는 건드리지 않았습니다.

## 부록: 스캔 스크립트

**가짜 값은 자리표시로 바꿈, 원 스크립트와 `cmp`로 같지 않음.** 아래 `pub0_control.sh` 블록에서 대조를 위해 심던 가짜 값 세 줄(GitHub 개인 토큰과 같은 형식의 문자열, 개인 키 머리줄, GPU UUID·MAC·다른 사용자 홈 경로·이메일 형태가 든 줄)을 설명 자리표시로 바꿨습니다(PUB-2, 2026-12-11, 사용자 지시). 그래서 그 블록은 그대로 돌리면 그 세 줄에 대한 대조가 맞지 않고, 이 문서의 "검증" 절이 적은 `cmp` 일치는 바꾸기 전의 글에 대한 것입니다. `pub0_scan.py` 블록은 바꾸지 않았습니다.

### `$W/pub0_scan.py`

```python
#!/usr/bin/env python3
"""PUB-0 scan: per-pattern counts over every object of a git repository (a fresh clone).

Usage:
    python3 -I pub0_scan.py REPO [--origin-repo PATH] [--identities-out FILE]
                            [--ids FILE] [--home TEXT] [--login TEXT] [--host TEXT] [--dmi-dir DIR]
                            [--expect FILE]

Reads every object `git cat-file --batch-all-objects --batch` lists in REPO (reachable or not) and the ref
names (`git for-each-ref`, symbolic HEAD), and counts, per pattern and per place, the objects with a hit and
the occurrences.  Places: blob (content), tree_name (tree entry names), commit_ident (author / committer
lines), commit_hdr (other commit header lines), commit_msg, tag_tagger, tag_hdr (object / type / tag lines),
tag_msg, ref_name.

Prints pattern names, counts, object ids, object types, repo-relative paths and commit ids only; never a
matched text, a search term or an identity value.  A path that holds a searched term is printed as
"<path withheld>".  Identity values, e-mail-like strings and other home-directory names are written only to
--identities-out (mode 600).

Search terms are read at run time, never written: the home path ($HOME and its real path), the login name
(the passwd name of the uid, = `id -un`), the host name (`hostname`), the board / ASIC id list
($TT_VGGT_OMEGA_BOARD_IDS, else $XDG_CONFIG_HOME (if absolute) or ~/.config, + /tt-vggt-omega/board_ids.json)
and the motherboard model (/sys/class/dmi/id/board_name, product_name).  --ids, --home, --login, --host and
--dmi-dir replace them (the control run with fake values).  --origin-repo: the repository whose
remote.origin.url gives the owner segment the committer name is compared with.

Exit: 0 no redacted hit; 1 a redacted hit (short-term token rows, and id_field_with_value hits whose value is
not a list value, do not count); 2 error; 3 a line of --expect (``pattern place``) had no hit.
"""
import argparse
import collections
import json
import os
import pwd
import re
import socket
import subprocess
import sys

ID_KEYS = ("Hostname", "board_id", "BOARD_ID", "BOARD_ID_HIGH", "BOARD_ID_LOW", "ASIC_ID", "ASIC_ID_HIGH",
           "ASIC_ID_LOW")
JOINED = {"BOARD_ID": ("BOARD_ID_HIGH", "BOARD_ID_LOW"), "ASIC_ID": ("ASIC_ID_HIGH", "ASIC_ID_LOW")}
MIN_TERM = 6
BINARY_PROBE = 8000
PLACES = ("blob", "tree_name", "commit_ident", "commit_hdr", "commit_msg", "tag_tagger", "tag_hdr", "tag_msg",
          "ref_name")
WL = rb"(?<![A-Za-z0-9_])"
WR = rb"(?![A-Za-z0-9_])"
PUBLIC_MAIL = {"gmail.com", "googlemail.com", "naver.com", "daum.net", "hanmail.net", "kakao.com", "nate.com",
               "outlook.com", "hotmail.com", "live.com", "msn.com", "yahoo.com", "yahoo.co.kr", "icloud.com",
               "me.com", "mac.com", "proton.me", "protonmail.com", "pm.me", "aol.com", "gmx.com", "gmx.de",
               "mail.com", "yandex.ru", "qq.com", "163.com", "126.com", "zoho.com", "fastmail.com"}
LOCAL_SUFFIXES = (".local", ".localdomain", ".lan", ".home", ".internal", ".localhost")
RESERVED = ("example.com", "example.org", "example.net")
RESERVED_SUFFIXES = (".example", ".test", ".invalid", ".localhost")
FORGES = {"github.com", "gitlab.com", "bitbucket.org", "huggingface.co", "hf.co"}
LOCAL_CHARS = frozenset(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._%+-")
DOMAIN_RE = re.compile(rb"[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63}){0,8}\.[A-Za-z]{2,24}(?![A-Za-z0-9-])")
FIELD_RE = re.compile(rb"(?<![A-Za-z0-9_])(Hostname|board_id|BOARD_ID|BOARD_ID_HIGH|BOARD_ID_LOW|ASIC_ID|"
                      rb"ASIC_ID_HIGH|ASIC_ID_LOW)(?![A-Za-z0-9_])\\?[\"']?\s*[:=]\s*\\?[\"']([^\"'\\\r\n]*)\\?[\"']")
NUMERIC = re.compile(r"(0x)?([0-9a-f]+)\Z")

# forbidden paths: the coordinator's list (port/CONTEX.md 3, port/PUBLISH_CHECK.md 1, .gitignore, + more)
DIR_ANY = ("weights", ".venv-gpu", "golden", "__pycache__", ".pytest_cache", "generated", ".vscode", ".idea")
ROOT_DIRS = ("probe/ref/t5_inputs", "port/profile", "vggt-omega")
ROOT_FILES = ("port/BOARD.lock",)
ROOT_GLOBS = (("probe/ref", ".pt"), ("probe/device", ".pt"))
EXTS = (".pt", ".pth", ".ckpt", ".safetensors", ".npy", ".npz", ".bin", ".onnx", ".h5", ".tracy")
CRED_EXACT = (".env", ".netrc", ".git-credentials")
CRED_PREFIX = ("id_rsa", "id_ed25519", "credentials", "token")
CRED_SUFFIX = (".pem", ".key")
OS_FILES = (".DS_Store",)
BYTECODE = (".pyc",)

TOKEN_RES = {
    "ghp_": re.compile(rb"(?<![A-Za-z0-9_])ghp_[A-Za-z0-9]{20,}"),
    "gho_": re.compile(rb"(?<![A-Za-z0-9_])gho_[A-Za-z0-9]{20,}"),
    "github_pat_": re.compile(rb"(?<![A-Za-z0-9_])github_pat_[A-Za-z0-9_]{20,}"),
    "hf_": re.compile(rb"(?<![A-Za-z0-9_])hf_[A-Za-z0-9]{30,}"),
    "sk-": re.compile(rb"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{20,}"),
    "AKIA": re.compile(rb"(?<![A-Za-z0-9])AKIA[0-9A-Z]{16}(?![0-9A-Z])"),
    "xox?-": re.compile(rb"(?<![A-Za-z0-9])xox[abposr]-[A-Za-z0-9-]{10,}"),
}
PRIVATE_KEY_RE = re.compile(rb"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")
GPU_UUID_RE = re.compile(rb"GPU-[0-9a-fA-F]{8}-[0-9a-fA-F]{4}")
MAC_RE = re.compile(rb"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}(?![0-9A-Fa-f:])")
PCI_RE = re.compile(rb"(?<![0-9A-Fa-f:])[0-9A-Fa-f]{4}:[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2}\.[0-7](?![0-9A-Fa-f])")
BUS_ID_RE = re.compile(rb"bus_id")
OTHER_HOME_RE = re.compile(rb"/(?:home|Users)/([A-Za-z0-9._-]+)/")


def die(msg):
    print("error: " + msg)
    sys.exit(2)


def git(repo, *args):
    p = subprocess.run(["git", "-C", repo] + list(args), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    if p.returncode != 0:
        die("git {} failed (exit {})".format(args[0], p.returncode))
    return p.stdout


# ---------------------------------------------------------------- objects and places

def read_objects(repo):
    p = subprocess.Popen(["git", "-C", repo, "cat-file", "--batch-all-objects", "--batch"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    objs = collections.OrderedDict()
    f = p.stdout
    while True:
        line = f.readline()
        if not line:
            break
        parts = line.split()
        if len(parts) != 3:
            die("unexpected cat-file header")
        n = int(parts[2])
        data = f.read(n)
        if len(data) != n or f.read(1) != b"\n":
            die("short read from git cat-file")
        objs[parts[0].decode()] = (parts[1].decode(), data)
    if p.wait() != 0:
        die("git cat-file failed")
    return objs


def tree_names(data, hlen):
    names, pos = [], 0
    while pos < len(data):
        sp = data.index(b" ", pos)
        nul = data.index(b"\0", sp)
        names.append(data[sp + 1:nul])
        pos = nul + 1 + hlen
    return names


def places_of(oid, typ, data):
    if typ == "blob":
        return [("blob", data)]
    if typ == "tree":
        return [("tree_name", b"\n".join(tree_names(data, len(oid) // 2)))]
    head, _, msg = data.partition(b"\n\n")
    lines = head.split(b"\n")
    if typ == "commit":
        ident = [l for l in lines if l.startswith((b"author ", b"committer "))]
        other = [l for l in lines if not l.startswith((b"author ", b"committer "))]
        return [("commit_ident", b"\n".join(ident)), ("commit_hdr", b"\n".join(other)), ("commit_msg", msg)]
    if typ == "tag":
        tagger = [l for l in lines if l.startswith(b"tagger ")]
        other = [l for l in lines if not l.startswith(b"tagger ")]
        return [("tag_tagger", b"\n".join(tagger)), ("tag_hdr", b"\n".join(other)), ("tag_msg", msg)]
    return []


def ref_names(repo):
    out = git(repo, "for-each-ref", "--format=%(refname)%00%(symref)")
    names = []
    for line in out.splitlines():
        a, _, b = line.partition(b"\0")
        names += [x for x in (a, b) if x]
    p = subprocess.run(["git", "-C", repo, "symbolic-ref", "-q", "HEAD"], stdout=subprocess.PIPE,
                       stderr=subprocess.DEVNULL)
    if p.returncode == 0 and p.stdout.strip():
        names.append(p.stdout.strip())
    return names


def commit_paths(repo, objs):
    """{oid: {path: set(commit)}} and {path: set(commit)} over every commit of every ref (the root tree as
    "(root tree)"), + the blob and tree paths of rev-list --objects."""
    commits = git(repo, "rev-list", "--all").decode().split()
    by_oid = collections.defaultdict(lambda: collections.defaultdict(set))
    by_path = collections.defaultdict(set)
    path_type = {}
    for c in commits:
        root = git(repo, "rev-parse", c + "^{tree}").decode().strip()
        by_oid[root]["(root tree)"].add(c)
        out = git(repo, "ls-tree", "-r", "-t", "-z", "--full-tree", c)
        for rec in out.split(b"\0"):
            if not rec:
                continue
            meta, _, path = rec.partition(b"\t")
            _mode, typ, oid = meta.split()
            p = path.decode("utf-8", "surrogateescape")
            by_oid[oid.decode()][p].add(c)
            by_path[p].add(c)
            path_type[p] = typ.decode()
    rl_paths = set()
    for line in git(repo, "rev-list", "--all", "--objects").decode("utf-8", "surrogateescape").splitlines():
        oid, _, p = line.partition(" ")
        if p and objs.get(oid, ("",))[0] in ("blob", "tree"):
            rl_paths.add(p)
    return commits, by_oid, by_path, path_type, rl_paths


# ---------------------------------------------------------------- search terms

def login_name():
    return pwd.getpwuid(os.getuid()).pw_name


def ids_path():
    p = os.environ.get("TT_VGGT_OMEGA_BOARD_IDS", "")
    if p:
        return os.path.abspath(os.path.expanduser(p))
    base = os.environ.get("XDG_CONFIG_HOME", "")
    if not os.path.isabs(base):
        base = os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "tt-vggt-omega", "board_ids.json")


def load_ids(path):
    try:
        with open(path, "rb") as f:
            doc = json.loads(f.read().decode("utf-8"))
        vals = doc["values"]
        out = {}
        for k in ID_KEYS:
            vs = vals.get(k, [])
            out[k] = [v.strip() for v in vs if isinstance(v, str) and v.strip()]
        unknown = [k for k in vals if k not in ID_KEYS]
    except Exception:                                  # never show the text of the error (it may hold bytes)
        die("cannot read the id list")
    if unknown:
        die("unknown key(s) in the id list: {}".format(len(unknown)))
    return out


def forms_and_ints(value):
    v = value.strip().lower()
    forms, ints = {v}, []
    m = NUMERIC.match(v)
    if m is None:
        return forms, ints
    digits = m.group(2)
    stripped = digits.lstrip("0") or "0"
    forms |= {digits, "0x" + digits, stripped, "0x" + stripped}
    ints.append(int(digits, 16))
    if m.group(1) is None and digits.isdigit():
        ints.append(int(digits, 10))
    for n in ints:
        h = format(n, "x")
        forms |= {h, "0x" + h, h.zfill(8), "0x" + h.zfill(8), str(n)}
    return forms, ints


def joined_forms(hvals, lvals):
    forms = set()
    for hv in hvals:
        for lv in lvals:
            for hi in forms_and_ints(hv)[1]:
                for lo in forms_and_ints(lv)[1]:
                    for c in ("{:x}{:x}".format(hi, lo), "{:x}{:08x}".format(hi, lo)):
                        for t in (c, c.lstrip("0") or "0"):
                            forms |= {t, "0x" + t}
                        forms.add(str(int(c, 16)))
    return forms


def is_searched(t, numeric=True):
    body = t[2:] if (numeric and t.startswith("0x")) else t
    return len(t) >= MIN_TERM and bool(set(body) - {"0"})


def field_forms(ids):
    """{key: set of lower-case forms}."""
    out = {}
    for k in ID_KEYS:
        if k == "Hostname":
            out[k] = {v.lower() for v in ids[k]} | {v.split(".")[0].lower() for v in ids[k]}
            continue
        f = set()
        for v in ids[k]:
            f |= forms_and_ints(v)[0]
        if k in JOINED:
            f |= joined_forms(ids[JOINED[k][0]], ids[JOINED[k][1]])
        out[k] = f
    return out


def alt_re(terms, flags=re.I, bounded=False):
    if not terms:
        return None
    body = b"|".join(re.escape(t) for t in sorted(terms, key=len, reverse=True))
    if bounded:
        body = WL + b"(?:" + body + b")" + WR
    return re.compile(body, flags)


class Pattern:
    def __init__(self, name, group, regex, terms=(), note=""):
        self.name, self.group, self.regex, self.terms, self.note = name, group, regex, list(terms), note

    def count(self, data):
        if self.regex is None:
            return 0
        return sum(1 for _ in self.regex.finditer(data))


def build_patterns(home, login, host, ids, dmi_dir):
    pats = []
    homes = [h for h in dict.fromkeys([home.rstrip("/"), os.path.realpath(home).rstrip("/") if home else ""]) if h]
    hb = [os.fsencode(h) for h in homes]
    pats.append(Pattern("home_path", "redacted", alt_re(hb, flags=0), hb, "literal, case-sensitive"))
    lb = [os.fsencode(login)] if login else []
    pats.append(Pattern("login_name/word", "redacted", alt_re(lb, bounded=True), lb, "word-bounded, case-insens."))
    pats.append(Pattern("login_name/substring", "redacted", alt_re(lb), lb, "substring, case-insensitive"))
    hn = [os.fsencode(h) for h in dict.fromkeys([host, host.split(".")[0]]) if h]
    pats.append(Pattern("host_name/word", "redacted", alt_re(hn, bounded=True), hn, "word-bounded, case-insens."))
    pats.append(Pattern("host_name/substring", "redacted", alt_re(hn), hn, "substring, case-insensitive"))
    forms = field_forms(ids)
    stats = {}
    for k in ID_KEYS:
        numeric = k != "Hostname"
        long_t = sorted(t.encode() for t in forms[k] if is_searched(t, numeric))
        short_t = sorted(t.encode() for t in forms[k] if not is_searched(t, numeric))
        stats[k] = (len(ids[k]), len(long_t), len(short_t))
        pats.append(Pattern("id." + k, "redacted", alt_re(long_t), long_t, "substring, case-insensitive"))
        pats.append(Pattern("id." + k + "/short", "short", alt_re(short_t, bounded=True), short_t,
                            "short term, coincidences expected; token-bounded"))
    all_forms = set()
    for k in ID_KEYS:
        all_forms |= forms[k]
    mb = []
    for fn in ("board_name", "product_name"):
        try:
            with open(os.path.join(dmi_dir, fn), "rb") as f:
                v = f.read().strip()
        except OSError:
            v = b""
        if v and v not in mb and (fn == "board_name" or len(v) > 5):
            mb.append(v)
    pats.append(Pattern("motherboard_model", "reference", alt_re(mb), mb, "substring, case-insensitive"))
    pats.append(Pattern("pci_bus_address", "reference", PCI_RE))
    pats.append(Pattern("bus_id_key", "reference", BUS_ID_RE))
    for name, rx in TOKEN_RES.items():
        pats.append(Pattern("token_like/" + name, "extra", rx))
    pats.append(Pattern("private_key_block", "extra", PRIVATE_KEY_RE))
    pats.append(Pattern("gpu_uuid", "extra", GPU_UUID_RE))
    pats.append(Pattern("mac_address", "extra", MAC_RE))
    return pats, stats, all_forms, mb


# ---------------------------------------------------------------- special finders

def find_emails(data):
    out = []
    for m in re.finditer(rb"@", data):
        i = m.start()
        j = i
        while j > 0 and data[j - 1] in LOCAL_CHARS and i - j < 64:
            j -= 1
        local = data[j:i].lstrip(b".")
        if not local:
            continue
        d = DOMAIN_RE.match(data, i + 1)
        if d:
            out.append((local, d.group(0)))
    return out


def mail_kind(local, domain, host, login):
    d = domain.lower()
    hosts = {host.lower(), host.split(".")[0].lower()} - {""}
    if "." not in d or d in hosts or d.split(".")[0] in hosts or d.endswith(LOCAL_SUFFIXES):
        return "machine-local name@host form"
    if d.endswith("users.noreply.github.com") or d == "noreply.github.com":
        return "users.noreply.github.com address"
    if d in PUBLIC_MAIL:
        return "public mail provider"
    if d in RESERVED or d.endswith(RESERVED_SUFFIXES):
        return "reserved example domain"
    if local.lower() == "git" and d in FORGES:
        return "git@forge ssh remote form"
    return "other domain"


def field_hits(data, all_forms):
    """(occurrences, occurrences whose value is a list value) of a field name followed by a quoted non-REDACTED
    value."""
    n = real = 0
    for m in FIELD_RE.finditer(data):
        v = m.group(2)
        if v == b"REDACTED":
            continue
        n += 1
        if v.decode("utf-8", "replace").strip().lower() in all_forms:
            real += 1
    return n, real


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description="PUB-0 per-pattern scan of every object of a repository")
    ap.add_argument("repo")
    ap.add_argument("--origin-repo", default=None)
    ap.add_argument("--identities-out", default=None)
    ap.add_argument("--ids", default=None)
    ap.add_argument("--home", default=None)
    ap.add_argument("--login", default=None)
    ap.add_argument("--host", default=None)
    ap.add_argument("--dmi-dir", default="/sys/class/dmi/id")
    ap.add_argument("--expect", default=None)
    a = ap.parse_args()

    home = a.home if a.home is not None else os.path.expanduser("~")
    login = a.login if a.login is not None else login_name()
    host = a.host if a.host is not None else socket.gethostname()
    ids = load_ids(a.ids if a.ids else ids_path())
    pats, stats, all_forms, mb = build_patterns(home, login, host, ids, a.dmi_dir)
    pat_by = {p.name: p for p in pats}

    print("== search terms (read at run time; counts only)")
    print("home path forms: {}; login name: {} (length >= 3: {}); host name forms: {}".format(
        len(pat_by["home_path"].terms), len(pat_by["login_name/word"].terms),
        "yes" if login and len(login) >= 3 else "no", len(pat_by["host_name/word"].terms)))
    tot_long, tot_short = set(), set()
    for k in ID_KEYS:
        nv, nl, ns = stats[k]
        tot_long |= set(pat_by["id." + k].terms)
        tot_short |= set(pat_by["id." + k + "/short"].terms)
        print("id field {:<14} values {}  substring terms {:>2}  token-only terms {:>2}".format(k, nv, nl, ns))
    print("id terms (distinct over all fields): {} searched as substrings, {} only token-counted".format(
        len(tot_long), len(tot_short - tot_long)))
    print("motherboard model strings: {}".format(len(mb)))

    # matcher control: every real term inside a synthetic byte string must be found by its own matcher
    total = found = 0
    for p in pats:
        for t in p.terms:
            for variant in ((t,) if p.regex is None or not (p.regex.flags & re.I) else (t, t.upper())):
                total += 1
                if p.regex is not None and p.regex.search(b"<< " + variant + b" >>"):
                    found += 1
    print("matcher control: {} of {} terms found".format(found, total))
    fc_total = fc_ok = 0
    for k in ID_KEYS:
        for v in ids[k]:
            fc_total += 1
            n, real = field_hits(b'{"' + k.encode() + b'": "' + v.encode() + b'"}', all_forms)
            fc_ok += (n == 1 and real == 1)
    n_r, _ = field_hits(b'{"board_id": "REDACTED"}', all_forms)
    print("matcher control (id_field_with_value): {} of {} list values judged real; REDACTED counted: {}".format(
        fc_ok, fc_total, "yes" if n_r else "no"))

    objs = read_objects(a.repo)
    commits, by_oid, by_path, path_type, rl_paths = commit_paths(a.repo, objs)
    refs = ref_names(a.repo)
    types = collections.Counter(t for t, _ in objs.values())
    print("== objects")
    print("objects read: {} ({})".format(len(objs), ", ".join("{} {}".format(types[t], t) for t in sorted(types))))
    print("commits in rev-list --all: {}; ref names: {}".format(len(commits), len(refs)))

    sens = [p for p in pats if p.group in ("redacted", "short")]

    def safe(path):
        b = os.fsencode(path) if isinstance(path, str) else path
        return "<path withheld>" if any(p.regex is not None and p.regex.search(b) for p in sens) else path

    def where(oid):
        typ = objs[oid][0] if oid in objs else "ref"
        if typ in ("blob", "tree"):
            ps = by_oid.get(oid, {})
            if not ps:
                return typ + " (in no commit tree)"
            return typ + " " + "; ".join("{} [{} commit(s): {}]".format(
                safe(p), len(cs), " ".join(sorted(c[:7] for c in cs))) for p, cs in sorted(ps.items()))
        return typ

    # counts
    cnt = collections.defaultdict(lambda: [set(), 0])          # (pattern, place) -> [objects, occurrences]
    field = collections.defaultdict(lambda: [0, 0])            # oid -> [occurrences, real]
    field_place = collections.defaultdict(lambda: [set(), 0])
    emails = collections.Counter()
    email_places = collections.Counter()
    other_home = collections.Counter()
    lb = os.fsencode(login)
    items = []
    for oid, (typ, data) in objs.items():
        for place, chunk in places_of(oid, typ, data):
            items.append((oid, place, chunk))
    for i, r in enumerate(refs):
        items.append(("ref#{}".format(i + 1), "ref_name", r))
    for oid, place, chunk in items:
        for p in pats:
            n = p.count(chunk)
            if n:
                cnt[(p.name, place)][0].add(oid)
                cnt[(p.name, place)][1] += n
        n, real = field_hits(chunk, all_forms)
        if n:
            field[(oid, place)][0] += n
            field[(oid, place)][1] += real
            field_place[place][0].add(oid)
            field_place[place][1] += n
        if place in ("blob", "commit_msg", "tag_msg"):
            for local, dom in find_emails(chunk):
                emails[(local, dom)] += 1
                email_places[place] += 1
        if place == "blob" or place.endswith("msg"):
            for m in OTHER_HOME_RE.finditer(chunk):
                if m.group(1) != lb:
                    other_home[m.group(1)] += 1

    def row(name):
        cells = []
        for pl in PLACES:
            o, n = cnt.get((name, pl), [set(), 0])
            cells.append("{}/{}".format(len(o), n))
        allo = set()
        alln = 0
        for pl in PLACES:
            o, n = cnt.get((name, pl), [set(), 0])
            allo |= o
            alln += n
        return cells, len(allo), alln

    bad = 0
    for title, group in (("redacted patterns (must be 0)", "redacted"),
                         ("short id terms, token-bounded (short term, coincidences expected)", "short"),
                         ("reference counts, not redacted by the user's decision (count only)", "reference"),
                         ("extra reference counts, coordinator's addition (count only)", "extra")):
        print("== " + title)
        print("cells: objects with a hit / occurrences; places: " + " ".join(PLACES))
        for p in pats:
            if p.group != group:
                continue
            cells, no, nn = row(p.name)
            state = "" if p.regex is not None else "  (no terms: not searched)"
            print("{:<34} total {}/{}  | {}{}".format(p.name, no, nn, " ".join(cells), state))
            if group == "redacted" and nn:
                bad = 1
            if nn and group in ("redacted", "short", "extra") and not p.name.startswith("mac_"):
                for pl in PLACES:
                    for oid in sorted(cnt.get((p.name, pl), [set(), 0])[0]):
                        print("    hit {} {}: {}".format(oid, pl, where(oid)))

    print("== id_field_with_value (field name + quoted value that is not \"REDACTED\")")
    print("total objects {}, occurrences {}; per place: {}".format(
        len({o for o, _ in field}), sum(v[0] for v in field.values()),
        " ".join("{} {}/{}".format(pl, len(field_place[pl][0]), field_place[pl][1]) for pl in PLACES)))
    for (oid, place), (n, real) in sorted(field.items(), key=lambda kv: where(kv[0][0])):
        print("    {} {} {} occurrence(s), a list value: {} | {}".format(oid, place, n, "yes" if real else "no",
                                                                        where(oid)))
        if real:
            bad = 1

    print("== email_like (blob, commit_msg, tag_msg; coordinator's addition)")
    kinds = collections.Counter()
    for (local, dom), n in emails.items():
        kinds[mail_kind(local.decode("utf-8", "replace"), dom.decode("utf-8", "replace"), host, login)] += 1
    print("occurrences {} (per place: {}), distinct addresses {}".format(
        sum(emails.values()), ", ".join("{} {}".format(k, v) for k, v in sorted(email_places.items())),
        len(emails)))
    for k, v in sorted(kinds.items()):
        print("    kind: {}: {} distinct".format(k, v))
    print("== other_home_path (/home/<name>/ or /Users/<name>/, name not the login name; coordinator's addition)")
    print("occurrences {}, distinct names {}".format(sum(other_home.values()), len(other_home)))

    # ------------------------------------------------ identities (A4)
    print("== identities")
    fmt = "%H%x00%an%x00%ae%x00%cn%x00%ce%x00%ai%x00%ci"
    log = git(a.repo, "log", "--all", "--format=" + fmt).decode("utf-8", "surrogateescape").splitlines()
    auth = collections.Counter()
    comm = collections.Counter()
    tzs = collections.Counter()
    for line in log:
        h, an, ae, cn, ce, ad, cd = line.split("\0")
        auth[(an, ae)] += 1
        comm[(cn, ce)] += 1
        tzs[ad.split()[-1]] += 1
        tzs[cd.split()[-1]] += 1
    tags = collections.Counter()
    tout = git(a.repo, "for-each-ref", "refs/tags",
               "--format=%(objecttype)%00%(taggername)%00%(taggeremail)%00%(taggerdate:iso)")
    n_annot = 0
    for line in tout.decode("utf-8", "surrogateescape").splitlines():
        ot, tn, te, td = line.split("\0")
        if ot != "tag":
            continue
        n_annot += 1
        tags[(tn, te.strip("<>"))] += 1
        if td:
            tzs["tag " + td.split()[-1]] += 1
    raw = set()
    for oid, (typ, data) in objs.items():
        if typ == "commit":
            for l in data.partition(b"\n\n")[0].split(b"\n"):
                if l.startswith((b"author ", b"committer ")):
                    m = re.match(rb"\S+ (.*) <(.*)> \d+ [+-]\d{4}$", l)
                    if m:
                        raw.add((m.group(1).decode("utf-8", "surrogateescape"),
                                 m.group(2).decode("utf-8", "surrogateescape")))
    ids_all = set(auth) | set(comm) | set(tags)
    names = sorted({n for n, _ in ids_all})
    mails = sorted({e for _, e in ids_all})
    print("commits in git log --all: {}; annotated tags: {}".format(len(log), n_annot))
    print("distinct names {}, distinct e-mail addresses {}, distinct (name, address) pairs {}".format(
        len(names), len(mails), len(ids_all)))
    print("git log identities equal the raw commit header identities: {}".format(
        "yes" if raw == (set(auth) | set(comm)) else "no"))
    lg = login.lower()
    hs = {host.lower(), host.split(".")[0].lower()} - {""}
    for i, e in enumerate(mails, 1):
        local, _, dom = e.rpartition("@")
        print("    address #{}: kind: {}; commits as author {}, as committer {}; tags {}".format(
            i, mail_kind(local, dom, host, login), sum(v for (n, m), v in auth.items() if m == e),
            sum(v for (n, m), v in comm.items() if m == e), sum(v for (n, m), v in tags.items() if m == e)))
    eq_login = any(n.lower() == lg for n in names) or any(e.rpartition("@")[0].lower() == lg for e in mails)
    has_host = any(h in x.lower() for h in hs for x in names + mails)
    print("a name or an address local part equals the login name: {}".format("yes" if eq_login else "no"))
    print("an identity contains the host name: {}".format("yes" if has_host else "no"))
    print("all commits and tags use one identity (author = committer = tagger): {}".format(
        "yes" if len(ids_all) == 1 else "no"))
    owner = None
    if a.origin_repo:
        p = subprocess.run(["git", "-C", a.origin_repo, "config", "--get", "remote.origin.url"],
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        url = p.stdout.decode().strip()
        m = re.search(r"[:/]([^/:]+)/[^/]+?(?:\.git)?/?$", url) if "://" in url or "@" in url else None
        owner = m.group(1) if m else None
        print("origin URL of --origin-repo is a forge URL with an owner segment: {}".format("yes" if owner else "no"))
        if owner:
            cns = {n for n, _ in comm}
            print("committer name equals the origin owner segment: {} (ignoring case: {})".format(
                "yes" if owner in cns else "no", "yes" if owner.lower() in {c.lower() for c in cns} else "no"))
    print("time-zone offsets: " + ", ".join("{} x{}".format(k, v) for k, v in sorted(tzs.items())))
    # identity values inside contents (blobs, tree names, messages): counts and paths only
    head_tree = set()
    for rec in git(a.repo, "ls-tree", "-r", "-t", "-z", "HEAD").split(b"\0"):
        if rec:
            head_tree.add(rec.partition(b"\t")[0].split()[2].decode())
    for label, vals, bounded in (("identity name", names, True), ("identity e-mail", mails, False)):
        rx = alt_re([v.encode("utf-8", "surrogateescape") for v in vals if v], bounded=bounded)
        per = collections.Counter()
        objs_hit = {}
        for oid, place, chunk in items:
            if place in ("commit_ident", "tag_tagger") or rx is None:
                continue
            n = sum(1 for _ in rx.finditer(chunk))
            if n:
                per[place] += n
                objs_hit[(oid, place)] = n
        print("{} in contents (not author/committer/tagger lines): objects {}, occurrences {}; per place: {}".format(
            label, len(objs_hit), sum(objs_hit.values()),
            ", ".join("{} {}".format(k, v) for k, v in sorted(per.items())) or "-"))
        for (oid, place), n in sorted(objs_hit.items(), key=lambda kv: (where(kv[0][0]), kv[0][0])):
            ps = sorted(by_oid.get(oid, {}))
            print("    {} {} {} occurrence(s), in HEAD: {} | {}".format(
                oid[:12], place, n, "yes" if oid in head_tree else "no", safe(ps[0]) if ps else "-"))
    if a.identities_out:
        fd = os.open(a.identities_out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8", errors="surrogateescape") as f:
            f.write("# PUB-0 identity values (for the user only; not for the repository)\n")
            f.write("# scanned repository: {}\n".format(os.path.basename(os.path.abspath(a.repo))))
            for title, c in (("author", auth), ("committer", comm), ("tagger", tags)):
                for (n, e), v in sorted(c.items()):
                    f.write("{}\t{}\t<{}>\t{} {}\n".format(title, n, e, v, "tag(s)" if title == "tagger" else
                                                          "commit(s)"))
            f.write("origin owner segment\t{}\n".format(owner if owner else "-"))
            for (local, dom), n in sorted(emails.items()):
                f.write("email_like\t{}@{}\t{}\t{}\n".format(local.decode("utf-8", "replace"),
                                                             dom.decode("utf-8", "replace"), n,
                                                             mail_kind(local.decode("utf-8", "replace"),
                                                                       dom.decode("utf-8", "replace"),
                                                                       host, login)))
            for name, n in sorted(other_home.items()):
                f.write("other_home_path\t{}\t{}\n".format(name.decode("utf-8", "replace"), n))
        print("identity values written to the --identities-out file (mode 600)")

    # ------------------------------------------------ forbidden paths, sizes, binaries (A5)
    print("== forbidden paths (every path of every commit of every ref, + rev-list --objects paths)")
    print("rev-list --objects paths: {}, all in the commit trees: {}; distinct paths: {}".format(
        len(rl_paths), "yes" if rl_paths <= set(by_path) else "no", len(set(by_path) | rl_paths)))
    paths = sorted(set(by_path) | rl_paths)
    rules = []
    for d in DIR_ANY:
        rules.append((d + "/", lambda p, t, d=d: d in p.split("/")[:-1] or (t == "tree" and p.split("/")[-1] == d)))
    for d in ROOT_DIRS:
        rules.append((d + "/", lambda p, t, d=d: p.startswith(d + "/") or (t == "tree" and p == d)))
    for fpath in ROOT_FILES:
        rules.append((fpath, lambda p, t, fpath=fpath: p == fpath))
    for d, ext in ROOT_GLOBS:
        rules.append((d + "/*" + ext, lambda p, t, d=d, ext=ext: p.rpartition("/")[0] == d and p.endswith(ext)))
    for ext in EXTS:
        rules.append(("*" + ext, lambda p, t, ext=ext: t != "tree" and p.lower().endswith(ext)))
    for ext in BYTECODE:
        rules.append(("*" + ext, lambda p, t, ext=ext: t != "tree" and p.lower().endswith(ext)))
    for n in CRED_EXACT:
        rules.append((n, lambda p, t, n=n: p.split("/")[-1].lower() == n))
    for n in CRED_PREFIX:
        rules.append((n + "*", lambda p, t, n=n: p.split("/")[-1].lower().startswith(n)))
    for n in CRED_SUFFIX:
        rules.append(("*" + n, lambda p, t, n=n: t != "tree" and p.lower().endswith(n)))
    for n in OS_FILES:
        rules.append((n, lambda p, t, n=n: p.split("/")[-1] == n))
    n_hit_paths = 0
    for label, fn in rules:
        hits = [p for p in paths if fn(p, path_type.get(p, "blob"))]
        n_hit_paths += len(hits)
        print("{:<22} {}".format(label, len(hits)))
        for p in hits:
            cs = by_path.get(p, set())
            print("    {} ({}) [{} commit(s): {}]".format(safe(p), path_type.get(p, "?"), len(cs),
                                                         " ".join(sorted(c[:7] for c in cs))))
    print("forbidden-path hits (path x pattern): {}".format(n_hit_paths))

    print("== blob sizes")
    blobs = [(len(d), oid) for oid, (t, d) in objs.items() if t == "blob"]
    blobs.sort(reverse=True)

    def first_path(oid):
        ps = sorted(by_oid.get(oid, {}))
        return safe(ps[0]) + (" (+{} more path(s))".format(len(ps) - 1) if len(ps) > 1 else "") if ps else "-"
    for limit in (5 * 1024 * 1024, 5000000):
        big = [(s, o) for s, o in blobs if s > limit]
        print("blobs larger than {:,} bytes: {}".format(limit, len(big)))
        for s, o in big:
            print("    {} {:,} {}".format(o, s, first_path(o)))
    print("five largest blobs:")
    for s, o in blobs[:5]:
        print("    {:>12,} {} {}".format(s, o[:12], first_path(o)))
    print("blobs {}, total uncompressed blob size {:,} bytes".format(len(blobs), sum(s for s, _ in blobs)))
    gd = os.path.join(a.repo, ".git")
    gsize = 0
    for root, _dirs, files in os.walk(gd):
        for fn in files:
            try:
                gsize += os.lstat(os.path.join(root, fn)).st_size
            except OSError:
                pass
    print(".git size (sum of file sizes): {:,} bytes".format(gsize))
    print("== binary blobs (NUL in the first {} bytes)".format(BINARY_PROBE))
    bins = [o for o, (t, d) in objs.items() if t == "blob" and b"\0" in d[:BINARY_PROBE]]
    print("binary blobs: {}".format(len(bins)))
    for o in sorted(bins, key=first_path):
        print("    {} {:,} {}".format(o[:12], len(objs[o][1]), first_path(o)))

    if a.expect:
        want = [l.split() for l in open(a.expect, encoding="utf-8").read().splitlines() if l.strip()]
        ok = 0
        for name, place in want:
            if name == "id_field_with_value":
                hit = bool(field_place[place][0])
            else:
                hit = bool(cnt.get((name, place), [set(), 0])[0])
            ok += hit
            if not hit:
                print("control: no hit for {} in {}".format(name, place))
        print("control: {} of {} expected (pattern, place) hits found".format(ok, len(want)))
        if ok != len(want):
            sys.exit(3)
    print("exit status: {} ({})".format(bad, "a redacted pattern hit" if bad else "no redacted hit"))
    sys.exit(bad)


if __name__ == "__main__":
    main()
```

### `$W/pub0_control.sh` (대조, 가짜 값만)

```sh
#!/bin/sh
# PUB-0 control (2): a throwaway git repository with FAKE values planted in a blob, a file name, a commit
# message, the author / committer field, a tag (tagger, tag name, message) and ref names; pub0_scan.py must
# find every planted (pattern, place).  Usage: sh pub0_control.sh W   (W = the work folder holding pub0_scan.py)
# Prints the scan output; exit 0 only if every expected hit was found (the scan's own exit is then 1).
set -eu
W=$1
CT="$W/control"
rm -rf "$CT"
mkdir -m 700 "$CT" "$CT/dmi"
cat > "$CT/fake_ids.json" <<'EOF'
{"schema": "board-ids/1", "read_at": "fake", "values": {"Hostname": ["fakehost7z"], "board_id": ["7a3b9c1d2e4f5061"], "BOARD_ID": [], "BOARD_ID_HIGH": ["0x4a5"], "BOARD_ID_LOW": ["0x1c2d3e4f"], "ASIC_ID": [], "ASIC_ID_HIGH": ["0x5e6f7a8b"], "ASIC_ID_LOW": ["0x9cad1b2e"]}}
EOF
printf 'FAKEBOARD-Z990\n' > "$CT/dmi/board_name"
printf 'FAKEBOARD-Z990\n' > "$CT/dmi/product_name"
export GIT_AUTHOR_NAME=fakeusr9q GIT_AUTHOR_EMAIL=fakeusr9q@fakehost7z
export GIT_COMMITTER_NAME=fakeusr9q GIT_COMMITTER_EMAIL=fakeusr9q@fakehost7z
g() { git -c core.hooksPath=/dev/null -c commit.gpgsign=false -c tag.gpgsign=false -C "$CT/repo" "$@"; }
git init -q "$CT/repo"
cat > "$CT/repo/data.txt" <<'EOF'
path /home/fakeusr9q/x by fakeusr9q on FAKEHOST7Z
ids 7a3b9c1d2e4f5061 0x1c2d3e4f 0x5e6f7a8b 0x9cad1b2e joined 4a51c2d3e4f 5e6f7a8b9cad1b2e short 0.1189 s
{"board_id": "7a3b9c1d2e4f5061", "ASIC_ID": "REDACTED"}
board fakeboard-z990 pci 0000:01:00.0 bus_id
<fake token: ghp_ + 36 alphanumeric characters>
<fake private-key header: 5 hyphens, the words BEGIN OPENSSH PRIVATE and KEY, 5 hyphens>
<fake GPU UUID: GPU- + 8 hex digits + - + 4 hex digits> <fake MAC: 6 colon-separated hex pairs> <fake home path of another user: /home/ + a name + /x> <fake e-mail: a name at example.com>
EOF
printf 'x\n' > "$CT/repo/fakeusr9q-7a3b9c1d2e4f5061-fakehost7z.txt"
g add -A
g commit -q -m "add /home/fakeusr9q/ from fakehost7z" -m "board 7a3b9c1d2e4f5061 asic 9cad1b2e"
g tag -a rel-fakehost7z -m "tag of 7a3b9c1d2e4f5061 on fakehost7z"
g branch fakeusr9q-0x1c2d3e4f
cat > "$CT/expect.txt" <<'EOF'
home_path blob
home_path commit_msg
login_name/word blob
login_name/substring blob
login_name/word tree_name
login_name/word commit_msg
login_name/word commit_ident
login_name/word tag_tagger
login_name/word ref_name
host_name/word blob
host_name/substring tree_name
host_name/word commit_msg
host_name/substring commit_ident
host_name/word tag_msg
host_name/word tag_hdr
host_name/word ref_name
id.Hostname blob
id.board_id blob
id.board_id tree_name
id.board_id commit_msg
id.board_id tag_msg
id.BOARD_ID blob
id.BOARD_ID_LOW blob
id.BOARD_ID_LOW ref_name
id.ASIC_ID blob
id.ASIC_ID_HIGH blob
id.ASIC_ID_LOW blob
id.ASIC_ID_LOW commit_msg
id.BOARD_ID_HIGH/short blob
id_field_with_value blob
motherboard_model blob
pci_bus_address blob
bus_id_key blob
token_like/ghp_ blob
private_key_block blob
gpu_uuid blob
mac_address blob
EOF
rc=0
python3 -I "$W/pub0_scan.py" "$CT/repo" --ids "$CT/fake_ids.json" --home /home/fakeusr9q --login fakeusr9q \
    --host fakehost7z.example --dmi-dir "$CT/dmi" --identities-out "$CT/identities_control.txt" \
    --expect "$CT/expect.txt" || rc=$?
echo "control scan exit $rc (1 expected: the planted values are redacted-pattern hits; 3 = a planted hit missed)"
rm -rf "$CT"
[ "$rc" -eq 1 ]
```

## 사용자가 결정할 것

고르지 않고 사실과 선택지만 적습니다.

1. **커밋의 이름과 이메일.** 사실: 커밋 44개와 태그가 한 신원을 씁니다. 주소는 공개 메일 서비스의 주소이고 `users.noreply.github.com` 주소가 아닙니다. 이름은 `origin`의 소유자 이름과 같습니다. 이름과 주소는 파일 내용에도 있습니다(3.5.1: 이름 blob 40개 46곳, HEAD에서 `port/LOG.md` 40줄, `port/results/P-0.md` 350줄, `port/results/P-0_verify.md` 130, 164줄; 주소 `port/results/P-0_verify.md` 165줄과 옛 판 1개). 그래서 커밋 메타데이터만 바꾸면 내용 속의 것은 남습니다. 기존 커밋이나 blob을 바꾸는 것은 모두 이력 고치기이고, 이번 작업에서는 금지돼 있으며, 모든 커밋 id와 태그를 바꿉니다. 비공개 저장소에는 `ab24d43`까지 이미 올라가 있습니다. 선택지: (a) 그대로 둠. (b) 앞으로의 커밋만 다른 주소(예: GitHub noreply 주소)로 씀. 기존 커밋과 내용은 그대로 남음. (c) 기존 커밋의 신원과 내용 속의 이름·주소를 이력 고치기로 바꿈. 이미 올라간 원격에는 강제 push가 필요함. (d) 내용 속의 이름·주소만 새 커밋으로 고침. 옛 판은 이력에 남음.
2. **태그 메시지의 tt-metal 표기.** 사실: 사용자는 "tt-metal pin (v0.78.0-dev20260820)"이라고 적었고, 고정한 커밋 `8b98410e730`은 그 태그보다 25커밋 뒤입니다(`v0.78.0-dev20260820-25-g8b98410e730`). 태그 메시지에는 둘 다 적혀 있습니다. 태그는 로컬에만 있습니다. 선택지: 메시지 그대로 / 다른 문구로 태그를 다시 만듦(태그를 지우거나 옮기는 일은 이번 작업에서 금지됨).
3. **새 커밋과 태그의 push.** 사실: push는 사용자가 합니다. `c42098c`와 태그는 push하지 않았습니다. `git push <원격> main`은 태그를 보내지 않습니다. 태그는 따로(`git push <원격> port-baseline`) 보내야 올라갑니다. `port/PUBLISH_CHECK.md` 4절의 점검은 push할 때마다 합니다. 스캔 B가 지금 상태에 대한 그 점검이고(클론 B 595개 = `main`의 594개 + 태그 객체 1개, 모두 0건), `git rev-parse main`이 `c42098c3bcb46650ed6c38e847461fdfaa0ae4c3`이고 태그가 `f013c1e`인 동안에만 맞습니다. 스캔 B는 4절 1의 `main`만 받는 방식이 아니라 모든 참조를 받는 `git clone --no-local`로 했습니다. 선택지: `main`만 push / `main`과 태그를 push / push하지 않음.
4. **아직 커밋하지 않은 파일.** 사실: `port/results/PUB-0.md`(이 문서), `port/results/PUB-0_verify.md`, `port/results/board_ids/ids_20261211_083621.log`, `_ttsmi.err`, `_ttsmi.json`, `_ttsmi_check.txt`는 추적하지 않는 상태이고 `port/results/board_ids/events.log`는 수정 상태입니다. 스캔 B에 들어 있지 않습니다. 내용 검사 결과로 있는 것: `PUB-0_verify.md`, 실행 파일 넷, `events.log`에 대한 `redact_paths.py --check` `0 of 6 file(s) …`, `exit 0`(08:56), 이 문서에 대한 `--check`(검증 절과 끝 확인). 그 뒤에 바뀐 것: `PUB-0_verify.md`에 2차·3차가 더해졌고, 이 문서의 "검증" 절이 채워졌고, `port/LOG.md`에 이 작업의 항목(2026-12-11 09:05)이 더해져 수정 상태입니다. 조율 세션이 09:05 뒤에 이 일곱 파일과 `port/LOG.md`를 함께 다시 검사했습니다(`redact_paths.py --check`, `0 of 8 file(s) …`, `exit 0`). 커밋하면 pre-commit 훅이 스테이징된 내용을 다시 봅니다. 2026-12-08의 같은 실행 폴더는 커밋돼 있습니다(`56e4daf`). 선택지: 모두 커밋 / 일부 커밋 / 커밋하지 않음. 커밋하면 그 커밋에 대해 4절의 점검을 다시 합니다.
5. **추적하지 않고 무시하지도 않는 폴더 `.vscode/`, `probe/`, `vggt-omega/`.** 사실: `git add -A`는 이것들을 스테이징합니다. `.vscode/`는 파일 1개. `probe/`는 무시되지 않는 파일 69개(`.log` 26, `.py` 16, `.md` 9, `.json` 9, `.csv` 8, `.sh` 1), 합 228,938,069 B. `vggt-omega/`는 안에 `.git`이 있는 저장소입니다(`git status`에 한 항목으로 나옴). 추적하는 문서(`port/CONTEX.md`, `port/LOG.md`, `port/results/P-0_verify.md`)가 `probe/REPORT.md`, `probe/reuse_table.md`를 가리킵니다. 두 파일은 작업 트리에 있고 저장소에는 없습니다(추적 안 됨, 무시 안 됨). 선택지: `.gitignore`에 더함 / 일부를 커밋 / 그대로 둠.
6. **README의 낡은 줄(4절 (b)).** 사실: `## Project structure`의 `.gitignore` 주석은 패턴 다섯을 적고 `.gitignore`에는 열둘이 있습니다. `port/` 줄은 무시 대상이고 저장소에 없는 `profile/`을 적고, `device/`, `CONTEX.md`, `PUBLISH_CHECK.md`를 적지 않습니다. 선택지: 새 커밋으로 고침(그 뒤 4절의 점검을 다시 함) / 그대로 둠.
7. **README 상태 절에 더해진 것(4절 (a)).** 사실: 사용자가 적은 네 항목 밖에 `real_tabletop` 문장, 나머지 P-4 실행의 범위 줄, "Not done in this stage" 목록, P-0~P-3 결과를 가리키는 줄과 "in Korean", `port/profile/`을 커밋하지 않는다는 말, `###` 소제목, "the project owner's judgement"라는 표현이 들어 있습니다. 1차 검토 뒤의 수정 셋은 2차 검증에서 재검증됐습니다(4절). 선택지: 그대로 둠 / 일부를 뺌.
8. **`port/LOG.md`의 불일치(2.3절).** 사실: 1283줄이 없는 제목 "15:07 항목"을 가리킴. 1283줄의 "필드별 개수와 길이는 같음"이 숫자 여섯만 적고, 옛 목록에는 `ASIC_ID`의 빈 값 표시 낱말(4자)이 있었으며 옛 길이는 대부분 적혀 있지 않음. 1286줄 "지금까지 커밋은 하지 않았습니다"와 커밋 `99a6da3`(15:01:18). 16:24 검색의 출력과 명령은 저장소에 없음. 선택지: LOG에 정정 항목을 더함 / 그대로 둠.
9. **짧은 검색어와 필드 이름 뒤 값의 행.** 사실: `BOARD_ID_HIGH`의 짧은 검색어(3개)가 토큰 단위로 blob 12개 30곳에 나옵니다(3.4의 경로들). `id_field_with_value`는 blob 7개 58곳이고 모두 목록의 값과 같지 않습니다(테스트 파일 여섯 판과 `port/results/PUBLISH_tools_verify.md`). 이번 점검은 이 곳들을 판정하지 않았습니다. 선택지: 그대로 둠 / 사용자가 걸린 곳을 직접 봄.
10. **가리지 않는 두 항목의 참고 수.** 사실: 메인보드 모델 blob 22개 22곳, PCI 주소 blob 111개 163곳, `bus_id` blob 123개 247곳(스캔 A, B 같음). 가리지 않는 것은 사용자 결정(2026-12-08)입니다. 선택지: 결정대로 둠 / 결정을 다시 봄(옛 커밋에도 있으므로 바꾸려면 이력 고치기가 필요함).
11. **2026-12-08과 2026-12-11의 id 값.** 사실: 두 목록의 값이 같은지는 견주지 않았습니다. 옛 목록은 2026-12-11 읽기로 바뀌어 남아 있지 않습니다. 필드별 개수와 길이(실행 로그 2-9줄)는 `cmp`로 같습니다. 스캔 A, B는 2026-12-11 목록으로 했습니다. 선택지: 기록으로 둠(옛 값으로 다시 견줄 방법은 없음).
12. **GitHub 쪽.** 사실: 이 점검은 비공개 저장소에 push한 뒤에 했고, GitHub에 실제로 있는 참조·태그·이슈·PR·설명은 보지 않았습니다(네트워크 원격에 접속하지 않음). 선택지: 사용자가 GitHub 쪽을 직접 확인 / 확인하지 않음.
