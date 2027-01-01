# 왜 LIBERO를 골랐나요?

**보고 싶은 차이는 로봇이 어떤 순간에 어떤 정보를 요청하는가입니다.** 그 차이를 해석하려면 다른 연구자도 같은 지시와 시작 장면, 성공 조건에서 다시 출발할 수 있어야 합니다. SO-ARM101에 맞췄던 이전 작업대에서 이 질문을 가져와 공개 조작 과제에 연결했습니다.

[두 장면 비교하기](https://jhyeong687.github.io/sensor-skillbook-benchmarks/#selection) · [선정한 과제 15개](https://jhyeong687.github.io/sensor-skillbook-benchmarks/catalog.html?scope=selected) · [전체 130개와 원본 이름](https://jhyeong687.github.io/sensor-skillbook-benchmarks/catalog.html)

## 같은 목표에서도 필요한 정보가 바뀔까요?

검은 그릇을 접시 위에 올리는 두 과제를 예로 들겠습니다. [탁자 중앙에서 집는 S1](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/libero/bddl_files/libero_spatial/pick_up_the_black_bowl_from_table_center_and_place_it_on_the_plate.bddl#L131)과 [서랍 안에서 꺼내는 S2](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/libero/bddl_files/libero_spatial/pick_up_the_black_bowl_in_the_top_drawer_of_the_wooden_cabinet_and_place_it_on_the_plate.bddl#L132)의 최종 조건은 모두 `(On akita_black_bowl_1 plate_1)`입니다. 출발 위치가 바뀌면 외부 카메라에서 그릇을 가리는 물체와 손의 접근 경로가 함께 달라집니다. 집기 전 손목 영상을 언제 받을지 묻기에 좋은 장면입니다.

이 두 과제의 점수 차이만으로 손목 영상의 효과를 알 수는 없습니다. 추후에는 **S1 안에서** 초기 상태, 목표, 로봇, 물리 설정과 허용 동작 수를 맞추고 관측 규칙을 바꿉니다. S2에서도 같은 절차를 따릅니다. 요청 횟수와 수신량을 각각 기록하며, 같은 예산을 비교할 때는 예산의 단위와 상한도 맞춰야 합니다. 이 페이지에는 기존 시연과 센서 점검 자료를 실었습니다. 정책 성능은 평가하지 않았습니다.

## 선택 기준

- **다시 불러올 수 있는 장면.** [공개 시연](https://libero-project.github.io/datasets.html)과 [과제별 초기 상태를 불러오는 코드](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/libero/benchmark/__init__.py#L125-L154)가 있습니다. 목표는 원본 과제 정의에서 확인합니다. 시연 명령을 재생해도 물리 설정이 바뀌면 궤적이 달라질 수 있습니다.
- **무엇이 달라지는지 읽을 수 있는 과제군.** [LIBERO 논문 4.2절](https://arxiv.org/html/2306.03310#S4.SS2)은 위치·물체·목표에 관한 10개씩과 100개 묶음을 설명합니다. 마지막 100개가 90개와 긴 과제 10개로 나뉘므로 [구현](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/libero/benchmark/__init__.py#L155-L199)과 목록에는 다섯 과제군이 나옵니다.
- **다른 연구와 공유하는 출발점.** [OpenVLA-OFT](https://openvla-oft.github.io/)는 LIBERO에서 손목 영상과 로봇 상태를 추가하는 조건을 살폈습니다. 여기서는 매 동작 뒤에 받을 센서 목록까지 바꿀 수 있게 했습니다. [robosuite](https://robosuite.ai/docs/modules/environments.html)는 조작 환경을 구성하기 좋고 [RoboCasa](https://robocasa.ai/)는 주방과 생활 과제의 다양성이 강점입니다. 이번에는 고정된 과제군에서 위치·물체·목표와 단계 수를 따라 관측 시점을 설명하는 데 우선순위를 뒀습니다.

## 130개에서 15개를 자세히 보는 이유

| 과제 | 관찰하려는 차이 |
|---|---|
| S1·S2 | 탁자와 서랍에서 그릇을 볼 수 있는 시점과 손의 진입 경로 |
| O1·O2 | 원통형 캔과 각진 상자의 접촉 위치와 하중. 모양과 질량이 함께 달라집니다. |
| G1·G2·G3·G4 | 당기기, 밀기, 스위치 조작, 좁은 랙에 놓기. 손가락 옆면과 안쪽 패드가 닿는 경우를 구분합니다. |
| K1·K2 | 회전하는 문을 따라가는 손과 책을 좁은 칸에 넣는 손의 시야 |
| L1·L2 | 한 지시 안에서 조작 단계와 접촉 대상이 바뀌는 순간 |
| T1·T2·T3 | 앞·가운데·뒤라는 지시만으로 목표를 정할 수 있는 세 과제. 온도 대조와 분리합니다. |

대표 12개와 위치 대조 3개는 가림·접촉 부위·조작 순서를 고려해 고른 사례입니다. 전체 분포를 추정하는 무작위 표본으로 해석할 수 없습니다. [과제 목록과 선정 이력](benchmark/kit/task_suite.json)에 원본 이름과 시연 번호를 기록했습니다. 130개 과제에서 시연 00을 읽고 15개에서 05부터 45까지 5씩 늘려 아홉 편을 더해 LIBERO 기록은 265편입니다. 여기에 핀 삽입 3편과 두 자체 확장 각 1편이 더해져 [검산 기록은 270편](benchmark/reference/replay/records.csv)입니다. 웹에서는 이 중 27편을 상세히 볼 수 있습니다.

첫 화면의 **주스 팩 R93**은 양쪽 손끝의 힘이 함께 보이는 추가 시연입니다. 15개 선정 과제와 별도로, 전체 목록의 [93번](https://jhyeong687.github.io/sensor-skillbook-benchmarks/catalog.html?id=93) 시연 00에서 골랐습니다. [5.20초](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=R93&geometry=compliant&tick=2600#streams)에 양쪽 모두 같은 팩을 잡고 각 패드에서 12개 지점이 반응합니다. [6.378초의 바구니 충돌](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=R93&geometry=compliant&tick=3189#streams)도 전체 기록에 남아 있습니다. 미리보기는 영상에 맞춰 힘을 표시합니다. [4.534초의 짧은 접촉](https://jhyeong687.github.io/sensor-skillbook-benchmarks/?scene=L2&geometry=compliant&tick=2267#streams)처럼 영상 사이의 힘은 확대 보기에서 2 ms 단위로 확인할 수 있습니다.

## 원래 과제와 새 설정의 경계

- [원본 물리](benchmark/CONTACT.ko.md)는 `stock`으로 보관합니다. Panda 기본 설정 `compliant`는 일부 물체의 충돌 형상과 손끝 접촉 계산을 조정했습니다. 두 물리 설정의 기록을 구분하며 결과를 공식 LIBERO 점수와 섞지 않습니다.
- [M3L 핀 삽입](https://github.com/carlosferrazza/tactile_envs/tree/f131d499c34b782b3f5d3a9c5a293d53402733b9)은 핀을 쥔 채 시작하는 별도 집게 환경입니다. [연구 논문](https://arxiv.org/abs/2311.00924)의 정밀 접촉 상황을 같은 인터페이스로 읽습니다.
- **온도 대조**에서는 같은 지시와 배치에서 그릇의 온도 배정에 따라 목표가 바뀝니다. [초기 외부 A 비교](benchmark/reference/setup/Heat_initial_A_groups.csv)는 해당 시작 영상에 한정됩니다. **가상 실험대**는 시료 선택부터 측정과 버튼 누름까지 이어지는 자체 과제입니다. Blender 배치도는 각 환경의 카메라와 센서 위치를 설명합니다.
- [일곱 입력과 요청 규칙](benchmark/INTERFACE.ko.md)은 이 프로젝트에서 연결했습니다. 열화상과 소리는 합성 신호이며 촉각은 패드 좌표계에서 계산한 세 축의 힘입니다. [센서별 근거와 한계](benchmark/DESIGN.ko.md)를 함께 공개합니다.
