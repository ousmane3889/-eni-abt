# Dossier database

## Créer la base de données

La base `eni_auth` est définie dans **init.sql** (encodage UTF-8 : `utf8mb4`, collation `utf8mb4_unicode_ci`).

### Option 1 : Ligne de commande MySQL

```bash
mysql -u root -p < database/init.sql
```

Ou en étant connecté à MySQL :

```sql
SOURCE chemin/vers/me/database/init.sql;
```

### Option 2 : MySQL Workbench

1. Ouvrir MySQL Workbench et se connecter au serveur.
2. Menu **File** → **Open SQL Script** → choisir `database/init.sql`.
3. Exécuter le script (icône éclair ou Ctrl+Shift+Enter).

### Option 3 : phpMyAdmin

1. Onglet **SQL**.
2. Coller le contenu de `init.sql`.
3. Exécuter.

---

Après création de la base, configurer le fichier **.env** à la racine du projet (MYSQL_HOST, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE=eni_auth), puis lancer :

```bash
python scripts/init_db.py
```

pour créer les tables (users, roles, sessions, login_history, etc.).
