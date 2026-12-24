"""python test_auth.py : teste auth.py contre un faux site local."""
import json
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from playwright.sync_api import Error, sync_playwright

import auth


class FakeSite(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/prive" and "session=ok" not in self.headers.get("Cookie", ""):
            self.send_response(302)
            self.send_header("Location", "/login")
        else:
            self.send_response(200)
            if self.path == "/connecte":
                self.send_header("Set-Cookie", "session=ok; Path=/; HttpOnly")
        self.end_headers()

    def log_message(self, *args):
        pass


server = HTTPServer(("127.0.0.1", 0), FakeSite)
threading.Thread(target=server.serve_forever, daemon=True).start()
site = f"http://127.0.0.1:{server.server_port}"

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
    auth.AUTH = Path(tmp) / "auth.json"  # ne touche jamais à la vraie session
    browser = p.chromium.launch()

    context = browser.new_context()
    assert not auth.is_logged_in(context, f"{site}/prive")
    context.new_page().goto(f"{site}/connecte")
    auth.save(context)

    assert auth.is_logged_in(browser.new_context(storage_state=auth.load()), f"{site}/prive")

    context = browser.new_context()
    context.add_cookies(auth.parse_cookies("theme=a=b; session=ok", site))
    auth.save(context)
    assert auth.is_logged_in(browser.new_context(storage_state=auth.load()), f"{site}/prive")
    for bad in ("", "valeur-seule", "session="):
        try:
            auth.parse_cookies(bad, site)
            raise AssertionError(f"accepté à tort : {bad!r}")
        except SystemExit:
            pass

    export = Path(tmp) / "cookie.json"
    cookie = {"name": "session", "value": "ok", "domain": "127.0.0.1", "hostOnly": True, "path": "/", "secure": False,
              "httpOnly": True, "sameSite": "unspecified", "expirationDate": 4102444800.5, "storeId": "0", "id": 1}
    session_cookie = {**cookie, "name": "b", "sameSite": "lax", "session": True}
    del session_cookie["expirationDate"]
    null_cookie = {**cookie, "name": "c", "sameSite": None}
    for data in ([cookie, session_cookie, null_cookie], {"cookies": [cookie]}):
        export.write_text(json.dumps(data))
        context = browser.new_context()
        context.add_cookies(auth.read_export(export))
        auth.save(context)
        assert auth.is_logged_in(browser.new_context(storage_state=auth.load()), f"{site}/prive")
    for bad in ("", "[]", "{}", "[1]", '[{"name": "a"}]'):
        export.write_text(bad)
        try:
            auth.read_export(export)
            raise AssertionError(f"accepté à tort : {bad!r}")
        except SystemExit:
            pass

    # Navigateur fermé trop tôt : la session déjà enregistrée reste intacte.
    before = auth.AUTH.read_text()
    context.close()
    try:
        auth.save(context)
        raise AssertionError("save() aurait dû échouer")
    except Error:
        assert auth.AUTH.read_text() == before
    browser.close()

    for bad in ("", "un-token-brut", "[]"):
        auth.AUTH.write_text(bad)
        try:
            auth.load()
            raise AssertionError(f"accepté à tort : {bad!r}")
        except SystemExit:
            pass

print("OK")
