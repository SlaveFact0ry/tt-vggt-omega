# 공개 전 점검 절차

이 문서는 저장소를 원격에 올리기 전에 기기를 알아볼 수 있는 내용이 없는지 확인하는 절차입니다. 명령은 모두 저장소 최상위(`~/tt-vggt-omega`)에서 실행합니다. push, 원격 추가, 업로드는 사용자가 직접 합니다(`port/CONTEX.md` 3절).

## 1. 커밋하거나 올리지 않는 것

- 홈 디렉터리의 절대 경로. 파일에는 `~`로 적습니다.
- 로그인 이름과 호스트 이름. 이 기기에서는 둘이 같은 글자입니다.
- `tt-smi -s` 스냅샷의 여덟 필드 `Hostname`, `board_id`, `BOARD_ID`, `BOARD_ID_HIGH`, `BOARD_ID_LOW`, `ASIC_ID`, `ASIC_ID_HIGH`, `ASIC_ID_LOW`의 값. 저장소의 스냅샷에는 이 값 대신 `"REDACTED"`가 들어 있습니다(`port/device/board_run.sh` 머리말 16번).
- 가중치, 가중치에서 꺼낸 텐서, 골든·기준 출력 텐서(`port/CONTEX.md` 3절, `.gitignore`).

일부러 가리지 않는 것: 실행 로그의 메인보드 모델 이름과 PCI 버스 번호(`bus_id`). 사용자 결정(2026-12-08)입니다.

## 2. 로컬 안전장치

### 2.1 id 값 목록

- 위치: 환경 변수 `TT_VGGT_OMEGA_BOARD_IDS`가 설정돼 있으면 그 경로입니다. 없으면 절대 경로인 `XDG_CONFIG_HOME` 아래의 `tt-vggt-omega/board_ids.json`, 그것도 없으면 `~/.config/tt-vggt-omega/board_ids.json`입니다.
- 저장소 밖에 둡니다. 저장소의 작업 트리 안을 가리키는 경로는 도구가 거부합니다. 폴더 권한은 700, 파일 권한은 600입니다.
- 내용은 여덟 필드의 실제 값입니다. 도구는 이 값을 화면과 실행 로그에 출력하지 않고 목록 파일에만 씁니다. 목록 파일을 `cat` 등으로 출력하거나 다른 곳에 복사하지 않습니다.
- 만드는 명령입니다. `tt-smi -s`가 보드를 읽으므로 감시 스크립트를 거쳐 잠금 아래에서 돌립니다. 잠금이 있으면 최대 30분 기다립니다.

```sh
port/device/board_run.sh ids_$(date +%Y%m%d_%H%M%S) 120 --wait 30 --logs port/results/board_ids --owner user -- port/device/board_ids.py
```

- 종료 코드: 0 목록을 썼음, 2 거부(감시 스크립트 밖에서 실행, 저장소 안의 경로 등), 1 실패(`tt-smi -s` 실패, id 필드 없음, 값에서 검색어가 하나도 나오지 않음, 쓰기 실패), 128 + 신호 번호(SIGINT, SIGTERM, SIGHUP으로 멈춤. 원본 출력은 지우고 목록은 쓰지 않습니다). 실패하거나 멈추면 이전 목록은 그대로 남습니다. 성공하면 이전 목록은 새 목록으로 바뀝니다(합치지 않습니다). 실행 로그에는 목록의 경로와 필드별 값의 개수·길이만 남습니다.
- 다시 만드는 때: 보드를 바꿨을 때, 호스트 이름을 바꿨을 때, 다른 기기에서 저장소를 쓸 때, 목록을 잃었을 때.

### 2.2 pre-commit 훅

- 커밋할 때 `python3 port/device/redact_paths.py --check --staged`를 돌립니다. 스테이징된 파일의 내용에 홈 경로, 로그인 이름, 호스트 이름(목록의 `Hostname` 포함), 보드·ASIC id가 있으면 커밋을 거부합니다. 출력에는 파일 이름과 걸린 종류만 나오고 일치한 글자는 나오지 않습니다.
- id는 목록의 값에서 만든 검색어로 찾습니다: 값 그대로, 16진 표기의 `0x` 유무, 앞자리 0을 뺀 것, 10진 표기, 상위·하위 부분(`*_HIGH`, `*_LOW`)을 이어 붙인 것. 대소문자는 구분하지 않습니다. 6자보다 짧은 검색어와 0으로만 된 검색어는 찾지 않습니다. 길이 6은 앞의 `0x`를 포함해 셉니다. 출력의 `note: board ids:` 줄이 검색한 검색어의 개수와 검색하지 않은 검색어의 개수를 알려 줍니다.
- `.git` 안의 훅은 저장소에 추적되지 않습니다. 저장소를 새로 받을 때마다 추적되는 사본을 설치합니다. 아래 `cmp`가 아무것도 출력하지 않으면 설치된 훅이 사본과 같습니다.

```sh
install -m 755 port/device/pre-commit.hook .git/hooks/pre-commit
cmp port/device/pre-commit.hook .git/hooks/pre-commit
```

- 목록이 없거나, 읽을 수 없거나, 검색어가 하나도 나오지 않는 목록이면 훅은 모든 커밋을 거부합니다. 메시지가 목록을 만드는 명령을 알려 줍니다. 도구 파일이 없거나 `python3`가 도구를 돌리지 못해도 거부합니다.
- `git commit --no-verify`는 쓰지 않습니다(사용자 결정 2026-12-08). 이 옵션으로는 훅이 돌지 않습니다. 훅이 거부하면 걸린 파일을 고친 뒤 다시 커밋합니다.

### 2.3 훅이 보지 않는 것

- 훅과 `--check --staged`, `--check --tracked`는 파일의 내용만 봅니다. 파일 이름, 심볼릭 링크의 대상, 커밋 메시지, 작성자·커미터 필드는 보지 않습니다. `--check --objects`는 이것들을 봅니다(트리의 경로 이름, 링크 대상이 든 blob, 커밋과 태그의 글 전체).
- git은 다음 명령으로 만드는 커밋에는 pre-commit 훅을 돌리지 않습니다: `git cherry-pick`, `git merge --no-ff`, `git revert`, `git am`, `git commit-tree`. `git rebase`가 커밋을 다시 적용할 때도 돌리지 않는 것으로 봅니다(추론).
- 그래서 이 명령들을 쓴 뒤에는, 그리고 공개하기 전에는 언제나 전체 객체를 검사합니다. 통과 조건은 4절 2와 같습니다: 마지막 줄이 `0 of N object(s) ...`, `exit 0`, 그리고 `note: board ids: N search term(s) checked`의 `N`이 0이 아님.

```sh
python3 port/device/redact_paths.py --check --objects; echo "exit $?"
```

## 3. 멈춤으로 끝난 실행 폴더를 손으로 가리기

실행 로그의 홈 경로는 쓸 때 가리지 않습니다(사용자 결정 2026-12-08). 감시 스크립트가 정상으로 끝난 실행의 파일에서만 실행 뒤에 `~`로 바꿉니다(머리말 17번). STALLED나 ORPHANED로 끝난 실행의 파일(`<name>.log`, `<name>.json`, `<name>_stop_*.txt`, `<name>_gdb_*.txt`, `events.log` 등)에는 홈 경로가 남습니다. 커밋하기 전에 아래 명령으로 가립니다.

조건: 그 실행의 프로그램이 끝난 뒤에만 합니다. `port/BOARD.lock`의 STALLED나 ORPHANED 줄에 적힌 `pid=` 값을 `<pid>`에 넣어 확인합니다. 두 명령이 모두 아무것도 출력하지 않아야 합니다.

```sh
ps -o pid= -p <pid>
pgrep -s <pid>
```

이유: 고쳐 쓰기는 파일을 같은 폴더의 새 파일로 바꿉니다. 살아 있는 프로그램은 열어 둔 옛 파일에 계속 쓰므로, 그 뒤의 출력은 폴더의 파일에 남지 않습니다. 고쳐 쓰는 동안 파일이 바뀌면 처음부터 다시 하고, 세 번 모두 바뀌면 그 파일은 그대로 두고 오류를 출력하며 종료 코드 1로 끝납니다.

명령입니다. `<실행 폴더>`는 그 실행의 `--logs` 폴더입니다(예: `port/results/P-4_device`).

```sh
python3 port/device/redact_paths.py <실행 폴더>
python3 port/device/redact_paths.py --check <실행 폴더>
```

- 첫 명령은 폴더 안의 텍스트 파일(하위 폴더 포함)에서 홈 경로를 `~`로 바꾸고, 바꾼 파일마다 한 줄을 출력합니다. 이미 바뀐 파일은 그대로 둡니다. 심볼릭 링크는 따라가지 않고 `.git` 폴더에는 들어가지 않습니다. 이진 파일(앞 8000바이트에 NUL이 있는 파일)은 고치지 않습니다.
- 둘째 명령은 이진 파일까지 검사합니다. 2.1의 목록이 있어야 돕니다. 마지막 줄이 `0 of N file(s) ...`이고 종료 코드가 0이면 끝입니다. 걸린 이진 파일은 이 명령으로 고칠 수 없으므로 커밋하지 않고 사용자에게 보고합니다.

## 4. 공개 전 점검

push하기 전에 매번 합니다. 2.1의 목록이 있어야 합니다. 이 절은 올릴 판에 커밋된 도구를 쓰므로, 도구와 이 문서를 고친 내용을 먼저 올릴 브랜치에 커밋한 뒤 시작합니다. `--objects`가 없는 옛 도구가 커밋돼 있으면 2의 첫 명령은 `error: unrecognized arguments: --objects`와 `exit 2`로 끝나고, 둘째 명령은 `note: board ids:` 줄 없이 끝납니다. 이것은 통과가 아닙니다.

1. 올릴 내용만 담은 새 클론을 저장소 밖에 만듭니다. 같은 셸에서 차례로 실행합니다.

   ```sh
   git rev-parse main
   d=$(mktemp -d "${TMPDIR:-/tmp}/publish_check.XXXXXXXX")
   git init -q "$d/clone"
   git -C "$d/clone" fetch -q --no-tags "$PWD" main
   git -C "$d/clone" checkout -q --detach FETCH_HEAD
   git -C "$d/clone" rev-parse HEAD
   git -C "$d/clone" cat-file --batch-all-objects --batch-check | wc -l
   git rev-list --objects --no-object-names main | wc -l
   ```

   첫째 명령과 여섯째 명령이 출력하는 커밋 id가 같고, 마지막 두 명령이 출력하는 수가 같아야 합니다. 이 수를 1의 객체 수라고 합니다. 그러면 클론의 객체는 `main`에서 닿는 객체뿐이고, 빈 원격에 `git push <원격> main`이 보내는 객체와 같습니다. 클론에 없는 것: reflog, 닿지 않는 객체, `main` 밖의 참조(다른 브랜치, 태그, `refs/original`, stash), 추적하지 않는 파일과 무시되는 파일, 색인과 작업 트리에서 고치는 중인 내용.

   `git clone`을 쓰지 않는 이유: 같은 기기의 경로에서 하는 `git clone`은 `--no-local` 없이는 객체 폴더를 통째로 복사해 닿지 않는 객체까지 담습니다. `--no-local --single-branch --branch main --no-tags`를 줘도 `main`의 이력을 가리키는 주석 태그 객체를 함께 받습니다(git 2.34에서 확인). `git push <원격> main`은 태그를 보내지 않습니다. 다른 브랜치나 태그도 올릴 때는 그 참조도 같은 방법으로 클론에 받아 함께 검사합니다.

2. 클론에서 전체를 검색합니다. 클론 안의 도구, 곧 올릴 판의 도구를 씁니다.

   ```sh
   (cd "$d/clone" && python3 port/device/redact_paths.py --check --objects); echo "exit $?"
   (cd "$d/clone" && python3 port/device/redact_paths.py --check --tracked); echo "exit $?"
   ```

   `--objects`는 클론의 모든 객체를 봅니다: 파일 내용, 트리의 경로 이름, 커밋과 태그의 작성자·커미터·이메일·메시지. `--tracked`는 꺼낸 파일의 내용을 봅니다. 통과 조건은 다음을 모두 만족할 때입니다.
   - 두 명령 모두 마지막 줄이 `0 of N ...`이고 `exit 0`입니다.
   - `--objects`의 `N`이 1의 객체 수와 같고 0이 아닙니다.
   - 두 명령 모두 `note: board ids: N search term(s) checked` 줄이 있고 이 `N`이 0이 아닙니다.

   `note: board ids were NOT checked` 줄이 나오거나 `note: board ids:` 줄이 없으면 id를 검색하지 않은 것이므로 이 검색은 통과로 치지 않습니다. 조건 하나라도 맞지 않으면 push하지 않고 사용자에게 보고합니다. 이 점검에는 `--no-board-ids`를 쓰지 않습니다.

3. 두 검색이 모두 통과하면 사용자가 원래 저장소에서 직접 `git push <원격> main`을 합니다. 그 직전에 `git rev-parse main`이 1의 커밋 id와 같은지 확인합니다. 다르면 1부터 다시 합니다. Claude 세션은 push, 원격 추가, 업로드를 하지 않습니다. 끝나면 클론을 지웁니다.

   ```sh
   rm -rf "$d"
   ```

4. 한 건이라도 걸리면 push하지 않습니다. 걸린 줄(객체 id, 종류, 경로, 걸린 종류)을 사용자에게 보고합니다. 일치한 글자는 출력되지 않습니다. 작업 트리만 고치면 옛 커밋에 남으므로, 걸린 객체가 든 커밋부터 이력을 고칩니다. 이력 고치기는 사용자의 승인 뒤에 합니다. 고친 뒤 1부터 새 클론으로 다시 합니다. 고친 뒤에도 옛 커밋은 원래 저장소의 백업 참조(`refs/original` 등)나 reflog에 남을 수 있고, 이것은 `git push <원격> main`으로 보내지지 않습니다.

5. 이 검색이 찾지 못하는 것:
   - base64 같은 인코딩, 압축된 내용(zip, gzip, 압축 형식의 텐서 파일 안).
   - JSON 이스케이프(`\u0030` 등)로 쓰인 값, UTF-16 같은 다른 문자 인코딩으로 쓰인 값.
   - 바이트 순서를 뒤집은 16진 표기.
   - 구분자로 끊긴 값(`-`, `:`, 공백, 줄바꿈 등으로 나뉜 것).
   - 이진으로 묶인 값(정수를 바이트로 저장한 것).
   - 6자보다 짧은 검색어(길이는 앞의 `0x`를 포함해 셉니다), 0으로만 된 검색어.
   - 목록에 없는 값(다른 보드의 id, 목록을 만든 뒤 바뀐 호스트 이름).
   - 낱말 단위가 아닌 이름. 로그인 이름과 호스트 이름은 앞뒤에 영문자, 숫자, `_`가 붙지 않은 경우만 찾고(`x_<이름>`은 찾지 않음), 3자보다 짧은 이름은 찾지 않습니다.
   - 참조 이름(브랜치, 태그 이름). 올리는 참조의 이름은 따로 확인합니다.
   - push 밖에서 올리는 것(웹에 붙여 넣는 글, 릴리스 첨부 파일 등).

---

작성: 2026-12-08, 구현 에이전트. 검토 뒤 수정 2026-12-08(검토 `port/results/PUBLISH_tools_verify.md`의 고칠 것 1~3). 검증: `port/results/PUBLISH_tools_verify.md`(2026-12-08, 별도 검증 에이전트. 첫 검토는 막힘 0, 고칠 것 5, 참고 14. 수정분 재검증은 막힘 0, 고칠 것 0, 참고 12). **검증 뒤 수정, 재검증 안 됨**: 2.3절 셋째 항목의 문장 하나를 재검증의 참고 21이 적어 준 글자대로 바꿨습니다(2026-12-08, 조율 세션).
