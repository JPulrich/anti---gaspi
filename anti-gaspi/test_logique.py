"""Tests de la logique : python -m pytest -q"""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import logique as lg

DOSSIER = Path(__file__).parent
DONNEES = DOSSIER / "donnees_realistes_fruits_legumes.csv"


@pytest.fixture(scope="module")
def df():
    return lg.charger_historique(pd.read_csv(DONNEES, encoding="utf-8-sig"))


def test_dons_ne_sont_pas_des_pertes(df):
    jour = df["date"].max()
    p = df[df["date"] == jour]["produit"].iloc[0]
    avant = df[(df["date"] == jour) & (df["produit"] == p)].iloc[0]
    saisies = pd.DataFrame([{"date": jour.isoformat(), "produit": p, "motif": "Don à une association",
                             "perte_kg": 4.0, "perte_pieces": 1}])
    fusion, non = lg.fusionner_pertes(df, saisies)
    apres = fusion[(fusion["date"] == jour) & (fusion["produit"] == p)].iloc[0]
    assert apres["dons_kg"] == pytest.approx(avant["dons_kg"] + 4.0)
    assert apres["perte_kg"] == pytest.approx(avant["perte_kg"])
    assert non.empty


def test_perte_abimee_et_perimee_separees(df):
    jour = df["date"].max()
    p = df[df["date"] == jour]["produit"].iloc[0]
    avant = df[(df["date"] == jour) & (df["produit"] == p)].iloc[0]
    saisies = pd.DataFrame([
        {"date": jour.isoformat(), "produit": p, "motif": "Invendu (date dépassée)", "perte_kg": 2.0, "perte_pieces": 1},
        {"date": jour.isoformat(), "produit": p, "motif": "Abîmé (réception ou manipulation)", "perte_kg": 3.0, "perte_pieces": 1},
    ])
    fusion, _ = lg.fusionner_pertes(df, saisies)
    apres = fusion[(fusion["date"] == jour) & (fusion["produit"] == p)].iloc[0]
    assert apres["pertes_perimees_kg"] == pytest.approx(avant["pertes_perimees_kg"] + 2.0)
    assert apres["pertes_abimees_kg"] == pytest.approx(avant["pertes_abimees_kg"] + 3.0)


def test_stock_depart_comptage_remplace_le_fichier(df):
    derniere = df["date"].max()
    comptage = pd.DataFrame([{"date": derniere.isoformat(), "produit": "Carotte", "stock_kg": 12.5, "heure": "18:00"}])
    st0 = lg.stock_de_depart(df, pd.DataFrame(columns=comptage.columns), pd.DataFrame())
    st1 = lg.stock_de_depart(df, comptage, pd.DataFrame())
    assert st1["Carotte"] == pytest.approx(12.5)
    assert st0["Carotte"] != pytest.approx(12.5)


def test_sorties_apres_le_fichier_sont_retirees(df):
    derniere = df["date"].max()
    base = float(df[(df["date"] == derniere) & (df["produit"] == "Carotte")]["stock_cloture_kg"].iloc[0])
    sorties = pd.DataFrame([{"date": (derniere + pd.Timedelta(days=1)).isoformat(), "produit": "Carotte",
                             "motif": "Autre", "perte_kg": 3.0}])
    st_ = lg.stock_de_depart(df, pd.DataFrame(columns=["date", "produit", "stock_kg", "heure"]), sorties)
    assert st_["Carotte"] == pytest.approx(max(0.0, base - 3.0))


def test_sorties_avant_le_fichier_ne_comptent_pas(df):
    derniere = df["date"].max()
    base = float(df[(df["date"] == derniere) & (df["produit"] == "Carotte")]["stock_cloture_kg"].iloc[0])
    sorties = pd.DataFrame([{"date": derniere.isoformat(), "produit": "Carotte", "motif": "Autre", "perte_kg": 3.0}])
    st_ = lg.stock_de_depart(df, pd.DataFrame(columns=["date", "produit", "stock_kg", "heure"]), sorties)
    assert st_["Carotte"] == pytest.approx(base)


def test_delai_augmente_la_commande():
    assert lg.cartons_conseilles(10, 0, 5, 10, 1.2, 0.15, delai=2) > lg.cartons_conseilles(10, 0, 5, 10, 1.2, 0.15, delai=0)


def test_evaluer_produit_cas_simples():
    ech = np.array([10.0, 10.0, 10.0, 10.0])
    assert lg.evaluer_produit(ech, 0, 2, 5, 10)["reussite"] == pytest.approx(100)
    assert lg.evaluer_produit(ech, 0, 1, 5, 10)["rupture"] == pytest.approx(100)
    assert lg.evaluer_produit(ech, 0, 10, 5, 10)["gaspillage"] == pytest.approx(100)


def test_meilleur_nombre_cartons_ne_commande_pas_un_carton_inutile():
    ech = np.array([0.9] * 20)
    assert lg.meilleur_nombre_cartons(ech, stock_kg=0.0, kgc=5.0, prev=0.9, cartons_regle=1) == 0


def test_score_produit_penalise_la_saison_et_les_pertes():
    ech = np.array([10.0] * 20)
    bon = lg.score_produit(ech, 0, 2, 5, 10, cartons_conseil=2, tendance=1.0, perte_taux=0.0)
    assert bon["score"] == pytest.approx(100)
    saison = lg.score_produit(ech, 0, 4, 5, 10, cartons_conseil=2, tendance=0.5, perte_taux=0.0)
    assert saison["saison"] == 50 and saison["score"] < bon["score"]
    perte = lg.score_produit(ech, 0, 4, 5, 10, cartons_conseil=2, tendance=1.0, perte_taux=0.25)
    assert perte["pertes"] < 100 and any("perd" in r for r in perte["raisons"])


def test_score_commande_pondere_et_verdict():
    details = pd.DataFrame({"score": [100, 40], "stock": [100, 40], "saison": [100, 100], "pertes": [100, 100]},
                           index=["A", "B"])
    poids = pd.Series({"A": 3.0, "B": 1.0})
    g = lg.score_commande(details, poids)
    assert g["score"] == pytest.approx((300 + 40) / 4)
    assert lg.verdict_commande(85)[1] == "success"
    assert lg.verdict_commande(70)[1] == "warning"
    assert lg.verdict_commande(40)[1] == "error"
    assert lg.verdict_commande(np.nan)[1] == "info"


def test_appliquer_saisons_fichier(tmp_path):
    f = tmp_path / "saisons.csv"
    f.write_text("produit,mois,source\nFraise,6;7;8,test\n", encoding="utf-8")
    produits = pd.DataFrame({"mois": ["1;2", "3;4"]}, index=["Fraise", "Banane"])
    res = lg.appliquer_saisons_fichier(produits, f)
    assert res.at["Fraise", "mois"] == "6;7;8"
    assert res.at["Banane", "mois"] == "3;4"


def test_analyse_et_simulation_sur_vraies_donnees(df):
    ventes = df.pivot_table(index="date", columns="produit", values="ventes_kg", aggfunc="sum").fillna(0)
    cartons = df.pivot_table(index="date", columns="produit", values="cartons_commandes", aggfunc="sum").fillna(0)
    produits = df.groupby("produit").agg(
        categorie=("categorie", "last"), kgc=("kg_par_carton", "last"), pcs=("pieces_par_carton", "last"),
        pa=("prix_achat_eur_kg", "last"), pv=("prix_vente_eur_kg", "last"), unite=("unite_vente", "last"),
        vie=("duree_vie_jours", "last"), mois=("mois_saison", "last"))
    saisons = {p: lg.mois_depuis_texte(m) for p, m in produits["mois"].items()}
    demain = df["date"].max() + pd.Timedelta(days=1)
    stock = lg.stock_de_depart(df, pd.DataFrame(columns=["date", "produit", "stock_kg", "heure"]), pd.DataFrame())
    params = dict(couverture=1.2, marge=0.15, nb_semaines=4, poids_an=0.3, delai=0)
    ech = lg.echantillons_demande(ventes, demain)
    a = lg.analyser(df, ventes, cartons, produits, saisons, demain, stock, params, ech)
    assert len(a) == df["produit"].nunique()
    assert (a["cartons"] >= 0).all()
    taux = lg.taux_perte_recent(df)
    assert (taux >= 0).all()
    simul, _ = lg.simuler(df, 14, params)
    assert len(simul) == 14 * len(ventes.columns)
