#!/usr/bin/env bash
# ==============================================================================
# Whisker Dedicated Desktop Application Launcher (cezanne-shiroi-neko / i3wm)
#
# Launches Whisker as a dedicated, standalone application window.
# Supports Castlabs Electron shell, Chrome/Chromium/Brave PWA app mode,
# or Firefox dedicated window mode with explicit X11 WM_CLASS routing for i3wm.
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

# Configuration defaults
WHISKER_PORT="${WHISKER_PORT:-3000}"
WHISKER_HOST="${WHISKER_HOST:-127.0.0.1}"
DEFAULT_URL="http://${WHISKER_HOST}:${WHISKER_PORT}"
APP_URL="${WHISKER_URL:-$DEFAULT_URL}"
WINDOW_TYPE="${WINDOW_TYPE:-WhiskerApp}"
MODE="${MODE:-split-horizontal}"
PREFERRED_RUNTIME="${WHISKER_RUNTIME:-auto}"

# Parse optional command-line flags
while [[ $# -gt 0 ]]; do
  case "$1" in
    --url=*)
      APP_URL="${1#*=}"
      shift
      ;;
    --url)
      APP_URL="$2"
      shift 2
      ;;
    --window-type=*)
      WINDOW_TYPE="${1#*=}"
      shift
      ;;
    --window-type)
      WINDOW_TYPE="$2"
      shift 2
      ;;
    --mode=*)
      MODE="${1#*=}"
      shift
      ;;
    --mode)
      MODE="$2"
      shift 2
      ;;
    --runtime=*)
      PREFERRED_RUNTIME="${1#*=}"
      shift
      ;;
    --runtime)
      PREFERRED_RUNTIME="$2"
      shift 2
      ;;
    -h|--help)
      echo "Usage: launch_app.sh [OPTIONS]"
      echo "Options:"
      echo "  --url <URL>              Target URL (default: http://127.0.0.1:3000)"
      echo "  --window-type <TYPE>     X11 WM_CLASS hint (WhiskerApp, WhiskerWork, WhiskerChat, WhiskerCode)"
      echo "  --mode <MODE>            Electron layout mode (split-horizontal, split-vertical, single-work, etc.)"
      echo "  --runtime <RUNTIME>      Force runtime: auto, electron, chrome, chromium, brave, firefox"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

# Profile path for isolated browser PWA state
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
BROWSER_PROFILE_DIR="${DATA_HOME}/whisker/pwa-profile"
mkdir -p "${BROWSER_PROFILE_DIR}"

launch_electron() {
  local electron_bin="${ELECTRON_BIN:-electron}"
  if command -v "$electron_bin" >/dev/null 2>&1 && [[ -d "${REPO_ROOT}/desktop" ]]; then
    echo "[WhiskerLauncher] Launching via Castlabs Electron shell (${WINDOW_TYPE})..."
    exec "$electron_bin" "${REPO_ROOT}/desktop" "--mode=${MODE}" "--window-type=${WINDOW_TYPE}"
  elif command -v uv >/dev/null 2>&1 && [[ -f "${REPO_ROOT}/pyproject.toml" ]]; then
    echo "[WhiskerLauncher] Launching via Whisker CLI desktop command..."
    exec uv --directory "${REPO_ROOT}" run whisker desktop "--mode=${MODE}" "--window-type=${WINDOW_TYPE}"
  fi
  return 1
}

launch_chromium_pwa() {
  local browser_bin="$1"
  echo "[WhiskerLauncher] Launching via Chromium PWA mode (${browser_bin}, class=${WINDOW_TYPE})..."
  exec "$browser_bin" \
    "--app=${APP_URL}" \
    "--class=${WINDOW_TYPE}" \
    "--name=${WINDOW_TYPE}" \
    "--user-data-dir=${BROWSER_PROFILE_DIR}" \
    "--no-first-run" \
    "--no-default-browser-check" \
    "--disable-features=Translate" \
    "--enable-features=RunAllCompositorStagesBeforeDraw"
}

launch_firefox_pwa() {
  local firefox_bin="$1"
  echo "[WhiskerLauncher] Launching via Firefox window mode (${firefox_bin}, class=${WINDOW_TYPE})..."
  exec "$firefox_bin" \
    --new-window "${APP_URL}" \
    --class "${WINDOW_TYPE}"
}

# Runtime selection and execution
if [[ "$PREFERRED_RUNTIME" == "electron" ]]; then
  launch_electron || { echo "[WhiskerLauncher] Error: Electron runtime requested but unavailable" >&2; exit 1; }
elif [[ "$PREFERRED_RUNTIME" == "chrome" ]] || [[ "$PREFERRED_RUNTIME" == "chromium" ]] || [[ "$PREFERRED_RUNTIME" == "brave" ]]; then
  if command -v "$PREFERRED_RUNTIME" >/dev/null 2>&1; then
    launch_chromium_pwa "$(command -v "$PREFERRED_RUNTIME")"
  else
    echo "[WhiskerLauncher] Error: Requested browser '$PREFERRED_RUNTIME' not found" >&2
    exit 1
  fi
elif [[ "$PREFERRED_RUNTIME" == "firefox" ]]; then
  if command -v firefox >/dev/null 2>&1; then
    launch_firefox_pwa "$(command -v firefox)"
  else
    echo "[WhiskerLauncher] Error: Firefox not found" >&2
    exit 1
  fi
else
  # Auto-detection cascade: Electron -> Google Chrome -> Chromium -> Brave -> Firefox
  if launch_electron 2>/dev/null; then
    exit 0
  fi

  for candidate in google-chrome-stable google-chrome chromium-browser chromium brave-browser brave; do
    if command -v "$candidate" >/dev/null 2>&1; then
      launch_chromium_pwa "$(command -v "$candidate")"
    fi
  done

  if command -v firefox >/dev/null 2>&1; then
    launch_firefox_pwa "$(command -v firefox)"
  fi

  echo "[WhiskerLauncher] Error: No suitable graphical runtime (Electron, Chromium, or Firefox) found on system." >&2
  exit 1
fi
