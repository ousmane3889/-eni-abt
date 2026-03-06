# Adapter les fichiers de configuration pour le serveur

Voici ce qu’il faut **modifier** dans tes fichiers de configuration quand tu déploies sur ton serveur (Hostinger VPS).

**Méthode recommandée** : utiliser le dossier **`configuration/`** — des copies conformes adaptées serveur avec des placeholders `__XXX__` à remplir, puis exécuter sur le serveur : `bash configuration/apply-config.sh`. Voir **configuration/README.md** pour la liste des emplacements à modifier.

---

## 1. `.env` (à la racine du projet, sur le serveur)

À adapter **sur le serveur** (ou avant de copier ton `.env` vers le serveur).

| Variable | En local | Sur le serveur |
|----------|----------|----------------|
| **APP_DOMAIN** | `localhost` ou ton IP locale | **Ton domaine** (ex. `app.mondomaine.com`) ou **l’IP publique du VPS** (ex. `187.124.33.170`) |
| **LETSENCRYPT_EMAIL** | vide | **Ton email** (pour le certificat HTTPS Let’s Encrypt) |
| **OPENROUTER_HTTP_REFERER** | `https://localhost` | `https://TON_DOMAINE` ou `https://IP_DU_SERVEUR` (même valeur que l’URL d’accès au site) |
| **MYSQL_HOST** | `db` ou `localhost` | **`db`** (ne pas changer si tu utilises Docker Compose) |
| **MYSQL_PASSWORD** | ton mot de passe local | **Mot de passe fort** différent pour la production (ne pas réutiliser le dev) |
| **MYSQL_ROOT_PASSWORD** | (dans docker-compose / .env) | **Mot de passe fort** pour la prod |
| **SECRET_KEY** | (quelconque en dev) | **Nouvelle chaîne aléatoire** pour la prod : `openssl rand -hex 32` |
| **JWT_SECRET_KEY** | (quelconque en dev) | **Nouvelle chaîne aléatoire** pour la prod : `openssl rand -hex 32` |
| **SESSION_COOKIE_SECURE** | `1` si HTTPS | **`1`** en prod (HTTPS) |
| **FIREBASE_*** | (tes clés) | **Les mêmes** que en local (API Key, Auth Domain, Project ID) |
| **FIREBASE_SERVICE_ACCOUNT_PATH** | `serviceAccountKey.json` | **`serviceAccountKey.json`** (inchangé, le fichier doit être présent sur le serveur) |

À **ne pas changer** (sauf besoin particulier) : `MYSQL_HOST=db`, `REDIS_URL=redis://redis:6379/0`, `PORT=5000`, `TRUST_PROXY=1`, `PREFERRED_URL_SCHEME=https`, variables Firebase si déjà correctes.

---

## 2. `Caddyfile` (sur le serveur)

- Si tu **as un domaine** : utilise le modèle production. Les variables `APP_DOMAIN` et `LETSENCRYPT_EMAIL` sont lues depuis ton **.env** par Caddy (via l’injection d’environnement de ton `docker-compose`). Il suffit que ton **.env** contienne :
  - `APP_DOMAIN=app.mondomaine.com`
  - `LETSENCRYPT_EMAIL=ton@email.com`
- Si tu **n’as pas de domaine** : un Caddyfile minimal suffit, par ex. :
  ```
  :80 {
      reverse_proxy app:5000
  }
  ```
  Tu accèderas au site en `http://IP_DU_SERVEUR`.

Aucune modification manuelle dans le Caddyfile n’est nécessaire si tu as bien rempli **APP_DOMAIN** et **LETSENCRYPT_EMAIL** dans `.env` et que tu utilises `Caddyfile.production.example` copié en `Caddyfile`.

---

## 3. `mobile/.env` (pour l’app mobile qui pointe vers le serveur)

À modifier **sur ton PC** (ou dans le repo) pour que l’app mobile appelle le **backend sur le serveur** :

| Variable | En local (dev) | Pour le serveur (prod) |
|----------|----------------|-------------------------|
| **EXPO_PUBLIC_API_URL** | `http://192.168.1.8:5000` ou `http://localhost:5000` | **`https://TON_DOMAINE`** ou **`http://IP_DU_SERVEUR`** (sans port si Caddy sur 80/443) |
| **REACT_NATIVE_PACKAGER_HOSTNAME** | IP de ton PC | Garde l’IP de ton PC si tu fais tourner Expo en local ; sinon pas utilisé en build de prod |
| **EXPO_PUBLIC_GOOGLE_REDIRECT_URI** | (optionnel) | **`https://TON_DOMAINE/auth/google-callback`** (à ajouter aussi dans Google Cloud Console → Authorized redirect URIs) |

Les variables Firebase (`EXPO_PUBLIC_FIREBASE_*`, `EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID`) restent les **mêmes** que pour le web.

---

## 4. Résumé rapide

**Sur le serveur, dans `.env` :**

1. **APP_DOMAIN** = ton domaine ou l’IP du VPS  
2. **LETSENCRYPT_EMAIL** = ton email (pour HTTPS)  
3. **OPENROUTER_HTTP_REFERER** = `https://` + même valeur que APP_DOMAIN  
4. **MYSQL_PASSWORD** et **MYSQL_ROOT_PASSWORD** = mots de passe forts dédiés prod  
5. **SECRET_KEY** et **JWT_SECRET_KEY** = générer avec `openssl rand -hex 32` (une fois chacun)  
6. Garder **FIREBASE_*** et **FIREBASE_SERVICE_ACCOUNT_PATH** comme en local  

**Caddyfile** : pas de changement manuel si `.env` est bon (ou Caddyfile minimal `:80 { reverse_proxy app:5000 }` sans domaine).

**mobile/.env** (pour que l’app appelle le serveur) : **EXPO_PUBLIC_API_URL** = `https://TON_DOMAINE` (ou `http://IP_DU_SERVEUR`), et **EXPO_PUBLIC_GOOGLE_REDIRECT_URI** = `https://TON_DOMAINE/auth/google-callback` si tu utilises Google.

---

## 5. Après modification

- Redémarrer la stack sur le serveur :  
  `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --force-recreate`
- Dans **Firebase Console** → Authentication → Sign-in method → **Authorized domains** : ajouter ton domaine (ou l’IP si tu testes en HTTP).
- Dans **Google Cloud Console** → Credentials → client OAuth 2.0 **Web** → **Authorized redirect URIs** : ajouter `https://TON_DOMAINE/auth/google-callback`.
