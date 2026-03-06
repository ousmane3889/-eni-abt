# Estimation des ressources (mémoire et disque)

Ce document estime la **RAM** et l’**espace disque** nécessaires pour faire tourner le projet (stack Flask + MySQL + Redis + Caddy) avec toutes les dépendances, sur un VPS (ex. Hostinger).

---

## Stack déployée (production minimale)

| Composant        | Rôle                                      |
|------------------|--------------------------------------------|
| **OS**           | Ubuntu 22.04 / 24.04                       |
| **Docker**       | Moteur + Compose                           |
| **app**          | Flask + Waitress, PyTorch (CPU), sentence-transformers, FAISS, OCR (Tesseract) |
| **db**           | MySQL 8.0                                  |
| **redis**        | Redis 7 (cache / sessions)                  |
| **caddy**        | Reverse proxy + HTTPS (Let’s Encrypt)      |

Optionnel (non inclus dans l’estimation minimale) : **rag-worker** (entraînement), **mobile-dev** (Expo), **Grafana** / **Dozzle**.

---

## Mémoire RAM

### Par composant (ordre de grandeur)

| Composant | RAM typique | Notes |
|-----------|-------------|--------|
| **Système (Ubuntu)** | 400–600 Mo | Idle + SSH, système de base |
| **Docker daemon** | 200–400 Mo | Gestion des conteneurs |
| **MySQL 8.0** | 400–800 Mo | Défaut MySQL, selon `innodb_buffer_pool_size` |
| **Redis 7** | 30–80 Mo | Faible charge, cache/sessions |
| **Caddy** | 20–40 Mo | Reverse proxy + TLS |
| **App (Flask + PyTorch + modèle)** | 1,2–2 Go | Voir détail ci‑dessous |
| **Total (production minimale)** | **~2,5–4 Go** | |

### Détail « app »

- **PyTorch (CPU)** : ~500 Mo–1 Go en runtime.
- **sentence-transformers** (modèle par défaut `all-MiniLM-L6-v2`) : ~90 Mo sur disque, ~200–400 Mo en RAM une fois chargé.
- **FAISS** : dépend du nombre de chunks indexés ; compter ~100–500 Mo pour un corpus moyen.
- **Flask + Waitress + reste (OCR, etc.)** : ~100–300 Mo.

En pratique, prévoir **au moins 1,5–2 Go RAM** pour le conteneur **app** seul.

### Recommandations RAM

| Scénario | RAM minimale | RAM recommandée |
|----------|----------------|------------------|
| **Production (app + db + redis + caddy)** | 4 Go | **6 Go** |
| Avec **rag-worker** lancé en parallèle (train.py) | 6 Go | **8 Go** |
| Avec **mobile-dev** (Expo) en plus | 6 Go | **8 Go** |

En dessous de **4 Go**, le risque de swap et de lenteurs est élevé (surtout au démarrage du modèle et lors des requêtes RAG).

---

## Espace disque

### Par composant

| Élément | Taille typique | Notes |
|--------|----------------|--------|
| **Système Ubuntu** | 2–3 Go | Base + mises à jour |
| **Image Docker « app »** | 4–6 Go | Python 3.12 + PyTorch CPU + sentence-transformers + FAISS + Playwright/Tesseract/Poppler, etc. |
| **Image MySQL 8.0** | ~500 Mo | |
| **Image Redis** | ~50 Mo | |
| **Image Caddy** | ~50 Mo | |
| **Volumes (démarrage)** | 1–2 Go | `mysql_data`, `redis_data`, `caddy_data` (certificats) |
| **Code projet + logs** | 0,5–1 Go | |
| **Total (démarrage)** | **~10–15 Go** | |

### Croissance dans le temps

- **MySQL** : augmente avec les utilisateurs, les logs métier, les tables (auth, contenu, etc.).
- **FAISS / index RAG** : selon le nombre et la taille des documents indexés (fichiers, chunks, embeddings).
- **Logs applicatifs et Docker** : à limiter (rotation) pour éviter de remplir le disque.

### Recommandations disque

| Scénario | Disque minimum | Disque recommandé |
|----------|----------------|--------------------|
| **Déploiement initial** | 20 Go | **30 Go** |
| **Usage production (données + index)** | 30 Go | **50 Go** |

---

## Résumé pour un VPS Hostinger

Pour faire tourner le projet **sans problème** (app + MySQL + Redis + Caddy, avec dépendances et modèle d’embeddings) :

| Ressource | Minimum | Recommandé |
|-----------|----------|------------|
| **RAM** | 4 Go | **6 Go** |
| **Disque** | 20 Go | **30–50 Go** |
| **CPU** | 2 vCPU | 2–4 vCPU (améliore les requêtes RAG et l’OCR) |

Offres Hostinger typiques adaptées :

- **VPS KVM** avec 4 Go RAM et 50 Go SSD : suffisant pour la production minimale.
- **VPS KVM** avec 8 Go RAM et 100 Go SSD : plus confortable si vous lancez parfois le **rag-worker** ou si le volume de documents/FAISS grandit.

---

## Références dans le projet

- Modèle d’embeddings : `EMBEDDING_MODEL` (défaut `sentence-transformers/all-MiniLM-L6-v2`), voir `app.py` et `train.py`.
- Stack : `docker-compose.yml`, `docker-compose.prod.yml`, `Dockerfile`, `requirements.txt`.
