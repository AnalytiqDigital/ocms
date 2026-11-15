#!/usr/bin/env bash
#
# Apply an OCMS update with a short, controlled maintenance window.
#
#   cd deploy
#   sudo ./update_ocms.sh                     # pull main, rebuild, migrate
#   sudo ./update_ocms.sh --branch release/1.1
#   sudo ./update_ocms.sh --skip-backup       # not recommended
#   sudo ./update_ocms.sh --force             # rebuild even if HEAD is current
#
# What happens, in order:
#   1. the working tree must be clean, then the branch is fast-forwarded
#   2. a compressed database backup is taken (deploy/backups)
#   3. the current images are tagged :rollback so a bad migration can be undone
#   4. only the images that changed are rebuilt
#   5. `up -d` recreates just the affected containers; PostgreSQL keeps running
#   6. `alembic upgrade head` applies any new migrations
#   7. dangling images are pruned to protect the disk
#
# A git clone is preferred, but an unpacked release bundle also works: without
# .git the script simply rebuilds the files currently on disk.

set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
ENV_FILE="${SCRIPT_DIR}/.env"
COMPOSE_FILE="${SCRIPT_DIR}/docker-compose.yml"
BACKUP_DIR="${SCRIPT_DIR}/backups"

BRANCH="main"
FORCE=0
SKIP_BACKUP=0
BACKUP_FILE=""

log()  { printf '\033[1;32m[update]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[update]\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31m[update]\033[0m %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<'EOF'
Apply an OCMS code update.

Usage:
  sudo ./update_ocms.sh [options]

Options:
  --branch NAME   Git branch to deploy (default: main).
  --force         Rebuild even when the branch has no new commits, and allow
                  a working tree with local changes.
  --skip-backup   Do not take a pg_dump before applying migrations.
  -h, --help      Show this help.
EOF
}

on_error() {
    warn "Update failed. The stack was left as it is; inspect: docker compose ps"
    if [ -n "$BACKUP_FILE" ]; then
        warn "Database backup from before this update: ${BACKUP_FILE}"
    fi
    warn "To roll back: docker tag ocms-backend:rollback ocms-backend:latest && docker tag ocms-frontend:rollback ocms-frontend:latest"
    warn "               docker compose --project-directory ${SCRIPT_DIR} -f ${COMPOSE_FILE} up -d"
}

trap on_error ERR

parse_args() {
    while [ $# -gt 0 ]; do
        case "$1" in
            --branch)      BRANCH="${2:?--branch needs a value}"; shift 2 ;;
            --force)       FORCE=1; shift ;;
            --skip-backup) SKIP_BACKUP=1; shift ;;
            -h|--help)     usage; exit 0 ;;
            *)             die "unknown option: $1 (try --help)" ;;
        esac
    done
}

compose() {
    docker compose \
        --project-directory "$SCRIPT_DIR" \
        -f "$COMPOSE_FILE" \
        --env-file "$ENV_FILE" \
        "$@"
}

load_env() {
    set -a
    # shellcheck disable=SC1090
    . "$ENV_FILE"
    set +a
    POSTGRES_DB="${POSTGRES_DB:-ocms}"
    POSTGRES_USER="${POSTGRES_USER:-ocms}"
}

preflight() {
    [ "$(id -u)" -eq 0 ] || die "run this script with sudo"
    [ -f "$ENV_FILE" ] || die "${ENV_FILE} is missing: run install_wizard.sh for the first install"
    [ -f "$COMPOSE_FILE" ] || die "docker-compose.yml is missing next to this script"
    command -v docker >/dev/null 2>&1 || die "docker is not installed"
    docker compose version >/dev/null 2>&1 || die "the docker compose plugin is not installed"
    load_env
}

pull_code() {
    local old_head new_head status current_branch

    if [ ! -d "${REPO_ROOT}/.git" ]; then
        warn "This is not a git checkout; rebuilding the files currently on disk"
        return 0
    fi

    if [ "$FORCE" -eq 0 ]; then
        status="$(git -C "$REPO_ROOT" status --porcelain)"
        [ -z "$status" ] || die "the working tree has local changes; commit or stash them, or re-run with --force"
    fi

    current_branch="$(git -C "$REPO_ROOT" rev-parse --abbrev-ref HEAD)"
    [ "$current_branch" = "$BRANCH" ] \
        || die "the checkout is on ${current_branch}, expected ${BRANCH}; switch branches or pass --branch"

    old_head="$(git -C "$REPO_ROOT" rev-parse HEAD)"
    log "Fetching origin/${BRANCH}"
    git -C "$REPO_ROOT" fetch --quiet origin "$BRANCH" || die "git fetch failed (check connectivity and the remote)"
    git -C "$REPO_ROOT" pull --ff-only --quiet origin "$BRANCH" \
        || die "git pull --ff-only failed: the local branch has diverged from origin/${BRANCH}"

    new_head="$(git -C "$REPO_ROOT" rev-parse HEAD)"
    if [ "$old_head" = "$new_head" ] && [ "$FORCE" -eq 0 ]; then
        log "Already up to date at ${new_head:0:12}; nothing to deploy (use --force to rebuild anyway)"
        exit 0
    fi
    log "Deploying ${old_head:0:12} -> ${new_head:0:12}"
}

backup_database() {
    if [ "$SKIP_BACKUP" -eq 1 ]; then
        warn "Skipping the pre-update database backup (--skip-backup)"
        return 0
    fi

    if [ -z "$(compose ps -q postgres 2>/dev/null)" ]; then
        warn "PostgreSQL is not running; cannot take a backup. Continuing without one."
        return 0
    fi

    mkdir -p "$BACKUP_DIR"
    chmod 700 "$BACKUP_DIR"
    BACKUP_FILE="${BACKUP_DIR}/ocms-$(date -u +%Y%m%d-%H%M%S).dump"

    log "Backing up ${POSTGRES_DB} to ${BACKUP_FILE}"
    compose exec -T postgres pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc > "$BACKUP_FILE" \
        || die "database backup failed; nothing was changed"
    log "Backup written ($(du -h "$BACKUP_FILE" | cut -f1))"
}

tag_rollback_images() {
    local tag="${OCMS_IMAGE_TAG:-latest}"
    local image
    for image in ocms-backend ocms-frontend; do
        if docker image inspect "${image}:${tag}" >/dev/null 2>&1; then
            docker tag "${image}:${tag}" "${image}:rollback"
        fi
    done
    log "Previous images kept as ocms-backend:rollback and ocms-frontend:rollback"
}

wait_for_backend() {
    local attempts=90 status i
    for ((i = 1; i <= attempts; i++)); do
        status="$(docker inspect -f \
            '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' \
            ocms-backend 2>/dev/null || true)"
        if [ "$status" = "healthy" ]; then
            log "The API is healthy"
            return 0
        fi
        case "$status" in
            exited|dead)
                docker logs --tail 40 ocms-backend >&2 || true
                die "the API container stopped during the update"
                ;;
        esac
        sleep 2
    done
    docker logs --tail 60 ocms-backend >&2 || true
    die "the API did not become healthy within $((attempts * 2))s"
}

deploy() {
    log "Rebuilding the images (unchanged layers come from the cache)"
    compose build

    log "Recreating the containers whose image changed; PostgreSQL and Redis stay up"
    compose up -d --remove-orphans

    wait_for_backend

    log "Applying database migrations (alembic upgrade head)"
    compose exec -T backend alembic upgrade head \
        || die "migrations failed. The pre-update backup is ${BACKUP_FILE:-not available}"
}

prune_images() {
    log "Removing dangling images"
    docker image prune -f >/dev/null
}

print_summary() {
    local scheme="https" url
    [ "${NGINX_CONF:-nginx.conf}" = "nginx.http.conf" ] && scheme="http"
    url="${scheme}://${PUBLIC_BASE_URL#*://}"

    log "Update complete."
    cat <<EOF

  URL          ${url}
  Status       cd ${SCRIPT_DIR} && docker compose ps
  Logs         cd ${SCRIPT_DIR} && docker compose logs -f backend celery_worker
  Rollback     docker tag ocms-backend:rollback ocms-backend:latest
               docker tag ocms-frontend:rollback ocms-frontend:latest
               cd ${SCRIPT_DIR} && sudo ./update_ocms.sh --force
EOF
}

main() {
    parse_args "$@"
    preflight
    pull_code
    backup_database
    tag_rollback_images
    deploy
    prune_images
    print_summary
}

main "$@"
