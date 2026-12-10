"""
Connexion sécurisée : identifiant + code à 6 chiffres qui change toutes les 30 secondes
(application d'authentification sur ton téléphone). Chaque code ne peut servir qu'une fois.

Protections :
- l'identifiant est vérifié AVANT le code : un mauvais identifiant ne consomme jamais le code en cours ;
- après 5 erreurs, blocage de 5 minutes, puis le blocage double à chaque nouvelle série (max 1 heure) ;
- le fichier securite.json est écrit de façon sécurisée et réservé à ton compte (quand le système le permet).
"""
import hmac
import json
import os
import time
from pathlib import Path

import pyotp
import streamlit as st

import i18n

i18n.installer()  # textes Streamlit traduits selon la langue choisie

FICHIER = Path(__file__).parent / "securite.json"
PAS = 30                 # un nouveau code toutes les 30 secondes
MAX_ECHECS = 5           # erreurs avant blocage
BLOCAGE_BASE_SEC = 300   # 5 minutes pour la première série
BLOCAGE_MAX_SEC = 3600   # plafond : 1 heure


def _lire():
    return json.loads(FICHIER.read_text(encoding="utf-8"))


def _ecrire(config):
    """Écriture sécurisée : fichier temporaire puis remplacement, droits restreints si possible."""
    tmp = FICHIER.with_suffix(".tmp")
    tmp.write_text(json.dumps(config), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass  # Windows : les droits se gèrent autrement
    tmp.replace(FICHIER)


def _egal(a, b):
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def _verifier(config, identifiant, code):
    """Vrai seulement si l'identifiant est bon ET le code est valide ET jamais utilisé."""
    if not _egal(identifiant.strip().lower(), config["identifiant"].lower()):
        return False  # on ne touche pas au code si l'identifiant est faux
    code = code.strip().replace(" ", "")
    if not (code.isdigit() and len(code) == 6):
        return False
    totp = pyotp.TOTP(config["secret"], interval=PAS)
    maintenant = int(time.time())
    for decalage in (-PAS, 0, PAS):  # tolère un léger décalage d'horloge
        t = maintenant + decalage
        if t // PAS > config.get("dernier_compteur", 0) and _egal(totp.at(t), code):
            config["dernier_compteur"] = t // PAS  # ce code ne marchera plus jamais
            return True
    return False


def exiger_connexion():
    """À appeler au début de l'appli : affiche la page de connexion tant que personne n'est connecté."""
    if not FICHIER.exists():
        st.error("La sécurité n'est pas configurée. Dans le terminal, lance : python setup_securite.py")
        st.stop()

    if st.session_state.get("connecte"):
        with st.sidebar:
            st.radio("🌐 Langue / Language", [i18n.LANGUE_FR, i18n.LANGUE_EN], key="langue", horizontal=True)
            if st.button("Se déconnecter"):
                langue = st.session_state.get("langue", i18n.LANGUE_FR)
                st.session_state.clear()
                st.session_state["langue"] = langue  # la langue choisie est gardée
                st.rerun()
        return

    st.radio("🌐 Langue / Language", [i18n.LANGUE_FR, i18n.LANGUE_EN], key="langue", horizontal=True)
    st.title("🍎 🥬 Servata Fructus")
    st.subheader("🔒 Connexion")
    st.write("Tape ton **identifiant** et le **code à 6 chiffres** affiché par ton application d'authentification. "
             "Il n'y a pas de mot de passe : le code change toutes les 30 secondes.")
    config = _lire()
    reste = config.get("bloque_jusqua", 0) - time.time()
    if reste > 0:
        minutes = int(reste // 60) + 1
        st.error(f"Trop d'essais ratés. Réessaie dans {minutes} minute(s).")
        st.stop()

    with st.form("connexion"):
        identifiant = st.text_input("🍓 Identifiant", placeholder="ton identifiant")
        code = st.text_input("🔑 Code à 6 chiffres", max_chars=6, placeholder="123456")
        envoyer = st.form_submit_button("Se connecter")

    if envoyer:
        if _verifier(config, identifiant, code):
            config["echecs"] = 0
            config["series_blocage"] = 0
            _ecrire(config)
            st.session_state["connecte"] = True
            st.rerun()
        config["echecs"] = config.get("echecs", 0) + 1
        if config["echecs"] >= MAX_ECHECS:
            serie = config.get("series_blocage", 0)
            duree = min(BLOCAGE_BASE_SEC * 2 ** serie, BLOCAGE_MAX_SEC)
            config["echecs"] = 0
            config["series_blocage"] = serie + 1
            config["bloque_jusqua"] = time.time() + duree
            st.error(f"Trop d'essais ratés : accès bloqué pendant {int(duree // 60)} minutes.")
        else:
            st.error("Identifiant ou code incorrect.")
        _ecrire(config)
    st.stop()
