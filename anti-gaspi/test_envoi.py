"""Tests de l'envoi par e-mail (sans vrai serveur : smtplib est remplacé)."""
import email as email_lib
from unittest import mock

import pytest

import fiche

TOTAUX = {"cartons": 3, "kg": 9.0, "cout": 12.5}


def test_corps_sans_et_avec_pj():
    avec = fiche.corps_message("06/11/2026", 87.0, "✅ Commande bénéfique", TOTAUX, avec_pj=True)
    sans = fiche.corps_message("06/11/2026", 87.0, "✅ Commande bénéfique", TOTAUX, avec_pj=False)
    assert "en pièce jointe" in avec and "à joindre" not in avec
    assert "à joindre" in sans
    assert "kg" not in avec  # plus de kilos dans le message
    assert "3 cartons" in avec


def test_envoi_avec_pieces_jointes(monkeypatch):
    envoyes = {}

    class FauxSMTP:
        def __init__(self, serveur, port, timeout=None):
            envoyes["hote"] = (serveur, port)
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
        def starttls(self):
            envoyes["starttls"] = True
        def login(self, u, p):
            envoyes["login"] = (u, p)
        def send_message(self, msg):
            envoyes["msg"] = msg

    monkeypatch.setattr(fiche.smtplib, "SMTP", FauxSMTP)
    config = {"serveur": "smtp.exemple.fr", "port": 587, "identifiant": "paul@exemple.fr",
              "mot_de_passe": "secret", "expediteur": "paul@exemple.fr"}
    pdf = fiche.fiche_pdf(
        __import__("pandas").DataFrame([{"produit": "Banane", "categorie": "Fruits", "saison": "x",
                                         "cartons": 2, "kg": 4.0, "cout": 8.0}]),
        "06/11/2026", 80.0, "ok", [], {"cartons": 2, "kg": 4.0, "cout": 8.0})
    fiche.envoyer_fiche("client@exemple.fr", "Commande", "Bonjour", pdf, "commande.pdf", config)
    msg = envoyes["msg"]
    assert envoyes["starttls"] and envoyes["hote"] == ("smtp.exemple.fr", 587)
    assert msg["To"] == "client@exemple.fr" and msg["From"] == "paul@exemple.fr"
    pieces = [p for p in msg.iter_attachments()]
    assert len(pieces) == 1
    assert pieces[0].get_content_type() == "application/pdf"
    assert pieces[0].get_filename() == "commande.pdf"
    assert pieces[0].get_payload(decode=True).startswith(b"%PDF")


def test_identifiants_refuses_message_clair(monkeypatch):
    import smtplib

    class Refus:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self): pass
        def login(self, u, p): raise smtplib.SMTPAuthenticationError(535, b"refus")

    monkeypatch.setattr(fiche.smtplib, "SMTP", Refus)
    config = {"serveur": "s", "port": 587, "identifiant": "u", "mot_de_passe": "x", "expediteur": "u"}
    with pytest.raises(RuntimeError, match="mot de passe"):
        fiche.envoyer_fiche("a@b.fr", "s", "c", b"%PDF-1.4", "f.pdf", config)


def test_config_absente_ou_incomplete(tmp_path, monkeypatch):
    monkeypatch.setattr(fiche, "FICHIER_ENVOI", tmp_path / "absent.json")
    assert fiche.config_envoi() is None
    incomplet = tmp_path / "incomplet.json"
    incomplet.write_text('{"serveur": "s", "port": 587}', encoding="utf-8")
    monkeypatch.setattr(fiche, "FICHIER_ENVOI", incomplet)
    assert fiche.config_envoi() is None
