"""python bot.py                               repère les mentions « @pseudo image corse » ou « @pseudo image pyrénées »
python bot.py essai URL_MESSAGE corse       prépare une réponse dans un navigateur visible, sans l'envoyer

Le bot ne publie rien : il affiche l'image qui serait envoyée. Ctrl+C pour arrêter.
"""
import os
import random
import re
import sys
import time
import unicodedata
from pathlib import Path

from playwright.sync_api import Error, TimeoutError, sync_playwright

import auth

SITE = "https://onche.org"
LAST_ID = Path(__file__).with_name("last_id.txt")
FIRST_ID = 15412327  # point de départ tant que last_id.txt n'existe pas
INTERVAL = 60
REPLY = "Et voilà ! (réponse automatique)"
IMAGES = Path(__file__).with_name("images")  # images/corse et images/pyrenees


def read_last_id():
    return int(LAST_ID.read_text()) if LAST_ID.exists() else FIRST_ID


def write_last_id(last_id):
    # Remplacement atomique : une coupure en pleine écriture ne perd pas l'identifiant.
    tmp = LAST_ID.with_suffix(".tmp")
    tmp.write_text(str(last_id))
    os.replace(tmp, LAST_ID)


def fetch_new(page):
    response = page.goto(f"{SITE}/api/notifications")
    if response.status in (401, 403):
        sys.exit("Accès refusé : session expirée ? Réexporte cookie.json puis relance « auth.py import ».")
    if not response.ok:
        raise Error(f"onche.org a répondu {response.status}")
    try:
        activity = response.json()["activity"]
    except (ValueError, KeyError, TypeError):
        sys.exit("Réponse inattendue de l'API : vérifie la session avec « auth.py check ».")
    # shortcut: une seule page de l'API est lue, à paginer si plus d'une page arrive entre deux passages.
    last_id = read_last_id()
    return sorted((n for n in activity if n["id"] > last_id), key=lambda n: n["id"])


def parse_command(text):
    """Renvoie « corse », « pyrenees » ou None."""
    text = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))
    match = re.search(r"@\S+\s+image\s+(corse|pyrenees)\b", text)
    return match and match[1]


def pick_image(theme):
    images = [f for f in (IMAGES / theme).glob("*") if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".gif", ".webp")]
    return random.choice(images) if images else None


def open_message(page, url):
    page.goto(url)
    return page.locator("#message_" + re.search(r"message[/_](\d+)", url)[1])


def read_message(page, notification):
    message = open_message(page, SITE + notification["href"])
    try:
        # Sans les messages cités : une commande citée ne doit pas déclencher de réponse.
        return message.evaluate(
            "el => { el.querySelectorAll('.message, blockquote').forEach(q => q.remove()); return el.innerText }",
            timeout=10_000,
        )
    except TimeoutError:
        return None


def prepare_reply(page, url, image):
    message = open_message(page, url)
    message.locator("> .message-top > .actions > .reply").click()
    editor = page.locator("textarea:visible, [contenteditable=true]:visible").last
    editor.press("Control+End")  # garde la citation ou la mention déjà insérée par le site
    editor.press_sequentially(REPLY)
    page.get_by_role("button", name="Joindre un fichier").click()
    page.locator("input[type=file]").set_input_files(image)


def rehearse(url, theme):
    image = pick_image(theme) or sys.exit(f"Aucune image dans {IMAGES / theme}")
    state = auth.load()
    with sync_playwright() as p:
        page = p.chromium.launch(headless=False).new_context(storage_state=state).new_page()
        try:
            prepare_reply(page, url, image)
            page.wait_for_timeout(5000)
            print("Boutons « Envoyer » trouvés :", page.get_by_role("button", name="Envoyer").count())
        except Error as e:
            print("Étape bloquée :", e.message)
        input("Regarde le navigateur, puis appuie sur Entrée ici pour le fermer... ")


def handle(page, notification):
    if notification["type"] != "mention":
        return
    where = f"{notification['from']} : {SITE}{notification['href']}"
    text = read_message(page, notification)
    if text is None:
        print(f"Message introuvable, ignoré. {where}", flush=True)
        return
    theme = parse_command(text)
    if not theme:
        print(f"Mention sans commande. {where}", flush=True)
        return
    image = pick_image(theme)
    print(f"Commande « {theme} » → {image or f'aucune image dans {IMAGES / theme}'}. {where}", flush=True)


def run_once(page):
    for notification in fetch_new(page):
        handle(page, notification)
        write_last_id(notification["id"])


def main():
    state = auth.load()
    with sync_playwright() as p:
        page = p.chromium.launch().new_context(storage_state=state).new_page()
        print(f"En écoute à partir de la notification {read_last_id()}.", flush=True)
        while True:
            try:
                run_once(page)
            except Error as e:
                print("Nouvel essai au prochain passage :", e.message, file=sys.stderr)
            time.sleep(INTERVAL)


if __name__ == "__main__":
    args = sys.argv[1:]
    try:
        if not args:
            main()
        elif len(args) == 3 and args[0] == "essai" and args[2] in ("corse", "pyrenees") and re.search(r"message[/_]\d+", args[1]):
            rehearse(*args[1:])
        else:
            sys.exit(__doc__)
    except KeyboardInterrupt:
        pass
