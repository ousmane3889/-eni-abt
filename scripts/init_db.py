r"""
Script d'initialisation de la base de donnÃ©es (tables auth).
Ã€ exÃ©cuter une fois aprÃ¨s avoir crÃ©Ã© la base MySQL et configurÃ© .env.
Usage: python scripts/init_db.py
       ou: venv\Scripts\python scripts/init_db.py
"""
import os
import sys

# Racine du projet
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

# App minimal sans flask_migrate pour Ã©viter ModuleNotFoundError
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from config import get_database_uri, MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE

DATABASE_URI = get_database_uri()


def ensure_database_exists():
    """Create MySQL database if needed."""
    if DATABASE_URI.startswith('sqlite:'):
        print('Mode SQLite detecte: aucune creation de base MySQL necessaire.')
        return True
    try:
        import pymysql
    except ImportError:
        print("pymysql requis pour crÃ©er la base.")
        return False
    conn = pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
    )
    try:
        with conn.cursor() as cur:
            cur.execute(
                "CREATE DATABASE IF NOT EXISTS `{}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci".format(
                    MYSQL_DATABASE.replace("`", "``")
                )
            )
        conn.commit()
        print("Base '{}' prÃªte (crÃ©Ã©e si besoin).".format(MYSQL_DATABASE))
        return True
    finally:
        conn.close()


app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URI
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# Import des modÃ¨les aprÃ¨s crÃ©ation de db (dÃ©finir les tables ici pour Ã©viter import circulaire)
from datetime import datetime, timezone


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class Role(db.Model):
    __tablename__ = 'roles'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(50), unique=True, nullable=False, index=True)
    description = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=utc_now)

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id'), nullable=False)
    first_name = db.Column(db.String(80), nullable=True)
    last_name = db.Column(db.String(80), nullable=True)
    student_number = db.Column(db.String(50), nullable=True, index=True)
    programme = db.Column(db.String(120), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now)
    last_login = db.Column(db.DateTime, nullable=True)

class UserRole(db.Model):
    __tablename__ = 'user_roles'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id', ondelete='CASCADE'), nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now)

class Session(db.Model):
    __tablename__ = 'sessions'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    token_jti = db.Column(db.String(255), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=utc_now)
    expires_at = db.Column(db.DateTime, nullable=False)

class LoginHistory(db.Model):
    __tablename__ = 'login_history'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    username_or_email = db.Column(db.String(120), nullable=True)
    ip_address = db.Column(db.String(45), nullable=True)
    user_agent = db.Column(db.String(500), nullable=True)
    success = db.Column(db.Boolean, nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now)


def init_roles():
    for name, desc in [
        ('admin', 'AccÃ¨s total'),
        ('moderator', 'ModÃ©ration des contenus'),
        ('student', 'Ã‰tudiant'),
        ('user', 'Utilisateur de base'),
    ]:
        if Role.query.filter_by(name=name).first() is None:
            db.session.add(Role(name=name, description=desc))
    db.session.commit()
    print("RÃ´les crÃ©Ã©s.")


def create_first_admin(username, email, password):
    try:
        import bcrypt
    except ImportError:
        print("Erreur: installez bcrypt (pip install bcrypt)")
        return
    pw_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    role = Role.query.filter_by(name='admin').first()
    if not role:
        init_roles()
        role = Role.query.filter_by(name='admin').first()
    if User.query.filter_by(username=username).first():
        print(f"L'utilisateur '{username}' existe dÃ©jÃ .")
        return
    user = User(
        username=username,
        email=email,
        password_hash=pw_hash,
        role_id=role.id,
        is_active=True,
    )
    db.session.add(user)
    db.session.commit()
    print(f"Admin crÃ©Ã©: {username}")


if __name__ == '__main__':
    if not ensure_database_exists():
        sys.exit(1)
    with app.app_context():
        db.create_all()
        print("Tables crÃ©Ã©es.")
        init_roles()
        admin_user = os.getenv('FIRST_ADMIN_USER', 'admin')
        admin_email = os.getenv('FIRST_ADMIN_EMAIL', 'admin@eni.local')
        admin_pass = os.getenv('FIRST_ADMIN_PASSWORD', '')
        if admin_pass:
            create_first_admin(admin_user, admin_email, admin_pass)
        else:
            print("Pour crÃ©er un premier admin, dÃ©finissez FIRST_ADMIN_USER, FIRST_ADMIN_EMAIL, FIRST_ADMIN_PASSWORD dans .env puis relancez ce script.")
