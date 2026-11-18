#!/usr/bin/env bash
# Idempotent setup for the phone_mic PipeWire loopback source used by phone-mic.service.
# Creates a null sink (phone_mic_sink) and exposes its monitor as the source phone_mic.
# Safe to re-run: existing modules are detected and left in place.
set -euo pipefail

SINK_NAME="phone_mic_sink"
SOURCE_NAME="phone_mic"

if ! command -v pactl >/dev/null 2>&1; then
    echo "pactl not found. Install pipewire-pulseaudio or pulseaudio-utils." >&2
    exit 1
fi

if ! pactl list short sinks | awk '{print $2}' | grep -qx "${SINK_NAME}"; then
    pactl load-module module-null-sink "sink_name=${SINK_NAME}" \
        "sink_properties=device.description=phone_mic_sink"
    echo "Loaded null sink ${SINK_NAME}."
else
    echo "Null sink ${SINK_NAME} already present."
fi

if ! pactl list short sources | awk '{print $2}' | grep -qx "${SOURCE_NAME}"; then
    pactl load-module module-remap-source "master=${SINK_NAME}.monitor" \
        "source_name=${SOURCE_NAME}" "source_properties=device.description=Phone_Mic"
    echo "Loaded remap source ${SOURCE_NAME}."
else
    echo "Source ${SOURCE_NAME} already present."
fi
