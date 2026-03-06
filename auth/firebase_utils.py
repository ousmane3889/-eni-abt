# auth/firebase_utils.py - Vérification des tokens Firebase
import os
import logging
from config import FIREBASE_SERVICE_ACCOUNT_PATH

logger = logging.getLogger(__name__)

_firebase_initialized = False


def _get_service_account_path():
    """Résout le chemin de serviceAccountKey.json par rapport à la racine du projet (où est app.py)."""
    if os.path.isabs(FIREBASE_SERVICE_ACCOUNT_PATH) and os.path.isfile(FIREBASE_SERVICE_ACCOUNT_PATH):
        return FIREBASE_SERVICE_ACCOUNT_PATH
    # Racine du projet = parent de auth/
    _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(_root, FIREBASE_SERVICE_ACCOUNT_PATH)
    return os.path.normpath(path)


def _init_firebase():
    """Initialise Firebase Admin SDK une seule fois."""
    global _firebase_initialized
    if _firebase_initialized:
        return True
    path = _get_service_account_path()
    if not os.path.isfile(path):
        logger.warning(f"Fichier Firebase serviceAccountKey non trouvé: {path}")
        return False
    try:
        import firebase_admin
        from firebase_admin import credentials
        if not firebase_admin._apps:
            cred = credentials.Certificate(path)
            firebase_admin.initialize_app(cred)
        _firebase_initialized = True
        return True
    except Exception as e:
        logger.exception(f"Erreur initialisation Firebase: {e}")
        return False


def verify_firebase_token(token: str) -> tuple[dict | None, str | None]:
    """
    Vérifie un token Firebase ID et retourne (decoded_token, None) ou (None, error_message).
    """
    if not token or not token.strip():
        return None, "Token manquant."
    if not _init_firebase():
        return None, "Firebase non configuré : serviceAccountKey.json absent ou invalide (à la racine du projet)."
    try:
        from firebase_admin import auth
        decoded = auth.verify_id_token(token.strip())
        return decoded, None
    except Exception as e:
        err = str(e).lower()
        logger.warning(f"Échec vérification token Firebase: {e}")
        if "project" in err or "project_id" in err or "audience" in err:
            return None, "Le serviceAccountKey.json n'est pas du même projet que l'app Firebase Web (authentification-assistant-eni)."
        if "expired" in err or "exp" in err:
            return None, "Token expiré. Réessayez la connexion."
        return None, f"Token invalide: {e}"
