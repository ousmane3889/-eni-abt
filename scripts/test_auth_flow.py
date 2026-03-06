import os
import time
from pathlib import Path
from playwright.sync_api import sync_playwright



# Auto-detect HTTPS when FLASK_SSL=1 in .env
def _get_base_url():
    default = os.getenv('BASE_URL', '').strip()
    if default:
        return default
    env_path = Path(__file__).resolve().parent.parent / '.env'
    if env_path.exists():
        for line in env_path.read_text(encoding='utf-8', errors='ignore').splitlines():
            if line.strip().startswith('FLASK_SSL='):
                val = line.split('=', 1)[1].strip()
                if val == '1':
                    return 'https://localhost:5000'
                break
    return 'http://localhost:5000'

BASE_URL = _get_base_url()
USERNAME = os.getenv('ADMIN_USER', 'admin')
PASSWORD = os.getenv('ADMIN_PASS', 'Admin123!')


def log(step, ok, detail=''):
    status = 'OK' if ok else 'FAIL'
    print(f"[{status}] {step}{': ' + detail if detail else ''}")


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()

        page.on("console", lambda msg: print(f"[CONSOLE] {msg.type}: {msg.text}"))

        # 1) Login
        page.goto(f"{BASE_URL}/login", wait_until='load')
        page.fill('#username', USERNAME)
        page.fill('#password', PASSWORD)
        with page.expect_response("**/auth/login") as login_resp_info:
            page.click('#submitBtn')
        login_resp = login_resp_info.value
        login_ok = login_resp.ok
        try:
            login_json = login_resp.json()
        except Exception:
            login_json = {}
        log('Login response', login_ok, f"status={login_resp.status}")
        if not login_ok:
            log('Login error', False, f"body={login_json}")
        page.wait_for_timeout(1200)

        # 2) Token stored
        token = page.evaluate("() => localStorage.getItem('eni_auth_token')")
        exp = page.evaluate("() => localStorage.getItem('eni_auth_expires')")
        log('Token stored', bool(token) and bool(exp), f"token={'yes' if token else 'no'} exp={'yes' if exp else 'no'}")
        if not token:
            alert_text = page.evaluate("() => (document.getElementById('alert') || {}).textContent || ''")
            log('Login alert', False, alert_text.strip())

        # 3) Authorization header present on admin request
        auth_header_ok = False
        def handle_request(req):
            nonlocal auth_header_ok
            if '/admin/api/' in req.url:
                auth = req.headers.get('authorization', '')
                if auth.startswith('Bearer '):
                    auth_header_ok = True
        page.on('request', handle_request)

        # Trigger admin call
        page.goto(f"{BASE_URL}/admin/", wait_until='load')
        page.wait_for_url("**/admin/**")
        page.wait_for_timeout(1000)
        log('Authorization header present', auth_header_ok)

        # 4) Silent refresh (direct call)
        page.wait_for_load_state('domcontentloaded')
        old_token = page.evaluate("() => localStorage.getItem('eni_auth_token')")
        old_token_session = page.evaluate("() => sessionStorage.getItem('eni_auth_token')")
        refresh_status = None
        refresh_text = None
        def handle_response(resp):
            nonlocal refresh_status, refresh_text
            if '/auth/refresh' in resp.url:
                refresh_status = resp.status
                try:
                    refresh_text = resp.text()
                except Exception:
                    refresh_text = None
        page.on('response', handle_response)
        has_refresh_fn = page.evaluate("() => typeof doSilentRefresh === 'function'")
        log('Refresh fn present', bool(has_refresh_fn))
        refresh_call_result = page.evaluate("() => typeof doSilentRefresh === 'function' ? doSilentRefresh() : false")
        log('Refresh fn returned', bool(refresh_call_result))
        page.wait_for_timeout(1500)
        new_token = page.evaluate("() => localStorage.getItem('eni_auth_token')")
        new_token_session = page.evaluate("() => sessionStorage.getItem('eni_auth_token')")
        refreshed = (bool(new_token) and new_token != old_token) or (bool(new_token_session) and new_token_session != old_token_session)
        if refresh_status is not None:
            log('Refresh response', refresh_status == 200, f"status={refresh_status} body={refresh_text}")
        log('Token after refresh', True, f"local={'changed' if new_token != old_token else 'same'} session={'changed' if new_token_session != old_token_session else 'same'}")
        log('Silent refresh', refreshed)

        # 5) Redirect on 401
        # Force bad token
        page.evaluate("""() => {
            localStorage.setItem('eni_auth_token', 'BADTOKEN');
        }""")
        page.goto(f"{BASE_URL}/admin/", wait_until='networkidle')
        page.wait_for_timeout(500)
        redirected = '/login' in page.url
        log('Redirect on 401', redirected, f"url={page.url}")

        browser.close()


if __name__ == '__main__':
    main()
