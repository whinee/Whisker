#!/usr/bin/env bash
# ==============================================================================
# WhiskerTalk Dropdown Scratchpad Toggle for i3wm (DESK-005, DESK-014)
#
# Toggles floating dropdown scratchpad window with WM_CLASS="whiskertalk-scratchpad".
# Saves previous active window ID on invocation and restores focus upon dismissal.
# ==============================================================================

set -euo pipefail

SCRATCHPAD_CLASS="whiskertalk-scratchpad"
STATE_FILE="${XDG_RUNTIME_DIR:-/tmp}/whiskertalk_scratchpad_${UID:-$(id -u)}.state"

toggle_scratchpad() {
  if ! command -v i3-msg >/dev/null 2>&1; then
    echo "i3-msg not available; scratchpad toggle requires running i3wm" >&2
    return 0
  fi

  # Query current focused window
  local focused_info
  focused_info=$(i3-msg -t get_tree 2>/dev/null || true)

  # Check if scratchpad is currently focused
  local is_scratchpad_focused=0
  if echo "${focused_info}" | grep -q "\"window_properties\":.*\"class\":\"${SCRATCHPAD_CLASS}\".*\"focused\":true"; then
    is_scratchpad_focused=1
  fi

  if [[ ${is_scratchpad_focused} -eq 1 ]]; then
    # Scratchpad is currently focused: hide it and restore previous active window (DESK-014)
    i3-msg "[class=\"(?i)${SCRATCHPAD_CLASS}\"] move scratchpad" >/dev/null 2>&1 || true
    if [[ -f "${STATE_FILE}" ]]; then
      local prev_win
      prev_win=$(cat "${STATE_FILE}")
      if [[ "${prev_win}" =~ ^[0-9]+$ ]]; then
        i3-msg "[id=\"${prev_win}\"] focus" >/dev/null 2>&1 || true
      fi
      rm -f "${STATE_FILE}"
    fi
  else
    # Scratchpad is hidden or unfocused: record current window ID before showing scratchpad
    local cur_win
    cur_win=$(echo "${focused_info}" | grep -o '{"id":[0-9]*,"name":[^}]*,"focused":true}' | grep -o '"id":[0-9]*' | cut -d: -f2 | head -n1 || true)
    if [[ -n "${cur_win}" ]]; then
      echo "${cur_win}" > "${STATE_FILE}"
    fi

    # Show scratchpad window
    i3-msg "[class=\"(?i)${SCRATCHPAD_CLASS}\"] scratchpad show, focus" >/dev/null 2>&1 || true
  fi
}

if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
  toggle_scratchpad
fi
