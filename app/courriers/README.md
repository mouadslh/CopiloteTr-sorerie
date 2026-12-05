# courriers

## But
Rendre des courriers de relance à partir de modèles fixes.

## Contenu
| Fichier | Rôle |
|---|---|
| rendu.py | Rendu Jinja2 contrôlé et génération PDF locale |
| modeles/ | Trois modèles fixes de courrier |

## Entrées / Sorties
Client, numéro, montant, échéance, retard et amende estimée vers texte et PDF brouillon.

## Règles et décisions
Modèles statiques uniquement, avec avertissement d'estimation et demande de relecture juridique/comptable avant production. 2026-11-29.

## Comment tester
`pytest -q`

## État d’avancement
- [x] Rendu des trois modèles et export PDF — 2026-11-29

## Limites connues et prochaines étapes
Les PDF peuvent être générés depuis les écrans Factures ou Recommandations. Ce sont des brouillons à faire relire ; aucun envoi ou texte libre n'est généré.
