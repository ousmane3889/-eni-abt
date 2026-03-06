#!/usr/bin/env bash
# =============================================================================
# Applique les fichiers de configuration du dossier configuration/ vers
# la racine du projet et mobile/. À exécuter depuis la RACINE du projet
# sur le serveur : bash configuration/apply-config.sh
# =============================================================================

set -e

# Répertoire du script = configuration/
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Racine du projet = parent de configuration/
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT"

if [ ! -f "docker-compose.yml" ]; then
  echo "Erreur : ce script doit être exécuté depuis la racine du projet (où se trouve docker-compose.yml)."
  echo "  cd /chemin/vers/eni-abt"
  echo "  bash configuration/apply-config.sh"
  exit 1
fi

# Vérifier qu'il ne reste pas de placeholders
if grep -q '__[A-Z_]*__' "$SCRIPT_DIR/.env.server" 2>/dev/null; then
  echo "Attention : .env.server contient encore des __PLACEHOLDER__. Remplissez-les avant d'appliquer."
  echo "  Voir configuration/README.md pour la liste."
  read -p "Appliquer quand même ? (o/N) " r
  [ "$r" != "o" ] && [ "$r" != "O" ] && exit 1
fi

echo "=== Application des configurations (depuis $SCRIPT_DIR) ==="

# Sauvegarde des anciens fichiers (optionnel)
BACKUP_DIR="$PROJECT_ROOT/.config.backup.$(date +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"

if [ -f ".env" ]; then
  cp -a .env "$BACKUP_DIR/env.bak"
  echo "  Sauvegarde : .env -> $BACKUP_DIR/env.bak"
fi
if [ -f "Caddyfile" ]; then
  cp -a Caddyfile "$BACKUP_DIR/Caddyfile.bak"
  echo "  Sauvegarde : Caddyfile -> $BACKUP_DIR/Caddyfile.bak"
fi
if [ -f "mobile/.env" ]; then
  cp -a mobile/.env "$BACKUP_DIR/mobile.env.bak"
  echo "  Sauvegarde : mobile/.env -> $BACKUP_DIR/mobile.env.bak"
fi

# Copie des fichiers de configuration
cp "$SCRIPT_DIR/.env.server" .env
echo "  Appliqué : configuration/.env.server -> .env"

cp "$SCRIPT_DIR/Caddyfile.server" Caddyfile
echo "  Appliqué : configuration/Caddyfile.server -> Caddyfile"

mkdir -p mobile
cp "$SCRIPT_DIR/mobile.env.server" mobile/.env
echo "  Appliqué : configuration/mobile.env.server -> mobile/.env"

echo ""
echo "=== Terminé ==="
echo "Fichiers appliqués : .env, Caddyfile, mobile/.env"
echo "Sauvegardes (si présentes) : $BACKUP_DIR"
echo ""
echo "Redémarrer la stack :"
echo "  docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --force-recreate"
echo ""
