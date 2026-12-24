"""python bot.py : affiche les nouvelles notifications d'onche.org, vérifiées chaque minute (Ctrl+C pour arrêter)."""
import os
import sys
import time
from pathlib import Path

from playwright.sync_api import Error, sync_playwright

import auth

SITE = "https://onche.org"
LAST_ID = Path(__file__).with_name("last_id.txt")
FIRST_ID = 15412327  # point de départ tant que last_id.txt n'existe pas
INTERVAL = 60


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


def handle(notification):
    subject = notification.get("payload", {}).get("subject", "")
    print(f"[{notification['type']}] {notification['from']} : {subject}\n  {SITE}{notification['href']}", flush=True)


def run_once(page):
    for notification in fetch_new(page):
        handle(notification)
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
    try:
        main()
    except KeyboardInterrupt:
        pass
