# simulation

## But
Projeter les flux et soldes de trésorerie.

## Contenu
| Fichier | Rôle |
|---|---|
| tresorerie.py | Projection quotidienne et soldes intra-journaliers |
| scenarios.py | Flux d'encaissements et scénarios optimiste, médian, pessimiste |

## Entrées / Sorties
Solde initial, date de départ et flux datés vers une projection de 91 jours ; chaque jour conserve solde d'ouverture, minimum intra-journalier et clôture.

## Règles et décisions
Les sorties sont comptabilisées avant les entrées le même jour. Le premier jour négatif tient compte du minimum intra-journalier ; le point bas est calculé sur ces minima. Les scénarios utilisent les quantiles 25, médian et 75 des profils. 2026-11-29.

## Comment tester
`pytest -q tests/test_simulation.py tests/test_atlas.py`

## État d’avancement
- [x] Simulation 13 semaines implémentée et testée — 2026-11-29

## Limites connues et prochaines étapes
Le calendrier ne modélise pas les heures exactes des opérations ; l'ordre sorties puis encaissements est une convention de simulation.
