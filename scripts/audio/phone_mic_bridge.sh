#!/usr/bin/env bash
set -euo pipefail

PHONE_HOST="tapas-aoi-neko.local"
FALLBACK_IP="10.0.0.206"
PHONE_PORT="5555"

RESOLVED_IP=$(getent hosts "$PHONE_HOST" 2>/dev/null | awk '{ print $1 }' || true)
if [[ -z "${RESOLVED_IP}" ]]; then
  RESOLVED_IP="${FALLBACK_IP}"
fi

if ! pw-cli list-objects Node 2>/dev/null | grep -q 'node.name = "phone_mic"'; then
  pw-loopback -n phone_mic_loop --capture-props="media.class=Audio/Sink node.name=phone_mic node.description=PhoneMic" --playback-props="media.class=Audio/Source node.name=phone_mic_src node.description=PhoneMicSource" &
  sleep 1
fi

# Auto-reconnect ADB loop on port 5555 and stream audio into PipeWire virtual loopback
while true; do
  until adb connect "${RESOLVED_IP}:${PHONE_PORT}" 2>/dev/null | grep -q 'connected'; do
    sleep 2
  done
  PULSE_SINK=phone_mic PIPEWIRE_NODE=phone_mic scrcpy -s "${RESOLVED_IP}:${PHONE_PORT}" --no-video --no-window --audio-source=mic || true
  sleep 2
done
