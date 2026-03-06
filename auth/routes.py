# auth/routes.py - Inscription, connexion, dÃƒÂ©connexion, profil, changement MDP
import logging
import os
import jwt
import time
import threading
from datetime import datetime, timezone
from flask import Blueprint, request, jsonify, make_response, current_app, Response
from sqlalchemy.exc import OperationalError
from extensions import db
from models import User, Role, Session, LoginHistory
from config import ENI_EMAIL_DOMAIN, JWT_ACCESS_TOKEN_EXPIRES
from .utils import (
    hash_password, verify_password, validate_password,
    create_token, get_token_from_request, decode_token,
    sanitize_string, validate_email, validate_username,
)
from .decorators import token_required
from .rate_limit import is_login_blocked, record_login_attempt
from .firebase_utils import verify_firebase_token

logger = logging.getLogger(__name__)
auth_bp = Blueprint('auth', __name__)

ROLE_STUDENT = 'student'
ROLE_USER = 'user'
_roles_ready = False
_roles_lock = threading.Lock()


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)

def _cookie_secure_enabled():
    env_value = os.getenv('SESSION_COOKIE_SECURE')
    if env_value is not None:
        return env_value.strip().lower() in ('1', 'true', 'yes', 'on')
    return bool(current_app.config.get('SESSION_COOKIE_SECURE', True))


def _get_client_info():
    return {
        'ip': request.remote_addr or request.headers.get('X-Forwarded-For', '').split(',')[0].strip(),
        'user_agent': (request.user_agent.string or '')[:500],
    }


def _ensure_roles():
    """Ensure default roles exist, with retry on DB startup."""
    global _roles_ready
    if _roles_ready:
        # Test suites or admin scripts may recreate the DB while process keeps running.
        if Role.query.filter_by(name='user').first() is not None:
            return
        _roles_ready = False

    role_defs = [
        ('admin', 'Acces total'),
        ('moderator', 'Moderation des contenus'),
        ('student', 'Etudiant'),
        ('user', 'Utilisateur de base'),
    ]
    last_error = None
    for attempt in range(5):
        try:
            with _roles_lock:
                if _roles_ready:
                    return
                for name, desc in role_defs:
                    if Role.query.filter_by(name=name).first() is None:
                        db.session.add(Role(name=name, description=desc))
                db.session.commit()
                _roles_ready = True
                return
        except OperationalError as e:
            db.session.rollback()
            last_error = e
            if attempt < 4:
                # MySQL may still be starting even with container healthchecks.
                time.sleep(1 + attempt)
                continue
            raise
        except Exception:
            db.session.rollback()
            raise
    if last_error:
        raise last_error


# -------------------- GET /auth/google-callback (redirection OAuth Google pour app mobile) --------------------
# Google redirige ici avec #id_token=... (fragment). L'app mobile utilise cette URL comme redirect_uri
# pour le client OAuth "Web". Ajoutez cette URL (en https) dans Google Cloud Console Ã¢â€ â€™ Credentials Ã¢â€ â€™ client Web Ã¢â€ â€™ Authorized redirect URIs.
GOOGLE_CALLBACK_HTML = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Connexion Google</title></head>
<body style="font-family:sans-serif;text-align:center;padding:2rem;">
<p>Redirection vers l'application...</p>
<script>
(function(){
  var hash = window.location.hash || '';
  if (hash) {
    window.location.href = 'eniabt://redirect' + hash;
  } else {
    document.body.innerHTML = '<p>Connexion r&eacute;ussie. Fermez cette fen&ecirc;tre et revenez &agrave; l\'app.</p>';
  }
})();
</script>
</body></html>"""


@auth_bp.route('/google-callback', methods=['GET'])
def google_oauth_callback():
    """Page de redirection aprÃƒÂ¨s connexion Google (OAuth). L'URI doit ÃƒÂªtre enregistrÃƒÂ©e dans Google Cloud Console."""
    return Response(GOOGLE_CALLBACK_HTML, mimetype='text/html; charset=utf-8')


# -------------------- POST /auth/verify-token (Firebase) --------------------
def _get_or_create_user_from_firebase(decoded: dict):
    """Trouve ou crÃƒÂ©e un User ÃƒÂ  partir du token Firebase dÃƒÂ©codÃƒÂ©."""
    uid = decoded.get('uid')
    email = (decoded.get('email') or '').strip().lower()
    name = (decoded.get('name') or '').strip() or email.split('@')[0] if email else f'user_{uid[:8]}'

    user = User.query.filter_by(firebase_uid=uid).first()
    if user:
        user.last_login = _utcnow()
        db.session.commit()
        return user

    # Lier ÃƒÂ  un compte existant par email
    if not email:
        return None
    existing = User.query.filter_by(email=email).first()
    if existing:
        existing.firebase_uid = uid
        existing.password_hash = None
        existing.last_login = _utcnow()
        db.session.commit()
        return existing

    base_username = (email.split('@')[0] or f'user_{uid[:8]}').replace('.', '_').replace('-', '_')[:50]
    username = base_username
    suffix = 0
    while User.query.filter_by(username=username).first():
        suffix += 1
        username = f"{base_username}_{suffix}"[:80]

    role_name = ROLE_STUDENT if (ENI_EMAIL_DOMAIN and email.endswith('@' + ENI_EMAIL_DOMAIN)) else ROLE_USER
    role = Role.query.filter_by(name=role_name).first() or Role.query.filter_by(name=ROLE_USER).first()
    if not role:
        return None

    parts = name.split(maxsplit=1)
    first_name = parts[0] if parts else None
    last_name = parts[1] if len(parts) > 1 else None

    user = User(
        firebase_uid=uid,
        username=username,
        email=email,
        password_hash=None,
        role_id=role.id,
        first_name=first_name,
        last_name=last_name,
        is_active=True,
    )
    db.session.add(user)
    db.session.commit()
    return user


@auth_bp.route('/verify-token', methods=['POST'])
def verify_token():
    """VÃƒÂ©rifie un token Firebase ID et retourne l'utilisateur (Email/Password ou Google)."""
    try:
        _ensure_roles()
    except Exception:
        logger.exception("verify-token: erreur base de donnÃƒÂ©es")
        return jsonify({'error': 'Service temporairement indisponible.'}), 503

    data = request.get_json() or {}
    token = data.get('token', '').strip()
    if not token:
        return jsonify({'error': 'Token manquant.'}), 400

    decoded, err_msg = verify_firebase_token(token)
    if not decoded:
        return jsonify({'error': err_msg or 'Token invalide ou expirÃƒÂ©.'}), 401

    user = _get_or_create_user_from_firebase(decoded)
    if not user or not user.is_active:
        return jsonify({'error': 'Compte introuvable ou dÃƒÂ©sactivÃƒÂ©.'}), 403

    resp = make_response(jsonify({
        'message': 'Authentification rÃƒÂ©ussie',
        'uid': decoded.get('uid'),
        'email': user.email,
        'user': user.to_dict(),
    }), 200)
    resp.set_cookie(
        'eni_auth_token',
        token,
        max_age=3600,
        httponly=True,
        secure=_cookie_secure_enabled(),
        samesite='Lax',
        path='/',
    )
    return resp


# -------------------- POST /auth/register --------------------
@auth_bp.route('/register', methods=['POST'])
def register():
    try:
        _ensure_roles()
    except Exception:
        logger.exception("Erreur lors de la creation des roles")
        return jsonify({'error': 'Base de donnees temporairement indisponible. Reessayez dans quelques secondes.'}), 503

    data = request.get_json() or {}
    username = sanitize_string(data.get('username', ''), 80)
    email = sanitize_string(data.get('email', ''), 120).lower()
    password = data.get('password', '')
    password_confirm = data.get('password_confirm', '')
    first_name = sanitize_string(data.get('first_name', ''), 80)
    last_name = sanitize_string(data.get('last_name', ''), 80)
    student_number = sanitize_string(data.get('student_number', ''), 50)
    programme = sanitize_string(data.get('programme', ''), 120)

    if not username:
        return jsonify({'error': 'Le nom d\'utilisateur est requis.'}), 400
    if not validate_username(username):
        return jsonify({'error': 'Nom d\'utilisateur invalide (3-80 caractÃƒÆ’Ã‚Â¨res, lettres, chiffres, . _ - uniquement).'}), 400
    if not email:
        return jsonify({'error': 'L\'email est requis.'}), 400
    if not validate_email(email):
        return jsonify({'error': 'Email invalide.'}), 400
    if password != password_confirm:
        return jsonify({'error': 'Les mots de passe ne correspondent pas.'}), 400
    ok, msg = validate_password(password)
    if not ok:
        return jsonify({'error': msg}), 400

    try:
        if User.query.filter_by(username=username).first():
            return jsonify({'error': 'Ce nom d\'utilisateur est dÃƒÆ’Ã‚Â©jÃƒÆ’Ã‚Â  utilisÃƒÆ’Ã‚Â©.'}), 409
        if User.query.filter_by(email=email).first():
            return jsonify({'error': 'Cet email est dÃƒÆ’Ã‚Â©jÃƒÆ’Ã‚Â  utilisÃƒÆ’Ã‚Â©.'}), 409

        role_name = ROLE_STUDENT if (ENI_EMAIL_DOMAIN and email.endswith('@' + ENI_EMAIL_DOMAIN)) else ROLE_USER
        role = Role.query.filter_by(name=role_name).first()
        if not role:
            role = Role.query.filter_by(name=ROLE_USER).first()
        if not role:
            return jsonify({'error': 'Configuration des roles indisponible. Reessayez dans quelques secondes.'}), 503

        user = User(
            username=username,
            email=email,
            password_hash=hash_password(password),
            role_id=role.id,
            first_name=first_name or None,
            last_name=last_name or None,
            student_number=student_number or None,
            programme=programme or None,
            is_active=True,
        )
        db.session.add(user)
        db.session.commit()
        logger.info("Inscription rÃƒÆ’Ã‚Â©ussie", extra={'username': username, 'user_id': user.id})
        return jsonify({
            'message': 'Inscription rÃƒÆ’Ã‚Â©ussie.',
            'user': user.to_dict(),
        }), 201
    except Exception as e:
        db.session.rollback()
        logger.exception("Erreur inscription")
        return jsonify({'error': 'Erreur serveur lors de l\'inscription.'}), 500


# -------------------- POST /auth/login --------------------
@auth_bp.route('/login', methods=['POST'])
def login():
    try:
        _ensure_roles()
    except Exception:
        logger.exception("Login: erreur base de donnees")
        return jsonify({'error': 'Service temporairement indisponible. Reessayez dans quelques secondes.'}), 503

    data = request.get_json() or {}
    username_or_email = (data.get('username') or data.get('email') or '').strip()
    password = data.get('password', '')
    info = _get_client_info()

    if not username_or_email or not password:
        return jsonify({'error': 'Identifiant et mot de passe requis.'}), 400

    blocked, sec = is_login_blocked(info['ip'])
    if blocked:
        return jsonify({
            'error': f'Trop de tentatives. RÃƒÆ’Ã‚Â©essayez dans {sec} secondes.',
        }), 429

    try:
        user = User.query.filter(
            (User.username == username_or_email) | (User.email == username_or_email)
        ).first()

        if not user or not verify_password(password, user.password_hash):
            record_login_attempt(info['ip'], False)
            db.session.add(LoginHistory(
                username_or_email=username_or_email,
                ip_address=info['ip'],
                user_agent=info['user_agent'],
                success=False,
            ))
            db.session.commit()
            return jsonify({'error': 'Identifiants incorrects.'}), 401

        if not user.is_active:
            record_login_attempt(info['ip'], False)
            db.session.add(LoginHistory(
                user_id=user.id,
                username_or_email=username_or_email,
                ip_address=info['ip'],
                user_agent=info['user_agent'],
                success=False,
            ))
            db.session.commit()
            return jsonify({'error': 'Compte dÃƒÆ’Ã‚Â©sactivÃƒÆ’Ã‚Â©.'}), 403

        role_name = user.role.name if user.role else ROLE_USER
        token_str, jti, expires = create_token(user.id, user.username, role_name)
        db.session.add(Session(user_id=user.id, token_jti=jti, expires_at=expires))
        user.last_login = _utcnow()
        db.session.add(LoginHistory(
            user_id=user.id,
            username_or_email=username_or_email,
            ip_address=info['ip'],
            user_agent=info['user_agent'],
            success=True,
        ))
        db.session.commit()
        record_login_attempt(info['ip'], True)

        resp = make_response(jsonify({
            'token': token_str,
            'expires_at': expires.isoformat(),
            'user': user.to_dict(),
        }), 200)
        resp.set_cookie(
            'eni_auth_token',
            token_str,
            max_age=JWT_ACCESS_TOKEN_EXPIRES,
            httponly=True,
            secure=_cookie_secure_enabled(),
            samesite='Lax',
            path='/',
        )
        return resp
    except Exception as e:
        db.session.rollback()
        logger.exception("Login: erreur")
        return jsonify({'error': 'Erreur lors de la connexion.'}), 500


# -------------------- POST /auth/refresh --------------------
@auth_bp.route('/refresh', methods=['POST'])
def refresh_token():
    """RafraÃƒÆ’Ã‚Â®chit le token JWT si le token actuel est encore valide (non expirÃƒÆ’Ã‚Â©)."""
    token = get_token_from_request()
    if not token:
        return jsonify({'error': 'Token manquant.'}), 401

    # App mobile : token Firebase -> verifier et renvoyer token + user + expires_at
    decoded_fb, _ = verify_firebase_token(token)
    if decoded_fb:
        uid = decoded_fb.get('uid')
        if uid:
            user = User.query.filter_by(firebase_uid=uid).first()
            if user and user.is_active:
                from datetime import timedelta
                expires_at = (_utcnow() + timedelta(seconds=55 * 60)).isoformat()
                return jsonify({
                    'token': token,
                    'expires_at': expires_at,
                    'user': user.to_dict(),
                }), 200
        return jsonify({'error': 'Utilisateur introuvable ou desactive.'}), 401

    # JWT : invalider l'ancien, emettre un nouveau
    try:
        payload = decode_token(token)
        user_id = payload.get('sub')
        old_jti = payload.get('jti')
        if not user_id or not old_jti:
            return jsonify({'error': 'Token invalide.'}), 401
        user = db.session.get(User, user_id)
        if not user or not user.is_active:
            return jsonify({'error': 'Utilisateur introuvable ou dÃƒÆ’Ã‚Â©sactivÃƒÆ’Ã‚Â©.'}), 401
        now = _utcnow()
        existing_session = Session.query.filter_by(token_jti=old_jti, user_id=user_id).first()
        if not existing_session or existing_session.expires_at <= now:
            return jsonify({'error': 'Session invalide ou expirée.'}), 401
        Session.query.filter_by(token_jti=old_jti, user_id=user_id).delete()
        role_name = user.role.name if user.role else ROLE_USER
        token_str, jti, expires = create_token(user.id, user.username, role_name)
        db.session.add(Session(user_id=user.id, token_jti=jti, expires_at=expires))
        db.session.commit()
        resp = make_response(jsonify({
            'token': token_str,
            'expires_at': expires.isoformat(),
            'user': user.to_dict(),
        }), 200)
        resp.set_cookie(
            'eni_auth_token',
            token_str,
            max_age=JWT_ACCESS_TOKEN_EXPIRES,
            httponly=True,
            secure=_cookie_secure_enabled(),
            samesite='Lax',
            path='/',
        )
        return resp
    except jwt.ExpiredSignatureError:
        return jsonify({'error': 'Token expirÃƒÆ’Ã‚Â©. Reconnectez-vous.'}), 401
    except Exception:
        db.session.rollback()
        return jsonify({'error': 'Token invalide.'}), 401


# -------------------- POST /auth/logout --------------------
@auth_bp.route('/logout', methods=['POST'])
def logout_route():
    """DÃƒÆ’Ã‚Â©connexion : supprime toutes les sessions de l'utilisateur pour qu'il ne soit plus comptÃƒÆ’Ã‚Â© comme connectÃƒÆ’Ã‚Â©."""
    token = get_token_from_request()
    if not token:
        return jsonify({'message': 'DÃƒÆ’Ã‚Â©connectÃƒÆ’Ã‚Â©.'}), 200
    try:
        payload = decode_token(token)
        user_id = payload.get('sub')
        if user_id:
            # Supprimer toutes les sessions de cet utilisateur ÃƒÂ¢Ã¢â‚¬Â Ã¢â‚¬â„¢ il n'est plus "connectÃƒÆ’Ã‚Â©" (inactif dans les stats)
            Session.query.filter_by(user_id=user_id).delete()
            db.session.commit()
    except Exception:
        pass
    return jsonify({'message': 'DÃƒÆ’Ã‚Â©connectÃƒÆ’Ã‚Â©.'}), 200


# -------------------- GET /auth/profile --------------------
@auth_bp.route('/profile', methods=['GET'])
@token_required
def profile():
    return jsonify({'user': request.current_user.to_dict()}), 200


# -------------------- POST /auth/change-password --------------------
@auth_bp.route('/change-password', methods=['POST'])
@token_required
def change_password():
    user = request.current_user
    if user.firebase_uid or not user.password_hash:
        return jsonify({'error': 'Compte Firebase : modifiez le mot de passe depuis les paramÃƒÂ¨tres de votre compte.'}), 400
    data = request.get_json() or {}
    old_password = data.get('old_password', '')
    new_password = data.get('new_password', '')
    new_password_confirm = data.get('new_password_confirm', '')

    if not old_password:
        return jsonify({'error': 'Ancien mot de passe requis.'}), 400
    if not verify_password(old_password, user.password_hash):
        return jsonify({'error': 'Ancien mot de passe incorrect.'}), 400
    if new_password != new_password_confirm:
        return jsonify({'error': 'Les nouveaux mots de passe ne correspondent pas.'}), 400
    ok, msg = validate_password(new_password)
    if not ok:
        return jsonify({'error': msg}), 400

    user.password_hash = hash_password(new_password)
    user.updated_at = _utcnow()
    db.session.commit()
    return jsonify({'message': 'Mot de passe mis ÃƒÆ’Ã‚Â  jour.'}), 200
