# frontend/src

## But
Regrouper les vues React, les formulaires et les appels à l'API.

## Contenu
| Fichier | Rôle |
|---|---|
| main.jsx | Montage de l'application React |
| App.jsx | Connexion, administration, espaces PME, factures, historiques, fenêtres d’aide et revue des fonctions à compléter |
| api.js | Appels JSON avec cookie de session et CSRF |
| styles.css | Système visuel pistache et responsive |

## Entrées / Sorties
JSON de l'API Tadbir vers composants interactifs du navigateur. Le graphique de trésorerie permet de changer de scénario et d’horizon, puis d’ouvrir le détail d’une journée. Les cartes et lignes de données ouvrent des fenêtres contextuelles; les aides de section récupèrent l’historique isolé de la PME.

## Règles et décisions
Aucun secret ou contrôle d'autorisation ne réside dans le frontend ; le serveur reste l'autorité. 2026-11-29.

## Comment tester
`npm run build` depuis `frontend/`

## État d’avancement
- [x] Graphique interactif, fenêtres d’aide/historique et catalogue de validation des fonctions à compléter — 2026-11-30

## Limites connues et prochaines étapes
Les contrôles de rôles de l'interface améliorent l'usage ; les permissions effectives sont vérifiées par l'API Flask.
