#!/usr/bin/env bash
#
# Build the offline bundle for an air-gapped OCMS server.
# Run this on a machine WITH internet access, from anywhere:
#
#   ./deploy/make-bundle.sh                 # tags images "latest"
#   ./deploy/make-bundle.sh 2026.11.14      # explicit tag, use the same value
#                                           # in OCMS_IMAGE_TAG on the server
#
# It produces deploy/images/ocms-images-<tag>.tar.gz plus a SHA-256 file.
# Copy deploy/ (including images/) to the server and run:
#
#   sudo ./setup.sh --offline --lan-ip 192.168.1.100

set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
IMAGE_DIR="${SCRIPT_DIR}/images"
TAG="${1:-latest}"

command -v docker >/dev/null 2>&1 || { echo "docker is required" >&2; exit 1; }

mkdir -p "$IMAGE_DIR"
ARCHIVE="${IMAGE_DIR}/ocms-images-${TAG}.tar.gz"

echo "[bundle] Building backend image"
docker build -f "${SCRIPT_DIR}/backend.Dockerfile" -t "ocms-backend:${TAG}" "${REPO_ROOT}/backend"

echo "[bundle] Building frontend image"
docker build -f "${SCRIPT_DIR}/frontend.Dockerfile" -t "ocms-frontend:${TAG}" "${REPO_ROOT}/frontend"

echo "[bundle] Pulling runtime base images"
docker pull postgres:16-alpine
docker pull redis:7-alpine

echo "[bundle] Saving to ${ARCHIVE}"
docker save \
    "ocms-backend:${TAG}" \
    "ocms-frontend:${TAG}" \
    postgres:16-alpine \
    redis:7-alpine \
    | gzip -1 > "$ARCHIVE"

(cd "$IMAGE_DIR" && sha256sum "$(basename "$ARCHIVE")" > "$(basename "$ARCHIVE").sha256")

echo "[bundle] Done: ${ARCHIVE} ($(du -h "$ARCHIVE" | cut -f1))"
echo "[bundle] Copy the whole deploy/ directory to the server, then run setup.sh --offline"
