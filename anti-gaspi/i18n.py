"""
Langue de l'appli : Français (par défaut) ou English.

Le texte de l'appli reste écrit en français dans le code. Quand la langue est « English »,
chaque texte affiché (titres, boutons, messages, PDF, e-mail) est traduit :
- d'abord par une correspondance exacte (EXACT), pour les phrases entières ;
- puis par morceaux de texte (FRAGMENTS), du plus long au plus court.
Les noms de produits et les chiffres ne sont jamais modifiés.
"""
import functools
import re

LANGUE_FR = "Français"
LANGUE_EN = "English"

EXACT = {
    "Ventes de chaque jour, comparées au même jour de l'an dernier": "Daily sales compared with the same day last year",
    "Évolution des ventes sur la période": "Sales change over the period",
    "Même jour de la semaine (364 jours avant). + = plus de ventes que l'an dernier.": "Same weekday (364 days before). + = more sales than last year.",
    "Pas assez d'historique : il faut des ventes de l'an dernier à la même date.": "Not enough history: last year's sales for the same date are needed.",
    "Ventes cette année (kg)": "Sales this year (kg)",
    "Même jour l'an dernier (kg)": "Same day last year (kg)",
    "Évolution (%)": "Change (%)",
    "Pour commencer : saisis les pertes, puis compte le stock, puis regarde « Ma commande ».": "To start: log the losses, then count the stock, then look at « My order ».",
    "Ma commande": "My order",
    "Mes chiffres": "My figures",
    "Résumé": "Summary",
    "Conseils et alertes": "Advice and alerts",
    "Économie possible": "Possible savings",
    "Ex. +10 % = tu veux vendre 10 % de plus que l'an dernier à la même période. 0 % = comme l'an dernier.": "E.g. +10% = you want to sell 10% more than last year for the same period. 0% = same as last year.",
    "Remplis les cartons et les pièces. Laisse vide ce que tu ne peux pas compter : il ne sera pas modifié.": "Fill in the cartons and the pieces. Leave blank what you cannot count: it will not be changed.",
    "100 % = seulement la prévision. 120 % = 20 % de plus en réserve, pour ne pas manquer.": "100% = forecast only. 120% = 20% extra in reserve, so you do not run out.",
    "Comment veux-tu commander ?": "How do you want to order?",
    "On commande un peu moins, pour jeter moins. Un produit peut parfois manquer.": "We order a little less, to throw away less. A product may sometimes run out.",
    "Le réglage recommandé pour commencer : un bon équilibre entre gaspillage et ruptures.": "The recommended setting to start with: a good balance between waste and stock-outs.",
    "On commande un peu plus, pour ne jamais manquer. Il y aura plus de produits invendus.": "We order a little more, so we never run out. There will be more unsold products.",
    "Tu n'as rien à modifier : les valeurs par défaut sont prudentes. Touche-y seulement si tu sais pourquoi.": "You don't need to change anything: the default values are cautious. Only change them if you know why.",
    "Une réserve en plus si les ventes montent. Plus haut : moins de ruptures, mais plus de risque de gaspillage.": "An extra buffer if sales rise. Higher: fewer stock-outs, but more risk of waste.",
    "Combien de jours de ventes tu veux avoir en stock après la commande. 1 = commande au plus juste.": "How many days of sales you want in stock after the order. 1 = order as tightly as possible.",
    "Si ton fournisseur livre tous les 2 jours, mets 2. Si tu commandes et reçois chaque jour, laisse 0.": "If your supplier delivers every 2 days, set 2. If you order and receive every day, leave 0.",
    "Combien de semaines récentes servent à estimer les ventes habituelles.": "How many recent weeks are used to estimate usual sales.",
    "Part des ventes de l'an dernier, à la même période, dans la prévision. 0 % = on l'ignore. Utile pour les produits de saison.": "Share of last year's sales for the same period in the forecast. 0% = ignore it. Useful for seasonal products.",
    "Tape ton **identifiant** et le **code à 6 chiffres** affiché par ton application d'authentification. Il n'y a pas de mot de passe : le code change toutes les 30 secondes.": "Type your **login ID** and the **6-digit code** shown by your authenticator app. There is no password: the code changes every 30 seconds.",
    "La sécurité n'est pas configurée. Dans le terminal, lance : python setup_securite.py": "Security is not set up. In the terminal, run: python setup_securite.py",
    "Lecture Excel impossible sur cet ordinateur. Enregistre le fichier en CSV (Fichier > Enregistrer sous > CSV) puis dépose-le ici.": "Excel cannot be read on this computer. Save the file as CSV (File > Save as > CSV) and upload it here.",
    "Dépose ici le fichier des ventes et des stocks. L'appli le lit, vérifie les colonnes, puis refait toutes les analyses et la commande avec ce fichier.": "Upload the sales and stock file here. The app reads it, checks the columns, then redoes all analyses and the order with this file.",
    "Pour que l'appli envoie le PDF joint toute seule, crée le fichier envoi_mail.json (voir la section « Envoi par e-mail » du guide). Sans lui, le message part sans PDF.": "For the app to send the PDF attached by itself, create the envoi_mail.json file (see the 'Email sending' section of the guide). Without it, the message is sent without the PDF.",
    "Début / fin de saison = la saison commence ou se termine dans les 30 prochains jours. Les mois viennent de saisons.csv, modifiable.": "Season start / end = the season starts or ends within the next 30 days. Months come from saisons.csv, which you can edit.",
    "Axe horizontal : 0 = la semaine qui vient de finir, -1 = la semaine d'avant, etc.": "Horizontal axis: 0 = the week that just ended, -1 = the week before, etc.",
    "Limites : les ventes du fichier sont plafonnées par le stock disponible. Sur des données simulées, ce résultat ne prouve rien. L'économie nette = pertes évitées - marge perdue.": "Limits: file sales are capped by available stock. On simulated data, this result proves nothing. Net saving = losses avoided - margin lost.",
    "La fiche PDF est en pièce jointe.": "The PDF sheet is attached.",
    "La fiche PDF est à joindre à ce message (bouton « Télécharger la fiche »).": "The PDF sheet must be attached to this message (use the 'Download the sheet' button).",
    "La liste se filtre pendant que tu tapes. Choisis un produit pour saisir sa perte.": "The list filters as you type. Choose a product to log its loss.",
    "Choisis un produit pour voir son stock, ses ventes, la saison, l'an dernier et la recommandation.": "Choose a product to see its stock, sales, season, last year and the recommendation.",
}

# Morceaux de texte : (français, anglais). Trié automatiquement du plus long au plus court.
FRAGMENTS = [
    # --- Onglets et titres
    ("Saisir les pertes", "Log losses"), ("Comptage du stock", "Stock count"),
    ("Ma commande finale", "My final order"), ("Importer des données", "Import data"),
    ("Tableau de bord", "Dashboard"), ("Recommandation et alertes", "Recommendation and alerts"),
    ("Fiche produit", "Product sheet"), ("Calendrier des saisons", "Season calendar"),
    ("Saisons autour du", "Seasons around"), ("Saisons", "Seasons"), ("Simulation", "Simulation"),
    ("Analyses", "Analyses"), ("Alertes", "Alerts"), ("Réglages avancés", "Advanced settings"),
    ("Colonnes attendues dans le fichier", "Expected columns in the file"),
    ("Importer les données de ton magasin", "Import your store data"),
    ("Servata Fructus", "Servata Fructus"),
    # --- Connexion
    ("Se déconnecter", "Sign out"), ("Se connecter", "Sign in"), ("Connexion", "Sign in"),
    ("Code à 6 chiffres", "6-digit code"), ("ton identifiant", "your login ID"),
    ("Identifiant ou code incorrect.", "Login ID or code is incorrect."),
    ("Trop d'essais ratés : accès bloqué pendant ", "Too many failed attempts: access blocked for "),
    ("Trop d'essais ratés. Réessaie dans ", "Too many failed attempts. Try again in "),
    (" minute(s).", " minute(s)."), (" minutes.", " minutes."),
    ("Identifiant", "Login ID"),
    # --- Import
    ("Fichier à analyser (CSV ; Excel si l'option est installée)", "File to analyse (CSV; Excel if the option is installed)"),
    ("Utiliser ce fichier pour les analyses", "Use this file for the analyses"),
    ("Revenir au fichier d'origine", "Go back to the original file"),
    ("Le fichier importé est utilisé pour les analyses.", "The imported file is used for the analyses."),
    ("Fichier importé. Les analyses sont à jour.", "File imported. The analyses are up to date."),
    ("Retour au fichier d'origine.", "Back to the original file."),
    ("Fichier valide : ", "Valid file: "), ("lignes", "rows"), ("Colonnes manquantes dans le fichier : ", "Missing columns in the file: "),
    ("Colonnes manquantes : ", "Missing columns: "),
    ("Le fichier n'a pas pu être lu", "The file could not be read"), ("n'a pas pu être lu", "could not be read"),
    ("Il n'a pas été modifié.", "It was not changed."), ("Le fichier n'a pas été utilisé.", "The file was not used."),
    ("n'a pas été utilisé.", "was not used."),
    ("Les données ne sont pas exploitables", "The data cannot be used"),
    ("Aucune donnée trouvée. Dépose un fichier dans l'onglet « Importer des données ».", "No data found. Upload a file in the 'Import data' tab."),
    ("Reviens au fichier d'origine dans l'onglet « Importer des données ».", "Go back to the original file in the 'Import data' tab."),
    ("Importe le fichier à jour dans l'onglet « Importer des données ».", "Import the up-to-date file in the 'Import data' tab."),
    ("Les ventes s'arrêtent au", "Sales stop on"), ("Ventes à jour jusqu'au", "Sales up to date until"),
    ("Les commandes proposées peuvent être anciennes.", "The proposed orders may be out of date."),
    ("Importe un fichier plus récent pour les voir ici.", "Import a more recent file to see them here."),
    ("saisie(s) ne correspondent à aucune date du fichier.", "entry(ies) match no date in the file."),
    ("Colonnes", "Columns"),
    # --- Saisie des pertes
    ("Pertes et dons du", "Losses and donations on"), ("Tu saisis les pertes du", "You are logging losses for"),
    (", et non d'aujourd'hui.", ", not today."), ("Rien d'enregistré pour ce jour.", "Nothing logged for this day."),
    ("Produits déjà saisis aujourd'hui :", "Products already logged today:"),
    ("Tape les premières lettres…", "Type the first letters…"),
    ("Saisir en", "Enter in"), ("Quantité (kg)", "Quantity (kg)"), ("Nombre de pièces", "Number of pieces"),
    ("Équivalent : ", "Equivalent: "), (" € au prix d'achat", " € at purchase price"),
    ("Quantité inhabituelle : ", "Unusual quantity: "), ("alors que ", "while "), ("se vend environ ", "sells about "),
    (" kg par jour. Vérifie avant d'enregistrer.", " kg per day. Check before saving."),
    ("Indique d'abord une quantité supérieure à 0.", "First enter a quantity greater than 0."),
    ("Choisis d'abord la ligne à supprimer.", "First choose the line to delete."),
    ("Saisie supprimée.", "Entry deleted."), ("Supprimer une saisie", "Delete an entry"),
    ("Choisir la ligne", "Choose the line"), ("Changer de produit", "Change product"),
    ("Enregistrer le comptage", "Save count"), ("Enregistrer", "Save"), ("enregistré.", "saved."),
    ("Supprimer", "Delete"), ("Quantité", "Quantity"), ("Heure", "Time"), ("Motif", "Reason"),
    ("Pertes", "Losses"), ("Kilos perdus", "Kilograms lost"), ("Pièces perdues", "Pieces lost"),
    ("Dons (cartons)", "Donations (cartons)"), ("Dons (30 jours)", "Donations (30 days)"), ("Dons", "Donations"),
    ("Invendu (date dépassée)", "Unsold (past date)"), ("Invendu (maturité ou date dépassée)", "Unsold (ripeness or past date)"),
    ("Abîmé (réception ou manipulation)", "Damaged (receipt or handling)"), ("Don à une association", "Donation to an association"),
    ("Autre", "Other"),
    ("Date du comptage", "Count date"), ("Date", "Date"),
    # --- Comptage
    ("Compter en", "Count in"), ("Stock attendu (", "Expected stock ("), ("Stock compté (", "Counted stock ("),
    ("Rien à enregistrer : saisis au moins un stock compté.", "Nothing to save: enter at least one counted stock."),
    ("produit(s) comptés.", "product(s) counted."),
    ("Écarts de comptage (casse, vol ou erreur de saisie ?)", "Count gaps (breakage, theft or entry error?)"),
    ("Écart (cartons)", "Gap (cartons)"), ("Théorique (cartons)", "Theoretical (cartons)"), ("Compté (cartons)", "Counted (cartons)"),
    ("Stock (cartons)", "Stock (cartons)"), ("Cartons", "Cartons"), ("Kilos", "Kilograms"),
    ("Pièces", "Pieces"),
    # --- Commande finale
    ("Commande pour le", "Order for"), ("Remettre la recommandation", "Restore recommendation"),
    ("Prévision demain (cartons)", "Tomorrow forecast (cartons)"), ("Conseil (cartons)", "Advice (cartons)"),
    ("Ta commande (cartons)", "Your order (cartons)"), ("Score de ta commande", "Your order score"),
    ("Score de la commande : ", "Order score: "), ("Aucun carton commandé.", "No cartons ordered."),
    ("Points à vérifier :", "Points to check:"), ("Points à vérifier", "Points to check"),
    ("… et {} autre(s), voir la fiche PDF.", "… and {} more, see the PDF sheet."),
    ("Adresse e-mail du destinataire", "Recipient email address"),
    ("Cette adresse e-mail ne semble pas correcte.", "This email address does not look right."),
    ("Télécharger la fiche (PDF)", "Download the sheet (PDF)"),
    ("Envoyer la commande avec le PDF", "Send the order with the PDF"),
    ("Tape une adresse e-mail valide pour activer l'envoi.", "Enter a valid email address to enable sending."),
    ("Ouvrir mon e-mail (sans PDF)", "Open my email (without PDF)"),
    ("Le message n'a pas pu être envoyé : ", "The message could not be sent: "),
    ("Commande envoyée à ", "Order sent to "), ("avec la fiche PDF.", "with the PDF sheet."),
    ("Commande fruits et légumes", "Fruit and vegetable order"),
    ("Bonjour,", "Hello,"), ("Voici notre commande fruits et légumes du", "Here is our fruit and vegetable order of"),
    ("Total : ", "Total: "), ("(achat).", "(purchase)."), ("Cordialement", "Best regards"),
    ("Score : ", "Score: "), (" / 100", " / 100"), ("Commande établie le", "Order established on"),
    ("Commande fruits et légumes du", "Fruit and vegetable order of"),
    ("Commande établie le", "Order established on"),
    ("Commande bénéfique", "Beneficial order"), ("Commande moyenne : à améliorer", "Average order: to improve"),
    ("Commande mauvaise : elle risque de créer des pertes ou des ruptures", "Poor order: it may create losses or stock-outs"),
    ("Pas assez d'historique pour juger.", "Not enough history to judge."),
    ("pas assez d'historique pour ce produit", "not enough history for this product"),
    ("risque de rupture : il faut environ", "risk of stock-out: about"),
    ("risque de gaspillage : un carton est trop grand pour une demande de", "risk of waste: a carton is too big for a demand of"),
    ("la saison baisse : tu commandes plus que nécessaire", "the season is falling: you order more than needed"),
    ("la saison monte : tu commandes moins que nécessaire", "the season is rising: you order less than needed"),
    ("ce produit perd", "this product loses"), ("de ce qui est reçu : ne commande pas plus", "of what is received: do not order more"),
    ("tu commandes", "you order"), ("la recommandation est de", "the recommendation is"),
    ("Mesurer les pertes en", "Measure losses in"), ("Score de 0 à 100", "Score from 0 to 100"),
    ("Pertes et dons", "Losses and donations"),
    # --- Fiche produit et recommandation
    ("Recommandation pour le", "Recommendation for"), ("Cartons conseillés", "Recommended cartons"),
    ("Cartons habituels", "Usual cartons"), ("Coût estimé", "Estimated cost"),
    ("Valeur du stock de départ", "Starting stock value"), ("Valeur du stock", "Stock value"),
    ("Seulement les produits à commander", "Only products to order"), ("État du stock", "Stock status"),
    ("État", "Status"), ("Réf. an dernier (cartons)", "Last year ref. (cartons)"),
    ("À commander (cartons)", "To order (cartons)"), ("Habituel (cartons)", "Usual (cartons)"),
    ("Coût (€)", "Cost (€)"), ("Jours de stock", "Days of stock"), ("Télécharger la recommandation (CSV)", "Download recommendation (CSV)"),
    ("Produit (tape pour chercher)", "Product (type to search)"), ("Ex : banane, tomate, fraise…", "E.g. banana, tomato, strawberry…"),
    ("Stock de départ", "Starting stock"), ("Ventes / jour (7 j)", "Sales / day (7 d)"),
    ("Prévision demain", "Tomorrow forecast"), ("Pourquoi cette recommandation ?", "Why this recommendation?"),
    ("Ventes de ce jour de la semaine sur les", "Sales on this weekday over the last"),
    ("dernières semaines", "weeks"), ("Même période l'an dernier", "Same period last year"),
    ("ajustée à la tendance", "adjusted to the trend"), ("Prévision retenue", "Forecast used"),
    ("On vise", "Target"), ("jour(s) de stock avec", "day(s) of stock with"), ("de marge", "margin"),
    ("dont", "including"), ("jour(s) de délai de livraison", "day(s) of lead time"), ("il manque", "missing"),
    ("soit", "i.e."), ("Saison : l'an dernier, les ventes ont évolué de", "Season: last year, sales changed by"),
    ("sur les 4 semaines qui suivent cette date.", "over the 4 weeks after this date."),
    ("Ventes des 12 dernières semaines (cartons / semaine)", "Sales over the last 12 weeks (cartons / week)"),
    ("Cartons perdus (30 j)", "Cartons lost (30 d)"), ("Cartons perdus", "Cartons lost"),
    ("Jours de rupture (30 j)", "Stock-out days (30 d)"), ("Jours de rupture", "Stock-out days"),
    ("Pertes (30 jours)", "Losses (30 days)"), ("10 derniers jours", "Last 10 days"),
    ("Cartons commandés", "Cartons ordered"), ("Ventes (cartons)", "Sales (cartons)"),
    ("Pertes (cartons)", "Losses (cartons)"), ("Pertes (pièces)", "Losses (pieces)"), ("Pertes (€)", "Losses (€)"),
    ("Stock du soir (cartons)", "Evening stock (cartons)"), ("Rupture", "Stock-out"),
    ("Pertes réelles (€)", "Actual losses (€)"), ("Pertes avec l'appli (€)", "Losses with the app (€)"),
    ("Pertes réelles", "Actual losses"), ("Pertes avec l'appli", "Losses with the app"),
    ("Ventes manquées (marge)", "Missed sales (margin)"), ("Économie nette", "Net saving"),
    ("Commandes actuelles", "Current orders"), ("Avec l'appli", "With the app"),
    ("Nombre de jours simulés", "Number of simulated days"), ("Perte moyenne / jour", "Average loss / day"),
    ("Taux de perte (kg)", "Loss rate (kg)"), ("Ruptures (produit-jours)", "Stock-outs (product-days)"),
    ("Santé du stock pour le", "Stock health for"), ("Ruptures récentes", "Recent stock-outs"),
    ("Surstock", "Overstock"), ("Ne sort pas / en baisse", "Not selling / declining"), ("Pas de ventes", "No sales"),
    ("Stock normal", "Normal stock"), ("Normal", "Normal"),
    ("Pertes par jour de la semaine (", "Losses per weekday ("), ("Pertes par jour (", "Losses per day ("),
    ("15 produits qui perdent le plus (", "15 products losing the most ("),
    ("Stock total en fin de journée (cartons)", "Total stock at end of day (cartons)"),
    ("Période", "Period"), ("7 derniers jours", "last 7 days"), ("30 derniers jours", "last 30 days"),
    ("Toute la période", "Whole period"), ("Cette année", "This year"),
    ("Euros (€)", "Euros (€)"), ("Variation attendue", "Expected change"),
    ("Ce que l'an dernier annonce pour les 4 prochaines semaines", "What last year announces for the next 4 weeks"),
    ("4 dernières semaines, an dernier (cartons/jour)", "Last 4 weeks, last year (cartons/day)"),
    ("4 semaines suivantes, an dernier (cartons/jour)", "Next 4 weeks, last year (cartons/day)"),
    ("Saisons : ce que l'an dernier nous apprend", "Seasons: what last year tells us"),
    ("Produits qui ne sortent pas ou en baisse", "Products not selling or declining"),
    ("Pertes élevées (14 derniers jours)", "High losses (last 14 days)"),
    ("Aucune alerte.", "No alert."), ("… et {} autre(s).", "… and {} more."),
    ("l'an dernier, les ventes ont monté de", "last year, sales rose by"),
    ("l'an dernier, les ventes ont baissé de", "last year, sales fell by"),
    ("sur les 4 semaines suivantes.", "over the next 4 weeks."),
    ("Prévois des cartons en plus.", "Plan extra cartons."), ("Réduis tes commandes.", "Reduce your orders."),
    ("jour(s) de rupture sur les 14 derniers jours.", "stock-out day(s) over the last 14 days."),
    ("Stock actuel", "Current stock"), ("ventes prévues", "forecast sales"),
    ("ventes en baisse de", "sales down by"), ("par rapport aux 2 semaines d'avant", "compared with the 2 previous weeks"),
    ("jour(s) de ventes.", "day(s) of sales."), ("jours de stock, durée de vie", "days of stock, shelf life"),
    ("des quantités reçues perdues sur 14 jours", "of received quantities lost over 14 days"),
    ("Stock de départ", "Starting stock"), ("Stock", "Stock"),
    ("Prévision", "Forecast"),
    ("Semaines d'historique récent", "Weeks of recent history"),
    ("Marge de sécurité (%)", "Safety margin (%)"), ("Jours de stock visés", "Target days of stock"),
    ("Délai de livraison (jours à couvrir)", "Delivery lead time (days to cover)"),
    ("Poids de l'an dernier (%)", "Weight of last year (%)"),
    ("Écarts", "Gaps"), ("Valeur", "Value"),
    # --- Saisons
    ("Début de saison", "Season start"), ("Fin de saison", "Season end"),
    ("En saison", "In season"), ("Hors saison", "Out of season"),
    ("Variation", "Change"), ("Saison", "Season"),
    # --- Dates et jours, mois
    ("lundi", "Monday"), ("mardi", "Tuesday"), ("mercredi", "Wednesday"), ("jeudi", "Thursday"),
    ("vendredi", "Friday"), ("samedi", "Saturday"), ("dimanche", "Sunday"),
    ("janv.", "Jan."), ("févr.", "Feb."), ("mars", "Mar."), ("avr.", "Apr."), ("mai", "May"), ("juin", "Jun."),
    ("juil.", "Jul."), ("août", "Aug."), ("sept.", "Sep."), ("oct.", "Oct."), ("nov.", "Nov."), ("déc.", "Dec."),
    # --- Divers
    ("Recommandation", "Recommendation"), ("Commande", "Order"), ("commande", "order"),
    ("Produits qui", "Products that"), ("Produit", "Product"), ("produits", "products"), ("produit(s)", "product(s)"),
    ("produit", "product"), ("Catégorie", "Category"), ("Total", "Total"),
    ("pièce(s)", "piece(s)"), ("pièces", "pieces"), ("pièce", "piece"),
    ("carton(s)", "carton(s)"), ("cartons", "cartons"), ("carton", "carton"),
    ("jour(s)", "day(s)"), ("jours", "days"), ("jour", "day"),
    ("semaine(s)", "week(s)"), ("semaines", "weeks"), ("semaine", "week"),
    ("minute(s)", "minute(s)"), ("Ventes", "Sales"), ("ventes", "sales"), ("Ventes / jour", "Sales / day"),
    ("Prix", "Price"), ("par jour", "per day"), ("par an", "per year"),
    ("Simulation", "Simulation"), ("Jugement", "Judgement"),
    ("Pertes et dons du", "Losses and donations on"),
    ("Une", "One"), ("Oui", "Yes"), ("Non", "No"),
    ("Rechercher", "Search"), ("Télécharger", "Download"), ("Importer", "Import"),
    ("Fichier", "File"), ("Aucune", "No"),
    ("Mot de passe", "Password"), ("e-mail", "email"),
    ("Coût", "Cost"), ("Écart", "Gap"), ("Surveiller", "Watch"),
    ("Nom", "Name"),
    ("Semaine", "Week"),
    # --- Ponctuation française et fin de liste
    ("Jours de stock à garder", "Days of stock to keep"), ("Jours de livraison à anticiper", "Delivery days to plan for"),
    ("Semaines prises en compte", "Weeks taken into account"), ("Influence de l'an dernier (%)", "Influence of last year (%)"),
    ("Peu de gaspillage", "Less waste"), ("Équilibré (recommandé)", "Balanced (recommended)"), ("Éviter les ruptures", "Avoid stock-outs"),
    ("Stock à garder (%)", "Stock to keep (%)"), ("Objectif de ventes par rapport à l'an dernier (%)", "Sales target vs last year (%)"),
    ("Cartons et pièces", "Cartons and pieces"), ("Cartons comptés", "Cartons counted"), ("Pièces comptées", "Pieces counted"),
    ("Légumes", "Vegetables"), ("Fruits", "Fruit"),
    (" : ", ": "), ("… et ", "… and "), ("autre(s).", "more."), ("autre(s)", "more"),
]

# Plus longs d'abord, pour que « Pertes réelles » soit traité avant « Pertes ».
_FRAGMENTS_TRIES = sorted(FRAGMENTS, key=lambda p: len(p[0]), reverse=True)
def _motif(fr, en):
    """Frontière de mot seulement là où le fragment commence ou finit par une lettre."""
    debut = r"(?<!\w)" if fr[0].isalnum() else ""
    fin = r"(?!\w)" if fr[-1].isalnum() else ""
    return re.compile(debut + re.escape(fr) + fin), en


_MOTIFS = [_motif(fr, en) for fr, en in _FRAGMENTS_TRIES if fr]


@functools.lru_cache(maxsize=8192)
def traduire(texte):
    """Traduit un texte affiché, en anglais uniquement (le français est renvoyé tel quel)."""
    if not isinstance(texte, str) or not texte:
        return texte
    if texte in EXACT and EXACT[texte]:
        return EXACT[texte]
    out = texte
    for motif, en in _MOTIFS:
        out = motif.sub(en, out)
    return out


def langue_courante():
    """« en » si l'utilisateur a choisi English, sinon « fr »."""
    try:
        import streamlit as st
        return "en" if st.session_state.get("langue") == LANGUE_EN else "fr"
    except Exception:
        return "fr"


def t(texte, langue=None):
    """Traduit si la langue est l'anglais. langue : « fr » ou « en » (sinon celle de l'écran)."""
    langue = langue or langue_courante()
    return traduire(texte) if langue == "en" else texte


# ------------------------------------------------------------------
# Pose de la traduction sur les fonctions Streamlit
# ------------------------------------------------------------------
_ARGS_TEXTE = ("markdown", "caption", "subheader", "title", "header", "info", "warning", "error", "success",
               "button", "form_submit_button", "popover", "slider", "download_button", "link_button", "expander", "text_input", "number_input",
               "date_input", "selectbox", "radio", "multiselect", "checkbox", "file_uploader", "toast")
_LISTE_CHOIX = ("selectbox", "radio", "multiselect")


_NE_PAS_TRADUIRE = {"Produit"}   # noms de produits : jamais traduits


def _preparer_tableau(df, config, traduire_valeurs):
    """Prépare un tableau pour l'affichage en anglais.
    Renvoie (affichage, config traduite, colonnes d'origine). Les données d'origine ne sont pas modifiées."""
    cols = list(df.columns)
    noms = [traduire(c) if isinstance(c, str) else c for c in cols]
    if len(set(map(str, noms))) != len(noms):  # deux noms identiques après traduction : on garde les originaux
        noms = cols
    affichage = df.copy()
    affichage.columns = noms
    for i, c in enumerate(cols):
        if traduire_valeurs(c) and c not in _NE_PAS_TRADUIRE:
            affichage.iloc[:, i] = affichage.iloc[:, i].map(
                lambda v: traduire(v) if isinstance(v, str) else v)
    correspondance = dict(zip(cols, noms))
    nouvelle = {}
    for cle, v in (config or {}).items():
        if isinstance(v, dict):
            v = dict(v)
            for champ in ("label", "help"):
                if isinstance(v.get(champ), str):
                    v[champ] = traduire(v[champ])
        nouvelle[correspondance.get(cle, cle)] = v
    return affichage, nouvelle, correspondance


def _envelopper(fonction, nom):
    @functools.wraps(fonction)
    def versionnee(*args, **kwargs):
        if langue_courante() != "en":
            return fonction(*args, **kwargs)
        # Quand c'est une méthode (ex. colonne.radio), Python passe l'objet en premier : on le met de côté.
        from streamlit.delta_generator import DeltaGenerator
        objet = []
        if args and isinstance(args[0], DeltaGenerator):
            objet, args = [args[0]], args[1:]
        args = list(args)
        resultat_a_corriger = None
        if nom == "write":
            args = [traduire(a) if isinstance(a, str) else a for a in args]
        elif nom == "tabs" and args and isinstance(args[0], (list, tuple)):
            args[0] = [traduire(x) for x in args[0]]
        elif nom == "metric":
            if args and isinstance(args[0], str):
                args[0] = traduire(args[0])
            if len(args) > 1 and isinstance(args[1], str):
                args[1] = traduire(args[1])
            if isinstance(kwargs.get("delta"), str):
                kwargs["delta"] = traduire(kwargs["delta"])
        elif nom in ("dataframe", "data_editor", "table") and args:
            try:
                import pandas as pd
            except Exception:
                pd = None
            if pd is not None and isinstance(args[0], pd.DataFrame):
                df = args[0]
                editable = nom == "data_editor"
                # Un tableau modifiable garde ses valeurs d'origine (on ne traduit que les colonnes en lecture seule).
                desactivees = kwargs.get("disabled")
                if isinstance(desactivees, bool):
                    desactivees = list(df.columns) if desactivees else []
                desactivees = set(desactivees or [])
                traduire_valeurs = (lambda c: c in desactivees) if editable else (lambda c: True)
                affichage, cfg, corresp = _preparer_tableau(df, kwargs.get("column_config"), traduire_valeurs)
                args[0] = affichage
                kwargs["column_config"] = cfg
                if desactivees and "disabled" in kwargs and isinstance(kwargs["disabled"], list):
                    kwargs["disabled"] = [corresp.get(c, c) for c in kwargs["disabled"]]
                if isinstance(kwargs.get("column_order"), list):
                    kwargs["column_order"] = [corresp.get(c, c) for c in kwargs["column_order"]]
                if editable:
                    resultat_a_corriger = (df, list(corresp.keys()), traduire_valeurs)
        elif nom in ("line_chart", "bar_chart", "area_chart") and args:
            try:
                import pandas as pd
                donnees = args[0]
                if isinstance(donnees, pd.DataFrame):
                    args[0] = donnees.rename(columns=lambda c: traduire(c) if isinstance(c, str) else c)
                elif isinstance(donnees, pd.Series) and isinstance(donnees.name, str):
                    args[0] = donnees.rename(traduire(donnees.name))
            except Exception:
                pass
        elif args and isinstance(args[0], str) and nom in _ARGS_TEXTE:
            args[0] = traduire(args[0])
        for cle in ("label", "placeholder", "help", "body"):
            if isinstance(kwargs.get(cle), str):
                kwargs[cle] = traduire(kwargs[cle])
        if nom in _LISTE_CHOIX and "format_func" not in kwargs:
            kwargs["format_func"] = lambda option: traduire(option) if isinstance(option, str) else option
        resultat = fonction(*objet, *args, **kwargs)
        if resultat_a_corriger is not None:
            resultat = _retablir_tableau(resultat, *resultat_a_corriger)
        return resultat
    versionnee._traduit = True
    return versionnee


def _retablir_tableau(resultat, df, cols, traduire_valeurs):
    """Remet les noms de colonnes et les valeurs d'origine dans le tableau modifié par l'utilisateur."""
    try:
        import pandas as pd
        if not isinstance(resultat, pd.DataFrame) or resultat.shape[1] != df.shape[1]:
            return resultat
        resultat = resultat.copy()
        resultat.columns = list(df.columns)
        for c in df.columns:
            if traduire_valeurs(c) and c not in _NE_PAS_TRADUIRE and len(resultat) == len(df):
                resultat[c] = df[c].to_numpy()
        return resultat
    except Exception:
        return resultat


_DEJA_FAIT = False


def installer():
    """À appeler une fois, au tout début de l'appli : traduit les textes Streamlit affichés en anglais."""
    global _DEJA_FAIT
    if _DEJA_FAIT:
        return
    import streamlit as st
    from streamlit.delta_generator import DeltaGenerator

    noms = _ARGS_TEXTE + ("write", "tabs", "metric", "dataframe", "data_editor", "table",
                          "line_chart", "bar_chart", "area_chart")
    for nom in noms:
        methode = getattr(DeltaGenerator, nom, None)
        if methode is not None and not getattr(methode, "_traduit", False):
            setattr(DeltaGenerator, nom, _envelopper(methode, nom))
        fonction = getattr(st, nom, None)
        if fonction is not None and not getattr(fonction, "_traduit", False):
            setattr(st, nom, _envelopper(fonction, nom))
    _DEJA_FAIT = True
