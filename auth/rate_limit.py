# auth/rate_limit.py - Limitation tentatives de connexion par IP
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import threading
from config import LOGIN_MAX_ATTEMPTS, LOGIN_LOCKOUT_MINUTES, LOGIN_RATE_WINDOW_SECONDS

# En mémoire : {ip: [(timestamp, success), ...]}
_login_attempts = defaultdict(list)
_lock = threading.Lock()


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _clean_old(attempts, window_sec):
    now = _utcnow()
    cutoff = now - timedelta(seconds=window_sec)
    return [t for t in attempts if t[0] > cutoff]


def is_login_blocked(ip: str) -> tuple[bool, int]:
    """
    Retourne (blocked, seconds_remaining).
    Si blocked=True, l'IP est en lockout (trop d'échecs).
    """
    with _lock:
        attempts = _login_attempts.get(ip, [])
        attempts = _clean_old(attempts, LOGIN_RATE_WINDOW_SECONDS)
        _login_attempts[ip] = attempts

        failures = [a for a in attempts if not a[1]]
        if len(failures) < LOGIN_MAX_ATTEMPTS:
            return False, 0

        last_fail = max(a[0] for a in failures)
        lockout_until = last_fail + timedelta(minutes=LOGIN_LOCKOUT_MINUTES)
        now = _utcnow()
        if now < lockout_until:
            return True, int((lockout_until - now).total_seconds())
        # Lockout expiré, on garde les tentatives mais on autorise
        return False, 0


def record_login_attempt(ip: str, success: bool):
    with _lock:
        attempts = _login_attempts.get(ip, [])
        attempts = _clean_old(attempts, LOGIN_RATE_WINDOW_SECONDS)
        attempts.append((_utcnow(), success))
        _login_attempts[ip] = attempts[-50:]  # garder au plus 50
