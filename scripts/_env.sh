# shellcheck shell=bash
# =============================================================================
# _env.sh - Ambiente comum dos scripts (fonte: `source scripts/_env.sh`).
#
# Tres modos de execucao, escolhidos automaticamente:
#   1. CHAMPIONCHIP_NATIVE=1   -> ferramentas instaladas no proprio host
#                                 (ex.: GitHub Actions, ver .github/workflows)
#   2. Linux/macOS com Docker  -> monta o projeto direto no container
#   3. Windows (Git Bash)      -> espelha o projeto em $CHAMPIONCHIP_MIRROR (a pasta do
#                                 Google Drive nao aceita bind mount no Docker
#                                 Desktop) e traz as evidencias de volta
#                                 (ver docs/governance/DECISIONS.md ADR-007)
#
# Uso: in_env "<comando>" [argumentos extras do docker run...]
# =============================================================================
PROJDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# Espelho local (Windows): fora do C: (regra de temporarios do host) e SEM
# espaco no caminho, porque o OpenLane monta o mesmo caminho nos containers
# aninhados e as ferramentas (TCL/Yosys) nao aceitam espaco. Ate 10/2026 era
# C:/tmp/championchip-build (ADR-007/012); ver ADR-021.
MIRROR_WIN="${CHAMPIONCHIP_MIRROR:-D:/ccbuild/championchip-build}"
MIRROR_DRIVE="$(printf '%s' "${MIRROR_WIN:0:1}" | tr 'A-Z' 'a-z')"
MIRROR_POSIX="/${MIRROR_DRIVE}${MIRROR_WIN:2}"           # /d/ccbuild/...
MIRROR_VM="/run/desktop/mnt/host${MIRROR_POSIX}"          # o mesmo, visto pela VM do Docker Desktop
IMAGE="${CHAMPIONCHIP_IMAGE:-championchip-dev:latest}"
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*) ON_WINDOWS=1 ;;
  *) ON_WINDOWS=0 ;;
esac

in_env() {
  local cmd="$1"; shift
  if [ "${CHAMPIONCHIP_NATIVE:-0}" = 1 ]; then
    (cd "$PROJDIR" && bash -c "$cmd")
    return $?
  fi
  local src="$PROJDIR"
  if [ "$ON_WINDOWS" = 1 ]; then
    export MSYS_NO_PATHCONV=1
    bash "$PROJDIR/scripts/sync_mirror.sh" to >/dev/null
    src="$MIRROR_WIN"
  fi
  docker run --rm -v "$src:/work" -w /work "$@" "$IMAGE" bash -c "$cmd"
  local rc=$?
  if [ "$ON_WINDOWS" = 1 ]; then
    bash "$PROJDIR/scripts/sync_mirror.sh" from >/dev/null
  fi
  return $rc
}
