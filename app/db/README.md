# db

## But
Gérer le stockage SQLite local et le stockage PostgreSQL de l'application hébergée.

## Contenu
| Fichier | Rôle |
|---|---|
| schema.sql | Tables SQLite de l'application |
| depot.py | Dépôt métier avec requêtes paramétrées, lecture locale et audit |
| connexion.py | Adaptateur de connexion SQLite/PostgreSQL pour les dépôts |
| migrer_postgres.py | Migration du registre et des PME SQLite vers Supabase |

## Entrées / Sorties
Modèles validés vers SQLite en local ou schémas dédiés par PME dans PostgreSQL avec `TADBIR_DATABASE_URL`. Les montants restent stockés en texte décimal pour préserver leur précision.

## Règles et décisions
SQLite local ; PostgreSQL via psycopg dans l'hébergement. Le registre partagé est dans `public` ; chaque PME utilise un schéma dérivé de son UUID. Les créations/modifications de factures et de paramètres légaux sont journalisées dans `audit`.

## Comment tester
`pytest -q`

## État d’avancement
- [x] Schéma et dépôt SQLite implémentés — 2026-11-23

## Limites connues et prochaines étapes
Le schéma est initialisé avec `CREATE TABLE IF NOT EXISTS`. Avant de migrer des données locales, la base PostgreSQL Supabase doit être vide ; lancez `python -m app.db.migrer_postgres --source data/tadbir` depuis le poste qui héberge les fichiers SQLite.
