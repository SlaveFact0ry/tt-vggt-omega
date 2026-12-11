# T-3 재사용 표: VGGT-Ω ← tt-vggt

작성 2026-12-06. 기준은 tt-vggt `51e97e7` 커밋본, vggt-omega `48b23c8`, tt-metal `8b98410e730`입니다. 모두 읽기만 했고 디바이스는 열지 않았습니다. op 존재 확인은 `hasattr`(ttnn import만)와 tt-metal 소스 검색으로 했습니다.

해상도는 416×416(패치 16, 격자 26×26)을 기준으로 적습니다. 이때 DINOv3 백본의 프레임당 토큰은 cls 1 + storage 4 + 패치 676 = **681개**이고, 집계기의 프레임당 토큰은 카메라 1 + 레지스터 16 + 패치 676 = **693개**입니다.

경로 표기:

- VGGT-Ω 소스는 `vggt_omega/models/` 아래 상대 경로로 적습니다. 예: `layers/attention.py` = `vggt_omega/models/layers/attention.py`.
- tt-vggt 파일은 `models/demos/vggt/tt/` 아래이며 `V` = `ttnn_vggt.py`, `F` = `ttnn_vggt_fused.py`, `T` = `fused_tables.py`로 줄여 씁니다. 줄 번호는 모두 `51e97e7` 커밋본 기준입니다.
- tt-metal 경로는 따로 적지 않으면 `~/tt-metal/ttnn/cpp/ttnn/operations/` 아래입니다.
- "추론"이라고 적은 것은 코드를 읽고 짐작한 것이고, 실행해서 확인한 것이 아닙니다.

## 1. tt-vggt 모듈 분할 (51e97e7)

tt-vggt에는 경로가 둘입니다. `TT_FUSED=1`(기본값)은 `F`의 `TtVggt`가 가중치와 잔차를 디바이스에 둔 채 그래프 전체를 S별 메탈 트레이스 하나로 돌리는 경로이고, `TT_FUSED=0`은 `V`가 업스트림 VGGT 클래스의 forward를 갈아 끼우는(monkey patch) 레거시 경로입니다. **VGGT-Ω 포트의 바탕은 `F`와 `T`입니다.** `V`의 레거시 경로는 `vggt.*` 클래스와 그 호출 규약(`Block.forward(x, pos)`, 위치 텐서로 RoPE 표 조회)에 묶여 있어 VGGT-Ω 클래스(`SelfAttentionBlock.forward(x, rope)`, sin/cos 튜플)에 그대로 걸 수 없습니다. `V`는 아래 표에서 근거나 대안으로만 씁니다.

마지막 열은 VGGT-Ω 포트에서 그 묶음을 어떻게 쓰는지입니다.

### 1.1 `ttnn_vggt.py` (1458줄)

| 줄 | 이름 | 하는 일 | Ω에서 |
| --- | --- | --- | --- |
| 1-49 | 모듈 docstring | 레거시 경로의 포트 범위와 정밀도 정책(bf16 가중치, fp32 잔차·점수·softmax) | 참고 |
| 50-74 | import, 모듈 상태 | 캐시 모델, fused 선택 상태, 전역 어텐션 패딩 마스크 상태 | 참고 |
| 76-128 | `_get_model`, `fused_enabled`, `trace_region_bytes`, `l1_small_bytes`, `fused_model`, `_hifi_kconfig` | 참조 모델 로드, 노브 조회, HiFi4 + fp32 누산 커널 설정 | `_get_model`만 고쳐 씀 |
| 131-141 | `_upload` | torch → bf16 TILE 업로드 도우미 | 안 씀 |
| 144-251 | `_install_ttnn_rope_tables`, `_get_rope_tables_for_pos`, `_apply_rope_device` | VGGT 2D RoPE(32차원 반쪽 두 개에 각각 rotate-half)를 slice·neg·concat·multiply·add로 적용 | 참고(분해형 RoPE가 된다는 근거) |
| 254-517 | `_install_ttnn_block` (안에 `tt_block_forward` 339-513) | 블록 전체(LN, qkv, `nlp_create_qkv_heads`, QK norm, RoPE, fp32 Q·Kᵀ·softmax·×V, 헤드 병합, proj, LayerScale, MLP)를 디바이스에서. N ≥ 4000이면 softmax를 7-op로 분해(434-459) | 참고 |
| 520-557 | `_install_ttnn_mlp` | 블록 밖 Mlp(VGGT-1B 카메라 `pose_branch`)를 ttnn으로 | 안 씀 |
| 560-876 | `_install_ttnn_dpt_scratch` | layer_rn, refinenet 4개, output_conv1을 디바이스에서. 쌍선형 보간은 호스트 왕복(748-756) | 참고 |
| 879-968 | `_dpt_prelude_on_device` | DPT 전처리: LN → 1×1 투영(linear) → pos_embed → `conv_transpose2d` 또는 stride-2 `conv2d` | 참고 |
| 971-1070 | `_install_ttnn_dpt_prelude` | 위 전처리의 가중치 업로드(37×37 고정) | 참고 |
| 1073-1224 | `_install_ttnn_dpt_output_conv2` (안에 `tt_forward_impl` 1136-1220) | `DPTHead._forward_impl`을 바꿔 518² output_conv2를 디바이스에서, `activate_head`는 호스트 | 안 씀 |
| 1227-1241 | `_prewarm_seqs` | S별 프로그램 캐시 예열 | 안 씀 |
| 1244-1339 | `_install_ttnn_aggregator_padding` | S를 표준값으로 패딩하고 전역 어텐션에 -inf 마스크 | 안 씀 |
| 1342-1402 | `_ensure_installed` | 설치 순서. `TT_FUSED`면 `TtVggt` 생성과 `warm` | 고쳐 씀(진입점) |
| 1405-1418 | `vggt_forward` | 외부 진입점 | 고쳐 씀 |
| 1421-1458 | `release_device_state` | 디바이스 텐서 해제 | 그대로 씀 |

### 1.2 `ttnn_vggt_fused.py` (1345줄)

| 줄 | 이름 | 하는 일 | Ω에서 |
| --- | --- | --- | --- |
| 1-69 | 모듈 docstring | 파이프라인, 정확한 재구성 B2~B7, 타일 패딩 0 채움 규칙(58-68) | 참고 |
| 70-85 | import, `_log` | | 그대로 씀 |
| 87-160 | `FusedConfig` | `VGGT_FUSED_*` 노브: 어텐션 matmul/sdpa, softmax 변형, 보간 방식, LN32, 큰 softmax 기준 4000(141-143) 등 | 그대로 씀 |
| 165-215 | `TtVggt.__init__` | 커널 설정(HiFi4/HiFi2), SDPA·minimal_matmul 설정, 각 부분 빌드 | 고쳐 씀 |
| 216-300 | `_bf16`, `_f32`, `_host_conv_w`, `_host_conv_b`, `_free`, `_stage`, `_reshape`, `_relayout`, `_reshape_owned`, `_unpad_rows` | 업로드·해제, 패딩을 0으로 채우는 reshape, 레이아웃 전환, `rotary_embedding` 출력 행 패딩 되돌리기 | 그대로 씀 |
| 302-349 | `_ln32` | fp32 LayerNorm(커널 또는 eltwise 분해) | 그대로 씀 |
| 351-396 | `_block_params` | 블록 가중치 업로드. B2(1/8을 Q 열 또는 q-norm affine에 접기), B3(RoPE 열 순열 접기) | 고쳐 씀 |
| 398-402 | `_build_backbone` | DINOv2 블록 24개와 최종 norm | 고쳐 씀 |
| 404-413 | `_build_aggregator` | frame/global 블록, 조립용 row mask, 카메라·레지스터 토큰 | 고쳐 씀 |
| 415-447 | `_build_camera` | VGGT-1B 카메라 헤드(adaLN, 반복 4회, pose_branch) 가중치 | 고쳐 씀 |
| 449-556 | `_build_dpt` | DPT 헤드 2개의 가중치, 보간 표(B6), 518² pos_embed 표, 패치 행 gather 행렬 | 고쳐 씀 |
| 558-573 | `_consts` | S별 상수: 조립 표, RoPE cos/sin 표(frame, global), 카메라 초기값 | 고쳐 씀 |
| 575-594 | `_linear` | `ttnn.linear` / `minimal_matmul` 선택 | 그대로 씀 |
| 596-623 | `_softmax_rows` | fp32 softmax. N < 4000이면 `ttnn.softmax`, 이상이면 7-op 분해 또는 B11 변형 | 그대로 씀 |
| 625-671 | `_attention` | qkv → 헤드 분리 → QK norm → `rotary_embedding` → SDPA 또는 fp32 matmul+softmax → 헤드 병합 | 그대로 씀 |
| 673-707 | `_block` | fp32 잔차 위의 블록 하나(LN, 어텐션, proj, LayerScale, MLP, 잔차 더하기) | 그대로 씀 |
| 709-713 | `_dinov2` | 백본 블록 24개 반복 | 고쳐 씀 |
| 715-725 | `_assemble` | 백본 최종 LN(fp32), `x * row_mask + T`로 특수 토큰 교체 | 고쳐 씀 |
| 727-749 | `_aggregator` | frame/global 24쌍, 캐시 층 4개 concat | 고쳐 씀 |
| 751-755 | `_camera_tokens` | 마지막 concat에서 프레임별 0번 행 slice | 고쳐 씀 |
| 757-815 | `_camera_device` | 카메라 헤드: adaLN 변조 + trunk 4블록, 반복 4회, pose_branch | 고쳐 씀 |
| 817-842 | `_conv` | `conv2d` / `conv_transpose2d`, S별 준비된 가중치 캐시 | 그대로 씀 |
| 844-853 | `_interleaved` | 샤딩된 conv 출력을 DRAM interleaved로 | 그대로 씀 |
| 855-891 | `_upsample` | align_corners=True 쌍선형 보간 진입(exact/rep/flat/bcast) | 그대로 씀 |
| 893-933 | `_interp_pass_exact`, `_upsample_exact` | 0/1 bf16 gather matmul(bf16 hi/lo 분할) + fp32 가중치로 호스트 보간과 같은 값 | 그대로 씀 |
| 935-948 | `_upsample_tail` | 보간 뒤 pos_embed 더하기, flat 배치로 복귀 | 그대로 씀(pos_embed 쓰임은 줄어듦) |
| 950-983 | `_upsample_flat` | 전치형 보간(노브) | 그대로 씀 |
| 985-999 | `_resconv` | ResidualConvUnit. VGGT-1B 제자리 ReLU 의미대로 `conv2(...) + relu(x)` | 고쳐 씀 |
| 1001-1050 | `_dpt_prelude` | LN → 1×1 투영 → 패치 행 gather → pos_embed → resize conv | 고쳐 씀 |
| 1052-1098 | `_dpt_head` | layer_rn → refinenet 4개(보간 포함) → output_conv1 → 296→518 보간 → output_conv2 | 고쳐 씀 |
| 1100-1126 | `_dpt_heads` | 헤드 2개를 프레임 하나씩 실행(배치 518² conv가 L1에 안 들어가서) | 고쳐 씀 |
| 1128-1163 | `_graph`, `_flat_outs` | 트레이스에 담기는 디바이스 그래프 전체 | 고쳐 씀 |
| 1165-1186 | `host_embed`, `host_input` | 호스트 정규화 + DINOv2 `prepare_tokens_with_masks`, 트레이스 입력 텐서 | 고쳐 씀 |
| 1188-1222 | `_read`, `_finish` | 읽어오기, 호스트 `activate_head` / `activate_pose` | 고쳐 씀 |
| 1224-1331 | `_zero_tokens`, `_eager_warm`, `_capture`, `_release_trace`, `warm`, `__call__` | S별 eager 예열, 트레이스 캡처·재생 | 그대로 씀 |
| 1333-1345 | `release` | 트레이스와 디바이스 텐서 해제 | 그대로 씀(속성 이름 목록만 바뀜) |

### 1.3 `fused_tables.py` (457줄)

| 줄 | 이름 | 하는 일 | Ω에서 |
| --- | --- | --- | --- |
| 1-30 | 모듈 docstring | | 참고 |
| 31-53 | 모델 상수 | IMG_SIZE 518, PATCH 14, GRID 37, N_SPECIAL 5, P_TOKENS 1374, HEAD_DIM 64, ROPE_BASE 100, DPT_UPSAMPLES | 고쳐 씀(매개변수화) |
| 56-116 | `fused_enabled`, `fused_option`, `fused_int`, `trace_region_bytes`, `l1_small_bytes`, `pad_to_tile` | 노브 파싱 | 그대로 씀 |
| 119-132 | `attention_scale`, `scale_fold_is_exact` | B2 | 그대로 씀 |
| 135-184 | `rope_perm`, `rope_inv_freq`, `frame_positions`, `rope_angles_merged`, `rope_tables` | B3: VGGT 2D RoPE를 HF식 단일 64차원 회전으로 바꾸는 열 순열과 병합 각도 표 `[θy16, θx16, θy16, θx16]` | 고쳐 씀(표 생성만 교체) |
| 187-195 | `rotate_half`, `apply_rope_standard` | HF RoPE torch 기준식 | 그대로 씀 |
| 198-247 | `permute_head_columns`, `fold_qkv`, `fold_qk_norm` | qkv 열과 q/k-norm affine에 스케일과 순열 접기 | 그대로 씀(perm=None) |
| 250-263 | `special_token_table` | 프레임 0 / 나머지의 카메라·레지스터 토큰 표 | 그대로 씀 |
| 266-290 | `assembly_row_mask`, `assembly_add_table`, `assemble_tokens_torch` | 특수 행 교체(입출력 행 수가 같을 때만 성립) | 고쳐 씀 |
| 293-300 | `patch_gather_matrix` | 패치 행 선택 0/1 행렬 | 그대로 씀(인자만) |
| 303-363 | `interp_matrix`, `interp_gather_tables`, `bilinear_via_matmul`, `interp_weights_bf16_exact` | B6: align_corners=True 보간 행렬과 gather 표 | 그대로 씀 |
| 366-424 | `_make_sincos_pos_embed`, `_position_grid_to_embed`, `_create_uv_grid`, `dpt_pos_embed_hwc`, `dpt_pos_embed_tokens`, `dpt_pos_embed_rows` | B7: DPT pos_embed 표 | 그대로 씀(인자만) |
| 427-457 | `legacy_block_ops`, `fused_block_ops` | op 수 집계 | 안 씀 |

### 1.4 미커밋 변경 요약

작업 트리의 변경(`fused_tables.py` +35줄, `ttnn_vggt_fused.py` +20줄)은 `VGGT_FUSED_INTERP_PC=tuned` 노브 하나입니다. exact 보간의 gather matmul에 296→518과 148→296 모양 전용 `MatmulMultiCoreReuseMultiCastProgramConfig`를 줍니다(`GATHER_PC_TUNED`, `gather_pc_tuned`, `_gather_pc`, matmul 호출 두 곳의 `program_config`). 출력은 비트 동일하고 속도만 바뀝니다. VGGT-Ω 헤드에는 이 두 모양이 없으므로(13→26, 26→52, 52→104) 그대로는 효과가 없고, 쓰려면 표 항목을 새로 재야 합니다.

## 2. VGGT-Ω 블록별 재사용 표

평가 기준:

- **그대로 씀**: tt-vggt 코드가 손대지 않고 돌아갑니다. 모양 인자는 1·2절의 상수 행(G1)에서 한꺼번에 바꿉니다.
- **고쳐 씀**: 같은 코드 골격에 손을 댑니다.
- **새로 씀**: tt-vggt에 대응 코드가 없습니다.

시간은 tt-vggt와 ttnn을 아는 사람이 코드를 쓰고, 호스트 torch 대조나 블록 하나 단위의 PCC 확인까지 하는 데 드는 시간입니다. 모델 전체 PCC 맞추기와 트레이스 디버깅은 넣지 않았고 4절에 따로 적습니다.

### 2.1 입력과 백본

| # | VGGT-Ω 블록 | VGGT-Ω 소스 | tt-vggt 대응 | 평가 | 바꿀 것 | 시간(h) |
| --- | --- | --- | --- | --- | --- | --- |
| R1 | 이미지 정규화(ResNet 평균·표준편차) | `aggregator.py:16-17, 97-98, 122-123` | `F` `host_embed` 1166-1179(1176줄) | 그대로 씀 | 같은 상수, 같은 식(호스트 torch) | 0 |
| R2 | 패치 conv 16×16/s16 + cls 1 + storage 4 (호스트) | `layers/patch_embed.py:67, 70-82`, `layers/vision_transformer.py:113-124, 199-229` | `F` `host_embed` 1166-1179, `host_input` 1181-1186 | 고쳐 씀 | DINOv3의 `prepare_tokens_with_masks`는 `(x, (H, W))` 튜플을 돌려주므로 `[0]`. 크기 검사 518→416, P 1374→681. 학습된 pos_embed 보간이 없어 호스트 코드는 더 단순해짐. 디바이스로 옮길 필요 없음(tt-vggt도 호스트) | 0.5 |
| R3 | RoPE 좌표와 sin/cos 생성 | `layers/rope_position_encoding.py:63-112`(좌표 69-72·82-84, 각도 106-111), `114-127`(periods = 100^(2i/32), i < 16, persistent 버퍼). 만드는 곳 `aggregator.py:40-46, 135-141`, `layers/vision_transformer.py:133-145, 239-240` | `T` 137-184(`rope_perm`, `rope_inv_freq`, `frame_positions`, `rope_angles_merged`, `rope_tables`), `F` `_consts` 559-573 | 고쳐 씀 | 표 생성만 바꿈. 두 모듈(백본용, 집계기용) 각각의 `rope_embed(H=26, W=26)`를 호스트에서 불러 [676, 64] sin/cos를 받고, 앞에 항등 행(cos 1, sin 0)을 붙여 백본용 [681, 64](접두 5)과 집계기용 [693, 64](접두 17)을 만듦. DINOv3 각도 배치 `[y16, x16, y16, x16]`과 회전 중점 32는 tt-vggt가 B3에서 맞춰 놓은 병합 배치와 같아서 **열 순열이 필요 없음**(perm=None). 전역 블록용 S·P 표는 없어짐. 주의(검증 뒤 추가): `F` `_block_params`가 순열 여부를 `rope` 플래그에 묶어 두므로(366줄) 순열을 rope와 분리하는 R5의 수정이 함께 필요함. `rope=True`를 그대로 넘기면 Q/K 열이 오류 없이 순열됨 | 1-1.5 |
| R4 | RoPE 적용(접두 토큰 건너뜀, sin·cos 곱 + rotate-half) | `layers/attention.py:22-33, 84-103, 135-136` | `F` `_attention` 640-645(`ttnn.experimental.rotary_embedding`), `_unpad_rows` 289-300 | 그대로 씀 | 접두 건너뛰기는 R3 표의 항등 행으로 표현되므로 op 호출은 같음. 기준은 q/k를 fp32로 올려 회전하지만 tt-vggt는 bf16 입력과 bf16 표. VGGT-1B 때 통과한 조건과 같다는 것은 추론임(Ω 백본 표는 bf16으로 반올림된 `periods`에서 나오고 각도 범위도 다름). 호출은 그대로지만 R5의 `_block_params` 수정(순열을 rope 플래그와 분리, R3 주의)에 의존 | 0 |
| R5 | DINOv3 백본 블록 24개(RoPE 접두 5, mask_k_bias, LayerScale, QK norm 없음, LN eps 1e-5, GELU MLP) | `layers/vision_transformer.py:34-38, 149-166, 238-246`, `layers/block.py:22-73, 196-201` | `F` `_build_backbone` 398-402, `_block_params` 352-396, `_dinov2` 710-713, `_block` 673-707 | 고쳐 씀 | `_block_params`: `attn.head_dim`이 없으므로 `qkv.in_features // num_heads`, `LayerScale` 클래스를 vggt_omega 것으로, RoPE 블록이지만 perm=None(순열 여부를 rope 여부와 분리), mask_k_bias 접기(R9). `_dinov2`가 백본 RoPE 표를 넘기도록. 블록 하나 PCC 확인 포함. `head_dim`은 AttributeError로 바로 드러나지만 LayerScale 클래스가 다르면 `isinstance`가 거짓이 되어 ls1·ls2가 오류 없이 빠짐. T-5에서 앞의 두 수정과 R9 접기를 프레임 간 블록 2에 적용해 기기에서 돌렸음(`device/t5_results.md` 3.1절) | 2-3 (검증자 판단 3-5) |
| R6 | 백본 최종 LayerNorm(eps 1e-5), 패치 토큰만 취함 | `layers/vision_transformer.py:172, 261-263`, `aggregator.py:128-130` | `F` `_assemble` 719(`_ln32`), `_build_backbone` 401-402 | 그대로 씀 | 없음(패치 행 고르기는 R8). '그대로 씀'은 `_ln32` 호출 한 줄에 한정되고 `_assemble`의 나머지는 R8에서 바뀜 | 0 |

### 2.2 집계기

| # | VGGT-Ω 블록 | VGGT-Ω 소스 | tt-vggt 대응 | 평가 | 바꿀 것 | 시간(h) |
| --- | --- | --- | --- | --- | --- | --- |
| R7 | 카메라·레지스터 토큰(1 + 16, 프레임 0과 나머지가 다른 토큰) | `aggregator.py:87-89, 125-126, 263-267` | `T` `special_token_table` 252-263 | 그대로 씀 | `(1, 2, X, C)` 모양을 일반적으로 다룸. 행 수만 17 | 0 |
| R8 | 토큰 조립: 백본 패치 676행 + 특수 17행 → 693행 | `aggregator.py:128-133` | `F` `_assemble` 715-725, `T` `assembly_row_mask`·`assembly_add_table` 266-283 | 고쳐 씀 | VGGT-1B는 DINOv2 특수 행 5개(cls 1 + reg 4)와 집계기 특수 행 5개(카메라 1 + 레지스터 4)가 같아서 `x * mask + T` 두 op로 끝났음. Ω는 681행 → 693행으로 행 수가 달라 이 방식이 성립하지 않음. `slice(x, 행 5:681)`(시작이 타일 경계 밖 → ttnn이 ROW_MAJOR로 우회)와 17행 상수의 `concat(dim=1)`(concat 축 패딩 → untilize·concat·retilize), 또는 앞에 0 12행을 concat한 뒤 기존 mask + add, 또는 `T` `patch_gather_matrix`식 0/1 행렬(693×681)로 행을 옮기는 방식(검증 뒤 추가, 미검증). fp32 잔차의 패딩 행 0 채움(`F` docstring 58-68) 확인. T-5에서 같은 부류의 slice(시작이 타일 경계 밖)와 concat이 eager에서 디바이스 프로그램으로 돌았음(R16) | 2-4 |
| R9 | mask_k_bias(qkv bias에 저장된 `bias_mask`를 곱함. 코드의 의도는 K 부분 1024:2048만 0) | `layers/attention.py:36-48, 78-79`. 코드 기본값으로는 백본·frame·inter-frame·카메라 trunk 모두 `mask_k_bias=True`. 실제 효과는 체크포인트에 저장된 마스크가 정함 | `F` `_block_params` 368-371 | 고쳐 씀 | 업로드 전에 `bias * bias_mask`로 접음. 이 체크포인트는 집계기 72블록(백본 24, frame 24, inter-frame 24)의 `bias_mask`가 전부 0이라 **qkv bias가 Q·K·V 모두 0**, 즉 bias 없는 matmul(`ref/t2_shapes.log` 8-10줄). 카메라 trunk 4블록만 [1, 0, 1]로 K만 0(같은 로그 11줄). `bias[C:2C] = 0`만 하는 방식은 집계기에서 Q·V bias를 남겨 틀림(검증 뒤 고침). T-5에서 프레임 간 블록 2를 bias 없는 qkv로 돌려 PCC 0.9999998 이상을 얻음. op는 필요 없음 | 0.25-0.5 |
| R10 | QK norm: head_dim 64에 대한 `nn.LayerNorm`(eps 1e-5, affine, 헤드 간 공유), RoPE 앞 | `layers/attention.py:70-76, 132-134`. frame·inter-frame만 켜짐(`aggregator.py:59, 76`). 백본(기본값 False)과 카메라 헤드(`heads/camera_head.py:32`)는 꺼짐 | `F` `_attention` 635-639, `_block_params` 387-395(B2 1/8을 q-norm affine에 접음) | 그대로 씀 | perm=None이면 `fold_qk_norm`은 스케일만 접음. `_block_params`를 거치므로 R5의 수정(`head_dim` 속성 없음, LayerScale 타입 검사)이 있어야 돎(T-5에서 확인) | 0 |
| R11 | LayerScale(ls1, ls2: γ 곱) | `layers/layer_scale.py:18-36`, `layers/block.py:59, 71, 198-199` | `F` `_block` 684-687, 701-704 | 그대로 씀 | 클래스 import만(R5에 포함). 이 import를 바꾸지 않으면 `isinstance(blk.ls1, LayerScale)`가 거짓이 되어 LayerScale이 오류 없이 빠짐. R5의 수정에 의존 | 0 |
| R12 | 어텐션 본체(torch SDPA, 마스크 없음, 기본 스케일) | `layers/attention.py:124-139` | `F` `_attention` 646-671, `_softmax_rows` 597-623 | 그대로 씀 | 416에서 N은 백본 681, frame 693, 전역 S·693 ≤ 2772(S=4), 레지스터 S·17 ≤ 68, 카메라 trunk S·17. 모두 4000 미만이라 fp32 `ttnn.softmax` 경로(분해 없음) | 0 |
| R13 | MLP(fc1 → GELU → fc2, ratio 4) | `layers/ffn_layers.py:30-55` | `F` `_block` 695-699 | 그대로 씀 | 코드 변경 없음. 가중치는 `_block_params`로 올리므로 R5의 수정(`head_dim`, LayerScale)에 의존 | 0 |
| R14 | 프레임 블록 24개의 조립(블록 순서, RoPE 표 연결) | `aggregator.py:48-64, 144-153, 170-182` | `F` `_build_aggregator` 404-413, `_aggregator` 727-737 | 고쳐 씀 | `aa_order`·`agg.rope`·`position_getter` assert 삭제, 집계기 RoPE 표(접두 17) 연결, P 상수. 블록 코드는 R5와 공유 | 0.5-1 |
| R15 | 프레임 간 전역 블록 19개(RoPE 없음, QK norm, mask_k_bias) | `aggregator.py:65-81, 196-199` | `F` `_aggregator` 738-742 | 고쳐 씀 | `global_blocks` → `inter_frame_blocks`, `rope=None`(VGGT-1B 전역 블록에는 RoPE가 있었음), `_block_params(rope=False)`. (S, 693, C) ↔ (1, S·693, C) reshape는 그대로 | 0.5-1 |
| R16 | 프레임 간 레지스터 블록 5개(인덱스 2, 6, 9, 14, 20): 프레임마다 앞 17 토큰을 모아 (B, S·17, C)로 블록 실행, 패치 토큰은 통과, 원래 자리로 되돌림 | `aggregator.py:91-95, 204-233` | 없음(블록 본체만 `F` `_block` 재사용) | 새로 씀 | 모으기: `slice(x, [0,0,0], [S,17,C], pad_value=0)` → `_reshape((1, S·17, C))`. 블록 실행(rope=None). 되돌리기: `_reshape((S, 17, C))` → `concat([reg, slice(x, [0,17,0], [S,693,C])], dim=1)`. 우회는 시작이 타일 경계 밖인 `[17:]` slice와 concat 축이 패딩된 concat에서만 일어나고, 모으기 slice는 시작이 0이라 우회하지 않음(`slice.cpp` 244-250, 검증 뒤 고침). 우회 경로가 느리거나 트레이스에서 문제가 되면, tt-vggt가 기기에서 검증한 0/1 gather matmul 방식(hi/lo 분할, 첫 피연산자를 배치만큼 복제)으로 `x * mask + Scatter @ reg`. 또는 프레임당 특수 토큰을 32행으로 채우고 빈 15행을 어텐션에서 가리는 배치(추론, 미검증). `_aggregator`에 분기 추가. **T-5 측정(eager, `device/t5_results.md` 3·5절)**: 블록 본체(블록 2, S·17토큰)는 tt-vggt `_block`·`_attention`을 고치지 않고 돌아 PCC 0.99999985~0.99999988, eager 1.29~1.60 ms, 디바이스 커널 합 0.30~0.40 ms. 모으기·블록·되돌리기 전체를 위 형태 그대로 돌려 PCC 0.99999991~0.99999992, 패치 676행 비트 동일, eager 1.75~2.01 ms(S=1~4), 커널 합 0.53~0.86 ms. 모으기 slice는 Slice + FillPad만, `[17:]` slice는 ttnn 안에서 untilize → slice → tilize로 TILE을 돌려주고, concat은 untilize → concat → tilize를 탐. 모두 디바이스 프로그램이고 멈춤 0회. 트레이스 캡처 안에서는 확인하지 않음 | 3-6 (검증자 판단 6-12) |
| R17 | 캐시 층 결합((4, 11, 17, 23), frame 출력 ‖ inter-frame 출력 → dim 2048) | `aggregator.py:86, 163-166` | `F` `_aggregator` 743-744(`ttnn.concat([f, g], dim=-1)`) | 그대로 씀 | 네 층 모두 전역 블록 층이라 레지스터 분기와 겹치지 않음 | 0 |

### 2.3 카메라 헤드

| # | VGGT-Ω 블록 | VGGT-Ω 소스 | tt-vggt 대응 | 평가 | 바꿀 것 | 시간(h) |
| --- | --- | --- | --- | --- | --- | --- |
| R18 | 카메라 헤드 본체: 마지막 층의 프레임당 17 토큰 → token_norm(LN 2048) → (B, S·17, 2048) → SelfAttentionBlock 4개(16헤드, Dh 128, QK norm 없음, RoPE 없음, mask_k_bias, LayerScale) → 카메라 토큰 → trunk_norm → Linear 2048→1024 → GELU → Linear 1024→9 | `heads/camera_head.py:17-73` | `F` `_build_camera` 415-447, `_camera_tokens` 752-755, `_camera_device` 757-815 | 고쳐 씀 | adaLN 변조, 반복 4회, embed_pose 삭제. slice 1행 → 17행, `_reshape((1, S·17, 2048))`. trunk 4블록은 `_block` 그대로(Dh 128이라 스케일 곱을 남기는 기존 경로). 뒤에 `_reshape((S, 17, 2048))` + 0번 행 slice, trunk_norm, pb1/pb2(9→32 패딩) 재사용. `camera_and_register_tokens` 출력용 (S, 17, 2048) slice와 읽기 추가 | 2-4 |
| R19 | 카메라 출력 활성화(병진 3·쿼터니언 4는 그대로, fov 2 = relu(x) + 0.01) | `heads/camera_head.py:76-80` | `F` `_finish` 1203-1210(`activate_pose`) | 고쳐 씀 | 호스트 torch 몇 줄로 교체 | 0.25 |

### 2.4 조밀 헤드

416 기준 해상도는 1×1 투영 뒤 26, resize 뒤 104 / 52 / 26 / 13, 융합 뒤 104, 픽셀 셔플 뒤 416입니다.

| # | VGGT-Ω 블록 | VGGT-Ω 소스 | tt-vggt 대응 | 평가 | 바꿀 것 | 시간(h) |
| --- | --- | --- | --- | --- | --- | --- |
| R20 | 전처리: 패치 토큰 추출 → LayerNorm(2048, eps 1e-5) → 1×1 conv 4개(256, 512, 1024, 1024) → pos_embed(ratio 0.1) | `heads/dense_head.py:41-45, 120-134, 160-167`, `heads/utils.py:10-108` | `F` `_build_dpt` 449-490, `_dpt_prelude` 1001-1043, `T` `patch_gather_matrix` 293-300, `dpt_pos_embed_tokens` 415-418 | 고쳐 씀 | 헤드 2개(depth_head, point_head) → 1개(dense_head). gather 행렬 (676, 693)(접두 17), pos_embed 격자 26·이미지 416, `ft.GRID`·`ft.N_PATCHES` 교체 | 1-1.5 |
| R21 | resize: ConvTranspose2d k=s=4(256ch, 26→104) | `heads/dense_head.py:48, 196-203` | `F` `_dpt_prelude` 1044-1050 → `_conv(transpose=True)` 818-842. `V` 924-943 | 그대로 씀 | 출력 크기 `layer["hw"]`가 GRID에서 계산되므로 G1에서 처리 | 0 |
| R22 | resize: ConvTranspose2d k=s=2(512ch, 26→52) | `heads/dense_head.py:49, 196-203` | 같음 | 그대로 씀 | 같음 | 0 |
| R23 | resize: Identity(1024ch, 26) | `heads/dense_head.py:50, 184-185` | `F` `_dpt_prelude` 1039-1043 | 그대로 씀 | 없음 | 0 |
| R24 | resize: stride-2 conv 3×3 pad 1(1024ch, 26→13) | `heads/dense_head.py:51, 187-194` | `F` `_conv` 818-842. `V` 944-964 | 그대로 씀 | 없음 | 0 |
| R25 | 3×3 conv layer1~4_rn(→256, bias 없음) | `heads/dense_head.py:55, 172-175, 230-236` | `F` `_dpt_head` 1057-1061 | 그대로 씀 | 없음 | 0 |
| R26 | ResidualConvUnit(ReLU → 3×3 → ReLU → 3×3 → + x) | `heads/dense_head.py:222-227`(`ReLU(inplace=False)`), `239-251` | `F` `_resconv` 985-999 | 고쳐 씀 | tt-vggt는 VGGT-1B의 `ReLU(inplace=True)` 때문에 `conv2(...) + relu(x)`를 더함(989·997줄). Ω는 `inplace=False`라 `conv2(...) + x`. 한 줄이지만 놓치면 PCC가 틀어질 것(추론, 측정하지 않음) | 0.5 |
| R27 | 융합 블록 4개(refinenet4는 resConfUnit1 없음) + `bilinear, align_corners=True` 보간 + out_conv 1×1 | `heads/dense_head.py:57-60, 169-180, 254-272, 275-308` | `F` `_dpt_head` 1062-1085, `_upsample` 855-891, `_upsample_exact` 920-933, `_interp_pass_exact` 893-918, `T` `interp_gather_tables` 324-350 | 고쳐 씀 | 보간은 13→26, 26→52, 52→104 세 번(`T` 53 `DPT_UPSAMPLES` 교체). refinenet1은 목표 크기가 입력과 같아 `custom_interpolate`가 입력을 그대로 돌려줌(`dense_head.py:290-291`) → `_dpt_head`의 `sizes[1] = (h1, 2·h1)`을 `(h1, h1)`로 하고 보간을 건너뜀. 보간은 `ttnn.upsample`로는 못 하므로(3절) tt-vggt의 gather matmul 방식 그대로. 13·26·52 입력 모양의 gather matmul은 기기에서 돌려 보지 않음 | 1-2 (검증자 판단 2-4) |
| R28 | 융합 결과에 pos_embed(104×104×256, ratio 0.1) | `heads/dense_head.py:139` | `F` 546-547(`pe_full`), `_upsample_tail` 935-948 | 고쳐 씀 | tt-vggt는 296→518 보간 꼬리에서 (1, Ho, Wo·C) 배치로 더함. Ω는 보간 없이 flat (1, 1, 104², 256)에 더하므로 표 배치만 바꿔 `ttnn.add` 한 번 | 0.5 |
| R29 | 출력 conv: proj, proj_conf 각각 1×1 256→16(= final_shuffle_factor² = 4²) | `heads/dense_head.py:40, 62-70, 141, 145, 206-207` | 직접 대응 없음(VGGT-1B는 output_conv1 3×3 + 296→518 보간 + output_conv2 3×3·ReLU·1×1, `F` 1086-1098). 1×1을 linear로 도는 코드는 refinenet out_conv(1083-1084)에 있음 | 고쳐 씀 | output_conv1, 518 보간, output_conv2 삭제. 두 1×1의 가중치를 이어 붙여 `ttnn.linear` 256→32 한 번(HiFi4, fp32 출력) | 0.5-1 |
| R30 | `F.pixel_shuffle(4)` ×2(16ch → 1ch, 104² → 416²) | `heads/dense_head.py:142, 146` | 없음 | 새로 씀 | ttnn op 없음(3절). (가) 호스트: 읽어온 (1, 1, 104², 32)를 `_finish`에서 torch로 셔플(정확함, 프레임당 fp32 1.4 MB 읽기). (나) 디바이스: reshape (104, 104, 4, 4) → permute (0, 2, 1, 3) → reshape (416, 416)을 채널 묶음마다. (다) 추론, 미검증: proj를 ConvTranspose2d(256→2, k=s=4, bias 없음, 가중치 재배치)로 바꾸고 4×4 주기 bias 표를 더하면 1×1 conv + 픽셀 셔플과 수식이 같음. tt-vggt가 이미 쓰는 convT 경로로 R29와 R30을 한 op로. **T-5 측정(`device/t5_results.md` 4절)**: (나)의 생각을 채널 마지막 배치 `(1, 1, S·104², 16)` TILE에서 시작해 to_layout(ROW_MAJOR) → reshape (S, 104, 104, 4, 4) → 5차원 permute (0, 1, 3, 2, 4) → reshape (S, 416, 416)으로 돌렸고, fp32·bf16 모두 기기에서 비트 정확(fp32 최대 차이 0), eager fp32 0.476 ms(S=1)·1.793 ms(S=4), 최대 110코어. 위의 4차원 형태는 5차원이 통과해 돌리지 않음 | (가) 0.5-1, (나) 2-4 |
| R31 | 출력 활성화: depth = exp, conf = 1 + exp, permute(0, 2, 3, 1) | `heads/dense_head.py:143-153` | `F` `_finish` 1211-1220(`activate_head`) | 고쳐 씀 | 호스트 torch 식으로 교체(R30 (가)와 같은 곳) | 0.25-0.5 |

### 2.5 공통

| # | 항목 | VGGT-Ω 소스 | tt-vggt 대응 | 평가 | 바꿀 것 | 시간(h) |
| --- | --- | --- | --- | --- | --- | --- |
| G1 | 상수 매개변수화 | — | `T` 31-53과 사용처(`F` 199-201, 479-486, 526-547, 556, 1013, 1033, 1040-1047, 1086-1096, 1173-1178, 1215-1217 등) | 고쳐 씀 | 518 / 14 / 37 / 5 / 1374 / DPT_UPSAMPLES → 416 / 16 / 26 / {5, 17} / {681, 693} / 새 보간 표. P가 백본과 집계기 두 값으로 갈라짐 | 1-2 |
| G2 | 모델 로드, 모듈 이름, 출력 키 | `models/vggt_omega.py:17-84` | `V` `_get_model` 76-83, `_ensure_installed` 1342-1364, `F` `__init__` 168-214, `_graph` 1129-1156, `_finish` 1198-1222 | 고쳐 씀 | `VGGTOmega` + 체크포인트 로드, `dense_head`, `inter_frame_blocks`, `camera_head.trunk`. 출력 키 `pose_enc`, `depth`, `depth_conf`, `camera_and_register_tokens`, `images` | 1-1.5 |
| G3 | 트레이스 캡처·재생, S별 예열, 노브 | — | `F` `FusedConfig` 87-160, 1224-1345 | 그대로 씀 | 없음. 다만 `trace_region_bytes`·`l1_small_bytes` 기본값(`T` 91-113)은 VGGT-1B 기준이라 Ω의 레지스터 경로와 새 conv 모양에서 그대로 충분한지는 확인하지 않음(추론, 검증 뒤 추가) | 0 |

`text_alignment_head`(`heads/text_alignment_head.py`)는 기본값 `enable_alignment=False`(`models/vggt_omega.py:26, 37`)라 표에 넣지 않았습니다.

## 3. 필요한 ttnn op가 고정 커밋에 있는지

`hasattr` 결과는 2026-12-06에 `source ~/tt-vggt/env.sh` 뒤 `import ttnn`만 해서 얻었습니다(디바이스 열지 않음). 있음: `upsample`, `conv_transpose2d`, `conv2d`, `layer_norm`, `permute`, `reshape`, `concat`, `slice`, `pad`, `neg`, `multiply`, `exp`, `fold`, `gelu`, `softmax`, `repeat`, `transpose`, `grid_sample`, `fill_implicit_tile_padding`, `experimental.rotary_embedding`, `experimental.rotary_embedding_hf`, `experimental.rotary_embedding_llama`, `experimental.rotate_half`, `experimental.nlp_create_qkv_heads`, `experimental.nlp_concat_heads`, `experimental.slice_write`, `transformer.scaled_dot_product_attention`. 없음: `pixel_shuffle`, `pixel_unshuffle`, `interpolate`, `experimental.pixel_shuffle`.

| op | 쓰는 행 | 있나 | 근거 | tt-vggt에서 |
| --- | --- | --- | --- | --- |
| RoPE 적용(sin·cos 곱 + rotate-half) | R4 | 있음 | `experimental/transformer/rotary_embedding/rotary_embedding_nanobind.cpp:18-45`. head_dim 규칙 `device/rotary_embedding_device_operation.cpp:36-39`(32이거나 64의 배수, 64는 통과). cos/sin은 `[1, 1, ≥N, Dh]`(같은 파일 52-58). HF식 rotate-half(`device/kernels/compute/rotary_embedding_single_tile.cpp:7-8, 92-99`). 대안: `rotary_embedding_hf`(`rotary_embedding_hf/rotary_embedding_hf_nanobind.cpp:20-33`, 같은 head_dim 규칙), `rotate_half`(`rotate_half/rotate_half_nanobind.cpp:20-32`), slice·neg·concat·multiply·add 분해형(모두 있음) | `F` 642-643이 기본 경로, `V` 231-251이 분해형. 출력 행이 32 배수로 패딩돼 돌아오는 문제는 `_unpad_rows`로 해결돼 있음(DEVICE_VALIDATION.md 결과 표 1행) |
| QK norm | R10 | 있음 | 소스는 RMSNorm이 아니라 `nn.LayerNorm(head_dim=64, eps=1e-5)`, affine, 헤드 간 공유(`layers/attention.py:71-73`), 헤드 분리 뒤·RoPE 앞(132-136). ttnn 대응은 `ttnn.layer_norm`을 (B, H, N, 64)에 (1, 1, 1, 64) 가중치로 | `F` 636-637, `V` 393-402 |
| LayerScale | R11 | 있음 | `ttnn.multiply`, (1, 1, C) 브로드캐스트 | `F` 685, 702 |
| ConvTranspose2d k=s=4, k=s=2 | R21, R22 | 있음 | `conv/conv_transpose2d/conv_transpose2d_nanobind.cpp:87` | `F` 833-834·1047-1048, `V` 930-943. VGGT-1B 헤드에도 같은 두 층이 있어 37×37 입력으로 기기에서 돌았음(DEVICE_VALIDATION.md 결과 표 5행 "device resize convs neutral") |
| stride-2 conv | R24 | 있음 | `conv/conv2d/conv2d_nanobind.cpp:154`, `stride` 인자 | `V` 950-964, `F` `_conv` |
| pixel_shuffle | R30 | **없음** | `hasattr(ttnn, 'pixel_shuffle')`, `hasattr(ttnn.experimental, 'pixel_shuffle')` 모두 False. 대체는 `ttnn.reshape` + `ttnn.permute`. permute에는 4차원 경로(`data_movement/permute/permute.cpp:85-`)와 5차원 이상 일반 경로(`permute.cpp:72-83`)가 있음. 필요한 (104, 104, 4, 4) → (0, 2, 1, 3)은 4차원이라 범위 안. 마지막 차원이 4(fp32 16바이트)라 ROW_MAJOR 페이지가 작고, TILE이면 (4, 4)가 32×32로 패딩됨. T-5에서 실행 중에 없음을 다시 확인했고, ROW_MAJOR reshape + 5차원 permute (0, 1, 3, 2, 4) + reshape가 기기에서 비트 정확하게 돌았음(fp32 S=1 0.476 ms, S=4 1.793 ms, `device/t5_results.md` 4절) | 없음 |
| 쌍선형 `align_corners=True` | R27 | 직접은 **없음** | `ttnn.upsample`(`pool/upsample/upsample_nanobind.cpp:25-77`): 모드는 nearest/bilinear, `align_corners` 인자 없음. bilinear는 정수 배율·BF16·HEIGHT_SHARDED만(`pool/upsample/device/upsample_device_operation.cpp:56-68`). 원본 좌표가 half-pixel(`pool/upsample/device/upsample_bilinear_program_factory_multicore.cpp:192-196`, `0.5/scale + 0.5`)이라 align_corners=False 의미. 13→26처럼 정수 배율이어도 값이 다름. `ttnn.grid_sample`에는 `align_corners` 인자가 있음(`pool/grid_sample/grid_sample_nanobind.cpp:142-144`, `grid_sample_prepare_grid.cpp:47-57`, 입력 BF16/FP32 ROW_MAJOR, `device/grid_sample_device_operation.cpp:92-104`). tt-vggt는 쓰지 않았고 정밀도·속도는 미확인 | 레거시는 호스트 `F.interpolate` 왕복(`V` 748-756). fused는 B6: 0/1 bf16 gather matmul을 bf16 hi/lo 분할에 두 번씩 + fp32 가중치(`T` 324-350, `F` 893-933), 기본값 `exact`. 원래의 첫 피연산자 배치 브로드캐스트 형태(`bcast`)는 p150a를 멈춤(DEVICE_VALIDATION.md 결과 표 2행) |
| SDPA | R12 | 있음 | `transformer/sdpa/sdpa_nanobind.cpp:335`. 검증 조건: Q/K/V는 BF16/BF8_B/BF4_B만(`transformer/sdpa/device/sdpa_device_operation.cpp:39-43`), chunk 크기 32 배수(106-118), batch·heads·head_dim 패딩 불가(47-53). 시퀀스 길이 상한은 없음 | **기본은 SDPA가 아님**: fp32 Q·Kᵀ matmul + fp32 softmax + matmul(`F` 654-671). SDPA는 `VGGT_FUSED_ATTN=sdpa` 노브(`F` 191-195, 646-653, q 128 / k 256 chunk). 실영상 게이트에서 depth_conf가 평균 0.0011, 최악 0.0027 떨어져 기본에서 빠짐(DEVICE_VALIDATION.md 393·422줄). 속도는 S=4에서 980 ms 대 기본 2759 ms. 이 두 수치는 **VGGT-1B, 518×518, DPT 헤드 2개 포함 전체 순전파**의 값이고(DEVICE_VALIDATION.md 393줄) VGGT-Ω에서 잰 것이 아님 |
| 토큰 4000 기준의 출처 | R12 | — | `V` 434-441: `_LARGE_SOFTMAX_N = 4000`, 주석 "ttnn.softmax(fp32, ...) hangs at N ≥ ~4100 (observed at N=4122, N=5496)". 근원은 TODO.md의 BF0(51e97e7의 18-58줄): S=3 전역 어텐션(3 × 1374 = 4122)에서 fp32 `ttnn.softmax`가 멈췄고, 고친 방법이 7-op 분해임. fused 경로는 `FusedConfig.large_softmax_n`(`F` 141-143, 기본 4000)과 `_softmax_rows`(`F` 597-623)로 이어받음. **matmul 어텐션 경로에만 있는 기준이고 SDPA 경로에는 없습니다.** 원인은 소스에서 찾지 못했습니다. softmax 팩토리의 L1 추정식(`normalization/softmax/device/softmax_program_factory_attention_optimized.cpp:136-152`, Blackhole L1 1536 KiB는 `tt_metal/hw/inc/internal/tt-1xx/blackhole/dev_mem_map.h:33`)으로 계산하면 N=4122 fp32는 작은 커널, N=5496은 큰 커널이 되는데 둘 다 멈췄으므로 작은/큰 커널 전환으로는 설명되지 않습니다(추론) | 같은 트리에서 `softmax_in_place`·`scale_mask_softmax_in_place`는 N=4122에서 멈추지 않음(DEVICE_VALIDATION.md 376-377줄). Ω는 416·S ≤ 4에서 최대 2772라 이 기준에 안 걸림 |
| mask_k_bias | R9 | op 불필요 | 학습·추론 모두 bias에 저장된 마스크를 곱할 뿐(`layers/attention.py:36-48`). 업로드 전에 `bias * bias_mask`로 접으면 됨. `bias_mask`는 persistent 버퍼로 체크포인트에 들어 있고, 집계기 72블록에서 전부 0, 카메라 trunk 4블록에서 [1, 0, 1]임(T-2 확인, `ref/t2_shapes.log` 8-11줄. 검증 뒤 고침: 처음에는 'K 부분을 0으로'라고 적었음) | `F` 368-371에 곱 하나 추가. 집계기는 결과가 0이라 bias 없는 matmul |
| 17행 모으기·되돌리기용 slice / concat / pad | R8, R16 | 있음(우회 경로) | `ttnn.slice`: TILE 입력의 **시작(begin)**이 타일 경계 밖일 때만 ROW_MAJOR로 바꿔 처리하고 끝은 상관없음(`data_movement/slice/slice.cpp:244-250` 조건, 247-328 처리). 그래서 모으기 slice `[0:17]`은 우회하지 않고, 되돌리기의 `[17:693]`만 우회함. `ttnn.concat`: concat 축에 타일 패딩이 있으면 untilize → concat → retilize(`data_movement/concat/concat.cpp:93-128`). `ttnn.pad`: TILE에서는 앞쪽 패딩 불가, 목표 높이가 타일 배수여야 함(`data_movement/pad/pad.cpp:283-293, 356-358`). `ttnn.experimental.slice_write`: BF16·ROW_MAJOR·4차원만(`experimental/slice_write/slice_write_nanobind.cpp:20-31`)이라 fp32 잔차에는 부적합. **T-5 측정**: `[0:17]` slice는 Slice + FillPad 프로그램만, `[17:693]` slice는 ttnn 안에서 untilize → slice → tilize로 돌아 TILE을 돌려줌, concat은 untilize → concat → tilize. 모두 디바이스 프로그램(`device/t5_results.md` 5.3절) | 시작이 타일 경계 밖인 slice가 tt-vggt에 하나 있음(검증 뒤 고침): `F` 1013(`VGGT_FUSED_PRELUDE=fp32`)과 1033(`VGGT_FUSED_GATHER=slice`)이 fp32 TILE 텐서를 행 5부터 `ttnn.slice(..., pad_value=0.0)`로 자름. 기기 실행 기록은 PRELUDE=fp32 쪽에 있음(DEVICE_VALIDATION.md 397줄, eager 0.9916 / 374 ms). GATHER=slice는 가짜 ttnn 드라이런 기록만 있음(같은 문서 84줄). 둘 다 기본 경로는 아님. 타일 경계 밖 행을 다시 끼우는 concat은 tt-vggt에 없음. 조립은 같은 행 수의 mask + add였고, 카메라 토큰 slice는 시작이 정렬돼 있었음 |
| 패치 conv를 기기에서(선택) | R2 | 있음 | `data_movement/fold/fold_nanobind.cpp:40` | 쓰지 않음(호스트에서 처리) |

## 4. 요약

### 4.1 평가별 개수와 시간

| 평가 | 행 수 | 행 | 시간 합계(h) |
| --- | --- | --- | --- |
| 그대로 씀 | 15 | R1, R4, R6, R7, R10, R11, R12, R13, R17, R21, R22, R23, R24, R25, G3 | 0 |
| 고쳐 씀 | 17 | R2, R3, R5, R8, R9, R14, R15, R18, R19, R20, R26, R27, R28, R29, R31, G1, G2 | 14.75-25.25 |
| 새로 씀 | 2 | R16(레지스터 어텐션), R30(픽셀 셔플) | 3.5-7(셔플을 호스트로), 5-10(셔플을 기기로) |

표에 넣지 않은 통합 작업(모델 전체 PCC를 S=1~4에서 0.99 위로 맞추기, 트레이스 캡처, 메모리 확인, 실영상 확인)은 8~16시간으로 봅니다(추론). 근거는 tt-vggt fused 경로가 기기에서 처음 돌 때 하드웨어에 막힌 6건(DEVICE_VALIDATION.md 결과 표)이 VGGT-Ω에서는 대부분 이미 풀린 상태로 넘어온다는 점입니다. 다만 R27의 작은 모양(13→26 등) gather matmul은 그 6건 가운데 2행(첫 피연산자 배치 1 matmul이 멈춤)과 같은 부류의 위험을 새 모양으로 다시 만나므로, '풀려 있다'가 모양마다 보장되는 것은 아닙니다(검증 뒤 추가). 이를 더하면 포트 전체는 약 26~48시간(셔플을 호스트로 둘 때)입니다. 셔플을 기기로 두면 약 27.75~51.25시간입니다.

검증자의 판단(검증 보고 8절, 측정 근거 없음): R16 6~12 h, R27 2~4 h, R5 3~5 h, 통합 12~24 h가 현실적이라고 봤습니다. 원래 추정은 고치지 않고 두며, 이 네 값을 바꿔 넣은 합계(약 35~66 h)는 `REPORT.md`에서 계산합니다. 검증자는 기기 PCC가 0.99 아래일 때 원인을 가르는 시간(블록별 골든 주입)이 어느 행에도 없고 통합 시간에 들어 있다고 읽어야 한다는 점도 지적했습니다.

추정의 전제:

- tt-vggt fused 경로를 바탕으로 하고, 정밀도 정책(bf16 가중치, fp32 잔차·점수·softmax, DPT HiFi4)과 S별 트레이스 구조를 그대로 가져갑니다.
- 해상도는 416×416, S = 1~4입니다. 512 체크포인트나 624×416이면 S=4의 전역 토큰이 4000을 넘어(512: 4×(1024+17) = 4164, 624×416: 4124) softmax 분해 경로가 켜집니다. 코드는 이미 있으므로 시간은 늘지 않지만 속도는 떨어집니다.
- 패치 conv는 tt-vggt처럼 호스트에 둡니다.
- 최적화(SDPA 채택, 그리드·matmul 설정)는 넣지 않았습니다.

### 4.2 가장 불확실한 추정

1. **R16 레지스터 어텐션(3~6h, 검증자 판단 6~12h)**: tt-vggt가 기본 경로에서 쓰지 않은 패턴입니다(시작이 행 5인 slice는 `VGGT_FUSED_PRELUDE=fp32` 설정에서 보드에서 돈 기록이 있지만, 잘라 낸 행을 다시 끼우는 concat은 없습니다). fp32 잔차에서 타일 경계 밖 17행을 잘라 모으고 다시 끼우는 일을 트레이스 안에서 해야 하고, ttnn은 그 가운데 `[17:]` slice와 concat을 ROW_MAJOR 우회 경로로 처리합니다. 우회 경로의 패딩 행 처리, 트레이스 안전성, 비용을 재 본 적이 없습니다. tt-vggt 기록에서 비슷한 데이터 이동 op(배치 브로드캐스트 matmul, `reshape_tiled`의 패딩 미채움)가 멈춤이나 NaN을 낸 일이 있어 폭을 넓게 잡았습니다.
   - T-5 결과(검증 뒤 추가, `device/t5_results.md` 5절): eager에서는 이 형태가 그대로 돌았습니다. 패딩 행 처리는 출력이 비트 동일(패치 676행)해 문제가 없었고, 비용은 모으기·되돌리기 커널 합 0.23~0.45 ms(S=1~4)였습니다. 남은 것은 트레이스 안전성뿐입니다.
2. **R8 토큰 조립(2~4h)**: 같은 이유입니다. 한 번만 돌지만 행 수가 바뀌는 첫 지점입니다.
3. **R30 기기 픽셀 셔플(2~4h)**: 마지막 차원 4짜리 permute의 속도와 정렬 조건을 모릅니다. 호스트로 두면 0.5~1시간이고 불확실성이 거의 없습니다.
   - T-5 결과(검증 뒤 추가): 5차원 permute 형태가 fp32·bf16 모두 기기에서 비트 정확하게 돌았고, fp32 S=1 0.476 ms, S=4 1.793 ms(eager)였습니다. 정렬 조건에 걸리지 않았습니다.
4. **통합 8~16h**: 정밀도 게이트는 기기 실행 전에는 알 수 없습니다. 기준 모델은 집계기를 bf16 autocast로, RoPE를 fp32로 돌리고 tt-vggt는 bf16 RoPE 표를 씁니다. 다만 VGGT-1B에서 비슷한 조건이 통과했고(Ω에서도 통과한다는 것은 추론. Ω 백본 표는 bf16 반올림 `periods`에서 나오고 각도 범위가 다름), Ω 헤드에는 tt-vggt에서 정밀도를 가장 많이 깎던 518² output_conv2와 296→518 보간이 없습니다.

### 4.3 포트가 가장 먼저 막힐 곳

**레지스터 어텐션 블록의 토큰 되돌려 넣기**(`aggregator.py:216-233`, R16)입니다. tt-vggt가 VGGT-1B에서 피할 수 있었던 "타일 경계(32행)에 맞지 않는 행 묶음을 fp32 잔차에서 잘라 내고 다시 끼우는" 연산이 VGGT-Ω에서는 17행 단위로 생기고, 이것이 트레이스 안에서 다섯 번 돕니다. ttnn에 op는 있고, 그 가운데 시작이 타일 경계 밖인 `[17:]` slice와 concat 축이 패딩된 concat이 ROW_MAJOR 우회 경로라 첫 기기 실행에서 모양·패딩·속도 문제가 날 가능성이 가장 크다고 봤습니다(모으기 slice `[0:17]`은 시작이 0이라 우회하지 않음, 검증 뒤 고침). 같은 문제는 실행 순서로는 먼저 오는 R8(681행 → 693행 조립)에도 있으므로, 둘을 같은 해법으로 함께 풀어야 합니다. 막혔을 때의 후퇴로는 tt-vggt가 기기에서 검증한 0/1 gather matmul(hi/lo 분할) 방식이 있습니다. T-5 1번(인덱스 2 레지스터 블록)이 바로 이 지점을 봅니다.

T-5 결과(검증 뒤 추가, `device/t5_results.md` 5절): eager에서는 모양·패딩·속도 문제가 나지 않았습니다. 그대로 쓴 slice → `_reshape` → `_block` → `_reshape` → concat이 거부 없이 디바이스에서 돌았고, PCC 0.99999991~0.99999992, 패치 676행 비트 동일, eager 1.75~2.01 ms, 멈춤 0회였습니다. 그래서 이 지점의 남은 위험은 **트레이스 캡처 안에서의 동작**으로 좁혀집니다. 같은 패턴이 R8(681행 → 693행)에도 있다는 점은 그대로입니다.

## 5. CONTEXT.md 4절과 다른 곳

4.2 표와 4.3을 소스와 대조한 결과입니다. 체크포인트 대조는 T-2가 따로 합니다.

1. **패치 임베드 행(불완전)**: 값은 맞습니다. 빠진 것은 cls 토큰 1개(백본 프레임당 토큰 1 + 4 + 676 = 681), 백본 블록에도 `mask_k_bias=True`(`aggregator.py:256`), 백본 블록에는 **QK norm이 없음**(`layers/vision_transformer.py:150-164`가 `use_qk_norm`을 넘기지 않아 기본값 False), LayerNorm eps 1e-5(`norm_layer="layernormbf16"`, `vision_transformer.py:36`), 최종 norm 뒤 패치 토큰만 쓰고 cls·storage는 버림(`aggregator.py:128-130`)입니다. RoPE는 백본 24블록마다 접두 5행을 건너뛰고 적용됩니다.
2. **프레임당 토큰 행(불완전)**: 맞습니다. 카메라·레지스터 토큰이 프레임 0용과 나머지용 두 벌(`(1, 2, 1, C)`, `(1, 2, 16, C)`, `aggregator.py:87-88`)이라는 점이 빠졌습니다.
3. **프레임 블록 행(불완전)**: 맞습니다. RoPE는 패치 토큰에만(접두 17 건너뜀, `layers/attention.py:92-100`), QK norm은 head_dim 64에 대한 LayerNorm(eps 1e-5, affine)이고 RoPE보다 먼저(`attention.py:132-136`), LayerScale(init 1e-5)이 있다는 점이 빠졌습니다. 집계기는 백본과 별도의 `rope_embed`를 가집니다(`aggregator.py:40-46`).
4. **프레임 간 블록 행(불완전)**: 맞습니다. 이 블록들에도 QK norm과 mask_k_bias가 켜져 있다는 점(`aggregator.py:65-81`)이 빠졌습니다.
5. **조밀 헤드 행(틀린 곳과 빠진 곳)**:
   - 투영 앞 LayerNorm(2048, eps 1e-5)이 빠졌습니다(`dense_head.py:41, 131`).
   - pos_embed(ratio 0.1)를 투영 뒤와 융합 결과, 두 곳에서 모두 다섯 번(투영 4개 각각 + 융합 1) 더하는 것이 빠졌습니다(`dense_head.py:134, 139`, `arch_table.md` 1.3절. 검증 뒤 고침: 처음에는 '두 번'이라고 적었음).
   - "융합 블록 4개(`bilinear, align_corners=True` 보간 포함)": 실제 보간은 **3번**입니다. refinenet1은 목표 크기가 입력과 같아 보간이 일어나지 않습니다(`dense_head.py:180, 290-291`). 416에서 13→26, 26→52, 52→104입니다.
   - "→ 1×1 conv → `F.pixel_shuffle`": 1×1 conv와 픽셀 셔플이 **두 벌**입니다(깊이용 `proj`, 신뢰도용 `proj_conf`, 각 256→16, `dense_head.py:62-69, 141-147`). `final_shuffle_factor = patch_size // 4 = 4`(`dense_head.py:40`)입니다.
   - 출력 활성화(depth = exp, conf = 1 + exp, `dense_head.py:149-150`)가 빠졌습니다.
   - 융합 블록의 ReLU가 `inplace=False`(`dense_head.py:225`)라 VGGT-1B(`inplace=True`)와 잔차 의미가 다릅니다.
6. **카메라 헤드 행(불완전)**: "SelfAttentionBlock(heads 16)"은 **4개**입니다(`camera_head.py:22-37`, dim 2048, head_dim 128, QK norm 없음, RoPE 없음, mask_k_bias, LayerScale). 입력은 카메라 토큰만이 아니라 프레임당 카메라 + 레지스터 17개를 모든 프레임에 걸쳐 모은 S·17 토큰입니다(`camera_head.py:63-69`). 앞뒤에 token_norm·trunk_norm(LN, eps 1e-5)이 있고, 두 Linear 사이는 GELU, 출력은 fov 2개에만 `relu + 0.01`(`camera_head.py:76-80`)입니다. "반복 정제 없음"은 맞습니다.
7. **출력 행(불완전)**: 맞습니다. eval 모드에서는 `images`도 함께 나옵니다(`models/vggt_omega.py:82-83`).
8. **"VGGT와 달라진 점" 첫 항목(일부 틀림)**: "백본이 DINOv3 계열로 바뀌어 RoPE와 QK norm이 들어왔다"에서 QK norm은 백본이 아니라 집계기 블록에 있고, **VGGT-1B 집계기에도 이미 QK norm과 2D RoPE가 있었습니다**(`~/tt-vggt/vggt_ref/vggt/models/aggregator.py:68-69, 78, 91-92`). tt-vggt는 둘 다 기기에서 돌립니다(`F` 635-645). 실제로 새로 생긴 것은 백본의 RoPE(DINOv2는 학습된 pos_embed), RoPE 좌표·주파수 정의(배치는 tt-vggt B3 결과와 같음), 전역 블록의 RoPE 제거, mask_k_bias, 특수 토큰 수 차이(백본 5 대 집계기 17)입니다. "tt-vggt의 DINOv2 코드를 그대로 쓸 수 없다"는 위치 인코딩과 토큰 수에 대해서만 맞고, 블록 코드(`_block`, `_attention`)는 그대로 씁니다.
9. **"VGGT와 달라진 점" 둘째 항목(불완전)**: 맞습니다. 고해상도 보간과 함께 output_conv1(3×3)과 output_conv2(3×3 + ReLU + 1×1)도 빠졌고, refinenet1의 ×2 보간도 없어졌습니다. 헤드 끝 해상도는 1/4(104²)입니다.
10. **4.3 토큰 수**: 693, 2772, 1031, 4124는 모두 맞습니다. 빠진 것은 백본 어텐션의 프레임당 토큰이 681이라는 점입니다.
11. **4.3 "4000개를 넘으면 softmax가 분해 경로로 빠져 느려졌다"(부정확)**: 조건은 `N >= 4000`(이상)입니다(`V` 441, `F` 601). 분해의 이유는 느림이 아니라 fp32 `ttnn.softmax`가 N ≥ 약 4100에서 **멈추는** 문제(TODO.md BF0)를 피하기 위한 것이고, 분해 경로가 그 대가로 느립니다. 이 기준은 기본 matmul 어텐션 경로에만 있고 SDPA 경로에는 없습니다. 같은 트리에서 `softmax_in_place` 변형은 N=4122에서 멈추지 않았습니다.
12. **파일 경로(사소함)**: 표의 `layers/...`, `heads/...`는 `vggt_omega/models/layers/`, `vggt_omega/models/heads/`입니다.

## 6. 확인하지 못한 것

- 모든 행의 기기 동작: 디바이스를 열지 않는 단계라서입니다. 특히 N = 681·693에서의 `rotary_embedding`, fp32 TILE 텐서의 타일 경계 밖 slice/concat을 트레이스 안에서 쓰는 것, 픽셀 셔플용 permute, 26·104 격자에서의 conv와 convT입니다.
  - T-5 뒤 갱신: R16의 블록 본체와 모으기·되돌리기 전체, R30의 셔플은 기기에서 기존 op로 돌았고 멈춤이 없었습니다(eager). 남은 미확인은 트레이스 캡처 안에서의 동작, N = 681·693의 `rotary_embedding`, 26·104 격자의 conv·convT, 13·26·52 입력의 보간 gather matmul입니다.
- fp32 softmax가 N ≥ 약 4100에서 멈추는 원인: 소스에서 찾지 못했고, 기록(TODO.md BF0)의 측정값만 있습니다.
- (T-2에서 닫힘, 검증 뒤 고침) 체크포인트의 `bias_mask` 버퍼는 들어 있고 집계기 72블록에서 전부 0입니다. R9의 접기는 `bias * bias_mask`일 때만 맞고, `bias[C:2C] = 0`만 하는 대안은 틀립니다.
- `ttnn.grid_sample`(align_corners=True)를 보간 대안으로 쓸 때의 정밀도와 속도: tt-vggt가 쓴 적이 없고 기기 실행이 필요합니다.
- R30 (다)안(ConvTranspose2d로 1×1 conv + 픽셀 셔플 대체): 수식 대조만 했고, 출력 채널 2의 `conv_transpose2d`가 되는지는 확인하지 않았습니다.

## 수정 이력

검증 보고(`verify_tables.md`, 04:56)와 T-5 결과(`device/t5_results.md`, 04:59)를 받아 2026-12-06 05시대에 고쳤습니다. 원래의 평가와 시간 추정은 바꾸지 않았고, 검증자의 다른 판단은 옆에 '검증자 판단'으로 붙였습니다. 근거는 고친 사람이 소스·로그에서 다시 확인했습니다.

| 위치 | 고친 것 | 이유 |
| --- | --- | --- |
| R9, 3절 mask_k_bias 행, 6절 셋째 항목 | "K 부분만 0으로(또는 `bias[C:2C] = 0`)"를 "`bias * bias_mask`로 접음. 집계기 72블록은 마스크가 전부 0이라 qkv bias 없음, 카메라 trunk만 K만 0"으로 고침. '체크포인트에 들어 있을 것(추론)'을 확인된 사실로 바꿈 | 검증 1.2, 3.7. `ref/t2_shapes.log` 8-11줄. T-5가 bias 없는 qkv로 블록 2를 돌려 PCC 0.9999998 이상 |
| R3, R4 | `_block_params`가 순열을 `rope` 플래그에 묶는다는 주의와 R5 참조를 넣음. R4의 "VGGT-1B 때와 같은 조건"을 추론으로 표시 | 검증 1.1 마지막 문단, 5.4. `ttnn_vggt_fused.py` 366줄 확인 |
| R5 | `head_dim`·LayerScale 수정의 드러나는 방식(오류 대 조용한 누락)과 T-5 확인을 적음. 시간 옆에 검증자 판단 3-5 h | 검증 6절, 8절 |
| R6 | '그대로 씀'이 `_ln32` 한 줄에 한정됨을 적음 | 검증 6절 2번 |
| R8 | 0/1 행렬(693×681) 대안을 추가하고 T-5 결과를 참조 | 검증 6절 표 R8 |
| R10, R11, R13 | R5의 `_block_params` 수정에 의존한다는 것을 적음('그대로 씀 15행'은 이 의존을 가린 숫자) | 검증 6절 1번. T-5 3.1절에서 이 의존을 실제로 겪음 |
| R16 | "둘 다 타일 경계 밖"을 "우회는 `[17:]` slice와 concat뿐"으로 고침. T-5 측정값을 넣음. 시간 옆에 검증자 판단 6-12 h | 검증 3.5. `slice.cpp` 244-250, T-5 프로파일러(`[0:17]` slice는 Slice + FillPad만) |
| R26 | "놓치면 PCC가 틀어짐"을 추론으로 표시 | 검증 5.4 |
| R27 | 새 입력 모양의 gather matmul을 기기에서 안 돌렸다는 점과 검증자 판단 2-4 h | 검증 8절, 5.5 |
| R30, 3절 pixel_shuffle 행 | T-5 측정값(5차원 permute, 비트 정확, 시간)을 넣음 | T-5 4절 |
| G3 | 트레이스 영역·L1_SMALL 기본값이 VGGT-1B 기준이라는 점을 추론으로 적음 | 검증 6절 3번 |
| 3절 SDPA 행 | 980 ms 대 2759 ms가 VGGT-1B 518×518 수치임을 밝힘 | 검증 3.6. DEVICE_VALIDATION.md 393줄 확인 |
| 3절 slice/concat 행 | 우회 조건이 시작(begin)뿐임을 밝힘. "tt-vggt에 타일 경계 밖 slice가 없음"을 고침(`F` 1013, 1033의 행 5 slice) | 검증 3.5. 기기 실행 근거는 PRELUDE=fp32 측정(DEVICE_VALIDATION.md 397줄)이고, 검증 보고가 근거로 든 84줄은 가짜 ttnn 드라이런이라 GATHER=slice의 기기 실행 근거로는 쓰지 않음 |
| 4.1절 | R27 gather matmul의 새 모양 위험, 셔플을 기기로 둘 때의 합계(27.75~51.25 h), 검증자 판단 네 값을 추가 | 검증 5.5, 8절 |
| 4.2절 1·3·4번 | T-5 결과와 '추론' 표시를 넣음 | 검증 5.4, T-5 |
| 4.3절 | "모두 ROW_MAJOR 우회"를 고치고 T-5 결과로 남은 위험(트레이스 안)을 적음 | 검증 3.5, T-5 |
| 5절 5번 | pos_embed를 "두 번"에서 "두 곳에서 다섯 번"으로 고침 | 검증 3.4. `arch_table.md` 1.3절 |
| 6절 첫 항목 | T-5 뒤 남은 미확인 항목으로 갱신 | T-5 |

5절의 행별 판정(맞음·불완전·틀림)은 `arch_table.md` 1절과 기준이 달랐습니다(검증 4.1). 이 문서의 판정은 그대로 두고, 통합 판정은 `REPORT.md` 4절에 적었습니다.
