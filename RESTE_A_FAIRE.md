# Reste à faire – Firebase Auth

Les étapes suivantes ont été faites automatiquement :

- Script de migration créé : `scripts/add_firebase_auth_columns.py`
- `firebase-admin` ajouté dans `requirements.txt`
- Package `firebase` ajouté dans `mobile/package.json`
- Variables Firebase ajoutées dans `.env.example` et `mobile/.env` (à remplir)
- Documentation mise à jour dans `AUTH_README.md`

---

## À faire par vous

### 1. Firebase Console

1. Allez sur [console.firebase.google.com](https://console.firebase.google.com).
2. Créez un projet (ou utilisez un existant).
3. **Authentication** → **Sign-in method** :
   - Activez **Email/Password**.
   - Activez **Google** (et configurez l’écran de consentement si demandé).
4. **Paramètres du projet** (icône engrenage) → **Comptes de service** :
   - Cliquez sur **Générer une nouvelle clé privée**.
   - Enregistrez le fichier JSON (ex. `serviceAccountKey.json`).
5. Placez `serviceAccountKey.json` **à la racine du projet** (à côté de `app.py`). Ce fichier est déjà dans `.gitignore` (ne pas le committer).  
   **Important** : la clé doit être du **même projet** que l’app Web (même `project_id`).  
   Si vous avez l’erreur « Token invalide ou expiré » avec Google : vérifiez que `serviceAccountKey.json` correspond au projet Firebase utilisé (authentification-assistant-eni).
6. **Clé API pour le site (obligatoire)**  
   Dans **Paramètres du projet** → **Général** → **Vos applications** :
   - S’il n’y a pas d’app **Web** : cliquez sur **</>** (Web), enregistrez l’app (sans forcément activer le hosting).
   - Dans la config qui s’affiche, récupérez **apiKey** : c’est la clé qui **commence par `AIzaSy`** (pas une clé « AQ. » ou une clé créée dans Google Cloud > Credentials).
   - Utilisez aussi **projectId** et **authDomain** (`votre-projet.firebaseapp.com`).  
   **Erreur « api-keys-are-not-supported »** : vous avez mis une mauvaise clé (Android, GCP, etc.). Il faut **uniquement** la clé **Web** de cette section « Vos applications ».

---

### 2. Fichier `.env` à la racine du projet

Créez ou complétez `.env` (vous pouvez copier depuis `.env.example`) :

```env
# Déjà présents normalement
FLASK_APP=app.py
SECRET_KEY=...
MYSQL_HOST=...
# etc.

# Firebase (à remplir avec les valeurs de la console Firebase)
FIREBASE_SERVICE_ACCOUNT_PATH=serviceAccountKey.json
FIREBASE_API_KEY=votre_api_key_web
FIREBASE_AUTH_DOMAIN=votre-projet.firebaseapp.com
FIREBASE_PROJECT_ID=votre-projet
```

---

### 3. Appliquer la migration base de données

Une seule fois, à la racine du projet. Le script tourne **sur votre PC** (pas dans Docker).

- **MySQL dans Docker** : démarrez le conteneur, puis dans `.env` mettez **pour ce script** :
  ```env
  MYSQL_HOST=localhost
  MYSQL_PORT=3307
  ```
  (le port 3307 est celui exposé par Docker sur votre machine). Puis :
  ```bash
  docker compose up -d db
  python scripts/add_firebase_auth_columns.py
  ```
- **MySQL installé directement sur le PC** : `MYSQL_HOST=localhost`, MySQL démarré, puis lancez le script.

Cela ajoute la colonne `firebase_uid` et rend `password_hash` nullable sur la table `users`.

---

### 4. Dépendances Python (si pas déjà fait)

À la racine du projet :

```bash
pip install -r requirements.txt
```

Ou au minimum :

```bash
pip install firebase-admin
```

---

### 5. Application mobile – `mobile/.env`

Remplissez les variables Firebase dans `mobile/.env` avec les **mêmes** valeurs que pour le web (sauf l’URL de l’API) :

```env
EXPO_PUBLIC_API_URL=http://192.168.1.8
EXPO_PUBLIC_FIREBASE_API_KEY=votre_api_key_web
EXPO_PUBLIC_FIREBASE_AUTH_DOMAIN=votre-projet.firebaseapp.com
EXPO_PUBLIC_FIREBASE_PROJECT_ID=votre-projet
# Pour « Connexion avec Google » sur l’app mobile (même Client ID Web que Firebase)
EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID=xxx.apps.googleusercontent.com
```

**Connexion avec Google sur mobile** :  
1. **Récupérer le Web Client ID** : Firebase Console → **Authentication** → **Sign-in method** → **Google** → **Web client ID**. Colle-le dans `EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID` dans `mobile/.env`.  
2. **Redirect URI** (obligatoire, en `https://`) — **deux possibilités** :  
   - **Option A – Ton backend (sans Expo)** : définis `EXPO_PUBLIC_GOOGLE_REDIRECT_URI=https://TON_DOMAINE/auth/google-callback` dans `mobile/.env` (remplace `TON_DOMAINE` par l’URL de ton serveur Flask, ex. `https://api.monprojet.com`). Le backend expose déjà la route `GET /auth/google-callback`. Dans **Google Cloud Console** → **Credentials** → client OAuth 2.0 **Web** → **Authorized redirect URIs**, ajoute exactement cette URL (ex. `https://api.monprojet.com/auth/google-callback`) → **Save**.  
   - **Option B – Proxy Expo** : ne définis pas `EXPO_PUBLIC_GOOGLE_REDIRECT_URI`. Lance l’app, appuie sur « Connexion avec Google » et regarde la **console** : le message indique l’URI à ajouter (ex. `https://auth.expo.io/@ton_compte/eni-abt-smartguide`). Ajoute cette URI dans Google Cloud Console comme ci‑dessus.

**Si « Connexion avec Google » ne marche pas (mobile)** :  
- L’URL dans `EXPO_PUBLIC_GOOGLE_REDIRECT_URI` doit être **exactement** la même que dans Google Console (sans slash final), et ton serveur doit être **accessible en HTTPS** à cette adresse (en local, utilise un tunnel type ngrok si besoin).  
- Après toute modification de `mobile/.env`, **redémarre** le serveur Expo (`npm start`) et recharge l’app.  
- Avec l’option « ton backend », la page `/auth/google-callback` redirige l’app vers `eniabt://redirect#id_token=...` pour que l’app récupère le token.

Puis, dans le dossier `mobile` :

```bash
npm install
npm run start:clear
```

(`start:clear` vide le cache Expo et recharge le `.env` ; à utiliser après toute modification de `mobile/.env`.)

---

### 5b. Utiliser l’app mobile avec le QR code (Expo Go)

Pour ouvrir l’app sur ton téléphone en scannant le QR code :

1. **Même Wi‑Fi** : le PC et le téléphone doivent être sur le **même réseau Wi‑Fi** (pas le partage de connexion du téléphone).

2. **IP du PC et URL de l’API** : dans `mobile/.env`, mets `EXPO_PUBLIC_API_URL=http://TON_IP:5000` (Flask sur le port 5000). L’IP s’affiche au démarrage de Flask. Sinon : `ipconfig` → « Carte réseau sans fil Wi-Fi » → **Adresse IPv4**. Optionnel : `REACT_NATIVE_PACKAGER_HOSTNAME=TON_IP`.

3. **Lancer le backend** (à la racine du projet) : `python app.py` ou `flask run` (avec `--host=0.0.0.0` si besoin). Puis **Expo** (dossier `mobile`) : `npm start`, et scanne le QR code avec **Expo Go**.

4. **« Serveur inaccessible » (URL http://...:5000)** :
   - **Backend allumé** : le serveur Flask doit tourner sur le PC (ou `docker compose up app`).
   - **Pare-feu Windows** : autoriser le **port 5000** (entrant) pour le réseau privé. En **PowerShell (Admin)** :
     ```powershell
     New-NetFirewallRule -DisplayName "Flask Backend 5000" -Direction Inbound -LocalPort 5000 -Protocol TCP -Action Allow -Profile Private
     ```
   - **Même Wi‑Fi** : téléphone et PC sur le même réseau (pas partage de connexion).
   - Tester depuis le **navigateur du téléphone** : ouvrir `http://TON_IP:5000/` ; si la page s’affiche, l’app mobile pourra joindre l’API.
5. **Si le QR code Expo ne se connecte pas** :
   - **Pare-feu** : autoriser « Node.js » ou le port **8081** (entrant).
   - **Mode tunnel** (contourne le pare-feu, plus lent) :
     ```bash
     npm run start:tunnel
     ```
     Un QR code avec une URL `exp://...` via tunnel s’affiche ; scanne-le avec Expo Go.

5. **Avec Docker** (profil mobile) :
   ```bash
   docker compose --profile mobile up mobile-dev
   ```
   L’IP utilisée est celle de `REACT_NATIVE_PACKAGER_HOSTNAME` ou `EXPO_PUBLIC_API_URL` dans ton `.env`.

---

### 6. Docker : connexion / inscription avec Firebase (Email + Google)

Le `docker-compose.yml` monte désormais le code local (templates, auth, config) dans le conteneur `app` pour que **Connexion** et **Inscription** utilisent Firebase (Email + Google).

- À la racine du projet, le fichier **`serviceAccountKey.json`** doit être présent (téléchargé depuis la console Firebase).
- Redémarrer la stack après une modification du code ou du `.env` :
  ```bash
  docker compose up -d --build
  ```
  (ou `docker compose up -d` si vous n’avez pas modifié le Dockerfile.)
- Ouvrir **http://localhost/login** ou **http://localhost:5000/login** : vous devez voir « Se connecter avec Email » et « Connexion avec Google ». Si vous voyez « Firebase non configuré », vérifiez que `FIREBASE_API_KEY`, `FIREBASE_AUTH_DOMAIN`, `FIREBASE_PROJECT_ID` sont bien renseignés dans `.env`.

### 7. Vérifications rapides

- **Backend** : lancer l’app Flask, aller sur `/login` → la page doit s’afficher (et afficher une erreur « Firebase non configuré » tant que les clés ne sont pas dans `.env`).
- **Web** : après avoir renseigné `.env`, recharger `/login` → connexion Email et **Google** doivent être proposées.
- **Mobile** : après avoir renseigné `mobile/.env` et fait `npm install`, lancer l’app Expo et tester la connexion par email.

---

### 8. Google Sign-In sur l’app mobile (déjà en place)

« Connexion avec Google » et « S'inscrire avec Google » sont déjà implémentés sur mobile avec **expo-auth-session**. Le token est envoyé à `/auth/verify-token` comme sur le web.

Config (voir section 5) :
- **EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID** dans `mobile/.env` (Client ID Web utilisé par Firebase).
- **Redirect URI** : soit **ton backend** (`EXPO_PUBLIC_GOOGLE_REDIRECT_URI=https://ton-domaine.com/auth/google-callback` — la route `GET /auth/google-callback` existe déjà sur le backend), soit le **proxy Expo** (ne pas définir cette variable ; l’URI s’affiche dans la console). Ajouter l’URI choisie dans Google Cloud Console → Credentials → client Web → Authorized redirect URIs.

---

## Récapitulatif des fichiers modifiés / créés

| Fichier | Rôle |
|--------|------|
| `scripts/add_firebase_auth_columns.py` | Migration BDD (firebase_uid, password_hash nullable) |
| `requirements.txt` | Dépendance `firebase-admin` |
| `mobile/package.json` | Dépendance `firebase` |
| `.env.example` | Variables Firebase documentées |
| `mobile/.env` | Variables Firebase + Google (à remplir) |
| `mobile/.env.example` | Modèle pour mobile/.env (copier puis remplir) |
| `AUTH_README.md` | Doc auth + Firebase |
| `RESTE_A_FAIRE.md` | Ce fichier |
