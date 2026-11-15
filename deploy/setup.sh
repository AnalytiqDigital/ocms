#!/usr/bin/env bash
#
# OCMS production bootstrap for a fresh Ubuntu Server LTS host on a private LAN.
#
#   sudo ./setup.sh                       # TLS on 443 (recommended)
#   sudo ./setup.sh --http                # plain HTTP on 80, evaluation only
#   sudo ./setup.sh --offline             # air-gapped: load images from ./images
#   sudo ./setup.sh --lan-ip 192.168.1.100 --admin-email admin@army.mil.ng
#
# The script is idempotent: an existing .env and TLS certificate are reused, the
# database migrations are applied only once by Alembic, and seeding updates the
# reference data in place.
#
# What it does:
#   1. installs Docker Engine + the compose plugin (skipped with --offline)
#   2. writes deploy/.env with freshly generated secrets and the admin account
#   3. creates a self-signed TLS certificate for the LAN address
#   4. builds and starts postgres, redis, backend, celery worker/beat, frontend
#   5. waits for health, runs `alembic upgrade head`, then seeds the database
#   6. restricts the host firewall to SSH + HTTP(S) from the LAN

set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="${SCRIPT_DIR}/.env"
CERT_DIR="${SCRIPT_DIR}/certs"
IMAGE_DIR="${SCRIPT_DIR}/images"
COMPOSE_FILE="${SCRIPT_DIR}/docker-compose.yml"

LAN_IP=""
ALLOW_CIDR=""
ADMIN_EMAIL=""
ADMIN_PASSWORD=""
POSTGRES_PASSWORD_OVERRIDE=""
USE_HTTP=0
OFFLINE=0
SKIP_SEED=0
SKIP_FIREWALL=0

usage() {
    cat <<'EOF'
Bootstrap the OCMS production stack on a fresh Ubuntu Server LTS host.

Usage:
  sudo ./setup.sh [options]

Options:
  --lan-ip ADDR        Server address users will browse to (auto-detected).
  --allow-cidr CIDR    Firewall source range (default: the /24 of --lan-ip).
  --http               Serve plain HTTP instead of TLS. Evaluation only.
  --offline            Load images from ./images instead of building/pulling.
  --admin-email EMAIL  Super Admin login (default: admin@ocms.lan).
  --admin-password PW  Super Admin password (default: generated, printed once).
  --postgres-password PW
                       Database password, 16-128 chars of A-Z a-z 0-9 . _ -
                       (default: generated). It is embedded in DATABASE_URL
                       without escaping, so only those characters are allowed.
  --skip-seed          Do not create the Super Admin or reference data.
  --skip-firewall      Do not touch ufw.
  -h, --help           Show this help.
EOF
}

log()  { printf '\033[1;32m[ocms]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[ocms]\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31m[ocms]\033[0m %s\n' "$*" >&2; exit 1; }

parse_args() {
    while [ $# -gt 0 ]; do
        case "$1" in
            --lan-ip)        LAN_IP="${2:?--lan-ip needs a value}"; shift 2 ;;
            --allow-cidr)    ALLOW_CIDR="${2:?--allow-cidr needs a value}"; shift 2 ;;
            --admin-email)   ADMIN_EMAIL="${2:?--admin-email needs a value}"; shift 2 ;;
            --admin-password) ADMIN_PASSWORD="${2:?--admin-password needs a value}"; shift 2 ;;
            --postgres-password)
                POSTGRES_PASSWORD_OVERRIDE="${2:?--postgres-password needs a value}"
                validate_postgres_password "$POSTGRES_PASSWORD_OVERRIDE"
                shift 2 ;;
            --http)          USE_HTTP=1; shift ;;
            --offline)       OFFLINE=1; shift ;;
            --skip-seed)     SKIP_SEED=1; shift ;;
            --skip-firewall) SKIP_FIREWALL=1; shift ;;
            -h|--help)       usage; exit 0 ;;
            *)               die "unknown option: $1 (try --help)" ;;
        esac
    done
}

require_root() {
    [ "$(id -u)" -eq 0 ] || die "run this script with sudo, for example: sudo ./setup.sh"
}

detect_lan_ip() {
    [ -n "$LAN_IP" ] && return 0
    LAN_IP="$(ip -4 route get 1.1.1.1 2>/dev/null \
        | awk '{for (i = 1; i <= NF; i++) if ($i == "src") { print $(i + 1); exit }}')" || true
    if [ -z "$LAN_IP" ]; then
        LAN_IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
    fi
    [ -n "$LAN_IP" ] || die "could not detect the LAN address; pass --lan-ip 192.168.1.100"
    log "Detected LAN address ${LAN_IP}"
}

ensure_docker_running() {
    command -v systemctl >/dev/null 2>&1 || return 0
    systemctl is-active --quiet docker && return 0
    log "Starting the Docker service"
    systemctl start docker
}

install_docker() {
    if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
        log "Docker $(docker --version | awk '{print $3}' | tr -d ,) with compose plugin already installed"
        ensure_docker_running
        return 0
    fi

    if [ "$OFFLINE" = "1" ]; then
        die "Docker is not installed and --offline cannot install it. Install docker-ce and docker-compose-plugin first."
    fi

    log "Installing Docker Engine from the official Ubuntu repository"
    apt-get update
    apt-get install -y ca-certificates curl gnupg
    install -m 0755 -d /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
    chmod a+r /etc/apt/keyrings/docker.asc

    # shellcheck disable=SC1091
    . /etc/os-release
    local codename="${UBUNTU_CODENAME:-${VERSION_CODENAME:?unknown Ubuntu release}}"
    printf 'deb [arch=%s signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu %s stable\n' \
        "$(dpkg --print-architecture)" "$codename" > /etc/apt/sources.list.d/docker.list

    apt-get update
    apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
    systemctl enable --now docker
    ensure_docker_running
    docker compose version >/dev/null 2>&1 \
        || die "docker compose plugin did not install correctly"
}

new_secret() { openssl rand -hex "$1"; }

validate_postgres_password() {
    [[ "$1" =~ ^[A-Za-z0-9._-]{16,128}$ ]] \
        || die "--postgres-password must be 16-128 characters of A-Z a-z 0-9 . _ -"
}

write_env_file() {
    if [ -f "$ENV_FILE" ]; then
        log "Reusing existing ${ENV_FILE} (delete it and re-run to rotate all secrets)"
        [ -z "$POSTGRES_PASSWORD_OVERRIDE" ] \
            || warn "--postgres-password ignored: ${ENV_FILE} already exists"
        return 0
    fi

    [ -n "$ALLOW_CIDR" ] || ALLOW_CIDR="$(default_cidr "$LAN_IP")"
    [ -n "$ADMIN_EMAIL" ] || ADMIN_EMAIL="admin@ocms.lan"
    [ -n "$ADMIN_PASSWORD" ] || ADMIN_PASSWORD="OCMS-$(openssl rand -hex 8)"

    local scheme="https" nginx_conf="nginx.conf" secure="true"
    if [ "$USE_HTTP" -eq 1 ]; then
        scheme="http"
        nginx_conf="nginx.http.conf"
        # Browsers silently drop Secure cookies set over http://.
        secure="false"
        warn "HTTP mode selected: traffic is unencrypted and service workers will not install."
    fi

    log "Writing ${ENV_FILE} with generated secrets"
    umask 077
    cat > "$ENV_FILE" <<EOF
# Generated by setup.sh on $(date -u +%Y-%m-%dT%H:%M:%SZ).
# Keep this file private (mode 600). Values must stay shell-safe: no spaces.
COMPOSE_PROJECT_NAME=ocms
OCMS_IMAGE_TAG=latest
ENVIRONMENT=production

POSTGRES_DB=ocms
POSTGRES_USER=ocms
POSTGRES_PASSWORD=${POSTGRES_PASSWORD_OVERRIDE:-$(new_secret 24)}

REDIS_PASSWORD=$(new_secret 24)
CACHE_BACKEND=redis

JWT_SECRET_KEY=$(new_secret 48)
TOTP_ENCRYPTION_KEY=$(openssl rand -base64 32 | tr '+/' '-_' | tr -d '\n')
TWO_FACTOR_REQUIRED_ROLES=

PUBLIC_BASE_URL=${scheme}://${LAN_IP}
CORS_ORIGINS=${scheme}://${LAN_IP}
SESSION_COOKIE_SECURE=${secure}

# Bind the published ports to the LAN address only.
HTTP_BIND=${LAN_IP}
HTTPS_BIND=${LAN_IP}
HTTP_PORT=80
HTTPS_PORT=443
NGINX_CONF=${nginx_conf}

WEB_CONCURRENCY=4
WEB_TIMEOUT=120
CELERY_WORKER_CONCURRENCY=2
OCR_LANGUAGES=eng

SEED_SUPER_ADMIN_EMAIL=${ADMIN_EMAIL}
SEED_SUPER_ADMIN_PASSWORD=${ADMIN_PASSWORD}
SEED_SUPER_ADMIN_FIRST_NAME=System
SEED_SUPER_ADMIN_LAST_NAME=Administrator
SEED_SUPER_ADMIN_RANK=Colonel
EOF
    chmod 600 "$ENV_FILE"
}

default_cidr() {
    local ip="$1"
    if [[ "$ip" =~ ^([0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3})\.[0-9]{1,3}$ ]]; then
        printf '%s.0/24\n' "${BASH_REMATCH[1]}"
    else
        printf '%s\n' "$ip"
    fi
}

load_env() {
    [ -f "$ENV_FILE" ] || die "missing ${ENV_FILE}"
    set -a
    # shellcheck disable=SC1090
    . "$ENV_FILE"
    set +a

    # Defaults for hand-edited files that omit optional keys.
    POSTGRES_DB="${POSTGRES_DB:-ocms}"
    POSTGRES_USER="${POSTGRES_USER:-ocms}"
    HTTP_PORT="${HTTP_PORT:-80}"
    HTTPS_PORT="${HTTPS_PORT:-443}"
    NGINX_CONF="${NGINX_CONF:-nginx.conf}"
    SEED_SUPER_ADMIN_EMAIL="${SEED_SUPER_ADMIN_EMAIL:-admin@ocms.lan}"
    SEED_SUPER_ADMIN_PASSWORD="${SEED_SUPER_ADMIN_PASSWORD:-}"
    SEED_SUPER_ADMIN_FIRST_NAME="${SEED_SUPER_ADMIN_FIRST_NAME:-System}"
    SEED_SUPER_ADMIN_LAST_NAME="${SEED_SUPER_ADMIN_LAST_NAME:-Administrator}"
    SEED_SUPER_ADMIN_RANK="${SEED_SUPER_ADMIN_RANK:-Colonel}"
}

generate_certificate() {
    [ "${NGINX_CONF:-nginx.conf}" = "nginx.conf" ] || return 0

    if [ -s "${CERT_DIR}/server.crt" ] && [ -s "${CERT_DIR}/server.key" ]; then
        log "Reusing TLS certificate in ${CERT_DIR}"
        log "If --lan-ip changed, delete ${CERT_DIR} and re-run to issue a new one"
        return 0
    fi

    command -v openssl >/dev/null 2>&1 \
        || die "openssl is required to generate the TLS certificate"

    log "Generating a self-signed TLS certificate for ${LAN_IP}"
    mkdir -p "$CERT_DIR"
    local host_name
    host_name="$(hostname -f 2>/dev/null || hostname)"

    openssl req -x509 -newkey rsa:2048 -sha256 -days 825 -nodes \
        -keyout "${CERT_DIR}/server.key" \
        -out "${CERT_DIR}/server.crt" \
        -subj "/CN=OCMS LAN" \
        -addext "subjectAltName=IP:${LAN_IP},IP:127.0.0.1,DNS:localhost,DNS:${host_name}" \
        -addext "keyUsage=critical,digitalSignature,keyEncipherment" \
        -addext "extendedKeyUsage=serverAuth" >/dev/null 2>&1 \
        || die "openssl could not create the certificate"

    chmod 600 "${CERT_DIR}/server.key"
    chmod 644 "${CERT_DIR}/server.crt"
}

compose() {
    docker compose \
        --project-directory "$SCRIPT_DIR" \
        -f "$COMPOSE_FILE" \
        --env-file "$ENV_FILE" \
        "$@"
}

load_images() {
    shopt -s nullglob
    local archives=("${IMAGE_DIR}"/*.tar.gz "${IMAGE_DIR}"/*.tar)
    shopt -u nullglob
    [ "${#archives[@]}" -gt 0 ] \
        || die "no image archives in ${IMAGE_DIR}; run make-bundle.sh on a connected machine first"

    local archive
    for archive in "${archives[@]}"; do
        if [ -f "${archive}.sha256" ]; then
            log "Verifying $(basename "$archive")"
            (cd "$IMAGE_DIR" && sha256sum -c "$(basename "${archive}").sha256" >/dev/null) \
                || die "checksum mismatch for ${archive}"
        fi
        log "Loading $(basename "$archive")"
        case "$archive" in
            *.tar.gz) gzip -dc "$archive" | docker load ;;
            *)        docker load -i "$archive" ;;
        esac
    done
}

start_stack() {
    log "Validating the compose file"
    compose config -q

    if [ "$OFFLINE" -eq 1 ]; then
        load_images
        log "Starting containers from the loaded images"
        compose up -d --no-build
    else
        log "Building images and starting containers (first run takes several minutes)"
        compose up -d --build
    fi
}

wait_for() {
    local container="$1" label="$2" attempts="${3:-60}" status i
    for ((i = 1; i <= attempts; i++)); do
        status="$(docker inspect -f \
            '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' \
            "$container" 2>/dev/null || true)"
        case "$status" in
            healthy)
                log "${label} is healthy"
                return 0
                ;;
            exited|dead)
                docker logs --tail 40 "$container" >&2 || true
                die "${label} stopped unexpectedly"
                ;;
        esac
        sleep 3
    done
    docker logs --tail 60 "$container" >&2 || true
    die "${label} did not become healthy in time"
}

run_migrations() {
    log "Applying database migrations (alembic upgrade head)"
    # exec into the running API container: it already has the environment,
    # network routes, and image the migrations need.
    compose exec -T backend alembic upgrade head
}

run_seed() {
    if [ "$SKIP_SEED" -eq 1 ]; then
        warn "Skipping the seed step; no Super Admin was created"
        return 0
    fi
    [ -n "$SEED_SUPER_ADMIN_PASSWORD" ] \
        || die "SEED_SUPER_ADMIN_PASSWORD is empty in ${ENV_FILE}"
    log "Seeding RBAC, reference data, and the Super Admin account"
    # The password is read from SEED_SUPER_ADMIN_PASSWORD inside the container,
    # so it never appears in the host process list.
    compose exec -T backend \
        python -m scripts.seed_deployment \
        --email "${SEED_SUPER_ADMIN_EMAIL}" \
        --first-name "${SEED_SUPER_ADMIN_FIRST_NAME}" \
        --last-name "${SEED_SUPER_ADMIN_LAST_NAME}" \
        --rank "${SEED_SUPER_ADMIN_RANK}"
}

configure_firewall() {
    if [ "$SKIP_FIREWALL" -eq 1 ]; then
        warn "Skipping firewall configuration (--skip-firewall)"
        return 0
    fi

    if ! command -v ufw >/dev/null 2>&1; then
        if [ "$OFFLINE" -eq 1 ]; then
            warn "ufw is not installed; skipping firewall setup"
            return 0
        fi
        apt-get install -y ufw
    fi

    [ -n "$ALLOW_CIDR" ] || ALLOW_CIDR="$(default_cidr "$LAN_IP")"

    local ssh_port
    ssh_port="$(sshd -T 2>/dev/null | awk '/^port / {print $2; exit}')" || true
    ssh_port="${ssh_port:-22}"

    warn "Firewall: inbound allowed only from ${ALLOW_CIDR} on SSH ${ssh_port}, ${HTTP_PORT}/tcp, ${HTTPS_PORT}/tcp"
    warn "Keep this terminal open until you have confirmed SSH still works."

    ufw --force default deny incoming
    ufw --force default allow outgoing
    ufw allow from "$ALLOW_CIDR" to any port "$ssh_port" proto tcp comment 'ocms ssh'
    ufw allow from "$ALLOW_CIDR" to any port "${HTTP_PORT}" proto tcp comment 'ocms http'
    ufw allow from "$ALLOW_CIDR" to any port "${HTTPS_PORT}" proto tcp comment 'ocms https'
    ufw --force enable
}

print_summary() {
    local scheme="https"
    [ "${NGINX_CONF}" = "nginx.http.conf" ] && scheme="http"

    cat <<EOF

OCMS is running.

  URL            ${scheme}://${LAN_IP}
  Super Admin    ${SEED_SUPER_ADMIN_EMAIL}
  Password       ${SEED_SUPER_ADMIN_PASSWORD}
  Configuration  ${ENV_FILE}  (mode 600)
EOF

    if [ "${scheme}" = "https" ]; then
        cat <<EOF
  TLS cert       ${CERT_DIR}/server.crt
EOF
    fi

    cat <<EOF

Next steps:
  1. Sign in and change the Super Admin password.
  2. TLS mode only: trust ${CERT_DIR}/server.crt on client devices to remove
     browser warnings and enable service-worker features.
  3. Back up nightly:
     docker compose --project-directory ${SCRIPT_DIR} -f ${COMPOSE_FILE} \\
       exec -T postgres pg_dump -U ${POSTGRES_USER} ${POSTGRES_DB} | gzip > ocms-\$(date +%F).sql.gz
  4. Logs: docker compose logs -f backend celery_worker
EOF
}

main() {
    parse_args "$@"
    require_root
    detect_lan_ip
    install_docker
    write_env_file
    load_env
    generate_certificate
    start_stack

    wait_for ocms-postgres "PostgreSQL" 40
    wait_for ocms-redis "Redis" 40
    wait_for ocms-backend "API" 80
    wait_for ocms-frontend "Web server" 40

    run_migrations
    run_seed
    configure_firewall
    print_summary
}

main "$@"
