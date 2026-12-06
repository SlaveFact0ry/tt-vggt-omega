# P-0 검증 (커밋 `7bedda8`, 보드를 열지 않은 준비 단계)

작성 2026-12-06 18시대(`date`: 시작 18:19:43, 마지막 확인 18:32대 KST). 검증자는 이 코드를 쓰지 않았고, 이 파일 하나 말고는 프로젝트를 고치지 않았습니다. 장치, `tt-smi`, `run_stage1.sh`는 쓰지 않았고 `harness.py`는 실행하지 않았습니다(아래 5절 끝의 실수 한 건 참조). RTX 3090은 골든 재도출에만 썼습니다. 문서에서 인용한 파일:줄은 현재 파일 기준입니다. 재측정하지 않고 읽어서 낸 판단에는 '추론'이라고 적었습니다.

## 1. 검증 범위와 방법

| 한 일 | 명령 / 방법 | 시각·시간 |
| --- | --- | --- |
| 테스트 독립 재실행 | `source ~/tt-vggt/env.sh; PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider models/tests/test_omega_host.py models/tests/test_omega_graph_dryrun.py` | 18:19:49~18:20:42, `83 passed in 51.98s` (벽시계 53.2 s) |
| 체크포인트 없이 | `OMEGA_CKPT=/nonexistent` 로 `test_omega_host.py` | `3 passed, 34 skipped in 0.97s` |
| 변이 검사 재실행 | `TMPDIR=<scratch> PYTHONDONTWRITEBYTECODE=1 python models/tests/run_mutations.py` | 18:21:03~18:23:10 (2분 7초), rc=0 |
| 그래프 대 골든 수치 실행(검증자가 새로 씀) | 아래 2.1절. 스크래치 `numfake.py`, `run_graph.py` | 한 번에 13~25 s |
| 골든 PCC 재계산 | `metrics.pcc`/`pcc64`로 16개 파일 쌍 | |
| 3090 재도출 | `.venv-gpu/bin/python`, `synthetic/S2/fp32.pt["images"]`, fp32(TF32 끔), `inference_mode` | |
| 읽기 | `ttnn_vggt_omega.py` 전체 핵심부, `omega_tables.py`, `omega_host.py`, `omega_mirror.py`, 테스트 2개, `run_mutations.py`, `run_stage1.sh`, `harness.py`, upstream `aggregator.py`, `heads/dense_head.py`, `heads/camera_head.py`, `layers/attention.py` | |

스크래치(`/tmp/claude-1000/s/883963389314/scratchpad/verify/`): `numfake.py`(정확한 fp32 수치 가짜 ttnn), `run_graph.py`, `*.out`, `P-0_mutations.orig.json`.

변이 검사는 트래킹되는 `port/results/P-0_mutations.json`을 덮어씁니다. 실행 뒤 `git status --porcelain`에 ` M port/results/P-0_mutations.json`이 떴고(내용은 시각만 다름), 검증 시작 때 따 둔 사본(`git hash-object` 일치 확인)으로 복원했습니다. 지금 `git status --porcelain`은 `?? probe/`, `?? vggt-omega/`뿐이고 `git diff --stat`은 비어 있습니다.

## 2. 결과 요약

- 막힘: 0건. 틀린 결과나 위험한 보드 동작으로 이어지는 결함을 찾지 못했습니다.
- 고칠 것: 1건(F-1, 그래프가 미러와 같다는 것을 지키는 테스트가 저장소에 없음).
- 참고: 12건.
- 재실행으로 확인된 것: 테스트 83개 통과, 변이 5/5 검출(대조 통과, 오류 0), 골든 PCC 32개 값 전부 `targets.json`과 일치, 3090 fp32 재도출 4개 출력 비트 동일, 지연시간 16개 값 일치.
- LOG.md의 숫자와 진술: 약 35개를 대조해 33개 일치, 틀린 곳 2개(둘 다 사소, 9절), 근거 부족·과한 표현 3개.
- 확인하지 못한 것은 맨 끝 목록에 있습니다. 가장 큰 것은 실제 ttnn op 의미(패딩, bf16, HiFi2)와 보드 동작입니다.

## 3. 항목 1: 그래프 대 미러 충실도 (가장 큰 위험)

### 3.0 결론

읽어서 나란히 비교한 모든 쌍이 같은 식입니다(3.2절 표). 더 강한 근거로, 저장소 테스트와 무관하게 **디바이스 그래프 클래스 자체를 수치로 실행**했습니다(2.1절). 결과는 골든과 fp32 반올림 수준(상대 1e-6~1e-4)으로 일치합니다. 따라서 "미러와 그래프의 식이 다르다"는 종류의 조용한 오류는 지금 코드에서 찾지 못했습니다. 그러나 이 보증은 저장소의 테스트가 아니라 내가 만든 스크래치 스크립트에서 나온 것입니다(F-1).

### 3.1 2.1 수치 실행: 그래프 전체를 정확한 fp32 가짜 ttnn에서 돌림 (검증자 작성)

- `numfake.py`: logical shape만 다루는 약 150줄의 가짜 ttnn. `layer_norm`, `linear`, `matmul`(배치 불일치는 assert), `softmax`, `nlp_create_qkv_heads`, `rotary_embedding`(`x*cos + rotate_half(x)*sin`, 타일 커널 `rotary_embedding.cpp:128-135`의 "절반에 -1" 규약과 같게), `nlp_concat_heads`, `gelu`(정확한 erf; 고정된 tt-metal에서 `fast_and_approximate_mode` 기본값이 false임을 `unary_nanobind.cpp:373`으로 확인), `conv2d`, `conv_transpose2d`, `slice`, `concat`, `reshape` 등.
- `run_graph.py`: `TtVggtOmega` 서브클래스(가중치를 bf16으로 반올림하지 않게 `_bf16`/`_f32`/`_host_conv_*`만 덮어씀)를 `parts` 전체로 만들고, `host_embed` → `_backbone` → `_assemble`(자리 구현) → `_aggregator` → `_camera_tokens` → `_camera_head` → `_dense_heads` → `_finish`를 `_graph`와 같은 순서로 부릅니다. 비교 기준은 `golden/<kind>/S<n>/fp32.pt`.
- 결과(전부 `max|d|/max|ref|`, pcc64는 소수 10자리까지 1.0000000000 또는 0.9999999993 이상):

| 경우 | host_embed | backbone_out_norm | assembled | cache 04 / 11 / 17 / 23 | pose_enc | depth | depth_conf | cam_reg_tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| special_first, 합성 S=2 | 3.2e-6 | 7.0e-7 | 4.3e-6 | 4.2e-7 / 1.4e-6 / 1.5e-5 / 5.4e-6 | 2.8e-6 | 3.5e-6 | 8.1e-7 | 1.8e-6 |
| patch_first, 합성 S=2 | 3.2e-6 | 6.3e-7 | 3.9e-6 | 4.7e-7 / 1.5e-6 / 1.3e-5 / 4.8e-6 | 2.7e-6 | 3.4e-6 | 7.1e-7 | 1.9e-6 |
| special_first, 실제 S=4 | | 5.3e-6 | 2.8e-5 | 2.6e-6 / 6.3e-6 / 1.2e-4 / 2.8e-5 | 5.7e-7 | 4.0e-5 | 1.7e-5 | 1.9e-6 |
| patch_first, 합성 S=1 | | 4.9e-7 | 2.7e-6 | 4.2e-7 / 6.3e-7 / 9.1e-6 / 3.2e-6 | 5.2e-7 | 2.6e-6 | 5.1e-7 | 1.8e-6 |

  이 한 번의 실행으로 `_block`/`_attention`(백본·프레임·전역·카메라 trunk 모든 블록), RoPE 표 적용, 캐시 층 번호와 (프레임 ‖ 프레임 간) 연결 순서, 자리 구현의 조립과 레지스터 단계(두 토큰 순서), 카메라 헤드, 조밀 헤드 전체(프렐류드, 게더, 위치 임베드, resize, refinenet 순서, 보간 6표, `out_conv`, 융합 위치 임베드, 256→32 선형과 호스트 셔플)가 upstream의 fp32 결과와 일치함이 확인됩니다.
- 같은 스크립트에 `NF_BF16=1`(bf16 저장 반올림만 흉내, 커널 내부 정밀도·HiFi2·타일 패딩은 흉내 못 냄)을 켜면 합성 S=2, special_first에서 pcc64가 `pose_enc` 0.999994, `depth` 0.999924, `depth_conf` 0.999471, `camera_and_register_tokens` 0.999990, cache 17이 0.99940으로 필수선 0.99에 여유가 있습니다. **추론**: 기기 PCC의 예고가 아니라 "식 오류가 아니라 반올림만 남는다"는 점검입니다.
- 한계: 가짜 ttnn은 내가 안 op 의미로 구현했습니다. 실제 op가 다르게 동작하는 곳(타일 패딩의 0 채움, `rotary_embedding`의 패딩된 출력, conv의 샤딩, `reshape`가 뷰인지 복사인지)은 여기서 보이지 않습니다.

### 3.2 나란히 읽은 결과 (같은 식 / 차이)

| 비교 쌍 | 판정 | 근거 |
| --- | --- | --- |
| `_block`/`_attention` 대 `mirror.block_forward`와 upstream `SelfAttention.compute_attention`/`SelfAttentionBlock.forward` | 같은 식 | LN eps는 `fold_block`이 `norm1/norm2.eps`에서 읽음(`omega_tables.py:338-342`); qkv bias는 `bias*bias_mask`(`:322-325`, upstream `attention.py:LinearKMaskedBias`와 일치); qk-norm은 q·k 모두 `qn_eps`(upstream 둘 다 1e-5, `fold_block`이 assert); RoPE는 `ttnn_vggt_omega.py:586-588` `cos, sin = rope`, 표는 `RopeTable(cos, sin)`을 이름으로 올림(`:409-412`); 스케일은 Dh=64이면 접고(`qn_g/qn_b` 또는 qkv Q 열), Dh=128 카메라 trunk는 `ttnn.multiply(scores, scale)`(`:605-607`); LayerScale은 proj/fc2 출력에 곱함(`:629,646`) 뒤 잔차 더하기; GELU는 정확한 erf(`ttnn.gelu` 기본값, `unary_nanobind.cpp:373`)이고 upstream `nn.GELU()`와 같음 |
| `_attention`, `_block`, `_softmax_rows`, `_linear`, `_conv`, `_ln32` 대 tt-vggt `@51e97e7` | AST 동일 | 내가 `ft.`→`tables.`만 바꿔 `ast.dump`로 비교: 24개 동일(클래스와 중첩 함수 포함), 24개 변경, 15개 신규. LOG의 "21개"와 세는 단위만 다름 |
| `_camera_tokens` + `_camera_head` 대 `mirror.camera_head`와 `camera_head.py:46-73` | 같은 식 | 토큰 LN → `(1, S*17, 2C)` → trunk 4블록 → 각 프레임 행 0(`CAMERA_INDEX_IN_SPECIAL`, 특수 블록 안 위치라 순서와 무관) → trunk LN → Linear/GELU/Linear → 호스트 `_apply_camera_activation`. 9→32 영 패딩 열은 `finish_pose`가 `[..., :9]`만 씀 |
| `_dense_prelude` 대 `mirror.dense_head`와 `dense_head.py:_forward_impl` | 같은 식 | LN은 689행 모두에 걸어도 행 독립이라 upstream(패치 행만)과 같음; 1×1 conv → 게더 `(1,672,689)@(1,689,oc)`(첫 피연산자 배치 1, 둘째 배치 1) → 위치 임베드 `(672, oc)`를 **4개 층 모두**, resize **앞**에 더함(upstream `:136-138`과 같은 순서); `dense_pos_embed_tokens`가 `(width=512, height=336)`로 만들고 테스트가 (W,H) 뒤바꿈이 다름을 확인 |
| `_dense_head` 대 `FeatureFusionBlock`/`scratch_forward` | 같은 식 | refinenet 순서 4→3→2→1; `resConfUnit1`은 3, 2, 1에만(`has_residual`), 4번은 `skips[4]=None`; 크기 `{4:(hw4,hw3), 3:(hw3,hw2), 2:(hw2,hw1), 1:(hw1,hw1)}`로 upstream `size=` 인자와 같고, refinenet1은 보간 없이 `out_conv`(`:933-939`); 보간은 `resConfUnit2` 뒤, `out_conv` 앞 |
| 보간 표 키와 가로→세로 순서 | 같은 식 | `("w", H, W, Wo)`(배치 = 입력 세로), `("h", H, Ho)`; `_upsample_exact`가 W 패스 → `(1, H, Wo*C)` 재배열 → H 패스 → `(1,1,Ho*Wo,C)`. `DPT_UPSAMPLES`의 세로·가로 쌍 6개(11→21, 21→42, 42→84 / 16→32, 32→64, 64→128)가 모두 들어감 |
| 보간의 hi/lo 분할 (`_interp_pass_exact`) 대 미러의 fp32 게더 | 식은 같고 정밀도만 다름 | 기기 쪽은 `hi=bf16(X)`, `lo=bf16(X-hi)`로 정확한 bf16 게더 두 번(2^-16). 미러는 정확한 fp32. 참고 항목 N-4 |
| `out_conv`, 융합 위치 임베드, 256→32 선형의 채널 배치 대 `omega_host.shuffle_host` | 같은 식 | 열 `[proj 0..15 \| proj_conf 0..15]`, 부분 화소 `(i, j)` = 열 `k*16 + i*4 + j`(`F.pixel_shuffle`과 같음; 테스트가 `torch.equal`로 확인) |
| `placeholder_stage1.register_stage` 대 `mirror.register_stage`와 upstream `_run_inter_frame_attention_block` | 같은 식 | 17행을 프레임별로 모아 `(1, S*17, C)` → 블록(RoPE 없음) → 되돌림, 패치 행 그대로. 순서만 `agg_special_rows/agg_patch_rows`로 정함 |
| `_aggregator`의 캐시 연결과 층 번호 대 upstream `aggregator.py:forward` | 같은 식 | `concat([f, g], dim=-1)` 곧 (프레임 블록 출력 ‖ 프레임 간 블록 출력), 층 `{4, 11, 17, 23}`, 레지스터 블록 `{2, 6, 9, 14, 20}`; 둘 다 `__init__`에서 모델 속성과 assert로 대조(`:196-203`) |
| `host_embed` 대 upstream 전처리 | 같은 식 | `(images - mean)/std` → `prepare_tokens_with_masks` → `to_port_order(., 5)`; 테스트가 `torch.equal`. 입력 검사는 (1,S,3,336,512)와 S∈1..4만 통과 |

차이로 적을 것은 없습니다. 아래는 식이 아니라 구조상의 관찰입니다.

## 4. 항목 2: 조용한 결함 다섯 개

- **결정 지점이 한 곳씩인지**: `grep`으로 확인했습니다. LayerScale 판정(`isinstance(blk.ls1, LayerScale)`)은 `omega_tables.py:329` `fold_block` 한 곳(디바이스 클래스의 `isinstance`는 resize 층 종류 판정 `ttnn_vggt_omega.py:461,464`와 출력 목록 처리뿐). RoPE 열 순열은 `fold_block`의 `perm = None` 한 줄(`omega_tables.py:319`, `rope_perm`은 다른 곳에서 호출되지 않음). qkv bias 마스크는 `fold_block`의 `b = bias * bias_mask...` 한 줄(`:325`). `(sin, cos)` 해석은 `rope_table_from_module`의 한 줄(`:189`)이 유일한 곳이고 디바이스는 `(cos, sin)`을 이름으로 올림. ReLU 잔차는 `_resconv`의 `res = x` 한 줄(`ttnn_vggt_omega.py:863`); 조밀 헤드의 나머지 코드는 이 함수를 부를 뿐 따로 정하지 않습니다.
- **변이 앵커가 디바이스 그래프가 부르는 코드인지**: 맞습니다. D1~D3은 `fold_block`(백본·프레임·전역·카메라 모든 블록의 단일 입구, `_block_params` → `_upload_fold`), D4는 `rope_table_from_module`(`backbone_rope`/`aggregator_rope` → `_build_*`), D5는 `TtVggtOmega._resconv`.
- **재실행**: 대조(18개) 통과 `18 passed in 15.25s`, 다섯 결함 모두 검출(`detected 5/5`), 러너 오류 0, `tree_unchanged: true`(러너 기준), 전후 `git status --porcelain` 동일(JSON 쓰기 제외, 위 1절). D1 `block delta mismatch: frame[0]` delta pcc64 0.118; D2 0.999967 (frame[0]), 0.9965 (frame[5]); D3 0.9969 / 0.9988; D4 `rope table mismatch (bb)` 최대 오차 8.9; D5 `resconv mismatch` 최대 오차 3.8~5.2. 보조 테스트도 LOG대로 실패.
- **"검출" 기준이 거짓 검출을 낼 수 있는가**: 판정은 `rc == 1`이고 pytest의 `E` 줄이나 `FAILED` 줄에 `AssertionError: <신호>`로 시작하는 메시지가 있을 때입니다(`run_mutations.py:148`). 역추적이 찍는 테스트 소스는 `E` 줄이 아니라서 제외됩니다. 거짓 검출은 앵커 치환이 의미와 무관하게 같은 단언 문구를 낳을 때만 가능한데, 변이는 한 줄 치환이고 대조 실행이 먼저 통과해야 하며 앵커가 정확히 한 번 나와야 해서 가능성이 낮습니다. 앵커 문자열이 바뀌면 오류로 처리되어 '통과'가 되지 않습니다. 반대 방향(놓침)의 약점: D3은 백본 블록에서는 보이지 않고(체크포인트의 유효 bias가 0) 프레임 블록과 `test_fold_qkv_bias_values`에서만 보입니다. LOG가 이미 적었습니다. 입력이 가우시안 무작위라 실제 활성값의 큰 값(캐시 최대 약 235)에서의 감도는 이 테스트로는 모릅니다(추론).

## 5. 항목 3: 테스트 강도

- **재실행**: 83개 통과, 51.98 s. 대조 LOG의 47.0 s와 차이는 환경 부하 수준. 호스트 증명 37개 중 실제 체크포인트를 쓰는 것이 34개(체크포인트가 없으면 34개 skip, 위 표).
- **실제 체크포인트**: `conftest.omega_model`이 `omega_host.load_model`(strict 로드, CPU fp32, eval)을 세션 고정물로 씁니다. 스킵은 파일이 없을 때뿐입니다.
- **upstream 코드와 비교하는가**: 블록, RoPE, 조밀 헤드, 카메라 헤드, host_embed, 위치 임베드, 보간 표는 모두 upstream 모듈/함수(`blk(x, sincos)`, `attn.apply_rope`, `DenseHead.forward`, `DenseHead._apply_pos_embed`, `custom_interpolate`, `CameraHead.forward`, `prepare_tokens_with_masks`)를 기준으로 삼습니다. 포트 자신의 표끼리의 비교는 `test_constants_consistency`(합성 항등)뿐이고, 같은 값을 `test_constants_match_model`이 모델 속성으로 다시 대조합니다.
- **허용치**: 블록은 `pcc64 ≥ 0.999999`와 `max|d| ≤ 1e-4·max|Δref|`입니다. 실측은 `1-pcc64`가 1e-13 이하, 비율 1e-7 안팎(`-s`로 직접 출력 확인)이라 허용치는 실측보다 300배(비율) 헐겁지만 변이들(비율 2.7e-2 이상)보다는 훨씬 촘촘합니다. RoPE 표는 `torch.equal`(비트 동일), 호스트 셔플과 위치 임베드·보간 표 점검도 비트 또는 1e-7 수준. 조밀 헤드와 카메라 헤드 체인은 `pcc64 ≥ 0.99999`, 최대 오차 `≤ 1e-3`(상대)으로 비교적 헐겁지만 실측은 1.4e-5와 3e-7입니다. LOG는 허용치를 "촘촘하다"고 주장하지 않고 예측치(0.999999, 1e-3 미만)만 적었으므로 과장은 없습니다.
- **통과하면서 포트가 틀릴 수 있는 테스트/구멍**:
  1. `TtVggtOmega`의 `_block`, `_attention`, `_camera_head`, `_dense_prelude`, `_dense_head`, `_aggregator`는 이 저장소 어떤 테스트에서도 수치로 실행되지 않습니다(`_resconv`만 `torch_ttnn`으로 실행). 호스트 증명은 미러가 upstream과 같다는 것이고, 미러가 그래프와 같다는 것은 읽기로만 보증됩니다. 지금은 내 수치 실행이 그 틈을 메웠습니다(F-1).
  2. 블록 테스트가 고른 블록은 백본 {0,12,23}, 프레임 {0,5,23}, 전역 {0,23}, 카메라 4개뿐이고, 나머지 층은 `fold_block` 구조 테스트(모든 블록)에 의존합니다. 내 전체 실행이 24층 모두를 덮었습니다.
  3. 입력이 `randn`/`rand`이라 실제 활성값의 큰 동적 범위는 쓰지 않습니다(추론: 식 오류의 검출에는 문제 없음).
  4. 드라이런은 무작위 초기화 모델과 shape 가짜라 수치를 안 봅니다(문서에 그렇게 적혀 있음).
  5. `test_resconv_graph_code_matches_upstream`는 `resConfUnit2`만 부릅니다. `resConfUnit1` 경로는 같은 `_resconv`를 쓰므로 영향 없음.
- **드라이런 수치**: `-s`로 출력을 읽어 LOG와 대조: eager 한 번의 발행 수 1924/2208/2386/2564, softmax 76, 우회 경로(special_first 6/6, patch_first 0/6)가 일치. 발행 수는 단언이 아니라 출력입니다(softmax 76과 우회 횟수만 단언).

## 6. 항목 4: 골든

- `pcc(shipped, fp32)` 4개 출력 × 8경우(32개)를 `golden/*/S*/{fp32,shipped}.pt`에서 `metrics.pcc`로 다시 계산해 `targets.json`과 비교: 32개 모두 `abs(diff) < 1e-12`로 일치. LOG의 표(최솟값 `pose_enc` 0.99999606, `depth` 0.99888257, `depth_conf` 0.99970503, `camera_and_register_tokens` 0.99999783)도 일치. `max_abs`도 일치.
- **정의**: `metrics.py:20-28`의 `pcc`는 `test_vggt.py:46-53`(고정 사본)과 줄 단위로 같습니다(float32, 평균 제거, 분모 0이면 0.0).
- **1 초과 재현**: float32 `pcc`가 `camera_and_register_tokens`에서 8경우 중 5경우에 1을 넘습니다: 합성 S3 1.0000033, S4 1.0000041, 실제 S2 1.0000011, S3 1.0000047, S4 1.0000052. float64 값은 같은 5경우에서 0.9999975, 0.9999978, 0.9999980, 0.9999985, 0.9999987입니다. 8경우 전체의 float64 범위는 0.9999952(합성 S2)~0.9999987입니다.
- **GPU 재도출**: `.venv-gpu`(torch 2.14, RTX 3090)에서 upstream `VGGTOmega`를 체크포인트로 로드, `autocast=False`, TF32 끔, `inference_mode`, 입력 `golden/synthetic/S2/fp32.pt["images"]`. `torch.manual_seed(0); torch.rand(1,2,3,336,512)`가 저장된 이미지와 `torch.equal`. `pose_enc`, `depth`, `depth_conf`, `camera_and_register_tokens` 모두 저장 파일과 **비트 동일**(max|Δ| 0.0). `cache_23`도 max|Δ| 0.0이지만 `torch.equal`은 False로 나왔는데, `agg[23]`의 모양이 `(1,2,689,2048)`이고 저장본이 `(2,689,2048)`이라 브로드캐스트된 것이 원인(추론; 값 차이는 0). `camera_and_register_tokens`가 `cache_23[:, :, :17]`이라 간접적으로도 비트 동일. 출하 그대로(`autocast=True`, cudnn TF32 켬)의 `pose_enc`, `depth`, `depth_conf`도 저장본과 max|Δ| 0.0.
- **실제 입력 서술 대 `MANIFEST.json`**: 영상 `desert_road.mp4`(1280×720, 23.976 fps), 프레임 120/138/156/174(간격 0.7507 s), 자름 상자 `[100, 0, 1180, 720]`(1080×720), `mode="balanced"`와 모드 생략 모두 `(4,3,336,512)`, 이웃 프레임 평균 절대 차이 0.0204/0.0243/0.0217. LOG와 일치. 자체 검사 115개 모두 통과, fp32 재실행 최대 차이 0.
- **지연시간**: LOG의 16개 값(출하 그대로 합성 63.31/111.06/142.81/188.22, 실제 63.66/110.83/142.28/188.26, fp32 합성 117.86/233.27/344.40/479.42, 실제 118.16/233.85/344.14/480.14)이 `golden/bench/latency_3090.json`의 `*_min_ms`와 일치. 예측 대비 차이 최대 +1.0%(출하 그대로 63→63.66), +1.7%(fp32 230→233.85)도 맞음. 측정 조건(GPU 유휴 38 MiB, 1분 부하 0.21~0.51, 3회 중 최솟값)은 파일에 있고, 재벤치는 안 했습니다.
- 비교 가능성 주의: 이 3090 값은 포트의 목표가 아니라 참고 기준입니다. 합성 입력과 실제 입력의 시간 차이는 1% 안이라 문제 없습니다.

## 7. 항목 5: `TOKEN_ORDER` 단일 정의

- `grep -nE "TOKEN_ORDER\s*="`: `omega_constants.py:44` 한 곳. 테스트(`test_constants_consistency`)가 `^TOKEN_ORDER\s*=`이 정확히 한 번 나옴을 단언합니다.
- 숫자 5, 17, 672, 677, 689가 행 인덱스로 쓰인 곳을 `ttnn_vggt_omega.py`, `omega_tables.py`, `omega_host.py`, `placeholder_stage1.py`, `harness.py`, 테스트에서 찾았으나 없고(주석과 독스트링뿐), 모두 `omega_constants`의 `special_rows/patch_rows/agg_*_rows/bb_*_rows/camera_row/token_perm`을 거칩니다. RoPE 항등 행(`rope_table_from_module`의 `patch_rows`), 특수 토큰 표(`special_token_table`는 순서와 무관하고 `assemble`이 `parts`로 배치), 패치 행 게더(`patch_gather_matrix`), 카메라 slice(`CAMERA_INDEX_IN_SPECIAL`, 특수 블록 안), 자리 구현이 모두 한 정의에서 파생됩니다.
- 두 순서를 모두 도는 테스트: 호스트 증명 `@ORDERS`(블록, 토큰 순서 동치, 조밀·카메라 체인, host_embed, RoPE), 드라이런의 `order` 매개변수, 그리고 내 수치 실행(patch_first S=1, S=2).
- 예외(참고 N-9): `models/demos/vggt_omega/reference/extract_golden.py:48`이 `BB_N_SPECIAL, AGG_N_SPECIAL = 5, 17`을 따로 정의하고, `golden_io.py`와 `extract_golden.py` 곳곳에 `(S, 677, 1024)` 모양 리터럴이 있습니다. 골든은 upstream 순서(토큰 순서와 무관)이고 모양 점검용이라 포트 순서에는 영향이 없지만 `omega_constants.py` 머리의 "다른 파일은 어떤 행 인덱스에도 리터럴을 쓰지 않는다"는 문장과는 글자 그대로 맞지 않습니다.

## 8. 항목 6: (H, W) 완결성

- `ttnn_vggt_omega.py`에서 518, 37, 1374(주석에만), 416(주석 "518^2"에만), 26, 676, 693, 681 사용 없음. `layer["hw"]`는 `(h, w)` 튜플(`:458-460`, `consts.RESIZE_HW`와 assert), `_dense_prelude`는 `gh, gw` 두 값, `_conv`는 H, W를 따로 받고, 보간 표 키에 세로 크기가 들어가며(`("w", H, W, Wo)`), `dense_pos_embed_*`가 `(img_w, img_h)`를 따로 받고, `host_embed`의 크기 검사와 `_finish`의 reshape(`IMG_H, IMG_W`)가 모두 쌍입니다. 정사각 가정이 남은 곳을 찾지 못했습니다.
- `_upsample_exact`의 `assert S == 1`은 프레임 하나씩 처리하는 설계(CONTEX §8 P-3)에 맞는 의도된 제약입니다.
- 수치로도 확인: 내 전체 실행이 21×32 격자와 84×128 융합 결과, 11→21 비정수 배 보간을 통과했습니다.

## 9. 항목 7: 보드 안전과 역할 규칙

`run_stage1.sh`를 줄 단위로 읽었습니다(`bash -n` 통과, `tt-smi -s` JSON 검사용 파이썬 조각을 따로 뽑아 4가지 JSON(정상/빈 목록/키 없음/JSON 아님)으로 실행해 종료 코드 0/1/1/1 확인).

- 규칙 대조: `kill -9`, `SIGKILL`, `tt-smi -r`은 실행 줄에 없음(주석과 메시지에만). 잠금은 `port/BOARD.lock`을 `noclobber`로 원자적으로 만들고 `owner/pid/start/cmd`를 적음. 잠금이 있으면 내용을 보이고 75로 종료(`--wait`이면 30초마다 확인). `tt-smi -s`는 `timeout 60`으로 돌려 JSON과 `device_info` 목록을 검사하고, 어긋나면 `board anomaly`, 종료 2, 장치를 열지 않음(fail-closed). 하네스는 `setsid`로 새 세션에서 돌고 SIGINT → 60 s → SIGTERM → 60 s, 그래도 살아 있으면 잠금에 `STALLED`를 덧붙이고 잠금을 남긴 채 124. 하네스 쪽도 `STAGE1_LOCK_PID`와 잠금의 `pid=`가 일치하고 `STALLED`가 없을 때만 장치를 엽니다(`check_guarded`). `VGGT_FUSED_*` 환경 변수가 있으면 거부.
- 논리 점검: 잠금 제거는 `pid=$$ `가 잠금에 있고 `STALLED`가 없을 때만(`:cleanup`). 이상 종료 2에서도 같은 조건으로 잠금이 지워지는 것은 장치를 안 열었으므로 맞음. `setsid ... &`는 비대화형 스크립트에서 프로세스 그룹 지도자가 아니라 fork 없이 exec되어 `$!`가 파이썬 pid가 되고, 스크립트가 pgid와 어긋나면 경고를 냅니다(`run_stage1.sh:126`). `pgrep -s "$pgid"`는 세션 기준이라 맞음. 비대화형 bash가 종료된 자식을 즉시 수거하므로 `kill -0` 기반 `alive`가 좀비 때문에 틀리지 않음(추론). `set -u` 아래서 `source ~/tt-vggt/env.sh`가 오류 없이 끝남을 `bash -c 'set -u; source ...'`로 확인(rc=0).
- `tt-smi`의 JSON 최상위 키: P-0에서 못 확인했다고 LOG가 적었지만, 설치된 `tt_smi/tests/test_snapshot.py:30,46`이 `snapshot["device_info"]`와 `time`, `host_info`, `host_sw_vers`를 단언하므로 이 가정은 소스로 뒷받침됩니다. `-s`가 파일이 아니라 STDOUT에 JSON을 쓴다는 것도 `tt_smi.py:53-56,186`의 도움말과 처리에 맞습니다. 다만 출력에 JSON 이외의 글이 섞이는지는 모릅니다(실제로 돌리지 않음).
- 다른 규칙: 트레이스가 살아 있는 동안 eager 금지는 `run_stage`(`ttnn_vggt_omega.py:1194`의 `if self._traces: raise`), `__call__`의 미예열 경로(트레이스 해제 후 예열), `_capture`의 "웜 런은 라이브 트레이스가 없을 때만"으로 지켜집니다. 단 `warm()`을 라이브 트레이스가 있는 상태에서 다시 부르면 `_eager_warm`이 eager로 돕니다(tt-vggt와 AST 동일한 코드, 참고 N-6). 첫 피연산자 배치 1·둘째 배치 N인 matmul: 그래프의 모든 `matmul`/`linear`를 훑었고(게더 `(1,672,689)@(1,689,oc)`, 보간 W 패스 `(H,Wo,Wi)@(H,Wi,C)`, H 패스 `(1,Ho,Hi)@(1,Hi,Wo*C)`, 어텐션 `q@k^T`, `probs@v`, 선형은 가중치가 둘째 피연산자) 해당 없음. 내 수치 가짜가 배치 불일치를 assert하는 채로 통과했습니다. `large_softmax_n` 4000 유지(`FusedConfig` 기본값과 `MAX_GLOBAL_TOKENS` 2756 < 4000, 드라이런에서 분해 softmax 0번).
- 자리 구현: 파일 첫 줄에 "자리 구현 기준", `_guard_placeholder`가 실제 ttnn(`IS_FAKE` 없음)에서 `_capturing`이면 `RuntimeError`, `_capture`는 `begin_trace_capture` 전에 한 번 더 검사, 하네스는 `--impl placeholder --trace`이면 캡처를 건너뜀. 테스트가 `IS_FAKE`를 False로 바꿔 `_capture(1)`과 두 입구 모두 거부됨을 확인.
- 실수 한 건: 5절을 읽는 도중 `harness.py`를 `--help` 없이 실행하려 한 명령이 있었고 자동 분류기가 막아 실행되지 않았습니다. 장치와 무관하고 아무 파일도 안 바뀌었습니다. 이후 하네스는 실행하지 않았습니다.

## 10. 항목 8: 저장소와 라이선스

- `git ls-files` 32개 중 `.pt/.pth/.safetensors/.npy/.bin/.png/.jpg/.mp4`와 `weights/`, `golden/`, `probe/`, `vggt-omega/` 아래 파일 없음. 원격 0개(`git remote -v` 빈 출력). 커밋 두 개 모두 메시지에 AI 표시와 `Co-Authored-By` 없음(`git log --format=%B`).
- 출처 머리글과 `NOTICE`: 머리글이 있는 파일 7개(`ttnn_vggt_omega.py`, `omega_tables.py`, `metrics.py`, `fake_ttnn.py`, `omega_mirror.py`, `test_omega_graph_dryrun.py`, `test_omega_host.py`)가 `NOTICE`의 7줄과 일치. 머리글이 없는 파일은 tt-vggt `@51e97e7` 사본과 비교해(30자 이상 코드 줄의 공유 수) 파생 증거가 없었습니다(예: `omega_host.py`, `placeholder_stage1.py`, `run_mutations.py`, `torch_ttnn.py`, `harness.py`, `conftest.py`는 공유 줄 0). 과소 기재는 없고, `test_omega_host.py`와 `omega_mirror.py`는 공유 줄이 3% 미만인데도 파생으로 적혀 있어 과다 기재 쪽입니다(해 없음).
- `LICENSE`는 `vggt-omega/LICENSE`와 `cmp` 동일. README가 인용한 조항 1.b.i~iv는 `LICENSE` 30~36줄과 일치. `NOTICE`와 머리글은 출처를 `changh95/tt-vggt`로 적고 `~/tt-vggt`의 origin은 `SlaveFact0ry/tt-vggt`입니다(LOG가 이미 지적). tt-vggt에는 `LICENSE` 파일이 없고 README 442~444줄의 "Apache 2.0" 한 줄이 근거입니다.
- `.gitignore`에 `probe/`와 `vggt-omega/`가 없어 `git add -A`나 `git add .`를 하면 두 폴더 전체가 올라갑니다(`git status`가 `??`로 보임). `probe/device/ttv51/`에 출처 표시 없는 tt-vggt 사본이 있다고 LOG가 적었습니다. LOG는 "게이트에서 사용자 확인"이라고만 적었습니다(참고 N-8).

## 11. 항목 9: LOG.md의 진술

일치(확인됨): 사전 점검 값(sha256 `e900833330eb…`, 커밋 두 개), 17:25 예측이 커밋 `41ad3e4`(17:31:10)에 들어 있고 골든 측정(17:55~17:59)과 코드(18:17 커밋)보다 앞섬, 골든 측정치와 비교표 전체(PCC 32개, 지연 16개), 자체 검사 115개와 1.2 GB(`du`), 호스트 증명 37개 중 체크포인트 없이 3개 통과·34개 스킵, 83개 통과, 변이 2분 2초와 결함별 수치(D2 0.999967, D3 0.9969~0.9988, D5 3.8~5.6), `ttnn_vggt_omega.py` 1,265줄, 발행 수와 softmax 76, 우회 경로 수, `placeholder`의 캡처 거부 테스트, 문서 불일치 7건 중 내가 소스와 대조한 것(`_upsample_exact`의 뷰 문제 서술은 `reshape.cpp`를 읽지 않아 확인 못 함).

| LOG의 서술 | 판정 | 증거 |
| --- | --- | --- |
| "실제 입력이 0.99989 이상"(`depth_conf` 설명, 18:01 표) | 틀림(사소) | 실제 입력 `depth_conf` float32 최솟값은 실제 S=2의 0.99988925(float64 0.99990872). 정확한 말: "실제 입력은 0.99988 이상" |
| "같은 텐서의 float64 값은 0.9999952~0.9999987" | 부정확 | 1을 넘은 5경우의 float64 범위는 0.9999975~0.9999987. 0.9999952는 1을 넘지 않은 합성 S2의 값. 8경우 전체 범위로는 맞음 |
| "47.0초" (최종 트리 재실행) | 근거 있음 | 내 재실행은 51.98 s(조건 차이) |
| "하네스 … 오류가 나면 장치를 다시 쓰지 않는다"(`harness.py` 머리말과 LOG 18:17) | 과한 표현 | 오류 뒤에도 `finally`에서 `port._free(...)`, `port.release()`(장치 텐서 해제), `close_device`를 부릅니다(`harness.py:323-327`). 멈춘 장치라면 이 호출도 멈출 수 있습니다. "새 실험은 하지 않는다"가 정확함 |
| "8경우의 float32 `pcc` … 이 지표의 분해능이 약 1e-5" | 추론으로 표시할 것 | 근거는 1 초과 크기(최대 5.2e-6)뿐이고 원인(누적 정밀도)은 재지 않음. LOG는 "분해능"이라 단정 |
| "신호가 가장 약한 것은 … 틀림" 예측 비교 | 맞음 | 위 변이 수치로 확인 |

## 12. 발견 사항

### 고칠 것

**F-1. 그래프(디바이스 클래스)와 미러가 같다는 것을 지키는 테스트가 없음.** `models/tests/`에서 수치로 실행되는 디바이스 메서드는 `_resconv`뿐입니다(`test_omega_host.py:435`). 호스트 증명은 미러가 upstream과 같음만 보이고, 미러와 `_block`/`_attention`/`_camera_head`/`_dense_head`가 같다는 보증은 읽기뿐이었습니다. 이번 검증에서 3.1절 방식(약 150줄 가짜 + 60줄 드라이버, 한 번 13~25 s)으로 전체 그래프를 수치로 돌려 같음을 확인했으므로 **지금은** 결함이 없지만, 코드가 바뀌면 이 보증은 사라집니다. 권고: `numfake.py`와 `run_graph.py`를 `models/tests/`로 옮겨 S=1, 2의 두 토큰 순서에서 골든 또는 upstream과 비교하는 테스트로 두고(체크포인트가 없으면 skip), 사용자 구현이 들어온 뒤(P-1 이후)에도 같은 테스트로 `_assemble`/`_register_stage` 교체를 점검하게 하면 좋습니다. 막힘이 아닌 이유: 현재 코드는 맞고, 이 단계의 게이트 문구("테스트 전부 통과, 변이 5개 검출")는 충족됩니다.

### 참고

- **N-1. 변이 러너가 트래킹되는 `port/results/P-0_mutations.json`을 덮어쓰고, `tree_unchanged` 점검이 그 쓰기 앞에서 끝남.** 실행 뒤 `git status`에 ` M`이 뜹니다(`run_mutations.py:228,241`). "실행 전후 `git status`가 같다"는 LOG 문구는 소스 트리에 대해서는 맞고 이 파일에 대해서는 틀립니다. 출력 위치를 트래킹 밖으로 두거나 점검을 쓰기 뒤로 옮기면 됩니다.
- **N-2. `tt-smi -s` 사전 점검은 장치가 나열되는지만 봅니다.** 나열되지만 멈춘 보드(텔레메트리 이상, 사용자 실험이 남긴 상태)는 통과합니다. CONTEX §10의 "이상이 있으면 열지 말고 보고"를 더 강하게 지키려면 `smbus_telem`이나 보드 상태 필드를 검사하면 되는데, 필드 의미를 몰라 제안만 합니다(추론).
- **N-3. 사용자 중단 요청이 gdb 때문에 늦어질 수 있음.** 한도 도달이나 SIGINT/SIGTERM 수신 뒤 SIGINT를 보내기 전에 세션의 프로세스마다 `timeout 180 gdb -p ...`를 돕니다(`run_stage1.sh:151`). 프로세스가 여럿이면 최대 수 분 지연되고, 그동안 사용자가 중단을 거듭 눌러도 `stop_requested`만 설정됩니다(추론). 정지 증상 수집이 목적이면 의도된 설계지만 `STAGE1_HANDOFF.md`에 지연을 적어 두면 좋습니다. 또 `tt-smi` 실행 중 터미널 Ctrl-C는 `timeout`/`tt-smi`도 죽여 "board anomaly"로 보고됩니다.
- **N-4. 보간의 hi/lo 분할은 미러가 흉내 내지 않습니다.** 식은 같고 정밀도만 다릅니다. 기기에서 보간 결과가 fp32 게더와 얼마나 어긋나는지는 보드에서 재야 합니다(LOG도 같은 취지).
- **N-5. 하네스 머리말의 "device is not used again after an error"는 `finally`의 해제와 `close_device`를 포함하지 않는 표현입니다**(위 표).
- **N-6. `warm()`은 라이브 트레이스가 있어도 eager 예열을 합니다.** tt-vggt와 AST 동일한 코드이고 P-0/P-1 하네스는 `warm()`을 쓰지 않아 이번 단계에서는 영향이 없습니다. CONTEX §10 규칙을 코드에서 막으려면 `warm`에도 `run_stage`와 같은 검사를 넣을 수 있습니다.
- **N-7. 변이·테스트 감도의 한계.** 백본 블록은 이 체크포인트에서 유효 qkv bias가 0이라 D3을 못 봅니다(LOG에 있음). 입력이 무작위 가우시안입니다(위 5절).
- **N-8. `.gitignore`에 `probe/`와 `vggt-omega/`가 없습니다.** `git add -A`로 라이선스·출처 표시가 없는 사본(`probe/device/ttv51/`)과 upstream 소스가 올라갑니다. 커밋 전에 사용자가 직접 `git add`를 고르는 흐름이라면 문제 없음.
- **N-9. `extract_golden.py:48`의 `5, 17` 리터럴과 모양 리터럴.** 7절 끝 참조.
- **N-10. 수치 가짜 위에서 통과한 것은 식입니다.** 기기에서 달라질 수 있는 곳(타일 패딩의 0 채움, `rotary_embedding` 패딩 출력과 `_unpad_rows`, 폭 16/32/64 resize·conv의 샤딩, `_reshape` 뷰 여부, bf16/HiFi2 정밀도)은 P-2 이후 보드에서만 드러납니다. `ttnn.experimental.rotary_embedding`이 `rotate_half = [-x2, x1]`을 쓴다는 것은 `rotary_embedding.cpp:128-135`의 "절반에 -1을 곱함"과 tt-vggt가 이 op로 이미 통과한 점에서 추론했고, 소스의 reader/writer까지 읽어 확인하지는 않았습니다.
- **N-11. `NOTICE`와 머리글의 `changh95/tt-vggt` 표기**는 LOG가 이미 적은 대로 로컬 origin(`SlaveFact0ry/tt-vggt`)과 다릅니다. 커밋 `51e97e7` 동일.
- **N-12. 커밋 작성자 메일(`guppy0118@gmail.com`)이 커밋 메타데이터에 들어 있습니다.** 원격이 없고 로컬 git 설정이므로 문제 없으나 push 전 확인 대상입니다.

## 13. 검증하지 못한 것과 이유

- 실제 ttnn op의 의미와 기기 동작 전부(패딩, bf16, HiFi2/4, 샤딩, 트레이스 영역, 멈춤): 보드를 열지 않는 단계이고 열면 안 되는 지시 때문. `rotary_embedding`의 reader/writer 커널과 `reshape.cpp`의 뷰/복사 판정(LOG의 문서 불일치 6, 7번)은 읽지 않았습니다.
- 하네스 `harness.py`의 실행 경로: 읽기만 했고 실행하지 않았습니다(`--help`도 건너뜀, 읽기로 충분). `user_impl_template.py`와 `STAGE1_HANDOFF.md`는 목차와 안전 항목만 훑었습니다.
- `run_stage1.sh`의 실제 동작(프로세스 그룹, gdb 붙이기, 신호 처리): 실행하지 않고 읽기와 파이썬 조각 실행만 했습니다. 타이밍 문제와 신호 경합은 추론입니다.
- `probe/reuse_table.md`의 행별 내용과 LOG의 문서 불일치 1~5번(소스와의 대조는 일부만).
- `reference/bench_3090.py`, `hook_dump.py`, `golden/hooks/p0check`: 실행하지 않았고, 지연시간은 재벤치하지 않았습니다(지시).
- 호스트 증명 37개 중 내가 `-s`로 출력을 읽은 것은 절반 정도이고, 나머지는 통과 여부만 봤습니다.
- 실제 입력 4프레임의 PNG를 눈으로 확인하지 않았습니다(`MANIFEST.json`의 서술과 해시만).
- `~/tt-vggt` 미커밋 변경과 포트의 관계: 읽지 않았습니다(포트 바탕은 `@51e97e7` 사본으로 비교).

## 결과 문서 검증 (`port/results/P-0.md`)

검증 시각 18:38 KST(`date`), 대상은 391줄판(마지막 수정 18:35, 18:33·18:35 LOG 정정 반영본). 읽기 전용. `P-0.md`는 고치지 않았습니다.

방법: 인용된 숫자를 `golden/targets.json`, `golden/bench/latency_3090.json`, `golden/MANIFEST.json`, `port/results/P-0_mutations.json`, `port/LOG.md`, `P-0_verify/`의 파일과 코드에 대조했습니다. 직접 다시 계산하거나 다시 돌린 것: 4.4절 표 32개 값(`golden_pcc.out`과 일치), 4.6절 지연 32개 값과 비율, 4.7절 GiB·MiB 환산(바이트에서 계산), 1절 파일 크기·줄 수·커밋 통계(`git show --stat`, `stat`, `du -sb`, `wc`), 5.1절 호스트 증명 수치(`P-0_verify/hostproof_numbers.txt`), 6절 드라이런 수치(`pytest -s`를 다시 돌려 확인), 5.2절 줄 번호(313/319/325/189/863), 5.3절 체크포인트 bias 최댓값(1.7443, 1.7874, 11.6176, 11.6156, 백본 0.0을 체크포인트에서 직접 읽음), 9절 (c)의 크기와 `git remote -v`, 5.2절 보조 테스트 수치(JSON 발췌).

### 결과

숫자가 틀린 곳: **0건**. 확인한 숫자는 전부 인용 출처와 일치합니다. 예측 대 측정 표(3절)는 `LOG.md` 17:25의 예측 여섯 개를 모두 담고, 예측 문구를 왜곡하지 않았고(4는 4a·4b, 5는 5a~5c로 나눔), 맞음/틀림 판정이 측정과 맞습니다(2a +1.05%까지, 2b +1.67%까지 포함). 18:33·18:35 정정(0.99988 이상, float64 범위 0.9999975~0.9999987, 분해능은 추론, 부하 0.31~0.51, bias 최대 11.6176/11.6156, 2.492e-7~3.720e-7, 5.6은 B 보고만)이 모두 반영돼 있습니다. 게이트 문단(3줄·7~11줄)은 정확합니다: 테스트와 변이는 측정으로 충족, 사용자 확인은 대기, 기기 측정은 없음.

| 위치(`P-0.md`) | 문제 | 근거 | 심각도 |
| --- | --- | --- | --- |
| 17줄, 59줄, 202줄, 209~213줄, 266줄 | 5.1절과 6절의 측정 여유·드라이런 수치의 출처가 "작성 에이전트 재실행(`-s`)"인데 그 출력은 저장소에 없다고 스스로 적음(17줄). 숫자를 지금 확인할 파일이 없음 | 값은 내 재실행과 일치: 호스트 증명 수치는 `P-0_verify/hostproof_numbers.txt`, 드라이런 발행 수 1924/2208/2386/2564, 누수 1287~1290(두 순서 동일), 트레이스 기록 op 수 1924~2564는 `pytest -s` 재실행. 단 드라이런 출력은 파일로 남지 않았음 | 근거 부족(값은 맞음). `hostproof_numbers.txt`를 출처로 인용하고 드라이런 `-s` 출력을 `P-0_verify/`에 저장하면 해소 |
| 41~42줄 | 작성 에이전트의 테스트 재실행 시각·시간(18:20:15~18:21:07, 50.65 s, 52.00 s 등)에 파일 출처 없음 | 내 실행(18:19:49~18:20:42, 51.98 s, `pytest.out`)과 같은 범위이나 이 두 줄 자체를 확인할 파일은 없음 | 근거 부족 |
| 44줄 | 부하 겹침을 변이 실행기 재실행(18:21:03~)만 적음. 내 pytest 재실행(18:19:49~18:20:42)이 작성자 1회 실행(18:20:15~)과도 겹침 | `P-0_verify/pytest.out`, 이 파일 1절 | 참고 |
| 34줄 | "21개 ast 비교로 같음"은 구현 에이전트 C 보고 그대로. 내가 같은 방식으로 세면 24개(클래스·중첩 함수 포함) | 이 파일 3.2절 | 참고(출처를 적었으므로 문제 없음) |
| 64줄 | 예측 6의 판정 "지금까지는 틀림"은 아직 닫히지 않은 측정에 대한 중간 판정 | 문서가 "최종 판정은 닫힌 뒤"라고 단서를 붙임 | 표현(단서가 있어 경미) |
| 245줄 | "결함 1~4는 기기가 올릴 값과 테스트가 계산하는 값을 함께 바꿉니다"는 내 읽기와 일치(`_block_params` → `fold_block`). 다만 `_block` 등 디바이스 메서드가 미러와 같다는 사실 자체는 문서에서 "읽기로만"임이 5.1절 200줄에 적혀 있음 | 이 파일 4절, F-1 | 참고(정확함) |
| 356줄 | 검증자의 수치 가짜 실행을 "골든과 맞았다"고 정확히 요약했으나, 같은 가짜에 bf16 저장 반올림만 흉내 낸 실행(합성 S=2, 출력 PCC ≥ 0.9994, 추론)은 적지 않음 | 이 파일 3.1절, `P-0_verify/run_graph.py`는 `NF_BF16=1`로 재현 | 참고(없어도 틀리진 않음. 기기 정밀도 예고로 읽히지 않게 이미 적혀 있음) |
| 9절(전체) | 사용자가 정할 것에 다음이 없음: (1) `warm()`이 라이브 트레이스가 있어도 eager 예열을 함(N-6; CONTEX §10 규칙과 P-4 전 확인), (2) `tt-smi -s` 사전 점검이 "장치가 목록에 있음"만 봄(N-2), (3) 중단 때 SIGINT 앞의 gdb가 수 분 걸릴 수 있음(N-3), (4) 커밋 작성자 메일이 커밋 메타데이터에 들어 있음(N-12), (5) `port/CONTEX.md` 파일 이름과 문서 안의 `CONTEXT.md` 불일치(LOG 머리말에 있음), (6) 변이 러너가 추적 파일을 덮어씀(N-1)은 5.2절에는 있으나 9절의 결정 목록에는 없음 | `LOG.md` 18:33 항목 "뒤 단계에 영향이 있는 것"에는 (1)~(3)이 있는데 `P-0.md`에 옮겨지지 않았음 | 근거 부족이 아니라 누락: 9절·8절 보완 권고 |
| 10절 | 확인하지 못한 것에 다음이 없음: (1) 8절 6·7번이 인용한 tt-metal `reshape.cpp` 줄 번호는 작성자도 검증자도 소스를 열어 확인하지 않음(317줄에 작성자만 적음), (2) `rotary_embedding`이 `rotate_half = [-x2, x1]`로 동작하고 패딩된 출력을 `_unpad_rows`로 푸는 것이 기기에서 맞는지, (3) 보간의 hi/lo 분할 정밀도(N-4), (4) 변이 감도가 무작위 가우시안 입력 기준이라는 한계(N-7), (5) `tt-smi -s` 출력에 JSON 외 글이 섞이는지 | 이 파일 12절 N-4, N-7, N-10과 13절 | 근거 부족이 아니라 누락 |
| 8절 | 일곱 곳은 `LOG.md` 17:51·18:17 항목과 완전히 일치하고, 1·6·7번이 11절을 글자 그대로는 따르지 않았다는 18:35 항목의 문장도 반영됨. 내 발견 중 "문서 대 소스" 차이는 추가로 없음(F-1과 N-계열은 코드 구조·절차 문제이고 문서 서술과의 차이가 아님) | | 문제 없음 |
| 내부 일관성 | 같은 양이 같은 값으로 쓰였는지 확인: 83 = 37 + 46, 76블록, 115 = 3 + 8×14, 약 30%(71/240 = 29.6%), 목표선 4개, 지연·메모리 표와 3절의 비교값, 용어(자리 구현, 호스트 증명, 검증 에이전트/검증자) | | 문제 없음 |

### 검증하지 않은 것

- 작성자가 직접 했다는 확인(`git diff`로 본 JSON 차이, 18:23의 `git status`, 체크포인트의 백본 bias 읽기 중 내가 안 읽은 마스크 값, `git -C ~/tt-vggt remote -v` 외의 조회)은 위에 적은 것만 독립 재현했습니다. 시각 기록(41~42줄, 387줄의 `date` 값)은 파일이 없어 확인하지 않았습니다.
- 3.2절 이후 `LOG.md` 인용 중 구현 에이전트 B·C 보고에만 있는 값(예: 설계 에이전트의 9.5e-7, 15.4, 0.99999834, 0.998671)은 독립 확인하지 않았습니다. 문서가 보고임을 표시했습니다.
- 4.2절 저장 지점 설명과 4.3절의 비트 동일 9개 항목 설명은 `MANIFEST.json`의 자체 검사 이름 14개와 대조해 구성(2 + 9 + 1 + 2)만 맞는 것을 봤고, 각 항목의 의미까지는 읽지 않았습니다.
- 9절 (c)의 `probe/` 안 파일 내용, README·NOTICE 언어 선택에 대한 판단.

## 검증 뒤 수정분 재검증

검증 시각 18:47 KST(`date`). 대상: `P-0.md` 445줄판(마지막 수정 18:45)의 "## 검증" 절이 열거한 수정분, `harness.py`와 `STAGE1_HANDOFF.md` 5절의 글 수정. 읽기 전용.

### 결과 요약

틀린 숫자 0건, 근거 부족 0건. 아래는 확인한 것과 내 앞선 서술의 정정입니다.

| 위치 | 확인 | 결과 | 심각도 |
| --- | --- | --- | --- |
| 첫 문단, 1절 셋째 항목, 2절 재실행 표(41~50줄) | `pytest_s_rerun.out`: 83 passed in 45.77s, 벽시계 0:46.98, 18:39:43~18:40:30, CPU 555%. `pytest.out`(내 실행)과 값 일치 | 맞음 | 문제 없음 |
| 2절 `ast` 비교 표(34~42줄) | `ast_compare.out`: A 22 / B 23 / C 24 같음, C 기준 바뀜 26, 새것 14, 없어짐 7, 내 24(바뀜 24, 새것 15)와 세는 단위만 다름. 스크립트는 `ast_compare.py`이고 첫 인자로 원본 `ttnn_vggt_fused.py`를 받아 `ft.`를 `tables.`로 바꾼 뒤 정의를 이름(`Class.method[.inner]`)으로 짝지어 `ast.dump`를 비교합니다. 클래스 `TtVggt`는 `TtVggtOmega`로 매핑. 머리 주석의 A/B/C 정의와 출력이 일치. 출력 머리말이 원본 sha256과 `git show 51e97e7:`와의 동일성을 적었고 내 스크래치 사본과 같은 파일(pristine)입니다. 문서가 적은 "독스트링도 바뀜으로 센다"도 코드(주석 "Docstrings are part of the AST")와 맞음 | 맞음 | 문제 없음 |
| 4.5절 | float64 `0.99999746~0.99999866`(1 초과 5경우), `0.99999520`(합성 S=2): `golden_pcc.out`의 `f64` 값(0.99999746, 0.99999779, 0.99999799, 0.99999854, 0.99999866 / 0.99999520)과 일치 | 맞음 | 문제 없음 |
| 5.3절 | `ckpt_qkv_bias.out`: 백본 24블록 저장 |bias| 0.0·마스크 0.0, 프레임·프레임 간 최대 11.6176/11.6156(블록 22), 카메라 trunk 마스크 Q [1] / K [0] / V [1]. 내가 체크포인트에서 직접 읽은 값(1.7443, 1.7874, 11.6176, 11.6156)과 같음 | 맞음 | 문제 없음 |
| 6절·5.1절 출처 문장, 8절 첫 문단 | 드라이런 발행 수·누수·`bypass` 줄이 `pytest_s_rerun.out`에 있음(발행 수 1924/2208/2386/2564, 누수 1287~1290). 8절 첫 문단은 `LOG.md` 18:35의 판단을 옮김 | 맞음 | 문제 없음 |
| 11절 새 행 | 18:39~18:45. 하네스 수정 18:39:25, 인계 문서 18:39:34, 재실행 끝 18:40:30(`stat`)이라 "고친 뒤 `pytest_s_rerun`이 돎"이 맞음 | 맞음 | 문제 없음 |
| `harness.py` | `git diff 7bedda8`: 독스트링 한 문장과 주석 한 줄뿐, 코드 변화 없음, `py_compile` 통과(내가 다시 실행). 새 문장 "오류 뒤에는 다음 S를 돌리지 않고, `finally`가 블록 가중치 해제, `port.release()`, `ttnn.close_device`는 한다"는 코드와 맞음(`except` 뒤 `break`, `finally`의 `port._free`, `port.release()`, `close_device`). 단 검사 실패(`r["ok"]`가 False)는 예외가 아니라 다음 S를 계속 돈다는 점은 문장에 없음("an error"는 예외를 뜻하므로 틀리지는 않음) | 맞음(코드 변화 없음) | 참고 |
| `STAGE1_HANDOFF.md` 5절 두 노트 | `tt-smi -s` 점검은 장치가 목록에 있는지만 봄: `run_stage1.sh`의 파이썬 조각이 `device_info`가 비어 있지 않은 목록인지만 검사 → 맞음. gdb: 한도 도달 또는 SIGINT·SIGTERM 수신 시 SIGINT 전에 `timeout 180 gdb`를 프로세스마다 돎(`run_stage1.sh:151`) → 맞음, "몇 분"은 프로세스 수 × 최대 180초 | 맞음 | 문제 없음 |
| 9절 (e) i(`warm()`), 줄 번호 | 아래 별도 항목 | 맞음(아래 정정 포함) | |
| 9절 (e) ii~vii, 10절 새 행 | 내가 앞서 적은 누락 목록(`warm`, `tt-smi` 범위, gdb 지연, 변이 러너 덮어쓰기, 이메일, `CONTEX`/`CONTEXT` 이름; `reshape.cpp`, `rotary_embedding`/`_unpad_rows`, hi/lo 정밀도, 변이 감도, `tt-smi` 출력 잡글)이 모두 들어옴. 과장 없음: 추론은 추론으로 표시됨. 내 bf16 흉내 행은 "값이 이 파일에만 있고 출력 파일 없음"이라고 적었는데, 맞습니다(출력을 `tail`로만 보고 저장하지 않았음) | 완전 | 문제 없음 |

### `warm()` 서술(9절 (e) i, 381줄 부근)과 내 N-6 정정

코드로 확인했습니다(`ttnn_vggt_omega.py`).
- `warm((1,2,3,4))`: `for S in seqs: self._eager_warm(S)`(1115-1116줄)가 먼저 모두 돌고 이때 `_traces`는 비어 있음. `trace_mode` 기본값은 `multi`(`FusedConfig`, 68줄 `fused_option("TRACE", "multi", ...)`). 그 뒤 `_capture(1)`은 `if not self._traces:`(1067줄)에서 eager `_graph`를 한 번 돌리고(1074줄) 동기화한 뒤 `begin_trace_capture`(1086줄) → `_graph` → `end_trace_capture`(1088줄), `self._traces[1]` 저장(1099줄). `_capture(2..4)`는 `_traces`가 비어 있지 않아 eager 줄(1067~1076)을 건너뛰고 기록만 함. 작성자의 서술이 맞습니다. 한 번의 `warm()`에서는 살아 있는 트레이스와 eager 실행이 겹치지 않습니다.
- 겹치는 경우: 트레이스가 있는 상태의 두 번째 `warm()`. `warm`에는 `_traces` 검사가 없고(1114-1119줄), `_eager_warm(S)`도 검사하지 않으며, 이미 캡처한 S를 다시 넘기면 `_capture`가 `self._traces[S]`(1099줄)를 `_release_trace` 없이 덮어씁니다. 작성자 서술과 일치.
- `__call__`의 미예열 S 경로(1131~1147줄)는 살아 있는 트레이스를 먼저 해제하고 예열한 뒤 다시 캡처, `run_stage`는 `if self._traces: raise`(1194줄). 맞음. 줄 번호 1067-1078, 1086-1088, 1099, 1115-1116, 1141-1147, 1194-1196도 내 열람과 일치. tt-vggt의 줄(`warm` 1288, `_eager_warm` 1228, `_capture` 1244, `__call__` 1299)도 맞음. 드라이런이 `warm`을 부르는 줄 160/198/231도 맞음.

**내 앞선 서술의 정정**
1. 12절 N-6과 보고서 요약의 "`warm()`은 라이브 트레이스가 있어도 eager 예열을 합니다"는 일반화가 과했습니다. 정확한 말: **한 번의 `warm()` 호출 안에서는 겹치지 않고, 이미 트레이스가 있는 객체에서 `warm()`을 다시 부를 때만 `_eager_warm`이 트레이스가 살아 있는 채로 돕니다**(그리고 이미 캡처한 S를 다시 넘기면 옛 트레이스를 해제하지 않고 덮어씀). 이 정정은 N-6의 우려(사용 규칙 또는 검사가 필요)를 없애지 않고 범위만 좁힙니다.
2. "tt-vggt와 AST 동일한 코드"(9절·12절 N-6)는 `warm`에 한해서만 논리 동일입니다: 내 비교는 독스트링을 지우고 비교했고 `warm`의 차이는 독스트링 한 문장뿐입니다(`diff`로 확인). `_eager_warm`과 `_capture`는 내 3.2절의 "변경" 목록에 이미 있었고, 이 둘의 차이는 `_consts`→`_prepare`, 호스트 꼬리 영상 모양(336×512), `_capture`의 `_guard_placeholder` 한 줄뿐이라 `warm()` 순서 논의에는 영향이 없습니다. 따라서 작성자의 "AST 동일은 세는 기준이 다른 것"이라는 해석(P-0.md 381줄)이 맞고, 내 문장은 "`warm`은 논리가 같고, `_eager_warm`·`_capture`는 위 세 가지만 다름"으로 고칩니다.

### 이번에 확인하지 않은 것

- 5.1절 출처 문단과 6절 표의 모든 숫자를 줄 단위로 다시 대조하지는 않았습니다(`pytest_s_rerun.out`에 값이 있음을 확인, 값 자체는 앞선 검증의 재실행 값과 비교한 표본 수준).
- 2절 표 2·4·5행, 3절 4a·4b행의 새 출처 문구의 의미.
- `ast_compare.py`를 직접 다시 실행하지는 않았습니다(코드와 출력의 일관성만 읽음. 내 독립 비교의 24와 같은 수치이므로 실질적으로 교차 확인됨).
- 11절 새 행의 시작·끝 시각 중 18:45는 파일 출처가 없음.

## 후속 작업 검증 (사용자 결정 뒤)

검증 시각 19:42 KST(`date`; 작업은 19:28~19:43). 대상: `f09a6c8` 위의 미커밋 변경(`git status --short`, `git diff f09a6c8`). 읽기 전용. **변이 실행기를 다시 돌려 `port/results/P-0_mutations.json`을 다시 썼고, 이번에는 지시대로 되돌리지 않고 새 출력(19:39~19:41, 5/5)을 그대로 두었습니다**(`git diff --stat`: 그 파일 21줄 변경, 시각·초 필드). 그 밖에 프로젝트 파일은 건드리지 않았습니다. 내 새 출력: `port/results/P-0_verify/followup_numeric_default.out`, `followup_numeric_all.out`, `followup_suite.out`, `followup_mut.out`(및 시각 파일 `f_*`, `g_*`). 스크래치(`/tmp/claude-1000/s/883963389314/scratchpad/verify/`): `impl_ok.py`, `impl_bad_reg.py`, `impl_bad_asm.py`, `impl_importttnn.py`, `stage_*.out`, D2 사본.

### 실행한 명령과 결과

| 명령 | 결과 |
| --- | --- |
| `pytest -q -s -p no:cacheprovider models/tests/test_omega_graph_numeric.py` (기본) | **20 passed in 45.01s** (19:29:01~19:29:47) |
| 같은 명령, `OMEGA_NUMERIC_ALL=1` | **53 passed in 133.05s** (19:29:47~19:32:02) |
| `pytest -q -p no:cacheprovider models/tests` (최종 트리) | **103 passed in 77.04s** (19:37:54~19:39:13) |
| `python models/tests/run_mutations.py` | 대조 통과(18개, 15.32s), **detected 5/5**, 러너 오류 0, `tree_unchanged: true`, rc=0 (19:39~19:41:20) |
| D2 변이(`perm = rope_perm(Dh) if rope else None`)를 `models/` 임시 사본에 넣고 수치 검사 기본 실행 | **6 failed, 14 passed** (73.6s). 6개는 그래프 테스트 6경우 전부, 단계 1 테스트 14개는 통과(D2는 `fold_block`만 건드리고 단계 1 입력은 골든) |
| `OMEGA_STAGE1_IMPL`=자리 구현의 바이트 복사본 | 20 passed (72.1s, 다른 실행과 겹침), `-k TOKEN_ORDER` 3 passed, `-k patch_first` 6 passed. 핸드오프 10절의 명령이 적힌 대로 돎 |
| `OMEGA_STAGE1_IMPL`=레지스터 단계가 프레임 순서를 뒤집은 복사본 | **6 failed, 14 passed**. 실패는 `test_stage1_register_keeps_patch_rows` 3개(S=2 두 순서, 실제 S=4)와 `test_graph_matches_golden` 3개. S=1 경우는 프레임이 하나라 같아 통과(예상). 단계 메시지: 패치 행 비트 동일 True, 특수 행 rel=9.8e-01(한도 3e-06), 1-pcc64=6.8e-01(한도 5e-13) |
| `OMEGA_STAGE1_IMPL`=조립이 패치 행 대신 0~672행(5행 앞)을 가져가는 복사본 | **12 failed, 8 passed**: `test_stage1_assemble_is_exact_row_movement` 6개(모든 경우)와 `test_graph_matches_golden` 6개(`agg_tokens_in` rel 5.6~6.2 등). 레지스터 단계 테스트는 통과(그 단계는 조립을 안 씀) |
| 모듈 첫 줄에 `import ttnn`을 넣은 복사본 | 실패, 메시지에 `port.ttnn` 안내(핸드오프 10절의 서술과 일치) |

D2의 크기: 첫 경우(special_first 합성 S=1)에서 `bb_out_norm` rel 2.1e-01(한도 3e-04, 약 7e2배), `agg_tokens_in` 1.3e+00, `cache_04/11/17/23` 3.1e-02/3.8e-02/3.1e-01/1.1e-01(한도 2e-03, 최소 약 16배), `pose_enc` 4.2e-01, `depth` 2.7e-01(한도 6e-04, 약 4.5e2배), `1-pcc64`는 한도의 약 3e6~7e8배. 6경우 모두 비슷한 크기.

### 항목별 결과

| # | 확인 | 결과 | 심각도 |
| --- | --- | --- | --- |
| 1 | `numeric_ttnn.py`가 내 `numfake.py`와 같은 것을 계산하는가 | 같음. 연산별로 읽어 대조: `layer_norm`은 마지막 차원, 모듈의 eps를 받음(기본 eps 1e-12는 ttnn 기본값이고 그래프는 모든 호출에서 `epsilon=`을 넘김: `grep`로 두 줄 바꿈 호출 포함 확인), `softmax`는 인자 `dim`, `linear`/`matmul`은 bias를 마지막 차원에 더하고 배치 불일치를 거부(내 것보다 엄격: 배치 1 대 배치 N 거부), `nlp_create_qkv_heads`는 [Q\|K\|V] 분할과 `transpose_k_heads`, `rotary_embedding`은 `x*cos + rotate_half(x)*sin`, `rotate_half = [-x2, x1]`(내 것과 같음; 실제 op의 패딩된 출력은 모델링하지 않으므로 `_unpad_rows`는 논리 모양일 때 아무 일도 안 함), `conv2d`/`conv_transpose2d`는 PyTorch 가중치 배치와 `F.conv*`, ReLU 융합, `(out, (w, b))` 반환, `typecast`는 태그만 바꿈. 구현하지 않은 op와 결과를 바꾸는 키워드는 이름을 대고 실패(`test_numeric_ttnn_refuses_what_it_does_not_model`가 지킴) | 문제 없음 |
| 1 | 테스트가 실제 `TtVggtOmega` 메서드를 실행하는가. 가중치는 반올림하지 않는가. 한계가 적혀 있는가 | `ExactPort`는 `TtVggtOmega`의 하위 클래스이고 `_bf16`, `_host_conv_w`, `_host_conv_b`만 fp32로 덮어씀(미러 아님, `port(images)`로 `_graph` 전체와 `run_stage`를 돎). bf16 비반올림, 타일 패딩 없음, 커널 정밀도·기기 동작·트레이스 없음이 `numeric_ttnn.py`와 테스트 머리 주석, 핸드오프 10절, `P-0.md` 12.4절에 모두 적혀 있음 | 문제 없음 |
| 1 | 테스트가 틀린 그래프를 통과시킬 수 있는가 | 찾지 못함. 비교 기준은 3090 골든 파일이고 포트 쪽 텐서만 `from_port_order`로 바꾸므로 같은 텐서끼리 비교하지 않음. 조립·레지스터 검사는 골든 입력에서 `run_stage`로 돌아 단계 1 코드를 직접 가리킴. 한도가 느슨해 가리는 결함은 D2, 잘못된 단계 1 구현 두 가지로 확인한 범위에서 없음(위 표) | 문제 없음 |
| 1 | 골든이 없을 때 조용히 건너뜀 | `_golden()`과 `omega_model`이 `pytest.skip`. 20개가 전부 skip이어도 pytest는 통과(종료 코드 0)로 끝남. 핸드오프 10절이 건너뜀을 적었지만 "건너뛴 것이 통과가 아니다"까지는 적지 않음 | 참고 |
| 1 | 한도 = 관측 최악값의 10배인가 | `P-0_numeric_all.out`의 259개 `[numeric]` 줄에서 묶음마다 최댓값을 다시 뽑음: host_embed rel 3.150e-06 / 1-pcc64 3.152e-13, 백본 2.803e-05 / 6.881e-11, 집계기 1.286e-04 / 6.760e-10, 출력 5.976e-05 / 9.442e-11, 레지스터 2.007e-07 / 4.041e-14. 한도 4e-5/4e-12, 3e-4/7e-10, 2e-3/7e-9, 6e-4/1e-9, 3e-6/5e-13은 모두 10배를 한 자리로 올린 값. 경우 이름도 일치 | 문제 없음 |
| 2 | 감도 | 위 표(D2, 잘못된 단계 1 두 가지). `P-0_numeric_sensitivity.out`의 D5·D3 수치도 파일에서 다시 뽑아 `P-0.md` 12.4절과 대조: D5 depth/depth_conf rel 5.418e-02~9.603e-01, 1-pcc64 4.897e-02~7.395e-01, 그 밖의 최대 rel 1.241e-04; D3 레지스터 rel 1.468e-03~2.350e-03, 1-pcc64 1.754e-05~4.307e-05, 그래프 rel 최소 1.183e-02, 1-pcc64 최소 1.339e-04, `cache_11` rel 1.491e-02(한도 2e-3의 7.5배), 백본 최대 rel 2.803e-05. 모두 일치 | 문제 없음 |
| 3 | `golden/targets.json` | float32 값 64개(`pcc`, `max_abs`)와 `min_over_cases`/`argmin_over_cases`는 `golden_pcc.out`(32개 f32)과 일치, 이전 LOG 18:01의 목표선 표와 같음. float64 32개가 `golden_pcc.out`의 f64와 8자리까지 일치. 최솟값·argmin을 `targets.json`의 경우별 값에서 직접 다시 계산: `pose_enc` 0.9999960748(합성 S=2), `depth` 0.9988832511(실제 S=1), `depth_conf` 0.9996969706(합성 S=3), `camera_and_register_tokens` 0.9999952035(합성 S=2). 맞음. `--targets-only`는 `gio.load_case`로 읽기만 하고 `targets.json`만 씀(코드), `golden/*/S*/*.pt`의 mtime은 17:59:52~17:59:57 그대로, `MANIFEST.json` 17:59:58, `targets.json`만 19:09:10 | 문제 없음 |
| 4 | `harness.py` | 바뀐 것은 독스트링, `run_one`의 `pcc64` 계산·기록·판정(`res["pcc64"] >= REGISTER_PCC_MIN`)과 인자 추가, `register_pcc_metric` 필드, 출력 줄. 조립 판정은 그대로. nan이면 `>=`가 False라 실패로 처리됨(안전). 로직 변화는 의도된 것 하나뿐 | 문제 없음 |
| 4 | `metrics.pcc` 본문 불변, 주석뿐인 수정 | `metrics.py`, `ttnn_vggt_omega.py`, `user_impl_template.py`는 독스트링을 뺀 AST가 `f09a6c8`과 같음(`ast.dump` 비교). `extract_golden.py`는 주석 한 곳과 12.3절의 코드 변경. `# D5` 표식 줄은 하나뿐이고 `res = x  # D5: …` 문자열이 파일에 정확히 1번(변이 5/5가 이를 뒷받침). `ttnn_vggt_omega.py` 줄 수도 1,265 그대로 | 문제 없음 |
| 5 | 전체 테스트와 변이 | 103 passed, 5/5(위 표). `P-0.md`의 12.5절은 82.11 s(19:25:57~19:27:22)이고 내 실행은 77.04 s | 문제 없음 |
| 6 | `P-0.md` 12절 수치 | 12.3절의 float64 최솟값·거리(3.93e-6, 1.117e-3, 3.03e-4, 4.80e-6), 12.4절의 한도 표와 감도 수치, 12.5절 시간(45.34 s, 133.74 s, 82.11 s, 순전파 시간), 파일 줄 수(580, 347)는 모두 출처와 일치. 12.1의 일곱 결정은 LOG 18:53의 항목과 글자 그대로 같음(정규식으로 7개 전부 `P-0.md`에 그대로 있음을 확인) | 문제 없음 |
| 6 | `LOG.md` 19:24 항목의 수치 | 45.3 s, 133.7 s, 5/5, float32 64개·float64 32개, 1-PCC 최댓값 6.760e-10(여유 1.5배), 1.286e-4, D5 5.4e-2~0.96, D3 7.5배, 29분, 목표선 네 값은 모두 출력 파일과 일치. **"103개 통과, 77.3초"는 출력 파일(`P-0_followup_pytest.out`)의 82.11 s와 다름.** 77.3 s는 주석 수정 전 실행(19:12 또는 19:21)의 값으로 보이며 그 출력은 덮어써져 파일이 없음. 나의 재실행은 77.04 s | 참고(출처 없는 숫자) |
| 6 | `LOG.md` 18:54의 예측 문구 "두 순서 × 두 입력 × S 1~4 = 32회" | 산술이 틀림: 2×2×4 = 16(여기에 `order=None` 한 경우를 더하면 17). 실제 실행은 17경우이고 19:24 항목도 "17경우"로 적음. 예측 비교표의 "전체 32회 실행을 12분쯤으로 봤다"는 이 오산에서 나온 것(32회라면 약 4.5분, 17경우는 134 s) | 참고 |
| 6 | 열린 것 서술 | 12.6절이 실제 장면 추가(P-4 전, 미정)와 P-0 게이트 판정 대기를 정확히 적음. 단 사용자 결정 6번이 `port/CONTEX.md` 5절("tt-vggt `pcc()`를 그대로")과 달라졌는데 CONTEX.md는 고치지 않았다는 점(LOG 19:24에는 있음)이 `P-0.md` 12절에는 없음 | 참고 |
| 6 | `STAGE1_HANDOFF.md` 10절 | 명령은 적힌 대로 돎(위 표). 보지 않는 것(타일 패딩, bf16, 기기 커널 정밀도·op 수용, 트레이스, 뷰 공유·누수)이 실제로 빠진 것 없이 적혀 있음. 빠진 것 하나: 가짜가 가정한 op 의미(`nlp_create_qkv_heads`의 분할 순서, `rotary_embedding`의 rotate-half)는 기기에서 확인하지 않았다는 점이 `numeric_ttnn.py` 머리에는 있으나 10절에는 없음. 또 건너뜀이 통과가 아니라는 말 | 참고 |
| 6 | 보호 규칙 서술 | 10절의 "`ttnn.pad`를 넣은 파일은 NotImplementedOp"는 `P-0_numeric_checks.out`에 있고, 내 `import ttnn` 복사본과 두 가지 잘못된 구현으로도 같은 종류의 실패를 확인 | 문제 없음 |
| 7 | 일곱 결정과 어긋나는 것 | 저장소에서 찾지 못함. 확인한 것: `_backbone` 주석(결정 2) 갱신됨, `harness.py`/템플릿/`metrics.py`(결정 6)와 `extract_golden.py` 주석(결정 4) 갱신됨, 노브 거부(결정 3) 그대로, README·NOTICE 영어(결정 7) 그대로. 남은 옛 표현은 `grep`로 `STAGE1_HANDOFF.md` 69줄의 "기본값 `special_first`는 잠정값"뿐인데 토큰 순서는 P-1에서 사용자가 고르므로 결정과 어긋나지 않음. `.gitignore`에 `vggt-omega/`와 `probe/`가 없어 "`vggt-omega/`는 커밋하지 않는다"는 결정이 실수로 어겨질 수 있음(이전 참고 N-8, 결정 7이 "지금대로"이므로 유지됨) | 참고 |
| 1 | `models/tests/test_omega_host.py` 12줄 "not the gate `pcc`" | 결정 6 이후에도 그 줄은 호스트 증명이 `pcc64`를 쓴다는 뜻으로는 맞음. 읽는 사람에게 "게이트는 `pcc`"라고만 읽힐 수 있음 | 참고 |

**막힘 0건, 고칠 것 0건.** 수치 틀림 0건(`LOG.md` 19:24의 "77.3초"는 출처 없는 값, 18:54 예측문의 "32회"는 산술 오류).

### 확인하지 않은 것

- `P-0_numeric_checks.out`의 "third run" 중 `ttnn.pad` 경우를 내가 직접 다시 돌리지는 않았습니다(`import ttnn`과 두 가지 잘못된 구현은 직접 확인).
- 수치 검사를 다른 스레드 수나 torch 버전에서 돌려 한도의 안정성을 보지 않았습니다(`P-0.md` 12.6절도 같은 한계를 적음).
- `P-0.md` 12절의 모든 문장을 줄 단위로 읽지는 않았습니다. 숫자와 일곱 결정의 인용, 출력 파일 대조에 집중했습니다. 12.2절 표의 `P-0_followup_pytest.out`이 "최종 전체 실행만"이라는 서술과 `P-0_numeric_checks.out`의 "second run" 이동 서술은 읽지 않았습니다.
- `extract_golden.py`의 전체 모드(모델을 돌려 골든을 새로 뽑는 경로)의 변경은 실행하지 않았습니다(`--targets-only`의 결과만 대조).
- 11절 시간표, 실제 장면 추가 방식(미정)의 타당성, README·NOTICE.
- 보드와 `tt-smi`는 열지 않았고, `harness.py`, `run_stage1.sh`는 실행하지 않았습니다.
