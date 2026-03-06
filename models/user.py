# models/user.py - Tables users, roles, sessions, login_history
from datetime import datetime, timezone
from extensions import db

# Rôles prédéfinis
ROLE_ADMIN = 'admin'
ROLE_MODERATOR = 'moderator'
ROLE_STUDENT = 'student'
ROLE_USER = 'user'


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Role(db.Model):
    """Rôles disponibles (admin, moderator, student, user)."""
    __tablename__ = 'roles'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(50), unique=True, nullable=False, index=True)
    description = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=utc_now)

    def to_dict(self):
        return {'id': self.id, 'name': self.name, 'description': self.description}


class User(db.Model):
    """Utilisateurs : identifiant, email, mot de passe hashé, rôle, Firebase UID, etc."""
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    firebase_uid = db.Column(db.String(128), unique=True, nullable=True, index=True)  # Pour Firebase Auth
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=True)  # Nullable pour utilisateurs Firebase
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id'), nullable=False)
    first_name = db.Column(db.String(80), nullable=True)
    last_name = db.Column(db.String(80), nullable=True)
    student_number = db.Column(db.String(50), nullable=True, index=True)
    programme = db.Column(db.String(120), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now)
    last_login = db.Column(db.DateTime, nullable=True)

    role = db.relationship('Role', backref=db.backref('users', lazy='dynamic'))

    def to_dict(self, include_sensitive=False):
        d = {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'role': self.role.name if self.role else None,
            'role_id': self.role_id,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'student_number': self.student_number,
            'programme': self.programme,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'last_login': self.last_login.isoformat() if self.last_login else None,
        }
        return d


class UserRole(db.Model):
    """Liaison user <-> roles (plusieurs rôles par utilisateur si besoin)."""
    __tablename__ = 'user_roles'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id', ondelete='CASCADE'), nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now)

    user = db.relationship('User', backref=db.backref('user_roles', lazy='dynamic', cascade='all, delete-orphan'))
    role = db.relationship('Role', backref=db.backref('user_roles', lazy='dynamic'))

    __table_args__ = (db.UniqueConstraint('user_id', 'role_id', name='uq_user_role'),)


class Session(db.Model):
    """Tokens JWT actifs (pour invalidation / logout)."""
    __tablename__ = 'sessions'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    token_jti = db.Column(db.String(255), nullable=False, index=True)  # JWT ID unique
    created_at = db.Column(db.DateTime, default=utc_now)
    expires_at = db.Column(db.DateTime, nullable=False)

    user = db.relationship('User', backref=db.backref('sessions', lazy='dynamic', cascade='all, delete-orphan'))
    __table_args__ = (
        db.Index('ix_sessions_user_id_expires_at', 'user_id', 'expires_at'),
        db.Index('ix_sessions_expires_at', 'expires_at'),
    )


class LoginHistory(db.Model):
    """Historique des tentatives de connexion (IP, succès/échec)."""
    __tablename__ = 'login_history'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    username_or_email = db.Column(db.String(120), nullable=True)
    ip_address = db.Column(db.String(45), nullable=True)
    user_agent = db.Column(db.String(500), nullable=True)
    success = db.Column(db.Boolean, nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now)

    user = db.relationship('User', backref=db.backref('login_history', lazy='dynamic'))
    __table_args__ = (
        db.Index('ix_login_history_created_at', 'created_at'),
        db.Index('ix_login_history_user_success_created_at', 'user_id', 'success', 'created_at'),
    )
