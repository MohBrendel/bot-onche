"""Session du bot, stockée dans auth.json.

python auth.py login URL_DE_CONNEXION   ouvre un navigateur, tu te connectes, la session est enregistrée
python auth.py check URL_PRIVEE         vérifie que la session enregistrée marche encore
"""
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

AUTH = Path(__file__).with_name("auth.json")


def save(context):
    # auth.json donne accès au compte : lisible par toi seul, dès sa création.
    AUTH.touch(mode=0o600)
    AUTH.chmod(0o600)
    context.storage_state(path=AUTH, indexed_db=True)


def is_logged_in(context, private_url):
    page = context.new_page()
    try:
        response = page.goto(private_url)
        page.wait_for_timeout(2000)  # laisse le temps aux redirections JavaScript
        return (
            response.ok
            and urlsplit(page.url).path.rstrip("/") == urlsplit(private_url).path.rstrip("/")
            and not page.locator("input[type=password]:visible").count()
        )
    finally:
        page.close()


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("login", "check"):
        sys.exit(__doc__)
    command, url = sys.argv[1:]
    if command == "check" and not AUTH.exists():
        sys.exit("auth.json introuvable : lance d'abord « login ».")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=command == "check")
        if command == "login":
            context = browser.new_context()
            context.new_page().goto(url)
            input("Connecte-toi dans le navigateur, puis appuie sur Entrée ici... ")
            save(context)
            print("Session enregistrée dans", AUTH)
        elif is_logged_in(browser.new_context(storage_state=AUTH), url):
            print("Session valide.")
        else:
            sys.exit("Session expirée ou refusée : relance « login ».")


if __name__ == "__main__":
    main()
