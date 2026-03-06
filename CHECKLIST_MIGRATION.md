# Checklist migration (serveur / Hostinger)

À suivre dans l’ordre pour déployer le projet sur un nouveau serveur. Guide détaillé : [DEPLOI_HOSTINGER.md](DEPLOI_HOSTINGER.md).

---

## Avant de commencer

- [ ] VPS Hostinger créé (Ubuntu 22.04 ou 24.04)
- [ ] Accès SSH au serveur (IP, utilisateur root, port, mot de passe ou clé SSH — voir « Accès VPS » dans le panneau)
- [ ] Ports **80** et **443** ouverts (pare-feu Hostinger et/ou ufw sur le serveur, voir guide)
- [ ] (Recommandé) Nom de domaine pointant vers l’IP du serveur

---

## Sur le serveur

### 1. Installer Docker

Voir **DEPLOI_HOSTINGER.md** section 5, ou :

```bash
sudo apt update && sudo apt install -y ca-certificates curl gnupg
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
echo "deb [arch=$(dpkg --print-architecture)] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
sudo usermod -aG docker $USER
# Se déconnecter puis reconnecter en SSH
```

### 2. Récupérer le projet

```bash
cd ~
git clone URL_DU_REPO eni-abt
cd eni-abt
```

(Ou **copier tout le projet** depuis votre PC : voir **DEPLOI_HOSTINGER.md** section 6, option B.)

### 3. Fichier `.env`

Depuis la **racine du projet** (répertoire où se trouvent `docker-compose.yml` et `app.py`) :

```bash
cp .env.example .env
chmod 600 .env
```

Générer les secrets (optionnel, le script deploy.sh peut le faire) :

```bash
# À exécuter depuis la racine du projet (cd ~/eni-abt ou votre chemin)
bash scripts/generate-secrets.sh
# Coller les lignes affichées dans .env
```

Si vous voyez « No such file or directory » : vérifiez que vous êtes bien à la racine du projet (`pwd` doit afficher le chemin contenant `docker-compose.yml`). Sinon : `cd /chemin/vers/eni-abt`.

Éditer `.env` et remplir au minimum :

| Variable | À mettre |
|----------|----------|
| `SECRET_KEY` | Chaîne aléatoire (ou sortie de `./scripts/generate-secrets.sh`) |
| `JWT_SECRET_KEY` | Idem |
| `APP_DOMAIN` | Votre domaine (ex. `app.mondomaine.com`) ou laisser `localhost` pour tester en HTTP |
| `LETSENCRYPT_EMAIL` | Votre email (pour certificat HTTPS) |
| `MYSQL_ROOT_PASSWORD` | Mot de passe fort |
| `MYSQL_PASSWORD` | Mot de passe fort (utilisateur app) |
| `FIREBASE_API_KEY` | Clé Web Firebase |
| `FIREBASE_AUTH_DOMAIN` | `votre-projet.firebaseapp.com` |
| `FIREBASE_PROJECT_ID` | ID projet Firebase |

### 4. Fichier Firebase

Placer **serviceAccountKey.json** (téléchargé depuis Firebase Console) à la racine du projet :

```bash
# Depuis votre PC (exemple)
scp -i cle.pem serviceAccountKey.json ubuntu@IP_SERVEUR:~/eni-abt/
```

### 5. Caddyfile (si vous utilisez un domaine)

```bash
cp Caddyfile.production.example Caddyfile
```

Le fichier utilise la variable `APP_DOMAIN` de votre `.env`.

### 6. Lancer le déploiement

```bash
chmod +x scripts/deploy.sh
./scripts/deploy.sh
```

Si `.env` ou `serviceAccountKey.json` manquent, le script indique quoi faire ; après correction, relancer `./scripts/deploy.sh`.

### 7. Migration base de données (première fois)

Si la table `users` n’a pas encore les colonnes Firebase :

```bash
# Avec Docker : exécuter le script dans le conteneur app
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec app python scripts/add_firebase_auth_columns.py
```

(En local, avec MySQL sur l’hôte : définir `MYSQL_HOST=localhost` et `MYSQL_PORT=3306` dans `.env`, puis `python scripts/add_firebase_auth_columns.py`.)

### 8. Vérifications

- [ ] Site accessible : `https://VOTRE_DOMAINE` ou `http://IP_SERVEUR`
- [ ] Connexion / inscription (Email et Google) fonctionnent
- [ ] Dans Firebase Console : domaine ajouté dans **Authorized domains**
- [ ] Pour l’app mobile : `EXPO_PUBLIC_API_URL=https://VOTRE_DOMAINE` et redirect Google si besoin

---

## Commandes utiles après migration

| Action | Commande |
|--------|----------|
| Voir les logs | `docker compose -f docker-compose.yml -f docker-compose.prod.yml logs -f app` |
| Redémarrer | `docker compose -f docker-compose.yml -f docker-compose.prod.yml restart app caddy` |
| Arrêter | `docker compose -f docker-compose.yml -f docker-compose.prod.yml down` |
| Reconstruire après mise à jour du code | `docker compose -f docker-compose.yml -f docker-compose.prod.yml build app && docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d app` |
