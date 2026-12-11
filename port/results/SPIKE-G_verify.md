# SPIKE-G 결과 문서 검증

## A차

### 대상

- `port/results/SPIKE-G.md`(371줄). 쓴 쪽과 다른 에이전트가 검증했습니다. 보드는 열지 않았고, `port/device/board_run.sh`를 쓰지 않았고, 실제 `ttnn`을 불러오지 않았습니다. `~/tt-metal`과 `~/tt-vggt`는 읽기만 했습니다.
- 근거 파일: `port/results/SPIKE-G_device/`(`events.log`, `spikeg_g1.json` ~ `spikeg_g4.json`, `spikeg_g*.log`, `*_ttsmi_check.txt`), `git show 5c2bbcf:port/spike/generic/spike_generic.py`, `models/demos/vggt_omega/tt/kernels/eltwise_sfpu.cpp`, tt-metal `8b98410e730`의 `tests/ttnn/unit_tests/operations/debug/test_generic_op.py`와 문서가 인용한 소스, `port/LOG.md`의 SPIKE-G 항목(21:38, 21:53, 21:56, 21:57).

### 방법(명령 그대로 또는 요지)

- 네 JSON을 `python3`로 읽어 문서의 표 줄(3.1, 3.2, 3.3의 표)과 소단계 값을 하나씩 대조했습니다(임시 스크립트는 scratchpad의 `spikeg_ver/`에만 두었습니다).
- 문서 98~300줄의 숫자 토큰(소수점 아래 셋 이상 또는 네 자리 이상) 164개가 JSON, `events.log`, `.log`, `ttsmi_check`에 나오는지 확인했습니다.
- `sha256sum`으로 tt-metal의 `tests/tt_metal/tt_metal/test_kernels/compute/eltwise_sfpu.cpp`와 레포 사본, 작업 트리의 드라이버와 `git show 5c2bbcf:port/spike/generic/spike_generic.py`를 각각 비교했습니다.
- `command grep -ciE 'warn|error|fail|except|traceback|critical|fatal' port/results/SPIKE-G_device/spikeg_g?.log`와 줄 확인, JSON의 `error`·`traceback`·`cleanup_errors` 키 확인.
- `git diff 44d99a9 5c2bbcf --stat`, `git status --porcelain`, `git --no-optional-locks -C ~/tt-metal status --porcelain`, 각 파일의 수정 시각(`stat -c %y`, 날짜만).
- 원 테스트 15~135줄, 드라이버 12~19, 55~57, 115~130, 136~141, 201, 252~272, 299~343, 351~376, 400~438, 444~516, 519~680, 734, 771~813줄과 tt-metal 소스(`program_descriptors.hpp` 141·144, `ttnn-nanobind/program_descriptors.cpp` 702~708·762, `kernel.cpp` 50~90·118~122, `generic_op_device_operation.cpp` 48~123, `generic_op_program_factory.cpp`, `models/common/utility_functions.py` 1072~1077, `mesh_device_operation_adapter.hpp` 686~753, `program_descriptors.cpp` 184~)를 열어 줄 번호와 내용을 대조했습니다.
- `python3 port/device/redact_paths.py --check port/results/SPIKE-G.md`, `command grep -n '/home/\|/tmp/' port/results/SPIKE-G.md`.

### 결과 요약

- 막힘 0, 고칠 것 4, 참고 6.
- 문서의 모든 수치는 근거 파일과 맞습니다. 통과 판정(G1~G4)은 JSON의 기록과 드라이버 코드로 정당합니다. 오류는 없고, 문서에 없는 경고도 없습니다. 지시 항목 중 전달되지도 않고 "하지 않은 것"에도 없는 것은 없습니다(단, 아래 고칠 것 2의 규칙 준수 진술 부족).

### 번호 붙은 발견

**고칠 것**

1. (고칠 것) 1절 요약(34~43줄)에 한계가 없습니다. 표의 G1~G4 줄만 읽으면 "`generic_op`가 p150a에서 된다"로 읽힙니다. 한계는 6절(336~339줄)에만 있습니다. 1절의 표 아래에 다음을 한 문장씩 넣을 것: 커널은 tt-metal 시험 커널을 고치지 않은 사본입니다(포트를 위해 쓴 커널은 시도하지 않음). G3과 G4는 64 타일, 코어 묶음 하나(64코어 × 1)로만 돌았습니다. `SourceType.SOURCE_CODE`는 시도하지 않았습니다. 각 단계는 한 번씩 돌렸습니다. (G4 줄에 64 타일이라는 말이 없고 G3 줄도 같습니다.)
2. (고칠 것) 지시의 "규칙" 이행 진술이 문서에 흩어져 있고 일부가 없습니다. 있는 것: 제한 시간(3.0절 표: 600, 600, 300, 300초, `events.log`의 `limit` 값과 맞음), `lock taken` 줄(3.1~3.4절), 리셋 안 함(348줄), `~/tt-metal` 미수정(349줄). 없는 것: (a) 포트 클래스를 고치지 않았다는 진술과 근거. 근거는 `git diff 44d99a9 5c2bbcf --stat`이며 바뀐 파일은 `models/demos/vggt_omega/tt/kernels/eltwise_sfpu.cpp`, `port/LOG.md`, `port/spike/generic/README.md`, `port/spike/generic/spike_generic.py` 넷뿐이고 `models/demos/vggt_omega/tt/ttnn_vggt_omega.py`는 없습니다. 7절 (b)는 세 파일만 적고 `port/LOG.md`를 빼서 `git show --stat`과 한 줄 차이가 납니다(4개 파일, 1023줄 추가). (b) `kill -9`를 쓰지 않았고 신호를 보낸 적이 없다는 것(멈춤이 없었다는 말은 36줄에 있으나 지시 규칙에 대한 직접 진술은 없음). (c) 실행 뒤 `port/BOARD.lock`이 없다는 것(LOG 21:57에만 있음; 이 검증 때도 없음을 확인). 위 셋을 3.0절이나 6절에 한 줄씩 넣을 것.
3. (고칠 것) 3.1절 144줄 "1 타일 뒤 64 타일 전에 항목이 1에서 2로 늘었는데, 그 사이의 장치 op은 덧붙인 `ttnn.exp` 하나뿐입니다"는 근거가 `cache_entries` 전후 값뿐인 추론인데 라벨이 없습니다. 그 사이에는 `from_torch`(64 타일 업로드)와 `allocate_tensor_on_device`도 있고(`spikeg_g1.log` 45~47줄) 그것들이 항목을 만들지 않는다는 기록은 없습니다. 같은 문단이 "64 타일의 `ttnn.exp`는 항목을 늘리지 않았다"고(3 → 3) 적고 있어 "`ttnn.exp`가 늘렸다"는 귀속과도 맞지 않습니다. 고칠 문구: "1 → 2의 원인은 기록으로 판정할 수 없습니다(추론: 덧붙인 `ttnn.exp`). 64 타일 뒤에는 3 → 3입니다."
4. (고칠 것) 3.3절 244줄과 6절의 "보고된 것(직접 확인하지 않음)"은 이 검증에서 확인되었으므로 갱신할 것(아래 "런타임 인자 갱신" 참조). 현재 문구 "같은 폴더의 `generic_op_program_factory.cpp`(37줄)에는 그 복사가 보이지 않고, 그 처리가 있는 곳은 찾아 읽지 않았습니다"는 틀리지 않으나, 확인 뒤에는 "검증 에이전트가 읽어 확인함"으로 바꾸고 위치를 적을 것.

**참고**

5. (참고) 3.3절 243줄: 커널 해시의 필드 나열(`kernel_source`, `source_type`, `core_ranges`, `compile_time_args`, `named_compile_time_args`, `defines`, `common_runtime_args.size()`, `runtime_args.size()`, `config`)은 소스(`generic_op_device_operation.cpp` 53~69줄)에서 두 가지가 빠졌습니다: `hash_named_args_schema(kernel.blaze_named_args)`와 `kernel.config.index()`. 런타임 인자의 값이 아니라 개수가 들어간다는 결론에는 영향이 없습니다.
6. (참고) 3.3절: G3의 B와 C가 "캐시를 탔다"는 근거는 `num_program_cache_entries`가 늘지 않았다는 것(1 → 1), 해시 일치, 첫 호출 3.94 ms 대 0.11 ms입니다. 이 API는 항목 수이지 적중 수가 아닙니다. 문서가 "적중"이라고 직접 쓰지는 않았으나(결과는 "1 → 1"로만 적음), 지시의 "캐시를 타는지"에 대한 답이 간접 증거임을 한 줄로 밝히면 좋습니다. 또 B는 "같은 호출"이 아니라 새 출력 버퍼와 다시 만든 디스크립터로 부른 호출입니다(213줄에 이미 적혀 있음, 맞음).
7. (참고) 문서 3줄: "검증 전"과 5절 "검토"는 이 검증 뒤 갱신 대상입니다. 5절은 실행 전 검토만 다루므로 실행 뒤 검증(이 문서)을 한 줄 더하면 됩니다.
8. (참고) 3.4절 286줄 "그 사이의 `buffer_address()`(606~607줄)와 `mark_corruptible`(611줄)은 호스트 쪽 조회·표시입니다(주석에 따른 것으로, 소스로 확인하지 않음)": 문서가 "확인하지 않음"으로 표시했고 과장하지 않았습니다. 드라이버 코드에서 `end_trace_capture`(597줄 부근)와 `release_trace`(661줄) 사이에 `ttnn.` 호출은 `synchronize_device`, `buffer_address`, `mark_corruptible`, `copy_host_to_device_tensor`, `execute_trace`, `to_torch`뿐입니다(이 검증에서 확인). 이 기재 방식은 적절합니다.
9. (참고) 6절 343줄, 322줄: JIT 산출물 위치와 `BuildKernels` 통계의 뜻은 "소스에서 확인하지 않음"으로 올바르게 표시되어 있습니다. 이 검증에서도 `tt_metal/jit_build/build.cpp`는 읽지 않았습니다.
10. (참고) 3.0절 102줄이 말한 `golden_driver.py` 91줄 `ENV_PREFIXES`, 2.2절의 드라이버 줄 인용 전부(약 45개), 원 테스트 줄 인용 전부(15, 16, 19, 23~37, 40~45, 48, 72, 77, 90~91, 98~99, 106~109, 123~134)가 맞습니다. 틀린 줄 인용은 찾지 못했습니다.

### 확인 결과 항목별

**1. 수치 재계산**

- 표의 항목(G1·G2 표 6줄 × 11개 값, G3 표 3줄 × 8개, 위의 `ok` 판정 포함)과 소단계 값(G4의 여덟 소단계, 비트 비교 열한 개, 재생 시간 열두 개, 해시, 주소, 트레이스 id)을 JSON에서 다시 읽어 문서의 줄과 맞춰 보았습니다. 이어서 문서 98~300줄의 숫자 토큰 164개의 존재를 확인했습니다. 합쳐서 약 300개 값을 다시 계산했고, 불일치는 0개입니다.
  - 토큰 확인에서 미일치로 나온 16개는 모두 설명됩니다: 해시 앞자리 `56120`(드라이버 sha256의 앞부분), 반올림(0.99997182, 0.0068), 줄 번호 13개.
  - 표 대조에서 "MISS"로 나온 7개는 내 스크립트의 불리언(True) 비교와 "110"(문서가 G2 704 줄에 코어 수 대신 "G1과 같음"이라 적음)이며 실제 불일치가 아닙니다.
- 코어 나눔: 1 타일 1코어, 64 타일 64코어(`[0,0,5,9]`와 `[6,0,6,3]`, 6 × 10 + 4), 704 타일 44코어 × 7(4 × 10 + 4) + 66코어 × 6(6 + 6 × 10) = 308 + 396 = 704, 합 110코어. 문서와 맞습니다.
- `exit_code` 0, `pass` true, `failed_at` null, `interrupted` false, `git.head` `5c2bbcf`(앞 7자), `git.dirty_tracked` `port/results/PUB-2.md`, `device`(`Arch.BLACKHOLE`, 격자 `[11, 10]`, `l1_small_size` 65536, `trace_region_size` 1610612736), `env`의 `TT_` 변수(`TT_DEVICE_ID`, `TT_METAL_HOME`, `TT_METAL_RUNTIME_ROOT`, `TT_WEIGHTS_REVISION`; `TT_METAL_KERNEL_PATH` 없음), `start`·`end`, `phases_s` 네 단계 모두 문서와 같습니다.
- `events.log`: `lock taken` 시각(21:56:50, 21:56:57, 21:57:03, 21:57:25), `program exit rc=0 after` 6, 6, 4, 4초, 제한 600, 600, 300, 300초, 온도 44.4, 45.0, 46.0, 45.7 °C, 전력 19.0 W, `aiclk= 800`, `dram_status=True`, `board_type=p150a` 모두 문서의 표와 같습니다. 잠금 pid는 각 JSON의 `BOARD_LOCK_PID`와 `events.log`가 일치합니다.
- 해시: G1·G2의 세 타일 수 해시가 서로 다르고, G3 A·B·C와 G4 `eager`·`warm`의 해시는 G2의 64 타일 해시(9088234211181990542)와 같습니다. 문서와 맞습니다.

**2. 판정 근거(드라이버 `pass`와 별개로)**

- G1: 세 타일 수의 `pcc64` 0.99997102 / 0.99997197 / 0.99997188, 최대 절대 오차 0.011289669 모두 기록되어 있고(지시: 1·64·704 타일의 PCC와 최대 오차) 통과 기준(0.9999, 드라이버 자체 문턱이라고 표시됨) 위입니다. 통과 정당합니다. `ttnn.exp`와 비트 동일(다른 원소 0), `allclose_default` true.
- G2: JSON `kernel.compute_source_passed`는 `~`로 표기된 절대 경로(레포 사본)이고, 드라이버 코드(`compute_source`, 200~201줄)가 넘기는 것은 `os.path.join(R, REPO_COMPUTE)`이며 `R`은 `golden_driver.py` 60줄의 `os.path.abspath(...)`로 만든 레포 루트의 절대 경로입니다. 트리 경로가 아닙니다. `sha256sum` 직접 계산: 트리 파일과 레포 사본 모두 `94e54c0d6f232d5a26f395a1700ce2dfa419fd626e40698ad0a78076268fab0a`로 같습니다. 통과 정당합니다. 거부 분기는 일어나지 않았고 `SourceType`의 값(`FILE_PATH`, `SOURCE_CODE`)은 소스에서 확인되었습니다(`program_descriptors.hpp` 141줄, 이 검증에서 열어 봄).
- G3: A 0 → 1, B 1 → 1(A와 비트 동일, 해시 동일, 새 출력 주소), C 1 → 1(입력 주소 5897856 ≠ 5848704, `exp(X2)` 대비 0.99997182, `exp(X1)` 대비 0.0068, A와 비트 단위로 다름 65125 / 65536). 지시의 두 질문("두 번째가 캐시를 타는지", "입력 텐서를 바꿔도 결과가 맞는지")에 대한 답으로 정당합니다(고칠 것 없음. 참고 6 단서). 검토가 지적한 세 조건은 JSON에서 성립합니다(`A_added` 1, B `pcc64` 0.99997197, X2의 주소와 seed가 다름).
- G4: 드라이버 코드(519~680줄)와 `spikeg_g4.log`의 `->` 줄 순서가 일치합니다: eager(생성·`generic_op`·`ttnn.add`·읽기·해제) → 영구 입력 위 예열 한 번(트레이스 없음) → `begin_trace_capture` → `generic_op (capture)` → `ttnn.add (capture)` → `end_trace_capture` → `synchronize_device` → 재생 셋과 D2 재생(각각 `copy_host_to_device_tensor`, `synchronize_device`, `execute_trace`, `synchronize_device`, `to_torch`) → `release_trace` → 해제. 지시의 두 규칙(캡처 전에 eager로 한 번, 트레이스가 살아 있는 동안 eager 없음)을 지킨 기록입니다. 재생 셋은 eager와 비트 단위로 같고(다른 원소 0 / 65536) `replay_1`, `replay_2`는 `replay_0`과도 같습니다. 통과 정당합니다.
- 순서: 앞 단계 종료 뒤에 다음 단계가 시작되었습니다(g1 종료 21:56:57과 g2의 `lock taken` 21:56:57, g2 종료 21:57:03과 g3 21:57:03, g3 종료 21:57:07과 g4 21:57:25: 18초 간격). "종료 코드 0일 때만 이어서" 돌렸다는 것은 `events.log`로는 직렬임까지만 보이고 조건 분기는 LOG의 진술입니다.

**3. 명령**

- 3.1~3.4절의 `board_run.sh` 네 줄은 LOG 21:53 항목의 네 줄과 글자까지 같습니다. `events.log`의 `lock taken ... cmd=` 네 줄과 문서의 인용이 같고, 이름·소유자(`coordinator`)·제한 시간이 맞습니다. 모든 실행에 제한 시간이 걸려 있습니다.

**4. 오류 전문**

- 네 JSON: 최상위 `error`와 `traceback` 모두 null, `cleanup_errors` 키 없음, `interrupted` false. 소단계(3 + 3 + 3 + 8 = 17)의 `error`·`traceback` 모두 null. 오류 없음이 맞습니다.
- 네 `.log`: 위 grep에서 파일마다 3줄(설정 덤프 줄, 장치 열 때의 `warning` 줄, `exit 0` 줄). 문서 297줄과 같습니다. `warning`은 메인보드 모델을 알 수 없다는 내용이고 문서는 이름을 옮기지 않았습니다. 이 줄의 소스 위치 `physical_system_discovery.cpp:119`도 맞습니다. 문서에 없는 다른 경고는 없습니다(`[p23] ... prctl` 줄은 오류가 아님).

**5. 소스 인용**

- 줄 인용 전부 확인: `program_descriptors.hpp` 141(`enum class SourceType { FILE_PATH, SOURCE_CODE };`)·144, `ttnn-nanobind/program_descriptors.cpp` 702~708·762, `kernel.cpp` `resolve_path` 50~90(절대 경로 52~54, 현재 폴더 57~62, 커널 폴더 67~72, 시스템 폴더 75~78, 루트 81~86, `TT_THROW` 89), `KernelSource::from_path` 118~122, `utility_functions.py` 1072~1073·1076~1077(`skip_for_blackhole`은 `pytest.mark.skipif`일 뿐), `generic_op_device_operation.cpp`의 해시 48~123줄(런타임 인자는 `.size()`만, `compute_program_hash`는 텐서 인자를 쓰지 않음), `generic_op_program_factory.cpp`는 37줄 파일.
- "원 테스트 대 스파이크" 표(2.2절)는 원 테스트와 드라이버 양쪽에 대조했고 모두 맞습니다(격자, 묶음 둘, `core_ranges`, 런타임 인자, 타일 수, 입력 데이터, `source_type`, 판정, 기록). 원 테스트 compute 커널의 `source_type` 주석 처리(109줄)와 `ttnn.exp`·`allclose` 비교(124~134줄)도 맞습니다.
- "보고된 것, 확인하지 않음" 표시: 3.3절 244줄, 3.4절 286줄, 6절 340·343·346줄, 5절 322줄. 모두 확인된 것처럼 쓰이지 않았습니다.

**런타임 인자 갱신(프로그램 캐시 적중 때)**

- 확인했습니다. `ttnn/api/ttnn/mesh_device_operation_adapter.hpp`의 727~753줄 구간: 캐시 적중 때 ProgramDescriptor 변형의 연산자는, 팩토리가 `emplace_runtime_args()`로 묶음을 선언했거나(`resolved_bindings.rt_args`가 비어 있지 않음) `get_dynamic_runtime_args()`를 가진 경우에만 "빠른 길"(`apply_resolved_bindings`)을 쓰고, 그렇지 않으면 `else` 분기(약 748~752줄)에서 `invoke_per_coord(...)`로 이번 호출의 디스크립터를 다시 얻어 `apply_descriptor_runtime_args(program, desc)`를 부릅니다. `tt_metal/impl/program/program_descriptors.cpp` 184~193줄 이후의 `apply_descriptor_runtime_args`는 디스크립터의 커널마다 코어별 런타임 인자를 캐시된 프로그램의 인자에 값으로 덮어씁니다(공통 런타임 인자는 제자리 갱신). `ttnn/cpp/ttnn/operations/generic/`에는 `emplace_runtime_args`도 `get_dynamic_runtime_args`도 없고(`grep` 결과 없음), `GenericMeshDescriptorFactory::create_descriptor`(`generic_op_program_factory.cpp` 12~36줄)는 `operation_attributes.mesh_programs`에 든 이번 호출의 디스크립터를 그대로 돌려줍니다. 따라서 generic op은 `else` 분기로 가고, 캐시 적중 때 버퍼 주소를 포함한 런타임 인자가 이번 호출의 디스크립터에서 새로 복사됩니다. G3 C(새 주소의 X2에 맞는 출력)와도 맞습니다. 구현 에이전트의 보고는 사실이었습니다. 단 이것은 소스 읽기이고 `TT_DESCRIPTOR_PATCHING_PARITY_CHECK` 같은 컴파일 조건과 이 빌드가 이 경로를 쓰는지(헤더 안 다른 변형이 선택될 가능성)는 따로 확인하지 않았습니다.

**6. 완성도**

- 지시 항목 대조: G1(코어 격자 옮김, 트리 커널 그대로, 1·64·704 타일, float64 PCC, 최대 오차) 전달. G2(레포 복사, 그 경로로 호출, 거부 분기 설명, `SourceType` 확인) 전달. G3 전달. G4(그래프, 3회 재생, 재생끼리·eager와 비트 비교, 두 트레이스 규칙) 전달. 출력 네 가지(단계별 통과·실패, 명령, 오류 전문, 재지 않은 것) 전달. 규칙 항목은 위 고칠 것 2 외에 전달되었습니다.
- 전달도 안 되고 "하지 않은 것"에도 없는 항목: 없음.
- "재지 않은 것" 항목의 진위: 6절 336~349줄의 항목을 하나씩 대조했고(직접 쓴 커널 미시도, reader·writer는 트리 안, `SOURCE_CODE`·상대 경로·`TT_METAL_KERNEL_PATH` 미시도, G3·G4는 64 타일·묶음 하나, G4 범위, bf16과 `exp`만, 성능 미측정, 프로세스 사이 캐시 미측정, 한 번씩, 리셋 없음, `~/tt-metal` 미수정, `NOTICE`·`README.md` 미수정) 모두 JSON·드라이버와 맞습니다. 커널이 고치지 않은 시험 커널 사본이라는 것, G3·G4가 64 타일·묶음 하나라는 것, `SOURCE_CODE` 미시도는 문서 6절과 3.2절에 분명히 있습니다(1절에 없음이 고칠 것 1).

**7. 어조와 범위**

- `generic_op`를 쓰자는 권고, 다음 단계 설계, 과장: 찾지 못했습니다. 문서가 32줄에서 범위를 명시합니다. 7절은 "선택지"만 나열하고 권고하지 않습니다. 라벨 없는 추론은 고칠 것 3의 한 곳입니다. 출처 없는 숫자와 내부 모순은 찾지 못했습니다(106줄의 `--owner agent-SPIKEG`와 실제 `--owner coordinator`의 차이는 문서가 직접 설명).

**8. 규칙 준수 증거**

- `git diff 44d99a9 5c2bbcf --stat`: 4개 파일, 1023줄 추가(`models/demos/vggt_omega/tt/kernels/eltwise_sfpu.cpp` 80, `port/LOG.md` 68, `port/spike/generic/README.md` 43, `port/spike/generic/spike_generic.py` 832). 포트 클래스 파일은 없습니다. 스파이크 코드는 `port/spike/generic/`에 있습니다.
- `git -C ~/tt-metal rev-parse --short=11 HEAD`는 `8b98410e730`. `git --no-optional-locks -C ~/tt-metal status --porcelain`은 10줄: 수정된 추적 파일 3(`tt_metal/programming_examples/` 아래), 추적하지 않는 항목 7(루트 3, `tt_metal/programming_examples/` 아래 4). 열 항목의 수정 시각은 2026-07-08(5), 2026-09-17(3), 2026-09-23(2)로 이 작업 전입니다. 문서 349줄과 일치합니다.
- `git status --porcelain`(이 레포): `port/LOG.md`·`port/results/PUB-2.md` 수정, `port/results/SPIKE-G.md`와 `port/results/SPIKE-G_device/` 미추적(이 문서 쓰기 전). `port/BOARD.lock` 없음. 시스템 부하는 1분 0.10.

### 다시 계산한 수

- 약 300개(표 값 약 90 + 토큰 164 + `events.log`·JSON 헤더·소단계 오류 항목 약 50). 불일치 0. 문서와 근거가 다른 사실은 없고, 위 고칠 것은 모두 서술의 빠짐과 라벨에 관한 것입니다.

### 확인하지 못한 것

- 보드에서의 재실행(하지 않음. 이 검증은 기록과 소스만 봅니다).
- `tt_metal/jit_build/build.cpp` 113~132줄(JIT 산출물 위치)과 `BuildKernels` 통계의 뜻.
- 런타임 인자 갱신을 쓰는 헤더 변형의 선택(컴파일 조건)과 `GenericOp`의 실제 바인딩 경로를 컴파일 결과로 확인하는 일.
- `ttnn.exp`가 1 타일에서 항목을 하나 늘리고 64 타일에서 늘리지 않은 이유(문서도 조사하지 않았다고 적음).
- `ttnn.mark_corruptible`, `buffer_address()`가 장치 호출이 아니라는 것의 소스 확인.
- 문서 밖의 `port/spike/generic/README.md`의 내용 전체(첫 줄만 읽음).

### 공개 위생 확인

- `python3 port/device/redact_paths.py --check port/results/SPIKE-G.md`: `0 of 1 file(s) name the home path, login, host or a board id`(`note: board ids: 17 search term(s) checked; 3 term(s) shorter than 6 characters or all zeros not checked`).
- `command grep -n '/home/\|/tmp/' port/results/SPIKE-G.md`: 일치 없음.
- 이 파일(`port/results/SPIKE-G_verify.md`)에 같은 검사를 했습니다: `0 of 1 file(s) name the home path, login, host or a board id`. 홈 경로, 로그인 이름, 호스트 이름은 이 파일에 없습니다(grep 패턴 문자열 두 곳 제외).

## B차: A차 뒤의 수정분

### 대상과 방법

- 대상: A차 뒤에 고친 `port/results/SPIKE-G.md`(423줄, sha256 앞 16자 `8fa0f27bb3146688`). 이 판의 사본을 scratchpad의 `spikeg_ver/new.md`에 두었습니다. 보드는 열지 않았고, 실제 `ttnn`을 불러오지 않았고, `~/tt-metal`은 읽기만 했습니다.
- 명령(요지): `git --no-optional-locks diff 44d99a9 5c2bbcf --stat`와 `--name-only`, `git show --stat 5c2bbcf`, `test -e port/BOARD.lock`, `grep -c "STOP:" port/results/SPIKE-G_device/events.log`, `sed -n`으로 `port/device/board_run.sh`(91, 355~373, 384~434줄), 드라이버(`git show 5c2bbcf:port/spike/generic/spike_generic.py`의 사본) 408~440·471~477줄, tt-metal의 `mesh_device_operation_adapter.hpp`, `program_descriptors.cpp`, `generic_op_program_factory.hpp`·`.cpp`, `generic_op_device_operation.hpp`의 인용 줄 열기. A차의 숫자 확인 스크립트를 새 문서에 다시 돌렸습니다.
- A차 문서의 사본이나 해시를 두지 않았으므로 줄 단위 diff는 못 했습니다. 대신 아래 "바뀌지 않았음의 확인"의 재확인으로 갈음했습니다.

### 결과 요약

- 막힘 0, 고칠 것 0, 참고 3. 보고된 수정 일곱 건 모두 파일과 맞습니다.

### 항목별 확인

1. 1절(46~55줄): 한계 문장 넷(고치지 않은 시험 커널 사본·직접 쓴 커널 미시도, G3·G4는 64 타일·묶음 하나, `SOURCE_CODE` 미시도, 한 번씩)이 있고 6절과 같습니다. G3·G4 줄에 "64 타일"이 있고 G2 줄은 "디스크립터 해시와 호출 시간은 G1과 다릅니다"로 JSON과 맞습니다(호출 시간 554.4/0.80/539.5 대 514.2/0.68/532.4 ms).
2. 3.0.1절(129~151줄): 제한 시간: `events.log`의 `limit 600s, 600s, 300s, 300s` 네 줄과 같음. `BOARD.lock`: `lock taken` 네 줄 있음, `test -e port/BOARD.lock` 종료 코드 1(내가 22:15에 확인; 문서가 말한 22:11의 실행은 재현할 수 없고 지금 상태만 확인). 신호: `events.log`의 `STOP:` 줄 0개, `program exit rc=0` 네 줄. `board_run.sh` 91줄 주석에 "Never SIGKILL, never a board reset", `sig_program`은 358~372줄(`kill -INT`, `kill -TERM`만), 호출은 416줄과 419줄뿐, 386~433줄이 `if [ -n "$reason" ]` 블록으로 `STOP:` 알림은 388줄. `kill` 호출은 이 파일에서 그 둘과 `kill -0`(357줄, 신호 아님)뿐입니다. 리셋 기록 없음(`events.log`, LOG). 스파이크 위치와 `git diff --stat`: 문서에 인용된 5줄 블록을 내가 돌린 출력과 글자 단위로 비교해 같습니다(`cat -A` 기준 줄 끝 포함). 줄인 경로 설명도 맞음(`--name-only`의 첫 줄은 `models/demos/vggt_omega/tt/kernels/eltwise_sfpu.cpp`). 작업 트리의 고친 추적 파일은 `port/LOG.md`, `port/results/PUB-2.md` 둘입니다(`git status --porcelain`). 7절 (b)(412~415줄 부근)의 네 파일과 줄 수(80, 68, 43, 832; 1023줄 추가)는 `git show --stat 5c2bbcf`와 같습니다.
3. 3.1절(179줄 부근): 드라이버 `5c2bbcf`의 412~438줄을 열어 대조했습니다. 427~438줄은 읽기, `accuracy`, `ctx.write()`, `ttnn.exp`와 그 읽기, 해제 셋이고, 415~424줄은 다음 반복의 `host_data`, `upload`(`from_torch`), `allocate`, `exp_program`, 해시입니다. 문서의 목록은 `spikeg_g1.log` 36~47줄의 호출 순서와 맞고, 1 → 2의 원인을 단정하지 않으며 64 → 704 사이의 3 → 3도 맞습니다(`spikeg_g1.json`의 `cache_entries_before` 2, 3).
4. 3.3절(281~288줄): 인용 줄을 모두 열었습니다. `generic_op_program_factory.hpp` 17줄(`create_descriptor`), `.cpp` 12~36줄, 어댑터 336~337(`DescriptorMeshWorkloadAdapter`), 382~383(주석), 644(`apply_descriptor`), 652(WorkloadDescriptor), 668(`has_override_runtime_arguments`), 695(`} else {`), 727~728(조건), 749(`} else {`)~753(`apply_descriptor_runtime_args`), 793(`ProgramSpecMeshWorkloadFactoryAdapter`), 928·964(`apply_descriptor`), 960(`CustomProgramSpecMeshWorkloadFactoryAdapter`), `program_descriptors.cpp` 184~204(코어별 185~192, 공통 193~204)가 모두 서술과 맞습니다. A차에 쓴 내용과 같고(generic op은 `emplace_runtime_args`도 `get_dynamic_runtime_args`도 `override_runtime_arguments`도 없고 `program_factory_t`가 `GenericMeshDescriptorFactory` 하나라 `else`로 감), 이번에 `generic_op_device_operation.hpp` 28줄로 단일 팩토리임도 확인했습니다. 단서 셋(개념 정의 미독, 컴파일 조건·설치본·헤더 변형, `resolve_bindings`가 빈 `rt_args`를 내는지는 주석에 기댐)은 공정합니다. 단서 셋 모두 A차의 "확인하지 못한 것"과 같거나 더 구체적입니다.
5. 해시 필드(280줄 부근): 소스 순서(`kernel_source` … `common_runtime_args.size()`, `hash_named_args_schema(kernel.blaze_named_args)`, `runtime_args.size()`, `config.index()`, `config`)와 같습니다. 266줄 부근의 `num_program_cache_entries` 문단: 드라이버 358·368줄이 맞고, 세 근거(1 → 1, 해시 동일, 0.1077/0.1142 대 3.9431 ms)와 B의 서술(드라이버 471~477줄: `substep("B")`, `allocate OB`, `exp_program(xt1, ob)`, `timed_generic`)이 맞습니다.
6. 2.1절 66줄 부근: "nanobind의 기본값은 3.2.1절"로 고쳐졌고 3.2.1절이 있습니다. 3.2절 214줄과 4절 353·359줄: "다시 컴파일됨은 직접 기록 없음, 514.1974 ms와 13/22는 추론"으로 JSON·로그와 맞습니다.
7. 상태 블록(3~7줄): A차 결과(막힘 0, 고칠 것 4, 참고 6, 약 300개, 불일치 0)와 반영 범위(고칠 것 1~4, 참고 5~7)가 사실입니다. 5절(368, 378~381줄), 6절의 리셋 줄(`보드 리셋은 ... 근거는 3.0.1절`), 8절의 시각(처음 22:04, 수정 뒤 22:14; 파일 수정 시각 22:14:22)이 맞습니다.

### 바뀌지 않았음의 확인

- 숫자: 새 문서 전체에서 숫자 토큰 166개를 다시 대조해 미일치 22개는 모두 설명됩니다(반올림해서 적은 값 16, 예측 범위 값 4, 해시 앞자리 2). G1·G2·G3 표 9줄은 각 줄의 값이 모두 한 줄에서 맞고, G4 소단계 28개 값(재생 시간, 비트 비교, 정확도, 주소)도 맞습니다. 불일치 0.
- 못 한 것: A차 판과의 줄 단위 diff는 못 했습니다. 따라서 숫자 밖의 서술(2.2·2.3절의 원 테스트 대조, 3.2.1절의 소스 인용, 3.4절의 트레이스 대응 줄 번호 등)이 A차 이후 안 바뀌었다는 것은 직접 대조하지 않았습니다. 3.2.1절·3.4절은 이번에 열어 보지 않았습니다.

### 번호 붙은 발견

- 막힘, 고칠 것: 없음.
- (참고) 3.0.1절의 `board_run.sh` "380~388줄"은 `STOP:` 알림이 388줄, `if` 블록이 386줄 시작이라 "386~388줄"이 정확합니다.
- (참고) 3.0.1절 `BOARD.lock` 줄의 "22:11 종료 코드 1"은 지금 재현되는 상태(22:15, 종료 코드 1)와 같으나 22:11의 실행 자체는 확인할 수 없습니다.
- (참고) 3.1절 179줄 부근: 64 → 704 사이에 같은 종류의 일(`from_torch`, `allocate`, 해시)이 항목을 만들지 않았으므로 1 → 2의 원인은 비교로는 `ttnn.exp`(1 타일) 쪽이 유력하지만, 문서가 "판정할 수 없다"고 쓴 것은 안전한 쪽이고 틀리지 않습니다. 고칠 필요 없음.

### 대기 문구 교체

- 7줄 끝의 두 문장과 381줄의 두 문장("이 수정분은 검증 B차에서 확인할 예정입니다. B차의 기록이 없으면 이 수정분은 다시 검증되지 않은 것입니다.")을 아래 문장으로 바꿀 것:

  > 이 수정분은 검증 B차(`port/results/SPIKE-G_verify.md`의 `## B차: A차 뒤의 수정분`)에서 확인했습니다. 결과는 막힘 0, 고칠 것 0, 참고 3이고, B차가 본 판은 423줄입니다. B차는 이 문장 하나만 바꾼 것을 뺀 나머지 내용을 확인했고, A차 판과의 줄 단위 비교는 하지 못했습니다.

### 공개 위생

- 아래 최종 보고에 두 파일의 `redact_paths.py --check` 출력을 적습니다.
