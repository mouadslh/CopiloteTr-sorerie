# Tadbir — copilote de trésorerie pour PME marocaines

Tadbir aide une PME à suivre ses factures et paiements, estimer les retards clients et anticiper son solde de trésorerie sur 13 semaines. Le nom signifie « organisation / gestion » ; l’application rend les données plus lisibles pour préparer les décisions du dirigeant.

## Problématique

Une entreprise peut vendre et rester rentable tout en manquant de liquidités au mauvais moment. Les échéances clients, les retards et les dépenses prévues sont souvent suivis dans plusieurs fichiers. Cette dispersion rend difficile la détection précoce d’un déficit et la priorisation des relances.

## Solution

Tadbir rassemble les données de facturation et les mouvements prévus, calcule des échéances et profils de paiement par règles déterministes, puis présente trois projections quotidiennes (optimiste, médiane, pessimiste) sur 13 semaines. Des règles explicites signalent les situations à examiner. Les courriers sont des brouillons à vérifier par une personne ; l’application ne les envoie pas.

## Fonctionnement technique

- **Interface :** application monopage React 19 + Vite, en français, responsive, avec identité visuelle vert pistache et animations discrètes.
- **Serveur :** API JSON Flask. Le navigateur appelle l’API en same-origin et le serveur sert le bundle construit dans `frontend/dist`.
- **Accès :** un administrateur de plateforme crée les comptes des PME. Les utilisateurs PME doivent changer leur mot de passe provisoire à leur première connexion. Les mots de passe sont hachés ; les sessions utilisent un cookie HttpOnly et les écritures sont protégées par jeton CSRF.
- **Cloisonnement :** en local, registre SQLite et fichier SQLite distinct par PME. En hébergement, registre partagé dans le schéma `public` de PostgreSQL et schéma PostgreSQL séparé par PME. Flask choisit le backend avec `TADBIR_DATABASE_URL` ; les autorisations restent vérifiées côté serveur à chaque requête.
- **Moteur :** calculs Python et paramètres légaux versionnés en YAML ; montants décimaux pour éviter les arrondis binaires.
- **Parcours PME :** gestion des clients et factures, paiements partiels ou complets, solde bancaire actuel, flux entrants/sortants prévus et vue d’ensemble actualisée. Les paiements cumulés ne peuvent dépasser le TTC ; seul le reste dû alimente les prévisions.
- **Imports, exports et sauvegardes :** CSV, XLSX, UBL et factures PDF avec prévisualisation et validation humaine. Les PDF scannés passent par OCR local si Tesseract et le paquet optionnel sont présents. Depuis Importer, une PME peut télécharger ses factures CSV, un export JSON et une sauvegarde ZIP de sa base dédiée.
- **Récurrences et corrections :** les flux hebdomadaires, mensuels ou annuels génèrent jusqu’à 36 occurrences planifiées. Factures et flux peuvent être corrigés ; les paiements peuvent être corrigés par remplacement. Factures, paiements et flux peuvent être annulés avec motif sans suppression physique, avec recalcul des projections et journal d’audit.
- **Invitations et récupération de compte :** l’administrateur crée un compte PME avec un accès temporaire à changer à la première connexion. Les invitations et liens de récupération sont envoyés lorsque le relais SMTP est configuré ; un lien d’invitation expire après 48 heures, un lien de récupération après 30 minutes, et chacun ne s’utilise qu’une fois.
- **Déploiement Supabase :** PostgreSQL est utilisé lorsque `TADBIR_DATABASE_URL` contient l’URI Supabase Session pooler. Les données locales existantes se transfèrent avec `python -m app.db.migrer_postgres --source data/tadbir` ; le script demande l’URI de façon masquée si la variable d’environnement est absente.
- **Recommandations et courriers :** actions classées par règles explicites ; trois modèles de courrier exportés en brouillons PDF. Le montant restant dû est utilisé ; le PDF rappelle qu’il doit être relu. Aucun courrier n’est envoyé automatiquement.
- **Assistant IA :** API OpenRouter, modèle léger gratuit `liquid/lfm-3-1.7b:free` par défaut (configurable). Il explique les indicateurs de l’espace PME et les recommandations déterministes en lecture seule. Il ne modifie pas les données et ne remplace pas une vérification humaine. Un résumé financier est transmis au fournisseur cloud ; les informations du modèle indiquent que les prompts peuvent être conservés et utilisés pour entraîner les modèles Liquid.
- **Interactions et historique :** scénarios et horizons de projection sélectionnables, graphique animé dont les points ouvrent le détail d’une journée, cartes et lignes ouvrant leurs chiffres associés, fenêtres modales au-dessus de la page et historique d’activité séparé par PME. Les priorités produit se discutent dans le chat ; aucune page « À compléter » n’est imposée dans l’interface.

## Démarrage local

Prérequis : Python 3.11+, Node.js 18+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
cd frontend
npm install
npm run build
cd ..
flask --app app.web.app:create_app init-admin
flask --app app.web.app:create_app run --host 127.0.0.1 --port 5000
```

Ouvrir `http://127.0.0.1:5000`. La commande `init-admin` demande le nom, l’adresse e-mail et un mot de passe initial ; elle ne peut créer qu’un seul administrateur initial. Les données réelles locales sont écrites sous `data/tadbir/` (ignoré par Git). Pour développer l’interface avec rechargement à chaud, lancer dans deux terminaux : `flask --app app.web.app:create_app run --port 5000` à la racine et `npm run dev` depuis `frontend/` ; Vite relaie `/api` vers Flask.

Pour créer le compte PME d’exemple dans une base séparée, utiliser `flask --app app.web.app:create_app seed-pme-marocaine`. La commande affiche un mot de passe temporaire une seule fois ; le premier accès impose son changement. Le jeu est signalé dans l’interface comme fictif. Il comprend des factures ouvertes, soldées et partiellement réglées, des flux prévisionnels et des recommandations de relance.

Pour activer l’assistant, créer une clé sur [OpenRouter](https://openrouter.ai/keys) et la définir avec `OPENROUTER_API_KEY` dans le terminal qui lance Flask, ou la conserver dans `data/tadbir/.openrouter_api_key` (fichier local ignoré par Git, permissions restreintes). La variable d’environnement est prioritaire. Le modèle par défaut `liquid/lfm-3-1.7b:free` est un modèle compact de 1,7 milliard de paramètres proposé gratuitement sur OpenRouter ; les modèles gratuits ont des quotas de requêtes. Le fournisseur se configure avec `TADBIR_AI_PROVIDER` (OpenRouter par défaut), le modèle avec `TADBIR_AI_MODEL` et l’endpoint avec `TADBIR_AI_BASE_URL`. Les appels transmettent les résumés financiers au fournisseur cloud.

## Vérifications

```bash
pytest -q
ruff check .
cd frontend && npm run build
```

## Données de démonstration

Le générateur `data/generer_demo.py` crée un jeu fictif pour le moteur et ses tests. La commande `seed-pme-marocaine` crée explicitement un compte et des données fictives dans l’espace privé Atlas Menuiserie SARL. Les deux jeux sont distincts des autres entreprises. Ne présentez pas ces factures synthétiques comme des pièces comptables réelles et ne placez aucune vraie donnée client dans le dépôt.

## État et limites

Les phases moteur 0 à 6 et le parcours web Tadbir sont reliés : administration des PME, espaces isolés, clients, factures, paiements, flux prévus, projections, imports avec confirmation, recommandations et brouillons de courrier PDF.

Le périmètre fonctionnel local est relié. La mise en production publique demande encore une configuration d’hébergement : HTTPS, clé de session gérée par l’hébergeur, sauvegarde/restauration, supervision et revue de sécurité. Le serveur intégré de Flask sert au développement ; le projet inclut Waitress pour le déploiement WSGI derrière un proxy HTTPS.

Les paramètres et hypothèses métier sont documentés dans [docs/A_VALIDER.md](docs/A_VALIDER.md). Les estimations ne constituent pas un avis juridique ou fiscal.

## Architecture du dépôt

| Dossier | Rôle |
|---|---|
| [app/legal](app/legal/README.md) | Moteur de règles et paramètres versionnés |
| [app/ingestion](app/ingestion/README.md) | Validation, imports CSV/XLSX/UBL et extraction PDF |
| [app/db](app/db/README.md) | Dépôt métier, connexions SQLite/PostgreSQL et migration |
| [app/payeurs](app/payeurs/README.md) | Profils historiques des payeurs |
| [app/simulation](app/simulation/README.md) | Projections de trésorerie sur 13 semaines |
| [app/actions](app/actions/README.md) | Recommandations explicables |
| [app/courriers](app/courriers/README.md) | Modèles de relance et génération PDF |
| [app/web](app/web/README.md) | API, accès et cloisonnement par PME |
| [app/ui](app/ui/README.md) | Utilitaires d’export XLSX |
| [frontend](frontend/README.md) | Interface React Tadbir |
| [data](data/README.md) | Générateur des données fictives |
| [tests](tests/README.md) | Tests automatisés |
| [docs](docs/README.md) | Plan, décisions et journal du projet |

## Présentation courte

> Tadbir aide les PME marocaines à anticiper leur trésorerie. La plateforme centralise les données de factures, estime les habitudes de paiement et simule plusieurs trajectoires sur 13 semaines. Un administrateur crée un espace distinct pour chaque PME ; les dirigeants consultent leurs indicateurs et préparent leurs actions dans une interface web simple. Les calculs sont explicables et les décisions restent humaines.
