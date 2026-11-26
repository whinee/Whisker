#!/usr/bin/env bash
# ==============================================================================
# Whisker i3wm Keybindings & Workspace Configuration (DESK-003, DESK-004, DESK-019)
#
# Workspaces:
# WS1: Terminal / WhiskerCLI
# WS2: Browser
# WS3: WhiskerWork / WhiskerDesktop
# WS4: Music / Sound
# ==============================================================================

set -euo pipefail

apply_i3_config() {
  local target_config="${1:-${HOME}/.config/i3/config.d/50-whisker.conf}"
  mkdir -p "$(dirname "${target_config}")"

  cat << 'EOF' > "${target_config}"
# Whisker Workspace Assignments (DESK-003)
set $ws1 "1: Terminal"
set $ws2 "2: Browser"
set $ws3 "3: WhiskerWork"
set $ws4 "4: Music"

bindsym $mod+1 workspace number $ws1
bindsym $mod+2 workspace number $ws2
bindsym $mod+3 workspace number $ws3
bindsym $mod+4 workspace number $ws4

bindsym $mod+Shift+1 move container to workspace number $ws1
bindsym $mod+Shift+2 move container to workspace number $ws2
bindsym $mod+Shift+3 move container to workspace number $ws3
bindsym $mod+Shift+4 move container to workspace number $ws4

# Audio & Media Controls via playerctl (DESK-004)
bindsym XF86AudioPlay exec --no-startup-id playerctl play-pause
bindsym XF86AudioPause exec --no-startup-id playerctl pause
bindsym XF86AudioNext exec --no-startup-id playerctl next
bindsym XF86AudioPrev exec --no-startup-id playerctl previous
bindsym XF86AudioRaiseVolume exec --no-startup-id wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%+
bindsym XF86AudioLowerVolume exec --no-startup-id wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-
bindsym XF86AudioMute exec --no-startup-id wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle

# WM_CLASS Routing Rules for Whisker Windows (DESK-019)
assign [class="(?i)whiskerwork|whiskerdesktop"] $ws3
assign [class="(?i)whiskermusic|feishin|spotify"] $ws4
for_window [class="(?i)whiskertalk-scratchpad"] floating enable, move scratchpad, border pixel 2
EOF

  chmod 0644 "${target_config}"
  if command -v i3-msg >/dev/null 2>&1; then
    i3-msg reload >/dev/null 2>&1 || true
  fi
}

if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
  apply_i3_config "${1:-${HOME}/.config/i3/config.d/50-whisker.conf}"
fi
