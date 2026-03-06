/** Thème global ENI-ABT – appliqué à toutes les pages */
(function () {
    var STORAGE_KEY = 'eni_theme';

    function getTheme() {
        try {
            var t = localStorage.getItem(STORAGE_KEY);
            return t === 'light' || t === 'dark' ? t : 'dark';
        } catch (e) {
            return 'dark';
        }
    }

    function setTheme(theme) {
        if (theme !== 'light' && theme !== 'dark') return;
        try {
            localStorage.setItem(STORAGE_KEY, theme);
        } catch (e) {}
        var root = document.documentElement;
        if (root) root.setAttribute('data-theme', theme);
        if (typeof window.dispatchEvent === 'function') {
            window.dispatchEvent(new CustomEvent('enithemechange', { detail: { theme: theme } }));
        }
    }

    function init() {
        var theme = getTheme();
        if (document.documentElement) {
            document.documentElement.setAttribute('data-theme', theme);
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }

    window.eniTheme = {
        get: getTheme,
        set: setTheme,
        toggle: function () {
            var next = getTheme() === 'dark' ? 'light' : 'dark';
            setTheme(next);
            return next;
        }
    };
})();
