// auth.js - Gestion du token côté client (stockage, en-tête, déconnexion, refresh)
const AUTH_TOKEN_KEY = 'eni_auth_token';
const AUTH_EXPIRES_KEY = 'eni_auth_expires';

// Choix du stockage : 'localStorage' (persistant) ou 'sessionStorage' (session navigateur)
const AUTH_STORAGE = typeof window !== 'undefined' && window.AUTH_USE_SESSION_STORAGE ? 'sessionStorage' : 'localStorage';

function _storage() {
    return (typeof window !== 'undefined' && window[AUTH_STORAGE]) || (typeof localStorage !== 'undefined' ? localStorage : { getItem: () => null, setItem: () => {}, removeItem: () => {} });
}

function getAuthToken() {
    return _storage().getItem(AUTH_TOKEN_KEY) || '';
}

function setAuthToken(token, expiresAt) {
    const s = _storage();
    if (token) s.setItem(AUTH_TOKEN_KEY, token);
    if (expiresAt) s.setItem(AUTH_EXPIRES_KEY, expiresAt);
    startRefreshTimer();
}

function clearAuth() {
    const s = _storage();
    s.removeItem(AUTH_TOKEN_KEY);
    s.removeItem(AUTH_EXPIRES_KEY);
    stopRefreshTimer();
}

function isTokenExpired() {
    const exp = _storage().getItem(AUTH_EXPIRES_KEY);
    if (!exp) return true;
    return new Date(exp) <= new Date();
}

/** Redirection vers login avec paramètre next pour revenir après connexion */
function redirectToLogin() {
    const next = encodeURIComponent(window.location.pathname + window.location.search || '/');
    window.location.href = '/login?next=' + next;
}

let refreshTimerId = null;
const REFRESH_BEFORE_SEC = 60; // Rafraîchir 60 secondes avant expiration

function stopRefreshTimer() {
    if (refreshTimerId) {
        clearTimeout(refreshTimerId);
        refreshTimerId = null;
    }
}

/** Lance un timer pour rafraîchir le token silencieusement avant expiration (optionnel) */
function startRefreshTimer() {
    stopRefreshTimer();
    const expStr = _storage().getItem(AUTH_EXPIRES_KEY);
    if (!expStr || !getAuthToken()) return;
    const expiresAt = new Date(expStr);
    const now = new Date();
    let ms = expiresAt - now - REFRESH_BEFORE_SEC * 1000;
    if (ms <= 0) ms = 1000;
    refreshTimerId = setTimeout(async () => {
        refreshTimerId = null;
        const ok = await doSilentRefresh();
        if (!ok) redirectToLogin();
    }, ms);
}

/** Appelle POST /auth/refresh et met à jour le token. Retourne true si succès. */
async function doSilentRefresh() {
    const token = getAuthToken();
    if (!token) return false;
    try {
        const r = await fetch('/auth/refresh', {
            method: 'POST',
            headers: { 'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json' },
        });
        const data = await r.json().catch(() => ({}));
        if (r.ok && data.token) {
            setAuthToken(data.token, data.expires_at || null);
            return true;
        }
        return false;
    } catch (e) {
        return false;
    }
}

/**
 * Requête fetch avec le token JWT dans le header Authorization.
 * En cas de 401 : tente un refresh silencieux puis refait la requête une fois ;
 * si échec ou nouveau 401, déconnexion automatique et redirection vers /login?next=...
 */
async function authFetch(url, options = {}) {
    const token = getAuthToken();
    const opts = { ...options };
    const skipAuthRedirect = opts.skipAuthRedirect === true;
    if (Object.prototype.hasOwnProperty.call(opts, 'skipAuthRedirect')) {
        delete opts.skipAuthRedirect;
    }
    opts.headers = { ...(options.headers || {}) };
    if (token) opts.headers['Authorization'] = 'Bearer ' + token;

    let res = await fetch(url, opts);

    if (res.status === 401) {
        const refreshed = await doSilentRefresh();
        if (refreshed) {
            opts.headers['Authorization'] = 'Bearer ' + getAuthToken();
            res = await fetch(url, opts);
        }
        if (res.status === 401 && !skipAuthRedirect) {
            clearAuth();
            redirectToLogin();
            return res;
        }
    }
    return res;
}

/** Déconnexion : appelle l'API puis nettoie le stockage et redirige vers /login */
async function logout() {
    try {
        await authFetch('/auth/logout', { method: 'POST' });
    } catch (e) {}
    clearAuth();
    window.location.href = '/login';
}

// Démarrer le timer de refresh au chargement si un token est déjà présent
if (typeof window !== 'undefined' && getAuthToken()) {
    startRefreshTimer();
}
