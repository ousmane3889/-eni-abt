# ENI-ABT SmartGuide – Application mobile

Application mobile React Native (Expo) pour l’Assistant ENI-ABT. Copie conforme du frontend web, sans page admin.

## Prérequis

- Node.js 18+
- npm ou yarn
- Expo Go sur votre téléphone (pour tester) ou un émulateur Android / simulateur iOS

## Installation

```bash
cd mobile
npm install
```

### Assets (icône et splash)

Si l’app demande des fichiers d’assets manquants, créez au moins des placeholders ou copiez depuis un template Expo :

```bash
npx create-expo-app@latest _tmp --template blank
cp _tmp/assets/* assets/
rm -rf _tmp
```

Ou ajoutez manuellement dans `assets/` :

- `icon.png` (1024x1024)
- `splash-icon.png` (splash)
- `adaptive-icon.png` (Android, 1024x1024)

## Configuration du backend

L’app appelle le backend Flask. En local, le backend doit être accessible depuis l’appareil (même réseau ou tunnel).

1. **Créer un fichier `.env`** à la racine de `mobile/` :

   ```
   EXPO_PUBLIC_API_URL=http://192.168.1.XXX:5000
   ```

   Remplacez `192.168.1.XXX` par l’IP de votre machine sur le réseau local (ou utilisez un tunnel type ngrok).

2. **Démarrer le backend** (depuis la racine du projet) :

   ```bash
   docker compose up -d
   # ou
   python app.py
   ```

3. Sur Android, `localhost` ne pointe pas vers votre PC : utilisez toujours l’IP locale ou une URL ngrok.

### Build pour le serveur (production)

Pour que l'app mobile pointe vers le backend déployé : dans `mobile/.env`, mettre `EXPO_PUBLIC_API_URL=http://IP_DU_SERVEUR` (sans `:5000` si Caddy écoute sur 80). Sur le serveur, `apply-config.sh` copie `configuration/mobile.env.server` vers `mobile/.env`. Google : `EXPO_PUBLIC_GOOGLE_REDIRECT_URI=http://IP_DU_SERVEUR/auth/google-callback` et ajouter cette URI dans Google Cloud Console. Voir `configuration/README.md` et `CONFIG_API.md`.

## Lancer l’app

```bash
npm start
```

Puis scannez le QR code avec Expo Go (Android) ou la caméra (iOS), ou appuyez sur `a` (Android) / `i` (iOS) pour l’émulateur.

### Lancement via Docker Compose (profil mobile)

Depuis la racine du projet :

```bash
docker compose --profile mobile up -d mobile-dev
```

Le service Expo est exposé sur les ports `8081`, `19000`, `19001`, `19002`.

### Pas de QR code ? Se connecter manuellement

Quand Expo tourne dans Docker, le QR code n’apparaît souvent pas dans les logs. Sur ton téléphone :

1. Ouvre **Expo Go**.
2. Choisis **« Entrer l’URL manuellement »** (ou « Connect to a local dev server »).
3. Saisis l’URL (remplace `192.168.1.4` par l’IP de ton PC si besoin) :
   ```
   exp://192.168.1.4:8081
   ```
4. Téléphone et PC doivent être sur le **même Wi‑Fi**.

Pour connaître l’IP de ton PC : `ipconfig` (Windows) → adresse IPv4 du Wi‑Fi.

## Structure

- `app/` – Routes Expo Router (onglets, login, register, formation)
- `src/api/` – Client API (auth, chat, config)
- `src/auth/` – Contexte auth, stockage sécurisé du token, refresh
- `src/theme/` – Thème clair/sombre (aligné sur le frontend web)
- `src/data/` – Données statiques (formations)
- `src/types/` – Types TypeScript

## Écrans

- **Accueil** – Hero, « Pourquoi nous », CTA
- **Présentation** – Histoire, valeurs, missions ENI-ABT
- **Formations** – Liste des formations, détail au tap
- **Assistant (Chat)** – Réservé aux utilisateurs connectés, envoi de messages vers le backend
- **Profil** – Connexion / Inscription si non connecté ; profil, thème, changement de mot de passe, déconnexion si connecté

Pas d’écran admin dans l’app mobile.
