#!/usr/bin/env bash
# Listing and describing a benchmark do not import a simulator or create an episode.
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
case "${1:-help}" in
  help|-h|--help)
    cat <<'HELP'
센서 스킬북 · 시뮬레이션 벤치마크
  bash benchmark.sh setup                의존성 설치와 LIBERO 소스 준비
  bash benchmark.sh list                 LIBERO 과제 이름과 번호 130개
  bash benchmark.sh list --selected      대표 과제 15개
  bash benchmark.sh info O1              LIBERO 기본 규격. 외부 A·B, 손목 RGB와 깊이 256×256
  bash benchmark.sh info O1 --resolution 128   같은 카메라의 128×128 비교 규격 확인
  bash benchmark.sh info O1 --geometry stock   원본 충돌 형상으로 설정 확인
  bash benchmark.sh info Heat --mode B    사선 RGB를 쓰는 고정 구성 확인
  bash benchmark.sh info Heat --mode B --fixed look_left,sense_heat,feel_contact,listen
  bash benchmark.sh info M3L --tactile skillbook77  핀 삽입의 같은 패드 형식, 동작마다 11개 시점
  bash benchmark.sh info lab             실험대 설정 확인
  bash benchmark.sh info Heat            열화상 대조 조건 확인
  bash benchmark.sh info M3L             핀 삽입 설정 확인

위 명령은 에피소드를 시작하지 않습니다. 나중에 센서 연결을 열 때는 README.md의 open 항목을 참조하세요.
HELP
    ;;
  setup) export WITH_DEMO=0;exec bash run.sh setup;;
  list|info|open)
    py=python3
    if [ -x .venv/bin/python ];then py=.venv/bin/python;fi
    exec "$py" -B benchmark.py "$@";;
  *) printf '알 수 없는 명령입니다. bash benchmark.sh help 로 확인하세요.\n' >&2;exit 2;;
esac
