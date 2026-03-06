# auth/utils.py - Hash mot de passe (bcrypt), validation, JWT
import re
import uuid
from datetime import datetime, timedelta, timezone
import bcrypt
import jwt
from flask import request
from config import (
    JWT_SECRET_KEY, JWT_ALGORITHM, JWT_ACCESS_TOKEN_EXPIRES,
    JWT_HEADER_NAME, JWT_PREFIX,
    PASSWORD_MIN_LENGTH, PASSWORD_REQUIRE_UPPER, PASSWORD_REQUIRE_LOWER,
    PASSWORD_REQUIRE_DIGIT, PASSWORD_REQUIRE_SPECIAL, PASSWORD_SPECIAL_CHARS,
)

# Keep naive UTC datetimes for DB/JWT compatibility without using deprecated utcnow().
def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


# -------------------- Mots de passe --------------------
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(password: str, password_hash: str) -> bool:
    if not password or not password_hash:
        return False
    return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))

def validate_password(password: str) -> tuple[bool, str]:
    """Retourne (ok, message_erreur)."""
    if len(password) < PASSWORD_MIN_LENGTH:
        return False, f"Le mot de passe doit contenir au moins {PASSWORD_MIN_LENGTH} caractères."
    if PASSWORD_REQUIRE_UPPER and not re.search(r'[A-Z]', password):
        return False, "Le mot de passe doit contenir au moins une majuscule."
    if PASSWORD_REQUIRE_LOWER and not re.search(r'[a-z]', password):
        return False, "Le mot de passe doit contenir au moins une minuscule."
    if PASSWORD_REQUIRE_DIGIT and not re.search(r'\d', password):
        return False, "Le mot de passe doit contenir au moins un chiffre."
    if PASSWORD_REQUIRE_SPECIAL and not any(c in password for c in PASSWORD_SPECIAL_CHARS):
        return False, f"Le mot de passe doit contenir au moins un caractère spécial ({PASSWORD_SPECIAL_CHARS})."
    return True, ""

# -------------------- JWT --------------------
def create_token(user_id: int, username: str, role: str, jti: str = None):
    """Retourne (token_str, jti, expires)."""
    jti = jti or str(uuid.uuid4())
    expires = _utcnow() + timedelta(seconds=JWT_ACCESS_TOKEN_EXPIRES)
    payload = {
        'sub': user_id,
        'username': username,
        'role': role,
        'jti': jti,
        'exp': expires,
        'iat': _utcnow(),
    }
    raw = jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )
    token_str = raw.decode('utf-8') if isinstance(raw, bytes) else raw
    return token_str, jti, expires

def decode_token(token: str) -> dict:
    """Décode et valide le token. Lève jwt.InvalidTokenError si invalide."""
    if not token:
        raise jwt.InvalidTokenError("Token manquant")
    return jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])

def get_token_from_request():
    """R?cup?re le token depuis header Authorization, cookie ou query param."""
    auth = request.headers.get(JWT_HEADER_NAME) or request.headers.get('Authorization')
    if auth and auth.startswith(JWT_PREFIX):
        return auth[len(JWT_PREFIX):].strip()
    cookie_token = request.cookies.get('eni_auth_token', '').strip()
    if cookie_token:
        return cookie_token
    return request.args.get('token', '').strip()

# -------------------- Validation entrées --------------------
def sanitize_string(s: str, max_len: int = 255) -> str:
    if s is None:
        return ""
    s = str(s).strip()
    for c in ['<', '>', '"', "'", '&']:
        s = s.replace(c, '')
    return s[:max_len]

EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
USERNAME_REGEX = re.compile(r'^[a-zA-Z0-9._-]{3,80}$')

def validate_email(email: str) -> bool:
    return bool(email and EMAIL_REGEX.match(email.strip()))

def validate_username(username: str) -> bool:
    return bool(username and USERNAME_REGEX.match(username.strip()))
