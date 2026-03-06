# Scripts de déploiement

- **deploy.sh** : déploiement en une commande (vérifie Docker, .env, serviceAccountKey.json, Caddyfile, lance la stack en mode production). À exécuter à la racine : `./scripts/deploy.sh`.
- **generate-secrets.sh** : génère `SECRET_KEY` et `JWT_SECRET_KEY` pour les coller dans `.env`. Nécessite `openssl`. À lancer **depuis la racine du projet** : `bash scripts/generate-secrets.sh`. Si « No such file » : vérifier que vous êtes bien dans le répertoire contenant `docker-compose.yml`.
- **ouvrir_parefeu_port_5000.ps1** : ouvre le port 5000 dans le pare-feu Windows (pour tests locaux avec l’app mobile).
- **add_firebase_auth_columns.py** : migration BDD (colonnes Firebase). Une fois après le premier déploiement : `docker compose -f docker-compose.yml -f docker-compose.prod.yml exec app python scripts/add_firebase_auth_columns.py`.
