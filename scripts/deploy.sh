#!/usr/bin/env bash
# Deployment helper for VPS environments.
# Run from project root: ./scripts/deploy.sh

set -e
cd "$(dirname "$0")/.."
PROJECT_ROOT="$(pwd)"

is_ipv4() {
  local v="$1"
  [[ "$v" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]]
}

is_ip_like() {
  local v="$1"
  is_ipv4 "$v" || [[ "$v" == *:* ]]
}

write_http_caddyfile() {
  cat > Caddyfile <<'EOF'
:80 {
  encode zstd gzip
  reverse_proxy app:5000
}
EOF
}

echo "=== ENI-ABT deployment ==="
echo "Directory: $PROJECT_ROOT"
echo ""

# 1) Docker checks
if ! command -v docker &>/dev/null; then
  echo "Error: Docker is not installed."
  exit 1
fi
if ! docker compose version &>/dev/null; then
  echo "Error: docker compose plugin is not available."
  exit 1
fi
echo "[OK] Docker and Docker Compose available"

# 2) .env
if [ ! -f .env ]; then
  echo ""
  echo ".env is missing. Creating it from .env.example..."
  cp .env.example .env
  echo "Generating secrets (SECRET_KEY, JWT_SECRET_KEY)..."
  if command -v openssl &>/dev/null; then
    SECRET=$(openssl rand -hex 32)
    JWT_SECRET=$(openssl rand -hex 32)
    sed -i.bak "s/^SECRET_KEY=.*/SECRET_KEY=$SECRET/" .env 2>/dev/null || true
    sed -i.bak "s/^JWT_SECRET_KEY=.*/JWT_SECRET_KEY=$JWT_SECRET/" .env 2>/dev/null || true
    rm -f .env.bak 2>/dev/null || true
  fi
  echo ""
  echo "IMPORTANT: edit .env (APP_DOMAIN, MYSQL_PASSWORD, FIREBASE_*, etc.) then rerun ./scripts/deploy.sh"
  echo "Also add serviceAccountKey.json at project root."
  exit 0
fi
echo "[OK] .env present"

# 3) Firebase service account file
if [ ! -f serviceAccountKey.json ]; then
  echo ""
  echo "Warning: serviceAccountKey.json is missing. Google auth will not work."
  echo "Place it at project root (same level as app.py) then rerun."
  if [ -z "${CONTINUE_WITHOUT_SERVICE_ACCOUNT:-}" ]; then
    echo "To force deployment without this file: CONTINUE_WITHOUT_SERVICE_ACCOUNT=1 ./scripts/deploy.sh"
    exit 1
  fi
  echo "(Forced deployment without serviceAccountKey.json)"
else
  echo "[OK] serviceAccountKey.json present"
fi

# 4) Caddyfile selection
APP_DOMAIN_VAL=$(grep -E '^APP_DOMAIN=' .env 2>/dev/null | cut -d= -f2- | tr -d '\r' || true)
if [ -z "$APP_DOMAIN_VAL" ] || [ "$APP_DOMAIN_VAL" = "localhost" ] || is_ip_like "$APP_DOMAIN_VAL"; then
  if [ ! -f Caddyfile ] || grep -q '{$APP_DOMAIN}' Caddyfile 2>/dev/null; then
    echo "APP_DOMAIN=$APP_DOMAIN_VAL -> using HTTP Caddyfile (IP/localhost mode)"
    write_http_caddyfile
  fi
elif [ -f Caddyfile.production.example ]; then
  if [ ! -f Caddyfile ] || ! grep -q 'reverse_proxy' Caddyfile 2>/dev/null; then
    echo "Using production Caddyfile (domain mode: $APP_DOMAIN_VAL)"
    cp Caddyfile.production.example Caddyfile
  fi
fi

# 5) Build + start
echo ""
echo "Building image and starting services (app, caddy, db, redis)..."
docker compose -f docker-compose.yml -f docker-compose.prod.yml build app
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d app caddy db redis
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec -T app python scripts/ensure_db_indexes.py || true

echo ""
echo "=== Deployment done ==="
echo "Services : app, caddy, db, redis"
echo "Logs     : docker compose -f docker-compose.yml -f docker-compose.prod.yml logs -f app"
echo "Stop     : docker compose -f docker-compose.yml -f docker-compose.prod.yml down"
if [ -n "$APP_DOMAIN_VAL" ] && [ "$APP_DOMAIN_VAL" != "localhost" ] && ! is_ip_like "$APP_DOMAIN_VAL"; then
  echo "URL      : https://$APP_DOMAIN_VAL"
else
  if [ -n "$APP_DOMAIN_VAL" ] && is_ip_like "$APP_DOMAIN_VAL"; then
    echo "URL      : http://$APP_DOMAIN_VAL"
  else
    echo "URL      : http://IP_DU_SERVEUR"
  fi
  echo "Note     : Let's Encrypt cannot issue public certificates for raw IP addresses."
fi
