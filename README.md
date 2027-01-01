# When a Robot Needs to Sense

**Sensor Skillbook · 벤치마크 세팅 4.0**

같은 동작을 할 때 로봇은 언제 어떤 감각을 요청해야 할까? 공개 조작 환경에 외부 영상 두 개, 손목 영상, 깊이, 촉각, 열화상, 소리를 연결했다. 시작 상태와 목표를 맞추고 관측을 전달하는 조건을 바꿀 수 있다. 정책 성능 평가는 아직 하지 않았다.

[한국어 프로젝트 페이지](https://jhyeong687.github.io/sensor-skillbook-benchmarks/) · [관련 연구와 설계 근거](benchmark/DESIGN.ko.md) · [실행 키트](https://github.com/jhyeong687/sensor-skillbook-benchmarks/releases/download/v4.0.0/Bench-Kit.zip) · [Blender·GLB 원본](https://github.com/jhyeong687/sensor-skillbook-benchmarks/releases/download/v4.0.0/Sensor-Scenes.zip)

## 시뮬레이션을 시작하지 않고 확인하기

압축을 풀었다면 `Bench-Kit`에서, 저장소를 복제했다면 `benchmark`에서 아래 명령을 실행한다. 표준 Python 3만 사용한다.

```bash
bash benchmark.sh list --selected
bash benchmark.sh info G2
bash benchmark.sh info Heat --mode B
bash benchmark.sh info M3L
```

[설치 안내](benchmark/README.md) · [채널과 동작](benchmark/INTERFACE.ko.md) · [센서 배치](benchmark/kit/rig.json) · [사용 조건](licenses/)

## 무엇을 확인할 수 있나

| 확인할 장면 | 설정과 근거 |
|---|---|
| [4.21초, 영상 사이에 닿은 순간](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=Heat&tick=421#streams) | 지난 기록의 왼쪽 패드에 7.89 N이 걸렸다. 앞뒤 영상에 맞춘 값만 보면 0 N이다. 새 키트는 요청할 때 직전 동작의 2 ms 단위 힘을 모두 전달한다. [시각과 전달 방식](benchmark/INTERFACE.ko.md) |
| [로봇이 닿는 면과 보이는 면](https://jhyeong687.github.io/sensor-skillbook-benchmarks/tactile-method.html#geometry) | 그릇, 캔, 모카포트, 상자의 실제 모델 단면이다. Panda 기본값은 손과 물체 사이의 보정 형상 `fitted`다. 원본 조건에는 `--geometry stock`을 쓴다. [형상별 자료](benchmark/reference/setup/registration.json) |
| [패드에 힘이 없는 접시 밀기](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=G2&contact=1#streams) | 손가락 몸체나 손바닥으로 밀 때는 패드 힘이 없을 수 있다. 광학 영상과 구분해 양쪽 77점의 세 축을 한 채널로 읽는다. [계산과 한계](benchmark/TACTILE.ko.md) |
| [팔에 가려진 접시](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=Heat&geometry=stock&tick=670#streams) | LIBERO의 사선과 손목 시점을 유지한다. Heat에서 외부 시점 하나만 쓰는 기본 조합은 앞 사선을 택한다. [선택 기준](benchmark/kit/stock_mount_plan.json) |
| [핀 삽입](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=20101&contact=1#streams) | M3L 연구의 공개 환경에서 집게와 핀은 그대로 두고, 각 패드에 같은 77점 배열을 맞췄다. [환경별 규격](benchmark/benchmark.json) |
| [실험대](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=lab&contact=1#streams) | 시료 선택과 가상 버튼 누름을 위한 자체 확장이다. [대표 12개 과제와 3개 위치 대조군](benchmark/TASKS.ko.md) |

촉각은 한 가지다. `feel_contact`는 국소 좌표의 `float32[시각, 2, 77, 3]` 배열이며 단위는 N이다. 한 동작당 Panda는 25개 시점, M3L은 11개 시점이다. 행동 결정 간격은 각각 50 ms와 22 ms로 유지된다. 관측을 요청하지 않아도 사건을 알려 주는 기능은 없다. 열화상과 소리는 합성 신호다.

[웹 시연과 회전하는 배치도](docs/)는 이전 시연을 사용한다. 화면의 촉각은 Panda 10 ms, 핀 삽입 22 ms 간격이며 새 키트의 2 ms 출력을 보간한 영상이 아니다. 3D 묶음에는 20개 장면과 집게 상세도 2개가 있다.

기존 `3.0`과 촉각 형식과 조건이 다르다. [이전 버전](https://github.com/jhyeong687/sensor-skillbook-benchmarks/releases/tag/v3.0.0)은 따로 보관했다.
