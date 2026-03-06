# auth/decorators.py - @token_required, @role_required, @admin_required
# Accepte JWT local ou token Firebase ID
import jwt
from functools import wraps
from flask import request, jsonify
from datetime import datetime, timezone
from extensions import db
from .utils import get_token_from_request, decode_token
from .firebase_utils import verify_firebase_token
from models import User, Session


def _get_user_from_token(token: str) -> User | None:
    """Tente d'abord Firebase, puis JWT local. Retourne User ou None."""
    decoded, _ = verify_firebase_token(token)
    if decoded:
        uid = decoded.get('uid')
        if uid:
            user = User.query.filter_by(firebase_uid=uid).first()
            if user:
                return user
    try:
        payload = decode_token(token)
        user_id = payload.get('sub')
        jti = payload.get('jti')
        if user_id and jti:
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            session = Session.query.filter_by(token_jti=jti, user_id=user_id).first()
            if not session or session.expires_at <= now:
                return None
            return db.session.get(User, user_id)
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        pass
    return None


def token_required(f):
    """Vérifie la présence et validité du token (Firebase ID ou JWT), attache current_user."""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = get_token_from_request()
        if not token:
            return jsonify({'error': 'Token manquant. Connexion requise.'}), 401
        user = _get_user_from_token(token)
        if not user:
            return jsonify({'error': 'Token invalide ou expiré. Reconnectez-vous.'}), 401
        if not user.is_active:
            return jsonify({'error': 'Compte désactivé.'}), 403
        request.current_user = user
        return f(*args, **kwargs)
    return decorated


def role_required(*allowed_roles):
    """Vérifie que l'utilisateur a l'un des rôles autorisés. À utiliser après @token_required."""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            user = getattr(request, 'current_user', None)
            if not user:
                return jsonify({'error': 'Authentification requise.'}), 401
            role_name = user.role.name if user.role else None
            if role_name not in allowed_roles:
                return jsonify({'error': 'Accès non autorisé.'}), 403
            return f(*args, **kwargs)
        return decorated
    return decorator


def admin_required(f):
    """Alias : accès réservé aux admins."""
    return token_required(role_required('admin')(f))


def student_required(f):
    """Accès réservé aux étudiants (ou admin/moderator)."""
    return token_required(role_required('admin', 'moderator', 'student')(f))


def session_required(f):
    """Version alternative : vérifie aussi que le token est en base (sessions actives).
    Pour Firebase, utilise token_required (Firebase gère les sessions côté client)."""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = get_token_from_request()
        if not token:
            return jsonify({'error': 'Token manquant.'}), 401
        user = _get_user_from_token(token)
        if user and user.is_active:
            request.current_user = user
            return f(*args, **kwargs)
        try:
            payload = decode_token(token)
            jti = payload.get('jti')
            user_id = payload.get('sub')
            session = Session.query.filter_by(token_jti=jti, user_id=user_id).first()
            if session:
                user = db.session.get(User, user_id)
                if user and user.is_active:
                    request.current_user = user
                    return f(*args, **kwargs)
        except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
            pass
        return jsonify({'error': 'Session invalide ou déconnectée.'}), 401
    return decorated
