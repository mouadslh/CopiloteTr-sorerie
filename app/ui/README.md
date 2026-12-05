# ui

## But
Fournir des utilitaires Python partagés par l'interface web Tadbir.

## Contenu
| Fichier | Rôle |
|---|---|
| export.py | Générateur XLSX local sans moteur de tableur facultatif |

## Entrées / Sorties
Objets de scénario Python vers classeur XLSX.

## Règles et décisions
Les montants du classeur sont exportés sous forme de cellules numériques, sans dépendance openpyxl. Le frontend est écrit en React dans `frontend/`. 2026-11-29.

## Comment tester
`pytest -q tests/test_dashboard_export.py`

## État d’avancement
- [x] Utilitaire d'export XLSX conservé — 2026-11-29

## Limites connues et prochaines étapes
Le tableau de bord et l'administration d'entreprise sont fournis par le frontend React et l'API Flask, hors de ce dossier d'utilitaires.
