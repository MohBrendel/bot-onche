"""python test_bot.py : teste bot.py contre une fausse API locale."""
import hashlib
import json
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from playwright.sync_api import Error, sync_playwright

import bot

PAGE = """
<input type="search">
<div class="message" id="message_5">
  <div class="message-top"><div class="actions"><button class="reply" onclick="reply_form.hidden = false">Répondre</button></div></div>
  <div class="message"><div class="message-top"><div class="actions"><button class="reply">Répondre</button></div></div>
    @Bot image corse</div>
  <p><a>@Bot</a> image <b>Pyrénées</b></p>
</div>
<div id="reply_form" hidden><div id="editor" contenteditable="true">@Pseudo&nbsp;</div>
  <button onclick="file.hidden = false">Joindre un fichier</button><input id="file" type="file" hidden>
  <button onclick="document.title = 'envoyé'">Envoyer</button></div>
"""
reply = {"status": 200, "body": ""}


class FakeApi(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith(("/message/", "/topic/")):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(PAGE.encode())
            return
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
    page = p.chromium.launch().new_page()

    assert bot.parse_command(bot.read_message(page, notification(5))) == "pyrenees"
    assert bot.parse_command("Salut @Bot  IMAGE\ncorse stp") == "corse"
    for text in ("image corse", "@Bot corse", "@Bot image corsaire", "@Bot une image corse", "@Bot image alpes"):
        assert bot.parse_command(text) is None, text

    bot.IMAGES = Path(tmp)
    assert bot.pick_image("corse") is None
    (bot.IMAGES / "corse").mkdir()
    for name in ("a.JPG", "notes.txt"):
        (bot.IMAGES / "corse" / name).touch()
    assert bot.pick_image("corse").name == "a.JPG"

    bot.prepare_reply(page, f"{bot.SITE}/topic/1/titre/8#message_5", bot.pick_image("corse"))
    assert page.locator("#editor").inner_text().split() == ["@Pseudo", *bot.REPLY.split()]
    assert page.locator("#file").evaluate("f => f.files[0].name") == "a.JPG"
    assert page.title() != "envoyé"

    seen = []
    bot.handle = lambda page, n: seen.append(n["id"])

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
