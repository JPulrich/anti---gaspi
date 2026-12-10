"""Tests de la vérification du code (sans interface)."""
import time

import pyotp
import pytest

import auth


def _config(secret="JBSWY3DPEHPK3PXP"):
    return {"identifiant": "Paul", "secret": secret, "dernier_compteur": 0}


def test_bon_code_accepte_une_seule_fois():
    c = _config()
    code = pyotp.TOTP(c["secret"], interval=auth.PAS).now()
    assert auth._verifier(c, "paul", code) is True
    assert auth._verifier(c, "paul", code) is False  # déjà utilisé


def test_mauvais_identifiant_ne_brule_pas_le_code():
    c = _config()
    code = pyotp.TOTP(c["secret"], interval=auth.PAS).now()
    assert auth._verifier(c, "quelquun", code) is False
    assert c.get("dernier_compteur", 0) == 0          # le code n'a pas été consommé
    assert auth._verifier(c, "Paul", code) is True    # et il marche toujours


def test_code_faux_refuse():
    c = _config()
    assert auth._verifier(c, "Paul", "abc") is False
    assert auth._verifier(c, "Paul", "12345") is False
