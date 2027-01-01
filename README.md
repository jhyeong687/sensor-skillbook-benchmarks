# When a Robot Needs to Sense

**Sensor Skillbook · 벤치마크 세팅 3.0**

같은 동작을 할 때 로봇은 언제 어떤 감각을 요청해야 할까? 공개 조작 환경에 외부 영상 두 개, 손목 영상, 깊이, 촉각, 열화상, 소리를 연결했다. 시작 상태와 목표를 맞추고 관측을 전달하는 조건을 바꿀 수 있다. 정책 성능 평가는 아직 하지 않았다.

[한국어 프로젝트 페이지](https://jhyeong687.github.io/sensor-skillbook-benchmarks/) · [관련 연구와 설계 근거](benchmark/DESIGN.ko.md) · [실행 키트](https://github.com/jhyeong687/sensor-skillbook-benchmarks/releases/download/v3.0.0/Bench-Kit.zip) · [Blender·GLB 원본](https://github.com/jhyeong687/sensor-skillbook-benchmarks/releases/download/v3.0.0/Sensor-Scenes.zip)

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
| [접시를 밀어도 패드는 0 N](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=G2&contact=1#streams) | 손가락 몸체와 손바닥 접촉도 있어 Panda의 기본값은 세 부위별 국소 3축 합력 `float32[3,3]`이다. [계산과 한계](benchmark/TACTILE.ko.md) |
| [팔에 가려진 접시](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=Heat&contact=1#streams) | LIBERO의 원본 사선과 손목 시점을 유지한다. Heat의 고정 조합에서는 외부 B의 사선 시점을 사용한다. [선택 기준](benchmark/kit/stock_mount_plan.json) |
| [핀 삽입](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=20101&contact=1#streams) | M3L에서 쓰인 공개 집게의 32×32 충돌 칸 두 면을 22 ms 간격으로 읽는다. [환경별 규격](benchmark/benchmark.json) |
| [실험대](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=lab&contact=1#streams) | 시료 선택과 가상 버튼 누름을 위한 자체 확장이다. [왜 12개 과제와 3개 위치 대조군인가](benchmark/TASKS.ko.md) |

일곱 입력은 센서 장치의 수와 다르다. 열화상·소리는 합성 신호다. 접촉력은 엔진의 강체 계산에서 온다. [시연 영상과 회전하는 배치도](docs/)는 저장 자료를 보여 준다. 3D 파일 묶음에는 20개 장면과 집게 상세도 2개가 있다.

기존 77점 투영은 `--tactile skillbook77`로 선택한다. 시간 처리·인터페이스까지 동일한 환경이 필요하면 [2.0 배포본](https://github.com/jhyeong687/sensor-skillbook-benchmarks/releases/tag/v2.0.0)을 사용한다.
