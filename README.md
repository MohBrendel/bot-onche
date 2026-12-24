# bot-onche

## Authentification

```bash
pip install -r requirements.txt
playwright install chromium

python auth.py login URL_DE_CONNEXION   # connexion à la main, session enregistrée dans auth.json
python auth.py cookie URL_DU_SITE       # ou : colle un cookie de session existant
python auth.py check URL_PRIVEE         # vérifie que la session marche encore
python test_auth.py                     # test sur un faux site local
```

`auth.json` donne accès au compte : il est ignoré par Git, ne le partage jamais.
