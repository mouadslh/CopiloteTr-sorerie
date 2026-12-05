# tests

## But
Vérifier les règles métier, les imports, les projections et les accès multi-entreprise.

## Contenu
| Fichier | Rôle |
|---|---|
| test_moteur.py | Tests du moteur légal |
| test_extraction.py | Tests Pydantic et imports CSV/XLSX/UBL |
| test_phase2.py | Tests du dépôt SQLite, des profils et données Atlas |
| test_simulation.py | Tests de projection et scénarios de trésorerie |
| test_atlas.py | Tests d'acceptation sur les échéances et scénarios fictifs |
| test_phase4.py | Tests des recommandations et brouillons PDF |
| test_pdf_ingestion.py | Tests d'extraction PDF et disponibilité OCR |
| test_dashboard_export.py | Tests du classeur XLSX |
| test_web_multitenancy.py | Sessions, CSRF, isolation PME, paiements, imports CSV/UBL, recommandations et génération PDF |

## Entrées / Sorties
Données de test fictives ; résultats pytest.

## Règles et décisions
Montants calculés en Decimal. 2026-11-29.

## Comment tester
`pytest -q`

## État d’avancement
- [x] Tests moteur, multi-PME et parcours web étendu — 42 tests réussis le 2026-11-29

## Limites connues et prochaines étapes
Les tests API Flask utilisent le client de test ; les tests de navigateur et les vérifications de déploiement restent à ajouter.
