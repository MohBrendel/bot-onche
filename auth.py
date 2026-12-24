"""Session du bot, stockée dans auth.json.

python auth.py login URL_DE_CONNEXION   ouvre un navigateur, tu te connectes, la session est enregistrée
python auth.py cookie URL_DU_SITE       crée auth.json à partir d'un cookie copié depuis ton navigateur
python auth.py import cookie.json       crée auth.json à partir d'un export de cookies
python auth.py check URL_PRIVEE         vérifie que la session enregistrée marche encore
"""
import json
import sys
from getpass import getpass
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

AUTH = Path(__file__).with_name("auth.json")


def save(context):
    # Lue avant de toucher au fichier : un échec ne doit pas laisser un auth.json vide.
    state = context.storage_state(indexed_db=True)
    # auth.json donne accès au compte : lisible par toi seul, dès sa création.
    AUTH.touch(mode=0o600)
    AUTH.chmod(0o600)
    AUTH.write_text(json.dumps(state), encoding="utf-8")


def parse_cookies(text, url):
    pairs = [part.strip().partition("=") for part in text.split(";") if part.strip()]
    if not pairs or not all(name and value for name, _, value in pairs):
        sys.exit("Format attendu : nom=valeur (plusieurs cookies séparés par « ; »).")
    return [{"name": name, "value": value, "url": url} for name, _, value in pairs]


def read_export(path):
    """Export JSON d'une extension de navigateur (Cookie-Editor, EditThisCookie) ou de Playwright."""
    same_site = {"no_restriction": "None", "none": "None", "lax": "Lax", "strict": "Strict"}
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        cookies = []
        for c in data["cookies"] if isinstance(data, dict) else data:
            cookie = {key: c[key] for key in ("name", "value", "domain")}
            cookie["path"] = c.get("path", "/")
            cookie["expires"] = c.get("expirationDate", c.get("expires", -1))
            cookie["httpOnly"] = c.get("httpOnly", False)
            cookie["secure"] = c.get("secure", False)
            if (c.get("sameSite") or "").lower() in same_site:
                cookie["sameSite"] = same_site[c["sameSite"].lower()]
            cookies.append(cookie)
    except OSError as e:
        sys.exit(f"Impossible de lire {path} : {e.strerror}")
    except (ValueError, KeyError, TypeError, AttributeError):
        sys.exit(f"{path} n'est pas un export de cookies JSON reconnu.")
    if not cookies:
        sys.exit(f"{path} ne contient aucun cookie.")
    return cookies


def load():
    if not AUTH.exists():
        sys.exit("auth.json introuvable : lance d'abord « login » ou « cookie ».")
    try:
        state = json.loads(AUTH.read_text(encoding="utf-8"))
    except ValueError:
        sys.exit("auth.json est vide ou n'est pas du JSON : relance « login » ou « cookie ».")
    if not isinstance(state, dict) or "cookies" not in state:
        sys.exit("auth.json n'est pas une session Playwright : relance « login » ou « cookie ».")
    return state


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
    if len(sys.argv) != 3 or sys.argv[1] not in ("login", "cookie", "import", "check"):
        sys.exit(__doc__)
    command, url = sys.argv[1:]
    state = load() if command == "check" else None

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=command != "login")
        if command == "login":
            context = browser.new_context()
            context.new_page().goto(url)
            input("Connecte-toi, laisse le navigateur ouvert, puis appuie sur Entrée ici... ")
            save(context)
            print("Session enregistrée dans", AUTH)
        elif command == "cookie":
            context = browser.new_context()
            # getpass : le cookie n'apparaît ni à l'écran ni dans l'historique du terminal.
            context.add_cookies(parse_cookies(getpass("Colle nom=valeur (rien ne s'affiche) : "), url))
            save(context)
            print("Session enregistrée dans", AUTH)
        elif command == "import":
            context = browser.new_context()
            context.add_cookies(read_export(url))
            save(context)
            print("Session enregistrée dans", AUTH)
        elif is_logged_in(browser.new_context(storage_state=state), url):
            print("Session valide.")
        else:
            sys.exit("Session expirée ou refusée : relance « login » ou « cookie ».")


if __name__ == "__main__":
    main()
