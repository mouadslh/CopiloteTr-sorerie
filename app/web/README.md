# app/web

## But
Fournir l'API JSON de Tadbir, l'authentification, la gestion des accès PME et le serveur du bundle React.

## Contenu
| Fichier | Rôle |
|---|---|
| app.py | Application Flask, sessions, API clients/factures/paiements/flux, historique cloisonné, assistant cloud, imports/exports, invitations, récupération de compte et sauvegarde |
| store.py | Registre central, comptes et bases SQLite séparées par entreprise |

## Entrées / Sorties
Requêtes same-origin vers l'API JSON et imports multipart ; l'application sert `frontend/dist` en mode construit. Les imports valident le fichier puis attendent une confirmation explicite. Les corrections restent auditées ; les annulations sont logiques et préservent l'historique. L'export et la sauvegarde sont limités à la base du tenant connecté. Les liens de récupération sont à usage unique et expirent au bout de 30 minutes ; les invitations de création de mot de passe expirent au bout de 48 heures.

## Règles et décisions
Rôles superadmin et admin PME ; mot de passe haché scrypt ; CSRF synchronisé ; cookie HttpOnly/SameSite ; données d'entreprise dans une base SQLite dédiée. 2026-11-29.

## Comment tester
`pytest -q tests/test_web_multitenancy.py`

## État d’avancement
- [x] API multi-PME, prévisions, paiements, flux, imports contrôlés, recommandations et génération PDF — 2026-11-29

## Configuration des fonctions
- Démonstrations commerciales : le formulaire public enregistre les demandes dans `data/tadbir/demo_requests.sqlite3`. Pour envoyer aussi une notification, configurer `TADBIR_DEMO_EMAIL` ainsi que les paramètres SMTP ci-dessous. Les prix de la page d’accueil sont indicatifs et doivent être validés avant commercialisation.
- Assistant IA : OpenRouter est le fournisseur par défaut (`TADBIR_AI_PROVIDER=openrouter`) avec `liquid/lfm-3-1.7b:free`. Définir `OPENROUTER_API_KEY` ou enregistrer la clé locale dans `data/tadbir/.openrouter_api_key`. Le modèle et l'endpoint restent configurables avec `TADBIR_AI_MODEL` et `TADBIR_AI_BASE_URL`.
- E-mail : configurer `TADBIR_SMTP_HOST`, `TADBIR_SMTP_PORT`, `TADBIR_SMTP_FROM`, et selon le fournisseur `TADBIR_SMTP_USER` / `TADBIR_SMTP_PASSWORD`. `TADBIR_PUBLIC_URL` doit être l'URL publique HTTPS en production. Sans SMTP, les accès d'invitation sont présentés une fois à l'administrateur et les demandes de réinitialisation n'envoient pas de lien.
- OCR : installer le paquet avec `pip install -e ".[ocr]"` puis installer Tesseract et ses données de langue française sur le système. Le traitement se fait localement et accepte au maximum 20 pages par PDF scanné.

Avant exposition publique, imposer HTTPS, configurer une clé secrète gérée, des sauvegardes restaurables, la supervision et une revue de sécurité. Le serveur Flask intégré sert au développement ; Waitress est fourni pour servir l'application derrière un proxy HTTPS.
