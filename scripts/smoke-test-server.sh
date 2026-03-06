#!/usr/bin/env bash
# =============================================================================
# Tests smoke sur le serveur : vérifie que l'app répond (après déploiement).
# À exécuter depuis la racine du projet sur le serveur :
#   ./scripts/smoke-test-server.sh
#
# Utilise par défaut http://localhost (port 80 ou 5000). Pour tester une URL :
#   SMOKE_BASE_URL=http://187.124.33.170 ./scripts/smoke-test-server.sh
# =============================================================================

set -e
cd "$(dirname "$0")/.."

BASE_URL="${SMOKE_BASE_URL}"
if [ -z "$BASE_URL" ]; then
  # Par défaut : essayer port 80 (Caddy) puis 5000 (app directe)
  if curl -s -o /dev/null -w "%{http_code}" --connect-timeout 2 http://127.0.0.1:80/ 2>/dev/null | grep -qE '200|301|302'; then
    BASE_URL="http://127.0.0.1:80"
  else
    BASE_URL="http://127.0.0.1:5000"
  fi
fi

echo "=== Tests smoke serveur ==="
echo "URL de base : $BASE_URL"
echo ""

FAIL=0

# Test 1 : page d'accueil ou redirection
echo -n "  GET / ... "
HTTP=$(curl -s -o /dev/null -w "%{http_code}" --connect-timeout 5 "$BASE_URL/" 2>/dev/null || echo "000")
if [[ "$HTTP" == 200 || "$HTTP" == 302 || "$HTTP" == 301 ]]; then
  echo "OK ($HTTP)"
else
  echo "ÉCHEC (HTTP $HTTP)"
  FAIL=1
fi

# Test 2 : API time (JSON)
echo -n "  GET /api/time ... "
RESP=$(curl -s --connect-timeout 5 "$BASE_URL/api/time" 2>/dev/null || echo "")
if echo "$RESP" | grep -q "server_epoch_ms\|server_iso_utc"; then
  echo "OK"
else
  echo "ÉCHEC (réponse vide ou invalide)"
  FAIL=1
fi

# Test 3 : conteneurs Docker
echo -n "  Conteneurs (app, caddy, db, redis) ... "
if command -v docker &>/dev/null; then
  UP=$(docker compose -f docker-compose.yml -f docker-compose.prod.yml ps --format json 2>/dev/null | grep -c '"State":"running"' || echo 0)
  if [ "${UP:-0}" -ge 4 ]; then
    echo "OK ($UP running)"
  else
    echo "ATTENTION (moins de 4 conteneurs up)"
  fi
else
  echo "ignoré (docker non dispo)"
fi

echo ""
if [ $FAIL -eq 0 ]; then
  echo "=== Tous les tests smoke sont passés. ==="
  exit 0
else
  echo "=== Certains tests ont échoué. Vérifier les logs : docker compose -f docker-compose.yml -f docker-compose.prod.yml logs -f app ==="
  exit 1
fi
