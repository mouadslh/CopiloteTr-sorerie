# modeles

## But
Stocker les modèles statiques de courriers.

## Contenu
| Fichier | Rôle |
|---|---|
| rappel_amiable.j2 | Rappel cordial |
| relance_ferme.j2 | Relance ferme |
| mise_en_demeure.j2 | Projet de mise en demeure non juridique |

## Entrées / Sorties
Variables prédéfinies vers texte statique rendu avec Jinja2.

## Règles et décisions
Aucun texte libre généré ; les modèles rappellent que le brouillon doit être relu. 2026-11-29.

## Comment tester
`pytest -q`

## État d’avancement
- [x] Trois modèles fixes ajoutés — 2026-11-29

## Limites connues et prochaines étapes
Tout changement de ton ou de mentions nécessite la mise à jour des modèles et leur vérification.
