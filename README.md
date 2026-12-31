# When a Robot Needs to Sense

**센서 스킬북 · 시뮬레이션 벤치마크**

하나의 조작 장면에서 외부 영상 두 개, 손목 영상, 깊이, 양쪽 촉각, 열화상과 소리를 같은 인터페이스로 읽는 환경이다. 공개 LIBERO의 과제 정의와 성공 조건을 유지하고, 같은 초기 화면에서 온도만 달라지는 조건과 별도의 실험대, 공개 핀 삽입 환경을 구분한다.

[실행 키트 다운로드](https://github.com/jhyeong687/sensor-skillbook-benchmarks/releases/download/v2.0.0/Bench-Kit.zip) · [설치 및 사용법](benchmark/README.md) · [한국어 과제 목록](benchmark/tasks.ko.csv) · [센서·동작 규격](benchmark/benchmark.json) · [저장된 시연과 3D 배치도](https://jhyeong687.github.io/sensor-skillbook-benchmarks/)

[장면 20개의 Blender·GLB 원본 다운로드](https://github.com/jhyeong687/sensor-skillbook-benchmarks/releases/download/v1.0.0/Sensor-Scenes.zip) (226 MB)에는 센서의 장착 위치와 시점을 설명하는 3D 도면이 들어 있다. 실행 키트만으로 환경을 설치할 수 있다.

## 시작하기

실행 키트의 압축을 푼 뒤 `Bench-Kit`에서 실행한다. 저장소를 복제했다면 `benchmark` 폴더로 이동한다.

```bash
bash benchmark.sh list --selected
bash benchmark.sh info O1
bash benchmark.sh setup
```

이 세 명령은 과제 목록 확인, 설정 조회, 의존성 설치와 플러그인 빌드까지만 수행한다. 설치와 에피소드 시작을 분리했다. 맥 또는 Linux에서 Python 3.11과 C++ 빌드 도구를 사용한다.

## 2.0의 촉각 규격

일곱 입력 중 촉각은 각 손끝의 77점에서 전단 두 축과 압축 한 축을 뉴턴으로 읽는다. 기본 배열은 `float32[2,77,3]`이다. 이전 32×32 격자가 필요하면 `--tactile pad_grid`를 지정한다. 기존 시연의 충돌력을 투영한 값이며 실물 센서 보정이나 정책 성능을 나타내는 자료는 아니다.

[손끝을 확대해 보기](https://jhyeong687.github.io/sensor-skillbook-benchmarks/#patches) · [측정 근거와 한계](benchmark/TACTILE.ko.md) · [공개 배열 검산 코드](benchmark/tests/verify_gallery.py)

## 구성

| 폴더 | 내용 |
|---|---|
| [benchmark](benchmark/) | LIBERO 130개 과제, 대표 15개의 선정 기준, 온도 대조·화학 실험대·핀 삽입 환경 |
| [인터페이스](benchmark/INTERFACE.ko.md) | 관측 시간과 단위, 로봇별 동작, 초기화와 종료 조건 |
| [docs](docs/) | 저장된 시연, 영상과 접촉 위치 비교, 자동으로 회전하는 3D 배치 |
| [licenses](licenses/) | 사용한 공개 소스와 렌더링 라이브러리의 고지 문서 |

기본 설정은 원본 물리와 7채널 관측이다. 충돌 형상 보정은 별도 선택 사항이다. 열화상과 소리는 가상 센서 신호다. 이 저장소는 시뮬레이션 환경과 사용 자료를 제공하며 정책 순위나 실물 로봇 성능을 보고하지 않는다.
