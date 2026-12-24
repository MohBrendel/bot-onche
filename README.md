# bot-onche

## Authentification

```bash
pip install -r requirements.txt
playwright install chromium

python auth.py login URL_DE_CONNEXION   # connexion à la main, session enregistrée dans auth.json
python auth.py cookie URL_DU_SITE       # ou : colle un cookie de session existant
python auth.py import cookie.json       # ou : importe un export de cookies
python auth.py check URL_PRIVEE         # vérifie que la session marche encore
python test_auth.py                     # test sur un faux site local
```

`auth.json` et `cookie.json` donnent accès au compte : ils sont ignorés par Git, ne les partage jamais.

## Bot

```bash
python bot.py        # affiche les nouvelles notifications, vérifiées chaque minute
python test_bot.py   # test sur une fausse API locale
```

La dernière notification traitée est gardée dans `last_id.txt`. Supprime ce fichier pour repartir de `FIRST_ID`.
