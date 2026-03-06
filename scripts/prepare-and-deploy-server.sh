#!/usr/bin/env bash
# =============================================================================
# Prépare l'environnement serveur puis déploie la stack.
# À exécuter depuis la RACINE du projet sur le serveur :
#   chmod +x scripts/prepare-and-deploy-server.sh
#   ./scripts/prepare-and-deploy-server.sh
#
# Ce script :
# - Crée ou complète .env (depuis configuration/.env.server si présent)
# - Génère MYSQL_PASSWORD et JWT_SECRET_KEY si vides ou placeholders
# - En mode IP (APP_DOMAIN = IP ou localhost), règle HTTP et Caddyfile
# - Lance deploy.sh puis les tests smoke
# =============================================================================

set -e
cd "$(dirname "$0")/.."
PROJECT_ROOT="$(pwd)"

is_ip_like() {
  local v="$1"
  [[ "$v" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]] || [[ "$v" == *:* ]] || [[ "$v" == "localhost" ]]
}

echo "=== Préparation et déploiement serveur ==="
echo "Répertoire : $PROJECT_ROOT"
echo ""

# 1) Créer .env si absent
if [ ! -f .env ]; then
  if [ -f configuration/.env.server ]; then
    echo "Création de .env à partir de configuration/.env.server"
    cp configuration/.env.server .env
  elif [ -f .env.example ]; then
    echo "Création de .env à partir de .env.example"
    cp .env.example .env
  else
    echo "Erreur : ni configuration/.env.server ni .env.example trouvé."
    exit 1
  fi
fi

# 2) Générer et injecter MYSQL_PASSWORD et JWT_SECRET_KEY si besoin
need_sed=0
if ! command -v openssl &>/dev/null; then
  echo "Attention : openssl non disponible, impossible de générer les secrets."
else
  MYSQL_PW=$(grep -E '^MYSQL_PASSWORD=' .env 2>/dev/null | cut -d= -f2- | tr -d '\r' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//' || true)
  JWT_SEC=$(grep -E '^JWT_SECRET_KEY=' .env 2>/dev/null | cut -d= -f2- | tr -d '\r' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//' || true)
  if [[ -z "$MYSQL_PW" || "$MYSQL_PW" == __*__ ]]; then
    NEW_MYSQL_PW=$(openssl rand -base64 24 | tr -d '\n/=+')
    if sed -i.bak "s|^MYSQL_PASSWORD=.*|MYSQL_PASSWORD=$NEW_MYSQL_PW|" .env 2>/dev/null; then
      rm -f .env.bak
    else
      sed -i "s|^MYSQL_PASSWORD=.*|MYSQL_PASSWORD=$NEW_MYSQL_PW|" .env
    fi
    echo "  MYSQL_PASSWORD généré et mis à jour dans .env"
  fi
  if [[ -z "$JWT_SEC" || "$JWT_SEC" == __*__ ]]; then
    NEW_JWT=$(openssl rand -hex 32)
    if sed -i.bak "s|^JWT_SECRET_KEY=.*|JWT_SECRET_KEY=$NEW_JWT|" .env 2>/dev/null; then
      rm -f .env.bak
    else
      sed -i "s|^JWT_SECRET_KEY=.*|JWT_SECRET_KEY=$NEW_JWT|" .env
    fi
    echo "  JWT_SECRET_KEY généré et mis à jour dans .env"
  fi
fi

# 3) Mode IP : PREFERRED_URL_SCHEME=http, SESSION_COOKIE_SECURE=0, Caddyfile HTTP
APP_DOMAIN_VAL=$(grep -E '^APP_DOMAIN=' .env 2>/dev/null | cut -d= -f2- | tr -d '\r' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//' || true)
if [ -z "$APP_DOMAIN_VAL" ] || is_ip_like "$APP_DOMAIN_VAL"; then
  echo "Mode IP/localhost détecté (APP_DOMAIN=$APP_DOMAIN_VAL) : réglage HTTP et Caddyfile :80"
  for var in PREFERRED_URL_SCHEME SESSION_COOKIE_SECURE; do
    if grep -q "^${var}=" .env 2>/dev/null; then
      if [ "$var" = "PREFERRED_URL_SCHEME" ]; then val="http"; else val="0"; fi
      if sed -i.bak "s|^${var}=.*|${var}=$val|" .env 2>/dev/null; then
        rm -f .env.bak
      else
        sed -i "s|^${var}=.*|${var}=$val|" .env
      fi
    fi
  done
  cat > Caddyfile <<'EOF'
:80 {
  encode zstd gzip
  reverse_proxy app:5000
}
EOF
  echo "  Caddyfile HTTP écrit."
fi

# 4) Déploiement
echo ""
echo "--- Lancement du déploiement ---"
if ! bash "$PROJECT_ROOT/scripts/deploy.sh"; then
  echo "Déploiement en échec."
  exit 1
fi

# 5) Tests smoke
echo ""
echo "--- Tests smoke ---"
if [ -x "$PROJECT_ROOT/scripts/smoke-test-server.sh" ]; then
  bash "$PROJECT_ROOT/scripts/smoke-test-server.sh" || true
else
  chmod +x "$PROJECT_ROOT/scripts/smoke-test-server.sh"
  bash "$PROJECT_ROOT/scripts/smoke-test-server.sh" || true
fi
