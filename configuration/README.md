# Dossier configuration — Fichiers adaptés serveur

Ce dossier contient des **copies conformes** des fichiers de configuration adaptées au déploiement sur le serveur (Hostinger VPS). Remplissez tous les `__XXX__` puis exécutez le script `apply-config.sh` sur le serveur pour appliquer les modifications.

---

## Emplacements des modifications

### Fichier : `configuration/.env.server`

| Placeholder | À remplacer par | Exemple |
|-------------|-----------------|---------|
| **__SECRET_KEY__** | Clé secrète Flask (générer : `openssl rand -hex 32`) | Chaîne 64 caractères hex |
| **__APP_DOMAIN__** | Domaine ou IP du serveur | `app.mondomaine.com` ou `187.124.33.170` |
| **__LETSENCRYPT_EMAIL__** | Votre email (certificat HTTPS) | `vous@email.com` |
| **__OPENROUTER_HTTP_REFERER__** | URL du site (https + domaine ou IP) | `https://app.mondomaine.com` |
| **__MYSQL_PASSWORD__** | Mot de passe MySQL (utilisateur app) | Mot de passe fort |
| **__MYSQL_ROOT_PASSWORD__** | Mot de passe root MySQL | Mot de passe fort |
| **__JWT_SECRET_KEY__** | Clé JWT (générer : `openssl rand -hex 32`) | Chaîne 64 caractères hex |
| **__FIREBASE_API_KEY__** | Clé API Web Firebase (Firebase Console) | `AIzaSy...` |
| **__FIREBASE_AUTH_DOMAIN__** | Auth domain Firebase | `mon-projet.firebaseapp.com` |
| **__FIREBASE_PROJECT_ID__** | ID projet Firebase | `mon-projet` |
| **__API_KEY__** | Clé API OpenRouter (chat/RAG) | Votre clé OpenRouter |

**Lignes concernées (approximatives)** : SECRET_KEY (l.9), APP_DOMAIN (l.14), LETSENCRYPT_EMAIL (l.16), OPENROUTER_HTTP_REFERER (l.22), MYSQL_PASSWORD (l.34), MYSQL_ROOT_PASSWORD (l.36), JWT_SECRET_KEY (l.41), FIREBASE_* (l.52-54), API_KEY (l.60).

**Déploiement avec l’IP du serveur (sans domaine, HTTP uniquement)** : définir `PREFERRED_URL_SCHEME=http` et `SESSION_COOKIE_SECURE=0` dans `.env.server`. Le script `apply-config.sh` utilisera automatiquement un Caddyfile HTTP (`:80`) lorsque `APP_DOMAIN` est une IP ou `localhost`.

---

### Fichier : `configuration/Caddyfile.server`

Aucune modification nécessaire. Le fichier utilise les variables `APP_DOMAIN` et `LETSENCRYPT_EMAIL` du `.env` injectées par Docker.

---

### Fichier : `configuration/mobile.env.server`

| Placeholder | À remplacer par | Exemple |
|-------------|-----------------|---------|
| **__EXPO_PUBLIC_API_URL__** | URL du backend en prod | `https://app.mondomaine.com` ou `http://IP_SERVEUR` |
| **__EXPO_PUBLIC_FIREBASE_API_KEY__** | Même que FIREBASE_API_KEY (racine) | `AIzaSy...` |
| **__EXPO_PUBLIC_FIREBASE_AUTH_DOMAIN__** | Même que FIREBASE_AUTH_DOMAIN | `mon-projet.firebaseapp.com` |
| **__EXPO_PUBLIC_FIREBASE_PROJECT_ID__** | Même que FIREBASE_PROJECT_ID | `mon-projet` |
| **__EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID__** | Client ID OAuth Web (Firebase → Google) | ID Google Cloud |
| **__EXPO_PUBLIC_GOOGLE_REDIRECT_URI__** | URL callback Google | `https://app.mondomaine.com/auth/google-callback` |

**Lignes concernées** : EXPO_PUBLIC_API_URL (l.7), FIREBASE_* (l.12-15), GOOGLE_WEB_CLIENT_ID (l.18), GOOGLE_REDIRECT_URI (l.21).

**App mobile (build pour le serveur)** : après avoir rempli les placeholders, ce fichier est copié en `mobile/.env` par `apply-config.sh` sur le serveur. Pour un build **local** qui pointe vers le serveur, copiez `configuration/mobile.env.server` vers `mobile/.env` en remplaçant `__EXPO_PUBLIC_API_URL__` par l'URL du serveur (ex. `http://187.124.33.170`). Connexion Google : définir `EXPO_PUBLIC_GOOGLE_REDIRECT_URI=http://IP/auth/google-callback` et ajouter cette URI dans Google Cloud Console.

---

## Vérification avant d’appliquer

Recherchez tous les placeholders restants :

- **Sous Linux / Mac** : `grep -r '__[A-Z_]*__' configuration/`
- **Sous Windows (PowerShell)** : `Get-ChildItem configuration -Recurse -File | Select-String '__\w+__'`

Il ne doit plus rester de `__XXX__` dans les fichiers avant d’exécuter le script.

---

## Appliquer les configurations sur le serveur

1. Copiez le dossier `configuration/` sur le serveur (avec le reste du projet, ou seul).
2. Remplissez tous les `__XXX__` dans les fichiers de ce dossier.
3. À la racine du projet sur le serveur, exécutez :
   ```bash
   bash configuration/apply-config.sh
   ```
4. Redémarrez la stack si nécessaire :
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --force-recreate
   ```

Voir le script `apply-config.sh` dans ce dossier pour les détails (sauvegarde, copies).
