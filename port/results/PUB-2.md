# PUB-2: 가짜 값 제거, Apache-2.0 고지 보완, 문서 커밋, 재스캔

2026-12-11 13:25~13:42 KST(1, 2번의 실행: 조율 세션, 구현·검증 에이전트), 13:43~13:51 KST(스캔 E와 이 문서, `date`), 구현 에이전트. 1, 2번은 조율 세션이 실행했습니다. 이 문서는 조율 세션이 알려 준 사실과, 이 에이전트가 읽기 전용 git으로 다시 확인한 것을 적습니다. 다시 확인하지 못한 것은 그렇다고 적습니다. 검증: `port/results/PUB-2_verify.md`(별도 검증 에이전트, 1차는 이력 고치기·2번 초안·3번 문서의 관문).

이 문서는 그것을 담는 커밋보다 먼저 쓰였습니다. 그 커밋의 해시, 그 커밋에 대한 마지막 스캔(4.2절), 임시 폴더 삭제(5절)는 커밋 뒤에 작업 트리의 이 파일에 채우며, 채운 글은 커밋되지 않습니다.

**커밋 뒤에 채운 것(커밋되지 않음, 2026-12-11 14:04, 조율 세션)**: 이 문서를 담은 커밋은 `5b5409afb43474d699d6320fd9e1dfd23badb5c7`이고 이것이 마지막 HEAD입니다. 마지막 스캔(스캔 F, 4.2절)은 `main` = `5b5409afb43474d699d6320fd9e1dfd23badb5c7`, 태그 `port-baseline` = `f013c1e958a617a6860bdc76ecd469384fb71c4a` → `ab24d4344561a06ad1db4650eb0fe0df9e64d711`에 대해 통과했습니다: 새 클론의 객체 639개(blob 359, tree 228, commit 51, tag 1), 도구 `0 of 639 object(s) …`·`0 of 288 file(s) …`(둘 다 `exit 0`), 가리는 대상 패턴 0건, `token_like`와 `private_key_block`은 모든 객체에서 0건, `main`의 커밋 51개 각각의 트리에서도 0건. 검증 에이전트가 자기 클론에서 따로 한 스캔도 같은 수입니다. 임시 폴더는 14:03:28에 지웠습니다(5절). 이 채운 글들(이 문단, 요약 표 5행, 3절의 커밋 해시, 4.2절, 5절)은 스캔 F에 들어 있지 않습니다.

이 문서에는 식별자의 값(홈 경로, 로그인 이름, 호스트 이름, 보드·ASIC id, 커밋 작성자의 이름·이메일)을 적지 않습니다. 대조 스크립트의 가짜 값은 종류와 길이, 또는 자리표시로만 적습니다. 스크립트의 전문은 싣지 않습니다. 경로는 `~/...`, 저장소 기준 경로, 또는 `$S/...`(`$S`는 저장소 밖의 임시 폴더, 권한 700)로 적습니다.

## 요약

| 항목 | 결과 | 절 |
|---|---|---|
| 1 가짜 값 제거 | 조율 세션이 `origin/main..main`의 커밋 여섯 가운데 `PUB-0.md`를 담은 다섯을 다시 만들었습니다(13:36:18~13:36:19, `c42098c`는 그대로). `PUB-0.md` 부록의 대조 스크립트에서 가짜 값 세 줄을 설명 자리표시로 바꾸고 부록 머리에 문단 하나를 더했으며, `port/LOG.md`의 한 줄(1642줄)을 고쳐 썼습니다. `origin/main`은 `main`의 조상이고 태그 객체는 그대로입니다. 토큰 형태와 개인 키 형태가 트리에 있는 커밋: `main`의 50개 가운데 0개(대조: 옛 끝 `c23e647`에서는 `PUB-0.md` 1곳씩). 옛 커밋 다섯은 로컬 객체 저장소와 reflog에 남아 있고, 새 클론에는 없습니다. | 1 |
| 2 Apache-2.0 고지 보완 | `4fc892b`(13:42:23, 훅 `0 of 284 file(s) …`): `NOTICE` +3 -2, `README.md` +9(`## Acknowledgements`), `models/tests/test_ttvggt_runner_host.py` +2(머리 두 줄). 그 테스트 파일만 pytest 한 번: `70 passed in 5.41s`. 조율 세션의 선택 다섯(i~v)은 결정 항목에도 있습니다. | 2 |
| 3 문서 커밋 | 한 커밋에 다섯 파일: `PUB-1.md`, `PUB-1_verify.md`, 이 문서(사용자의 셋)와 `PUB-2_verify.md`, `port/LOG.md`의 PUB-2 항목(조율 세션이 더함). `PUB-1.md`는 2,081줄에서 1,054줄로(스크립트 전문 여덟과 긴 here-document 넷을 한 줄로), `PUB-1_verify.md`는 473줄에서 475줄로(개인 키 머리줄 하나를 자리표시로, 머리 문단 하나). 커밋 해시는 커밋 뒤에 채웁니다. | 3 |
| 4 새 클론 스캔 | 스캔 E(`main` = `4fc892b`, 문서 커밋 전): 클론 630 = 실제 저장소의 모든 참조에서 닿는 것 630(blob 354, tree 225, commit 50, tag 1). 도구 `0 of 630 object(s)`, `0 of 284 file(s)`, 둘 다 `exit 0`. 가리는 대상 패턴 0, `token_like` 일곱 행과 `private_key_block` 모든 곳 0, 대조 63/63, 6/6, 37/37. 스캔 D(`c23e647`, 623)와의 차이는 들어온 객체 23개와 나간 객체 16개로 모두 설명됩니다(4.1). 마지막 스캔은 커밋 뒤에 채웁니다. | 4 |
| 5 임시 폴더 삭제 | (커밋 뒤에 채움) 14:03:28에 임시 폴더 전체를 지웠습니다(파일 691개, 15,759,557 B). 남은 것 없음. | 5 |

## 옛 해시와 새 해시

작성자와 작성 시각, 메시지는 짝마다 같습니다(값은 견주기만 함). 커미터 시각만 새 값입니다. 날짜는 모두 2026-12-11, KST.

| 옛 커밋 | 새 커밋 | 제목 | 작성 시각 | 커미터 시각(옛 → 새) | 내용의 차이(옛 트리 → 새 트리) |
|---|---|---|---|---|---|
| `c42098c3bcb46650ed6c38e847461fdfaa0ae4c3` | 같음 | `docs: update README status with P-4 and P-5 results` | 08:53:56 | 그대로 | 없음(다시 만들지 않음) |
| `72173a65fd13ee734c9c49cb857345abf8f904ea` | `a4596314e921617fad9efcd7afeb60599900d5f2` | `docs: PUB-0 pre-publication check, verification and id re-read run` | 09:21:15 | 09:21:15 → 13:36:18 | `port/results/PUB-0.md` |
| `5a634e3f906827935588d02ff94078a3fbaa49c7` | `0385f4c3ecd46c7232f65008bbedd3dba85e980e` | `chore: ignore editor settings, upstream clone and probe folder; add probing report and reuse table` | 09:40:26 | 09:40:26 → 13:36:18 | `port/results/PUB-0.md` |
| `c2c18b2296ab813372b20a3732ed5f231db8f2e2` | `c5218e20015ab38994f0cd1078b031a4a88bce30` | `docs: align README project structure with the repository` | 09:40:27 | 09:40:27 → 13:36:19 | `port/results/PUB-0.md` |
| `ebb576344809dfc3a1b7e0c70dc5bfafb41678df` | `8a7afb39bdee2a47f84e1cd4a6bd7061751b5792` | `docs: log PUB-1 instruction and corrections to the 2026-12-08 16:24 entry` | 09:41:26 | 09:41:26 → 13:36:19 | `port/results/PUB-0.md` |
| `c23e647ee4714cc13f7c160311e1e4aa3c63b51d` | `f570dd65efdc7433a938ef7c6793e1a4c7001b14` | `docs: log a correction to the PUB-1 entry and a note on the PUB-0 control values` | 09:53:38 | 09:53:38 → 13:36:19 | `port/LOG.md`, `port/results/PUB-0.md` |
| (새 커밋) | `4fc892b2fb4bba529711fd5644af71d2dc9c4c3b` | `docs: add Apache-2.0 attribution for the tt-vggt runner test and omega_mirror, README acknowledgements` | 13:42:23 | 13:42:23 | 2절 |

- 제목, 작성 시각, 옛·새 커미터 시각, 부모, `git diff --name-only <옛> <새>`는 이 에이전트가 `git log`, `git rev-parse`, `git diff`로 다시 확인했습니다. 새 다섯 커밋은 각각 바로 앞의 새 커밋을 부모로 가지고, 첫 커밋 `a459631`의 부모는 `c42098c`입니다.
- `PUB-0.md`의 blob: 옛 다섯 커밋은 `ee5999214b8ffd9c1f01d6d621c82a3093b48ed9`(100,107 B, 1,415줄) 하나, 새 다섯 커밋은 `b2b7b9d84b18472e821fa4081ba99d6876cc4821`(100,915 B, 1,417줄) 하나입니다. `port/LOG.md`: 옛 `c23e647`은 `89a788c17b2216589e9067d90fa26a9f5c3109d8`(264,618 B), 새 `f570dd6`과 `4fc892b`는 `53a51620a73e9346223304bee84d797301caca7c`(265,139 B), 둘 다 1,643줄입니다.
- 가운데 세 짝은 커밋 자신의 diff가 같습니다(검증자 G1-2의 patch-id 비교). `--name-only`에 `PUB-0.md`가 나오는 것은 부모의 `PUB-0.md`가 바뀐 결과입니다.

## 1. 가짜 값 제거

### 1.1 범위

사용자 지시: 아직 올리지 않은 `origin/main..main`의 커밋 여섯을 이번 한 번만 고쳐, `port/results/PUB-0.md` 부록의 글자 그대로의 가짜 값을 설명 자리표시로 바꿉니다. 조율 세션은 `git grep`으로 토큰 형태와 개인 키 형태가 `PUB-0.md` 한 파일, `72173a6`~`c23e647` 다섯 커밋에만 있고 `origin/main`의 커밋 43개에는 없음을 확인했습니다. `c42098c`에는 `PUB-0.md`가 없어 그대로 두었습니다. 다섯 커밋의 `PUB-0.md`는 한 blob(`ee59992`)이었습니다.

바꿀 내용(`$S/rewrite/PUB-0.new.md`, `$S/rewrite/LOG.new.md`)은 구현 에이전트가 먼저 저장소 밖에서 만들고 `diff`와 패턴 수로 보였고, 검증 에이전트가 확인한 뒤 조율 세션이 커밋에 넣었습니다.

### 1.2 명령 (조율 세션)

조율 세션이 돌린 명령입니다(이 블록은 조율 세션이 자기 실행 기록에서 옮겨 적었습니다. 출력을 보이는 `echo` 줄과, 훅 출력의 홈 경로를 `~`로 바꾸는 `sed`는 뺐습니다). `S`는 저장소 밖 임시 폴더입니다.

```sh
# 13:36:18~13:36:19, 한 셸에서 차례로 (set -e)
cd ~/tt-vggt-omega
test "$(git rev-parse main)" = c23e647ee4714cc13f7c160311e1e4aa3c63b51d
test "$(git rev-parse origin/main)" = ab24d4344561a06ad1db4650eb0fe0df9e64d711
test -z "$(git status --porcelain --untracked-files=no)"
git switch -q --detach c42098c3bcb46650ed6c38e847461fdfaa0ae4c3
git cherry-pick --no-commit 72173a65fd13ee734c9c49cb857345abf8f904ea
cp "$S/rewrite/PUB-0.new.md" port/results/PUB-0.md
git add port/results/PUB-0.md
git commit -q -C 72173a65fd13ee734c9c49cb857345abf8f904ea
for c in 5a634e3f906827935588d02ff94078a3fbaa49c7 c2c18b2296ab813372b20a3732ed5f231db8f2e2 ebb576344809dfc3a1b7e0c70dc5bfafb41678df; do
  git cherry-pick --no-commit $c && git commit -q -C $c
done
git cherry-pick --no-commit c23e647ee4714cc13f7c160311e1e4aa3c63b51d
cp "$S/rewrite/LOG.new.md" port/LOG.md
git add port/LOG.md
git commit -q -C c23e647ee4714cc13f7c160311e1e4aa3c63b51d

# 13:41:34, 검증 관문(PUB-2_verify.md 1차) 뒤
test "$(git rev-parse HEAD)" = f570dd65efdc7433a938ef7c6793e1a4c7001b14
test "$(git rev-parse main)" = c23e647ee4714cc13f7c160311e1e4aa3c63b51d
git switch -C main f570dd65efdc7433a938ef7c6793e1a4c7001b14
```

- 커밋마다 pre-commit 훅이 돌았습니다(`--no-verify` 없음): 첫 커밋 `0 of 282 file(s) …`, 나머지 넷 `0 of 284 file(s) …`(조율 세션의 기록).
- 실제 저장소의 reflog(`git log -g --format='%gd %h %gs'`, 읽기만)가 이 순서를 담습니다: `HEAD@{7}` `checkout: moving from main to c42098c…`, `HEAD@{6}`~`HEAD@{2}` 새 커밋 다섯(`a459631`, `0385f4c`, `c5218e2`, `8a7afb3`, `f570dd6`), `HEAD@{1}` `checkout: moving from f570dd6… to main`, `HEAD@{0}` `4fc892b`. `main@{1}`은 `branch: Reset to f570dd65efdc7433a938ef7c6793e1a4c7001b14`, `main@{2}`는 옛 `c23e647`입니다.

### 1.3 `port/results/PUB-0.md`에서 바뀐 것

`diff`(옛 blob → 새 blob)는 두 덩어리입니다: `549a550,551`(문단과 빈 줄)과 `1343,1345c1345,1347`(세 줄). 그 밖의 줄은 바이트까지 같습니다. 그래서 548줄 뒤의 줄 번호는 2씩 늘었습니다(대조 스크립트 블록 1319-1397줄 → 1321-1399줄, "사용자가 결정할 것" 1400줄 → 1402줄).

부록 제목 `## 부록: 스캔 스크립트`(548줄) 아래에 넣은 문단(550줄, 글자 그대로):

> **가짜 값은 자리표시로 바꿈, 원 스크립트와 `cmp`로 같지 않음.** 아래 `pub0_control.sh` 블록에서 대조를 위해 심던 가짜 값 세 줄(GitHub 개인 토큰과 같은 형식의 문자열, 개인 키 머리줄, GPU UUID·MAC·다른 사용자 홈 경로·이메일 형태가 든 줄)을 설명 자리표시로 바꿨습니다(PUB-2, 2026-12-11, 사용자 지시). 그래서 그 블록은 그대로 돌리면 그 세 줄에 대한 대조가 맞지 않고, 이 문서의 "검증" 절이 적은 `cmp` 일치는 바꾸기 전의 글에 대한 것입니다. `pub0_scan.py` 블록은 바꾸지 않았습니다.

새 세 줄(1345-1347줄, 글자 그대로. 대조 스크립트가 `data.txt`를 쓰는 here-document 안):

```
<fake token: ghp_ + 36 alphanumeric characters>
<fake private-key header: 5 hyphens, the words BEGIN OPENSSH PRIVATE and KEY, 5 hyphens>
<fake GPU UUID: GPU- + 8 hex digits + - + 4 hex digits> <fake MAC: 6 colon-separated hex pairs> <fake home path of another user: /home/ + a name + /x> <fake e-mail: a name at example.com>
```

옛 세 줄(1343-1345줄, 종류와 길이만):

| 옛 줄 | 길이 | 종류 |
|---|---|---|
| 1343 | 40자 | GitHub 개인 토큰과 같은 형식: `ghp_`와 영숫자 36자(36자가 모두 16진 글자) |
| 1344 | 35자 | 개인 키 머리줄: 하이픈 다섯, 낱말 넷, 하이픈 다섯. 짝이 되는 끝 줄은 없음 |
| 1345 | 75자 | 공백으로 나뉜 넷: GPU UUID 형태(`GPU-`, 16진 8자, `-`, 16진 4자, 17자), MAC 형태(17자), 다른 사용자의 홈 경로 형태(`/home/`, 이름, `/x`, 19자), 예약 도메인 `example.com`의 이메일 형태(19자) |

- 자리표시는 스캔 스크립트의 어느 정규식에도 걸리지 않게 쓰였습니다(아래 1.5와 4.1의 수).
- 부록의 `pub0_scan.py` 블록(새 555-1315줄)은 바꾸기 전과 바이트까지 같고, `pub0_control.sh` 블록(새 1321-1399줄)은 블록 안의 25-27줄만 다릅니다.

### 1.4 `port/LOG.md`에서 바뀐 것

마지막 항목("### 09:54 앞 항목 정정: …")의 "알아 둘 것" 한 줄(1642줄)만 바뀌었습니다. 줄 수는 1,643줄 그대로이고 다른 줄은 바이트까지 같습니다. 옛 줄은 제목에 "커밋 `72173a6`부터 이력에 있음"을 달고 가짜 값의 줄 번호(1343, 1344, 1345줄 등)를 적었으며 "고치지 않았습니다"로 끝났습니다. 새 줄(글자 그대로):

> - **알아 둘 것 (`port/results/PUB-0.md` 부록의 가짜 값)**: 6번 스캔에서 구현 에이전트가 찾았고 조율 세션이 확인했습니다. 이 항목을 처음 쓸 때(09:54) `PUB-0.md`의 부록 "`$W/pub0_control.sh` (대조, 가짜 값만)"에는 대조를 위해 심는 가짜 값이 글자 그대로 들어 있었습니다: GitHub 개인 토큰과 같은 형식·길이의 문자열 하나, 개인 키 머리줄 하나, GPU UUID·MAC·다른 사용자 홈 경로·예약 도메인의 이메일 형태가 든 줄 하나. 모두 지어낸 값이고 실제 자격 증명이 아니었습니다. 가리는 대상 패턴(홈 경로, 이름, id)에는 걸리지 않았습니다. GitHub의 비밀 검사나 push 보호가 반응하는지는 확인하지 못했고(네트워크에 접속하지 않음), 그때는 고치지 않았습니다(이력 고치기가 PUB-1에서 금지됨). **이 문단은 PUB-2(2026-12-11, 사용자 지시: 이번 한 번만 이력 고치기 허용)에서 사실에 맞게 고쳐 쓴 것입니다.** PUB-2에서 `PUB-0.md`를 들여온 커밋부터 이 커밋까지 다섯 커밋을 다시 만들었고, 지금 이력의 `PUB-0.md` 부록에는 그 세 줄 대신 설명 자리표시가 들어 있습니다. 그래서 이 파일의 2026-12-11 "09:41" 항목이 적은 커밋 해시 `72173a6`, `5a634e3`, `c2c18b2`와 이 항목이 처음 적었던 `72173a6`은 고치기 전의 해시이고 지금 이력에는 없습니다. 옛 해시와 새 해시의 대응은 `port/results/PUB-2.md`와 이 파일의 PUB-2 항목에 있습니다.

- 글을 쓰기 전에 확인한 것: `c23e647`의 추적 파일에서 다시 만든 다섯 커밋의 해시가 적힌 곳은 `port/LOG.md` 1611줄(`72173a6`), 1612줄(`5a634e3`), 1613줄(`c2c18b2`, 셋 다 "09:41 PUB-1" 항목)과 1642줄(`72173a6`, `5a634e3`, `c2c18b2`, 이 줄)뿐입니다. `ebb5763`과 `c23e647`은 어느 추적 파일에도, 어느 커밋 메시지에도 없습니다. 그래서 새 줄의 목록은 빠진 것이 없습니다. 이 파일에는 "09:41" 제목의 항목이 둘 있고, 해시는 "09:41 PUB-1" 쪽에 있습니다("09:41 앞 항목 정정"은 다시 만들지 않은 `99a6da3`, `ad31bf6`만 적음).
- 그대로인 해시: `c42098c`(`port/LOG.md` 1572줄, `PUB-0.md`, `PUB-0_verify.md`)는 바뀌지 않았으므로 지금 이력과 맞습니다.

### 1.5 사용자의 확인

- `git merge-base --is-ancestor origin/main main`: 참. `origin/main..main`은 7커밋(`c42098c`, 새 다섯, `4fc892b`).
- 태그: `port-baseline`은 태그 객체 `f013c1e958a617a6860bdc76ecd469384fb71c4a`(종류 `tag`)이고 `ab24d4344561a06ad1db4650eb0fe0df9e64d711`을 가리킵니다. 고치기 전과 같습니다. 참조는 `refs/heads/main`, `refs/remotes/origin/main`, `refs/tags/port-baseline` 셋뿐입니다.
- 커밋마다의 검사(`git grep -l -I -P`를 `git rev-list main`의 커밋 50개에 한 번에 줌. 트리 전체):

  | 정규식 | 걸린 커밋 | 대조: 옛 끝 `c23e647` |
  |---|---|---|
  | 토큰 형태(스캔 스크립트의 일곱 형식: `ghp_`, `gho_`, `github_pat_`, `hf_`, `sk-`, `AKIA`, `xox?-`) | 0 / 50 | `port/results/PUB-0.md` 1줄 |
  | 개인 키 머리줄(하이픈 다섯 포함, 스캔 스크립트의 `PRIVATE_KEY_RE`) | 0 / 50 | `port/results/PUB-0.md` 1줄 |
  | 하이픈 없는 `BEGIN [A-Z ]*PRIVATE KEY` | 0 / 50 | `port/results/PUB-0.md` 1줄 |

  `main`의 커밋 메시지 50개와 태그 메시지에서도 세 정규식 모두 0줄입니다. 검증자 G1-5도 같은 결론입니다(새 끝 `f570dd6`에서 닿는 커밋 49개 0, 옛 끝에서 닿는 커밋의 다섯).
- 스캔 E(4.1): `token_like` 일곱 행과 `private_key_block`이 아홉 곳(blob, 트리 이름, 커밋 신원 줄, 커밋 머리, 커밋 메시지, 태거, 태그 머리, 태그 메시지, 참조 이름) 모두 0/0입니다. `gpu_uuid`, `mac_address`도 0/0입니다.
- 새 클론에 옛 객체가 없음: `git -C "$S/cloneE" cat-file -e <id>`가 옛 커밋 다섯, 옛 `PUB-0.md` blob(`ee59992…`), 옛 `port/LOG.md` blob(`89a788c…`)에 대해 모두 실패했습니다.

### 1.6 바꾼 것과 바꾸지 않은 것

- 바꾼 것: 사용자가 이름을 든 토큰 형태와 개인 키 머리줄, 그리고 셋째 줄(GPU UUID, MAC, 다른 사용자의 홈 경로, 예약 도메인 이메일 형태). 셋째 줄의 형태들은 비밀 검사의 형식이 아닙니다. 조율 세션이 지시의 "비밀 검사가 잡을 형태의 다른 글자 그대로의 값"을 이 줄까지로 읽었습니다(결정 항목 2).
- 바꾸지 않은 것(새 `PUB-0.md`의 대조 스크립트 블록에 그대로 있음): 가짜 로그인 이름의 홈 경로 형태 두 곳(1341, 1351줄. 스캔 E의 `other_home_path` 2곳, 이름 1), JSON 한 줄 안의 가짜 `board_id`(1343줄. `id_field_with_value`의 한 곳), 가짜 이름@가짜 호스트 형태 두 줄(1336, 1337줄. 도메인에 점이 없어 `email_like`에 걸리지 않음), 그 밖의 가짜 id 목록, 가짜 호스트·메인보드 이름, 가짜 파일 이름. 모두 가리는 대상 패턴에 걸리지 않습니다(스캔 E 0건).

### 1.7 로컬 저장소에 남은 옛 커밋

지우지 않았습니다(`git reflog expire`, `git gc` 없음). 숫자는 이 에이전트가 읽기 전용으로 센 것입니다(13:44).

| | 객체 | blob | tree | commit | tag |
|---|---|---|---|---|---|
| 모든 참조에서 닿는 것(`git rev-list --objects --all`) | 630 | 354 | 225 | 50 | 1 |
| 저장된 전부(`git cat-file --batch-all-objects`) | 648 | 356 | 236 | 55 | 1 |
| 참조에서 닿지 않는 것(`git fsck --unreachable --no-reflogs`) | 18 | 2 | 11 | 5 | 0 |
| reflog까지 쳐도 닿지 않는 것(`git fsck --unreachable`) | 2 | 0 | 2 | 0 | 0 |

- 참조에서 닿지 않는 18개: 옛 커밋 다섯, 옛 `PUB-0.md` blob(`ee59992`, 가짜 값이 든 판)과 옛 `port/LOG.md` blob(`89a788c`), 트리 11개. 이 가운데 16개는 reflog(`HEAD@{8}` 등, `main@{2}`)에서 닿습니다. `git cat-file -e c23e647`은 성공합니다.
- reflog까지 쳐도 닿지 않는 트리 둘(278 B, 215 B)은 최상위 트리와 `port` 트리이고, 새 `PUB-0.md` blob과 옛 `port/LOG.md` blob을 담습니다. 마지막 cherry-pick이 `port/LOG.md`를 바꾸기 전에 만든 중간 트리로 보입니다(추론: 담긴 blob 조합이 그때의 색인과 같음). 가짜 값이 든 blob은 담지 않습니다.
- `git count-objects -v`: loose 191, 팩 1개(457개). reflog 59줄(`HEAD` 32, `refs/heads/main` 26, `refs/remotes/origin/main` 1).
- 새 클론(스캔 E)에는 이 객체들이 없습니다(1.5). `git push <원격> main`도 `main`에서 닿는 객체만 보내므로 싣지 않습니다. 이 저장소 폴더를 통째로 복사하면 따라갑니다.

### 1.8 고치기로 사실과 달라진 문장 (고치지 않음)

부록 머리의 새 문단이 `PUB-0.md` 안의 문장을 덮습니다. 다른 파일의 문장은 덮지 않습니다.

| 파일:줄 | 문장 | 달라진 점 |
|---|---|---|
| `port/results/PUB-0.md`:162 | "A3-A5, 대조와 독립 스캔(스크립트 전문은 부록):" | 부록의 대조 스크립트는 이제 전문이 아님(세 줄이 자리표시) |
| `port/results/PUB-0.md`:252 | "…심었습니다(`$W/pub0_control.sh`, 부록). 기대한 (패턴, 곳) 37쌍이 모두 걸렸습니다…" | 부록의 판은 세 줄을 심지 않음. 37/37은 원 스크립트의 결과 |
| `port/results/PUB-0.md`:543 | "부록의 두 코드 블록은 `$W/pub0_scan.py`(761줄), `$W/pub0_control.sh`와 `cmp`로 같음." | 대조 스크립트 쪽은 이제 같지 않음 |
| `port/results/PUB-0_verify.md`:254 | "`sed -n 1306,1384p … > $V/app_ctl.sh; cmp $V/app_ctl.sh $S/pub0_control.sh`도 같음" | 대조 스크립트 쪽은 이제 같지 않음. 적힌 줄 범위는 고치기 전에도 커밋된 판(553-1313, 1319-1397줄)과 달랐음. 지금은 555-1315, 1321-1399줄 |
| `port/results/PUB-0_verify.md`:221 | "최종판 `port/results/PUB-0.md`(1,402줄)" | 고치기 전 1,415줄, 지금 1,417줄 |
| `port/results/PUB-0_verify.md`:262 | "(1387줄, 부록 뒤)" | "사용자가 결정할 것"은 고치기 전 1400줄, 지금 1402줄 |

`PUB-0.md`의 이 세 줄은 548줄 앞이라 번호가 바뀌지 않았습니다. `port/results/PUB-1.md`와 `PUB-1_verify.md`의 본문은 옛 해시(`72173a6`, `5a634e3`, `c2c18b2`, `ebb5763`, `c23e647`)와 옛 `PUB-0.md`의 줄 번호(1316줄, 1339-1349줄 등. 548줄 뒤는 지금 2씩 큼)를 적고, 두 파일의 머리 문단이 그렇다고 밝힙니다. 옛 해시는 위 "옛 해시와 새 해시" 표로만 풀립니다.

## 2. Apache-2.0 고지 보완

커밋 `4fc892b2fb4bba529711fd5644af71d2dc9c4c3b`(2026-12-11 13:42:23 KST, `docs: add Apache-2.0 attribution for the tt-vggt runner test and omega_mirror, README acknowledgements`). 조율 세션이 훅을 거쳐 커밋했습니다(`0 of 284 file(s) …`, `--no-verify` 없음). 바꾼 파일 셋, 14줄 추가, 2줄 삭제(`git show --stat`). 초안은 구현 에이전트가 만들고 검증 에이전트가 관문 G2에서 봤습니다(막힘 0, 고칠 것 0, 참고 3).

`git show 4fc892b -- NOTICE`의 덩어리(글자 그대로):

```diff
@@ -26,7 +26,7 @@ Each one states its origin (changh95/tt-vggt @51e97e7, Apache-2.0) and that it w
 
 Files derived from changh95/tt-vggt @51e97e7
 
-One line per file, in the form "<path in this repo>  <-  <path in tt-vggt>  (modified)".
+One line per file, in the form "<path in this repo>  <-  <path in tt-vggt>[, <second path in tt-vggt>]  (modified)".
 
 models/demos/vggt_omega/tt/ttnn_vggt_omega.py  <-  models/demos/vggt/tt/ttnn_vggt_fused.py  (modified)
 models/demos/vggt_omega/tt/omega_tables.py  <-  models/demos/vggt/tt/fused_tables.py  (modified)
@@ -34,4 +34,5 @@ models/demos/vggt_omega/metrics.py  <-  test_vggt.py  (modified)
 models/tests/fake_ttnn.py  <-  models/tests/fake_ttnn.py  (modified)
 models/tests/test_omega_graph_dryrun.py  <-  models/tests/test_fused_graph_dryrun.py  (modified)
 models/tests/test_omega_host.py  <-  models/tests/test_fused_host.py  (modified)
-models/tests/omega_mirror.py  <-  models/tests/test_fused_host.py  (modified)
+models/tests/omega_mirror.py  <-  models/tests/test_fused_host.py, models/demos/vggt/tt/ttnn_vggt_fused.py  (modified)
+models/tests/test_ttvggt_runner_host.py  <-  test_vggt.py  (modified)
```

`git show 4fc892b -- README.md`의 덩어리(글자 그대로. 덩어리 안에 들여 쓴 ``` 줄이 있어 백틱 네 개로 묶음):

````diff
@@ -96,6 +96,15 @@ tt-vggt-omega/
   golden/                      # reference tensors, never committed
 ```
 
+## Acknowledgements
+
+This port adapts [changh95/tt-vggt][tt-vggt] @ `51e97e7`, which runs VGGT-1B on one p150a.
+The tt-vggt README at that commit lists the following credits (the local path given in its third item is omitted here):
+
+- **VGGT model**: Meta AI, `facebookresearch/vggt`, Apache 2.0.
+- **Tenstorrent SDK** (`tt-metal`, `tt-nn`): Tenstorrent, Apache 2.0.
+- **Sibling `mast3r` port** on the same hardware provided the ttnn layout-handling pattern reference.
+
 ## License
 
 This repository as a whole is distributed under the FAIR Noncommercial Research License in [`LICENSE`](./LICENSE).
````

`git show 4fc892b -- models/tests/test_ttvggt_runner_host.py`의 덩어리(글자 그대로):

```diff
@@ -1,3 +1,5 @@
+# Contains code derived from changh95/tt-vggt @51e97e7, test_vggt.py (Apache-2.0; see NOTICE, third_party/APACHE-2.0.txt).
+# Modified (수정함) in tt-vggt-omega.
 """Host tests of ``port/device/ttvggt_runner.py`` (P-4 tt-vggt runner, design sections 4-6).  No device, no real
 ttnn, no ``~/tt-vggt``: every test builds its own stand-ins in a temporary directory.
 
```

- pytest(조율 세션이 알려 준 것, 한 프로세스, 이 파일만): `PYTHONDONTWRITEBYTECODE=1 ~/tt-metal/python_env/bin/python -m pytest -q -p no:cacheprovider models/tests/test_ttvggt_runner_host.py` → `70 passed in 5.41s`. 70은 커밋된 이 파일에 대해 `port/results/P-4_tools_verify_ttvggt.md` 174줄이 적은 수와 같습니다. 새 캐시 파일 없음.
- README의 `[tt-vggt]` 링크 정의는 같은 파일 123줄에 이미 있습니다(`https://github.com/changh95/tt-vggt`).

조율 세션의 선택(사실로 적음. 결정 항목 3):

- (i) 테스트 파일 머리 1줄은 "Derived from …"이 아니라 "Contains code derived from …"입니다. 이 파일에서 `test_vggt.py`에서 온 것은 가짜 내보내기본 안의 `pcc`, `multi_pcc` 본문뿐이기 때문입니다.
- (ii) 머리 2줄은 "Modified (수정함) in tt-vggt-omega."이고 "for VGGT-Omega"를 붙이지 않았습니다.
- (iii) `NOTICE`는 파일마다 한 줄을 지킵니다. `omega_mirror.py` 줄이 원본 둘을 적고, 형식 문장에 "[, <second path in tt-vggt>]"를 더했습니다.
- (iv) README `## Acknowledgements`는 `## License` 앞에 있습니다. Credits 1, 2번 항목은 tt-vggt `51e97e7`의 README 419, 420줄과 글자까지 같습니다. 3번 항목은 원본 421-423줄입니다: 421-422줄의 글("**Sibling `mast3r` port** on the same hardware provided the ttnn" / "layout-handling pattern reference")을 한 줄로 잇고 마침표로 끝냈으며, 423줄의 괄호 안 글, 곧 tt-vggt 작성자 기기의 경로는 뺐습니다. 절의 둘째 문장이 뺐다고 밝힙니다.
- (v) 일곱 파일의 머리에 수정 날짜를 달지 않았습니다(사용자 지시).

## 3. 문서 커밋

한 커밋에 다섯 파일이 들어갑니다(조율 세션이 커밋함):

- 사용자가 지시한 셋: `port/results/PUB-1.md`, `port/results/PUB-1_verify.md`, `port/results/PUB-2.md`(이 문서).
- 조율 세션이 더한 둘: `port/results/PUB-2_verify.md`, `port/LOG.md`의 PUB-2 항목.

PUB-1 두 파일의 정리(다른 구현 에이전트가 하고 검증 에이전트가 관문 G3에서 봄: 막힘 0, 고칠 것 0, 참고 3). 이 에이전트가 다시 센 수(13:46, 작업 트리):

| 파일 | 줄 수(정리 전 → 지금) | 바꾼 것 | 토큰 형태 / 개인 키 머리줄 / 하이픈 없는 `BEGIN … PRIVATE KEY` |
|---|---|---|---|
| `port/results/PUB-1.md` | 2,081 → 1,054 | 스크립트 전문 여덟을 줄 수와 sha256을 적은 한 줄씩으로, 15줄이 넘는 here-document 본문 넷을 한 줄 자리표시로, 머리 문단 하나 더함 | 0 / 0 / 0 |
| `port/results/PUB-1_verify.md` | 473 → 475 | 개인 키 머리줄 하나를 자리표시로, 머리 문단 하나 더함(스크립트 글은 없었음) | 0 / 0 / 0 |

- 정리 전 줄 수는 정리한 에이전트가 남긴 사본(`$S/trim/PUB-1.before.md`, `$S/trim/PUB-1_verify.before.md`)을 센 것입니다. `PUB-2_verify.md`(이 문서를 쓸 때 142줄)도 세 칸 모두 0입니다.
- 옛 `PUB-0.md`의 가짜 세 줄(줄 전체, 그리고 셋째 줄의 네 낱말 하나하나)을 바이트열로 찾은 수: 작업 트리의 `PUB-1.md`, `PUB-1_verify.md` 모두 0.
- 두 파일의 본문은 옛 해시와 옛 줄 번호를 그대로 적습니다(1.8). 고치지 않았습니다.

커밋 해시: `5b5409afb43474d699d6320fd9e1dfd23badb5c7`(2026-12-11 14:00:33 KST, `docs: PUB-1 and PUB-2 reports and verification, PUB-2 log entry with the commit hash mapping`). 조율 세션이 훅을 거쳐 커밋했습니다(`0 of 288 file(s) …`, `--no-verify` 없음). `git show --stat`: `5 files changed, 2214 insertions(+)`. 이 줄은 커밋 뒤에 채운 글이고 커밋되지 않았습니다.

## 4. 새 클론 스캔

### 4.1 스캔 E (문서 커밋 전, main = 4fc892b...)

**스캔 E는 `main` = `4fc892b2fb4bba529711fd5644af71d2dc9c4c3b`, 태그 `port-baseline` = 태그 객체 `f013c1e958a617a6860bdc76ecd469384fb71c4a` → `ab24d4344561a06ad1db4650eb0fe0df9e64d711`에 대해서만 맞습니다.** 문서 커밋 뒤의 `main`에는 맞지 않습니다(그 스캔은 4.2). 추적하지 않는 파일(`PUB-1.md`, `PUB-1_verify.md`, `PUB-2_verify.md`, 이 문서)과 GitHub 쪽(접속하지 않음)은 다루지 않습니다. 시작 13:43:54 KST, 대조와 스캔 13:44:34~13:44:37.

방법은 PUB-0의 스캔 A, B와 PUB-1의 스캔 C, D와 같습니다. 스크립트 둘은 고치기 전 `PUB-0.md`(옛 blob `ee59992`) 부록의 코드 블록을 바이트 그대로 잘라 낸 것입니다(`pub0_scan.py`는 553-1313줄, `pub0_control.sh`는 1319-1397줄). `$S/scripts/pub0_scan.py`(761줄, 36,199 B, sha256 `7695c5a2c148ef03eb0b797755d277c70920095b89d9e51e099b2987731cb97f`), `$S/scripts/pub0_control.sh`(79줄, 3,173 B, sha256 `520b91e70609ad3c6947b213f9c63ad28a74a95729ffb8d9ca92518c7bcbf672`). 두 sha256과 크기는 `PUB-1.md` 6절 머리가 적은 값과 같습니다. 대조 스크립트는 고치기 전의 판이므로 가짜 값을 일회용 저장소(`$S/scripts/control`, 스크립트가 만들고 지움)에만 심습니다.

- 클론: `git clone --no-local "$PWD" "$S/cloneE"`. 클론의 참조 `refs/heads/main`, `refs/remotes/origin/HEAD`, `refs/remotes/origin/main` → `4fc892b…`(commit), `refs/tags/port-baseline` → `f013c1e…`(tag). HEAD = `refs/heads/main` = `4fc892b2fb4bba529711fd5644af71d2dc9c4c3b`. 팩 1개, loose 0. `git fsck --unreachable --no-reflogs` 0줄.
- 실제 저장소의 참조: `refs/heads/main` → `4fc892b…`, `refs/remotes/origin/main` → `ab24d43…`, `refs/tags/port-baseline` → `f013c1e…`(tag). 작업 트리: `?? port/results/PUB-1.md`, `?? port/results/PUB-1_verify.md`, `?? port/results/PUB-2_verify.md`뿐.

| | 객체 | blob | tree | commit | tag |
|---|---|---|---|---|---|
| 클론 `cat-file --batch-all-objects` | 630 | 354 | 225 | 50 | 1 |
| 실제 저장소 `rev-list --objects --all`(모든 참조에서 닿는 것) | 630 | 354 | 225 | 50 | 1 |
| 실제 저장소 `cat-file --batch-all-objects`(저장된 전부, 1.7) | 648 | 356 | 236 | 55 | 1 |

`main`에서만 닿는 객체는 629개입니다(`git rev-list --objects --no-object-names main | wc -l`). 클론의 630개와의 차이 1은 태그 객체입니다.

검토받은 도구(클론 E 안의 사본, 글자 그대로):

```
note: board ids: 17 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked
0 of 630 object(s) name the home path, login, host or a board id
exit 0
note: board ids: 17 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked
0 of 284 file(s) name the home path, login, host or a board id
exit 0
```

통과 조건:

- `port/PUBLISH_CHECK.md` 4절 2: 두 명령 모두 마지막 줄 `0 of N …`과 `exit 0`: 예. `--objects`의 `N`(630) = 클론의 객체 수(630), 0 아님: 예(4절 1의 `main`만 받는 클론이라면 629). 두 명령 모두 `note: board ids: 17 search term(s) checked`(0 아님): 예. 284는 HEAD의 추적 파일 수입니다(`git -C "$S/cloneE" ls-tree -r HEAD --name-only | grep -c ''` = 284).
- 사용자가 더한 조건: `token_like`(일곱 행)와 `private_key_block`이 모든 곳에서 0: 예(아래 표, 1.5의 커밋마다 검사 0 / 50).

대조와 독립 스캔: `sh "$S/scripts/pub0_control.sh" "$S/scripts"` → `control exit 0`(대조 저장소의 스캔은 기대대로 `control scan exit 1`, `control: 37 of 37 expected (pattern, place) hits found`, `matcher control: 63 of 63 terms found`, `matcher control (id_field_with_value): 6 of 6 list values judged real; REDACTED counted: no`). `python3 -I "$S/scripts/pub0_scan.py" "$S/cloneE" …` → `scan exit 0`, 마지막 줄 `exit status: 0 (no redacted hit)`. 출력 `$S/scanE.out`(198줄)과 `$S/control_E.out`(187줄)에는 값이 없습니다: 같은 셸에서 홈 경로, 로그인 이름, 호스트 이름을 메모리로 읽어 센 수가 모두 0이고, 커밋 신원의 이름·주소 2개도 0이며, 도구 `--check`가 `0 of 2 file(s)`, `exit 0`입니다. `$S/identities_E.txt`는 모드 600이고 출력하지 않았습니다.

| 수 | 스캔 D (`c23e647`) | 스캔 E (`4fc892b`) | 차이와 이유 |
|---|---|---|---|
| 클론의 객체 | 623 | 630 | +7 = 들어온 23 − 나간 16 |
| blob / tree / commit / tag | 351 / 222 / 49 / 1 | 354 / 225 / 50 / 1 | blob +5 −2, tree +12 −9, commit +6 −5 |
| 실제 저장소: 모든 참조 / 저장된 전부 / `main`만 | 623 / 623 / 622 | 630 / 648 / 629 | 저장된 전부의 +18은 참조에서 닿지 않는 옛 객체(1.7) |
| `--objects` / `--tracked`의 N | 623 / 284 | 630 / 284 | +7 / 0(`4fc892b`는 새 파일 없음) |
| 참조 이름 | 6 | 6 | 0 |
| 실제 저장소 reflog 줄 | 49 | 59 | +10: `HEAD` +8(떨어진 HEAD로 1, 새 커밋 5, `main`으로 1, `4fc892b` 1), `main` +2(`switch -C` 1, `4fc892b` 1) |
| 가리는 대상 패턴(13행 × 9곳) | 모두 0/0 | 모두 0/0 | 0 |
| `id.BOARD_ID_HIGH/short` | 12/30 | 12/30 | 0(걸린 blob 가운데 들어오거나 나간 것 없음) |
| `id_field_with_value` | 8/59 | 8/59 | 0: 옛 `PUB-0.md`의 1곳이 나가고 새 `PUB-0.md`의 같은 줄(가짜 `board_id`, 1343줄)이 들어옴 |
| `motherboard_model` | 22/22 | 22/22 | 0 |
| `pci_bus_address` | 118/171 | 118/171 | 0: 나감 2(옛 `PUB-0.md` 1, 옛 `port/LOG.md` 1), 들어옴 2(새 판의 같은 줄) |
| `bus_id_key` | 131/275 | 131/275 | 0: 나감 2/13(옛 `PUB-0.md` 9, 옛 `port/LOG.md` 4), 들어옴 2/13(새 판) |
| `token_like/ghp_` | 1/1 | 0/0 | −1: 옛 `PUB-0.md` 1343줄이 나감. 새 판은 자리표시 |
| `private_key_block` | 1/1 | 0/0 | −1: 옛 `PUB-0.md` 1344줄 |
| `gpu_uuid`, `mac_address` | 각 1/1 | 각 0/0 | −1: 옛 `PUB-0.md` 1345줄 |
| 그 밖의 `token_like`(`gho_`, `github_pat_`, `hf_`, `sk-`, `AKIA`, `xox?-`) | 0 | 0 | 0 |
| `email_like` | 11곳, 6종 | 12곳, 5종 | 나감 1곳 1종(옛 `PUB-0.md` 1345줄의 예약 예시 도메인 주소, 이 blob에만 있던 주소), 들어옴 2곳 0종(새 `models/tests/test_ttvggt_runner_host.py` 651줄: 옛 판 649줄에 있던 예약 도메인 주소와 같은 글, 머리 두 줄로 2줄 밀림. 옛 판도 이력에 남음). 공개 메일 서비스 주소는 1종 그대로 |
| `other_home_path` | 3곳, 이름 2 | 2곳, 이름 1 | 옛 `PUB-0.md`의 3곳이 나가고 새 판의 2곳(1341, 1351줄, 가짜 로그인 이름)이 들어옴. 다른 사용자 이름 하나가 없어짐 |
| 신원: 이름 / 주소 / 쌍 | 1 / 1 / 1 | 1 / 1 / 1 | 0 |
| 커밋(작성자, 커미터) | 49, 49 | 50, 50 | +1(새 다섯이 옛 다섯을 대신하고 `4fc892b` 하나가 더해짐) |
| 시간대 `+0900`(커밋 날짜 칸) | 98 | 100 | +2 |
| 내용 속 커밋 이름 | 43/49 | 43/49 | 0: 옛 `port/LOG.md`(`89a788c`)의 1곳이 나가고 새 판(`53a5162`)의 같은 40줄이 들어옴 |
| 내용 속 커밋 주소 | 2/2 | 2/2 | 0 |
| 서로 다른 경로 / `rev-list` 경로 | 302 / 260 | 302 / 260 | 0 |
| 금지 경로, 5 MB 넘는 blob, 이진 blob | 0, 0, 0 | 0, 0, 0 | 0 |
| blob 크기 합 (B) | 12,081,961 | 12,151,681 | +69,720 = 들어온 blob 다섯 434,445 − 나간 blob 둘 364,725 |
| 가장 큰 blob | `port/LOG.md` 264,618 B | `port/LOG.md` 265,139 B | 새 판 |
| `.git` `du -sb` / 파일 크기 합 (B) | 1,471,286 / 1,401,654 | 1,402,613 / 1,332,981 | −68,673 / −68,673. 객체가 늘었는데 줄었습니다. 클론의 팩 하나가 압축된 결과이고 원인은 보지 않았습니다 |
| 대조(메모리 / 필드 / 가짜 저장소) | 63/63, 6/6, 37/37 | 63/63, 6/6, 37/37 | 0 |

들어오고 나간 객체(`git rev-list --objects c23e647 port-baseline`과 `git rev-list --objects --all`의 집합 차이, 실제 저장소에서 셈):

- 들어온 23: 커밋 6(`a459631`, `0385f4c`, `c5218e2`, `8a7afb3`, `f570dd6`, `4fc892b`), 트리 12, blob 5: `port/results/PUB-0.md` `b2b7b9d`(100,915 B), `port/LOG.md` `53a5162`(265,139 B), `README.md` `01ceea5`(8,016 B), `NOTICE` `9c314bb`(1,960 B), `models/tests/test_ttvggt_runner_host.py` `85be25c`(58,415 B).
- 나간 16: 커밋 5(옛 다섯), 트리 9, blob 2: `port/results/PUB-0.md` `ee59992`(100,107 B), `port/LOG.md` `89a788c`(264,618 B).
- 새 blob 다섯 가운데 `README.md`와 `NOTICE`에는 어느 칸도 걸리지 않았습니다. 새 테스트 파일은 `email_like` 2곳뿐입니다.
- `diff`로 견줄 스캔 D의 출력은 PUB-1 7번에서 지워져 없습니다. 위 표의 D 값은 `PUB-1.md` 6.5절에서 옮겼습니다.

명령(스캔 E, 실행한 그대로. 각 줄의 `S=<임시 폴더>` 대입은 빼고, 임시 폴더의 절대 경로는 `$S`로 적음):

````sh
cd ~/tt-vggt-omega && date '+%H:%M:%S'; git for-each-ref --format='%(refname) %(objectname) %(objecttype)'; git rev-parse HEAD; git --no-optional-locks status --short; sha256sum "$S/scripts/pub0_scan.py" "$S/scripts/pub0_control.sh" | cut -c1-64; test -e "$S/cloneE" && echo "cloneE exists" || git clone --no-local "$PWD" "$S/cloneE" 2>&1 | sed 's#/home/[^ ]*#<path>#g; s#<임시 폴더>#$S#g'; C="$S/cloneE"; git -C "$C" for-each-ref --format='%(refname) %(objectname) %(objecttype)'; git -C "$C" rev-parse HEAD; git -C "$C" symbolic-ref HEAD; git -C "$C" cat-file --batch-all-objects --batch-check | wc -l; git -C "$C" cat-file --batch-all-objects --batch-check | awk '{print $2}' | sort | uniq -c; git -C "$C" count-objects -v | grep -E '^(count|packs|in-pack)'; git -C "$C" fsck --unreachable --no-reflogs 2>&1 | wc -l
cd ~/tt-vggt-omega && git rev-list --objects --no-object-names --all | wc -l; git rev-list --objects --no-object-names --all | git cat-file --batch-check='%(objecttype)' | sort | uniq -c; git rev-list --objects --no-object-names main | wc -l; echo "stored:"; git cat-file --batch-all-objects --batch-check | wc -l; git cat-file --batch-all-objects --batch-check | awk '{print $2}' | sort | uniq -c; git count-objects -v | grep -E '^(count|packs|in-pack|prune-packable|garbage)'; echo "reflog:"; git reflog --all | wc -l; for f in $(find .git/logs -type f | sort); do printf '  %s %s\n' "$(wc -l < "$f")" "${f#./}"; done; echo "fsck --unreachable --no-reflogs:"; git fsck --unreachable --no-reflogs 2>&1 | awk '{print $1, $2}' | sort | uniq -c; echo "fsck --unreachable (reflogs count):"; git fsck --unreachable 2>&1 | wc -l; git stash list | wc -l; git for-each-ref refs/original refs/notes | wc -l
cd ~/tt-vggt-omega && git fsck --unreachable 2>&1 | awk '{print $1, $2}'; git fsck --unreachable 2>&1 | awk '{print $3}' > $S/tools/unr_reflog.txt; git fsck --unreachable --no-reflogs 2>&1 | awk '{print $2, $3}' > $S/tools/unr_noreflog.txt; for id in $(cat $S/tools/unr_reflog.txt); do git cat-file -t $id; git cat-file -s $id; done; for o in <옛 커밋 다섯과 옛 PUB-0.md blob의 전체 id>; do grep -c $o $S/tools/unr_noreflog.txt; done; git rev-parse c23e647:port/LOG.md; grep -c $(git rev-parse c23e647:port/LOG.md) $S/tools/unr_noreflog.txt
cd ~/tt-vggt-omega && for id in $(cat $S/tools/unr_reflog.txt); do echo "== tree size $(git cat-file -s $id)"; git ls-tree $id | awk '{print $3, $4}' | grep -E ' (port|LOG.md|results)$'; git ls-tree -r $id | grep -E 'PUB-0.md|LOG.md' | awk '{print $3, $4}'; done; git log -g --format='%gd %h %gs' HEAD | head -12
C=$S/cloneE; for id in <옛 커밋 다섯, 옛 PUB-0.md blob, 옛 port/LOG.md blob의 전체 id>; do git -C "$C" cat-file -e $id 2>/dev/null && echo "$id PRESENT" || echo "$id absent"; done; for id in $(cat $S/tools/unr_reflog.txt); do git -C "$C" cat-file -e $id 2>/dev/null && echo "tree PRESENT" || echo "cherry-pick tree absent"; done; (cd "$C" && python3 port/device/redact_paths.py --check --objects); echo "exit $?"; (cd "$C" && python3 port/device/redact_paths.py --check --tracked); echo "exit $?"; git -C "$C" ls-tree -r HEAD --name-only | grep -c ''
cd ~/tt-vggt-omega && date '+%H:%M:%S'; ls -d "$S/scripts/control" 2>/dev/null; sh "$S/scripts/pub0_control.sh" "$S/scripts" > "$S/control_E.out"; echo "control exit $?"; python3 -I "$S/scripts/pub0_scan.py" "$S/cloneE" --origin-repo "$HOME/tt-vggt-omega" --identities-out "$S/identities_E.txt" > "$S/scanE.out"; echo "scan exit $?"; ls -d "$S/scripts/control" 2>/dev/null; wc -l "$S/scanE.out" "$S/control_E.out"; tail -3 "$S/control_E.out"; grep -n -E 'matcher control|control:' "$S/control_E.out" | head; tail -2 "$S/scanE.out"; stat -c '%a' "$S/identities_E.txt"; date '+%H:%M:%S'
cd ~/tt-vggt-omega && python3 -I - "$S/scanE.out" "$S/control_E.out" <<'EOF'
(표준 입력 스크립트 본문 6줄: 홈 경로·로그인 이름·호스트 이름을 메모리로 읽어 두 출력 파일 속 개수를 셈. 싣지 않음)
EOF
python3 port/device/redact_paths.py --check "$S/scanE.out" "$S/control_E.out"; echo "exit $?"
cd ~/tt-vggt-omega && python3 -I - "$S/scanE.out" <<'EOF'
(표준 입력 스크립트 본문 4줄: 커밋 신원의 이름·주소를 메모리로 읽어 출력 파일 속 개수를 셈. 싣지 않음)
EOF
sed -n '1,120p' "$S/scanE.out"; sed -n '120,198p' "$S/scanE.out"
cd ~/tt-vggt-omega && git rev-list --objects --all > $S/tools/objs_E_all.txt; git rev-list --objects c23e647 port-baseline > $S/tools/objs_D_all.txt; awk '{print $1}' $S/tools/objs_E_all.txt | sort -u > $S/tools/e.ids; awk '{print $1}' $S/tools/objs_D_all.txt | sort -u > $S/tools/d.ids; wc -l < $S/tools/d.ids; wc -l < $S/tools/e.ids; comm -13 $S/tools/d.ids $S/tools/e.ids | while read o; do p=$(grep "^$o" $S/tools/objs_E_all.txt | head -1 | cut -d' ' -f2-); printf '%s %s %s %s\n' "$(git cat-file -t $o)" "${o:0:12}" "$(git cat-file -s $o)" "$p"; done; comm -23 $S/tools/d.ids $S/tools/e.ids | while read o; do p=$(grep "^$o" $S/tools/objs_D_all.txt | head -1 | cut -d' ' -f2-); printf '%s %s %s %s\n' "$(git cat-file -t $o)" "${o:0:12}" "$(git cat-file -s $o)" "$p"; done
cd ~/tt-vggt-omega && python3 -I - <<'EOF'
(표준 입력 스크립트 본문 30줄: 스캔 스크립트의 PCI_RE, BUS_ID_RE, FIELD_RE, OTHER_HOME_RE, 이메일 찾기를 옮겨 적고 들어오고 나간 blob마다 수를 셈. 커밋 이름·주소는 메모리로 읽어 개수만 셈. 싣지 않음)
EOF
cd ~/tt-vggt-omega && TOK='<스캔 스크립트 TOKEN_RES 일곱 형식의 정규식을 | 로 이은 것>'; KEY='<스캔 스크립트의 PRIVATE_KEY_RE>'; KEY2='BEGIN [A-Z ]*PRIVATE KEY'; N=$(git rev-list main | wc -l); echo "commits in main: $N"; for name in TOK KEY KEY2; do eval pat=\$$name; hits=$(git grep -l -I -P -e "$pat" $(git rev-list main) 2>/dev/null | cut -d: -f1 | sort -u | wc -l); echo "$name: commits of main with a hit: $hits of $N"; done; echo "control, old tip c23e647:"; for name in TOK KEY KEY2; do eval pat=\$$name; echo "$name $(git grep -c -I -P -e "$pat" c23e647 | sed 's/^[^:]*://')"; done; echo "commit messages of main:"; git log --format=%B main | grep -c -P -e "$TOK|$KEY|$KEY2"; git for-each-ref --format='%(contents)' refs/tags/port-baseline | grep -c -P -e "$TOK|$KEY|$KEY2"
cd ~/tt-vggt-omega && git merge-base --is-ancestor origin/main main && echo "origin/main is ancestor of main"; git rev-list --count origin/main..main; git cat-file -t port-baseline; git rev-parse port-baseline port-baseline^{commit}; wc -l < $S/trim/PUB-1.before.md; wc -l < $S/trim/PUB-1_verify.before.md; git cat-file -e c23e647 && echo "old tip still in local store"; git log -g --format='%gd %h %gs' main | head -3
````

(정규식과 전체 id는 줄이 길어 `<…>`로 적었습니다. 정규식의 글자는 `$S/scripts/pub0_scan.py`의 `TOKEN_RES`, `PRIVATE_KEY_RE`와 같습니다. 1.2절의 옛 id 표가 전체 id입니다.)

### 4.2 마지막 스캔 (문서 커밋 뒤)

(커밋 `5b5409a` 뒤에 채운 글입니다. 커밋되지 않았습니다.)

**스캔 F는 `main` = `5b5409afb43474d699d6320fd9e1dfd23badb5c7`, 태그 `port-baseline` = `f013c1e958a617a6860bdc76ecd469384fb71c4a` → `ab24d4344561a06ad1db4650eb0fe0df9e64d711`에 대해서만 맞습니다.** 이 파일에 커밋 뒤 채운 글(3절의 커밋 해시 줄, 이 4.2절, 5절)과 GitHub 쪽(접속하지 않음)은 다루지 않습니다. 시작 14:01:15 KST, 대조와 스캔 14:01:31~14:01:35. 방법과 스크립트는 스캔 E와 같습니다(두 sha256이 4.1과 같음). 클론은 `git clone --no-local`로 모든 참조를 받으므로 `port/PUBLISH_CHECK.md` 4절 1의 `main`만 받는 클론보다 객체가 하나(태그 객체) 많습니다.

- 문서 커밋: `5b5409a`(14:00:33). `port/LOG.md`의 PUB-2 항목 마지막 덧붙임은 제목이 "덧붙임(14:01, …)"이지만 커밋 시각은 14:00:33입니다(조율 세션이 시계를 올려 적음).
- `main` = `5b5409a`, `origin/main`(`ab24d43`)보다 8커밋 앞, `origin/main`은 `main`의 조상(`git merge-base --is-ancestor` 참). 태그 객체 그대로. 작업 트리는 스캔 때 깨끗했습니다(`git status --short` 빈 출력).
- 클론: `git clone --no-local "$PWD" "$S/cloneF"`. 클론의 참조 `refs/heads/main`, `refs/remotes/origin/HEAD`, `refs/remotes/origin/main` → `5b5409a…`(commit), `refs/tags/port-baseline` → `f013c1e…`(tag). HEAD = `refs/heads/main` = `5b5409afb43474d699d6320fd9e1dfd23badb5c7`. 팩 1개, loose 0. `git fsck --unreachable --no-reflogs` 0줄.

| | 객체 | blob | tree | commit | tag |
|---|---|---|---|---|---|
| 클론 `cat-file --batch-all-objects` | 639 | 359 | 228 | 51 | 1 |
| 실제 저장소 `rev-list --objects --all`(모든 참조에서 닿는 것) | 639 | 359 | 228 | 51 | 1 |
| 실제 저장소 `rev-list --objects main`(`main`만) | 638 | | | | |
| 실제 저장소 `cat-file --batch-all-objects`(저장된 전부) | 657 | 361 | 239 | 56 | 1 |

실제 저장소에서 참조로 닿지 않는 것은 1.7과 같습니다(`--no-reflogs` 18: commit 5, tree 11, blob 2. reflog까지 쳐도 닿지 않는 것: tree 2). reflog 61줄(`HEAD` 33, `refs/heads/main` 27, `refs/remotes/origin/main` 1). 옛 커밋 다섯, 옛 `PUB-0.md` blob, 옛 `port/LOG.md` blob은 클론 F에 없습니다(`git -C "$S/cloneF" cat-file -e <id>` 모두 실패).

검토받은 도구(클론 F 안의 사본, 글자 그대로):

```
note: board ids: 17 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked
0 of 639 object(s) name the home path, login, host or a board id
exit 0
note: board ids: 17 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked
0 of 288 file(s) name the home path, login, host or a board id
exit 0
```

| 통과 조건 | 결과 |
|---|---|
| `port/PUBLISH_CHECK.md` 4절 2: 두 명령 모두 마지막 줄 `0 of N …`과 `exit 0` | 예 |
| `--objects`의 `N` = 클론의 객체 수, 0 아님 | 예: 639 = 639(`main`만 받는 클론이라면 638, 차이는 태그 객체) |
| 두 명령 모두 `note: board ids: N search term(s) checked`, `N` ≠ 0 | 예: 17 |
| `--tracked`의 `N` = HEAD의 추적 파일 수 | 288 = `git -C "$S/cloneF" ls-tree -r HEAD --name-only \| grep -c ''` |
| 사용자 조건: `token_like`(일곱 행)와 `private_key_block`이 모든 곳(9곳)에서 0 | 예: 모두 0/0(`gpu_uuid`, `mac_address`도 0/0) |
| 사용자 조건: 커밋마다 토큰 형태·개인 키 머리줄(하이픈 있음, 없음)이 트리에 있는 커밋 | 0 / 51(세 정규식 각각). 대조: 옛 끝 `c23e647`은 `PUB-0.md` 1줄씩. 커밋 메시지 51개와 태그 메시지 0 |

대조와 독립 스캔: `sh "$S/scripts/pub0_control.sh" "$S/scripts"` → `control exit 0`(대조 저장소의 스캔은 기대대로 `control scan exit 1`, `control: 37 of 37 expected (pattern, place) hits found`, `matcher control: 63 of 63 terms found`, `matcher control (id_field_with_value): 6 of 6 list values judged real; REDACTED counted: no`). `python3 -I "$S/scripts/pub0_scan.py" "$S/cloneF" …` → `scan exit 0`, 마지막 줄 `exit status: 0 (no redacted hit)`. `$S/scanF.out`(199줄)과 `$S/control_F.out`(187줄)에는 값이 없습니다(홈 경로, 로그인 이름, 호스트 이름, 커밋 신원의 이름·주소를 메모리로 읽어 센 수 0, 도구 `--check` `0 of 2 file(s)`, `exit 0`). `$S/identities_F.txt`는 모드 600이고 출력하지 않았습니다.

| 수 | 스캔 E (`4fc892b`) | 스캔 F (`5b5409a`) | 차이와 이유 |
|---|---|---|---|
| 클론의 객체 | 630 | 639 | +9: 새 커밋 하나의 객체(커밋 1, 트리 3, blob 5) |
| blob / tree / commit / tag | 354 / 225 / 50 / 1 | 359 / 228 / 51 / 1 | +5 / +3 / +1 / 0 |
| 실제 저장소: 모든 참조 / 저장된 전부 / `main`만 | 630 / 648 / 629 | 639 / 657 / 638 | +9 |
| `--objects` / `--tracked`의 N | 630 / 284 | 639 / 288 | +9 / +4(새 파일 넷: `PUB-1.md`, `PUB-1_verify.md`, `PUB-2.md`, `PUB-2_verify.md`) |
| 참조 이름 | 6 | 6 | 0 |
| 실제 저장소 reflog 줄 | 59 | 61 | +2(`HEAD` 1, `refs/heads/main` 1: 문서 커밋) |
| 가리는 대상 패턴(13행 × 9곳) | 모두 0/0 | 모두 0/0 | 0 |
| `id.BOARD_ID_HIGH/short` | 12/30 | 12/30 | 0 |
| `id_field_with_value` | 8/59 | 8/59 | 0(새 blob 다섯에 0) |
| `motherboard_model` | 22/22 | 22/22 | 0 |
| `pci_bus_address` | 118/171 | 119/172 | +1/+1: 새 `port/LOG.md`(380줄, 앞 판들에 있던 줄) |
| `bus_id_key` | 131/275 | 135/289 | +4/+14: 새 `port/LOG.md` 4곳(1197, 1207, 1240, 1569줄), `PUB-1.md` 4곳, `PUB-1_verify.md` 5곳, `PUB-2.md` 1곳(문서가 `bus_id_key` 행을 적음). `PUB-2_verify.md` 0 |
| `token_like`(일곱 행), `private_key_block`, `gpu_uuid`, `mac_address` | 모두 0/0 | 모두 0/0 | 0 |
| `email_like` | 12곳, 5종 | 12곳, 5종 | 0(새 blob 다섯에 0) |
| `other_home_path` | 2곳, 이름 1 | 2곳, 이름 1 | 0 |
| 신원: 이름 / 주소 / 쌍 | 1 / 1 / 1 | 1 / 1 / 1 | 0 |
| 커밋(작성자, 커미터) | 50, 50 | 51, 51 | +1 |
| 시간대 `+0900`(커밋 날짜 칸) | 100 | 102 | +2 |
| 내용 속 커밋 이름 | 43/49 | 44/50 | +1/+1: 새 `port/LOG.md`(`fa1e706`)가 40줄의 같은 글을 담음. "in HEAD"가 이 판으로 옮겨 감 |
| 내용 속 커밋 주소 | 2/2 | 2/2 | 0 |
| 서로 다른 경로 / `rev-list` 경로 | 302 / 260 | 306 / 264 | +4 / +4(새 파일 넷) |
| 금지 경로, 5 MB 넘는 blob, 이진 blob | 0, 0, 0 | 0, 0, 0 | 0 |
| blob 크기 합 (B) | 12,151,681 | 12,722,860 | +571,179 = 새 blob 다섯의 크기 합 |
| 가장 큰 blob | `port/LOG.md` 265,139 B | `port/LOG.md` 275,511 B | 새 판 |
| `.git` `du -sb` / 파일 크기 합 (B) | 1,402,613 / 1,332,981 | 1,503,502 / 1,433,870 | +100,889 / +100,889 |
| 대조(메모리 / 필드 / 가짜 저장소) | 63/63, 6/6, 37/37 | 63/63, 6/6, 37/37 | 0 |

새 커밋의 객체(`git rev-list --objects 5b5409a --not 4fc892b`): 커밋 `5b5409a`(309 B), 트리 3(최상위 278 B, `port` 215 B, `port/results` 1,738 B), blob 5: `port/LOG.md` `fa1e706`(275,511 B), `port/results/PUB-1.md` `70e26e7`(140,849 B), `port/results/PUB-1_verify.md` `fd72353`(66,001 B), `port/results/PUB-2.md` `3d74694`(51,109 B), `port/results/PUB-2_verify.md` `62cd5a1`(37,709 B). 걸린 것은 위 표의 PCI 1곳, `bus_id` 14곳, 커밋 이름 1곳뿐입니다. 나간 객체는 없습니다. `diff "$S/scanE.out" "$S/scanF.out"`의 나머지 줄은 걸린 옛 blob마다 "든 커밋 수"가 1씩 늘어난 것입니다.

명령(스캔 F, 실행한 그대로. 각 줄의 `S=<임시 폴더>` 대입은 빼고, 임시 폴더의 절대 경로는 `$S`로 적음):

````sh
cd ~/tt-vggt-omega && date '+%H:%M:%S'; git for-each-ref --format='%(refname) %(objectname) %(objecttype)'; git rev-parse HEAD; git --no-optional-locks status --short; sha256sum "$S/scripts/pub0_scan.py" "$S/scripts/pub0_control.sh" | cut -c1-64; test -e "$S/cloneF" && echo "cloneF exists" || git clone --no-local "$PWD" "$S/cloneF" 2>&1 | sed 's#/home/[^ ]*#<path>#g; s#<임시 폴더>#$S#g'; C="$S/cloneF"; git -C "$C" for-each-ref --format='%(refname) %(objectname) %(objecttype)'; git -C "$C" rev-parse HEAD; git -C "$C" symbolic-ref HEAD; git -C "$C" cat-file --batch-all-objects --batch-check | wc -l; git -C "$C" cat-file --batch-all-objects --batch-check | awk '{print $2}' | sort | uniq -c; git -C "$C" count-objects -v | grep -E '^(count|packs|in-pack)'; git -C "$C" fsck --unreachable --no-reflogs 2>&1 | wc -l; git log -1 --format='%H %ad | %s' --date=format:'%Y-%m-%d %H:%M:%S' HEAD; git show --stat --format= HEAD | tail -1; git rev-list --count origin/main..main; git merge-base --is-ancestor origin/main main && echo ancestor
cd ~/tt-vggt-omega && C=$S/cloneF; git rev-list --objects --no-object-names --all | wc -l; git rev-list --objects --no-object-names --all | git cat-file --batch-check='%(objecttype)' | sort | uniq -c; git rev-list --objects --no-object-names main | wc -l; echo "stored:"; git cat-file --batch-all-objects --batch-check | wc -l; git cat-file --batch-all-objects --batch-check | awk '{print $2}' | sort | uniq -c; echo "reflog:"; git reflog --all | wc -l; for f in $(find .git/logs -type f | sort); do printf '  %s %s\n' "$(wc -l < "$f")" "${f#./}"; done; echo "fsck --unreachable --no-reflogs:"; git fsck --unreachable --no-reflogs 2>&1 | awk '{print $1, $2}' | sort | uniq -c; echo "fsck --unreachable:"; git fsck --unreachable 2>&1 | awk '{print $1, $2}' | sort | uniq -c; for id in <옛 커밋 다섯, 옛 PUB-0.md blob, 옛 port/LOG.md blob의 전체 id>; do git -C "$C" cat-file -e $id 2>/dev/null && echo "$id PRESENT" || echo "$id absent"; done; (cd "$C" && python3 port/device/redact_paths.py --check --objects); echo "exit $?"; (cd "$C" && python3 port/device/redact_paths.py --check --tracked); echo "exit $?"; git -C "$C" ls-tree -r HEAD --name-only | grep -c ''
cd ~/tt-vggt-omega && date '+%H:%M:%S'; ls -d "$S/scripts/control" 2>/dev/null; sh "$S/scripts/pub0_control.sh" "$S/scripts" > "$S/control_F.out"; echo "control exit $?"; python3 -I "$S/scripts/pub0_scan.py" "$S/cloneF" --origin-repo "$HOME/tt-vggt-omega" --identities-out "$S/identities_F.txt" > "$S/scanF.out"; echo "scan exit $?"; ls -d "$S/scripts/control" 2>/dev/null; wc -l "$S/scanF.out" "$S/control_F.out"; tail -3 "$S/control_F.out"; grep -n -E 'matcher control|control:' "$S/control_F.out" | head; tail -2 "$S/scanF.out"; stat -c '%a' "$S/identities_F.txt"; date '+%H:%M:%S'; python3 -I - "$S/scanF.out" "$S/control_F.out" <<'EOF'
(표준 입력 스크립트 본문 7줄: 홈 경로·로그인 이름·호스트 이름과 커밋 신원의 이름·주소를 메모리로 읽어 두 출력 파일 속 개수를 셈. 싣지 않음)
EOF
python3 port/device/redact_paths.py --check "$S/scanF.out" "$S/control_F.out"; echo "exit $?"; diff "$S/scanE.out" "$S/scanF.out" | grep -v -E '^[<>]     hit [0-9a-f]{40} blob:|^[<>]     [0-9a-f]{40} blob [0-9]+ occurrence' | cut -c1-200
sed -n '35,37p;55,60p;72,90p' "$S/scanF.out" | cut -c1-150; du -sb "$S/cloneF/.git" | cut -f1
sed -n '61,71p' "$S/scanF.out" | cut -c1-60; grep -c 'total 0/0' "$S/scanF.out"; sed -n '19,33p' "$S/scanF.out" | awk '{print $1, $3}' | sort -u -k2 | head -3; cd ~/tt-vggt-omega && git rev-list --objects 5b5409a --not 4fc892b | while read o p; do printf '%s %s %s %s\n' "$(git cat-file -t $o)" "${o:0:12}" "$(git cat-file -s $o)" "$p"; done
cd ~/tt-vggt-omega && python3 -I - <<'EOF'
(표준 입력 스크립트 본문 28줄: 스캔 스크립트의 PCI_RE, BUS_ID_RE, FIELD_RE, OTHER_HOME_RE, 이메일 찾기를 옮겨 적고 새 blob 다섯마다 수와 줄을 셈. 커밋 이름·주소는 메모리로 읽어 줄 번호와 개수만 셈. 싣지 않음)
EOF
cd ~/tt-vggt-omega && TOK='<스캔 스크립트 TOKEN_RES 일곱 형식의 정규식을 | 로 이은 것>'; KEY='<스캔 스크립트의 PRIVATE_KEY_RE>'; KEY2='BEGIN [A-Z ]*PRIVATE KEY'; N=$(git rev-list main | wc -l); echo "commits in main: $N"; for name in TOK KEY KEY2; do eval pat=\$$name; hits=$(git grep -l -I -P -e "$pat" $(git rev-list main) 2>/dev/null | cut -d: -f1 | sort -u | wc -l); echo "$name: commits of main with a hit: $hits of $N"; done; echo "control, old tip c23e647:"; for name in TOK KEY KEY2; do eval pat=\$$name; echo "$name $(git grep -c -I -P -e "$pat" c23e647 | sed 's/^[^:]*://')"; done; echo "commit messages of main:"; git log --format=%B main | grep -c -P -e "$TOK|$KEY|$KEY2"; git for-each-ref --format='%(contents)' refs/tags/port-baseline | grep -c -P -e "$TOK|$KEY|$KEY2"
````

(정규식과 전체 id는 4.1과 같이 `<…>`로 적었습니다.)

**검증 에이전트의 따로 한 스캔(3차, 14:01~14:03. 조율 세션이 그 보고를 옮겨 적음. `port/results/PUB-2_verify.md`에는 적지 않았습니다: 그 파일은 커밋된 그대로 둠)**

- 자기 클론(`git clone --no-local`, 모든 참조): 객체 639개(blob 359, tree 228, commit 51, tag 1), 실제 저장소의 닿는 객체와 id까지 같음. `main`만으로는 638(차이는 태그 객체). `fsck --unreachable --no-reflogs` 0줄.
- 도구: `0 of 639 object(s) …`, `exit 0`. `0 of 288 file(s) …`, `exit 0`. 둘 다 검색어 17.
- 다른 방법의 자체 검색(모든 객체, 트리 경로, 참조 이름. 홈 경로, 로그인·호스트 이름, id 검색어, 토큰 형태 일곱, 개인 키 머리줄과 하이픈 없는 꼴): 0건. `main`의 커밋 51개 각각: 0. 대조로 옛 끝 `c23e647`에서는 옛 커밋 다섯이 걸림. 옛 커밋 다섯과 옛 `PUB-0.md`·`LOG.md` blob은 클론에 없음.
- 금지 경로 0(`probe/` 아래 추적 파일은 둘뿐), 가장 큰 blob 275,511 B(`port/LOG.md`), 5,242,880 B를 넘는 blob 0.
- 판정: `port/PUBLISH_CHECK.md` 4.2의 조건과 사용자가 더한 조건(`token_like` = 0, `private_key_block` = 0)을 모두 만족. 유효한 곳: `main` = `5b5409afb43474d699d6320fd9e1dfd23badb5c7`, 태그 객체 `f013c1e958a617a6860bdc76ecd469384fb71c4a`. 스캔 F와 같은 수입니다.
- 커밋 `5b5409a`: 다섯 파일만, 더하기만 2,214줄, `port/LOG.md`는 끝에 56줄. 덧붙은 서명 줄 없음, 신원 하나. 커밋된 문서 다섯에서 토큰·개인 키 패턴과 식별자 0건, 스크립트 전문 없음(15줄 넘는 블록은 명령 목록, diff, 라이선스 인용).
- 커밋된 글 가운데 검증 에이전트가 "자기 보고보다 세게 적혔다"고 짚은 두 곳(이 문서의 "검증" 절, 조율 세션이 쓴 글. 커밋됐으므로 고치지 않고 여기 적습니다):
  - "커밋 `4fc892b`: 세 파일만(+3 −2, +9, +2), 덧붙은 줄 없음"의 "덧붙은 줄 없음"은 커밋 메시지에 서명·귀속 줄이 없다는 뜻입니다(그 커밋은 14줄을 더합니다).
  - "`PUB-1.md`가 적은 85-92줄, 97-103줄은 이제 87-94줄, 99-105줄"은 검증 에이전트의 보고가 아니라 2번을 적용한 구현 에이전트의 보고입니다(검증 에이전트는 2줄씩 밀린다는 것만 적음). 조율 세션이 14:02에 확인: 지금 파일의 87-94줄과 99-105줄은 tt-vggt `test_vggt.py`의 47-54줄, 58-64줄과 `diff`로 같습니다.

## 5. 임시 폴더 삭제

(커밋 `5b5409a` 뒤에 채운 글입니다. 커밋되지 않았습니다.)

조율 세션이 했습니다(2026-12-11 14:03:28, 모든 에이전트가 끝난 뒤).

- 지운 것: `/tmp/claude-1000/s/582078103497/scratchpad/pub2` 폴더 전체(이 문서의 `$S`). 지우기 전: 파일 691개, 15,759,557 B.
- 안에 있던 것: 클론 둘(`cloneE`, `cloneF`. 둘째 검증 에이전트는 자기 클론을 차례마다 끝에 지웠다고 보고함), 신원 값 파일 둘(`identities_E.txt`, `identities_F.txt`), 스캔·대조 출력, 옛 `PUB-0.md`에서 꺼낸 스크립트 둘(`scripts/`. 대조 스크립트에는 가짜 값이 글자 그대로 있었음), 이력 고치기에 쓴 파일(`rewrite/`: 옛 판과 새 판), 2번의 초안(`task2/`), `PUB-1.md`·`PUB-1_verify.md`의 정리 전 사본(`trim/`. 뺀 스크립트 전문의 마지막 사본), 도구와 검증 에이전트들의 폴더.
- 명령: `rm -rf "$S"`(종료 코드 0). 지운 뒤: `pub2` 없음, 상위 폴더 `scratchpad`는 비어 있음. `/tmp` 아래 세 단계까지에서 이 사용자 소유의 `identities*`, `clone*`, `publish_check*`, `pub0*`, `pub1*`, `pub2*` 이름: 0개.
- 지우지 않은 것: `~/.config/tt-vggt-omega/board_ids.json`(id 목록). 저장소의 reflog와 거기서만 닿는 옛 객체(1.7절. `reflog expire`와 `gc`는 하지 않음).
- 그래서 남지 않은 것: PUB-1의 스크립트 여덟 개의 전문(문서에는 줄 수와 sha256만 있음). `pub0_scan.py`의 전문은 `port/results/PUB-0.md` 부록에 그대로 있고, 대조 스크립트는 그 부록에 자리표시가 든 판으로 있습니다. 가짜 값이 글자 그대로 든 판은 저장소의 옛 객체(reflog에서만 닿음)에만 남아 있습니다.

## 검증

별도 검증 에이전트 둘이 문서 커밋 전에 한 차례씩 봤습니다(`port/results/PUB-2_verify.md`. 보드 없이, 저장소는 읽기만). 이 절은 조율 세션이 그 보고를 옮겨 적은 것입니다(13:59).

- **1차(관문, `main`을 옮기기 전)**: 막힘 0, 고칠 것 0, 참고 8. 판정 "main을 `f570dd6`으로 옮겨도 됨".
  - 새 사슬은 `c42098c` 위의 한 줄(부모 하나씩)이고 `origin/main`이 조상. `ab24d43`을 끝으로 하는 43개 커밋은 그대로. 태그 객체와 가리키는 커밋 그대로, 새 참조 없음.
  - 쌍마다 메시지, 작성자와 작성 시각 같음. 달라진 파일은 `PUB-0.md`(마지막 쌍은 `port/LOG.md`도)뿐. 가운데 세 쌍의 patch-id 같음. `PUB-0.md`는 새 커밋 다섯에서 한 blob.
  - `PUB-0.md`의 차이는 부록 머리의 문단(빈 줄 포함)과 자리표시 세 줄뿐. `pub0_scan.py` 블록은 같음. `port/LOG.md`의 차이는 한 줄(1642줄)이고 그 글은 새 이력에 대해 맞음.
  - 토큰 형태, 개인 키 머리줄(하이픈 없는 꼴 포함): 새 사슬의 49개 커밋 전부(blob과 메시지)에서 0. 옛 끝 `c23e647`에서는 걸림(대조).
  - 2번의 초안: 그대로 적용해도 됨(고칠 것 0). 3번의 두 문서: 커밋해도 됨(고칠 것 0. 스크립트 여덟 가운데 셋의 sha256을 사본에서 다시 계산해 일치).
- **2차(문서 커밋 전, `main` = `4fc892b`)**: 막힘 0, 고칠 것 3, 참고 5. 판정 "고칠 것 셋을 고친 뒤 다섯 파일을 커밋해도 됨".
  - 커밋 `4fc892b`: 세 파일만(+3 −2, +9, +2), 덧붙은 줄 없음, 신원 하나. 머리의 다섯 요소, `NOTICE`의 두 줄과 꼴 문장, README 절의 위치와 Credits 첫째·둘째 항목의 글자, 셋째 항목의 생략 표시가 맞음. 일곱 파일의 머리는 그대로.
  - 자체 스캔(자기 클론, `main` = `4fc892b2fb4bba529711fd5644af71d2dc9c4c3b`, 태그 객체 `f013c1e958a617a6860bdc76ecd469384fb71c4a`): 객체 630개(blob 354, tree 225, commit 50, tag 1)가 실제 저장소의 닿는 객체와 id까지 같음. 도구 `0 of 630 …`, `0 of 284 …`, 둘 다 `exit 0`. 다른 방법의 자체 검색(홈 경로, 이름, id, 토큰 형태 일곱, 개인 키 머리줄): 0건. 커밋별 수 0 of 50. 옛 끝에서는 옛 커밋 다섯이 걸림(대조). 옛 커밋 다섯과 옛 `PUB-0.md` blob은 클론에 없음. 가장 큰 blob 265,139 B.
  - 이 문서: 대응 표, 1절의 인용 셋, 조상·태그 사실, 1.8의 여섯 줄, 스캔 E의 객체 수와 드나든 객체 수, 도구 줄이 맞음. 스크립트 전문 없음, 식별자 값과 가짜 값 0. 다시 세지 않은 것: 스캔 E의 항목별 행(`id_field_with_value`, `email_like` 등), pytest 줄, 훅 출력, 시각.
  - 고칠 것 셋(모두 글): 이 문서 1.4절의 한 곳(1642줄에 옛 해시가 셋 있다는 것), `port/LOG.md` PUB-2 항목의 두 곳("커밋 43개"의 세는 법, `PUB-0_verify.md` 254줄은 부록 머리의 문단이 바로잡지 못한다는 것). 커밋 전에 검증 에이전트의 글대로 고쳤습니다.
  - 참고 가운데 알아 둘 것: 테스트 파일 머리 두 줄 때문에 그 파일의 줄 번호가 2씩 밀렸습니다(`PUB-1.md`가 적은 85-92줄, 97-103줄은 이제 87-94줄, 99-105줄). 커밋 이름이 이미 커밋된 `port/LOG.md`에 한 번 있습니다(PUB-0 3.5.1이 적은 40줄. 이번에 더한 글에는 없음).
- 마지막 스캔(문서 커밋 뒤)의 대조는 4.2절에 적습니다(작업 트리의 이 파일에만).
- **검증 뒤 수정, 재검증 안 됨**(조율 세션): 1.2절의 명령 블록을 실행 기록대로 바꿈(2차가 reflog의 순서와 맞는다고 봄). 2차의 고칠 것 셋을 반영. 이 절을 채움. 커밋 뒤에는 3절의 커밋 해시, 4.2절, 5절을 채웁니다.

## 사용자가 결정할 것

사실과 선택지만 적습니다. 고르지 않습니다.

1. **README Credits 3번 항목의 경로.** 사실: tt-vggt `51e97e7`의 README 423줄은 3번 항목 끝의 괄호 안에 tt-vggt 작성자 기기의 경로를 적습니다. `README.md`의 `## Acknowledgements`는 그 경로를 빼고, 뺐다고 적습니다(2절 iv). 선택지: 그대로 둠 / 경로를 넣음 / 3번 항목을 뺌.
2. **셋째 가짜 줄도 바꾼 것.** 사실: 지시가 든 것은 토큰과 개인 키였고, 조율 세션이 "비밀 검사가 잡을 형태의 다른 값"을 GPU UUID·MAC·다른 사용자 홈 경로·예약 도메인 이메일 형태의 줄까지로 읽어 함께 바꿨습니다. 이 형태들은 비밀 검사의 형식이 아닙니다. 대조 스크립트의 다른 가짜 값(가짜 로그인 이름의 홈 경로 두 곳, JSON 줄의 가짜 `board_id`, 가짜 이름@호스트 형태)은 그대로입니다(1.6). 선택지: 그대로 둠 / 이력을 다시 고쳐 셋째 줄을 되돌리거나 다른 가짜 값도 바꿈(어느 쪽이든 이력 고치기가 다시 필요함).
3. **Apache-2.0 고지의 문구(2절 i~v).** 사실: 테스트 파일 머리 1줄은 "Contains code derived from …", 2줄은 "Modified (수정함) in tt-vggt-omega."(VGGT-Omega를 적지 않음). `NOTICE`의 `omega_mirror.py` 줄은 원본 둘을 적고 형식 문장이 늘었습니다. `## Acknowledgements`는 `## License` 앞입니다. 일곱 파일 머리에 수정 날짜가 없습니다. 선택지: 그대로 둠 / 문구나 위치를 바꿈(새 커밋으로 됨).
4. **로컬 reflog의 옛 커밋.** 사실: 옛 다섯 커밋과 옛 `PUB-0.md` blob(가짜 값이 든 판)이 이 저장소의 객체 저장소에 있고 reflog에서 닿습니다(1.7). 새 클론과 `main`의 push는 싣지 않습니다. 선택지: 그대로 둠 / 사용자가 `git reflog expire --expire=now --all`과 `git gc --prune=now`로 지움. 어느 쪽이든 push되지 않습니다.
5. **`PUB-0.md`와 `PUB-0_verify.md`의 맞지 않게 된 문장.** 사실: 1.8의 여섯 곳(`PUB-0.md` 162, 252, 543줄, `PUB-0_verify.md` 254, 221, 262줄). `PUB-0.md` 안의 셋은 부록 머리의 새 문단이 덮고, `PUB-0_verify.md`의 셋은 덮는 글이 없습니다. 선택지: 그대로 둠 / 새 커밋으로 덧붙이는 글을 씀.
6. **옛 해시가 남은 문서.** 사실: `port/results/PUB-1.md`, `PUB-1_verify.md`의 본문과 `port/LOG.md`의 2026-12-11 "09:41 PUB-1" 항목(1611-1613줄)은 옛 해시를 적고, 이 문서의 "옛 해시와 새 해시" 표로만 풀립니다(`LOG.md` 1642줄은 그렇다고 밝힘). 선택지: 그대로 둠 / 각 곳에 새 해시를 덧붙임.
7. **커밋 이메일.** 사실: 커밋의 이메일은 바뀌지 않았습니다(공개 메일 서비스의 주소, 모든 커밋과 태그에 한 신원). 작성자 주소는 `port/results/P-0_verify.md` 165줄에도 있고, 그 줄은 이미 `origin/main`에 있습니다. 선택지: 그대로 둠 / 사용자가 따로 정함(바꾸려면 이력 고치기가 필요하고 `origin/main`의 커밋까지 닿음).
8. **push.** 사실: push는 사용자가 합니다. 문서 커밋 뒤 `main`은 `origin/main`보다 8커밋 앞입니다. 태그 `port-baseline`은 따로 push해야 올라갑니다. GitHub의 비밀 검사나 push 보호가 반응하는지는 시험하지 않았습니다(네트워크 없음). push 직전에 `port/PUBLISH_CHECK.md` 4절을 다시 합니다.
9. **작업 트리에만 있는 마지막 스캔의 글.** 사실: 이 파일의 커밋 해시(3절), 4.2절, 5절은 커밋 뒤에 작업 트리에만 채워집니다. 그 글을 커밋하면 HEAD가 다시 바뀌어 4.2절의 스캔이 맞지 않게 됩니다. 선택지: 커밋하지 않고 둠 / 커밋하고 스캔을 다시 함.
10. **함께 커밋한 조율 세션의 파일.** 사실: 사용자가 지시한 셋(`PUB-1.md`, `PUB-1_verify.md`, `PUB-2.md`)과 함께 `PUB-2_verify.md`와 `port/LOG.md`의 PUB-2 항목이 같은 커밋에 들어갑니다(조율 세션의 선택). 선택지: 그대로 둠 / 두 파일을 다음 커밋에서 빼거나 고침.
