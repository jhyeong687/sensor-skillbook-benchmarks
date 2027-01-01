# 일곱 관측과 동작 인터페이스

## 관측

기본 모드 A에서는 일곱 채널을 모두 제공한다. 언어 지시는 첫 응답에, 로봇 고유 상태는 매 응답에 포함한다. 형식이 같아도 서로 다른 집게의 하중과 영상 해상도는 직접 비교하지 않는다.

| 이름 | 배열 | 의미 |
|---|---|---|
| `look_left` | H×W×3, uint8 | 외부 A. LIBERO의 agentview, 실험대·그릇의 상단 또는 삽입의 원래 카메라 |
| `look_right` | H×W×3, uint8 | 가림을 줄이는 외부 B. 이름은 호출 규약이며 반드시 로봇의 오른쪽을 뜻하지 않는다. |
| `look_wrist` | H×W×3, uint8 | 손목 또는 삽입 집게를 따라 움직이는 시점 |
| `measure_depth` | H×W, uint16 | 손목 RGB와 같은 시점의 광축 깊이, mm. 유효 거리 밖은 0 |
| `feel_contact` | Panda 3×3, M3L 2×32×32×3 | 기본은 국소 3축 합력 또는 삽입 집게 충돌 칸의 힘. float32, 뉴턴(N) |
| `sense_heat` | 24×32, float32 | 위에서 본 겉보기 표면 온도, °C. 두 부분을 번갈아 초당 8번 읽어 한 장을 초당 4번 완성 |
| `listen` | 12,000, int16 | 가상 마이크 1개. 48kHz 모노, 현재 시각까지의 250ms, 유효 구간은 valid_samples 참조 |

| 환경 | 외부 A | 외부 B | 손목·깊이 | 깊이 유효 범위 | 촉각 시계 |
|---|---|---|---|---|---|
| LIBERO | 128×128 | 128×128, 왼쪽 위 | 128×128 | 70~2,000mm | 100Hz |
| Heat | 384×288 | 384×288, 사선 | 384×288 | 195~2,000mm | 100Hz |
| lab | 384×288 | 384×288, 오른쪽 | 384×288 | 195~2,000mm | 100Hz |
| M3L | 64×64 | 128×128, 반대편 | 128×128 | 70~500mm | 22ms마다 한 번 |

표의 해상도는 가로×세로다. 배열은 세로, 가로 순이다. 7개 입력은 카메라나 장치 7대를 뜻하지 않는다. 촉각 전체를 하나의 채널로 묶고 손목 RGB와 깊이는 같은 광학 중심을 쓴다. 원본 LIBERO에서 추가 카메라는 외부 A와 손목에서 가리는 영역이 적도록 왼쪽 위에 둔다. 열화상은 위에 고정해 여러 물체의 가림을 줄이고, 마이크는 손에서 떨어진 위치에서 접촉의 일시적인 변화를 읽는다. 위치, 시야각과 주기는 [rig.json](kit/rig.json)을 참조한다.

**손의 합력**은 시뮬레이터에서 손에 작용한 접촉력이다. Panda의 `link_force`는 왼손가락·오른손가락·손바닥 순이다. 손가락의 X와 Y는 패드에 평행하고 Z는 반대편에서 멀어지는 축이다. 손바닥은 손 본체의 X·Y·Z를 쓴다. 각 행의 세 수는 N 단위다. 압력이나 세계 좌표로 읽지 않는다.

`link_force`와 `pad_force`는 직전 50 ms의 100 Hz 표본 다섯 개에서 합동 벡터 중앙값 한 개를 고른다. `sample_times_s`에는 고른 한 시각, `window_first_s`와 `window_end_s`에는 후보 표본의 양 끝 시각, `local_window_samples`에는 후보 수를 담는다. 초기에는 시각 0의 표본 하나만 있다. `age_s`는 최대 0.04초다. 손 전체와 패드만의 선택 시각은 다를 수 있다.

선택 가능한 `optical`은 원래 형상의 Panda에서만 제공한다. `valid`가 거짓인 패드의 0 영상은 결측으로 처리한다. `pad_grid`와 `skillbook77`은 부호가 있는 세 축의 힘이다. 두 격자 형식과 광학 영상은 가장 최근 표본을 쓴다. M3L은 충돌 칸의 순서와 촉각 기준축이 Panda와 다르다. [형식별 정의](TACTILE.ko.md)를 참고한다.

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
assert describe("G1")["channels"]["feel_contact"]["shape"] == [3, 3]
assert describe("Heat", mode="B")["fixed"][0] == "look_right"
assert describe("M3L")["channels"]["feel_contact"]["shape"] == [2, 32, 32, 3]
assert describe("O2", tactile="optical")["channels"]["feel_contact"]["unit"] == "RGB8"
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
bash benchmark.sh info G2 --geometry stock
bash benchmark.sh info O1 --geometry fitted --demo 0
bash benchmark.sh info Heat --layout 0 --goal 2
bash benchmark.sh info lab --seed 321 --goal 0 --endpoint 4
bash benchmark.sh info M3L --seed 20100
bash benchmark.sh info G1 --tactile pad_grid
```

### 호스트 기록

기본 출력은 `runs` 아래의 독립된 하위 폴더다. JSON 요청·응답은 `session.jsonl`, 요청한 배열은 `observation_NNNN.npz`에 저장된다. 정상 종료 시 Panda는 최초 시각부터 샘플링한 `time_s`, `link_force_N`, `pad_force_N`, `wrist_force_N`을 `contact-raw.npz`에 따로 쓴다. 관측에서 촉각을 고르지 않은 시점도 들어 있으므로 정책에는 제공하지 않는다. M3L은 요청된 22 ms 단위 촉각 배열을 사용한다.

내부 호환 도구 `run.sh api`의 각도 격자는 벤치마크 공개 진입점과 기본값이 다르다. 재현할 때는 `benchmark.sh` 또는 `skillbook.Benchmark`를 사용한다.
