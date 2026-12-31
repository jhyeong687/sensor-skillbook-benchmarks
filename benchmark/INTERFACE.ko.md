# 일곱 관측과 동작 인터페이스

## 관측

기본 모드 A에서는 일곱 채널을 모두 제공한다. 언어 지시는 첫 응답에, 로봇 고유 상태는 매 응답에 포함한다. 형식이 같아도 서로 다른 집게의 하중과 영상 해상도는 직접 비교하지 않는다.

| 이름 | 배열 | 의미 |
|---|---|---|
| `look_left` | H×W×3, uint8 | 외부 A. LIBERO의 agentview, 실험대·그릇의 상단 또는 삽입의 원래 카메라 |
| `look_right` | H×W×3, uint8 | 가림을 줄이는 외부 B. 이름은 호출 규약이며 반드시 로봇의 오른쪽을 뜻하지 않는다. |
| `look_wrist` | H×W×3, uint8 | 손목 또는 삽입 집게를 따라 움직이는 시점 |
| `measure_depth` | H×W, uint16 | 손목 RGB와 같은 시점의 광축 깊이, mm. 유효 거리 밖은 0 |
| `feel_contact` | 2×77×3, float32 | 왼쪽·오른쪽 패드, 측정점, Fx·Fy·Fz 순서. 각 성분은 뉴턴(N) |
| `sense_heat` | 24×32, float32 | 위에서 본 겉보기 표면 온도, °C. 두 부분을 번갈아 초당 8번 읽어 한 장을 초당 4번 완성 |
| `listen` | 12,000, int16 | 가상 마이크 1개. 48kHz 모노, 현재 시각까지의 250ms, 유효 구간은 valid_samples 참조 |

| 환경 | 외부 A | 외부 B | 손목·깊이 | 깊이 유효 범위 | 촉각 시계 |
|---|---|---|---|---|---|
| LIBERO | 128×128 | 128×128, 왼쪽 위 | 128×128 | 70~2,000mm | 100Hz |
| Heat | 384×288 | 384×288, 사선 | 384×288 | 195~2,000mm | 100Hz |
| lab | 384×288 | 384×288, 오른쪽 | 384×288 | 195~2,000mm | 100Hz |
| M3L | 64×64 | 128×128, 반대편 | 128×128 | 70~500mm | 22ms마다 한 번 |

표의 해상도는 가로×세로다. 배열은 세로, 가로 순이다. 7개 입력은 카메라나 장치 7대를 뜻하지 않는다. 두 패드를 하나의 채널로 묶고 손목 RGB와 깊이는 같은 광학 중심을 쓴다. 원본 LIBERO에서 추가 카메라는 외부 A와 손목에서 가리는 영역이 적도록 왼쪽 위에 둔다. 열화상은 위에 고정해 여러 물체의 가림을 줄이고, 마이크는 손에서 떨어진 위치에서 접촉의 일시적인 변화를 읽는다. 위치, 시야각과 주기는 [rig.json](kit/rig.json)을 참조한다.

**패드의 값**은 손끝 좌표계에서 물리 엔진이 계산한 힘이다. Fx와 Fy는 전단 두 성분, Fz는 압축이 양수인 법선 성분이다. 각 축은 양쪽 패드에 따로 붙어 있어 좌우 값을 월드 좌표처럼 더할 수 없다. 서로 마주 보는 패드끼리 닿아도 힘이 생긴다. 손가락 몸체만 물체에 닿으면 패드 값은 0이다.

기본 `skillbook77`은 [배치 파일](kit/layout.csv)의 데이터 행 순서대로 77점을 쓴다. 배열은 0부터, 화면과 CSV의 점 번호는 1부터 센다. Panda의 16 × 16 mm 패드는 접촉 중점을, M3L의 22 × 37.5 mm 패드는 물리 충돌 칸의 중심을 쓴다. 각 위치에서 가까운 세 점에 세 축의 힘을 같은 비율로 나눈다. [좌표와 분배식, 원본 코드, 한계](TACTILE.ko.md)를 참조한다.

기존 `pad_grid`는 좌우 × 32행 × 32열 × 3축이다. Panda는 패드 쪽 접촉 좌표를 0.5 mm 간격으로 모은다. M3L은 원본 집게의 1,024개 충돌 칸을 보존한다. 두 형식의 총합은 같아도 한 점과 한 칸의 물리적 위치가 다르다. 표시용 겹침 지도, 화살표, 접촉 대상 이름과 로봇 내부 접촉 표시를 기본 배열에 추가하지 않는다.

## 인터페이스

`simulation_s`는 명령 경계의 시각이다. 채널마다 취득 시각 `t_s`와 경과 시간 `age_s`를 남긴다. 열화상은 두 부분의 시각 `pages_s`, 촉각은 `sample_times_s`, 음향은 `valid_samples`를 함께 읽는다. 시연 페이지에만 있는 접촉 상대 이름, 가려진 점의 위치, 정답 온도 배정과 눌러야 하는 횟수는 관측값에 넣지 않는다. 시드와 목표를 포함하는 설정 파일과 명령줄은 환경을 관리하는 쪽에서만 사용한다. 로컬 파일과 프로세스에 접근할 수 있는 사용자까지 격리하는 보안 장치는 아니다.

- A는 시작할 때와 이동 명령 직후 전체를 보낸다.
- B는 기본으로 외부 A·열화상·촉각·소리를 보낸다. JSON 시작 명령에서 고정 채널 목록을 지정할 수도 있다.
- C는 필요한 채널을 하나씩 요청한다.
- E는 개별 요청과 이동 명령 직후의 선택 관측을 지원한다.

LIBERO 계열은 50ms마다 이동량·회전량·집게의 7차원 제어 행을 쓴다. 양의 집게 명령은 닫기다. M3L은 22ms마다 원래 환경의 정규화된 절대 위치 3차원을 쓴다. 각 원소는 −1~1이다. 각각 최대 1,000행과 300행이며 한도를 넘는 이동은 거절한다. M3L이 원래 성공 조건에 도달하면 추가 동작을 중단하고 종료 명령만 보낸다. 도중의 보상이나 정답은 제공하지 않는다.

### 실행을 시작하지 않고 명세 읽기

```python
from skillbook import Benchmark, describe, list_tasks
config = describe("G1")
assert config["channels"]["feel_contact"]["shape"] == [2, 77, 3]
legacy = describe("G1", tactile="pad_grid")
assert legacy["channels"]["feel_contact"]["shape"] == [2, 32, 32, 3]
env = Benchmark("G1")
assert len(list_tasks()) == 130
print(config["profile"]["actions"])
```

객체 생성은 명세만 읽는다. 이후 `env.reset()`은 한 환경을 열고 `(관측, 시각·형식 정보)`를 반환한다. `env.step(action)`은 한 행을 보낸다. C와 E에서는 `env.observe("feel_contact")`를, E에서는 `env.step(action, observe_after=["feel_contact"])`를 사용할 수 있다. `env.finish()`에서만 성공 판정이 반환된다. 실험대에서는 `env.finish(estimate=정수)`로 마지막 가열 번호를 보고한다. `env.close()`는 판정 없이 자원을 해제한다. 환경 객체 자체나 명령줄 인자를 관측으로 전달하지 않는다.

### JSON 한 줄로 연결하기

직접 연결이 필요할 때만 `bash benchmark.sh open O1`과 같이 선택한다. 시작 후 한 줄마다 JSON 객체 하나를 받는다. 출력의 `file`은 해당 실행 폴더의 NumPy 파일명이다. 열 모양·단위는 응답에 동봉된다. 기본 모드는 A다. E의 개별 요청 예시는 아래와 같다.

```json
{"op":"begin"}
{"op":"observe","name":"feel_contact"}
{"op":"observe","name":"sense_heat"}
{"op":"give_up"}
```

위 예시는 `bash benchmark.sh open O1 --mode E`에 대응한다. 아래 예시는 사용할 수 있는 설정을 보여 주며 에피소드를 실행하지 않는다.

```bash
bash benchmark.sh info 100 --demo 0
bash benchmark.sh info G2 --geometry stock
bash benchmark.sh info O1 --geometry fitted --demo 0
bash benchmark.sh info Heat --layout 0 --goal 2
bash benchmark.sh info lab --seed 321 --goal 0 --endpoint 4
bash benchmark.sh info M3L --seed 20100
bash benchmark.sh info G1 --tactile pad_grid
```

`benchmark.sh`는 모든 환경에서 `skillbook77`을 기본값으로 쓴다. 기존 1.0 코드에는 `--tactile pad_grid`를 붙인다. Python에서는 `Benchmark("G1", tactile="pad_grid")`로 지정한다. 내부의 구형 `run.sh api`를 직접 부르면 기존 시연 호환을 위해 기본 각도 지도와 다른 카메라가 선택될 수 있다. 배포된 벤치마크에는 공통 진입점을 사용한다.
