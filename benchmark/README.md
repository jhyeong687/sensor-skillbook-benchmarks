# When a Robot Needs to Sense
## 센서 스킬북 · 시뮬레이션 벤치마크 2.0

공개 조작 과제의 로봇과 성공 조건을 유지하면서 일곱 가지 관측을 같은 형식으로 요청할 수 있는 환경이다. 언어 지시와 로봇 고유 상태는 일곱 입력과 별도로 제공한다. 로봇이 받은 관측과 판정에만 쓰는 정보는 분리한다.

[한국어 과제 목록](tasks.ko.csv) · [과제별 파일과 초기 조건](catalog.json) · [환경 규격](benchmark.json) · [센서 배치](kit/rig.json) · [입출력 설명](INTERFACE.ko.md) · [저장된 시연과 3D 배치도](https://jhyeong687.github.io/sensor-skillbook-benchmarks/)

### 이번 버전에서 달라진 점

기본 `feel_contact`는 왼쪽·오른쪽 패드의 77점마다 Fx, Fy, Fz를 뉴턴으로 담는다. [기존 스킬북](https://jhyeong687.github.io/so101-sensing-cost/bench.html)의 점 배치와 세 이웃 분배식을 유지하고 각 집게 크기에 맞췄다. Panda는 접촉 중점, M3L은 충돌 칸 중심을 쓴다. 여러 점이 같은 접촉에서 유래할 수 있다. 각 점이 독립된 실물 센서라는 뜻은 아니다.

[촉각 설정 근거와 계산 예시](TACTILE.ko.md) · [수프 캔을 쥔 순간](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=O1&contact=1#streams) · [접촉면 추정과의 차이](https://jhyeong687.github.io/sensor-skillbook-benchmarks/#patches)

| 형식 | 한 시점의 배열 | 바이트 수 | 선택 방법 |
|---|---|---:|---|
| `skillbook77` | 2 × 77 × 3 | 1,848 | 기본값 |
| `pad_grid` | 2 × 32 × 32 × 3 | 24,576 | 1.0과 호환하려면 `--tactile pad_grid` 또는 `Benchmark("O1", tactile="pad_grid")` |

두 형식 모두 float32이며 일곱 입력 중 한 채널이다. 바이트 예산에 영향을 주므로 향후 비교할 때 모든 조건에서 같은 형식을 써야 한다. 기존에 저장한 응답 기록은 당시 형식 그대로다.

### 설정부터 확인하기

Bench-Kit 폴더에서 다음 명령을 사용한다. 목록과 설정 확인은 표준 Python만 사용한다. 시뮬레이터를 시작하거나 학습을 실행하지 않는다.

```bash
bash benchmark.sh list --selected
bash benchmark.sh info O1
bash benchmark.sh info O1 --tactile pad_grid
bash benchmark.sh info S2 --demo 5
bash benchmark.sh info Heat --layout 3 --goal 1
bash benchmark.sh info lab
bash benchmark.sh info M3L
```

맥에 준비된 폴더에서는 두 Python 환경과 플러그인이 설치되어 있다. 새로 압축을 풀었거나 다른 컴퓨터로 복사한 경우 아래 설치 명령을 사용한다. Python 3.11 또는 uv, C++ 컴파일러와 기본 빌드 도구가 필요하다. 설치 시 고정한 버전의 공개 소스와 의존성을 받는다.

```bash
bash benchmark.sh setup
```

기본 환경은 MuJoCo 3.3.0과 robosuite 1.4.0을 사용한다. 핀 삽입은 MuJoCo 3.1.2를 별도 환경에 설치한다. 맥에서는 로컬 렌더러를 사용한다. Linux의 기본 설정은 EGL이며 RunPod에서는 EGL을 지원하는 이미지가 필요하다. 원격 GPU에서의 실행 여부는 확인하지 않았다. 설치 과정에서 서버를 빌리거나 정책을 내려받지 않는다.

### 어떤 환경이 들어 있나

| 환경 | 시작 조건 | 동작 | 종료 시 판정 |
|---|---|---|---|
| LIBERO | 원본 130개 과제 각각 초기 상태 0~49 또는 보관한 시연의 첫 상태 | 7축, 50ms | 원본 BDDL 목표 |
| Heat | 같은 초기 배치 50개에 가장 따뜻한 그릇을 앞·가운데·뒤 중 하나로 지정 | 7축, 50ms | 해당 그릇을 접시에 올렸는가 |
| lab | 시료 2개, 위치 시드와 가열 종료 번호 지정 | 7축, 50ms | 올바른 안착, 누름·힘 조건, 마지막 가열 번호 보고 |
| M3L | 공개 Insertion-v0의 기본 핀 형상군과 시드 | 3축, 22ms | 원본 삽입 오차 기준 4mm 미만 |

LIBERO에서 공간·물체·목표·장기 조작을 포함하는 기본 과제 12개와 원래 위치를 따르는 그릇 대조군 3개를 대표 과제로 정했다. 나머지 과제도 번호 또는 공식 과제명으로 선택할 수 있다. [선정 이유](TASKS.ko.md)에 과제별로 볼 수 있는 차이와 한계를 적었다.

원본 물리인 `stock`이 기본이다. 센서와 별도로 물체의 충돌 모양을 바꾸는 `fitted`는 선택 사항이다. 같은 명령도 궤적이 달라질 수 있으므로 두 설정의 기록을 구분한다. M3L은 원래 집게를 유지한다. 열화상과 소리는 합성 신호이고 촉각은 시뮬레이터 접촉력이다. 실제 로봇이나 화학 반응을 검증한 자료로 해석할 수 없다.

### 프로그램에서 목록 읽기

```python
from skillbook import list_tasks, describe
tasks = list_tasks(selected=True)
info = describe("O1")
print(info["profile"]["control_dt_s"], list(info["channels"]))
```

### 저장된 값만 검산하기

NumPy가 있는 Python으로 `python tests/check_touch.py`를 실행하면 시뮬레이션 시료 용기의 저장된 접촉 예시와 좌우·축·단위·호환 규격을 확인한다. 소스 저장소를 받은 경우 `python tests/verify_gallery.py ../docs`로 시연 배열도 대조할 수 있다. 설치본만 있다면 같은 버전의 페이지 폴더를 지정한다. 두 검사는 물리 엔진이나 정책을 시작하지 않는다.

### 나중에 연결할 때

`open`은 사용자가 지정한 환경 하나를 연 뒤 표준 입력에서 JSON 한 줄씩 기다린다. Python에서는 `skillbook.Benchmark`의 `reset()`을 명시적으로 호출해야 환경이 시작된다. 과제 목록을 확인할 때는 `info`만 사용하면 된다. [인터페이스의 입력 예시와 규격](INTERFACE.ko.md)을 참고한다.

### 원본과 사용 조건

- [LIBERO](https://github.com/Lifelong-Robot-Learning/LIBERO/tree/8f1084e3132a39270c3a13ebe37270a43ece2a01)와 [공개 시연](https://huggingface.co/datasets/yifengzhu-hf/LIBERO-datasets/tree/f13aa24a3da8c43c7225569f28c562979fa0e35a)을 사용한다. 130개 과제의 HDF5 전체 대신 필요한 시작 상태, 원본 경로를 정리한 XML과 동작 조각을 보관했다. 전체 원본의 식별자와 부분 추출 자료의 해시를 구분한다.
- [M3L 논문](https://arxiv.org/abs/2311.00924)에서 사용한 [공개 핀 삽입 환경](https://github.com/carlosferrazza/tactile_envs/tree/f131d499c34b782b3f5d3a9c5a293d53402733b9)을 포함한다. M3L은 학습 방법의 이름이며 여기서는 환경만 사용한다.
- 각 공급자의 사용 조건은 [고지 문서](licenses/)에서 확인한다. 자체 추가한 온도와 실험대 과제, 보정 형상은 공개 벤치마크의 공식 구성에서 분리한다.
