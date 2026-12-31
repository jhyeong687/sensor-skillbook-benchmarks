#!/usr/bin/env bash
# A project-local install and launcher. No global pip installs or shell edits.
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export SKILLBOOK_WORK="${SKILLBOOK_WORK:-$PWD/cache}"
export MPLCONFIGDIR="$SKILLBOOK_WORK/mpl" NUMBA_CACHE_DIR="$SKILLBOOK_WORK/numba"
export PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1
if [ "$(uname -s)" = Linux ];then export MUJOCO_GL="${MUJOCO_GL:-egl}";fi
action=${1:-help}
if [ "$#" -ge 1 ];then shift;fi
mkdir -p "$SKILLBOOK_WORK" runs
install_env() {
  local env_dir="$1" file="$2" py
  py="$env_dir/bin/python"
  if [ ! -x "$py" ];then
    if command -v uv >/dev/null;then
      uv venv --python 3.11 --no-project "$env_dir"
    elif command -v python3.11 >/dev/null;then
      python3.11 -m venv "$env_dir"
    else
      echo 'Python 3.11 또는 uv가 필요합니다. README.md의 설치 항목을 확인하세요.' >&2
      exit 2
    fi
    [ -x "$py" ] || exit 2
  fi
  "$py" -c 'import sys; assert sys.version_info[:2]==(3,11), "Python 3.11 required"'
  if ! cmp -s "$file" "$env_dir/.pinned";then
    if command -v uv >/dev/null;then uv pip install --python "$py" -r "$file"
    else "$py" -m pip install -r "$file"; fi
    cp "$file" "$env_dir/.pinned"
  fi
}
setup_suite() {
  install_env .venv requirements.txt
  .venv/bin/python prepare.py
}
setup_insert() {
  install_env env-m3l requirements-m3l.txt
}
ensure_grid() {
  .venv/bin/python -c 'from kit.grid_build import load;print("Touch plugin",load())'
}
auto_out() {
  local folder=runs/"$1"-"$(date +%Y%m%d-%H%M%S)"-$$
  printf '%s\n' "$folder"
}
case "$action" in
  setup)
    setup_suite;ensure_grid;setup_insert;;
  api|m3l-api)
    options=()
    case " $* " in *" --out "*|*" --out="*) ;; *)
      unique=$(auto_out "$action")
      options=(--out "$unique")
      echo "Saving sensor arrays and session under $unique" >&2;;
    esac
    if [[ "$action" == api ]];then
      setup_suite >&2
      exec .venv/bin/python -u -m kit.bridge ${options[@]+"${options[@]}"} "$@"
    else
      setup_insert >&2
      exec env-m3l/bin/python -u extras/m3l_interface.py ${options[@]+"${options[@]}"} "$@"
    fi;;
  help|-h|--help) exec bash benchmark.sh help;;
  *) echo 'Use bash benchmark.sh help' >&2;exit 2;;
esac
