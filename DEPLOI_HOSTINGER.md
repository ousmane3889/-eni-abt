# Déployer le projet sur Hostinger (VPS)

Ce guide décrit comment héberger votre application (Flask + MySQL + Redis + Caddy) sur un **VPS Hostinger** pour que les utilisateurs puissent s’y connecter (web et app mobile).

**Pour une checklist courte, voir [CHECKLIST_MIGRATION.md](CHECKLIST_MIGRATION.md).**

### Fichiers prévus pour la migration

| Fichier | Rôle |
|--------|------|
| `CHECKLIST_MIGRATION.md` | Étapes courtes à cocher |
| `scripts/deploy.sh` | Déploiement en une commande (Docker + compose prod) |
| `scripts/generate-secrets.sh` | Génère SECRET_KEY et JWT_SECRET_KEY pour .env |
| `docker-compose.prod.yml` | Override production (code dans l’image, pas de montages dev) |
| `Caddyfile.production.example` | Caddyfile domaine + HTTPS |
| `.env.production.example` | Modèle .env minimal pour la prod |

---

## 1. Prérequis

- Un **compte Hostinger** ([hostinger.com](https://www.hostinger.com) ou [hostinger.fr](https://www.hostinger.fr)).
- Un **VPS Hostinger** avec Ubuntu (22.04 ou 24.04 recommandé). Le VPS apparaît dans la section **VPS** du panneau de contrôle (hPanel).
- Un **nom de domaine** (optionnel mais recommandé pour HTTPS et Firebase). Sinon, les utilisateurs accèderont via l’IP publique (ex. `http://IP_PUBLIQUE`).
- Votre projet en local (Git ou archive à envoyer sur le serveur).

---

## 2. Créer et configurer un VPS sur Hostinger

1. Connectez-vous au **panneau Hostinger** (hPanel) et ouvrez la section **VPS**.
2. Si vous n’avez pas encore de VPS : commandez un **VPS** (KVM) et choisissez **Ubuntu 22.04** (ou 24.04) comme système d’exploitation.
3. Une fois le VPS créé, le **tableau de bord VPS** affiche :
   - **Aperçu** : IP, statut, infos système
   - **Paramètres** : mot de passe root, SSH, pare-feu, nom d’hôte
   - **Système d’exploitation** : possibilité de réinstaller ou changer d’OS
4. Récupérez les identifiants dans **Accès VPS** : **adresse IP**, **utilisateur** (souvent `root`), **port SSH** (souvent 22), **mot de passe**.
5. Optionnel : configurez une **clé SSH** dans les paramètres pour vous connecter sans mot de passe (plus sécurisé).
6. Notez l’**IP publique** du serveur.

---

## 3. Pare-feu : ouvrir les ports 80 et 443

Hostinger propose un **pare-feu** dans les paramètres du VPS. Assurez-vous que les ports suivants sont autorisés :

- **22** (SSH)
- **80** (HTTP)
- **443** (HTTPS)

Vous pouvez aussi gérer le pare-feu directement sur le serveur avec **ufw** une fois connecté en SSH (section 5) :

```bash
sudo ufw allow 22    # SSH
sudo ufw allow 80    # HTTP
sudo ufw allow 443   # HTTPS
sudo ufw enable
```

---

## 4. Se connecter au VPS en SSH

Depuis votre PC (PowerShell ou terminal) :

**Avec mot de passe (fourni par Hostinger dans « Accès VPS ») :**
```bash
ssh root@IP_PUBLIQUE_HOSTINGER
```
(Si le port SSH n’est pas 22, utilisez par ex. : `ssh -p PORT root@IP_PUBLIQUE_HOSTINGER`.)

**Avec clé SSH :**
```bash
ssh -i chemin/vers/votre-cle.prv root@IP_PUBLIQUE_HOSTINGER
```

Hostinger peut fournir une **commande SSH complète** dans l’interface ; vous pouvez la copier-coller dans votre terminal.

---

## 5. Installer Docker sur le VPS

Une fois connecté au serveur :

```bash
# Mise à jour
sudo apt update && sudo apt upgrade -y

# Docker
sudo apt install -y ca-certificates curl gnupg
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg
echo "deb [arch=$(dpkg --print-architecture)] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

# Permettre à l'utilisateur courant de lancer Docker (optionnel)
sudo usermod -aG docker $USER
# Puis se déconnecter et se reconnecter
```

Vérifier : `docker --version` et `docker compose version`.

---

## 6. Déployer le projet sur le serveur

**Option A – Cloner depuis Git (recommandé)**

```bash
cd ~
git clone https://github.com/VOTRE_UTILISATEUR/VOTRE_REPO.git eni-abt
cd eni-abt
```

**Option B – Copier tout le projet depuis votre PC**

Depuis votre PC (PowerShell), dans le dossier du projet ou en indiquant le chemin complet :

```powershell
# Créer le dossier sur le serveur, puis copier tout le contenu du projet
ssh root@IP_PUBLIQUE_HOSTINGER "mkdir -p ~/eni-abt"
scp -r "C:\Users\USER\Documents\mini projet\Informatique\me\*" root@IP_PUBLIQUE_HOSTINGER:~/eni-abt/
```

Avec une clé SSH :

```powershell
scp -i chemin/vers/cle.prv -r "C:\Users\USER\Documents\mini projet\Informatique\me\*" root@IP_PUBLIQUE_HOSTINGER:~/eni-abt/
```

Puis sur le serveur : `cd ~/eni-abt`. Vous pourrez lancer le déploiement (section 7) ; l’image **app** sera construite sur le serveur à ce moment-là.

---

## 7. Fichier `.env` et déploiement en un script

Sur le serveur, **à la racine du projet** (répertoire où se trouvent `docker-compose.yml` et `app.py`) :

```bash
cd ~/eni-abt
cp .env.example .env
bash scripts/generate-secrets.sh   # affiche SECRET_KEY et JWT_SECRET_KEY à coller dans .env
nano .env   # remplir APP_DOMAIN, MYSQL_PASSWORD, FIREBASE_*, etc.
```

Si `bash scripts/generate-secrets.sh` indique « No such file or directory », vérifiez que vous êtes bien dans le projet : `pwd` doit montrer le chemin contenant `docker-compose.yml` (par ex. `/root/eni-abt`).

Puis lancez le déploiement (build + démarrage des services en mode production) :

```bash
chmod +x scripts/deploy.sh
./scripts/deploy.sh
```

Le script `deploy.sh` vérifie Docker, crée `.env` depuis `.env.example` si absent (et génère les secrets), utilise le Caddyfile production si un domaine est configuré, et lance `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d`. En production, le code est dans l’image (voir `docker-compose.prod.yml`), seul `serviceAccountKey.json` est monté depuis l’hôte.

À adapter dans `.env` au minimum :

| Variable | Exemple production |
|--------|---------------------|
| `SECRET_KEY` | Chaîne aléatoire forte (générer avec `openssl rand -hex 32`) |
| `APP_DOMAIN` | Votre domaine (ex. `app.mondomaine.com`) ou l’IP publique pour tester |
| `MYSQL_HOST` | `db` (nom du service dans docker-compose) |
| `MYSQL_PASSWORD` | Mot de passe robuste |
| `JWT_SECRET_KEY` | Chaîne aléatoire (ex. `openssl rand -hex 32`) |
| `LETSENCRYPT_EMAIL` | Votre email (pour certificat HTTPS Let’s Encrypt) |
| `FIREBASE_*` | Mêmes valeurs que en local (clé Web, projectId, etc.) |
| `FIREBASE_SERVICE_ACCOUNT_PATH` | `serviceAccountKey.json` (le fichier doit être présent sur le serveur) |

Copiez aussi **serviceAccountKey.json** (Firebase) sur le serveur, au même endroit que `app.py` (ne pas le committer dans Git).

---

## 8. HTTPS avec un nom de domaine (recommandé)

Si vous avez un **domaine** (ex. `app.mondomaine.com`) :

1. **DNS** : créez un enregistrement **A** pointant vers l’**IP publique** de votre VPS Hostinger (dans la gestion DNS Hostinger ou chez votre registrar).
2. Dans **.env** sur le serveur :
   - `APP_DOMAIN=app.mondomaine.com`
   - `LETSENCRYPT_EMAIL=votre@email.com`
3. Utilisez le **Caddyfile** prévu pour la production (domaine + HTTPS) :
   ```bash
   cp Caddyfile.production.example Caddyfile
   ```
   Le fichier utilise la variable `APP_DOMAIN` de votre `.env`. Puis redémarrez les conteneurs :
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --force-recreate caddy
   ```

Sans domaine, vous pouvez laisser le Caddyfile actuel (`:80 { reverse_proxy app:5000 }`) et accéder au site en **http://IP_PUBLIQUE**. Pour l’app mobile et Firebase (Google), un domaine en **HTTPS** est préférable.

---

## 9. Lancer la stack (avec le script ou manuellement)

**Recommandé** : utiliser le script de déploiement (voir section 7) :

```bash
./scripts/deploy.sh
```

**Manuel** (avec les fichiers de production) :

```bash
cd ~/eni-abt
docker compose -f docker-compose.yml -f docker-compose.prod.yml build app
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d app caddy db redis
```

Vérifier les conteneurs : `docker compose -f docker-compose.yml -f docker-compose.prod.yml ps`. Les services `app`, `caddy`, `db`, `redis` doivent être « Up ».

Si le pare-feu (ufw) n’a pas encore été configuré sur le serveur :

```bash
sudo ufw allow 80
sudo ufw allow 443
sudo ufw allow 22   # SSH
sudo ufw enable
```

---

## 10. Après déploiement : utilisateurs et app mobile

- **Site web** : les utilisateurs ouvrent `https://app.mondomaine.com` (ou `http://IP_PUBLIQUE` si pas de domaine).
- **Firebase** : dans la console Firebase (Authentication → Sign-in method → Google), ajoutez votre domaine dans les **authorized domains** (ex. `app.mondomaine.com`). Pour la redirection Google (app mobile), ajoutez `https://app.mondomaine.com/auth/google-callback` dans les **Authorized redirect URIs** du client OAuth Web (Google Cloud Console).
- **App mobile** : dans `mobile/.env` (ou votre config de build), définissez l’URL de production, par ex. :
  - `EXPO_PUBLIC_API_URL=https://app.mondomaine.com`
  Les utilisateurs qui installent l’app pourront alors se connecter au backend hébergé sur Hostinger.

---

## 11. Résumé des commandes utiles

| Action | Commande |
|--------|----------|
| Voir les logs | `docker compose -f docker-compose.yml -f docker-compose.prod.yml logs -f app` |
| Redémarrer les services | `docker compose -f docker-compose.yml -f docker-compose.prod.yml restart app caddy` |
| Arrêter tout | `docker compose -f docker-compose.yml -f docker-compose.prod.yml down` |
| Reconstruire après un changement de code | `docker compose -f docker-compose.yml -f docker-compose.prod.yml build app && docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d app` |

---

## 12. Sécurité (raccourci)

- Ne commitez jamais `.env` ni `serviceAccountKey.json`.
- Utilisez des mots de passe et `SECRET_KEY` / `JWT_SECRET_KEY` forts.
- Limitez les accès SSH (clé uniquement, désactiver la connexion root par mot de passe si possible).
- Gardez le système et Docker à jour (`apt update && apt upgrade`, images à jour).

En suivant ces étapes, votre projet tourne sur Hostinger et les utilisateurs peuvent s’y connecter (navigateur et app mobile) une fois le domaine et l’app mobile configurés comme ci-dessus.
