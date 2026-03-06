#!/usr/bin/env bash
# Génère SECRET_KEY et JWT_SECRET_KEY pour le fichier .env (production).
# Usage (depuis la RACINE du projet, là où se trouve docker-compose.yml) :
#   bash scripts/generate-secrets.sh
#   ou : chmod +x scripts/generate-secrets.sh && ./scripts/generate-secrets.sh

set -e

# Vérifier qu'on est à la racine du projet (ou que le script existe depuis n'importe où)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
if [ -n "$PROJECT_ROOT" ] && [ -d "$PROJECT_ROOT" ]; then
  cd "$PROJECT_ROOT" || true
fi
if [ ! -f "docker-compose.yml" ] && [ ! -f ".env.example" ]; then
  echo "Erreur : lancez ce script depuis la racine du projet (répertoire contenant docker-compose.yml)."
  echo "  cd /chemin/vers/votre-projet"
  echo "  bash scripts/generate-secrets.sh"
  exit 1
fi

if ! command -v openssl &>/dev/null; then
  echo "Erreur : openssl est requis. Installez-le (ex. apt install openssl)."
  exit 1
fi

echo "# Coller les lignes ci-dessous dans votre .env (production)"
echo ""
echo "SECRET_KEY=$(openssl rand -hex 32)"
echo "JWT_SECRET_KEY=$(openssl rand -hex 32)"
echo ""
echo "# Pensez aussi à définir un mot de passe MySQL fort (MYSQL_PASSWORD, MYSQL_ROOT_PASSWORD)."
