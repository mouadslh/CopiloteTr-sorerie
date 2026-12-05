# app

## But
Regrouper le moteur métier Python et le serveur web de Tadbir.

## Contenu
| Dossier | Rôle |
|---|---|
| legal/ | Règles déterministes et paramètres versionnés |
| ingestion/ | Validation et import de documents |
| payeurs/ | Profils de paiement |
| simulation/ | Prévisions de trésorerie |
| actions/ | Recommandations métier |
| courriers/ | Modèles de relance et PDF |
| db/ | Schéma et dépôts SQLite |
| web/ | API Flask, authentification et stockage cloisonné par PME |
| ui/ | Utilitaire d'export XLSX ; interface React dans `frontend/` |

## Entrées / Sorties
Le moteur et les données restent locaux ; le navigateur communique avec l'API JSON du serveur Tadbir.

## Règles et décisions
Code et noms de fichiers sans accents. Les autorisations sont appliquées par l'API, pas par l'interface seule. 2026-11-29.

## Comment tester
`pytest -q`

## État d’avancement
- [x] Moteur des phases 0 à 6 et première interface Tadbir — 2026-11-29

## Limites connues et prochaines étapes
L'intégration web des paiements, des imports, des validations PDF, des actions et des courriers reste à réaliser.
