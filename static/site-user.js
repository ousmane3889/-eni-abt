// site-user.js - Bloc utilisateur connecté (avatar, nom, déconnexion) - style inspiré admin
// Nécessite auth.js (getAuthToken, authFetch, logout, clearAuth)

function toggleSiteUserDropdown(event) {
    if (event) event.stopPropagation();
    var wrap = document.getElementById('siteUserDropdown');
    if (!wrap) return;
    wrap.classList.toggle('show');
    if (wrap.classList.contains('show')) {
        setTimeout(function() { document.addEventListener('click', closeSiteUserDropdown); }, 0);
    } else {
        document.removeEventListener('click', closeSiteUserDropdown);
    }
}

function closeSiteUserDropdown() {
    var wrap = document.getElementById('siteUserDropdown');
    if (wrap) wrap.classList.remove('show');
    document.removeEventListener('click', closeSiteUserDropdown);
}

function siteUserLogout() {
    if (typeof logout === 'function') {
        logout();
    } else {
        if (typeof clearAuth === 'function') clearAuth();
        else {
            try {
                localStorage.removeItem('eni_auth_token');
                localStorage.removeItem('eni_auth_expires');
            } catch (e) {}
        }
        window.location.href = '/login';
    }
}

var siteUserRefreshTimerId = null;
var siteUserBlockOptsCache = null;

/** Affiche le bloc utilisateur (avatar + nom + menu) après chargement du profil. */
function loadSiteUserBlock(opts) {
    opts = opts || {};
    siteUserBlockOptsCache = opts;
    var wrap = document.getElementById(opts.wrapId || 'siteUserWrap');
    var avatarEl = document.getElementById(opts.avatarId || 'siteUserAvatar');
    var nameEl = document.getElementById(opts.nameId || 'siteUserName');
    var guestEl = document.getElementById(opts.guestLinksId || 'siteGuestLinks');
    if (!wrap) return;

    var displayWhenVisible = opts.display || 'flex';
    var autoRefresh = opts.autoRefresh !== false;

    function showGuest() {
        if (guestEl) guestEl.style.display = '';
        wrap.style.display = 'none';
        if (nameEl) nameEl.style.maxWidth = '';
        if (document && document.body) document.body.classList.remove('site-user-active');
        if (siteUserRefreshTimerId) { clearInterval(siteUserRefreshTimerId); siteUserRefreshTimerId = null; }
    }
    function showUser(displayName, initials, isAdmin) {
        if (guestEl) guestEl.style.display = 'none';
        wrap.style.display = displayWhenVisible;
        if (avatarEl) avatarEl.textContent = initials || '?';
        if (nameEl) {
            nameEl.textContent = displayName || 'Utilisateur';
            var len = (displayName || '').length;
            if (len > 0) {
                var min = 8, max = 18;
                var cap = Math.max(min, Math.min(max, len));
                nameEl.style.maxWidth = cap + 'ch';
            } else {
                nameEl.style.maxWidth = '';
            }
        }
        var dropdown = wrap.querySelector('.site-user-dropdown, .sidebar-user-dropdown');
        if (dropdown) {
            var existing = dropdown.querySelector('.site-user-admin-link');
            if (existing) existing.remove();
            if (isAdmin) {
                var adminBtn = document.createElement('button');
                adminBtn.type = 'button';
                adminBtn.className = 'site-user-admin-link';
                adminBtn.innerHTML = '\u2699\uFE0F Administration';
                adminBtn.title = 'Acc\u00e8s administration';
                adminBtn.onclick = function(e) { e.preventDefault(); e.stopPropagation(); window.location.href = '/admin'; };
                dropdown.insertBefore(adminBtn, dropdown.firstChild);
            }
        }
        if (document && document.body) document.body.classList.add('site-user-active');
        if (autoRefresh && !siteUserRefreshTimerId) {
            siteUserRefreshTimerId = setInterval(function() { loadSiteUserBlock(siteUserBlockOptsCache); }, 30000);
        }
    }

    if (typeof getAuthToken === 'undefined' || !getAuthToken()) {
        showGuest();
        return;
    }
    if (typeof authFetch === 'undefined') {
        showGuest();
        return;
    }
    // skipAuthRedirect : ne pas rediriger vers /login en cas de 401 (rester sur la page courante, afficher invité)
    authFetch('/auth/profile', { skipAuthRedirect: true })
        .then(function(r) { return r.ok ? r.json() : Promise.reject(); })
        .then(function(data) {
            var user = data.user || {};
            var firstName = (user.first_name || '').trim();
            var lastName = (user.last_name || '').trim();
            var username = (user.username || '').trim();
            var displayName = (firstName && lastName) ? firstName + ' ' + lastName : (firstName || username || 'Utilisateur');
            var initials = '?';
            if (firstName && lastName) initials = (firstName[0] + lastName[0]).toUpperCase();
            else if (firstName) initials = firstName.substring(0, 2).toUpperCase();
            else if (username) initials = username.substring(0, 2).toUpperCase();
            var isAdmin = ((user.role || '') + '').toLowerCase() === 'admin';
            showUser(displayName, initials, isAdmin);
        })
        .catch(function() {
            showGuest();
        });
}
