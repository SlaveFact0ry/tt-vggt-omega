# P-5 `--attn` 인자 검증

검증일: 2026-12-08. 대상: 작업 트리의 `port/device/e2e_driver.py`(991줄, sha256 `a3b7ebe8abe44d32`, HEAD는 `3579417c495ac0d6`)와 `models/tests/test_e2e_driver_host.py`(sha256 `1485f783d2a6a224`), `models/tests/test_omega_graph_dryrun.py`의 HEAD 대비 변경분입니다. 보드는 열지 않았고 `board_run.sh`, `tt-smi`, 드라이버의 기기 실행도 하지 않았습니다. `~/tt-vggt`, `~/tt-metal`은 읽기만 했습니다. 저장소 파일은 이 문서 외에는 바꾸지 않았습니다(끝에서 드라이버 sha256이 처음과 같음). 이전 버전 비교와 변형은 스크래치의 복사본(저장소를 심볼릭 링크로 비춘 트리)에서만 돌렸습니다. 포트 클래스(`ttnn_vggt_omega.py`)는 diff에 없습니다.

## 결과 요약

- 판단: 기본 경로는 이전과 같이 써도 됩니다. `--attn sdpa`는 보드에서 마지막 실행으로 돌려도 됩니다. 막힘은 없습니다.
- 막힘 0건, 고칠 것 0건, 참고 5건입니다.
- 테스트: `test_e2e_driver_host.py` 99 passed(129.9초), `test_omega_graph_dryrun.py` 47 passed(37.6초). 기대한 숫자와 같습니다.
- 변형 6개를 모두 테스트가 잡았습니다(표 E).
- 이전 드라이버(HEAD)와 새 드라이버를 같은 가짜 장치 하네스에서 네 가지 인자로 돌려 JSON을 필드별로 비교했습니다. 기존 필드는 값까지 같고 차이는 새 필드 `attn_arg`뿐입니다(시간 잡음 제외).

## 발견 사항

| # | 등급 | 위치 | 무엇 | 왜 |
| --- | --- | --- | --- | --- |
| 1 | 참고 | `ttnn_vggt_omega.py:595-641`, `port/LOG.md:1336` | SDPA 경로(`ttnn.transformer.scaled_dot_product_attention`, `self.sdpa_cfg`, 트레이스 캡처 안의 SDPA)는 이 포트에서 보드에 올려 본 적이 없습니다. 호스트에서는 가짜 장치(`test_dryrun_sdpa_full_graph_s1_s4`)로 76곳 모두 SDPA를 타고 누수가 없음을 보았을 뿐입니다 | 실제 장치에서의 성공, 멈춤 여부, 수치는 호스트로 알 수 없습니다. 멈추면 한도 900초와 감시 스크립트가 다룹니다(4절) |
| 2 | 참고 | `e2e_driver.py:301-304`, `golden_driver.py:303-306` | 판정선은 float64 `pcc64 >= 0.99`뿐입니다. `targets.json`의 목표선(matmul 경로의 값)은 기록만 하고 판정에 쓰지 않습니다. sdpa 결과가 목표선 아래여도 `status`는 목표선 때문에 fail이 되지 않습니다 | 결과 문서에서 목표선과 비교할 때 이 점을 알고 읽어야 합니다 |
| 3 | 참고 | `e2e_driver.py:142-149` 부근 `select_cases`, `_run_all` | `--S 1,4`이면 쌍 회차는 `skipped`(S 목록이 정확히 1..4가 아님)이고 JSON에 `cross_pairs.status == skipped`로 남습니다. `cross_s`는 S = 1, 4만 돕니다. 가짜 장치 실행에서 확인했습니다 | sdpa 실행은 쌍 회차를 하지 않습니다. 의도한 동작입니다 |
| 4 | 참고 | `port/device/__pycache__` | 저장소의 `port/device/__pycache__`에 `e2e_driver`, `golden_driver`의 pyc가 있습니다. 내 모든 실행은 `PYTHONDONTWRITEBYTECODE=1`로 돌렸으므로 내 것이 아니라고 봅니다(추론, 다른 에이전트의 실행) | `.gitignore` 대상입니다. 소유한 쪽이 지우십시오 |
| 5 | 참고 | `e2e_driver.py:169-175` | `knob_refusal`의 sdpa 검사는 `FusedConfig({"VGGT_FUSED_ATTN": "sdpa"})`의 `as_dict()` 전체가 "고정 기본값에서 attn만 바뀐 것"과 같아야 통과합니다. 지금 클래스에서 통과하는 것을 `test_attn_sdpa_refusals_before_ttnn[passes_knob_check]`와 실제 `FusedConfig`로 확인했습니다 | 포트 클래스가 sdpa일 때 다른 노브(예: softmax)를 함께 옮기는 변경이 들어오면 장치를 열기 전에 거부됩니다. 의도한 방어입니다 |

## 1. 기본 경로는 그대로인가

diff 전체(드라이버 본문 변경 6곳)를 읽었습니다.

| 변경 | 위치 | 기본 경로(`--attn` 없음, `matmul`)에서의 효과 |
| --- | --- | --- |
| `ATTN_ARGS = ("matmul", "sdpa")` | `e2e_driver.py:87` | 상수 추가. 기존 코드가 쓰지 않음 |
| `--attn`, `choices=ATTN_ARGS`, `default="matmul"` | `:111` | 새 인자. 다른 인자의 검사 순서와 무관 |
| `fused_env(attn)` | `:157-160` | `matmul`이면 `{}` |
| `knob_refusal(..., attn="matmul")` | `:163-181` | 첫 검사 `FusedConfig({}).as_dict() != EXPECTED_KNOBS`가 그대로 먼저 오고, `attn != "matmul"` 가지는 건너뜀. l1_small, 트레이스 영역 검사 순서와 문구가 같음 |
| 호출 `knob_refusal(tvo.FusedConfig, tables, args.attn)` | `:828` | 호출 위치가 같아 거부 순서(`load_impl` 뒤, `OUT_KEYS` 앞)가 그대로 |
| JSON `attn_arg` | `:796` | 새 필드 하나 |
| 포트 구성 `tvo.FusedConfig(fused_env(args.attn))` | `:894` | `FusedConfig({})`과 같은 호출 |

환경 변수 거부(`td.refuse_reason`, `gd.check_guarded`)는 `main` 첫머리에 있고 diff에 없습니다(diff에 없음).

실행 비교(방법: 이전 `git show HEAD:port/device/e2e_driver.py`를 스크래치에 복사하고, 같은 테스트 하네스의 가짜 장치와 `driver_env`에서 두 드라이버를 같은 인자로 실행, 출력 JSON을 필드별로 비교. 이전 검증 `P-4_tools_verify_pairs.md` D절과 같은 방법). 인자 네 가지: `--kind synthetic --S 1`, `--S 1,2`, `--kind all --S 1,2,3,4`, `--kind synthetic,real --S 1,4`.

- 네 경우 모두 rc는 이전과 새것이 0으로 같고 `exit_code`, `all_ok`도 같습니다.
- 값이 다른 필드: `attn_arg`(이전에는 없음, 새것은 `matmul`)와 시간 값(`warm.s_total`, `warm.steps[].s`)뿐입니다. 트레이스 id(`cases[].tid`), `git.dirty_tracked`(내 복사 트리 때문), 경로, `loadavg`는 비교에서 뺐습니다.
- `--kind all --S 1,2,3,4`에서 `cross_pairs`(쌍 회차)의 내용도 이전과 같았습니다.
- 이전 드라이버에 `--attn`을 주면 argparse가 rc 2로 끝납니다(이전은 이 인자를 모름). 새 드라이버는 `--attn matmul`과 `--attn sdpa`가 rc 0입니다.

`--attn matmul`을 명시한 실행의 JSON은 인자 없는 실행과 같은 필드와 값(`attn_arg: matmul`, `knobs.attn: matmul`)입니다(`test_attn_in_process_run[matmul]`이 `FusedConfig` 구성 목록 `[{}, {}]`까지 단언).

## 2. `--attn sdpa`

| 요건 | 판정 | 근거 |
| --- | --- | --- |
| 설정이 명시한 dict에서만 만들어지고 os.environ을 읽지 않음 | 맞음 | `fused_env`는 인자만 보고 상수 dict를 반환(`:157-160`). `FusedConfig(env)`는 dict가 주어지면 환경을 읽지 않음. `test_attn_env_var_has_no_effect`가 `VGGT_FUSED_ATTN`과 `VGGT_FUSED_SOFTMAX`를 환경에 두고 두 경로의 `as_dict()`가 변하지 않음을 확인. 변형 M2(환경 읽기)를 이 테스트가 잡음 |
| 고정 기본값과 다른 노브가 정확히 하나(attn) | 맞음 | `knob_refusal`이 `{**EXPECTED_KNOBS, "attn": attn}`와 `FusedConfig(env).as_dict()`가 같아야 통과(`:169-175`). 가짜 장치 JSON의 `knobs` 비교: matmul 실행과 sdpa 실행에서 다른 노브는 `attn` 하나뿐(`matmul` 대 `sdpa`) |
| 다른 차이는 `import ttnn` 전, 장치를 열기 전에 거부 | 맞음 | 호출은 `:828`, `import ttnn`은 그 뒤(`with prog.phase("import")`, 골든 적재와 모델 적재 뒤). 거부는 `gd.Refusal` -> rc 2, JSON 쓰지 않음. `test_attn_sdpa_refusals_before_ttnn`(`knob_pin`)가 "TTNN_IMPORTED False", "MODEL_LOADED False", 보고서 없음을 단언. 변형 M3(두 번째 다른 노브를 받아들임)를 `test_attn_sdpa_config_other_than_attn_refused[drift]`가 잡음 |
| `VGGT_FUSED_*` 환경 변수는 여전히 거부 | 맞음 | `gd.refuse_reason`(`golden_driver.py:161-163`)이 `main` 첫머리에서 검사. `--attn` 처리 이전. 기존 `test_refusals`의 `fused` 사건이 그대로 통과 |
| JSON이 실제 노브와 인자를 기록 | 맞음 | `report["knobs"] = port.cfg.as_dict()`(`:896`, 실제 만들어진 설정), `attn_arg`(`:796`). 가짜 장치에서 sdpa 실행: `attn_arg: sdpa`, `knobs.attn: sdpa`. 변형 M5(항상 `FusedConfig({})`), M6(`attn_arg` 미기록)를 테스트가 잡음 |
| CONTEX 10절의 보드 규칙이 이 경로에서도 유지 | 맞음 | 드라이버에서 `attn`을 읽는 곳은 `args.attn` 세 곳(`:828`, `:796`, `:894`)뿐이고 흐름(`_run_all`: eager -> warm -> traced -> cross_s -> cross_pairs, 마지막에 정리)은 `attn`에 의존하지 않습니다. 가짜 장치에서 `test_attn_in_process_run[sdpa]`가 `_assert_no_eager_after_first_capture`(첫 캡처 뒤 eager 없음), `_assert_traces_released_once`(트레이스 둘, 각각 한 번 해제), `_assert_cleanup`(정리 순서: sync -> release -> 메모리 보기 4회 -> close, 장치 한 번 열고 한 번 닫음)을 단언하고 통과 |

## 3. 테스트와 변형

| 실행 | 결과 |
| --- | --- |
| `test_e2e_driver_host.py` | 99 passed, 129.9초 |
| `test_omega_graph_dryrun.py` | 47 passed, 37.6초 |

E. 변형(복사본에서, 각각 `-k attn`로 새 테스트만 실행):

| # | 변형 | 결과 |
| --- | --- | --- |
| M1 | `fused_env`가 sdpa에서도 `{}`를 반환 | 잡음(8 failed) |
| M2 | `fused_env`가 `os.environ["VGGT_FUSED_ATTN"]`을 읽음 | 잡음(1 failed: `test_attn_env_var_has_no_effect[matmul]`) |
| M3 | `knob_refusal`이 attn만 비교(두 번째로 다른 노브를 받아들임) | 잡음(1 failed: `..._config_other_than_attn_refused[drift]`) |
| M4 | 기본값이 sdpa | 잡음(2 failed) |
| M5 | 포트를 인자와 상관없이 `FusedConfig({})`로 구성 | 잡음(1 failed: `test_attn_in_process_run[sdpa]`) |
| M6 | `attn_arg`를 기록하지 않음 | 잡음(3 failed) |

6개 중 6개를 잡았고 살아남은 변형은 없습니다.

## 4. 보드에서 `--attn sdpa`를 돌리기 전에 알아 둘 것

사실과 근거만 적습니다. 판정선과 경로는 모두 `e2e_driver.py`입니다.

- **PCC가 0.99 아래일 때**(eager 단계): `_output_checks`가 `pcc` 검사를 `blocks_capture=False`로 표시합니다(`:301-304`). 그 경우는 `status == fail`, `rc = max(rc, 1)`로 기록되고(`:447` 부근의 eager 단계 `elif res["status"] != "pass"`), `warm`과 traced 단계는 계속됩니다. 형태 오류와 비유한 값(`shape`, `finite`)만 eager에서 캡처를 막습니다(`blocking_shape=True`, `:299-300`).
- **traced 단계에서 PCC가 0.99 아래일 때**: 그 케이스가 `status == fail`, `rc = max(rc, 1)`이고 다음 케이스로 이어집니다(`_traced_phase`, 예외가 아니면 멈추지 않음). 종료 코드 1, `all_ok == False`, 장치는 정상 정리 경로로 닫힙니다.
- **비트 비교(`trace_eq_eager_finished`, `trace_eq_eager_raw`, `repeat_identical`, `tokens_identical`, `trace_input_intact`)가 실패할 때**: traced 단계의 검사 목록(`:559-562`)에 들어가 케이스가 fail(rc 1)이 되고 계속합니다. eager의 `repeat_identical`, `input_intact`, `tokens_deterministic`은 `blocks_capture=True`라서(`_eager_case` 끝 부분) 실패하면 `integrity_ok`가 거짓이 되고 `warm`을 건너뜁니다(`_run_all`의 `blocked` 가지, `warm.status` = `skipped: eager phase integrity check failed`, 케이스는 `skipped`, rc 1). 이 경우 트레이스를 한 번도 캡처하지 않았으므로 살아 있는 트레이스가 없습니다.
- **eager 단계에서 예외**: 케이스 안에서 나면 `status == error`, `rc = 3`, `blocked`(warm 건너뜀)이고 `_eager_case`의 `finally`가 영구 입력 `x_dev`를 해제합니다(`:337-` 의 `port._free(x_dev)`). `port._prepare(S)`처럼 케이스 밖에서 나는 예외는 `main`의 `except Exception`으로 올라가 `rc = 3`(이 시점의 rc는 3)입니다. 어느 쪽이든 마지막 `finally`가 SIGINT를 무시로 바꾸고 `synchronize_device`, `port.release()`, 메모리 보기, `close_device`를 순서대로 실행합니다(`:915-960`). 각 단계는 자기 예외를 `cleanup_errors`에 적고 다음으로 가며, `cleanup_errors`가 있으면 rc 0이 3이 됩니다.
- **`port.warm` 중 예외(예: SDPA 캡처 실패)**: `_warm_phase`가 `status = error`로 적고 다시 올립니다. 포트의 `_capture`는 시작한 캡처를 정확히 한 번 끝내고 `_abandon_capture`로 해제하며(`ttnn_vggt_omega.py:1144-1150`, 1226-1242) 이미 등록된 트레이스는 `finally`의 `port.release()`가 해제합니다. rc 3.
- **장치가 열린 채 남거나 트레이스가 살아 남는 경로**: 소스에서 찾지 못했습니다. `close_device`는 `finally`에서 항상 실행되고, `port.release()` 실패 시에도 이어서 닫습니다(`:921-932`). 호스트 테스트는 이 경로를 기본 경로의 사건(예외, KeyboardInterrupt, release 실패)으로 이미 검증하고, 이 변경은 그 흐름을 건드리지 않습니다. 가짜 장치 `test_attn_in_process_run[sdpa]`는 정상 경로의 정리만 확인했습니다. 한계: 실제 장치가 멈추면 프로그램이 끝나지 않을 수 있고 그때는 감시 스크립트의 SIGINT(rc 130, 같은 정리 경로)와 한도가 다룹니다.
- **한도 900초와 `P-4.md` 3절의 실행 시간**: e1 20 s, e2 24 s, e3(10경우 전부) 63 s, e4(synthetic, real, S = 1..4) 56 s이고 한도는 600 또는 900 s였습니다(`P-4.md` 3.1절). sdpa 실행은 케이스 4개(`synthetic`, `real` x S = 1, 4)로 e4보다 작고, 쌍 회차도 하지 않습니다. 새 커널 컴파일이 JIT 캐시 적중 없이 더해질 수 있지만(P-4의 e3, e4는 1325/1325 적중), 900 s는 e3의 약 14배라서 한도와 어긋나지 않습니다. SDPA 컴파일에 걸리는 시간은 호스트에서 알 수 없습니다(추정).
- **실행 형태**: `--kind synthetic,real --S 1,4 --attn sdpa --impl-sha256 848c7e9a78d79fbd`는 가짜 장치에서 rc 0, 케이스 `(synthetic, 1)`, `(real, 1)`, `(synthetic, 4)`, `(real, 4)`가 pass, `warm.captured == [1, 4]`, `cross_pairs.status == skipped`였습니다. 기본 경로 명령(`--kind all --S 1,2,3,4`, 인자 없음)은 그대로 쓸 수 있습니다.

## 5. 실행한 것

- 읽기: `git diff HEAD`의 세 파일, `e2e_driver.py`의 `main`, `_run_all`, `_eager_phase`, `_traced_phase`, `_warm_phase`, `_cross_*`, 포트의 `_attention`, `_capture`, `golden_driver.py`의 `compare`, `refuse_reason`.
- 실행: 두 테스트 파일 각각 한 번(한 번에 한 pytest), 이전/새 드라이버 JSON 비교(스크래치의 별도 트리에서 비교용 테스트를 돌림), 변형 6개.
- 하지 않은 것: 보드 실행, `board_run.sh`, `tt-smi`, 저장소 파일 수정, 커밋.
