#!/usr/bin/env python3
"""
Script de migration : ajoute firebase_uid et rend password_hash nullable sur la table users.
À lancer une fois : python scripts/add_firebase_auth_columns.py

En local (sans Docker) : dans .env mettez MYSQL_HOST=localhost et assurez-vous que MySQL tourne.
Avec Docker : lancez d'abord docker compose up -d db puis exécutez ce script (MYSQL_HOST=db).
"""
import os
import sys

# Racine du projet
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from app import app
from extensions import db
from config import MYSQL_HOST, MYSQL_PORT, MYSQL_DATABASE

def run():
    print(f"Connexion MySQL : host={MYSQL_HOST!r} port={MYSQL_PORT} base={MYSQL_DATABASE!r}")
    if MYSQL_HOST == "db":
        print("  → host 'db' = réservé à Docker. En local, mettez MYSQL_HOST=localhost (et MYSQL_PORT=3307 si MySQL est dans Docker).")
    with app.app_context():
        # Test de connexion
        try:
            db.session.execute(db.text("SELECT 1"))
            db.session.rollback()
        except Exception as e:
            err_str = str(e)
            if "connect" in err_str.lower() or "2003" in err_str:
                print("Échec de la connexion. Vérifiez que MySQL tourne et que .env contient :")
                print("  MYSQL_HOST=localhost")
                print("  MYSQL_PORT=3307   (si MySQL est dans Docker) ou 3306 (si MySQL installé sur le PC)")
                print("  MYSQL_USER=root  (ou l'utilisateur configuré)")
                print("  MYSQL_PASSWORD=  (votre mot de passe)")
                print("  MYSQL_DATABASE=eni_auth")
                return
            raise
        # MySQL / MariaDB : ajouter firebase_uid, rendre password_hash nullable
        try:
            db.session.execute(db.text("ALTER TABLE users ADD COLUMN firebase_uid VARCHAR(128) NULL UNIQUE"))
            db.session.commit()
            print("Colonne firebase_uid ajoutée.")
        except Exception as e:
            db.session.rollback()
            err_str = str(e)
            if "Duplicate column" in err_str or "1060" in err_str:
                print("Colonne firebase_uid déjà présente.")
            elif "connect" in err_str.lower() or "2003" in err_str:
                print("Impossible de se connecter à MySQL.")
                print("  • MySQL dans Docker : lancez 'docker compose up -d db', puis dans .env mettez :")
                print("    MYSQL_HOST=localhost  et  MYSQL_PORT=3307")
                print("  • MySQL installé sur le PC : MYSQL_HOST=localhost et MySQL doit être démarré.")
            else:
                print("firebase_uid:", e)

        try:
            db.session.execute(db.text("ALTER TABLE users MODIFY COLUMN password_hash VARCHAR(255) NULL"))
            db.session.commit()
            print("Colonne password_hash rendue nullable.")
        except Exception as e:
            db.session.rollback()
            err_str = str(e)
            if "connect" in err_str.lower() or "2003" in err_str:
                pass  # Déjà expliqué ci-dessus
            else:
                print("password_hash (nullable):", e)

        print("Migration Firebase (users) terminée.")

if __name__ == "__main__":
    run()
