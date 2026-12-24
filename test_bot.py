"""python test_bot.py : teste bot.py contre une fausse API locale."""
import hashlib
import json
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from playwright.sync_api import Error, sync_playwright

import bot

reply = {"status": 200, "body": ""}


class FakeApi(BaseHTTPRequestHandler):
    def do_GET(self):
        body = reply["body"].encode()
        etag = f'"{hashlib.md5(body).hexdigest()}"'
        cached = reply["status"] == 200 and self.headers.get("If-None-Match") == etag
        self.send_response(304 if cached else reply["status"])
        self.send_header("ETag", etag)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        if not cached:
            self.wfile.write(body)

    def log_message(self, *args):
        pass


def notification(id):
    return {"id": id, "type": "mention", "from": "Pseudo", "payload": {"subject": "Été 🧐", "topicId": 1},
            "seen": False, "href": f"/message/{id}/goto"}


def answer(*ids):
    reply.update(status=200, body=json.dumps({"activity": [notification(i) for i in ids]}))


server = HTTPServer(("127.0.0.1", 0), FakeApi)
threading.Thread(target=server.serve_forever, daemon=True).start()
bot.SITE = f"http://127.0.0.1:{server.server_port}"
first = bot.FIRST_ID

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
    bot.LAST_ID = Path(tmp) / "last_id.txt"  # ne touche jamais au vrai suivi
    seen = []
    bot.handle = lambda n: seen.append(n["id"])
    page = p.chromium.launch().new_page()

    answer(first, first - 1)
    bot.run_once(page)
    assert seen == [] and bot.read_last_id() == first

    answer(first + 9, first + 2, first)
    bot.run_once(page)
    bot.run_once(page)  # même réponse : rien n'est traité deux fois
    assert seen == [first + 2, first + 9] and bot.read_last_id() == first + 9

    reply.update(status=500, body="")
    try:
        bot.run_once(page)
        raise AssertionError("une erreur 500 doit être signalée")
    except Error:
        pass

    for status, body in ((401, "{}"), (200, "<html>connexion</html>"), (200, "[]")):
        reply.update(status=status, body=body)
        try:
            bot.run_once(page)
            raise AssertionError(f"accepté à tort : {status} {body}")
        except SystemExit:
            pass
    assert bot.read_last_id() == first + 9

print("OK")
