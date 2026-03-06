# Commandes à exécuter sur le serveur (SSH)

Une fois connecté en SSH à votre serveur (Hostinger VPS), placez-vous à la racine du projet puis exécutez les commandes ci-dessous.

## 1. Aller à la racine du projet

```bash
cd ~/eni-abt
# ou : cd /chemin/vers/votre/projet
```

## 2. Mettre à jour le code puis déployer (après des correctifs en local)

Si vous avez modifié le code en local (correctifs auth mobile, CORS, etc.), mettez à jour le serveur puis reconstruisez l’app :

```bash
# Si vous utilisez git sur le serveur :
git pull

# Reconstruire l’image et redémarrer les conteneurs
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build app
# Ou tout redémarrer :
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

Puis tester : `./scripts/smoke-test-server.sh`

## 3. Tout préparer, déployer et tester (une seule commande)

```bash
chmod +x scripts/prepare-and-deploy-server.sh scripts/smoke-test-server.sh
./scripts/prepare-and-deploy-server.sh
```

Ce script :
- Crée ou complète `.env` à partir de `configuration/.env.server` si besoin
- Génère `MYSQL_PASSWORD` et `JWT_SECRET_KEY` s’ils sont vides ou placeholders
- En mode IP (APP_DOMAIN = 187.124.33.170), règle HTTP et Caddyfile `:80`
- Lance le déploiement Docker
- Lance les tests smoke (GET `/`, GET `/api/time`, conteneurs)

## 4. Si vous n’utilisez pas le script complet

Préparer l’environnement puis déployer :

```bash
# Option A : utiliser la config du dossier configuration/
bash configuration/apply-config.sh
# Puis remplir __MYSQL_PASSWORD__ et __JWT_SECRET_KEY__ dans configuration/.env.server avant, ou générer et mettre dans .env :
# MYSQL_PASSWORD=$(openssl rand -base64 24 | tr -d '\n/=+')
# JWT_SECRET_KEY=$(openssl rand -hex 32)
# (éditer .env à la main pour les ajouter)

# Déploiement
./scripts/deploy.sh
```

Tester après déploiement :

```bash
./scripts/smoke-test-server.sh
```

Pour tester depuis l’extérieur (en remplaçant par l’IP du serveur) :

```bash
SMOKE_BASE_URL=http://187.124.33.170 ./scripts/smoke-test-server.sh
```

## 5. Vérifier les logs

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml logs -f app
```

## 6. Arrêter / redémarrer

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml down
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d app caddy db redis
```

---

**Important** : placez `serviceAccountKey.json` (Firebase) à la racine du projet sur le serveur avant de lancer le déploiement, sinon l’auth Google ne fonctionnera pas.

