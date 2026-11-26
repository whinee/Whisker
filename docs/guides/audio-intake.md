# Mobile Audio Intake Guide

Whisker provides a low-latency, wireless microphone intake bridge that routes audio captured by an Android mobile device directly into the host Linux PipeWire audio system. This allows the mobile device to function as a wireless recording input for local speech-to-text models (faster-whisper), voice memos, and communications applications without third-party cloud streaming.

---

## 1. Architectural Topology

The audio bridge consists of a PipeWire virtual null sink, an adb TCP/IP stream, and a managed systemd user daemon:

```
┌──────────────────────────┐             Wi-Fi (TCP Port 5555)             ┌───────────────────────────────────┐
│ Android Mobile Device    │──────────────────────────────────────────────▶│ Linux Host Workstation            │
│ (tapas-aoi-neko)         │        scrcpy raw microphone stream           │                                   │
│ IP: 10.0.0.206 / mDNS    │                                               │   ┌───────────────────────────┐   │
└──────────────────────────┘                                               │   │ scrcpy Client Process     │   │
                                                                           │   │ (PULSE_SINK=phone_mic)    │   │
                                                                           │   └─────────────┬─────────────┘   │
                                                                           │                 │                 │
                                                                           │                 ▼                 │
                                                                           │   ┌───────────────────────────┐   │
                                                                           │   │ PipeWire Null Sink        │   │
                                                                           │   │ (phone_mic_sink)          │   │
                                                                           │   └─────────────┬─────────────┘   │
                                                                           │                 │                 │
                                                                           │                 ▼                 │
                                                                           │   ┌───────────────────────────┐   │
                                                                           │   │ PipeWire Remap Source     │   │
                                                                           │   │ (phone_mic recording node)│   │
                                                                           │   └─────────────┬─────────────┘   │
                                                                           │                 │                 │
                                                                           │                 ▼                 │
                                                                           │   ┌───────────────────────────┐   │
                                                                           │   │ faster-whisper / Obsidian │   │
                                                                           │   │ Speech-to-Text Pipeline   │   │
                                                                           │   └───────────────────────────┘   │
                                                                           └───────────────────────────────────┘
```

### Key Invariants:
1. **Persistent Virtual Sink:** The PipeWire null sink exists independently of the adb connection. If the phone disconnects or moves out of Wi-Fi range, downstream applications do not crash or lose their audio input source.
2. **Dynamic mDNS Resolution with Static Fallback:** The bridge first attempts to resolve the phone hostname via mDNS (`tapas-aoi-neko.local`). If mDNS lookup fails, it falls back to the configured static IP address (`10.0.0.206`).
3. **Automatic Reconnection Loop:** When Wi-Fi drops, the bridge process retries the adb connection every two seconds until re-established.

---

## 2. Prerequisites & Host Packages

Ensure the required audio and Android tools are installed on your workstation:

```bash
# On Fedora:
sudo dnf install pipewire-pulseaudio pulseaudio-utils scrcpy android-tools

# On Ubuntu / Debian:
sudo apt install pipewire-pulse pulseaudio-utils scrcpy adb
```

Enable wireless debugging or adb TCP/IP on the Android device:
```bash
# Connect phone via USB initially and enable TCP/IP port 5555:
adb tcpip 5555
```

---

## 3. Virtual Audio Sink Initialization (`phone-mic-setup.sh`)

The script `deploy/infra/phone-mic-setup.sh` idempotently checks for existing PipeWire nodes and registers the virtual source:

```bash
#!/usr/bin/env bash
set -euo pipefail

SINK_NAME="phone_mic_sink"
SOURCE_NAME="phone_mic"

# Create null sink if not present
if ! pactl list short sinks | awk '{print $2}' | grep -qx "${SINK_NAME}"; then
    pactl load-module module-null-sink "sink_name=${SINK_NAME}" \
        "sink_properties=device.description=phone_mic_sink"
fi

# Remap monitor of null sink to an audio capture source
if ! pactl list short sources | awk '{print $2}' | grep -qx "${SOURCE_NAME}"; then
    pactl load-module module-remap-source "master=${SINK_NAME}.monitor" \
        "source_name=${SOURCE_NAME}" "source_properties=device.description=Phone_Mic"
fi
```

Test manually:
```bash
bash deploy/infra/phone-mic-setup.sh
pactl list short sources | grep phone_mic
```

---

## 4. Bridge Daemon Script (`phone_mic_bridge.sh`)

The bridge script (`scripts/audio/phone_mic_bridge.sh`) automates mDNS resolution, loopback sink verification, and persistent `scrcpy` capture:

```bash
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
  pw-loopback -n phone_mic_loop \
    --capture-props="media.class=Audio/Sink node.name=phone_mic node.description=PhoneMic" \
    --playback-props="media.class=Audio/Source node.name=phone_mic_src node.description=PhoneMicSource" &
  sleep 1
fi

while true; do
  until adb connect "${RESOLVED_IP}:${PHONE_PORT}" 2>/dev/null | grep -q 'connected'; do
    sleep 2
  done
  PULSE_SINK=phone_mic PIPEWIRE_NODE=phone_mic scrcpy -s "${RESOLVED_IP}:${PHONE_PORT}" \
    --no-video --no-window --audio-source=mic || true
  sleep 2
done
```

---

## 5. Systemd User Service Configuration

To run the audio bridge continuously on login, install the systemd user service unit from `deploy/infra/phone-mic.service`:

```ini
[Unit]
Description=Phone scrcpy microphone bridge into PipeWire source phone_mic
After=pipewire.service network-online.target
Wants=pipewire.service network-online.target

[Service]
Type=simple
Environment=PULSE_SINK=phone_mic_sink
ExecStartPre=/usr/bin/env bash "%h/.local/bin/phone-mic-setup.sh"
ExecStartPre=-/usr/bin/adb connect 10.0.0.206:5555
ExecStart=/usr/bin/scrcpy --serial=10.0.0.206:5555 --no-video --no-control --no-window --audio-source=mic
Restart=always
RestartSec=5s
Nice=10

[Install]
WantedBy=default.target
```

### Installation Steps:
```bash
# 1. Copy setup script to user path
mkdir -p ~/.local/bin ~/.config/systemd/user
cp deploy/infra/phone-mic-setup.sh ~/.local/bin/phone-mic-setup.sh
chmod +x ~/.local/bin/phone-mic-setup.sh

# 2. Copy and enable systemd user service
cp deploy/infra/phone-mic.service ~/.config/systemd/user/phone-mic.service
systemctl --user daemon-reload
systemctl --user enable --now phone-mic.service
```

---

## 6. Verification & Audio Testing

Verify that the service is running and audio is routing properly:

```bash
# Check service status
systemctl --user status phone-mic.service

# Verify PipeWire recording source
pactl list short sources | grep phone_mic

# Record a 5-second test clip to verify microphone intake
pw-record --target=phone_mic /tmp/test-mic.wav
pw-play /tmp/test-mic.wav
```
