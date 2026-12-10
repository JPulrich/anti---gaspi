"""
Logique de calcul (sans interface) : prévisions, cartons, états du stock, saisons,
pertes saisies, comptage de stock et évaluation de la commande finale.

Ce module ne dépend pas de Streamlit : il peut être testé seul (voir test_logique.py).
"""
import math

import numpy as np
import pandas as pd

# ------------------------------------------------------------------
# Réglages par défaut (les curseurs de l'appli les remplacent)
# ------------------------------------------------------------------
COUVERTURE_DEFAUT = 1.2        # jours de ventes visés en stock
MARGE_DEFAUT = 0.15            # marge de sécurité
NB_SEMAINES_DEFAUT = 4         # historique récent pour la prévision
POIDS_AN_DEFAUT = 0.30         # poids de l'an dernier dans la prévision
DUREE_VIE_DEFAUT = 5           # jours, si le fichier n'a pas de colonne duree_vie_jours

FENETRE_EVAL_JOURS = 56        # 8 semaines d'historique pour évaluer une commande
RESTE_ACCEPTE_JOURS = 1.0      # un reste de plus d'1 jour de vente = gaspillage probable
REUSSITE_BONNE = 80.0          # % à partir duquel une commande est jugée bonne
ECART_TOLERE_PTS = 5.0         # points de % sous la recommandation tolérés
POIDS_SCORE = {"stock": 0.5, "saison": 0.25, "pertes": 0.25}
SCORE_BENEFIQUE = 80.0         # à partir de là, la commande est bénéfique
SCORE_MOYENNE = 60.0           # entre 60 et 80 : à améliorer ; en dessous : mauvaise
PERTE_NORMALE = 0.05           # 5 % de pertes sur 30 jours = niveau normal
ECART_ALERTE_PTS = 10.0        # au-delà : alerte « tu t'éloignes de la recommandation »
ECART_COMPTAGE_MIN_KG = 2.0    # écart de comptage à signaler (au minimum)
ECART_COMPTAGE_PCT = 0.05      # ... et au minimum 5 % du stock théorique

# ------------------------------------------------------------------
# Constantes
# ------------------------------------------------------------------
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
MOTIFS = [
    "Invendu (date dépassée)",
    "Abîmé (réception ou manipulation)",
    "Don à une association",
    "Autre",
]
# Types de sortie : « abimee » et « perimee » sont des pertes, « don » ne l'est pas.
TYPE_PAR_MOTIF = {
    "Invendu (date dépassée)": "perimee",
    "Invendu (maturité ou date dépassée)": "perimee",   # ancien libellé, anciennes saisies
    "Abîmé (réception ou manipulation)": "abimee",
    "Don à une association": "don",
    "Autre": "abimee",
}
COLONNES_OBLIGATOIRES = [
    "date", "produit", "categorie", "kg_par_carton", "pieces_par_carton", "cartons_commandes",
    "commande_recue_kg", "ventes_kg", "pertes_abimees_kg", "pertes_abimees_pieces",
    "pertes_perimees_kg", "pertes_perimees_pieces", "stock_cloture_kg", "stock_cloture_pieces",
    "prix_achat_eur_kg", "prix_vente_eur_kg", "ca_eur", "perte_eur",
]
ETAT_OK, ETAT_RUPTURE = "🟢 Stock normal", "🔴 Ruptures récentes"
ETAT_SURSTOCK, ETAT_LENT = "🟠 Surstock", "🐌 Ne sort pas / en baisse"
ETAT_INACTIF = "⚪ Pas de ventes"
ETATS = [ETAT_OK, ETAT_RUPTURE, ETAT_SURSTOCK, ETAT_LENT, ETAT_INACTIF]
SAISON_OK, SAISON_DEBUT = "☀️ En saison", "🌱 Début de saison"
SAISON_FIN, SAISON_HORS, SAISON_INCONNUE = "🍂 Fin de saison", "❄️ Hors saison", "—"


# ------------------------------------------------------------------
# Chargement et fusion des données
# ------------------------------------------------------------------
def colonnes_manquantes(df):
    return [c for c in COLONNES_OBLIGATOIRES if c not in df.columns]


def charger_historique(df):
    """Prépare le fichier de données (ajoute les colonnes optionnelles si elles manquent)."""
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    if "unite_vente" not in df.columns:
        df["unite_vente"] = "kg"
    if "duree_vie_jours" not in df.columns:
        df["duree_vie_jours"] = DUREE_VIE_DEFAUT
    if "mois_saison" not in df.columns:
        df["mois_saison"] = ""
    if "rupture" not in df.columns:
        df["rupture"] = 0
    df["dons_kg"] = df["dons_kg"] if "dons_kg" in df.columns else 0.0
    df["perte_kg"] = df["pertes_abimees_kg"] + df["pertes_perimees_kg"]
    df["perte_pieces"] = df["pertes_abimees_pieces"] + df["pertes_perimees_pieces"]
    return df.sort_values(["date", "produit"]).reset_index(drop=True)


def fusionner_pertes(df, saisies):
    """Ajoute les pertes et dons saisis aux lignes du fichier (même date et même produit).

    Renvoie (tableau complété, saisies qui ne correspondent à aucune ligne du fichier).
    Une saisie pour une date absente du fichier ne change pas le tableau : elle sert
    au stock de départ (voir stock_de_depart)."""
    if saisies is None or saisies.empty:
        return df, pd.DataFrame()
    s = saisies.copy()
    s["date"] = pd.to_datetime(s["date"])
    s["type"] = s["motif"].map(TYPE_PAR_MOTIF).fillna("abimee")
    s["kg"] = s["perte_kg"].astype(float)
    s["pcs"] = s["perte_pieces"].astype(float)
    cles = df[["date", "produit"]].drop_duplicates()
    fusion = s.merge(cles, on=["date", "produit"], how="left", indicator=True)
    non_rattachees = fusion[fusion["_merge"] == "left_only"]
    ok = fusion[fusion["_merge"] == "both"]
    agg = ok.groupby(["date", "produit", "type"]).agg(kg=("kg", "sum"), pcs=("pcs", "sum")).reset_index()

    df = df.copy()
    for r in agg.itertuples(index=False):
        idx = (df["date"] == r.date) & (df["produit"] == r.produit)
        if r.type == "don":
            df.loc[idx, "dons_kg"] += r.kg
        elif r.type == "perimee":
            df.loc[idx, "pertes_perimees_kg"] += r.kg
            df.loc[idx, "pertes_perimees_pieces"] += r.pcs
        else:
            df.loc[idx, "pertes_abimees_kg"] += r.kg
            df.loc[idx, "pertes_abimees_pieces"] += r.pcs
    df["perte_kg"] = df["pertes_abimees_kg"] + df["pertes_perimees_kg"]
    df["perte_pieces"] = df["pertes_abimees_pieces"] + df["pertes_perimees_pieces"]
    df["perte_eur"] = df["perte_kg"] * df["prix_achat_eur_kg"]
    return df, non_rattachees


def stock_de_depart(df, comptages, sorties):
    """Stock de départ par produit, pour la prochaine commande.

    - Si un comptage réel existe à la date la plus récente, il remplace le stock du fichier.
    - Sinon, on part du stock de clôture du fichier.
    - On retire ensuite les pertes et dons saisis depuis cette date de départ.
    Les ventes survenues après le fichier ne sont pas connues : c'est pour cela que le comptage compte."""
    derniere = df["date"].max()
    base = df[df["date"] == derniere].set_index("produit")["stock_cloture_kg"].astype(float)
    base_date = pd.Series(derniere, index=base.index, dtype="datetime64[ns]")

    if comptages is not None and not comptages.empty:
        c = comptages.copy()
        c["date"] = pd.to_datetime(c["date"])
        c = c.sort_values("date").groupby("produit").tail(1).set_index("produit")
        for p in c.index:
            if c.at[p, "date"] >= derniere:
                base[p] = float(c.at[p, "stock_kg"])
                base_date[p] = c.at[p, "date"]

    sorties_ok = pd.DataFrame(columns=["date", "produit", "kg"])
    if sorties is not None and not sorties.empty:
        sorties_ok = sorties.assign(date=pd.to_datetime(sorties["date"]), kg=sorties["perte_kg"].astype(float))
    stock = {}
    for p in base.index:
        retire = 0.0
        if not sorties_ok.empty:
            m = (sorties_ok["produit"] == p) & (sorties_ok["date"] > base_date[p])
            retire = float(sorties_ok.loc[m, "kg"].sum())
        stock[p] = max(0.0, float(base[p]) - retire)
    return pd.Series(stock, dtype=float)


def ecarts_comptage(df, comptages):
    """Compare le stock compté avec le stock théorique du fichier, à la même date."""
    if comptages is None or comptages.empty:
        return pd.DataFrame()
    c = comptages.assign(date=pd.to_datetime(comptages["date"]))
    m = c.merge(df[["date", "produit", "stock_cloture_kg"]], on=["date", "produit"], how="inner")
    if m.empty:
        return pd.DataFrame()
    m["ecart_kg"] = m["stock_kg"] - m["stock_cloture_kg"]
    seuil = np.maximum(ECART_COMPTAGE_MIN_KG, ECART_COMPTAGE_PCT * m["stock_cloture_kg"])
    m["signale"] = m["ecart_kg"].abs() > seuil
    return m.rename(columns={"stock_cloture_kg": "stock_theorique_kg", "stock_kg": "stock_compte_kg"})


# ------------------------------------------------------------------
# Prévision et commande conseillée
# ------------------------------------------------------------------
def prevision(serie_par_jour, jour, nb_semaines):
    """Moyenne des mêmes jours de la semaine (ex : les 4 derniers mardis)."""
    passe = serie_par_jour[serie_par_jour.index < jour]
    memes_jours = passe[passe.index.dayofweek == jour.dayofweek].tail(nb_semaines)
    if len(memes_jours) == 0:
        memes_jours = passe.tail(7)
    return memes_jours.mean()


def prevision_ventes(ventes, jour, nb_semaines):
    """Niveau moyen des 14 derniers jours x coefficient du jour de la semaine."""
    passe = ventes[ventes.index < jour]
    if len(passe) < 28:
        return prevision(ventes, jour, nb_semaines)
    niveau = passe.tail(14).mean()
    fenetre = passe.tail(7 * max(nb_semaines, 4))
    moyenne = fenetre.mean()
    coef = (fenetre[fenetre.index.dayofweek == jour.dayofweek].mean() / moyenne.where(moyenne > 0.05)).fillna(1.0)
    return niveau * coef


def reference_an_dernier(ventes, jour):
    """Ventes du même jour il y a 52 semaines (± 2 semaines) et tendance de l'année."""
    decalage = pd.Timedelta(days=364)
    dates = [jour - decalage + pd.Timedelta(days=7 * k) for k in range(-2, 3)]
    dispo = ventes.reindex(dates).dropna(how="all")
    ly = dispo.mean() if len(dispo) >= 2 else pd.Series(np.nan, index=ventes.columns)
    debut = jour - pd.Timedelta(days=28)
    actuel = ventes[(ventes.index >= debut) & (ventes.index < jour)]
    avant = ventes[(ventes.index >= debut - decalage) & (ventes.index < jour - decalage)]
    if len(actuel) >= 14 and len(avant) >= 14:
        moy_avant = avant.mean()
        croissance = (actuel.mean() / moy_avant.where(moy_avant > 0.05)).clip(0.6, 1.6).fillna(1.0)
    else:
        croissance = pd.Series(1.0, index=ventes.columns)
    return ly, croissance


def prevision_complete(ventes, jour, nb_semaines, poids_an, objectif=0.0):
    """Prévision = mélange des ventes récentes et de l'an dernier (ajusté à la tendance).
    objectif : croissance voulue par rapport à l'an dernier (0.10 = +10 %). Si elle est non nulle,
    la prévision = ventes de l'an dernier à la même période × (1 + objectif)."""
    recent = prevision_ventes(ventes, jour, nb_semaines)
    if poids_an <= 0:
        melange, ly_ajuste = recent, pd.Series(np.nan, index=recent.index)
    else:
        ly, croissance = reference_an_dernier(ventes, jour)
        ly_ajuste = ly * croissance
        melange = (recent * (1 - poids_an) + ly_ajuste * poids_an).where(ly_ajuste.notna(), recent)
    if objectif:
        base = ly_ajuste.where(ly_ajuste.notna(), recent) if poids_an > 0 else recent
        melange = base * (1 + objectif)
    return melange, recent, ly_ajuste


def en_cartons(besoin_kg, kg_par_carton):
    """Nombre de cartons ENTIERS couvrant le besoin."""
    return math.ceil(besoin_kg / kg_par_carton - 1e-9) if besoin_kg > 0 else 0


def cible_jours(vie, couverture):
    """Jours de ventes visés en stock (moins pour un produit très fragile)."""
    return min(couverture, max(1.0, 0.4 * vie))


def cartons_conseilles(prev_kg, stock_kg, kg_par_carton, vie, couverture, marge, delai=0):
    """Cartons à commander pour atteindre le stock cible.

    delai : jours supplémentaires à couvrir avant la prochaine livraison possible.
    Exemple : si le fournisseur ne livre que tous les 2 jours, delai = 2."""
    if prev_kg < 0.15:
        return 0
    jours_vises = cible_jours(vie, couverture) + delai
    besoin = prev_kg * jours_vises * (1 + marge) - stock_kg
    if besoin <= 0:
        return 0
    if besoin < 0.3 * kg_par_carton and stock_kg >= prev_kg:
        return 0
    return en_cartons(besoin, kg_par_carton)


def etat_saison(mois, jour):
    if not mois:
        return SAISON_INCONNUE
    maintenant = jour.month in mois
    plus_tard = (jour + pd.Timedelta(days=30)).month in mois
    if maintenant and plus_tard:
        return SAISON_OK
    if plus_tard:
        return SAISON_DEBUT
    if maintenant:
        return SAISON_FIN
    return SAISON_HORS


def mois_depuis_texte(texte):
    """« 6;7;8 » devient {6, 7, 8}."""
    return {int(x) for x in str(texte).replace(",", ";").split(";") if x.strip().isdigit()}


def tendance_saison(ventes, jour):
    """Ce qui s'est passé l'an dernier dans les 4 semaines qui suivent cette date."""
    d = pd.Timedelta(days=364)
    h = pd.Timedelta(days=28)
    suivant = ventes[(ventes.index >= jour - d) & (ventes.index < jour - d + h)].mean()
    courant = ventes[(ventes.index >= jour - d - h) & (ventes.index < jour - d)].mean()
    return suivant, courant, suivant / courant.where(courant > 0.3)


def etat_stock(r):
    if r["v14"] < 0.05 and r["stock_kg"] < 0.05 and r["prev"] < 0.3:
        return ETAT_INACTIF
    if r["ruptures_14j"] >= 2:
        return ETAT_RUPTURE
    if r["v14_avant"] > 0.5 and r["v14"] < 0.75 * r["v14_avant"]:
        return ETAT_LENT
    if r["couv"] > max(2.5, 0.5 * r["vie"]):
        return ETAT_SURSTOCK
    return ETAT_OK


def analyser(df, ventes, cartons_cmd, produits, saisons, jour, stock_dep, params, echantillons=None):
    """Un tableau par produit : stock, prévision, commande conseillée, état, saison.

    params : dict avec couverture, marge, nb_semaines, poids_an, delai."""
    t = pd.DataFrame(index=produits.index)
    for c in ["categorie", "unite", "kgc", "pcs", "pa", "pv", "vie"]:
        t[c] = produits[c]
    t["stock_kg"] = stock_dep.reindex(t.index).fillna(0.0)

    prev, recent, ly_ajuste = prevision_complete(ventes, jour, params["nb_semaines"], params["poids_an"],
                                                 params.get("objectif", 0.0))
    _, croissance = reference_an_dernier(ventes, jour)
    t["prev"] = prev.reindex(t.index).fillna(0)
    t["prev_recent"] = recent.reindex(t.index).fillna(0)
    t["prev_ly"] = ly_ajuste.reindex(t.index)
    t["croiss"] = croissance.reindex(t.index).fillna(1.0)

    t["v7"] = ventes.tail(7).mean().reindex(t.index).fillna(0)
    t["v14"] = ventes.tail(14).mean().reindex(t.index).fillna(0)
    t["v14_avant"] = ventes.iloc[-28:-14].mean().reindex(t.index).fillna(0)
    fin = df["date"].max()
    ruptures = df[df["date"] >= fin - pd.Timedelta(days=13)].groupby("produit")["rupture"].sum()
    t["ruptures_14j"] = ruptures.reindex(t.index).fillna(0)

    couv, marge, delai = params["couverture"], params["marge"], params["delai"]
    t["cible_j"] = [cible_jours(v, couv) + delai for v in t["vie"]]
    t["cible_kg"] = t["prev"] * t["cible_j"] * (1 + marge)
    t["besoin_kg"] = t["cible_kg"] - t["stock_kg"]
    t["cartons"] = [cartons_conseilles(r.prev, r.stock_kg, r.kgc, r.vie, couv, marge, delai)
                    for r in t.itertuples()]
    if echantillons is not None:  # même critère que l'évaluation de la commande finale
        t["cartons"] = [meilleur_nombre_cartons(echantillons.get(p), r.stock_kg, r.kgc, r.prev, int(r.cartons))
                        for p, r in zip(t.index, t.itertuples())]
    t["kg_cmd"] = t["cartons"] * t["kgc"]
    t["cout"] = t["kg_cmd"] * t["pa"]
    t["habituel"] = prevision(cartons_cmd, jour, params["nb_semaines"]).reindex(t.index).fillna(0)
    t["couv"] = (t["stock_kg"] / t["v7"].where(t["v7"] > 0.05)).fillna(0)
    t["saison"] = [etat_saison(saisons.get(p, set()), jour) for p in t.index]
    suivant, courant, ratio = tendance_saison(ventes, jour)
    t["ly_suivant"] = suivant.reindex(t.index)
    t["ly_courant"] = courant.reindex(t.index)
    t["ratio_saison"] = ratio.reindex(t.index)
    t["etat"] = t.apply(etat_stock, axis=1)
    return t


# ------------------------------------------------------------------
# Évaluation d'une commande : taux de réussite
# ------------------------------------------------------------------
def coefs_jours(ventes):
    """Coefficient de chaque jour de la semaine par produit (ex : samedi = 1,4), sur 8 semaines."""
    fen = ventes.tail(FENETRE_EVAL_JOURS)
    moy = fen.mean()
    coefs = {}
    for dow in range(7):
        sub = fen[fen.index.dayofweek == dow]
        coefs[dow] = (sub.mean() / moy.where(moy > 0.05)).fillna(1.0)
    return coefs


def echantillons_demande(ventes, jour):
    """Rejoue les 8 dernières semaines : chaque jour passé est ramené au jour de la semaine
    de la commande. Donne, pour chaque produit, une liste de demandes possibles."""
    fen = ventes.tail(FENETRE_EVAL_JOURS)
    coefs = coefs_jours(ventes)
    cj = jour.dayofweek
    out = {}
    for p in ventes.columns:
        vals = []
        for d, v in fen[p].items():
            c_passe = coefs[d.dayofweek][p]
            ratio = coefs[cj][p] / c_passe if c_passe > 0.05 else 1.0
            vals.append(float(v) * ratio)
        out[p] = np.array(vals)
    return out


def evaluer_produit(echantillons, stock_kg, cartons, kgc, prev):
    """Pour une quantité commandée, quelle part des jours passés est réussie ?

    Réussie = la marchandise disponible couvre la demande, sans reste de plus de
    RESTE_ACCEPTE_JOURS jours de vente.
    Rupture = la demande dépasse ce qui est disponible.
    Gaspillage = il reste trop de marchandise."""
    if echantillons is None or len(echantillons) == 0:
        return {"reussite": np.nan, "rupture": np.nan, "gaspillage": np.nan}
    dispo = stock_kg + cartons * kgc
    reste_max = RESTE_ACCEPTE_JOURS * max(prev, 0.1)
    rupture = float((echantillons > dispo + 1e-9).mean() * 100)
    gaspi = float(((echantillons <= dispo + 1e-9) & (dispo - echantillons > reste_max)).mean() * 100)
    return {"reussite": 100 - rupture - gaspi, "rupture": rupture, "gaspillage": gaspi}


def meilleur_nombre_cartons(echantillons, stock_kg, kgc, prev, cartons_regle):
    """Compare le nombre de cartons de la règle avec ses voisins (-1 et +1) et garde celui
    qui réussit le mieux. En cas d'égalité, on garde le plus petit : pas de carton « au cas où »."""
    if prev < 0.15 and cartons_regle == 0:
        return 0
    meilleur_n, meilleur_r = None, -1.0
    for n in sorted({0, max(0, cartons_regle - 1), cartons_regle, cartons_regle + 1}):
        r = evaluer_produit(echantillons, stock_kg, n, kgc, prev)["reussite"]
        if np.isnan(r):
            return cartons_regle
        if r > meilleur_r + 1e-9:
            meilleur_n, meilleur_r = n, r
    return meilleur_n


# ------------------------------------------------------------------
# Simulation : rejouer les règles de l'appli sur le passé
# ------------------------------------------------------------------
def simuler(df, nb_jours, params):
    """Rejoue les derniers jours avec la règle de commande de l'appli (en cartons) et
    compare avec ce qui s'est réellement passé. Le taux d'abîmé est calculé
    uniquement sur la période AVANT la simulation, pour éviter une fuite d'information."""
    ventes = df.pivot_table(index="date", columns="produit", values="ventes_kg", aggfunc="sum").fillna(0)
    jours = ventes.index[-nb_jours:]
    debut = jours[0]

    infos = df.groupby("produit").agg(
        pa=("prix_achat_eur_kg", "last"), pv=("prix_vente_eur_kg", "last"),
        kgc=("kg_par_carton", "last"), pcs=("pieces_par_carton", "last"), vie=("duree_vie_jours", "last"),
    )
    avant = df[df["date"] < debut].groupby("produit").agg(
        recu=("commande_recue_kg", "sum"), abime=("pertes_abimees_kg", "sum"))
    taux_abime = (avant["abime"] / avant["recu"].where(avant["recu"] > 0)).reindex(infos.index).fillna(0)

    stock_depart = df[df["date"] == debut].set_index("produit")["stock_ouverture_kg"]
    lots = {p: [[float(stock_depart.get(p, 0.0)), 1]] for p in ventes.columns}

    lignes = []
    for jour in jours:
        prev, _, _ = prevision_complete(ventes, jour, params["nb_semaines"], params["poids_an"],
                                        params.get("objectif", 0.0))
        ech = echantillons_demande(ventes[ventes.index < jour], jour)  # uniquement le passé
        for p in ventes.columns:
            kgc, vie = infos.at[p, "kgc"], infos.at[p, "vie"]
            stock = sum(q for q, _ in lots[p])
            prev_p = float(np.nan_to_num(prev[p]))
            cartons = cartons_conseilles(prev_p, stock, kgc, vie,
                                         params["couverture"], params["marge"], params["delai"])
            cartons = meilleur_nombre_cartons(ech.get(p), stock, kgc, prev_p, cartons)
            commande = cartons * kgc
            abime = commande * taux_abime[p]
            lots[p].append([commande - abime, 0])

            reste = float(ventes.at[jour, p])
            for lot in sorted(lots[p], key=lambda l: -l[1]):
                pris = min(lot[0], reste)
                lot[0] -= pris
                reste -= pris

            perime, nouveaux = 0.0, []
            for lot in lots[p]:
                lot[1] += 1
                if lot[0] <= 0.01:
                    continue
                if lot[1] >= vie:
                    perime += lot[0]
                else:
                    nouveaux.append(lot)
            lots[p] = nouveaux

            perte_kg = abime + perime
            lignes.append({
                "date": jour, "produit": p, "cartons": cartons, "rupture": int(reste > 0.05),
                "perte_kg": perte_kg, "perte_pieces": perte_kg * infos.at[p, "pcs"] / kgc,
                "perte_eur": perte_kg * infos.at[p, "pa"],
                "manque_a_gagner_eur": reste * (infos.at[p, "pv"] - infos.at[p, "pa"]),
            })
    return pd.DataFrame(lignes), df[df["date"].isin(jours)]


# ------------------------------------------------------------------
# Score d'une commande : bénéfique ou mauvaise ?
# ------------------------------------------------------------------
def taux_perte_recent(df, nb_jours=30):
    """Part des quantités reçues qui ont été perdues, par produit, sur les derniers jours."""
    fin = df["date"].max()
    recent = df[df["date"] > fin - pd.Timedelta(days=nb_jours)]
    g = recent.groupby("produit").agg(perte=("perte_kg", "sum"), recu=("commande_recue_kg", "sum"))
    return (g["perte"] / g["recu"].where(g["recu"] > 0)).fillna(0.0)


def score_produit(echantillons, stock_kg, cartons, kgc, prev, cartons_conseil, tendance, perte_taux):
    """Score de 0 à 100 pour un produit, à partir de trois études :
    - Stock (50 %) : sur les 8 dernières semaines, ta quantité couvre-t-elle la demande ?
    - Saison (25 %) : ta commande suit-elle la tendance attendue (l'an dernier) ?
    - Pertes (25 %) : sur-commandes-tu un produit qui perd beaucoup ?
    Renvoie aussi les raisons de baisse du score, en français simple."""
    detail = evaluer_produit(echantillons, stock_kg, cartons, kgc, prev)
    stock = detail["reussite"]
    raisons = []
    if np.isnan(stock):
        stock = 50.0
        raisons.append("pas assez d'historique pour ce produit")
    elif stock < 60:
        if detail["rupture"] >= detail["gaspillage"]:
            raisons.append(f"risque de rupture : il faut environ {prev / (kgc or 1):.2f} carton(s) par jour")
        else:
            raisons.append(f"risque de gaspillage : un carton est trop grand pour une demande de {prev / (kgc or 1):.2f} carton(s) par jour")

    t = 1.0 if tendance is None or np.isnan(tendance) else float(tendance)
    saison = 100.0
    if cartons > cartons_conseil and t < 0.8:
        saison = 50.0
        raisons.append("la saison baisse : tu commandes plus que nécessaire")
    elif cartons < cartons_conseil and t > 1.2:
        saison = 60.0
        raisons.append("la saison monte : tu commandes moins que nécessaire")

    pertes = 100.0
    if cartons > cartons_conseil and perte_taux > PERTE_NORMALE:
        pertes = max(0.0, 100.0 - (perte_taux - PERTE_NORMALE) * 500)
        raisons.append(f"ce produit perd {perte_taux:.0%} de ce qui est reçu : ne commande pas plus")

    total = POIDS_SCORE["stock"] * stock + POIDS_SCORE["saison"] * saison + POIDS_SCORE["pertes"] * pertes
    return {"score": total, "stock": stock, "saison": saison, "pertes": pertes, "raisons": raisons}


def score_commande(details, poids):
    """Score global : moyenne des scores produits, pondérée par le chiffre d'affaires prévu.

    details : DataFrame indexé par produit avec les colonnes score, stock, saison, pertes.
    poids : Series indexée par produit (chiffre d'affaires prévu)."""
    w = poids.reindex(details.index).fillna(0.0).clip(lower=0)
    if w.sum() <= 0:
        return {k: np.nan for k in ["score", "stock", "saison", "pertes"]}
    return {k: float((details[k] * w).sum() / w.sum()) for k in ["score", "stock", "saison", "pertes"]}


def verdict_commande(score):
    """Jugement de la commande d'après son score global."""
    if score is None or np.isnan(score):
        return "Pas assez d'historique pour juger.", "info"
    if score >= SCORE_BENEFIQUE:
        return "✅ Commande bénéfique", "success"
    if score >= SCORE_MOYENNE:
        return "⚠️ Commande moyenne : à améliorer", "warning"
    return "❌ Commande mauvaise : elle risque de créer des pertes ou des ruptures", "error"


# ------------------------------------------------------------------
# Saisons : fichier modifiable (saisons.csv)
# ------------------------------------------------------------------
def appliquer_saisons_fichier(produits, fichier):
    """Remplace les mois de saison par ceux de saisons.csv (colonnes produit, mois, source).
    Les produits absents du fichier gardent leur valeur d'origine."""
    if not fichier.exists():
        return produits
    s = pd.read_csv(fichier, encoding="utf-8-sig", dtype=str).dropna(subset=["produit", "mois"])
    produits = produits.copy()
    for r in s.itertuples(index=False):
        if r.produit in produits.index:
            produits.at[r.produit, "mois"] = str(r.mois).strip()
    return produits
