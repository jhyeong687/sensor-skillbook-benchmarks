# 보관 기록을 읽는 법

모두 전에 저장된 MuJoCo 시연과 그 요약 자료다. [촉각의 좌표와 한계](../../TACTILE.ko.md) 및 [비교 조건](../../DESIGN.ko.md)을 먼저 확인한다. 이 폴더의 물체명, 목표, 접촉 사건과 미래 프레임은 검산용이다. 센서 배열로 전달하지 않는다.

## v5의 손끝 접촉식

아래 파일의 기존 접촉은 `stock`·`fitted`로 기록했다. 새 `compliant` 조건은 원본 모델을 정적으로 컴파일해 검사했다. [기준·계산과 검산 범위](../../CONTACT.ko.md)를 참조한다.

- `stock-separation.npz`, `fitted-separation.npz`의 `dist_m`은 같은 형상 패드 기록의 점과 순서가 일치하는 충돌면 간 부호 있는 거리(m)다.
- `contact-extremes.json`은 한쪽 합력이 200 N을 넘은 98개 시점의 접촉 155행이다. `side` 0은 왼쪽, 1은 오른쪽이다. `tick`은 10 ms 단위다. `source_sha256`은 해당 이전 원자료 파일의 식별값이다.
- `load-path.csv`는 각 행의 힘과 계수다. `pad_resultant_N`은 같은 패드·시점의 모든 행에 반복되므로 합하지 않는다. `boundary`는 힘의 비에서 추정한 마찰 경계 여부다. `load-path.json`은 [재계산 코드](../../tests/check_load_path.py)가 검산하는 집계다.
- `contact-models.csv`는 [정적 검사](../../tests/check_compliance.py) 내역이다. `pairs`는 손가락이 포함된 허용 조합 수이며 `two_layers`는 그중 두 손가락의 접촉 조합이다. `lab-fixture`는 시료 두 개와 계측 부품을 추가한 분리 검사다.

## 공개 입력과 기록의 차이

새 요청은 직전 한 동작의 2 ms 간격 모든 표본을 받는다. 여기 있는 이전 시연의 기록 주기는 Panda 10 ms, M3L 22 ms다. 그 사이를 채우지 않는다. 아래 파일 중 이전 합력 선택 통계와 부위 표시는 진단용이다. `kit.recorded_pads.Archive("fitted")`, `Archive("stock")` 또는 `Archive("m3l")`로 연 뒤 `project(key)`를 호출하면 해당 기록 시계의 `[T,2,77,3]`과 원자료를 얻는다. 정책 코드에는 주지 않는다.

## 시간과 인덱스

`np.load(path, allow_pickle=False)`로 연다. 여러 시연을 합친 파일에서 `record_id[i]`의 행 범위는 `offsets[i]:offsets[i+1]`이다. `tick`은 해당 시연 안의 0부터 센 시각 번호다. Panda 보관 자료의 간격은 10 ms이며, 초기 상태가 첫 행이다. 이후 5개씩이 50 ms 구간 하나다. M3L의 간격은 22 ms다. 좌우는 0이 왼쪽, 1이 오른쪽이다. 단위는 이름의 `_m`, `_mm`, `_N`을 따른다.

| 파일 | 정의 |
|---|---|
| `force-audit.npz` | 원본 LIBERO 265개 시연, 초기 시점을 포함한 207,060개 시각. `link_force_N[t,3,3]`은 왼손가락·오른손가락·손바닥의 각 세 성분이다. `pad_force_N[t,2,3]`은 패드 두 곳의 국소 합력이다. 두 배열에 패드 힘이 공통으로 들어가므로 합쳐 더하지 않는다. |
| `force-audit.json` | 41,359개 구간의 크기별 선택 통계. [급변 분석 코드](../../tests/audit_forces.py)로 다시 계산한다. |
| `solver-check.npz` | `max_delta_by_record[265,6]`은 위 265개 순서다. 접촉을 모은 값과 MuJoCo의 `cfrc_ext`를 같은 좌표·원점으로 옮긴 값 사이의 저장된 성분별 최대 절대 차이다. 앞 세 열은 힘(N), 뒤 세 열은 토크(N·m)다. 힘의 최댓값은 2.28 × 10⁻¹³ N 미만이다. 같은 엔진 안에서 비교한 수치다. |
| `regions.npz` | 15개 과제 × 10개 시연. `code`별 `first_body`로 지정한 첫 조작 대상을 기준으로 한 116,435개 시각의 `any_hit_by_region`. 열은 패드, 패드 외 손가락, 손바닥 순이다. 부위별 OR로 손 전체 접촉 시각을 센다. 여러 열이 함께 참일 수 있다. |
| `pad-points.npz` | 위 265개 및 Heat·lab 각 1개에서 패드 접촉 308,854행. 각 행은 `tick`, `side`, 패드 중심 기준 패드 쪽 표면 좌표 `pad_face_uvn_m`, `cell = 32 × 행 + 열`, 국소 `force_N`, 상대 물체 쪽 점에서 같은 강체의 표시용 표면까지의 거리 `other_visible_gap_mm`를 제공한다. 로봇 내부 접촉의 거리는 −1로 표시한다. 행 수는 면적이나 시간의 비율이 아니다. |
| `fitted-pad-points.npz` | 보정형 267개 기록 183,629행이다. 원본 파일과 공통으로 `frame_offsets`는 시간별 `direct_N`·`region`의 행 경계다. `region`은 외부 패드·손가락 몸체·손바닥·내부 접촉의 존재 여부다. `other_local_m`은 상대 물체 쪽 점, `other_index`는 `other_hashes`의 인덱스, −1은 자기 접촉이다. |
| `registration.json`, `registration.csv` | 77점 투영·합력·거리·양 끝이 조용한 시점의 통계와 형상별 265개 기록의 요약이다. 거리가 없는 기록은 빈 칸이다. |
| `short-events.csv` | 0.01 N 기준으로 양 끝이 조용한 50 ms 구간. 시작, 최대, 끝의 행 번호는 10 ms 단위다. 값은 좌우 합력 크기 중 큰 값이며 `external_pad_at_peak`·`self_at_peak`는 최대 시점의 접촉 부위다. 물체의 과제 관련성을 뜻하지 않는다. |
| `geometry-pairs.csv` | 265쌍의 명령 식별 해시와 마지막 목표 충족 여부. 센서 입력과 정책 성능 자료에는 사용하지 않는다. |
| `registered-models.json` | v4 정적 컴파일 결과. 행마다 기록 키, 원래 기준점 수, 장착 뒤 기준점 수, 원래 기하 요소 수, 추가한 손 전용 충돌체 수, 해당 강체 이름, 26방향 표시 형상 대조 최대 차이(m)다. |
| `m3l_20100.npz`, `m3l_20101.npz`, `m3l_20102.npz` | 저장된 핀 표면의 삼각망이다. `2010*.npz`에는 추가로 칸 중심이 아닌 패드 쪽 점 `pad_face_uvn_m`과 물체 쪽 점 `other_local_m`이 있다. |
| `Heat.npz`, `lab.npz` | 추가 장면의 100 Hz 패드 합력. Heat에 한해 손 전체의 합력도 있다. |
| `20100.npz`, `20101.npz`, `20102.npz` | M3L 핀 삽입의 `tile_force_N[t,side,row,col,3]`와 개별 접촉의 `tick,side,row,col,force_N`. 각 행의 `cell_excess_m`는 칸 경계를 벗어난 거리, `other_visible_gap_mm`는 표시 표면까지의 거리다. |

## 카메라와 모델

- `camera.json`, `views.json`과 `*_candidates.csv`에는 15개 과제의 후보 선택용 150개 시연과 별도 확인용 60개 시연이 들어 있다. `steps`의 11개 영상 시각에서 `columns` 순으로 첫 대상의 가시 픽셀 수를 `pixels`에 기록했다. `clearance_m`는 카메라 중심과 팔 사이의 간격 지표다. `depth`는 첫 접촉 시각(100 Hz), 직후 영상 번호(20 Hz), 손목 영상의 대상 픽셀 수, 195–2,000 mm와 70–2,000 mm에서 유효한 대상 픽셀 수 순이다.
- `by_task.csv`는 부위별 접촉 집계, `G2_*.csv`는 접시 과제 시점 비교, `Heat_*.csv`는 온도 대조의 가림과 시작 조건을 담는다. 이전 버전의 `compiled.json`의 한 행은 과제 기록 이름, 장착 전·후 기준점 수, 충돌 및 표시용 기하 요소 수다.
- `Heat_readings.csv`는 같은 배치의 첫 외부 A 화면 식별값 `rgb_sha`, 가장 따뜻하게 지정한 위치 `hot`(앞·가운데·뒤 0, 1, 2)와 세 그릇에 대응하는 열화상 영역 중앙값 `median0_C, median1_C, median2_C`다. 파일의 해시는 배치별 첫 영상에 대한 값 하나를 공유한다. 합성 후 픽셀의 일치 여부는 기존 기록을 만들 때 별도로 검사했다.
- [저장된 통계](../../tests/check_evidence.py), [좌우·시점별 합산](../../tests/check_registration.py), [웹 프레임](../../tests/check_readouts.py)을 검사한다. [물체 표면 거리](../../tests/check_surfaces.py)는 libigl과 설치된 원본 모델로 접촉점별 거리를 다시 계산한다. 접촉을 새로 만들거나 영상을 재생성하지 않는다.
