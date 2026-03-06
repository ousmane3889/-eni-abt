# Configuration API pour l'app mobile

## Quand l'app tourne avec Docker (conteneur me-mobile-dev-1)

Ton backend **n'est pas** exposé sur le port 5000 depuis l'extérieur. Il est derrière **Caddy** sur le port **80** :

| Conteneur        | Rôle              | Port exposé sur l'hôte | Accès depuis le téléphone   |
|------------------|-------------------|-------------------------|-----------------------------|
| **me-app-1**     | Backend Flask     | aucun (expose 5000 interne) | Pas directement              |
| **me-caddy-1**   | Reverse proxy    | **80** (HTTP), **443** (HTTPS) | **http://IP_DU_PC** (port 80 par défaut) |
| **me-mobile-dev-1** | Expo / Metro  | 8081, 19000-19002       | Metro sur IP_DU_PC:8081     |

Donc l'URL de l'API pour le téléphone doit être :

- **http://IP_DU_PC** (sans `:5000`)  
  ou  
- **http://IP_DU_PC:80** si tu précises le port.

Exemple : **http://192.168.1.4**

## Fichiers à configurer

1. **mobile/.env** (pour lancer Expo en local, sans Docker) :
   ```
   EXPO_PUBLIC_API_URL=http://192.168.1.4
   ```

2. **Racine du projet .env** (utilisé par `docker compose` pour le conteneur mobile-dev) :
   ```
   EXPO_PUBLIC_API_URL=http://192.168.1.4
   ```

Remplace `192.168.1.4` par l’IP de ton PC sur le réseau (commande `ipconfig` sous Windows).

## Après modification

- Si tu lances l’app **dans le conteneur** : redémarrer le conteneur mobile pour prendre en compte la variable d’environnement :
  ```bash
  docker compose --profile mobile restart mobile-dev
  ```
- Si tu lances l’app **en local** (`npx expo start` dans `mobile/`) : redémarrer Expo après avoir modifié `mobile/.env`.
