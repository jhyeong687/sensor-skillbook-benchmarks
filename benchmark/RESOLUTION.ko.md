# LIBERO의 카메라 해상도를 고른 이유

**기본은 256×256, 비교용은 128×128이다.** 외부 두 시점과 손목의 RGB 영상, 손목 깊이 지도에 한 가지 크기를 적용한다. 같은 과제에서 어느 감각을 언제 요청하는지 비교할 때, 외부 카메라에 작은 물체가 얼마나 선명하게 담겼는지도 결과에 영향을 줄 수 있다.

## 작은 물체가 얼마나 보였을까?

기존 128×128 기록에서 조작 대상을 실제로 볼 수 있는 픽셀 수를 셌다. 크림치즈 상자를 옮기는 O2에서 외부 B에 보인 면적의 중앙값은 **전체 16,384픽셀 중 14픽셀**이었다. 손이나 다른 물체가 가린 부분은 제외했다.

| 원본 형상에서의 대상 | 외부 A | 외부 B · 왼쪽 위 | 손목 |
|---|---:|---:|---:|
| O2 크림치즈 상자 | 56 | 14 | 1,530.5 |
| O1 수프 캔 | 95 | 20 | 563.5 |
| G2 접시 | 235.5 | 204 | 3,324.5 |

[카메라 기록](reference/setup/views.json)의 `verification`에서 시연 02·12·27·42를 사용했다. 각 시연의 처음과 끝을 포함한 11개 시점에서 첫 조작 대상의 면적을 읽었다. 열은 `A`, `high_left`, `W` 순이며 과제별 44개 값의 중앙값이다. 같은 시연에서 여러 번 관측했으므로 독립적인 44회 시행으로 해석하지 않는다. 대상의 정답 마스크는 정책에 보내지 않는다.

작은 영상에서 물체 윤곽이 사라지면 손목 카메라나 촉각을 추가한 이득이 과장될 수 있다. 이 가능성을 확인할 수 있도록 두 해상도를 유지한다. 해상도를 높여도 가린 면은 보이지 않는다. 실제로 256에서 보이는 대상 면적, 인식률, 정책 성능이 얼마나 달라질지는 아직 측정하지 않았다.

## 센서와 모델에서 쓰는 크기가 다른 이유

| 근거 | 참고한 내용 |
|---|---|
| [LIBERO 기본 설정](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/configs/data/default.yaml#L15-L26) · [BAKU 5쪽](https://arxiv.org/pdf/2406.07539#page=5) | 외부와 손목 RGB를 128×128로 쓰는 선례다. BAKU는 LIBERO-90을 사용했다. 기존 영상 크기에 맞출 수 있도록 128을 남겼다. |
| [OpenVLA 부록 E.1](https://arxiv.org/html/2406.09246v3#A5.SS1) · [데이터 생성 코드](https://github.com/openvla/openvla/blob/c8f03f48af692657d3060c19588038c7220e9af9/experiments/robot/libero/regenerate_libero_dataset.py#L1-L12) | 128 영상을 단순 확대했을 때 화질이 떨어져 시뮬레이터에서 256으로 다시 그렸다. 논문에서는 학습 데이터도 정리했으므로 성공률 차이를 해상도만으로 설명할 수 없다. |
| [OpenVLA-OFT 환경](https://github.com/moojink/openvla-oft/blob/e4287e94541f459edc4feabc4e181f537cd569a8/experiments/robot/libero/run_libero_eval.py#L90-L116) · [시점별 변환](https://github.com/moojink/openvla-oft/blob/e4287e94541f459edc4feabc4e181f537cd569a8/experiments/robot/libero/run_libero_eval.py#L216-L237) · [모델 크기](https://github.com/moojink/openvla-oft/blob/e4287e94541f459edc4feabc4e181f537cd569a8/experiments/robot/robot_utils.py#L27-L37) | 환경은 256×256, 모델에 보내는 외부·손목 RGB는 224×224다. |
| [OpenPI 기본 크기](https://github.com/Physical-Intelligence/openpi/blob/215abfb217dbac7d5f1273282331b9b1866c0479/examples/libero/main.py#L18-L28) · [전처리](https://github.com/Physical-Intelligence/openpi/blob/215abfb217dbac7d5f1273282331b9b1866c0479/examples/libero/main.py#L100-L125) | LIBERO 예제는 256으로 생성한 두 RGB 영상을 모델에 전달하기 전에 224로 변환한다. |

위 선례는 RGB 크기에 관한 것이다. **손목 깊이까지 같은 격자로 맞춘 것은 이 키트의 설계**다. 손목 RGB와 깊이가 같은 카메라의 같은 화소를 가리키도록 한다. [렌더러](kit/optics.py)가 광축 거리를 읽고 70–2,000 mm 범위를 검사한 후 정수 mm로 반올림한다. 범위를 벗어난 값은 0이다. 같은 격자에서도 표시용 표식이나 물체 경계의 렌더링 차이는 있을 수 있다.

## 무엇을 고정하나?

- **입력** · [실행 설정](benchmark.json)에서 선택한 크기를 [카메라](kit/mounted.py)에 넘겨 직접 생성한다. 원본에 두 배 확대나 보간을 적용하지 않는다. 224 등 모델별 크롭·패딩·크기 변환은 키트 이후 단계다. 깊이를 함께 쓰면 손목 RGB와 같은 좌표 변환을 적용하고 무효 깊이를 구분한다.
- **비교** · 같은 과제·초기 상태·충돌 형상에서 시점, 화각, 동작 주기, 전처리와 관측 예산을 맞춘 뒤 해상도별로 관측 방식을 비교한다. 촉각·열화상·소리 규격은 고정한다. 해상도는 세션 중 바꿀 수 없다. `--geometry stock`은 접촉 조건을 바꾸므로 128 비교 옵션과 독립적으로 고른다.
- **기록** · 이 페이지의 LIBERO 시연은 128×128로 취득했다. 소개용 RGB 영상은 같은 동작을 고화질로 다시 그린 것이다. [기존 기록 복원](replay/repeat.py)은 128을 고정한다. 벤치마크의 `--demo`는 시연의 초기 상태를 가져오며 새 입력에는 선택한 해상도를 쓴다. Heat와 실험대는 384×288, M3L은 기존 카메라 규격을 유지한다.

## 한 동작 뒤에 받는 양

| 50 ms 직후의 배열 | 256 기본 | 128 비교 |
|---|---:|---:|
| 외부 A·B와 손목 RGB 3장 · 각 픽셀 3 B | 589,824 B | 147,456 B |
| 손목 깊이 1장 · 각 픽셀 2 B | 131,072 B | 32,768 B |
| 촉각 · 25시점 × 양쪽 × 77점 × 3축 | 46,200 B | 46,200 B |
| 열화상 · 32×24 | 3,072 B | 3,072 B |
| 소리 · 12,000표본 | 24,000 B | 24,000 B |
| **전체** | **794,168 B** | **253,496 B** |

RGB 한 장을 생략하면 각각 196,608 B 또는 49,152 B가 줄어든다. 해상도별로 채널 요청 횟수와 `raw_bytes`, 전체 수신 대비 비율을 함께 기록해야 감각 선택과 영상 크기의 영향을 구분할 수 있다. 첫 관측의 촉각은 한 시점만 보낸다. 위 값은 배열 크기의 합이며 압축 파일 크기, 모델 계산량, 네트워크 지연은 포함하지 않는다.

## 시뮬레이션을 시작하지 않고 확인하기

```bash
bash benchmark.sh info O2
bash benchmark.sh info O2 --resolution 128
python3 -B tests/check_resolution.py
```

[Python과 CLI 규격](INTERFACE.ko.md) · [모의 카메라 검사](tests/check_depth.py) · [전송량 검사](tests/check_delivery.py) · [웹에서 입력별 비용 비교](https://jhyeong687.github.io/sensor-skillbook-benchmarks/#preview)
