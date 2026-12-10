# Servata Fructus (prototype v3)

## Installation (une seule fois)
1. Installe **Python** (python.org) : coche « Add Python to PATH ».
2. Dans VS Code : *Fichier > Ouvrir un dossier* puis *Terminal > Nouveau terminal*.
3. Tape :
```
python -m venv .venv
.venv\Scripts\activate          (Windows)
source .venv/bin/activate       (Mac / Linux)
python -m pip install -r requirements.txt
```

## Connexion (une seule fois)
`python setup_securite.py` : choisis ton identifiant, scanne le QR code avec Google ou Microsoft Authenticator,
puis supprime `qr_code.png`. Pour changer de secret, relance la commande et réponds « oui ».
Ne partage jamais `securite.json` ni le QR code.
Après 5 erreurs, l'accès est bloqué 5 minutes (puis plus longtemps à chaque nouvelle série, 1 heure maximum).

## Lancer l'appli
`python -m streamlit run app.py`, puis ouvre http://localhost:8501. Ctrl + C pour arrêter.

## Les 3 onglets utiles
**1. Saisir les pertes** : tape les 3 premières lettres du produit, choisis-le, indique la quantité et le motif.
- *Invendu*, *Abîmé* : des pertes.
- *Don à une association* : pas une perte.
- Un message apparaît si la quantité est nulle, si le produit n'existe pas, ou si la quantité semble trop grande.

**2. Comptage du stock** : saisis le stock réel des produits comptés. Le dernier comptage remplace le stock théorique.

**3. Ma commande finale** :
- La recommandation est pré-remplie. Modifie la colonne « Ta commande (cartons) ».
- Ta saisie est gardée, même si tu changes d'onglet ou relances l'appli.
- Le **score** dit si la commande est bénéfique (80 et plus), à améliorer (60 à 79) ou mauvaise (moins de 60).
- Les **points à vérifier** s'affichent seulement en cas de problème.
- **Télécharger la fiche (PDF)** : la fiche de commande. **Préparer l'e-mail** : ouvre ton messagerie avec l'objet et le texte remplis. Joins le PDF au message.

## Comment est calculé le score
Le score sur 100 combine trois études, sur les 8 dernières semaines et les 30 derniers jours :
- **Stock (50 %)** : ta quantité couvre-t-elle la demande habituelle, sans rupture ni reste de plus d'un jour de vente ?
- **Saison (25 %)** : ta commande suit-elle la tendance de l'an dernier ? (On pénalise de commander plus quand la saison baisse, ou moins quand elle monte.)
- **Pertes passées (25 %)** : on pénalise de commander plus un produit qui perd plus de 5 % de ce qui est reçu.
Le score global pondère chaque produit par son chiffre d'affaires prévu.

## Saisons (`saisons.csv`)
Les mois de saison sont dans `saisons.csv` (produit, mois, source). Tu peux les modifier, en mettant les mois séparés par `;` (ex : `6;7;8`).
Les valeurs viennent du calendrier de saisonnalité de l'agence Bio (2025), converti en mois, avec les mois approximatifs.
Vérifie-les pour tes produits. Les produits absents de ce fichier gardent les valeurs du fichier de données.

## Stock de départ et délai
- Le stock de départ est le **dernier comptage** s'il existe, sinon le stock du fichier, moins les pertes et dons saisis depuis.
- **Délai de livraison** (Réglages avancés) : si ton fournisseur ne livre pas tous les jours, mets les jours à couvrir.

## Utiliser tes vrais chiffres
- Ton CSV doit avoir les mêmes colonnes que `donnees_realistes_fruits_legumes.csv`. Importe-le dans la barre latérale.
- Mets-le à jour régulièrement : s'il manque des jours, l'appli l'affiche.
- La durée de vie se règle dans la colonne `duree_vie_jours`.

## Limites
- Les données de test sont **simulées** : les résultats ne prouvent rien tant que tu n'utilises pas tes vraies données.
- Les colisages (`kg_par_carton`, `pieces_par_carton`) des données de test sont estimés.
- Le score ne connaît ni les promos à venir, ni la météo annoncée. Si tu as une bonne raison, garde ta commande.

## Tests
`python -m pytest -q`

## Nouveautés de la version 5 et 6

- **Onglet « Saisir les pertes »** : en haut, le total de la journée (pertes en €, cartons, pièces, dons) et la liste des saisies du jour. Tu peux supprimer une ligne.
- **Cartons ou pièces** : à chaque saisie, tu choisis en cartons ou en pièces. L'autre unité est calculée automatiquement à partir du nombre de pièces par carton. Les kilos ne servent plus qu'en interne.
- **Comptage du stock** : tu choisis l'unité de saisie (cartons, kilos ou pièces). Le stock est affiché en cartons.
- **Onglet « Analyses »** : tableau de bord, recommandation et alertes, fiche produit, saisons (avec calendrier) et simulation. Les chiffres sont en cartons ou en pièces.
- **Onglet « Ma commande finale »** : tape l'adresse e-mail du destinataire. Le bouton « Ouvrir l'e-mail » la remplit. Joins ensuite le PDF téléchargé. Le PDF ne montre plus de kilos.
- Le fichier `ma_commande.json` garde tes cartons modifiés (ignoré par Git).

## Nouveautés de la version 7

- **Pertes en kilos ou en pièces** : au moment de la saisie, tu choisis Kilos ou Pièces. L'autre unité est calculée.
- **Recherche qui se filtre en tapant** : la liste des produits se réduit pendant que tu écris.
- **Date** : la saisie part de la date d'aujourd'hui. Un message s'affiche si tu saisis pour un autre jour.
- **Alerte de retard** : si les ventes du fichier s'arrêtent depuis 2 jours ou plus, un avertissement indique la date de la dernière donnée et le nombre de jours manquants.
- **Onglet « Importer des données »** : dépose le fichier de ventes et de stock (CSV, ou Excel si l'option est installée). L'appli vérifie les colonnes, puis refait les analyses avec ce fichier. « Revenir au fichier d'origine » annule l'import.
- Pour l'Excel, installe l'option une fois avec `python -m pip install openpyxl`. Sinon, enregistre le fichier en CSV.

## Nouveautés de la version 8

- **Couleurs Monoprix** : rouge #E30613, blanc et noir. Elles sont réglées dans `.streamlit/config.toml` (section `[theme]`) et dans le PDF.
- Les messages (succès, avertissement, erreur) sont en blanc avec un liseré rouge. Les icônes (✅, ⚠️, ❌) gardent le sens du message.
- Le rouge #E30613 vient d'une charte graphique publiée par un graphiste ; Monoprix ne l'a pas confirmée publiquement. Si tu as la charte officielle, change les codes dans `config.toml`.

## Nouveautés de la version 9 et 10

- **Fond rouge Monoprix** (#E30613). Les zones de saisie, les listes et les messages restent blancs avec un texte noir, pour bien lire.
- **Connexion** : il n'y a pas de mot de passe. Tu tapes ton **identifiant** (🍓) et le **code à 6 chiffres** (🔑) affiché par ton application d'authentification. La carte de connexion est blanche, encadrée de noir.

## Nouveautés de la version 11

- **Style sobre Monoprix** : fond noir, texte blanc, rouge #E30613 en accent (boutons, onglets, bordures). Les zones de saisie et les messages restent blancs avec un texte noir.

## Nouveautés de la version 12

### Choix noir ou blanc
Dans l'appli, ouvre le menu ⋮ (en haut à droite) > **Settings** > **Theme**, puis choisis **Light** (blanc) ou **Dark** (noir). Le choix est gardé par le navigateur.

### Envoi par e-mail avec la fiche PDF
Un lien « mailto » ne peut pas joindre de fichier : sans configuration, le message part sans PDF. Pour envoyer le PDF joint directement depuis l'appli :

1. Copie `envoi_mail.exemple.json` et renomme la copie `envoi_mail.json`, dans le dossier de l'appli.
2. Remplace les valeurs par celles de **ton** compte e-mail :
   - `serveur` et `port` : Gmail = `smtp.gmail.com` et `587` ; Outlook/Microsoft 365 = `smtp.office365.com` et `587`.
   - `identifiant` et `expediteur` : ton adresse e-mail.
   - `mot_de_passe` : **pas ton mot de passe habituel**. Gmail exige un « mot de passe d'application » (compte Google > Sécurité > Validation en deux étapes > Mots de passe des applications). Pour une messagerie professionnelle, demande à ton service informatique la marche à suivre : le serveur SMTP peut être bloqué.
3. Relance l'appli. Dans l'onglet « Ma commande finale », le bouton **Envoyer la commande avec le PDF** envoie le message avec la fiche en pièce jointe.

Le fichier `envoi_mail.json` contient un mot de passe : ne le partage pas et ne le mets pas sur Git (il est déjà ignoré).

## Langue : Français ou English
- Sur la page de connexion, et ensuite dans la barre latérale, choisis « Français » ou « English ».
- Le choix reste en mémoire pendant la session, y compris après déconnexion.
- Le PDF et le message e-mail sont écrits dans la langue choisie.
- Les noms de produits et les données ne sont jamais traduits. Le français reste la langue de référence du code.
- Les textes anglais se trouvent dans le fichier i18n.py (dictionnaire EXACT et liste FRAGMENTS).
