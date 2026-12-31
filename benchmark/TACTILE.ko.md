# 센서 스킬북의 손끝 촉각

한 시점의 촉각은 **왼쪽·오른쪽 × 77점 × 3축**이다. 각 점에서 옆으로 미는 힘 두 성분과 안쪽으로 누르는 힘 한 성분을 뉴턴(N)으로 읽는다.

## 1. 왜 이 구성을 택했나

앞선 [SO-ARM101 스킬북의 촉각 모니터](https://jhyeong687.github.io/so101-sensing-cost/bench.html)는 양쪽에 77점씩 배치했다. 이번 연구의 질문은 로봇이 언제 어떤 감각을 요청하면 좋을지다. 같은 질문을 다른 로봇에서 비교하려고 **측정점 순서, 세 성분의 의미, 힘을 나누는 규칙**을 유지했다. 측정점 수의 최적성을 주장하지 않는다.

| 설정 | 채택한 이유 | 적용 범위 |
|---|---|---|
| 양쪽 패드 각각 77점 | 한쪽만 닿는 순간과 양쪽이 같은 물체를 쥔 순간을 구별하고 이전 입력 크기를 유지한다. | 기존 77점의 평면 배치를 각 집게 크기에 맞췄다. |
| 접촉점마다 가장 가까운 세 점 | 한 칸에 전부 넣으면 경계를 지날 때 값이 한꺼번에 옮겨간다. 근처에만 나누면서 세 축의 합을 유지한다. | 이전 스킬북의 선택이다. 이웃 집합이 달라질 때 불연속은 남는다. |
| 거리 보정 길이 0.65 mm | 거리가 0일 때도 가중치가 유한하도록 한다. 이전 코드의 상수를 유지했다. | 젤의 강성이나 실제 센서 해상도로 해석할 수 없다. |
| 패드 외부 접촉 분리 | 손가락 옆면으로 밀어도 물체는 움직인다. 그 힘을 손끝에 더하면 실제 접촉 위치를 잘못 읽는다. | 손가락 몸체와 손바닥의 신호는 확인용이다. |
| 원본 충돌 형상 기본 | 공개된 장면과 성공 조건을 유지한다. | 형상을 바꾼 보정판은 별도 조건으로 표시한다. |

근거는 [이전 스킬북의 힘 분배 코드](https://github.com/jhyeong687/so101-sensing-cost/blob/886d501dd85953917dff911a8caff4893dd3cbd2/environment/sensors.py#L29-L49)와 [기록 규칙](https://github.com/jhyeong687/so101-sensing-cost/blob/886d501dd85953917dff911a8caff4893dd3cbd2/environment/CAPTURE.md)이다. 실물 센서에서 영감을 받은 배치이며 시뮬레이션에서 물체의 탄성이나 보드 포화, 영점 변동까지 보정하지 않았다. 이전 장비의 곡률도 여기에 복제하지 않았다.

## 2. 접촉점에서 세 축의 힘을 얻는 법

먼저 [MuJoCo의 mj_contactForce](https://mujoco.readthedocs.io/en/3.3.0/APIreference/APIfunctions.html#mj-contactforce)로 접촉 좌표계의 힘과 토크를 읽는다. 이 중 힘 세 성분만 사용한다. 물체가 패드에 가한 힘이 되도록 충돌 쌍의 순서에 따라 부호를 맞추고, 월드 좌표계를 거쳐 패드 좌표계로 회전한다.

- **Fx와 Fy**는 패드에 평행한 두 방향의 전단력이다. 방향에 따라 양수와 음수가 모두 나온다.
- **Fz**는 압축이 양수인 패드 법선 성분이다. 모서리나 뒷면의 접촉으로 생긴 음수도 보존한다.
- **ΣFz**는 각 점의 부호를 유지해 합한 값이다. 양수만 더했던 이전 일부 웹 화면과 다를 수 있다. 전단 합력의 크기 |ΣT|는 Fx끼리, Fy끼리 먼저 더해 구한다. 서로 반대로 미는 힘은 상쇄된다.

한 점이 받는 힘은 면적으로 나눈 압력(Pa)과 다르다. 왼쪽과 오른쪽의 축도 각각 패드를 기준으로 정의한다. 양쪽에서 양의 Fz가 나오더라도 두 패드가 같은 월드 방향으로 힘을 받았다는 뜻은 아니다. 전단력 하나로 미끄러짐을 판정할 수도 없다.

### 어떤 면을 기준으로 측정하나

| 환경 | 패드와 좌표 | 시간축 |
|---|---|---|
| LIBERO와 추가 과제 두 종류 | Panda 손끝의 16 × 16 mm 패드다. 접촉 중점의 국소 x, y로 이웃을 찾는다. 패드의 모든 면과 자체 접촉을 포함한다. | 물리 계산 간격 2 ms, 촉각 기록 10 ms, 동작과 영상 50 ms |
| M3L 삽입 환경 | 기존 22 × 37.5 mm 패드에 실제 충돌 칸이 32 × 32개 있다. 각 칸의 합력을 칸 중심에서 77점으로 나눈다. | 원본 제어 경계마다 22 ms, 약 45.45 Hz |

Panda에서는 마주 보는 패드에서 현재 패드 쪽을 +z로 잡는다. 패드 충돌 상자의 첫 축을 표면에 투영해 +x를 정하고 +y는 z와 x의 외적으로 정한다. [장착과 좌표 변환](https://github.com/jhyeong687/sensor-skillbook-benchmarks/blob/main/benchmark/kit/contact_surface.py)

핀 삽입은 집게 구조가 다르다. 패드 물체 좌표의 +X, −Z, +Y가 각각 접촉 센서의 x, y, z가 된다. 원본 배열 행은 물체의 +Z로 증가하므로 표시할 때 y 위치만 뒤집는다. 힘의 부호는 한 번만 변환한다. 칸 안에서 정확히 어디에 닿았는지는 칸 중심으로 대신한다. [M3L 원본 집게](https://github.com/carlosferrazza/tactile_envs/tree/f131d499c34b782b3f5d3a9c5a293d53402733b9/tactile_envs/assets/insertion)

## 3. 5.082 N이 세 점으로 나뉘는 과정

[실험대 6.45초](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=lab&contact=1#streams)에 시료 용기가 왼쪽 패드 중심에서 x 방향 5.162 mm, y 방향 2.301 mm 떨어진 곳에 닿았다. 힘 벡터는 약 (−0.049, +0.463, +5.082) N이다.

접촉 위치에서 각 측정점까지의 평면 거리 d를 mm로 잰다. 가까운 세 점에 대해 다음 값을 계산한다. 거리가 같은 경우 이 구현은 점 번호가 작은 쪽을 먼저 고른다. 이전 스킬북의 부분 정렬과 동률 처리 순서가 다를 수 있다.

~~~text
aᵢ = 1 / (dᵢ² + 0.65²)
wᵢ = aᵢ / (a₁ + a₂ + a₃)
Fᵢ ← Fᵢ + wᵢ · (Fx, Fy, Fz)
~~~

| 측정점 | 비중 | Fx (N) | Fy (N) | Fz (N) |
|---|---:|---:|---:|---:|
| 69번 | 54.55% | −0.0269 | +0.2526 | +2.7725 |
| 55번 | 34.35% | −0.0169 | +0.1590 | +1.7456 |
| 68번 | 11.10% | −0.0055 | +0.0514 | +0.5640 |
| 세 점 합계 | 100% | −0.0493 | +0.4629 | +5.0821 |

각 행은 반올림했다. 비중의 합이 1이므로 각 축의 합력이 유지된다. 힘의 작용 위치는 가까운 세 점으로 옮겨 간다. 이때 회전 모멘트까지 보존되지는 않는다. 저장된 Panda 접촉점과 배분 후 세 점의 가중 중심 사이 최대 거리는 0.964 mm였다. 이는 분배가 만든 위치 차이다.

[반올림 전 예시](https://jhyeong687.github.io/sensor-skillbook-benchmarks/readings/skillbook-example.json) · [77점 좌표 순서](https://github.com/jhyeong687/sensor-skillbook-benchmarks/blob/main/benchmark/kit/layout.csv) · [분배 함수](https://github.com/jhyeong687/sensor-skillbook-benchmarks/blob/main/benchmark/kit/skillbook_touch.py)

## 4. 모양과 힘은 어디까지 알 수 있나

**충돌 32×32**는 Panda에서 접촉 중점과 두 표면 사이의 부호 있는 거리를 이용해 패드 쪽의 접촉 위치를 복원한 값이다. 한 변 0.5 mm인 칸에 힘을 모은다. 패드 경계 밖은 가장자리 칸으로 제한하므로 모서리·뒷면 여부를 함께 표시한다. M3L에서는 기존 충돌 칸의 합력을 그대로 보존한다.

**스킬북 77점**은 정책에 전달하는 기본값이다. 실제 닿은 점이 적으면 활성점도 적을 수 있다. 예컨대 [수프 캔 4.55초](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=O1&contact=1#streams)에 오른쪽 접촉점은 네 개였고 세 점씩 분배한 뒤 이웃이 겹쳐 11개 점에 값이 생겼다.

**접촉면 추정**은 저장된 충돌 형상이 패드 안쪽 면과 얼마나 겹치는지 계산한다. 물체와 패드의 충돌 쌍마다 겹침 깊이에 비례해 그 쌍의 힘을 배분한다. 깊이는 길이, 배분한 값은 힘이다. 32×32에서 겹침이 안 보이는 유효 접촉은 128×128, 이어서 256×256까지 다시 계산한 뒤 블록 평균을 쓴다. 한 쌍이라도 면을 확인할 수 없거나 자체 접촉이 섞이면 해당 패드의 추정치를 숨긴다. 보정 메시와 온도 대조 등 형상을 확인하지 못한 장면에는 제공하지 않는다. [계산 코드](https://github.com/jhyeong687/sensor-skillbook-benchmarks/blob/main/benchmark/kit/field.py)와 [MuJoCo 기하 촉각 센서](https://mujoco.readthedocs.io/en/stable/XMLreference.html#sensor-tactile)를 참고할 수 있다.

패드가 닿지 않은 곳까지 물체 실루엣을 채우지 않는다. [접시 밀기 5초](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=G2&contact=1#streams)에는 손가락 몸체에 각각 27.84 N과 49.09 N이 걸리지만 손끝 패드는 둘 다 0 N이다. 패드끼리 닿으면 반대로 물체가 없어도 값이 생긴다. 상대 물체 이름과 몸체 힘은 원인을 설명하는 보조 표시로만 쓴다.

## 5. 영상에서 힘을 확인하는 법

[Visible Touch 3.1절](https://arxiv.org/html/2609.14156v1#S3.SS1)은 3축 신호의 시작과 끝을 카메라에 투영한다. [4.1절](https://arxiv.org/html/2609.14156v1#S4.SS1)은 LIBERO에서 집게 접촉력을 읽는 방법을 설명한다. 이 원리를 참고해 두 외부 카메라와 매 시점 움직이는 손목 카메라에서 접촉을 확인한다.

논문의 대표 화살표는 손가락 중심에 센서 평균을 표시한다. 이 페이지는 힘의 단위와 합계를 확인하기 위해 **접촉력 크기로 가중한 중심에서 부위별 벡터 합**을 표시한다. 측정점별 보기에서는 77점의 실제 배치 위치를 시작점으로 쓴다. 두 표현을 같은 실험 조건으로 간주하지 않는다. 촉각을 요청하지 않은 정책에도 정보가 새는 일을 막기 위해 원래 RGB와 진단 그림을 분리했다.

- 영상에서는 합력 3 mm/N, 측정점별 8 mm/N의 고정 배율을 적용한다. 큰 화살표가 화면을 가리지 않도록 60 mm와 40 mm에서 각각 길이를 제한한다. 깊이와 시선 방향에 따라 화면의 길이가 달라진다. 가려진 위치도 투영한다. 끝점이 화면을 벗어나면 같은 방향으로 선을 줄인다.
- 패드의 점 색은 표시한 고정 눈금 사이에서 보간한다. 입체 화살표는 3축, 정면은 전단 2축을 투영한다. 길이는 작은 힘도 보이도록 asinh(|F| / 0.16 N)에 비례하며 20 N에서 제한한다. 가까운 화살표는 선택한 점과 큰 힘을 우선해 일부만 그린다. 이 배율과 간격은 가독성을 위한 선택이다. 수치와 저장 배열은 제한하지 않는다.
- 영상과 촉각 시각이 다르면 직전 영상을 두고 차이를 적는다. 없는 카메라 자세를 추측하지 않도록 영상 화살표는 숨긴다. 열화상의 두 부분 화면과 음향 구간도 각각의 취득 시각을 따른다. 시연은 같은 물체가 두 패드에 닿은 시점을 우선하고, 없으면 한쪽 패드나 손의 다른 부위를 표시한다. 이 선택을 성공 판정에 쓰지 않는다.

[Tabero 논문](https://proceedings.mlr.press/v306/wu26cb.html)과 [공개 코드](https://github.com/NathanWu7/Tabero)는 LIBERO 시연을 재사용하고 Isaac Lab에서 젤 기반 촉각을 모사한 사례다. 여기서는 기존 MuJoCo 장면과 판정 조건을 유지해 관측 요청을 비교하는 것이 목적이다. 광학식 촉각의 젤 변형이나 카메라 노이즈는 추가하지 않았다.

## 6. 확인한 범위와 남은 한계

기존에 저장된 기록만 읽어 변환과 표시를 점검했다. 아래 항목에는 같은 시연이 중복되므로 수를 더해 독립 시행 수로 해석할 수 없다.

| 확인 대상 | 검산 방법과 결과 |
|---|---|
| [Panda 848개 파일](https://jhyeong687.github.io/sensor-skillbook-benchmarks/readings/projection77.json) | 원본과 보정판에 각각 LIBERO 265개, 온도 대조 150개, 실험대 9개가 있다. 812,338시점에서 패드별 세 축 합계를 저장된 합력과 비교했다. 최대 차이는 0.000042 N 미만이다. |
| [삽입 시연 3개](https://jhyeong687.github.io/sensor-skillbook-benchmarks/readings/contact-clocks.json) | 300시점에서 물리 충돌 칸을 77점으로 변환했다. 축별 합의 최대 차이는 0.000005 N 미만이다. 기본 파지 하중이 크므로 Panda와 수치를 직접 비교하지 않는다. |
| [일곱 입력 뷰어](https://jhyeong687.github.io/sensor-skillbook-benchmarks/readings/contact-clocks.json) | 장면 20개, 원본과 보정판을 합쳐 37개 기록이다. 영상 6,714프레임과 촉각 32,234시점을 연결했다. 영상 시작점만 보면 외부 패드 접촉을 놓치는 50 ms 구간이 85개였다. |
| [영상 좌표](https://jhyeong687.github.io/sensor-skillbook-benchmarks/readings/force-camera.json) | 화면 안의 기존 표시 22,333개와 재계산한 정규화 좌표를 대조했다. 축별 차이는 0.0000051 이내다. 같은 기록에 대한 계산 일관성 검사다. |
| [물체 표면](https://jhyeong687.github.io/sensor-skillbook-benchmarks/readings/registration/summary.json) | 원본의 접촉점과 시각 표면 사이 거리의 95백분위는 2.99 mm, 보정판은 0.82 mm다. 265개 중 42개는 종료 판정이 달라졌다. 형상이 다르면 궤적과 표본도 달라진다. |
| [겹침 깊이와 힘](https://jhyeong687.github.io/sensor-skillbook-benchmarks/readings/face32.json) | 저장된 충돌 쌍의 상대 자세가 있고 겹침을 확인할 수 있는 조건만 표시한다. 공간 분포는 추정치다. |

Panda의 과거 접촉 행은 월드 힘의 최대 절댓값 성분이 0.000001 N을 넘을 때 저장했다. 새 입력 코드는 유효 접촉 전체를 사용한다. 이 차이와 float32 반올림을 포함해 원래 패드 합력과 비교했다. 검산 허용치는 축당 0.0001 N으로 두었다. 이 값은 실제 센서 정확도를 뜻하지 않는다.

가령 [보정판 S2](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=S2&geometry=fitted&contact=1#streams)에서 양쪽이 닿은 대표 시각은 5.81초다. 영상은 5.80초의 자세이므로 이때는 손끝에만 화살표를 그린다. 10 ms의 차이를 무시해 없는 영상에 접촉을 표시하지 않는다.

공개 시연을 다시 계산하면 원래 사람 시연과 경로가 달라질 수 있다. 자체 열·소리 신호도 모의 신호다. 이 작업은 관측 인터페이스와 저장 기록의 일관성을 확인한다. 실물 보정, 새 정책의 성능, 폐루프에서의 효과는 검증하지 않았다.

### 순간적으로 큰 힘을 어떻게 다루나

[원본 와인병 시연 G4의 11.74초](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=G4&tick=1174&point=L76#streams)에 왼쪽 패드의 세 축 합력 크기가 약 1,400 N이다. 직전 표본은 0 N, 10 ms 뒤는 약 86 N이다. 77점으로 분배하기 전 기록에 이미 이 값이 있고 패드 가장자리 쪽 접촉이 포함됐다. 계산된 순간 하중이 실제 집게에서 가능한지, 충돌 형상이나 수치 계산이 얼마나 영향을 미쳤는지는 저장된 값만으로 판별할 수 없다.

- 원본 값, 부호와 시각은 그대로 둔다. 한 점의 벡터 크기가 100 N 이상이면 주의 문구를 표시한다. 색은 압축 또는 전단 성분의 크기 100 N에서 끝나고, 음의 법선 성분은 보라색이다. 화살표 길이에는 앞에서 설명한 별도 상한이 있다. 100 N은 화면에서 큰 값을 구별하기 위한 기준이다.
- [웹 기록의 범위](https://jhyeong687.github.io/sensor-skillbook-benchmarks/readings/force-ranges.json)에서 장면이 겹치는 시연 15개를 한 번만 세면 172개 기록이며, 이 중 28개에 한 점의 힘 크기가 100 N을 넘는 시점이 있다. 이는 선택된 시연의 기술 통계다. 물리적 고장의 빈도나 독립적인 시행 수를 뜻하지 않는다.
- 이후 정책을 비교할 때는 같은 원자료와 같은 단위를 사용하고, 큰 값의 처리와 센서 요청 비용 계산을 미리 정해야 한다. 전처리한다면 원본과 분리해 기록한다.

## 7. 코드와 데이터 확인

벤치마크 2.0의 기본 촉각 형식은 **skillbook77**이다. 한 시점은 float32 462개, 1,848바이트다. 같은 시점에서 이전 **pad_grid**는 2 × 32 × 32 × 3개, 24,576바이트다. 압축이나 전송 헤더를 제외한 배열 크기다. 센서는 하나이며 어떤 표현을 요청했는지 기록한다.

~~~bash
bash benchmark.sh info O1
bash benchmark.sh info M3L --tactile pad_grid
python tests/check_touch.py
~~~

첫 두 명령은 설정만 출력한다. 세 번째 명령은 NumPy와 저장 예시로 작동하며 시뮬레이터를 시작하지 않는다. 공통 Python 인터페이스에서도 describe('O1', tactile='skillbook77')과 describe('O1', tactile='pad_grid')를 구분한다. 과거 32×32 기록을 읽는 코드는 명시적으로 두 번째 형식을 선택한다.

### 웹에서 보인 값을 독립적으로 확인하려면

소스 저장소의 `benchmark` 폴더에서 `python tests/verify_gallery.py ../docs`를 실행한다. 실행 키트와 페이지를 각각 받았다면 마지막 인수에 페이지 폴더를 넣는다. [검사 코드](https://github.com/jhyeong687/sensor-skillbook-benchmarks/blob/main/benchmark/tests/verify_gallery.py)는 웹 파일을 데이터로 읽는다. 내장된 스크립트나 시뮬레이터는 실행하지 않는다.

- 동기화 뷰어의 37개 기록에서 각 접촉이 선택한 이웃, 가중치와 세 축의 기여량을 다시 계산한다. 삽입 환경은 충돌 칸 중심에서 새로 투영한다. 영상에 표시한 화살표의 크기는 해당 프레임의 수치와 대조한다.
- 과제 뷰어 150개 기록에서도 패드마다 77점과 32×32칸의 합력을 대조한다. [공개 배열 검산 기록](https://jhyeong687.github.io/sensor-skillbook-benchmarks/readings/verify-gallery.json)에서 축별 최대 차이는 0.000033 N 이하다. 접촉면 추정은 지원하는 패드와 시각만 비교했다.
- 위 검사는 웹에 포함된 배열의 일관성을 확인한다. 앞에서 설명한 848개 원자료의 검산 요약은 별도다. 웹 파일만으로 공개되지 않은 원자료 전체를 재구성할 수는 없다.

설치된 두 Python 환경에서는 [메시지 형식 검사](https://github.com/jhyeong687/sensor-skillbook-benchmarks/blob/main/benchmark/tests/check_packets.py)도 할 수 있다. 기존 37개 기록에서 한 시점씩 골라 두 형식과 다섯 가지 시간 선택 규칙을 확인했다. 총 370개 응답에서 시각, 축 순서, 배열 크기와 값이 저장된 자료와 맞았다. 환경은 생성하지 않고 저장한 값을 메시지 버퍼에 넣었다.

[실행 키트](https://github.com/jhyeong687/sensor-skillbook-benchmarks/releases/tag/v2.0.0) · [입출력 명세](https://github.com/jhyeong687/sensor-skillbook-benchmarks/blob/main/benchmark/INTERFACE.ko.md) · [스킬북 77점 코드](https://github.com/jhyeong687/sensor-skillbook-benchmarks/blob/main/benchmark/kit/skillbook_touch.py)
