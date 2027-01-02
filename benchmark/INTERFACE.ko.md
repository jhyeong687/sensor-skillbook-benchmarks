# 일곱 관측과 동작 인터페이스

## 관측

v5에서 LIBERO·Heat·lab의 Panda 기본값은 `compliant`다. 물체 보정과 함께 손끝 접촉식을 변경했다. `fitted`는 이전 물체 보정과 사각 패드를, `stock`은 원본 접촉을 쓴다. M3L은 `stock`만 허용한다. [힘의 계산과 각 조건의 범위](CONTACT.ko.md)를 참고한다.

기본 모드 A에서는 일곱 채널을 모두 제공한다. 언어 지시는 첫 응답에, 로봇 고유 상태는 매 응답에 포함한다. 형식이 같아도 서로 다른 집게의 하중과 영상 해상도는 직접 비교하지 않는다.

| 이름 | 배열 | 의미 |
|---|---|---|
| `look_left` | H×W×3, uint8 | 외부 A. LIBERO의 agentview, 실험대·그릇의 상단 또는 삽입의 원래 카메라 |
| `look_right` | H×W×3, uint8 | 가림을 줄이는 외부 B. 이름은 호출 규약이며 반드시 로봇의 오른쪽을 뜻하지 않는다. |
| `look_wrist` | H×W×3, uint8 | 손목 또는 삽입 집게를 따라 움직이는 시점 |
| `measure_depth` | H×W, uint16 | 손목 RGB와 같은 시점의 광축 깊이, mm. 유효 거리 밖은 0 |
| `feel_contact` | T×2×77×3 | 시각, 왼쪽·오른쪽, 점, 국소 Fx·Fy·Fz. float32, 뉴턴(N) |
| `sense_heat` | 24×32, float32 | 위에서 본 겉보기 표면 온도, °C. 두 부분을 번갈아 초당 8번 읽어 한 장을 초당 4번 완성 |
| `listen` | 12,000, int16 | 가상 마이크 1개. 48kHz 모노, 현재 시각까지의 250ms, 유효 구간은 valid_samples 참조 |

| 환경 | 외부 A | 외부 B | 손목·깊이 | 깊이 유효 범위 | 촉각 시계 |
|---|---|---|---|---|---|
| LIBERO 기본 | 256×256 | 256×256, 왼쪽 위 | 256×256 | 70~2,000mm | 500 Hz · 25시점 |
| LIBERO 비교 | 128×128 | 128×128, 왼쪽 위 | 128×128 | 70~2,000mm | 500 Hz · 25시점 |
| Heat | 384×288 | 384×288, 사선 | 384×288 | 40~2,000mm | 500 Hz · 25시점 |
| lab | 384×288 | 384×288, 오른쪽 | 384×288 | 40~2,000mm | 500 Hz · 25시점 |
| M3L | 64×64 | 128×128, 반대편 | 128×128 | 70~500mm | 500 Hz · 11시점 |

Heat와 실험대의 `depth_method`는 `pixel_center_two_sided`다. `reset()`에서 이 값을 확인한다. 5.3은 두 환경에서 시각 형상의 양쪽 면과 픽셀 중심의 교점을 사용한다. RGB와 깊이의 위치 및 촬영 시각은 같다.

Panda의 `begin` 응답과 Python `reset()`의 메타데이터에는 `depth_range_mm`가 들어 있다. `measure_depth`는 광축 깊이를 미터 단위로 먼저 검사하고 양 끝을 포함한 유효값만 mm로 반올림한다. 하한보다 가깝거나 상한보다 멀거나 유한하지 않은 값은 0이다. [범위 선택과 비교 방법](DEPTH.ko.md)

표의 해상도는 가로×세로다. 배열은 세로, 가로 순이다. 7개 입력은 카메라나 장치 7대를 뜻하지 않는다. 촉각 전체를 하나의 채널로 묶고 손목 RGB와 깊이는 같은 광학 중심을 쓴다. 원본 LIBERO에서 추가 카메라는 외부 A와 손목에서 가리는 영역이 적도록 왼쪽 위에 둔다. 열화상은 위에 고정해 여러 물체의 가림을 줄이고, 마이크는 손에서 떨어진 위치에서 접촉의 일시적인 변화를 읽는다. 위치, 시야각과 주기는 [rig.json](kit/rig.json)을 참조한다.

LIBERO는 세션을 열기 전 `--resolution 256`(기본) 또는 `--resolution 128`(비교)을 고른다. 세 RGB와 손목 깊이에 같은 크기를 적용한다. 카메라가 꺼진 모드도 첫 응답 메타데이터의 `resolution`에 설정한 한 변의 픽셀 수를 기록한다. 이후 채널을 요청할 때마다 각 배열의 실제 크기와 자료형을 검사한다. 모델 전처리는 별도다. [크기별 전송량과 선정 근거](RESOLUTION.ko.md)

### 한 채널의 시간축

모든 과제에 `skillbook77` 하나만 쓴다. 첫 관측의 `T=1`은 시각 0의 힘이다. 초기 하중은 0일 필요가 없다. 이후 T는 Panda 25, M3L 11이다. `sample_times_s`는 직전 명령 경계 다음 2 ms부터 현재 경계까지 2 ms 간격으로 증가한다. `t_s`는 배열 끝 시각이며 `age_s=0`이다. 예를 들어 0.050초에 받는 배열은 0.002, 0.004, …, 0.050초에 이용 가능해진 힘이다. 이 시각은 각 제약 계산이 끝나고 표본을 쓸 수 있는 시각이다. 실제 표면의 접촉 시작 시각은 아니다.

각 점의 X·Y는 패드에 평행하고 +Z는 패드 안쪽이다. 세 축은 각각 N 단위다. 한쪽 패드의 합력 벡터는 `force_N.sum(axis=2, dtype="float64")`로 얻는다. 좌우 좌표계가 다르므로 두 패드를 직접 더하지 않는다. [계산과 한계](TACTILE.ko.md)를 참조한다.

한 경계에서 같은 촉각을 여러 번 요청하면 같은 배열이 오며 매번 전송량을 센다. 관측 없이 다음 동작까지 지나면 그 전 구간을 요청할 수 없다. 접촉 시각이나 발생 여부를 요청 전에 따로 주지 않는다. 2 ms 기록이 있어도 정책은 동작 도중에 개입하지 못한다. 패킷이 한 시점을 누락하거나 시간순이 어긋나면 실패로 처리한다.

## 관측을 요청하는 규칙

- A는 시작과 한 동작 직후에 일곱 채널을 보낸다.
- B는 시작 전에 고정한 채널만 보낸다. 기본은 외부 A·열화상·촉각·소리다. Heat에서는 외부 A 대신 앞 사선 B를 넣는다. `--fixed` 또는 Python의 `fixed`로 순서를 포함한 목록을 미리 지정할 수 있다. 관측 방식 B와 카메라 B는 서로 다른 이름이다.
- C는 한 번에 현재 채널 하나를 요청하거나 동작 한 행을 보낸다.
- E는 개별 요청 외에 동작 한 행 직후 받을 채널들을 `observe_after`에 지정할 수 있다.

`simulation_s`는 명령 경계의 시각이다. 채널별 취득 시각 `t_s`, 경과 시간 `age_s`, 열화상 두 부분의 시각 `pages_s`, 음향의 유효 길이 `valid_samples`를 함께 읽는다. 반복 관측으로 물리 시간이 흐르지 않는다. 과거 시점 조회와 동작 중 촉각 형식 변경을 차단한다.

`raw_bytes`는 응답 배열들의 바이트 합이다. 메타데이터·명령문·파일 압축 비용은 제외한다. 비교에 필요한 누적 관측 예산과 지연은 평가 코드에서 별도로 관리한다. 시드·목표·파일 경로·센서 설정과 판정 자료를 정책 입력에 합치지 않는다. 이 로컬 통신 규약은 같은 계정의 파일 접근까지 격리하지는 않는다.

LIBERO 계열은 50 ms마다 이동량·회전량·집게의 7차원 제어 행을 쓴다. 양의 집게 명령은 닫기다. M3L은 22 ms마다 정규화한 절대 위치 3차원을 쓴다. 각 원소는 −1부터 1까지다. 상한은 각각 1,000행과 300행이다. M3L이 원래 성공 조건에 도달하면 추가 동작을 중단하고 종료 명령만 보낸다. 점수는 종료 시 공개한다.

### 에피소드를 시작하지 않고 명세 읽기

```python
from skillbook import Benchmark, describe, list_tasks

assert len(list_tasks()) == 130 and len(list_tasks(selected=True)) == 15
assert describe("G2")["profile"]["rgb_shapes"]["look_left"] == [256, 256, 3]
assert describe("G2", resolution=128)["profile"]["depth_shape"] == [128, 128]
assert Benchmark("G2", resolution=128).spec["profile"]["resolution"] == 128
assert describe("G1")["channels"]["feel_contact"]["shape"] == [25, 2, 77, 3]
assert describe("Heat", mode="B")["fixed"][0] == "look_right"
assert describe("M3L")["channels"]["feel_contact"]["shape"] == [11, 2, 77, 3]
assert describe("O2")["geometry"] == "compliant"
assert describe("O2", geometry="fitted")["geometry"] == "fitted"
assert describe("O2", geometry="stock")["channels"]["feel_contact"]["reset_shape"] == [1, 2, 77, 3]
env = Benchmark("G1", mode="E")
print(env.spec["profile"]["actions"])
```

객체 생성은 명세만 읽는다. 이후 `env.reset()`은 한 환경을 열고 `(관측, 시각·형식 정보)`를 반환한다. `env.step(action)`은 한 행을 보낸다. C와 E에서는 `env.observe("feel_contact")`를, E에서는 `env.step(action, observe_after=["feel_contact"])`를 사용할 수 있다. `env.finish()`에서만 성공 판정이 반환된다. 실험대에서는 `env.finish(estimate=정수)`로 마지막 가열 번호를 보고한다. `env.close()`는 판정 없이 자원을 해제한다. `env.record`에 호스트 기록이 남는다. 환경 객체 자체나 명령줄 인자를 관측으로 전달하지 않는다.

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
bash benchmark.sh info G2 --resolution 128
bash benchmark.sh info G2 --geometry stock
bash benchmark.sh info O1 --geometry compliant --demo 0
bash benchmark.sh info O1 --geometry fitted --demo 0
bash benchmark.sh info Heat --layout 0 --goal 2
bash benchmark.sh info lab --seed 321 --goal 0 --endpoint 4
bash benchmark.sh info M3L --seed 20100
bash benchmark.sh info G1 --tactile skillbook77
```

### 호스트 기록

기본 출력은 `runs` 아래의 독립된 하위 폴더다. JSON 요청·응답은 `session.jsonl`, 요청한 배열은 `observation_NNNN.npz`에 저장한다. 정상 종료 시 각 환경은 `contact-raw.npz`에 최초 시점부터의 `tick`, `time_s`, `force_N[시각,2,77,3]`, `rate_hz`, `kind`, `width`를 따로 쓴다. 묻지 않았던 구간까지 담으므로 평가 호스트가 이 파일을 정책에서 격리한다. 이 파일의 힘은 77점으로 나눈 직후의 값이다. 물체명이나 정답은 담지 않는다.

Panda는 같은 폴더에 호스트 전용 `contact-solver.npz`도 쓴다. 각 시점의 양쪽 패드 좌표계, 손가락 접촉별 기저, 물체 식별자, 힘·속도·가속도와 해석기 계수가 들어 있다. 접근 권한을 분리한다. 이 파일은 센서 입력과 전송 예산에 포함되지 않는다. `python -m kit.contact_report 기록폴더`로 저장한 두 배열을 대조할 수 있다. `compliant`에서 `--rows 분해.csv`를 지정하면 접촉별 법선력의 항과 잔차를 새 파일로 쓴다.

공개 진입점은 `benchmark.sh`와 `skillbook.Benchmark`다. 기존 자료 검산에 필요한 내부 보관 도구에는 예전 격자·손 전체 합력·광학 모사 코드가 남아 있다. 공개 규격에서는 이를 선택할 수 없다.
