"""
À lancer UNE SEULE FOIS :  python setup_securite.py
Crée ton identifiant et un QR code à scanner avec une application d'authentification
(Google Authenticator, Microsoft Authenticator, etc.).

Pour changer de secret (si tu penses qu'il a été vu) : relance ce script et réponds « oui ».
"""
import json
import os
from pathlib import Path

import pyotp
import qrcode

dossier = Path(__file__).parent
fichier = dossier / "securite.json"
image = dossier / "qr_code.png"

if fichier.exists():
    if input("Une configuration existe déjà. La remplacer ? (oui/non) ").strip().lower() != "oui":
        raise SystemExit("Rien n'a été modifié.")

identifiant = input("Choisis ton identifiant (ex : ton prénom) : ").strip()
if not identifiant:
    raise SystemExit("L'identifiant ne peut pas être vide.")

secret = pyotp.random_base32()
tmp = fichier.with_suffix(".tmp")
tmp.write_text(json.dumps({"identifiant": identifiant, "secret": secret, "dernier_compteur": 0,
                           "echecs": 0, "series_blocage": 0}), encoding="utf-8")
try:
    os.chmod(tmp, 0o600)
except OSError:
    pass
tmp.replace(fichier)

lien = pyotp.TOTP(secret).provisioning_uri(name=identifiant, issuer_name="Anti-gaspi Fruits et Legumes")
qrcode.make(lien).save(image)

print("\nC'est prêt.")
print(f"1. Ouvre l'image {image.name} (elle s'ouvre toute seule si possible).")
print("2. Dans ton application d'authentification, ajoute un compte en scannant ce QR code.")
print("3. SUPPRIME ensuite le fichier qr_code.png : il contient ton secret.")
print("4. Ne partage jamais le fichier securite.json, ni le QR code.")
try:
    os.startfile(image)  # Windows
except Exception:
    pass
