#!/usr/bin/env bash
#
# Build the handover archive for the Army IT department.
# Run this on the developer machine from the repository root:
#
#   ./package_release.sh
#   OCMS_VERSION=1.1 ./package_release.sh
#
# The archive contains only what the target server needs to run OCMS:
# backend/ and frontend/ source, deploy/ (compose file, Dockerfiles, nginx
# configs, installation and update scripts). Development state and
# machine-specific secrets are excluded on purpose:
#   .git, node_modules, virtualenvs, caches, build output,
#   deploy/.env, deploy/certs, deploy/images, deploy/backups
# The installation wizard generates the configuration and TLS certificate on
# the server, so no secret ever travels in the ZIP.

set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
VERSION="${OCMS_VERSION:-1.0}"
NAME="ocms_production_bundle_v${VERSION}"
HANDOVER_DIR="${ROOT}/handover"
OUT="${HANDOVER_DIR}/${NAME}.zip"
STAGE="$(mktemp -d "${TMPDIR:-/tmp}/ocms-release.XXXXXX")"

log()  { printf '\033[1;32m[release]\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31m[release]\033[0m %s\n' "$*" >&2; exit 1; }

cleanup() {
    rm -rf "$STAGE"
}
trap cleanup EXIT

# Directories and file names that must never reach the handover archive.
# Patterns without a slash match that component at any depth.
EXCLUDES=(
    .git .gitignore
    node_modules
    .venv venv env
    __pycache__ .pytest_cache .ruff_cache .mypy_cache
    .coverage coverage htmlcov
    .vite dist build .next
    .env
    certs images backups
    ocms_backend.egg-info
    handover
    '*.log' '*.pyc' '*.dump' '*.sql.gz'
    "${NAME}.zip"
)

build_archive() {
    local -a tar_args=()
    local exclude

    for exclude in "${EXCLUDES[@]}"; do
        tar_args+=("--exclude=${exclude}")
    done
    # The development compose stack at the repository root is not part of the
    # production release; deploy/docker-compose.yml is.
    tar_args+=("--exclude=./docker-compose.yml")

    log "Staging into ${STAGE}/${NAME}"
    mkdir -p "${STAGE}/${NAME}"
    tar -C "$ROOT" -cf - "${tar_args[@]}" . | tar -C "${STAGE}/${NAME}" -xf -
}

verify_staging() {
    local path

    for path in \
        deploy/docker-compose.yml \
        deploy/backend.Dockerfile \
        deploy/frontend.Dockerfile \
        deploy/nginx.conf \
        deploy/nginx.http.conf \
        deploy/setup.sh \
        deploy/install_wizard.sh \
        deploy/update_ocms.sh \
        deploy/make-bundle.sh \
        backend/app/main.py \
        backend/alembic.ini \
        backend/alembic/env.py \
        backend/requirements.txt \
        frontend/package.json \
        frontend/package-lock.json \
        frontend/index.html \
        frontend/vite.config.ts \
        frontend/src/main.tsx; do
        [ -f "${STAGE}/${NAME}/${path}" ] || die "the release is missing ${path}"
    done

    if find "${STAGE}/${NAME}" \( -name '.env' -o -name '*.key' -o -name '*.pem' \) -print -quit | grep -q .; then
        die "a secret file (.env/.key/.pem) reached the staging directory"
    fi

    if find "${STAGE}/${NAME}" -type d \
        \( -name 'node_modules' -o -name '.venv' -o -name '__pycache__' -o -name '.git' \) \
        -print -quit | grep -q .; then
        die "development directories reached the staging directory"
    fi

    # Ensure the scripts are executable for anyone unpacking on Linux.
    find "${STAGE}/${NAME}" -type f -name '*.sh' -exec chmod +x {} +
    log "Staged contents verified"
}

compress() {
    mkdir -p "$HANDOVER_DIR"
    rm -f "$OUT"

    if command -v zip >/dev/null 2>&1; then
        log "Compressing with zip"
        ( cd "$STAGE" && zip -qr "$OUT" "$NAME" )
    elif command -v powershell.exe >/dev/null 2>&1; then
        # Git Bash on Windows has no zip binary; PowerShell stores no Unix modes,
        # so the unpack instructions below include a chmod.
        log "Compressing with PowerShell Compress-Archive"
        powershell.exe -NoProfile -Command \
            "Compress-Archive -Path '$(cygpath -w "${STAGE}/${NAME}")' -DestinationPath '$(cygpath -w "$OUT")' -CompressionLevel Optimal" \
            >/dev/null
    else
        die "zip is required to build the archive (Ubuntu: sudo apt install zip)"
    fi

    [ -s "$OUT" ] || die "the archive was not created"
}

print_summary() {
    log "Release ready: ${OUT} ($(du -h "$OUT" | cut -f1))"
    log "Handover folder: ${HANDOVER_DIR} (keep OCMS_Setup_Guide.md next to the ZIP)"
    cat <<EOF

Hand this file to the Army IT department.

  1. Copy it to the server:
       scp ${NAME}.zip <user>@<server>:/opt/
  2. Unpack and install:
       unzip ${NAME}.zip
       cd ${NAME}
       chmod +x deploy/*.sh        # only needed if the ZIP was built on Windows
       cd deploy && sudo ./install_wizard.sh
  3. Future updates, from a git clone of this repository:
       cd deploy && sudo ./update_ocms.sh
     For a ZIP-only installation, unpack the next release over the same
     directories and run update_ocms.sh (it rebuilds the files on disk).

Deliberately excluded: .git, node_modules, virtualenvs, caches, build output,
deploy/.env, deploy/certs, deploy/images, deploy/backups. The wizard creates
the secrets and the certificate on the target server.
EOF
}

build_archive
verify_staging
compress
print_summary
