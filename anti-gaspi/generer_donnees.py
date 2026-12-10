"""
Crée le fichier de données de test (données SIMULÉES) :
    python generer_donnees.py
Le fichier donnees_realistes_fruits_legumes.csv apparaît dans le même dossier.

Ce que contient la simulation (14 mois, du 4 septembre 2025 au 29 octobre 2026) :
  - commandes en CARTONS, stock normal (1 à 2 jours de ventes pour les produits frais)
  - produits stars, produits normaux, produits qui ne sortent pas, produits dont les ventes baissent
  - saisons marquées (fraises en été, courges à l'automne...), météo, promos, jours fériés
  - quelques ruptures et quelques erreurs de commande, comme dans la vraie vie
  - une évolution des ventes entre 2025 et 2026 (pour comparer avec l'an dernier)
"""
import math
import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

random.seed(11)
SCALE = 0.30      # taille du magasin (1.0 = environ 3x plus gros)
N = 420           # nombre de jours simulés
END = date(2026, 10, 29)

P = [
 ("Pomme Gala","Fruits",1.60,2.99,95,10,[10,11,12,1],0.01),
 ("Pomme Golden","Fruits",1.50,2.79,70,10,[10,11,12,1],0.01),
 ("Banane","Fruits",1.10,1.99,140,4,list(range(1,13)),0.03),
 ("Orange","Fruits",1.30,2.49,90,8,[11,12,1,2,3],0.01),
 ("Clémentine","Fruits",1.90,3.49,60,6,[11,12,1],0.02),
 ("Citron","Fruits",2.20,3.99,25,12,list(range(1,13)),0.01),
 ("Poire Conférence","Fruits",2.10,3.49,45,6,[9,10,11],0.03),
 ("Raisin blanc","Fruits",3.20,5.49,40,5,[8,9,10],0.03),
 ("Fraise","Fruits",5.50,9.90,22,3,[5,6,7],0.06),
 ("Pêche / Nectarine","Fruits",2.80,4.99,50,4,[6,7,8],0.05),
 ("Melon","Fruits",1.60,2.99,45,5,[6,7,8],0.04),
 ("Kiwi","Fruits",2.40,3.99,30,9,[11,12,1,2],0.01),
 ("Avocat","Fruits",3.60,6.50,35,4,list(range(1,13)),0.05),
 ("Mangue","Fruits",3.00,5.50,22,4,[5,6,7,8],0.05),
 ("Tomate ronde","Légumes",1.90,3.49,110,5,[6,7,8,9],0.03),
 ("Tomate cerise","Légumes",4.20,7.50,28,5,[6,7,8,9],0.03),
 ("Concombre","Légumes",1.20,2.20,40,6,[5,6,7,8],0.02),
 ("Courgette","Légumes",1.60,2.90,45,6,[6,7,8,9],0.02),
 ("Aubergine","Légumes",2.00,3.49,25,7,[7,8,9],0.02),
 ("Poivron","Légumes",2.30,3.99,35,8,[6,7,8,9],0.02),
 ("Carotte","Légumes",0.80,1.69,85,14,list(range(1,13)),0.01),
 ("Pomme de terre","Légumes",0.90,1.79,120,20,list(range(1,13)),0.005),
 ("Oignon","Légumes",0.85,1.59,65,25,list(range(1,13)),0.005),
 ("Salade (laitue)","Légumes",0.60,1.29,60,4,[4,5,6,7,8,9],0.06),
 ("Champignon de Paris","Légumes",2.60,4.49,40,5,list(range(1,13)),0.03),
 ("Brocoli","Légumes",1.80,3.20,25,6,[10,11,12,1,2],0.03),
 ("Chou-fleur","Légumes",1.40,2.60,20,7,[10,11,12,1,2],0.02),
 ("Épinards frais","Légumes",3.50,6.20,18,3,[3,4,5,10,11],0.07),
 ("Ail","Légumes",4.50,8.00,8,30,list(range(1,13)),0.005),
 ("Potiron / Courge","Légumes",1.10,1.99,30,20,[10,11,12],0.01),
 ("Ananas","Fruits",1.80,3.29,18,7,[11,12,1,2],0.02),
 ("Pastèque","Fruits",0.90,1.69,35,6,[6,7,8],0.03),
 ("Prune","Fruits",2.60,4.49,20,4,[7,8,9],0.05),
 ("Cerise","Fruits",5.80,9.90,12,3,[5,6,7],0.06),
 ("Framboise","Fruits",14.00,24.00,5,2,[6,7,8],0.08),
 ("Myrtille","Fruits",12.00,20.00,5,4,[6,7,8],0.04),
 ("Pamplemousse","Fruits",1.60,2.99,15,10,[11,12,1,2],0.01),
 ("Citron vert","Fruits",3.20,5.99,8,10,list(range(1,13)),0.02),
 ("Figue","Fruits",5.50,9.50,6,3,[8,9,10],0.07),
 ("Grenade","Fruits",3.00,5.49,8,12,[10,11,12],0.01),
 ("Abricot","Fruits",3.00,5.20,16,4,[6,7],0.05),
 ("Mandarine","Fruits",2.00,3.59,28,7,[11,12,1],0.02),
 ("Raisin noir","Fruits",3.40,5.79,22,5,[8,9,10],0.03),
 ("Pomme Granny","Fruits",1.60,2.89,40,12,[10,11,12,1],0.01),
 ("Poire Williams","Fruits",2.30,3.79,20,5,[8,9,10],0.04),
 ("Tomate grappe","Légumes",2.40,3.99,40,6,[6,7,8,9],0.03),
 ("Poireau","Légumes",1.60,2.79,30,10,[10,11,12,1,2],0.01),
 ("Céleri branche","Légumes",1.50,2.60,10,8,[10,11,12,1],0.02),
 ("Radis","Légumes",1.20,2.40,14,4,[4,5,6],0.04),
 ("Betterave cuite","Légumes",2.20,3.69,12,12,[10,11,12,1,2],0.01),
 ("Haricots verts","Légumes",3.60,5.99,18,4,[6,7,8,9],0.05),
 ("Petits pois","Légumes",4.00,6.90,6,3,[5,6],0.06),
 ("Maïs (épi)","Légumes",1.50,2.60,8,3,[7,8,9],0.04),
 ("Fenouil","Légumes",2.10,3.49,9,6,[10,11,12,1],0.02),
 ("Asperge","Légumes",6.50,11.00,5,3,[4,5,6],0.06),
 ("Chou rouge","Légumes",1.20,2.20,10,14,[10,11,12,1],0.01),
 ("Navet","Légumes",1.30,2.30,8,12,[10,11,12,1],0.01),
 ("Patate douce","Légumes",2.00,3.49,22,15,[10,11,12,1],0.01),
 ("Gingembre","Légumes",5.50,9.50,5,14,list(range(1,13)),0.01),
 ("Persil / Herbes fraîches","Légumes",6.00,12.00,4,3,list(range(1,13)),0.08),
 ("Échalote","Légumes",3.20,5.50,10,25,list(range(1,13)),0.005),
 ("Endive","Légumes",2.20,3.69,16,7,[10,11,12,1,2,3],0.02),
 ("Artichaut","Légumes",2.80,4.99,7,5,[4,5,6,9,10],0.04),
 ("Mâche","Légumes",8.00,13.50,6,3,[10,11,12,1,2],0.07),
 ("Laitue Batavia","Légumes",0.70,1.39,22,4,[4,5,6,7,8,9],0.06),
 ("Courgette jaune","Légumes",1.90,3.29,10,6,[6,7,8,9],0.02),
 ("Brocoli romanesco","Légumes",2.40,3.99,6,6,[10,11,12],0.03),
 ("Haricots coco / Légumineuses fraîches","Légumes",4.20,7.20,4,4,[8,9,10],0.04),
 ("Piment / Poivron mini","Légumes",5.00,8.90,5,7,[7,8,9],0.03),
 ("Oignon rouge","Légumes",1.20,2.20,20,20,list(range(1,13)),0.005),
 ("Chou blanc","Légumes",0.90,1.69,12,14,[10,11,12,1,2],0.01),
 ("Salade roquette","Légumes",9.00,15.00,5,3,[3,4,5,6,9,10],0.07),
 ("Carotte fane / botte","Légumes",1.80,3.29,9,5,[4,5,6],0.03)
]
# Colisage ESTIMÉ de chaque produit : (unité de vente, kg par carton, poids d'une pièce en kg)
# "pièce" = pièce, barquette, botte ou sachet. Remplace par les vrais colisages Monoprix.
CARTON = {
"Pomme Gala":("kg",12,.17),"Pomme Golden":("kg",12,.17),"Banane":("kg",18,.15),"Orange":("kg",15,.22),"Clémentine":("kg",10,.08),
"Citron":("kg",5,.12),"Poire Conférence":("kg",12,.18),"Raisin blanc":("kg",5,.5),"Fraise":("pièce",3,.25),"Pêche / Nectarine":("kg",5,.18),
"Melon":("pièce",9,.9),"Kiwi":("kg",5,.1),"Avocat":("pièce",4,.22),"Mangue":("pièce",4,.45),"Tomate ronde":("kg",6,.15),
"Tomate cerise":("pièce",3,.25),"Concombre":("pièce",8,.4),"Courgette":("kg",5,.25),"Aubergine":("kg",5,.3),"Poivron":("kg",5,.2),
"Carotte":("kg",10,.15),"Pomme de terre":("kg",10,.15),"Oignon":("kg",10,.15),"Salade (laitue)":("pièce",6,.35),
"Champignon de Paris":("pièce",3,.25),"Brocoli":("pièce",5,.4),"Chou-fleur":("pièce",8,.8),"Épinards frais":("pièce",2,.2),
"Ail":("kg",5,.06),"Potiron / Courge":("pièce",12,2.0),"Ananas":("pièce",10,1.25),"Pastèque":("pièce",12,3.0),"Prune":("kg",5,.05),
"Cerise":("pièce",5,.5),"Framboise":("pièce",1.5,.125),"Myrtille":("pièce",1.5,.125),"Pamplemousse":("pièce",8,.35),
"Citron vert":("kg",3,.06),"Figue":("pièce",2,.25),"Grenade":("pièce",5,.3),"Abricot":("kg",5,.06),"Mandarine":("kg",10,.09),
"Raisin noir":("kg",5,.5),"Pomme Granny":("kg",12,.17),"Poire Williams":("kg",12,.18),"Tomate grappe":("kg",5,.45),
"Poireau":("kg",8,.25),"Céleri branche":("pièce",6,.5),"Radis":("pièce",3,.2),"Betterave cuite":("pièce",5,.25),
"Haricots verts":("pièce",3,.25),"Petits pois":("pièce",2,.5),"Maïs (épi)":("pièce",7,.35),"Fenouil":("pièce",6,.3),
"Asperge":("pièce",2.5,.5),"Chou rouge":("pièce",8,1.0),"Navet":("kg",8,.2),"Patate douce":("kg",8,.3),"Gingembre":("kg",3,.15),
"Persil / Herbes fraîches":("pièce",1,.05),"Échalote":("kg",5,.03),"Endive":("kg",5,.1),"Artichaut":("pièce",5,.25),
"Mâche":("pièce",1.5,.125),"Laitue Batavia":("pièce",6,.4),"Courgette jaune":("kg",5,.25),"Brocoli romanesco":("pièce",5,.6),
"Haricots coco / Légumineuses fraîches":("kg",3,.25),"Piment / Poivron mini":("kg",2,.1),"Oignon rouge":("kg",10,.2),
"Chou blanc":("pièce",10,1.5),"Salade roquette":("pièce",1.5,.125),"Carotte fane / botte":("pièce",6,.5),
}

assert all(p[0] in CARTON for p in P), "colisage manquant"

# Profils de produits (pour mélanger bonnes ventes, produits lents et produits en baisse)
STARS = {"Banane", "Pomme de terre", "Tomate ronde", "Carotte", "Pomme Gala", "Oignon"}
LENTS = {"Figue", "Grenade", "Céleri branche", "Navet", "Chou rouge", "Gingembre", "Artichaut", "Fenouil",
         "Haricots coco / Légumineuses fraîches", "Piment / Poivron mini", "Betterave cuite", "Chou blanc"}
EN_BAISSE = {"Ananas", "Mangue", "Pamplemousse"}   # ne sortent plus depuis ~7 semaines
TRES_SAISONNIERS = {"Fraise", "Cerise", "Framboise", "Myrtille", "Asperge", "Petits pois", "Abricot", "Figue", "Melon",
                    "Pastèque", "Prune", "Pêche / Nectarine", "Maïs (épi)", "Raisin blanc", "Raisin noir", "Clémentine",
                    "Mandarine", "Potiron / Courge", "Grenade", "Artichaut", "Haricots verts", "Courgette", "Aubergine",
                    "Tomate cerise", "Tomate ronde", "Radis", "Mâche", "Poire Williams", "Poire Conférence", "Kiwi"}

DOW = [0.80, 0.85, 0.90, 0.95, 1.10, 1.45, 0.95]   # lundi ... dimanche
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
FERIES = {date(2025, 11, 1), date(2025, 11, 11), date(2025, 12, 25), date(2026, 1, 1), date(2026, 4, 6),
          date(2026, 5, 1), date(2026, 5, 8), date(2026, 5, 14), date(2026, 5, 25), date(2026, 7, 14),
          date(2026, 8, 15), date(2026, 11, 1), date(2026, 11, 11)}
days = [END - timedelta(days=N - 1 - i) for i in range(N)]


def poids_saison(d, pic, hors):
    """Poids de la saison, qui monte et descend en douceur d'un mois à l'autre."""
    mois = [1.3 if m in pic else hors for m in range(1, 13)]
    jours_du_mois = 30.0
    x = (d.month - 1) + (d.day - 0.5) / jours_du_mois - 0.5
    k0 = math.floor(x)
    frac = x - k0
    return mois[k0 % 12] * (1 - frac) + mois[(k0 + 1) % 12] * frac


def meteo_pour(d):
    m, r = d.month, random.random()
    if m in (6, 7, 8):
        return "chaud" if r < 0.35 else ("pluie" if r < 0.55 else "soleil")
    if m in (11, 12, 1, 2):
        return "froid" if r < 0.4 else ("pluie" if r < 0.75 else "soleil")
    return "pluie" if r < 0.3 else ("froid" if r < 0.45 else "soleil")


meteo = {d: meteo_pour(d) for d in days}
promo = {(d, p[0]): 1 for p in P for d in days if random.random() < 0.03}

rows = []
for pid, (nom, cat, pa, pv, base, vie, pic, ab) in enumerate(P, start=1):
    unite, kgc, poids = CARTON[nom]
    pcs_carton = round(kgc / poids)
    pieces = lambda kg: int(round(kg / poids))
    base = base * SCALE * (1.25 if nom in STARS else 0.5 if nom in LENTS else 1.0)
    hors = 0.15 if nom in TRES_SAISONNIERS else 0.7
    evolution_annuelle = random.uniform(0.92, 1.15)          # 2026 par rapport à 2025
    jours_couv = 1.0 if vie <= 3 else 1.3 if vie <= 6 else 1.8 if vie <= 10 else 2.5
    lots, hist = [], []
    for idx, d in enumerate(days):
        dow = d.weekday()
        f = DOW[dow] * poids_saison(d, pic, hors) * random.gauss(1, 0.12)
        if d.year >= 2026:
            f *= evolution_annuelle
        if d in FERIES: f *= 0.6
        mt = meteo[d]
        if cat == "Fruits" and mt == "chaud": f *= 1.15
        if nom in ("Tomate ronde", "Salade (laitue)", "Concombre") and mt == "chaud": f *= 1.2
        if nom in ("Potiron / Courge", "Brocoli", "Chou-fleur") and mt == "froid": f *= 1.15
        pr = promo.get((d, nom), 0)
        if pr: f *= 1.5
        if nom in EN_BAISSE:
            f *= 1 - 0.65 * min(1, max(0, (idx - (N - 50)) / 50))
        demande = max(0, base * f)

        stock_open = sum(q for q, a in lots)
        # Commande actuelle du magasin : correcte, mais avec des erreurs humaines
        # le gérant se base sur ce qui s'est vendu le même jour la semaine dernière
        semaine_derniere = hist[-7] if len(hist) >= 7 else base * DOW[dow]
        cible = semaine_derniere * jours_couv * random.uniform(0.9, 1.25)
        r = random.random()
        if r < 0.03: cible = 0            # oubli de commande
        elif r < 0.07: cible *= 1.8       # grosse commande « au cas où »
        voulu = max(0, cible - stock_open)
        cartons = math.ceil(voulu / kgc - 1e-9) if voulu > 0 else 0
        cmd = cartons * kgc
        abime = cmd * ab * 0.9 * random.uniform(0.3, 2.0)
        lots.append([cmd - abime, 0])

        reste, vendu = demande, 0
        for l in sorted(lots, key=lambda x: -x[1]):
            t = min(l[0], reste); l[0] -= t; reste -= t; vendu += t
        perime, nouveaux = 0, []
        for l in lots:
            l[1] += 1
            if l[0] <= 0.01: continue
            if l[1] >= vie: perime += l[0]
            else: nouveaux.append(l)
        for l in nouveaux:
            if l[1] >= vie - 1:
                x = l[0] * 0.3 * random.random(); l[0] -= x; perime += x
        lots = nouveaux
        stock_close = sum(q for q, a in lots)
        hist.append(vendu)
        rows.append(dict(
            date=d.isoformat(), jour_semaine=JOURS[dow], produit_id=f"P{pid:02d}", produit=nom, categorie=cat,
            unite_vente=unite, kg_par_carton=kgc, pieces_par_carton=pcs_carton,
            prix_achat_eur_carton=round(pa * kgc, 2), duree_vie_jours=vie,
            mois_saison=";".join(str(m) for m in sorted(pic)),
            stock_ouverture_kg=round(stock_open, 1), stock_ouverture_pieces=pieces(stock_open),
            cartons_commandes=cartons, commande_recue_kg=round(cmd, 1),
            ventes_kg=round(vendu, 1), ventes_pieces=pieces(vendu),
            pertes_abimees_kg=round(abime, 1), pertes_abimees_pieces=pieces(abime),
            pertes_perimees_kg=round(perime, 1), pertes_perimees_pieces=pieces(perime),
            stock_cloture_kg=round(stock_close, 1), stock_cloture_pieces=pieces(stock_close),
            prix_achat_eur_kg=pa, prix_vente_eur_kg=pv,
            ca_eur=round(vendu * pv, 2), perte_eur=round((abime + perime) * pa, 2),
            rupture=int(reste > 0.05), promo=pr, meteo=meteo[d], jour_ferie=int(d in FERIES)))

df = pd.DataFrame(rows)
sortie = Path(__file__).parent / "donnees_realistes_fruits_legumes.csv"
df.to_csv(sortie, index=False, encoding="utf-8-sig")

recent = df[df["date"] >= (END - timedelta(days=60)).isoformat()]
actifs = recent[recent["ventes_kg"] > 0]
perte_kg = recent.pertes_abimees_kg.sum() + recent.pertes_perimees_kg.sum()
print("Fichier créé :", sortie, "|", len(df), "lignes")
print("60 derniers jours -> perte moyenne/jour (€) :", round(recent.groupby("date")["perte_eur"].sum().mean()),
      "| CA moyen/jour (€) :", round(recent.groupby("date")["ca_eur"].sum().mean()))
print("Taux de perte : %.1f %% des kg reçus" % (perte_kg / recent.commande_recue_kg.sum() * 100),
      "| jours de rupture : %.1f %%" % (actifs.rupture.mean() * 100))
couv = (actifs.stock_cloture_kg / actifs.ventes_kg.where(actifs.ventes_kg > 0)).replace([float("inf")], float("nan"))
print("Stock de fin de journée = %.1f jour(s) de ventes en moyenne" % couv.median())
