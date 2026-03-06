# config.py - Configuration centralisée (BDD, JWT, sécurité)
import os
from urllib.parse import quote_plus
from dotenv import load_dotenv

load_dotenv()

# -------------------- MySQL / Base de données --------------------
MYSQL_HOST = os.getenv('MYSQL_HOST', 'localhost')
MYSQL_PORT = int(os.getenv('MYSQL_PORT', '3306'))
MYSQL_USER = os.getenv('MYSQL_USER', 'root')
MYSQL_PASSWORD = os.getenv('MYSQL_PASSWORD', '')
MYSQL_DATABASE = os.getenv('MYSQL_DATABASE', 'eni_auth')

def get_database_uri():
    """Construit l'URI MySQL en encodant user/password pour éviter les conflits avec @ et :"""
    if os.getenv('DATABASE_URL'):
        return os.getenv('DATABASE_URL')
    user = quote_plus(MYSQL_USER)
    password = quote_plus(MYSQL_PASSWORD)
    return f"mysql+pymysql://{user}:{password}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}?charset=utf8mb4"

# -------------------- JWT --------------------
JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY') or os.getenv('SECRET_KEY', 'change-me-jwt')
JWT_ALGORITHM = os.getenv('JWT_ALGORITHM', 'HS256')
JWT_ACCESS_TOKEN_EXPIRES = int(os.getenv('JWT_ACCESS_TOKEN_EXPIRES', '86400'))  # 24h en secondes
JWT_HEADER_NAME = os.getenv('JWT_HEADER_NAME', 'Authorization')
JWT_PREFIX = 'Bearer '

# -------------------- Sécurité mot de passe --------------------
PASSWORD_MIN_LENGTH = int(os.getenv('PASSWORD_MIN_LENGTH', '8'))
PASSWORD_REQUIRE_UPPER = os.getenv('PASSWORD_REQUIRE_UPPER', '1') == '1'
PASSWORD_REQUIRE_LOWER = os.getenv('PASSWORD_REQUIRE_LOWER', '1') == '1'
PASSWORD_REQUIRE_DIGIT = os.getenv('PASSWORD_REQUIRE_DIGIT', '1') == '1'
PASSWORD_REQUIRE_SPECIAL = os.getenv('PASSWORD_REQUIRE_SPECIAL', '1') == '1'
PASSWORD_SPECIAL_CHARS = os.getenv('PASSWORD_SPECIAL_CHARS', '!@#$%^&*()_+-=[]{}|;:,.<>?')

# -------------------- Rate limiting connexion --------------------
LOGIN_MAX_ATTEMPTS = int(os.getenv('LOGIN_MAX_ATTEMPTS', '5'))
LOGIN_LOCKOUT_MINUTES = int(os.getenv('LOGIN_LOCKOUT_MINUTES', '15'))
LOGIN_RATE_WINDOW_SECONDS = int(os.getenv('LOGIN_RATE_WINDOW_SECONDS', '300'))  # 5 min

# Domaine email ENI pour attribution auto rôle étudiant (optionnel)
ENI_EMAIL_DOMAIN = os.getenv('ENI_EMAIL_DOMAIN', '').strip().lower()

# -------------------- Firebase --------------------
FIREBASE_SERVICE_ACCOUNT_PATH = os.getenv('FIREBASE_SERVICE_ACCOUNT_PATH', 'serviceAccountKey.json')
FIREBASE_API_KEY = os.getenv('FIREBASE_API_KEY', '')
FIREBASE_AUTH_DOMAIN = os.getenv('FIREBASE_AUTH_DOMAIN', '')
FIREBASE_PROJECT_ID = os.getenv('FIREBASE_PROJECT_ID', '')
