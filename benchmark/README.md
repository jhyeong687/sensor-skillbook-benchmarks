# When a Robot Needs to Sense
## 센서 스킬북 · 시뮬레이션 벤치마크 5.4

공개 과제에서 같은 시작 상태와 성공 조건을 유지하며 어떤 센서 정보를 받을지 선택한다. 7개 관측은 외부 영상 두 개, 손목 영상, 손목 깊이, 촉각, 열화상, 소리다. 언어 지시와 로봇의 고유 상태는 별도다.

[프로젝트 페이지](https://jhyeong687.github.io/sensor-skillbook-benchmarks/) · [선행 연구와 설계 근거](DESIGN.ko.md) · [한국어 과제 목록](tasks.ko.csv) · [과제별 시작 조건](catalog.json) · [환경 규격](benchmark.json) · [센서 배치](kit/rig.json) · [입출력 설명](INTERFACE.ko.md)

### LIBERO 카메라

외부 A·B와 손목 RGB 세 장, 손목 깊이 한 장을 기본 **256×256**으로 생성한다. 비교용으로 `--resolution 128` 또는 Python의 `resolution=128`을 지정하면 네 배열이 함께 바뀐다. 원본 형상 `--geometry stock`과 해상도 선택은 독립적이다. Heat·lab·M3L에는 이 옵션을 사용하지 않는다.

공개 시연은 이전 규격을 유지한다. 이번 변경은 입력 설정과 전달 규약에 한정했다. [선정 근거와 바이트 계산](RESOLUTION.ko.md) · [웹 비교](https://jhyeong687.github.io/sensor-skillbook-benchmarks/#resolution)

### 손목 깊이

열화상 대조와 실험대는 기존의 40–2,000 mm 범위를 유지한다. 5.3에서는 픽셀 중심에서 보이는 첫 표면의 거리를 계산한다. 기존 두 명령열을 세 가지 충돌 설정에서 재생해 2,250장 전체를 대조했다. 1 mm보다 큰 오차가 7,340곳에서 0곳으로 줄었다. `python replay/depth.py`로 저장된 결과를 검산할 수 있다. [이전 값과 비교하기](https://jhyeong687.github.io/sensor-skillbook-benchmarks/depth.html#edges) · [방법과 코드](DEPTH.ko.md)

### 시연을 다시 읽은 결과

[시각별 확인](https://jhyeong687.github.io/sensor-skillbook-benchmarks/replay.html) · [명령과 원자료](REPLAY.ko.md) · [270편 전체 표](reference/replay/records.csv)

5.0의 접촉 모델을 유지하고, 저장된 270편을 재생해 1,056,212개 촉각 시점을 확인했다. 정책 학습이나 평가를 실행하지 않았다. NumPy가 있는 환경에서 `python replay/check.py`를 실행하면 MuJoCo를 열지 않고 집계를 다시 계산한다.

### 우선 설정만 확인하기

아래 명령은 시뮬레이터를 만들지 않는다. 설치 전에도 Python 3으로 사용할 수 있다.

```bash
bash benchmark.sh list --selected
bash benchmark.sh info G2
bash benchmark.sh info G2 --resolution 128
bash benchmark.sh info G2 --geometry stock
bash benchmark.sh info S2 --demo 5
bash benchmark.sh info Heat --mode B --layout 3 --goal 1
bash benchmark.sh info Heat --mode B --fixed look_left,sense_heat,feel_contact,listen
bash benchmark.sh info lab
bash benchmark.sh info M3L
```

### 손끝 입력과 시간

`feel_contact`는 센서 스킬북의 양쪽 77점 패드 하나로 통일했다. `--tactile auto`와 `skillbook77`은 같은 설정이다. 각 점에 부호 있는 국소 X, Y, Z 힘을 뉴턴 단위로 담는다. [장착 방향과 계산](TACTILE.ko.md)과 [모든 채널](INTERFACE.ko.md)을 참조한다.

| 시점 | float32 배열 | 배열 바이트 | 시각 |
|---|---|---:|---|
| 처음 | 1 × 2 × 77 × 3 | 1,848 | 0초의 초기 하중 |
| LIBERO, Heat, lab | 25 × 2 × 77 × 3 | 46,200 | 직전 동작 후 2, 4, …, 50 ms |
| M3L | 11 × 2 × 77 × 3 | 20,328 | 직전 동작 후 2, 4, …, 22 ms |

한 시점만 고르면 접촉이 사라질 수 있어 물리 해석 간격인 2 ms마다 한 값을 남긴다. 관측 요청 시 직전 동작의 모든 표본을 돌려준다. 정책의 다음 동작 선택은 50 ms 또는 22 ms마다 가능하다. 표본은 미래의 접촉을 알려 주지 않으며, 요청하지 않은 구간의 기록은 호스트에서만 보관한다.

[웹의 4.228초 사례](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=Heat&geometry=compliant&tick=2114#streams)는 2 ms 간격 원자료다. 왼쪽 패드에 1.23 N이 걸렸다. 양쪽 영상 시점과 그 사이 10 ms 간격으로는 모두 0 N이다. 이전 비교 기록은 따로 표시한다.

### 충돌 형상과 시점

- Panda 기본값 `--geometry auto`는 `compliant`다. 지정된 물체에 맞춘 충돌체와 둥근 손끝을 쓴다. 패드와 손가락 몸체의 접촉은 틈이 남은 동안 활성화되지 않는다. 한 접촉에서 중첩 깊이에 곱하는 계수를 물체별 기준 역질량과 분리했다. [기존 값이 튄 원인과 새 계산](CONTACT.ko.md)을 참조한다.
- 공개 LIBERO의 물리 조건은 `--geometry stock`, 이전 물체 보정 조건은 `--geometry fitted`다. 저장된 [원본과 보정형 265쌍](reference/setup/geometry-pairs.csv) 중 42쌍에서 마지막 목표 충족 여부가 다르다. 조건별로 궤적이 달라질 수 있어 섞지 않는다. 새 조건의 [재생 결과](reference/replay/summary.json)는 힘과 시각만 확인한다. M3L은 `stock`만 쓴다.
- LIBERO는 사선 `agentview`, 왼쪽 위 보조 영상, 원래 손목 영상을 쓴다. 손목 깊이 범위는 70–2,000 mm다. Heat는 위쪽과 앞 사선을 모두 유지하며, 고정 조합 B에서는 앞 사선을 기본으로 쓴다.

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

열화상과 소리는 합성 신호이고 촉각은 시뮬레이터 접촉력이다. 실제 로봇이나 화학 반응을 검증한 자료로 해석할 수 없다.

### 프로그램에서 목록 읽기

```python
from skillbook import list_tasks, describe
tasks = list_tasks(selected=True)
info = describe("O1")
print(info["profile"]["control_dt_s"], list(info["channels"]))
```

### 저장된 자료와 장착 설정 검산하기

아래 명령은 모델 정적 컴파일, 저장 기록 계산, 가짜 센서 패킷 검사를 수행한다. 정책이나 환경을 열지 않는다. 의존성 설치 후 키트 폴더에서 실행한다.

```bash
.venv/bin/python -B tests/check_contact_log.py
.venv/bin/python -B tests/check_load_path.py
.venv/bin/python -B tests/check_compliance.py --quick
.venv/bin/python -B tests/check_window.py
python3 -B tests/check_resolution.py
.venv/bin/python -B tests/check_depth.py
.venv/bin/python -B replay/depth.py
.venv/bin/python -B tests/check_touch.py
.venv/bin/python -B tests/check_mounts.py
.venv/bin/python -B tests/check_models.py
.venv/bin/python -B tests/check_definitions.py
.venv/bin/python -B tests/check_delivery.py panda
env-m3l/bin/python -B tests/check_delivery.py insertion
.venv/bin/python -B tests/check_registration.py
.venv/bin/python -B tests/check_evidence.py
.venv/bin/python -B tests/check_readout.py
```

- `check_load_path.py`는 기존 접촉점과 힘의 계산을, `check_contact_log.py`는 모의 배열로 호스트 분해와 패드 기록을 대조한다. `check_compliance.py`에서 `--quick`을 빼면 265개 XML과 실험대 부품까지 정적으로 검사한다.
- `check_window.py`는 한 표본짜리 힘을 25곳과 11곳 각각에 두어 누락, 시각, 부호와 무접촉을 확인한다. `check_delivery.py`는 모의 입력을 실제 전달 코드에 넣는다.
- `check_mounts.py`는 보관된 XML과 두 패드의 장착을 확인한다. `check_models.py`는 130개 과제를 원형·장착·보정형으로 정적 컴파일한다. `check_definitions.py`는 초기 상태와 추가 과제 정의를 읽는다.
- `check_registration.py`는 [저장 기록](reference/setup/README.ko.md)에서 두 형상의 접촉점과 세 축 합력, 시각, 표면 거리와 요약 통계를 대조한다. `check_evidence.py`와 `check_readout.py`는 카메라와 이전 힘 기록의 분석용이다. 이전 방식의 시간 필터는 공개 입력 경로에 없다.
- 새 기록의 원자료 검사는 `python replay/check.py`, 웹 27편의 전체 벡터와 영상 파일 대조는 `python replay/web.py ../docs`다. 키트와 페이지를 나란히 풀었다면 경로는 `../Project-Page`다.
- 저장소에서 이전 기록은 `.venv/bin/python -B tests/check_readouts.py ../docs`를 실행한다. 키트와 페이지 압축을 나란히 풀었다면 `../Project-Page`로 바꾼다. 기존 시연 20편과 원본 형상 추가분 17편에서 시각별 패드 값과 영상 대응을 확인한다.
- 표면까지의 최단 거리를 삼각망에서 다시 계산하려면 검사 전용으로 `libigl==2.6.3`도 설치하고 `.venv/bin/python -B tests/check_surfaces.py`를 실행한다. 설치된 LIBERO 모델과 보관된 물체 좌표만 쓴다. 실행 키트 자체는 libigl을 요구하지 않는다.

### 나중에 연결할 때

`open`은 사용자가 지정한 환경 하나를 연 뒤 표준 입력에서 JSON 한 줄씩 기다린다. Python에서는 `skillbook.Benchmark`의 `reset()`을 명시적으로 호출해야 환경이 시작된다. 과제 목록을 확인할 때는 `info`만 사용하면 된다. [인터페이스의 입력 예시와 규격](INTERFACE.ko.md)을 참고한다.

### 원본과 사용 조건

- [LIBERO](https://github.com/Lifelong-Robot-Learning/LIBERO/tree/8f1084e3132a39270c3a13ebe37270a43ece2a01)와 [공개 시연](https://huggingface.co/datasets/yifengzhu-hf/LIBERO-datasets/tree/f13aa24a3da8c43c7225569f28c562979fa0e35a)을 사용한다. 130개 과제의 HDF5 전체 대신 필요한 시작 상태, 원본 경로를 정리한 XML과 동작 조각을 보관했다. 전체 원본의 식별자와 부분 추출 자료의 해시를 구분한다.
- [M3L 논문](https://arxiv.org/abs/2311.00924)에서 사용한 [공개 핀 삽입 환경](https://github.com/carlosferrazza/tactile_envs/tree/f131d499c34b782b3f5d3a9c5a293d53402733b9)을 포함한다. M3L은 학습 방법의 이름이며 여기서는 환경만 사용한다.
- [스킬북 원래 배분식](https://github.com/jhyeong687/so101-sensing-cost/blob/886d501dd85953917dff911a8caff4893dd3cbd2/environment/sensors.py#L29-L49)과 [77점 좌표](https://github.com/Jingyi-Z/paxini-sdk/blob/79c82145f88e158dd7706736e8c07f14f11cbd7a/paxini_sdk/data/pxsr_stdcp03b_points.json)의 [사용 조건](licenses/PAXINI-SDK.txt)을 함께 둔다. 센서 제품의 검교정 데이터는 없다.
- 각 공급자의 사용 조건은 [고지 문서](licenses/)에서 확인한다. 자체 추가한 온도와 실험대 과제, 보정 형상은 공개 벤치마크의 공식 구성에서 분리한다.
