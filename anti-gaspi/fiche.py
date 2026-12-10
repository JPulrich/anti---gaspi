"""
Fiche de commande : un PDF prêt à joindre à un e-mail, et le texte du message.
"""
import json
import re
import smtplib
from email.message import EmailMessage
from io import BytesIO
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape

from i18n import t

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _sans_emoji(texte):
    """« ☀️ En saison » devient « En saison » (le PDF n'affiche pas les émojis).
    Le premier mot n'est retiré que s'il ne contient aucune lettre ni chiffre."""
    texte = str(texte)
    premier, _, reste = texte.partition(" ")
    if reste and not any(c.isalnum() for c in premier):
        return reste
    return texte


def fiche_pdf(lignes, date_commande, score, verdict, remarques, totaux, langue="fr"):
    """Construit le PDF de la commande.

    lignes : DataFrame avec les colonnes produit, categorie, saison, cartons, kg, cout.
    totaux : dict avec cartons, kg, cout.
    remarques : liste de textes courts (points à vérifier)."""
    buf = BytesIO()
    titre = t(f"Commande fruits et légumes du {date_commande}", langue)
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=15 * mm, bottomMargin=15 * mm, title=titre)
    styles = getSampleStyleSheet()
    story = [
        Paragraph(escape(titre), styles["Title"]),
        Spacer(1, 4 * mm),
    ]
    if score is not None and score == score:  # évite NaN
        libelle_score = t(f"Score de la commande : {score:.0f} / 100", langue)
        story.append(Paragraph(f"<b>{escape(libelle_score)}</b>", styles["Heading3"]))
    story.append(Paragraph(escape(_sans_emoji(t(verdict, langue))), styles["Normal"]))
    story.append(Spacer(1, 5 * mm))

    cellule = ParagraphStyle("cellule", fontName="Helvetica", fontSize=9, leading=10.5)
    donnees = [[t(x, langue) for x in ["Produit", "Catégorie", "Saison", "Cartons", "Coût (€)"]]]
    for r in lignes.itertuples(index=False):
        donnees.append([
            Paragraph(escape(str(r.produit)), cellule), escape(t(str(r.categorie), langue)),
            escape(t(_sans_emoji(r.saison), langue)),
            f"{int(r.cartons)}", f"{r.cout:,.2f}".replace(",", " "),
        ])
    donnees.append([
        t("Total", langue), "", "", f"{int(totaux['cartons'])}",
        f"{totaux['cout']:,.2f}".replace(",", " "),
    ])
    table = Table(donnees, repeatRows=1, colWidths=[70 * mm, 30 * mm, 38 * mm, 22 * mm, 20 * mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E30613")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (3, 0), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.black),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#FDE8EA")]),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#F9D3D7")),
    ]))
    story.append(table)

    if remarques:
        story.append(Spacer(1, 6 * mm))
        story.append(Paragraph("<b>" + escape(t("Points à vérifier", langue)) + "</b>", styles["Heading4"]))
        for texte in remarques:
            story.append(Paragraph("• " + escape(t(texte, langue)), styles["Normal"]))

    story.append(Spacer(1, 10 * mm))
    story.append(Paragraph(escape(t(f"Commande établie le {date_commande}.", langue)), styles["Italic"]))
    doc.build(story)
    return buf.getvalue()


FICHIER_ENVOI = Path(__file__).parent / "envoi_mail.json"   # secret : ne jamais le partager


def corps_message(date_commande, score, verdict, totaux, avec_pj, langue="fr"):
    """Texte du message. avec_pj : vrai si le PDF est joint automatiquement."""
    score_txt = f"Score : {score:.0f} / 100 - " if score == score else ""
    fin = ("La fiche PDF est en pièce jointe." if avec_pj
           else "La fiche PDF est à joindre à ce message (bouton « Télécharger la fiche »).")
    lignes = [
        "Bonjour,",
        "",
        f"Voici notre commande fruits et légumes du {date_commande}.",
        f"{score_txt}{_sans_emoji(verdict)}",
        f"Total : {int(totaux['cartons'])} cartons, {totaux['cout']:,.2f} € (achat).",
        "",
        fin,
        "",
        "Cordialement",
    ]
    # Ligne par ligne : une phrase déjà exacte (ex. « pièce jointe ») reste intacte.
    return "\n".join(t(ligne, langue) for ligne in lignes)


def lien_email(date_commande, score, verdict, totaux, destinataire="", langue="fr"):
    """Lien « Ouvrir mon e-mail » : sans pièce jointe (un lien mailto ne peut pas joindre un fichier)."""
    sujet = t(f"Commande fruits et légumes du {date_commande}", langue)
    corps = corps_message(date_commande, score, verdict, totaux, avec_pj=False, langue=langue)
    a = quote(destinataire.strip(), safe="@") if destinataire else ""
    return f"mailto:{a}?subject={quote(sujet)}&body={quote(corps)}"


def config_envoi():
    """Lit envoi_mail.json. Renvoie None si le fichier est absent ou incomplet."""
    try:
        c = json.loads(FICHIER_ENVOI.read_text(encoding="utf-8"))
    except Exception:
        return None
    requis = ["serveur", "port", "identifiant", "mot_de_passe", "expediteur"]
    return c if all(str(c.get(k, "")).strip() for k in requis) else None


def envoyer_fiche(destinataire, sujet, corps, pdf, nom_fichier, config=None):
    """Envoie le message avec la fiche PDF en pièce jointe, depuis le compte configuré.
    Lève une exception avec un message clair en cas d'échec."""
    c = config or config_envoi()
    if c is None:
        raise RuntimeError("l'envoi n'est pas configuré (fichier envoi_mail.json absent ou incomplet)")
    msg = EmailMessage()
    msg["From"] = c["expediteur"]
    msg["To"] = destinataire
    msg["Subject"] = sujet
    msg.set_content(corps)
    msg.add_attachment(pdf, maintype="application", subtype="pdf", filename=nom_fichier)
    port = int(c["port"])
    try:
        if port == 465:
            with smtplib.SMTP_SSL(c["serveur"], port, timeout=30) as s:
                s.login(c["identifiant"], c["mot_de_passe"])
                s.send_message(msg)
        else:
            with smtplib.SMTP(c["serveur"], port, timeout=30) as s:
                s.starttls()
                s.login(c["identifiant"], c["mot_de_passe"])
                s.send_message(msg)
    except smtplib.SMTPAuthenticationError:
        raise RuntimeError("le serveur a refusé l'identifiant ou le mot de passe (voir le guide)")
    except (smtplib.SMTPException, OSError) as erreur:
        raise RuntimeError(f"connexion au serveur impossible ({erreur})")
