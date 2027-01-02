# When a Robot Needs to Sense

**Sensor Skillbook · 벤치마크 5.4**

같은 동작을 할 때 로봇은 언제 어떤 감각을 요청해야 할까? 공개 조작 환경에 외부 영상 두 개, 손목 영상, 깊이, 촉각, 열화상, 소리를 연결했다. 시작 상태와 목표를 맞추고 관측을 전달하는 조건을 바꿀 수 있다. 정책 성능 평가는 아직 하지 않았다.

[한국어 프로젝트 페이지](https://jhyeong687.github.io/sensor-skillbook-benchmarks/) · [관련 연구와 설계 근거](benchmark/DESIGN.ko.md) · [실행 키트](https://github.com/jhyeong687/sensor-skillbook-benchmarks/releases/download/v5.4.0/Bench-Kit.zip) · [Blender·GLB 원본](https://github.com/jhyeong687/sensor-skillbook-benchmarks/releases/download/v5.4.0/Sensor-Scenes.zip)

## 왜 LIBERO에서 시작했나요?

탁자 위의 그릇과 서랍 안의 그릇은 같은 접시로 옮깁니다. 목표는 같아도 손에 가리는 시점과 집게가 들어갈 경로는 달라집니다. LIBERO에는 이런 장면의 시작 상태, 시연과 성공 조건이 공개돼 있어 각 장면에서 관측을 받는 방식만 바꿔 볼 수 있습니다.

[두 시연을 나란히 보기](https://jhyeong687.github.io/sensor-skillbook-benchmarks/#selection) · [선정 기준과 원문](WHY_LIBERO.ko.md) · [전체 130개](https://jhyeong687.github.io/sensor-skillbook-benchmarks/catalog.html) · [대표 12개와 위치 대조 3개](https://jhyeong687.github.io/sensor-skillbook-benchmarks/catalog.html?scope=selected)

[![주스 팩을 드는 로봇과 일곱 입력](docs/figures/overview.jpg)](https://jhyeong687.github.io/sensor-skillbook-benchmarks/)

첫 화면은 [주스 팩을 잡은 5.20초](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=R93&geometry=compliant&tick=2600#streams)부터 시작합니다. 이 추가 시연은 두 패드의 접촉을 함께 보여 주기 위해 골랐습니다. 화면에서 관측을 골라 한 동작 뒤 수신하는 배열의 크기를 확인할 수 있습니다. [프로젝트 페이지를 오프라인으로 받기](https://github.com/jhyeong687/sensor-skillbook-benchmarks/releases/download/v5.4.0/Project-Page.zip)

### LIBERO 카메라 해상도

**외부 A·B, 손목 RGB와 손목 깊이는 기본 256×256, 비교용 128×128입니다.** 기존 128×128 시연의 크림치즈 상자(O2)는 외부 B에서 중앙값 기준 총 14픽셀을 차지했습니다. 외부 영상의 세부 정보가 부족하면 손목 영상이나 촉각이 더 유리하게 보일 수 있습니다. 그래서 256으로 직접 그리되 같은 위치와 화각에서 128도 고를 수 있습니다.

[선행 연구와 비교 규칙](benchmark/RESOLUTION.ko.md) · [일곱 입력의 전송량 비교](https://jhyeong687.github.io/sensor-skillbook-benchmarks/#resolution) · [설정 파일](benchmark/benchmark.json)

### 소개 영상과 실제 입력의 차이

기존 LIBERO 기록의 입력 크기는 128×128입니다. 5.4에서는 새 입력 설정과 모의 패킷을 검사했습니다. 새로 시연을 재생하거나 정책을 실행하지 않았습니다.

페이지에서는 저장된 명령을 그대로 재생해 외부 두 시점과 손목의 RGB 영상을 고해상도로 다시 그렸습니다. 첫 화면과 확대 보기에서 로봇이 더 선명하게 보입니다. 이 영상은 로봇에 전달되지 않습니다. [영상별 크기와 검증값](docs/readings/presentation.csv)을 원래 관측 파일과 함께 보관합니다.

| 대상 | 화면에 표시하는 RGB 한 시점 | 시연에서 보존한 값 |
|---|---|---|
| LIBERO | 기본 768 × 768, 비교 영상 640 × 640 또는 768 × 768 | 기존 물리 설정별 동작, 카메라와 프레임 시각 |
| 온도 대조와 가상 실험대 | 896 × 672 | 384 × 288 센서 규격과 원래 깊이 기록 |
| M3L | 640 × 640 | 22 ms 단위의 핀 삽입 동작과 2 ms 촉각 |

기본 시연 27편과 원본·이전 패드 비교 영상 34편에서 각 동작 경계의 상태 기록이 기존 기록과 일치합니다. 기본 27편은 촉각 전체 배열의 일치도 확인했습니다. 깊이는 기존 색상 영상을 같은 위치에 확대해 표시하고 소리는 오디오 트랙을 그대로 복사했습니다. 원래 해상도의 영상은 `docs/media/replay`와 `docs/media/sync`에 남아 있습니다. 깊이의 픽셀별 검산은 원본 규격을 사용합니다.

## 물체 윤곽에서의 손목 깊이

열화상 대조와 실험대의 손목 카메라가 픽셀 중심에서 가장 가까운 표면의 양쪽을 검사한다. 5.2와 같은 두 명령열을 새 패드, 원본, 보정 형상으로 다시 읽었다. 총 2,250장과 248,832,000개의 픽셀을 개별 광선으로 확인했다. 정수 깊이와 광선 기준값의 차이가 1 mm를 넘은 위치가 7,340곳에서 0곳으로 줄었다. 실물 센서의 정확도는 검증하지 않았다.

[수정 전후 확대](https://jhyeong687.github.io/sensor-skillbook-benchmarks/depth.html#edges) · [최소 거리 비교](https://jhyeong687.github.io/sensor-skillbook-benchmarks/depth.html) · [검산 방법과 원본](benchmark/DEPTH.ko.md)

## 270편 재생 검산

보관된 초기 상태와 시연 명령만 사용했다. [시점별 비교](https://jhyeong687.github.io/sensor-skillbook-benchmarks/replay.html) · [검산 절차](benchmark/REPLAY.ko.md) · [전체 표](benchmark/reference/replay/records.csv)

- LIBERO 130개 과제의 265편에서 한쪽 패드 합력은 2 ms 기록 기준 최대 86.67 N이다. 2 ms 사이에 50 N을 넘게 변한 5개 구간은 세 장면에서 나왔다.
- 10 ms마다 읽은 모든 값이 0이어서 놓칠 50 ms 구간 94개에서 외부 접촉을 확인했다. 43편에서 앞뒤가 0인 단일 표본 113개를 확인했다.
- 온도 대조와 실험대 각 한 편, M3L 핀 삽입 세 편은 따로 보고한다. 핀 삽입의 최대 186.59 N은 186.46 N으로 시작하는 시연에서 나왔다.

## 시뮬레이션을 시작하지 않고 확인하기

압축을 풀었다면 `Bench-Kit`에서, 저장소를 복제했다면 `benchmark`에서 아래 명령을 실행한다. 표준 Python 3만 사용한다.

```bash
bash benchmark.sh list --selected
bash benchmark.sh info G2
bash benchmark.sh info G2 --resolution 128
bash benchmark.sh info Heat --mode B
bash benchmark.sh info M3L
```

[설치 안내](benchmark/README.md) · [채널과 동작](benchmark/INTERFACE.ko.md) · [센서 배치](benchmark/kit/rig.json) · [사용 조건](licenses/)

## v5에서 달라진 점

전자레인지에 닿기 전부터 힘이 잡힌 경우와 스토브 손잡이를 밀 때 큰 힘이 나온 경우를 [기존 기록 530개](benchmark/reference/setup/load-path.json)에서 추적했다. v5에서는 Panda 손끝에서 접촉을 시작하는 거리와 힘 계산을 직접 지정한다. 촉각은 2 ms마다 기록하며 큰 힘을 제한하거나 짧은 신호를 지우지 않는다.

[간격을 바꾸며 두 패드 비교](https://jhyeong687.github.io/sensor-skillbook-benchmarks/contact-model.html) · [원인, 수식과 검산 범위](benchmark/CONTACT.ko.md) · [설정 코드](benchmark/kit/compliant_hand.py)

## 시연에서 확인할 수 있는 장면

| 확인할 장면 | 설정과 근거 |
|---|---|
| [4.534초, 그릇을 스친 순간](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=L2&geometry=compliant&tick=2267#streams) | 새 패드의 왼쪽 합력이 10.27 N이다. 앞뒤 2 ms의 값은 모두 0 N이다. [시각과 전달 방식](benchmark/INTERFACE.ko.md) |
| [6.378초, 팩이 바구니에 닿은 순간](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=R93&geometry=compliant&tick=3189#streams) | 왼쪽 패드가 19.98 → 86.67 → 32.52 N으로 바뀐다. [물체 사이 접촉과 손끝 기록](https://jhyeong687.github.io/sensor-skillbook-benchmarks/replay.html#impact) |
| [로봇이 닿는 면과 보이는 면](https://jhyeong687.github.io/sensor-skillbook-benchmarks/tactile-method.html#geometry) | 그릇, 캔, 모카포트, 상자의 실제 모델 단면이다. 기본값 `compliant`는 물체를 보정하고 Panda 손끝의 접촉 계산도 바꾼다. 원본 조건에는 `--geometry stock`을 쓴다. [형상별 자료](benchmark/reference/setup/registration.json) |
| [패드에 힘이 없는 접시 밀기](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=G2&contact=1#streams) | 손가락 몸체나 손바닥으로 밀 때는 패드 힘이 없을 수 있다. 광학 영상과 구분해 양쪽 77점의 세 축을 한 채널로 읽는다. [계산과 한계](benchmark/TACTILE.ko.md) |
| [팔에 가려진 접시](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=Heat&geometry=stock&tick=670#streams) | LIBERO의 사선과 손목 시점을 유지한다. Heat에서 외부 시점 하나만 쓰는 기본 조합은 앞 사선을 택한다. [선택 기준](benchmark/kit/stock_mount_plan.json) |
| [핀 삽입](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=20101&contact=1#streams) | M3L 연구의 공개 환경에서 집게와 핀은 그대로 두고, 각 패드에 같은 77점 배열을 맞췄다. [환경별 규격](benchmark/benchmark.json) |
| [실험대](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=lab&contact=1#streams) | 시료 선택과 가상 버튼 누름을 위한 자체 확장이다. [대표 12개 과제와 3개 위치 대조군](benchmark/TASKS.ko.md) |

촉각은 한 가지다. `feel_contact`는 국소 좌표의 `float32[시각, 2, 77, 3]` 배열이며 단위는 N이다. 한 동작당 Panda는 25개 시점, M3L은 11개 시점이다. 행동 결정 간격은 각각 50 ms와 22 ms로 유지된다. 관측을 요청하지 않아도 사건을 알려 주는 기능은 없다. 열화상과 소리는 합성 신호다.

[웹 시연](docs/) 27편은 새 2 ms 촉각 기록을 사용한다. Panda 대표 17편은 이전 사각 패드와 벤치마크 원본의 10 ms 기록도 선택할 수 있다. 배치도는 설치를 설명하는 Blender 원본 20장면과 집게 상세도 2개다.

5.3.0은 두 확장 환경에서 픽셀 중심의 깊이를 계산한다. [5.2의 기록](https://github.com/jhyeong687/sensor-skillbook-benchmarks/releases/tag/v5.2.0)과 동일한 40–2,000 mm 범위다. 5.0의 접촉 모델과 5.1의 촉각 시계는 유지했다. [5.1 기록](https://github.com/jhyeong687/sensor-skillbook-benchmarks/releases/tag/v5.1.0)도 남아 있다.


## 프로젝트 페이지 관리

저장소 루트에서 `python3 tools/build_page_data.py --check`를 실행하면 공개 과제 목록, 관측 규격과 보관한 시연에서 다시 읽은 값이 페이지 자료와 일치하는지 확인합니다. 시뮬레이터를 실행하지 않습니다. 웹 배포본은 `docs/index.html`에서 시작합니다.
