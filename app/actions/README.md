# actions

## But
Prioriser des actions déterministes liées aux retards et aux prévisions.

## Contenu
| Fichier | Rôle |
|---|---|
| regles.py | Recommandations déterministes de relance, appel, report, alerte clause et financement |

## Entrées / Sorties
Factures ouvertes, flux et projection vers des actions classées par priorité et impact estimé.

## Règles et décisions
Les délais de relance sont amiable jusqu'à 15 jours, ferme de 16 à 30 jours, puis brouillon de mise en demeure à préparer. Le trou persistant est signalé à partir de 7 jours négatifs. 2026-11-29.

## Comment tester
`pytest -q`

## État d’avancement
- [x] Règles d'action déterministes implémentées — 2026-11-29

## Limites connues et prochaines étapes
Les recommandations sont consultables dans l'espace PME Tadbir. Les seuils sont des conventions du prototype et restent paramétrables dans le code jusqu'à une évolution métier dédiée.
