# When a Robot Needs to Sense
## 센서 스킬북 · 시뮬레이션 벤치마크 3.0

공개 과제에서 같은 시작 상태와 성공 조건을 유지하며 어떤 센서 정보를 받을지 선택한다. 7개 관측은 외부 영상 두 개, 손목 영상, 손목 깊이, 촉각, 열화상, 소리다. 언어 지시와 로봇의 고유 상태는 별도다.

[프로젝트 페이지](https://jhyeong687.github.io/sensor-skillbook-benchmarks/) · [선행 연구와 설계 근거](DESIGN.ko.md) · [한국어 과제 목록](tasks.ko.csv) · [과제별 시작 조건](catalog.json) · [환경 규격](benchmark.json) · [센서 배치](kit/rig.json) · [입출력 설명](INTERFACE.ko.md)

### 우선 설정만 확인하기

아래 명령은 시뮬레이터를 만들지 않는다. 설치 전에도 Python 3으로 사용할 수 있다.

```bash
bash benchmark.sh list --selected
bash benchmark.sh info G2
bash benchmark.sh info G2 --tactile optical
bash benchmark.sh info S2 --demo 5
bash benchmark.sh info Heat --mode B --layout 3 --goal 1
bash benchmark.sh info Heat --mode B --fixed look_left,sense_heat,feel_contact,listen
bash benchmark.sh info lab
bash benchmark.sh info M3L
```

### 바뀐 입력

- 원본 LIBERO는 사선 `agentview`, 왼쪽 위 보조 영상, 원래 손목 영상을 쓴다. 손목 깊이 범위는 70–2,000 mm다. Heat는 위쪽과 앞 사선을 모두 유지하며, 고정 조합 B에서는 앞 사선을 기본으로 쓴다.
- Panda는 두 손가락과 손바닥의 접촉 합력을 각각 국소 3축으로 전달한다. 직전 50 ms에서 실제 한 시점을 선택해 대표값과 시각을 함께 보낸다. 짧은 접촉이 사라질 수 있다. 정상 종료 후 호스트의 `contact-raw.npz`에서 선택 전 합력을 확인할 수 있다.
- M3L은 원래 집게의 충돌 칸과 22 ms 주기를 유지한다. 양쪽 모두 시작할 때 촉각 형식을 하나만 고른다. [촉각의 기하와 계산](TACTILE.ko.md)을 참고한다.

| `--tactile` | 한 번의 배열 | 자료형 | 배열 바이트 | 적용 |
|---|---|---|---:|---|
| `link_force` | 3 × 3 | float32 N | 36 | Panda 기본 |
| `pad_force` | 2 × 3 | float32 N | 24 | Panda의 패드만 |
| `optical` | 2 × 32 × 32 × 3 | uint8 RGB | 6,144 | Panda 기본 형상, 별도 유효 비트 필수 |
| `pad_grid` | 2 × 32 × 32 × 3 | float32 N | 24,576 | Panda 투영 또는 M3L 기본 충돌 칸 |
| `skillbook77` | 2 × 77 × 3 | float32 N | 1,848 | 두 로봇의 이전 스킬북 배열 |

요청 시에는 형식이 바뀌지 않는다. 바이트 수는 배열만 센 값이다. `--tactile auto`는 해당 환경의 기본 설정이다. 2.0과 동일한 조건 전체가 필요하면 [기존 키트](https://github.com/jhyeong687/sensor-skillbook-benchmarks/releases/tag/v2.0.0)를 사용한다.

### 설치

맥 또는 Linux에서 Python 3.11이나 uv로 두 가상환경을 준비한다. 새 설치 시 고정된 버전의 LIBERO 소스와 의존성을 받는다. 공개 진입점은 예전 각도 격자용 C++ 플러그인을 빌드하지 않는다. 플러그인은 일부 보관용 도구에서만 쓰인다.

```bash
bash benchmark.sh setup
```

기본 환경은 MuJoCo 3.3.0과 robosuite 1.4.0을 사용한다. 핀 삽입은 MuJoCo 3.1.2를 별도 환경에 설치한다. 맥에서는 로컬 렌더러를 사용한다. Linux의 기본 설정은 EGL이며 RunPod에서는 EGL 지원 이미지가 필요하다. 원격 GPU에서의 실행 여부는 확인하지 않았다. 설치 과정에서 서버를 빌리거나 정책을 받지 않는다.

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

### 저장된 자료와 장착 설정 검산하기

아래 검사는 정책 실행, 궤적 재생, 환경 초기화 없이 수행한다. 설치한 폴더에서 실행한다. 저장소를 복제한 경우 마지막 두 명령의 `../docs`가 프로젝트 페이지다. 실행 키트만 받았다면 마지막 두 명령을 생략한다.

```bash
.venv/bin/python -B tests/check_touch.py
.venv/bin/python -B tests/check_readout.py
.venv/bin/python -B tests/check_mounts.py
.venv/bin/python -B tests/check_evidence.py
.venv/bin/python -B tests/check_models.py
.venv/bin/python -B tests/check_definitions.py --fitted
.venv/bin/python -B tests/check_delivery.py panda
env-m3l/bin/python -B tests/check_delivery.py insertion
.venv/bin/python -B tests/check_registration.py
.venv/bin/python -B tests/check_registration.py ../docs
.venv/bin/python -B tests/check_readouts.py ../docs
```

- `check_evidence.py`는 저장된 원시 합력과 대상 접촉 시점, 후보 시점의 가시 픽셀 집계를 대조한다. NumPy만 필요하다. `tests/audit_forces.py`는 0.1–200 N 기준별 전체 표를 출력한다.
- `check_models.py`는 기존 모델과 설치된 모델을 정적으로 컴파일한다. XML 265개의 구조는 `check_mounts.py`가 확인한다. `check_delivery.py`는 모의 입력을 실제 전달 코드에 넣는다. 각 검사의 범위는 [설계 근거](DESIGN.ko.md)에 있다.
- `check_registration.py`는 패드 쪽 접촉점을 칸에 다시 넣고 보관된 합력과 대조한다. 페이지 폴더를 함께 주면 칸별 힘까지 대조한다. [데이터 설명](reference/setup/README.ko.md)을 참고한다.
- `check_readouts.py`는 현재 웹 시연 20개를 검사한다. 오프라인 페이지를 압축 해제한 경우 `../Project-Page`를 지정한다. `verify_gallery.py`와 `check_packets.py`는 이전 자료용이다.

### 나중에 연결할 때

`open`은 사용자가 지정한 환경 하나를 연 뒤 표준 입력에서 JSON 한 줄씩 기다린다. Python에서는 `skillbook.Benchmark`의 `reset()`을 명시적으로 호출해야 환경이 시작된다. 과제 목록을 확인할 때는 `info`만 사용하면 된다. [인터페이스의 입력 예시와 규격](INTERFACE.ko.md)을 참고한다.

### 원본과 사용 조건

- [LIBERO](https://github.com/Lifelong-Robot-Learning/LIBERO/tree/8f1084e3132a39270c3a13ebe37270a43ece2a01)와 [공개 시연](https://huggingface.co/datasets/yifengzhu-hf/LIBERO-datasets/tree/f13aa24a3da8c43c7225569f28c562979fa0e35a)을 사용한다. 130개 과제의 HDF5 전체 대신 필요한 시작 상태, 원본 경로를 정리한 XML과 동작 조각을 보관했다. 전체 원본의 식별자와 부분 추출 자료의 해시를 구분한다.
- [M3L 논문](https://arxiv.org/abs/2311.00924)에서 사용한 [공개 핀 삽입 환경](https://github.com/carlosferrazza/tactile_envs/tree/f131d499c34b782b3f5d3a9c5a293d53402733b9)을 포함한다. M3L은 학습 방법의 이름이며 여기서는 환경만 사용한다.
- 각 공급자의 사용 조건은 [고지 문서](licenses/)에서 확인한다. 자체 추가한 온도와 실험대 과제, 보정 형상은 공개 벤치마크의 공식 구성에서 분리한다.
