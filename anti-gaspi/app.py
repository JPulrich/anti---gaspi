"""
Servata Fructus - application anti-gaspi fruits et légumes
Saisie des pertes et dons (cartons ou pièces), comptage du stock, commande finale avec score,
fiche PDF et e-mail, analyses (tableau de bord, alertes, fiche produit, saisons, simulation).

Lancer dans le terminal :
    python -m streamlit run app.py
"""
import json
import re
import unicodedata
import uuid
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

import fiche
import i18n
import logique as lg
from auth import exiger_connexion

# ------------------------------------------------------------------
# Fichiers
# ------------------------------------------------------------------
DOSSIER = Path(__file__).parent
FICHIER_DEFAUT = DOSSIER / "donnees_realistes_fruits_legumes.csv"
FICHIER_SAISIES = DOSSIER / "pertes_saisies.csv"
FICHIER_COMPTAGES = DOSSIER / "stocks_comptes.csv"
FICHIER_SAISONS = DOSSIER / "saisons.csv"
FICHIER_COMMANDE = DOSSIER / "ma_commande.json"
FICHIER_IMPORTE = DOSSIER / "donnees_importees.csv"   # fichier chargé par l'utilisateur
COLONNES_SAISIES = ["id", "date", "heure", "produit", "categorie", "unite", "quantite",
                    "perte_kg", "perte_pieces", "perte_eur", "motif"]
COLONNES_COMPTAGES = ["date", "produit", "stock_kg", "heure"]


# ------------------------------------------------------------------
# Lecture et écriture (sans jamais planter)
# ------------------------------------------------------------------
def lire_csv(chemin, colonnes):
    if chemin.exists():
        try:
            d = pd.read_csv(chemin, dtype={"id": str}, encoding="utf-8-sig")
            for c in colonnes:
                if c not in d.columns:
                    d[c] = None
            return d
        except pd.errors.EmptyDataError:
            pass
        except Exception as erreur:
            st.error(f"Le fichier {chemin.name} n'a pas pu être lu ({erreur}). Il n'a pas été modifié.")
    return pd.DataFrame(columns=colonnes)


def ecrire_fichier(texte, chemin):
    tmp = chemin.with_suffix(chemin.suffix + ".tmp")
    tmp.write_text(texte, encoding="utf-8")
    tmp.replace(chemin)


def ecrire_csv(df, chemin):
    ecrire_fichier(df.to_csv(index=False), chemin)


def lire_saisies():
    return lire_csv(FICHIER_SAISIES, COLONNES_SAISIES)


def lire_comptages():
    d = lire_csv(FICHIER_COMPTAGES, COLONNES_COMPTAGES)
    if not d.empty:
        d["stock_kg"] = pd.to_numeric(d["stock_kg"], errors="coerce")
    return d


def charger_commande(date_iso):
    try:
        d = json.loads(FICHIER_COMMANDE.read_text(encoding="utf-8"))
        if d.get("date") == date_iso:
            return d.get("cartons", {})
    except Exception:
        pass
    return None


def sauver_commande(date_iso, cartons):
    ecrire_fichier(json.dumps({"date": date_iso, "cartons": cartons}, ensure_ascii=False), FICHIER_COMMANDE)


# ------------------------------------------------------------------
# Messages : seulement en cas de mauvaise manipulation (sauf confirmation discrète)
# ------------------------------------------------------------------
def signaler(cle, genre, texte):
    st.session_state[cle] = (genre, texte)


def afficher_message(cle):
    if cle in st.session_state:
        genre, texte = st.session_state.pop(cle)
        if genre == "success":
            st.toast(texte, icon="✅")
        else:
            getattr(st, genre)(texte)


# ------------------------------------------------------------------
# Recherche et saisie
# ------------------------------------------------------------------
def texte_quantite(ligne):
    if ligne["unite"] == "carton":
        return f"{ligne['quantite']:g} carton(s)"
    if ligne["unite"] == "pièce":
        return f"{ligne['quantite']:g} pièce(s)"
    return f"{ligne['quantite']:g} kg"


def choisir(nom, produits):
    st.session_state["produit_choisi"] = nom
    st.session_state["recherche_produit"] = nom
    st.session_state["unite_saisie"] = "Pièces" if produits.at[nom, "unite"] == "pièce" else "Kilos"
    st.session_state["qte_kg"] = 0.0
    st.session_state["qte_pcs"] = 0


def selection_liste(produits):
    nom = st.session_state.get("recherche_produit")
    if nom:
        choisir(nom, produits)
    else:
        st.session_state["produit_choisi"] = None


def annuler_choix():
    st.session_state["produit_choisi"] = None
    st.session_state["recherche_produit"] = None


def ajouter(cle, n):
    st.session_state[cle] = (st.session_state.get(cle, 0) or 0) + n


def enregistrer_perte(nom, info, jour_iso):
    pese = st.session_state.get("unite_saisie", "Kilos") == "Kilos"
    cle = "qte_kg" if pese else "qte_pcs"
    qte = st.session_state.get(cle, 0) or 0
    if qte <= 0:
        signaler("msg_saisie", "error", "Indique d'abord une quantité supérieure à 0.")
        return
    if pese:
        kg = float(qte)
        pieces = kg * info["pcs"] / info["kgc"]
        unite = "kg"
    else:
        pieces = float(qte)
        kg = pieces * info["kgc"] / info["pcs"]
        unite = "pièce"
    motif = st.session_state.get("motif", lg.MOTIFS[0])
    ligne = pd.DataFrame([{
        "id": uuid.uuid4().hex[:8], "date": jour_iso, "heure": datetime.now().strftime("%H:%M"),
        "produit": nom, "categorie": info["categorie"], "unite": unite, "quantite": qte,
        "perte_kg": round(kg, 2), "perte_pieces": round(pieces, 1), "perte_eur": round(kg * info["pa"], 2),
        "motif": motif,
    }])
    actuelles = lire_saisies()
    ecrire_csv(pd.concat([actuelles, ligne], ignore_index=True) if not actuelles.empty else ligne, FICHIER_SAISIES)
    signaler("msg_saisie", "success", f"{nom} enregistré.")
    st.session_state["produit_choisi"] = None
    st.session_state["recherche_produit"] = None
    st.session_state[cle] = 0.0 if pese else 0


def supprimer_saisie(correspondance):
    identifiant = correspondance.get(st.session_state.get("a_supprimer"))
    if not identifiant:
        signaler("msg_saisie", "error", "Choisis d'abord la ligne à supprimer.")
    else:
        saisies = lire_saisies()
        ecrire_csv(saisies[saisies["id"] != identifiant], FICHIER_SAISIES)
        signaler("msg_saisie", "success", "Saisie supprimée.")
    st.session_state["a_supprimer"] = None


# ------------------------------------------------------------------
# Onglet 1 : saisie des pertes et dons
# ------------------------------------------------------------------
def page_saisie(produits, ventes):
    aujourdhui = date.today()
    jour = st.date_input("Date", value=aujourdhui, max_value=aujourdhui, format="DD/MM/YYYY", key="date_saisie")
    if jour != aujourdhui:
        st.info(f"Tu saisis les pertes du {jour:%d/%m/%Y}, et non d'aujourd'hui.")
    afficher_message("msg_saisie")

    saisies = lire_saisies()
    du_jour = saisies[saisies["date"] == jour.isoformat()] if not saisies.empty else saisies
    type_jour = du_jour["motif"].map(lg.TYPE_PAR_MOTIF).fillna("abimee") if not du_jour.empty else pd.Series(dtype=str)

    st.subheader(f"Pertes et dons du {jour:%d/%m/%Y}")
    if du_jour.empty:
        st.caption("Rien d'enregistré pour ce jour.")
    else:
        pertes = du_jour[type_jour != "don"]
        dons = du_jour[type_jour == "don"]
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Pertes", f"{pertes['perte_eur'].sum():,.2f} €")
        m2.metric("Kilos perdus", f"{pertes['perte_kg'].sum():,.1f} kg")
        m3.metric("Pièces perdues", f"{pertes['perte_pieces'].sum():,.0f}")
        m4.metric("Dons", f"{dons['perte_kg'].sum():,.1f} kg")
        st.dataframe(du_jour.assign(Quantité=du_jour.apply(texte_quantite, axis=1))[
            ["heure", "produit", "Quantité", "motif"]].rename(
            columns={"heure": "Heure", "produit": "Produit", "motif": "Motif"}), hide_index=True, width="stretch")
        correspondance = {f"{i}. {r['heure']} · {r['produit']} · {texte_quantite(r)}": r["id"]
                          for i, (_, r) in enumerate(du_jour.iterrows(), start=1)}
        c1, c2 = st.columns([3, 1])
        c1.selectbox("Supprimer une saisie", list(correspondance), index=None,
                     placeholder="Choisir la ligne", key="a_supprimer")
        c2.write("")
        c2.button("Supprimer", on_click=supprimer_saisie, args=(correspondance,), width="stretch")

    st.divider()
    recents = du_jour["produit"].drop_duplicates().tail(6).tolist()[::-1] if not du_jour.empty else []
    if recents and st.session_state.get("produit_choisi") is None:
        st.caption("Produits déjà saisis aujourd'hui :")
        for colonne, nom in zip(st.columns(len(recents)), recents):
            colonne.button(nom, key=f"rac_{nom}", on_click=choisir, args=(nom, produits), width="stretch")

    st.selectbox("Produit", list(produits.index), index=None, placeholder="Tape les premières lettres…",
                 key="recherche_produit", on_change=selection_liste, args=(produits,))
    choisi = st.session_state.get("produit_choisi")
    if choisi is None:
        st.caption("La liste se filtre pendant que tu tapes. Choisis un produit pour saisir sa perte.")
        return

    ligne_p = produits.loc[choisi]
    info = {"unite": ligne_p["unite"], "kgc": float(ligne_p["kgc"]), "pcs": float(ligne_p["pcs"]),
            "pa": float(ligne_p["pa"]), "categorie": ligne_p["categorie"]}
    st.markdown(f"### {choisi}")
    unite_choisie = st.radio("Saisir en", ["Kilos", "Pièces"], horizontal=True, key="unite_saisie")
    pese = unite_choisie == "Kilos"
    cle = "qte_kg" if pese else "qte_pcs"
    st.session_state.setdefault(cle, 0.0 if pese else 0)
    if pese:
        st.number_input("Quantité (kg)", min_value=0.0, step=0.1, format="%.1f", key=cle)
        pas = [0.5, 1, 5]
    else:
        st.number_input("Nombre de pièces", min_value=0, step=1, key=cle)
        pas = [1, 5, 10]
    for colonne, n in zip(st.columns(len(pas)), pas):
        colonne.button(f"+ {n:g}", key=f"plus_{n}_{unite_choisie}", on_click=ajouter, args=(cle, n),
                       width="stretch")
    st.selectbox("Motif", lg.MOTIFS, key="motif")

    qte = st.session_state.get(cle, 0) or 0
    kg = qte if pese else qte * info["kgc"] / info["pcs"]
    pieces = qte * info["pcs"] / info["kgc"] if pese else qte
    if qte > 0:
        st.caption(f"Équivalent : {kg:.1f} kg, {pieces:.0f} pièce(s), {kg / info['kgc']:.2f} carton(s), "
                   f"{kg * info['pa']:.2f} € au prix d'achat")
    habituel = float(ventes[choisi].tail(14).mean()) if choisi in ventes.columns else 0.0
    if qte > 0 and kg > max(3 * habituel, 5):
        st.warning(f"Quantité inhabituelle : {kg:.1f} kg, alors que {choisi} se vend environ "
                   f"{habituel:.1f} kg par jour. Vérifie avant d'enregistrer.")
    b1, b2 = st.columns(2)
    b1.button("Enregistrer", type="primary", on_click=enregistrer_perte,
              args=(choisi, info, jour.isoformat()), width="stretch")
    b2.button("Changer de produit", on_click=annuler_choix, width="stretch")


# ------------------------------------------------------------------
# Onglet 2 : comptage du stock
# ------------------------------------------------------------------
def page_comptage_mixte(produits, stock_dep, jour):
    """Comptage en cartons ET pièces. Une case vide = produit non compté : il n'est pas modifié."""
    kgc = produits["kgc"].astype(float)
    pcs = produits["pcs"].astype(float).replace(0, np.nan)
    kg_piece = kgc / pcs
    attendu = stock_dep.reindex(produits.index).fillna(0) / kgc

    comptages = lire_comptages()
    deja = comptages[comptages["date"] == jour.isoformat()] if not comptages.empty else comptages
    valeurs = dict(zip(deja["produit"], deja["stock_kg"])) if not deja.empty else {}
    cartons, pieces_lues = [], []
    for p in produits.index:
        kg = valeurs.get(p)
        if kg is None or pd.isna(kg):
            cartons.append(np.nan)
            pieces_lues.append(np.nan)
            continue
        c = int(kg // kgc[p])
        reste = kg - c * kgc[p]
        cartons.append(float(c))
        pieces_lues.append(float(round(reste / kg_piece[p])) if pd.notna(kg_piece[p]) else 0.0)

    base = pd.DataFrame({
        "Produit": produits.index,
        "Stock attendu (cartons)": attendu.round(1).values,
        "Cartons comptés": cartons,
        "Pièces comptées": pieces_lues,
    })
    st.caption("Remplis les cartons et les pièces. Laisse vide ce que tu ne peux pas compter : il ne sera pas modifié.")
    edite = st.data_editor(
        base, hide_index=True, width="stretch", key=f"comptage_{jour.isoformat()}_mixte",
        disabled=["Produit", "Stock attendu (cartons)"],
        column_config={
            "Cartons comptés": st.column_config.NumberColumn(min_value=0, step=1, format="%d"),
            "Pièces comptées": st.column_config.NumberColumn(min_value=0, step=1, format="%d"),
        },
    )
    if st.button("Enregistrer le comptage", type="primary"):
        saisis = edite[edite["Cartons comptés"].notna() | edite["Pièces comptées"].notna()]
        if saisis.empty:
            signaler("msg_comptage", "error", "Rien à enregistrer : saisis au moins un produit compté.")
        else:
            prod = saisis["Produit"].values
            c = saisis["Cartons comptés"].fillna(0).astype(float).values
            pc = saisis["Pièces comptées"].fillna(0).astype(float).values
            kg = c * kgc.reindex(prod).values + pc * kg_piece.reindex(prod).fillna(0).values
            nouveaux = pd.DataFrame({
                "date": jour.isoformat(), "produit": prod,
                "stock_kg": kg, "heure": datetime.now().strftime("%H:%M"),
            })
            autres = comptages[comptages["date"] != jour.isoformat()] if not comptages.empty else comptages
            ecrire_csv(pd.concat([autres, nouveaux], ignore_index=True), FICHIER_COMPTAGES)
            signaler("msg_comptage", "success", f"{len(nouveaux)} produit(s) comptés.")
            st.rerun()


def page_comptage(produits, stock_dep):
    jour = st.date_input("Date du comptage", value=date.today(), max_value=date.today(),
                         format="DD/MM/YYYY", key="date_comptage")
    afficher_message("msg_comptage")
    unite = st.radio("Compter en", ["Cartons et pièces", "Cartons", "Kilos", "Pièces"], horizontal=True, key="unite_comptage")
    if unite == "Cartons et pièces":
        return page_comptage_mixte(produits, stock_dep, jour)
    kgc = produits["kgc"]
    pcs = produits["pcs"]
    if unite == "Cartons":
        facteur, libelle = kgc, "cartons"          # 1 unité = 1 carton (kgc kg)
    elif unite == "Kilos":
        facteur, libelle = pd.Series(1.0, index=produits.index), "kg"
    else:
        facteur, libelle = kgc / pcs, "pièces"     # 1 unité = 1 pièce

    comptages = lire_comptages()
    deja = comptages[comptages["date"] == jour.isoformat()] if not comptages.empty else comptages
    valeurs = dict(zip(deja["produit"], deja["stock_kg"])) if not deja.empty else {}
    attendu = stock_dep.reindex(produits.index).fillna(0) / facteur

    col_att, col_cpt = f"Stock attendu ({libelle})", f"Stock compté ({libelle})"
    base = pd.DataFrame({
        "Produit": produits.index,
        col_att: attendu.round(1).values,
        col_cpt: [valeurs[p] / facteur[p] if p in valeurs else np.nan for p in produits.index],
    })
    edite = st.data_editor(
        base, hide_index=True, width="stretch", key=f"comptage_{jour.isoformat()}_{unite}",
        disabled=["Produit", col_att],
        column_config={col_cpt: st.column_config.NumberColumn(min_value=0.0, step=0.5, format="%.1f")},
    )
    if st.button("Enregistrer le comptage", type="primary"):
        saisis = edite.dropna(subset=[col_cpt])
        if saisis.empty:
            signaler("msg_comptage", "error", "Rien à enregistrer : saisis au moins un stock compté.")
        else:
            kg = saisis[col_cpt].astype(float).values * facteur.reindex(saisis["Produit"]).values
            nouveaux = pd.DataFrame({
                "date": jour.isoformat(), "produit": saisis["Produit"].values,
                "stock_kg": kg, "heure": datetime.now().strftime("%H:%M"),
            })
            autres = comptages[comptages["date"] != jour.isoformat()] if not comptages.empty else comptages
            ecrire_csv(pd.concat([autres, nouveaux], ignore_index=True), FICHIER_COMPTAGES)
            signaler("msg_comptage", "success", f"{len(nouveaux)} produit(s) comptés.")
            st.rerun()


# ------------------------------------------------------------------
# Onglet 3 : ma commande finale, score, fiche, e-mail
# ------------------------------------------------------------------
def adresse_valide(texte):
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", texte.strip()))


def page_commande(a, demain, echantillons, taux_perte):
    st.caption(f"Commande pour le {demain:%d/%m/%Y} ({lg.JOURS[demain.dayofweek]})")
    version = st.session_state.get("version_editeur", 0)
    enregistree = charger_commande(demain.isoformat())
    conseil = a["cartons"].astype(int)
    depart = [int(enregistree.get(p, conseil[p])) if enregistree else int(conseil[p]) for p in a.index]

    if st.button("Remettre la recommandation"):
        if FICHIER_COMMANDE.exists():
            FICHIER_COMMANDE.unlink()
        st.session_state["version_editeur"] = version + 1
        st.rerun()

    base = pd.DataFrame({
        "Produit": a.index,
        "Catégorie": a["categorie"].values,
        "Saison": a["saison"].values,
        "Stock (cartons)": (a["stock_kg"] / a["kgc"]).round(1).values,
        "Prévision demain (cartons)": (a["prev"] / a["kgc"]).round(1).values,
        "Conseil (cartons)": conseil.values,
        "Ta commande (cartons)": depart,
    })
    edite = st.data_editor(
        base, hide_index=True, width="stretch", key=f"editeur_commande_{version}",
        disabled=["Produit", "Catégorie", "Saison", "Stock (cartons)", "Prévision demain (cartons)", "Conseil (cartons)"],
        column_config={"Ta commande (cartons)": st.column_config.NumberColumn(min_value=0, step=1, format="%d",
                                                                             required=True)},
    )
    cartons_toi = edite.set_index("Produit")["Ta commande (cartons)"].reindex(a.index).fillna(0).astype(int)

    reference = enregistree if enregistree else {p: int(conseil[p]) for p in a.index}
    if {p: int(cartons_toi[p]) for p in a.index} != {p: int(reference.get(p, conseil[p])) for p in a.index}:
        sauver_commande(demain.isoformat(), {p: int(cartons_toi[p]) for p in a.index})

    table = pd.DataFrame(index=a.index)
    table["stock_kg"] = a["stock_kg"]
    table["kgc"] = a["kgc"]
    table["prev"] = a["prev"]
    table["pv"] = a["pv"]
    table["pa"] = a["pa"]
    table["cartons"] = cartons_toi
    table["conseil"] = conseil
    tendance = a["ratio_saison"]
    resultats, remarques = [], []
    for p, r in table.iterrows():
        d = lg.score_produit(echantillons.get(p), r["stock_kg"], int(r["cartons"]), r["kgc"], r["prev"],
                             int(r["conseil"]), tendance.get(p), float(taux_perte.get(p, 0.0)))
        resultats.append({"produit": p, "score": d["score"], "stock": d["stock"],
                          "saison": d["saison"], "pertes": d["pertes"]})
        if d["raisons"] and (r["cartons"] > 0 or d["stock"] < 60):
            remarques.extend(f"{p} : {raison}" for raison in d["raisons"])
    details = pd.DataFrame(resultats).set_index("produit")
    poids = table["prev"].clip(lower=0) * table["pv"]
    glob = lg.score_commande(details, poids)
    message, niveau = lg.verdict_commande(glob["score"])

    for p, r in table[(table["cartons"] - table["conseil"]).abs() >= 2].iterrows():
        remarques.append(f"{p} : tu commandes {int(r['cartons'])} carton(s), la recommandation est de {int(r['conseil'])}")

    totaux = {"cartons": int(cartons_toi.sum()), "kg": float((cartons_toi * table["kgc"]).sum()),
              "cout": float((cartons_toi * table["kgc"] * table["pa"]).sum())}

    if totaux["cartons"] == 0:
        st.warning("Aucun carton commandé.")
    if not np.isnan(glob["score"]):
        st.metric("Score de ta commande", f"{glob['score']:.0f} / 100")
    if niveau == "success":
        st.success(message)
    elif niveau == "warning":
        st.warning(message)
    elif niveau == "error":
        st.error(message)
    else:
        st.info(message)
    if remarques:
        st.warning("Points à vérifier :\n\n" + "\n".join(f"- {t}" for t in remarques[:8])
                   + (f"\n\n… et {len(remarques) - 8} autre(s), voir la fiche PDF." if len(remarques) > 8 else ""))

    commande = pd.DataFrame({
        "produit": a.index, "categorie": a["categorie"].values, "saison": a["saison"].values,
        "cartons": cartons_toi.values, "kg": (cartons_toi * table["kgc"]).round(1).values,
        "cout": (cartons_toi * table["kgc"] * table["pa"]).round(2).values,
    })
    commande = commande[commande["cartons"] > 0].sort_values(["categorie", "produit"])
    if not commande.empty:
        st.divider()
        date_txt = f"{demain:%d/%m/%Y}"
        langue = i18n.langue_courante()
        pdf = fiche.fiche_pdf(commande, date_txt, glob["score"], message, remarques[:25], totaux, langue=langue)
        email = st.text_input("Adresse e-mail du destinataire", key="email_dest", placeholder="nom@exemple.fr")
        email_ok = bool(email.strip()) and adresse_valide(email)
        if email.strip() and not email_ok:
            st.warning("Cette adresse e-mail ne semble pas correcte.")
        nom_pdf = f"commande_{demain:%Y-%m-%d}.pdf"
        sujet = i18n.t(f"Commande fruits et légumes du {date_txt}", langue)
        config = fiche.config_envoi()
        c1, c2 = st.columns(2)
        c1.download_button("Télécharger la fiche (PDF)", pdf, file_name=nom_pdf,
                           mime="application/pdf", width="stretch")
        if config is not None:
            if c2.button("Envoyer la commande avec le PDF", type="primary", disabled=not email_ok,
                         width="stretch", key="envoyer_commande"):
                corps = fiche.corps_message(date_txt, glob["score"], message, totaux, avec_pj=True, langue=langue)
                try:
                    fiche.envoyer_fiche(email.strip(), sujet, corps, pdf, nom_pdf, config)
                    st.toast(i18n.t(f"Commande envoyée à {email.strip()} avec la fiche PDF.", langue), icon="✅")
                except RuntimeError as erreur:
                    st.error(f"Le message n'a pas pu être envoyé : {erreur}.")
            if not email_ok:
                st.caption("Tape une adresse e-mail valide pour activer l'envoi.")
        else:
            c2.link_button("Ouvrir mon e-mail (sans PDF)", fiche.lien_email(
                date_txt, glob["score"], message, totaux, email.strip() if email_ok else "", langue=langue),
                width="stretch")
            st.info("Pour que l'appli envoie le PDF joint toute seule, crée le fichier envoi_mail.json "
                    "(voir la section « Envoi par e-mail » du guide). Sans lui, le message part sans PDF.")


# ------------------------------------------------------------------
# Onglet 4 : analyses
# ------------------------------------------------------------------
def page_tableau_de_bord(df, a, demain, comptages, non_rattachees):
    df = df.assign(perte_cartons=df["perte_kg"] / df["kg_par_carton"],
                   dons_cartons=df["dons_kg"] / df["kg_par_carton"],
                   stock_cartons=df["stock_cloture_kg"] / df["kg_par_carton"])
    c_a, c_b = st.columns(2)
    periode = c_a.selectbox("Période", ["7 derniers jours", "30 derniers jours", "Toute la période"], index=1)
    mesure = c_b.radio("Mesurer les pertes en", ["Euros (€)", "Cartons", "Pièces"], horizontal=True)
    col = {"Euros (€)": "perte_eur", "Cartons": "perte_cartons", "Pièces": "perte_pieces"}[mesure]
    nb = {"7 derniers jours": 7, "30 derniers jours": 30}.get(periode)
    dates = sorted(df["date"].unique())
    d = df[df["date"].isin(dates[-nb:])] if nb else df

    par_jour = d.groupby("date").agg(
        perte_eur=("perte_eur", "sum"), perte_kg=("perte_kg", "sum"), perte_pieces=("perte_pieces", "sum"),
        perte_cartons=("perte_cartons", "sum"), dons=("dons_cartons", "sum"),
        recu=("commande_recue_kg", "sum"), stock=("stock_cartons", "sum"), ruptures=("rupture", "sum"),
    )
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Perte moyenne / jour", f"{par_jour['perte_eur'].mean():,.0f} €")
    k2.metric("Cartons perdus", f"{par_jour['perte_cartons'].sum():,.0f}")
    k3.metric("Dons (cartons)", f"{par_jour['dons'].sum():,.0f}")
    k4.metric("Taux de perte (kg)", f"{par_jour['perte_kg'].sum() / par_jour['recu'].sum():.1%}")
    k5.metric("Ruptures (produit-jours)", f"{par_jour['ruptures'].sum():,.0f}")
    if not non_rattachees.empty:
        st.warning(f"{len(non_rattachees)} saisie(s) ne correspondent à aucune date du fichier. "
                   "Importe un fichier plus récent pour les voir ici.")

    st.subheader("Ventes de chaque jour, comparées au même jour de l'an dernier")
    ventes_jour = df.groupby("date")["ventes_kg"].sum()
    ventes_an = ventes_jour.reindex(ventes_jour.index - pd.Timedelta(days=364))
    ventes_an.index = ventes_jour.index  # même jour de la semaine : 364 jours avant
    comp = pd.DataFrame({"Ventes cette année (kg)": ventes_jour, "Même jour l'an dernier (kg)": ventes_an})
    comp = comp[comp.index.isin(d["date"].unique())].dropna()
    if comp.empty:
        st.info("Pas assez d'historique : il faut des ventes de l'an dernier à la même date.")
    else:
        cur, ly = comp.iloc[:, 0], comp.iloc[:, 1]
        st.metric("Évolution des ventes sur la période", f"{cur.sum() / ly.sum() - 1:+.1%}",
                  help="Même jour de la semaine (364 jours avant). + = plus de ventes que l'an dernier.")
        tab = comp.copy()
        tab["Évolution (%)"] = ((cur / ly - 1) * 100).round(1)
        tab = tab.sort_index(ascending=False)
        tab.index = tab.index.strftime("%d/%m/%Y")
        st.dataframe(tab, width="stretch", column_config={
            "Ventes cette année (kg)": st.column_config.NumberColumn(format="%.0f"),
            "Même jour l'an dernier (kg)": st.column_config.NumberColumn(format="%.0f"),
            "Évolution (%)": st.column_config.NumberColumn(format="%+.1f %%")})
        st.line_chart(comp.sort_index())


    ecarts = lg.ecarts_comptage(df, comptages)
    if not ecarts.empty and ecarts["signale"].any():
        st.subheader("Écarts de comptage (casse, vol ou erreur de saisie ?)")
        s = ecarts[ecarts["signale"]]
        k = s["produit"].map(a["kgc"])
        st.dataframe(pd.DataFrame({
            "Date": s["date"].dt.strftime("%d/%m/%Y"), "Produit": s["produit"],
            "Théorique (cartons)": (s["stock_theorique_kg"] / k).round(1),
            "Compté (cartons)": (s["stock_compte_kg"] / k).round(1),
            "Écart (cartons)": (s["ecart_kg"] / k).round(1)}), hide_index=True, width="stretch")

    g0, g1 = st.columns(2)
    with g0:
        st.subheader(f"Pertes par jour ({mesure})")
        st.line_chart(par_jour[col])
    with g1:
        st.subheader("Stock total en fin de journée (cartons)")
        st.line_chart(par_jour["stock"])
    g2, g3 = st.columns(2)
    with g2:
        st.subheader(f"15 produits qui perdent le plus ({mesure})")
        st.bar_chart(d.groupby("produit")[col].sum().nlargest(15))
    with g3:
        st.subheader(f"Pertes par jour de la semaine ({mesure} / jour)")
        pj = par_jour[[col]].reset_index()
        pj["jour"] = pj["date"].dt.dayofweek.map(lambda i: f"{i + 1}-{lg.JOURS[i]}")
        st.bar_chart(pj.groupby("jour")[col].mean())


def alertes(a, df):
    groupes = {"Saisons : ce que l'an dernier nous apprend": [],
               "Ruptures récentes": [], "Produits qui ne sortent pas ou en baisse": [],
               "Surstock": [], "Pertes élevées (14 derniers jours)": []}
    saison_lignes = []
    for produit, r in a.iterrows():
        if pd.notna(r["ratio_saison"]) and r["ly_courant"] > 0.3:
            if r["ratio_saison"] >= 1.3:
                saison_lignes.append((r["ratio_saison"], f"**{produit}** ({r['saison']}) : l'an dernier, les ventes ont monté de "
                                      f"{r['ratio_saison'] - 1:+.0%} sur les 4 semaines suivantes. Prévois des cartons en plus."))
            elif r["ratio_saison"] <= 0.7:
                saison_lignes.append((1 / r["ratio_saison"], f"**{produit}** ({r['saison']}) : l'an dernier, les ventes ont baissé de "
                                      f"{1 - r['ratio_saison']:.0%} sur les 4 semaines suivantes. Réduis tes commandes."))
        if r["etat"] == lg.ETAT_RUPTURE:
            groupes["Ruptures récentes"].append(f"**{produit}** : {r['ruptures_14j']:.0f} jour(s) de rupture sur les 14 derniers jours. "
                                                f"Stock actuel {r['stock_kg'] / r['kgc']:.1f} carton(s), ventes prévues {r['prev'] / r['kgc']:.1f} carton(s).")
        elif r["etat"] == lg.ETAT_LENT:
            groupes["Produits qui ne sortent pas ou en baisse"].append(
                f"**{produit}** : ventes en baisse de {1 - r['v14'] / r['v14_avant']:.0%} par rapport aux 2 semaines d'avant "
                f"({r['v14'] / r['kgc']:.2f} carton(s)/jour). Stock actuel : {r['couv']:.1f} jour(s) de ventes.")
        elif r["etat"] == lg.ETAT_SURSTOCK:
            groupes["Surstock"].append(f"**{produit}** : {r['couv']:.1f} jours de stock, durée de vie {r['vie']:.0f} jours.")
    groupes["Saisons : ce que l'an dernier nous apprend"] = [t for _, t in sorted(saison_lignes, key=lambda x: -x[0])]
    fin14 = df["date"].max() - pd.Timedelta(days=13)
    recent = df[df["date"] >= fin14].groupby("produit").agg(
        perte=("perte_kg", "sum"), recu=("commande_recue_kg", "sum"), pieces=("perte_pieces", "sum"))
    for produit, r in recent[recent["recu"] > 0].iterrows():
        taux = r["perte"] / r["recu"]
        if taux > 0.12 and r["perte"] > 2:
            groupes["Pertes élevées (14 derniers jours)"].append(
                f"**{produit}** : {taux:.0%} des quantités reçues perdues sur 14 jours "
                f"({r['perte'] / a.at[produit, 'kgc']:.1f} carton(s), {r['pieces']:.0f} pièces).")
    return groupes


def page_commande_conseillee(a, demain, df):
    st.subheader(f"Recommandation pour le {demain:%d/%m/%Y} ({lg.JOURS[demain.dayofweek]})")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Cartons conseillés", f"{a['cartons'].sum():,.0f}")
    k2.metric("Cartons habituels", f"{a['habituel'].sum():,.0f}")
    k3.metric("Coût estimé", f"{a['cout'].sum():,.0f} €")
    k4.metric("Valeur du stock de départ", f"{(a['stock_kg'] * a['pa']).sum():,.0f} €")

    f1, f2 = st.columns([1, 2])
    seulement = f1.checkbox("Seulement les produits à commander", value=True)
    etats_choisis = f2.multiselect("État du stock", lg.ETATS, default=lg.ETATS)
    k = a["kgc"]
    table = pd.DataFrame({
        "État": a["etat"], "Saison": a["saison"],
        "Stock (cartons)": a["stock_kg"] / k, "Prévision demain (cartons)": a["prev"] / k,
        "Réf. an dernier (cartons)": a["prev_ly"] / k,
        "À commander (cartons)": a["cartons"], "Habituel (cartons)": a["habituel"],
        "Coût (€)": a["cout"], "Jours de stock": a["couv"],
    })
    table = table[table["État"].isin(etats_choisis)]
    if seulement:
        table = table[table["À commander (cartons)"] > 0]
    table = table.sort_values("À commander (cartons)", ascending=False).round(1)
    st.dataframe(table, width="stretch")
    st.download_button("Télécharger la recommandation (CSV)", table.to_csv().encode("utf-8-sig"),
                       file_name=f"recommandation_{demain:%Y-%m-%d}.csv", mime="text/csv")

    st.subheader("Alertes")
    groupes = alertes(a, df)
    if sum(len(v) for v in groupes.values()) == 0:
        st.success("Aucune alerte.")
    for titre, lignes in groupes.items():
        if lignes:
            with st.expander(f"{titre} ({len(lignes)})", expanded=titre.startswith("Saisons")):
                for texte in lignes[:10]:
                    st.write("• " + texte)
                if len(lignes) > 10:
                    st.caption(f"… et {len(lignes) - 10} autre(s).")


def page_fiche_produit(a, df, ventes, params):
    nom = st.selectbox("Produit (tape pour chercher)", list(a.index), index=None,
                       placeholder="Ex : banane, tomate, fraise…", key="fiche_produit")
    if nom is None:
        st.info("Choisis un produit pour voir son stock, ses ventes, la saison, l'an dernier et la recommandation.")
        return
    r = a.loc[nom]
    kgc = r["kgc"]
    def en_cartons(kg):
        return kg / kgc
    st.markdown(f"### {nom}")
    st.caption(f"{r['categorie']} · carton de {r['pcs']:.0f} pièces · durée de vie {r['vie']:.0f} jours · "
               f"{r['saison']} · {r['etat']}")
    stock_c = en_cartons(r["stock_kg"])
    stock_pcs = r["stock_kg"] * r["pcs"] / kgc
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Stock de départ", f"{stock_c:.1f} carton(s)", f"{stock_pcs:.0f} pièces", delta_color="off")
    m2.metric("Ventes / jour (7 j)", f"{en_cartons(r['v7']):.2f} carton(s)")
    m3.metric("Jours de stock", f"{r['couv']:.1f}")
    m4.metric("Prévision demain", f"{en_cartons(r['prev']):.2f} carton(s)")
    m5.metric("Cartons conseillés", f"{r['cartons']:.0f}")

    st.markdown("#### Pourquoi cette recommandation ?")
    lignes = [f"Ventes de ce jour de la semaine sur les {params['nb_semaines']} dernières semaines : "
              f"**{en_cartons(r['prev_recent']):.2f} carton(s)**."]
    if params["poids_an"] > 0 and pd.notna(r["prev_ly"]):
        lignes.append(f"Même période l'an dernier, ajustée à la tendance (×{r['croiss']:.2f}) : "
                      f"**{en_cartons(r['prev_ly']):.2f} carton(s)**.")
    lignes.append(f"Prévision retenue : **{en_cartons(r['prev']):.2f} carton(s)**.")
    lignes.append(f"On vise **{r['cible_j']:.1f} jour(s)** de stock avec {params['marge']:.0%} de marge "
                  f"(dont {params['delai']} jour(s) de délai de livraison) : "
                  f"**{en_cartons(r['cible_kg']):.2f} carton(s)**.")
    lignes.append(f"Stock de départ **{stock_c:.1f} carton(s)** : il manque "
                  f"**{max(0.0, en_cartons(r['besoin_kg'])):.1f} carton(s)**, soit "
                  f"**{r['cartons']:.0f} carton(s)** de {r['pcs']:.0f} pièces.")
    for ligne in lignes:
        st.write("• " + ligne)
    if pd.notna(r["ratio_saison"]) and r["ly_courant"] > 0.3 and abs(r["ratio_saison"] - 1) >= 0.2:
        st.info(f"Saison : l'an dernier, les ventes ont évolué de {r['ratio_saison'] - 1:+.0%} sur les 4 semaines qui suivent cette date.")

    st.markdown("#### Ventes des 12 dernières semaines (cartons / semaine)")
    serie = ventes[nom]
    n = (len(serie.tail(84)) // 7) * 7
    rec = serie.tail(n)
    sem = np.arange(n) // 7
    sem_rec = pd.Series(rec.to_numpy()).groupby(sem).sum() / kgc
    sem_ly = pd.Series(serie.reindex(rec.index - pd.Timedelta(days=364)).to_numpy()).groupby(sem).sum(min_count=1) / kgc
    st.line_chart(pd.DataFrame({"Cette année": sem_rec.to_numpy(), "Même période l'an dernier": sem_ly.to_numpy()},
                               index=range(1 - n // 7, 1)))
    st.caption("Axe horizontal : 0 = la semaine qui vient de finir, -1 = la semaine d'avant, etc.")

    h = df[df["produit"] == nom].tail(30)
    p1, p2, p3, p4 = st.columns(4)
    p1.metric("Pertes (30 jours)", f"{h['perte_eur'].sum():,.0f} €")
    p2.metric("Cartons perdus (30 j)", f"{h['perte_kg'].sum() / kgc:,.1f}")
    p3.metric("Dons (30 jours)", f"{h['dons_kg'].sum() / kgc:,.1f} carton(s)")
    p4.metric("Jours de rupture (30 j)", f"{h['rupture'].sum():,.0f}")
    st.markdown("#### 10 derniers jours")
    h10 = h.tail(10).assign(ventes_c=h["ventes_kg"] / kgc, pertes_c=h["perte_kg"] / kgc,
                            stock_c=h["stock_cloture_kg"] / kgc)
    st.dataframe(h10[["date", "cartons_commandes", "ventes_c", "pertes_c", "perte_pieces", "stock_c", "rupture"]]
                 .rename(columns={"date": "Date", "cartons_commandes": "Cartons commandés",
                                  "ventes_c": "Ventes (cartons)", "pertes_c": "Pertes (cartons)",
                                  "perte_pieces": "Pertes (pièces)", "stock_c": "Stock du soir (cartons)",
                                  "rupture": "Rupture"}),
                 hide_index=True, width="stretch")


def page_saisons(a, demain, saisons):
    st.subheader(f"Saisons autour du {demain:%d/%m/%Y}")
    colonnes = st.columns(4)
    for colonne, titre in zip(colonnes, [lg.SAISON_DEBUT, lg.SAISON_OK, lg.SAISON_FIN, lg.SAISON_HORS]):
        noms = sorted(a.index[a["saison"] == titre])
        colonne.markdown(f"**{titre}** ({len(noms)})")
        colonne.write("\n".join(f"- {n}" for n in noms) if noms else "—")
    st.caption("Début / fin de saison = la saison commence ou se termine dans les 30 prochains jours. "
               "Les mois viennent de saisons.csv, modifiable.")

    st.subheader("Ce que l'an dernier annonce pour les 4 prochaines semaines")
    tend = a[(a["ly_courant"] > 0.3) & a["ratio_saison"].notna()].copy()
    tend["variation"] = (tend["ratio_saison"] - 1) * 100
    tend = tend.reindex(tend["variation"].abs().sort_values(ascending=False).index).head(20)
    st.dataframe(
        pd.DataFrame({"Saison": tend["saison"],
                      "4 dernières semaines, an dernier (cartons/jour)": tend["ly_courant"] / tend["kgc"],
                      "4 semaines suivantes, an dernier (cartons/jour)": tend["ly_suivant"] / tend["kgc"],
                      "Variation attendue": tend["variation"]}).round(2),
        width="stretch",
        column_config={"Variation attendue": st.column_config.NumberColumn(format="%+.0f %%")})

    st.subheader("Calendrier des saisons")
    mois_actuel = demain.month
    calendrier = pd.DataFrame(
        {(f"▶ {lg.MOIS[m - 1]}" if m == mois_actuel else lg.MOIS[m - 1]): ["●" if m in saisons.get(p, set()) else "" for p in a.index]
         for m in range(1, 13)}, index=a.index)
    calendrier.insert(0, "Catégorie", a["categorie"])
    st.dataframe(calendrier.sort_values(["Catégorie"]), width="stretch", height=420)


@st.cache_data(show_spinner=False)
def simuler_cache(df, nb_jours, params_items):
    return lg.simuler(df, nb_jours, dict(params_items))


def page_simulation(df, params):
    nb_jours = st.slider("Nombre de jours simulés", 7, 60, 30)
    simul, reel = simuler_cache(df, nb_jours, tuple(sorted(params.items())))

    kgc_map = df.groupby("produit")["kg_par_carton"].last()
    perte_reelle = reel["perte_eur"].sum()
    perte_simulee = simul["perte_eur"].sum()
    manque = simul["manque_a_gagner_eur"].sum()
    economie_nette = perte_reelle - perte_simulee - manque
    s1, s2, s3, s4 = st.columns(4)
    s1.metric("Pertes réelles", f"{perte_reelle:,.0f} €")
    s2.metric("Pertes avec l'appli", f"{perte_simulee:,.0f} €", f"{perte_simulee - perte_reelle:,.0f} €", delta_color="inverse")
    s3.metric("Ventes manquées (marge)", f"{manque:,.0f} €")
    s4.metric("Économie nette", f"{economie_nette:,.0f} €")
    st.dataframe(pd.DataFrame({
        "Pertes (€)": [perte_reelle, perte_simulee],
        "Cartons perdus": [(reel["perte_kg"] / reel["produit"].map(kgc_map)).sum(),
                           (simul["perte_kg"] / simul["produit"].map(kgc_map)).sum()],
        "Pertes (pièces)": [reel["perte_pieces"].sum(), simul["perte_pieces"].sum()],
        "Cartons commandés": [reel["cartons_commandes"].sum(), simul["cartons"].sum()],
        "Jours de rupture": [reel["rupture"].sum(), simul["rupture"].sum()],
    }, index=["Commandes actuelles", "Avec l'appli"]).round(0), width="stretch")
    st.line_chart(pd.DataFrame({
        "Pertes réelles (€)": reel.groupby("date")["perte_eur"].sum(),
        "Pertes avec l'appli (€)": simul.groupby("date")["perte_eur"].sum(),
    }))
    st.caption("Limites : les ventes du fichier sont plafonnées par le stock disponible. "
               "Sur des données simulées, ce résultat ne prouve rien. L'économie nette = pertes évitées - marge perdue.")


# ------------------------------------------------------------------
# Programme principal
# ------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def lire_donnees(chemin, version):
    """Lit le fichier de ventes ; « version » (date de modification) force la relecture après un import."""
    return pd.read_csv(chemin, encoding="utf-8-sig")


def supprimer_import():
    if FICHIER_IMPORTE.exists():
        FICHIER_IMPORTE.unlink()
    st.session_state["msg_import"] = ("success", "Retour au fichier d'origine.")


def page_importer():
    st.subheader("Importer les données de ton magasin")
    st.write("Dépose ici le fichier des ventes et des stocks. L'appli le lit, vérifie les colonnes, "
             "puis refait toutes les analyses et la commande avec ce fichier.")
    with st.expander("Colonnes attendues dans le fichier"):
        st.write(", ".join(lg.COLONNES_OBLIGATOIRES))
    if "msg_import" in st.session_state:
        genre, texte = st.session_state.pop("msg_import")
        getattr(st, genre)(texte)
    if FICHIER_IMPORTE.exists():
        st.info("Le fichier importé est utilisé pour les analyses.")
        st.button("Revenir au fichier d'origine", on_click=supprimer_import)

    fichier = st.file_uploader("Fichier à analyser (CSV ; Excel si l'option est installée)",
                               type=["csv", "xlsx"], key="import_fichier")
    if fichier is None:
        return
    try:
        if fichier.name.lower().endswith(".xlsx"):
            nouveau = pd.read_excel(fichier)
        else:
            nouveau = pd.read_csv(fichier, sep=None, engine="python", encoding="utf-8-sig")
    except ImportError:
        st.error("Lecture Excel impossible sur cet ordinateur. Enregistre le fichier en CSV "
                 "(Fichier > Enregistrer sous > CSV) puis dépose-le ici.")
        return
    except Exception as erreur:
        st.error(f"Le fichier n'a pas pu être lu ({erreur}).")
        return
    manquantes = lg.colonnes_manquantes(nouveau)
    if manquantes:
        st.error("Colonnes manquantes : " + ", ".join(manquantes) + ". Le fichier n'a pas été utilisé.")
        return
    try:
        controle = lg.charger_historique(nouveau)
    except Exception as erreur:
        st.error(f"Les données ne sont pas exploitables ({erreur}). Le fichier n'a pas été utilisé.")
        return
    st.success(f"Fichier valide : {len(nouveau)} lignes, {controle['produit'].nunique()} produits, "
               f"du {controle['date'].min():%d/%m/%Y} au {controle['date'].max():%d/%m/%Y}.")
    st.dataframe(nouveau.head(10), hide_index=True, width="stretch")
    if st.button("Utiliser ce fichier pour les analyses", type="primary"):
        nouveau.to_csv(FICHIER_IMPORTE, index=False, encoding="utf-8")
        st.session_state["msg_import"] = ("success", "Fichier importé. Les analyses sont à jour.")
        st.rerun()


st.set_page_config(page_title="Servata Fructus", page_icon="🥬", layout="wide")
st.markdown("""<style>
/* Style Monoprix sobre : fond noir, texte blanc, rouge #E30613 en accent */
/* Zones de saisie et listes : blanches, texte noir */
input, textarea, [data-baseweb="select"] > div {background:#FFFFFF !important; color:#000000 !important;}
[data-baseweb="select"] span, [data-baseweb="select"] div {color:#000000 !important;}
[data-baseweb="popover"] *, [data-baseweb="menu"] * {background:#FFFFFF !important; color:#000000 !important;}
/* Boutons : rouge avec texte blanc, inversé au survol */
.stButton > button, .stDownloadButton > button, .stLinkButton > a {
    background:#E30613 !important; color:#FFFFFF !important; border:1px solid #E30613 !important;
    font-weight:600 !important; border-radius:8px !important;}
.stButton > button *, .stDownloadButton > button *, .stLinkButton > a * {color:#FFFFFF !important;}
.stButton > button:hover, .stDownloadButton > button:hover, .stLinkButton > a:hover {
    background:#FFFFFF !important; border-color:#FFFFFF !important;}
.stButton > button:hover *, .stDownloadButton > button:hover *, .stLinkButton > a:hover * {color:#E30613 !important;}
.stButton > button:disabled {opacity:0.5;}
/* Onglets : soulignement rouge */
[data-baseweb="tab-highlight"] {background-color:#E30613 !important;}
/* Messages : fond blanc, texte noir, liseré rouge */
[data-testid="stAlert"], [data-testid="stAlertContainer"], [data-testid="stNotification"] {background-color:#FFFFFF !important;
    border:1px solid #E30613 !important; border-left:6px solid #E30613 !important;}
[data-testid="stAlert"] *, [data-testid="stAlertContainer"] *, [data-testid="stNotification"] * {color:#000000 !important;}
/* Carte de connexion : blanche, liseré rouge */
[data-testid="stForm"] {background:#FFFFFF !important; border:2px solid #E30613 !important;
    border-radius:12px !important; padding:1.5rem !important;}
[data-testid="stForm"] *, [data-testid="stForm"] label, [data-testid="stForm"] p {color:#000000 !important;}
[data-testid="stForm"] button, [data-testid="stForm"] button * {color:#FFFFFF !important;}
[data-testid="stForm"] button {background:#E30613 !important; border:none !important;}
</style>""", unsafe_allow_html=True)
exiger_connexion()
st.title("🥬 Servata Fructus")
st.caption("Pour commencer : saisis les pertes, puis compte le stock, puis regarde « Ma commande ».")

with st.sidebar:
    modes = {
        "Peu de gaspillage": dict(stock=105),
        "Équilibré (recommandé)": dict(stock=115),
        "Éviter les ruptures": dict(stock=130),
    }
    explications = {
        "Peu de gaspillage": "On commande un peu moins, pour jeter moins. Un produit peut parfois manquer.",
        "Équilibré (recommandé)": "Le réglage recommandé pour commencer : un bon équilibre entre gaspillage et ruptures.",
        "Éviter les ruptures": "On commande un peu plus, pour ne jamais manquer. Il y aura plus de produits invendus.",
    }

    def appliquer_mode():
        m = modes[st.session_state["choix"]]
        st.session_state["stock_pct"] = m["stock"]

    for cle, valeur in (("stock_pct", 115), ("objectif_pct", 0)):
        st.session_state.setdefault(cle, valeur)
    choix = st.radio("Comment veux-tu commander ?", list(modes), index=1, horizontal=True,
                     key="choix", on_change=appliquer_mode)
    st.caption(explications[choix])
    stock_pct = st.slider("Stock à garder (%)", 100, 150, key="stock_pct",
                          help="100 % = seulement la prévision. 120 % = 20 % de plus en réserve, pour ne pas manquer.")
    objectif_pct = st.slider("Objectif de ventes par rapport à l'an dernier (%)", 0, 50, key="objectif_pct",
                             help="Ex. +10 % = tu veux vendre 10 % de plus que l'an dernier à la même période. 0 % = comme l'an dernier.")
    params = {
        "marge": stock_pct / 100 - 1,
        "couverture": lg.COUVERTURE_DEFAUT,
        "delai": 0,
        "nb_semaines": lg.NB_SEMAINES_DEFAUT,
        "poids_an": lg.POIDS_AN_DEFAUT,
        "objectif": objectif_pct / 100,
    }

source = FICHIER_IMPORTE if FICHIER_IMPORTE.exists() else FICHIER_DEFAUT
if not source.exists():
    st.error("Aucune donnée trouvée. Dépose un fichier dans l'onglet « Importer des données ».")
    st.stop()
brut = lire_donnees(str(source), source.stat().st_mtime)

manquantes = lg.colonnes_manquantes(brut)
if manquantes:
    st.error("Colonnes manquantes dans le fichier : " + ", ".join(manquantes)
             + ". Reviens au fichier d'origine dans l'onglet « Importer des données ».")
    st.stop()

df_base = lg.charger_historique(brut)
saisies = lire_saisies()
comptages = lire_comptages()
df, non_rattachees = lg.fusionner_pertes(df_base, saisies)

derniere_vente = df_base["date"].max()
retard = (date.today() - derniere_vente.date()).days
with st.sidebar:
    st.caption(f"Ventes à jour jusqu'au {derniere_vente:%d/%m/%Y}")
if retard >= 2:
    st.warning(f"Les ventes s'arrêtent au {derniere_vente:%d/%m/%Y} : il manque {retard} jour(s). "
               "Les commandes proposées peuvent être anciennes. Importe le fichier à jour dans l'onglet "
               "« Importer des données ».")

ventes = df.pivot_table(index="date", columns="produit", values="ventes_kg", aggfunc="sum").fillna(0)
cartons_cmd = df.pivot_table(index="date", columns="produit", values="cartons_commandes", aggfunc="sum").fillna(0)
produits = df.groupby("produit").agg(
    categorie=("categorie", "last"), kgc=("kg_par_carton", "last"), pcs=("pieces_par_carton", "last"),
    pa=("prix_achat_eur_kg", "last"), pv=("prix_vente_eur_kg", "last"), unite=("unite_vente", "last"),
    vie=("duree_vie_jours", "last"), mois=("mois_saison", "last"),
)
produits["kgc"] = produits["kgc"].replace(0, np.nan).fillna(1.0)
produits["pcs"] = produits["pcs"].replace(0, np.nan).fillna(1.0)
produits = lg.appliquer_saisons_fichier(produits, FICHIER_SAISONS)
saisons = {p: lg.mois_depuis_texte(m) for p, m in produits["mois"].items()}

dates_connues = [df["date"].max()]
if not saisies.empty:
    dates_connues.append(pd.to_datetime(saisies["date"]).max())
if not comptages.empty:
    dates_connues.append(pd.to_datetime(comptages["date"]).max())
demain = max(dates_connues) + pd.Timedelta(days=1)

stock_dep = lg.stock_de_depart(df, comptages, saisies)
echantillons = lg.echantillons_demande(ventes, demain)
a = lg.analyser(df, ventes, cartons_cmd, produits, saisons, demain, stock_dep, params, echantillons)
taux_perte = lg.taux_perte_recent(df)

onglets = st.tabs(["Saisir les pertes", "Comptage du stock", "Ma commande", "Mes chiffres", "Importer des données"])
with onglets[0]:
    page_saisie(produits, ventes)
with onglets[1]:
    page_comptage(produits, stock_dep)
with onglets[2]:
    page_commande(a, demain, echantillons, taux_perte)
with onglets[3]:
    t1, t2, t3, t4, t5 = st.tabs(["Résumé", "Conseils et alertes", "Fiche produit", "Saisons", "Économie possible"])
    with t1:
        page_tableau_de_bord(df, a, demain, comptages, non_rattachees)
    with t2:
        page_commande_conseillee(a, demain, df)
    with t3:
        page_fiche_produit(a, df, ventes, params)
    with t4:
        page_saisons(a, demain, saisons)
    with t5:
        page_simulation(df, params)
with onglets[4]:
    page_importer()
