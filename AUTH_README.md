# Authentification et gestion des utilisateurs

## Firebase Auth (Email/Password + Google)

L'authentification utilise **Firebase Auth** pour la connexion (Email/Mot de passe et Google). Le backend vérifie les tokens Firebase via l’Admin SDK.

### Configuration Firebase

1. **Console Firebase** : [firebase.google.com](https://console.firebase.google.com)
2. Créez un projet et activez **Authentication** > **Sign-in method** : Email/Password et Google
3. Téléchargez la clé de compte de service : **Paramètres projet** > **Comptes de service** > **Générer une clé privée** → enregistrez `serviceAccountKey.json` à la racine du projet
4. Dans `.env` :
   ```
   FIREBASE_SERVICE_ACCOUNT_PATH=serviceAccountKey.json
   FIREBASE_API_KEY=...
   FIREBASE_AUTH_DOMAIN=votre-projet.firebaseapp.com
   FIREBASE_PROJECT_ID=votre-projet
   ```

### Base de données

Après la migration (voir ci-dessous), la table `users` a les colonnes `firebase_uid` (nullable) et `password_hash` (nullable pour les comptes Firebase).

---

## Prérequis

- **MySQL** installé et en cours d'exécution
- Base de données créée avec encodage UTF-8 :
  ```sql
  CREATE DATABASE eni_auth CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
  ```

## Configuration (.env)

Copiez `.env.example` vers `.env` et renseignez au minimum :

- `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE`
- `SECRET_KEY` ou `JWT_SECRET_KEY` (clé secrète pour les sessions JWT)

Optionnel : `FIRST_ADMIN_USER`, `FIRST_ADMIN_EMAIL`, `FIRST_ADMIN_PASSWORD` pour créer un premier compte admin au premier lancement du script d’init.

## Installation des dépendances

```bash
pip install -r requirements.txt
```

(Nouveautés : PyJWT, bcrypt.)

## Création des tables et premier admin

**Option 1 – Script d’initialisation (recommandé)**  
Depuis la racine du projet :

```bash
python scripts/init_db.py
```

Cela crée les tables `roles`, `users`, `user_roles`, `sessions`, `login_history` et les rôles par défaut. Si les variables `FIRST_ADMIN_*` sont définies dans `.env`, un premier utilisateur admin est créé.

**Option 2 – Flask-Migrate**

```bash
flask db init
flask db migrate -m "auth tables"
flask db upgrade
```

Puis exécuter une fois le script pour les rôles et éventuellement le premier admin :

```bash
python scripts/init_db.py
```

## Endpoints API

| Méthode | URL | Description |
|--------|-----|-------------|
| POST | `/auth/verify-token` | Vérifie un token Firebase (Email/Password ou Google) |
| POST | `/auth/register` | Inscription (legacy, utilisateurs sans Firebase) |
| POST | `/auth/login` | Connexion (legacy JWT) |
| POST | `/auth/logout` | Déconnexion (invalide le token) |
| GET | `/auth/profile` | Profil (token requis) |
| POST | `/auth/change-password` | Changement de mot de passe (token requis) |
| GET | `/auth/users` | Liste des utilisateurs (admin) |
| POST | `/auth/users` | Création d’un utilisateur (admin) |
| GET | `/auth/users/<id>` | Détail d’un utilisateur (admin) |
| PUT | `/auth/users/<id>` | Modification d’un utilisateur (admin) |
| DELETE | `/auth/users/<id>` | Désactivation d’un utilisateur (admin) |
| GET | `/auth/login-history` | Historique des connexions (admin) |

Le token (JWT local ou Firebase ID token) doit être envoyé dans le header :  
`Authorization: Bearer <token>`.

## Pages

- **Connexion** : `/login`
- **Inscription** : `/register`

Liens présents dans la barre de navigation du site.

## Administration des utilisateurs

1. Se connecter avec un compte ayant le rôle **admin**.
2. Aller sur `/admin` puis onglet **Utilisateurs**.
3. Gestion : liste, filtres, création, modification, activation/désactivation, historique des connexions.

## Rôles

- **admin** : accès total (dont gestion des utilisateurs)
- **moderator** : modération des contenus
- **student** : accès étudiant
- **user** : utilisateur de base

L’inscription publique attribue par défaut le rôle **user**, ou **student** si l’email appartient au domaine configuré dans `ENI_EMAIL_DOMAIN`.

## Sécurité

- **Firebase** : authentification Email/Password et Google ; tokens vérifiés côté backend.
- Mots de passe hashés avec **bcrypt** (utilisateurs legacy).
- **Rate limiting** sur les tentatives de connexion (par IP).
- **Journalisation** des tentatives de connexion (succès/échec, IP, user-agent).
- Validation des mots de passe (longueur, majuscule, minuscule, chiffre, caractère spécial) configurable dans `.env`.
