# VGGT-Ω → p150a 포팅 — 작업 로그

시각은 KST이고 `date`로 읽어 적습니다.
예측은 측정 전에 적고, 측정 뒤에 차이와 이유를 덧붙입니다.
작업 지시는 `port/CONTEX.md`입니다(문서 안에는 `port/CONTEXT.md`로 적혀 있고, 파일 이름은 받은 그대로 두었습니다).
이 파일은 덧붙이기만 합니다. 앞 항목을 고칠 때는 새 항목으로 바로잡습니다.

## 2026-12-06

### 17:21 사전 점검 (보드를 열지 않음)

- `~/tt-vggt`는 `51e97e7`입니다. 미커밋 변경 6개 파일과 추적되지 않는 파일 2개가 있어 읽기만 합니다. 포트의 바탕은 커밋본이고, `git archive 51e97e7`로 뽑은 읽기 전용 사본을 씁니다.
- `~/tt-metal`은 `8b98410e730`입니다.
- 가중치 sha256은 `e900833330eb0e570e10543e6108d0dd704fa7c8dbc32738a645987875298896`입니다.
- vggt-omega는 `~/tt-vggt-omega/vggt-omega`에 `48b23c8`로 있고, `LICENSE`(FAIR Noncommercial Research License v1, 11,720 B)는 그 폴더 바로 아래에 있습니다.
- 3090은 유휴(38 MiB)입니다. `.venv-gpu`의 torch는 2.14.1+cu130, `~/tt-metal/python_env`는 torch 2.11.0+cpu와 pytest 9.0.3입니다.
- `port/BOARD.lock`은 없습니다. P-0은 보드를 열지 않습니다.

### 17:25 P-0 시작과 예측

P-0 예산은 4시간이고 시작은 17:21입니다. 마감은 21:21, 150% 한도는 23:21입니다.

예측(모두 측정 전):

1. **실제 영상 전처리**: 예제 프레임을 3:2로 가운데 자른 뒤 `load_and_preprocess_images(image_resolution=416)`에 넣으면 336×512가 나옵니다. 근거는 `probe/REPORT.md` 8절 1번입니다.
2. **3090 지연시간(336×512, 3회 중 최솟값)**: '출하 그대로' S = 1~4는 63 / 110 / 143 / 187 ms, fp32는 117 / 230 / 341 / 476 ms이고 각각 ±5% 안입니다. 근거는 416×416 측정값(`probe/ref/t4_results.md`)에 프레임당 토큰 비 689/693(-0.6%)을 곱한 것입니다.
3. **목표선(출하 그대로 대 fp32의 PCC, 8경우의 최솟값)**: `pose_enc` 0.99998 이상, `depth` 0.9975~0.9995, `depth_conf` 0.9975~0.9995, `camera_and_register_tokens` 0.99997 이상입니다. 416×416 값과 같은 수준으로 봅니다.
4. **호스트 증명**: 블록 네 종류는 fp32에서 upstream과 PCC 0.999999 이상으로 맞습니다. 토큰 순서 동치는 비트 동일이 아니라 부동소수점 재결합 오차 범위에서 성립합니다(행 순서가 바뀌면 matmul과 softmax의 합산 순서가 바뀜). 값 크기 약 50에 대해 최대 절대오차 1e-3 미만으로 봅니다.
5. **변이 검사**: 다섯 결함 모두 검출됩니다. 신호가 가장 약한 것은 5번(ReLU 잔차)입니다. 3번(qkv bias 마스크)은 집계기 블록에서는 크게 드러나지만, 카메라 trunk에서는 출력값으로 드러나지 않을 것입니다. 마스크가 [1, 0, 1]이라 풀리는 것은 K bias뿐이고, K bias는 한 질의 행의 모든 점수에 같은 값을 더해 softmax에서 상쇄되기 때문입니다. 그래서 3번의 지정 테스트는 집계기 블록이어야 하고, 카메라 trunk는 접힌 bias 값 자체를 비교해야 합니다.
6. **P-0 벽시계 시간**: 2.5시간입니다.

### 17:31 P-0 1번 저장소 뼈대

- `git init -b main`으로 로컬 저장소를 만들었습니다. 원격은 없습니다.
- `LICENSE`는 `vggt-omega/LICENSE`(48b23c8)와 `cmp`로 바이트 동일합니다.
- `third_party/APACHE-2.0.txt`는 apache.org의 `LICENSE-2.0.txt`(11,358 B, sha256 `cfc7749b96f6…bc523d30`)입니다.
- `NOTICE`의 파생 파일 목록은 비어 있고, 파일을 넣을 때마다 한 줄씩 채웁니다.
- `.gitignore`에는 3절의 다섯 항목에 더해 `probe/ref/t5_inputs/`, `port/BOARD.lock`, 파이썬 캐시를 넣었습니다(3절 목록 밖 추가).
- 첫 커밋에는 뼈대 파일과 `port/CONTEX.md`, `port/LOG.md`만 넣습니다. `probe/`와 `vggt-omega/`는 넣지 않습니다(게이트에서 사용자 확인).
- 3절과 다른 점: `~/tt-vggt`의 origin은 `SlaveFact0ry/tt-vggt`입니다(문서와 NOTICE는 `changh95/tt-vggt`로 적음. 커밋 `51e97e7`은 같음). `probe/device/ttv51/`에 tt-vggt 파일 사본(Apache-2.0, 출처 표시 없음)이 있어, `probe/`를 커밋하려면 NOTICE 줄이 필요합니다.
