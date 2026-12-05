# Frontend Tadbir

## But
Application web React monopage à l'usage des administrateurs de plateforme et des PME clientes. Les PME peuvent gérer leurs clients, factures, paiements et flux, importer des documents après aperçu, examiner les recommandations et télécharger des brouillons PDF.

## Contenu
| Fichier ou dossier | Rôle |
|---|---|
| package.json | Dépendances et commandes du frontend |
| vite.config.js | Serveur de développement et proxy local vers Flask |
| index.html | Point d'entrée du navigateur |
| src/ | Connexion, administration, espace PME, écrans métier, appels API et styles |

## Entrées / Sorties
L'interface communique avec l'API Tadbir via `/api`; les appels utilisent le cookie de session et un jeton CSRF.

## Règles et décisions
React et Vite servent les fichiers localement ; aucun CDN, police distante ou service tiers n'est requis par l'interface. Palette pistache, transitions légères et respect de `prefers-reduced-motion`. 2026-11-29.

## Comment tester
`npm install && npm run build`

## État d’avancement
- [x] Parcours React du périmètre fonctionnel courant — 2026-11-29

## Limites connues et prochaines étapes
Le bundle de production est construit dans `frontend/dist` puis servi par Flask. Le serveur Vite ne sert qu'au développement local.
