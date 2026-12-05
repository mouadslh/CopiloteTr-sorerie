# Décisions techniques

## 2026-11-23 — Noms des paramètres légaux

- Contexte : le cadrage mélange `majoration_par_mois_sup` et `majoration_mensuelle`, ainsi que `delai_defaut_jours` et `delai_defaut`.
- Choix : les noms YAML canoniques sont `majoration_par_mois_sup` et `delai_defaut_jours` ; le code les utilise sans alias.
- Alternatives rejetées : garder des alias implicites, qui cacheraient les écarts de configuration.

## 2026-11-23 — Résultats avec traçabilité

- Contexte : chaque calcul légal doit expliquer règle, paramètre et date d'effet.
- Choix : les fonctions retournent des objets typés contenant valeur et `TraceLegale` ; les paramètres sont chargés explicitement et la trace identifie leur date d'effet.
- Alternatives rejetées : état global et accès fichier depuis les fonctions pures.

## 2026-11-23 — Mois de retard et arrondi

- Contexte : convention temporaire définie par le prompt.
- Choix : mois entamé = plafond du nombre de jours divisé par 30 ; aucun mois de retard produit une amende nulle ; amende monétaire arrondie à 2 décimales avec `ROUND_HALF_UP`.
- Alternatives rejetées : calculs en float ou mois calendaires implicites.

## 2026-11-23 — Lecture Excel sans moteur supplementaire

- Contexte : le MVP autorise pandas mais limite les dependances et ne liste pas openpyxl.
- Choix : CSV via pandas et XLSX via une lecture locale minimale avec `zipfile` et XML de la bibliotheque standard ; seuls les fichiers `.xlsx` sont pris en charge.
- Alternatives rejetees : ajouter openpyxl/xlrd au MVP ou convertir des montants en float lors de l'import.

## 2026-11-23 — Donnees et audit

- Contexte : SQLite, traçabilite et jeu de demonstration reduit.
- Choix : les montants sont stockes en texte decimal dans SQLite ; les ajouts/modifications de facture et de parametre ecrivent une entree d'audit. Le jeu central comporte 35 lignes CSV.
- Alternatives rejetees : stocker les montants en REAL ou inclure les factures de validation bruitées dans le jeu importe automatiquement.

## 2026-11-23 — Retards payes avant echeance

- Contexte : le retard est defini comme date de paiement moins echeance legale.
- Choix : conserver les retards negatifs lorsqu'un paiement intervient avant l'echeance ; les profils ne tronquent pas les paiements anticipes a zero.
- Alternatives rejetees : borner tous les retards a zero, ce qui ferait perdre l'information de paiement anticipe.

## 2026-11-29 — Solde minimum intrajournalier

- Contexte : un decaissement et un encaissement peuvent survenir le meme jour ; le test Atlas doit faire ressortir le besoin temporaire de financement avant le reglement client.
- Choix : appliquer les sorties avant les encaissements du jour et conserver pour chaque date le solde d'ouverture, le minimum intrajournalier et le solde de cloture. Le premier deficit se base sur le minimum intrajournalier.
- Alternatives rejetees : compenser uniquement les flux journaliers nets, ce qui masquerait un creux de liquidite le jour d'une echeance.

## 2026-11-29 — Courriers statiques

- Contexte : les relances doivent être déterministes et ne pas contenir de texte libre généré.
- Choix : trois modèles Jinja2 fixes ; le rendu exige les variables prévues et ajoute systématiquement une mention d'estimation et de relecture avant export PDF.
- Alternatives rejetées : rédaction automatique libre ou envoi direct au client.

## 2026-11-29 — Lecture et validation humaine des PDF

- Contexte : l'extraction automatique peut fournir des champs erronés ou incomplets.
- Choix : extraire uniquement des candidats et des scores de confiance ; l'écran permet de corriger les champs et demande une confirmation explicite avant l'insertion dans SQLite. OCR reste optionnel.
- Alternatives rejetées : faire entrer automatiquement une facture extraite dans les calculs.

## 2026-11-29 — Export Excel sans moteur ajouté

- Contexte : l'export XLSX est demandé mais `openpyxl` n'est pas une dépendance autorisée du MVP.
- Choix : générer un classeur XLSX minimal avec `zipfile` et XML standard ; les montants restent des cellules numériques dans le classeur.
- Alternatives rejetées : ajout d'une dépendance ou export CSV présenté comme un fichier Excel.

## 2026-11-29 — Données de démonstration locales

- Contexte : fournir un tableau de bord immédiatement présentable sans compte ni API.
- Choix initial : le prototype chargeait le jeu fictif Atlas en local pour la démonstration. Ce comportement est remplacé dans Tadbir : une PME créée par l'administrateur commence avec une base métier vide, isolée des autres entreprises. Atlas sert aux tests et démonstrations du moteur, pas à initialiser une vraie PME.
- Alternatives rejetées : dépendre d'un service distant ou recalculer le tableau de bord uniquement depuis des fichiers de démonstration après validation d'une facture.
