#!/usr/bin/env bash
# publish_ghcr.sh: Build, tag, and publish WhiskerLedger Docker image to GitHub Container Registry.
#
# Usage:
#   ./scripts/publish_ghcr.sh [--push] [--dry-run]
#
# Options:
#   --push      Push tags to ghcr.io after building. Default is local build only (push guard).
#   --dry-run   Print build and push actions without invoking docker.
#   -h, --help  Display this help message and exit.

set -euo pipefail

PUSH=false
DRY_RUN=false

for arg in "$@"; do
    case "${arg}" in
        --push)
            PUSH=true
            ;;
        --dry-run)
            DRY_RUN=true
            ;;
        -h|--help)
            echo "Usage: $0 [--push] [--dry-run]"
            echo ""
            echo "Options:"
            echo "  --push      Push tags to ghcr.io after building (guarded by default)"
            echo "  --dry-run   Show commands without running them"
            echo "  -h, --help  Show this help message"
            exit 0
            ;;
        *)
            echo "Error: Unknown argument '${arg}'" >&2
            echo "Usage: $0 [--push] [--dry-run]" >&2
            exit 1
            ;;
    esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PACKAGE_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

PYPROJECT_PATH="${PACKAGE_DIR}/pyproject.toml"
DOCKERFILE_PATH="${PACKAGE_DIR}/Dockerfile"

if [ ! -f "${PYPROJECT_PATH}" ]; then
    echo "Error: pyproject.toml not found at ${PYPROJECT_PATH}" >&2
    exit 1
fi

if [ ! -f "${DOCKERFILE_PATH}" ]; then
    echo "Error: Dockerfile not found at ${DOCKERFILE_PATH}" >&2
    exit 1
fi

VERSION="$(sed -n 's/^version = "\(.*\)"/\1/p' "${PYPROJECT_PATH}" | head -n 1)"
if [ -z "${VERSION}" ]; then
    echo "Error: Failed to extract project version from ${PYPROJECT_PATH}" >&2
    exit 1
fi

GIT_SHA="$(git -C "${PACKAGE_DIR}" rev-parse --short HEAD 2>/dev/null || echo "unknown")"

IMAGE_NAME="ghcr.io/whinee/whiskerledger"
TAG_LATEST="${IMAGE_NAME}:latest"
TAG_VERSION="${IMAGE_NAME}:${VERSION}"
TAG_SHA="${IMAGE_NAME}:${GIT_SHA}"

TAG_ARGS=(-t "${TAG_LATEST}" -t "${TAG_VERSION}")
TAGS_TO_PUSH=("${TAG_LATEST}" "${TAG_VERSION}")

if [ "${GIT_SHA}" != "unknown" ]; then
    TAG_ARGS+=(-t "${TAG_SHA}")
    TAGS_TO_PUSH+=("${TAG_SHA}")
fi

echo "=================================================="
echo "WhiskerLedger GHCR Build and Release"
echo "=================================================="
echo "Package directory: ${PACKAGE_DIR}"
echo "Extracted version: ${VERSION}"
echo "Git short SHA:     ${GIT_SHA}"
echo "Target image:      ${IMAGE_NAME}"
echo "Tags to generate:"
for tag in "${TAGS_TO_PUSH[@]}"; do
    echo "  - ${tag}"
done
echo "Push guard active: $(if [ "${PUSH}" = true ]; then echo "DISABLED (--push provided)"; else echo "ENABLED (local build only)"; fi)"
echo "=================================================="

BUILD_CMD=(docker build -f "${DOCKERFILE_PATH}" "${TAG_ARGS[@]}" "${PACKAGE_DIR}")

if [ "${DRY_RUN}" = true ]; then
    echo "[dry-run] ${BUILD_CMD[*]}"
    if [ "${PUSH}" = true ]; then
        for tag in "${TAGS_TO_PUSH[@]}"; do
            echo "[dry-run] docker push ${tag}"
        done
    fi
    exit 0
fi

echo "Executing build: ${BUILD_CMD[*]}"
"${BUILD_CMD[@]}"
echo "Docker build completed successfully."

if [ "${PUSH}" = true ]; then
    echo ""
    echo "Pushing images to ghcr.io..."
    for tag in "${TAGS_TO_PUSH[@]}"; do
        echo "Pushing ${tag}..."
        docker push "${tag}"
    done
    echo "Successfully pushed all tags to ghcr.io."
else
    echo ""
    echo "Push guard: Images built and tagged locally. Pushes to GHCR were skipped."
    echo "To push these images to GitHub Container Registry, re-run with --push:"
    echo "  $0 --push"
fi
