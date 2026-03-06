#!/usr/bin/env bash
# Executer sur le serveur apres avoir copie les fichiers modifies.
# Reconstruit l'image app et redémarre le conteneur.
set -e
cd /root/eni-abt
echo "=== Build image app ==="
docker compose -f docker-compose.yml -f docker-compose.prod.yml build app
echo "=== Redemarrage app ==="
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --force-recreate app
echo "=== Etat ==="
docker compose -f docker-compose.yml -f docker-compose.prod.yml ps
