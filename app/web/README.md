# app/web

## But
Fournir l'API JSON de Tadbir, l'authentification, la gestion des accès PME et le serveur du bundle React.

## Contenu
| Fichier | Rôle |
|---|---|
| app.py | Application Flask, sessions, API clients/factures/paiements/flux, historique cloisonné, assistant cloud, imports/exports, invitations, récupération de compte et sauvegarde |
| store.py | Registre central, comptes et schémas PostgreSQL ou bases SQLite séparées par entreprise |
| ../db/connexion.py | Connexion PostgreSQL Supabase avec SQLite conservé pour le développement local |
| ../db/migrer_postgres.py | Migration unique des comptes et données PME de SQLite vers Supabase |

## Entrées / Sorties
Requêtes same-origin vers l'API JSON et imports multipart ; l'application sert `frontend/dist` en mode construit. `TADBIR_DATABASE_URL` sélectionne PostgreSQL ; sans variable, le développement local continue à utiliser SQLite. Le registre Supabase est dans `public` et les tables de chaque PME sont dans un schéma privé dérivé de son UUID. Les imports valident le fichier puis attendent une confirmation explicite. Les corrections restent auditées ; les annulations sont logiques et préservent l'historique. Les liens de récupération sont à usage unique et expirent au bout de 30 minutes ; les invitations de création de mot de passe expirent au bout de 48 heures.

## Règles et décisions
Rôles superadmin et admin PME ; mot de passe haché scrypt ; CSRF synchronisé ; cookie HttpOnly/SameSite ; isolation par schéma PostgreSQL en hébergement ou par base SQLite en local.

## Comment tester
`pytest -q tests/test_web_multitenancy.py`

## État d’avancement
- [x] API multi-PME, prévisions, paiements, flux, imports contrôlés, recommandations et génération PDF — 2026-11-29

## Configuration des fonctions
- Démonstrations commerciales : le formulaire public enregistre les demandes dans `data/tadbir/demo_requests.sqlite3`. Pour envoyer aussi une notification, configurer `TADBIR_DEMO_EMAIL` ainsi que les paramètres SMTP ci-dessous. Les prix de la page d’accueil sont indicatifs et doivent être validés avant commercialisation.
- Assistant IA : OpenRouter est le fournisseur par défaut (`TADBIR_AI_PROVIDER=openrouter`) avec `liquid/lfm-3-1.7b:free`. Définir `OPENROUTER_API_KEY` ou enregistrer la clé locale dans `data/tadbir/.openrouter_api_key`. Le modèle et l'endpoint restent configurables avec `TADBIR_AI_MODEL` et `TADBIR_AI_BASE_URL`.
- E-mail : configurer `TADBIR_SMTP_HOST`, `TADBIR_SMTP_PORT`, `TADBIR_SMTP_FROM`, et selon le fournisseur `TADBIR_SMTP_USER` / `TADBIR_SMTP_PASSWORD`. `TADBIR_PUBLIC_URL` doit être l'URL publique HTTPS en production. Sans SMTP, les accès d'invitation sont présentés une fois à l'administrateur et les demandes de réinitialisation n'envoient pas de lien.
- OCR : installer le paquet avec `pip install -e ".[ocr]"` puis installer Tesseract et ses données de langue française sur le système. Le traitement se fait localement et accepte au maximum 20 pages par PDF scanné.
- Supabase : récupérer l'URI Session pooler et la mettre dans `TADBIR_DATABASE_URL` côté Render. Ne pas mettre d'URI ou mot de passe dans Git. Pour copier une installation locale, sauvegarder la base puis lancer `python -m app.db.migrer_postgres --source data/tadbir` depuis le poste qui dispose de la base SQLite ; la cible doit être vide.

Le ZIP de sauvegarde exporte les données PME en JSON, il n'est pas un fichier SQLite restaurable. Avant exposition publique, configurer une clé secrète gérée, des sauvegardes PostgreSQL automatisées, la supervision et une revue de sécurité. Waitress sert l'application derrière le proxy HTTPS de Render.
