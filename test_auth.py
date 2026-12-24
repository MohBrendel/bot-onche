"""python test_auth.py : teste auth.py contre un faux site local."""
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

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

    assert auth.is_logged_in(browser.new_context(storage_state=auth.AUTH), f"{site}/prive")
    browser.close()

print("OK")
